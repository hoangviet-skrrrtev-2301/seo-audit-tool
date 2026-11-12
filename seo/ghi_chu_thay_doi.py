"""Ghi chú + trạng thái cho từng thay đổi giữa 2 lần quét (mục 🔄 So sánh 2 lần quét).

Một thay đổi được nhận diện bằng (URL, loại thay đổi, giá trị sau) – nên ghi chú vẫn giữ khi so lại 2 bản khác
có cùng thay đổi đó (vd. Tổng quan so bản mới nhất với bản trước).
"""
import hashlib
from datetime import datetime

from . import store

TRANG_THAI = ["", "✅ Đã biết – sửa chủ động", "⚠️ Cần xử lý", "🔵 Đang theo dõi", "✅ Đã xử lý"]
_CHUYEN_CU = {
    "👀 Đang theo dõi": "🔵 Đang theo dõi",
    "🛠 Đã xử lý": "✅ Đã xử lý",
    "🛠️ Đã xử lý": "✅ Đã xử lý",
}

SCHEMA = """CREATE TABLE IF NOT EXISTS ghi_chu_thay_doi (
    khoa TEXT PRIMARY KEY, url TEXT, loai TEXT, trang_thai TEXT, ghi_chu TEXT, ngay TEXT);"""


def _con():
    con = store.connect()
    con.executescript(SCHEMA)
    return con


def khoa(change):
    raw = f"{change['url']}|{change['loai']}|{change.get('sau', '')}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def load():
    with _con() as con:
        out = {}
        for r in con.execute("SELECT * FROM ghi_chu_thay_doi"):
            d = dict(r)
            if d.get("trang_thai") in _CHUYEN_CU:
                d["trang_thai"] = _CHUYEN_CU[d["trang_thai"]]
            out[d["khoa"]] = d
        return out


def _str(v):
    if v is None or (isinstance(v, float) and v != v):  # None hoặc float('nan')
        return ""
    return str(v).strip()


def save(change, trang_thai, ghi_chu):
    k = khoa(change)
    trang_thai, ghi_chu = _str(trang_thai), _str(ghi_chu)
    with _con() as con:
        if not trang_thai and not ghi_chu:
            con.execute("DELETE FROM ghi_chu_thay_doi WHERE khoa = ?", (k,))
            return
        con.execute("INSERT OR REPLACE INTO ghi_chu_thay_doi VALUES (?,?,?,?,?,?)",
                    (k, change["url"], change["loai"], trang_thai, ghi_chu, datetime.now().isoformat(timespec="seconds")))
