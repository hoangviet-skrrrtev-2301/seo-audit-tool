"""Search Console + GA4 lưu THEO NGÀY trên máy → xem kỳ bất kỳ (ngày / tuần / tháng / tuỳ chỉnh) không cần gọi lại Google.

sync()        lấy phần còn thiếu từ Google (lần đầu: 16 tháng – hết hạn lưu của Search Console), luôn lấy lại 4 ngày cuối
              (số liệu Google còn đang chốt). Chỉ ĐỌC Google, không chạm server website.
build_data()  ghép số liệu đã lưu của một kỳ (+ kỳ so sánh) thành đúng cấu trúc google_data.analyze() cần.
preset_range()/compare_range()  kỳ có sẵn: 7 / 28 ngày, tuần trước, tháng này, tháng trước, 3 / 6 / 12 / 16 tháng.
series()      gộp theo ngày / tuần / tháng cho biểu đồ.
"""
import calendar
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from . import google_api as g
from .store import connect

SCHEMA = """
CREATE TABLE IF NOT EXISTS gsc_ngay (
    date TEXT, kieu TEXT, page TEXT, query TEXT, clicks INTEGER, impressions INTEGER, pos_sum REAL,
    PRIMARY KEY (date, kieu, page, query)
);
CREATE TABLE IF NOT EXISTS ga4_ngay (
    date TEXT, kieu TEXT, a TEXT, b TEXT, sessions INTEGER, users INTEGER, engaged INTEGER, key_events REAL,
    PRIMARY KEY (date, kieu, a, b)
);
CREATE TABLE IF NOT EXISTS dong_bo (nguon TEXT PRIMARY KEY, tu TEXT, den TEXT, luc TEXT, site TEXT);
"""
GSC_LUU_TOI_DA = 486          # Search Console giữ ~16 tháng
LAY_LAI_NGAY_CUOI = 7         # số liệu mấy ngày cuối Google còn cập nhật → lần đồng bộ sau lấy lại và ghi đè tại chỗ

PRESETS = ["7 ngày gần nhất", "28 ngày gần nhất", "Tuần trước", "Tháng này", "Tháng trước", "3 tháng gần nhất",
           "6 tháng gần nhất", "12 tháng gần nhất", "Toàn bộ dữ liệu đã lưu", "Tuỳ chỉnh"]
SO_SANH = ["Kỳ liền trước", "Cùng kỳ năm trước", "Tuỳ chỉnh", "Không so sánh"]


def _con():
    con = connect()
    con.executescript(SCHEMA)
    return con


# ---------------------------------------------------------------- kỳ
def _months_back(d, n):
    y, m = d.year, d.month - n
    while m <= 0:
        y, m = y - 1, m + 12
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def preset_range(name, last, first=None):
    """Kỳ có sẵn → (từ, đến). last = ngày cuối có dữ liệu, first = ngày đầu có dữ liệu."""
    if name == "7 ngày gần nhất":
        return last - timedelta(days=6), last
    if name == "28 ngày gần nhất":
        return last - timedelta(days=27), last
    if name == "Tuần trước":              # thứ Hai → Chủ nhật của tuần đã trọn
        end = last - timedelta(days=(last.weekday() + 1) % 7)
        return end - timedelta(days=6), end
    if name == "Tháng này":
        return last.replace(day=1), last
    if name == "Tháng trước":
        end = last.replace(day=1) - timedelta(days=1)
        return end.replace(day=1), end
    m = re.match(r"(\d+) tháng", name)
    if m:
        return _months_back(last, int(m.group(1))) + timedelta(days=1), last
    if name == "Toàn bộ dữ liệu đã lưu" and first:
        return first, last
    return last - timedelta(days=27), last


def compare_range(cur, mode, custom_prev=None):
    """Kỳ so sánh: liền trước (cùng số ngày; tháng trọn → tháng trọn trước), cùng kỳ năm trước, hoặc tuỳ chỉnh."""
    a, b = cur
    if mode == "Không so sánh":
        return None
    if mode == "Tuỳ chỉnh" and custom_prev and len(custom_prev) == 2:
        return custom_prev[0], custom_prev[1]
    if mode == "Cùng kỳ năm trước":
        return _months_back(a, 12), _months_back(b, 12)
    if a.day == 1 and b == date(b.year, b.month, calendar.monthrange(b.year, b.month)[1]):
        n = (b.year - a.year) * 12 + b.month - a.month + 1        # trọn tháng → các tháng trước đó
        start = _months_back(a, n)
        return start, a - timedelta(days=1)
    days = (b - a).days + 1
    return a - timedelta(days=days), a - timedelta(days=1)


