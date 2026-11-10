"""Kiểm thử bộ kiểm tra + so sánh bằng dữ liệu giả lập có lỗi cố ý.

Chạy:  .venv\\Scripts\\python tests\\kiem_thu.py
"""
import copy
import os
import sys
from pathlib import Path

os.environ.setdefault("SEO_CONFIG", str(Path(__file__).resolve().parent / "cau-hinh-mau-kiem-thu.yaml"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from seo.checks import robots_allows, run_checks  # noqa: E402
from seo.config import load_config  # noqa: E402
from seo.cwv import cwv_issues, fmt, rate, worst_rating  # noqa: E402
from seo.diff import compare  # noqa: E402
from seo.schema_check import validate as validate_schema  # noqa: E402

B = "https://hdrmerge.com"


def page(path, **kw):
    rec = {
        "url": B + path, "path": path, "in_sitemap": True, "status": 200, "loi_ket_noi": None,
        "chuyen_huong": [], "final_url": B + path, "ms": 300, "content_type": "text/html",
        "title": "Trang thử nghiệm HDR Merge Tools – tiêu đề chuẩn", "meta_description": "m" * 120,
        "robots": "index, follow", "x_robots_tag": "", "noindex": False, "canonical": B + path,
        "hreflang": {}, "html_lang": "en-US" if path.startswith("/en/") else "vi", "h1": ["Tiêu đề"],
        "h2_count": 3, "so_tu": 800, "og_title": "t", "og_description": "d", "og_image": B + "/og.jpg",
        "schema_types": ["WebPage"], "schema_errors": [], "images": [], "internal_links": [B + "/"],
        "external_links": [], "_text": "Nội dung bình thường", "_schema_raw": "{}", "_meta_text": "",
    }
    rec.update(kw)
    return rec


def make_run(pages, **kw):
    run = {"site": "live", "base": B, "mode": "full", "started": "2026-11-05T10:00:00",
           "finished": "2026-11-05T10:05:00", "pages": {p["url"]: p for p in pages}, "images": {},
           "link_status": {}, "sitemap_urls": [p["url"] for p in pages if p["in_sitemap"]],
           "sitemap_errors": [], "redirects": [], "llms_text": "ok", "robots_text": "User-agent: *\nSitemap: x"}
    run.update(kw)
    return run


failures = 0


def expect(cond, label):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + label)
    failures += 0 if cond else 1


cfg = load_config()
codes = lambda issues: {(i["url"], i["ma"]) for i in issues}

print("Bộ kiểm tra:")
pages = [
    page("/", internal_links=[B + "/blog/a/", B + "/san-pham/sua-anh-ai/", B + "/khong-ton-tai/"]),
    page("/blog/a/", _text="HDR Merge Tools có 4 chế độ, gồm Merge HDR Brackets", h1=[]),
    page("/bang-gia/", noindex=True, robots="noindex"),
    page("/lp-color-mode/", in_sitemap=False),  # cố ý noindex nhưng lại index
    page("/en/pricing/", _schema_raw='{"description":"a million billion editing operations"}',
         hreflang={"en": B + "/en/pricing/", "vi": B + "/bang-gia/"}),
    page("/mo-coi/", internal_links=[]),
]
run = make_run(pages, link_status={
    B + "/san-pham/sua-anh-ai/": {"status": 301, "chuyen_huong": [{"url": B + "/san-pham/sua-anh-ai/", "status": 301}],
                                  "final_url": B + "/san-pham/thay-troi-hang-loat/"},
    B + "/khong-ton-tai/": {"status": 404, "chuyen_huong": [], "final_url": B + "/khong-ton-tai/"},
}, redirects=[{"tu": "/san-pham/ghep-anh-hdr/", "den_mong_doi": "/san-pham/hdr-ket-hop-chinh-mau/",
               "status_dau": 302, "den_thuc_te": "/san-pham/hdr-ket-hop-chinh-mau/", "status_cuoi": 200, "so_buoc": 1}],
    llms_text="It has 4 modes and Merge HDR Brackets")
got = codes(run_checks(run, cfg))
issues = run_checks(make_run(copy.deepcopy(pages), **{k: run[k] for k in ("link_status", "redirects", "llms_text")}), cfg)
rules = [i for i in issues if i["ma"] == "quy-tac"]
expect(("/", "link-gay") in got, "link nội bộ gãy 404")
expect(("/", "link-qua-chuyen-huong") in got, "link còn trỏ URL cũ (qua 301)")
expect(("/blog/a/", "thieu-h1") in got, "thiếu H1")
expect(("/bang-gia/", "noindex-trong-sitemap") in got, "noindex nhưng nằm trong sitemap")
expect(("/lp-color-mode/", "mo-index-ngoai-y-muon") in got, "trang cố ý noindex lại cho index")
expect(("/mo-coi/", "mo-coi") in got, "trang mồ côi")
expect(("/san-pham/ghep-anh-hdr/", "301-sai-ma") in got, "URL cũ trả 302 thay vì 301")
expect(("/en/pricing/", "hreflang-mot-chieu") in got, "hreflang một chiều (EN → VI không trỏ lại)")
expect(any("Merge HDR Brackets" in i["mo_ta"] and i["url"] == "/blog/a/" for i in rules), "quy tắc: Merge HDR Brackets")
expect(any("4 Mode" in i["mo_ta"] and i["url"] == "/blog/a/" for i in rules), "quy tắc: \"4 chế độ\"")
expect(any("triệu tỷ" in i["mo_ta"] and i["url"] == "/en/pricing/" and "[schema]" in i["mo_ta"] for i in rules),
       "quy tắc: \"a million billion\" trong schema")
expect(any(i["url"] == "/llms.txt" for i in rules), "quy tắc áp dụng cho llms.txt")
expect(not any(i["url"] == "/" and i["ma"] == "quy-tac" for i in rules), "không báo nhầm trang sạch")

print("robots.txt:")
rt = "User-agent: *\nAllow: /$\nDisallow: /wp-admin/\nAllow: /wp-admin/admin-ajax.php\nDisallow: /*?s=\nDisallow: /an/"
expect(robots_allows(rt, "/"), "cho phép /")
expect(not robots_allows(rt, "/wp-admin/x"), "chặn /wp-admin/")
expect(robots_allows(rt, "/wp-admin/admin-ajax.php"), "quy tắc dài hơn thắng (Allow admin-ajax)")
expect(not robots_allows(rt, "/blog/?s=abc"), "wildcard /*?s=")
expect(not robots_allows(rt, "/an/trang/"), "chặn /an/")

print("So sánh 2 lần quét:")
old = make_run([page("/"), page("/a/"), page("/b/"), page("/lp-color-mode/", noindex=True, in_sitemap=False)])
new = copy.deepcopy(old)
new["pages"][B + "/a/"].update(noindex=True, title="Title mới hoàn toàn khác")
new["pages"][B + "/b/"].update(status=404)
new["pages"][B + "/"].update(canonical=B + "/khac/")
new["pages"][B + "/lp-color-mode/"].update(noindex=False)
new["pages"][B + "/moi/"] = page("/moi/")
for r in (old, new):
    r["issues"], r["meta"] = [], {}
changes, _, _ = compare(old, new, noindex_list={"/lp-color-mode/"})
ch = {(c["url"], c["loai"], c["muc_do"]) for c in changes}
expect(("/a/", "Trang chuyển sang NOINDEX", "nghiem_trong") in ch, "phát hiện chuyển sang noindex")
expect(("/a/", "Title thay đổi", "can_xem") in ch, "phát hiện đổi title")
expect(("/b/", "Mã trạng thái thay đổi", "nghiem_trong") in ch, "phát hiện trang thành 404")
expect(("/", "Canonical thay đổi", "nghiem_trong") in ch, "phát hiện đổi canonical")
expect(("/lp-color-mode/", "Trang được mở INDEX", "nghiem_trong") in ch, "trang cố ý noindex bị mở index")
expect(("/moi/", "URL mới xuất hiện", "thong_tin") in ch, "URL mới")

print("Schema:")
good_graph = {"@context": "https://schema.org", "@graph": [
    {"@type": "Organization", "@id": B + "/#organization", "name": "HDR Merge", "url": B + "/",
     "logo": {"@type": "ImageObject", "url": B + "/logo.png"}, "sameAs": ["https://facebook.com/x"],
     "contactPoint": {"@type": "ContactPoint", "contactType": "sales", "telephone": "+84"}},
    {"@type": "WebPage", "@id": B + "/bang-gia/#webpage", "name": "Bảng giá", "url": B + "/bang-gia/",
     "inLanguage": "vi", "dateModified": "2026-11-05T10:00:00+07:00", "isPartOf": {"@id": B + "/#organization"}},
    {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": "1", "item": {"@id": B + "/", "name": "Trang chủ"}},
        {"@type": "ListItem", "position": "2", "item": {"@id": B + "/bang-gia/", "name": "Bảng giá"}}]},
    {"@type": "SoftwareApplication", "name": "HDR Merge Tools", "applicationCategory": "x", "operatingSystem": "Web",
     "offers": {"@type": "AggregateOffer", "lowPrice": "100000", "highPrice": "24000000", "offerCount": "4",
                "priceCurrency": "VND"}},
]}
vrec = {"path": "/bang-gia/"}
expect(validate_schema([good_graph], vrec, cfg) == [], "schema chuẩn (giống Rank Math) không báo gì")
bad_graph = copy.deepcopy(good_graph)
g = bad_graph["@graph"]
g[0]["name"] = "HDR Merge Company"
g[1]["name"] = "Bảng giá &amp; quota"
g[1]["dateModified"] = "05/11/2026"
g[1]["isPartOf"] = {"@id": B + "/#khong-co"}
g[1]["inLanguage"] = "en-US"
g[2]["itemListElement"][0]["item"] = {"@id": B + "/"}
del g[3]["offers"]
codes_s = {c[1] for c in validate_schema([bad_graph], vrec, cfg)}
expect("schema-ten-thuong-hieu" in codes_s, "tên Organization khác \"HDR Merge\"")
expect("schema-ky-tu-html" in codes_s, "ký tự &amp; trong schema")
expect("schema-ngay-sai" in codes_s, "ngày không đúng ISO")
expect("schema-id-treo" in codes_s, "tham chiếu @id không tồn tại")
expect("schema-ngon-ngu" in codes_s, "inLanguage en trên trang tiếng Việt")
expect("schema-breadcrumb" in codes_s, "breadcrumb thiếu name")
expect("schema-thieu-bat-buoc" in codes_s, "SoftwareApplication thiếu offers")

