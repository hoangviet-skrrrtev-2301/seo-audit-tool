"""Nhật ký tối ưu SEO (SEO Annotations): kết hợp tự động phát hiện thay đổi từ các bản quét website
và ghi chú tối ưu thủ công của người dùng, kèm đánh giá hiệu quả Trước vs Sau mốc tối ưu (GSC + GA4).

- Tự động phát hiện: quét lịch sử các bản quét toàn site (`runs`) để ghi nhận các mốc ngày trang có thay đổi
  (đổi Title, sửa Meta description, đổi H1, cập nhật nội dung / số từ, thêm/sửa Schema, đổi Canonical...).
- Ghi chú thủ công: lưu trong bảng `nhat_ky_seo` của `seo.db` (ngày, url, tu_khoa, hang_muc, mo_ta, ghi_chu).
- Đánh giá hiệu quả Trước vs Sau: với một mốc ngày `ngay` (và `url` / `tu_khoa`), so sánh số liệu `so_ngay` (mặc định 14 ngày)
  trước mốc đó với `so_ngay` sau mốc đó (hoặc tới ngày có dữ liệu gần nhất).
"""
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from . import store
from .diff import compare
from .google_sync import _con as _gcon

SCHEMA = """
CREATE TABLE IF NOT EXISTS nhat_ky_seo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ngay TEXT NOT NULL,
    url TEXT DEFAULT '',
    tu_khoa TEXT DEFAULT '',
    hang_muc TEXT DEFAULT 'Nội dung / On-page',
    mo_ta TEXT NOT NULL,
    ghi_chu TEXT DEFAULT '',
    tao_luc TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_nhat_ky_ngay ON nhat_ky_seo(ngay);
CREATE INDEX IF NOT EXISTS idx_nhat_ky_url ON nhat_ky_seo(url);
"""

HANG_MUC = [
    "Nội dung / On-page",
    "Meta Description / CTR",
    "Liên kết nội bộ (Internal Link)",
    "Backlink / Off-page",
    "Cấu trúc / Schema / Kỹ thuật",
    "Tốc độ / Core Web Vitals",
    "Tối ưu chuyển đổi (CTA / UX)",
    "Khác",
]


def _db():
    con = store.connect()
    con.executescript(SCHEMA)
    return con


def chuan_path(u):
    s = (u or "").strip()
    if not s:
        return ""
    if s.startswith(("http://", "https://")):
        return urlparse(s).path or "/"
    return s if s.startswith("/") else "/" + s


def them(ngay, mo_ta, url="", tu_khoa="", hang_muc="Nội dung / On-page", ghi_chu=""):
    """Thêm một ghi chú tối ưu thủ công → id."""
    ngay_str = str(ngay)[:10] if ngay else str(date.today())
    mo_ta_clean = (mo_ta or "").strip()
    if not mo_ta_clean:
        return None
    hm = hang_muc if hang_muc in HANG_MUC else HANG_MUC[0]
    p = chuan_path(url) if (url or "").strip() else ""
    tk_clean = " ".join((tu_khoa or "").strip().lower().split())
    with _db() as con:
        cur = con.execute(
            "INSERT INTO nhat_ky_seo (ngay, url, tu_khoa, hang_muc, mo_ta, ghi_chu, tao_luc) VALUES (?,?,?,?,?,?,?)",
            (ngay_str, p, tk_clean, hm, mo_ta_clean, (ghi_chu or "").strip(),
             datetime.now().isoformat(timespec="seconds")),
        )
        return cur.lastrowid


def cap_nhat(item_id, ngay, mo_ta, url="", tu_khoa="", hang_muc="Nội dung / On-page", ghi_chu=""):
    ngay_str = str(ngay)[:10] if ngay else str(date.today())
    mo_ta_clean = (mo_ta or "").strip()
    if not mo_ta_clean:
        return False
    hm = hang_muc if hang_muc in HANG_MUC else HANG_MUC[0]
    p = chuan_path(url) if (url or "").strip() else ""
    tk_clean = " ".join((tu_khoa or "").strip().lower().split())
    with _db() as con:
        con.execute(
            "UPDATE nhat_ky_seo SET ngay=?, url=?, tu_khoa=?, hang_muc=?, mo_ta=?, ghi_chu=? WHERE id=?",
            (ngay_str, p, tk_clean, hm, mo_ta_clean, (ghi_chu or "").strip(), int(item_id)),
        )
    return True


def xoa(item_id):
    with _db() as con:
        con.execute("DELETE FROM nhat_ky_seo WHERE id = ?", (int(item_id),))