# ---------------------------------------------------------------- đồng bộ
def status():
    """{nguon: {tu, den, luc}} – dữ liệu đã lưu tới đâu."""
    with _con() as con:
        return {r["nguon"]: dict(r) for r in con.execute("SELECT * FROM dong_bo")}


def _span(con, nguon, today, s_key):
    row = con.execute("SELECT * FROM dong_bo WHERE nguon = ?", (nguon,)).fetchone()
    earliest = today - timedelta(days=GSC_LUU_TOI_DA)
    if not row or row["site"] != s_key:
        return earliest, None
    start = max(date.fromisoformat(row["den"]) - timedelta(days=LAY_LAI_NGAY_CUOI - 1), earliest)
    return start, row


def sync(cfg, progress=None, today=None):
    """Lấy phần dữ liệu còn thiếu từ Google rồi lưu theo ngày. Trả {nguon: (từ, đến, số dòng)}."""
    today = today or date.today()
    end = today - timedelta(days=1)
    s = g.settings()
    sess = g.session(s)
    base = cfg["sites"]["live"]["base"].rstrip("/")
    host = urlparse(base).netloc
    page_re = "^" + re.escape(base) + "/" if s["gsc_site"].startswith("sc-domain:") else None
    out = {}
    with _con() as con:
        # ---- Search Console: tổng theo ngày · trang theo ngày · từ khoá × trang theo ngày
        start, row = _span(con, "gsc", today, s["gsc_site"])
        steps = [("tong", ["date"]), ("trang", ["date", "page"]), ("tk", ["date", "query", "page"])]
        rows = []
        for i, (kieu, dims) in enumerate(steps):
            if progress:
                progress(i, 7, f"Search Console: {'tổng' if kieu == 'tong' else 'trang' if kieu == 'trang' else 'từ khoá'} "
                               f"{start:%d/%m/%Y} → {end:%d/%m/%Y}")
            for r in g.gsc_query(sess, s, start, end, dims, page_regex=page_re, data_state="all"):
                rows.append((r["date"], kieu, r.get("page", ""), r.get("query", ""), r["clicks"], r["impressions"],
                             r["position"] * r["impressions"]))
        if not row:   # đổi thuộc tính / lần đầu → làm lại từ đầu
            con.execute("DELETE FROM gsc_ngay")
        con.execute("DELETE FROM gsc_ngay WHERE date >= ?", (str(start),))
        con.executemany("INSERT OR REPLACE INTO gsc_ngay VALUES (?,?,?,?,?,?,?)", rows)
        first = con.execute("SELECT MIN(date) d FROM gsc_ngay").fetchone()["d"] or str(start)
        last = con.execute("SELECT MAX(date) d FROM gsc_ngay WHERE kieu = 'tong'").fetchone()["d"] or str(end)
        con.execute("INSERT OR REPLACE INTO dong_bo VALUES ('gsc', ?, ?, ?, ?)",
                    (first, last, datetime.now().isoformat(timespec="seconds"), s["gsc_site"]))
        # Hỏi trực tiếp Google ngày nào đã chốt (dataState='final') để nếu người dùng chạy thủ công buổi chiều/tối
        # cùng ngày khi Google vừa trả đủ dữ liệu thì chốt được ngay, không phải chờ sang sáng hôm sau
        try:
            final_rows = g.gsc_query(sess, s, start, end, ["date"], page_regex=page_re, data_state="final")
            if final_rows:
                final_last = max(r["date"] for r in final_rows)
                con.execute("INSERT OR REPLACE INTO dong_bo VALUES ('gsc_chot', ?, ?, ?, ?)",
                            (first, final_last, datetime.now().isoformat(timespec="seconds"), s["gsc_site"]))
        except g.GoogleError:
            pass
        out["gsc"] = (str(start), str(end), len(rows))
        # ---- Search Console theo quốc gia (thị trường) – cho bộ từ khoá / theo dõi URL
        from . import thi_truong
        try:
            out["gsc_qg"] = thi_truong.sync_qg(con, sess, s, _span, today, end, page_re,
                                               progress=(lambda m: progress(3, 7, m)) if progress else None)
        except g.GoogleError as e:
            out["gsc_qg_loi"] = str(e)
        # ---- Search Console theo thiết bị – cho 🔬 Xem chuyên sâu
        from . import chuyen_sau
        try:
            out["gsc_tb"] = chuyen_sau.sync_tb(con, sess, s, _span, today, end, page_re,
                                               progress=(lambda m: progress(3, 7, m)) if progress else None)
        except g.GoogleError as e:
            out["gsc_tb_loi"] = str(e)

        # ---- GA4: kênh · trang đích khách từ Google · khách từ công cụ AI
        if s["ga4_property"]:
            from .google_data import gcfg
            gc = gcfg(cfg)
            start, row = _span(con, "ga4", today, s["ga4_property"])
            host_f = ("hostName", "exact", host)
            reports = [
                ("kenh", ["date", "sessionDefaultChannelGroup"], [host_f]),
                ("organic", ["date", "landingPage"], [host_f, ("sessionDefaultChannelGroup", "exact", "Organic Search")]),
                ("ai", ["date", "sessionSource", "landingPage"], [host_f, ("sessionSource", "regex", f".*({gc['nguon_ai']}).*")]),
            ]
            rows = []
            try:
                for i, (kieu, dims, flt) in enumerate(reports):
                    if progress:
                        progress(4 + i, 7, f"GA4: {kieu} {start:%d/%m/%Y} → {end:%d/%m/%Y}")
                    for r in g.ga4_report(sess, s, start, end, dims,
                                          ["sessions", "totalUsers", "engagedSessions", "keyEvents"],
                                          filters=flt, limit=100000):
                        d = r["date"]
                        rows.append((f"{d[:4]}-{d[4:6]}-{d[6:]}", kieu, r.get(dims[1], ""),
                                     r.get(dims[2], "") if len(dims) > 2 else "", r["sessions"], r["totalUsers"],
                                     r["engagedSessions"], r["keyEvents"]))
                if not row:
                    con.execute("DELETE FROM ga4_ngay")
                con.execute("DELETE FROM ga4_ngay WHERE date >= ?", (str(start),))
                con.executemany("INSERT OR REPLACE INTO ga4_ngay VALUES (?,?,?,?,?,?,?,?)", rows)
                first = con.execute("SELECT MIN(date) d FROM ga4_ngay").fetchone()["d"] or str(start)
                con.execute("INSERT OR REPLACE INTO dong_bo VALUES ('ga4', ?, ?, ?, ?)",
                            (first, str(end), datetime.now().isoformat(timespec="seconds"), s["ga4_property"]))
                out["ga4"] = (str(start), str(end), len(rows))
            except g.GoogleError as e:
                out["ga4_loi"] = str(e)
            # ---- GA4: sự kiện chính (cta_click, ...) theo TRANG KHÁCH BẤM (pagePath, mọi nguồn) – chỉ số chính nhóm URL
            # (người dùng chọn 09/11). Lưu kieu 'cta': a = đường dẫn, key_events = số lần bấm, users = người bấm.
            # Khi người dùng đổi danh sách sự kiện chính (vd. thêm sự kiện mới cách nhau dấu phẩy), tự động xoá và lấy lại toàn bộ lịch sử cta.
            if "ga4_loi" not in out:
                try:
                    sk_list = gc.get("su_kien_chinh_list") or [gc["su_kien_chinh"]]
                    sk_sig = "|".join(sk_list)
                    prev_cta_sync = con.execute("SELECT site FROM dong_bo WHERE nguon = 'ga4_cta'").fetchone()
                    co = con.execute("SELECT 1 FROM ga4_ngay WHERE kieu = 'cta' LIMIT 1").fetchone()
                    co_ev = con.execute("SELECT 1 FROM ga4_ngay WHERE kieu = 'cta_ev' LIMIT 1").fetchone()
                    sk_changed = bool(not prev_cta_sync or prev_cta_sync["site"] != sk_sig or (len(sk_list) > 1 and not co_ev))
                    c_start = date.fromisoformat(first) if (not co or sk_changed) else start
                    if progress:
                        progress(6, 7, f"GA4: {gc['su_kien_chinh']} theo trang {c_start:%d/%m/%Y} → {end:%d/%m/%Y}")
                    ev_filter = ("eventName", "exact", sk_list[0]) if len(sk_list) == 1 else ("eventName", "regex", gc["su_kien_chinh_regex"])
                    c_rows = []
                    for r in g.ga4_report(sess, s, c_start, end, ["date", "pagePath", "eventName"],
                                          ["eventCount", "totalUsers"],
                                          filters=[host_f, ev_filter],
                                          limit=100000):
                        d_str = f"{r['date'][:4]}-{r['date'][4:6]}-{r['date'][6:]}"
                        p_str = r.get("pagePath", "")
                        ev_name = r.get("eventName", "")
                        c_rows.append((d_str, "cta_ev", p_str, ev_name, 0, r["totalUsers"], 0, r["eventCount"]))
                    # Gộp sẵn tổng mọi sự kiện chính theo (date, pagePath) vào kieu='cta' để giữ nguyên tốc độ cho Tổng quan / Báo cáo
                    agg_cta = defaultdict(lambda: [0, 0])
                    for d_str, _, p_str, _, _, u_cnt, _, e_cnt in c_rows:
                        agg_cta[(d_str, p_str)][0] += u_cnt
                        agg_cta[(d_str, p_str)][1] += e_cnt
                    for (d_str, p_str), (u_sum, e_sum) in agg_cta.items():
                        c_rows.append((d_str, "cta", p_str, "", 0, u_sum, 0, e_sum))
                    if sk_changed:
                        con.execute("DELETE FROM ga4_ngay WHERE kieu IN ('cta', 'cta_ev')")
                    else:
                        con.execute("DELETE FROM ga4_ngay WHERE kieu IN ('cta', 'cta_ev') AND date >= ?", (str(c_start),))
                    con.executemany("INSERT OR REPLACE INTO ga4_ngay VALUES (?,?,?,?,?,?,?,?)", c_rows)
                    con.execute("INSERT OR REPLACE INTO dong_bo VALUES ('ga4_cta', ?, ?, ?, ?)",
                                (str(c_start), str(end), datetime.now().isoformat(timespec="seconds"), sk_sig))
                    out["ga4_cta"] = (str(c_start), str(end), len(c_rows))
                except g.GoogleError as e:
                    out["ga4_loi"] = f"Sự kiện chính theo trang: {e}"
                # ---- GA4: hành vi theo trang (pagePath, mọi nguồn): phiên, người dùng, phiên tương tác,
                # tổng thời gian tương tác (giây, lưu vào cột key_events của kieu 'trang') – phục vụ Theo dõi URL
                try:
                    co_t = con.execute("SELECT 1 FROM ga4_ngay WHERE kieu = 'trang' LIMIT 1").fetchone()
                    t_start = start if co_t else date.fromisoformat(first)
                    if progress:
                        progress(6, 7, f"GA4: thời gian & tương tác theo trang {t_start:%d/%m/%Y} → {end:%d/%m/%Y}")
                    t_rows = [(f"{r['date'][:4]}-{r['date'][4:6]}-{r['date'][6:]}", "trang", r.get("pagePath", ""), "",
                               r["sessions"], r["totalUsers"], r["engagedSessions"], r["userEngagementDuration"])
                              for r in g.ga4_report(sess, s, t_start, end, ["date", "pagePath"],
                                                    ["sessions", "totalUsers", "engagedSessions", "userEngagementDuration"],
                                                    filters=[host_f], limit=100000)]
                    con.execute("DELETE FROM ga4_ngay WHERE kieu = 'trang' AND date >= ?", (str(t_start),))
                    con.executemany("INSERT OR REPLACE INTO ga4_ngay VALUES (?,?,?,?,?,?,?,?)", t_rows)
                    out["ga4_trang"] = (str(t_start), str(end), len(t_rows))
                except g.GoogleError as e:
                    out["ga4_trang_loi"] = str(e)
    if progress:
        progress(7, 7, "Xong")
    return out


