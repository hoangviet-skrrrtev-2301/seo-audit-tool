"""Theo dõi URL theo NHÓM (giống bộ từ khoá): mỗi nhóm một thị trường + mục tiêu vị trí; số liệu Search Console
theo URL (nhấp, hiển thị, CTR, vị trí TB) theo kỳ + so kỳ trước, cảnh báo URL tụt."""
from collections import defaultdict
from datetime import datetime
import json
from urllib.parse import urlparse

from .google_sync import _con
from .phan_loai import loai_trang, ngon_ngu
from .thi_truong import trang_rows

SCHEMA = """
CREATE TABLE IF NOT EXISTS nhom_url (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ten TEXT, thi_truong TEXT, muc_tieu INTEGER, ghi_chu TEXT, them_luc TEXT
);
CREATE TABLE IF NOT EXISTS url_nhom (nhom_id INTEGER, path TEXT, them_luc TEXT, PRIMARY KEY (nhom_id, path));
"""

# Nhóm gợi ý tạo nhanh: (tên, điều kiện loại trang, ngôn ngữ, thị trường gợi ý)
GOI_Y = [
    ("Trang bán hàng – VI", ("Trang chủ", "Sản phẩm / Dịch vụ", "Bảng giá"), "vi", "vnm"),
    ("Trang bán hàng – EN", ("Trang chủ", "Sản phẩm / Dịch vụ", "Bảng giá"), "en", ""),
    ("Blog – VI", ("Bài blog",), "vi", "vnm"),
    ("Blog – EN", ("Bài blog",), "en", ""),
]


# Chỉ số theo dõi của nhóm URL (Đợt ④ + nâng cấp theo dõi sâu giống GA4):
# - GSC (theo thị trường của nhóm): clicks, impressions, ctr, vi_tri, dat
# - GA4 (theo trang trên toàn site, mọi nguồn khách): su_kien (cta_click), nguoi_bam, thoi_gian_tb, phien, ty_le_tuong_tac
CHI_SO = {
    "su_kien": "Sự kiện chính (cta_click)",
    "clicks": "Lượt nhấp",
    "impressions": "Lượt hiển thị",
    "ctr": "CTR %",
    "vi_tri": "Vị trí TB",
    "dat": "Số URL đạt mục tiêu",
    "thoi_gian_tb": "Thời gian TB trên trang",
    "phien": "Phiên truy cập (GA4)",
    "ty_le_tuong_tac": "Tỷ lệ tương tác % (GA4)",
    "nguoi_bam": "Người bấm sự kiện chính",
}
CHI_SO_MAC_DINH = "clicks"
SO_CHI_SO_NHANH = 4


def _danh_sach_su_kien_cfg(cfg=None):
    """Đọc danh sách sự kiện chính từ cau-hinh.yaml hiện tại."""
    try:
        if cfg is None:
            from .config import load_config
            cfg = load_config()
        from .google_data import gcfg
        return gcfg(cfg).get("su_kien_chinh_list") or ["cta_click"]
    except Exception:
        return ["cta_click"]


def _danh_sach_su_kien_phu_cfg(cfg=None):
    """Đọc danh sách sự kiện hành vi quan tâm mua hàng (lớp phụ) từ cau-hinh.yaml."""
    try:
        if cfg is None:
            from .config import load_config
            cfg = load_config()
        from .google_data import gcfg
        return gcfg(cfg).get("su_kien_phu_list") or []
    except Exception:
        return []


