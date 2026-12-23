"""Đo Core Web Vitals: PageSpeed Insights API (khi có key) hoặc Lighthouse chạy trên máy này."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

import requests

from . import net
from .config import ROOT, load_env, site_base

PSI_URL = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
LIGHTHOUSE_JS = ROOT / "node_modules" / "lighthouse" / "cli" / "index.js"
_KEY_PARAM_RE = re.compile(r"([?&]key=)[^&\s'\"`)]+", re.I)
_GOOGLE_KEY_RE = re.compile(r"\bAIza[0-9A-Za-z_\-]{10,}\b")


def sanitize_cwv_error(err, key=None) -> str:
    """Ẩn tuyệt đối PAGESPEED_API_KEY khỏi chuỗi lỗi và Việt hoá lỗi mất mạng / timeout."""
    if isinstance(err, requests.exceptions.Timeout):
        return "Quá thời gian chờ phản hồi từ Google PageSpeed (timeout)"
    if isinstance(err, requests.exceptions.ConnectionError):
        return "Không kết nối được tới Google PageSpeed (mất mạng hoặc máy tính tạm ngắt kết nối)"
    text = str(err or "")
    if key:
        text = text.replace(str(key), "***")
    text = _KEY_PARAM_RE.sub(r"\1***", text)
    text = _GOOGLE_KEY_RE.sub("***", text)
    return text

# chỉ số → (ngưỡng "tốt", ngưỡng "kém"); điểm Lighthouse ngược chiều (cao là tốt)
NGUONG = {
    "score": (90, 50),
    "lcp": (2500, 4000),
    "cls": (0.1, 0.25),
    "inp": (200, 500),
    "tbt": (200, 600),
    "fcp": (1800, 3000),
    "ttfb": (800, 1800),
}
TEN_CHI_SO = {
    "score": "Điểm hiệu suất", "lcp": "LCP – tải phần chính", "cls": "CLS – nhảy bố cục",
    "inp": "INP – phản hồi thao tác", "tbt": "TBT – thời gian bị chặn", "fcp": "FCP – hiện nội dung đầu",
    "ttfb": "TTFB – máy chủ phản hồi",
}
DANH_GIA = {"tot": "🟢 Tốt", "can_cai_thien": "🟡 Cần cải thiện", "kem": "🔴 Kém"}
THIET_BI = {"mobile": "Điện thoại", "desktop": "Máy tính"}


def rate(metric, value):
    if value is None:
        return None
    good, poor = NGUONG[metric]
    if metric == "score":
        return "tot" if value >= good else ("kem" if value < poor else "can_cai_thien")
    return "tot" if value <= good else ("kem" if value > poor else "can_cai_thien")


def worst_rating(rec):
    """Xếp loại một lượt đo theo chỉ số TỆ NHẤT (điểm, LCP, CLS, TBT + số người dùng thật nếu có)."""
    order = {"tot": 0, "can_cai_thien": 1, "kem": 2}
    field = rec.get("thuc_te_trang") or {}
    ratings = [rate(m, rec.get(m)) for m in ("score", "lcp", "cls", "tbt")]
    ratings += [rate(m, field.get(m)) for m in ("lcp", "inp", "cls")]
    ratings = [r for r in ratings if r]
    return max(ratings, key=order.get) if ratings else None


def fmt(metric, value):
    if value is None:
        return "–"
    if metric == "score":
        return f"{value:.0f}"
    if metric == "cls":
        return f"{value:.3f}"
    return f"{value / 1000:.2f} s" if value >= 1000 else f"{value:.0f} ms"


def source_in_use(cfg):
    want = (cfg.get("cwv") or {}).get("nguon", "tu_dong")
    has_key = bool(load_env().get("PAGESPEED_API_KEY"))
    if want == "pagespeed" or (want == "tu_dong" and has_key):
        return "pagespeed"
    return "lighthouse"


# ---------------------------------------------------------------- đọc kết quả Lighthouse
def _num(audits, key):
    a = audits.get(key) or {}
    return a.get("numericValue")


def parse_lighthouse(lh):
    audits = lh.get("audits", {})
    score = (lh.get("categories", {}).get("performance") or {}).get("score")
    out = {
        "score": round(score * 100) if score is not None else None,
        "lcp": _num(audits, "largest-contentful-paint"),
        "cls": _num(audits, "cumulative-layout-shift"),
        "tbt": _num(audits, "total-blocking-time"),
        "fcp": _num(audits, "first-contentful-paint"),
        "si": _num(audits, "speed-index"),
        "ttfb": _num(audits, "server-response-time"),
        "lighthouse_version": lh.get("lighthouseVersion"),
    }
    # phần tử LCP
    el = audits.get("largest-contentful-paint-element", {}).get("details", {})
    node = None
    for item in el.get("items", []):
        if isinstance(item, dict) and item.get("node"):
            node = item["node"]
        for sub in item.get("items", []) if isinstance(item, dict) else []:
            if isinstance(sub, dict) and sub.get("node"):
                node = node or sub["node"]
    if node:
        out["lcp_phan_tu"] = {"selector": node.get("selector"), "snippet": (node.get("snippet") or "")[:300],
                              "nhan": node.get("nodeLabel")}
    # phần tử gây nhảy bố cục (CLS)
    shifts = []
    for item in (audits.get("layout-shifts", {}).get("details", {}) or {}).get("items", []):
        node = item.get("node") if isinstance(item, dict) else None
        if node:
            shifts.append({"selector": node.get("selector"), "snippet": (node.get("snippet") or "")[:300],
                           "nhan": node.get("nodeLabel"), "diem": round(item.get("score") or 0, 3)})
    out["cls_phan_tu"] = shifts[:3]
    # gợi ý cải thiện: mục chưa đạt, ghi rõ giúp chỉ số nào (để gợi ý đúng chỉ số đang kém)
    tips = []
    for key, a in audits.items():
        if key in SKIP_TIPS or a.get("score") is None or a.get("score") >= 0.9:
            continue
        details = a.get("details") or {}
        ms = a.get("metricSavings") or {}
        saving = max(details.get("overallSavingsMs") or 0, ms.get("LCP") or 0, ms.get("FCP") or 0)
        metrics = [m for m in ("LCP", "FCP", "CLS", "TBT", "INP") if ms.get(m)]
        if saving > 0 or metrics:
            tips.append({"ma": key, "tieu_de": a.get("title"), "gia_tri": a.get("displayValue") or "",
                         "tiet_kiem_ms": round(saving), "chi_so": metrics})
    tips.sort(key=lambda t: -t["tiet_kiem_ms"])
    out["goi_y"] = tips[:8]
    return out


# mục chẩn đoán (không phải việc cần làm) – không đưa vào gợi ý
SKIP_TIPS = {"largest-contentful-paint-element", "lcp-lazy-loaded", "lcp-breakdown-insight"}
# chỉ số kém → các gợi ý giúp chỉ số đó
TIP_FOR = {"lcp": {"LCP", "FCP"}, "cls": {"CLS"}, "tbt": {"TBT", "INP"}, "score": None}


def tips_for(rec, metric, limit=3):
    want = TIP_FOR.get(metric)
    tips = [t for t in rec.get("goi_y", []) if want is None or set(t.get("chi_so", [])) & want]
    return tips[:limit]


def _field(exp):
    """Dữ liệu người dùng thật (CrUX) trong kết quả PageSpeed."""
    if not exp or not exp.get("metrics"):
        return None
    m = exp["metrics"]
    get = lambda k: (m.get(k) or {}).get("percentile")
    cls = get("CUMULATIVE_LAYOUT_SHIFT_SCORE")
    return {
        "lcp": get("LARGEST_CONTENTFUL_PAINT_MS"),
        "inp": get("INTERACTION_TO_NEXT_PAINT"),
        "cls": cls / 100 if cls is not None else None,
        "fcp": get("FIRST_CONTENTFUL_PAINT_MS"),
        "ttfb": get("EXPERIMENTAL_TIME_TO_FIRST_BYTE"),
        "tong_the": exp.get("overall_category"),
        "toan_site": bool(exp.get("origin_fallback")),
    }


# ---------------------------------------------------------------- hai nguồn đo
def measure_pagespeed(url, strategy, key, timeout=(15, 90)):
    net.ensure_network_ready()
    params = {"url": url, "strategy": strategy, "category": "performance", "locale": "vi", "key": key}
    try:
        r = requests.get(PSI_URL, params=params, timeout=timeout)
    except requests.exceptions.RequestException as e:
        raise RuntimeError(sanitize_cwv_error(e, key)) from None
    try:
        data = r.json()
    except ValueError:
        raise RuntimeError(f"PageSpeed trả về phản hồi không hợp lệ (HTTP {r.status_code})") from None
    if "error" in data:
        msg = sanitize_cwv_error(data["error"].get("message", ""), key)
        if data["error"].get("code") == 400 and "API key" in msg:
            msg = "API key không hợp lệ – kiểm tra PAGESPEED_API_KEY trong .env"
        raise RuntimeError(f"PageSpeed lỗi {data['error'].get('code')}: {msg[:200]}")
    out = parse_lighthouse(data["lighthouseResult"])
    out["thuc_te_trang"] = _field(data.get("loadingExperience"))
    out["thuc_te_site"] = _field(data.get("originLoadingExperience"))
    if out["thuc_te_trang"] and out["thuc_te_trang"]["toan_site"]:
        out["thuc_te_trang"] = None  # Google chỉ có số cả site, không có số riêng trang này
    return out


def measure_lighthouse(url, strategy, chrome, verify_ssl=True, timeout=180):
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Chưa cài Node.js – cần Node để chạy Lighthouse (hoặc thêm PAGESPEED_API_KEY vào .env)")
    if not LIGHTHOUSE_JS.exists():
        raise RuntimeError("Chưa cài Lighthouse – chạy CAI-DAT.bat")
    flags = "--headless=new" + ("" if verify_ssl else " --ignore-certificate-errors")
    with tempfile.TemporaryDirectory() as tmp:
        out_path = Path(tmp) / "lh.json"
        cmd = [node, str(LIGHTHOUSE_JS), url, "--only-categories=performance", "--output=json",
               f"--output-path={out_path}", "--quiet", "--locale=vi", f"--chrome-flags={flags}"]
        if strategy == "desktop":
            cmd.append("--preset=desktop")
        env = dict(os.environ, CHROME_PATH=chrome) if chrome else None
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, env=env,
                              # lịch tự động chạy ẩn (pythonw) → không bật cửa sổ đen của node
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        # Trên Windows Lighthouse đôi khi báo lỗi lúc dọn thư mục tạm dù đã ghi xong kết quả → vẫn đọc file
        if not out_path.exists():
            raise RuntimeError(f"Lighthouse lỗi: {(proc.stderr or proc.stdout).strip()[-300:]}")
        lh = json.loads(out_path.read_text(encoding="utf-8"))
    if lh.get("runtimeError"):
        raise RuntimeError(f"Lighthouse lỗi: {lh['runtimeError'].get('message', '')[:200]}")
    out = parse_lighthouse(lh)
    out["thuc_te_trang"] = out["thuc_te_site"] = None
    return out


# ---------------------------------------------------------------- chạy cả danh sách
def run_cwv(cfg, site="live", progress=None, pages=None):
    progress = progress or (lambda *a: None)
    c = cfg.get("cwv") or {}
    base = site_base(cfg, site)
    source = source_in_use(cfg)
    key = load_env().get("PAGESPEED_API_KEY")
    if source == "pagespeed" and site != "live":
        source = "lighthouse"  # Google không truy cập được bản local
    devices = c.get("thiet_bi", ["mobile", "desktop"])
    pages = pages or c.get("trang") or cfg.get("trang_chinh", [])
    jobs = [(p, d) for p in pages for d in devices]
    run = {"site": site, "base": base, "source": source, "started": datetime.now().isoformat(timespec="seconds"),
           "results": []}
    for i, (path, device) in enumerate(jobs, 1):
        progress(i - 1, len(jobs), f"Đo {THIET_BI[device].lower()} {i}/{len(jobs)}: {path}")
        url = base + path
        rec = {"path": path, "url": url, "thiet_bi": device}
        try:
            if source == "pagespeed":
                rec.update(measure_pagespeed(url, device, key))
            else:
                rec.update(measure_lighthouse(url, device, c.get("chrome"),
                                              verify_ssl=cfg["sites"][site].get("verify_ssl", True)))
        except Exception as e:  # một trang lỗi không làm hỏng cả lượt đo
            rec["loi"] = sanitize_cwv_error(e, key)
        run["results"].append(rec)
    progress(len(jobs), len(jobs), "Xong")
    run["finished"] = datetime.now().isoformat(timespec="seconds")
    return run


def cwv_issues(run, previous=None):
    """Chỉ số kém / cần cải thiện, và tụt so với lần đo trước (cùng nguồn)."""
    issues = []
    prev = {}
    if previous and previous["source"] == run["source"]:
        prev = {(r["path"], r["thiet_bi"]): r for r in previous["results"] if "loi" not in r}

    def add(rec, muc_do, ma, mo_ta, chi_tiet=""):
        issues.append({"url": rec["path"], "muc_do": muc_do, "nhom": "Tốc độ", "ma": ma,
                       "mo_ta": f"[{THIET_BI[rec['thiet_bi']]}] {mo_ta}", "chi_tiet": chi_tiet})

    for rec in run["results"]:
        if "loi" in rec:
            add(rec, "canh_bao", "cwv-khong-do-duoc", "Không đo được", sanitize_cwv_error(rec["loi"]))
            continue
        field = rec.get("thuc_te_trang") or {}
        for m in ("score", "lcp", "cls", "tbt"):
            r = rate(m, rec.get(m))
            if r in ("kem", "can_cai_thien"):
                lines = [f"• {t['tieu_de']} {t['gia_tri']}".strip() for t in tips_for(rec, m)]
                if m == "cls":
                    lines += [f"• Phần tử bị nhảy ({s['diem']}): {' · '.join(x.strip() for x in (s['nhan'] or '').splitlines() if x.strip())[:120]}"
                              f" – {s['selector']}" for s in rec.get("cls_phan_tu", [])]
                add(rec, "loi" if r == "kem" else "canh_bao", f"cwv-{m}",
                    f"{TEN_CHI_SO[m]}: {fmt(m, rec[m])} ({DANH_GIA[r]})", "\n".join(lines))
        for m in ("lcp", "inp", "cls"):
            r = rate(m, field.get(m))
            if r in ("kem", "can_cai_thien"):
                add(rec, "loi" if r == "kem" else "canh_bao", f"cwv-that-{m}",
                    f"Người dùng thật – {TEN_CHI_SO[m]}: {fmt(m, field[m])} ({DANH_GIA[r]})")
        p = prev.get((rec["path"], rec["thiet_bi"]))
        if p and p.get("score") is not None and rec.get("score") is not None and p["score"] - rec["score"] >= 10:
            add(rec, "canh_bao", "cwv-tut-diem", f"Điểm tụt {p['score']} → {rec['score']} so với lần đo trước")
        if p and p.get("lcp") and rec.get("lcp") and rec["lcp"] > 2500 and rec["lcp"] > p["lcp"] * 1.3:
            add(rec, "canh_bao", "cwv-tut-lcp", f"LCP chậm hơn: {fmt('lcp', p['lcp'])} → {fmt('lcp', rec['lcp'])}")
    return issues