def data_bounds():
    """(ngày đầu, ngày cuối) có dữ liệu Search Console, hoặc (None, None)."""
    st = status().get("gsc")
    with _con() as con:
        r = con.execute("SELECT MIN(date) a, MAX(date) b FROM gsc_ngay").fetchone()
    tu = (r["a"] if r and r["a"] else None) or (st["tu"] if st else None)
    den = max(filter(None, [st["den"] if st else None, r["b"] if r and r["b"] else None]), default=None)
    if not tu or not den:
        return None, None
    return date.fromisoformat(tu), date.fromisoformat(den)


# ---------------------------------------------------------------- ghép kỳ
def _gsc_rows(con, kieu, a, b):
    return [dict(r) for r in con.execute(
        "SELECT * FROM gsc_ngay WHERE kieu = ? AND date BETWEEN ? AND ?", (kieu, str(a), str(b)))]


def _agg_gsc(rows, keyfn):
    out = {}
    for r in rows:
        k = keyfn(r)
        x = out.setdefault(k, [0, 0, 0.0])
        x[0] += r["clicks"]
        x[1] += r["impressions"]
        x[2] += r["pos_sum"]
    return out


def _gsc_period(con, a, b, full=True):
    """Một kỳ → dict giống kết quả Search Console API (để analyze() dùng chung)."""
    def fmt(k, x, names):
        rec = dict(zip(names, k if isinstance(k, tuple) else (k,)))
        rec.update(clicks=x[0], impressions=x[1], ctr=x[0] / x[1] if x[1] else 0,
                   position=x[2] / x[1] if x[1] else 0)
        return rec

    tong = _gsc_rows(con, "tong", a, b)
    t = _agg_gsc(tong, lambda r: "")
    out = {"tong": [fmt((), t.get("", [0, 0, 0.0]), [])],
           "ngay": [fmt(k, x, ["date"]) for k, x in sorted(_agg_gsc(tong, lambda r: r["date"]).items())],
           "trang": [fmt(k, x, ["page"]) for k, x in _agg_gsc(_gsc_rows(con, "trang", a, b), lambda r: r["page"]).items()]}
    tk = _gsc_rows(con, "tk", a, b)
    out["tu_khoa"] = [fmt(k, x, ["query"]) for k, x in _agg_gsc(tk, lambda r: r["query"]).items()]
    if full:
        out["tu_khoa_trang"] = [fmt(k, x, ["query", "page"])
                                for k, x in _agg_gsc(tk, lambda r: (r["query"], r["page"])).items()]
    return out