def danh_sach_chi_so(cfg=None) -> dict:
    """Trả về dict mã chỉ số → nhãn hiển thị, tự động cập nhật theo các sự kiện GA4 trong Cài đặt.
    Tách rạch ròi 2 lớp:
    - Lớp 1 (Chuyển đổi chính): 'su_kien' (tổng) + 'ev:<ten>' ('Sự kiện: <ten>')
    - Lớp 2 (Hành vi quan tâm mua hàng – không cộng vào Sự kiện chính): 'ev:<ten>' ('Quan tâm: <ten>')
    """
    sk_list = _danh_sach_su_kien_cfg(cfg)
    sk_phu = _danh_sach_su_kien_phu_cfg(cfg)
    lbl_all = f"Sự kiện chính ({sk_list[0]})" if len(sk_list) == 1 else f"Tổng sự kiện chính ({', '.join(sk_list)})"
    out = {"su_kien": lbl_all}
    if len(sk_list) > 1:
        for ev in sk_list:
            out[f"ev:{ev}"] = f"Sự kiện: {ev}"
    for ev in sk_phu:
        if f"ev:{ev}" not in out:
            out[f"ev:{ev}"] = f"Quan tâm: {ev}"
    for k, v in CHI_SO.items():
        if k != "su_kien":
            out[k] = v
    return out


def hop_le_chi_so(code: str, cfg=None) -> bool:
    code = str(code or "").strip()
    return bool(code and (code in CHI_SO or code in danh_sach_chi_so(cfg) or code.startswith("ev:")))


def fmt_thoi_gian(sec):
    """Định dạng số giây thành chuỗi dễ đọc (vd: 45s, 1p 20s)."""
    if sec is None:
        return "–"
    s = max(0, int(round(float(sec))))
    if s < 60:
        return f"{s}s"
    m, r = divmod(s, 60)
    return f"{m}p {r:02d}s" if r else f"{m}p"


def mac_dinh_hien_thi(chi_so_chinh=CHI_SO_MAC_DINH):
    """4 chỉ số xem nhanh mặc định của nhóm (luôn đặt chỉ số chính lên đầu)."""
    c = chi_so_chinh if hop_le_chi_so(chi_so_chinh) else CHI_SO_MAC_DINH
    if c == "su_kien" or c.startswith("ev:"):
        base = [c, "clicks", "impressions", "thoi_gian_tb"]
    elif c in ("thoi_gian_tb", "phien", "ty_le_tuong_tac"):
        base = [c, "clicks", "impressions", "ty_le_tuong_tac" if c != "ty_le_tuong_tac" else "thoi_gian_tb"]
    else:
        base = [c, "clicks", "impressions", "vi_tri", "dat"]
    out = []
    for k in base:
        if hop_le_chi_so(k) and k not in out:
            out.append(k)
        if len(out) == SO_CHI_SO_NHANH:
            break
    return out


def _db():
    con = _con()
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(nhom_url)")}
    if "chi_so_chinh" not in cols:
        con.execute(f"ALTER TABLE nhom_url ADD COLUMN chi_so_chinh TEXT DEFAULT '{CHI_SO_MAC_DINH}'")
    if "chi_so_hien_thi" not in cols:
        con.execute("ALTER TABLE nhom_url ADD COLUMN chi_so_hien_thi TEXT DEFAULT ''")
    if "cot_hien_thi" not in cols:
        con.execute("ALTER TABLE nhom_url ADD COLUMN cot_hien_thi TEXT DEFAULT ''")
    return con


def set_chi_so(nhom_id, chi_so):
    c = chi_so if hop_le_chi_so(chi_so) else CHI_SO_MAC_DINH
    with _db() as con:
        con.execute("UPDATE nhom_url SET chi_so_chinh = ? WHERE id = ?", (c, nhom_id))


def get_chi_so_hien_thi(grp):
    """Danh sách chỉ số hiển thị của nhóm (tối thiểu 4 chỉ số, chỉ số chính luôn đứng đầu; người dùng tuỳ chỉnh được)."""
    c = (grp.get("chi_so_chinh") if isinstance(grp, dict) else None) or CHI_SO_MAC_DINH
    if not hop_le_chi_so(c):
        c = CHI_SO_MAC_DINH
    raw = (grp.get("chi_so_hien_thi") if isinstance(grp, dict) else "") or ""
    custom = [x.strip() for x in raw.split(",") if hop_le_chi_so(x.strip())]
    if not custom:
        return mac_dinh_hien_thi(c)
    out = [c] + [x for x in custom if x != c]
    return out


