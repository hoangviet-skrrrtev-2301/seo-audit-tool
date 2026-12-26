"""Bộ thu thập: đọc sitemap, tải từng trang (chậm, lịch sự) và lấy thông tin SEO.

Chỉ dùng GET/HEAD – không gửi form, không đăng nhập, không sửa gì trên site.
"""
import json
import re
import time
from datetime import datetime
from urllib.parse import urljoin, urlparse, urlunparse

import requests
import urllib3
from bs4 import BeautifulSoup
from lxml import etree

from . import js_renderer, net
from .config import site_base

NON_HTML_EXT = re.compile(
    r"\.(jpe?g|png|gif|webp|avif|svg|ico|pdf|zip|rar|7z|mp4|webm|mp3|css|js|xml|txt|json|woff2?|ttf|eot)$",
    re.I,
)


def _noop(*_args, **_kwargs):
    pass



_NAV_MENU_RE = re.compile(r"(?:breadcrumb|lang(?:-switch|uage|$|[-_\s]))", re.I)
_KHOI_PHU_RE = re.compile(
    r"(?:^|[-_\s])(?:related|post-nav|toc|table-of-contents|author-box|share|pagination)(?:$|[-_\s])",
    re.I,
)


def _link_zone(a, doc_has_main=None):
    """Link nằm ở đâu trên trang: menu (header/footer/breadcrumb/nút nổi ngoài main) · phu (nav/aside/khối phụ) · noi_dung."""
    parents = [p for p in a.parents if getattr(p, "name", None) and p.name != "[document]"]
    in_main = any(
        p.name in ("main", "article") or (p.get("role") or "").strip().lower() == "main"
        for p in parents
    )
    if doc_has_main is None:
        root = parents[-1] if parents else a
        has_main = in_main or bool(
            root.find(["main", "article"]) or root.find(attrs={"role": re.compile(r"^main$", re.I)})
        )
    else:
        has_main = bool(doc_has_main)
    zone = None
    for p in parents:
        cls = " ".join(p.get("class") or [])
        role = (p.get("role") or "").strip().lower()
        if (p.name in ("header", "footer") or role in ("banner", "contentinfo")) and not in_main:
            return "menu"                        # đầu / chân trang của site (header trong bài thì không tính)
        if p.name == "nav" and (_NAV_MENU_RE.search(cls) or "breadcrumb" in (p.get("aria-label") or "").lower()):
            return "menu"
        if p.name == "aside" or role == "complementary":
            zone = "phu"
        elif p.name not in ("html", "body", "main", "article") and _KHOI_PHU_RE.search(cls):
            zone = "phu"
        elif (p.name == "nav" or role == "navigation") and (in_main or not has_main):
            zone = "phu"
    if zone == "phu":
        return "phu"
    if not in_main and has_main:
        return "menu"                            # nằm ngoài <main>/<article>/[role="main"] (FAB, popup, thanh nổi…)
    return "noi_dung"


class _RenderedResp:
    """Bọc response HTTP gốc nhưng thay phần HTML bằng DOM sau khi Chrome chạy JavaScript."""
    def __init__(self, orig_resp, html_text: str):
        self.status_code = orig_resp.status_code
        self.headers = orig_resp.headers
        self.url = getattr(orig_resp, "url", "")
        self.text = html_text
        self.content = html_text.encode("utf-8", errors="replace")


