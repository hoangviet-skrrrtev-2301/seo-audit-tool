"""Phân loại URL của website (dùng cho bộ lọc, bản đồ liên kết, kiểm toán GEO & nhóm gợi ý): loại trang + ngôn ngữ.

Kết hợp 2 lớp thông minh (vận hành < 1 ms nhờ bộ nhớ đệm RAM theo bản quét & cấu hình dự án):
  - Lớp 2 (Ưu tiên 1): Quy tắc phân loại riêng của dự án (`phan_loai_trang` trong `cau-hinh.yaml`).
  - Lớp 1A (Ưu tiên 2): Bộ quy tắc đường dẫn rõ nghĩa chuẩn Tiếng Việt & Tiếng Anh mở rộng (kết hợp kiểm tra Schema
    `CollectionPage` để tách chuẩn xác Trang danh mục chuyên mục khỏi Bài viết lẻ trong `/blog/...`).
  - Lớp 1B (Ưu tiên 3): Nhận diện tự động qua Tín hiệu bên trong trang (`schema_types` JSON-LD & tên Sitemap con như
    `post-sitemap.xml`, `product-sitemap.xml`, `category-sitemap.xml`) — giúp các dự án dùng cấu trúc URL phẳng
    (`/%postname%/`) hoặc đường dẫn khác ngành vẫn phân loại chính xác mà không bị dồn hết vào `Trang khác`.
"""
import json
import re
from urllib.parse import urlparse

LOAI = [
    "Trang chủ",
    "Sản phẩm / Dịch vụ",
    "Bảng giá",
    "Bài blog",
    "Blog – danh mục",
    "Giới thiệu / Liên hệ / FAQ",
    "Chính sách",
    "Landing",
    "Trang khác",
]
NGON_NGU = {"vi": "🇻🇳 Tiếng Việt", "en": "🇬🇧 English"}

# Tầng 2A: Đường dẫn rõ nghĩa chắc chắn (kiểm tra trước để các trang như /bang-gia/ không bị Schema sản phẩm kéo nhầm)
_PATH_RULES_FIXED = [
    (re.compile(r"^/([a-z]{2}(-[a-z]{2})?/)?$", re.I), "Trang chủ"),
    (re.compile(r"^/([a-z]{2}/)?(bang-gia|bao-gia|gia-dich-vu|goi-cuoc|pricing|plans)(/|$)", re.I), "Bảng giá"),
    (re.compile(r"^/([a-z]{2}/)?(chinh-sach|dieu-khoan|bao-mat|hoan-tien|quyen-rieng-tu|policies|policy|privacy|terms|refund|legal|cookie)(-|/|$)", re.I), "Chính sách"),
    (re.compile(r"^/([a-z]{2}/)?(ve-chung-toi|gioi-thieu|lien-he|cau-hoi-thuong-gap|hoi-dap|tro-giup|about-us|about|contact-us|contact|faq|faqs|help-center)(/|$)", re.I), "Giới thiệu / Liên hệ / FAQ"),
    (re.compile(r"^/([a-z]{2}/)?(lp-|landing/|landing-|khuyen-mai/|uu-dai/|promo/)", re.I), "Landing"),
    (re.compile(r"^/([a-z]{2}/)?(chuyen-muc|danh-muc|chu-de|category|categories|tag|tags|topics|product-category|collections)(/|$)", re.I), "Blog – danh mục"),
    (re.compile(r"^/([a-z]{2}/)?(san-pham|dich-vu|giai-phap|khoa-hoc|cua-hang|ung-dung|cong-cu|products|product|services|service|solutions|courses|shop)(/|$)", re.I), "Sản phẩm / Dịch vụ"),
]

# Tầng 2B: Nhánh nội dung Blog / Tin tức / Kiến thức / Cẩm nang
_RX_BLOG_INDEX = re.compile(
    r"^/([a-z]{2}/)?(blog|tin-tuc|kien-thuc|cam-nang|bai-viet|news|insights|guides|articles)/(page/\d+/|(chu-de|chuyen-muc|danh-muc|topics|knowledge|kien-thuc|category|tag|tags)(/.*)?$)?$",
    re.I,
)
_RX_BLOG_SUB = re.compile(
    r"^/([a-z]{2}/)?(blog|tin-tuc|kien-thuc|cam-nang|bai-viet|news|insights|guides|articles)/.+",
    re.I,
)

