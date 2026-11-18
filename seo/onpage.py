"""Chấm điểm on-page theo từ khoá đích (Đợt ③, người dùng duyệt 07/11 + 09/11).

Mỗi cặp từ khoá ↔ trang đích → 6 mục TÍNH ĐIỂM (theo thứ tự quan trọng) + 2 mục CHỈ GHI NHẬN:
  1. H1 · 2. Meta description · 3. 100 chữ đầu bài · 4. Anchor link nội bộ trỏ về · 5. Alt ảnh ·
  6. Không trang khác nhắm cùng từ  ‖  ghi nhận: Title (giữ nguyên title SEO – không đề xuất đổi), URL (không đổi URL).
Kết quả mỗi mục: dat (✅) · gan (🟡 đủ các chữ nhưng không liền cụm) · chua (🔴) · khong_ro (⚪ chưa có dữ liệu – quét lại).
Điểm = số mục ✅ / số mục có dữ liệu. Trang EN vẫn chấm nhưng giao diện tách riêng (EN tạm gác, không vào Việc cần làm).
Thuần dữ liệu – nhận bản ghi trang của một lần quét (store.get_run(...)["pages"]).
"""
import re
import unicodedata
from urllib.parse import urlparse

DAT, GAN, CHUA, KHONG_RO = "dat", "gan", "chua", "khong_ro"
KQ_ICON = {DAT: "✅", GAN: "🟡", CHUA: "🔴", KHONG_RO: "⚪"}
KQ_TEN = {DAT: "Đạt", GAN: "Gần đạt", CHUA: "Chưa đạt", KHONG_RO: "Chưa có dữ liệu"}

# (mã, tên, tính điểm?)
MUC = [
    ("h1", "Từ khoá trong H1", True),
    ("meta", "Từ khoá trong meta description", True),
    ("mo_bai", "Từ khoá trong 100 chữ đầu bài", True),
    ("anchor", "Anchor link nội bộ trỏ về có từ khoá", True),
    ("alt", "Alt ảnh có từ khoá", True),
    ("tranh", "Không có trang khác nhắm cùng từ khoá", True),
    ("title", "Title (chỉ ghi nhận)", False),
    ("url", "URL (chỉ ghi nhận)", False),
]
MUC_TEN = {m: t for m, t, _ in MUC}
SO_MUC_DIEM = sum(1 for *_, d in MUC if d)


def chuan(s):
    """Chữ thường, NFC, bỏ dấu câu, gộp khoảng trắng – để so cụm từ."""
    s = unicodedata.normalize("NFC", (s or "").lower())
    return " ".join(re.sub(r"[^\w]+", " ", s).split())


def bo_dau(s):
    s = unicodedata.normalize("NFD", s or "").replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def khop(kw, text):
    """dat = có nguyên cụm · gan = có đủ các chữ (khác thứ tự / xen chữ khác) · chua."""
    k, t = chuan(kw), chuan(text)
    if not k or not t:
        return CHUA
    if f" {k} " in f" {t} ":
        return DAT
    return GAN if set(k.split()) <= set(t.split()) else CHUA


def _tot(*kq):
    """Kết quả tốt nhất trong nhiều chỗ (vd. nhiều H1 / nhiều ảnh)."""
    for x in (DAT, GAN):
        if x in kq:
            return x
    return CHUA


def _path(u):
    return urlparse(u).path or "/"


def la_en(path, cfg=None, run=None):
    from .phan_loai import ngon_ngu
    return ngon_ngu(path or "/", cfg=cfg, run=run) == "en"


def _muc(ma, kq, chi_tiet="", goi_y=""):
    return {"ma": ma, "ten": MUC_TEN[ma], "ket_qua": kq, "chi_tiet": chi_tiet, "goi_y": goi_y}