print("CWV:")
expect(rate("lcp", 2400) == "tot" and rate("lcp", 3000) == "can_cai_thien" and rate("lcp", 4100) == "kem", "ngưỡng LCP")
expect(rate("cls", 0.05) == "tot" and rate("cls", 0.3) == "kem", "ngưỡng CLS")
expect(rate("score", 95) == "tot" and rate("score", 70) == "can_cai_thien" and rate("score", 40) == "kem", "ngưỡng điểm")
expect(fmt("lcp", 2144.6) == "2.14 s" and fmt("cls", 0) == "0.000" and fmt("tbt", 120) == "120 ms", "định dạng số")
r1 = {"source": "lighthouse", "results": [{"path": "/", "thiet_bi": "mobile", "score": 95, "lcp": 2000, "cls": 0, "tbt": 0}]}
r2 = {"source": "lighthouse", "results": [{"path": "/", "thiet_bi": "mobile", "score": 70, "lcp": 4500, "cls": 0.3, "tbt": 100}]}
ci = {i["ma"] for i in cwv_issues(r2, r1)}
expect({"cwv-score", "cwv-lcp", "cwv-cls", "cwv-tut-diem", "cwv-tut-lcp"} <= ci, "báo chỉ số kém + tụt so với lần trước")
expect(cwv_issues(r1, None) == [], "chỉ số tốt thì không báo")
expect(worst_rating({"score": 82, "lcp": 2000, "cls": 0.33, "tbt": 0}) == "kem",
       "xếp loại trang theo chỉ số tệ nhất (điểm 82 nhưng CLS kém → Kém)")