def _ga4_period(con, a, b):
    def agg(kieu, names):
        out = {}
        for r in con.execute("SELECT * FROM ga4_ngay WHERE kieu = ? AND date BETWEEN ? AND ?", (kieu, str(a), str(b))):
            k = (r["a"], r["b"])
            x = out.setdefault(k, [0, 0, 0, 0.0])
            x[0] += r["sessions"]
            x[1] += r["users"]       # cộng người dùng theo ngày → có thể lớn hơn số người dùng duy nhất
            x[2] += r["engaged"]
            x[3] += r["key_events"]
        res = []
        for k, x in out.items():
            rec = {names[0]: k[0]}
            if len(names) > 1:
                rec[names[1]] = k[1]
            rec.update(sessions=x[0], totalUsers=x[1], engagedSessions=x[2], keyEvents=x[3],
                       engagementRate=x[2] / x[0] if x[0] else 0)
            res.append(rec)
        return sorted(res, key=lambda r: -r["sessions"])

    return {"kenh": agg("kenh", ["sessionDefaultChannelGroup"]),
            "trang_dich_organic": agg("organic", ["landingPage"]),
            "ai": agg("ai", ["sessionSource", "landingPage"])}


def build_data(cfg, cur, prev=None):
    """Kỳ đã chọn (+ kỳ so sánh) → cấu trúc dữ liệu cho google_data.analyze()."""
    s = g.settings()
    base = cfg["sites"]["live"]["base"].rstrip("/")
    st = status()
    with _con() as con:
        data = {"gsc_site": s["gsc_site"], "ga4_property": s["ga4_property"], "base": base,
                "ky": [str(cur[0]), str(cur[1])], "ky_truoc": [str(prev[0]), str(prev[1])] if prev else ["", ""],
                "kieu": f"{(cur[1] - cur[0]).days + 1} ngày",
                "gsc": {"cur": _gsc_period(con, *cur), "prev": _gsc_period(con, *prev, full=False) if prev else
                        {"tong": [{"clicks": 0, "impressions": 0, "ctr": 0, "position": 0}]}},
                "ga4": None}
        if "ga4" in st:
            data["ga4"] = {"cur": _ga4_period(con, *cur),
                           "prev": _ga4_period(con, *prev) if prev else {"kenh": [], "trang_dich_organic": [], "ai": []}}
    if cur[0].day == 1 and cur[1] == date(cur[1].year, cur[1].month, calendar.monthrange(cur[1].year, cur[1].month)[1]) \
            and cur[0].month == cur[1].month:
        data["kieu"] = f"tháng {cur[0]:%Y-%m}"
    return data


