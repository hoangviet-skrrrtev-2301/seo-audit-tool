"""Bảng điều khiển một trang: dòng thời gian thay đổi qua các lần quét + gộp số liệu theo ngày / tuần / tháng."""
from collections import defaultdict
from datetime import date, timedelta

from . import store
from .diff import DIFF_TEN, compare


def timeline(path, site="live"):
    """Những gì đã đổi ở trang này giữa các lần quét liên tiếp (mới → cũ)."""
    hist = [h for h in store.page_history(path) if h["site"] == site]
    out = []
    for prev, cur in zip(hist, hist[1:]):
        a = {"pages": {cur["rec"]["url"]: prev["rec"]}, "mode": "url", "issues": []}
        b = {"pages": {cur["rec"]["url"]: cur["rec"]}, "mode": "url", "issues": []}
        changes, _, _ = compare(a, b)
        for c in changes:
            out.append({"Lần quét": f"#{cur['id']}", "Thời gian": cur["started"], "Mức độ": DIFF_TEN[c["muc_do"]],
                        "Thay đổi": c["loai"], "Trước": c["truoc"], "Sau": c["sau"], "So với": f"#{prev['id']}"})
    return list(reversed(out)), len(hist)


def bucket(rows, unit, fields):
    """Gộp các dòng theo ngày ({date, field…}) thành Ngày / Tuần (bắt đầu thứ Hai) / Tháng – cộng các field."""
    g = defaultdict(lambda: defaultdict(float))
    for r in rows:
        d = date.fromisoformat(r["date"])
        k = d if unit == "Ngày" else (d - timedelta(days=d.weekday()) if unit == "Tuần" else d.replace(day=1))
        for f in fields:
            g[k][f] += r.get(f) or 0
    return [{"date": str(k), **{f: v[f] for f in fields}} for k, v in sorted(g.items())]
