"""Quản lý đa dự án / nhiều Website trên cùng một công cụ SEO.

- Danh sách dự án lưu tại `du-lieu/du-an.json` (không đẩy lên GitHub).
- Mỗi dự án `<ma>` có thư mục dữ liệu độc lập:
  - `du-lieu/du-an/<ma>/cau-hinh.yaml` (cấu hình riêng của website đó)
  - `du-lieu/du-an/<ma>/seo.db` (kho dữ liệu SQLite riêng: bản quét, GSC, GA4, từ khoá, nhóm URL, báo cáo)
  - `bao-cao/<ma>/` (thư mục xuất file Excel riêng)
- Khi biến môi trường `SEO_DATA_DIR` hoặc `SEO_CONFIG` được đặt (chạy kiểm thử tự động), giữ nguyên đường dẫn kiểm thử.
"""
import json
import os
import re
import shutil
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from ruamel.yaml import YAML

from . import config

ROOT_DATA_DIR = config.ROOT / "du-lieu"
ROOT_REPORT_DIR = config.ROOT / "bao-cao"
PROJECTS_FILE = ROOT_DATA_DIR / "du-an.json"
PROJECTS_DIR = ROOT_DATA_DIR / "du-an"
TEMPLATE_CONFIG = config.ROOT / "cau-hinh.yaml"

_yaml = YAML()
_yaml.preserve_quotes = True
_yaml.width = 120


def _is_test_env():
    return bool(os.environ.get("SEO_DATA_DIR") or os.environ.get("SEO_CONFIG"))


def slugify(text):
    """'Dự án Thương mại (ten-mien.com)' → 'du-an-thuong-mai-ten-mien-com'."""
    s = (text or "").strip().lower().replace("đ", "d")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:48] or "website"


def chuan_base_url(url):
    """Chuẩn hoá URL trang chủ: 'example.com/' → 'https://example.com'."""
    s = (url or "").strip()
    if not s:
        return ""
    if not s.startswith(("http://", "https://")):
        s = "https://" + s
    u = urlparse(s)
    if not u.netloc:
        return ""
    return f"{u.scheme}://{u.netloc}".rstrip("/")


