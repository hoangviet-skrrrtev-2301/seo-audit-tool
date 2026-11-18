"""So sánh trang tiếng Việt ↔ tiếng Anh: ghép cặp (hreflang, hoặc bảng đường dẫn), so độ dài / cấu trúc / index."""
import re

from .phan_loai import la_da_ngon_ngu, loai_trang, ngon_ngu

LOI, CANH_BAO, THONG_TIN = "loi", "canh_bao", "thong_tin"

# Trang không có hreflang → ghép theo bảng này (đường dẫn VI → EN). Thêm cặp riêng ở cau-hinh.yaml mục cap_vi_en.
CAP_MAC_DINH = {
    "/": "/en/", "/san-pham/": "/en/products/", "/bang-gia/": "/en/pricing/", "/blog/": "/en/blog/",
    "/lien-he/": "/en/contact/", "/ve-chung-toi/": "/en/about-us/", "/cau-hoi-thuong-gap/": "/en/faq/",
    "/chinh-sach/": "/en/policies/", "/cap-nhat-tinh-nang/": "/en/product-updates/", "/tai-nguyen/": "/en/resources/",
}


def _ok(r):
    return r.get("status") == 200 and not r.get("chuyen_huong") and "title" in r


def pairs(run, cfg):
    """→ (cặp [{vi, en, nguon}], trang VI không có bản EN, trang EN không có bản VI) – theo đường dẫn."""
    base = run["base"]
    pages = {r["path"]: r for r in run["pages"].values() if _ok(r)}
    mapping = dict(CAP_MAC_DINH)
    mapping.update(cfg.get("cap_vi_en") or {})
    out, used_en = [], set()
    for p, r in sorted(pages.items()):
        if ngon_ngu(p) != "vi" or re.search(r"/page/\d+/", p):
            continue
        en, src = None, ""
        for k, v in (r.get("hreflang") or {}).items():
            if k.startswith("en") and v:
                en, src = v.replace(base, "") or "/", "hreflang"
                break
        if not en and p in mapping:
            en, src = mapping[p], "bảng đường dẫn"
        if en and en in pages:
            out.append({"vi": p, "en": en, "nguon": src})
            used_en.add(en)
        elif en:
            out.append({"vi": p, "en": en, "nguon": src + " (bản EN không quét được)"})
    vi_only = [p for p in pages if ngon_ngu(p) == "vi" and not re.search(r"/page/\d+/", p)
               and p not in {x["vi"] for x in out}]
    en_only = [p for p in pages if ngon_ngu(p) == "en" and p not in used_en and not re.search(r"/page/\d+/", p)]
    return out, sorted(vi_only), sorted(en_only)


def compare_rows(run, cfg, clicks=None):
    """Bảng so sánh từng cặp. clicks = {đường dẫn: lượt nhấp Google} (tuỳ chọn)."""
    pages = {r["path"]: r for r in run["pages"].values()}
    cp, vi_only, en_only = pairs(run, cfg)
    clicks = clicks or {}
    rows = []
    for x in cp:
        a, b = pages.get(x["vi"], {}), pages.get(x["en"], {})
        wa, wb = a.get("so_tu", 0), b.get("so_tu", 0)
        ta, tb = set(a.get("schema_types", [])), set(b.get("schema_types", []))
        rows.append({
            "Loại trang": loai_trang(x["vi"], rec=a), "Trang VI": x["vi"], "Trang EN": x["en"], "Ghép theo": x["nguon"],
            "Index VI": "noindex" if a.get("noindex") else "index", "Index EN": ("noindex" if b.get("noindex") else "index") if b else "–",
            "Số từ VI": wa, "Số từ EN": wb if b else None, "EN / VI": f"{wb / wa * 100:.0f}%" if wa and b else "",
            "H2 VI / EN": f"{a.get('h2_count', 0)} / {b.get('h2_count', 0)}" if b else "",
            "Ảnh VI / EN": f"{len(a.get('images', []))} / {len(b.get('images', []))}" if b else "",
            "Schema khác nhau": ", ".join(sorted((ta ^ tb) - {"ListItem"})) if b else "",
            "Nhấp Google VI / EN": f"{clicks.get(x['vi'], 0)} / {clicks.get(x['en'], 0)}" if clicks else "",
        })
    for p in vi_only:
        a = pages[p]
        rows.append({"Loại trang": loai_trang(p, rec=a), "Trang VI": p, "Trang EN": "— chưa có —", "Ghép theo": "",
                     "Index VI": "noindex" if a.get("noindex") else "index", "Index EN": "", "Số từ VI": a.get("so_tu", 0),
                     "Số từ EN": None, "EN / VI": "", "H2 VI / EN": "", "Ảnh VI / EN": "", "Schema khác nhau": "",
                     "Nhấp Google VI / EN": f"{clicks.get(p, 0)} / –" if clicks else ""})
    for p in en_only:
        b = pages[p]
        rows.append({"Loại trang": loai_trang(p, rec=b), "Trang VI": "— chưa có —", "Trang EN": p, "Ghép theo": "",
                     "Index VI": "", "Index EN": "noindex" if b.get("noindex") else "index", "Số từ VI": None,
                     "Số từ EN": b.get("so_tu", 0), "EN / VI": "", "H2 VI / EN": "", "Ảnh VI / EN": "",
                     "Schema khác nhau": "", "Nhấp Google VI / EN": f"– / {clicks.get(p, 0)}" if clicks else ""})
    return rows


