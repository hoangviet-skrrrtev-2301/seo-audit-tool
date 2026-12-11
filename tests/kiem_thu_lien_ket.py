"""Kiểm thử mô hình liên kết nội bộ: vị trí link trong HTML, đồ thị, PageRank, trang mồ côi / cụt. Không gọi mạng."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from bs4 import BeautifulSoup  # noqa: E402

from seo import lien_ket as lk  # noqa: E402
from seo.crawler import _link_zone  # noqa: E402

B = "https://example.com"
failures = 0


def expect(cond, label):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + label)
    failures += 0 if cond else 1


print("Vị trí link trong HTML:")
html = """<html><body>
<header class="is-header"><nav><a id="m1" href="/san-pham/">SP</a></nav><nav class="lang-switcher"><a id="m2" href="/en/">EN</a></nav></header>
<nav class="rank-math-breadcrumb"><a id="m3" href="/blog/">Blog</a></nav>
<main><article><header class="entry-header"><a id="c0" href="/blog/">Blog</a></header>
<p>Đọc <a id="c1" href="/bang-gia/">bảng giá</a></p>
<nav class="toc-nav"><a id="p1" href="/blog/b/">Mục lục</a></nav>
<section class="author-box"><a id="p3" href="/ve-chung-toi/">Tác giả</a></section></article>
<aside><a id="p2" href="/blog/c/">Bài liên quan</a></aside></main>
<footer class="site-footer"><a id="m4" href="/lien-he/">Liên hệ</a></footer>
<div class="fab"><a id="m5" href="/lien-he/">Liên hệ nổi</a></div></body></html>"""
soup = BeautifulSoup(html, "lxml")
z = {a["id"]: _link_zone(a) for a in soup.find_all("a")}
expect(z["m1"] == z["m2"] == z["m3"] == z["m4"] == z["m5"] == "menu",
       "menu đầu trang, nút ngôn ngữ, breadcrumb, chân trang, nút nổi ngoài main/footer → menu")
expect(z["c0"] == "noi_dung" and z["c1"] == "noi_dung", "link trong bài (kể cả header của bài) → nội dung")
expect(z["p1"] == z["p2"] == z["p3"] == "phu", "mục lục, khung bên, hộp tác giả (author-box) → khối phụ")

soup_no_main = BeautifulSoup(
    '<html><body><header><a id="nm1" href="/">Home</a></header>'
    '<div class="post-body"><p><a id="nc1" href="/bang-gia/">Bảng giá</a></p></div>'
    '<footer><a id="nm2" href="/lien-he/">Liên hệ</a></footer></body></html>',
    "lxml",
)
zn = {a["id"]: _link_zone(a) for a in soup_no_main.find_all("a")}
expect(zn["nc1"] == "noi_dung" and zn["nm1"] == zn["nm2"] == "menu",
       "trang không dùng thẻ <main>/<article> vẫn nhận diện link bài viết là nội dung")


def pg(path, links, zones=None, **kw):
    rec = {"url": B + path, "path": path, "status": 200, "chuyen_huong": [], "title": "t", "noindex": False,
           "internal_links": [B + x for x in links]}
    if zones is not None:
        rec["link_vi_tri"] = {B + x: zones.get(x, "noi_dung") for x in links}
    rec.update(kw)
    return rec


print("Đồ thị + chỉ số:")
M = {"/": "menu", "/bang-gia/": "menu", "/lien-he/": "menu"}
pages = {p["url"]: p for p in [
    pg("/", ["/", "/bang-gia/", "/lien-he/", "/blog/a/", "/cu/"], dict(M, **{"/blog/a/": "noi_dung", "/cu/": "noi_dung"})),
    pg("/bang-gia/", ["/", "/bang-gia/", "/lien-he/"], M),
    pg("/lien-he/", ["/", "/bang-gia/", "/lien-he/"], M),
    pg("/blog/a/", ["/", "/bang-gia/", "/lien-he/", "/blog/b/"], dict(M, **{"/blog/b/": "phu"})),
    pg("/blog/b/", ["/", "/bang-gia/", "/lien-he/", "/blog/a/", "/bang-gia/"], M),
    pg("/cu/", [], status=301, chuyen_huong=[{"url": B + "/cu/"}], final_url=B + "/blog/b/"),
    pg("/an/", ["/"], {}, noindex=True),
]}
run = {"base": B, "pages": pages}
nodes, edges, est = lk.graph(run)
E = {(s.replace(B, ""), t.replace(B, "")): z for s, t, z in edges}
expect(not est and "/cu/" not in {u.replace(B, "") for u in nodes}, "trang chuyển hướng không là một nút")
expect(E.get(("/", "/blog/b/")) == "noi_dung", "link tới URL cũ (301) được tính cho trang đích")
expect(("/", "/") not in E, "bỏ link tự trỏ về chính trang")
expect(E.get(("/blog/b/", "/bang-gia/")) == "menu", "link trùng: lấy vị trí quan trọng nhất (ở đây chỉ có menu)")
rows, _ = lk.metrics(run)
R = {r["path"]: r for r in rows}
expect(R["/bang-gia/"]["mo_coi"] and R["/lien-he/"]["mo_coi"], "chỉ có link menu trỏ tới → trang mồ côi")
expect(not R["/"]["mo_coi"], "trang chủ không bị coi là mồ côi")
expect(not R["/blog/b/"]["mo_coi"] and R["/blog/b/"]["vao_phu"] == 1, "có link khối phụ trỏ tới → không mồ côi")
expect(R["/bang-gia/"]["trang_cut"] and not R["/blog/a/"]["trang_cut"], "không link ra trong nội dung → trang cụt")
expect(not R["/an/"]["mo_coi"] and not R["/an/"]["trang_cut"], "trang noindex không báo mồ côi / cụt")
expect(max(r["suc_manh"] for r in rows) == 100, "sức mạnh nội bộ: trang mạnh nhất = 100")
pr_eq = lk.pagerank(nodes, edges, weights={"noi_dung": 1, "phu": 1, "menu": 1})
expect(R["/blog/b/"]["suc_manh"] > 0 and pr_eq, "PageRank chạy được cả khi mọi link nặng như nhau")

old = {u: {k: v for k, v in p.items() if k != "link_vi_tri"} for u, p in pages.items()}
_, _, est2 = lk.graph({"base": B, "pages": old})
expect(est2, "bản quét cũ chưa có vị trí link → báo đang ước lượng")
html_map = lk.graph_html(run, rows, {"noi_dung"}, clusters=[
    {"ten": "Cụm HDR", "pillars": ["/blog/a/"], "categories": [], "clusters": ["/blog/b/"]}
], layout="depth")
expect("vis-network@9.1.9" in html_map and '"/blog/b/"' not in html_map.split("const D")[0], "tạo được HTML bản đồ")
expect('"Cụm HDR"' in html_map and '"cluster_role": "pillar"' in html_map, "bản đồ gắn đúng Cụm chủ đề và vai trò Pillar")
expect('"layout": "depth"' in html_map and "Theo tầng độ sâu" in html_map and "Gom theo cụm" in html_map, "bản đồ đủ 3 chế độ bố cục")
expect("search-in" in html_map and "btn-png" in html_map and "btn-fs" in html_map and "panel-list" in html_map,
       "bản đồ có tìm kiếm URL, tải PNG, toàn màn hình và thẻ chi tiết link vào/ra")
expect("important" in html_map and "refreshLabels" in html_map, "bản đồ có ẩn/hiện nhãn thông minh theo mức zoom")

if __name__ == "__main__":
    print(f"\n{'TẤT CẢ ĐẠT' if not failures else f'{failures} MỤC KHÔNG ĐẠT'}")
    sys.exit(1 if failures else 0)
