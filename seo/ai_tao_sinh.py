"""Theo dõi AI tạo sinh (Generative AI Search) & các URL được công cụ AI trích dẫn nguồn.

Kết hợp 2 nguồn dữ liệu thực chiến cho chuyên gia SEO:
1. Tự động từ GA4 & Search Console:
   - Nhận diện các nền tảng AI tạo sinh (ChatGPT, Google Gemini, Perplexity, Claude, Microsoft Copilot, DeepSeek, Grok,
     Meta AI, You.com, Poe, Mistral, Phind, NotebookLM… và kênh `AI Assistant` của GA4).
   - Thống kê danh sách **URL được AI trích dẫn** (có người dùng nhấp vào từ câu trả lời AI), số nền tảng AI trích dẫn,
     phiên, người dùng, tỷ lệ tương tác, tỷ lệ thoát, thời gian tương tác TB, sự kiện quan trọng & tổng sự kiện;
     đồng thời đối chiếu với thứ hạng & lượt nhấp tự nhiên trên Google Search Console.
   - Phát hiện các **truy vấn câu hỏi / hội thoại dài** trên Search Console có khả năng kích hoạt Google AI Overviews cao.
2. Sổ ghi nhận trích dẫn AI (`ai_trich_dan` trong `seo.db`):
   - Cho phép lưu kết quả kiểm tra thực tế trên Google AI Overviews, ChatGPT, Gemini, Perplexity… kể cả khi người dùng
     đọc câu trả lời trực tiếp mà không bấm vào link (Zero-click AI Citation).
"""
import re
from collections import defaultdict
from datetime import date, datetime
from urllib.parse import urlparse

from . import store
from .phan_loai import loai_trang

SCHEMA = """
CREATE TABLE IF NOT EXISTS ai_trich_dan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ngay TEXT NOT NULL,
    url TEXT NOT NULL,
    nen_tang TEXT NOT NULL,
    truy_van TEXT DEFAULT '',
    vi_tri TEXT DEFAULT '',
    ghi_chu TEXT DEFAULT '',
    tao_luc TEXT NOT NULL
);
"""

NEN_TANG_AI_GOI_Y = [
    "Google AI Overviews",
    "ChatGPT (OpenAI)",
    "Google Gemini",
    "Perplexity AI",
    "Claude (Anthropic)",
    "Microsoft Copilot",
    "DeepSeek",
    "Grok (xAI)",
    "Meta AI",
    "Khác",
]

_AI_PLATFORM_RULES = [
    (re.compile(r"chatgpt|openai", re.I), "ChatGPT (OpenAI)"),
    (re.compile(r"gemini|bard\.google", re.I), "Google Gemini"),
    (re.compile(r"notebooklm", re.I), "Google NotebookLM"),
    (re.compile(r"perplexity", re.I), "Perplexity AI"),
    (re.compile(r"claude|anthropic", re.I), "Claude (Anthropic)"),
    (re.compile(r"copilot|edgeservices|bing", re.I), "Microsoft Copilot"),
    (re.compile(r"deepseek", re.I), "DeepSeek"),
    (re.compile(r"grok|x\.ai", re.I), "Grok (xAI)"),
    (re.compile(r"meta\.ai", re.I), "Meta AI"),
    (re.compile(r"you\.com", re.I), "You.com"),
    (re.compile(r"poe\.com", re.I), "Poe"),
    (re.compile(r"mistral", re.I), "Mistral AI"),
    (re.compile(r"phind", re.I), "Phind"),
    (re.compile(r"kimi\.moonshot|moonshot", re.I), "Kimi AI"),
    (re.compile(r"qwen", re.I), "Qwen AI"),
    (re.compile(r"coze", re.I), "Coze AI"),
]

_CONVERSATIONAL_RX = re.compile(
    r"(\b(cách|hướng dẫn|là gì|như thế nào|thế nào|tại sao|vì sao|khi nào|bao nhiêu|nên dùng|tốt nhất|so sánh|"
    r"khác nhau|quy trình|kinh nghiệm|mẹo|lưu ý|có nên|ở đâu|"
    r"how|what|why|when|where|which|who|best|vs|versus|compare|comparison|guide|tutorial|step by step|difference)\b|\?)",
    re.I,
)


def _con():
    con = store.connect()
    con.executescript(SCHEMA)
    return con


def ten_nen_tang_ai(raw_source: str) -> str:
    """Chuẩn hoá `sessionSource` từ GA4 sang tên nền tảng AI dễ đọc."""
    s = (raw_source or "").strip()
    if not s or s == "(not set)":
        return "AI khác (không rõ nguồn)"
    for rx, label in _AI_PLATFORM_RULES:
        if rx.search(s):
            return label
    return s