def cham(kw, path, pages, cap_khac=None):
    """Chấm một cặp từ khoá ↔ trang đích.

    pages: {url: bản ghi trang} của một lần quét. cap_khac: [(từ khoá, trang đích)] của các bộ từ khoá – để biết từ
    khoá này có được gán cho trang KHÁC không. → {path, en, diem, toi_da, muc: [...], loi}
    """
    by_path = {_path(u): r for u, r in pages.items()}
    rec = by_path.get(path)
    out = {"tu_khoa": kw, "path": path, "en": la_en(path), "diem": 0, "toi_da": 0, "muc": [], "loi": ""}
    if not rec or rec.get("status") != 200 or "title" not in rec:
        out["loi"] = ("Trang đích không có trong lần quét gần nhất" if not rec else
                      f"Trang đích trả mã {rec.get('status')} – kiểm tra lại đường dẫn trang đích")
        return out
    url = rec.get("final_url") or rec.get("url")
    m = []

    h1s = rec.get("h1") or []
    kq = _tot(*[khop(kw, h) for h in h1s]) if h1s else CHUA
    m.append(_muc("h1", kq, " | ".join(h1s) or "Trang không có H1",
                  "" if kq == DAT else "Đưa nguyên cụm từ khoá vào H1 (giữ câu tự nhiên)." if h1s else "Thêm một H1 có từ khoá."))

    md = rec.get("meta_description") or ""
    kq = khop(kw, md) if md else CHUA
    m.append(_muc("meta", kq, md or "Trang chưa có meta description",
                  "" if kq == DAT else "Viết lại meta description có nguyên cụm từ khoá (≈ 120–155 ký tự)."))

    if "mo_bai" not in rec:
        m.append(_muc("mo_bai", KHONG_RO, "Bản quét này chưa lưu đoạn mở bài – lần quét tới sẽ có."))
    else:
        dau = " ".join(rec["mo_bai"].split()[:100])
        kq = khop(kw, dau) if dau else CHUA
        m.append(_muc("mo_bai", kq, (dau[:220] + "…") if len(dau) > 220 else dau or "Không đọc được đoạn mở bài",
                      "" if kq == DAT else "Nhắc nguyên cụm từ khoá trong đoạn mở đầu (2–3 câu đầu)."))

    co_anchor = any("anchor_noi_bo" in r for r in pages.values())
    if not co_anchor:
        m.append(_muc("anchor", KHONG_RO, "Bản quét này chưa lưu chữ neo của link – lần quét tới sẽ có."))
    else:
        nguon, khop_ = [], []
        for u, r in pages.items():
            if _path(u) == path or r.get("status") != 200:
                continue
            for dich, texts in (r.get("anchor_noi_bo") or {}).items():
                if _path(dich) != path:
                    continue
                nguon.append(_path(u))
                best = _tot(*[khop(kw, t) for t in texts])
                if best != CHUA:
                    khop_.append((best, _path(u), next(t for t in texts if khop(kw, t) == best)))
        kq = DAT if any(b == DAT for b, *_ in khop_) else GAN if khop_ else CHUA
        nguon = sorted(set(nguon))
        if not nguon:
            ct = "Không có trang nào trỏ link (trong nội dung) về trang này"
        else:
            ct = f"{len(nguon)} trang trỏ link trong nội dung về đây"
            if khop_:
                ct += " · khớp: " + "; ".join(f"{p} «{t[:60]}»" for _, p, t in sorted(khop_)[:4])
        m.append(_muc("anchor", kq, ct, "" if kq == DAT else
                      "Từ 1–2 bài liên quan, đặt link về trang này với chữ neo là cụm từ khoá (hoặc biến thể gần)."))

    imgs = [i for i in (rec.get("images") or []) if not (i.get("src") or "").lower().split("?")[0].endswith(".svg")]
    alts = [i.get("alt") or "" for i in imgs if (i.get("alt") or "").strip()]
    kq = _tot(*[khop(kw, a) for a in alts]) if alts else CHUA
    so = sum(1 for a in alts if khop(kw, a) == DAT)
    m.append(_muc("alt", kq, f"{len(imgs)} ảnh · {len(alts)} ảnh có alt · {so} alt có nguyên cụm từ khoá" if imgs
                  else "Trang không có ảnh", "" if kq == DAT else
                  "Đặt alt mô tả đúng ảnh và có từ khoá cho ảnh chính (1–2 ảnh, không nhồi)." if imgs else ""))

    tranh = []
    lang = (rec.get("html_lang") or "")[:2]
    for p, r in by_path.items():
        if p == path or r.get("status") != 200 or r.get("noindex") or "title" not in r:
            continue
        if (r.get("html_lang") or "")[:2] != lang or re.search(r"/page/\d+/?$", p):
            continue
        noi = [x for x, txt in (("H1", " ".join(r.get("h1") or [])), ("title", r.get("title") or "")) if khop(kw, txt) == DAT]
        if noi:
            tranh.append(f"{p} ({' + '.join(noi)})")
    gan_khac = sorted({d for k, d in (cap_khac or []) if d and chuan(k) == chuan(kw) and d != path})
    if gan_khac:
        tranh += [f"{d} (cũng là trang đích của từ khoá này trong bộ khác)" for d in gan_khac]
    m.append(_muc("tranh", CHUA if tranh else DAT, "; ".join(tranh[:6]) + (f" … (+{len(tranh) - 6})" if len(tranh) > 6 else "")
                  if tranh else "Không trang nào khác có nguyên cụm từ khoá trong H1 / title",
                  "Chọn một trang chính cho từ khoá; trang kia đổi trọng tâm H1 / nội dung và trỏ link về trang chính "
                  "(không tự gộp / đổi URL)." if tranh else ""))

    t = rec.get("title") or ""
    m.append(_muc("title", khop(kw, t) if t else CHUA, t or "Trang không có title", ""))
    slug = " ".join(re.split(r"[-/_]+", path))
    kq_u = khop(bo_dau(kw), bo_dau(slug))
    m.append(_muc("url", kq_u, url, ""))

    out["muc"] = m
    tinh = [x for x in m if dict((a, d) for a, _, d in MUC)[x["ma"]] and x["ket_qua"] != KHONG_RO]
    out["diem"] = sum(1 for x in tinh if x["ket_qua"] == DAT)
    out["toi_da"] = len(tinh)
    return out