def regional_rows(run):
    """Bảng khai báo hreflang thực tế trên toàn site (phục vụ kiểm tra đa vùng như en-us ↔ en-au khi site 1 ngôn ngữ)."""
    base = (run.get("base") or "").rstrip("/")
    rows = []
    for u, r in sorted((run.get("pages") or {}).items(), key=lambda kv: kv[1].get("path") or kv[0]):
        if not _ok(r):
            continue
        hl = r.get("hreflang") or {}
        if not hl:
            continue
        targets = []
        for code, target in sorted(hl.items()):
            tp = (target.replace(base, "") or "/") if base and target.startswith(base) else target
            targets.append(f"{code} → {tp}")
        rows.append({
            "URL": r.get("path") or u,
            "Loại trang": loai_trang(r.get("path") or u, rec=r),
            "html lang": r.get("html_lang") or "–",
            "Số nhãn hreflang": len(hl),
            "Khai báo hreflang": " · ".join(targets),
        })
    return rows


def vi_en_checks(run, cfg, add):
    """Vấn đề VI ↔ EN (nhóm "VI ↔ EN"). Chỉ chạy khi website là song ngữ Việt – Anh ('vi_en').
    Các lỗi kỹ thuật của thẻ hreflang (tự trỏ, 1 chiều, đích 404/301) cho mọi cấu hình đa vùng (en-us/en-au…) đã được kiểm tra ở checks.py."""
    if not la_da_ngon_ngu(cfg, run):
        return
    pages = {r["path"]: r for r in run["pages"].values()}
    noindex_ok = set(cfg["trang_co_y_noindex"])
    ratio = float((cfg.get("nguong") or {}).get("en_ngan_toi_thieu", 0.6))
    cp, vi_only, en_only = pairs(run, cfg)
    for x in cp:
        a, b = pages.get(x["vi"]), pages.get(x["en"])
        if not b or not _ok(b):
            continue
        # trang danh sách blog dài / ngắn theo số bài đã đăng → không so độ dài
        if loai_trang(x["vi"], rec=a) != "Blog – danh mục" and a.get("so_tu", 0) >= 300 and b.get("so_tu", 0) < a["so_tu"] * ratio:
            add(x["en"], CANH_BAO, "VI ↔ EN", "vien-en-ngan",
                f"Bản EN ngắn hơn nhiều: {b['so_tu']} từ so với {a['so_tu']} từ bản VI ({b['so_tu'] / a['so_tu'] * 100:.0f}%)",
                f"Bản VI: {x['vi']}. Kiểm tra bản EN có thiếu phần / khối nội dung nào không.")
        if bool(a.get("noindex")) != bool(b.get("noindex")) and x["vi"] not in noindex_ok and x["en"] not in noindex_ok:
            add(x["en"] if b.get("noindex") else x["vi"], CANH_BAO, "VI ↔ EN", "vien-noindex-lech",
                "Một bản index, bản kia noindex", f"VI {x['vi']}: {'noindex' if a.get('noindex') else 'index'} · "
                f"EN {x['en']}: {'noindex' if b.get('noindex') else 'index'}")
        diff = (set(a.get("schema_types", [])) ^ set(b.get("schema_types", []))) - {"ListItem"}
        if diff:
            add(x["en"], THONG_TIN, "VI ↔ EN", "vien-schema-lech", "Schema 2 bản khác nhau",
                f"Chỉ có ở một bản: {', '.join(sorted(diff))} (VI {x['vi']})")
    for p in vi_only:
        r = pages[p]
        if not _ok(r) or r.get("noindex") or p in noindex_ok:
            continue
        blog = loai_trang(p, rec=r) == "Bài blog"
        add(p, THONG_TIN if blog else CANH_BAO, "VI ↔ EN", "vien-thieu-en",
            "Chưa có bản tiếng Anh" + (" (bài blog – dịch hay không tuỳ kế hoạch nội dung)" if blog else ""),
            "Nếu có bản EN: thêm hreflang 2 chiều. Nếu chưa: cân nhắc dịch nếu chủ đề có người tìm bằng tiếng Anh.")
    for p in en_only:
        r = pages[p]
        if _ok(r) and not r.get("noindex") and p not in noindex_ok:
            add(p, THONG_TIN, "VI ↔ EN", "vien-thieu-vi", "Trang EN chưa có bản tiếng Việt tương ứng")
