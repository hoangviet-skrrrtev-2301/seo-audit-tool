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
    r"khác nhau|quy trình|kinh nghiệm|mẹo|lưu ý|có nên|ở đâu|bảng giá|chi phí|"
    r"how|what|why|when|where|which|who|best|vs|versus|compare|comparison|guide|tutorial|step by step|difference|pricing|cost)\b|\?)",
    re.I,
)

_TABLE_QUERY_RX = re.compile(
    r"\b(so sánh|khác nhau|bảng giá|chi phí|tốt nhất|vs|versus|compare|comparison|pricing|cost|best|difference)\b",
    re.I,
)
_LIST_QUERY_RX = re.compile(
    r"\b(cách|hướng dẫn|quy trình|các bước|kinh nghiệm|mẹo|lưu ý|how|guide|tutorial|steps|step by step|tips)\b",
    re.I,
)
_CTR_TOP_BENCHMARK = {1: 0.28, 2: 0.15, 3: 0.10, 4: 0.07, 5: 0.05}
_STOP_KW_TOKENS = {
    "và", "của", "cho", "các", "với", "một", "những", "là", "gì", "có", "được", "trong", "khi", "này",
    "để", "từ", "theo", "bằng", "như", "thế", "nào", "cách", "hướng", "dẫn", "tại", "sao", "vì", "nên",
    "so", "sánh", "tốt", "nhất", "khác", "nhau", "bao", "nhiêu",
    "the", "and", "for", "with", "how", "what", "why", "when", "where", "which", "who", "best", "guide", "to", "in", "of",
    "compare", "comparison", "versus",
}


def phat_hien_nghi_zero_click(keywords: list[dict], min_imp: int = 20, has_compare: bool = True) -> list[dict]:
    """Phát hiện các từ khoá phi thương hiệu đứng vững Top 1–5 nhưng sụt CTR mạnh ≥ 35% (hoặc Top 1–3 hiển thị lớn mà CTR cực thấp),
    dấu hiệu điển hình khi Google bật hộp AI Overviews / Featured Snippet chiếm nhấp trực tiếp trên trang kết quả."""
    out = []
    min_i = max(int(min_imp or 20), 10)
    for k in keywords or []:
        q = (k.get("tu_khoa") or "").strip()
        if not q or k.get("thuong_hieu"):
            continue
        pos_cur = k.get("vi_tri_trang") or k.get("position")
        imp_cur = int(k.get("impressions") or 0)
        clk_cur = int(k.get("clicks") or 0)
        if not pos_cur or pos_cur > 5.5 or imp_cur < min_i:
            continue
        ctr_cur = clk_cur / imp_cur if imp_cur else 0.0
        imp_prev = int(k.get("impressions_truoc") or 0)
        clk_prev = int(k.get("clicks_truoc") or 0)
        pos_prev = k.get("position_truoc")
        ctr_prev = (clk_prev / imp_prev) if imp_prev > 0 else None

        loai_tin_hieu = ""
        ly_do = ""
        chenh_ctr_pct = None
        mat_nhap_uoc_tinh = 0

        if (
            has_compare
            and imp_prev >= min_i
            and pos_prev
            and pos_prev <= 6.5
            and (pos_cur - pos_prev) <= 1.0
            and imp_cur >= imp_prev * 0.8
            and ctr_prev is not None
            and ctr_prev >= 0.04
            and ctr_cur <= ctr_prev * 0.65
            and (ctr_prev - ctr_cur) >= 0.03
        ):
            loai_tin_hieu = "sut_ctr_giu_hang"
            chenh_ctr_pct = (ctr_cur - ctr_prev) / ctr_prev * 100.0
            mat_nhap_uoc_tinh = max(1, int(round(imp_cur * (ctr_prev - ctr_cur))))
            ly_do = (
                f"Giữ Top {pos_cur:.1f} (kỳ trước {pos_prev:.1f}, hiển thị {imp_prev:,} → {imp_cur:,}) "
                f"nhưng CTR sụt {chenh_ctr_pct:.0f}% ({ctr_prev * 100:.1f}% → {ctr_cur * 100:.1f}%)"
            )
        elif pos_cur <= 3.5 and imp_cur >= max(min_i * 2, 40):
            exp_ctr = _CTR_TOP_BENCHMARK.get(min(max(round(pos_cur), 1), 5), 0.10)
            if ctr_cur < exp_ctr * 0.25:
                loai_tin_hieu = "ctr_rat_thap_top3"
                mat_nhap_uoc_tinh = max(1, int(round(imp_cur * (exp_ctr * 0.5 - ctr_cur))))
                ly_do = (
                    f"Đứng Top {pos_cur:.1f} với {imp_cur:,} hiển thị nhưng CTR chỉ {ctr_cur * 100:.1f}% "
                    f"(thấp hơn nhiều mức ~{exp_ctr * 100:.0f}% thường gặp ở Top 1–3)"
                )

        if loai_tin_hieu:
            out.append({
                "tu_khoa": q,
                "trang": k.get("trang_chinh") or "",
                "loai_tin_hieu": loai_tin_hieu,
                "position": pos_cur,
                "position_truoc": pos_prev if has_compare else None,
                "impressions": imp_cur,
                "impressions_truoc": imp_prev if has_compare else None,
                "clicks": clk_cur,
                "clicks_truoc": clk_prev if has_compare else None,
                "ctr": ctr_cur,
                "ctr_truoc": ctr_prev if has_compare else None,
                "chenh_ctr_pct": chenh_ctr_pct,
                "mat_nhap_uoc_tinh": mat_nhap_uoc_tinh,
                "dau_hieu": ly_do,
                "hanh_dong": (
                    "Kiểm tra từ khoá trên Google xem hộp AI Overviews / Featured Snippet đang trích trang nào; "
                    "bổ sung câu trả lời cô đọng 45–60 chữ + điểm khác biệt / số liệu độc quyền để kéo người đọc bấm vào bài (giữ nguyên Title SEO)."
                ),
            })

    out.sort(key=lambda r: (0 if r["loai_tin_hieu"] == "sut_ctr_giu_hang" else 1, -r["mat_nhap_uoc_tinh"], -r["impressions"]))
    return out