def set_chi_so_hien_thi(nhom_id, codes):
    """Lưu danh sách các chỉ số hiển thị do người dùng tuỳ chọn (rỗng = về 4 chỉ số mặc định)."""
    valid = []
    for c in (codes or []):
        c = str(c or "").strip()
        if hop_le_chi_so(c) and c not in valid:
            valid.append(c)
    with _db() as con:
        con.execute("UPDATE nhom_url SET chi_so_hien_thi = ? WHERE id = ?", (",".join(valid), nhom_id))


def get_cot_hien_thi_url(grp, all_cols=None):
    """Danh sách cột hiển thị trong bảng URL của nhóm (mặc định hiển thị tất cả cột, cột 'URL' luôn đứng đầu)."""
    all_cols = list(all_cols or [])
    raw = (grp.get("cot_hien_thi") if isinstance(grp, dict) else "") or ""
    raw = str(raw).strip()
    if not raw:
        return all_cols
    saved_cols, known_cols = [], []
    if raw.startswith("{"):
        try:
            obj = json.loads(raw)
            saved_cols = list(obj.get("cols") or [])
            known_cols = list(obj.get("known") or saved_cols)
        except Exception:
            saved_cols = []
    else:
        saved_cols = [x.strip() for x in raw.split(",") if x.strip()]
        known_cols = list(saved_cols)
    if not saved_cols:
        return all_cols
    if not all_cols:
        return ["URL"] + [c for c in saved_cols if c != "URL"]
    res = [c for c in all_cols if c == "URL" or c in saved_cols or (known_cols and c not in known_cols)]
    return res if res else all_cols


def set_cot_hien_thi_url(nhom_id, cols, known_cols=None):
    """Lưu danh sách cột hiển thị cho bảng URL của nhóm (rỗng = hiển thị tất cả cột)."""
    if not cols:
        val = ""
    else:
        clean_cols = ["URL"] + [str(c).strip() for c in cols if str(c).strip() and str(c).strip() != "URL"]
        clean_known = list(dict.fromkeys(clean_cols + [str(c).strip() for c in (known_cols or []) if str(c).strip()]))
        val = json.dumps({"cols": clean_cols, "known": clean_known}, ensure_ascii=False)
    with _db() as con:
        con.execute("UPDATE nhom_url SET cot_hien_thi = ? WHERE id = ?", (val, nhom_id))


def cta_tu():
    """Ngày đầu có sự kiện chính theo trang (None = chưa lấy về) – kỳ so sánh trước ngày này thì không so."""
    with _db() as con:
        r = con.execute("SELECT MIN(date) d FROM ga4_ngay WHERE kieu IN ('cta', 'cta_ev')").fetchone()
    return r["d"] if r else None


def trang_ga4_tu():
    """Ngày đầu có số liệu hành vi theo trang kieu = 'trang' trong ga4_ngay."""
    with _db() as con:
        r = con.execute("SELECT MIN(date) d FROM ga4_ngay WHERE kieu = 'trang'").fetchone()
    return r["d"] if r else None


def _cta(paths, a, b):
    """{path: {su_kien, nguoi_bam, 'ev:<ten>': count}} – số lần bấm sự kiện chính (tổng & từng sự kiện) trên từng trang."""
    want = set(paths)
    out = {}
    with _db() as con:
        for r in con.execute("SELECT a, SUM(key_events) k, SUM(users) u FROM ga4_ngay WHERE kieu = 'cta' "
                             "AND date BETWEEN ? AND ? GROUP BY a", (str(a), str(b))):
            p = _path(r["a"] or "/")
            if p in want:
                x = out.setdefault(p, {"su_kien": 0, "nguoi_bam": 0})
                x["su_kien"] += int(r["k"] or 0)
                x["nguoi_bam"] += int(r["u"] or 0)
        for r in con.execute("SELECT a, b, SUM(key_events) k FROM ga4_ngay WHERE kieu = 'cta_ev' "
                             "AND date BETWEEN ? AND ? GROUP BY a, b", (str(a), str(b))):
            p = _path(r["a"] or "/")
            ev = (r["b"] or "").strip()
            if p in want and ev:
                x = out.setdefault(p, {"su_kien": 0, "nguoi_bam": 0})
                x[f"ev:{ev}"] = x.get(f"ev:{ev}", 0) + int(r["k"] or 0)
    return out