# ---------------------------------------------------------------- biểu đồ
def series(daily, unit="Ngày"):
    """Dòng theo ngày [{date, clicks, impressions, position}] → gộp theo Ngày / Tuần / Tháng."""
    groups = defaultdict(lambda: [0, 0, 0.0])
    for r in daily:
        d = date.fromisoformat(r["date"])
        k = d if unit == "Ngày" else (d - timedelta(days=d.weekday()) if unit == "Tuần" else d.replace(day=1))
        x = groups[k]
        x[0] += r["clicks"]
        x[1] += r["impressions"]
        x[2] += r["position"] * r["impressions"]
    return [{"date": str(k), "clicks": x[0], "impressions": x[1], "ctr": x[0] / x[1] if x[1] else 0,
             "position": x[2] / x[1] if x[1] else None} for k, x in sorted(groups.items())]


def page_clicks(days=28):
    """{đường dẫn: lượt nhấp Google} trong N ngày gần nhất có dữ liệu (đã lưu trên máy)."""
    first, last = data_bounds()
    if not last:
        return {}
    a = last - timedelta(days=days - 1)
    out = defaultdict(int)
    with _con() as con:
        for r in con.execute("SELECT page, SUM(clicks) c FROM gsc_ngay WHERE kieu = 'trang' AND date BETWEEN ? AND ? "
                             "GROUP BY page", (str(a), str(last))):
            u = r["page"].split("#")[0]
            out[urlparse(u).path or "/"] += r["c"]
    return dict(out)


