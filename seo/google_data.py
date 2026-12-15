"""Search Console + GA4: lấy dữ liệu theo kỳ, so kỳ trước, phân tích thành việc cần làm.

Hàm analyze() / index_issues() chỉ xử lý dữ liệu (không gọi mạng) → kiểm thử được bằng dữ liệu giả lập.
"""
import calendar
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from . import google_api as g
from .checks import CANH_BAO, LOI, THONG_TIN

# CTR trung bình theo vị trí (top 10, kết quả web thường) – chỉ dùng để phát hiện CTR thấp bất thường
CTR_MONG_DOI = {1: .28, 2: .15, 3: .11, 4: .08, 5: .065, 6: .05, 7: .04, 8: .035, 9: .03, 10: .025}

# Chuẩn hoá thông báo trạng thái Index (coverageState) của Google URL Inspection sang tiếng Việt đồng nhất
COVERAGE_VI = {
    "submitted and indexed": "Đã được gửi và lập chỉ mục",
    "indexed, not submitted in sitemap": "Đã lập chỉ mục nhưng chưa gửi trong sơ đồ trang web",
    "indexed, though blocked by robots.txt": "Đã lập chỉ mục dù bị chặn bởi robots.txt",
    "discovered - currently not indexed": "Đã phát hiện thấy – hiện chưa được lập chỉ mục",
    "crawled - currently not indexed": "Đã thu thập dữ liệu – hiện chưa được lập chỉ mục",
    "url is unknown to google": "Google không xác định được URL",
    "page is not indexed: url is unknown to google": "Google không xác định được URL",
    "excluded by 'noindex' tag": "Bị loại trừ bởi thẻ 'noindex'",
    "page cannot be indexed: excluded by 'noindex' tag": "Bị loại trừ bởi thẻ 'noindex'",
    "page with redirect": "Trang có lệnh chuyển hướng",
    "alternate page with proper canonical tag": "Trang thay thế có thẻ chính tắc thích hợp",
    "duplicate without user-selected canonical": "Trang trùng lặp, người dùng chưa chọn trang chính tắc",
    "duplicate, google chose different canonical than user": "Trang trùng lặp, Google đã chọn trang chính tắc khác với người dùng",
    "duplicate, submitted url not selected as canonical": "Trang trùng lặp, URL đã gửi không được chọn làm trang chính tắc",
    "not found (404)": "Không tìm thấy (404)",
    "soft 404": "Lỗi 404 mềm",
    "blocked by robots.txt": "Bị chặn bởi robots.txt",
    "blocked due to unauthorized request (401)": "Bị chặn do yêu cầu không được phép (401)",
    "blocked due to access forbidden (403)": "Bị chặn do bị cấm truy cập (403)",
    "blocked due to other 4xx issue": "Bị chặn do sự cố 4xx khác",
    "server error (5xx)": "Lỗi máy chủ (5xx)",
    "redirect error": "Lỗi chuyển hướng",
}


def viet_hoa_coverage(text) -> str:
    """Đổi câu coverageState tiếng Anh (nếu có) sang đúng câu tiếng Việt chuẩn của Google Search Console."""
    s = str(text or "").strip()
    if not s:
        return ""
    norm = re.sub(r"\s*[–—-]\s*", " - ", s.replace("‘", "'").replace("’", "'").replace('"', "'")).lower()
    norm = re.sub(r"\s+", " ", norm).strip()
    if norm in COVERAGE_VI:
        return COVERAGE_VI[norm]
    # Chuẩn hoá dấu nháy cong ở cả câu tiếng Việt đã có sẵn (vd: Bị loại trừ bởi thẻ ‘noindex’)
    return s.replace("‘", "'").replace("’", "'")

MAC_DINH = {
    "so_ngay": 28,
    "luot_hien_thi_toi_thieu": 20,
    # Mẫu regex từ khoá thương hiệu (khai báo riêng theo từng dự án trong cau-hinh.yaml)
    "tu_khoa_thuong_hieu": "",
    "nguon_ai": r"chatgpt|openai|perplexity|gemini|bard|copilot|edgeservices|claude|anthropic|deepseek|you\.com|meta\.ai|grok|x\.ai|mistral|poe\.com|phind|notebooklm|kimi\.moonshot|qwen|coze",
    "kiem_index": "trang_chinh",
    "su_kien_chinh": "cta_click",          # sự kiện chính GA4 – chỉ số chính nhóm URL theo trang bấm
    # trang ít ai tìm (chính sách, liên hệ, chuyên mục) → không báo "chưa có lượt hiển thị"
    "bo_qua_chua_hien_thi": r"/(chinh-sach|policies|lien-he|contact|chu-de|topics|knowledge|kien-thuc)/",
}


def parse_su_kien_chinh(raw) -> list[str]:
    """Tách chuỗi cấu hình sự kiện chính GA4 (hỗ trợ cách nhau bằng dấu phẩy, chấm phẩy hoặc `|`)."""
    parts = [x.strip() for x in re.split(r"[,;|]+", str(raw or "")) if x.strip()]
    return list(dict.fromkeys(parts)) or ["cta_click"]


def parse_su_kien_phu(raw) -> list[str]:
    """Tách chuỗi cấu hình sự kiện hành vi quan tâm GA4 (cho phép rỗng)."""
    parts = [x.strip() for x in re.split(r"[,;|]+", str(raw or "")) if x.strip()]
    return list(dict.fromkeys(parts))


def gcfg(cfg):
    out = dict(MAC_DINH)
    g_raw = cfg.get("google") or {}
    out.update(g_raw)
    # Đồng bộ cả 2 tên khoá su_kien_chinh và su_kien_chinh_ga4 (từ Quản lý Dự án)
    sk_raw = g_raw.get("su_kien_chinh_ga4") or g_raw.get("su_kien_chinh") or MAC_DINH["su_kien_chinh"]
    sk_list = parse_su_kien_chinh(sk_raw)
    out["su_kien_chinh"] = ", ".join(sk_list)
    out["su_kien_chinh_list"] = sk_list
    out["su_kien_chinh_regex"] = "|".join(re.escape(x) for x in sk_list)
    # Lớp 2: Hành vi quan tâm mua hàng (Micro-conversions) – tách biệt hoàn toàn, không cộng vào Sự kiện chính
    sk_phu_raw = g_raw.get("su_kien_phu_ga4") or g_raw.get("su_kien_phu") or ""
    sk_chinh_set = set(sk_list)
    sk_phu_list = [x for x in parse_su_kien_phu(sk_phu_raw) if x not in sk_chinh_set]
    out["su_kien_phu"] = ", ".join(sk_phu_list)
    out["su_kien_phu_list"] = sk_phu_list
    out["su_kien_phu_regex"] = "|".join(re.escape(x) for x in sk_phu_list)
    all_ev_list = sk_list + sk_phu_list
    out["su_kien_theo_doi_list"] = all_ev_list
    out["su_kien_theo_doi_regex"] = "|".join(re.escape(x) for x in all_ev_list)
    return out


