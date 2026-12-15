"""Quản lý trạng thái xử lý & Bỏ qua có lý do cho các mục Việc cần làm (GSC, Từ khoá, Suy giảm, Website...).

Lưu riêng trong bảng `trang_thai_viec` của `seo.db` (tự động cô lập theo từng dự án website).
"""
import hashlib
import sqlite3
from datetime import datetime

from . import store

TRANG_THAI = {
    "chua_xu_ly": "⚪ Chưa xử lý",
    "dang_xu_ly": "🔵 Đang xử lý",
    "da_xong": "✅ Đã xử lý",
    "bo_qua": "⏭ Bỏ qua",
}

TRANG_THAI_AN_MAC_DINH = frozenset({"da_xong", "bo_qua"})

SCHEMA = """
CREATE TABLE IF NOT EXISTS trang_thai_viec (
    ma_viec    TEXT PRIMARY KEY,
    nguon      TEXT NOT NULL DEFAULT '',
    ma         TEXT NOT NULL DEFAULT '',
    url        TEXT NOT NULL DEFAULT '',
    mo_ta      TEXT NOT NULL DEFAULT '',
    trang_thai TEXT NOT NULL DEFAULT 'chua_xu_ly',
    ly_do      TEXT NOT NULL DEFAULT '',
    cap_nhat   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ttv_nguon ON trang_thai_viec(nguon, trang_thai);
"""


def connect():
    store.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(store.DB_PATH)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def tao_ma_viec(nguon: str, issue: dict) -> str:
    """Tạo khoá định danh ổn định cho 1 mục Việc cần làm."""
    ng = str(nguon or "").strip().lower()
    ma = str(issue.get("ma") or issue.get("nhom") or "").strip().lower()
    url = str(issue.get("url") or "").strip()
    mo_ta = str(issue.get("mo_ta") or "").strip()
    # Bỏ các con số biến động theo kỳ (vd. "tụt 5.2 -> 9.1", "-42%", "(120 -> 60)") để khoá bền qua nhiều tuần
    import re
    mo_ta_norm = re.sub(r"\d+([.,]\d+)?%?", "#", mo_ta.lower())
    mo_ta_norm = re.sub(r"\s+", " ", mo_ta_norm).strip()
    h = hashlib.sha1(f"{ng}|{ma}|{url}|{mo_ta_norm}".encode("utf-8")).hexdigest()[:12]
    return f"{ng}:{ma}:{h}"


def luu_trang_thai(
    ma_viec: str,
    trang_thai: str,
    ly_do: str = "",
    nguon: str = "",
    ma: str = "",
    url: str = "",
    mo_ta: str = "",
) -> dict:
    """Lưu hoặc cập nhật trạng thái của 1 mục việc. Nếu `chua_xu_ly` thì xoá bản ghi về mặc định."""
    if trang_thai not in TRANG_THAI:
        raise ValueError(f"Trạng thái không hợp lệ: {trang_thai}")
    now = datetime.now().isoformat(timespec="seconds")
    with connect() as con:
        if trang_thai == "chua_xu_ly":
            con.execute("DELETE FROM trang_thai_viec WHERE ma_viec = ?", (ma_viec,))
            return {"ma_viec": ma_viec, "trang_thai": "chua_xu_ly", "ly_do": "", "cap_nhat": now}
        con.execute(
            """INSERT INTO trang_thai_viec (ma_viec, nguon, ma, url, mo_ta, trang_thai, ly_do, cap_nhat)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(ma_viec) DO UPDATE SET
                   trang_thai = excluded.trang_thai,
                   ly_do      = excluded.ly_do,
                   nguon      = CASE WHEN excluded.nguon != '' THEN excluded.nguon ELSE trang_thai_viec.nguon END,
                   ma         = CASE WHEN excluded.ma != '' THEN excluded.ma ELSE trang_thai_viec.ma END,
                   url        = CASE WHEN excluded.url != '' THEN excluded.url ELSE trang_thai_viec.url END,
                   mo_ta      = CASE WHEN excluded.mo_ta != '' THEN excluded.mo_ta ELSE trang_thai_viec.mo_ta END,
                   cap_nhat   = excluded.cap_nhat""",
            (ma_viec, nguon, ma, url, mo_ta[:300], trang_thai, (ly_do or "").strip(), now),
        )
    return {
        "ma_viec": ma_viec,
        "nguon": nguon,
        "ma": ma,
        "url": url,
        "mo_ta": mo_ta[:300],
        "trang_thai": trang_thai,
        "ly_do": (ly_do or "").strip(),
        "cap_nhat": now,
    }


def xoa_trang_thai(ma_viec: str) -> None:
    """Khôi phục 1 mục việc về trạng thái mặc định (Chưa xử lý)."""
    with connect() as con:
        con.execute("DELETE FROM trang_thai_viec WHERE ma_viec = ?", (ma_viec,))


def lay_tat_ca(nguon: str = None) -> dict:
    """Trả về dict `{ma_viec: {...}}` các mục đã được đánh dấu trạng thái."""
    with connect() as con:
        if nguon:
            rows = con.execute(
                "SELECT * FROM trang_thai_viec WHERE nguon = ? ORDER BY cap_nhat DESC",
                (nguon,),
            ).fetchall()
        else:
            rows = con.execute("SELECT * FROM trang_thai_viec ORDER BY cap_nhat DESC").fetchall()
    return {r["ma_viec"]: dict(r) for r in rows}


def loc_viec(issues: list, nguon: str, an_da_xu_ly: bool = True):
    """Tách danh sách `issues` theo trạng thái đã lưu.
    Trả về `(hien_thi: list, da_an: list, st_map: dict)`:
    - Mỗi phần tử trong `hien_thi` và `da_an` là bản sao có thêm `_ma_viec`, `_trang_thai`, `_ly_do`.
    - Khi `an_da_xu_ly=True`, các mục `bo_qua` và `da_xong` được chuyển sang `da_an`."""
    st_map = lay_tat_ca(nguon)
    hien_thi, da_an = [], []
    for it in (issues or []):
        mv = tao_ma_viec(nguon, it)
        info = st_map.get(mv) or {}
        tt = info.get("trang_thai") or "chua_xu_ly"
        item = dict(it)
        item["_ma_viec"] = mv
        item["_trang_thai"] = tt
        item["_ly_do"] = info.get("ly_do") or ""
        item["_cap_nhat_tt"] = info.get("cap_nhat") or ""
        if an_da_xu_ly and tt in TRANG_THAI_AN_MAC_DINH:
            da_an.append(item)
        else:
            hien_thi.append(item)
    return hien_thi, da_an, st_map
