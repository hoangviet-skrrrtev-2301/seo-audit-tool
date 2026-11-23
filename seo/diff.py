"""So sánh hai bản chụp: tìm những gì đã thay đổi trên site."""
import re
from urllib.parse import urlparse

_VER = re.compile(r"\?ver=[\w.\-]+|\b\d+ trang dùng")


def _norm(s):
    return _VER.sub("", s or "")

NGHIEM_TRONG, CAN_XEM, THONG_TIN = "nghiem_trong", "can_xem", "thong_tin"
DIFF_TEN = {NGHIEM_TRONG: "🔴 Nghiêm trọng", CAN_XEM: "🟡 Cần xem", THONG_TIN: "🟢 Thông tin"}
DIFF_THU_TU = {NGHIEM_TRONG: 0, CAN_XEM: 1, THONG_TIN: 2}


def _path(url):
    return urlparse(url).path or "/"


def _ok(rec):
    return rec.get("status") == 200 and not rec.get("chuyen_huong")


def _fmt(v):
    if v is None or v == "" or v == []:
        return "(trống)"
    if isinstance(v, bool):
        return "noindex" if v else "index"
    if isinstance(v, list):
        return " | ".join(str(x) for x in v)
    if isinstance(v, dict):
        return " · ".join(f"{k}: {_path(x) if x else x}" for k, x in sorted(v.items()))
    return str(v)


def compare(old, new, noindex_list=()):
    """old/new: kết quả store.get_run(). Trả về (thay_doi, van_de_moi, van_de_het)."""
    changes = []

    def add(url, muc_do, loai, truoc="", sau=""):
        changes.append({"url": _path(url), "muc_do": muc_do, "loai": loai, "truoc": truoc, "sau": sau})

    old_p, new_p = old["pages"], new["pages"]
    both_full = old["mode"] == "full" and new["mode"] == "full"

    if both_full:
        for u in sorted(set(new_p) - set(old_p)):
            add(u, THONG_TIN, "URL mới xuất hiện", "", f"mã {new_p[u]['status']}")
        for u in sorted(set(old_p) - set(new_p)):
            was = old_p[u]
            sev = NGHIEM_TRONG if _ok(was) and not was.get("noindex") else CAN_XEM
            add(u, sev, "URL không còn tìm thấy khi quét", f"mã {was['status']}", "")

    for u in sorted(set(old_p) & set(new_p)):
        a, b = old_p[u], new_p[u]
        path = _path(u)

        sa = f"{a['status']}" + (f" → {_path(a['final_url'])}" if a.get("chuyen_huong") else "")
        sb = f"{b['status']}" + (f" → {_path(b['final_url'])}" if b.get("chuyen_huong") else "")
        if sa != sb:
            if _ok(b):
                add(u, THONG_TIN, "Mã trạng thái đã trở lại bình thường", sa, sb)
            else:
                add(u, NGHIEM_TRONG, "Mã trạng thái thay đổi", sa, sb)
            continue
        if not (_ok(a) and _ok(b)) or "title" not in a or "title" not in b:
            continue

        if a.get("noindex") != b.get("noindex"):
            if b.get("noindex"):
                add(u, NGHIEM_TRONG, "Trang chuyển sang NOINDEX", _fmt(a["noindex"]), _fmt(b["noindex"]))
            else:
                sev = NGHIEM_TRONG if path in noindex_list else CAN_XEM
                add(u, sev, "Trang được mở INDEX", _fmt(a["noindex"]), _fmt(b["noindex"]))

        ca = (a.get("canonical") or "").strip().rstrip("/")
        cb = (b.get("canonical") or "").strip().rstrip("/")
        if ca != cb:
            u_norm = (b.get("final_url") or u or "").strip().rstrip("/")
            cb_self = bool(cb) and (cb == u_norm or _path(cb).rstrip("/") == path.rstrip("/"))
            # Khi bản cũ trang là noindex (hoặc canonical cũ rỗng) và bản mới trang mở index với canonical tự trỏ hợp lệ → bình thường
            if not ((a.get("noindex") or not ca) and not b.get("noindex") and cb_self):
                add(u, NGHIEM_TRONG, "Canonical thay đổi", _fmt(a.get("canonical")), _fmt(b.get("canonical")))

        if both_full and a.get("in_sitemap") != b.get("in_sitemap"):
            add(u, CAN_XEM, "Trạng thái trong sitemap thay đổi",
                "có trong sitemap" if a.get("in_sitemap") else "không có",
                "có trong sitemap" if b.get("in_sitemap") else "không có")

        for field, label in (("title", "Title thay đổi"), ("meta_description", "Meta description thay đổi")):
            if (a.get(field) or "") != (b.get(field) or ""):
                add(u, CAN_XEM, label, _fmt(a.get(field)), _fmt(b.get(field)))

        if a.get("h1") != b.get("h1"):
            add(u, CAN_XEM, "H1 thay đổi", _fmt(a.get("h1")), _fmt(b.get("h1")))

        if (a.get("hreflang") or {}) != (b.get("hreflang") or {}):
            add(u, CAN_XEM, "Hreflang thay đổi", _fmt(a.get("hreflang")), _fmt(b.get("hreflang")))

        sta, stb = set(a.get("schema_types", [])), set(b.get("schema_types", []))
        if sta != stb:
            lost = sta - stb
            sev = CAN_XEM if lost else THONG_TIN
            detail = []
            if lost:
                detail.append("mất: " + ", ".join(sorted(lost)))
            if stb - sta:
                detail.append("thêm: " + ", ".join(sorted(stb - sta)))
            add(u, sev, "Schema thay đổi (" + "; ".join(detail) + ")", _fmt(sorted(sta)), _fmt(sorted(stb)))

        if (a.get("og_image") or "") != (b.get("og_image") or ""):
            add(u, THONG_TIN, "Ảnh chia sẻ (og:image) thay đổi", _fmt(a.get("og_image")), _fmt(b.get("og_image")))

        wa, wb = a.get("so_tu", 0), b.get("so_tu", 0)
        if wa and abs(wb - wa) / wa > 0.2:
            sev = CAN_XEM if wb < wa else THONG_TIN
            add(u, sev, f"Số từ thay đổi {round((wb - wa) * 100 / wa):+d}%", str(wa), str(wb))

        la, lb = len(a.get("internal_links", [])), len(b.get("internal_links", []))
        if la and lb < la * 0.7:
            add(u, CAN_XEM, "Số link nội bộ giảm mạnh", str(la), str(lb))

    changes.sort(key=lambda c: (DIFF_THU_TU[c["muc_do"]], c["url"]))

    # Vấn đề mới / đã hết (chỉ so trên các URL có ở cả 2 lần để không báo nhầm khi quét nhanh)
    common = {_path(u) for u in set(old_p) & set(new_p)} | {"/llms.txt", "/robots.txt", "/sitemap_index.xml"}
    common |= {r["tu"] for r in (new.get("meta", {}).get("redirects") or [])}
    # Bỏ số phiên bản ?ver=… và "N trang dùng" (đổi mỗi lần sửa theme/plugin) → không báo "vấn đề mới" chỉ vì đổi phiên bản
    key = lambda i: (i["url"], i["ma"], _norm(i["mo_ta"]), _norm(i["chi_tiet"]))
    old_i = {key(i): i for i in old["issues"] if i["url"] in common or both_full}
    new_i = {key(i): i for i in new["issues"] if i["url"] in common or both_full}
    van_de_moi = [new_i[k] for k in new_i if k not in old_i]
    van_de_het = [old_i[k] for k in old_i if k not in new_i]
    return changes, van_de_moi, van_de_het