_SCHEMA_ARTICLE = {"BlogPosting", "Article", "NewsArticle", "TechArticle", "ScholarlyArticle"}
_SCHEMA_PRODUCT = {"Product", "SoftwareApplication", "WebApplication", "MobileApplication", "Service", "Course"}
_SCHEMA_CATEGORY = {"CollectionPage", "SearchResultsPage"}
_SCHEMA_INFO = {"AboutPage", "ContactPage", "FAQPage"}

_CACHE = {
    "sig": None,
    "custom_rules": [],
    "signals": {},
}


def xoa_bo_nho_dem():
    """Xoá bộ nhớ đệm phân loại khi người dùng vừa lưu quy tắc mới hoặc chuyển đổi dự án."""
    _CACHE["sig"] = None
    _CACHE["custom_rules"] = []
    _CACHE["signals"] = {}


def _compile_custom_rule(mau: str):
    s = (mau or "").strip()
    if not s:
        return None
    # Nếu người dùng gõ đường dẫn thuần (không chứa ký tự regex đặc biệt) → khớp theo tiền tố đường dẫn
    if s.startswith("/") and not any(ch in s for ch in "^$*+?[]()|\\"):
        if s.endswith("/"):
            rx_str = "^" + re.escape(s[:-1]) + "(/|$)"
        else:
            rx_str = "^" + re.escape(s) + "(/|$)"
        return re.compile(rx_str, re.I)
    try:
        return re.compile(s, re.I)
    except re.error:
        return None


def _load_context():
    """Nạp và lưu đệm (RAM) quy tắc riêng trong `cau-hinh.yaml` + tín hiệu Schema/Sitemap của bản quét mới nhất."""
    from . import config, store

    cfg_path = config.CONFIG_PATH
    db_path = store.DB_PATH
    try:
        cfg_mtime = cfg_path.stat().st_mtime_ns if cfg_path.exists() else 0
    except OSError:
        cfg_mtime = 0
    try:
        db_mtime = db_path.stat().st_mtime_ns if db_path.exists() else 0
    except OSError:
        db_mtime = 0

    sig = (str(cfg_path), cfg_mtime, str(db_path), db_mtime)
    if _CACHE["sig"] == sig:
        return _CACHE

    custom_compiled = []
    try:
        cfg = config.load_config(cfg_path) if cfg_path.exists() else {}
        for item in (cfg.get("phan_loai_trang") or []):
            if not isinstance(item, dict):
                continue
            loai = (item.get("loai") or "").strip()
            rx = _compile_custom_rule(item.get("mau") or "")
            if rx and loai in LOAI:
                custom_compiled.append((rx, loai))
    except Exception:  # noqa: BLE001
        pass

    signals = {}
    if db_path.exists():
        try:
            with store.connect() as con:
                row = con.execute(
                    "SELECT id, meta_json FROM runs WHERE mode = 'full' ORDER BY id DESC LIMIT 1"
                ).fetchone()
                if not row:
                    row = con.execute("SELECT id, meta_json FROM runs ORDER BY id DESC LIMIT 1").fetchone()
                if row:
                    meta = json.loads(row["meta_json"] or "{}")
                    sm_map = meta.get("sitemap_sources") or {}
                    for p_sm, sm_name in sm_map.items():
                        signals[p_sm] = {"schema_types": set(), "sitemap": str(sm_name or "").lower(), "noindex": False}
                    for pr in con.execute("SELECT data_json FROM pages WHERE run_id = ?", (row["id"],)):
                        d = json.loads(pr["data_json"] or "{}")
                        p_path = d.get("path")
                        if p_path and (d.get("status") == 200 and not d.get("chuyen_huong")):
                            entry = signals.setdefault(p_path, {"schema_types": set(), "sitemap": "", "noindex": False})
                            entry["schema_types"] = set(d.get("schema_types") or [])
                            entry["noindex"] = bool(d.get("noindex"))
        except Exception:  # noqa: BLE001
            pass

    _CACHE["sig"] = sig
    _CACHE["custom_rules"] = custom_compiled
    _CACHE["signals"] = signals
    return _CACHE


