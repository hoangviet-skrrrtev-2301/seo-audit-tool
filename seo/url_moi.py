"""Theo dõi URL MỚI trong sitemap cho tới khi Google index.

Lịch tự động mỗi sáng (sau khi quét toàn site):
  1. so sitemap với các URL đã biết → URL chưa từng thấy = URL mới (lần chạy đầu tiên chỉ ghi nhận, không coi là mới);
  2. kiểm tra index (URL Inspection, chỉ đọc) các URL mới đến hạn: ngày thấy lần đầu, rồi sau 3, 7, 14 ngày;
  3. Google index rồi → ghi số ngày từ lúc thấy tới lúc index, thôi theo dõi;
     quá 14 ngày chưa index → thôi kiểm tra riêng (lịch tuần vẫn kiểm tra mọi URL trong sitemap).
URL rời sitemap trước khi được index → thôi theo dõi.
"""
from datetime import date, timedelta
from urllib.parse import urlparse

from . import store

LICH_KIEM = [0, 3, 7, 14]     # số ngày sau khi thấy lần đầu

SCHEMA = """
CREATE TABLE IF NOT EXISTS url_biet (path TEXT PRIMARY KEY, first_seen TEXT);
CREATE TABLE IF NOT EXISTS url_moi (
    path TEXT PRIMARY KEY, first_seen TEXT, lan_kiem INTEGER DEFAULT 0, last_check TEXT, next_check TEXT,
    verdict TEXT, coverage TEXT, indexed_on TEXT, trang_thai TEXT DEFAULT 'dang_theo_doi'
);
"""
# trang_thai: dang_theo_doi | da_index | qua_han (14 ngày chưa index) | roi_sitemap

TRANG_THAI_TEN = {"dang_theo_doi": "🟡 đang theo dõi", "da_index": "✅ đã index",
                  "qua_han": "🔴 quá 14 ngày chưa index", "roi_sitemap": "⚪ đã rời sitemap"}


def _con():
    con = store.connect()
    con.executescript(SCHEMA)
    return con


def sitemap_paths(run):
    base = run["base"].rstrip("/")
    out = []
    for u in (run.get("meta") or {}).get("sitemap_urls") or run.get("sitemap_urls") or []:
        p = urlparse(u).path or "/"
        if u.startswith(base) or urlparse(u).netloc == urlparse(base).netloc:
            out.append(p)
    return list(dict.fromkeys(out))


def detect(run, today=None):
    """So sitemap của lần quét với URL đã biết. Trả về danh sách URL mới (lần đầu chạy: [] và ghi nhận tất cả)."""
    today = (today or date.today()).isoformat()
    paths = sitemap_paths(run)
    if not paths:
        return []
    with _con() as con:
        known = {r["path"] for r in con.execute("SELECT path FROM url_biet")}
        first_time = not known
        new = [p for p in paths if p not in known]
        con.executemany("INSERT OR IGNORE INTO url_biet (path, first_seen) VALUES (?, ?)", [(p, today) for p in new])
        if first_time:
            return []
        con.executemany("INSERT OR IGNORE INTO url_moi (path, first_seen, next_check) VALUES (?, ?, ?)",
                        [(p, today, today) for p in new])
        cur = set(paths)
        for r in con.execute("SELECT path FROM url_moi WHERE trang_thai = 'dang_theo_doi'").fetchall():
            if r["path"] not in cur:
                con.execute("UPDATE url_moi SET trang_thai = 'roi_sitemap', next_check = NULL WHERE path = ?", (r["path"],))
    return new


def due(today=None):
    today = (today or date.today()).isoformat()
    with _con() as con:
        return [r["path"] for r in con.execute(
            "SELECT path FROM url_moi WHERE trang_thai = 'dang_theo_doi' AND next_check <= ? ORDER BY first_seen",
            (today,))]


def record(path, result, today=None):
    """Ghi kết quả kiểm tra index của một URL mới và hẹn lần kiểm tra sau."""
    today = today or date.today()
    with _con() as con:
        row = con.execute("SELECT * FROM url_moi WHERE path = ?", (path,)).fetchone()
        if not row:
            return
        lan = row["lan_kiem"] + 1
        verdict = result.get("verdict") if "loi" not in result else None
        from .google_data import viet_hoa_coverage
        coverage = viet_hoa_coverage(result.get("coverage")) if "loi" not in result else (result.get("loi") or "")
        first = date.fromisoformat(row["first_seen"])
        if verdict == "PASS":
            con.execute("UPDATE url_moi SET lan_kiem=?, last_check=?, verdict=?, coverage=?, indexed_on=?, "
                        "trang_thai='da_index', next_check=NULL WHERE path=?",
                        (lan, today.isoformat(), verdict, coverage, today.isoformat(), path))
            return
        nxt = next((first + timedelta(days=d) for d in LICH_KIEM if first + timedelta(days=d) > today), None)
        if "loi" in result:                       # lỗi kết nối → thử lại hôm sau, không tính là một lần kiểm tra
            nxt, lan = today + timedelta(days=1), row["lan_kiem"]
        con.execute("UPDATE url_moi SET lan_kiem=?, last_check=?, verdict=?, coverage=?, next_check=?, trang_thai=? "
                    "WHERE path=?",
                    (lan, today.isoformat(), verdict, coverage, nxt.isoformat() if nxt else None,
                     "dang_theo_doi" if nxt else "qua_han", path))


def check_due(today=None, progress=None):
    """Kiểm tra index các URL mới đến hạn → (số đã kiểm, số mới được index, danh sách quá hạn mới)."""
    from .core import google_index_paths
    today = today or date.today()
    paths = due(today)
    if not paths:
        return 0, 0, []
    hits = google_index_paths(paths, progress=progress)
    before = {r["path"]: r["trang_thai"] for r in all_rows()}
    for h in hits:
        record(h["path"], h, today)
    after = {r["path"]: r for r in all_rows()}
    newly = sum(1 for p in paths if after[p]["trang_thai"] == "da_index")
    late = [p for p in paths if after[p]["trang_thai"] == "qua_han" and before.get(p) != "qua_han"]
    return len(paths), newly, late


def all_rows():
    with _con() as con:
        return [dict(r) for r in con.execute("SELECT * FROM url_moi ORDER BY first_seen DESC, path")]


def table_rows(today=None):
    from .google_data import viet_hoa_coverage
    today = today or date.today()
    out = []
    for r in all_rows():
        first = date.fromisoformat(r["first_seen"])
        days = (date.fromisoformat(r["indexed_on"]) - first).days if r["indexed_on"] else None
        out.append({"URL": r["path"], "Trạng thái": TRANG_THAI_TEN.get(r["trang_thai"], r["trang_thai"]),
                    "Thấy lần đầu": first.strftime("%d/%m/%Y"),
                    "Index sau": (f"{days} ngày" if days is not None else
                                  f"(đã {(today - first).days} ngày)" if r["trang_thai"] == "dang_theo_doi" else ""),
                    "Google ghi": viet_hoa_coverage(r["coverage"]), "Số lần kiểm tra": r["lan_kiem"],
                    "Kiểm tra tiếp": date.fromisoformat(r["next_check"]).strftime("%d/%m/%Y") if r["next_check"] else ""})
    return out