def nhan_diem(r):
    """'4/6' · '–' khi không chấm được."""
    return f"{r['diem']}/{r['toi_da']}" if r.get("toi_da") else "–"


def cham_bo(keywords, pages, top_pages=None, cap_khac=None):
    """Chấm cả bộ từ khoá. Nếu 1 từ khoá có nhiều trang đích (cách nhau dấu phẩy), chấm riêng từng cặp (từ khoá, trang đích).
    Từ khoá chưa đặt trang đích → dùng trang Google đang xếp cao nhất (top_pages[kw]), ghi rõ nguon_trang = 'gsc'.
    Không có cả hai → bỏ qua (nguon_trang = '')."""
    out = []
    for k in keywords:
        kw = k["tu_khoa"]
        raw_td = (k.get("trang_dich") or "").strip()
        if raw_td:
            parts = [p.strip() for p in raw_td.replace("\n", ",").replace(";", ",").split(",") if p.strip()]
            paths = []
            for p in parts:
                cp = _path(p) if p.startswith("http") else (p if p.startswith("/") else "/" + p)
                if cp not in paths:
                    paths.append(cp)
            nguon = "dat"
        else:
            gp = (top_pages or {}).get(kw) or ""
            paths = [gp] if gp else []
            nguon = "gsc" if gp else ""
        if not paths:
            out.append({"tu_khoa": kw, "path": "", "nguon_trang": "", "en": False, "diem": 0, "toi_da": 0, "muc": [],
                        "loi": "Chưa đặt trang đích và Google chưa xếp trang nào cho từ khoá này"})
            continue
        for path in paths:
            own_siblings = set(paths) - {path}
            cap_for_path = [(k_, d_) for k_, d_ in (cap_khac or []) if not (chuan(k_) == chuan(kw) and d_ in own_siblings)]
            r = cham(kw, path, pages, cap_for_path)
            r["nguon_trang"] = nguon
            out.append(r)
    return out