def _ga4_trang(paths, a, b):
    """{path: {phien, users_ga4, engaged, tg_tong, thoi_gian_tb, ty_le_tuong_tac}} từ ga4_ngay kieu = 'trang'."""
    want = set(paths)
    out = {}
    with _db() as con:
        for r in con.execute("SELECT a, SUM(sessions) s, SUM(users) u, SUM(engaged) e, SUM(key_events) d "
                             "FROM ga4_ngay WHERE kieu = 'trang' AND date BETWEEN ? AND ? GROUP BY a",
                             (str(a), str(b))):
            p = _path(r["a"] or "/")
            if p in want:
                x = out.setdefault(p, {"phien": 0, "users_ga4": 0, "engaged": 0, "tg_tong": 0.0})
                x["phien"] += int(r["s"] or 0)
                x["users_ga4"] += int(r["u"] or 0)
                x["engaged"] += int(r["e"] or 0)
                x["tg_tong"] += float(r["d"] or 0.0)
    for x in out.values():
        s = x["phien"]
        x["thoi_gian_tb"] = (x["tg_tong"] / s) if s > 0 else None
        x["ty_le_tuong_tac"] = (x["engaged"] / s * 100.0) if s > 0 else None
    return out


def list_groups():
    with _db() as con:
        return [dict(r) for r in con.execute(
            "SELECT g.*, (SELECT COUNT(*) FROM url_nhom u WHERE u.nhom_id = g.id) n FROM nhom_url g ORDER BY g.id")]


def add_group(ten, thi_truong="", muc_tieu=10, ghi_chu=""):
    from .thi_truong import join_codes
    with _db() as con:
        return con.execute("INSERT INTO nhom_url (ten, thi_truong, muc_tieu, ghi_chu, them_luc) VALUES (?,?,?,?,?)",
                           ((ten or "").strip() or "Nhóm mới", join_codes(thi_truong), int(muc_tieu), ghi_chu or "",
                            datetime.now().isoformat(timespec="seconds"))).lastrowid


def update_group(nhom_id, ten, thi_truong, muc_tieu, ghi_chu=""):
    from .thi_truong import join_codes
    with _db() as con:
        con.execute("UPDATE nhom_url SET ten = ?, thi_truong = ?, muc_tieu = ?, ghi_chu = ? WHERE id = ?",
                    ((ten or "").strip() or "Nhóm", join_codes(thi_truong), int(muc_tieu), ghi_chu or "", nhom_id))


def delete_group(nhom_id):
    with _db() as con:
        con.execute("DELETE FROM url_nhom WHERE nhom_id = ?", (nhom_id,))
        con.execute("DELETE FROM nhom_url WHERE id = ?", (nhom_id,))


def list_urls(nhom_id):
    with _db() as con:
        return [r["path"] for r in con.execute("SELECT path FROM url_nhom WHERE nhom_id = ? ORDER BY path", (nhom_id,))]


def add_urls(nhom_id, paths):
    now = datetime.now().isoformat(timespec="seconds")
    with _db() as con:
        con.executemany("INSERT OR IGNORE INTO url_nhom VALUES (?,?,?)", [(nhom_id, p, now) for p in paths])


def remove_urls(nhom_id, paths):
    with _db() as con:
        con.executemany("DELETE FROM url_nhom WHERE nhom_id = ? AND path = ?", [(nhom_id, p) for p in paths])


