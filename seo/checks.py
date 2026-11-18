"""Bộ kiểm tra: từ dữ liệu quét → danh sách vấn đề (lỗi / cảnh báo / ghi nhận)."""
import re
from collections import defaultdict
from urllib.parse import urlparse

from .schema_check import validate as validate_schema

LOI, CANH_BAO, THONG_TIN = "loi", "canh_bao", "thong_tin"
MUC_DO_TEN = {LOI: "🔴 Lỗi", CANH_BAO: "🟡 Cảnh báo", THONG_TIN: "🔵 Ghi nhận"}
MUC_DO_THU_TU = {LOI: 0, CANH_BAO: 1, THONG_TIN: 2}


def _path(url):
    p = urlparse(url)
    return p.path + (("?" + p.query) if p.query else "")


def is_html_ok(rec):
    return rec.get("status") == 200 and not rec.get("chuyen_huong") and "title" in rec


def is_indexable(rec):
    return is_html_ok(rec) and not rec.get("noindex")


def _status_of(run, url):
    """Trạng thái của một URL nội bộ: lấy từ trang đã quét hoặc từ bước kiểm tra link."""
    if url in run["pages"]:
        r = run["pages"][url]
        return r["status"], r.get("chuyen_huong", []), r.get("final_url")
    if url in run.get("link_status", {}):
        r = run["link_status"][url]
        return r["status"], r.get("chuyen_huong", []), r.get("final_url")
    return None, None, None


def _excerpt(text, m, width=50):
    s = max(0, m.start() - width)
    e = min(len(text), m.end() + width)
    return ("…" if s else "") + text[s:e].strip() + ("…" if e < len(text) else "")


def robots_allows(robots_text, path):
    """Đọc robots.txt theo cách của Google: quy tắc dài nhất thắng, hỗ trợ * và $."""
    rules, active = [], False
    for line in (robots_text or "").splitlines():
        line = line.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, val = [x.strip() for x in line.split(":", 1)]
        key = key.lower()
        if key == "user-agent":
            active = val == "*"
        elif active and key in ("allow", "disallow") and val:
            rules.append((key, val))
    best = None
    for kind, pat in rules:
        rx = "^" + re.escape(pat).replace(r"\*", ".*")
        if rx.endswith(r"\$"):
            rx = rx[:-2] + "$"
        if re.match(rx, path):
            if best is None or len(pat) > len(best[1]) or (len(pat) == len(best[1]) and kind == "allow"):
                best = (kind, pat)
    return best is None or best[0] == "allow"


