"""🔬 Xem chuyên sâu Search Console / GA4 – chỉ là TUỲ CHỌN (tab riêng, không hiện mặc định).

5 cách xem, tính trên dữ liệu đã lưu theo ngày (không gọi Google):
  thi_truong()   Search Console theo quốc gia (bảng gsc_qg, kieu trang_qg)
  thiet_bi()     theo thiết bị (bảng gsc_tb – đồng bộ cùng google_sync.sync)
  ngon_ngu()     bản VI và bản EN (đường dẫn /en/ = EN) + phiên từ Google trong GA4
  thuong_hieu()  từ khoá thương hiệu / không thương hiệu / từ khoá Google ẩn
  trang_khach()  trang mang khách thật (GA4: phiên từ Google, sự kiện chính) và trang chỉ có lượt hiển thị

Mỗi hàm trả {"rows": [...], "nhan_xet": [câu tiếng Việt], ...}. Nhận xét KHÔNG BAO GIỜ đề xuất đổi title / URL.
"""
import re
from collections import defaultdict
from datetime import datetime
from urllib.parse import urlparse

SCHEMA = """
CREATE TABLE IF NOT EXISTS gsc_tb (
    date TEXT, kieu TEXT, page TEXT, device TEXT, clicks INTEGER, impressions INTEGER, pos_sum REAL,
    PRIMARY KEY (date, kieu, page, device)
);"""

TEN_TB = {"MOBILE": "Điện thoại", "DESKTOP": "Máy tính", "TABLET": "Máy tính bảng"}
CACH_XEM = ["Thị trường", "Thiết bị", "VI ↔ EN", "Thương hiệu", "Trang mang khách", "Ý định tìm kiếm"]
TOP_QG = 15                       # số quốc gia hiện riêng, còn lại gộp "Khác"
HIEN_THI_DANG_KE = 30             # lượt hiển thị tối thiểu để nhận xét một nhóm / trang


# ---------------------------------------------------------------- đồng bộ thiết bị
def ensure(con):
    con.executescript(SCHEMA)


def sync_tb(con, sess, s, span_fn, today, end, page_re=None, progress=None):
    """Gọi trong google_sync.sync(): Search Console theo thiết bị. kieu tb = tổng theo ngày × thiết bị (khớp số tổng
    của Search Console), tb_trang = ngày × trang × thiết bị. Trả (từ, đến, số dòng)."""
    from . import google_api as g
    ensure(con)
    start, row = span_fn(con, "gsc_tb", today, s["gsc_site"])
    rows = []
    for kieu, dims in (("tb", ["date", "device"]), ("tb_trang", ["date", "page", "device"])):
        if progress:
            progress(f"Search Console theo thiết bị {start:%d/%m/%Y} → {end:%d/%m/%Y}")
        for r in g.gsc_query(sess, s, start, end, dims, page_regex=page_re, data_state="all"):
            rows.append((r["date"], kieu, r.get("page", ""), r.get("device", ""), r["clicks"], r["impressions"],
                         r["position"] * r["impressions"]))
    if not row:
        con.execute("DELETE FROM gsc_tb")
    con.execute("DELETE FROM gsc_tb WHERE date >= ?", (str(start),))
    con.executemany("INSERT OR REPLACE INTO gsc_tb VALUES (?,?,?,?,?,?,?)", rows)
    first = con.execute("SELECT MIN(date) d FROM gsc_tb").fetchone()["d"] or str(start)
    con.execute("INSERT OR REPLACE INTO dong_bo VALUES ('gsc_tb', ?, ?, ?, ?)",
                (first, str(end), datetime.now().isoformat(timespec="seconds"), s["gsc_site"]))
    return str(start), str(end), len(rows)


def _con():
    from .google_sync import _con as base
    from . import thi_truong
    con = base()
    ensure(con)
    thi_truong.ensure(con)
    return con


# ---------------------------------------------------------------- tiện ích
def _path(url):
    """URL Search Console hoặc landingPage GA4 → đường dẫn chuẩn có / cuối (/bang-gia → /bang-gia/)."""
    p = urlparse(url).path if "://" in (url or "") else (url or "").split("?")[0].split("#")[0]
    if not p.startswith("/"):
        return p              # "(not set)", "" – GA4 không biết trang đích
    return p if p.endswith("/") or "." in p.rsplit("/", 1)[-1] else p + "/"


def _lang(path, cfg=None):
    from .phan_loai import ngon_ngu
    return ngon_ngu(path or "/", cfg=cfg)


