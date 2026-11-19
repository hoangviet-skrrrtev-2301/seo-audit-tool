"""Kiểm toán & Tối ưu GEO (Generative Engine Optimization – Tối ưu hiển thị trên Công cụ AI) độc lập.

Phân tích toàn diện khả năng website được các công cụ AI (ChatGPT Search, Perplexity, Google AI Overviews / Gemini,
Claude, Microsoft Copilot, DeepSeek, Grok…) thu thập, hiểu thực thể và trích dẫn nguồn trực tiếp:
  1. Theo dõi lưu lượng truy cập từ các công cụ AI (GA4) theo nguồn & trang đích, đối chiếu với Search Console.
  2. Kiểm toán 8 hạng mục GEO cấp Website (file /llms.txt, quyền truy cập AI Bots trong /robots.txt, thực thể Schema
     JSON-LD, tín hiệu E-E-A-T ngày cập nhật/tác giả, mở bài trả lời trực tiếp, cấu trúc H1/H2, độ phủ Index thật,
     ngữ cảnh liên kết nội bộ).
  3. Chấm điểm sẵn sàng GEO (0–100) cho từng trang kèm danh sách "Việc cần làm để tối ưu GEO" cụ thể.
  4. Kiểm tra trực tiếp /llms.txt & /robots.txt trên website và tự động sinh bản mẫu /llms.txt chuẩn Markdown theo
     dữ liệu quét thực tế của từng dự án website.

Hoàn toàn độc lập, hoạt động cho mọi dự án website trên công cụ mà không phụ thuộc bất kỳ dịch vụ bên ngoài nào.
"""
import calendar
import json
import re
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

import requests

from . import lien_ket, store
from .checks import is_indexable
from .config import DATA_DIR, site_base
from .google_sync import build_data, data_bounds
from .phan_loai import che_do_ngon_ngu, loai_trang, ngon_ngu, tam_gac_en

GEO_DIR = DATA_DIR / "geo"

# Danh sách các trình thu thập dữ liệu (Crawler/Bot) của các công cụ tìm kiếm & trả lời AI phổ biến
AI_BOTS = [
    ("OAI-SearchBot", "ChatGPT Search (OpenAI)", "Tìm kiếm & trích dẫn link trực tiếp trong câu trả lời ChatGPT"),
    ("GPTBot", "OpenAI GPT", "Thu thập nội dung cho mô hình ngôn ngữ OpenAI"),
    ("ChatGPT-User", "ChatGPT (Người dùng hỏi)", "Truy cập trang theo yêu cầu trực tiếp của người dùng ChatGPT"),
    ("PerplexityBot", "Perplexity AI", "Công cụ tìm kiếm AI trích dẫn nguồn trực tiếp"),
    ("ClaudeBot", "Claude AI (Anthropic)", "Thu thập dữ liệu & trích dẫn cho Claude"),
    ("Google-Extended", "Google Gemini / AI", "Cấp quyền sử dụng nội dung cho hệ sinh thái Gemini AI"),
    ("Googlebot", "Google Search & AI Overviews", "Lập chỉ mục Google Search và tổng quan AI (AI Overviews)"),
    ("Bingbot", "Microsoft Bing & Copilot", "Nguồn chỉ mục tìm kiếm chính cho Microsoft Copilot & ChatGPT"),
]

STOPWORDS_VI_EN = {
    "va", "cua", "cho", "trong", "voi", "cac", "nhung", "mot", "nhu", "the", "nao", "la", "gi", "khi", "tai",
    "cach", "huong", "dan", "ve", "tu", "den", "hay", "hoac", "de", "duoc", "khong", "co", "nay", "do",
    "the", "and", "for", "with", "from", "that", "this", "how", "what", "why", "when", "your", "our", "in", "on", "to", "of",
}


def month_range(month):
    y, m = map(int, month.split("-"))
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


def _bo_dau_don_gian(s: str) -> str:
    import unicodedata
    s = (s or "").lower().replace("đ", "d")
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")


def _tu_khoa_chinh_h1(h1_text: str) -> list[str]:
    norm = re.sub(r"[^a-z0-9\s]+", " ", _bo_dau_don_gian(h1_text))
    words = [w for w in norm.split() if len(w) >= 3 and w not in STOPWORDS_VI_EN]
    return list(dict.fromkeys(words))


def robots_allows_agent(robots_text: str, bot_name: str, path: str = "/") -> tuple[bool, str]:
    """Kiểm tra trong nội dung robots.txt xem `bot_name` có được phép truy cập `path` không.
    Trả về (cho_phep: bool, quy_tac_khop: str). Tuân thủ chuẩn ưu tiên nhóm User-agent riêng trước '*'."""
    if not (robots_text or "").strip():
        return True, "Không có quy tắc chặn"
    groups = []
    cur_agents = []
    cur_rules = []
    in_rules = False
    for raw_line in (robots_text or "").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        k, v = [x.strip() for x in line.split(":", 1)]
        kl = k.lower()
        if kl == "user-agent":
            if in_rules and cur_agents:
                groups.append((cur_agents, cur_rules))
                cur_agents, cur_rules = [], []
            in_rules = False
            cur_agents.append(v.lower())
        elif kl in ("allow", "disallow"):
            in_rules = True
            if cur_agents:
                cur_rules.append((kl, v))
    if cur_agents:
        groups.append((cur_agents, cur_rules))

    target = bot_name.lower()
    specific_rules = []
    wildcard_rules = []
    for agents, rules in groups:
        if any(a == target or (a != "*" and a in target) for a in agents):
            specific_rules.extend(rules)
        elif "*" in agents:
            wildcard_rules.extend(rules)

    active_rules = specific_rules if specific_rules else wildcard_rules
    group_label = bot_name if specific_rules else "*"
    best = None
    for kind, pat in active_rules:
        if not pat:
            continue
        rx = "^" + re.escape(pat).replace(r"\*", ".*")
        if rx.endswith(r"\$"):
            rx = rx[:-2] + "$"
        if re.match(rx, path):
            if best is None or len(pat) > len(best[1]) or (len(pat) == len(best[1]) and kind == "allow"):
                best = (kind, pat)
    if best is None:
        return True, f"User-agent: {group_label} (cho phép)"
    allowed = best[0] == "allow"
    return allowed, f"User-agent: {group_label} → {best[0].capitalize()}: {best[1]}"


