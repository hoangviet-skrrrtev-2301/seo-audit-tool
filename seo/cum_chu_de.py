"""Ma trận Cụm chủ đề (Topic Cluster) – xây dựng bộ chủ đề theo chiến lược nội dung riêng, hỗ trợ 30+ chủ đề.

Mỗi Cụm chủ đề (`cum_chu_de`) gồm 3 nhóm URL tách biệt rõ ràng + bộ từ khoá:
1. 📌 Bài Pillar (Trang trụ cột – `pillar_url`, có thể 1 hoặc vài URL cách nhau dấu phẩy)
2. 📂 URL Danh mục (`category_url` – để riêng, dẫn thẳng tới chuyên mục đó)
3. 📝 Các bài Cluster (`cum_url` – danh sách bài viết vệ tinh bổ trợ cho Pillar)
4. 🔑 Bộ từ khoá (`bo_tu_khoa_id` liên kết với `🎯 Từ khoá` và/hoặc danh sách `tu_khoa_rieng`)

Cung cấp:
- Theo dõi tất cả URL (Pillar, Category, Cluster), từ khoá, 10 chỉ số GSC + GA4 theo thời gian & kỳ so sánh.
- Kiểm tra sức khoẻ Liên kết nội bộ trong cụm (từ lần quét website gần nhất):
  + Bài Cluster đã đặt link nội dung / khối phụ trỏ về Bài Pillar chưa? Chữ neo (anchor text) là gì?
  + Bài Pillar hoặc URL Danh mục (Category) đã trỏ link tới bài Cluster chưa?
- Bảng Tổng quan 30+ Chủ đề gọn gàng, hỗ trợ lọc / tìm nhanh mà không làm dài trang.
"""
from datetime import datetime
from urllib.parse import urlparse

from . import store, theo_doi_url as tdu, tu_khoa as tk
from .google_sync import _con, series
from .phan_loai import loai_trang

SCHEMA = """
CREATE TABLE IF NOT EXISTS cum_chu_de (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ten TEXT NOT NULL,
    pillar_url TEXT DEFAULT '',
    category_url TEXT DEFAULT '',
    thi_truong TEXT DEFAULT '',
    muc_tieu INTEGER DEFAULT 10,
    chi_so_chinh TEXT DEFAULT 'clicks',
    chi_so_hien_thi TEXT DEFAULT '',
    bo_tu_khoa_id INTEGER DEFAULT 0,
    tu_khoa_rieng TEXT DEFAULT '',
    ghi_chu TEXT DEFAULT '',
    tao_luc TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cum_url (
    cum_id INTEGER NOT NULL,
    path TEXT NOT NULL,
    vai_tro TEXT DEFAULT 'cluster',
    ghi_chu TEXT DEFAULT '',
    them_luc TEXT NOT NULL,
    PRIMARY KEY (cum_id, path)
);
CREATE INDEX IF NOT EXISTS idx_cum_url_id ON cum_url(cum_id);
"""

VAI_TRO = {
    "pillar": "Bài Pillar",
    "category": "Danh mục (Category)",
    "cluster": "Bài Cluster",
}


def _db():
    con = _con()
    con.executescript(SCHEMA)
    return con


def chuan_path(p):
    return tdu.chuan_path(p)


def parse_paths(raw):
    """Tách chuỗi nhiều URL / đường dẫn (ngăn cách bởi dấu phẩy, xuống dòng, khoảng trắng) → list đường dẫn chuẩn."""
    if not raw:
        return []
    if isinstance(raw, (list, tuple, set)):
        items = raw
    else:
        items = str(raw).replace("\n", ",").replace(";", ",").split(",")
    out = []
    for x in items:
        cp = chuan_path(x)
        if cp and cp not in out:
            out.append(cp)
    return out


def join_paths(paths):
    return ", ".join(parse_paths(paths))


def list_clusters():
    """Danh sách mọi Cụm chủ đề kèm số lượng bài Cluster và tổng số URL."""
    with _db() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM cum_chu_de ORDER BY id")]
        url_rows = con.execute("SELECT cum_id, path, vai_tro FROM cum_url ORDER BY path").fetchall()
    by_id = {}
    for r in url_rows:
        by_id.setdefault(r["cum_id"], []).append(dict(r))
    for c in rows:
        pillars = parse_paths(c.get("pillar_url"))
        cats = parse_paths(c.get("category_url"))
        extra = [u["path"] for u in by_id.get(c["id"], []) if u["path"] not in pillars and u["path"] not in cats]
        c["pillars"] = pillars
        c["categories"] = cats
        c["clusters"] = extra
        c["so_cluster"] = len(extra)
        c["tat_ca_url"] = list(dict.fromkeys(pillars + cats + extra))
        c["n"] = len(c["tat_ca_url"])
    return rows