def _sum(rows, keyfn):
    out = defaultdict(lambda: [0, 0, 0.0])
    for r in rows:
        x = out[keyfn(r)]
        x[0] += r["clicks"]
        x[1] += r["impressions"]
        x[2] += r["pos_sum"]
    return out


def _stat(x):
    c, i, p = x if x else (0, 0, 0.0)
    return {"clicks": c, "impressions": i, "ctr": c / i if i else 0.0, "position": p / i if i else None}


def _rows(cur, prev, names, order=None):
    """Hai dict {nhóm: [nhấp, hiển thị, pos_sum]} → dòng có chênh lệch với kỳ trước + tỉ trọng."""
    tot_i = sum(x[1] for x in cur.values()) or 0
    tot_c = sum(x[0] for x in cur.values()) or 0
    keys = order or sorted(set(cur) | set(prev or {}), key=lambda k: (-(cur.get(k) or [0, 0])[1], str(k)))
    out = []
    for k in keys:
        a = _stat(cur.get(k))
        if not a["impressions"] and not (prev or {}).get(k):
            continue
        rec = {"ma": k, "nhom": names(k), **a,
               "ti_trong_hien_thi": a["impressions"] / tot_i if tot_i else 0.0,
               "ti_trong_nhap": a["clicks"] / tot_c if tot_c else 0.0}
        if prev is not None:
            b = _stat(prev.get(k))
            rec.update(clicks_truoc=b["clicks"], impressions_truoc=b["impressions"],
                       chenh_nhap=a["clicks"] - b["clicks"], chenh_hien_thi=a["impressions"] - b["impressions"])
        out.append(rec)
    return out


def _range_rows(con, sql, a, b, args=()):
    return [dict(r) for r in con.execute(sql, (*args, str(a), str(b)))]


def _pct(x):
    return f"{x * 100:.1f}%"


# ---------------------------------------------------------------- 1. thị trường
def thi_truong(cur, prev=None):
    from .thi_truong import ten
    sql = ("SELECT country, clicks, impressions, pos_sum FROM gsc_qg WHERE kieu = 'trang_qg' "
           "AND date BETWEEN ? AND ?")
    with _con() as con:
        c = _sum(_range_rows(con, sql, *cur), lambda r: r["country"])
        p = _sum(_range_rows(con, sql, *prev), lambda r: r["country"]) if prev else None
    top = [k for k, _ in sorted(c.items(), key=lambda kv: -kv[1][1])[:TOP_QG]]

    def fold(d):
        if d is None:
            return None
        out = defaultdict(lambda: [0, 0, 0.0])
        for k, x in d.items():
            kk = k if k in top else "_khac"
            for i in range(3):
                out[kk][i] += x[i]
        return out

    c2, p2 = fold(c), fold(p)
    order = top + (["_khac"] if "_khac" in c2 or (p2 and "_khac" in p2) else [])
    rows = _rows(c2, p2, lambda k: "Các nước khác" if k == "_khac" else ten(k), order=order)
    return {"rows": rows, "nhan_xet": _nx_nhom(rows, "thị trường", prev is not None), "co_du_lieu": bool(c)}


# ---------------------------------------------------------------- 2. thiết bị
def thiet_bi(cur, prev=None):
    sql = "SELECT device, clicks, impressions, pos_sum FROM gsc_tb WHERE kieu = 'tb' AND date BETWEEN ? AND ?"
    with _con() as con:
        c = _sum(_range_rows(con, sql, *cur), lambda r: r["device"])
        p = _sum(_range_rows(con, sql, *prev), lambda r: r["device"]) if prev else None
    rows = _rows(c, p, lambda k: TEN_TB.get(k, k.title()))
    nx = _nx_nhom(rows, "thiết bị", prev is not None)
    by = {r["ma"]: r for r in rows}
    m, d = by.get("MOBILE"), by.get("DESKTOP")
    if m and d and m["impressions"] >= HIEN_THI_DANG_KE and d["impressions"] >= HIEN_THI_DANG_KE:
        if d["ctr"] and m["ctr"] < d["ctr"] * 0.5:
            nx.append(f"🟡 CTR trên điện thoại ({_pct(m['ctr'])}) chưa bằng một nửa máy tính ({_pct(d['ctr'])}) – "
                      "xem kết quả tìm kiếm trên điện thoại: meta description có bị cắt, trang có tải chậm trên di động "
                      "không (mục Tốc độ, thiết bị Điện thoại).")
        if m["position"] and d["position"] and m["position"] - d["position"] > 3:
            nx.append(f"🟡 Vị trí trên điện thoại ({m['position']:.1f}) thấp hơn máy tính ({d['position']:.1f}) hơn 3 bậc – "
                      "kiểm tra trải nghiệm di động (tốc độ, chữ / nút quá nhỏ, nội dung bị ẩn trên di động).")
    return {"rows": rows, "nhan_xet": nx, "co_du_lieu": bool(c)}