def kiem_tra_robots_ai(robots_text: str) -> list[dict]:
    """Đánh giá quyền truy cập của 8 AI Bot lớn dựa trên nội dung `/robots.txt`."""
    out = []
    for bot, cong_cu, vai_tro in AI_BOTS:
        ok, rule_str = robots_allows_agent(robots_text, bot, "/")
        out.append({
            "bot": bot,
            "cong_cu": cong_cu,
            "vai_tro": vai_tro,
            "cho_phep": ok,
            "trang_thai": "🟢 Cho phép" if ok else "🔴 Bị chặn",
            "quy_tac": rule_str,
        })
    return out


def _cache_ai_files_path():
    return GEO_DIR / "ai-files-cache.json"


def doc_cache_ai_files(crawl_run=None, base: str = "") -> dict:
    """Lấy nội dung `robots_text` và `llms_text` mới nhất từ bản quét hoặc từ bộ nhớ đệm kiểm tra trực tiếp."""
    out = {"robots_text": None, "llms_text": None, "co_robots": False, "co_llms": False, "nguon": ""}
    run_time = ""
    if crawl_run:
        run_time = str(crawl_run.get("started") or "")
        meta = crawl_run.get("meta") or {}
        out["co_robots"] = bool(meta.get("co_robots") or crawl_run.get("robots_text") is not None)
        out["co_llms"] = bool(meta.get("co_llms") or crawl_run.get("llms_text") is not None)
        if crawl_run.get("robots_text") is not None or meta.get("robots_text") is not None:
            out["robots_text"] = crawl_run.get("robots_text") if crawl_run.get("robots_text") is not None else meta.get("robots_text")
            out["nguon"] = f"bản quét #{crawl_run.get('id')}"
        if crawl_run.get("llms_text") is not None or meta.get("llms_text") is not None:
            out["llms_text"] = crawl_run.get("llms_text") if crawl_run.get("llms_text") is not None else meta.get("llms_text")
            out["nguon"] = f"bản quét #{crawl_run.get('id')}"
    cache_p = _cache_ai_files_path()
    if cache_p.exists():
        try:
            c = json.loads(cache_p.read_text(encoding="utf-8"))
            c_base = (c.get("base") or "").rstrip("/")
            target_base = (base or (crawl_run or {}).get("base") or "").rstrip("/")
            if not target_base or not c_base or c_base == target_base:
                c_time = str(c.get("kiem_luc") or "")
                prefer_cache = bool(c_time and (not run_time or c_time >= run_time))
                if c.get("robots_text") is not None and (out["robots_text"] is None or prefer_cache):
                    out["robots_text"] = c["robots_text"]
                    out["co_robots"] = bool(c.get("robots_status") == 200)
                    out["nguon"] = f"kiểm tra trực tiếp ({c_time[:16].replace('T', ' ')})"
                if (c.get("llms_status") is not None and prefer_cache) or (c.get("llms_text") is not None and out["llms_text"] is None):
                    if c.get("llms_status") == 200 and c.get("llms_text") is not None:
                        out["llms_text"] = c["llms_text"]
                        out["co_llms"] = True
                    elif prefer_cache and c.get("llms_status") not in (None, 0, 200):
                        out["llms_text"] = None
                        out["co_llms"] = False
                    out["nguon"] = f"kiểm tra trực tiếp ({c_time[:16].replace('T', ' ')})"
                out["kiem_luc"] = c_time
        except (OSError, ValueError):
            pass
    return out


def kiem_tra_truc_tiep_ai_files(cfg, site="live") -> dict:
    """Tải nhẹ `/robots.txt` và `/llms.txt` trực tiếp từ website (chỉ đọc GET) để kiểm tra tức thì."""
    base = site_base(cfg, site)
    if not base:
        return {"loi": "Chưa cấu hình URL website."}
    verify_ssl = bool(((cfg.get("sites") or {}).get(site) or {}).get("verify_ssl", True))
    ua = ((cfg.get("quet") or {}).get("user_agent") or "Mozilla/5.0 (compatible; SEOMonitorBot/1.0)")
    headers = {"User-Agent": ua}
    res = {"base": base, "kiem_luc": datetime.now().isoformat(timespec="seconds"),
           "robots_status": None, "robots_text": None, "llms_status": None, "llms_text": None}
    for key_st, key_txt, path in (("robots_status", "robots_text", "/robots.txt"),
                                  ("llms_status", "llms_text", "/llms.txt")):
        try:
            r = requests.get(base + path, headers=headers, timeout=15, verify=verify_ssl)
            res[key_st] = r.status_code
            if r.status_code == 200:
                res[key_txt] = (r.text or "")[:30000]
        except requests.RequestException as e:
            res[key_st] = 0
            res[f"{key_txt}_loi"] = str(e)[:200]
    GEO_DIR.mkdir(parents=True, exist_ok=True)
    _cache_ai_files_path().write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return res


def _flatten_schema_nodes(blocks) -> list[dict]:
    nodes = []
    def _walk(obj):
        if isinstance(obj, dict):
            if "@type" in obj:
                nodes.append(obj)
            for v in obj.values():
                _walk(v)
        elif isinstance(obj, list):
            for it in obj:
                _walk(it)
    _walk(blocks or [])
    return nodes


def _has_nonempty(node: dict, key: str) -> bool:
    v = node.get(key)
    if v is None or v == "" or v == [] or v == {}:
        return False
    if isinstance(v, dict) and set(v.keys()) <= {"@id"}:
        return bool(v.get("@id"))
    return True