def chuan_path(p, base=None):
    """URL đầy đủ hoặc đường dẫn → đường dẫn bắt đầu bằng / ("" nếu là site khác / trống)."""
    from urllib.parse import urlparse
    if base is None:
        try:
            from .config import load_config, site_base
            base = site_base(load_config(), "live")
        except Exception:
            base = ""
    p = (p or "").strip()
    if "://" in p:
        u = urlparse(p)
        base_host = urlparse(base).netloc if base else ""
        if u.netloc and base_host and u.netloc != base_host:
            return ""
        p = u.path or "/"
    return p if p.startswith("/") else ""


def rename_url(nhom_id, old, new):
    """Đổi một URL trong nhóm. Trả lỗi (chuỗi) hoặc "" khi xong."""
    new = chuan_path(new)
    if not new:
        return "URL phải là đường dẫn hợp lệ của website đang theo dõi (bắt đầu bằng /)"
    if new == old:
        return ""
    with _db() as con:
        if con.execute("SELECT 1 FROM url_nhom WHERE nhom_id = ? AND path = ?", (nhom_id, new)).fetchone():
            return f"{new} đã có trong nhóm"
        con.execute("UPDATE url_nhom SET path = ? WHERE nhom_id = ? AND path = ?", (new, nhom_id, old))
    return ""


def tao_goi_y(run_pages, cfg=None):
    """Tạo các nhóm gợi ý (bỏ qua nhóm trùng tên đã có) từ danh sách đường dẫn index được → số nhóm đã tạo."""
    if cfg is None:
        try:
            from .config import load_config
            cfg = load_config()
        except Exception:
            cfg = None
    have = {g["ten"] for g in list_groups()}
    n = 0
    for ten, loai, lang, qg in GOI_Y:
        if ten in have:
            continue
        paths = [p for p in run_pages if loai_trang(p) in loai and ngon_ngu(p, cfg=cfg) == lang]
        if paths:
            gid = add_group(ten, qg, 10, "nhóm gợi ý")
            set_chi_so(gid, "su_kien" if ten.startswith("Trang bán hàng") else "clicks")
            add_urls(gid, paths)
            n += 1
    return n


def _path(page):
    return urlparse((page or "").split("#")[0]).path or "/"


def _tk_rows_for_urls(a, b, country=""):
    from .thi_truong import parse_codes, tk_rows
    if parse_codes(country):
        return tk_rows(a, b, country)
    with _con() as con:
        return [dict(r) for r in con.execute(
            "SELECT date, query, page, clicks, impressions, pos_sum FROM gsc_ngay WHERE kieu = 'tk' AND date BETWEEN ? AND ?",
            (str(a), str(b)))]


def _agg_queries(rows, paths):
    """Gộp các từ khoá truy vấn (query) dẫn tới từng URL trong `paths` →
    {path: {queries_detail: [{query, clicks, impressions, ctr, position}], so_tu_khoa, top_query}}."""
    want = set(paths)
    by_page = defaultdict(lambda: defaultdict(lambda: {"clicks": 0, "impressions": 0, "pos_sum": 0.0}))
    for r in rows:
        p = _path(r.get("page") or "")
        q = " ".join((r.get("query") or "").lower().split())
        imp = int(r.get("impressions") or 0)
        if p not in want or not q or imp <= 0:
            continue
        st = by_page[p][q]
        st["clicks"] += int(r.get("clicks") or 0)
        st["impressions"] += imp
        st["pos_sum"] += float(r.get("pos_sum") or 0.0)
    out = {}
    for p, qmap in by_page.items():
        q_list = [
            {
                "query": q,
                "clicks": st["clicks"],
                "impressions": st["impressions"],
                "ctr": (st["clicks"] / st["impressions"] * 100.0) if st["impressions"] else 0.0,
                "position": (st["pos_sum"] / st["impressions"]) if st["impressions"] else None,
            }
            for q, st in sorted(qmap.items(), key=lambda kv: (-kv[1]["impressions"], -kv[1]["clicks"], kv[0]))
        ]
        out[p] = {
            "queries_detail": q_list,
            "so_tu_khoa": len(q_list),
            "top_query": q_list[0]["query"] if q_list else "",
        }
    return out


