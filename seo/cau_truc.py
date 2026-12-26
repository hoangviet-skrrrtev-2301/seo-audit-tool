"""Cấu trúc site: độ sâu nhấp chuột, nội dung gần trùng, tài nguyên CSS/JS, link ngoài, nội dung lẫn http,
H1 trùng, robots.txt chặn tài nguyên. Chỉ xử lý dữ liệu đã quét (không tải thêm trang) → kiểm thử được.
"""
import re
from collections import Counter, defaultdict, deque
from urllib.parse import urlparse

LOI, CANH_BAO, THONG_TIN = "loi", "canh_bao", "thong_tin"


def _path(u):
    p = urlparse(u)
    return (p.path or "/") + (("?" + p.query) if p.query else "")


def _ok(rec):
    return rec.get("status") == 200 and not rec.get("chuyen_huong") and "title" in rec


def _indexable(rec):
    return _ok(rec) and not rec.get("noindex")


def _is_en_url(u):
    p = (urlparse(u).path or "/").lower()
    return p == "/en" or p.startswith("/en/")


# ---------------------------------------------------------------- độ sâu
def click_depth(pages, base, tach_luong=False):
    """Số lần nhấp tối thiểu từ trang chủ (/) tới mỗi trang, đi theo link nội bộ. Không tới được → None.

    Khi `tach_luong=True` (dự án tách 2 luồng thị trường độc lập VN `/` và Global `/en/`):
    - Nhánh VN (`/`): BFS từ `/`, chỉ đi qua các trang thuộc nhánh VN (không đi qua link rò sang `/en/`).
    - Nhánh Global (`/en/`): BFS từ `/en/`, chỉ đi qua các trang thuộc nhánh `/en/` (không đi qua link rò sang VN).
    """
    base_clean = base.rstrip("/")
    final = {u: (r.get("final_url") or u) for u, r in pages.items()}

    def _bfs(start_url, same_stream=None):
        start_url = final.get(start_url, start_url)
        if start_url not in pages:
            return {}
        if same_stream is not None and not same_stream(start_url):
            return {}
        d = {start_url: 0}
        q = deque([start_url])
        while q:
            u = q.popleft()
            rec = pages.get(u)
            if not rec:
                continue
            for t in rec.get("internal_links", []):
                t = final.get(t, t)
                if t not in d and t in pages and (same_stream is None or same_stream(t)):
                    d[t] = d[u] + 1
                    q.append(t)
        return d

    if not tach_luong:
        depth = _bfs(base_clean + "/")
    else:
        depth = _bfs(base_clean + "/", lambda u: not _is_en_url(u))
        depth.update(_bfs(base_clean + "/en/", _is_en_url))
    return {u: depth.get(u) for u in pages}


# ---------------------------------------------------------------- nội dung gần trùng
def _shingles(text, n=5):
    words = re.findall(r"\w+", (text or "").lower())
    return {" ".join(words[i:i + n]) for i in range(max(len(words) - n + 1, 0))}