print("Lịch tự động:")
from datetime import date  # noqa: E402

from seo.tu_dong import due_jobs  # noqa: E402

mon, tue, wed = date(2026, 11, 9), date(2026, 11, 10), date(2026, 11, 11)
expect(due_jobs(mon, {}) == ["quet", "url_moi", "dong_bo", "google", "index", "thang", "cwv_all"],
       "lần đầu: chạy đủ mọi việc (đo toàn bộ thay cho đo trang chính)")
done = {"tuan": "2026-W46", "thang": "2026-10", "cwv_thang": "2026-11"}
expect(due_jobs(tue, done) == ["quet", "url_moi", "dong_bo"], "đã chạy việc tuần + báo cáo tháng → hôm sau chỉ quét + đồng bộ")
expect(due_jobs(wed, {"tuan": "2026-W45", "thang": "2026-10", "cwv_thang": "2026-11"}) ==
       ["quet", "url_moi", "dong_bo", "google", "index", "cwv"],
       "thứ Hai tắt máy → thứ Tư vẫn chạy bù việc tuần")
expect("thang" not in due_jobs(date(2026, 12, 2), {"tuan": "2026-W49", "thang": "2026-10"}),
       "ngày 1–2 chưa làm báo cáo tháng (chờ Search Console đủ dữ liệu)")