# ---------------------------------------------------------------- kỳ báo cáo
def periods(days=28, month=None, today=None):
    """Trả ((từ, đến), (từ, đến) kỳ trước). Search Console trễ ~2–3 ngày → kết thúc ở hôm nay − 3."""
    if month:
        y, m = map(int, month.split("-"))
        cur = (date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1]))
        py, pm = (y, m - 1) if m > 1 else (y - 1, 12)
        prev = (date(py, pm, 1), date(py, pm, calendar.monthrange(py, pm)[1]))
        return cur, prev
    end = (today or date.today()) - timedelta(days=3)
    cur = (end - timedelta(days=days - 1), end)
    prev = (cur[0] - timedelta(days=days), cur[0] - timedelta(days=1))
    return cur, prev


# ---------------------------------------------------------------- lấy dữ liệu
def fetch(cfg, days=None, month=None, progress=None):
    """Lấy dữ liệu Search Console (+ GA4 nếu có) cho kỳ hiện tại và kỳ trước. Không chạm vào server website."""
    gc = gcfg(cfg)
    base = cfg["sites"]["live"]["base"].rstrip("/")
    host = urlparse(base).netloc
    s = g.settings()
    sess = g.session(s)
    cur, prev = periods(days or gc["so_ngay"], month)
    # Thuộc tính kiểu Miền (sc-domain:) gồm cả các subdomain khác → lọc chỉ trang thuộc domain chính.
    # Kiểu Tiền tố URL đã đúng phạm vi → không lọc, để số tổng khớp giao diện Search Console.
    page_re = "^" + re.escape(base) + "/" if s["gsc_site"].startswith("sc-domain:") else None
    steps = [
        ("cur", "tong", []), ("cur", "ngay", ["date"]), ("cur", "trang", ["page"]), ("cur", "tu_khoa", ["query"]),
        ("cur", "tu_khoa_trang", ["query", "page"]), ("cur", "thiet_bi", ["device"]),
        ("prev", "tong", []), ("prev", "ngay", ["date"]), ("prev", "trang", ["page"]), ("prev", "tu_khoa", ["query"]),
    ]
    data = {"gsc_site": s["gsc_site"], "ga4_property": s["ga4_property"], "base": base,
            "ky": [str(cur[0]), str(cur[1])], "ky_truoc": [str(prev[0]), str(prev[1])],
            "kieu": f"tháng {month}" if month else f"{(cur[1] - cur[0]).days + 1} ngày",
            "gsc": {"cur": {}, "prev": {}}, "ga4": None}
    total = len(steps) + 6
    for i, (k, name, dims) in enumerate(steps):
        if progress:
            progress(i, total, f"Search Console: {name} ({'kỳ này' if k == 'cur' else 'kỳ trước'})")
        span = cur if k == "cur" else prev
        data["gsc"][k][name] = g.gsc_query(sess, s, span[0], span[1], dims, page_regex=page_re)

    if s["ga4_property"]:
        try:
            ga = {"cur": {}, "prev": {}}
            host_f = ("hostName", "exact", host)
            organic = ("sessionDefaultChannelGroup", "exact", "Organic Search")
            ai = ("sessionSource", "regex", f".*({gc['nguon_ai']}).*")
            reports = [
                ("kenh", ["sessionDefaultChannelGroup"], ["sessions", "totalUsers", "engagedSessions", "keyEvents"], [host_f]),
                ("trang_dich_organic", ["landingPage"], ["sessions", "engagedSessions", "engagementRate", "keyEvents"],
                 [host_f, organic]),
                ("ai", ["sessionSource", "landingPage"], ["sessions", "engagedSessions", "keyEvents"], [host_f, ai]),
            ]
            j = len(steps)
            for k, span in (("cur", cur), ("prev", prev)):
                for name, dims, mets, flt in reports:
                    j += 1
                    if progress:
                        progress(j, total, f"GA4: {name} ({'kỳ này' if k == 'cur' else 'kỳ trước'})")
                    ga[k][name] = g.ga4_report(sess, s, span[0], span[1], dims, mets, filters=flt,
                                               order_metric="sessions")
            data["ga4"] = ga
        except g.GoogleError as e:
            data["ga4"] = {"loi": str(e)}
    if progress:
        progress(total, total, "Xong")
    return data


def inspect_pages(cfg, paths=None, progress=None):
    """Kiểm tra index thật (URL Inspection) – mặc định các trang chính + trang cố ý noindex."""
    gc = gcfg(cfg)
    base = cfg["sites"]["live"]["base"].rstrip("/")
    if paths is None:
        paths = list(cfg["trang_chinh"])
        if gc["kiem_index"] == "sitemap":
            from . import store
            runs = [r for r in store.list_runs("live", limit=20) if r["mode"] == "full"]
            if runs:
                run = store.get_run(runs[0]["id"])
                paths += [urlparse(u).path for u in run["meta"].get("sitemap_urls") or []]
        paths += cfg["trang_co_y_noindex"]
        paths = list(dict.fromkeys(paths))
    s = g.settings()
    sess = g.session(s)
    results = []
    for i, p in enumerate(paths):
        if progress:
            progress(i, len(paths), f"Kiểm tra index: {p}")
        try:
            r = g.gsc_inspect(sess, s, base + p, lang="vi")
            if "coverage" in r:
                r["coverage"] = viet_hoa_coverage(r["coverage"])
        except g.GoogleError as e:
            msg_e = str(e)
            if any(k in msg_e for k in ("Search Console chưa cấp quyền", "Chưa kết nối Google", "Search Console API chưa được bật")):
                raise
            r = {"loi": msg_e}
        results.append({"path": p, **r})
    if progress:
        progress(len(paths), len(paths), "Xong")
    return {"base": base, "results": results}


