"""Tìm kiếm toàn văn (chữ thường hoặc biểu thức chính quy Regex) trong mã nguồn & nội dung của một bản quét,
và hỗ trợ lưu nhanh thành Quy tắc nội dung trong `cau-hinh.yaml`.
"""
import json
import re
from urllib.parse import urlparse

from . import cai_dat, store

PHAM_VI_TIM = {
    "noi_dung": "Nội dung trang",
    "title": "Title & H1",
    "meta": "Meta description / OG",
    "schema": "Schema (JSON-LD)",
    "html": "Mã nguồn HTML / Link / Ảnh",
}


def _trich_doan(text, match, width=55):
    s = max(0, match.start() - width)
    e = min(len(text), match.end() + width)
    snippet = re.sub(r"\s+", " ", text[s:e].strip())
    return ("…" if s else "") + snippet + ("…" if e < len(text) else "")


def _truong_trang(rec, src_item=None):
    """Trả về dict các vùng văn bản của một trang để tìm kiếm (tương thích cả bản quét cũ lẫn bản quét mới)."""
    src_item = src_item or {}
    txt_full = src_item.get("text") or rec.get("_text") or ""
    if not txt_full:
        # Bản quét cũ chưa có bảng page_sources: ghép H1 + mở bài + chữ neo nội bộ + alt ảnh
        anchors = " ".join(a for lst in (rec.get("anchor_noi_bo") or {}).values() for a in lst)
        alts = " ".join((i.get("alt") or "") for i in (rec.get("images") or []) if i.get("alt"))
        txt_full = " ".join(filter(None, [
            " ".join(rec.get("h1") or []),
            rec.get("mo_bai") or "",
            anchors,
            alts,
        ]))

    title_txt = " | ".join(filter(None, [rec.get("title") or "", " ".join(rec.get("h1") or [])]))
    meta_txt = rec.get("_meta_text") or " | ".join(filter(None, [
        rec.get("meta_description") or "",
        rec.get("og_title") or "",
        rec.get("og_description") or "",
    ]))
    schema_txt = rec.get("_schema_raw") or ""
    if not schema_txt and rec.get("schema"):
        try:
            schema_txt = json.dumps(rec["schema"], ensure_ascii=False)
        except Exception:
            schema_txt = ""

    html_txt = src_item.get("html") or rec.get("_html") or ""
    if not html_txt:
        # Bản quét cũ chưa lưu HTML thô: ghép danh sách URL ảnh, link nội bộ, link ngoài, tài nguyên CSS/JS, canonical
        links_imgs = []
        if rec.get("canonical"):
            links_imgs.append(f'canonical="{rec["canonical"]}"')
        if rec.get("og_image"):
            links_imgs.append(f'og:image="{rec["og_image"]}"')
        for i in rec.get("images") or []:
            links_imgs.append(f'<img src="{i.get("src", "")}" alt="{i.get("alt") or ""}">')
        for u in rec.get("internal_links") or []:
            links_imgs.append(f'<a href="{u}">')
        for u in rec.get("external_links") or []:
            links_imgs.append(f'<a href="{u}">')
        for r in rec.get("resources") or []:
            links_imgs.append(r.get("url") or "")
        html_txt = "\n".join(filter(None, links_imgs))

    return {
        "noi_dung": txt_full,
        "title": title_txt,
        "meta": meta_txt,
        "schema": schema_txt,
        "html": html_txt,
    }