expect("thang" in due_jobs(date(2026, 12, 5), {"tuan": "2026-W49", "thang": "2026-10"}), "ngày 3 trở đi: báo cáo tháng 11")
expect("thang" in due_jobs(date(2027, 1, 3), {"tuan": "2026-W53", "thang": "2026-11"})
       and "google" in due_jobs(date(2027, 1, 4), {"tuan": "2026-W53"}), "qua năm mới: tháng 12 + tuần mới")
expect("cwv_all" in due_jobs(date(2026, 12, 1), {"tuan": "2026-W49", "cwv_thang": "2026-11"})
       and "cwv_all" not in due_jobs(date(2026, 12, 2), {"tuan": "2026-W49", "cwv_thang": "2026-12"}),
       "đo tốc độ toàn bộ: lần chạy đầu tiên mỗi tháng")

print("Quản lý Đa dự án (nhiều Website):")
import shutil, tempfile
from seo import du_an as da
_tmp_da = Path(tempfile.mkdtemp(prefix="seo-duan-"))
_old_rd, _old_pf, _old_pd = da.ROOT_DATA_DIR, da.PROJECTS_FILE, da.PROJECTS_DIR
_old_env_cfg = os.environ.pop("SEO_CONFIG", None)
try:
    da.ROOT_DATA_DIR = _tmp_da
    da.PROJECTS_FILE = _tmp_da / "du-an.json"
    da.PROJECTS_DIR = _tmp_da / "du-an"
    expect(da.chua_co_website() is True, "mới tải về chưa có website nào → chua_co_website() = True")
    p1, e1 = da.tao_moi("Dự án A", "https://du-an-a.com", gsc_site_url="sc-domain:du-an-a.com",
                        ga4_property_id="111222", trang_chinh=["/", "/bang-gia/"])
    expect(not e1 and p1["ma"] == "du-an-a-com" and da.chua_co_website() is False, "tạo dự án A thành công")
    p2, e2 = da.tao_moi("Dự án B", "du-an-b.vn", ga4_property_id="333444")
    expect(not e2 and len(da.danh_sach()) == 2 and da.dang_chon()["ma"] == p2["ma"], "tạo thêm dự án B & tự chuyển sang B")
    da.kich_hoat(p1["ma"])
    expect(da.dang_chon()["ma"] == p1["ma"] and load_config()["sites"]["live"]["base"] == "https://du-an-a.com",
           "chuyển qua lại giữa nhiều website (mỗi website có cấu hình và DB riêng)")
    da.xoa(p2["ma"], xoa_du_lieu=True)
    expect(len(da.danh_sach()) == 1, "xoá dự án không ảnh hưởng dự án còn lại")
finally:
    da.ROOT_DATA_DIR, da.PROJECTS_FILE, da.PROJECTS_DIR = _old_rd, _old_pf, _old_pd
    if _old_env_cfg:
        os.environ["SEO_CONFIG"] = _old_env_cfg
    shutil.rmtree(_tmp_da, ignore_errors=True)

import subprocess  # noqa: E402

failures += subprocess.run([sys.executable, str(Path(__file__).with_name("kiem_thu_google.py"))]).returncode
failures += subprocess.run([sys.executable, str(Path(__file__).with_name("kiem_thu_dong_bo.py"))]).returncode
failures += subprocess.run([sys.executable, str(Path(__file__).with_name("kiem_thu_cau_truc.py"))]).returncode
failures += subprocess.run([sys.executable, str(Path(__file__).with_name("kiem_thu_url_moi.py"))]).returncode
failures += subprocess.run([sys.executable, str(Path(__file__).with_name("kiem_thu_lien_ket.py"))]).returncode
failures += subprocess.run([sys.executable, str(Path(__file__).with_name("kiem_thu_van_de.py"))]).returncode
failures += subprocess.run([sys.executable, str(Path(__file__).with_name("kiem_thu_theo_doi.py"))]).returncode
failures += subprocess.run([sys.executable, str(Path(__file__).with_name("kiem_thu_chuyen_sau.py"))]).returncode
failures += subprocess.run([sys.executable, str(Path(__file__).with_name("kiem_thu_cai_dat.py"))]).returncode
failures += subprocess.run([sys.executable, str(Path(__file__).with_name("kiem_thu_bao_cao.py"))]).returncode
failures += subprocess.run([sys.executable, str(Path(__file__).with_name("kiem_thu_onpage.py"))]).returncode
failures += subprocess.run([sys.executable, str(Path(__file__).with_name("kiem_thu_chi_so_nhom.py"))]).returncode

print(f"\n{'TẤT CẢ ĐẠT' if not failures else f'{failures} MỤC KHÔNG ĐẠT'}")
sys.exit(1 if failures else 0)
