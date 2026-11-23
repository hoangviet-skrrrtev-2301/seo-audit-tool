"""Sửa cau-hinh.yaml từ giao diện (trang ⚙️ Cài đặt) – giữ nguyên ghi chú # và kiểu viết của file.

Mỗi lần lưu:
  1. kiểm tra giá trị (đường dẫn bắt đầu bằng /, regex hợp lệ, số trong khoảng cho phép)
  2. chép bản đang dùng vào du-lieu/sao-luu-cai-dat/cau-hinh-YYYYmmdd-HHMMSS.yaml (giữ 50 bản gần nhất)
  3. ghi ra file tạm, đọc thử bằng yaml.safe_load, rồi mới thay file thật (không bao giờ để file hỏng nửa chừng)
"""
import io
import re
import shutil
from datetime import datetime
from pathlib import Path

import yaml
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq
from ruamel.yaml.scalarstring import ScalarString

from .config import CONFIG_PATH, DATA_DIR

GIU_SAO_LUU = 50
PHAM_VI = {"noi_dung": "Nội dung", "title": "Title", "meta": "Meta", "schema": "Schema", "llms": "llms.txt"}
MUC_DO = ["loi", "canh_bao", "thong_tin"]


def backup_dir():
    return DATA_DIR / "sao-luu-cai-dat"


def _yaml():
    y = YAML()
    y.preserve_quotes = True
    y.indent(mapping=2, sequence=4, offset=2)
    y.width = 4096
    return y


def load_doc(path=None):
    with open(path or CONFIG_PATH, encoding="utf-8") as f:
        return _yaml().load(f)


# ---------------------------------------------------------------- kiểm tra
def _str_val(v):
    if v is None or (isinstance(v, float) and v != v):  # None hoặc float('nan') từ pandas data_editor
        return ""
    return str(v).strip()


def chuan_path(p):
    """'/blog/a/' giữ nguyên · 'https://ten-mien.com/blog/a/' → '/blog/a/' · chữ khác → None."""
    p = _str_val(p)
    if not p:
        return ""
    m = re.match(r"https?://[^/]+(/.*)?$", p)
    if m:
        p = m.group(1) or "/"
    return p if p.startswith("/") and " " not in p else None


def kiem_regex(rx, ten="Mẫu"):
    rx = _str_val(rx)
    if not rx:
        return ""
    try:
        re.compile(rx)
        return ""
    except re.error as e:
        return f"{ten} \"{rx}\" không hợp lệ: {e}"


def kiem_danh_sach_path(items, ten):
    """→ (danh sách đã chuẩn hoá, bỏ trùng, giữ thứ tự), lỗi."""
    out, bad = [], []
    for x in items:
        p = chuan_path(x)
        if p is None:
            bad.append(str(x))
        elif p and p not in out:
            out.append(p)
    return out, ([f"{ten}: \"{b}\" không phải đường dẫn (phải bắt đầu bằng / hoặc là URL đầy đủ)" for b in bad])


# ---------------------------------------------------------------- ghi
def _giu_kieu(old, new):
    """Giữ kiểu chuỗi cũ ("…" / '…') khi thay giá trị chữ."""
    if isinstance(old, ScalarString) and isinstance(new, str):
        return type(old)(new)
    return new


def _seq(items, flow=False):
    s = CommentedSeq(items)
    if flow:
        s.fa.set_flow_style()
    return s


def _set(doc, keys, value):
    node = doc
    for k in keys[:-1]:
        cur = node.get(k)
        if cur is None or not isinstance(cur, dict):
            m = CommentedMap()
            if isinstance(cur, str) and k == "lich_tu_dong" and cur.strip():
                m["che_do"] = cur.strip()
            node[k] = m
        node = node[k]
    last = keys[-1]
    old = node.get(last)
    if isinstance(value, list) and isinstance(old, list):
        flow = old.fa.flow_style() if hasattr(old, "fa") else False
        if all(not isinstance(v, dict) for v in value):
            value = _seq([_giu_kieu(old[0] if len(old) else None, v) for v in value], flow=bool(flow))
    node[last] = _giu_kieu(old, value)


