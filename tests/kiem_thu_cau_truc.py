"""Kiểm thử cấu trúc site (độ sâu, gần trùng, CSS/JS, link ngoài, http, H1 trùng, robots) bằng dữ liệu giả lập."""
import os
import sys
from pathlib import Path

os.environ.setdefault("SEO_CONFIG", str(Path(__file__).resolve().parent / "cau-hinh-mau-kiem-thu.yaml"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from seo.cau_truc import branch_of, click_depth, near_duplicates, structure_checks, tree_rows  # noqa: E402
from seo.config import load_config  # noqa: E402

B = "https://example.com"
cfg = load_config()
failures = 0


def expect(cond, label):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + label)
    failures += 0 if cond else 1


NAV = " ".join(f"menu{i} chân trang liên hệ acme cloud suite bảng giá blog" for i in range(30))   # khối lặp mọi trang
LOREM = "doanh nghiệp thương mại cần quản lý kho hàng tự động đối soát đơn hàng báo cáo doanh thu thời gian thực"


def text(seed, n=200):
    words = (LOREM + " " + seed).split()
    return NAV + " " + " ".join(f"{words[i % len(words)]}{seed}{i // len(words)}" for i in range(n))


def page(path, links=(), **kw):
    rec = {"url": B + path, "path": path, "status": 200, "chuyen_huong": [], "final_url": B + path, "title": "t",
           "noindex": False, "in_sitemap": True, "h1": [f"H1 {path}"], "internal_links": [B + x for x in links],
           "external_links": [], "images": [], "resources": [], "_main_text": text(path.replace("/", "x")),
           "link_tro_toi": 1}
    rec.update(kw)
    return rec


same = text("giongnhau")
pages = {B + p["path"]: p for p in [
    page("/", ["/blog/", "/san-pham/"], resources=[{"url": B + "/wp-content/a.css", "kind": "css"},
                                                    {"url": B + "/wp-content/mat.js", "kind": "js"},
                                                    {"url": "http://example.com/old.js", "kind": "js"}],
         external_links=["https://chet.example/", "https://www.facebook.com/acmecorp", "https://site.vn/xoa"]),
    page("/blog/", ["/blog/a/"]),
    page("/blog/a/", ["/blog/b/"], _main_text=same, h1=["Quản lý kho hàng"]),
    page("/blog/b/", ["/blog/c/"], _main_text=same + " thêm vài chữ", h1=["Quản lý kho hàng"]),
    page("/blog/c/", ["/blog/d/"]),
    page("/blog/d/", []),
    page("/san-pham/", []),
    page("/bang-gia/", [], link_tro_toi=2),          # có link tới nhưng không đi từ trang chủ tới được
    page("/en/blog/x/", [], _main_text=same),        # giống bài VI nhưng khác ngôn ngữ → không tính
]}
d = click_depth(pages, B)
expect(d[B + "/"] == 0 and d[B + "/blog/a/"] == 2 and d[B + "/blog/d/"] == 5 and d[B + "/bang-gia/"] is None,
       "độ sâu nhấp chuột từ trang chủ (không tới được → None)")
for u, v in d.items():
    pages[u]["do_sau"] = v
dups = near_duplicates(pages, 0.6)
expect([(a, b) for a, b, _ in dups] == [(B + "/blog/a/", B + "/blog/b/")], "phát hiện 2 bài gần trùng, bỏ qua bài khác ngôn ngữ")
expect(not near_duplicates({u: p for u, p in pages.items() if u not in (B + "/blog/a/", B + "/blog/b/")}, 0.6),
       "menu / chân trang lặp ở mọi trang không làm các trang bị coi là trùng")

run = {"base": B, "mode": "full", "pages": pages, "sitemap_urls": [B + "/blog/", B + "/private/x/"],
       "resources": {B + "/wp-content/a.css": {"status": 200, "bytes": 400 * 1024, "kind": "css"},
                     B + "/wp-content/mat.js": {"status": 404, "bytes": 0, "kind": "js"}},
       "external_status": {"https://chet.example/": {"status": 0, "loi": "NameResolutionError: Failed to resolve"},
                           "https://www.facebook.com/acmecorp": {"status": 403, "loi": None},
                           "https://site.vn/xoa": {"status": 404, "loi": None}},
       "robots_text": "User-agent: *\nDisallow: /wp-content/\nDisallow: /private/\nSitemap: x"}
issues = []
structure_checks(run, cfg, lambda url, muc, nhom, ma, mo_ta, chi_tiet="": issues.append(
    {"url": url.replace(B, "") or "/", "muc_do": muc, "ma": ma, "mo_ta": mo_ta}))
got = {(i["url"], i["ma"]): i["muc_do"] for i in issues}
expect(got.get(("/", "tai-nguyen-loi")) == "loi", "file JS 404 → lỗi")
expect(got.get(("/", "tai-nguyen-nang")) == "thong_tin", "file CSS 400 KB → ghi nhận")
expect(got.get(("/", "noi-dung-http")) == "canh_bao", "file còn tải qua http:// → cảnh báo")
ext = [i["mo_ta"] for i in issues if i["ma"] == "link-ngoai-gay"]
expect(len(ext) == 2, "link ngoài: tên miền chết + 404 → lỗi; Facebook 403 (chặn bot) không báo")
expect(got.get(("/blog/d/", "trang-qua-sau")) == "thong_tin" and ("/blog/c/", "trang-qua-sau") in got
       and ("/blog/b/", "trang-qua-sau") not in got, "trang cách trang chủ 4–5 lần nhấp → ghi nhận, 3 lần thì không")
expect(("/bang-gia/", "khong-toi-tu-trang-chu") in got, "trang có link tới nhưng không đi từ trang chủ tới được")
expect(("/blog/a/", "h1-trung") in got and ("/blog/b/", "h1-trung") in got, "H1 trùng")
expect(("/blog/a/", "noi-dung-gan-trung") in got and ("/blog/b/", "noi-dung-gan-trung") in got, "nội dung gần trùng")
expect(got.get(("/robots.txt", "robots-chan-tai-nguyen")) == "canh_bao", "robots.txt chặn CSS/JS → cảnh báo")
expect(got.get(("/robots.txt", "robots-chan-sitemap")) == "loi", "robots.txt chặn URL trong sitemap → lỗi")
expect(branch_of("/blog/a/") == "/blog/…" and branch_of("/bang-gia/") == "/ (trang cấp 1)"
       and branch_of("/en/blog/x/") == "/en/blog/…" and branch_of("/en/pricing/") == "/en/ (trang cấp 1)"
       and branch_of("/") == "/ (trang cấp 1)", "gom nhánh thư mục")
rows = {r["Nhánh"]: r for r in tree_rows(run)}
expect(rows["/blog/…"]["Số URL"] == 4 and rows["/blog/…"]["Sâu nhất"] == 5, "bảng cây cấu trúc")

print("VI ↔ EN:")
from seo.vi_en import pairs, vi_en_checks  # noqa: E402


def vp(path, **kw):
    rec = {"url": B + path, "path": path, "status": 200, "chuyen_huong": [], "title": "t", "noindex": False,
           "so_tu": 1000, "h2_count": 5, "images": [], "schema_types": ["WebPage", "Organization"], "hreflang": {}}
    rec.update(kw)
    return rec


vrun = {"base": B, "pages": {B + r["path"]: r for r in [
    vp("/san-pham/x/", hreflang={"vi": B + "/san-pham/x/", "en": B + "/en/products/x/"}),
    vp("/en/products/x/", so_tu=400, schema_types=["WebPage"]),              # EN ngắn 40% + thiếu Organization
    vp("/bang-gia/"), vp("/en/pricing/", noindex=True),                      # ghép theo bảng, EN noindex
    vp("/blog/bai-viet/"),                                                   # bài blog chưa có EN → ghi nhận
    vp("/ve-chung-toi/x/"),                                                  # trang thường chưa có EN → cảnh báo
    vp("/blog/"), vp("/en/blog/", so_tu=50),                                 # trang danh sách: không so độ dài
    vp("/en/only/"),                                                         # EN chưa có VI
]}}
cp, vi_only, en_only = pairs(vrun, cfg)
expect({(x["vi"], x["en"], x["nguon"]) for x in cp} >= {("/san-pham/x/", "/en/products/x/", "hreflang"),
                                                         ("/bang-gia/", "/en/pricing/", "bảng đường dẫn")},
       "ghép cặp theo hreflang và theo bảng đường dẫn")
expect(vi_only == ["/blog/bai-viet/", "/ve-chung-toi/x/"] and en_only == ["/en/only/"], "trang chỉ có VI / chỉ có EN")
vi = []
vi_en_checks(vrun, cfg, lambda u, m_, n_, c_, mo, ct="": vi.append((u, c_, m_)))
vs = {(u, c): m_ for u, c, m_ in vi}
expect(vs.get(("/en/products/x/", "vien-en-ngan")) == "canh_bao", "bản EN ngắn hơn 60% → cảnh báo")
expect(("/en/blog/", "vien-en-ngan") not in vs, "trang danh sách blog không so độ dài")
expect(vs.get(("/en/pricing/", "vien-noindex-lech")) == "canh_bao", "một bản index, bản kia noindex")
expect(vs.get(("/en/products/x/", "vien-schema-lech")) == "thong_tin", "schema 2 bản khác nhau")
expect(vs.get(("/blog/bai-viet/", "vien-thieu-en")) == "thong_tin" and vs.get(("/ve-chung-toi/x/", "vien-thieu-en")) == "canh_bao",
       "thiếu bản EN: bài blog = ghi nhận, trang thường = cảnh báo")
expect(vs.get(("/en/only/", "vien-thieu-vi")) == "thong_tin", "trang EN chưa có bản VI")

print("GEO hằng tháng:")
from seo.geo import merge_plan  # noqa: E402

tool = {"metrics": {"gscClicks": 38, "aiVisits": 0, "geoScore": 90},
        "items": {"ga4": {"s": "done", "note": "x"}, "schema": {"s": "done", "note": "y"}, "llms": {"s": "part", "note": "z"},
                  "moi": {"s": "done", "note": "w"}}}
doc = {"metrics": {"gscClicks": "", "aiVisits": None, "geoScore": 88},
       "items": {"ga4": {"s": "todo", "note": ""}, "schema": {"s": "done", "note": "18/18"}, "llms": {"s": "done", "note": "ok"}}}
fill, ask = merge_plan(doc, tool)
expect(fill["metrics"] == {"gscClicks": 38, "aiVisits": 0}, "chỉ điền ô số liệu còn trống")
expect(set(fill["items"]) == {"ga4", "moi"}, "chỉ điền việc còn 'todo' chưa ghi chú / việc chưa có")
expect(len(ask) == 2 and any("geoScore" in a for a in ask) and any("llms" in a for a in ask),
       "ô đã có giá trị khác (geoScore 88 ≠ 90, llms done ≠ part) → phải hỏi, không ghi đè")

if __name__ == "__main__":
    print(f"\n{'TẤT CẢ ĐẠT' if not failures else f'{failures} MỤC KHÔNG ĐẠT'}")
    sys.exit(1 if failures else 0)