# ---------------------------------------------------------------- tiện ích
def _path(url, base):
    u = (url or "").split("#")[0]
    return (u[len(base):] or "/") if u.startswith(base) else u


def _agg(rows, keyfn):
    """Gộp dòng theo khoá (vd. bỏ #fragment) – vị trí lấy trung bình theo lượt hiển thị."""
    out = {}
    for r in rows:
        k = keyfn(r)
        a = out.setdefault(k, {"clicks": 0, "impressions": 0, "_pos": 0.0})
        a["clicks"] += r["clicks"]
        a["impressions"] += r["impressions"]
        a["_pos"] += r["position"] * r["impressions"]
    for a in out.values():
        imp = a["impressions"]
        a["ctr"] = a["clicks"] / imp if imp else 0
        a["position"] = a.pop("_pos") / imp if imp else 0
    return out


def _pct(new, old):
    return (new - old) / old if old else None


def _fmt_pct(x):
    return "" if x is None else f"{x * 100:+.0f}%"


def _lang(path, cfg=None, run=None):
    from .phan_loai import ngon_ngu
    return ngon_ngu(path or "/", cfg=cfg, run=run)


def _date_published(rec):
    """Ngày đăng (YYYY-MM-DD) từ schema BlogPosting / Article / WebPage của trang, không có → None."""
    stack = list(rec.get("schema") or [])
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(node)
        elif isinstance(node, dict):
            if node.get("datePublished") and str(node.get("@type")) in ("BlogPosting", "Article", "NewsArticle"):
                return str(node["datePublished"])[:10]
            stack.extend(v for v in node.values() if isinstance(v, (list, dict)))
    return None


def totals(rows):
    if not rows:
        return {"clicks": 0, "impressions": 0, "ctr": 0, "position": 0}
    r = rows[0]
    return {k: r[k] for k in ("clicks", "impressions", "ctr", "position")}