def sao_luu(path=None, ly_do=""):
    """Chép file cài đặt hiện tại vào thư mục sao lưu → đường dẫn bản sao."""
    path = Path(path or CONFIG_PATH)
    d = backup_dir()
    d.mkdir(parents=True, exist_ok=True)
    # tên có micro-giây → xếp theo tên = xếp theo thời gian, kể cả 2 lần lưu trong cùng một giây
    dst = d / (f"cau-hinh-{datetime.now():%Y%m%d-%H%M%S-%f}" + (f"-{ly_do}" if ly_do else "") + ".yaml")
    shutil.copy2(path, dst)
    for old in sorted(d.glob("cau-hinh-*.yaml"))[:-GIU_SAO_LUU]:
        old.unlink()
    return dst


def luu(thay_doi, path=None, ly_do=""):
    """thay_doi: {("nguong", "meta_dai_toi_da"): 160, ("trang_chinh",): [...], …}.

    → (đường dẫn bản sao lưu, "") khi thành công; (None, lỗi) khi không lưu được (file thật không bị đụng tới).
    """
    path = Path(path or CONFIG_PATH)
    doc = load_doc(path)
    for keys, value in thay_doi.items():
        _set(doc, list(keys), value)
    buf = io.StringIO()
    _yaml().dump(doc, buf)
    text = buf.getvalue()
    try:
        check = yaml.safe_load(text)
    except yaml.YAMLError as e:
        return None, f"File sau khi sửa không đọc được: {e}"
    for keys, value in thay_doi.items():         # đọc lại đúng giá trị vừa ghi
        node = check
        for k in keys:
            node = (node or {}).get(k)
        if _thuan(node) != _thuan(value):
            return None, f"Ghi {'.'.join(keys)} không khớp sau khi đọc lại – chưa lưu."
    bk = sao_luu(path, ly_do)
    nl = "\r\n" if b"\r\n" in path.read_bytes() else "\n"     # giữ kiểu xuống dòng của file gốc
    tmp = path.with_suffix(".yaml.tmp")
    tmp.write_text(text, encoding="utf-8", newline=nl)
    tmp.replace(path)
    from . import phan_loai
    phan_loai.xoa_bo_nho_dem()
    return bk, ""