def thiet_bi_trang(cur, limit=200):
    """Trang × thiết bị trong kỳ → [{path, MOBILE: {...}, DESKTOP: {...}, …}] nhiều hiển thị nhất trước."""
    sql = "SELECT page, device, clicks, impressions, pos_sum FROM gsc_tb WHERE kieu = 'tb_trang' AND date BETWEEN ? AND ?"
    with _con() as con:
        s = _sum(_range_rows(con, sql, *cur), lambda r: (_path(r["page"]), r["device"]))
    pages = defaultdict(dict)
    for (path, dev), x in s.items():
        pages[path][dev] = _stat(x)
    out = [{"path": k, **v} for k, v in pages.items()]
    out.sort(key=lambda r: -sum(v["impressions"] for kk, v in r.items() if kk != "path"))
    return out[:limit]


# ---------------------------------------------------------------- 3. VI ↔ EN
def ngon_ngu(cur, prev=None):
    sql = "SELECT page, clicks, impressions, pos_sum FROM gsc_ngay WHERE kieu = 'trang' AND date BETWEEN ? AND ?"
    gsql = ("SELECT a, sessions, engaged, key_events FROM ga4_ngay WHERE kieu = 'organic' AND date BETWEEN ? AND ?")
    with _con() as con:
        c = _sum(_range_rows(con, sql, *cur), lambda r: _lang(_path(r["page"])))
        p = _sum(_range_rows(con, sql, *prev), lambda r: _lang(_path(r["page"]))) if prev else None
        ga = defaultdict(lambda: [0, 0, 0.0])
        for r in _range_rows(con, gsql, *cur):
            path = _path(r["a"])
            if not path.startswith("/"):
                continue
            x = ga[_lang(path)]
            x[0] += r["sessions"]
            x[1] += r["engaged"]
            x[2] += r["key_events"]
    rows = _rows(c, p, lambda k: "Bản tiếng Việt" if k == "vi" else "Bản tiếng Anh (/en/)", order=["vi", "en"])
    for r in rows:
        g = ga.get(r["ma"], [0, 0, 0.0])
        r.update(phien_ga4=g[0], phien_tuong_tac=g[1], su_kien_chinh=g[2])
    nx = _nx_nhom(rows, "phiên bản", prev is not None, ctr=False)   # CTR VI ↔ EN có nhận xét riêng bên dưới
    by = {r["ma"]: r for r in rows}
    vi, en = by.get("vi"), by.get("en")
    if vi and en and en["impressions"] >= HIEN_THI_DANG_KE and vi["ctr"] and en["ctr"] < vi["ctr"] * 0.5:
        nx.append(f"🟡 Bản EN có {en['impressions']:,} lượt hiển thị nhưng CTR {_pct(en['ctr'])}, chưa bằng một nửa bản VI "
                  f"({_pct(vi['ctr'])}) – xem lại meta description tiếng Anh của các trang EN nhiều hiển thị (tab Trang).")
    return {"rows": rows, "nhan_xet": nx, "co_du_lieu": bool(c)}


