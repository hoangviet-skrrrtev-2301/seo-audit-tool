"""Tuỳ biến Biểu tượng công cụ (Logo trên thanh bên & Favicon tab trình duyệt) theo mùa hoặc tải ảnh riêng.

Mọi lựa chọn và ảnh riêng được lưu ở thư mục `du-lieu/` (đã nằm trong .gitignore).
"""
import base64
import json
from pathlib import Path

from . import config

MAU_BIEU_TUONG = {
    "cao_bac_cuc": {
        "ten": "Cáo Bắc Cực (Mùa đông)",
        "svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1d4ed8"/><stop offset="100%" stop-color="#0f172a"/>
    </linearGradient>
    <linearGradient id="fur" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#e2e8f0"/>
    </linearGradient>
  </defs>
  <rect x="2" y="2" width="60" height="60" rx="15" fill="url(#bg)"/>
  <path d="M16 30 L13 13 C13 10.5 16 9.5 18.2 11.2 L29 20 Z" fill="url(#fur)"/>
  <path d="M48 30 L51 13 C51 10.5 48 9.5 45.8 11.2 L35 20 Z" fill="url(#fur)"/>
  <path d="M18 25 L16.3 14.8 L24.5 20.5 Z" fill="#cbd5e1"/>
  <path d="M46 25 L47.7 14.8 L39.5 20.5 Z" fill="#cbd5e1"/>
  <path d="M12 31 C12 20 21 16 32 16 C43 16 52 20 52 31 C52 40 43 48 32 53 C21 48 12 40 12 31 Z" fill="url(#fur)"/>
  <ellipse cx="23.5" cy="33" rx="2.7" ry="3.1" fill="#0f172a"/>
  <ellipse cx="40.5" cy="33" rx="2.7" ry="3.1" fill="#0f172a"/>
  <circle cx="24.4" cy="32" r="0.95" fill="#ffffff"/>
  <circle cx="41.4" cy="32" r="0.95" fill="#ffffff"/>
  <path d="M28.3 43.2 C28.3 41.8 35.7 41.8 35.7 43.2 C35.7 44.8 33.4 46.6 32 46.6 C30.6 46.6 28.3 44.8 28.3 43.2 Z" fill="#0f172a"/>
  <path d="M29.2 48.2 Q32 50.2 34.8 48.2" fill="none" stroke="#475569" stroke-width="1.6" stroke-linecap="round"/>
</svg>""",
    },
    "noel": {
        "ten": "Cây thông Noel (Giáng sinh)",
        "svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#991b1b"/><stop offset="100%" stop-color="#450a0a"/>
    </linearGradient>
  </defs>
  <rect x="2" y="2" width="60" height="60" rx="15" fill="url(#bg)"/>
  <polygon points="32,12 20,29 44,29" fill="#16a34a"/>
  <polygon points="32,22 16,40 48,40" fill="#15803d"/>
  <polygon points="32,32 13,50 51,50" fill="#166534"/>
  <rect x="28" y="50" width="8" height="7" rx="1.5" fill="#92400e"/>
  <circle cx="32" cy="11" r="3.6" fill="#facc15"/>
  <circle cx="26" cy="27" r="2.2" fill="#f87171"/><circle cx="38" cy="36" r="2.2" fill="#facc15"/>
  <circle cx="24" cy="44" r="2.2" fill="#60a5fa"/><circle cx="40" cy="46" r="2.2" fill="#f87171"/>
</svg>""",
    },
    "mua_xuan": {
        "ten": "Hoa Đào (Tết / Mùa xuân)",
        "svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#ec4899"/><stop offset="100%" stop-color="#9d174d"/>
    </linearGradient>
  </defs>
  <rect x="2" y="2" width="60" height="60" rx="15" fill="url(#bg)"/>
  <g transform="translate(32,32)">
    <ellipse cx="0" cy="-14" rx="8.5" ry="11.5" fill="#fdf2f8"/>
    <ellipse cx="0" cy="-14" rx="8.5" ry="11.5" fill="#fce7f3" transform="rotate(72)"/>
    <ellipse cx="0" cy="-14" rx="8.5" ry="11.5" fill="#fdf2f8" transform="rotate(144)"/>
    <ellipse cx="0" cy="-14" rx="8.5" ry="11.5" fill="#fce7f3" transform="rotate(216)"/>
    <ellipse cx="0" cy="-14" rx="8.5" ry="11.5" fill="#fdf2f8" transform="rotate(288)"/>
    <circle cx="0" cy="0" r="6" fill="#facc15"/>
    <circle cx="0" cy="0" r="2.5" fill="#ea580c"/>
  </g>
</svg>""",
    },
    "mua_he": {
        "ten": "Mặt trời biển xanh (Mùa hè)",
        "svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#0ea5e9"/><stop offset="100%" stop-color="#0369a1"/>
    </linearGradient>
  </defs>
  <rect x="2" y="2" width="60" height="60" rx="15" fill="url(#bg)"/>
  <circle cx="32" cy="27" r="11" fill="#fde047"/>
  <g stroke="#fef08a" stroke-width="2.6" stroke-linecap="round">
    <line x1="32" y1="9" x2="32" y2="13"/><line x1="18" y1="15" x2="21" y2="18"/>
    <line x1="46" y1="15" x2="43" y2="18"/><line x1="14" y1="27" x2="18" y2="27"/>
    <line x1="46" y1="27" x2="50" y2="27"/>
  </g>
  <path d="M8 44 Q16 38 24 44 T40 44 T56 44 L56 56 Q56 60 50 60 L14 60 Q8 60 8 56 Z" fill="#38bdf8" opacity="0.85"/>
  <path d="M8 50 Q16 45 24 50 T40 50 T56 50 L56 58 Q56 60 50 60 L14 60 Q8 60 8 58 Z" fill="#e0f2fe" opacity="0.65"/>
</svg>""",
    },
    "mua_thu": {
        "ten": "Lá phong đỏ (Mùa thu)",
        "svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#f59e0b"/><stop offset="100%" stop-color="#9a3412"/>
    </linearGradient>
  </defs>
  <rect x="2" y="2" width="60" height="60" rx="15" fill="url(#bg)"/>
  <path d="M32 10 L36 22 L46 18 L42 29 L53 33 L41 39 L44 46 L34 44 L34 54 L30 54 L30 44 L20 46 L23 39 L11 33 L22 29 L18 18 L28 22 Z" fill="#fff7ed"/>
</svg>""",
    },
    "seo_co_dien": {
        "ten": "Huy hiệu SEO cổ điển",
        "svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#2563eb"/><stop offset="100%" stop-color="#1d4ed8"/>
    </linearGradient>
  </defs>
  <rect x="2" y="2" width="60" height="60" rx="15" fill="url(#bg)"/>
  <text x="32" y="40" text-anchor="middle" fill="#ffffff" font-family="Arial, sans-serif" font-size="22" font-weight="800" letter-spacing="-0.5">SEO</text>
</svg>""",
    },
}