def fmt_thoi_gian_tb(sec) -> str:
    """Định dạng số giây tương tác trung bình sang chuỗi gọn: '45s' hoặc '1p 25s'."""
    s = int(round(float(sec or 0)))
    if s <= 0:
        return "0s"
    if s < 60:
        return f"{s}s"
    m, r = divmod(s, 60)
    return f"{m}p {r:02d}s"


def chuan_url_ai(raw_path: str, known_paths: set | None = None, base: str = "") -> str:
    """Chuẩn hoá `landingPage` của GA4 (`/en/pricing?utm_source=chatgpt.com` → `/en/pricing/`)
    để khớp chính xác với đường dẫn chuẩn của website và bấm mở được trang đích."""
    s = (raw_path or "").strip()
    if not s or s == "(not set)":
        return "(không rõ trang đích)"
    if s.startswith(("http://", "https://")):
        if base and not s.lower().startswith(base.rstrip("/").lower()):
            p_parsed = urlparse(s)
            s = p_parsed.path or "/"
        else:
            s = urlparse(s).path or "/"
    else:
        s = s.split("?", 1)[0].split("#", 1)[0] or "/"
    if not s.startswith("/"):
        s = "/" + s
    if known_paths:
        if s in known_paths:
            return s
        alt_slash = s.rstrip("/") + "/" if s != "/" else "/"
        if alt_slash in known_paths:
            return alt_slash
        alt_noslash = s.rstrip("/") or "/"
        if alt_noslash in known_paths:
            return alt_noslash
    if s != "/" and not s.endswith("/") and "." not in s.rsplit("/", 1)[-1]:
        return s + "/"
    return s