# ---------------------------------------------------------------- 4. thương hiệu
def thuong_hieu(cur, prev, brand_regex, top=15):
    _brx = (brand_regex or "").strip()
    try:
        brand = re.compile(_brx, re.I) if _brx else re.compile(r"(?!x)x")
    except re.error:
        brand = re.compile(r"(?!x)x")
    tk_sql = "SELECT query, clicks, impressions, pos_sum FROM gsc_ngay WHERE kieu = 'tk' AND date BETWEEN ? AND ?"
    tong_sql = "SELECT clicks, impressions, pos_sum FROM gsc_ngay WHERE kieu = 'tong' AND date BETWEEN ? AND ?"

    def part(con, rng):
        tk = _range_rows(con, tk_sql, *rng)
        groups = _sum(tk, lambda r: "brand" if brand.search(r["query"]) else "non")
        tong = _sum(_range_rows(con, tong_sql, *rng), lambda r: "")
        t = tong.get("", [0, 0, 0.0])
        known = [sum(groups[k][i] for k in groups) for i in range(3)]
        hidden = [max(t[0] - known[0], 0), max(t[1] - known[1], 0), max(t[2] - known[2], 0.0)]
        if hidden[1]:
            groups["an"] = hidden
        return groups, tk

    with _con() as con:
        c, tk = part(con, cur)
        p = part(con, prev)[0] if prev else None
    names = {"brand": "Từ khoá thương hiệu", "non": "Không thương hiệu",
             "an": "Từ khoá Google ẩn (không xem được)"}
    rows = _rows(c, p, lambda k: names[k], order=["brand", "non", "an"])
    for r in rows:
        if r["ma"] == "an":
            r["position"] = None          # Google không cho biết vị trí của từ khoá ẩn
    per_q = _sum(tk, lambda r: r["query"])
    tops = {"brand": [], "non": []}
    for q, x in sorted(per_q.items(), key=lambda kv: -kv[1][1]):
        k = "brand" if brand.search(q) else "non"
        if len(tops[k]) < top:
            tops[k].append({"query": q, **_stat(x)})
    nx = []
    by = {r["ma"]: r for r in rows}
    b, n = by.get("brand"), by.get("non")
    known_c = (b["clicks"] if b else 0) + (n["clicks"] if n else 0)
    if known_c:
        share = (n["clicks"] if n else 0) / known_c
        nx.append(f"🔵 {_pct(share)} lượt nhấp (trong số từ khoá xem được) đến từ người **chưa biết thương hiệu** – "
                  "đây là phần SEO thật sự mang về; phần thương hiệu chủ yếu nhờ người đã biết thương hiệu.")
    if n and prev is not None and n.get("clicks_truoc") is not None:
        if n["clicks_truoc"] and n["clicks"] < n["clicks_truoc"] * 0.7:
            nx.append(f"🟡 Lượt nhấp không thương hiệu giảm {n['clicks_truoc']} → {n['clicks']} so với kỳ trước – "
                      "xem tab Từ khoá / Theo dõi URL để biết từ khoá nào tụt.")
        elif n["clicks"] > n["clicks_truoc"] * 1.3 and n["clicks"] - n["clicks_truoc"] >= 5:
            nx.append(f"🟢 Lượt nhấp không thương hiệu tăng {n['clicks_truoc']} → {n['clicks']} so với kỳ trước.")
    a = by.get("an")
    if a and a["ti_trong_hien_thi"] >= 0.3:
        nx.append(f"🔵 {_pct(a['ti_trong_hien_thi'])} lượt hiển thị thuộc từ khoá Google ẩn vì quá ít người tìm (bảo vệ "
                  "quyền riêng tư) – bình thường với site mới, số này giảm dần khi lượng tìm kiếm tăng.")
    return {"rows": rows, "nhan_xet": nx, "top": tops, "co_du_lieu": bool(c)}


# ---------------------------------------------------------------- 5. trang mang khách
NHOM_TRANG = {
    "chuyen_doi": "🟢 Có sự kiện chính",
    "co_khach": "🟢 Mang khách thật",
    "lech": "🟡 Có nhấp, GA4 chưa ghi phiên",
    "chi_hien_thi": "⚪ Chỉ có lượt hiển thị",
    "it": "⚪ Ít dữ liệu",
}
THU_TU_NHOM = list(NHOM_TRANG)