MAC_DINH = "cao_bac_cuc"
_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml"}


def _root_data_dir() -> Path:
    d = config.ROOT / "du-lieu"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _pref_file() -> Path:
    return _root_data_dir() / "bieu-tuong.json"


def _doc_pref() -> dict:
    p = _pref_file()
    if p.exists():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {"kieu": "mau", "ma": MAC_DINH, "file": ""}


def _ghi_pref(d: dict) -> None:
    _pref_file().write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def svg_data_uri(svg_text: str) -> str:
    b64 = base64.b64encode(svg_text.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def _sync_favicon_svg(svg_text: str) -> Path:
    p = _root_data_dir() / "favicon-hien-tai.svg"
    try:
        if not p.exists() or p.read_text(encoding="utf-8") != svg_text:
            p.write_text(svg_text, encoding="utf-8")
    except Exception:
        pass
    return p


def chon_mau(ma: str) -> bool:
    if ma not in MAU_BIEU_TUONG:
        return False
    _ghi_pref({"kieu": "mau", "ma": ma, "file": ""})
    _sync_favicon_svg(MAU_BIEU_TUONG[ma]["svg"])
    return True


def luu_anh_rieng(data_bytes: bytes, filename: str) -> tuple[bool, str]:
    ext = Path(filename or "").suffix.lower()
    if ext not in _MIME:
        return False, "Chỉ hỗ trợ ảnh định dạng .png, .jpg, .webp hoặc .svg."
    if not data_bytes or len(data_bytes) > 2 * 1024 * 1024:
        return False, "Ảnh trống hoặc vượt quá 2 MB."
    d = _root_data_dir()
    for old in d.glob("logo-rieng.*"):
        try:
            old.unlink()
        except OSError:
            pass
    dst = d / f"logo-rieng{ext}"
    dst.write_bytes(data_bytes)
    _ghi_pref({"kieu": "anh", "ma": _doc_pref().get("ma") or MAC_DINH, "file": dst.name})
    return True, "Đã cập nhật biểu tượng riêng (Logo & Favicon)."


def lay_hien_tai() -> dict:
    """Trả `{"kieu": "mau"|"anh", "ma": str, "ten": str, "data_uri": str, "page_icon": str}`."""
    pf = _doc_pref()
    if pf.get("kieu") == "anh" and pf.get("file"):
        f = _root_data_dir() / pf["file"]
        if f.is_file():
            ext = f.suffix.lower()
            mime = _MIME.get(ext, "image/png")
            b64 = base64.b64encode(f.read_bytes()).decode("ascii")
            return {
                "kieu": "anh",
                "ma": pf.get("ma") or MAC_DINH,
                "ten": f"Ảnh riêng ({f.name})",
                "data_uri": f"data:{mime};base64,{b64}",
                "page_icon": str(f),
            }
    ma = pf.get("ma") if pf.get("ma") in MAU_BIEU_TUONG else MAC_DINH
    svg = MAU_BIEU_TUONG[ma]["svg"]
    fav = _sync_favicon_svg(svg)
    return {
        "kieu": "mau",
        "ma": ma,
        "ten": MAU_BIEU_TUONG[ma]["ten"],
        "data_uri": svg_data_uri(svg),
        "page_icon": str(fav) if fav.exists() else "🦊",
    }