def near_duplicates(pages, threshold=0.6, min_shingles=80, custom_rules=None):
    """Cặp trang có nội dung chính giống nhau ≥ threshold (Jaccard trên cụm 5 từ).

    Cụm 5 từ lặp ở ≥ 5 trang và ≥ 30% số trang (menu, chân trang, khối lặp) bị bỏ trước khi so → không báo nhầm cả site.
    Chỉ so trang index được, cùng ngôn ngữ, không phải trang phân trang, không phải cặp trang danh mục Blog hiển thị
    chung danh sách bài viết (vd. /blog/ ↔ /blog/knowledge/) và không phải cặp trang đa vùng đã khai báo hreflang.
    """
    from .phan_loai import loai_trang

    sh = {}
    hl_pairs = defaultdict(set)
    is_blog_cat = {}
    for u, r in pages.items():
        if _indexable(r) and not re.search(r"/page/\d+/", r.get("path", "")):
            s = _shingles(r.get("_main_text") or r.get("_text"))
            if s:
                sh[u] = s
                is_blog_cat[u] = (loai_trang(u, rec=r, custom_rules=custom_rules) == "Blog – danh mục")
                for tgt in (r.get("hreflang") or {}).values():
                    if tgt and tgt != u:
                        hl_pairs[u].add(tgt)
                        hl_pairs[tgt].add(u)
    if len(sh) < 2:
        return []
    freq = Counter(x for s in sh.values() for x in s)
    common = {x for x, c in freq.items() if c >= max(5, 0.3 * len(sh))}
    sh = {u: s - common for u, s in sh.items()}
    sh = {u: s for u, s in sh.items() if len(s) >= min_shingles}
    urls = sorted(sh)
    out = []
    for i, a in enumerate(urls):
        for b in urls[i + 1:]:
            if ("/en/" in a) != ("/en/" in b):
                continue
            if is_blog_cat.get(a) and is_blog_cat.get(b):
                continue
            if b in hl_pairs.get(a, ()):
                continue
            inter = len(sh[a] & sh[b])
            if not inter:
                continue
            j = inter / len(sh[a] | sh[b])
            if j >= threshold:
                out.append((a, b, j))
    return sorted(out, key=lambda x: -x[2])