# ---------------------------------------------------------------- một trang
def _page_match(path, base):
    """Điều kiện SQL cho một trang (gồm cả URL có #mục)."""
    url = base.rstrip("/") + path
    return "(page = ? OR page LIKE ?)", [url, url + "#%"]


def page_series(path, base, a, b):
    """Search Console theo ngày của một trang → [{date, clicks, impressions, position}]."""
    cond, args = _page_match(path, base)
    with _con() as con:
        rows = con.execute(f"SELECT date, SUM(clicks) c, SUM(impressions) i, SUM(pos_sum) p FROM gsc_ngay "
                           f"WHERE kieu = 'trang' AND {cond} AND date BETWEEN ? AND ? GROUP BY date ORDER BY date",
                           args + [str(a), str(b)]).fetchall()
    return [{"date": r["date"], "clicks": r["c"], "impressions": r["i"],
             "position": r["p"] / r["i"] if r["i"] else 0} for r in rows]


def page_keywords(path, base, a, b):
    """Từ khoá đưa khách tới một trang trong kỳ → list dict, nhiều hiển thị nhất trước."""
    cond, args = _page_match(path, base)
    with _con() as con:
        rows = con.execute(f"SELECT query, SUM(clicks) c, SUM(impressions) i, SUM(pos_sum) p FROM gsc_ngay "
                           f"WHERE kieu = 'tk' AND {cond} AND date BETWEEN ? AND ? GROUP BY query ORDER BY i DESC",
                           args + [str(a), str(b)]).fetchall()
    return [{"query": r["query"], "clicks": r["c"], "impressions": r["i"],
             "position": r["p"] / r["i"] if r["i"] else 0} for r in rows]


def page_ga4_series(path, a, b):
    """GA4: phiên từ Google vào trang (trang đích) theo ngày."""
    with _con() as con:
        rows = con.execute("SELECT date, SUM(sessions) s, SUM(engaged) e, SUM(key_events) k FROM ga4_ngay "
                           "WHERE kieu = 'organic' AND a = ? AND date BETWEEN ? AND ? GROUP BY date ORDER BY date",
                           (path, str(a), str(b))).fetchall()
    return [{"date": r["date"], "sessions": r["s"], "engaged": r["e"], "key_events": r["k"]} for r in rows]
