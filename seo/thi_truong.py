"""Search Console theo QUỐC GIA (thị trường) – lưu theo ngày trong bảng gsc_qg, dùng cho bộ từ khoá và theo dõi URL.

kieu: trang_qg (ngày × trang × quốc gia) · tk_qg (ngày × từ khoá × trang × quốc gia). Mã quốc gia ISO 3 chữ thường
như Search Console trả (vnm, usa, aus…). Lần đầu lấy 16 tháng, sau đó lấy lại 4 ngày cuối như dữ liệu khác.
"""
from datetime import datetime

from . import google_api as g

SCHEMA = """
CREATE TABLE IF NOT EXISTS gsc_qg (
    date TEXT, kieu TEXT, page TEXT, query TEXT, country TEXT, clicks INTEGER, impressions INTEGER, pos_sum REAL,
    PRIMARY KEY (date, kieu, page, query, country)
);"""

TEN_QG = {
    "vnm": "🇻🇳 Việt Nam", "usa": "🇺🇸 Mỹ", "aus": "🇦🇺 Úc", "gbr": "🇬🇧 Anh", "can": "🇨🇦 Canada", "nzl": "🇳🇿 New Zealand",
    "sgp": "🇸🇬 Singapore", "mys": "🇲🇾 Malaysia", "tha": "🇹🇭 Thái Lan", "idn": "🇮🇩 Indonesia", "phl": "🇵🇭 Philippines",
    "ind": "🇮🇳 Ấn Độ", "jpn": "🇯🇵 Nhật Bản", "kor": "🇰🇷 Hàn Quốc", "chn": "🇨🇳 Trung Quốc", "twn": "🇹🇼 Đài Loan",
    "hkg": "🇭🇰 Hồng Kông", "deu": "🇩🇪 Đức", "fra": "🇫🇷 Pháp", "esp": "🇪🇸 Tây Ban Nha", "ita": "🇮🇹 Ý", "nld": "🇳🇱 Hà Lan",
    "are": "🇦🇪 UAE", "bra": "🇧🇷 Brazil", "mex": "🇲🇽 Mexico", "zaf": "🇿🇦 Nam Phi", "khm": "🇰🇭 Campuchia", "lao": "🇱🇦 Lào",
    "hun": "🇭🇺 Hungary", "pol": "🇵🇱 Ba Lan", "rus": "🇷🇺 Nga", "tur": "🇹🇷 Thổ Nhĩ Kỳ", "ukr": "🇺🇦 Ukraina",
    "bel": "🇧🇪 Bỉ", "che": "🇨🇭 Thuỵ Sĩ", "aut": "🇦🇹 Áo", "swe": "🇸🇪 Thuỵ Điển", "nor": "🇳🇴 Na Uy", "dnk": "🇩🇰 Đan Mạch",
    "fin": "🇫🇮 Phần Lan", "prt": "🇵🇹 Bồ Đào Nha", "irl": "🇮🇪 Ireland", "cze": "🇨🇿 Séc", "rou": "🇷🇴 Romania",
    "grc": "🇬🇷 Hy Lạp", "isr": "🇮🇱 Israel", "sau": "🇸🇦 Ả Rập Xê Út", "qat": "🇶🇦 Qatar", "pak": "🇵🇰 Pakistan",
    "bgd": "🇧🇩 Bangladesh", "lka": "🇱🇰 Sri Lanka", "mmr": "🇲🇲 Myanmar", "arg": "🇦🇷 Argentina", "col": "🇨🇴 Colombia",
    "chl": "🇨🇱 Chile", "per": "🇵🇪 Peru", "egy": "🇪🇬 Ai Cập", "nga": "🇳🇬 Nigeria", "ken": "🇰🇪 Kenya",
}
TAT_CA = ""          # thị trường "tất cả" = dữ liệu toàn cầu (bảng gsc_ngay)


def parse_codes(code):
    """Chuỗi 'usa,gbr' hoặc list ['usa', 'gbr'] → list mã quốc gia chữ thường không trùng ([] = tất cả thị trường)."""
    if not code:
        return []
    raw = code.replace(";", ",").split(",") if isinstance(code, str) else list(code)
    out = []
    for c in raw:
        c = str(c or "").strip().lower()
        if c and c not in out:
            out.append(c)
    return out


def join_codes(codes):
    """Chuẩn hoá danh sách mã quốc gia thành chuỗi 'usa,gbr' ('' = tất cả thị trường)."""
    cs = parse_codes(codes)
    return ",".join(cs)


def ten(code):
    cs = parse_codes(code)
    if not cs:
        return "🌍 Tất cả thị trường"
    names = [TEN_QG.get(c, c.upper()) for c in cs]
    if len(names) <= 3:
        return " · ".join(names)
    return " · ".join(names[:3]) + f" (+{len(names) - 3})"


def ensure(con):
    con.executescript(SCHEMA)