# ---------------------------------------------------------------- kiểm tra
def structure_checks(run, cfg, add):
    """Thêm vấn đề cấu trúc vào danh sách (add = hàm add của run_checks)."""
    from .checks import robots_allows
    pages = run["pages"]
    ng = cfg.get("nguong", {})
    full = run["mode"] == "full"
    main_list = set(cfg["trang_chinh"])
    noindex_list = set(cfg["trang_co_y_noindex"])

    # ---- tài nguyên CSS/JS của site
    used_by = defaultdict(list)
    for u, r in pages.items():
        for res in r.get("resources", []):
            used_by[res["url"]].append(u)
    limits = {"css": ng.get("css_nang_kb", 150) * 1024, "js": ng.get("js_nang_kb", 300) * 1024}
    home = run["base"].rstrip("/") + "/"
    for res_url, info in (run.get("resources") or {}).items():
        users = sorted(used_by.get(res_url, []), key=lambda u: (u != home, u))   # dùng ở trang chủ → ghi vào "/"
        where = f"{len(users)} trang dùng, ví dụ {_path(users[0])}" if users else ""
        name = _path(res_url) if urlparse(res_url).netloc == urlparse(run["base"]).netloc else res_url
        if info["status"] == 0 or info["status"] >= 400:
            add(users[0] if users else "/", LOI, "Tài nguyên", "tai-nguyen-loi",
                f"File {info['kind'].upper()} không tải được (mã {info['status'] or 'không kết nối'})",
                f"{name}\n{where}")
        elif info["bytes"] > limits.get(info["kind"], 10 ** 9):
            add(users[0] if users else "/", THONG_TIN, "Tài nguyên", "tai-nguyen-nang",
                f"File {info['kind'].upper()} nặng {info['bytes'] // 1024} KB", f"{name}\n{where}")

    # ---- nội dung lẫn http:// trên trang https (trình duyệt chặn / báo không an toàn)
    if run["base"].startswith("https://"):
        for u, r in pages.items():
            if not _ok(r):
                continue
            mixed = [x["url"] for x in r.get("resources", []) if x["url"].startswith("http://")]
            mixed += [i["src"] for i in r.get("images", []) if i["src"].startswith("http://")]
            if mixed:
                add(u, CANH_BAO, "Tài nguyên", "noi-dung-http",
                    f"{len(mixed)} tài nguyên còn tải qua http:// (nội dung lẫn http trên trang https)",
                    "\n".join(dict.fromkeys(mixed[:10])))

    # ---- link ra ngoài: chỉ báo lỗi rõ ràng (404/410, tên miền không tồn tại)
    ext_users = defaultdict(list)
    for u, r in pages.items():
        for e in r.get("external_links", []):
            ext_users[e].append(u)
    for e, info in (run.get("external_status") or {}).items():
        users = ext_users.get(e, [])
        st = info["status"]
        dead_dns = st == 0 and re.search(r"NameResolution|getaddrinfo|Name or service|No address|nodename",
                                        info.get("loi") or "", re.I)
        if st in (404, 410) or dead_dns:
            for u in users:
                add(u, LOI, "Link", "link-ngoai-gay",
                    f"Link ra ngoài hỏng ({st or 'tên miền không tồn tại'})", e)

    # ---- độ sâu nhấp chuột
    tach_luong = bool(cfg.get("tach_luong_vi_en", False))
    if full:
        limit = int(ng.get("do_sau_toi_da", 3))
        for u, r in pages.items():
            if not _indexable(r) or r["path"] in ("/", "/en/"):
                continue
            d = r.get("do_sau")
            goc = "trang chủ /en/" if (tach_luong and _is_en_url(u)) else "trang chủ"
            if d is None:
                if r.get("link_tro_toi"):          # có link tới nhưng không đi từ trang chủ tới được
                    add(u, THONG_TIN, "Cấu trúc", "khong-toi-tu-trang-chu",
                        f"Không đi tới được từ {goc} bằng link (chỉ tìm thấy qua sitemap / trang lẻ)")
            elif d > limit:
                add(u, CANH_BAO if r["path"] in main_list else THONG_TIN, "Cấu trúc", "trang-qua-sau",
                    f"Cách {goc} {d} lần nhấp (nên ≤ {limit})",
                    "Thêm link tới trang này từ menu, trang chủ hoặc trang danh mục để Google và khách dễ tới.")

    # ---- kiểm tra không có link rò chéo giữa 2 luồng độc lập VN (/) ↔ Global (/en/)
    if tach_luong:
        final = {pu: (pr.get("final_url") or pu) for pu, pr in pages.items()}
        skip_tech = ("/wp-content", "/wp-admin", "/wp-json", "/wp-login.php", "/cdn-cgi/", "/feed", "/xmlrpc.php")
        media_ext = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".avif", ".pdf", ".zip")
        zone_lbl = {"menu": "menu/chân trang", "phu": "khối phụ", "noi_dung": "nội dung"}
        for u, r in pages.items():
            if not _ok(r):
                continue
            u_en = _is_en_url(u)
            vi_tri = r.get("link_vi_tri") or {}
            leaks = []
            seen_leaks = set()
            for t in r.get("internal_links", []):
                tf = final.get(t, t)
                tp = (urlparse(tf).path or "/").lower()
                if tp.startswith(skip_tech) or tp.endswith(media_ext):
                    continue
                if _is_en_url(tf) != u_en:
                    p_show = _path(tf)
                    if p_show in seen_leaks:
                        continue
                    seen_leaks.add(p_show)
                    z = zone_lbl.get(vi_tri.get(t) or vi_tri.get(tf) or "", "")
                    leaks.append(f"{p_show} ({z})" if z else p_show)
            if leaks:
                huong = "luồng tiếng Việt (/)" if u_en else "luồng /en/"
                extra = f"\n(+{len(leaks) - 15} link nữa)" if len(leaks) > 15 else ""
                add(u, CANH_BAO, "Link", "link-ro-cheo-luong",
                    f"{len(leaks)} link nội bộ rò chéo sang {huong}",
                    "\n".join(leaks[:15]) + extra)

    # ---- H1 trùng
    h1s = defaultdict(list)
    for u, r in pages.items():
        if _indexable(r) and r.get("h1") and not re.search(r"/page/\d+/", r["path"]):
            h1s[r["h1"][0].strip().lower()].append(u)
    for h, urls in h1s.items():
        if h and len(urls) > 1:
            for u in urls:
                add(u, CANH_BAO, "On-page", "h1-trung", f"H1 trùng với {len(urls) - 1} trang khác",
                    "\n".join(_path(x) for x in urls if x != u))

    # ---- nội dung gần trùng
    if full:
        custom_rules = cfg.get("phan_loai_trang")
        for a, b, j in near_duplicates(pages, float(ng.get("gan_trung", 0.6)), custom_rules=custom_rules):
            for x, y in ((a, b), (b, a)):
                add(x, CANH_BAO, "Nội dung", "noi-dung-gan-trung",
                    f"Nội dung giống {j * 100:.0f}% với {_path(y)}",
                    "Google thường chỉ index 1 trong 2 trang gần trùng. Viết lại để mỗi trang nhắm một ý định tìm kiếm "
                    "khác nhau, hoặc chọn 1 trang chính và đặt link / canonical về trang đó (không tự gộp, đổi URL).")

    # ---- robots.txt chặn CSS/JS hoặc URL trong sitemap
    rt = run.get("robots_text")
    if rt and full:
        blocked_res = [res for res in (run.get("resources") or {})
                       if urlparse(res).netloc == urlparse(run["base"]).netloc and not robots_allows(rt, urlparse(res).path)]
        if blocked_res:
            add("/robots.txt", CANH_BAO, "Index", "robots-chan-tai-nguyen",
                f"robots.txt chặn {len(blocked_res)} file CSS/JS – Google không tải được các file này khi dựng trang",
                "\n".join(_path(x) for x in blocked_res[:15])
                + "\nGoogle khuyên không chặn CSS/JS. Cách sửa (trên website, theo quy trình 7 bước): thêm dòng Allow "
                  "cho đúng thư mục chứa các file này trong robots.txt, ví dụ Allow: /wp-content/plugins/contact-form-7/")
        blocked_sm = [u for u in run.get("sitemap_urls", []) if not robots_allows(rt, urlparse(u).path)]
        if blocked_sm:
            add("/robots.txt", LOI, "Index", "robots-chan-sitemap",
                f"robots.txt chặn {len(blocked_sm)} URL đang có trong sitemap",
                "\n".join(_path(x) for x in blocked_sm[:15]))
    _ = noindex_list