def run_checks(run, cfg):
    issues = []
    ng = cfg.get("nguong", {})
    base = run["base"]
    pages = run["pages"]
    mode = run["mode"]

    def add(url, muc_do, nhom, ma, mo_ta, chi_tiet=""):
        issues.append({"url": _path(url) if url.startswith("http") else url, "muc_do": muc_do,
                       "nhom": nhom, "ma": ma, "mo_ta": mo_ta, "chi_tiet": chi_tiet})

    # ---------- số link trỏ tới mỗi trang ----------
    inbound = defaultdict(set)
    for src, rec in pages.items():
        for t in rec.get("internal_links", []):
            if t != src:
                inbound[t].add(src)
    if mode == "full":  # chỉ có nghĩa khi đã quét cả site
        for url, rec in pages.items():
            rec["link_tro_toi"] = len(inbound.get(url, ()))

    # ---------- từng trang ----------
    from .phan_loai import che_do_ngon_ngu
    site_lang = che_do_ngon_ngu(cfg, run)
    titles, metas = defaultdict(list), defaultdict(list)
    noindex_list = {p for p in cfg["trang_co_y_noindex"]}
    main_list = set(cfg["trang_chinh"])

    for url, rec in pages.items():
        path = rec["path"]
        st = rec["status"]

        if st == 0:
            add(url, LOI, "Trạng thái", "ket-noi", "Không tải được trang", rec.get("loi_ket_noi") or "")
            continue
        if st >= 400:
            add(url, LOI, "Trạng thái", f"http-{st}", f"Trang trả về mã {st}",
                f"{rec['link_tro_toi']} trang có link trỏ tới" if "link_tro_toi" in rec else "")
            continue
        if rec["chuyen_huong"]:
            steps = " → ".join(f"{_path(c['url'])} ({c['status']})" for c in rec["chuyen_huong"])
            steps += f" → {_path(rec['final_url'])} ({st})"
            if rec["in_sitemap"]:
                add(url, LOI, "Sitemap", "sitemap-chuyen-huong", "URL trong sitemap bị chuyển hướng", steps)
            if len(rec["chuyen_huong"]) > 1:
                add(url, CANH_BAO, "Chuyển hướng", "chuoi-chuyen-huong",
                    f"Chuyển hướng qua {len(rec['chuyen_huong'])} bước (nên chỉ 1 bước)", steps)
            continue
        if "title" not in rec:
            continue  # không phải HTML

        # Index / noindex
        if path in noindex_list:
            if not rec["noindex"]:
                add(url, LOI, "Index", "mo-index-ngoai-y-muon",
                    "Trang cố ý noindex nay lại cho index", f"robots = \"{rec['robots']}\"")
            if rec["in_sitemap"]:
                add(url, LOI, "Sitemap", "noindex-trong-sitemap", "Trang cố ý noindex đã lọt vào sitemap")
        elif rec["noindex"]:
            if rec["in_sitemap"]:
                add(url, LOI, "Sitemap", "noindex-trong-sitemap", "Trang noindex nhưng nằm trong sitemap",
                    f"robots = \"{rec['robots']}\"")
            elif path in main_list:
                add(url, LOI, "Index", "trang-chinh-noindex", "Trang chính bị noindex",
                    f"robots = \"{rec['robots']}\"")
            else:
                add(url, THONG_TIN, "Index", "noindex", "Trang noindex (không có trong danh sách cố ý)",
                    f"robots = \"{rec['robots']}\"")

        if mode == "full" and is_indexable(rec) and not rec["in_sitemap"] and not re.search(r"/page/\d+/", path):
            add(url, CANH_BAO, "Sitemap", "thieu-trong-sitemap", "Trang cho index nhưng không có trong sitemap",
                f"{rec['link_tro_toi']} link trỏ tới")

        indexable = is_indexable(rec)
        paged = bool(re.search(r"/page/\d+/", path))  # trang phân trang trùng title/meta là bình thường

        # Title
        t = rec.get("title") or ""
        if not t:
            add(url, LOI, "On-page", "thieu-title", "Thiếu thẻ title")
        else:
            if len(t) > ng.get("title_dai_toi_da", 60):
                add(url, THONG_TIN, "On-page", "title-dai",
                    f"Title dài {len(t)} ký tự (chỉ ghi nhận – giữ nguyên title)", t)
            elif len(t) < ng.get("title_ngan_toi_thieu", 30):
                add(url, THONG_TIN, "On-page", "title-ngan", f"Title ngắn {len(t)} ký tự", t)
            if indexable and not paged:
                titles[t].append(url)

        # Meta description
        md = rec.get("meta_description") or ""
        if not md:
            if indexable:
                add(url, CANH_BAO, "On-page", "thieu-meta", "Thiếu meta description")
        else:
            if len(md) > ng.get("meta_dai_toi_da", 160):
                add(url, CANH_BAO, "On-page", "meta-dai", f"Meta description dài {len(md)} ký tự", md)
            elif len(md) < ng.get("meta_ngan_toi_thieu", 70):
                add(url, THONG_TIN, "On-page", "meta-ngan", f"Meta description ngắn {len(md)} ký tự", md)
            if indexable and not paged:
                metas[md].append(url)

        # H1
        h1 = rec.get("h1", [])
        if not h1:
            add(url, LOI, "On-page", "thieu-h1", "Thiếu thẻ H1")
        elif len(h1) > 1:
            add(url, CANH_BAO, "On-page", "nhieu-h1", f"Có {len(h1)} thẻ H1", " | ".join(h1))
        elif not h1[0]:
            add(url, CANH_BAO, "On-page", "h1-rong", "Thẻ H1 trống")

        # Canonical
        can = rec.get("canonical")
        if indexable:
            if not can:
                add(url, CANH_BAO, "Index", "thieu-canonical", "Thiếu canonical")
            elif can.rstrip("/") != rec["final_url"].rstrip("/"):
                add(url, CANH_BAO, "Index", "canonical-khac", "Canonical trỏ sang trang khác", _path(can))
        if can:
            cst, cchain, _ = _status_of(run, can)
            if cst is not None and (cst >= 400 or cst == 0):
                add(url, LOI, "Index", "canonical-loi", f"Canonical trỏ tới trang lỗi {cst}", _path(can))

        # Ngôn ngữ (tương thích cả web song ngữ VI+EN, thuần Tiếng Việt và thuần Tiếng Anh)
        lang = (rec.get("html_lang") or "").lower()
        pl_ = path.lower()
        if pl_ == "/en" or pl_.startswith(("/en/", "/en-us/", "/en-au/", "/en-gb/", "/en-ca/", "/en-nz/")):
            if lang and not lang.startswith("en"):
                add(url, CANH_BAO, "Hreflang", "lang-sai", f"Trang {path} nhưng khai báo lang=\"{lang}\"")
        elif pl_ == "/vi" or pl_.startswith(("/vi/", "/vi-vn/")):
            if lang and not lang.startswith("vi"):
                add(url, CANH_BAO, "Hreflang", "lang-sai", f"Trang {path} nhưng khai báo lang=\"{lang}\"")
        elif site_lang in ("vi_en", "vi"):
            if lang and lang.startswith("en"):
                add(url, CANH_BAO, "Hreflang", "lang-sai", f"Trang tiếng Việt nhưng khai báo lang=\"{lang}\"")
        elif site_lang == "en":
            if lang and lang.startswith("vi"):
                add(url, CANH_BAO, "Hreflang", "lang-sai", f"Trang tiếng Anh nhưng khai báo lang=\"{lang}\"")

        # Hreflang (VI ↔ EN hoặc đa vùng en-us ↔ en-au…)
        hl = rec.get("hreflang") or {}
        if indexable and hl:
            if rec["final_url"] not in hl.values():
                add(url, CANH_BAO, "Hreflang", "hreflang-thieu-tu-tro",
                    "Hreflang không có dòng trỏ về chính trang này")
            for code, target in hl.items():
                if not target:
                    continue
                tst, tchain, _ = _status_of(run, target)
                if tst is None:
                    continue
                if tst >= 400 or tst == 0 or tchain:
                    add(url, LOI, "Hreflang", "hreflang-loi",
                        f"Hreflang \"{code}\" trỏ tới URL lỗi/chuyển hướng ({tst})", _path(target))
                    continue
                if code == "x-default" or target == rec["final_url"]:
                    continue
                trec = pages.get(target)
                if trec and is_html_ok(trec) and rec["final_url"] not in (trec.get("hreflang") or {}).values():
                    add(url, CANH_BAO, "Hreflang", "hreflang-mot-chieu",
                        f"Hreflang một chiều: trang \"{code}\" không trỏ ngược lại", _path(target))

        # Schema
        for err in rec.get("schema_errors", []):
            add(url, LOI, "Schema", "schema-loi", "Schema JSON-LD bị lỗi cú pháp", err)
        if indexable and not rec.get("schema_types"):
            add(url, CANH_BAO, "Schema", "thieu-schema", "Trang không có schema JSON-LD")
        for muc_do, ma, mo_ta, chi_tiet in validate_schema(rec.get("schema") or [], rec, cfg, site_lang=site_lang):
            add(url, muc_do, "Schema", ma, mo_ta, chi_tiet)

        # Mạng xã hội
        if indexable and not rec.get("og_image"):
            add(url, CANH_BAO, "On-page", "thieu-og-image", "Thiếu ảnh chia sẻ (og:image)")

        # Nội dung mỏng (bài viết)
        types = set(rec.get("schema_types", []))
        if indexable and types & {"BlogPosting", "Article", "NewsArticle"} and rec.get("so_tu", 0) < ng.get("so_tu_it", 300):
            add(url, THONG_TIN, "Nội dung", "noi-dung-mong", f"Bài viết chỉ khoảng {rec['so_tu']} từ")

        if rec.get("ms", 0) > 3000:
            add(url, THONG_TIN, "Tốc độ", "tai-cham", f"Máy chủ phản hồi chậm: {rec['ms']} ms")

        # Ảnh
        imgs = rec.get("images", [])
        no_alt = list(dict.fromkeys(i["src"] for i in imgs if not i["co_alt"]))
        # icon SVG để alt trống là đúng chuẩn (ảnh trang trí) → không ghi nhận
        empty_alt = list(dict.fromkeys(i["src"] for i in imgs if i["alt_rong"]
                                       and not urlparse(i["src"]).path.lower().endswith(".svg")))
        if no_alt:
            add(url, CANH_BAO, "Ảnh", "anh-thieu-alt", f"{len(no_alt)} ảnh không có thuộc tính alt",
                "\n".join(_path(s) for s in no_alt))
        if empty_alt:
            add(url, THONG_TIN, "Ảnh", "anh-alt-rong", f"{len(empty_alt)} ảnh có alt trống (ổn nếu là ảnh trang trí)",
                "\n".join(_path(s) for s in empty_alt))
        broken, heavy = [], []
        limit = cfg["quet"].get("anh_qua_nang_kb", 300) * 1024
        for src in dict.fromkeys(i["src"] for i in imgs):
            info = run.get("images", {}).get(src)
            if not info:
                continue
            if info["status"] >= 400 or info["status"] == 0:
                broken.append(f"{_path(src)} ({info['status']})")
            elif info["bytes"] > limit:
                heavy.append(f"{_path(src)} ({info['bytes'] // 1024} KB)")
        if broken:
            add(url, LOI, "Ảnh", "anh-loi", f"{len(broken)} ảnh không tải được", "\n".join(broken))
        if heavy:
            add(url, CANH_BAO, "Ảnh", "anh-nang", f"{len(heavy)} ảnh nặng hơn {limit // 1024} KB", "\n".join(heavy))

        # Ảnh SEO chuyên sâu: ảnh đầu tiên gắn lazy (chậm LCP), thiếu width/height (dễ nhảy CLS), định dạng cũ (JPG/PNG > 100 KB)
        lcp_lazy, no_dim, old_fmt = [], [], []
        old_fmt_limit = ng.get("anh_dinh_dang_cu_kb", 100) * 1024
        for img_item in imgs:
            src = img_item["src"]
            p_low = urlparse(src).path.lower()
            if p_low.endswith(".svg"):
                continue
            if img_item.get("vi_tri_anh") == 1 and img_item.get("loading") == "lazy":
                if src not in lcp_lazy:
                    lcp_lazy.append(src)
            if img_item.get("trong_main") and img_item.get("co_kich_thuoc") is False:
                if src not in no_dim:
                    no_dim.append(src)
        for src in dict.fromkeys(i["src"] for i in imgs):
            info = run.get("images", {}).get(src)
            if not info or info.get("status") != 200 or info.get("bytes", 0) <= old_fmt_limit:
                continue
            p_low = urlparse(info.get("final_url") or src).path.lower()
            ctype = (info.get("type") or "").lower()
            is_modern = ("webp" in ctype or "avif" in ctype or "svg" in ctype
                         or p_low.endswith((".webp", ".avif", ".svg")))
            is_legacy = (not is_modern) and (
                "jpeg" in ctype or "jpg" in ctype or "png" in ctype
                or p_low.endswith((".jpg", ".jpeg", ".png"))
            )
            if is_legacy and info["bytes"] <= limit:
                old_fmt.append(f"{_path(src)} ({info['bytes'] // 1024} KB)")
        if lcp_lazy:
            add(url, CANH_BAO, "Ảnh", "anh-lcp-lazy",
                "Ảnh nội dung đầu trang gắn loading=\"lazy\" (làm chậm LCP)",
                "\n".join(_path(s) for s in lcp_lazy))
        if no_dim:
            add(url, THONG_TIN, "Ảnh", "anh-thieu-kich-thuoc",
                f"{len(no_dim)} ảnh nội dung thiếu thuộc tính width/height (dễ gây nhảy bố cục CLS)",
                "\n".join(_path(s) for s in no_dim))
        if old_fmt:
            add(url, THONG_TIN, "Ảnh", "anh-dinh-dang-cu",
                f"{len(old_fmt)} ảnh dùng định dạng cũ (JPG/PNG > {old_fmt_limit // 1024} KB, nên chuyển WebP/AVIF)",
                "\n".join(old_fmt))

        # Link nội bộ gãy / qua chuyển hướng
        for target in rec.get("internal_links", []):
            tst, tchain, tfinal = _status_of(run, target)
            if tst is None:
                continue
            if tst == 0 or tst >= 400:
                add(url, LOI, "Link", "link-gay", f"Link nội bộ gãy ({tst or 'không kết nối'})", _path(target))
            elif tchain:
                add(url, CANH_BAO, "Link", "link-qua-chuyen-huong",
                    "Link nội bộ trỏ tới URL chuyển hướng (nên trỏ thẳng URL đích)",
                    f"{_path(target)} → {_path(tfinal)}")

        # Trang mồ côi
        if mode == "full" and indexable and rec["in_sitemap"] and rec["link_tro_toi"] == 0 and path not in ("/", "/en/"):
            add(url, CANH_BAO, "Link", "mo-coi", "Trang mồ côi: không trang nào trên site link tới")

    # ---------- trùng lặp ----------
    for t, urls in titles.items():
        if len(urls) > 1:
            for u in urls:
                add(u, CANH_BAO, "On-page", "title-trung", f"Title trùng với {len(urls) - 1} trang khác",
                    "\n".join(_path(x) for x in urls if x != u))
    for m, urls in metas.items():
        if len(urls) > 1:
            for u in urls:
                add(u, CANH_BAO, "On-page", "meta-trung", f"Meta description trùng với {len(urls) - 1} trang khác",
                    "\n".join(_path(x) for x in urls if x != u))

    # ---------- trang cố ý noindex không quét được ----------
    if mode == "full":
        for p in noindex_list:
            if base + p not in pages:
                add(p, THONG_TIN, "Index", "khong-quet-duoc", "Trang trong danh sách cố ý noindex chưa được quét")

    # ---------- quy tắc riêng ----------
    for rule in cfg["quy_tac_noi_dung"]:
        rx = re.compile(rule["cum_tu"], re.I)
        only = re.compile(rule["chi_url"]) if rule.get("chi_url") else None
        skip = re.compile(rule["tru_url"]) if rule.get("tru_url") else None
        scopes = rule.get("pham_vi", ["noi_dung"])
        muc_do = rule.get("muc_do", CANH_BAO)
        for url, rec in pages.items():
            if not is_html_ok(rec):
                continue
            if only and not only.search(rec["path"]):
                continue
            if skip and skip.search(rec["path"]):
                continue
            fields = {"noi_dung": rec.get("_text", ""), "title": rec.get("title") or "",
                      "meta": rec.get("_meta_text", ""), "schema": rec.get("_schema_raw", "")}
            for scope in scopes:
                text = fields.get(scope)
                if not text:
                    continue
                found = list(rx.finditer(text))
                if found:
                    add(url, muc_do, "Quy tắc riêng", "quy-tac", f"{rule['ten']} [{scope}]",
                        "\n".join(_excerpt(text, m) for m in found[:5])
                        + (f"\n(+{len(found) - 5} chỗ nữa)" if len(found) > 5 else ""))
        if "llms" in scopes and run.get("llms_text"):
            found = list(rx.finditer(run["llms_text"]))
            if found:
                add("/llms.txt", muc_do, "Quy tắc riêng", "quy-tac", f"{rule['ten']} [llms]",
                    "\n".join(_excerpt(run["llms_text"], m) for m in found[:5]))

    # ---------- URL cũ phải 301 ----------
    for r in run.get("redirects", []):
        if r["status_dau"] != 301:
            add(r["tu"], LOI, "Chuyển hướng", "301-sai-ma",
                f"URL cũ trả mã {r['status_dau']} (cần 301)", f"Đích mong đợi: {r['den_mong_doi']}")
        elif r["den_thuc_te"] != r["den_mong_doi"]:
            add(r["tu"], LOI, "Chuyển hướng", "301-sai-dich", "URL cũ chuyển hướng sai đích",
                f"Mong đợi {r['den_mong_doi']} – thực tế {r['den_thuc_te']} ({r['status_cuoi']})")
        elif r["status_cuoi"] != 200:
            add(r["tu"], LOI, "Chuyển hướng", "301-dich-loi", f"Trang đích trả mã {r['status_cuoi']}",
                r["den_thuc_te"])
        elif r["so_buoc"] > 1:
            add(r["tu"], CANH_BAO, "Chuyển hướng", "301-nhieu-buoc", f"Chuyển hướng qua {r['so_buoc']} bước",
                r["den_thuc_te"])

    # ---------- sitemap, robots.txt, llms.txt ----------
    for e in run.get("sitemap_errors", []):
        add("/sitemap_index.xml", LOI, "Sitemap", "sitemap-loi", "Sitemap không đọc được", e)
    if mode in ("full", "nhanh"):
        rt = run.get("robots_text")
        if rt is None:
            add("/robots.txt", LOI, "Index", "robots-thieu", "Không tải được robots.txt")
        else:
            if "sitemap:" not in rt.lower():
                add("/robots.txt", CANH_BAO, "Index", "robots-khong-sitemap", "robots.txt không khai báo Sitemap")
            for p in cfg["trang_chinh"]:
                if not robots_allows(rt, p):
                    add(p, LOI, "Index", "robots-chan", "Trang chính bị robots.txt chặn")
            from .geo import kiem_tra_robots_ai
            blocked_ai = [b["bot"] for b in kiem_tra_robots_ai(rt) if not b["cho_phep"]]
            if blocked_ai:
                add("/robots.txt", CANH_BAO, "GEO", "robots-chan-ai-bot",
                    f"robots.txt đang chặn trình thu thập của công cụ AI ({', '.join(blocked_ai)})",
                    "Mở quyền truy cập cho các AI Bot tìm kiếm nếu muốn bài viết được ChatGPT, Perplexity, Claude, Gemini trích dẫn")
        if run.get("llms_text") is None:
            add("/llms.txt", CANH_BAO, "GEO", "llms-thieu", "Không tải được llms.txt")

    # ---------- cấu trúc site: tài nguyên, link ngoài, độ sâu, H1 / nội dung trùng, robots ----------
    from .cau_truc import structure_checks
    structure_checks(run, cfg, add)
    if mode == "full":
        from .vi_en import vi_en_checks
        from .van_de import KHONG_TINH          # thiếu bản EN / VI: theo dõi riêng ở mục 🌐 VI ↔ EN
        vi_en_checks(run, cfg, lambda u, m, n, ma, *x: None if ma in KHONG_TINH else add(u, m, n, ma, *x))

    issues.sort(key=lambda i: (MUC_DO_THU_TU[i["muc_do"]], i["nhom"], i["url"]))
    return issues