def tim_trong_ban_quet(run, tu_khoa, pham_vi=None, dung_regex=False, chi_url="", tru_url="", sources=None):
    """Tìm `tu_khoa` trên mọi trang HTML (status 200) của `run`.
    Trả về dict:
      - `loi`: chuỗi báo lỗi nếu regex sai ("" nếu hợp lệ)
      - `co_html_tho`: True nếu bản quét này đã lưu toàn văn + HTML thô trong `page_sources`
      - `ket_qua`: list[{url, loai_khop, so_lan, trich_doan}]
      - `url_khop`: set các đường dẫn (`path`) có khớp
    """
    q = (tu_khoa or "").strip()
    if not q:
        return {"loi": "", "co_html_tho": False, "ket_qua": [], "url_khop": set()}

    scopes = [s for s in (pham_vi or list(PHAM_VI_TIM)) if s in PHAM_VI_TIM] or list(PHAM_VI_TIM)
    pattern = q if dung_regex else re.escape(q)
    try:
        rx = re.compile(pattern, re.I)
    except re.error as e:
        return {"loi": f"Biểu thức tìm kiếm không hợp lệ: {e}", "co_html_tho": False, "ket_qua": [], "url_khop": set()}

    only_rx = skip_rx = None
    if (chi_url or "").strip():
        err = cai_dat.kiem_regex(chi_url, "Chỉ URL")
        if err:
            return {"loi": err, "co_html_tho": False, "ket_qua": [], "url_khop": set()}
        only_rx = re.compile(chi_url.strip(), re.I)
    if (tru_url or "").strip():
        err = cai_dat.kiem_regex(tru_url, "Trừ URL")
        if err:
            return {"loi": err, "co_html_tho": False, "ket_qua": [], "url_khop": set()}
        skip_rx = re.compile(tru_url.strip(), re.I)

    if sources is None and run.get("id"):
        try:
            sources = store.get_page_sources(run["id"])
        except Exception:
            sources = {}
    sources = sources or {}
    co_html_tho = bool(sources) or any("_text" in r or "_html" in r for r in (run.get("pages") or {}).values())

    ket_qua = []
    url_khop = set()
    for url, rec in sorted((run.get("pages") or {}).items(), key=lambda kv: kv[1].get("path", kv[0])):
        if rec.get("status") != 200 or rec.get("chuyen_huong") or "title" not in rec:
            continue
        path = rec.get("path") or urlparse(url).path or "/"
        if only_rx and not only_rx.search(path):
            continue
        if skip_rx and skip_rx.search(path):
            continue
        fields = _truong_trang(rec, sources.get(url))
        matched_scopes = []
        snippets = []
        total_hits = 0
        for sc in scopes:
            text = fields.get(sc) or ""
            if not text:
                continue
            hits = list(rx.finditer(text))
            if hits:
                matched_scopes.append(PHAM_VI_TIM[sc])
                total_hits += len(hits)
                for m in hits[:2]:
                    ex = f"[{PHAM_VI_TIM[sc]}] {_trich_doan(text, m)}"
                    if ex not in snippets and len(snippets) < 4:
                        snippets.append(ex)
        if total_hits:
            url_khop.add(path)
            ket_qua.append({
                "URL": path,
                "Số lần gặp": total_hits,
                "Vị trí khớp": ", ".join(matched_scopes),
                "Trích đoạn tìm thấy": " · ".join(snippets),
            })

    return {
        "loi": "",
        "co_html_tho": co_html_tho,
        "ket_qua": ket_qua,
        "url_khop": url_khop,
    }


def them_quy_tac_noi_dung(ten, cum_tu, pham_vi=None, muc_do="canh_bao", chi_url="", tru_url="", dung_regex=False):
    """Thêm nhanh một quy tắc nội dung mới vào `cau-hinh.yaml` (có sao lưu tự động).
    Trả về (ok: bool, thong_bao: str)."""
    ten_clean = (ten or "").strip()
    cum_clean = (cum_tu or "").strip()
    if not ten_clean or not cum_clean:
        return False, "Vui lòng nhập cả Tên quy tắc và Cụm từ cần tìm."
    if not dung_regex:
        # Nếu người dùng tìm chữ thường thì giữ nguyên nếu không có ký tự đặc biệt regex, hoặc escape an toàn
        cum_pattern = re.escape(cum_clean) if re.search(r"[.\\+*?\[\]^$(){}|]", cum_clean) else cum_clean
    else:
        cum_pattern = cum_clean

    # Chuyển phạm vi sang tập phạm vi của cai_dat.PHAM_VI (noi_dung, title, meta, schema, llms)
    pv_hop_le = [p for p in (pham_vi or ["noi_dung"]) if p in cai_dat.PHAM_VI] or ["noi_dung"]
    doc = cai_dat.load_doc()
    existing = list(doc.get("quy_tac_noi_dung") or [])
    rows = []
    for r in existing:
        rows.append({
            "ten": r.get("ten"),
            "cum_tu": r.get("cum_tu"),
            "pham_vi": list(r.get("pham_vi") or ["noi_dung"]),
            "chi_url": r.get("chi_url") or "",
            "tru_url": r.get("tru_url") or "",
            "muc_do": r.get("muc_do") or "canh_bao",
        })
    # Nếu trùng tên quy tắc thì cập nhật, chưa có thì thêm mới
    updated = False
    for r in rows:
        if (r["ten"] or "").strip().lower() == ten_clean.lower():
            r.update(cum_tu=cum_pattern, pham_vi=pv_hop_le, chi_url=chi_url.strip(), tru_url=tru_url.strip(), muc_do=muc_do)
            updated = True
            break
    if not updated:
        rows.append({
            "ten": ten_clean,
            "cum_tu": cum_pattern,
            "pham_vi": pv_hop_le,
            "chi_url": (chi_url or "").strip(),
            "tru_url": (tru_url or "").strip(),
            "muc_do": muc_do if muc_do in cai_dat.MUC_DO else "canh_bao",
        })
    rules, errs = cai_dat.quy_tac_tu_bang(rows)
    if errs:
        return False, "; ".join(errs)
    bk, err = cai_dat.luu({("quy_tac_noi_dung",): rules}, ly_do="them-quy-tac-nhanh")
    if err:
        return False, err
    return True, f"Đã lưu quy tắc \"{ten_clean}\" vào Cài đặt › Quy tắc nội dung (có hiệu lực tự động từ lần quét sau)."
