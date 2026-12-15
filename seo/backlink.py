"""Theo dõi Backlink (Off-page) qua nhập file CSV từ Google Search Console External Links hoặc Ahrefs / Semrush.

Lưu riêng trong bảng `backlink_imports` và `backlinks` của `seo.db` (độc lập theo từng dự án website).
Không gọi API trả phí — tự động nhận diện định dạng CSV và đối chiếu trực tiếp với bản quét Website
để phát hiện Backlink trỏ vào trang lỗi 404 / 301 / noindex.
"""
import csv
import io
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime
from urllib.parse import urlparse

import pandas as pd

from . import store

NGUON_NHAN = {
    "ahrefs_backlinks": "Ahrefs – Danh sách Backlinks",
    "ahrefs_domains": "Ahrefs – Referring Domains",
    "gsc_pages": "Google Search Console – Trang được liên kết nhiều nhất",
    "gsc_sites": "Google Search Console – Trang web liên kết hàng đầu",
    "gsc_latest": "Google Search Console – Liên kết mới nhất",
    "csv_chung": "CSV Backlink (định dạng chung / Semrush)",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS backlink_imports (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    nhap_luc   TEXT NOT NULL,
    nguon      TEXT NOT NULL,
    ten_file   TEXT NOT NULL DEFAULT '',
    so_dong    INTEGER NOT NULL DEFAULT 0,
    so_domain  INTEGER NOT NULL DEFAULT 0,
    ghi_chu    TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS backlinks (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    import_id     INTEGER NOT NULL REFERENCES backlink_imports(id) ON DELETE CASCADE,
    source_url    TEXT NOT NULL DEFAULT '',
    source_domain TEXT NOT NULL DEFAULT '',
    target_url    TEXT NOT NULL DEFAULT '',
    target_path   TEXT NOT NULL DEFAULT '',
    anchor        TEXT NOT NULL DEFAULT '',
    dr            REAL,
    nofollow      INTEGER NOT NULL DEFAULT -1,
    link_count    INTEGER NOT NULL DEFAULT 1,
    first_seen    TEXT NOT NULL DEFAULT '',
    status        TEXT NOT NULL DEFAULT 'live'
);
CREATE INDEX IF NOT EXISTS idx_bl_import ON backlinks(import_id);
CREATE INDEX IF NOT EXISTS idx_bl_target ON backlinks(import_id, target_path);
CREATE INDEX IF NOT EXISTS idx_bl_domain ON backlinks(import_id, source_domain);
"""


def connect():
    store.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(store.DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA)
    return con


def _norm_col(name: str) -> str:
    s = (name or "").strip().lower().lstrip("\ufeff")
    s = re.sub(r"\s+", " ", s)
    return s


def _extract_domain(val: str) -> str:
    raw = (val or "").strip()
    if not raw:
        return ""
    if "://" not in raw:
        raw = "https://" + raw
    try:
        host = (urlparse(raw).hostname or "").lower()
    except Exception:
        host = ""
    if host.startswith("www."):
        host = host[4:]
    return host


def _extract_target_path(val: str, base_url: str = "") -> str:
    raw = (val or "").strip()
    if not raw:
        return ""
    if raw.startswith("/"):
        p = raw.split("?", 1)[0].split("#", 1)[0]
        return p if p.endswith("/") or "." in p.split("/")[-1] else (p + "/" if p != "/" else "/")
    try:
        u = urlparse(raw)
        p = u.path or "/"
    except Exception:
        p = raw
    if not p.startswith("/"):
        p = "/" + p
    if p != "/" and not p.endswith("/") and "." not in p.split("/")[-1]:
        p += "/"
    return p


def _to_float(val):
    if val is None:
        return None
    s = str(val).strip().replace(",", "")
    if not s or s in ("-", "n/a", "N/A"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _to_int(val, default=1):
    f = _to_float(val)
    if f is None:
        return default
    return max(0, int(round(f)))


def _parse_nofollow(row_map: dict) -> int:
    """Trả về 0 (Dofollow), 1 (Nofollow), -1 (không rõ)."""
    for k in ("nofollow", "is nofollow"):
        if k in row_map and str(row_map[k]).strip() != "":
            v = str(row_map[k]).strip().lower()
            if v in ("true", "1", "yes", "có", "nofollow"):
                return 1
            if v in ("false", "0", "no", "không", "dofollow"):
                return 0
    for k in ("type", "link type", "rel", "attributes", "loại"):
        if k in row_map and str(row_map[k]).strip() != "":
            v = str(row_map[k]).strip().lower()
            if "nofollow" in v or "ugc" in v or "sponsored" in v:
                return 1
            if "dofollow" in v or v == "follow":
                return 0
    return -1


def doc_csv_bytes(raw_bytes: bytes):
    """Giải mã tự động CSV (UTF-8 BOM, UTF-16LE Ahrefs, UTF-16, CP1252) & tự nhận diện dấu phân cách."""
    text = None
    if raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff")):
        for enc in ("utf-16", "utf-16-le", "utf-16-be"):
            try:
                text = raw_bytes.decode(enc)
                break
            except Exception:
                continue
    if text is None:
        for enc in ("utf-8-sig", "utf-8", "utf-16", "cp1252", "latin-1"):
            try:
                text = raw_bytes.decode(enc)
                break
            except Exception:
                continue
    if not text or not text.strip():
        return [], []

    sample = text[:4096]
    delimiter = ","
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
        delimiter = dialect.delimiter
    except Exception:
        first_line = text.splitlines()[0] if text.splitlines() else ""
        if "\t" in first_line and first_line.count("\t") >= first_line.count(","):
            delimiter = "\t"
        elif ";" in first_line and first_line.count(";") > first_line.count(","):
            delimiter = ";"

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows_raw = [r for r in reader if any(cell.strip() for cell in r)]
    if not rows_raw:
        return [], []
    headers = [_norm_col(h) for h in rows_raw[0]]
    rows = []
    for r in rows_raw[1:]:
        d = {}
        for i, h in enumerate(headers):
            if h:
                d[h] = r[i].strip() if i < len(r) else ""
        rows.append(d)
    return headers, rows


def nhan_dien_nguon(headers: list) -> str:
    hs = set(headers or [])
    if {"referring page url", "target url"} <= hs or ("referring page url" in hs and "anchor" in hs):
        return "ahrefs_backlinks"
    if ("domain" in hs and ("domain rating" in hs or "dr" in hs) and "referring page url" not in hs):
        return "ahrefs_domains"
    if (
        {"target page", "incoming links"} <= hs
        or {"trang đích", "liên kết ngoài"} <= hs
        or {"trang đích", "đường liên kết đến"} <= hs
        or ("linking sites" in hs and "target page" in hs)
    ):
        return "gsc_pages"
    if (
        {"site", "linking pages"} <= hs
        or {"trang web", "số trang liên kết"} <= hs
        or {"trang web", "trang liên kết"} <= hs
        or ("linking pages" in hs and "target pages" in hs)
    ):
        return "gsc_sites"
    if (
        {"url", "date"} <= hs
        or {"url", "ngày"} <= hs
        or {"links", "date"} <= hs
        or "links" in hs and len(hs) <= 2
        or "các đường liên kết" in hs and len(hs) <= 2
        or "liên kết mới nhất" in hs and len(hs) <= 2
        or "linking page" in hs and len(hs) <= 3
    ):
        return "gsc_latest"
    return "csv_chung"


def _pick(row: dict, *keys) -> str:
    for k in keys:
        if k in row and row[k]:
            return row[k]
    return ""


def nhap_csv(raw_bytes: bytes, filename: str = "backlinks.csv", base_url: str = "", ghi_chu: str = "") -> dict:
    """Đọc file CSV Backlink, chuẩn hoá và lưu vào SQLite `seo.db`."""
    headers, rows = doc_csv_bytes(raw_bytes)
    if not headers or not rows:
        return {"ok": False, "loi": "File CSV trống hoặc không đọc được dòng dữ liệu nào."}

    nguon = nhan_dien_nguon(headers)
    parsed = []
    for r in rows:
        src_url = _pick(
            r, "referring page url", "source url", "source_url", "referring url",
            "from url", "linking page", "sample link", "url nguồn", "url",
            "links", "các đường liên kết", "liên kết mới nhất", "đường liên kết",
        )
        src_dom = _pick(
            r, "domain", "referring domain", "source domain", "source_domain",
            "site", "trang web", "tên miền", "trang web liên kết",
        )
        tgt_url = _pick(
            r, "target url", "target_url", "target page", "trang đích", "to url", "destination url",
        )
        # Fallback thông minh cho file 1-2 cột có header tiếng Việt/khác chuẩn (vd. GSC Latest links):
        # nếu chưa khớp tên cột nhưng có ô chứa http(s):// thì coi đó là URL nguồn (hoặc URL đích nếu cùng domain site)
        if not src_url and not src_dom and not tgt_url:
            base_host = _extract_domain(base_url) if base_url else ""
            for col_v in r.values():
                val_s = (col_v or "").strip()
                if val_s.startswith(("http://", "https://")):
                    dom_v = _extract_domain(val_s)
                    if base_host and dom_v == base_host and not tgt_url:
                        tgt_url = val_s
                    elif not src_url:
                        src_url = val_s
        anchor = _pick(r, "anchor", "anchor text", "anchor_text", "chữ neo")
        dr_val = _to_float(_pick(r, "domain rating", "dr", "authority score", "as", "da"))
        first_seen = _pick(r, "first seen", "first_seen", "date", "ngày", "discovered")
        lost_val = _pick(r, "lost", "lost status", "status", "trạng thái").lower()
        status = "lost" if ("lost" in lost_val or "removed" in lost_val or "404" in lost_val or "mất" in lost_val) else "live"
        nf = _parse_nofollow(r)

        if nguon == "gsc_pages":
            lk_cnt = _to_int(_pick(r, "incoming links", "liên kết ngoài", "đường liên kết đến", "links", "backlinks"), default=1)
            src_url = ""
            src_dom = ""
        elif nguon == "gsc_sites":
            lk_cnt = _to_int(_pick(r, "linking pages", "số trang liên kết", "trang liên kết", "links", "backlinks"), default=1)
            if not src_dom:
                src_dom = _extract_domain(src_url)
            src_url = ""
        elif nguon == "gsc_latest":
            lk_cnt = 1
            if not src_dom and src_url:
                src_dom = _extract_domain(src_url)
        elif nguon == "ahrefs_domains":
            lk_cnt = _to_int(_pick(r, "links to target", "dofollow linked domains", "links", "backlinks"), default=1)
            if not src_dom:
                src_dom = _extract_domain(src_url)
        else:
            # Tránh đọc nhầm cột `links` khi chính cột `links` chứa URL nguồn (http://...)
            lk_raw = _pick(r, "link_count", "incoming links", "linking pages", "số liên kết")
            if not lk_raw and not str(r.get("links") or "").startswith(("http://", "https://")):
                lk_raw = r.get("links") or ""
            lk_cnt = _to_int(lk_raw, default=1)
            if not src_dom and src_url:
                src_dom = _extract_domain(src_url)

        if src_dom:
            src_dom = _extract_domain(src_dom)
        tgt_path = _extract_target_path(tgt_url, base_url) if tgt_url else ""

        if not src_url and not src_dom and not tgt_path:
            continue
        parsed.append((
            src_url, src_dom, tgt_url, tgt_path, anchor, dr_val, nf, lk_cnt, first_seen, status,
        ))

    if not parsed:
        return {
            "ok": False,
            "loi": "Không nhận diện được cột URL nguồn, Tên miền hoặc URL đích hợp lệ trong file CSV này.",
        }

    domains = {x[1] for x in parsed if x[1]}
    targets = {x[3] for x in parsed if x[3]}
    now = datetime.now().isoformat(timespec="seconds")
    with connect() as con:
        cur = con.execute(
            """INSERT INTO backlink_imports (nhap_luc, nguon, ten_file, so_dong, so_domain, ghi_chu)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (now, nguon, filename or "backlinks.csv", len(parsed), len(domains), (ghi_chu or "").strip()),
        )
        imp_id = cur.lastrowid
        con.executemany(
            """INSERT INTO backlinks
               (import_id, source_url, source_domain, target_url, target_path, anchor, dr, nofollow, link_count, first_seen, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [(imp_id, *row) for row in parsed],
        )

    return {
        "ok": True,
        "import_id": imp_id,
        "nguon": nguon,
        "nguon_nhan": NGUON_NHAN.get(nguon, nguon),
        "so_dong": len(parsed),
        "so_domain": len(domains),
        "so_target": len(targets),
    }


def danh_sach_nhap() -> list:
    with connect() as con:
        rows = con.execute(
            "SELECT * FROM backlink_imports ORDER BY id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def xoa_dot_nhap(import_id: int) -> None:
    with connect() as con:
        con.execute("DELETE FROM backlinks WHERE import_id = ?", (import_id,))
        con.execute("DELETE FROM backlink_imports WHERE id = ?", (import_id,))


def phan_tich(import_id: int = None, crawl_run: dict = None, base_url: str = "") -> dict:
    """Phân tích dữ liệu Backlink của 1 đợt nhập, đối chiếu với bản quét Website (tìm link trỏ về 404/301/noindex)
    và so sánh domain mới/mất với đợt nhập cùng loại liền trước."""
    ds = danh_sach_nhap()
    if not ds:
        return {"co_du_lieu": False}
    meta = next((d for d in ds if d["id"] == import_id), ds[0]) if import_id else ds[0]
    imp_id = meta["id"]

    with connect() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM backlinks WHERE import_id = ?", (imp_id,)).fetchall()]
        # Tìm đợt nhập cùng nguồn liền trước để so sánh Domain mới / mất
        prev_meta = con.execute(
            "SELECT * FROM backlink_imports WHERE nguon = ? AND id < ? ORDER BY id DESC LIMIT 1",
            (meta["nguon"], imp_id),
        ).fetchone()
        prev_domains = set()
        if prev_meta:
            prev_domains = {
                r["source_domain"]
                for r in con.execute(
                    "SELECT DISTINCT source_domain FROM backlinks WHERE import_id = ? AND source_domain != ''",
                    (prev_meta["id"],),
                ).fetchall()
            }

    # Bản đồ trạng thái trang từ bản quét website mới nhất
    page_status = {}
    if crawl_run and isinstance(crawl_run.get("pages"), list):
        for p in crawl_run["pages"]:
            pth = _extract_target_path(p.get("url") or "")
            if pth:
                page_status[pth] = {
                    "status": int(p.get("status") or 0),
                    "noindex": bool(p.get("noindex")),
                    "redirect_to": p.get("final_url") or "",
                }

    live_rows = [r for r in rows if r.get("status") != "lost"]
    lost_rows = [r for r in rows if r.get("status") == "lost"]

    tong_links = sum(int(r.get("link_count") or 1) for r in live_rows)
    cur_domains = {r["source_domain"] for r in live_rows if r.get("source_domain")}
    cur_targets = {r["target_path"] for r in live_rows if r.get("target_path")}
    dofollow_cnt = sum(int(r.get("link_count") or 1) for r in live_rows if r.get("nofollow") == 0)
    nofollow_cnt = sum(int(r.get("link_count") or 1) for r in live_rows if r.get("nofollow") == 1)
    drs = [r["dr"] for r in live_rows if r.get("dr") is not None]
    dr_tb = round(sum(drs) / len(drs), 1) if drs else None

    # 1. Top Referring Domains
    dom_agg = defaultdict(lambda: {"links": 0, "dofollow": 0, "nofollow": 0, "dr": None, "targets": set()})
    for r in live_rows:
        d = r.get("source_domain") or ""
        if not d:
            continue
        cnt = int(r.get("link_count") or 1)
        dom_agg[d]["links"] += cnt
        if r.get("nofollow") == 0:
            dom_agg[d]["dofollow"] += cnt
        elif r.get("nofollow") == 1:
            dom_agg[d]["nofollow"] += cnt
        if r.get("dr") is not None:
            cur_dr = dom_agg[d]["dr"]
            dom_agg[d]["dr"] = max(cur_dr, r["dr"]) if cur_dr is not None else r["dr"]
        if r.get("target_path"):
            dom_agg[d]["targets"].add(r["target_path"])

    top_domains = sorted(
        [
            {
                "domain": d,
                "dr": v["dr"],
                "so_link": v["links"],
                "dofollow": v["dofollow"],
                "nofollow": v["nofollow"],
                "so_trang_dich": len(v["targets"]),
            }
            for d, v in dom_agg.items()
        ],
        key=lambda x: (x["so_link"], x["dr"] or -1),
        reverse=True,
    )

    # 2. Top Target Pages + Đối chiếu lỗi 404 / 301 / noindex
    tgt_agg = defaultdict(lambda: {"links": 0, "domains": set(), "dofollow": 0, "anchors": Counter()})
    for r in live_rows:
        tp = r.get("target_path") or ""
        if not tp:
            continue
        cnt = int(r.get("link_count") or 1)
        tgt_agg[tp]["links"] += cnt
        if r.get("source_domain"):
            tgt_agg[tp]["domains"].add(r["source_domain"])
        if r.get("nofollow") == 0:
            tgt_agg[tp]["dofollow"] += cnt
        if r.get("anchor"):
            tgt_agg[tp]["anchors"][r["anchor"]] += cnt

    top_targets = []
    canh_bao_loi = []
    for tp, v in tgt_agg.items():
        ps = page_status.get(tp)
        tt_http = ""
        muc_do_loi = ""
        goi_y = ""
        if ps:
            st_code = ps["status"]
            if st_code >= 400 or st_code == 0:
                tt_http = f"🔴 Lỗi {st_code}"
                muc_do_loi = "loi"
                goi_y = "Tạo chuyển hướng 301 về trang liên quan hoặc khôi phục nội dung để giữ lại sức mạnh backlink."
            elif 300 <= st_code < 400:
                tt_http = f"🟡 Chuyển hướng {st_code}"
                muc_do_loi = "canh_bao"
                goi_y = "Cân nhắc cập nhật link gốc trỏ thẳng URL đích mới để tránh thất thoát tín hiệu."
            elif ps["noindex"]:
                tt_http = "🟡 Đang noindex"
                muc_do_loi = "canh_bao"
                goi_y = "Trang đang gắn noindex nhưng có backlink từ ngoài trỏ về — kiểm tra lại ý định SEO."
            else:
                tt_http = f"✅ {st_code}"
        elif page_status:
            tt_http = "⚪ Chưa thấy trong bản quét"

        top_anc = v["anchors"].most_common(1)[0][0] if v["anchors"] else ""
        rec = {
            "target_path": tp,
            "so_link": v["links"],
            "so_domain": len(v["domains"]),
            "dofollow": v["dofollow"],
            "anchor_chinh": top_anc,
            "trang_thai_site": tt_http,
        }
        top_targets.append(rec)
        if muc_do_loi:
            canh_bao_loi.append({
                "muc_do": muc_do_loi,
                "target_path": tp,
                "trang_thai_site": tt_http,
                "so_link": v["links"],
                "so_domain": len(v["domains"]),
                "goi_y": goi_y,
            })

    top_targets.sort(key=lambda x: (x["so_link"], x["so_domain"]), reverse=True)
    canh_bao_loi.sort(key=lambda x: (0 if x["muc_do"] == "loi" else 1, -x["so_link"]))

    # 3. Phân bổ Anchor Text
    anc_agg = defaultdict(lambda: {"links": 0, "domains": set()})
    for r in live_rows:
        anc = (r.get("anchor") or "").strip() or "(Trống / Link ảnh)"
        if not r.get("source_url") and not r.get("anchor"):
            continue
        cnt = int(r.get("link_count") or 1)
        anc_agg[anc]["links"] += cnt
        if r.get("source_domain"):
            anc_agg[anc]["domains"].add(r["source_domain"])

    top_anchors = sorted(
        [
            {
                "anchor": a,
                "so_link": v["links"],
                "so_domain": len(v["domains"]),
                "ty_le": round(v["links"] / max(1, tong_links) * 100, 1),
            }
            for a, v in anc_agg.items()
        ],
        key=lambda x: x["so_link"],
        reverse=True,
    )

    domain_moi = sorted(cur_domains - prev_domains) if prev_domains else []
    domain_mat = sorted(prev_domains - cur_domains) if prev_domains else []

    return {
        "co_du_lieu": True,
        "meta": meta,
        "prev_meta": dict(prev_meta) if prev_meta else None,
        "tong_quan": {
            "tong_backlink": tong_links,
            "so_dong": len(live_rows),
            "so_lost": len(lost_rows),
            "so_domain": len(cur_domains),
            "so_trang_dich": len(cur_targets),
            "dofollow": dofollow_cnt,
            "nofollow": nofollow_cnt,
            "ty_le_dofollow": round(dofollow_cnt / max(1, dofollow_cnt + nofollow_cnt) * 100, 1)
            if (dofollow_cnt + nofollow_cnt) > 0 else None,
            "dr_tb": dr_tb,
            "so_trang_loi": len(canh_bao_loi),
        },
        "canh_bao_loi": canh_bao_loi,
        "top_domains": top_domains,
        "top_targets": top_targets,
        "top_anchors": top_anchors,
        "chi_tiet": rows,
        "so_sanh": {
            "domain_moi": domain_moi,
            "domain_mat": domain_mat,
        },
    }


def xuat_excel(res: dict) -> bytes:
    """Xuất toàn bộ phân tích Backlink ra file Excel nhiều sheet."""
    buf = io.BytesIO()
    tq = res.get("tong_quan") or {}
    meta = res.get("meta") or {}
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame([
            {"Chỉ số": "Nguồn nhập", "Giá trị": NGUON_NHAN.get(meta.get("nguon"), meta.get("nguon", ""))},
            {"Chỉ số": "File CSV", "Giá trị": meta.get("ten_file", "")},
            {"Chỉ số": "Ngày nhập", "Giá trị": meta.get("nhap_luc", "")},
            {"Chỉ số": "Tổng Backlink (live)", "Giá trị": tq.get("tong_backlink", 0)},
            {"Chỉ số": "Referring Domains", "Giá trị": tq.get("so_domain", 0)},
            {"Chỉ số": "Trang đích nhận link", "Giá trị": tq.get("so_trang_dich", 0)},
            {"Chỉ số": "Dofollow", "Giá trị": tq.get("dofollow", 0)},
            {"Chỉ số": "Nofollow", "Giá trị": tq.get("nofollow", 0)},
            {"Chỉ số": "DR trung bình", "Giá trị": tq.get("dr_tb") if tq.get("dr_tb") is not None else "—"},
            {"Chỉ số": "Trang đích lỗi (404/301/noindex)", "Giá trị": tq.get("so_trang_loi", 0)},
        ]).to_excel(writer, sheet_name="Tong quan", index=False)

        if res.get("canh_bao_loi"):
            pd.DataFrame(res["canh_bao_loi"]).to_excel(writer, sheet_name="Trang loi can sua", index=False)
        if res.get("top_domains"):
            pd.DataFrame(res["top_domains"]).to_excel(writer, sheet_name="Referring Domains", index=False)
        if res.get("top_targets"):
            pd.DataFrame(res["top_targets"]).to_excel(writer, sheet_name="Trang dich", index=False)
        if res.get("top_anchors"):
            pd.DataFrame(res["top_anchors"]).to_excel(writer, sheet_name="Anchor Text", index=False)
        if res.get("chi_tiet"):
            pd.DataFrame(res["chi_tiet"][:5000]).to_excel(writer, sheet_name="Chi tiet", index=False)
    return buf.getvalue()