# ---------------------------------------------------------------- phân tích
def analyze(data, cfg, crawl_run=None):
    """dữ liệu đã lấy → {tong, bang: {tên: list dict}, issues}. crawl_run = lần quét toàn bộ gần nhất (tuỳ chọn)."""
    gc = gcfg(cfg)
    base = data["base"]
    min_imp = gc["luot_hien_thi_toi_thieu"]
    _brx = (gc.get("tu_khoa_thuong_hieu") or "").strip()
    try:
        brand = re.compile(_brx, re.I) if _brx else re.compile(r"(?!x)x")
    except re.error:
        brand = re.compile(r"(?!x)x")
    main_pages = set(cfg["trang_chinh"])
    noindex_pages = set(cfg["trang_co_y_noindex"])
    old_urls = {r["tu"]: r["den"] for r in cfg["chuyen_huong_bat_buoc"]}
    issues = []

    def add(url, muc_do, nhom, ma, mo_ta, chi_tiet=""):
        issues.append({"url": url, "muc_do": muc_do, "nhom": nhom, "ma": ma, "mo_ta": mo_ta, "chi_tiet": chi_tiet})

    cur, prev = data["gsc"]["cur"], data["gsc"]["prev"]
    t_cur, t_prev = totals(cur.get("tong")), totals(prev.get("tong"))
    tong = {"cur": t_cur, "prev": t_prev, "co_ky_truoc": bool(t_prev["impressions"])}

    # --- trang
    p_cur = _agg(cur.get("trang", []), lambda r: _path(r["page"], base))
    p_prev = _agg(prev.get("trang", []), lambda r: _path(r["page"], base))
    pages = []
    for p in sorted(set(p_cur) | set(p_prev), key=lambda p: -p_cur.get(p, {}).get("clicks", 0)):
        a, b = p_cur.get(p, {}), p_prev.get(p, {})
        pages.append({"path": p, "clicks": a.get("clicks", 0), "clicks_truoc": b.get("clicks", 0),
                      "impressions": a.get("impressions", 0), "impressions_truoc": b.get("impressions", 0),
                      "ctr": a.get("ctr", 0), "position": a.get("position"), "position_truoc": b.get("position")})
    for r in pages:
        p = r["path"]
        c, c0 = r["clicks"], r["clicks_truoc"]
        if c0 >= 10 and c <= c0 * 0.7:
            nang = p in main_pages and c0 >= 20 and c <= c0 * 0.5
            add(p, LOI if nang else CANH_BAO, "Lưu lượng", "gsc-trang-giam",
                f"Lượt nhấp từ Google giảm {_fmt_pct(_pct(c, c0))} ({c0} → {c})",
                f"Hiển thị {r['impressions_truoc']} → {r['impressions']} · vị trí TB "
                f"{(r['position_truoc'] or 0):.1f} → {(r['position'] or 0):.1f}. "
                "Xem tab Từ khoá của trang này để biết từ khoá nào mất; đối chiếu mục So sánh 2 lần quét (title/meta/noindex có đổi không).")
        if p in old_urls and r["impressions"] > 0:
            add(p, THONG_TIN, "Index", "gsc-url-cu",
                f"URL cũ vẫn có {r['impressions']} lượt hiển thị (đã 301 → {old_urls[p]})",
                "Bình thường trong vài tuần sau khi đổi URL; Google sẽ thay bằng URL mới. Kéo dài > 2 tháng → kiểm tra 301.")
        if p in noindex_pages and r["impressions"] > 0:
            add(p, THONG_TIN, "Index", "gsc-noindex-hien",
                f"Trang cố ý noindex vẫn có {r['impressions']} lượt hiển thị",
                "Google chưa thu thập lại trang sau khi đặt noindex – sẽ tự rơi khỏi kết quả. Nếu kéo dài, xem phần Index.")

    # --- từ khoá × trang
    qp = defaultdict(dict)
    for r in cur.get("tu_khoa_trang", []):
        p = _path(r["page"], base)
        d = qp[r["query"]].setdefault(p, {"clicks": 0, "impressions": 0, "_pos": 0.0})
        d["clicks"] += r["clicks"]
        d["impressions"] += r["impressions"]
        d["_pos"] += r["position"] * r["impressions"]
    for q in qp.values():
        for d in q.values():
            d["position"] = d.pop("_pos") / d["impressions"] if d["impressions"] else 0

    q_cur = _agg(cur.get("tu_khoa", []), lambda r: r["query"])
    q_prev = _agg(prev.get("tu_khoa", []), lambda r: r["query"])
    keywords = []
    for q in sorted(set(q_cur) | set(q_prev), key=lambda q: -q_cur.get(q, {}).get("impressions", 0)):
        a, b = q_cur.get(q, {}), q_prev.get(q, {})
        top, td = max(qp.get(q, {}).items(), key=lambda kv: kv[1]["impressions"], default=(None, {}))
        keywords.append({"tu_khoa": q, "thuong_hieu": bool(brand.search(q)), "trang_chinh": top or "",
                         # vị trí của trang nhận nhiều hiển thị nhất (vị trí TB gộp bị các trang phụ xếp thấp kéo xuống)
                         "vi_tri_trang": td.get("position"), "hien_thi_trang": td.get("impressions", 0),
                         "clicks": a.get("clicks", 0), "clicks_truoc": b.get("clicks", 0),
                         "impressions": a.get("impressions", 0), "impressions_truoc": b.get("impressions", 0),
                         "ctr": a.get("ctr", 0), "position": a.get("position"), "position_truoc": b.get("position")})

    # Cơ hội: trang chính của từ khoá ở vị trí 8–20 → gần trang 1 (gom theo trang đích; bỏ từ khoá thương hiệu)
    def pos_of(k):
        return k["vi_tri_trang"] or k["position"]

    co_hoi = [k for k in keywords if not k["thuong_hieu"] and pos_of(k) and 8 <= pos_of(k) <= 20
              and (k["hien_thi_trang"] or k["impressions"]) >= min_imp]
    by_page = defaultdict(list)
    for k in co_hoi:
        by_page[k["trang_chinh"]].append(k)
    for p, ks in sorted(by_page.items(), key=lambda kv: -sum(k["impressions"] for k in kv[1])):
        ks.sort(key=lambda k: -k["impressions"])
        add(p or "(chưa rõ trang)", THONG_TIN, "Cơ hội", "gsc-co-hoi-top10",
            f"{len(ks)} từ khoá ở vị trí 8–20 – đẩy lên trang 1 ({sum(k['impressions'] for k in ks)} lượt hiển thị)",
            "\n".join(f"• {k['tu_khoa']} – vị trí {pos_of(k):.1f}, {k['hien_thi_trang'] or k['impressions']} hiển thị"
                      for k in ks[:10])
            + "\nViệc nên làm: bổ sung đoạn trả lời đúng ý từ khoá (H2 + đoạn ngắn), thêm link nội bộ từ bài liên quan "
              "về trang này với chữ neo gần từ khoá.")

    # CTR thấp: so lượt nhấp thực tế với lượt nhấp kỳ vọng theo vị trí (chỉ từ khoá trong top 10)
    ctr_rows = []
    for p in {p for q in qp.values() for p in q}:
        exp, act, imp, qs = 0.0, 0, 0, []
        for q, pages_q in qp.items():
            d = pages_q.get(p)
            # bỏ từ khoá thương hiệu: người tìm tên thương hiệu hay bấm thẳng trang chủ / trang đăng nhập (không tính CTR thấp ở đây)
            if not d or not d["position"] or d["position"] > 10.5 or brand.search(q):
                continue
            e = d["impressions"] * CTR_MONG_DOI[min(max(round(d["position"]), 1), 10)]
            exp += e
            act += d["clicks"]
            imp += d["impressions"]
            qs.append((q, d))
        if imp >= min_imp and exp >= 3 and act < exp * 0.5:
            qs.sort(key=lambda x: -x[1]["impressions"])
            ctr_rows.append({"path": p, "impressions": imp, "clicks": act, "ky_vong": round(exp, 1),
                             "tu_khoa": ", ".join(q for q, _ in qs[:5])})
            add(p, CANH_BAO, "CTR", "gsc-ctr-thap",
                f"CTR thấp: {act} lượt nhấp / {imp} hiển thị trong top 10 (vị trí này thường được ~{exp:.0f})",
                "\n".join(f"• {q} – vị trí {d['position']:.1f}, {d['impressions']} hiển thị, {d['clicks']} nhấp"
                          for q, d in qs[:8])
                + "\nViệc nên làm: viết lại meta description hấp dẫn hơn, nói rõ lợi ích / giá / dùng thử "
                  "(giữ nguyên title SEO). Kiểm tra trang có hiện đúng ảnh og và breadcrumb.")
    ctr_rows.sort(key=lambda r: -r["impressions"])

    # Dấu hiệu bị AI Overviews / Zero-click hút nhấp: từ khoá phi thương hiệu giữ vững Top 1–5 nhưng CTR sụt mạnh ≥ 35%
    from .ai_tao_sinh import phat_hien_nghi_zero_click

    zc_all = phat_hien_nghi_zero_click(keywords, min_imp=min_imp, has_compare=tong["co_ky_truoc"])
    zc_drops = [r for r in zc_all if r["loai_tin_hieu"] == "sut_ctr_giu_hang"]
    zc_by_page = defaultdict(list)
    for r in zc_drops:
        zc_by_page[r["trang"] or "(chưa rõ trang)"].append(r)
    for p_zc, r_list in sorted(zc_by_page.items(), key=lambda kv: -sum(x["mat_nhap_uoc_tinh"] for x in kv[1])):
        lost_sum = sum(x["mat_nhap_uoc_tinh"] for x in r_list)
        muc_zc = CANH_BAO if (p_zc in main_pages and lost_sum >= 10) else THONG_TIN
        add(
            p_zc,
            muc_zc,
            "AI & CTR",
            "gsc-nghi-ai-zero-click",
            f"{len(r_list)} từ khoá giữ Top 1–5 nhưng CTR sụt mạnh ≥ 35% (nghi do AI Overviews / Đoạn trích chiếm nhấp)",
            "\n".join(f"• \"{x['tu_khoa']}\" – {x['dau_hieu']}" for x in r_list[:8])
            + "\nViệc nên làm: xem tab AI tạo sinh để kiểm tra cấu trúc đoạn trích; bổ sung câu trả lời cô đọng 45–60 chữ "
              "kèm số liệu / bảng so sánh độc quyền để kéo người đọc bấm vào bài (giữ nguyên Title SEO).",
        )

    # Tranh từ khoá: ≥ 2 trang cùng ngôn ngữ (và không phải cặp hreflang đa vùng như en-us ↔ en-au) cùng nhận nhiều lượt hiển thị
    hl_alts = defaultdict(set)
    if crawl_run and isinstance(crawl_run.get("pages"), dict):
        for u_, r_ in crawl_run["pages"].items():
            p_src = r_.get("path") or _path(u_, base)
            for tgt_ in (r_.get("hreflang") or {}).values():
                if tgt_:
                    p_tgt = _path(tgt_, base)
                    if p_tgt != p_src:
                        hl_alts[p_src].add(p_tgt)
                        hl_alts[p_tgt].add(p_src)

    tranh = []
    for q, pages_q in qp.items():
        if brand.search(q):
            continue
        total_imp = sum(d["impressions"] for d in pages_q.values())
        if total_imp < min_imp:
            continue
        for lang in ("vi", "en"):
            big = sorted(((p, d) for p, d in pages_q.items()
                          if _lang(p, cfg, crawl_run) == lang and d["impressions"] >= max(0.15 * total_imp, 5)),
                         key=lambda x: -x[1]["impressions"])
            if len(big) >= 2:
                # Loại các trang chỉ là bản đối ứng hreflang (VD: en-us ↔ en-au) với trang đứng đầu
                p_lead = big[0][0]
                competing = [big[0]] + [(p, d) for p, d in big[1:] if p not in hl_alts.get(p_lead, ())]
                if len(competing) >= 2:
                    tranh.append({"tu_khoa": q, "hien_thi": total_imp,
                                  "trang": " | ".join(f"{p} (vị trí {d['position']:.1f}, {d['impressions']} hiển thị)"
                                                      for p, d in competing)})
                    add(competing[0][0], CANH_BAO, "Tranh từ khoá", "gsc-tranh-tu-khoa",
                        f"\"{q}\": {len(competing)} trang cùng tranh nhau",
                        "\n".join(f"• {p} – vị trí {d['position']:.1f}, {d['impressions']} hiển thị, {d['clicks']} nhấp"
                                  for p, d in competing)
                        + "\nViệc nên làm: chọn 1 trang chính cho từ khoá này; trang còn lại đổi trọng tâm "
                          "và đặt link về trang chính với chữ neo là từ khoá. Không tự gộp / đổi URL.")
    tranh.sort(key=lambda r: -r["hien_thi"])

    # Từ khoá tụt hạng / mất lượt nhấp
    for k in keywords:
        p0, p1 = k["position_truoc"], k["position"]
        if p0 and p0 <= 10 and k["impressions_truoc"] >= min_imp and (not p1 or p1 > p0 + 3):
            add(k["trang_chinh"] or "(nhiều trang)", CANH_BAO, "Thứ hạng", "gsc-tu-khoa-tut",
                f"Từ khoá \"{k['tu_khoa']}\" tụt từ vị trí {p0:.1f} → " + (f"{p1:.1f}" if p1 else "không còn hiển thị"),
                f"Nhấp {k['clicks_truoc']} → {k['clicks']} · hiển thị {k['impressions_truoc']} → {k['impressions']}.")

    # Đối chiếu lần quét: trang index được, trong sitemap nhưng chưa có lượt hiển thị nào
    if crawl_run:
        seen = set(p_cur) | set(p_prev)
        skip = re.compile(gc["bo_qua_chua_hien_thi"]) if gc.get("bo_qua_chua_hien_thi") else None
        new_urls = set(old_urls.values())          # URL mới thay URL cũ: Google còn đang chuyển
        # bài đăng trong 14 ngày cuối kỳ (hoặc sau kỳ) chưa kịp có lượt hiển thị → không báo
        recent_cut = str(date.fromisoformat(data["ky"][1]) - timedelta(days=14))
        for u, rec in crawl_run["pages"].items():
            p = rec.get("path") or _path(u, base)
            published = _date_published(rec)
            if (rec.get("status") == 200 and not rec.get("chuyen_huong") and not rec.get("noindex")
                    and rec.get("in_sitemap") and p not in seen and p not in new_urls
                    and not (skip and skip.search(p)) and not (published and published > recent_cut)):
                add(p, THONG_TIN, "Index", "gsc-chua-hien-thi",
                    "Trang có trong sitemap nhưng chưa có lượt hiển thị nào trên Google (2 kỳ)",
                    "Bài mới đăng: chờ thêm. Trang cũ: kiểm tra index (tab Index) và thêm link nội bộ tới trang.")

    # --- GA4
    ga = data.get("ga4") or {}
    ga_tables = {}
    has_prev_period = bool((data.get("ky_truoc") or ["", ""])[0])
    if ga and "loi" not in ga:
        ga_cur = ga.get("cur") or {}
        ga_prev = ga.get("prev") or {}
        trang_hv_cur = ga_cur.get("trang_hanh_vi") or {}
        lp = {r["landingPage"]: r for r in ga_cur.get("trang_dich_organic", [])}
        lp0 = {r["landingPage"]: r for r in ga_prev.get("trang_dich_organic", [])}

        # Gộp thông tin thời gian tương tác & tỷ lệ thoát cho trang đích từ Google
        mr_lp_org = {}
        for r in (ga_cur.get("trang_dich") or []):
            if r.get("b") == "Organic Search" and r.get("a"):
                mr_lp_org[r["a"]] = r
        ga_tables["organic"] = []
        for p, r in lp.items():
            mr_r = mr_lp_org.get(p) or {}
            hv_r = trang_hv_cur.get(p) or {}
            eng_r = float(r.get("engagementRate", 0) or 0.0)
            s_c = int(r["sessions"] or 0)
            ga_tables["organic"].append({
                "path": p,
                "sessions": s_c,
                "sessions_truoc": lp0.get(p, {}).get("sessions", 0) if has_prev_period else None,
                "users": int(mr_r.get("totalUsers") or r.get("totalUsers") or 0),
                "new_users": int(mr_r.get("newUsers") or 0),
                "engagement": eng_r,
                "bounce_rate": max(0.0, 1.0 - eng_r) if s_c else 0.0,
                "avg_sec": float(mr_r.get("avgEngagementSec") or hv_r.get("avgEngagementSec") or 0.0),
                "key_events": float(r.get("keyEvents", 0) or 0.0),
                "events": int(mr_r.get("eventCount") or 0),
            })
        for r in ga_tables["organic"]:
            if r["sessions"] >= 20 and r["engagement"] < 0.4 and r["path"] not in ("(not set)",):
                add(r["path"], THONG_TIN, "Hành vi (GA4)", "ga4-tuong-tac-thap",
                    f"Khách từ Google ít tương tác: {r['engagement'] * 100:.0f}% phiên có tương tác "
                    f"(tỷ lệ thoát {r['bounce_rate'] * 100:.0f}%, {r['sessions']} phiên)",
                    "Đầu trang có trả lời đúng ý từ khoá không? Xem tab Từ khoá của trang này trong Search Console.")

        # Bảng Trang đích tổng hợp (mọi kênh) kèm tỷ lệ thoát, thời gian TB, người dùng mới & sự kiện
        lp_all_cur = defaultdict(lambda: [0, 0, 0, 0, 0.0, 0, 0.0])
        lp_all_prev = defaultdict(int)
        if ga_cur.get("trang_dich"):
            for r in ga_cur["trang_dich"]:
                p_lp = r.get("a") or "(not set)"
                x = lp_all_cur[p_lp]
                x[0] += r.get("sessions", 0) or 0
                x[1] += r.get("totalUsers", 0) or 0
                x[2] += r.get("newUsers", 0) or 0
                x[3] += r.get("engagedSessions", 0) or 0
                x[4] += r.get("keyEvents", 0.0) or 0.0
                x[5] += r.get("eventCount", 0) or 0
                x[6] += r.get("engagementSec", 0.0) or 0.0
            for r in (ga_prev.get("trang_dich") or []):
                lp_all_prev[r.get("a") or "(not set)"] += r.get("sessions", 0) or 0
        else:
            for p_lp, hv in trang_hv_cur.items():
                cta_p = (ga_cur.get("cta_trang") or {}).get(p_lp) or {}
                lp_all_cur[p_lp] = [
                    hv["sessions"], hv["totalUsers"], 0, hv["engagedSessions"],
                    float(cta_p.get("key_events", 0.0) or 0.0), 0, hv["engagementSec"],
                ]
            for p_lp, hv0 in (ga_prev.get("trang_hanh_vi") or {}).items():
                lp_all_prev[p_lp] = hv0["sessions"]
        ga_tables["trang_dich_all"] = []
        for p_lp, x in sorted(lp_all_cur.items(), key=lambda kv: -kv[1][0]):
            s_c, u_c, nu_c, e_c, ke_c, ev_c, sec_c = x
            er_c = e_c / s_c if s_c else 0.0
            ga_tables["trang_dich_all"].append({
                "path": p_lp,
                "sessions": s_c,
                "sessions_truoc": lp_all_prev.get(p_lp, 0) if has_prev_period else None,
                "users": u_c,
                "new_users": nu_c,
                "engagement": er_c,
                "bounce_rate": max(0.0, 1.0 - er_c) if s_c else 0.0,
                "avg_sec": sec_c / s_c if s_c else 0.0,
                "key_events": ke_c,
                "events": ev_c,
            })

        # AI tạo sinh (giữ tương thích bảng cũ `ai` + tính tổng số URL được AI trích dẫn)
        ai_src = defaultdict(lambda: {"sessions": 0, "users": 0, "engaged": 0, "key_events": 0.0, "trang": defaultdict(int)})
        ai_cited_cur = set()
        ai_cited_prev = set()
        for r in ga_cur.get("ai", []):
            a = ai_src[r["sessionSource"]]
            a["sessions"] += r["sessions"]
            a["users"] += r.get("totalUsers", 0) or 0
            a["engaged"] += r.get("engagedSessions", 0) or 0
            a["key_events"] += r.get("keyEvents", 0)
            lp_ai = (r.get("landingPage") or "").strip()
            a["trang"][lp_ai] += r["sessions"]
            if lp_ai and lp_ai != "(not set)":
                ai_cited_cur.add(lp_ai.split("?")[0].split("#")[0].rstrip("/") or "/")
        for r in ga_prev.get("ai", []):
            lp_ai0 = (r.get("landingPage") or "").strip()
            if lp_ai0 and lp_ai0 != "(not set)":
                ai_cited_prev.add(lp_ai0.split("?")[0].split("#")[0].rstrip("/") or "/")
        ga_tables["ai"] = [{"nguon": s, "sessions": a["sessions"], "users": a["users"], "key_events": a["key_events"],
                            "trang": ", ".join(f"{p} ({n})" for p, n in sorted(a["trang"].items(), key=lambda x: -x[1])[:5])}
                           for s, a in sorted(ai_src.items(), key=lambda x: -x[1]["sessions"])]
        ga_tables["ai_truoc"] = sum(r["sessions"] for r in ga_prev.get("ai", []))
        ga_tables["kenh"] = ga_cur.get("kenh", [])
        ga_tables["kenh_truoc"] = {r["sessionDefaultChannelGroup"]: r for r in ga_prev.get("kenh", [])}
        ga_tables["has_prev"] = has_prev_period
        ga_tables["co_mo_rong"] = bool(ga_cur.get("co_mo_rong"))

        # Thu nạp lưu lượng (Traffic Acquisition) – ưu tiên ga4_mo_rong (đủ thời gian TB, người dùng mới, tổng sự kiện)
        tn_ll_prev = {r["a"]: r for r in (ga_prev.get("thu_nap_luu_luong") or [])}
        if ga_cur.get("thu_nap_luu_luong"):
            ga_tables["thu_nap_luu_luong"] = [
                {
                    "kenh": r["a"],
                    "sessions": r["sessions"],
                    "sessions_truoc": tn_ll_prev.get(r["a"], {}).get("sessions", 0) if has_prev_period else None,
                    "users": r["totalUsers"],
                    "new_users": r["newUsers"],
                    "engaged": r["engagedSessions"],
                    "engagement_rate": r["engagementRate"],
                    "bounce_rate": r["bounceRate"],
                    "avg_sec": r["avgEngagementSec"],
                    "key_events": r["keyEvents"],
                    "events": r["eventCount"],
                }
                for r in ga_cur["thu_nap_luu_luong"]
            ]
        else:
            ga_tables["thu_nap_luu_luong"] = [
                {
                    "kenh": r["sessionDefaultChannelGroup"],
                    "sessions": r["sessions"],
                    "sessions_truoc": ga_tables["kenh_truoc"].get(r["sessionDefaultChannelGroup"], {}).get("sessions", 0) if has_prev_period else None,
                    "users": r["totalUsers"],
                    "new_users": 0,
                    "engaged": r["engagedSessions"],
                    "engagement_rate": r.get("engagementRate", 0.0),
                    "bounce_rate": r.get("bounceRate", max(0.0, 1.0 - r.get("engagementRate", 0.0)) if r["sessions"] else 0.0),
                    "avg_sec": 0.0,
                    "key_events": r["keyEvents"],
                    "events": 0,
                }
                for r in ga_tables["kenh"]
            ]

        # Thu nạp người dùng mới (User Acquisition – firstUserDefaultChannelGroup)
        tn_nd_prev = {r["a"]: r for r in (ga_prev.get("thu_nap_nguoi_dung") or [])}
        ga_tables["thu_nap_nguoi_dung"] = [
            {
                "kenh": r["a"],
                "new_users": r["newUsers"],
                "new_users_truoc": tn_nd_prev.get(r["a"], {}).get("newUsers", 0) if has_prev_period else None,
                "users": r["totalUsers"],
                "sessions": r["sessions"],
                "engagement_rate": r["engagementRate"],
                "bounce_rate": r["bounceRate"],
                "avg_sec": r["avgEngagementSec"],
                "key_events": r["keyEvents"],
                "events": r["eventCount"],
            }
            for r in (ga_cur.get("thu_nap_nguoi_dung") or [])
        ]

        # Chi tiết Nguồn / Phương tiện (Source / Medium)
        sm_prev = {r["a"]: r for r in (ga_prev.get("nguon_phuong_tien") or [])}
        ga_tables["nguon_phuong_tien"] = [
            {
                "nguon_pt": r["a"],
                "sessions": r["sessions"],
                "sessions_truoc": sm_prev.get(r["a"], {}).get("sessions", 0) if has_prev_period else None,
                "users": r["totalUsers"],
                "new_users": r["newUsers"],
                "engagement_rate": r["engagementRate"],
                "bounce_rate": r["bounceRate"],
                "avg_sec": r["avgEngagementSec"],
                "key_events": r["keyEvents"],
                "events": r["eventCount"],
            }
            for r in (ga_cur.get("nguon_phuong_tien") or [])
        ]

        # Sự kiện & Sự kiện quan trọng (All Events & Key Events)
        sk_chinh_set = set(gc.get("su_kien_chinh_list") or [])
        ev_prev = {r["a"]: r for r in (ga_prev.get("su_kien") or [])}
        if ga_cur.get("su_kien"):
            ga_tables["su_kien"] = [
                {
                    "ten_su_kien": r["a"],
                    "la_quan_trong": bool(r["keyEvents"] > 0 or r["a"] in sk_chinh_set),
                    "event_count": r["eventCount"],
                    "event_count_truoc": ev_prev.get(r["a"], {}).get("eventCount", 0) if has_prev_period else None,
                    "key_events": r["keyEvents"],
                    "key_events_truoc": ev_prev.get(r["a"], {}).get("keyEvents", 0.0) if has_prev_period else None,
                    "users": r["totalUsers"],
                }
                for r in ga_cur["su_kien"]
            ]
        else:
            cta_ev_prev = ga_prev.get("cta_ev_ten") or {}
            ga_tables["su_kien"] = [
                {
                    "ten_su_kien": ev_name,
                    "la_quan_trong": True,
                    "event_count": info["eventCount"],
                    "event_count_truoc": cta_ev_prev.get(ev_name, {}).get("eventCount", 0) if has_prev_period else None,
                    "key_events": float(info["eventCount"]),
                    "key_events_truoc": float(cta_ev_prev.get(ev_name, {}).get("eventCount", 0)) if has_prev_period else None,
                    "users": info["users"],
                }
                for ev_name, info in sorted((ga_cur.get("cta_ev_ten") or {}).items(), key=lambda kv: -kv[1]["eventCount"])
            ]

        # Trang diễn ra Sự kiện quan trọng (cta_trang × cta_ev_trang × trang_hanh_vi)
        cta_prev_p = ga_prev.get("cta_trang") or {}
        cta_ev_p_map = ga_cur.get("cta_ev_trang") or {}
        ga_tables["su_kien_trang"] = []
        for p_cta, c_info in sorted((ga_cur.get("cta_trang") or {}).items(), key=lambda kv: -kv[1]["key_events"]):
            hv_p = trang_hv_cur.get(p_cta) or {}
            s_p = hv_p.get("sessions", 0)
            ev_breakdown = {
                k: v for k, v in (cta_ev_p_map.get(p_cta) or {}).items()
                if k in set(gc.get("su_kien_chinh_list") or ["cta_click"])
            }
            detail_ev = ", ".join(f"{k}: {v}" for k, v in sorted(ev_breakdown.items(), key=lambda x: -x[1]))
            ga_tables["su_kien_trang"].append({
                "path": p_cta,
                "key_events": c_info["key_events"],
                "key_events_truoc": cta_prev_p.get(p_cta, {}).get("key_events", 0.0) if has_prev_period else None,
                "users": c_info["users"],
                "sessions": s_p,
                "ty_le_bam": (c_info["key_events"] / s_p) if s_p else None,
                "chi_tiet": detail_ev,
            })

        # Tổng hợp các chỉ số cốt lõi GA4 toàn site đưa lên Thanh xem nhanh
        t_ga_cur = ga_cur.get("tong") or {}
        t_ga_prev = ga_prev.get("tong") or {}
        org = lambda rows: next((r["sessions"] for r in rows if r["sessionDefaultChannelGroup"] == "Organic Search"), 0)
        tong["organic"] = org(ga_cur.get("kenh", []))
        tong["organic_truoc"] = org(ga_prev.get("kenh", []))
        tong["ai"] = sum(r["sessions"] for r in ga_tables["ai"])
        tong["ai_truoc"] = ga_tables["ai_truoc"]
        tong["ai_users"] = sum(r.get("users", 0) for r in ga_tables["ai"])
        tong["ai_key_events"] = sum(r.get("key_events", 0.0) for r in ga_tables["ai"])
        tong["ai_urls"] = len(ai_cited_cur)
        tong["ai_urls_truoc"] = len(ai_cited_prev) if has_prev_period else None
        tong["ai_nguon_so"] = len(ga_tables["ai"])

        s_tot_cur = int(t_ga_cur.get("sessions") or sum(r["sessions"] for r in ga_tables["kenh"]))
        s_tot_prev = int(t_ga_prev.get("sessions") or sum(r["sessions"] for r in ga_prev.get("kenh", [])))
        u_tot_cur = int(t_ga_cur.get("totalUsers") or sum(r["totalUsers"] for r in ga_tables["kenh"]))
        u_tot_prev = int(t_ga_prev.get("totalUsers") or sum(r["totalUsers"] for r in ga_prev.get("kenh", [])))
        ke_tot_cur = float(t_ga_cur.get("keyEvents") if t_ga_cur.get("keyEvents") is not None else sum(r["keyEvents"] for r in ga_tables["kenh"]))
        ke_tot_prev = float(t_ga_prev.get("keyEvents") if t_ga_prev.get("keyEvents") is not None else sum(r["keyEvents"] for r in ga_prev.get("kenh", [])))
        ev_tot_cur = int(t_ga_cur.get("eventCount") or sum(r["event_count"] for r in ga_tables["su_kien"]))
        ev_tot_prev = int(t_ga_prev.get("eventCount") or 0)
        eng_tot_cur = float(t_ga_cur.get("engagementRate") if t_ga_cur.get("engagementRate") is not None else 0.0)
        eng_tot_prev = float(t_ga_prev.get("engagementRate") if t_ga_prev.get("engagementRate") is not None else 0.0)

        tong.update(
            ga4_co_mo_rong=bool(ga_cur.get("co_mo_rong")),
            co_ky_truoc_ga4=bool(has_prev_period and s_tot_prev > 0),
            ga4_sessions=s_tot_cur,
            ga4_sessions_truoc=s_tot_prev,
            ga4_users=u_tot_cur,
            ga4_users_truoc=u_tot_prev,
            ga4_new_users=int(t_ga_cur.get("newUsers") or 0),
            ga4_new_users_truoc=int(t_ga_prev.get("newUsers") or 0),
            ga4_key_events=ke_tot_cur,
            ga4_key_events_truoc=ke_tot_prev,
            ga4_events=ev_tot_cur,
            ga4_events_truoc=ev_tot_prev,
            ga4_engagement_rate=eng_tot_cur,
            ga4_engagement_rate_truoc=eng_tot_prev,
            ga4_bounce_rate=float(t_ga_cur.get("bounceRate") if t_ga_cur.get("bounceRate") is not None else (max(0.0, 1.0 - eng_tot_cur) if s_tot_cur else 0.0)),
            ga4_bounce_rate_truoc=float(t_ga_prev.get("bounceRate") if t_ga_prev.get("bounceRate") is not None else (max(0.0, 1.0 - eng_tot_prev) if s_tot_prev else 0.0)),
            ga4_avg_sec=float(t_ga_cur.get("avgEngagementSec") or 0.0),
            ga4_avg_sec_truoc=float(t_ga_prev.get("avgEngagementSec") or 0.0),
            ga4_views=int(t_ga_cur.get("pageViews") or 0),
            ga4_views_truoc=int(t_ga_prev.get("pageViews") or 0),
        )

    return {"tong": tong, "pages": pages, "keywords": keywords, "co_hoi": co_hoi, "ctr_thap": ctr_rows,
            "tranh": tranh, "ga4": ga_tables, "ga4_loi": ga.get("loi") if ga else None, "issues": sort_issues(issues)}