def sync_qg(con, sess, s, span_fn, today, end, page_re=None, progress=None):
    """Gọi trong google_sync.sync(): lấy dữ liệu theo quốc gia còn thiếu. Trả (từ, đến, số dòng)."""
    ensure(con)
    start, row = span_fn(con, "gsc_qg", today, s["gsc_site"])
    rows = []
    for kieu, dims in (("trang_qg", ["date", "page", "country"]), ("tk_qg", ["date", "query", "page", "country"])):
        if progress:
            progress(f"Search Console theo quốc gia ({'trang' if kieu == 'trang_qg' else 'từ khoá'}) "
                     f"{start:%d/%m/%Y} → {end:%d/%m/%Y}")
        for r in g.gsc_query(sess, s, start, end, dims, page_regex=page_re, data_state="all"):
            rows.append((r["date"], kieu, r.get("page", ""), r.get("query", ""), r.get("country", ""), r["clicks"],
                         r["impressions"], r["position"] * r["impressions"]))
    if not row:
        con.execute("DELETE FROM gsc_qg")
    con.execute("DELETE FROM gsc_qg WHERE date >= ?", (str(start),))
    con.executemany("INSERT OR REPLACE INTO gsc_qg VALUES (?,?,?,?,?,?,?,?)", rows)
    first = con.execute("SELECT MIN(date) d FROM gsc_qg").fetchone()["d"] or str(start)
    con.execute("INSERT OR REPLACE INTO dong_bo VALUES ('gsc_qg', ?, ?, ?, ?)",
                (first, str(end), datetime.now().isoformat(timespec="seconds"), s["gsc_site"]))
    return str(start), str(end), len(rows)


def _con():
    from .google_sync import _con as base
    con = base()
    ensure(con)
    return con


def co_du_lieu():
    with _con() as con:
        return bool(con.execute("SELECT 1 FROM gsc_qg LIMIT 1").fetchone())


def danh_sach(a=None, b=None, limit=40):
    """Các quốc gia có lượt hiển thị (nhiều → ít) → [(mã, hiển thị, nhấp)]. Tự động cập nhật khi có quốc gia mới."""
    sql, args = "SELECT country, SUM(impressions) i, SUM(clicks) c FROM gsc_qg WHERE kieu = 'trang_qg'", []
    if a:
        sql += " AND date BETWEEN ? AND ?"
        args += [str(a), str(b)]
    sql += " GROUP BY country ORDER BY i DESC LIMIT ?"
    args.append(limit)
    with _con() as con:
        rows = [(r["country"], r["i"], r["c"]) for r in con.execute(sql, args) if r["country"]]
        if not rows:
            sql2 = sql.replace("kieu = 'trang_qg'", "kieu = 'tk_qg'")
            rows = [(r["country"], r["i"], r["c"]) for r in con.execute(sql2, args) if r["country"]]
        return rows


def quoc_gia_tu_khoa(queries=None, a=None, b=None, limit=40):
    """Các quốc gia thực tế có truy vấn từ khoá (toàn site hoặc danh sách từ khoá cụ thể, hỗ trợ cả khớp 'chua')
    → [(mã, hiển thị, nhấp)]. Tự động phát hiện quốc gia mới khi có truy vấn."""
    sql, args = "SELECT country, query, impressions, clicks FROM gsc_qg WHERE kieu = 'tk_qg'", []
    if a and b:
        sql += " AND date BETWEEN ? AND ?"
        args += [str(a), str(b)]
    with _con() as con:
        rows = con.execute(sql, args).fetchall()
    matchers = []
    for item in (queries or []):
        if isinstance(item, dict):
            kw = " ".join((item.get("tu_khoa") or "").lower().split())
            kieu = item.get("kieu") or "chinh_xac"
        elif isinstance(item, (tuple, list)) and len(item) >= 2:
            kw = " ".join((item[0] or "").lower().split())
            kieu = item[1] or "chinh_xac"
        else:
            kw = " ".join((str(item or "")).lower().split())
            kieu = "chua"
        if kw:
            matchers.append((lambda q, w=kw: q == w) if kieu == "chinh_xac" else (lambda q, w=kw: w in q))
    agg = {}
    for r in rows:
        c = r["country"]
        q = (r["query"] or "").lower()
        if not c or (matchers and not any(m(q) for m in matchers)):
            continue
        x = agg.setdefault(c, [0, 0])
        x[0] += int(r["impressions"] or 0)
        x[1] += int(r["clicks"] or 0)
    ranked = sorted(agg.items(), key=lambda kv: (-kv[1][0], -kv[1][1], kv[0]))[:limit]
    return [(c, v[0], v[1]) for c, v in ranked]


def tk_rows(a, b, country):
    """Như tu_khoa._rows nhưng cho 1 hoặc nhiều quốc gia: [{date, query, page, country, clicks, impressions, pos_sum}]."""
    cs = parse_codes(country)
    if not cs:
        return []
    ph = ",".join("?" * len(cs))
    with _con() as con:
        return [dict(r) for r in con.execute(
            f"SELECT date, query, page, country, clicks, impressions, pos_sum FROM gsc_qg "
            f"WHERE kieu = 'tk_qg' AND country IN ({ph}) AND date BETWEEN ? AND ?", (*cs, str(a), str(b)))]


def trang_rows(a, b, country=TAT_CA):
    """[{date, page, clicks, impressions, pos_sum}] – 1 / nhiều quốc gia, hoặc toàn cầu khi country rỗng."""
    from .google_sync import _con as base
    cs = parse_codes(country)
    with (base() if not cs else _con()) as con:
        if not cs:
            sql, args = ("SELECT date, page, clicks, impressions, pos_sum FROM gsc_ngay WHERE kieu = 'trang' "
                         "AND date BETWEEN ? AND ?", (str(a), str(b)))
        else:
            ph = ",".join("?" * len(cs))
            sql, args = (f"SELECT date, page, clicks, impressions, pos_sum FROM gsc_qg WHERE kieu = 'trang_qg' "
                         f"AND country IN ({ph}) AND date BETWEEN ? AND ?", (*cs, str(a), str(b)))
        return [dict(r) for r in con.execute(sql, args)]