def danh_sach_thu_cong(url=None, tu_khoa=None, tu_ngay=None, den_ngay=None):
    """Lấy danh sách các mốc ghi chú thủ công (mới → cũ)."""
    q = "SELECT * FROM nhat_ky_seo WHERE 1=1"
    args = []
    if url:
        p = chuan_path(url)
        q += " AND (url = ? OR url = '')"
        args.append(p)
    if tu_khoa:
        tk_c = " ".join(tu_khoa.strip().lower().split())
        q += " AND (tu_khoa = ? OR tu_khoa = '')"
        args.append(tk_c)
    if tu_ngay:
        q += " AND ngay >= ?"
        args.append(str(tu_ngay)[:10])
    if den_ngay:
        q += " AND ngay <= ?"
        args.append(str(den_ngay)[:10])
    q += " ORDER BY ngay DESC, id DESC"
    with _db() as con:
        rows = [dict(r) for r in con.execute(q, tuple(args))]
    for r in rows:
        r["nguon"] = "thu_cong"
        r["nguon_nhan"] = "✍️ Thủ công"
    return rows


def tu_dong_theo_trang(path, site="live"):
    """Tự động phát hiện các mốc thay đổi của 1 trang qua các bản quét website."""
    p = chuan_path(path)
    hist = [h for h in store.page_history(p) if h["site"] == site]
    out = []
    for prev, cur in zip(hist, hist[1:]):
        a = {"pages": {cur["rec"]["url"]: prev["rec"]}, "mode": "url", "issues": []}
        b = {"pages": {cur["rec"]["url"]: cur["rec"]}, "mode": "url", "issues": []}
        changes, _, _ = compare(a, b)
        for c in changes:
            ngay_str = str(cur["started"])[:10]
            loai = c["loai"]
            hm = "Nội dung / On-page"
            if "meta" in loai.lower():
                hm = "Meta Description / CTR"
            elif "schema" in loai.lower() or "canonical" in loai.lower() or "noindex" in loai.lower():
                hm = "Cấu trúc / Schema / Kỹ thuật"
            out.append({
                "id": f"auto-{cur['id']}-{loai}",
                "ngay": ngay_str,
                "thoi_gian": cur["started"],
                "url": p,
                "tu_khoa": "",
                "hang_muc": hm,
                "mo_ta": f"{loai} (Bản quét #{cur['id']})",
                "ghi_chu": f"Trước: {c.get('truoc', '')} → Sau: {c.get('sau', '')}",
                "nguon": "tu_dong",
                "nguon_nhan": "🤖 Tự động (Quét web)",
                "muc_do": c["muc_do"],
            })
    return list(reversed(out))


def tu_dong_toan_site(site="live", limit_runs=15):
    """Tự động trích xuất các mốc thay đổi trên toàn site qua `limit_runs` bản quét toàn bộ gần nhất."""
    runs = [r for r in store.list_runs(site=site, limit=100) if r["mode"] == "full"][:limit_runs]
    if len(runs) < 2:
        return []
    # runs đang sắp mới → cũ, đảo lại cũ → mới để so sánh liên tiếp
    runs_asc = list(reversed(runs))
    out = []
    for prev_m, cur_m in zip(runs_asc, runs_asc[1:]):
        r_old = store.get_run(prev_m["id"])
        r_new = store.get_run(cur_m["id"])
        if not r_old or not r_new:
            continue
        changes, _, _ = compare(r_old, r_new)
        if not changes:
            continue
        ngay_str = str(cur_m["started"])[:10]
        # Gộp theo URL trong cùng 1 lần quét để bảng gọn gàng
        by_url = {}
        for c in changes:
            u = c["url"]
            by_url.setdefault(u, []).append(c)
        for u, ch_list in by_url.items():
            loai_list = ", ".join(c["loai"] for c in ch_list)
            chi_tiet = " | ".join(f"{c['loai']}: {c.get('truoc', '')} → {c.get('sau', '')}" for c in ch_list[:3])
            out.append({
                "id": f"auto-{cur_m['id']}-{u}",
                "ngay": ngay_str,
                "thoi_gian": cur_m["started"],
                "url": u,
                "tu_khoa": "",
                "hang_muc": "Nội dung / On-page",
                "mo_ta": f"Thay đổi: {loai_list} (Quét #{cur_m['id']})",
                "ghi_chu": chi_tiet,
                "nguon": "tu_dong",
                "nguon_nhan": "🤖 Tự động (Quét web)",
            })
    return list(reversed(out))


def tat_ca_moc(url=None, site="live", bao_gom_tu_dong=True, tu_ngay=None, den_ngay=None):
    """Trả về danh sách hợp nhất cả Ghi chú thủ công và Tự động phát hiện (mới → cũ)."""
    manual = danh_sach_thu_cong(url=url, tu_ngay=tu_ngay, den_ngay=den_ngay)
    auto = []
    if bao_gom_tu_dong:
        auto = tu_dong_theo_trang(url, site=site) if url else tu_dong_toan_site(site=site)
        if tu_ngay:
            auto = [x for x in auto if x["ngay"] >= str(tu_ngay)[:10]]
        if den_ngay:
            auto = [x for x in auto if x["ngay"] <= str(den_ngay)[:10]]
    combined = manual + auto
    combined.sort(key=lambda x: (x["ngay"], 1 if x["nguon"] == "thu_cong" else 0), reverse=True)
    return combined