def trang_khach(cur, min_impr=HIEN_THI_DANG_KE):
    """Ghép Search Console (trang) với GA4 (phiên từ Google theo trang đích) trong kỳ."""
    sql = "SELECT page, clicks, impressions, pos_sum FROM gsc_ngay WHERE kieu = 'trang' AND date BETWEEN ? AND ?"
    gsql = "SELECT a, sessions, engaged, key_events FROM ga4_ngay WHERE kieu = 'organic' AND date BETWEEN ? AND ?"
    with _con() as con:
        gsc = _sum(_range_rows(con, sql, *cur), lambda r: _path(r["page"]))
        ga = defaultdict(lambda: [0, 0, 0.0])
        khong_ro = 0
        for r in _range_rows(con, gsql, *cur):
            path = _path(r["a"])
            if not path.startswith("/"):
                khong_ro += r["sessions"]
                continue
            x = ga[path]
            x[0] += r["sessions"]
            x[1] += r["engaged"]
            x[2] += r["key_events"]
    rows = []
    for path in set(gsc) | set(ga):
        s = _stat(gsc.get(path))
        g = ga.get(path, [0, 0, 0.0])
        if g[2] > 0:
            nhom = "chuyen_doi"
        elif g[0] > 0:
            nhom = "co_khach"
        elif s["clicks"] > 0:
            nhom = "lech"
        elif s["impressions"] >= min_impr:
            nhom = "chi_hien_thi"
        else:
            nhom = "it"
        rows.append({"path": path, "nhom": nhom, "ten_nhom": NHOM_TRANG[nhom], **s,
                     "phien_ga4": g[0], "phien_tuong_tac": g[1], "su_kien_chinh": g[2]})
    rows.sort(key=lambda r: (THU_TU_NHOM.index(r["nhom"]), -r["phien_ga4"], -r["impressions"]))
    dem = {k: sum(1 for r in rows if r["nhom"] == k) for k in THU_TU_NHOM}
    nx = []
    if dem["chuyen_doi"] or dem["co_khach"]:
        nx.append(f"🟢 {dem['chuyen_doi'] + dem['co_khach']} trang mang khách thật từ Google"
                  + (f", {dem['chuyen_doi']} trang có sự kiện chính (đăng ký / liên hệ…)" if dem["chuyen_doi"] else "")
                  + " – ưu tiên giữ ổn định, thêm link nội bộ từ các trang này sang trang sản phẩm / bảng giá.")
    if dem["chi_hien_thi"]:
        top = [r for r in rows if r["nhom"] == "chi_hien_thi"][:3]
        nx.append(f"⚪ {dem['chi_hien_thi']} trang có ≥ {min_impr} lượt hiển thị nhưng chưa ai bấm – thường do vị trí còn "
                  "thấp (trang 2 trở đi) hoặc meta description chưa hấp dẫn. Nhiều hiển thị nhất: "
                  + ", ".join(f"{r['path']} ({r['impressions']:,})" for r in top) + ".")
    if dem["lech"]:
        nx.append(f"🟡 {dem['lech']} trang có lượt nhấp trong Search Console nhưng GA4 không ghi phiên từ Google – "
                  "thường do khách từ chối cookie / chặn quảng cáo, hoặc trang thiếu mã GA4. Lệch ít là bình thường.")
    if khong_ro:
        nx.append(f"🔵 {khong_ro} phiên từ Google GA4 không biết trang đích ((not set)) – không tính vào bảng.")
    return {"rows": rows, "dem": dem, "nhan_xet": nx, "co_du_lieu": bool(gsc or ga), "khong_ro": khong_ro}


# ---------------------------------------------------------------- nhận xét chung cho bảng theo nhóm
def _nx_nhom(rows, ten_nhom, co_so_sanh, ctr=True):
    nx = []
    if not rows:
        return nx
    lead = max(rows, key=lambda r: r["impressions"])
    if lead["impressions"]:
        nx.append(f"🔵 {lead['nhom']} chiếm {_pct(lead['ti_trong_hien_thi'])} lượt hiển thị và "
                  f"{_pct(lead['ti_trong_nhap'])} lượt nhấp.")
    if co_so_sanh:
        for r in rows:
            b = r.get("clicks_truoc") or 0
            if b >= 5 and r["clicks"] < b * 0.6:
                nx.append(f"🟡 {r['nhom']}: lượt nhấp giảm {b} → {r['clicks']} so với kỳ trước.")
            elif r["clicks"] >= 5 and r["clicks"] > max(b, 1) * 1.5 and r["clicks"] - b >= 5:
                nx.append(f"🟢 {r['nhom']}: lượt nhấp tăng {b} → {r['clicks']} so với kỳ trước.")
    tot_c = sum(r["clicks"] for r in rows)
    tot_i = sum(r["impressions"] for r in rows)
    site_ctr = tot_c / tot_i if tot_i else 0
    for r in rows if ctr else []:
        if r["ma"] == "_khac" or r is lead and len(rows) == 1:
            continue
        if r["impressions"] >= 50 and site_ctr and r["ctr"] < site_ctr * 0.4:
            head = (f"{r['nhom']}: {r['impressions']:,} lượt hiển thị nhưng CTR {_pct(r['ctr'])} (cả site "
                    f"{_pct(site_ctr)})")
            if r["position"] and r["position"] > 20:
                nx.append(f"🔵 {head} – vị trí TB {r['position']:.0f} (trang 3 trở đi) nên ít người bấm là bình thường. "
                          f"Muốn khai thác {ten_nhom} này cần nội dung nhắm đúng từ khoá họ tìm.")
            else:
                nx.append(f"🟡 {head} dù vị trí TB {r['position']:.1f} – xem từ khoá của {ten_nhom} này có đúng "
                          "đối tượng khách không, và meta description có hợp với họ không.")
    return nx