def _agg(rows, paths):
    want = set(paths)
    out = defaultdict(lambda: {"clicks": 0, "impressions": 0, "ps": 0.0})
    for r in rows:
        p = _path(r["page"])
        if p in want:
            x = out[p]
            x["clicks"] += r["clicks"]
            x["impressions"] += r["impressions"]
            x["ps"] += r["pos_sum"]
    for x in out.values():
        x["position"] = x["ps"] / x["impressions"] if x["impressions"] else None
        x["ctr"] = (x["clicks"] / x["impressions"] * 100.0) if x["impressions"] else 0.0
    return out


def stats(paths, cur, prev=None, country=""):
    """Số liệu từng URL trong kỳ (+ kỳ trước) kèm danh sách từ khoá truy vấn dẫn tới URL đó từ GSC → [{path, cur, prev}]."""
    if not paths:
        return []
    a = _agg(trang_rows(*cur, country), paths)
    b = _agg(trang_rows(*prev, country), paths) if prev else {}
    qa = _agg_queries(_tk_rows_for_urls(*cur, country), paths)
    qb = _agg_queries(_tk_rows_for_urls(*prev, country), paths) if prev else {}
    for p, qinfo in qa.items():
        prev_qmap = {qd["query"]: qd for qd in (qb.get(p, {}).get("queries_detail") or [])}
        for qd in qinfo["queries_detail"]:
            pq = prev_qmap.get(qd["query"])
            qd["prev_position"] = pq["position"] if pq else None
            qd["prev_clicks"] = pq["clicks"] if pq else 0
            qd["prev_impressions"] = pq["impressions"] if pq else 0
    ca = _cta(paths, *cur)
    tu = cta_tu()
    # kỳ trước có ngày trước khi có dữ liệu sự kiện → không so (tránh ▲ ảo)
    cb = _cta(paths, *prev) if prev and tu and str(prev[0]) >= tu else None
    ga_cur = _ga4_trang(paths, *cur)
    gtu = trang_ga4_tu()
    ga_prev = _ga4_trang(paths, *prev) if prev and gtu and str(prev[0]) >= gtu else None
    empty = {"clicks": 0, "impressions": 0, "ctr": 0.0, "position": None}
    empty_q = {"queries_detail": [], "so_tu_khoa": 0, "top_query": ""}
    no = {"su_kien": 0, "nguoi_bam": 0}
    no_ga = {"phien": 0, "users_ga4": 0, "engaged": 0, "tg_tong": 0.0,
             "thoi_gian_tb": None, "ty_le_tuong_tac": None}
    none_ga = {"phien": None, "users_ga4": None, "engaged": None, "tg_tong": None,
               "thoi_gian_tb": None, "ty_le_tuong_tac": None}
    return [{"path": p,
             "cur": {**a.get(p, empty), **qa.get(p, empty_q), **ca.get(p, no), **ga_cur.get(p, no_ga)},
             "prev": {**b.get(p, empty), **qb.get(p, empty_q),
                      **((cb or {}).get(p, no) if cb is not None else {"su_kien": None, "nguoi_bam": None}),
                      **((ga_prev or {}).get(p, no_ga) if ga_prev is not None else none_ga)}}
            for p in paths]


