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
CREATE TABLE IF NOT EXISTS ga4_mo_rong (
    date TEXT, kieu TEXT, a TEXT, b TEXT, c TEXT,
    sessions INTEGER DEFAULT 0, total_users INTEGER DEFAULT 0, new_users INTEGER DEFAULT 0,
    engaged_sessions INTEGER DEFAULT 0, key_events REAL DEFAULT 0, event_count INTEGER DEFAULT 0,
    engagement_sec REAL DEFAULT 0, page_views INTEGER DEFAULT 0,
    PRIMARY KEY (date, kieu, a, b, c)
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
            ai_flt = ("or", [
                ("sessionDefaultChannelGroup", "exact", "AI Assistant"),
                ("sessionSource", "regex", f".*({gc['nguon_ai']}).*"),
            ])
            reports = [
                ("kenh", ["date", "sessionDefaultChannelGroup"], [host_f]),
                ("organic", ["date", "landingPage"], [host_f, ("sessionDefaultChannelGroup", "exact", "Organic Search")]),
                ("ai", ["date", "sessionSource", "landingPage"], [host_f, ai_flt]),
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
                    sk_phu_list = gc.get("su_kien_phu_list") or []
                    sk_all_list = gc.get("su_kien_theo_doi_list") or (sk_list + sk_phu_list)
                    sk_chinh_set = set(sk_list)
                    sk_sig = "|".join(sk_list) + ("::" + "|".join(sk_phu_list) if sk_phu_list else "")
                    prev_cta_sync = con.execute("SELECT site FROM dong_bo WHERE nguon = 'ga4_cta'").fetchone()
                    co = con.execute("SELECT 1 FROM ga4_ngay WHERE kieu = 'cta' LIMIT 1").fetchone()
                    co_ev = con.execute("SELECT 1 FROM ga4_ngay WHERE kieu = 'cta_ev' LIMIT 1").fetchone()
                    sk_changed = bool(not prev_cta_sync or prev_cta_sync["site"] != sk_sig or (len(sk_all_list) > 1 and not co_ev))
                    c_start = date.fromisoformat(first) if (not co or sk_changed) else start
                    if progress:
                        progress(6, 7, f"GA4: {gc['su_kien_chinh']} theo trang {c_start:%d/%m/%Y} → {end:%d/%m/%Y}")
                    ev_rx = gc.get("su_kien_theo_doi_regex") or gc["su_kien_chinh_regex"]
                    ev_filter = ("eventName", "exact", sk_all_list[0]) if len(sk_all_list) == 1 else ("eventName", "regex", ev_rx)
                    c_rows = []
                    for r in g.ga4_report(sess, s, c_start, end, ["date", "pagePath", "eventName"],
                                          ["eventCount", "totalUsers"],
                                          filters=[host_f, ev_filter],
                                          limit=100000):
                        d_str = f"{r['date'][:4]}-{r['date'][4:6]}-{r['date'][6:]}"
                        p_str = r.get("pagePath", "")
                        ev_name = r.get("eventName", "")
                        c_rows.append((d_str, "cta_ev", p_str, ev_name, 0, r["totalUsers"], 0, r["eventCount"]))
                    # CHỈ cộng các sự kiện chuyển đổi chính (sk_chinh_set) vào kieu='cta' — không lẫn hành vi quan tâm phụ!
                    agg_cta = defaultdict(lambda: [0, 0])
                    for d_str, _, p_str, ev_name, _, u_cnt, _, e_cnt in c_rows:
                        if ev_name in sk_chinh_set:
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
                # ---- GA4 mở rộng: tổng toàn site, thu nạp người dùng, nguồn/phương tiện, mọi sự kiện, AI tạo sinh chi tiết & trang đích
                try:
                    prev_mr = con.execute("SELECT * FROM dong_bo WHERE nguon = 'ga4_mr'").fetchone()
                    co_mr = con.execute("SELECT 1 FROM ga4_mo_rong LIMIT 1").fetchone()
                    mr_start = start if (prev_mr and prev_mr["site"] == s["ga4_property"] and co_mr) else date.fromisoformat(first)
                    if progress:
                        progress(6, 7, f"GA4: thu nạp người dùng, sự kiện & AI tạo sinh {mr_start:%d/%m/%Y} → {end:%d/%m/%Y}")
                    mets_7 = ["sessions", "totalUsers", "newUsers", "engagedSessions", "keyEvents", "eventCount", "userEngagementDuration"]
                    mets_8 = [*mets_7, "screenPageViews"]
                    mr_specs = [
                        ("tong_ngay", ["date"], mets_8, [host_f]),
                        ("thu_nap_luu_luong", ["date", "sessionDefaultChannelGroup"], mets_7, [host_f]),
                        ("thu_nap_nguoi_dung", ["date", "firstUserDefaultChannelGroup"], mets_7, [host_f]),
                        ("nguon_phuong_tien", ["date", "sessionSourceMedium"], mets_7, [host_f]),
                        ("su_kien", ["date", "eventName"], ["eventCount", "totalUsers", "keyEvents"], [host_f]),
                        ("ai_chi_tiet", ["date", "sessionSource", "landingPage", "sessionDefaultChannelGroup"], mets_7, [host_f, ai_flt]),
                        ("trang_dich", ["date", "landingPage", "sessionDefaultChannelGroup"], mets_7, [host_f]),
                    ]
                    mr_rows = []
                    for mr_kieu, mr_dims, mr_mets, mr_flt in mr_specs:
                        for r in g.ga4_report(sess, s, mr_start, end, mr_dims, mr_mets, filters=mr_flt, limit=100000):
                            d_raw = r["date"]
                            d_iso = f"{d_raw[:4]}-{d_raw[4:6]}-{d_raw[6:]}"
                            a_val = r.get(mr_dims[1], "") if len(mr_dims) > 1 else ""
                            b_val = r.get(mr_dims[2], "") if len(mr_dims) > 2 else ""
                            c_val = r.get(mr_dims[3], "") if len(mr_dims) > 3 else ""
                            mr_rows.append((
                                d_iso, mr_kieu, a_val, b_val, c_val,
                                int(r.get("sessions", 0) or 0),
                                int(r.get("totalUsers", 0) or 0),
                                int(r.get("newUsers", 0) or 0),
                                int(r.get("engagedSessions", 0) or 0),
                                float(r.get("keyEvents", 0) or 0.0),
                                int(r.get("eventCount", 0) or 0),
                                float(r.get("userEngagementDuration", 0) or 0.0),
                                int(r.get("screenPageViews", 0) or 0),
                            ))
                    if not (prev_mr and prev_mr["site"] == s["ga4_property"] and co_mr):
                        con.execute("DELETE FROM ga4_mo_rong")
                    else:
                        con.execute("DELETE FROM ga4_mo_rong WHERE date >= ?", (str(mr_start),))
                    con.executemany("INSERT OR REPLACE INTO ga4_mo_rong VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", mr_rows)
                    con.execute("INSERT OR REPLACE INTO dong_bo VALUES ('ga4_mr', ?, ?, ?, ?)",
                                (first, str(end), datetime.now().isoformat(timespec="seconds"), s["ga4_property"]))
                    out["ga4_mr"] = (str(mr_start), str(end), len(mr_rows))
                except g.GoogleError as e:
                    out["ga4_mr_loi"] = str(e)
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
            s_cnt, e_cnt = x[0], x[2]
            eng_rate = e_cnt / s_cnt if s_cnt else 0.0
            rec.update(sessions=s_cnt, totalUsers=x[1], engagedSessions=e_cnt, keyEvents=x[3],
                       engagementRate=eng_rate, bounceRate=max(0.0, 1.0 - eng_rate) if s_cnt else 0.0)
            res.append(rec)
        return sorted(res, key=lambda r: -r["sessions"])

    def agg_mr(kieu, key_cols):
        buckets = {}
        for r in con.execute("SELECT * FROM ga4_mo_rong WHERE kieu = ? AND date BETWEEN ? AND ?", (kieu, str(a), str(b))):
            k = tuple(r[c_name] for c_name in key_cols)
            x = buckets.setdefault(k, [0, 0, 0, 0, 0.0, 0, 0.0, 0])
            x[0] += r["sessions"] or 0
            x[1] += r["total_users"] or 0
            x[2] += r["new_users"] or 0
            x[3] += r["engaged_sessions"] or 0
            x[4] += r["key_events"] or 0.0
            x[5] += r["event_count"] or 0
            x[6] += r["engagement_sec"] or 0.0
            x[7] += r["page_views"] or 0
        out_list = []
        for k, x in buckets.items():
            s_cnt, e_cnt = x[0], x[3]
            eng_rate = e_cnt / s_cnt if s_cnt else 0.0
            rec = {col: val for col, val in zip(key_cols, k)}
            rec.update(
                sessions=s_cnt,
                totalUsers=x[1],
                newUsers=x[2],
                engagedSessions=e_cnt,
                keyEvents=x[4],
                eventCount=x[5],
                engagementSec=x[6],
                avgEngagementSec=(x[6] / s_cnt) if s_cnt else 0.0,
                pageViews=x[7],
                engagementRate=eng_rate,
                bounceRate=max(0.0, 1.0 - eng_rate) if s_cnt else 0.0,
            )
            out_list.append(rec)
        return out_list

    kenh = agg("kenh", ["sessionDefaultChannelGroup"])
    organic = agg("organic", ["landingPage"])
    ai_legacy = agg("ai", ["sessionSource", "landingPage"])

    has_mr = bool(con.execute(
        "SELECT 1 FROM ga4_mo_rong WHERE date BETWEEN ? AND ? LIMIT 1", (str(a), str(b))
    ).fetchone())

    tong_rows = agg_mr("tong_ngay", [])
    if tong_rows:
        tong_site = tong_rows[0]
    else:
        s_sum = sum(r["sessions"] for r in kenh)
        u_sum = sum(r["totalUsers"] for r in kenh)
        e_sum = sum(r["engagedSessions"] for r in kenh)
        k_sum = sum(r["keyEvents"] for r in kenh)
        dur_row = con.execute(
            "SELECT SUM(key_events) sec FROM ga4_ngay WHERE kieu = 'trang' AND date BETWEEN ? AND ?",
            (str(a), str(b)),
        ).fetchone()
        dur_sum = float(dur_row["sec"] or 0.0) if dur_row else 0.0
        eng_r = e_sum / s_sum if s_sum else 0.0
        tong_site = {
            "sessions": s_sum,
            "totalUsers": u_sum,
            "newUsers": 0,
            "engagedSessions": e_sum,
            "keyEvents": k_sum,
            "eventCount": 0,
            "engagementSec": dur_sum,
            "avgEngagementSec": (dur_sum / s_sum) if s_sum else 0.0,
            "pageViews": 0,
            "engagementRate": eng_r,
            "bounceRate": max(0.0, 1.0 - eng_r) if s_sum else 0.0,
        }

    # Dữ liệu theo ngày cho AI tạo sinh (số phiên & danh sách URL được AI trích dẫn theo ngày)
    ai_daily_map = defaultdict(lambda: {"sessions": 0, "users": 0, "engaged": 0, "key_events": 0.0, "events": 0, "urls": set()})
    mr_ai_rows = list(con.execute(
        "SELECT * FROM ga4_mo_rong WHERE kieu = 'ai_chi_tiet' AND date BETWEEN ? AND ?", (str(a), str(b))
    ))
    if mr_ai_rows:
        for r in mr_ai_rows:
            d_b = ai_daily_map[r["date"]]
            d_b["sessions"] += r["sessions"] or 0
            d_b["users"] += r["total_users"] or 0
            d_b["engaged"] += r["engaged_sessions"] or 0
            d_b["key_events"] += r["key_events"] or 0.0
            d_b["events"] += r["event_count"] or 0
            if (r["b"] or "").strip() and r["b"] != "(not set)":
                d_b["urls"].add(r["b"].split("?")[0].split("#")[0] or "/")
    else:
        for r in con.execute("SELECT * FROM ga4_ngay WHERE kieu = 'ai' AND date BETWEEN ? AND ?", (str(a), str(b))):
            d_b = ai_daily_map[r["date"]]
            d_b["sessions"] += r["sessions"] or 0
            d_b["users"] += r["users"] or 0
            d_b["engaged"] += r["engaged"] or 0
            d_b["key_events"] += r["key_events"] or 0.0
            if (r["b"] or "").strip() and r["b"] != "(not set)":
                d_b["urls"].add(r["b"].split("?")[0].split("#")[0] or "/")

    ai_ngay = []
    d_iter = a
    while d_iter <= b:
        ds = str(d_iter)
        info_d = ai_daily_map.get(ds)
        ai_ngay.append({
            "date": ds,
            "sessions": info_d["sessions"] if info_d else 0,
            "users": info_d["users"] if info_d else 0,
            "key_events": info_d["key_events"] if info_d else 0.0,
            "so_url": len(info_d["urls"]) if info_d else 0,
            "_urls": sorted(info_d["urls"]) if info_d else [],
        })
        d_iter += timedelta(days=1)

    # Sự kiện chính theo trang (từ ga4_ngay kieu='cta' và 'cta_ev' + thời gian trang kieu='trang')
    cta_by_page = {}
    for r in con.execute("SELECT a, SUM(users) u, SUM(key_events) k FROM ga4_ngay WHERE kieu = 'cta' AND date BETWEEN ? AND ? GROUP BY a", (str(a), str(b))):
        if r["a"]:
            cta_by_page[r["a"]] = {"path": r["a"], "users": int(r["u"] or 0), "key_events": float(r["k"] or 0)}
    cta_ev_by_name = {}
    cta_ev_by_page = defaultdict(dict)
    for r in con.execute("SELECT a, b, SUM(users) u, SUM(key_events) k FROM ga4_ngay WHERE kieu = 'cta_ev' AND date BETWEEN ? AND ? GROUP BY a, b", (str(a), str(b))):
        ev_n = r["b"] or ""
        if ev_n:
            cur_ev = cta_ev_by_name.setdefault(ev_n, {"eventName": ev_n, "users": 0, "eventCount": 0})
            cur_ev["users"] += int(r["u"] or 0)
            cur_ev["eventCount"] += int(round(r["k"] or 0))
            if r["a"]:
                cta_ev_by_page[r["a"]][ev_n] = cta_ev_by_page[r["a"]].get(ev_n, 0) + int(round(r["k"] or 0))

    trang_hanh_vi = {}
    for r in con.execute("SELECT a, SUM(sessions) s, SUM(users) u, SUM(engaged) e, SUM(key_events) dur FROM ga4_ngay WHERE kieu = 'trang' AND date BETWEEN ? AND ? GROUP BY a", (str(a), str(b))):
        if r["a"]:
            s_p = int(r["s"] or 0)
            e_p = int(r["e"] or 0)
            dur_p = float(r["dur"] or 0.0)
            er_p = e_p / s_p if s_p else 0.0
            trang_hanh_vi[r["a"]] = {
                "path": r["a"],
                "sessions": s_p,
                "totalUsers": int(r["u"] or 0),
                "engagedSessions": e_p,
                "engagementSec": dur_p,
                "avgEngagementSec": (dur_p / s_p) if s_p else 0.0,
                "engagementRate": er_p,
                "bounceRate": max(0.0, 1.0 - er_p) if s_p else 0.0,
            }

    return {
        "co_mo_rong": has_mr,
        "tong": tong_site,
        "kenh": kenh,
        "trang_dich_organic": organic,
        "ai": ai_legacy,
        "ai_ngay": ai_ngay,
        "thu_nap_luu_luong": sorted(agg_mr("thu_nap_luu_luong", ["a"]), key=lambda r: -r["sessions"]),
        "thu_nap_nguoi_dung": sorted(agg_mr("thu_nap_nguoi_dung", ["a"]), key=lambda r: -(r["newUsers"] or r["totalUsers"])),
        "nguon_phuong_tien": sorted(agg_mr("nguon_phuong_tien", ["a"]), key=lambda r: -r["sessions"]),
        "su_kien": sorted(agg_mr("su_kien", ["a"]), key=lambda r: -r["eventCount"]),
        "ai_chi_tiet": sorted(agg_mr("ai_chi_tiet", ["a", "b", "c"]), key=lambda r: -r["sessions"]),
        "trang_dich": sorted(agg_mr("trang_dich", ["a", "b"]), key=lambda r: -r["sessions"]),
        "cta_trang": cta_by_page,
        "cta_ev_ten": cta_ev_by_name,
        "cta_ev_trang": dict(cta_ev_by_page),
        "trang_hanh_vi": trang_hanh_vi,
    }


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


def ai_series(daily, unit="Ngày"):
    """Gộp dữ liệu AI tạo sinh theo Ngày / Tuần / Tháng → [{date, sessions, users, key_events, so_url}]."""
    groups = defaultdict(lambda: [0, 0, 0.0, set()])
    for r in daily or []:
        d = date.fromisoformat(r["date"])
        k = d if unit == "Ngày" else (d - timedelta(days=d.weekday()) if unit == "Tuần" else d.replace(day=1))
        x = groups[k]
        x[0] += int(r.get("sessions", 0) or 0)
        x[1] += int(r.get("users", 0) or 0)
        x[2] += float(r.get("key_events", 0.0) or 0.0)
        for u in (r.get("_urls") or []):
            if u:
                x[3].add(u)
    return [
        {"date": str(k), "sessions": x[0], "users": x[1], "key_events": x[2], "so_url": len(x[3])}
        for k, x in sorted(groups.items())
    ]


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
