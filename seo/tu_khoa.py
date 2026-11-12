"""Từ khoá mục tiêu: danh sách do người dùng quản lý + số liệu Search Console theo kỳ (từ dữ liệu đã lưu theo ngày).

Vị trí = vị trí TRUNG BÌNH Search Console (theo lượt hiển thị), không phải một lần tìm cụ thể.
Từ khoá quá ít lượt tìm: Google ẩn → không có số.
"""
from collections import defaultdict
from datetime import datetime
from urllib.parse import urlparse

from .google_sync import _con

LOI, CANH_BAO, THONG_TIN = "loi", "canh_bao", "thong_tin"
KIEU_KHOP = {"chinh_xac": "Đúng từ khoá", "chua": "Có chứa cụm từ"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS tu_khoa (
    tu_khoa TEXT PRIMARY KEY, kieu TEXT, trang_dich TEXT, ghi_chu TEXT, them_luc TEXT
);
CREATE TABLE IF NOT EXISTS bo_tu_khoa (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ten TEXT, thi_truong TEXT, muc_tieu INTEGER, ghi_chu TEXT, them_luc TEXT,
    cot_hien_thi TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS tu_khoa_bo (
    bo_id INTEGER, tu_khoa TEXT, kieu TEXT, trang_dich TEXT, ghi_chu TEXT, them_luc TEXT, PRIMARY KEY (bo_id, tu_khoa)
);
"""
# Bộ từ khoá: mỗi bộ một thị trường (mã quốc gia Search Console, "" = mọi thị trường) + mục tiêu (top 3 / 10 / 20).
# Một từ khoá có thể nằm ở nhiều bộ (vd. cùng từ cho thị trường Việt Nam và Mỹ). Bảng tu_khoa cũ chỉ để chuyển dữ liệu.
MUC_TIEU = {3: "Top 3", 10: "Top 10 (trang 1)", 20: "Top 20"}

CHI_SO_BO = {
    "dat": "Số từ khoá đạt mục tiêu",
    "vi_tri": "Vị trí TB",
    "clicks": "Lượt nhấp",
    "impressions": "Lượt hiển thị",
    "ctr": "CTR %",
    "top3": "Top 3",
    "top10": "Top 10 (Trang 1)",
    "co_so": "Có số / tổng",
    "dung_trang": "Đúng trang đích",
    "onpage_dat": "Đạt chuẩn On-page (6/6)",
}
CHI_SO_BO_MAC_DINH = "dat"
SO_CHI_SO_NHANH_BO = 4

COT_BANG_TU_KHOA = [
    "Từ khoá",
    "Vị trí",
    "Kỳ trước",
    "Xu hướng",
    "Đạt",
    "Lượt nhấp",
    "Lượt hiển thị",
    "CTR %",
    "Số URL (GSC)",
    "Google xếp trang",
    "Các URL xếp hạng (GSC)",
    "Trang đích",
    "Đúng trang",
    "On-page",
    "Khớp",
    "Cách tìm khớp",
]

COT_MAC_DINH_TU_KHOA = list(COT_BANG_TU_KHOA)


def hop_le_chi_so_bo(code: str) -> bool:
    return str(code or "").strip() in CHI_SO_BO


def mac_dinh_hien_thi_bo(chi_so_chinh=CHI_SO_BO_MAC_DINH):
    """4 chỉ số xem nhanh mặc định của bộ từ khoá (luôn đặt chỉ số chính lên đầu)."""
    c = chi_so_chinh if hop_le_chi_so_bo(chi_so_chinh) else CHI_SO_BO_MAC_DINH
    base = [c, "dat", "top3", "vi_tri", "clicks", "impressions", "ctr"]
    out = []
    for k in base:
        if hop_le_chi_so_bo(k) and k not in out:
            out.append(k)
        if len(out) == SO_CHI_SO_NHANH_BO:
            break
    return out


# Gợi ý từ khoá chiến lược cho các trang chính (chưa chắc đã có lượt hiển thị) – chỉ là gợi ý, người dùng duyệt mới thêm.
GOI_Y_CHIEN_LUOC = [
    ("hdr merge", "chinh_xac", "/en/", "thuật ngữ chung + tên thương hiệu"),
    ("phần mềm chỉnh ảnh bất động sản", "chua", "/san-pham/", ""),
    ("chỉnh màu ảnh nội thất", "chua", "/san-pham/chinh-mau-noi-that/", "Mode 1"),
    ("ghép ảnh hdr bất động sản", "chua", "/san-pham/hdr-ket-hop-chinh-mau/", "Mode 2"),
    ("thay trời ảnh bất động sản", "chua", "/san-pham/thay-troi-hang-loat/", "Mode 3"),
    ("hậu kỳ ảnh bất động sản", "chua", "", "2 bài blog cùng chủ đề – theo dõi xem Google chọn bài nào"),
    ("real estate photo editing", "chua", "/en/products/", ""),
    ("sky replacement", "chua", "/en/products/sky-replacement/", ""),
    ("hdr photo editing", "chua", "", ""),
]


def _db():
    con = _con()
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(bo_tu_khoa)")}
    if "cot_hien_thi" not in cols:
        con.execute("ALTER TABLE bo_tu_khoa ADD COLUMN cot_hien_thi TEXT DEFAULT ''")
    if "chi_so_chinh" not in cols:
        con.execute(f"ALTER TABLE bo_tu_khoa ADD COLUMN chi_so_chinh TEXT DEFAULT '{CHI_SO_BO_MAC_DINH}'")
    if "chi_so_hien_thi" not in cols:
        con.execute("ALTER TABLE bo_tu_khoa ADD COLUMN chi_so_hien_thi TEXT DEFAULT ''")
    con.commit()
    # chuyển danh sách phẳng cũ (trước 06/11/2026) vào bộ "Chung"
    if con.execute("SELECT 1 FROM tu_khoa LIMIT 1").fetchone() and not con.execute(
            "SELECT 1 FROM tu_khoa_bo LIMIT 1").fetchone():
        now = datetime.now().isoformat(timespec="seconds")
        bid = con.execute("INSERT INTO bo_tu_khoa (ten, thi_truong, muc_tieu, ghi_chu, them_luc) VALUES (?,?,?,?,?)",
                          ("Chung", "", 10, "chuyển từ danh sách cũ", now)).lastrowid
        con.execute("INSERT INTO tu_khoa_bo SELECT ?, tu_khoa, kieu, trang_dich, ghi_chu, them_luc FROM tu_khoa", (bid,))
        con.execute("DELETE FROM tu_khoa")
        con.commit()
    return con


def set_chi_so_bo(bo_id, chi_so):
    c = chi_so if hop_le_chi_so_bo(chi_so) else CHI_SO_BO_MAC_DINH
    with _db() as con:
        con.execute("UPDATE bo_tu_khoa SET chi_so_chinh = ? WHERE id = ?", (c, int(bo_id)))


def get_chi_so_hien_thi_bo(bo):
    """Danh sách chỉ số hiển thị trên thẻ của bộ từ khoá (tối thiểu 4 chỉ số, chỉ số chính luôn đứng đầu)."""
    c = (bo.get("chi_so_chinh") if isinstance(bo, dict) else None) or CHI_SO_BO_MAC_DINH
    if not hop_le_chi_so_bo(c):
        c = CHI_SO_BO_MAC_DINH
    raw = (bo.get("chi_so_hien_thi") if isinstance(bo, dict) else "") or ""
    custom = [x.strip() for x in raw.split(",") if hop_le_chi_so_bo(x.strip())]
    if not custom:
        return mac_dinh_hien_thi_bo(c)
    out = [c] + [x for x in custom if x != c]
    if len(out) < SO_CHI_SO_NHANH_BO:
        for k in mac_dinh_hien_thi_bo(c):
            if k not in out:
                out.append(k)
            if len(out) == SO_CHI_SO_NHANH_BO:
                break
    return out


def set_chi_so_hien_thi_bo(bo_id, codes):
    """Lưu danh sách các chỉ số hiển thị của bộ từ khoá (rỗng = về 4 chỉ số mặc định)."""
    valid = []
    for c in (codes or []):
        c = str(c or "").strip()
        if hop_le_chi_so_bo(c) and c not in valid:
            valid.append(c)
    with _db() as con:
        con.execute("UPDATE bo_tu_khoa SET chi_so_hien_thi = ? WHERE id = ?", (",".join(valid), int(bo_id)))


def get_cot_hien_thi(bo):
    """Danh sách cột hiển thị trong bảng từ khoá của bộ `bo` (luôn giữ cột 'Từ khoá' đứng đầu)."""
    raw = (bo.get("cot_hien_thi") or "").strip() if isinstance(bo, dict) else ""
    if not raw:
        return list(COT_MAC_DINH_TU_KHOA)
    picked = [c.strip() for c in raw.split("|") if c.strip() in COT_BANG_TU_KHOA]
    if not picked:
        return list(COT_MAC_DINH_TU_KHOA)
    out = ["Từ khoá"]
    for c in picked:
        if c not in out:
            out.append(c)
    return out


def set_cot_hien_thi(bo_id, cols):
    """Lưu danh sách cột hiển thị cho bộ `bo_id` vào DB để giữ cố định qua các lần mở sau."""
    valid = ["Từ khoá"]
    for c in (cols or []):
        c = str(c or "").strip()
        if c in COT_BANG_TU_KHOA and c not in valid:
            valid.append(c)
    with _db() as con:
        con.execute("UPDATE bo_tu_khoa SET cot_hien_thi = ? WHERE id = ?", ("|".join(valid), int(bo_id)))


def list_sets():
    with _db() as con:
        return [dict(r) for r in con.execute(
            "SELECT b.*, (SELECT COUNT(*) FROM tu_khoa_bo k WHERE k.bo_id = b.id) n FROM bo_tu_khoa b ORDER BY b.id")]


def add_set(ten, thi_truong="", muc_tieu=10, ghi_chu=""):
    from .thi_truong import join_codes
    with _db() as con:
        return con.execute("INSERT INTO bo_tu_khoa (ten, thi_truong, muc_tieu, ghi_chu, them_luc, cot_hien_thi) VALUES (?,?,?,?,?,?)",
                           ((ten or "").strip() or "Bộ mới", join_codes(thi_truong), int(muc_tieu), ghi_chu or "",
                            datetime.now().isoformat(timespec="seconds"), "")).lastrowid


def update_set(bo_id, ten, thi_truong, muc_tieu, ghi_chu=""):
    from .thi_truong import join_codes
    with _db() as con:
        con.execute("UPDATE bo_tu_khoa SET ten = ?, thi_truong = ?, muc_tieu = ?, ghi_chu = ? WHERE id = ?",
                    ((ten or "").strip() or "Bộ", join_codes(thi_truong), int(muc_tieu), ghi_chu or "", bo_id))


def delete_set(bo_id):
    with _db() as con:
        con.execute("DELETE FROM tu_khoa_bo WHERE bo_id = ?", (bo_id,))
        con.execute("DELETE FROM bo_tu_khoa WHERE id = ?", (bo_id,))


def list_keywords(bo_id=None):
    with _db() as con:
        if bo_id is None:
            return [dict(r) for r in con.execute("SELECT * FROM tu_khoa_bo ORDER BY bo_id, them_luc, tu_khoa")]
        return [dict(r) for r in con.execute("SELECT * FROM tu_khoa_bo WHERE bo_id = ? ORDER BY them_luc, tu_khoa",
                                             (bo_id,))]


def parse_trang_dich(val, base="https://hdrmerge.com"):
    """Chuỗi 1 hoặc nhiều URL đích (phân tách bằng phẩy / chấm phẩy / xuống dòng, hoặc dán URL đầy đủ)
    → list đường dẫn chuẩn hoá bắt đầu bằng '/' không trùng."""
    if not val:
        return []
    from .theo_doi_url import chuan_path
    raw = val.replace("\n", ",").replace(";", ",").split(",") if isinstance(val, str) else list(val)
    out = []
    for p in raw:
        cp = chuan_path(str(p or "").strip(), base=base)
        if cp and cp not in out:
            out.append(cp)
    return out


def join_trang_dich(val, base="https://hdrmerge.com"):
    return ", ".join(parse_trang_dich(val, base=base))


def merge_trang_dich(old_val, new_val, base="https://hdrmerge.com"):
    """Gộp danh sách URL đích cũ và mới, giữ nguyên thứ tự và chống trùng lặp tuyệt đối."""
    old_list = parse_trang_dich(old_val, base=base)
    new_list = parse_trang_dich(new_val, base=base)
    out = list(old_list)
    for p in new_list:
        if p not in out:
            out.append(p)
    return ", ".join(out)


def add_keyword(kw, kieu="chinh_xac", trang_dich="", ghi_chu="", bo_id=None, gop_trang_dich=True):
    kw = " ".join((kw or "").lower().split())
    if not kw or bo_id is None:
        return False
    if kieu not in KIEU_KHOP:
        kieu = "chinh_xac"
    td = join_trang_dich(trang_dich) if trang_dich else ""
    with _db() as con:
        old = con.execute("SELECT * FROM tu_khoa_bo WHERE bo_id = ? AND tu_khoa = ?", (bo_id, kw)).fetchone()
        if old:
            old_td = old["trang_dich"] or ""
            final_td = merge_trang_dich(old_td, td) if gop_trang_dich else (td or old_td)
            final_gc = ghi_chu if ghi_chu else (old["ghi_chu"] or "")
            con.execute(
                "UPDATE tu_khoa_bo SET kieu = ?, trang_dich = ?, ghi_chu = ? WHERE bo_id = ? AND tu_khoa = ?",
                (kieu, final_td, final_gc, bo_id, kw),
            )
        else:
            con.execute("INSERT INTO tu_khoa_bo VALUES (?,?,?,?,?,?)",
                        (bo_id, kw, kieu, td, ghi_chu or "", datetime.now().isoformat(timespec="seconds")))
    return True


def parse_keywords_input(raw, default_kieu="chinh_xac", default_trang_dich="", default_ghi_chu=""):
    """Phân tích danh sách nhiều từ khoá nhập cùng lúc (mỗi dòng 1 từ khoá, hoặc phân tách bằng dấu phẩy / chấm phẩy).
    Hỗ trợ cú pháp mở rộng trên từng dòng: `từ khoá | /trang-dich-1/, /trang-dich-2/ | chinh_xac/chua | ghi chú`.
    Tự động chuẩn hoá chữ thường, gộp nhiều trang đích nếu cùng từ khoá xuất hiện nhiều dòng và chống trùng lặp URL."""
    if not raw:
        return []
    default_kieu = default_kieu if default_kieu in KIEU_KHOP else "chinh_xac"
    default_td = join_trang_dich(default_trang_dich) if default_trang_dich else ""
    lines = []
    if isinstance(raw, str):
        for line in raw.replace("\r\n", "\n").split("\n"):
            line = line.strip()
            if not line:
                continue
            if "|" in line:
                lines.append(line)
            else:
                for part in line.replace(";", ",").split(","):
                    if part.strip():
                        lines.append(part.strip())
    else:
        lines = list(raw)
    seen = {}
    for item in lines:
        if isinstance(item, dict):
            kw = " ".join((item.get("tu_khoa") or "").lower().split())
            kieu = item.get("kieu") if item.get("kieu") in KIEU_KHOP else default_kieu
            raw_td = item.get("trang_dich")
            td = join_trang_dich(raw_td) if (raw_td and str(raw_td).strip()) else default_td
            gc = (item.get("ghi_chu") if item.get("ghi_chu") is not None else default_ghi_chu) or ""
        else:
            parts = [p.strip() for p in str(item or "").split("|")]
            kw = " ".join((parts[0] if parts else "").lower().split())
            td = join_trang_dich(parts[1]) if len(parts) > 1 and parts[1] else default_td
            kieu = parts[2] if len(parts) > 2 and parts[2] in KIEU_KHOP else default_kieu
            gc = parts[3] if len(parts) > 3 and parts[3] else (default_ghi_chu or "")
        if not kw:
            continue
        if kw not in seen:
            seen[kw] = {"tu_khoa": kw, "kieu": kieu, "trang_dich": td, "ghi_chu": gc}
        else:
            if td:
                seen[kw]["trang_dich"] = merge_trang_dich(seen[kw]["trang_dich"], td)
            if gc and not seen[kw]["ghi_chu"]:
                seen[kw]["ghi_chu"] = gc
    return list(seen.values())


def add_keywords_bulk(bo_id, items, default_kieu="chinh_xac", default_trang_dich="", default_ghi_chu="",
                      cap_nhat_neu_co=False, gop_trang_dich=True):
    """Thêm nhiều từ khoá cùng lúc vào bộ `bo_id`, chống trùng lặp tuyệt đối (PRIMARY KEY bo_id, tu_khoa).
    Nếu từ khoá đã có và `gop_trang_dich=True`, tự động nối thêm trang đích mới vào danh sách trang đích của từ khoá đó
    (không ghi đè mất trang đích cũ và không trùng lặp URL).
    Trả về {them_moi, cap_nhat, bo_qua, danh_sach}."""
    if bo_id is None:
        return {"them_moi": 0, "cap_nhat": 0, "bo_qua": 0, "danh_sach": [], "added": 0, "updated": 0, "skipped": 0}
    parsed = parse_keywords_input(items, default_kieu=default_kieu, default_trang_dich=default_trang_dich,
                                  default_ghi_chu=default_ghi_chu)
    if not parsed:
        return {"them_moi": 0, "cap_nhat": 0, "bo_qua": 0, "danh_sach": [], "added": 0, "updated": 0, "skipped": 0}
    now = datetime.now().isoformat(timespec="seconds")
    them_moi = cap_nhat = bo_qua = 0
    with _db() as con:
        existing = {r["tu_khoa"]: dict(r) for r in con.execute(
            "SELECT * FROM tu_khoa_bo WHERE bo_id = ?", (bo_id,))}
        for it in parsed:
            kw = it["tu_khoa"]
            if kw not in existing:
                con.execute("INSERT INTO tu_khoa_bo VALUES (?,?,?,?,?,?)",
                            (bo_id, kw, it["kieu"], it["trang_dich"], it["ghi_chu"], now))
                existing[kw] = {"tu_khoa": kw, "kieu": it["kieu"], "trang_dich": it["trang_dich"], "ghi_chu": it["ghi_chu"]}
                them_moi += 1
            elif cap_nhat_neu_co or (it["trang_dich"] and not existing[kw].get("trang_dich")):
                old_td = existing[kw].get("trang_dich") or ""
                if gop_trang_dich:
                    td = merge_trang_dich(old_td, it["trang_dich"])
                else:
                    td = it["trang_dich"] or old_td
                gc = it["ghi_chu"] or existing[kw].get("ghi_chu") or ""
                kieu = it["kieu"] or existing[kw].get("kieu") or "chinh_xac"
                if td == old_td and gc == (existing[kw].get("ghi_chu") or "") and kieu == (existing[kw].get("kieu") or "chinh_xac"):
                    bo_qua += 1
                else:
                    con.execute("UPDATE tu_khoa_bo SET kieu = ?, trang_dich = ?, ghi_chu = ? WHERE bo_id = ? AND tu_khoa = ?",
                                (kieu, td, gc, bo_id, kw))
                    existing[kw]["trang_dich"] = td
                    existing[kw]["ghi_chu"] = gc
                    existing[kw]["kieu"] = kieu
                    cap_nhat += 1
            else:
                bo_qua += 1
    return {
        "them_moi": them_moi, "cap_nhat": cap_nhat, "bo_qua": bo_qua, "danh_sach": parsed,
        "added": them_moi, "updated": cap_nhat, "skipped": bo_qua,
    }


def remove_keywords(kws, bo_id):
    with _db() as con:
        con.executemany("DELETE FROM tu_khoa_bo WHERE bo_id = ? AND tu_khoa = ?", [(bo_id, k) for k in kws])


def update_keyword(bo_id, old, kw, kieu, trang_dich="", ghi_chu=""):
    """Sửa một từ khoá trong bộ (đổi chữ, kiểu khớp, trang đích, ghi chú). Trả lỗi (chuỗi) hoặc "" khi xong."""
    kw = " ".join((kw or "").lower().split())
    if not kw:
        return "từ khoá trống"
    if kieu not in KIEU_KHOP:
        kieu = "chinh_xac"
    td = join_trang_dich(trang_dich) if trang_dich else ""
    with _db() as con:
        row = con.execute("SELECT * FROM tu_khoa_bo WHERE bo_id = ? AND tu_khoa = ?", (bo_id, old)).fetchone()
        if not row:
            return f"không còn \"{old}\" trong bộ"
        if kw != old and con.execute("SELECT 1 FROM tu_khoa_bo WHERE bo_id = ? AND tu_khoa = ?", (bo_id, kw)).fetchone():
            return f"\"{kw}\" đã có trong bộ"
        con.execute("UPDATE tu_khoa_bo SET tu_khoa = ?, kieu = ?, trang_dich = ?, ghi_chu = ? WHERE bo_id = ? AND tu_khoa = ?",
                    (kw, kieu, td, ghi_chu or "", bo_id, old))
    return ""


def _match(kw, kieu):
    return (lambda q: q == kw) if kieu == "chinh_xac" else (lambda q: kw in q)


def _rows(a, b, country=""):
    if country:
        from .thi_truong import tk_rows
        return tk_rows(a, b, country)
    with _db() as con:
        return [dict(r) for r in con.execute(
            "SELECT date, query, page, clicks, impressions, pos_sum FROM gsc_ngay WHERE kieu = 'tk' AND date BETWEEN ? AND ?",
            (str(a), str(b)))]


def _collapse(rows, m):
    """Gộp các trang của cùng (ngày, cách tìm, quốc gia) như Google tính cho cả site:
    - Trong cùng 1 quốc gia: vị trí = trang đứng cao nhất, hiển thị = lớn nhất trong các trang, nhấp = cộng.
    - Giữa các quốc gia khác nhau (khi bộ chọn nhiều quốc gia): cộng nhấp, cộng hiển thị, vị trí trung bình có trọng số.
    - Đồng thời lưu chi tiết từng URL (clicks, impressions, pos_sum) để theo dõi 1 từ khoá dẫn tới nhiều URL."""
    by_cty = {}
    for r in rows:
        q = (r["query"] or "").lower()
        if not m(q) or not r["impressions"]:
            continue
        cty = r.get("country") or ""
        pos = r["pos_sum"] / r["impressions"]
        x = by_cty.setdefault((r["date"], q, cty),
                              {"clicks": 0, "impressions": 0, "position": None, "pages": {}, "page_stats": {}})
        x["clicks"] += r["clicks"]
        x["impressions"] = max(x["impressions"], r["impressions"])
        x["position"] = pos if x["position"] is None else min(x["position"], pos)
        page = urlparse((r["page"] or "").split("#")[0]).path or "/"
        x["pages"][page] = x["pages"].get(page, 0) + r["impressions"]
        pst = x["page_stats"].setdefault(page, {"clicks": 0, "impressions": 0, "pos_sum": 0.0})
        pst["clicks"] += r["clicks"]
        pst["impressions"] += r["impressions"]
        pst["pos_sum"] += r["pos_sum"]
    g = {}
    for (d, q, _cty), x in by_cty.items():
        y = g.setdefault((d, q), {"clicks": 0, "impressions": 0, "_ps": 0.0, "position": None,
                                  "pages": {}, "page_stats": {}})
        y["clicks"] += x["clicks"]
        y["impressions"] += x["impressions"]
        y["_ps"] += x["position"] * x["impressions"]
        for pg, imp in x["pages"].items():
            y["pages"][pg] = y["pages"].get(pg, 0) + imp
        for pg, pst in x["page_stats"].items():
            dst = y["page_stats"].setdefault(pg, {"clicks": 0, "impressions": 0, "pos_sum": 0.0})
            dst["clicks"] += pst["clicks"]
            dst["impressions"] += pst["impressions"]
            dst["pos_sum"] += pst["pos_sum"]
    for y in g.values():
        y["position"] = y["_ps"] / y["impressions"] if y["impressions"] else None
    return g


def _agg(rows, kw, kieu):
    c = i = 0
    ps = 0.0
    pages, queries = defaultdict(int), set()
    page_stats = defaultdict(lambda: {"clicks": 0, "impressions": 0, "pos_sum": 0.0})
    for (d, q), x in _collapse(rows, _match(kw, kieu)).items():
        c += x["clicks"]
        i += x["impressions"]
        ps += x["position"] * x["impressions"]
        for pg, n in x["pages"].items():
            pages[pg] += n
        for pg, pst in x.get("page_stats", {}).items():
            dst = page_stats[pg]
            dst["clicks"] += pst["clicks"]
            dst["impressions"] += pst["impressions"]
            dst["pos_sum"] += pst["pos_sum"]
        queries.add(q)
    pages_detail = [
        {"page": pg, "clicks": st["clicks"], "impressions": st["impressions"],
         "position": st["pos_sum"] / st["impressions"] if st["impressions"] else None}
        for pg, st in sorted(page_stats.items(), key=lambda kv: (-kv[1]["impressions"], -kv[1]["clicks"], kv[0]))
    ]
    top = pages_detail[0]["page"] if pages_detail else (max(pages.items(), key=lambda kv: kv[1])[0] if pages else "")
    return {"clicks": c, "impressions": i, "position": ps / i if i else None, "top_page": top,
            "pages": dict(pages), "pages_detail": pages_detail, "so_url": len(pages_detail),
            "queries": sorted(queries)}


def stats(cur, prev=None, keywords=None, country=""):
    """Số liệu từng từ khoá trong kỳ (+ kỳ so sánh), trên 1 hoặc nhiều thị trường (country "" = mọi thị trường)."""
    keywords = keywords if keywords is not None else list_keywords()
    rc = _rows(*cur, country)
    rp = _rows(*prev, country) if prev else []
    out = []
    for k in keywords:
        a = _agg(rc, k["tu_khoa"], k["kieu"])
        b = _agg(rp, k["tu_khoa"], k["kieu"]) if prev else {"clicks": 0, "impressions": 0, "position": None,
                                                            "pages": {}, "pages_detail": [], "so_url": 0}
        out.append({**k, "cur": a, "prev": b})
    return out


def alerts(st_rows, drop=3.0):
    """Cảnh báo: tụt > drop bậc, mất khỏi kết quả, Google xếp sai trang đích."""
    out = []

    def add(url, muc_do, ma, mo_ta, chi_tiet=""):
        out.append({"url": url or "(từ khoá)", "muc_do": muc_do, "nhom": "Từ khoá mục tiêu", "ma": ma,
                    "mo_ta": mo_ta, "chi_tiet": chi_tiet})

    for k in st_rows:
        a, b, kw = k["cur"], k["prev"], k["tu_khoa"]
        if a["position"] and b.get("position") and a["position"] - b["position"] > drop:
            add(a["top_page"], CANH_BAO, "tk-tut", f"\"{kw}\" tụt từ vị trí {b['position']:.1f} → {a['position']:.1f}",
                f"Nhấp {b['clicks']} → {a['clicks']} · hiển thị {b['impressions']} → {a['impressions']}. "
                "Xem mục Hồ sơ trang của trang đích: nội dung / title / meta có đổi không.")
        elif not a["impressions"] and b.get("impressions"):
            add(b.get("top_page"), CANH_BAO, "tk-mat", f"\"{kw}\" không còn lượt hiển thị nào trong kỳ này",
                f"Kỳ trước: {b['impressions']} hiển thị, vị trí {b['position']:.1f}.")
        targets = parse_trang_dich(k.get("trang_dich"))
        if targets and a["top_page"] and a["top_page"] not in targets:
            add(a["top_page"], CANH_BAO, "tk-sai-trang",
                f"\"{kw}\": Google đang xếp trang {a['top_page']} thay vì trang đích {', '.join(targets)}",
                "Tăng liên kết nội bộ về trang đích với chữ neo là từ khoá; trang đang xếp hạng nên trỏ link về trang "
                "đích. Không tự gộp / đổi URL.")
        if not a["impressions"] and not b.get("impressions"):
            add(targets[0] if targets else (k.get("trang_dich") or ""), THONG_TIN, "tk-chua-co",
                f"\"{kw}\" chưa có lượt hiển thị nào (chưa xếp hạng hoặc quá ít lượt tìm nên Google ẩn)")
    return out


def goi_y_quoc_gia_bo(bo_id=None, a=None, b=None, limit=40):
    """Gợi ý các quốc gia có truy vấn thực tế cho các từ khoá trong bộ `bo_id` (tự động phát hiện quốc gia mới cho
    từ khoá EN / VI từ bảng gsc_qg) → [(mã, hiển thị, nhấp)]."""
    from .thi_truong import quoc_gia_tu_khoa
    kws = list_keywords(bo_id) if bo_id is not None else []
    return quoc_gia_tu_khoa(kws if kws else None, a=a, b=b, limit=limit)


def series(kw, kieu, a, b, country=""):
    """Theo ngày: {date, clicks, impressions, ps} của một từ khoá (ps = tổng vị trí × hiển thị)."""
    g = defaultdict(lambda: [0, 0, 0.0])
    for (d, q), v in _collapse(_rows(a, b, country), _match(kw, kieu)).items():
        x = g[d]
        x[0] += v["clicks"]
        x[1] += v["impressions"]
        x[2] += v["position"] * v["impressions"]
    return [{"date": d, "clicks": x[0], "impressions": x[1], "ps": x[2]} for d, x in sorted(g.items())]


def suggestions(a, b, limit=30, country="", bo_id=None):
    """Từ khoá có lượt hiển thị trong kỳ (trên thị trường) mà bộ chưa theo dõi → [{query, impressions, …}]."""
    have = {k["tu_khoa"] for k in list_keywords(bo_id)}
    agg = defaultdict(lambda: [0, 0, 0.0, defaultdict(int)])
    for r in _rows(a, b, country):
        q = (r["query"] or "").lower()
        if q in have:
            continue
        x = agg[q]
        x[0] += r["impressions"]
        x[1] += r["clicks"]
        x[2] += r["pos_sum"]
        x[3][urlparse(r["page"]).path or "/"] += r["impressions"]
    rows = [{"query": q, "impressions": x[0], "clicks": x[1], "position": x[2] / x[0] if x[0] else None,
             "page": max(x[3].items(), key=lambda kv: kv[1])[0]} for q, x in agg.items()]
    return sorted(rows, key=lambda r: -r["impressions"])[:limit]


def tom_tat_bo(rows, muc_tieu=10):
    """Tóm tắt một bộ: số từ có số, top 3 / top 10, đạt mục tiêu, vị trí TB (theo hiển thị), nhấp, hiển thị, CTR %, đúng trang đích (+ kỳ trước)."""
    co_td = sum(1 for k in rows if parse_trang_dich(k.get("trang_dich")))

    def part(key):
        pos = [k[key]["position"] for k in rows if k[key].get("position")]
        imp = sum(k[key].get("impressions", 0) for k in rows if k[key].get("position"))
        ps = sum(k[key]["position"] * k[key]["impressions"] for k in rows if k[key].get("position"))
        clk = sum(k[key].get("clicks", 0) for k in rows)
        imp_all = sum(k[key].get("impressions", 0) for k in rows)
        dung = sum(
            1 for k in rows
            if parse_trang_dich(k.get("trang_dich")) and (k[key].get("top_page") or "") in parse_trang_dich(k.get("trang_dich"))
        )
        return {
            "co_so": len(pos),
            "top3": sum(p <= 3 for p in pos),
            "top10": sum(p <= 10 for p in pos),
            "dat": sum(p <= muc_tieu for p in pos),
            "vi_tri": ps / imp if imp else None,
            "clicks": clk,
            "impressions": imp_all,
            "ctr": (clk / imp_all * 100.0) if imp_all else 0.0,
            "dung_trang": dung,
        }

    return {"n": len(rows), "co_trang_dich": co_td, "cur": part("cur"), "prev": part("prev")}