def phan_tich_ai_tao_sinh(data: dict, an: dict, cfg: dict = None, crawl_run: dict = None, has_compare: bool = True) -> dict:
    """Tổng hợp toàn bộ bảng & chỉ số cho tab `AI tạo sinh` từ dữ liệu đã lưu theo ngày."""
    base = (data.get("base") or "").rstrip("/")
    ga = data.get("ga4") or {}
    ga_cur = ga.get("cur") or {}
    ga_prev = ga.get("prev") or {}

    # Tập hợp URL đã biết + tiêu đề từ bản quét & GSC để khớp chuẩn đường dẫn
    known_paths = set()
    page_titles = {}
    page_recs = {}
    if crawl_run and isinstance(crawl_run.get("pages"), dict):
        for u, rec in crawl_run["pages"].items():
            p = rec.get("path") or (urlparse(u).path or "/")
            known_paths.add(p)
            page_recs[p] = rec
            if rec.get("title"):
                page_titles[p] = rec["title"]
            elif rec.get("h1"):
                page_titles[p] = rec["h1"][0]
    gsc_by_path = {}
    for p_row in (an.get("pages") or []):
        known_paths.add(p_row["path"])
        gsc_by_path[p_row["path"]] = p_row

    def _extract_ai_items(ga_part):
        """Lấy danh sách dòng AI từ `ai_chi_tiet` (ưu tiên, đủ 7 chỉ số) hoặc fallback sang `ai`."""
        mr_items = ga_part.get("ai_chi_tiet") or []
        if mr_items:
            return [
                {
                    "source": r.get("a") or "",
                    "landing": r.get("b") or "",
                    "sessions": int(r.get("sessions", 0) or 0),
                    "users": int(r.get("totalUsers", 0) or 0),
                    "new_users": int(r.get("newUsers", 0) or 0),
                    "engaged": int(r.get("engagedSessions", 0) or 0),
                    "key_events": float(r.get("keyEvents", 0.0) or 0.0),
                    "events": int(r.get("eventCount", 0) or 0),
                    "sec": float(r.get("engagementSec", 0.0) or 0.0),
                }
                for r in mr_items
            ]
        return [
            {
                "source": r.get("sessionSource") or "",
                "landing": r.get("landingPage") or "",
                "sessions": int(r.get("sessions", 0) or 0),
                "users": int(r.get("totalUsers", 0) or 0),
                "new_users": 0,
                "engaged": int(r.get("engagedSessions", 0) or 0),
                "key_events": float(r.get("keyEvents", 0.0) or 0.0),
                "events": 0,
                "sec": 0.0,
            }
            for r in (ga_part.get("ai") or [])
        ]

    cur_items = _extract_ai_items(ga_cur)
    prev_items = _extract_ai_items(ga_prev) if has_compare else []

    # 1. Tổng hợp theo URL được AI trích dẫn
    def _group_by_url(items):
        by_u = defaultdict(lambda: {
            "sessions": 0, "users": 0, "new_users": 0, "engaged": 0,
            "key_events": 0.0, "events": 0, "sec": 0.0, "platforms": defaultdict(int), "raw_sources": set(),
        })
        for it in items:
            u_norm = chuan_url_ai(it["landing"], known_paths=known_paths, base=base)
            b = by_u[u_norm]
            b["sessions"] += it["sessions"]
            b["users"] += it["users"]
            b["new_users"] += it["new_users"]
            b["engaged"] += it["engaged"]
            b["key_events"] += it["key_events"]
            b["events"] += it["events"]
            b["sec"] += it["sec"]
            plat = ten_nen_tang_ai(it["source"])
            b["platforms"][plat] += it["sessions"]
            if it["source"]:
                b["raw_sources"].add(it["source"])
        return by_u

    cur_by_url = _group_by_url(cur_items)
    prev_by_url = _group_by_url(prev_items)

    url_rows = []
    for u_path, v in sorted(cur_by_url.items(), key=lambda kv: (-kv[1]["sessions"], -kv[1]["users"], kv[0])):
        s_cnt = v["sessions"]
        e_cnt = v["engaged"]
        eng_rate = e_cnt / s_cnt if s_cnt else 0.0
        bounce_rate = max(0.0, 1.0 - eng_rate) if s_cnt else 0.0
        avg_sec = v["sec"] / s_cnt if s_cnt else 0.0
        p_prev = prev_by_url.get(u_path, {}).get("sessions", 0) if has_compare else None
        plat_sorted = sorted(v["platforms"].items(), key=lambda x: -x[1])
        plat_str = ", ".join(f"{p_name} ({cnt})" for p_name, cnt in plat_sorted)
        gsc_info = gsc_by_path.get(u_path) or {}
        rec_page = page_recs.get(u_path)
        loai = loai_trang(u_path, rec=rec_page) if u_path.startswith("/") else "–"
        url_rows.append({
            "path": u_path,
            "title": page_titles.get(u_path, ""),
            "loai_trang": loai,
            "nen_tang": plat_str,
            "so_nen_tang": len(v["platforms"]),
            "sessions": s_cnt,
            "sessions_truoc": p_prev,
            "users": v["users"],
            "new_users": v["new_users"],
            "engaged": e_cnt,
            "engagement_rate": eng_rate,
            "bounce_rate": bounce_rate,
            "avg_sec": avg_sec,
            "key_events": v["key_events"],
            "events": v["events"],
            "gsc_clicks": gsc_info.get("clicks", 0),
            "gsc_impressions": gsc_info.get("impressions", 0),
            "gsc_position": gsc_info.get("position"),
        })

    # 2. Tổng hợp theo Nền tảng AI tạo sinh
    def _group_by_platform(items):
        by_p = defaultdict(lambda: {
            "sessions": 0, "users": 0, "new_users": 0, "engaged": 0,
            "key_events": 0.0, "events": 0, "sec": 0.0, "urls": defaultdict(int), "sources": set(),
        })
        for it in items:
            plat = ten_nen_tang_ai(it["source"])
            u_norm = chuan_url_ai(it["landing"], known_paths=known_paths, base=base)
            b = by_p[plat]
            b["sessions"] += it["sessions"]
            b["users"] += it["users"]
            b["new_users"] += it["new_users"]
            b["engaged"] += it["engaged"]
            b["key_events"] += it["key_events"]
            b["events"] += it["events"]
            b["sec"] += it["sec"]
            if u_norm.startswith("/"):
                b["urls"][u_norm] += it["sessions"]
            if it["source"]:
                b["sources"].add(it["source"])
        return by_p

    cur_by_plat = _group_by_platform(cur_items)
    prev_by_plat = _group_by_platform(prev_items)

    plat_rows = []
    for plat, v in sorted(cur_by_plat.items(), key=lambda kv: (-kv[1]["sessions"], kv[0])):
        s_cnt = v["sessions"]
        e_cnt = v["engaged"]
        eng_rate = e_cnt / s_cnt if s_cnt else 0.0
        bounce_rate = max(0.0, 1.0 - eng_rate) if s_cnt else 0.0
        avg_sec = v["sec"] / s_cnt if s_cnt else 0.0
        p_prev = prev_by_plat.get(plat, {}).get("sessions", 0) if has_compare else None
        top_urls = sorted(v["urls"].items(), key=lambda x: -x[1])
        plat_rows.append({
            "nen_tang": plat,
            "nguon_goc": ", ".join(sorted(v["sources"])),
            "so_url": len(v["urls"]),
            "sessions": s_cnt,
            "sessions_truoc": p_prev,
            "users": v["users"],
            "new_users": v["new_users"],
            "engagement_rate": eng_rate,
            "bounce_rate": bounce_rate,
            "avg_sec": avg_sec,
            "key_events": v["key_events"],
            "events": v["events"],
            "top_urls": ", ".join(f"{u} ({c})" for u, c in top_urls[:5]),
        })

    # 3. Chỉ số tổng hợp AI tạo sinh toàn site trong kỳ
    tot_s = sum(x["sessions"] for x in cur_items)
    tot_s_prev = sum(x["sessions"] for x in prev_items) if has_compare else None
    tot_u = sum(x["users"] for x in cur_items)
    tot_u_prev = sum(x["users"] for x in prev_items) if has_compare else None
    tot_nu = sum(x["new_users"] for x in cur_items)
    tot_eng = sum(x["engaged"] for x in cur_items)
    tot_ke = sum(x["key_events"] for x in cur_items)
    tot_ke_prev = sum(x["key_events"] for x in prev_items) if has_compare else None
    tot_ev = sum(x["events"] for x in cur_items)
    tot_sec = sum(x["sec"] for x in cur_items)
    site_sessions = int((ga_cur.get("tong") or {}).get("sessions", 0) or 0)
    real_cited_urls = [r["path"] for r in url_rows if r["path"].startswith("/")]
    prev_cited_urls = [u for u in prev_by_url if u.startswith("/")] if has_compare else None

    tong_ai = {
        "sessions": tot_s,
        "sessions_truoc": tot_s_prev,
        "ty_trong_phien": (tot_s / site_sessions) if site_sessions else 0.0,
        "users": tot_u,
        "users_truoc": tot_u_prev,
        "new_users": tot_nu,
        "so_url": len(real_cited_urls),
        "so_url_truoc": len(prev_cited_urls) if prev_cited_urls is not None else None,
        "so_nen_tang": len(plat_rows),
        "engagement_rate": (tot_eng / tot_s) if tot_s else 0.0,
        "bounce_rate": max(0.0, 1.0 - (tot_eng / tot_s)) if tot_s else 0.0,
        "avg_sec": (tot_sec / tot_s) if tot_s else 0.0,
        "key_events": tot_ke,
        "key_events_truoc": tot_ke_prev,
        "events": tot_ev,
    }

    # 4. Truy vấn câu hỏi / hội thoại trên GSC dễ kích hoạt Google AI Overviews & AI Search
    cited_set = set(real_cited_urls)
    conv_rows = []
    for k in (an.get("keywords") or []):
        q = (k.get("tu_khoa") or "").strip()
        if not q or k.get("thuong_hieu"):
            continue
        w_cnt = len(q.split())
        if w_cnt >= 6 or _CONVERSATIONAL_RX.search(q):
            p_target = k.get("trang_chinh") or ""
            conv_rows.append({
                "tu_khoa": q,
                "trang": p_target,
                "clicks": k.get("clicks", 0),
                "impressions": k.get("impressions", 0),
                "ctr": k.get("ctr", 0.0),
                "position": k.get("vi_tri_trang") or k.get("position"),
                "da_co_ai": p_target in cited_set,
            })
    conv_rows.sort(key=lambda x: (-int(x["da_co_ai"]), -(x["impressions"] or 0)))

    return {
        "tong": tong_ai,
        "url_trich_dan": url_rows,
        "nen_tang": plat_rows,
        "truy_van_hoi_thoai": conv_rows[:100],
        "ai_ngay": ga_cur.get("ai_ngay") or [],
        "co_mo_rong": bool(ga_cur.get("co_mo_rong")),
    }