def get_cluster(cum_id):
    for c in list_clusters():
        if c["id"] == int(cum_id):
            return c
    return None


def add_cluster(ten, pillar_url="", category_url="", cluster_urls=None, thi_truong="", muc_tieu=10,
                chi_so_chinh="clicks", bo_tu_khoa_id=0, tu_khoa_rieng="", ghi_chu=""):
    from .thi_truong import join_codes
    ten_c = (ten or "").strip() or "Chủ đề mới"
    pillars = join_paths(pillar_url)
    cats = join_paths(category_url)
    cs = chi_so_chinh if tdu.hop_le_chi_so(chi_so_chinh) else tdu.CHI_SO_MAC_DINH
    kws_clean = "\n".join(x["tu_khoa"] for x in tk.parse_keywords_input(tu_khoa_rieng))
    now = datetime.now().isoformat(timespec="seconds")
    with _db() as con:
        cid = con.execute(
            "INSERT INTO cum_chu_de (ten, pillar_url, category_url, thi_truong, muc_tieu, chi_so_chinh, "
            "bo_tu_khoa_id, tu_khoa_rieng, ghi_chu, tao_luc) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (ten_c, pillars, cats, join_codes(thi_truong), int(muc_tieu), cs,
             int(bo_tu_khoa_id or 0), kws_clean, (ghi_chu or "").strip(), now),
        ).lastrowid
        c_paths = parse_paths(cluster_urls)
        if c_paths:
            con.executemany(
                "INSERT OR IGNORE INTO cum_url (cum_id, path, vai_tro, ghi_chu, them_luc) VALUES (?,?,?,?,?)",
                [(cid, p, "cluster", "", now) for p in c_paths],
            )
    return cid


def update_cluster(cum_id, ten, pillar_url="", category_url="", thi_truong="", muc_tieu=10,
                   chi_so_chinh="clicks", bo_tu_khoa_id=0, tu_khoa_rieng="", ghi_chu=""):
    from .thi_truong import join_codes
    ten_c = (ten or "").strip() or "Chủ đề"
    pillars = join_paths(pillar_url)
    cats = join_paths(category_url)
    cs = chi_so_chinh if tdu.hop_le_chi_so(chi_so_chinh) else tdu.CHI_SO_MAC_DINH
    kws_clean = "\n".join(x["tu_khoa"] for x in tk.parse_keywords_input(tu_khoa_rieng))
    with _db() as con:
        con.execute(
            "UPDATE cum_chu_de SET ten=?, pillar_url=?, category_url=?, thi_truong=?, muc_tieu=?, "
            "chi_so_chinh=?, bo_tu_khoa_id=?, tu_khoa_rieng=?, ghi_chu=? WHERE id=?",
            (ten_c, pillars, cats, join_codes(thi_truong), int(muc_tieu), cs,
             int(bo_tu_khoa_id or 0), kws_clean, (ghi_chu or "").strip(), int(cum_id)),
        )


def set_chi_so_hien_thi(cum_id, chi_so_chinh, codes):
    cs = chi_so_chinh if tdu.hop_le_chi_so(chi_so_chinh) else tdu.CHI_SO_MAC_DINH
    valid = []
    for c in (codes or []):
        c = str(c or "").strip()
        if tdu.hop_le_chi_so(c) and c not in valid:
            valid.append(c)
    with _db() as con:
        con.execute("UPDATE cum_chu_de SET chi_so_chinh=?, chi_so_hien_thi=? WHERE id=?",
                    (cs, ",".join(valid), int(cum_id)))


def delete_cluster(cum_id):
    with _db() as con:
        con.execute("DELETE FROM cum_url WHERE cum_id = ?", (int(cum_id),))
        con.execute("DELETE FROM cum_chu_de WHERE id = ?", (int(cum_id),))


def add_cluster_urls(cum_id, paths):
    now = datetime.now().isoformat(timespec="seconds")
    clean = parse_paths(paths)
    with _db() as con:
        con.executemany(
            "INSERT OR IGNORE INTO cum_url (cum_id, path, vai_tro, ghi_chu, them_luc) VALUES (?,?,?,?,?)",
            [(int(cum_id), p, "cluster", "", now) for p in clean],
        )