def _read_registry():
    if not PROJECTS_FILE.exists():
        return {"dang_chon": "", "danh_sach": []}
    try:
        data = json.loads(PROJECTS_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {"dang_chon": "", "danh_sach": []}
        data.setdefault("dang_chon", "")
        data.setdefault("danh_sach", [])
        return data
    except (OSError, ValueError):
        return {"dang_chon": "", "danh_sach": []}


def _write_registry(data):
    ROOT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    PROJECTS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def danh_sach():
    """Trả về danh sách các dự án website đã thiết lập: [{ma, ten, base, ...}]."""
    reg = _read_registry()
    out = list(reg.get("danh_sach") or [])
    # Luôn tôn trọng dữ liệu gốc nếu dự án đầu tiên trùng với cau-hinh.yaml + seo.db ở thư mục gốc
    if out and not _is_test_env() and TEMPLATE_CONFIG.exists() and (ROOT_DATA_DIR / "seo.db").exists():
        try:
            cfg_root = config.load_config(TEMPLATE_CONFIG)
            root_base = chuan_base_url(((cfg_root.get("sites") or {}).get("live") or {}).get("base", ""))
            for item in out:
                if chuan_base_url(item.get("base", "")) == root_base and "dung_goc" not in item:
                    item["dung_goc"] = True
        except Exception:
            pass
    # Nếu người dùng sửa trực tiếp file cau-hinh.yaml ở thư mục gốc mà chưa có du-an.json → tự nhận diện
    if not out and not PROJECTS_FILE.exists() and not _is_test_env() and TEMPLATE_CONFIG.exists():
        try:
            cfg = config.load_config(TEMPLATE_CONFIG)
            base = ((cfg.get("sites") or {}).get("live") or {}).get("base", "").strip()
            if base:
                ten = ((cfg.get("sites") or {}).get("live") or {}).get("ten") or urlparse(base).netloc or base
                ma = slugify(urlparse(base).netloc or ten)
                g = cfg.get("google") or {}
                item = {
                    "ma": ma,
                    "ten": ten,
                    "base": base.rstrip("/"),
                    "local_base": ((cfg.get("sites") or {}).get("local") or {}).get("base", "").strip(),
                    "gsc_site_url": g.get("gsc_site_url") or "",
                    "ga4_property_id": str(g.get("ga4_property_id") or ""),
                    "su_kien_chinh_ga4": g.get("su_kien_chinh_ga4") or "cta_click",
                    "tu_khoa_thuong_hieu": g.get("tu_khoa_thuong_hieu") or "",
                    "dung_goc": True,
                }
                return [item]
        except Exception:
            pass
    return out


_ACTIVE_MA_MEM = None


def _kiem_tra_regex_thuong_hieu(pattern: str) -> str:
    """Trả thông báo lỗi nếu biểu thức Regex từ khoá thương hiệu không hợp lệ, hoặc '' nếu hợp lệ."""
    s = (pattern or "").strip()
    if not s:
        return ""
    try:
        re.compile(s, re.I)
        return ""
    except re.error as exc:
        return f"Mẫu Từ khoá thương hiệu (Regex) không hợp lệ: {exc}"


def dang_chon():
    """Trả về dict của dự án website đang được chọn (hoặc None nếu chưa thiết lập website nào)."""
    ds = danh_sach()
    if not ds:
        return None
    reg = _read_registry()
    cur_ma = _ACTIVE_MA_MEM or reg.get("dang_chon")
    found = next((x for x in ds if x["ma"] == cur_ma), None)
    return found or ds[0]


def chua_co_website():
    """True nếu công cụ mới tải về và chưa có bất kỳ website nào được thiết lập."""
    if _is_test_env():
        return False
    p = dang_chon()
    return not p or not (p.get("base") or "").strip()


def duong_dan_du_an(ma, dung_goc=False):
    """Trả về (data_dir, config_path, report_dir) của dự án `ma`."""
    if dung_goc:
        return ROOT_DATA_DIR, TEMPLATE_CONFIG, ROOT_REPORT_DIR
    d = PROJECTS_DIR / ma
    return d, d / "cau-hinh.yaml", ROOT_REPORT_DIR / ma


def doc_cau_hinh_du_an(ma):
    """Đọc cấu hình cau-hinh.yaml của một dự án bất kỳ theo `ma` mà không làm đổi dự án đang mở."""
    ds = danh_sach()
    proj = next((x for x in ds if x["ma"] == ma), None)
    if not proj:
        return {}
    _, cfg_path, _ = duong_dan_du_an(ma, dung_goc=proj.get("dung_goc", False))
    if not cfg_path.exists():
        return {}
    try:
        return config.load_config(cfg_path)
    except Exception:
        return {}


def thong_ke_nhanh(ma):
    """Đọc nhanh số lượng bản quét, ngày quét gần nhất và dung lượng DB của một dự án bất kỳ (không đổi dự án đang mở)."""
    import sqlite3
    ds = danh_sach()
    proj = next((x for x in ds if x["ma"] == ma), None)
    if not proj:
        return {"so_ban_quet": 0, "so_url": 0, "lan_quet_cuoi": "", "db_mb": 0.0}
    d_dir, _, _ = duong_dan_du_an(ma, dung_goc=proj.get("dung_goc", False))
    db_file = d_dir / "seo.db"
    if not db_file.exists():
        return {"so_ban_quet": 0, "so_url": 0, "lan_quet_cuoi": "", "db_mb": 0.0}
    try:
        mb = round(db_file.stat().st_size / 1e6, 2)
    except OSError:
        mb = 0.0
    try:
        from . import store as _store
        with _store.open_db(db_file) as con:
            cnt = con.execute("SELECT COUNT(*) c FROM runs").fetchone()["c"]
            last = con.execute("SELECT started, n_pages FROM runs ORDER BY id DESC LIMIT 1").fetchone()
        return {
            "so_ban_quet": int(cnt or 0),
            "so_url": int(last["n_pages"] or 0) if last else 0,
            "lan_quet_cuoi": (last["started"] or "") if last else "",
            "db_mb": mb,
        }
    except Exception:
        return {"so_ban_quet": 0, "so_url": 0, "lan_quet_cuoi": "", "db_mb": mb}


def kich_hoat(ma=None, ghi_file=True):
    """Chuyển toàn bộ các mô-đun của công cụ sang làm việc với dự án `ma` (hoặc dự án đang chọn).
    Khi `ghi_file=False` (khôi phục ngữ cảnh của tab đang mở / @st.fragment), chỉ cập nhật biến đường dẫn trong bộ nhớ."""
    global _ACTIVE_MA_MEM
    if _is_test_env():
        return None
    ds = danh_sach()
    if not ds:
        _ACTIVE_MA_MEM = None
        return None
    reg = _read_registry()
    if ma and any(x["ma"] == ma for x in ds):
        if ghi_file and reg.get("dang_chon") != ma and reg.get("danh_sach"):
            reg["dang_chon"] = ma
            _write_registry(reg)
        target_ma = ma
    else:
        target_ma = _ACTIVE_MA_MEM if (not ghi_file and _ACTIVE_MA_MEM and any(x["ma"] == _ACTIVE_MA_MEM for x in ds)) else reg.get("dang_chon")
    proj = next((x for x in ds if x["ma"] == target_ma), ds[0])
    _ACTIVE_MA_MEM = proj["ma"]
    d_dir, cfg_path, rep_dir = duong_dan_du_an(proj["ma"], dung_goc=proj.get("dung_goc", False))
    d_dir.mkdir(parents=True, exist_ok=True)
    rep_dir.mkdir(parents=True, exist_ok=True)
    if not cfg_path.exists() and TEMPLATE_CONFIG.exists():
        shutil.copyfile(TEMPLATE_CONFIG, cfg_path)
        _ghi_cau_hinh_du_an(cfg_path, proj, khoi_tao_moi=not proj.get("dung_goc", False))
    _cap_nhat_bien_duong_dan(d_dir, cfg_path, rep_dir)
    return proj


def _cap_nhat_bien_duong_dan(d_dir: Path, cfg_path: Path, rep_dir: Path):
    """Đồng bộ biến đường dẫn trên mọi mô-đun đã nạp."""
    config.DATA_DIR = d_dir
    config.CONFIG_PATH = cfg_path
    config.REPORT_DIR = rep_dir

    from . import cai_dat, core, excel, geo, phan_loai, store, tu_dong
    store.DATA_DIR = d_dir
    store.DB_PATH = d_dir / "seo.db"
    cai_dat.DATA_DIR = d_dir
    cai_dat.CONFIG_PATH = cfg_path
    core.DATA_DIR = d_dir
    core.LOCK_PATH = d_dir / "dang-chay.lock"
    excel.REPORT_DIR = rep_dir
    geo.DATA_DIR = d_dir
    geo.GEO_DIR = d_dir / "geo"
    tu_dong.DATA_DIR = d_dir
    tu_dong.STATE = d_dir / "tu-dong.json"
    tu_dong.LOG = d_dir / "tu-dong.jsonl"
    phan_loai.xoa_bo_nho_dem()


def _ghi_cau_hinh_du_an(cfg_path: Path, proj: dict, trang_chinh=None, khoi_tao_moi=False):
    """Cập nhật thông tin dự án vào file cau-hinh.yaml của dự án đó (giữ nguyên chú thích #).
    Khi `khoi_tao_moi=True` (tạo website mới độc lập), tự động làm sạch các quy tắc/URL đặc thù từ file mẫu gốc."""
    is_new_file = not cfg_path.exists()
    if is_new_file and TEMPLATE_CONFIG.exists():
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(TEMPLATE_CONFIG, cfg_path)
    with open(cfg_path, encoding="utf-8") as f:
        doc = _yaml.load(f)
    base = chuan_base_url(proj.get("base", ""))
    host = urlparse(base).netloc if base else ""
    ten = (proj.get("ten") or host or "Website chính").strip()
    local_base = chuan_base_url(proj.get("local_base", ""))
    is_clean_init = bool((khoi_tao_moi or is_new_file) and not proj.get("dung_goc", False))

    doc.setdefault("sites", {})
    doc["sites"].setdefault("live", {})
    doc["sites"]["live"]["ten"] = f"{ten} ({host})" if host and host not in ten else ten
    doc["sites"]["live"]["base"] = base
    doc["sites"]["live"]["verify_ssl"] = True

    doc["sites"].setdefault("local", {})
    doc["sites"]["local"]["ten"] = f"Bản thử nghiệm ({ten})"
    doc["sites"]["local"]["base"] = local_base
    doc["sites"]["local"]["verify_ssl"] = False

    doc.setdefault("quet", {})
    doc["quet"]["user_agent"] = f"Mozilla/5.0 (compatible; SEOMonitorBot/1.0; +{base}/)" if base else "Mozilla/5.0 (compatible; SEOMonitorBot/1.0)"
    if "doc_js_chrome" in proj and proj.get("doc_js_chrome") is not None:
        doc["quet"]["doc_js_chrome"] = bool(proj["doc_js_chrome"])
    elif is_clean_init and "doc_js_chrome" not in doc["quet"]:
        doc["quet"]["doc_js_chrome"] = False
    if "ngon_ngu_site" in proj and proj.get("ngon_ngu_site"):
        doc["ngon_ngu_site"] = str(proj["ngon_ngu_site"]).strip().lower()
    if "tam_gac_en" in proj and proj.get("tam_gac_en") is not None:
        doc["tam_gac_en"] = bool(proj["tam_gac_en"])
    elif is_clean_init:
        doc["tam_gac_en"] = False

    if isinstance(proj.get("lich_tu_dong"), dict):
        doc.setdefault("lich_tu_dong", {})
        for k_l, v_l in proj["lich_tu_dong"].items():
            doc["lich_tu_dong"][k_l] = v_l
    elif proj.get("che_do_lich"):
        doc.setdefault("lich_tu_dong", {})
        doc["lich_tu_dong"]["che_do"] = str(proj["che_do_lich"]).strip().lower()
    elif is_clean_init and "lich_tu_dong" not in doc:
        doc["lich_tu_dong"] = {"che_do": "mac_dinh"}

    if is_clean_init:
        doc["trang_co_y_noindex"] = []
        doc["chuyen_huong_bat_buoc"] = []
        doc["quy_tac_noi_dung"] = []
        doc["cap_vi_en"] = {}
        if "phan_loai_trang" in doc:
            doc["phan_loai_trang"] = []
        doc.setdefault("schema", {})
        doc["schema"]["ten_mong_doi"] = {
            "Organization": "",
            "SoftwareApplication": "",
        }
        if not trang_chinh:
            trang_chinh = ["/"]

    if trang_chinh:
        clean_paths = []
        for p in trang_chinh:
            s = (p or "").strip()
            if not s:
                continue
            if s.startswith(("http://", "https://")):
                s = urlparse(s).path or "/"
            if not s.startswith("/"):
                s = "/" + s
            if s not in clean_paths:
                clean_paths.append(s)
        if "/" not in clean_paths:
            clean_paths.insert(0, "/")
        doc["trang_chinh"] = clean_paths
        doc.setdefault("cwv", {})
        doc["cwv"]["trang"] = list(clean_paths[:20])

    doc.setdefault("google", {})
    gsc_site = (proj.get("gsc_site_url") or "").strip()
    if not gsc_site and base:
        gsc_site = f"{base}/"
    doc["google"]["gsc_site_url"] = gsc_site
    doc["google"]["ga4_property_id"] = str(proj.get("ga4_property_id") or "").replace("properties/", "").strip()
    from .google_data import parse_su_kien_chinh as _parse_sk, parse_su_kien_phu as _parse_sk_phu
    sk_list = _parse_sk(proj.get("su_kien_chinh_ga4") or "cta_click")
    sk_val = ", ".join(sk_list) or "cta_click"
    doc["google"]["su_kien_chinh_ga4"] = sk_val
    doc["google"]["su_kien_chinh"] = sk_val
    if "su_kien_phu_ga4" in proj or is_clean_init:
        sk_phu_list = [x for x in _parse_sk_phu(proj.get("su_kien_phu_ga4") or "") if x not in set(sk_list)]
        doc["google"]["su_kien_phu_ga4"] = ", ".join(sk_phu_list)
    if "tu_khoa_thuong_hieu" in proj or is_clean_init:
        doc["google"]["tu_khoa_thuong_hieu"] = (proj.get("tu_khoa_thuong_hieu") or "").strip()

    with open(cfg_path, "w", encoding="utf-8") as f:
        _yaml.dump(doc, f)


def tao_moi(ten, base, local_base="", gsc_site_url="", ga4_property_id="",
            su_kien_chinh_ga4="cta_click", su_kien_phu_ga4="", tu_khoa_thuong_hieu="", trang_chinh=None, ngon_ngu_site="tu_dong",
            tam_gac_en=False, che_do_lich="mac_dinh", lich_tu_dong=None, doc_js_chrome=False):
    """Tạo một dự án website mới, khởi tạo cau-hinh.yaml riêng và kích hoạt ngay.
    Trả về (proj_dict, loi_str)."""
    base_clean = chuan_base_url(base)
    if not base_clean:
        return None, "Vui lòng nhập URL trang chủ hợp lệ (ví dụ: https://ten-mien-cua-ban.com)."
    host = urlparse(base_clean).netloc
    ten_clean = (ten or host).strip()
    reg = _read_registry()
    ds = reg.get("danh_sach") or []

    # Nếu trước đó có dự án dùng thư mục gốc thì đưa vào danh sách trước
    if not ds:
        existing = danh_sach()
        if existing:
            ds = existing

    base_slug = slugify(host or ten_clean)
    ma = base_slug
    idx = 2
    existing_ids = {x["ma"] for x in ds}
    while ma in existing_ids:
        ma = f"{base_slug}-{idx}"
        idx += 1

    gsc_clean = (gsc_site_url or "").strip() or f"{base_clean}/"
    ga4_clean = str(ga4_property_id or "").replace("properties/", "").strip()
    from .google_data import parse_su_kien_chinh as _parse_sk, parse_su_kien_phu as _parse_sk_phu
    sk_list = _parse_sk(su_kien_chinh_ga4 or "cta_click")
    sk_clean = ", ".join(sk_list) or "cta_click"
    sk_phu_clean = ", ".join([x for x in _parse_sk_phu(su_kien_phu_ga4 or "") if x not in set(sk_list)])
    brand_clean = (tu_khoa_thuong_hieu or "").strip()
    err_rx = _kiem_tra_regex_thuong_hieu(brand_clean)
    if err_rx:
        return None, err_rx

    cd_lich_clean = str(che_do_lich or "mac_dinh").strip().lower()
    if cd_lich_clean not in ("mac_dinh", "tuy_chinh", "tat"):
        cd_lich_clean = "mac_dinh"

    proj = {
        "ma": ma,
        "ten": ten_clean,
        "base": base_clean,
        "local_base": chuan_base_url(local_base),
        "gsc_site_url": gsc_clean,
        "ga4_property_id": ga4_clean,
        "su_kien_chinh_ga4": sk_clean,
        "su_kien_phu_ga4": sk_phu_clean,
        "tu_khoa_thuong_hieu": brand_clean,
        "ngon_ngu_site": str(ngon_ngu_site or "tu_dong").strip().lower(),
        "tam_gac_en": bool(tam_gac_en),
        "che_do_lich": cd_lich_clean,
        "doc_js_chrome": bool(doc_js_chrome),
        "tao_luc": datetime.now().isoformat(timespec="seconds"),
    }
    if isinstance(lich_tu_dong, dict):
        proj["lich_tu_dong"] = dict(lich_tu_dong)
        if proj["lich_tu_dong"].get("che_do") in ("mac_dinh", "tuy_chinh", "tat"):
            proj["che_do_lich"] = proj["lich_tu_dong"]["che_do"]
    d_dir, cfg_path, rep_dir = duong_dan_du_an(ma)
    d_dir.mkdir(parents=True, exist_ok=True)
    rep_dir.mkdir(parents=True, exist_ok=True)
    _ghi_cau_hinh_du_an(cfg_path, proj, trang_chinh=trang_chinh or ["/"], khoi_tao_moi=True)

    ds.append(proj)
    reg["danh_sach"] = ds
    reg["dang_chon"] = ma
    _write_registry(reg)
    kich_hoat(ma)
    return proj, ""


def cap_nhat(ma, **fields):
    """Cập nhật thông tin dự án `ma` (ten, base, local_base, gsc_site_url, ga4_property_id, su_kien_chinh_ga4, tu_khoa_thuong_hieu, che_do_lich)."""
    reg = _read_registry()
    ds = reg.get("danh_sach") or danh_sach()
    proj = next((x for x in ds if x["ma"] == ma), None)
    if not proj:
        return None, "Không tìm thấy dự án."
    if "base" in fields:
        b = chuan_base_url(fields["base"])
        if not b:
            return None, "URL trang chủ không hợp lệ."
        proj["base"] = b
    if "local_base" in fields:
        proj["local_base"] = chuan_base_url(fields["local_base"])
    if "tu_khoa_thuong_hieu" in fields and fields["tu_khoa_thuong_hieu"] is not None:
        err_rx = _kiem_tra_regex_thuong_hieu(str(fields["tu_khoa_thuong_hieu"]))
        if err_rx:
            return None, err_rx
    from .google_data import parse_su_kien_chinh as _parse_sk, parse_su_kien_phu as _parse_sk_phu
    for k in ("ten", "gsc_site_url", "ga4_property_id", "su_kien_chinh_ga4", "su_kien_phu_ga4", "tu_khoa_thuong_hieu", "ngon_ngu_site"):
        if k in fields and fields[k] is not None:
            val_k = str(fields[k]).strip()
            if k == "su_kien_chinh_ga4":
                val_k = ", ".join(_parse_sk(val_k or "cta_click")) or "cta_click"
            elif k == "su_kien_phu_ga4":
                chinh_set = set(_parse_sk(proj.get("su_kien_chinh_ga4") or "cta_click"))
                val_k = ", ".join([x for x in _parse_sk_phu(val_k) if x not in chinh_set])
            proj[k] = val_k
    if "tam_gac_en" in fields and fields["tam_gac_en"] is not None:
        proj["tam_gac_en"] = bool(fields["tam_gac_en"])
    if "doc_js_chrome" in fields and fields["doc_js_chrome"] is not None:
        proj["doc_js_chrome"] = bool(fields["doc_js_chrome"])
    if "che_do_lich" in fields and fields["che_do_lich"] is not None:
        cd_l = str(fields["che_do_lich"]).strip().lower()
        if cd_l in ("mac_dinh", "tuy_chinh", "tat"):
            proj["che_do_lich"] = cd_l
    if "lich_tu_dong" in fields and isinstance(fields["lich_tu_dong"], dict):
        proj["lich_tu_dong"] = dict(fields["lich_tu_dong"])
        if proj["lich_tu_dong"].get("che_do") in ("mac_dinh", "tuy_chinh", "tat"):
            proj["che_do_lich"] = proj["lich_tu_dong"]["che_do"]
    reg["danh_sach"] = ds
    if not reg.get("dang_chon"):
        reg["dang_chon"] = ma
    _write_registry(reg)
    _, cfg_path, _ = duong_dan_du_an(ma, dung_goc=proj.get("dung_goc", False))
    _ghi_cau_hinh_du_an(cfg_path, proj, trang_chinh=fields.get("trang_chinh"))
    if reg.get("dang_chon") == ma:
        kich_hoat(ma)
    return proj, ""


def xoa(ma, xoa_du_lieu=False):
    """Gỡ dự án `ma` khỏi danh sách theo dõi (nếu xoa_du_lieu=True thì xoá cả thư mục dữ liệu của dự án đó,
    trừ dự án dùng thư mục gốc không bao giờ bị xoá dữ liệu)."""
    global _ACTIVE_MA_MEM
    reg = _read_registry()
    old_list = reg.get("danh_sach") or danh_sach()
    target = next((x for x in old_list if x["ma"] == ma), None)
    is_root_proj = bool(target and target.get("dung_goc"))
    ds = [x for x in old_list if x["ma"] != ma]
    reg["danh_sach"] = ds
    if reg.get("dang_chon") == ma:
        reg["dang_chon"] = ds[0]["ma"] if ds else ""
    if _ACTIVE_MA_MEM == ma:
        _ACTIVE_MA_MEM = reg["dang_chon"] or None
    _write_registry(reg)
    if xoa_du_lieu and not is_root_proj:
        d_dir, _, rep_dir = duong_dan_du_an(ma, dung_goc=False)
        if d_dir.exists() and d_dir.resolve() != ROOT_DATA_DIR.resolve():
            shutil.rmtree(d_dir, ignore_errors=True)
        if rep_dir.exists() and rep_dir.resolve() != (config.ROOT / "bao-cao").resolve():
            shutil.rmtree(rep_dir, ignore_errors=True)
    if reg["dang_chon"]:
        kich_hoat(reg["dang_chon"])
    else:
        _ACTIVE_MA_MEM = None
        _cap_nhat_bien_duong_dan(ROOT_DATA_DIR, TEMPLATE_CONFIG, config.ROOT / "bao-cao")


def chuyen_du_an_state(session_state):
    """Dọn các khoá lựa chọn tạm trong st.session_state khi chuyển đổi sang website khác,
    để giao diện nạp lại đúng dữ liệu đã lưu của website vừa chọn.
    Hàm này luôn được gọi trong callback on_change hoặc ngay đầu script trước khi khởi tạo widget."""
    keep_prefixes = (
        "da-chon-select", "_active_du_an", "_pending_du_an", "_pending_cd_msg", "_goto_pending",
        "nav", "web-tab", "cd-tab", "gsc-tab", "lk-tab", "tk-tab", "tdu-tab",
    )
    for k in list(session_state.keys()):
        if not k.startswith(keep_prefixes):
            session_state.pop(k, None)