# ---------------------------------------------------------------- Sổ ghi nhận trích dẫn AI (bao gồm Zero-click / AI Overviews)
def list_citations(limit: int = 300) -> list[dict]:
    with _con() as con:
        return [
            dict(r)
            for r in con.execute("SELECT * FROM ai_trich_dan ORDER BY ngay DESC, id DESC LIMIT ?", (limit,))
        ]


def add_citation(url: str, nen_tang: str, truy_van: str = "", ngay: str = "", vi_tri: str = "", ghi_chu: str = "", base: str = "") -> tuple[int | None, str]:
    u_raw = (url or "").strip()
    if not u_raw:
        return None, "Vui lòng chọn hoặc nhập URL được AI trích dẫn."
    u_clean = chuan_url_ai(u_raw, base=base)
    nt_clean = (nen_tang or "").strip() or "Google AI Overviews"
    ngay_clean = (str(ngay or "").strip()[:10]) or str(date.today())
    now = datetime.now().isoformat(timespec="seconds")
    with _con() as con:
        cur = con.execute(
            "INSERT INTO ai_trich_dan (ngay, url, nen_tang, truy_van, vi_tri, ghi_chu, tao_luc) VALUES (?,?,?,?,?,?,?)",
            (ngay_clean, u_clean, nt_clean, (truy_van or "").strip(), (vi_tri or "").strip(), (ghi_chu or "").strip(), now),
        )
        return cur.lastrowid, ""


def delete_citations(ids: list[int]) -> int:
    if not ids:
        return 0
    with _con() as con:
        q = f"DELETE FROM ai_trich_dan WHERE id IN ({','.join('?' * len(ids))})"
        return con.execute(q, tuple(int(i) for i in ids)).rowcount
