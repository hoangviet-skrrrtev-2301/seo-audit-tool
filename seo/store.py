"""Kho dữ liệu: mỗi lần quét = một "bản chụp" lưu trong du-lieu/seo.db (SQLite)."""
import json
from pathlib import Path
import sqlite3
import zlib
from collections import Counter

from .config import DATA_DIR

DB_PATH = DATA_DIR / "seo.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site TEXT, base TEXT, mode TEXT, started TEXT, finished TEXT,
    n_pages INTEGER, n_loi INTEGER, n_canh_bao INTEGER, n_thong_tin INTEGER,
    meta_json TEXT
);
CREATE TABLE IF NOT EXISTS pages (
    run_id INTEGER, url TEXT, data_json TEXT,
    PRIMARY KEY (run_id, url)
);
CREATE TABLE IF NOT EXISTS issues (
    run_id INTEGER, url TEXT, muc_do TEXT, nhom TEXT, ma TEXT, mo_ta TEXT, chi_tiet TEXT
);
CREATE TABLE IF NOT EXISTS images (
    run_id INTEGER, url TEXT, data_json TEXT,
    PRIMARY KEY (run_id, url)
);
CREATE TABLE IF NOT EXISTS page_sources (
    run_id INTEGER, url TEXT, text_z BLOB, html_z BLOB,
    PRIMARY KEY (run_id, url)
);
CREATE INDEX IF NOT EXISTS idx_issues_run ON issues(run_id);
CREATE TABLE IF NOT EXISTS cwv_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site TEXT, base TEXT, source TEXT, started TEXT, finished TEXT, n INTEGER
);
CREATE TABLE IF NOT EXISTS cwv (
    run_id INTEGER, path TEXT, thiet_bi TEXT, data_json TEXT,
    PRIMARY KEY (run_id, path, thiet_bi)
);
CREATE TABLE IF NOT EXISTS google_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT, started TEXT, tu TEXT, den TEXT, kieu TEXT, data_json TEXT
);
CREATE TABLE IF NOT EXISTS gsc_intent (
    query TEXT PRIMARY KEY,
    intent TEXT NOT NULL,
    nguon TEXT NOT NULL,
    model TEXT DEFAULT '',
    ly_do TEXT DEFAULT '',
    cap_nhat TEXT NOT NULL
);
"""


class _AutoCloseConnection(sqlite3.Connection):
    """Tự động commit/rollback VÀ đóng kết nối khi thoát khối `with`, tránh giữ file lock trên Windows."""

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            return super().__exit__(exc_type, exc_val, exc_tb)
        finally:
            self.close()


def open_db(path=None, timeout: float = 15.0):
    """Mở kết nối SQLite an toàn (bật WAL + busy_timeout chống khoá DB khi chạy song song, tự đóng gọn khi dùng `with`)."""
    p = Path(path) if path is not None else DB_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p, timeout=timeout, factory=_AutoCloseConnection)
    con.row_factory = sqlite3.Row
    con.execute(f"PRAGMA busy_timeout = {int(timeout * 1000)}")
    try:
        con.execute("PRAGMA journal_mode = WAL")
        con.execute("PRAGMA synchronous = NORMAL")
    except sqlite3.OperationalError:
        pass
    con.execute("PRAGMA foreign_keys = ON")
    return con


def connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = open_db(DB_PATH)
    con.executescript(SCHEMA)
    cols = {r["name"] for r in con.execute("PRAGMA table_info(runs)")}
    if "nguon" not in cols:       # thêm cột cho kho dữ liệu cũ (05–06/11/2026)
        con.execute("ALTER TABLE runs ADD COLUMN nguon TEXT DEFAULT 'thu_cong'")
        con.execute("UPDATE runs SET nguon = 'tu_dong' WHERE started >= '2026-11-06T10:03' AND started < '2026-11-06T10:04'")
    if "ghi_chu" not in cols:
        con.execute("ALTER TABLE runs ADD COLUMN ghi_chu TEXT DEFAULT ''")
    return con


def _public(rec):
    return {k: v for k, v in rec.items() if not k.startswith("_")}


def save_run(run, issues):
    counts = Counter(i["muc_do"] for i in issues)
    meta = {k: run.get(k) for k in ("sitemap_urls", "sitemap_sources", "sitemap_errors", "redirects", "link_status",
                                    "resources", "external_status", "da_quet")}
    meta["co_llms"] = run.get("llms_text") is not None
    meta["co_robots"] = run.get("robots_text") is not None
    if run.get("llms_text") is not None:
        meta["llms_text"] = str(run["llms_text"])[:30000]
    if run.get("robots_text") is not None:
        meta["robots_text"] = str(run["robots_text"])[:30000]
    with connect() as con:
        cur = con.execute(
            "INSERT INTO runs (site, base, mode, started, finished, n_pages, n_loi, n_canh_bao, n_thong_tin, meta_json,"
            " nguon, ghi_chu) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (run["site"], run["base"], run["mode"], run["started"], run["finished"], len(run["pages"]),
             counts.get("loi", 0), counts.get("canh_bao", 0), counts.get("thong_tin", 0),
             json.dumps(meta, ensure_ascii=False), run.get("nguon", "thu_cong"), run.get("ghi_chu", "")),
        )
        run_id = cur.lastrowid
        con.executemany("INSERT INTO pages VALUES (?,?,?)",
                        [(run_id, u, json.dumps(_public(r), ensure_ascii=False)) for u, r in run["pages"].items()])
        con.executemany("INSERT INTO issues VALUES (?,?,?,?,?,?,?)",
                        [(run_id, i["url"], i["muc_do"], i["nhom"], i["ma"], i["mo_ta"], i["chi_tiet"])
                         for i in issues])
        con.executemany("INSERT INTO images VALUES (?,?,?)",
                        [(run_id, u, json.dumps(d, ensure_ascii=False)) for u, d in run.get("images", {}).items()])
        src_rows = []
        for u, r in run["pages"].items():
            txt = r.get("_text") or ""
            htm = r.get("_html") or ""
            if txt or htm:
                src_rows.append((run_id, u,
                                 zlib.compress(txt.encode("utf-8", errors="ignore")) if txt else None,
                                 zlib.compress(htm.encode("utf-8", errors="ignore")) if htm else None))
        if src_rows:
            con.executemany("INSERT OR REPLACE INTO page_sources VALUES (?,?,?,?)", src_rows)
    return run_id


def update_run_in_place(run_id, run, issues):
    """Cập nhật bổ sung các hạng mục (ảnh, CSS/JS, link ngoài) và tính lại danh sách vấn đề ngay trên bản quét `run_id`."""
    counts = Counter(i["muc_do"] for i in issues)
    meta = dict(run.get("meta") or {})
    for k in ("sitemap_urls", "sitemap_sources", "sitemap_errors", "redirects", "link_status",
              "resources", "external_status", "da_quet"):
        if k in run and run.get(k) is not None:
            meta[k] = run[k]
    if "llms_text" in run:
        if run.get("llms_text") is not None:
            meta["co_llms"] = True
            meta["llms_text"] = str(run["llms_text"])[:30000]
        else:
            meta["co_llms"] = False
            meta.pop("llms_text", None)
    if "robots_text" in run:
        if run.get("robots_text") is not None:
            meta["co_robots"] = True
            meta["robots_text"] = str(run["robots_text"])[:30000]
        else:
            meta["co_robots"] = False
            meta.pop("robots_text", None)
    with connect() as con:
        con.execute(
            "UPDATE runs SET finished = ?, n_pages = ?, n_loi = ?, n_canh_bao = ?, n_thong_tin = ?, meta_json = ? WHERE id = ?",
            (run.get("finished") or run.get("started"), len(run["pages"]),
             counts.get("loi", 0), counts.get("canh_bao", 0), counts.get("thong_tin", 0),
             json.dumps(meta, ensure_ascii=False), run_id),
        )
        con.execute("DELETE FROM pages WHERE run_id = ?", (run_id,))
        con.executemany("INSERT INTO pages VALUES (?,?,?)",
                        [(run_id, u, json.dumps(_public(r), ensure_ascii=False)) for u, r in run["pages"].items()])
        con.execute("DELETE FROM issues WHERE run_id = ?", (run_id,))
        con.executemany("INSERT INTO issues VALUES (?,?,?,?,?,?,?)",
                        [(run_id, i["url"], i["muc_do"], i["nhom"], i["ma"], i["mo_ta"], i["chi_tiet"])
                         for i in issues])
        con.execute("DELETE FROM images WHERE run_id = ?", (run_id,))
        con.executemany("INSERT INTO images VALUES (?,?,?)",
                        [(run_id, u, json.dumps(d, ensure_ascii=False)) for u, d in (run.get("images") or {}).items()])
        # Xoá page_sources của các URL đã bị gỡ khỏi bản quét (nếu có)
        if run["pages"]:
            existing_src_urls = [r[0] for r in con.execute("SELECT url FROM page_sources WHERE run_id = ?", (run_id,))]
            removed_src = [u for u in existing_src_urls if u not in run["pages"]]
            if removed_src:
                con.executemany("DELETE FROM page_sources WHERE run_id = ? AND url = ?", [(run_id, u) for u in removed_src])
        src_rows = []
        for u, r in run["pages"].items():
            if r.get("_restored_source"):
                continue
            if "_html" in r or "_text" in r:
                txt = r.get("_text") or ""
                htm = r.get("_html") or ""
                if txt or htm:
                    src_rows.append((run_id, u,
                                     zlib.compress(txt.encode("utf-8", errors="ignore")) if txt else None,
                                     zlib.compress(htm.encode("utf-8", errors="ignore")) if htm else None))
        if src_rows:
            con.executemany("INSERT OR REPLACE INTO page_sources VALUES (?,?,?,?)", src_rows)
    return run_id


def list_runs(site=None, limit=100):
    with connect() as con:
        sql = "SELECT * FROM runs"
        args = []
        if site:
            sql += " WHERE site = ?"
            args.append(site)
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        return [dict(r) for r in con.execute(sql, args)]


def get_run(run_id):
    with connect() as con:
        row = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not row:
            return None
        run = dict(row)
        run["meta"] = json.loads(run.pop("meta_json") or "{}")
        run["pages"] = {r["url"]: json.loads(r["data_json"])
                        for r in con.execute("SELECT url, data_json FROM pages WHERE run_id = ?", (run_id,))}
        run["issues"] = [dict(r) for r in con.execute(
            "SELECT url, muc_do, nhom, ma, mo_ta, chi_tiet FROM issues WHERE run_id = ?", (run_id,))]
        run["images"] = {r["url"]: json.loads(r["data_json"])
                         for r in con.execute("SELECT url, data_json FROM images WHERE run_id = ?", (run_id,))}
        return run


def previous_run_id(run_id, site):
    with connect() as con:
        row = con.execute("SELECT id FROM runs WHERE site = ? AND id < ? ORDER BY id DESC LIMIT 1",
                          (site, run_id)).fetchone()
        return row["id"] if row else None


# ---------------------------------------------------------------- Core Web Vitals
def save_cwv_run(run):
    with connect() as con:
        cur = con.execute("INSERT INTO cwv_runs (site, base, source, started, finished, n) VALUES (?,?,?,?,?,?)",
                          (run["site"], run["base"], run["source"], run["started"], run["finished"],
                           len(run["results"])))
        run_id = cur.lastrowid
        con.executemany("INSERT INTO cwv VALUES (?,?,?,?)",
                        [(run_id, r["path"], r["thiet_bi"], json.dumps(r, ensure_ascii=False))
                         for r in run["results"]])
    return run_id


def list_cwv_runs(site=None, limit=100):
    with connect() as con:
        sql, args = "SELECT * FROM cwv_runs", []
        if site:
            sql += " WHERE site = ?"
            args.append(site)
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        return [dict(r) for r in con.execute(sql, args)]


def cwv_all_results(site):
    """Mọi kết quả đo tốc độ của site, MỚI → CŨ (để lấy lần đo mới nhất của từng trang × thiết bị)."""
    with connect() as con:
        out = []
        for r in con.execute("SELECT r.id, r.started, r.source, c.data_json FROM cwv c JOIN cwv_runs r ON r.id = c.run_id "
                             "WHERE r.site = ? ORDER BY r.id DESC, c.rowid", (site,)):
            x = json.loads(r["data_json"])
            x.update(_run=r["id"], _luc=r["started"], _nguon=r["source"])
            out.append(x)
        return out


def get_cwv_run(run_id):
    with connect() as con:
        row = con.execute("SELECT * FROM cwv_runs WHERE id = ?", (run_id,)).fetchone()
        if not row:
            return None
        run = dict(row)
        run["results"] = [json.loads(r["data_json"]) for r in con.execute(
            "SELECT data_json FROM cwv WHERE run_id = ? ORDER BY rowid", (run_id,))]
        return run


def cwv_history(site, path, thiet_bi):
    """Các lần đo của một trang + thiết bị, cũ → mới."""
    with connect() as con:
        rows = con.execute(
            "SELECT r.id, r.started, r.source, c.data_json FROM cwv c JOIN cwv_runs r ON r.id = c.run_id"
            " WHERE r.site = ? AND c.path = ? AND c.thiet_bi = ? ORDER BY r.id", (site, path, thiet_bi))
        return [dict(id=r["id"], started=r["started"], source=r["source"], **json.loads(r["data_json"]))
                for r in rows]


def delete_cwv_run(run_id):
    with connect() as con:
        con.execute("DELETE FROM cwv WHERE run_id = ?", (run_id,))
        con.execute("DELETE FROM cwv_runs WHERE id = ?", (run_id,))


def delete_run(run_id):
    with connect() as con:
        for t in ("pages", "issues", "images", "page_sources"):
            con.execute(f"DELETE FROM {t} WHERE run_id = ?", (run_id,))
        con.execute("DELETE FROM runs WHERE id = ?", (run_id,))


def get_page_sources(run_id):
    """Đọc nội dung chữ toàn trang và mã HTML gốc đã nén của một bản quét → {url: {'text': str, 'html': str}}."""
    out = {}
    with connect() as con:
        for r in con.execute("SELECT url, text_z, html_z FROM page_sources WHERE run_id = ?", (run_id,)):
            txt = zlib.decompress(r["text_z"]).decode("utf-8", errors="ignore") if r["text_z"] else ""
            htm = zlib.decompress(r["html_z"]).decode("utf-8", errors="ignore") if r["html_z"] else ""
            out[r["url"]] = {"text": txt, "html": htm}
    return out


# ---------------------------------------------------------------- Search Console + GA4
# kind = "search" (Search Console + GA4 theo kỳ) | "index" (kiểm tra index thật từng URL)
def save_google_run(kind, data, started):
    with connect() as con:
        cur = con.execute("INSERT INTO google_runs (kind, started, tu, den, kieu, data_json) VALUES (?,?,?,?,?,?)",
                          (kind, started, (data.get("ky") or ["", ""])[0], (data.get("ky") or ["", ""])[1],
                           data.get("kieu", ""), json.dumps(data, ensure_ascii=False)))
        return cur.lastrowid


def list_google_runs(kind, limit=100):
    with connect() as con:
        return [dict(r) for r in con.execute(
            "SELECT id, kind, started, tu, den, kieu FROM google_runs WHERE kind = ? ORDER BY id DESC LIMIT ?",
            (kind, limit))]


def get_google_run(run_id):
    with connect() as con:
        row = con.execute("SELECT * FROM google_runs WHERE id = ?", (run_id,)).fetchone()
        if not row:
            return None
        run = dict(row)
        run["data"] = json.loads(run.pop("data_json"))
        return run


def update_google_run(run_id, data):
    """Ghi lại dữ liệu của một lần lấy từ Google (dùng khi kiểm tra index thêm từng trang lẻ)."""
    with connect() as con:
        con.execute("UPDATE google_runs SET data_json = ?, kieu = ? WHERE id = ?",
                    (json.dumps(data, ensure_ascii=False), data.get("kieu", ""), run_id))


def delete_google_run(run_id):
    with connect() as con:
        con.execute("DELETE FROM google_runs WHERE id = ?", (run_id,))


# ---------------------------------------------------------------- ghi chú + dọn bản quét cũ
def set_note(run_id, note):
    """Ghi chú cho một lần quét. Bản có ghi chú được GIỮ khi tự dọn."""
    with connect() as con:
        con.execute("UPDATE runs SET ghi_chu = ? WHERE id = ?", ((note or "").strip(), run_id))


def delete_runs(ids):
    for i in ids:
        delete_run(i)


def prune_plan(policy=None, today=None):
    """Bản quét sẽ bị xoá theo quy tắc → list run dict.

    policy: {giu_moi_ban_ngay: 30, sau_do: tuan | thang | tat_ca}
      - bản trong N ngày gần nhất: giữ hết
      - cũ hơn: mỗi tuần (hoặc tháng) giữ bản cuối cùng của từng website × kiểu quét; tat_ca = không xoá
      - luôn giữ: bản có ghi chú, 2 bản mới nhất của mỗi website × kiểu quét
    """
    from datetime import date, datetime, timedelta
    policy = policy or {}
    keep_days = int(policy.get("giu_moi_ban_ngay", 30))
    mode = policy.get("sau_do", "tuan")
    if mode == "tat_ca":
        return []
    cutoff = str((today or date.today()) - timedelta(days=keep_days))
    runs = list_runs(limit=100000)
    newest = {}
    for r in runs:                                 # mới → cũ
        newest.setdefault((r["site"], r["mode"]), []).append(r["id"])
    protect = {i for ids in newest.values() for i in ids[:2]}
    try:                                           # bản quét mà báo cáo tuần / tháng dùng → giữ lại
        from .bao_cao import run_can_giu
        protect |= run_can_giu()
    except Exception:  # noqa: BLE001
        pass
    seen, out = set(), []
    for r in runs:
        if r["id"] in protect or (r.get("ghi_chu") or "").strip() or r["started"][:10] >= cutoff:
            continue
        d = datetime.fromisoformat(r["started"]).date()
        bucket = d.isocalendar()[:2] if mode == "tuan" else (d.year, d.month)
        key = (r["site"], r["mode"], bucket)
        if key in seen:                            # đã giữ bản mới hơn trong cùng tuần / tháng
            out.append(r)
        else:
            seen.add(key)
    return out


def page_history(path):
    """Bản ghi của một trang qua mọi lần quét (cũ → mới): [{id, started, mode, nguon, rec}]."""
    with connect() as con:
        rows = con.execute(
            "SELECT r.id, r.started, r.mode, r.nguon, r.site, p.data_json FROM pages p JOIN runs r ON r.id = p.run_id "
            "WHERE p.url LIKE ? ORDER BY r.id", ("%" + path,)).fetchall()
    out = []
    for r in rows:
        rec = json.loads(r["data_json"])
        if rec.get("path") == path:
            out.append({"id": r["id"], "started": r["started"], "mode": r["mode"], "nguon": r["nguon"],
                        "site": r["site"], "rec": rec})
    return out


# ---------------------------------------------------------------- thu gọn dung lượng cơ sở dữ liệu (page_sources + VACUUM)
def source_prune_ids(policy=None, today=None) -> list[int]:
    """Danh sách `run_id` sẽ được xoá bớt mã HTML & văn bản thô (`page_sources`) để giảm dung lượng `seo.db`.
    Giữ nguyên 100% bảng `runs`, `pages`, `issues`, `images` (So sánh 2 lần quét, Báo cáo, Lịch sử trang vẫn còn nguyên).
    Luôn bảo vệ `page_sources` của:
      - Mọi bản quét trong `giu_ma_nguon_ngay` (mặc định 10 ngày gần nhất).
      - Tối thiểu 2 bản mới nhất của mỗi `(site, mode)` (phòng khi dự án lâu hơn 10 ngày chưa quét mới).
      - Bản có `ghi_chu`.
      - Bản còn hạng mục chưa quét đủ (`da_quet`) chờ *Quét bổ sung*.
    """
    from datetime import date, timedelta

    policy = policy or {}
    keep_days = max(int(policy.get("giu_ma_nguon_ngay", 10) or 10), 1)
    cutoff = str((today or date.today()) - timedelta(days=keep_days))
    runs = list_runs(limit=100000)
    newest = {}
    protect = set()
    for r in runs:
        newest.setdefault((r["site"], r["mode"]), []).append(r["id"])
        if (r.get("started") or "")[:10] >= cutoff:
            protect.add(r["id"])
        if (r.get("ghi_chu") or "").strip():
            protect.add(r["id"])
        try:
            dq = (json.loads(r.get("meta_json") or "{}")).get("da_quet")
            if isinstance(dq, dict):
                mode_r = r.get("mode", "full")
                need_keys = ("anh", "tai_nguyen", "link_ngoai") if mode_r == "full" else (
                    ("anh", "tai_nguyen") if mode_r == "nhanh" else ("anh",)
                )
                if not all(dq.get(k, True) for k in need_keys):
                    protect.add(r["id"])
        except Exception:  # noqa: BLE001
            pass
    for ids in newest.values():
        protect.update(ids[:2])
    with connect() as con:
        have_src = {int(r[0]) for r in con.execute("SELECT DISTINCT run_id FROM page_sources")}
    return sorted(have_src - protect)


def db_storage_stats(policy=None, today=None) -> dict:
    """Thống kê dung lượng thực tế của `seo.db` (MB) & lượng dung lượng có thể thu hồi ngay."""
    total_mb = round(DB_PATH.stat().st_size / 1048576, 2) if DB_PATH.exists() else 0.0
    if not DB_PATH.exists():
        return {
            "total_mb": 0.0,
            "freelist_mb": 0.0,
            "src_runs": 0,
            "src_mb": 0.0,
            "cleanable_src_runs": 0,
            "cleanable_src_mb": 0.0,
            "estimated_save_mb": 0.0,
        }
    clean_ids = source_prune_ids(policy=policy, today=today)
    with connect() as con:
        ps = int((con.execute("PRAGMA page_size").fetchone() or [4096])[0])
        fl = int((con.execute("PRAGMA freelist_count").fetchone() or [0])[0])
        freelist_mb = round((ps * fl) / 1048576, 2)
        sr = con.execute(
            "SELECT COUNT(DISTINCT run_id), COALESCE(SUM(LENGTH(text_z)), 0) + COALESCE(SUM(LENGTH(html_z)), 0) FROM page_sources"
        ).fetchone()
        src_runs = int((sr[0] if sr else 0) or 0)
        src_mb = round(float((sr[1] if sr else 0) or 0) / 1048576, 2)
        clean_src_mb = 0.0
        if clean_ids:
            q = f"SELECT COALESCE(SUM(LENGTH(text_z)), 0) + COALESCE(SUM(LENGTH(html_z)), 0) FROM page_sources WHERE run_id IN ({','.join('?' * len(clean_ids))})"
            cb = con.execute(q, tuple(clean_ids)).fetchone()
            clean_src_mb = round(float((cb[0] if cb else 0) or 0) / 1048576, 2)
    return {
        "total_mb": total_mb,
        "freelist_mb": freelist_mb,
        "src_runs": src_runs,
        "src_mb": src_mb,
        "cleanable_src_runs": len(clean_ids),
        "cleanable_src_mb": clean_src_mb,
        "estimated_save_mb": round(freelist_mb + clean_src_mb, 2),
    }


def prune_page_sources(policy=None, today=None) -> int:
    """Xoá mã HTML & văn bản thô (`page_sources`) của các bản quét cũ ngoài ngưỡng `giu_ma_nguon_ngay` (mặc định 10 ngày),
    đồng thời giữ gọn bảng ảnh chụp `google_runs` (`kind='search'`, tối đa 10 bản mới nhất vì dữ liệu ngày đã lưu riêng).
    Trả về số bản quét đã dọn `page_sources`."""
    to_clean = source_prune_ids(policy=policy, today=today)
    with connect() as con:
        if to_clean:
            q = f"DELETE FROM page_sources WHERE run_id IN ({','.join('?' * len(to_clean))})"
            con.execute(q, tuple(to_clean))
        con.execute(
            "DELETE FROM google_runs WHERE kind = 'search' AND id NOT IN "
            "(SELECT id FROM google_runs WHERE kind = 'search' ORDER BY id DESC LIMIT 10)"
        )
    return len(to_clean)


def vacuum_db() -> tuple[float, float]:
    """Chạy `VACUUM` + gộp WAL trên `seo.db` để trả lại các vùng trống đã xoá cho ổ cứng → `(before_mb, after_mb)`."""
    if not DB_PATH.exists():
        return 0.0, 0.0
    before_mb = round(DB_PATH.stat().st_size / 1048576, 2)
    con = sqlite3.connect(DB_PATH, timeout=30.0, isolation_level=None)
    try:
        con.execute("PRAGMA busy_timeout = 30000")
        con.execute("VACUUM")
        try:
            con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        except sqlite3.OperationalError:
            pass
    finally:
        con.close()
    after_mb = round(DB_PATH.stat().st_size / 1048576, 2)
    return before_mb, after_mb


def compact_db(policy=None, today=None, delete_old_runs: bool = True, run_vacuum: bool = True) -> dict:
    """Dọn bản quét cũ quá hạn (tuỳ chọn), dọn mã HTML/văn bản thô cũ hơn `giu_ma_nguon_ngay` (mặc định 10 ngày)
    và nén `VACUUM` thu hồi dung lượng ổ cứng."""
    before_mb = round(DB_PATH.stat().st_size / 1048576, 2) if DB_PATH.exists() else 0.0
    deleted_runs = 0
    if delete_old_runs:
        old = prune_plan(policy=policy, today=today)
        if old:
            delete_runs([r["id"] for r in old])
            deleted_runs = len(old)
    cleaned_src = prune_page_sources(policy=policy, today=today)
    if run_vacuum and DB_PATH.exists():
        _, after_mb = vacuum_db()
    else:
        after_mb = round(DB_PATH.stat().st_size / 1048576, 2) if DB_PATH.exists() else 0.0
    return {
        "before_mb": before_mb,
        "after_mb": after_mb,
        "saved_mb": round(max(0.0, before_mb - after_mb), 2),
        "deleted_runs": deleted_runs,
        "cleaned_src_runs": cleaned_src,
    }