def remove_cluster_urls(cum_id, paths):
    with _db() as con:
        con.executemany("DELETE FROM cum_url WHERE cum_id = ? AND path = ?", [(int(cum_id), p) for p in paths])


def replace_cluster_urls(cum_id, paths):
    now = datetime.now().isoformat(timespec="seconds")
    clean = parse_paths(paths)
    with _db() as con:
        con.execute("DELETE FROM cum_url WHERE cum_id = ?", (int(cum_id),))
        con.executemany(
            "INSERT OR IGNORE INTO cum_url (cum_id, path, vai_tro, ghi_chu, them_luc) VALUES (?,?,?,?,?)",
            [(int(cum_id), p, "cluster", "", now) for p in clean],
        )


def danh_sach_tu_khoa_cum(cluster):
    """Lấy danh sách cấu hình từ khoá của cụm (gộp từ `bo_tu_khoa_id` và `tu_khoa_rieng`)."""
    out = []
    seen = set()
    bid = int(cluster.get("bo_tu_khoa_id") or 0)
    if bid > 0:
        for k in tk.list_keywords(bid):
            if k["tu_khoa"] not in seen:
                seen.add(k["tu_khoa"])
                out.append(k)
    pillars = cluster.get("pillars") or parse_paths(cluster.get("pillar_url"))
    default_target = pillars[0] if pillars else ""
    for item in tk.parse_keywords_input(cluster.get("tu_khoa_rieng") or "", default_trang_dich=default_target, default_ghi_chu="Từ khoá cụm"):
        kw = item["tu_khoa"]
        if kw not in seen:
            seen.add(kw)
            out.append(item)
    return out


def kiem_tra_lien_ket_cum(cluster, crawl_run):
    """Kiểm tra liên kết nội bộ 2 chiều giữa Pillar, Category và các bài Cluster từ bản quét `crawl_run`.
    Trả về:
      {
        'co_ban_quet': bool,
        'so_cluster': int,
        'da_link_pillar': int,
        'chua_link_pillar': list[str],
        'chi_tiet': {path: {'vai_tro': ..., 'link_toi_pillar': bool, 'anchor_pillar': str, 'nhan_tu_pillar_cat': bool}}
      }
    """
    pillars = set(cluster.get("pillars") or parse_paths(cluster.get("pillar_url")))
    cats = set(cluster.get("categories") or parse_paths(cluster.get("category_url")))
    clusters = list(cluster.get("clusters") or [])
    if not crawl_run or not crawl_run.get("pages"):
        return {"co_ban_quet": False, "so_cluster": len(clusters), "da_link_pillar": 0,
                "chua_link_pillar": clusters, "chi_tiet": {}}

    by_path = {}
    for u, rec in crawl_run["pages"].items():
        if rec.get("status") == 200 and not rec.get("chuyen_huong"):
            p = rec.get("path") or (urlparse(u).path or "/")
            by_path[p] = rec

    def _out_paths_and_anchors(rec):
        if not rec:
            return set(), {}
        zones = rec.get("link_vi_tri") or {}
        anchors = rec.get("anchor_noi_bo") or {}
        out_p = set()
        anchor_map = {}
        for dst in (rec.get("internal_links") or []):
            dp = urlparse(dst).path or "/"
            z = zones.get(dst, "noi_dung")
            if z in ("noi_dung", "phu"):
                out_p.add(dp)
            if dst in anchors and anchors[dst]:
                anchor_map[dp] = ", ".join(anchors[dst][:3])
        for dst, a_list in anchors.items():
            dp = urlparse(dst).path or "/"
            out_p.add(dp)
            if a_list and dp not in anchor_map:
                anchor_map[dp] = ", ".join(a_list[:3])
        return out_p, anchor_map

    # Tập hợp các trang được Pillar hoặc Category trỏ tới
    linked_from_hub = set()
    for hp in (pillars | cats):
        op, _ = _out_paths_and_anchors(by_path.get(hp))
        linked_from_hub |= op

    chi_tiet = {}
    da_link = 0
    chua_link = []

    for p in cluster.get("tat_ca_url") or []:
        vt = "pillar" if p in pillars else ("category" if p in cats else "cluster")
        rec = by_path.get(p)
        out_p, anc_map = _out_paths_and_anchors(rec)
        hit_pillars = [pl for pl in pillars if pl in out_p and pl != p]
        anchors_used = [anc_map.get(pl, "") for pl in hit_pillars if anc_map.get(pl)]
        has_link_to_pillar = bool(hit_pillars) or (vt == "pillar")
        if vt == "cluster":
            if has_link_to_pillar:
                da_link += 1
            else:
                chua_link.append(p)
        chi_tiet[p] = {
            "ton_tai_quet": rec is not None,
            "title": (rec or {}).get("title") or "",
            "vai_tro": vt,
            "vai_tro_nhan": VAI_TRO[vt],
            "link_toi_pillar": has_link_to_pillar,
            "pillar_dich": ", ".join(hit_pillars),
            "anchor_pillar": " | ".join(anchors_used) if anchors_used else ("(có link)" if hit_pillars else ""),
            "nhan_tu_pillar_cat": (p in linked_from_hub) or (vt in ("pillar", "category")),
        }

    return {
        "co_ban_quet": True,
        "so_cluster": len(clusters),
        "da_link_pillar": da_link,
        "chua_link_pillar": chua_link,
        "chi_tiet": chi_tiet,
    }