def cham_trang_geo(rec: dict, lk_row: dict = None, page_issues: list = None, cfg: dict = None) -> dict:
    """Chấm điểm sẵn sàng GEO (0–100) cho 1 trang index được trên 5 trụ cột và sinh gợi ý tối ưu cụ thể.
    Tuyệt đối tôn trọng nguyên tắc dự án:
      - Không đề xuất đổi Title SEO hay đổi/gộp URL.
      - Không báo thiếu FAQPage hay aggregateRating.
    """
    path = rec.get("path") or "/"
    stypes = set(rec.get("schema_types") or [])
    loai = loai_trang(path, rec=rec)
    lang = ngon_ngu(path, rec=rec, cfg=cfg)
    is_contact = bool(re.search(r"/(lien-he|contact)/?$", path))
    is_faq = bool(re.search(r"/(cau-hoi-thuong-gap|faq)/?$", path))
    is_utility = loai in ("Blog – danh mục", "Chính sách") or is_contact
    nguong = (cfg or {}).get("nguong") or {}
    meta_min = int(nguong.get("meta_ngan_toi_thieu", 70))
    meta_max = int(nguong.get("meta_dai_toi_da", 160))
    so_tu_min = int(nguong.get("so_tu_it", 300))

    goi_y = []

    # 1. Mở bài trả lời trực tiếp (25 điểm)
    mo_bai = (rec.get("mo_bai") or "").strip()
    mo_bai_words = len(mo_bai.split()) if mo_bai else 0
    h1_list = [x.strip() for x in (rec.get("h1") or []) if x and x.strip()]
    h1_first = h1_list[0] if h1_list else ""
    h1_tokens = _tu_khoa_chinh_h1(h1_first)
    mo_bai_norm = _bo_dau_don_gian(mo_bai)
    matched_tokens = [t for t in h1_tokens if t in mo_bai_norm]
    ty_le_khop_h1 = (len(matched_tokens) / len(h1_tokens)) if h1_tokens else 1.0

    min_intro_words = 15 if is_utility else 40
    if mo_bai_words >= min_intro_words:
        d_mobai = 15
    elif mo_bai_words >= max(10, min_intro_words // 2):
        d_mobai = 8
        goi_y.append("Mở rộng đoạn mở bài đầu trang lên 40–80 chữ tóm tắt trực tiếp câu trả lời chính để công cụ AI dễ trích dẫn")
    else:
        d_mobai = 0
        goi_y.append("Bổ sung đoạn văn mở bài (<p> đầu tiên trong nội dung chính, 40–80 chữ) định nghĩa/trả lời thẳng chủ đề trang")

    if is_utility or is_faq or ty_le_khop_h1 >= 0.5:
        d_mobai += 10
    elif d_mobai > 0 and h1_tokens:
        d_mobai += 4
        goi_y.append("Đưa cụm chủ đề chính của H1 vào ngay 100 chữ mở bài đầu tiên để tăng độ khớp ngữ nghĩa khi AI trích đoạn")

    # 2. Cấu trúc phân mục H1 / H2 & chiều sâu nội dung (20 điểm)
    h2_cnt = int(rec.get("h2_count") or 0)
    so_tu = int(rec.get("so_tu") or 0)
    d_cautruc = 0
    if len(h1_list) == 1:
        d_cautruc += 6
    elif len(h1_list) == 0:
        goi_y.append("Bổ sung thẻ H1 nêu rõ chủ đề chính của trang")
    else:
        d_cautruc += 3
        goi_y.append(f"Trang đang có {len(h1_list)} thẻ H1 – chuẩn hoá về 1 thẻ H1 duy nhất")

    need_h2 = 0 if is_utility else (2 if loai in ("Bài blog", "Sản phẩm / Dịch vụ", "Bảng giá") else 1)
    if h2_cnt >= need_h2:
        d_cautruc += 8
    elif h2_cnt >= 1:
        d_cautruc += 4
        goi_y.append("Chia nội dung thành nhiều mục H2 rõ ràng hơn (nên đặt tiêu đề H2 dạng câu hỏi hoặc bước thực hiện)")
    else:
        goi_y.append("Bổ sung các thẻ tiêu đề phụ H2 để chia nhỏ ý chính, giúp AI dễ bóc tách từng luận điểm")

    target_words = so_tu_min if loai == "Bài blog" else (80 if is_utility else 180)
    if so_tu >= target_words:
        d_cautruc += 6
    elif so_tu >= target_words * 0.6:
        d_cautruc += 3
        if loai == "Bài blog":
            goi_y.append(f"Nội dung hơi ngắn ({so_tu} từ) – nên bổ sung thông tin chuyên sâu, thông số hoặc ví dụ thực tế (≥ {target_words} từ)")
    else:
        goi_y.append(f"Nội dung mỏng ({so_tu} từ) – bổ sung giải thích chi tiết để các mô hình AI có đủ dữ liệu tham chiếu")

    # 3. Thực thể & Dữ liệu có cấu trúc Schema JSON-LD (25 điểm)
    nodes = _flatten_schema_nodes(rec.get("schema"))
    sch_iss = [i for i in (page_issues or []) if i.get("nhom") == "Schema" and i.get("muc_do") in ("loi", "canh_bao")]
    d_schema = 0
    if stypes:
        d_schema += 15 if not sch_iss else 8
        if sch_iss:
            goi_y.append(f"Xử lý {len(sch_iss)} lỗi/cảnh báo Schema JSON-LD trên trang ({sch_iss[0]['mo_ta']})")
    else:
        goi_y.append("Bổ sung dữ liệu có cấu trúc Schema JSON-LD để công cụ AI hiểu rõ thực thể trang")

    if stypes:
        if loai == "Trang chủ":
            org_nodes = [n for n in nodes if "Organization" in (n.get("@type") if isinstance(n.get("@type"), list) else [n.get("@type")])]
            has_sameas = any(_has_nonempty(n, "sameAs") for n in org_nodes)
            if org_nodes and has_sameas:
                d_schema += 10
            elif org_nodes:
                d_schema += 6
                goi_y.append("Bổ sung thuộc tính sameAs (liên kết mạng xã hội/hồ sơ thương hiệu chính thức) vào Schema Organization")
            else:
                d_schema += 4
                goi_y.append("Bổ sung Schema Organization trên trang chủ để định danh thực thể thương hiệu cho AI")
        elif loai in ("Sản phẩm / Dịch vụ", "Bảng giá"):
            if stypes & {"SoftwareApplication", "Product", "Service", "Offer", "AggregateOffer"}:
                d_schema += 10
            else:
                d_schema += 4
                goi_y.append("Khai báo thêm Schema SoftwareApplication / Product / Service (kèm offers) để AI trả lời đúng tính năng & bảng giá")
        elif loai == "Bài blog":
            art_nodes = [n for n in nodes if any(t in ("BlogPosting", "Article", "NewsArticle")
                                                 for t in (n.get("@type") if isinstance(n.get("@type"), list) else [n.get("@type")]))]
            if art_nodes:
                has_dates = any(_has_nonempty(n, "datePublished") and _has_nonempty(n, "dateModified") for n in art_nodes)
                has_author = any(_has_nonempty(n, "author") for n in art_nodes)
                if has_dates and has_author:
                    d_schema += 10
                else:
                    d_schema += 5
                    thieu_art = []
                    if not has_dates:
                        thieu_art.append("datePublished/dateModified")
                    if not has_author:
                        thieu_art.append("author")
                    goi_y.append(f"Bổ sung {', '.join(thieu_art)} trong Schema bài viết để tăng độ tin cậy E-E-A-T với công cụ AI")
            else:
                d_schema += 3
                goi_y.append("Khai báo Schema BlogPosting / Article (kèm tác giả, ngày đăng & ngày cập nhật) cho bài viết")
        else:
            d_schema += 10

    # 4. Tóm tắt Meta Description (15 điểm)
    meta_desc = (rec.get("meta_description") or "").strip()
    meta_len = len(meta_desc)
    if meta_min <= meta_len <= meta_max:
        d_meta = 15
    elif meta_len > 0:
        d_meta = 10
        if meta_len < meta_min:
            goi_y.append(f"Meta Description hơi ngắn ({meta_len} ký tự) – viết đầy đủ 70–160 ký tự tóm tắt giá trị trang (giữ nguyên Title SEO)")
    else:
        d_meta = 0
        goi_y.append("Bổ sung thẻ Meta Description (70–160 ký tự) tóm tắt nội dung cốt lõi của trang (giữ nguyên Title SEO)")

    # 5. Ngữ cảnh Liên kết nội bộ (15 điểm)
    if path in ("/", "/en/") or lk_row is None:
        d_lk = 15
    else:
        d_lk = 0
        if not lk_row.get("mo_coi"):
            d_lk += 10
        else:
            goi_y.append("Trang đang mồ côi (chưa có link trong bài viết khác trỏ tới) – thêm link nội bộ từ trang cùng cụm chủ đề")
        if not lk_row.get("trang_cut") or loai == "Chính sách" or is_contact:
            d_lk += 5
        else:
            goi_y.append("Trang cụt (chưa dẫn link nội dung sang trang khác) – thêm 1–3 link nội bộ sang bài/trang liên quan")

    tong_diem = min(100, d_mobai + d_cautruc + d_schema + d_meta + d_lk)
    if tong_diem >= 85:
        xep_loai = "🟢 Tốt"
        muc = "tot"
    elif tong_diem >= 65:
        xep_loai = "🟡 Khá – nên tối ưu"
        muc = "kha"
    else:
        xep_loai = "🔴 Cần tối ưu"
        muc = "kem"

    return {
        "path": path,
        "loai_trang": loai,
        "ngon_ngu": lang.upper(),
        "diem": tong_diem,
        "xep_loai": xep_loai,
        "muc": muc,
        "diem_mo_bai": d_mobai,
        "diem_cau_truc": d_cautruc,
        "diem_schema": d_schema,
        "diem_meta": d_meta,
        "diem_lien_ket": d_lk,
        "so_tu": so_tu,
        "so_tu_mo_bai": mo_bai_words,
        "so_h2": h2_cnt,
        "schema_types": ", ".join(sorted(stypes)) if stypes else "–",
        "goi_y": goi_y,
        "goi_y_text": " · ".join(goi_y) if goi_y else "Đã tối ưu tốt cho công cụ AI",
    }


def tao_mau_llms_txt(cfg: dict, crawl_run: dict = None) -> str:
    """Tự động sinh nội dung mẫu `/llms.txt` chuẩn Markdown từ dữ liệu quét thực tế của website đang chọn."""
    base = site_base(cfg, "live") or "https://ten-mien.com"
    ten_site = ((cfg.get("sites") or {}).get("live") or {}).get("ten") or urlparse(base).netloc or "Website"
    ten_brand = re.sub(r"\s*\([^)]*\)\s*$", "", ten_site).strip() or ten_site
    pages = (crawl_run or {}).get("pages") or {}
    by_path = {r.get("path"): r for r in pages.values() if is_indexable(r)}

    home = by_path.get("/") or {}
    home_desc = (home.get("meta_description") or home.get("mo_bai") or f"Thông tin chính thức về {ten_brand}.").strip()

    lines = [
        f"# {ten_brand}",
        "",
        f"> {home_desc}",
        "",
    ]

    # Nhóm Trang chính / Sản phẩm / Dịch vụ / Bảng giá
    is_pure_en = che_do_ngon_ngu(cfg, crawl_run) == "en"
    if is_pure_en:
        main_paths = list(cfg.get("trang_chinh") or [])
        if not main_paths:
            main_paths = [p for p in sorted(by_path) if loai_trang(p) in ("Trang chủ", "Sản phẩm / Dịch vụ", "Bảng giá", "Giới thiệu / Liên hệ / FAQ")]
    else:
        main_paths = [p for p in (cfg.get("trang_chinh") or []) if not p.startswith("/en")]
        if not main_paths:
            main_paths = [p for p in sorted(by_path) if loai_trang(p) in ("Trang chủ", "Sản phẩm / Dịch vụ", "Bảng giá", "Giới thiệu / Liên hệ / FAQ") and ngon_ngu(p, cfg=cfg, run=crawl_run) == "vi"]

    if main_paths:
        lines.append("## Core Pages & Products / Services" if is_pure_en else "## Trang cốt lõi & Sản phẩm / Dịch vụ")
        lines.append("")
        for p in main_paths[:15]:
            r = by_path.get(p) or {}
            t = (r.get("title") or (r.get("h1") or [p])[0] or p).strip()
            desc = (r.get("meta_description") or "").strip()
            url_full = f"{base.rstrip('/')}{p}"
            lines.append(f"- [{t}]({url_full})" + (f": {desc}" if desc else ""))
        lines.append("")

    # Nhóm Bài viết hướng dẫn & Kiến thức chuyên môn
    blog_main = [
        r for p, r in sorted(by_path.items())
        if loai_trang(p, rec=r) == "Bài blog" and (is_pure_en or ngon_ngu(p, rec=r, cfg=cfg, run=crawl_run) == "vi")
    ]
    if blog_main:
        lines.append("## Guides & Articles" if is_pure_en else "## Bài viết Hướng dẫn & Kiến thức chuyên môn")
        lines.append("")
        for r in blog_main[:15]:
            p = r.get("path") or "/"
            t = (r.get("title") or (r.get("h1") or [p])[0] or p).strip()
            desc = (r.get("meta_description") or "").strip()
            url_full = f"{base.rstrip('/')}{p}"
            lines.append(f"- [{t}]({url_full})" + (f": {desc}" if desc else ""))
        lines.append("")

    # Nhóm Tiếng Anh phụ (chỉ khi site song ngữ VI+EN)
    en_pages = [] if is_pure_en else [
        r for p, r in sorted(by_path.items())
        if ngon_ngu(p, rec=r, cfg=cfg, run=crawl_run) == "en"
        and loai_trang(p, rec=r) in ("Trang chủ", "Sản phẩm / Dịch vụ", "Bảng giá", "Bài blog")
    ]
    if en_pages:
        lines.append("## English Pages & Resources")
        lines.append("")
        for r in en_pages[:12]:
            p = r.get("path") or "/en/"
            t = (r.get("title") or (r.get("h1") or [p])[0] or p).strip()
            desc = (r.get("meta_description") or "").strip()
            url_full = f"{base.rstrip('/')}{p}"
            lines.append(f"- [{t}]({url_full})" + (f": {desc}" if desc else ""))
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def phan_tich_geo(cfg: dict, month: str = None, crawl_run: dict = None, bao_gom_en: bool = None) -> dict:
    """Phân tích & Kiểm toán GEO toàn diện (hoàn toàn độc lập, dùng dữ liệu đã lưu trên máy).
    Trả về đầy đủ cả cấu trúc kiểm toán mới (`checklist_rows`, `rows_trang`, `viec_can_lam`, `ai_bots`, `ai_trang`)
    lẫn các trường tương thích ngược (`metrics`, `items`, `chi_tiet`, `notes_goi_y`).
    Nếu `bao_gom_en=None`, tự động lấy theo tuỳ chọn `not tam_gac_en(cfg, crawl_run)`.
    """
    if bao_gom_en is None:
        bao_gom_en = not tam_gac_en(cfg, crawl_run)
    if che_do_ngon_ngu(cfg, crawl_run) == "en":
        bao_gom_en = True
    first, last = data_bounds()
    if not month:
        ref = last or date.today()
        month = f"{ref.year}-{ref.month:02d}"
    a, b = month_range(month)

    out = {
        "month": month,
        "tinh_luc": datetime.now().isoformat(timespec="seconds"),
        "ky": [str(a), str(b)],
        "ghi_chu_ky": "",
        "metrics": {},
        "items": {},
        "chi_tiet": {},
        "checklist_rows": [],
        "rows_trang": [],
        "viec_can_lam": [],
        "ai_bots": [],
        "ai_trang": [],
    }
    if last and b > last:
        out["ghi_chu_ky"] = f"tháng chưa hết – số liệu tới {last:%d/%m/%Y}"
    if first and a < first:
        out["ghi_chu_ky"] += ("; " if out["ghi_chu_ky"] else "") + f"Search Console có dữ liệu từ {first:%d/%m/%Y}"

    # ---- 1. Số liệu Search Console & GA4 (Khách từ công cụ AI theo nguồn + trang đích)
    if last and a <= last:
        d_end = min(b, last)
        prev_m_end = a - timedelta(days=1)
        prev_m_start = prev_m_end.replace(day=1)
        d = build_data(cfg, (a, d_end), prev=(prev_m_start, prev_m_end))
        t = d["gsc"]["cur"]["tong"][0]
        t_prev = d["gsc"]["prev"]["tong"][0] if d["gsc"].get("prev") else {}
        out["metrics"]["gscClicks"] = t["clicks"]
        out["chi_tiet"]["gsc"] = {
            "clicks": t["clicks"],
            "clicks_truoc": t_prev.get("clicks", 0),
            "impressions": t["impressions"],
            "impressions_truoc": t_prev.get("impressions", 0),
            "position": round(t["position"], 1) if t["impressions"] else None,
        }
        ga = d.get("ga4") or {}
        if ga:
            ai = ga["cur"].get("ai") or []
            ai_prev = (ga.get("prev") or {}).get("ai") or []
            src = {}
            by_page = {}
            for r in ai:
                s_name = r.get("sessionSource") or "(unknown)"
                lp = r.get("landingPage") or "/"
                sess_n = int(r.get("sessions") or 0)
                eng_n = int(r.get("engagedSessions") or 0)
                ke_n = float(r.get("keyEvents") or 0.0)
                src[s_name] = src.get(s_name, 0) + sess_n
                p_agg = by_page.setdefault(lp, {"trang": lp, "phien_ai": 0, "tuong_tac": 0, "su_kien": 0.0, "nguon": {}})
                p_agg["phien_ai"] += sess_n
                p_agg["tuong_tac"] += eng_n
                p_agg["su_kien"] += ke_n
                p_agg["nguon"][s_name] = p_agg["nguon"].get(s_name, 0) + sess_n

            ai_visits = sum(src.values())
            ai_visits_prev = sum(int(r.get("sessions") or 0) for r in ai_prev)
            organic_cur = sum(int(r.get("sessions") or 0) for r in (ga["cur"].get("kenh") or [])
                              if r.get("sessionDefaultChannelGroup") == "Organic Search")
            out["metrics"]["aiVisits"] = ai_visits
            out["chi_tiet"]["ai_visits_truoc"] = ai_visits_prev
            out["chi_tiet"]["ai_nguon"] = src
            out["chi_tiet"]["organic"] = organic_cur
            out["ai_trang"] = [
                {
                    "Trang đích": x["trang"],
                    "Loại trang": loai_trang(x["trang"]),
                    "Phiên từ AI": x["phien_ai"],
                    "Phiên tương tác": x["tuong_tac"],
                    "Tỷ lệ tương tác %": round(x["tuong_tac"] / x["phien_ai"] * 100, 1) if x["phien_ai"] else 0.0,
                    "Sự kiện chính (GA4)": int(round(x["su_kien"])),
                    "Nguồn công cụ AI": " · ".join(f"{k} ({v})" for k, v in sorted(x["nguon"].items(), key=lambda z: -z[1])),
                }
                for x in sorted(by_page.values(), key=lambda z: (-z["phien_ai"], -z["su_kien"]))
                if x["phien_ai"] > 0
            ]

    # ---- 2. Phân tích từ lần quét toàn site gần nhất
    if crawl_run is None:
        runs = [r for r in store.list_runs("live", limit=50) if r["mode"] == "full"]
        crawl_run = store.get_run(runs[0]["id"]) if runs else None

    ai_files = doc_cache_ai_files(crawl_run, base=site_base(cfg, "live"))
    out["chi_tiet"]["ai_files"] = ai_files
    if ai_files.get("robots_text") is not None:
        out["ai_bots"] = kiem_tra_robots_ai(ai_files["robots_text"])

    idx_runs = store.list_google_runs("index", limit=1)
    idx_run = store.get_google_run(idx_runs[0]["id"]) if idx_runs else None

    if crawl_run:
        iss = crawl_run.get("issues") or []
        by_url_iss = {}
        for i in iss:
            by_url_iss.setdefault(i["url"], []).append(i)

        lk_rows = {r["path"]: r for r in lien_ket.metrics(crawl_run)[0]}
        all_page_scores = []
        for u, rec in crawl_run["pages"].items():
            if not is_indexable(rec):
                continue
            p_path = rec.get("path") or "/"
            sc_row = cham_trang_geo(rec, lk_row=lk_rows.get(p_path), page_issues=by_url_iss.get(p_path, []), cfg=cfg)
            all_page_scores.append(sc_row)

        all_page_scores.sort(key=lambda r: (r["diem"], r["path"]))
        filtered_pages = [r for r in all_page_scores if bao_gom_en or r["ngon_ngu"] == "VI"]
        out["rows_trang"] = filtered_pages

        # Tính điểm GEO trung bình toàn site (trên các trang đang xét)
        score_pool = filtered_pages or all_page_scores
        avg_score = round(sum(r["diem"] for r in score_pool) / len(score_pool)) if score_pool else 0
        so_trang_tot = sum(1 for r in score_pool if r["diem"] >= 85)
        out["metrics"]["geoScore"] = avg_score
        out["chi_tiet"]["geo_score"] = avg_score
        out["chi_tiet"]["so_trang_tot"] = so_trang_tot
        out["chi_tiet"]["tong_trang_geo"] = len(score_pool)

        # Thống kê cấp website
        sch_iss = [i for i in iss if i["nhom"] == "Schema" and i["muc_do"] in ("loi", "canh_bao")]
        n_schema_pages = sum(1 for p in crawl_run["pages"].values() if is_indexable(p) and p.get("schema_types"))
        n_indexable_all = sum(1 for p in crawl_run["pages"].values() if is_indexable(p))
        llms_rule = [i for i in iss if i["url"] == "/llms.txt"]
        co_llms = bool(ai_files.get("co_llms") or crawl_run["meta"].get("co_llms"))
        robots_iss = [i for i in iss if i["url"] == "/robots.txt" and i["muc_do"] in ("loi", "canh_bao")]
        blocked_bots = [b["bot"] for b in out["ai_bots"] if not b["cho_phep"]]
        en_posts = sorted(p["path"] for p in crawl_run["pages"].values()
                          if loai_trang(p["path"], rec=p) == "Bài blog" and ngon_ngu(p["path"]) == "en" and is_indexable(p))
        stamp = datetime.fromisoformat(crawl_run["started"]).strftime("%d/%m")
        out["chi_tiet"]["quet"] = f"#{crawl_run['id']} ({stamp})"

        # Tương thích ngược cho `items`
        out["items"]["schema"] = {
            "s": "done" if (n_schema_pages > 0 and not sch_iss) else "part",
            "note": f"Công cụ {stamp}: {n_schema_pages}/{n_indexable_all} trang có JSON-LD, "
                    + ("0 lỗi / cảnh báo schema" if not sch_iss else f"{len(sch_iss)} lỗi / cảnh báo schema"),
        }
        out["items"]["llms"] = {
            "s": "done" if co_llms and not llms_rule else ("part" if co_llms else "todo"),
            "note": f"Công cụ {stamp}: llms.txt "
                    + ("tải được" if co_llms else "chưa có / không tải được")
                    + (f", {len(llms_rule)} vấn đề quy tắc chữ" if llms_rule else (", đúng quy tắc chữ" if co_llms else "")),
        }
        out["items"]["robots"] = {
            "s": "done" if (not robots_iss and not blocked_bots) else "part",
            "note": f"Công cụ {stamp}: " + (
                "robots.txt cho phép AI Bots & không có vấn đề"
                if (not robots_iss and not blocked_bots)
                else "; ".join([*(i["mo_ta"] for i in robots_iss), *([f"Đang chặn AI Bot: {', '.join(blocked_bots)}"] if blocked_bots else [])])
            ),
        }
        out["items"]["enposts"] = {
            "s": "part" if len(en_posts) < 3 else "done",
            "note": f"Công cụ {stamp}: {len(en_posts)} bài blog EN",
        }

        # Kiểm tra Blog E-E-A-T (tự động loại trừ trang danh mục CollectionPage nhờ loai_trang)
        blog_pages = [
            p for p in crawl_run["pages"].values()
            if is_indexable(p)
            and loai_trang(p.get("path", ""), rec=p) == "Bài blog"
            and (bao_gom_en or ngon_ngu(p.get("path", "")) == "vi")
        ]
        blog_eeat_ok = 0
        for bp in blog_pages:
            nodes = _flatten_schema_nodes(bp.get("schema"))
            art = [n for n in nodes if any(t in ("BlogPosting", "Article", "NewsArticle")
                                           for t in (n.get("@type") if isinstance(n.get("@type"), list) else [n.get("@type")]))]
            if any(_has_nonempty(n, "datePublished") and _has_nonempty(n, "dateModified") and _has_nonempty(n, "author") for n in art):
                blog_eeat_ok += 1

        # Mở bài trả lời trực tiếp
        mobai_ok = sum(1 for r in score_pool if r["diem_mo_bai"] >= 20)
        cautruc_ok = sum(1 for r in score_pool if r["diem_cau_truc"] >= 16)
        mo_coi_cnt = sum(1 for r in lk_rows.values() if r.get("mo_coi") and (bao_gom_en or ngon_ngu(r["path"]) == "vi"))
        trang_cut_cnt = sum(
            1 for r in lk_rows.values()
            if r.get("trang_cut")
            and r.get("loai") != "Chính sách"
            and not re.search(r"/(lien-he|contact)/?$", r.get("path") or "")
            and (bao_gom_en or ngon_ngu(r["path"]) == "vi")
        )

        # Index thật
        idx_ok_str = "Chưa có dữ liệu kiểm tra Index"
        idx_st = "todo"
        if idx_run:
            main_set = set(cfg.get("trang_chinh") or [])
            res_idx = [x for x in idx_run["data"].get("results", []) if not main_set or x["path"] in main_set]
            ok_idx = sum(1 for x in res_idx if x.get("verdict") == "PASS")
            idx_st = "done" if (res_idx and ok_idx == len(res_idx)) else "part"
            idx_ok_str = f"{ok_idx}/{len(res_idx)} trang chính đã lập chỉ mục trên Google"
            out["items"]["index"] = {
                "s": idx_st,
                "note": f"Công cụ {idx_run['started'][8:10]}/{idx_run['started'][5:7]}: {ok_idx}/{len(res_idx)} trang chính đã index",
            }

        # Xây dựng 8 hạng mục Kiểm toán & Checklist GEO độc lập
        out["checklist_rows"] = [
            {
                "ma": "llms",
                "hang_muc": "1. Hồ sơ /llms.txt chuẩn cho Mô hình AI",
                "trang_thai": out["items"]["llms"]["s"],
                "hien_trang": out["items"]["llms"]["note"],
                "goi_y": "Đã có /llms.txt chuẩn" if out["items"]["llms"]["s"] == "done" else (
                    "Tạo file /llms.txt ở thư mục gốc website (dùng mẫu tự động bên dưới) để tóm tắt thương hiệu, sản phẩm & danh sách trang chính cho ChatGPT, Claude, Perplexity"
                    if not co_llms else "Sửa các cụm từ vi phạm quy tắc nội dung trong /llms.txt"
                ),
            },
            {
                "ma": "robots",
                "hang_muc": "2. Quyền truy cập AI Bots trong /robots.txt",
                "trang_thai": out["items"]["robots"]["s"],
                "hien_trang": out["items"]["robots"]["note"],
                "goi_y": "Tất cả AI Bot chính đều được phép thu thập" if out["items"]["robots"]["s"] == "done" else (
                    "Mở quyền truy cập cho các AI Bot bị chặn và thêm Allow cho CSS/JS cần thiết trong /robots.txt"
                ),
            },
            {
                "ma": "schema",
                "hang_muc": "3. Thực thể Thương hiệu & Sản phẩm (Schema JSON-LD)",
                "trang_thai": out["items"]["schema"]["s"],
                "hien_trang": out["items"]["schema"]["note"],
                "goi_y": "Schema JSON-LD đầy đủ, 0 lỗi" if out["items"]["schema"]["s"] == "done" else (
                    f"Khắc phục {len(sch_iss)} lỗi/cảnh báo Schema và đảm bảo trang chủ có Organization, trang sản phẩm có SoftwareApplication/Product kèm offers"
                ),
            },
            {
                "ma": "eeat_blog",
                "hang_muc": "4. Tín hiệu Tác giả & Ngày cập nhật bài viết (E-E-A-T)",
                "trang_thai": "done" if (not blog_pages or blog_eeat_ok == len(blog_pages)) else ("part" if blog_eeat_ok > 0 else "todo"),
                "hien_trang": f"{blog_eeat_ok}/{len(blog_pages)} bài blog có đủ datePublished, dateModified & author trong Schema" if blog_pages else "Chưa có bài blog",
                "goi_y": "Mọi bài blog đều có đủ ngày đăng, ngày cập nhật và tác giả" if (blog_pages and blog_eeat_ok == len(blog_pages)) else (
                    "Đảm bảo mọi bài blog khai báo đủ datePublished, dateModified và author trong JSON-LD để công cụ AI ưu tiên trích dẫn nguồn tin cậy"
                ),
            },
            {
                "ma": "direct_answer",
                "hang_muc": "5. Mở bài Trả lời trực tiếp (AI Direct-Answer 150 chữ đầu)",
                "trang_thai": "done" if (score_pool and mobai_ok >= len(score_pool) * 0.85) else "part",
                "hien_trang": f"{mobai_ok}/{len(score_pool)} trang có đoạn mở bài ≥ 40 từ bám sát chủ đề H1",
                "goi_y": "Các trang đã có mở bài súc tích dễ trích dẫn" if (score_pool and mobai_ok >= len(score_pool) * 0.85) else (
                    f"Cải thiện đoạn mở bài (<p> đầu tiên, 40–80 từ) cho {len(score_pool) - mobai_ok} trang để trả lời thẳng vào chủ đề H1"
                ),
            },
            {
                "ma": "content_struct",
                "hang_muc": "6. Cấu trúc phân mục H1 / H2 & Chiều sâu nội dung",
                "trang_thai": "done" if (score_pool and cautruc_ok >= len(score_pool) * 0.85) else "part",
                "hien_trang": f"{cautruc_ok}/{len(score_pool)} trang đạt chuẩn cấu trúc 1 H1, chia mục H2 & đủ độ dài",
                "goi_y": "Cấu trúc tiêu đề và độ sâu nội dung tốt" if (score_pool and cautruc_ok >= len(score_pool) * 0.85) else (
                    f"Bổ sung thẻ H2 chia ý và làm sâu nội dung cho {len(score_pool) - cautruc_ok} trang (xem bảng chấm điểm từng trang bên dưới)"
                ),
            },
            {
                "ma": "index",
                "hang_muc": "7. Độ phủ Lập chỉ mục thật (Search & AI Index)",
                "trang_thai": idx_st,
                "hien_trang": idx_ok_str,
                "goi_y": "100% trang chính đã được lập chỉ mục" if idx_st == "done" else (
                    "Kiểm tra và yêu cầu lập chỉ mục các trang chính chưa Index để ChatGPT Search, Perplexity & Google AI Overviews tìm thấy"
                ),
            },
            {
                "ma": "internal_context",
                "hang_muc": "8. Mạng lưới Liên kết nội bộ & Cụm chủ đề",
                "trang_thai": "done" if (mo_coi_cnt == 0 and trang_cut_cnt == 0) else "part",
                "hien_trang": f"{mo_coi_cnt} trang mồ côi · {trang_cut_cnt} trang cụt",
                "goi_y": "Mọi trang đều được kết nối ngữ cảnh tốt" if (mo_coi_cnt == 0 and trang_cut_cnt == 0) else (
                    f"Chèn link nội bộ (có anchor text chứa từ khoá) cho {mo_coi_cnt} trang mồ côi và {trang_cut_cnt} trang cụt trong mục Liên kết nội bộ"
                ),
            },
        ]

        # Danh sách Việc cần làm để tối ưu GEO (hướng hành động cụ thể)
        viec = []
        if not co_llms:
            viec.append({
                "muc_do": "loi",
                "hang_muc": "Hồ sơ AI (/llms.txt)",
                "url": "/llms.txt",
                "van_de": "Website chưa có file /llms.txt chuẩn cho các mô hình ngôn ngữ lớn (LLM)",
                "hanh_dong": "Tải bản mẫu /llms.txt tự động ở cuối trang này, kiểm tra lại mô tả rồi đưa lên thư mục gốc của website",
            })
        elif llms_rule:
            viec.append({
                "muc_do": "canh_bao",
                "hang_muc": "Hồ sơ AI (/llms.txt)",
                "url": "/llms.txt",
                "van_de": f"File /llms.txt còn {len(llms_rule)} mục vi phạm quy tắc nội dung",
                "hanh_dong": "; ".join(i["mo_ta"] for i in llms_rule[:3]),
            })
        if blocked_bots:
            viec.append({
                "muc_do": "loi",
                "hang_muc": "Quyền truy cập AI (/robots.txt)",
                "url": "/robots.txt",
                "van_de": f"/robots.txt đang chặn trình thu thập của công cụ AI: {', '.join(blocked_bots)}",
                "hanh_dong": "Gỡ lệnh Disallow đối với các User-agent AI trên trong /robots.txt để bài viết được trích dẫn",
            })
        for ri in robots_iss:
            viec.append({
                "muc_do": "canh_bao",
                "hang_muc": "Kỹ thuật (/robots.txt)",
                "url": "/robots.txt",
                "van_de": ri["mo_ta"],
                "hanh_dong": ri.get("chi_tiet") or "Cho phép bot đọc đầy đủ tài nguyên CSS/JS của trang trong /robots.txt",
            })
        for r_page in score_pool:
            if r_page["diem"] < 80 and r_page["goi_y"]:
                viec.append({
                    "muc_do": "canh_bao" if r_page["diem"] < 65 else "thong_tin",
                    "hang_muc": f"Tối ưu trang ({r_page['diem']}/100đ)",
                    "url": r_page["path"],
                    "van_de": f"Điểm GEO {r_page['diem']}/100 ({r_page['loai_trang']})",
                    "hanh_dong": " · ".join(r_page["goi_y"][:3]),
                })
        order_lv = {"loi": 0, "canh_bao": 1, "thong_tin": 2}
        viec.sort(key=lambda x: (order_lv.get(x["muc_do"], 9), x["url"]))
        out["viec_can_lam"] = viec

    if "aiVisits" in out["metrics"]:
        out["items"]["ga4"] = {"s": "done", "note": "Công cụ SEO đo lượt từ công cụ AI (GA4) mỗi ngày, tự động"}
    if "gscClicks" in out["metrics"]:
        out["items"]["gsc"] = {"s": "done", "note": "Công cụ SEO lưu Search Console theo ngày, theo dõi từ khoá mục tiêu"}

    # Ghép trạng thái/ghi chú người dùng đã lưu trong file tháng (nếu có)
    saved_m = load(month)
    if saved_m and isinstance(saved_m.get("custom_checklist"), dict):
        custom_map = saved_m["custom_checklist"]
        for row in out["checklist_rows"]:
            if row["ma"] in custom_map:
                c_it = custom_map[row["ma"]]
                if c_it.get("trang_thai") in ("done", "part", "todo"):
                    row["trang_thai"] = c_it["trang_thai"]
                if c_it.get("ghi_chu_rieng"):
                    row["ghi_chu_rieng"] = c_it["ghi_chu_rieng"]
        out["ghi_chu_thang"] = saved_m.get("ghi_chu_thang", "")
    else:
        out["ghi_chu_thang"] = ""

    gsc = out["chi_tiet"].get("gsc") or {}
    out["notes_goi_y"] = (
        f"Tổng kết GEO tháng {month} (cập nhật {out['tinh_luc'][:10]}): Điểm sẵn sàng GEO {out['metrics'].get('geoScore', '–')}/100; "
        f"Phiên từ công cụ AI (GA4): {out['metrics'].get('aiVisits', '–')} phiên; "
        f"Search Console: {gsc.get('clicks', '–')} nhấp / {gsc.get('impressions', '–')} hiển thị, vị trí TB {gsc.get('position', '–')}"
        + (f" ({out['ghi_chu_ky']})" if out["ghi_chu_ky"] else "") + "."
    )
    return out


def month_metrics(cfg, month):
    """Hàm tương thích ngược: trả về đầy đủ số liệu GEO tháng + kiểm toán GEO độc lập."""
    return phan_tich_geo(cfg, month=month)


def save(data):
    GEO_DIR.mkdir(parents=True, exist_ok=True)
    path = GEO_DIR / f"{data['month']}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load(month):
    try:
        return json.loads((GEO_DIR / f"{month}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def merge_plan(checklist_doc, data):
    """So số liệu công cụ với tài liệu checklist đã lưu → (ghi được: dict, khác cần hỏi: list).
    Chỉ điền ô trống: metrics rỗng (""/None) và việc còn 'todo' chưa có ghi chú. Ô đã có giá trị khác → cần hỏi.
    """
    cur = checklist_doc or {}
    cm, ci = cur.get("metrics") or {}, cur.get("items") or {}
    fill = {"metrics": {}, "items": {}}
    ask = []
    for k, v in data["metrics"].items():
        old = cm.get(k)
        if old in ("", None):
            fill["metrics"][k] = v
        elif str(old) != str(v):
            ask.append(f"metrics.{k}: checklist {old} – công cụ {v}")
    for k, v in data["items"].items():
        old = ci.get(k) or {}
        if not old or (old.get("s") == "todo" and not (old.get("note") or "").strip()):
            fill["items"][k] = v
        elif old.get("s") != v["s"]:
            ask.append(f"items.{k}: checklist {old.get('s')} \"{old.get('note', '')[:60]}\" – công cụ {v['s']} \"{v['note'][:60]}\"")
    return fill, ask