def tom_tat(rows, muc_tieu=10):
    def part(key):
        clicks = sum(r[key]["clicks"] for r in rows)
        imp = sum(r[key]["impressions"] for r in rows)
        ps = sum(r[key]["position"] * r[key]["impressions"] for r in rows if r[key]["position"])
        pos = [r[key]["position"] for r in rows if r[key]["position"]]
        sk = [r[key].get("su_kien") for r in rows]
        ph = [r[key].get("phien") for r in rows]
        has_ga = bool(rows) and not any(x is None for x in ph)
        ph_sum = sum(x or 0 for x in ph) if has_ga else None
        eng_sum = sum(r[key].get("engaged") or 0 for r in rows) if has_ga else None
        tg_sum = sum(r[key].get("tg_tong") or 0.0 for r in rows) if has_ga else None
        has_cta = not any(x is None for x in sk)
        ev_keys = {k for r in rows for k in r[key] if k.startswith("ev:")} | {f"ev:{ev}" for ev in _danh_sach_su_kien_cfg()}
        ev_totals = {ek: (sum(r[key].get(ek) or 0 for r in rows) if has_cta else None) for ek in ev_keys}
        return {
            "clicks": clicks,
            "impressions": imp,
            "ctr": (clicks / imp * 100.0) if imp else 0.0,
            "vi_tri": ps / imp if imp else None,
            "co_so": len(pos),
            "dat": sum(p <= muc_tieu for p in pos),
            "su_kien": None if not has_cta else sum(sk),
            "nguoi_bam": None if not has_cta else sum(r[key].get("nguoi_bam") or 0 for r in rows),
            "phien": ph_sum,
            "engaged": eng_sum,
            "tg_tong": tg_sum,
            "thoi_gian_tb": (tg_sum / ph_sum) if (has_ga and ph_sum) else None,
            "ty_le_tuong_tac": (eng_sum / ph_sum * 100.0) if (has_ga and ph_sum) else None,
            **ev_totals,
        }
    return {"n": len(rows), "cur": part("cur"), "prev": part("prev")}


def alerts(rows, drop=3.0, min_imp=10):
    """URL tụt > drop bậc, lượt nhấp giảm ≥ 30% (kỳ trước ≥ 5 nhấp), mất hết lượt hiển thị (kỳ trước ≥ min_imp hiển thị)."""
    out = []

    def add(p, muc, ma, mo_ta, ct=""):
        out.append({"url": p, "muc_do": muc, "nhom": "Theo dõi URL", "ma": ma, "mo_ta": mo_ta, "chi_tiet": ct})
    for r in rows:
        a, b = r["cur"], r["prev"]
        if a["position"] and b["position"] and a["impressions"] >= min_imp and a["position"] - b["position"] > drop:
            add(r["path"], "canh_bao", "url-tut", f"Tụt vị trí {b['position']:.1f} → {a['position']:.1f}",
                f"Nhấp {b['clicks']} → {a['clicks']} · hiển thị {b['impressions']} → {a['impressions']}. Xem Hồ sơ trang "
                "› Lịch sử thay đổi: trang có bị sửa không.")
        if b["clicks"] >= 5 and a["clicks"] <= b["clicks"] * 0.7:
            add(r["path"], "canh_bao", "url-giam-nhap", f"Lượt nhấp giảm {b['clicks']} → {a['clicks']}")
        if (b.get("su_kien") or 0) >= 3 and (a.get("su_kien") or 0) <= b["su_kien"] * 0.5:
            add(r["path"], "canh_bao", "url-giam-su-kien", f"Sự kiện chính (cta_click) giảm {b['su_kien']} → {a.get('su_kien') or 0}",
                "Số lần khách bấm nút trên trang này (GA4, mọi nguồn khách). Xem trang có bị sửa nút / form không "
                "(Hồ sơ trang › Lịch sử thay đổi).")
        if b["impressions"] >= min_imp and not a["impressions"]:
            add(r["path"], "canh_bao", "url-mat", "Không còn lượt hiển thị nào trong kỳ này",
                f"Kỳ trước {b['impressions']} hiển thị – kiểm tra index (Hồ sơ trang › Tốc độ & index).")
    return out


def series(path, a, b, country=""):
    """Theo ngày {date, clicks, impressions, ps} của một URL."""
    g = defaultdict(lambda: {"clicks": 0, "impressions": 0, "ps": 0.0})
    for r in trang_rows(a, b, country):
        if _path(r["page"]) == path:
            x = g[r["date"]]
            x["clicks"] += r["clicks"]
            x["impressions"] += r["impressions"]
            x["ps"] += r["pos_sum"]
    return [{"date": d, **x} for d, x in sorted(g.items())]