def _query_gsc_ga4(con, a, b, url=""):
    """Tính tổng clicks, impressions, position, su_kien (cta_click) của toàn site hoặc 1 URL trong khoảng [a, b]."""
    p = chuan_path(url) if url else ""
    if p:
        # Lọc theo đường dẫn cuối của cột page trong gsc_ngay (kieu='trang')
        rows = con.execute(
            "SELECT page, clicks, impressions, pos_sum FROM gsc_ngay WHERE kieu = 'trang' AND date BETWEEN ? AND ?",
            (str(a), str(b)),
        ).fetchall()
        clicks = imp = 0
        ps = 0.0
        for r in rows:
            rp = urlparse(r["page"] or "").path or "/"
            if rp == p:
                clicks += int(r["clicks"] or 0)
                imp += int(r["impressions"] or 0)
                ps += float(r["pos_sum"] or 0.0)
        cta_rows = con.execute(
            "SELECT a, key_events FROM ga4_ngay WHERE kieu = 'cta' AND date BETWEEN ? AND ?",
            (str(a), str(b)),
        ).fetchall()
        su_kien = sum(int(r["key_events"] or 0) for r in cta_rows if (urlparse(r["a"] or "/").path or "/") == p)
    else:
        r = con.execute(
            "SELECT SUM(clicks) c, SUM(impressions) i, SUM(pos_sum) p FROM gsc_ngay WHERE kieu = 'tong' AND date BETWEEN ? AND ?",
            (str(a), str(b)),
        ).fetchone()
        clicks = int((r["c"] if r else 0) or 0)
        imp = int((r["i"] if r else 0) or 0)
        ps = float((r["p"] if r else 0.0) or 0.0)
        r_cta = con.execute(
            "SELECT SUM(key_events) k FROM ga4_ngay WHERE kieu = 'kenh' AND date BETWEEN ? AND ?",
            (str(a), str(b)),
        ).fetchone()
        su_kien = int((r_cta["k"] if r_cta else 0) or 0)
    pos = (ps / imp) if imp > 0 else None
    ctr = (clicks / imp * 100.0) if imp > 0 else 0.0
    return {"clicks": clicks, "impressions": imp, "position": pos, "ctr": ctr, "su_kien": su_kien}


def danh_gia_truoc_sau(ngay_moc, url="", so_ngay=14, last_date=None):
    """So sánh hiệu quả `so_ngay` TRƯỚC mốc tối ưu và `so_ngay` SAU mốc tối ưu.
    Nếu sau mốc tối ưu chưa đủ `so_ngay`, tự động lấy số ngày hiện có và so sánh với đúng số ngày tương ứng trước mốc!
    """
    d_moc = date.fromisoformat(str(ngay_moc)[:10])
    with _gcon() as con:
        if last_date is None:
            r_max = con.execute("SELECT MAX(date) d FROM gsc_ngay WHERE kieu = 'tong'").fetchone()
            if not r_max or not r_max["d"]:
                return None
            last_date = date.fromisoformat(r_max["d"])
        elif isinstance(last_date, str):
            last_date = date.fromisoformat(last_date[:10])

        if d_moc >= last_date:
            return {
                "trang_thai": "chua_co_sau",
                "so_ngay": 0,
                "ghi_chu": f"Mốc tối ưu ({d_moc:%d/%m/%Y}) mới diễn ra – chờ dữ liệu Google sau ngày này.",
            }
        # Khoảng sau: từ d_moc + 1 đến min(d_moc + so_ngay, last_date)
        after_start = d_moc + timedelta(days=1)
        after_end = min(d_moc + timedelta(days=so_ngay), last_date)
        n_days = (after_end - after_start).days + 1
        # Khoảng trước: đúng n_days ngay trước d_moc (từ d_moc - n_days đến d_moc - 1)
        before_end = d_moc - timedelta(days=1)
        before_start = d_moc - timedelta(days=n_days)

        truoc = _query_gsc_ga4(con, before_start, before_end, url=url)
        sau = _query_gsc_ga4(con, after_start, after_end, url=url)

    return {
        "trang_thai": "du" if n_days >= so_ngay else "dang_theo_doi",
        "so_ngay": n_days,
        "so_ngay_muc_tieu": so_ngay,
        "ky_truoc": (str(before_start), str(before_end)),
        "ky_sau": (str(after_start), str(after_end)),
        "truoc": truoc,
        "sau": sau,
        "chenh_clicks": sau["clicks"] - truoc["clicks"],
        "chenh_impressions": sau["impressions"] - truoc["impressions"],
        "chenh_vi_tri": (truoc["position"] - sau["position"]) if (truoc["position"] and sau["position"]) else None,
        "chenh_su_kien": sau["su_kien"] - truoc["su_kien"],
    }
