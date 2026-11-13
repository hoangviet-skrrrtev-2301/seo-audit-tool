"""Phân loại URL của website (dùng cho bộ lọc): loại trang + ngôn ngữ."""
import re
from urllib.parse import urlparse

LOAI = ["Trang chủ", "Sản phẩm / Dịch vụ", "Bảng giá", "Bài blog", "Blog – danh mục",
        "Giới thiệu / Liên hệ / FAQ", "Chính sách", "Landing", "Trang khác"]
NGON_NGU = {"vi": "🇻🇳 Tiếng Việt", "en": "🇬🇧 English"}

_RULES = [
    (r"^/(en/)?$", "Trang chủ"),
    (r"^/(san-pham|dich-vu|products|services|en/products|en/services)/", "Sản phẩm / Dịch vụ"),
    (r"^/(bang-gia|pricing|en/pricing)/", "Bảng giá"),
    (r"^/(en/)?blog/(page/\d+/|chu-de/|topics/|knowledge/|kien-thuc/|category/)?$", "Blog – danh mục"),
    (r"^/(en/)?blog/(chu-de|topics|knowledge|kien-thuc|category)/", "Blog – danh mục"),
    (r"^/(en/)?blog/[^/]+/$", "Bài blog"),
    (r"^/(chinh-sach|en/policies)/", "Chính sách"),
    (r"^/(ve-chung-toi|lien-he|cau-hoi-thuong-gap|en/about-us|en/contact|en/faq)/", "Giới thiệu / Liên hệ / FAQ"),
    (r"^/lp-", "Landing"),
]


def path_of(url):
    return urlparse(url).path or "/" if url.startswith("http") else (url or "/")


def loai_trang(url):
    p = path_of(url)
    for rx, name in _RULES:
        if re.search(rx, p):
            return name
    return "Trang khác"


def ngon_ngu(url):
    return "en" if path_of(url).startswith("/en/") or path_of(url) == "/en" else "vi"