def _trich_cau_truc_trang(rec: dict | None, src_item: dict | None = None) -> dict:
    """Đọc các chỉ số cấu trúc phục vụ Featured Snippet / AI Overviews từ `rec` (hoặc fallback bóc từ `page_sources.html`)."""
    if not rec:
        return {"da_quet": False, "mo_bai_tu": 0, "h2_count": 0, "h2_texts": [], "list_count": 0, "table_count": 0}
    mo_bai_tu = len((rec.get("mo_bai") or "").split())
    h2_count = int(rec.get("h2_count") or 0)
    h2_texts = rec.get("h2_texts")
    list_count = rec.get("list_count")
    table_count = rec.get("table_count")
    if h2_texts is None or list_count is None or table_count is None:
        html_raw = (src_item or {}).get("html") or rec.get("_html") or ""
        if html_raw:
            try:
                from bs4 import BeautifulSoup

                soup = BeautifulSoup(html_raw, "lxml")
                body = soup.body or soup
                main = soup.find("main") or soup.find("article") or body
                if h2_texts is None:
                    h2_texts = []
                    for h_el in main.find_all(["h2", "h3"]):
                        if h_el.find_parent(["nav", "aside", "header", "footer"]):
                            continue
                        ht = re.sub(r"\s+", " ", h_el.get_text(" ", strip=True)).strip()
                        if ht and ht not in h2_texts and len(h2_texts) < 15:
                            h2_texts.append(ht[:140])
                if list_count is None:
                    list_count = sum(1 for ul in main.find_all(["ul", "ol"]) if not ul.find_parent(["nav", "aside", "header", "footer"]))
                if table_count is None:
                    table_count = sum(1 for tb in main.find_all("table") if not tb.find_parent(["nav", "aside", "header", "footer"]))
            except Exception:  # noqa: BLE001
                pass
    return {
        "da_quet": True,
        "mo_bai_tu": mo_bai_tu,
        "h2_count": h2_count,
        "h2_texts": list(h2_texts or []),
        "list_count": int(list_count or 0),
        "table_count": int(table_count or 0),
    }