def _thuan(v):
    """So sánh giá trị sau khi đọc lại (bỏ kiểu ruamel)."""
    if isinstance(v, dict):
        return {str(k): _thuan(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_thuan(x) for x in v]
    if isinstance(v, str):
        return str(v)
    return v


def danh_sach_sao_luu():
    d = backup_dir()
    return sorted(d.glob("cau-hinh-*.yaml"), reverse=True) if d.exists() else []


def thoi_diem_sao_luu(p):
    """'cau-hinh-20261107-103015-123456-truoc-khoi-phuc.yaml' → (datetime, 'truoc-khoi-phuc')."""
    m = re.match(r"cau-hinh-(\d{8}-\d{6})(?:-\d+)?(?:-(.+))?\.yaml$", Path(p).name)
    if not m:
        return None, ""
    return datetime.strptime(m.group(1), "%Y%m%d-%H%M%S"), m.group(2) or ""


def khoi_phuc(ten, path=None):
    """Đưa một bản sao lưu trở lại làm file cài đặt (sao lưu bản đang dùng trước)."""
    path = Path(path or CONFIG_PATH)
    src = backup_dir() / Path(ten).name
    if not src.exists():
        return "Không thấy bản sao lưu."
    try:
        yaml.safe_load(src.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        return f"Bản sao lưu bị hỏng: {e}"
    sao_luu(path, "truoc-khoi-phuc")
    shutil.copy2(src, path)
    from . import phan_loai
    phan_loai.xoa_bo_nho_dem()
    return ""


# ---------------------------------------------------------------- quy tắc nội dung
def quy_tac_tu_bang(rows):
    """Bảng trong giao diện → (danh sách quy tắc cho yaml, lỗi). rows: dict ten, cum_tu, pham_vi(list), chi_url, tru_url, muc_do."""
    out, errs = [], []
    for i, r in enumerate(rows, 1):
        ten = _str_val(r.get("ten"))
        cum = _str_val(r.get("cum_tu"))
        if not ten and not cum:
            continue
        if not ten or not cum:
            errs.append(f"Quy tắc dòng {i}: cần cả tên và cụm từ cần tìm.")
            continue
        for k, nhan in (("cum_tu", "Cụm từ"), ("chi_url", "Chỉ URL"), ("tru_url", "Trừ URL")):
            e = kiem_regex(r.get(k), f"Dòng {i} – {nhan}")
            if e:
                errs.append(e)
        pv = [p for p in (r.get("pham_vi") or []) if p in PHAM_VI] or ["noi_dung"]
        rule = CommentedMap()
        rule["ten"] = ten
        rule["cum_tu"] = cum
        rule["pham_vi"] = _seq(pv, flow=True)
        if _str_val(r.get("chi_url")):
            rule["chi_url"] = _str_val(r.get("chi_url"))
        if _str_val(r.get("tru_url")):
            rule["tru_url"] = _str_val(r.get("tru_url"))
        rule["muc_do"] = r.get("muc_do") if r.get("muc_do") in MUC_DO else "canh_bao"
        out.append(rule)
    return out, errs


def chuyen_huong_tu_bang(rows):
    out, errs = [], []
    for i, r in enumerate(rows, 1):
        tu, den = chuan_path(r.get("tu")), chuan_path(r.get("den"))
        if not tu and not den:
            continue
        if not tu or not den:
            errs.append(f"Chuyển hướng dòng {i}: cần cả URL cũ và URL đích (bắt đầu bằng /).")
            continue
        m = CommentedMap([("tu", tu), ("den", den)])
        m.fa.set_flow_style()
        out.append(m)
    return out, errs


def cap_vi_en_tu_bang(rows):
    out, errs = CommentedMap(), []
    for i, r in enumerate(rows, 1):
        vi, en = chuan_path(r.get("vi")), chuan_path(r.get("en"))
        if not vi and not en:
            continue
        if not vi or not en:
            errs.append(f"Cặp VI ↔ EN dòng {i}: cần cả đường dẫn VI và EN (bắt đầu bằng /).")
            continue
        out[vi] = en
    return out, errs


def phan_loai_tu_bang(rows):
    """Bảng quy tắc phân loại trang riêng → (danh sách dict {mau, loai}, lỗi)."""
    from .phan_loai import LOAI
    out, errs = [], []
    for i, r in enumerate(rows, 1):
        mau_raw = _str_val(r.get("mau"))
        loai_val = _str_val(r.get("loai"))
        if not mau_raw and not loai_val:
            continue
        if not mau_raw or not loai_val:
            errs.append(f"Phân loại trang dòng {i}: cần nhập cả Đường dẫn / Mẫu URL và chọn Loại trang.")
            continue
        if loai_val not in LOAI:
            errs.append(f"Phân loại trang dòng {i}: loại trang \"{loai_val}\" không hợp lệ.")
            continue
        # Nếu dán URL đầy đủ → đổi về đường dẫn /...
        p_norm = chuan_path(mau_raw)
        mau_clean = p_norm if p_norm else mau_raw
        e_rx = kiem_regex(mau_clean, f"Phân loại trang dòng {i}")
        if e_rx:
            errs.append(e_rx)
            continue
        m = CommentedMap([("mau", mau_clean), ("loai", loai_val)])
        m.fa.set_flow_style()
        out.append(m)
    return out, errs
