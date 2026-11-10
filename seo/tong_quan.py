"""Số chính cho đầu trang 🏠 Tổng quan (đợt giao diện A, người dùng duyệt 09/11): 7 ngày gần nhất so 7 ngày trước.

- Search Console: 7 ngày tới NGÀY ĐÃ ĐỦ SỐ LIỆU (ngày GSC gần nhất − 2, như báo cáo) – lượt nhấp, hiển thị, vị trí TB.
- GA4: 7 ngày tới ngày GA4 gần nhất đã lưu (thường hôm qua) – sự kiện chính mọi nguồn khách (kieu 'kenh').
  Kỳ trước bắt đầu trước ngày có sự kiện chính đầu tiên (cta_click từ 03/11/2026) → không so (None).
Thuần dữ liệu trên DB đã lưu – không gọi Google.
"""
from datetime import date, timedelta

from .bao_cao import ngay_du
from .google_sync import _con


def _gsc(con, a, b):
    r = con.execute("SELECT SUM(clicks) c, SUM(impressions) i, SUM(pos_sum) p FROM gsc_ngay "
                    "WHERE kieu = 'tong' AND date BETWEEN ? AND ?", (str(a), str(b))).fetchone()
    i = r["i"] or 0
    return {"clicks": r["c"] or 0, "impressions": i, "position": (r["p"] / i) if i and r["p"] else None}


def _ga4(con, a, b):
    r = con.execute("SELECT SUM(key_events) k, SUM(sessions) s FROM ga4_ngay WHERE kieu = 'kenh' "
                    "AND date BETWEEN ? AND ?", (str(a), str(b))).fetchone()
    return {"su_kien": int(r["k"] or 0), "phien": int(r["s"] or 0)}


def so_chinh(so_ngay=7):
    """→ {gsc: {ky, ky_truoc, cur, prev, so}, ga4: {...}} – None ở phần chưa có dữ liệu."""
    out = {"gsc": None, "ga4": None}
    with _con() as con:
        g = con.execute("SELECT MIN(date) a, MAX(date) b FROM gsc_ngay WHERE kieu = 'tong'").fetchone()
        if g and g["b"]:
            first, du = date.fromisoformat(g["a"]), ngay_du(date.fromisoformat(g["b"]))
            cur = (du - timedelta(days=so_ngay - 1), du)
            prev = (cur[0] - timedelta(days=so_ngay), cur[0] - timedelta(days=1))
            out["gsc"] = {"ky": cur, "ky_truoc": prev, "cur": _gsc(con, *cur),
                          "prev": _gsc(con, *prev) if prev[0] >= first else None}
        a = con.execute("SELECT MIN(date) a, MAX(date) b FROM ga4_ngay WHERE kieu = 'kenh'").fetchone()
        if a and a["b"]:
            den = date.fromisoformat(a["b"])
            cur = (den - timedelta(days=so_ngay - 1), den)
            prev = (cur[0] - timedelta(days=so_ngay), cur[0] - timedelta(days=1))
            c = con.execute("SELECT MIN(date) d FROM ga4_ngay WHERE kieu = 'kenh' AND key_events > 0").fetchone()
            tu = c["d"] if c else None           # ngày đầu có sự kiện chính
            out["ga4"] = {"ky": cur, "ky_truoc": prev, "cur": _ga4(con, *cur), "su_kien_tu": tu,
                          "prev": _ga4(con, *prev) if tu and str(prev[0]) >= tu else None}
    return out