def path_of(url):
    if not url:
        return "/"
    s = str(url).strip()
    if s.startswith(("http://", "https://")):
        return urlparse(s).path or "/"
    return s.split("#", 1)[0].split("?", 1)[0] or "/"


def _classify_by_signals(stypes: set, sm_name: str, is_noindex: bool = False) -> str | None:
    """Phân loại dựa trên Schema JSON-LD và tên Sitemap con (phục vụ URL phẳng /%postname%/ hoặc đường dẫn riêng)."""
    if stypes:
        if stypes & _SCHEMA_ARTICLE:
            return "Bài blog"
        if (stypes & _SCHEMA_CATEGORY) and not is_noindex:
            return "Blog – danh mục"
        if stypes & _SCHEMA_PRODUCT:
            return "Sản phẩm / Dịch vụ"
        if stypes & _SCHEMA_INFO:
            return "Giới thiệu / Liên hệ / FAQ"
    if sm_name:
        if any(k in sm_name for k in ("category", "cat-sitemap", "product_cat", "tag", "topic", "collection")):
            return "Blog – danh mục"
        if any(k in sm_name for k in ("post-sitemap", "blog", "article", "news")):
            return "Bài blog"
        if any(k in sm_name for k in ("product", "service", "course")):
            return "Sản phẩm / Dịch vụ"
    return None


def loai_trang(url, rec: dict = None, custom_rules: list = None):
    """Trả về tên loại trang trong `LOAI` cho `url` (hoặc đường dẫn).
    Có thể truyền trực tiếp `rec` (bản ghi trang đang xử lý) khi chạy trên dữ liệu chưa lưu DB."""
    p = path_of(url)
    ctx = _load_context()

    # 1. Ưu tiên 1: Quy tắc riêng do người dùng cấu hình cho dự án
    if custom_rules is not None:
        rules_to_use = []
        for item in custom_rules:
            if isinstance(item, dict):
                rx = _compile_custom_rule(item.get("mau") or "")
                nm = (item.get("loai") or "").strip()
                if rx and nm in LOAI:
                    rules_to_use.append((rx, nm))
            elif isinstance(item, (tuple, list)) and len(item) == 2:
                rx, nm = item
                if isinstance(rx, str):
                    rx = _compile_custom_rule(rx)
                if rx and nm in LOAI:
                    rules_to_use.append((rx, nm))
    else:
        rules_to_use = ctx["custom_rules"]
    for rx, name in rules_to_use:
        if rx.search(p):
            return name

    # Lấy tín hiệu Schema & Sitemap của trang (từ `rec` truyền vào hoặc từ bộ nhớ đệm bản quét gần nhất)
    if rec is not None:
        stypes = set(rec.get("schema_types") or [])
        sm_name = str(rec.get("_sitemap") or (ctx["signals"].get(p) or {}).get("sitemap") or "").lower()
        is_noindex = bool(rec.get("noindex"))
    else:
        sig_p = ctx["signals"].get(p) or {}
        stypes = sig_p.get("schema_types") or set()
        sm_name = sig_p.get("sitemap") or ""
        is_noindex = bool(sig_p.get("noindex"))

    # 2. Ưu tiên 2: Đường dẫn đặc thù rõ nghĩa
    for rx, name in _PATH_RULES_FIXED:
        if rx.search(p):
            return name

    if _RX_BLOG_INDEX.search(p):
        return "Blog – danh mục"
    if _RX_BLOG_SUB.search(p):
        # Phân biệt trang chuyên mục nằm ngay dưới /blog/<chuyen-muc>/ (có CollectionPage) với bài viết thật
        if (stypes & _SCHEMA_CATEGORY) and not (stypes & _SCHEMA_ARTICLE):
            return "Blog – danh mục"
        if sm_name and any(k in sm_name for k in ("category", "cat-sitemap", "tag", "topic")):
            return "Blog – danh mục"
        return "Bài blog"

    # 3. Ưu tiên 3: Tín hiệu bên trong trang (Schema JSON-LD & Sitemap con cho URL phẳng /%postname%/)
    by_sig = _classify_by_signals(stypes, sm_name, is_noindex=is_noindex)
    if by_sig:
        return by_sig

    return "Trang khác"


def ngon_ngu(url):
    p = path_of(url)
    return "en" if p.startswith("/en/") or p == "/en" else "vi"