# ---------------------------------------------------------------- bảng cho giao diện
def branch_of(path):
    """Nhánh thư mục: /blog/…, /san-pham/…, /en/blog/…; trang cấp 1 (/bang-gia/, /lien-he/…) gộp một dòng."""
    parts = [p for p in path.split("?")[0].split("/") if p]
    if parts[:1] == ["en"]:
        return f"/en/{parts[1]}/…" if len(parts) >= 3 else "/en/ (trang cấp 1)"
    return f"/{parts[0]}/…" if len(parts) >= 2 else "/ (trang cấp 1)"


def tree_rows(run):
    """Mỗi nhánh thư mục: số trang, index/noindex, lỗi, cảnh báo, độ sâu."""
    issues = run.get("issues") or []
    cnt = Counter((i["url"], i["muc_do"]) for i in issues)
    groups = defaultdict(list)
    for u, r in run["pages"].items():
        groups[branch_of(r.get("path") or _path(u))].append(r)
    rows = []
    for b, recs in sorted(groups.items()):
        depths = [r["do_sau"] for r in recs if r.get("do_sau") is not None]
        rows.append({
            "Nhánh": b, "Số URL": len(recs),
            "Index": sum(1 for r in recs if _indexable(r)),
            "Noindex": sum(1 for r in recs if _ok(r) and r.get("noindex")),
            "Chuyển hướng / lỗi": sum(1 for r in recs if not _ok(r)),
            "Trong sitemap": sum(1 for r in recs if r.get("in_sitemap")),
            "🔴 Lỗi": sum(cnt.get((r["path"], "loi"), 0) for r in recs),
            "🟡 Cảnh báo": sum(cnt.get((r["path"], "canh_bao"), 0) for r in recs),
            "Độ sâu TB": round(sum(depths) / len(depths), 1) if depths else None,
            "Sâu nhất": max(depths) if depths else None,
        })
    return rows