def cham_do_san_sang_doan_trich(query: str, struct_info: dict) -> dict:
    """Chấm điểm (0–4) độ sẵn sàng chiếm Featured Snippet / AI Overviews của trang đích đối với `query`."""
    if not struct_info.get("da_quet"):
        return {
            "diem": None,
            "nhan_diem": "Chưa quét HTML",
            "chi_tiet_cau_truc": "Chưa có dữ liệu HTML của URL này trong bản quét",
            "goi_y": "Quét lại URL này để kiểm tra cấu trúc mở bài, H2, danh sách & bảng",
        }
    q_tokens = [w for w in re.findall(r"\w+", (query or "").lower()) if len(w) > 2 and w not in _STOP_KW_TOKENS]
    h2_all_lower = " | ".join(struct_info.get("h2_texts") or []).lower()

    co_mo_bai = struct_info["mo_bai_tu"] >= 35
    if struct_info.get("h2_texts"):
        matched_toks = sum(1 for w in q_tokens if w in h2_all_lower)
        need_toks = max(1, min(3, (len(q_tokens) + 1) // 2)) if q_tokens else 1
        co_h2_khop = ("?" in h2_all_lower) or (matched_toks >= need_toks)
    else:
        co_h2_khop = struct_info["h2_count"] >= 2

    co_list = struct_info["list_count"] >= 1
    need_table = bool(_TABLE_QUERY_RX.search(query or ""))
    need_list = bool(_LIST_QUERY_RX.search(query or ""))
    co_table_or_deep = (struct_info["table_count"] >= 1) if need_table else (
        struct_info["table_count"] >= 1 or struct_info["h2_count"] >= 3
    )

    diem = int(co_mo_bai) + int(co_h2_khop) + int(co_list) + int(co_table_or_deep)
    parts_ct = [
        f"{'✅' if co_mo_bai else '🔴'} Mở bài ({struct_info['mo_bai_tu']} từ)",
        f"{'✅' if co_h2_khop else '🟡'} H2 khớp ý hỏi ({struct_info['h2_count']} H2)",
        f"{'✅' if co_list else '🟡'} Danh sách ({struct_info['list_count']} ul/ol)",
        f"{'✅' if struct_info['table_count'] >= 1 else ('🔴' if need_table else '⚪')} Bảng ({struct_info['table_count']} table)",
    ]
    tips = []
    if not co_mo_bai:
        tips.append("viết đoạn mở đầu 45–60 chữ trả lời trực tiếp câu hỏi")
    if not co_h2_khop:
        tips.append("đặt 1 thẻ H2/H3 sát câu hỏi truy vấn kèm câu trả lời gọn ngay bên dưới")
    if not co_list:
        tips.append("thêm danh sách các bước / ý chính (`<ul>`/`<ol>`)" if need_list else "gom ý chính thành danh sách gạch đầu dòng (`<ul>`)")
    if need_table and struct_info["table_count"] == 0:
        tips.append("bổ sung bảng `<table>` so sánh / bảng tóm tắt thông số")
    elif not co_table_or_deep and not tips:
        tips.append("chia rõ các mục H2 hoặc thêm bảng tóm tắt nhanh")

    goi_y = (
        "Nên bổ sung: " + "; ".join(tips) + " (giữ nguyên Title SEO)."
        if tips
        else "✅ Cấu trúc HTML đã rất tốt (4/4) để Google & AI cắt đoạn trích – kiểm tra thực tế và lưu vào Sổ trích dẫn."
    )
    return {
        "diem": diem,
        "nhan_diem": f"{diem}/4",
        "chi_tiet_cau_truc": " · ".join(parts_ct),
        "goi_y": goi_y,
    }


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

    # 4. Chẩn đoán gián tiếp Google AI Overviews / Featured Snippet:
    #    (a) Từ khoá Top 1–5 giữ hạng nhưng sụt CTR mạnh nghi bị AI Overviews / Zero-click chiếm nhấp
    #    (b) Cơ hội tối ưu chiếm Đoạn trích nổi bật (Featured Snippet & AI Overviews) trên Top 1–10 (đối chiếu HTML trang đích)
    min_imp_cfg = int((((cfg or {}).get("google") or {}).get("luot_hien_thi_toi_thieu", 20)) or 20)
    nghi_zc = phat_hien_nghi_zero_click(an.get("keywords") or [], min_imp=min_imp_cfg, has_compare=has_compare)

    crawl_sources = {}
    if crawl_run and crawl_run.get("id"):
        need_src_fallback = any(
            "h2_texts" not in r or "list_count" not in r or "table_count" not in r
            for r in (crawl_run.get("pages") or {}).values()
            if r.get("status") == 200
        )
        if need_src_fallback:
            try:
                crawl_sources = store.get_page_sources(crawl_run["id"])
            except Exception:  # noqa: BLE001
                crawl_sources = {}

    struct_cache = {}

    def _get_struct(p_path: str) -> dict:
        if p_path in struct_cache:
            return struct_cache[p_path]
        rec_p = page_recs.get(p_path)
        u_full = rec_p.get("url") if rec_p else ""
        st_info = _trich_cau_truc_trang(rec_p, crawl_sources.get(u_full))
        struct_cache[p_path] = st_info
        return st_info

    cited_set = set(real_cited_urls)
    conv_rows = []
    snippet_opps = []
    for k in (an.get("keywords") or []):
        q = (k.get("tu_khoa") or "").strip()
        if not q or k.get("thuong_hieu"):
            continue
        w_cnt = len(q.split())
        pos_k = k.get("vi_tri_trang") or k.get("position")
        imp_k = int(k.get("impressions") or 0)
        is_conv = (w_cnt >= 5) or bool(_CONVERSATIONAL_RX.search(q))
        if not is_conv:
            continue
        p_target = k.get("trang_chinh") or ""
        st_inf = _get_struct(p_target) if p_target else {"da_quet": False}
        cham_sn = cham_do_san_sang_doan_trich(q, st_inf)
        row_item = {
            "tu_khoa": q,
            "trang": p_target,
            "clicks": int(k.get("clicks", 0) or 0),
            "impressions": imp_k,
            "ctr": float(k.get("ctr", 0.0) or 0.0),
            "position": pos_k,
            "da_co_ai": p_target in cited_set,
            "diem_cau_truc": cham_sn["diem"],
            "nhan_cau_truc": cham_sn["nhan_diem"],
            "chi_tiet_cau_truc": cham_sn["chi_tiet_cau_truc"],
            "goi_y_toi_uu": cham_sn["goi_y"],
        }
        conv_rows.append(row_item)
        if pos_k and pos_k <= 10.5 and imp_k >= max(5, min_imp_cfg // 2):
            snippet_opps.append(row_item)

    conv_rows.sort(key=lambda x: (-int(x["da_co_ai"]), -(x["impressions"] or 0)))
    snippet_opps.sort(key=lambda x: (x["diem_cau_truc"] if x["diem_cau_truc"] is not None else 9, -(x["impressions"] or 0)))
    tong_ai["so_nghi_zero_click"] = len(nghi_zc)
    tong_ai["so_co_hoi_doan_trich"] = len(snippet_opps)

    return {
        "tong": tong_ai,
        "url_trich_dan": url_rows,
        "nen_tang": plat_rows,
        "nghi_zero_click": nghi_zc[:100],
        "co_hoi_doan_trich": snippet_opps[:100],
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