class Crawler:
    def __init__(self, cfg, site_key="live", progress=None):
        self.cfg = cfg
        self.site_key = site_key
        self.base = site_base(cfg, site_key)
        self.host = urlparse(self.base).netloc.lower()
        q = cfg["quet"]
        self.delay = float(q.get("nghi_giua_2_lan_tai_giay", 0.5))
        self.timeout = float(q.get("thoi_gian_cho_toi_da_giay", 20))
        self.max_pages = int(q.get("so_trang_toi_da", 400))
        self.doc_js_chrome = bool(q.get("doc_js_chrome", False))
        self.js_wait_ms = int(q.get("js_cho_them_ms", 1500) or 1500)
        self._use_js_now = self.doc_js_chrome
        self._js_renderer = None
        self.skip_prefixes = q.get("bo_qua_duong_dan", [])
        self.verify = cfg["sites"][site_key].get("verify_ssl", True)
        if not self.verify:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": q["user_agent"],
            "Accept-Language": "vi,en;q=0.8",
        })
        self.progress = progress or _noop
        self._last_request = 0.0

    # ------------------------------------------------------------------ HTTP
    def _wait(self):
        gap = time.time() - self._last_request
        if gap < self.delay:
            time.sleep(self.delay - gap)
        self._last_request = time.time()

    def _request(self, method, url, timeout=None):
        if urlparse(url).hostname not in ("localhost", "127.0.0.1", "::1"):
            net.ensure_network_ready()
        self._wait()
        req_timeout = self.timeout if timeout is None else timeout
        for attempt in (1, 2):
            try:
                return self.session.request(
                    method, url, allow_redirects=False, timeout=req_timeout, verify=self.verify
                )
            except requests.RequestException as e:
                if attempt == 2:
                    return e
                time.sleep(2)

    def fetch(self, url, method="GET", max_hops=5, timeout=None):
        """Tải URL, tự đi theo chuyển hướng và ghi lại từng bước."""
        chain = []
        current = url
        resp = None
        start = time.time()
        for _ in range(max_hops + 1):
            resp = self._request(method, current, timeout=timeout)
            if isinstance(resp, Exception):
                return {"url": url, "status": 0, "error": str(resp), "chain": chain,
                        "final_url": current, "ms": int((time.time() - start) * 1000), "resp": None}
            if resp.status_code in (301, 302, 303, 307, 308) and resp.headers.get("Location"):
                chain.append({"url": current, "status": resp.status_code})
                current = urljoin(current, resp.headers["Location"])
                continue
            break
        return {"url": url, "status": resp.status_code, "error": None, "chain": chain,
                "final_url": current, "ms": int((time.time() - start) * 1000), "resp": resp}

    # ------------------------------------------------------------------ URL
    def normalize(self, href, page_url):
        if not href:
            return None
        href = href.strip()
        if href.startswith(("mailto:", "tel:", "javascript:", "#", "data:", "zalo:", "sms:")):
            return None
        absu = urljoin(page_url, href)
        p = urlparse(absu)
        if p.scheme not in ("http", "https"):
            return None
        return urlunparse((p.scheme, p.netloc.lower(), p.path or "/", "", p.query, ""))

    def is_internal(self, url):
        return urlparse(url).netloc.lower() == self.host

    def crawlable(self, url):
        p = urlparse(url)
        if not self.is_internal(url) or p.query:
            return False
        if NON_HTML_EXT.search(p.path):
            return False
        return not any(p.path.startswith(s) for s in self.skip_prefixes)

    def path_of(self, url):
        p = urlparse(url)
        return p.path + (("?" + p.query) if p.query else "")

    def full(self, path):
        return self.base + path

    # ------------------------------------------------------------------ Sitemap
    @staticmethod
    def _sitemaps_from_robots(robots_text, base):
        """Trích xuất các dòng `Sitemap: ...` hợp lệ trong `/robots.txt`."""
        out = []
        base_clean = (base or "").rstrip("/")
        for line in (robots_text or "").splitlines():
            line = line.split("#", 1)[0].strip()
            if not line.lower().startswith("sitemap:"):
                continue
            raw = line.split(":", 1)[1].strip()
            if not raw:
                continue
            if raw.startswith("/"):
                u = base_clean + raw
            elif raw.startswith(("http://", "https://")):
                p = urlparse(raw)
                # Bản local có thể copy robots.txt từ site thật → đổi sang base đang quét nếu khác host
                if base_clean and p.netloc.lower() not in (urlparse(base_clean).netloc.lower(), "www." + urlparse(base_clean).netloc.lower()):
                    u = base_clean + (p.path or "/") + (("?" + p.query) if p.query else "")
                else:
                    u = raw
            else:
                continue
            if u not in out:
                out.append(u)
        return out

    def read_sitemaps(self, robots_text=None):
        """Đọc sitemap của website: ưu tiên URL khai báo trong `/robots.txt`, nếu chưa có thì thử tuần tự
        các đường dẫn chuẩn (`/sitemap_index.xml`, `/sitemap.xml`, `/wp-sitemap.xml`).
        Không báo lỗi 404 giả cho đường dẫn dự phòng không dùng khi đã tìm thấy ít nhất một sitemap hợp lệ."""
        urls, errors, seen = [], [], set()
        self.sitemap_sources = {}
        from_robots = self._sitemaps_from_robots(robots_text, self.base)
        fallbacks = [self.full("/sitemap_index.xml"), self.full("/sitemap.xml"), self.full("/wp-sitemap.xml")]
        found_any_sitemap = False
        probe_404_errors = []

        def _consume_queue(queue_items, is_fallback_probe=False):
            nonlocal found_any_sitemap
            todo = list(queue_items)
            while todo:
                sm, is_child = todo.pop(0)
                if sm in seen:
                    continue
                seen.add(sm)
                r = self.fetch(sm)
                if r["status"] != 200:
                    err_msg = f"{sm} → {r['status'] or r['error']}"
                    if is_fallback_probe and not is_child and r["status"] in (404, 410):
                        probe_404_errors.append(err_msg)
                    else:
                        errors.append(err_msg)
                    continue
                try:
                    root = etree.fromstring(r["resp"].content)
                except etree.XMLSyntaxError as e:
                    if is_fallback_probe and not is_child:
                        probe_404_errors.append(f"{sm} → XML lỗi: {e}")
                    else:
                        errors.append(f"{sm} → XML lỗi: {e}")
                    continue
                tag = etree.QName(root).localname.lower()
                if tag not in ("sitemapindex", "urlset"):
                    if is_fallback_probe and not is_child:
                        probe_404_errors.append(f"{sm} → không phải XML sitemap ({tag})")
                    else:
                        errors.append(f"{sm} → không phải XML sitemap ({tag})")
                    continue
                found_any_sitemap = True

                def _direct_locs(parent_el, item_tag):
                    res = []
                    for child in parent_el:
                        if isinstance(child.tag, str) and etree.QName(child).localname.lower() == item_tag:
                            for sub in child:
                                if isinstance(sub.tag, str) and etree.QName(sub).localname.lower() == "loc":
                                    if sub.text and sub.text.strip():
                                        res.append(sub.text.strip())
                    return res

                if tag == "sitemapindex":
                    locs = _direct_locs(root, "sitemap")
                    todo.extend((loc, True) for loc in locs)
                else:
                    # Chỉ lấy <loc> là con trực tiếp của <url> (bỏ hoàn toàn <image:loc>, <video:loc>… của Haravan/Shopify/Yoast)
                    locs = _direct_locs(root, "url")
                    sm_file = urlparse(sm).path.rsplit("/", 1)[-1].lower()
                    _media_ext = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".avif", ".ico", ".bmp", ".mp4", ".webm", ".pdf")
                    for u in locs:
                        p_u = urlparse(u).path or "/"
                        if "/wp-content/" in u or p_u.lower().endswith(_media_ext):
                            continue
                        urls.append(u)
                        self.sitemap_sources.setdefault(p_u, sm_file)

        if from_robots:
            _consume_queue([(u, False) for u in from_robots], is_fallback_probe=False)

        if not found_any_sitemap:
            for fb in fallbacks:
                if fb in seen:
                    continue
                _consume_queue([(fb, False)], is_fallback_probe=True)
                if found_any_sitemap:
                    break

        if not found_any_sitemap and not errors and probe_404_errors:
            errors.append(probe_404_errors[0])

        # bản local: sitemap có thể ghi tên miền khác → đổi về base đang quét
        fixed = []
        for u in urls:
            p = urlparse(u)
            fixed.append(self.base + (p.path or "/"))
        return list(dict.fromkeys(fixed)), errors

    # ------------------------------------------------------------------ Phân tích HTML
    def parse(self, url, resp):
        soup = BeautifulSoup(resp.content, "lxml")
        head_text = lambda el: re.sub(r"\s+", " ", el.get_text(" ", strip=True)) if el else ""

        def meta(**attrs):
            el = soup.find("meta", attrs=attrs)
            return (el.get("content") or "").strip() if el else None

        title_el = soup.find("title")
        robots = meta(name="robots") or ""
        x_robots = resp.headers.get("X-Robots-Tag", "")
        canonical_el = soup.find("link", rel="canonical")
        canonical = self.normalize(canonical_el.get("href"), url) if canonical_el else None

        hreflang = {}
        for el in soup.find_all("link", rel="alternate", hreflang=True):
            hreflang[el["hreflang"].lower()] = self.normalize(el.get("href"), url)

        # JSON-LD
        schema_types, schema_errors, schema_raw, schema_blocks = [], [], [], []
        for s in soup.find_all("script", type="application/ld+json"):
            raw = s.string or s.get_text() or ""
            schema_raw.append(raw)
            try:
                data = json.loads(raw)
                schema_blocks.append(data)
                schema_types.extend(_collect_types(data))
            except json.JSONDecodeError as e:
                schema_errors.append(f"JSON-LD không đọc được: {e.msg} (dòng {e.lineno})")

        # Ảnh
        images = []
        content_img_idx = 0
        for img in soup.find_all("img"):
            if img.find_parent("noscript"):
                continue  # pixel theo dõi (Facebook, GTM…) – không phải ảnh nội dung
            src = img.get("src") or img.get("data-src") or ""
            if not src or src.startswith("data:"):
                continue
            src_abs = self.normalize(src, url)
            if not src_abs:
                continue
            style_str = (img.get("style") or "").lower()
            has_w = bool((img.get("width") or "").strip()) or ("width:" in style_str)
            has_h = bool((img.get("height") or "").strip()) or ("height:" in style_str)
            has_ar = "aspect-ratio" in style_str
            co_kich_thuoc = (has_w and has_h) or (has_ar and (has_w or has_h))
            trong_main = bool(img.find_parent(["main", "article"])) and not bool(
                img.find_parent(["nav", "header", "footer", "aside"])
            )
            is_svg = urlparse(src_abs).path.lower().endswith(".svg")
            if trong_main and not is_svg:
                content_img_idx += 1
                vi_tri_anh = content_img_idx
            else:
                vi_tri_anh = 0
            images.append({
                "src": src_abs,
                "alt": img.get("alt"),
                "co_alt": img.has_attr("alt"),
                "alt_rong": img.has_attr("alt") and not (img.get("alt") or "").strip(),
                "co_kich_thuoc": co_kich_thuoc,
                "loading": (img.get("loading") or "").strip().lower(),
                "fetchpriority": (img.get("fetchpriority") or "").strip().lower(),
                "trong_main": trong_main,
                "vi_tri_anh": vi_tri_anh,
            })

        # Tài nguyên CSS / JS (file của theme, plugin…)
        resources = {}
        for el in soup.find_all("link", href=True):
            rel = " ".join(el.get("rel") or []).lower()
            kind = "css" if "stylesheet" in rel else (
                {"script": "js", "style": "css"}.get(el.get("as")) if "preload" in rel else None)
            u = self.normalize(el["href"], url) if kind else None
            if u:
                resources.setdefault(u, kind)
        for el in soup.find_all("script", src=True):
            u = self.normalize(el["src"], url)
            if u:
                resources.setdefault(u, "js")

        # Link (+ vị trí link nội bộ: noi_dung | phu (mục lục, bài liên quan, khung bên) | menu (đầu / chân trang))
        internal, external = [], set()
        vi_tri = {}
        anchors = {}
        uu_tien = {"noi_dung": 3, "phu": 2, "menu": 1}
        has_main_el = bool(
            soup.find(["main", "article"]) or soup.find(attrs={"role": re.compile(r"^main$", re.I)})
        )
        for a in soup.find_all("a", href=True):
            u = self.normalize(a["href"], url)
            if not u:
                continue
            if self.is_internal(u):
                internal.append(u)
                k = _link_zone(a, doc_has_main=has_main_el)
                if uu_tien[k] > uu_tien.get(vi_tri.get(u), 0):
                    vi_tri[u] = k
                # chữ neo (anchor) – link ảnh thì lấy alt; link menu bỏ qua (giống nhau mọi trang) – dùng chấm on-page
                if k != "menu":
                    txt = head_text(a) or " ".join(i.get("alt", "") for i in a.find_all("img")).strip()
                    lst = anchors.setdefault(u, [])
                    if txt and txt not in lst and len(lst) < 5:
                        lst.append(txt[:120])
            else:
                external.add(u)

        # Chữ khách thấy (bỏ script/style)
        body = soup.body or soup
        for t in body.find_all(["script", "style", "noscript", "template", "svg"]):
            t.decompose()
        main = soup.find("main") or soup.find("article") or body
        text_all = head_text(body).replace("\xa0", " ")
        text_main = head_text(main).replace("\xa0", " ")
        # Đoạn mở bài: chữ các đoạn <p> / <li> trong phần nội dung (bỏ nav / aside / header / footer), tối đa 150 chữ
        mo_bai = []
        for el in main.find_all(["p", "li"]):
            if el.find_parent(["nav", "aside", "header", "footer"]) or el.find(["p", "li"]):
                continue
            mo_bai.extend(head_text(el).replace("\xa0", " ").split())
            if len(mo_bai) >= 150:
                break

        h2_texts = []
        for h_el in main.find_all(["h2", "h3"]):
            if h_el.find_parent(["nav", "aside", "header", "footer"]):
                continue
            ht = head_text(h_el).replace("\xa0", " ").strip()
            if ht and ht not in h2_texts and len(h2_texts) < 15:
                h2_texts.append(ht[:140])
        list_count = sum(
            1 for ul in main.find_all(["ul", "ol"])
            if not ul.find_parent(["nav", "aside", "header", "footer"])
        )
        table_count = sum(
            1 for tb_el in main.find_all("table")
            if not tb_el.find_parent(["nav", "aside", "header", "footer"])
        )

        return {
            "title": head_text(title_el) if title_el else None,
            "meta_description": meta(name="description"),
            "robots": robots,
            "x_robots_tag": x_robots,
            "noindex": "noindex" in (robots + " " + x_robots).lower(),
            "canonical": canonical,
            "hreflang": hreflang,
            "html_lang": (soup.html.get("lang") if soup.html else None),
            "h1": [head_text(h) for h in soup.find_all("h1")],
            "h2_count": len(soup.find_all("h2")),
            "h2_texts": h2_texts,
            "list_count": list_count,
            "table_count": table_count,
            "so_tu": len(text_main.split()),
            "og_title": meta(property="og:title"),
            "og_description": meta(property="og:description"),
            "og_image": meta(property="og:image"),
            "schema_types": sorted(set(schema_types)),
            "schema_errors": schema_errors,
            "schema": schema_blocks,
            "images": images,
            "internal_links": list(dict.fromkeys(internal)),
            "link_vi_tri": vi_tri,
            "anchor_noi_bo": anchors,              # {url đích: [chữ neo]} – link trong nội dung / khung phụ
            "mo_bai": " ".join(mo_bai[:150]),      # đoạn mở bài – chấm "từ khoá trong 100 chữ đầu"
            "external_links": sorted(external),
            "resources": [{"url": u, "kind": k} for u, k in resources.items()],
            # Các trường dưới chỉ dùng để kiểm tra quy tắc / lưu bảng nén page_sources, không lưu vào pages JSON
            "_text": text_all,
            "_main_text": text_main,
            "_html": resp.text or "",
            "_schema_raw": "\n".join(schema_raw).replace("\xa0", " ").replace("\\u00a0", " "),
            "_meta_text": " ".join(filter(None, [meta(name="description"), meta(property="og:description"),
                                                meta(property="og:title")])),
        }

    def _render_js(self, url):
        if self._js_renderer is None:
            self._js_renderer = js_renderer.JsRenderer(
                cfg=self.cfg,
                verify_ssl=self.verify,
                user_agent=self.session.headers.get("User-Agent", ""),
            )
        return self._js_renderer.render(url, timeout_s=self.timeout, wait_ms=self.js_wait_ms)

    def _close_js_renderer(self):
        if self._js_renderer is not None:
            try:
                self._js_renderer.close()
            finally:
                self._js_renderer = None

    # ------------------------------------------------------------------ Một trang
    def crawl_page(self, url, in_sitemap=False):
        r = self.fetch(url)
        rec = {
            "url": url,
            "path": self.path_of(url),
            "in_sitemap": in_sitemap,
            "status": r["status"],
            "loi_ket_noi": r["error"],
            "chuyen_huong": r["chain"],
            "final_url": r["final_url"],
            "ms": r["ms"],
            "content_type": "",
        }
        resp = r["resp"]
        if resp is not None:
            rec["content_type"] = resp.headers.get("Content-Type", "")
            if resp.status_code == 200 and "html" in rec["content_type"]:
                parse_resp = resp
                if self._use_js_now:
                    html_js, js_err = self._render_js(r["final_url"])
                    if html_js:
                        parse_resp = _RenderedResp(resp, html_js)
                        rec["da_render_js"] = True
                    elif js_err:
                        rec["js_loi"] = js_err
                rec.update(self.parse(r["final_url"], parse_resp))
        return rec

    def check_images(self, image_urls):
        out = {}
        total = len(image_urls)
        for i, u in enumerate(image_urls, 1):
            self.progress(i, total, f"Kiểm tra ảnh {i}/{total}")
            r = self.fetch(u, method="HEAD")
            resp = r["resp"]
            if resp is not None and resp.status_code == 405:
                r = self.fetch(u)
                resp = r["resp"]
            size = int(resp.headers.get("Content-Length", 0) or 0) if resp is not None else 0
            if resp is not None and resp.status_code == 200 and not size:
                # Cloudflare đôi khi không báo dung lượng khi hỏi HEAD → tải hẳn ảnh để đo
                full = self.fetch(u)
                if full["resp"] is not None and full["resp"].status_code == 200:
                    size = len(full["resp"].content)
            out[u] = {"status": r["status"], "bytes": size,
                      "type": resp.headers.get("Content-Type", "") if resp is not None else "",
                      "chuyen_huong": r["chain"], "final_url": r["final_url"]}
        return out

    def check_assets(self, kinds, label="tài nguyên"):
        """CSS/JS của site: mã trạng thái + dung lượng. kinds = {url: "css" | "js"}."""
        out = {}
        total = len(kinds)
        for i, (u, kind) in enumerate(sorted(kinds.items()), 1):
            self.progress(i, total, f"Kiểm tra {label} {i}/{total}")
            r = self.fetch(u, method="HEAD")
            resp = r["resp"]
            if resp is not None and resp.status_code == 405:
                r = self.fetch(u)
                resp = r["resp"]
            size = int(resp.headers.get("Content-Length", 0) or 0) if resp is not None else 0
            if resp is not None and resp.status_code == 200 and not size:
                full = self.fetch(u)
                if full["resp"] is not None and full["resp"].status_code == 200:
                    size = len(full["resp"].content)
            out[u] = {"status": r["status"], "bytes": size, "kind": kind,
                      "type": resp.headers.get("Content-Type", "") if resp is not None else ""}
        return out

    def check_external(self, urls):
        """Link ra ngoài: chỉ cần mã trạng thái cuối (mạng xã hội hay chặn bot → 403/429, không tính lỗi)."""
        out = {}
        total = len(urls)
        ext_timeout = (5, min(15, self.timeout))
        for i, u in enumerate(urls, 1):
            self.progress(i, total, f"Kiểm tra link ra ngoài {i}/{total}")
            r = self.fetch(u, timeout=ext_timeout)
            out[u] = {"status": r["status"], "final_url": r["final_url"], "loi": r["error"]}
        return out

    def check_links(self, urls):
        """Trạng thái của các link nội bộ chưa được quét (chế độ nhanh / kiểm 1 URL)."""
        out = {}
        total = len(urls)
        for i, u in enumerate(urls, 1):
            self.progress(i, total, f"Kiểm tra link {i}/{total}")
            r = self.fetch(u, method="HEAD")
            if r["resp"] is not None and r["resp"].status_code == 405:
                r = self.fetch(u)
            out[u] = {"status": r["status"], "chuyen_huong": r["chain"], "final_url": r["final_url"]}
        return out

    def fetch_text(self, path):
        r = self.fetch(self.full(path))
        if r["status"] == 200 and r["resp"] is not None:
            return r["resp"].text
        return None

    # ------------------------------------------------------------------ Toàn bộ
    def run(self, mode="full", urls=None, tuy_chon=None):
        """mode: full = cả site, nhanh = trang chính, url = danh sách URL truyền vào.
        tuy_chon: dict ghi đè tạm thời cho lượt quét này (kiem_tra_anh, kiem_tra_tai_nguyen, kiem_tra_link_ngoai,
                  tim_them_theo_link_noi_bo) mà không sửa file cau-hinh.yaml."""
        cfg = self.cfg
        q_opt = dict(cfg.get("quet") or {})
        if tuy_chon:
            for k_opt, v_opt in tuy_chon.items():
                if v_opt is not None:
                    q_opt[k_opt] = v_opt
        started = datetime.now()
        self._use_js_now = bool(q_opt.get("doc_js_chrome", self.doc_js_chrome))
        da_quet = {
            "anh": bool(q_opt.get("kiem_tra_anh", True)),
            "tai_nguyen": bool(mode in ("full", "nhanh") and q_opt.get("kiem_tra_tai_nguyen", True)),
            "link_ngoai": bool(mode == "full" and q_opt.get("kiem_tra_link_ngoai", True)),
            "tim_link_noi_bo": bool(mode == "full" and q_opt.get("tim_them_theo_link_noi_bo", True)),
            "doc_js_chrome": bool(self._use_js_now),
        }
        run = {"site": self.site_key, "base": self.base, "mode": mode,
               "started": started.isoformat(timespec="seconds"), "pages": {},
               "images": {}, "link_status": {}, "sitemap_urls": [], "sitemap_errors": [],
               "redirects": [], "llms_text": None, "robots_text": None, "resources": {}, "external_status": {},
               "da_quet": da_quet}

        if mode == "full":
            self.progress(0, 1, "Đọc robots.txt và sitemap…")
            run["robots_text"] = self.fetch_text("/robots.txt")
            sm_urls, sm_errors = self.read_sitemaps(robots_text=run["robots_text"])
            run["sitemap_urls"], run["sitemap_errors"] = sm_urls, sm_errors
            run["sitemap_sources"] = getattr(self, "sitemap_sources", {})
            queue = list(sm_urls)
            queue += [self.full(p) for p in cfg["trang_chinh"] + cfg["trang_co_y_noindex"]]
            discover = da_quet["tim_link_noi_bo"]
        elif mode == "nhanh":
            queue = [self.full(p) for p in cfg["trang_chinh"]]
            discover = False
        else:
            queue = list(urls or [])
            discover = False
        sitemap_set = set(run["sitemap_urls"])

        seen = set()
        queue = list(dict.fromkeys(queue))
        try:
            while queue and len(run["pages"]) < self.max_pages:
                url = queue.pop(0)
                if url in seen:
                    continue
                seen.add(url)
                total = len(seen) + len(queue)
                _js_tag = " [Chrome JS]" if self._use_js_now else ""
                self.progress(len(seen), total, f"Quét trang{_js_tag} {len(seen)}/{total}: {self.path_of(url)}")
                rec = self.crawl_page(url, in_sitemap=url in sitemap_set)
                run["pages"][url] = rec
                if rec["chuyen_huong"] and self.crawlable(rec["final_url"]) and rec["final_url"] not in seen:
                    if discover:
                        queue.append(rec["final_url"])
                if discover:
                    for link in rec.get("internal_links", []):
                        if self.crawlable(link) and link not in seen:
                            queue.append(link)
        finally:
            self._close_js_renderer()

        # Link nội bộ chưa quét → kiểm tra trạng thái
        linked = set()
        for rec in run["pages"].values():
            linked.update(rec.get("internal_links", []))
        unknown = sorted(u for u in linked if u not in run["pages"] and not urlparse(u).query
                         and not NON_HTML_EXT.search(urlparse(u).path)
                         and not any(urlparse(u).path.startswith(s) for s in self.skip_prefixes))
        if unknown:
            run["link_status"] = self.check_links(unknown)

        # Ảnh
        if da_quet["anh"]:
            imgs = sorted({i["src"] for rec in run["pages"].values() for i in rec.get("images", [])})
            run["images"] = self.check_images(imgs)

        # File CSS / JS của site (chỉ file trên tên miền đang quét)
        if da_quet["tai_nguyen"]:
            kinds = {}
            for rec in run["pages"].values():
                for x in rec.get("resources", []):
                    # bỏ /cdn-cgi/ (script Cloudflare trả 404 cho bot nhưng chạy trong trình duyệt).
                    # KHÔNG dùng bo_qua_duong_dan ở đây – danh sách đó có /wp-content (chứa CSS/JS của theme, plugin)
                    if self.is_internal(x["url"]) and not urlparse(x["url"]).path.startswith("/cdn-cgi/"):
                        kinds.setdefault(x["url"], x["kind"])
            run["resources"] = self.check_assets(kinds, "file CSS/JS")

        # Link ra ngoài
        if da_quet["link_ngoai"]:
            ext = sorted({e for rec in run["pages"].values() for e in rec.get("external_links", [])})
            run["external_status"] = self.check_external(ext)

        # Độ sâu nhấp chuột từ trang chủ
        if mode == "full":
            from .cau_truc import click_depth
            tach_luong = bool(cfg.get("tach_luong_vi_en", False))
            for u, d in click_depth(run["pages"], self.base, tach_luong=tach_luong).items():
                run["pages"][u]["do_sau"] = d

        # URL cũ phải 301
        if mode in ("full", "nhanh"):
            for item in cfg["chuyen_huong_bat_buoc"]:
                r = self.fetch(self.full(item["tu"]))
                run["redirects"].append({
                    "tu": item["tu"], "den_mong_doi": item["den"],
                    "status_dau": r["chain"][0]["status"] if r["chain"] else r["status"],
                    "den_thuc_te": self.path_of(r["final_url"]), "status_cuoi": r["status"],
                    "so_buoc": len(r["chain"]),
                })
            self.progress(1, 1, "Đọc robots.txt và llms.txt…")
            if run["robots_text"] is None and mode != "full":
                run["robots_text"] = self.fetch_text("/robots.txt")
            run["llms_text"] = self.fetch_text("/llms.txt")

        run["finished"] = datetime.now().isoformat(timespec="seconds")
        return run


def _collect_types(data):
    out = []
    if isinstance(data, dict):
        t = data.get("@type")
        if isinstance(t, str):
            out.append(t)
        elif isinstance(t, list):
            out.extend(x for x in t if isinstance(x, str))
        for v in data.values():
            out.extend(_collect_types(v))
    elif isinstance(data, list):
        for v in data:
            out.extend(_collect_types(v))
    return out