def phan_tich_cum(cluster, cur, prev=None, crawl_run=None):
    """Tính toàn bộ số liệu URL (Pillar, Category, Cluster), Từ khoá và Liên kết nội bộ của 1 Cụm chủ đề."""
    paths = cluster.get("tat_ca_url") or []
    qg = cluster.get("thi_truong") or ""
    mt = int(cluster.get("muc_tieu") or 10)
    rows_u = tdu.stats(paths, cur, prev, qg) if paths else []
    sm_u = tdu.tom_tat(rows_u, mt)
    al_u = tdu.alerts(rows_u)

    kws_cfg = danh_sach_tu_khoa_cum(cluster)
    rows_tk = tk.stats(cur, prev, kws_cfg, qg) if kws_cfg else []
    sm_tk = tk.tom_tat_bo(rows_tk, mt) if rows_tk else {"n": 0, "cur": {"co_so": 0, "dat": 0, "top3": 0, "vi_tri": None, "clicks": 0}, "prev": {"dat": 0, "top3": 0, "vi_tri": None, "clicks": 0}}

    lk_info = kiem_tra_lien_ket_cum(cluster, crawl_run)
    for r in rows_u:
        p = r["path"]
        info = lk_info["chi_tiet"].get(p, {})
        r["vai_tro"] = info.get("vai_tro") or ("pillar" if p in cluster.get("pillars", []) else ("category" if p in cluster.get("categories", []) else "cluster"))
        r["vai_tro_nhan"] = VAI_TRO.get(r["vai_tro"], VAI_TRO["cluster"])
        r["title"] = info.get("title") or ""
        r["link_toi_pillar"] = info.get("link_toi_pillar", False)
        r["anchor_pillar"] = info.get("anchor_pillar", "")
        r["nhan_tu_pillar_cat"] = info.get("nhan_tu_pillar_cat", False)

    return {
        "cluster": cluster,
        "rows_url": rows_u,
        "tom_tat_url": sm_u,
        "alerts_url": al_u,
        "rows_tk": rows_tk,
        "tom_tat_tk": sm_tk,
        "lien_ket": lk_info,
    }


def cluster_series(paths, a, b, country="", unit="Ngày"):
    """Chuỗi thời gian (clicks, impressions, position) gộp cho toàn bộ các URL trong Cụm chủ đề."""
    if not paths:
        return []
    want = set(paths)
    from .thi_truong import parse_codes
    codes = parse_codes(country)
    by_date = {}
    with _con() as con:
        if codes:
            ph = ",".join("?" * len(codes))
            rows = con.execute(
                f"SELECT date, page, SUM(clicks) clicks, SUM(impressions) impressions, SUM(pos_sum) pos_sum "
                f"FROM gsc_qg WHERE kieu = 'trang' AND country IN ({ph}) AND date BETWEEN ? AND ? GROUP BY date, page",
                (*codes, str(a), str(b)),
            ).fetchall()
        else:
            rows = con.execute(
                "SELECT date, page, clicks, impressions, pos_sum FROM gsc_ngay WHERE kieu = 'trang' AND date BETWEEN ? AND ?",
                (str(a), str(b)),
            ).fetchall()
    for r in rows:
        p = urlparse(r["page"] or "").path or "/"
        if p in want:
            d = r["date"]
            x = by_date.setdefault(d, [0, 0, 0.0])
            x[0] += int(r["clicks"] or 0)
            x[1] += int(r["impressions"] or 0)
            x[2] += float(r["pos_sum"] or 0.0)
    daily = [{"date": d, "clicks": v[0], "impressions": v[1], "position": (v[2] / v[1]) if v[1] else 0}
             for d, v in sorted(by_date.items())]
    return series(daily, unit)