def sort_issues(issues):
    order = {LOI: 0, CANH_BAO: 1, THONG_TIN: 2}
    return sorted(issues, key=lambda i: (order[i["muc_do"]], i["nhom"], i["url"]))


def page_queries(data, path):
    """Từ khoá của một trang (kỳ hiện tại) → {từ khoá: {clicks, impressions, position}}."""
    rows = [r for r in data["gsc"]["cur"].get("tu_khoa_trang", []) if _path(r["page"], data["base"]) == path]
    return _agg(rows, lambda r: r["query"])


def index_issues(run, cfg):
    """Kết quả URL Inspection → vấn đề."""
    main_pages = set(cfg["trang_chinh"])
    noindex_pages = set(cfg["trang_co_y_noindex"])
    out = []

    def add(url, muc_do, ma, mo_ta, chi_tiet=""):
        out.append({"url": url, "muc_do": muc_do, "nhom": "Index (Google)", "ma": ma, "mo_ta": mo_ta,
                    "chi_tiet": chi_tiet})

    base = run["base"]
    for r in run["results"]:
        p = r["path"]
        if "loi" in r:
            add(p, CANH_BAO, "idx-loi", "Không kiểm tra được", r["loi"])
            continue
        detail = f"Google: {viet_hoa_coverage(r.get('coverage'))}" + (f"\nLần thu thập gần nhất: {r['last_crawl'][:10]}"
                                                                      if r.get("last_crawl") else "")
        if p in noindex_pages:
            if r.get("verdict") == "PASS":
                add(p, LOI, "idx-noindex-lai-index", "Trang cố ý noindex lại ĐANG được index", detail)
            continue
        if r.get("robots") == "DISALLOWED":
            add(p, LOI, "idx-robots", "robots.txt chặn Google thu thập trang này", detail)
        if r.get("verdict") != "PASS":
            add(p, LOI if p in main_pages else CANH_BAO, "idx-chua-index", "Chưa được Google index",
                detail + "\nViệc nên làm: Search Console → Kiểm tra URL → Yêu cầu lập chỉ mục; thêm link nội bộ tới trang.")
        gcan, ucan = r.get("google_canonical"), r.get("user_canonical")
        if gcan and ucan and gcan.rstrip("/") != ucan.rstrip("/"):
            add(p, CANH_BAO, "idx-canonical", "Google chọn canonical khác trang khai báo",
                f"Trang khai báo: {_path(ucan, base)}\nGoogle chọn: {_path(gcan, base)}")
        if r.get("last_crawl"):
            try:
                age = (datetime.now().astimezone() - datetime.fromisoformat(r["last_crawl"].replace("Z", "+00:00"))).days
            except ValueError:
                age = 0
            if age > 60:
                add(p, THONG_TIN, "idx-lau-chua-thu-thap", f"Google chưa thu thập lại {age} ngày", detail)
    return out
