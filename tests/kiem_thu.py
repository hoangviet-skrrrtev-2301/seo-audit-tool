"""Kiểm thử bộ kiểm tra + so sánh bằng dữ liệu giả lập có lỗi cố ý.

Chạy:  .venv\\Scripts\\python tests\\kiem_thu.py
"""
import copy
import os
import sys
import tempfile
from pathlib import Path

_sample_cfg = Path(__file__).resolve().parent / "cau-hinh-mau-kiem-thu.yaml"
if _sample_cfg.exists() and not os.environ.get("SEO_CONFIG"):
    os.environ["SEO_CONFIG"] = str(_sample_cfg)
os.environ.setdefault("SEO_DATA_DIR", tempfile.mkdtemp(prefix="seo-test-main-"))
os.environ.setdefault("SEO_REPORT_DIR", tempfile.mkdtemp(prefix="seo-rep-main-"))

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from seo.checks import robots_allows, run_checks  # noqa: E402
from seo.config import load_config  # noqa: E402
from seo.cwv import cwv_issues, fmt, rate, sanitize_cwv_error, worst_rating  # noqa: E402
from seo.diff import compare  # noqa: E402
from seo.schema_check import validate as validate_schema  # noqa: E402

B = "https://example.com"


def page(path, **kw):
    rec = {
        "url": B + path, "path": path, "in_sitemap": True, "status": 200, "loi_ket_noi": None,
        "chuyen_huong": [], "final_url": B + path, "ms": 300, "content_type": "text/html",
        "title": "Trang thử nghiệm Acme Cloud Suite – tiêu đề chuẩn", "meta_description": "m" * 120,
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
    page("/", internal_links=[B + "/blog/a/", B + "/san-pham/ban-cu/", B + "/khong-ton-tai/"]),
    page("/blog/a/", _text="Acme Cloud Suite có 4 gói dịch vụ, gồm Legacy Sync Module", h1=[]),
    page("/bang-gia/", noindex=True, robots="noindex"),
    page("/lp-khuyen-mai/", in_sitemap=False),  # cố ý noindex nhưng lại index
    page("/en/pricing/", _schema_raw='{"description":"1000% guaranteed uptime"}',
         hreflang={"en": B + "/en/pricing/", "vi": B + "/bang-gia/"}),
    page("/mo-coi/", internal_links=[]),
]
run = make_run(pages, link_status={
    B + "/san-pham/ban-cu/": {"status": 301, "chuyen_huong": [{"url": B + "/san-pham/ban-cu/", "status": 301}],
                              "final_url": B + "/san-pham/cham-soc-khach-hang/"},
    B + "/khong-ton-tai/": {"status": 404, "chuyen_huong": [], "final_url": B + "/khong-ton-tai/"},
}, redirects=[{"tu": "/san-pham/ban-hang-cu/", "den_mong_doi": "/san-pham/quan-ly-ban-hang/",
               "status_dau": 302, "den_thuc_te": "/san-pham/quan-ly-ban-hang/", "status_cuoi": 200, "so_buoc": 1}],
    llms_text="It has 4 service plans and Legacy Sync Module")
got = codes(run_checks(run, cfg))
issues = run_checks(make_run(copy.deepcopy(pages), **{k: run[k] for k in ("link_status", "redirects", "llms_text")}), cfg)
rules = [i for i in issues if i["ma"] == "quy-tac"]
expect(("/", "link-gay") in got, "link nội bộ gãy 404")
expect(("/", "link-qua-chuyen-huong") in got, "link còn trỏ URL cũ (qua 301)")
expect(("/blog/a/", "thieu-h1") in got, "thiếu H1")
expect(("/bang-gia/", "noindex-trong-sitemap") in got, "noindex nhưng nằm trong sitemap")
expect(("/lp-khuyen-mai/", "mo-index-ngoai-y-muon") in got, "trang cố ý noindex lại cho index")
expect(("/mo-coi/", "mo-coi") in got, "trang mồ côi")
expect(("/san-pham/ban-hang-cu/", "301-sai-ma") in got, "URL cũ trả 302 thay vì 301")
expect(("/en/pricing/", "hreflang-mot-chieu") in got, "hreflang một chiều (EN → VI không trỏ lại)")
expect(any("Legacy Sync Module" in i["mo_ta"] and i["url"] == "/blog/a/" for i in rules), "quy tắc: Legacy Sync Module")
expect(any("4 Gói" in i["mo_ta"] and i["url"] == "/blog/a/" for i in rules), "quy tắc: \"4 gói dịch vụ\"")
expect(any("1000%" in i["mo_ta"] and i["url"] == "/en/pricing/" and "[schema]" in i["mo_ta"] for i in rules),
       "quy tắc: \"1000% guaranteed\" trong schema")
expect(any(i["url"] == "/llms.txt" for i in rules), "quy tắc áp dụng cho llms.txt")
expect(not any(i["url"] == "/" and i["ma"] == "quy-tac" for i in rules), "không báo nhầm trang sạch")

print("robots.txt:")
rt = "User-agent: *\nAllow: /$\nDisallow: /wp-admin/\nAllow: /wp-admin/admin-ajax.php\nDisallow: /*?s=\nDisallow: /an/"
expect(robots_allows(rt, "/"), "cho phép /")
expect(not robots_allows(rt, "/wp-admin/x"), "chặn /wp-admin/")
expect(robots_allows(rt, "/wp-admin/admin-ajax.php"), "quy tắc dài hơn thắng (Allow admin-ajax)")
expect(not robots_allows(rt, "/blog/?s=abc"), "wildcard /*?s=")
expect(not robots_allows(rt, "/an/trang/"), "chặn /an/")
run_ai_block = make_run([page("/")], robots_text="User-agent: PerplexityBot\nDisallow: /\nSitemap: https://example.com/sitemap_index.xml\n")
expect(("/robots.txt", "robots-chan-ai-bot") in codes(run_checks(run_ai_block, cfg)),
       "quét hằng ngày phát hiện robots.txt chặn trình thu thập AI (robots-chan-ai-bot)")

print("So sánh 2 lần quét:")
old = make_run([page("/"), page("/a/"), page("/b/"), page("/lp-khuyen-mai/", noindex=True, in_sitemap=False),
                page("/tai-nguyen/", noindex=True, canonical=None, in_sitemap=False)])
new = copy.deepcopy(old)
new["pages"][B + "/a/"].update(noindex=True, title="Title mới hoàn toàn khác")
new["pages"][B + "/b/"].update(status=404)
new["pages"][B + "/"].update(canonical=B + "/khac/")
new["pages"][B + "/lp-khuyen-mai/"].update(noindex=False, canonical=None)
new["pages"][B + "/tai-nguyen/"].update(noindex=False, canonical=B + "/tai-nguyen/", in_sitemap=True)
new["pages"][B + "/moi/"] = page("/moi/")
for r in (old, new):
    r["issues"], r["meta"] = [], {}
changes, _, _ = compare(old, new, noindex_list={"/lp-khuyen-mai/"})
ch = {(c["url"], c["loai"], c["muc_do"]) for c in changes}
expect(("/a/", "Trang chuyển sang NOINDEX", "nghiem_trong") in ch, "phát hiện chuyển sang noindex")
expect(("/a/", "Title thay đổi", "can_xem") in ch, "phát hiện đổi title")
expect(("/b/", "Mã trạng thái thay đổi", "nghiem_trong") in ch, "phát hiện trang thành 404")
expect(("/", "Canonical thay đổi", "nghiem_trong") in ch, "phát hiện đổi canonical")
expect(("/lp-khuyen-mai/", "Trang được mở INDEX", "nghiem_trong") in ch, "trang cố ý noindex bị mở index")
expect(("/tai-nguyen/", "Trang được mở INDEX", "can_xem") in ch
       and not any(c["url"] == "/tai-nguyen/" and c["loai"] == "Canonical thay đổi" for c in changes),
       "trang chuyển từ noindex (canonical rỗng) sang mở index có canonical tự trỏ đúng URL → không báo nhầm Canonical thay đổi")
expect(("/moi/", "URL mới xuất hiện", "thong_tin") in ch, "URL mới")

print("Schema:")
good_graph = {"@context": "https://schema.org", "@graph": [
    {"@type": "Organization", "@id": B + "/#organization", "name": "Acme Corp", "url": B + "/",
     "logo": {"@type": "ImageObject", "url": B + "/logo.png"}, "sameAs": ["https://facebook.com/x"],
     "contactPoint": {"@type": "ContactPoint", "contactType": "sales", "telephone": "+84"}},
    {"@type": "WebPage", "@id": B + "/bang-gia/#webpage", "name": "Bảng giá", "url": B + "/bang-gia/",
     "inLanguage": "vi", "dateModified": "2026-11-05T10:00:00+07:00", "isPartOf": {"@id": B + "/#organization"}},
    {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": "1", "item": {"@id": B + "/", "name": "Trang chủ"}},
        {"@type": "ListItem", "position": "2", "item": {"@id": B + "/bang-gia/", "name": "Bảng giá"}}]},
    {"@type": "SoftwareApplication", "name": "Acme Cloud Suite", "applicationCategory": "x", "operatingSystem": "Web",
     "offers": {"@type": "AggregateOffer", "lowPrice": "100000", "highPrice": "24000000", "offerCount": "4",
                "priceCurrency": "VND"}},
]}
vrec = {"path": "/bang-gia/"}
expect(validate_schema([good_graph], vrec, cfg) == [], "schema chuẩn (giống Rank Math) không báo gì")
bad_graph = copy.deepcopy(good_graph)
g = bad_graph["@graph"]
g[0]["name"] = "Acme Wrong Company"
g[1]["name"] = "Bảng giá &amp; quota"
g[1]["dateModified"] = "05/11/2026"
g[1]["isPartOf"] = {"@id": B + "/#khong-co"}
g[1]["inLanguage"] = "en-US"
g[2]["itemListElement"][0]["item"] = {"@id": B + "/"}
del g[3]["offers"]
codes_s = {c[1] for c in validate_schema([bad_graph], vrec, cfg)}
expect("schema-ten-thuong-hieu" in codes_s, "tên Organization khác \"Acme Corp\"")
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
import requests as _req_cwv  # noqa: E402
_fake_key = "AIzaSyFakeTestKey1234567890ABCDEFG"
_raw_err = f"HTTPSConnectionPool: /runPagespeed?url=https://example.com&strategy=desktop&key={_fake_key} (WinError 10065)"
_clean_conn = sanitize_cwv_error(_req_cwv.exceptions.ConnectionError(_raw_err), key=_fake_key)
_clean_to = sanitize_cwv_error(_req_cwv.exceptions.ReadTimeout(_raw_err), key=_fake_key)
_clean_gen = sanitize_cwv_error(RuntimeError(_raw_err), key=_fake_key)
_ci_err = cwv_issues({"source": "pagespeed", "results": [{"path": "/", "thiet_bi": "desktop", "loi": _raw_err}]})
expect(
    _fake_key not in _clean_conn and "Không kết nối được" in _clean_conn
    and _fake_key not in _clean_to and "Quá thời gian chờ" in _clean_to
    and _fake_key not in _clean_gen and "key=***" in _clean_gen
    and _ci_err and _fake_key not in _ci_err[0]["chi_tiet"],
    "ẩn tuyệt đối PAGESPEED_API_KEY khỏi lỗi mạng, timeout, lỗi chung và bảng cwv_issues",
)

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

print("Kiểm tra ảnh SEO chuyên sâu & Tìm trong mã nguồn:")
from types import SimpleNamespace  # noqa: E402
from seo.crawler import Crawler  # noqa: E402
from seo import tim_ma_nguon as tmn  # noqa: E402
from seo import van_de as vd  # noqa: E402

_cr = Crawler(cfg, "live")
_sample_html = """<!doctype html><html lang="vi"><head><title>Trang thử ảnh</title></head><body>
<header><img src="/logo.svg" alt=""></header>
<main>
  <h1>Tiêu đề trang ảnh</h1>
  <p>Đoạn mở đầu giới thiệu công cụ quản lý kho hàng chuyên nghiệp.</p>
  <img src="/hero.jpg" alt="Ảnh đầu bài" loading="lazy">
  <img src="/detail.webp" alt="Ảnh thứ hai" width="800" height="600" loading="lazy">
  <noscript><img src="/pixel.png"></noscript>
</main></body></html>"""
_fake_resp = SimpleNamespace(content=_sample_html.encode("utf-8"), text=_sample_html, headers={})
_parsed = _cr.parse(B + "/thu-anh/", _fake_resp)
expect(len(_parsed["images"]) == 3, "bỏ qua ảnh trong <noscript>, giữ 3 ảnh")
_hero = next(i for i in _parsed["images"] if i["src"].endswith("/hero.jpg"))
_det = next(i for i in _parsed["images"] if i["src"].endswith("/detail.webp"))
expect(_hero["vi_tri_anh"] == 1 and _hero["loading"] == "lazy" and _hero["co_kich_thuoc"] is False,
       "nhận diện ảnh nội dung đầu tiên (vi_tri_anh=1), loading=lazy, thiếu width/height")
expect(_det["vi_tri_anh"] == 2 and _det["co_kich_thuoc"] is True, "nhận diện ảnh có đủ width/height")

_img_run = make_run([page("/thu-anh/", **_parsed)], images={
    B + "/hero.jpg": {"status": 200, "bytes": 150 * 1024, "type": "image/jpeg", "chuyen_huong": [], "final_url": B + "/hero.jpg"},
    B + "/detail.webp": {"status": 200, "bytes": 180 * 1024, "type": "image/webp", "chuyen_huong": [], "final_url": B + "/detail.webp"},
    B + "/logo.svg": {"status": 200, "bytes": 4 * 1024, "type": "image/svg+xml", "chuyen_huong": [], "final_url": B + "/logo.svg"},
})
_img_issues = run_checks(_img_run, cfg)
_img_codes = {(i["url"], i["ma"]) for i in _img_issues}
expect(("/thu-anh/", "anh-lcp-lazy") in _img_codes, "cảnh báo ảnh đầu nội dung gắn loading=lazy (chậm LCP)")
expect(("/thu-anh/", "anh-thieu-kich-thuoc") in _img_codes, "ghi nhận ảnh nội dung thiếu width/height")
expect(("/thu-anh/", "anh-dinh-dang-cu") in _img_codes, "ghi nhận ảnh JPG > 100 KB chưa chuyển WebP/AVIF")
expect(all(vd.kb_key(m) is not None for m in ("anh-lcp-lazy", "anh-thieu-kich-thuoc", "anh-dinh-dang-cu")),
       "mọi mã kiểm tra ảnh mới đều có giải thích trong seo/van_de.py")

_s_res = tmn.tim_trong_ban_quet(_img_run, "quản lý kho hàng", pham_vi=["noi_dung"])
expect(not _s_res["loi"] and "/thu-anh/" in _s_res["url_khop"], "tìm toàn văn trong nội dung trang")
_s_html = tmn.tim_trong_ban_quet(_img_run, r'loading="lazy"', pham_vi=["html"], dung_regex=True)
expect(not _s_html["loi"] and "/thu-anh/" in _s_html["url_khop"], "tìm regex trong mã nguồn HTML thô")

print("Quản lý Đa dự án (nhiều Website):")
import os, shutil, tempfile  # noqa: E402
from seo import config as _cfg_mod, du_an as da  # noqa: E402
_tmp_da = Path(tempfile.mkdtemp(prefix="seo-duan-"))
_old_rd, _old_rr, _old_pf, _old_pd, _old_tc = da.ROOT_DATA_DIR, da.ROOT_REPORT_DIR, da.PROJECTS_FILE, da.PROJECTS_DIR, da.TEMPLATE_CONFIG
_old_cfg_dd, _old_cfg_cp, _old_cfg_rp = _cfg_mod.DATA_DIR, _cfg_mod.CONFIG_PATH, _cfg_mod.REPORT_DIR
_old_env_cfg = os.environ.pop("SEO_CONFIG", None)
_old_env_dd = os.environ.pop("SEO_DATA_DIR", None)
try:
    da.ROOT_DATA_DIR = _tmp_da
    da.ROOT_REPORT_DIR = _tmp_da / "bao-cao"
    da.PROJECTS_FILE = _tmp_da / "du-an.json"
    da.PROJECTS_DIR = _tmp_da / "du-an"
    da.TEMPLATE_CONFIG = _tmp_da / "cau-hinh-goc-khong-co.yaml"
    expect(da.chua_co_website() is True, "mới tải về chưa có website nào → chua_co_website() = True")
    da.TEMPLATE_CONFIG = _old_tc
    p1, e1 = da.tao_moi("Dự án A", "https://du-an-a.com", gsc_site_url="sc-domain:du-an-a.com",
                        ga4_property_id="111222", trang_chinh=["/", "/bang-gia/"])
    expect(not e1 and p1["ma"] == "du-an-a-com" and da.chua_co_website() is False, "tạo dự án A thành công")
    p2, e2 = da.tao_moi("Dự án B", "du-an-b.vn", ga4_property_id="333444")
    expect(not e2 and len(da.danh_sach()) >= 2 and da.dang_chon()["ma"] == p2["ma"], "tạo thêm dự án B & tự chuyển sang B")
    da.kich_hoat(p1["ma"])
    expect(da.dang_chon()["ma"] == p1["ma"] and load_config()["sites"]["live"]["base"] == "https://du-an-a.com",
           "chuyển qua lại giữa nhiều website (mỗi website có cấu hình và DB riêng)")
    da.xoa(p2["ma"], xoa_du_lieu=True)
    da.xoa(p1["ma"], xoa_du_lieu=True)
finally:
    if _old_env_cfg:
        os.environ["SEO_CONFIG"] = _old_env_cfg
    if _old_env_dd:
        os.environ["SEO_DATA_DIR"] = _old_env_dd
    da.ROOT_DATA_DIR, da.ROOT_REPORT_DIR, da.PROJECTS_FILE, da.PROJECTS_DIR, da.TEMPLATE_CONFIG = _old_rd, _old_rr, _old_pf, _old_pd, _old_tc
    da._cap_nhat_bien_duong_dan(_old_cfg_dd, _old_cfg_cp, _old_cfg_rp)
    shutil.rmtree(_tmp_da, ignore_errors=True)

print("Đợt 2 – Nhật ký tối ưu SEO, Ma trận Topic Cluster (30+ chủ đề) & Content Decay:")
from datetime import date, timedelta  # noqa: E402
from seo import nhat_ky_seo as nk, cum_chu_de as ccd, suy_giam as sg, store  # noqa: E402

_tmp_d2 = Path(tempfile.mkdtemp(prefix="seo-dot2-"))
_old_db_d2 = store.DB_PATH
try:
    store.DB_PATH = _tmp_d2 / "seo.db"
    # 1. Nhật ký tối ưu SEO + Đánh giá trước/sau
    with nk._gcon() as _c:
        for i in range(1, 31):
            d_str = str(date(2026, 10, 1) + timedelta(days=i - 1))
            # Trước mốc 15/10: mỗi ngày 5 clicks, 100 imp; sau 15/10: mỗi ngày 12 clicks, 220 imp
            clk = 5 if i <= 14 else 12
            imp = 100 if i <= 14 else 220
            pos = 12.0 if i <= 14 else 6.0
            _c.execute("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)",
                       (d_str, "tong", "", "", clk, imp, pos * imp))
            _c.execute("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)",
                       (d_str, "trang", "https://example.com/giai-phap-pro/", "", clk, imp, pos * imp))
            _c.execute("INSERT INTO ga4_ngay VALUES (?,?,?,?,?,?,?,?)",
                       (d_str, "cta", "/giai-phap-pro/", "", 0, 2, 0, 1 if i <= 14 else 4))
    nk_id = nk.them("2026-10-14", "Tối ưu mở bài + thêm 3 internal link về trang sản phẩm chính",
                    url="https://example.com/giai-phap-pro/", tu_khoa="giải pháp pro", hang_muc="Nội dung / On-page")
    expect(nk_id is not None and len(nk.danh_sach_thu_cong(url="/giai-phap-pro/")) == 1,
           "thêm & đọc ghi chú Nhật ký tối ưu SEO (tự chuẩn hoá URL đầy đủ)")
    ev_nk = nk.danh_gia_truoc_sau("2026-10-14", url="/giai-phap-pro/", so_ngay=10, last_date="2026-10-30")
    expect(ev_nk and ev_nk["trang_thai"] == "du" and ev_nk["chenh_clicks"] == 70 and ev_nk["chenh_su_kien"] == 30,
           "đánh giá hiệu quả Trước vs Sau mốc tối ưu (GSC clicks +70, GA4 sự kiện +30)")

    # 2. Ma trận Cụm chủ đề (Topic Cluster – thử tạo 32 chủ đề, tách Pillar, Category, Cluster)
    for idx_c in range(1, 33):
        ccd.add_cluster(
            ten=f"Chủ đề {idx_c:02d}",
            pillar_url=f"https://example.com/pillar-{idx_c}/" if idx_c > 1 else "/giai-phap-pro/",
            category_url=f"/blog/category/chu-de-{idx_c}/",
            cluster_urls=[f"/blog/bai-{idx_c}-a/", f"/blog/bai-{idx_c}-b/"],
            thi_truong="", muc_tieu=10, tu_khoa_rieng=f"từ khoá cụm {idx_c}"
        )
    ds_tc = ccd.list_clusters()
    expect(len(ds_tc) == 32 and ds_tc[0]["pillars"] == ["/giai-phap-pro/"]
           and ds_tc[0]["categories"] == ["/blog/category/chu-de-1/"] and ds_tc[0]["so_cluster"] == 2,
           "tạo & quản lý mượt 32 Cụm chủ đề (tách riêng Bài Pillar, URL Category và các bài Cluster)")

    fake_crawl = {
        "pages": {
            "https://example.com/giai-phap-pro/": {
                "status": 200, "path": "/giai-phap-pro/", "title": "Giải pháp Pro",
                "internal_links": ["https://example.com/blog/bai-1-a/"],
                "link_vi_tri": {"https://example.com/blog/bai-1-a/": "noi_dung"},
            },
            "https://example.com/blog/category/chu-de-1/": {
                "status": 200, "path": "/blog/category/chu-de-1/", "title": "Danh mục Chủ đề 1",
                "internal_links": ["https://example.com/blog/bai-1-a/", "https://example.com/blog/bai-1-b/"],
                "link_vi_tri": {"https://example.com/blog/bai-1-a/": "noi_dung", "https://example.com/blog/bai-1-b/": "noi_dung"},
            },
            "https://example.com/blog/bai-1-a/": {
                "status": 200, "path": "/blog/bai-1-a/", "title": "Bài vệ tinh 1A",
                "internal_links": ["https://example.com/giai-phap-pro/"],
                "link_vi_tri": {"https://example.com/giai-phap-pro/": "noi_dung"},
                "anchor_noi_bo": {"https://example.com/giai-phap-pro/": ["phần mềm quản trị doanh nghiệp"]},
            },
            "https://example.com/blog/bai-1-b/": {
                "status": 200, "path": "/blog/bai-1-b/", "title": "Bài vệ tinh 1B",
                "internal_links": [],
                "link_vi_tri": {},
                "anchor_noi_bo": {},
            },
        }
    }
    an_tc1 = ccd.phan_tich_cum(ds_tc[0], (date(2026, 10, 15), date(2026, 10, 28)),
                               (date(2026, 10, 1), date(2026, 10, 14)), fake_crawl)
    expect(an_tc1["lien_ket"]["da_link_pillar"] == 1 and an_tc1["lien_ket"]["chua_link_pillar"] == ["/blog/bai-1-b/"],
           "kiểm tra liên kết nội bộ trong Cụm chủ đề: phát hiện bài Cluster đã trỏ / chưa trỏ về Pillar kèm anchor text")

    # 2b. Kiểm thử phân bổ & chỉnh sửa linh hoạt Từ khoá ↔ Trang đích riêng trong Cụm chủ đề
    cid_kw_test = ccd.add_cluster(
        ten="Quản trị bán hàng đa kênh",
        pillar_url="/blog/quan-tri-ban-hang-da-kenh-la-gi/",
        category_url="/blog/quan-tri-ban-hang-da-kenh/",
        cluster_urls=[
            "/blog/cach-theo-doi-ton-kho-hang-hoa/",
            "/blog/quy-trinh-doi-soat-don-hang/",
            "/blog/phan-mem-quan-ly-cua-hang/",
            "/blog/dong-bo-don-hang-da-kenh/",
        ],
        tu_khoa_rieng=(
            "quản trị bán hàng đa kênh\n"
            "đồng bộ đơn hàng đa kênh\n"
            "theo dõi tồn kho hàng hoá\n"
            "phần mềm quản lý cửa hàng\n"
            "quy trình đối soát đơn hàng"
        ),
    )
    cl_kw_obj = ccd.get_cluster(cid_kw_test)
    kws_mapped = {x["tu_khoa"]: x["trang_dich"] for x in ccd.danh_sach_tu_khoa_cum(cl_kw_obj)}
    expect(
        kws_mapped.get("quản trị bán hàng đa kênh") == "/blog/quan-tri-ban-hang-da-kenh-la-gi/"
        and kws_mapped.get("đồng bộ đơn hàng đa kênh") == "/blog/dong-bo-don-hang-da-kenh/"
        and kws_mapped.get("theo dõi tồn kho hàng hoá") == "/blog/cach-theo-doi-ton-kho-hang-hoa/"
        and kws_mapped.get("phần mềm quản lý cửa hàng") == "/blog/phan-mem-quan-ly-cua-hang/"
        and kws_mapped.get("quy trình đối soát đơn hàng") == "/blog/quy-trinh-doi-soat-don-hang/",
        "tạo Cụm chủ đề: tự động gợi ý khớp chính xác 5 từ khoá về 5 URL (Pillar & các bài Cluster) tương ứng thay vì gom hết về Pillar",
    )
    res_add_ck = ccd.add_cluster_keywords_bulk(cid_kw_test, "từ khoá mới thêm | /blog/dong-bo-don-hang-da-kenh/")
    expect(res_add_ck["them_moi"] == 1 and res_add_ck["added"] == 1 and len(ccd.list_cluster_keywords(cid_kw_test)) == 6,
           "thêm từ khoá mới kèm trang đích tuỳ chọn vào Cụm chủ đề")
    ccd.replace_cluster_keywords(cid_kw_test, [
        {"tu_khoa": "quản trị bán hàng đa kênh", "kieu": "chinh_xac", "trang_dich": "/blog/quan-tri-ban-hang-da-kenh-la-gi/", "ghi_chu": "Pillar"},
        {"tu_khoa": "đồng bộ đơn hàng đa kênh", "kieu": "chua", "trang_dich": "/blog/phan-mem-quan-ly-cua-hang/", "ghi_chu": "Đổi trang đích"},
    ])
    kws_after_edit = ccd.list_cluster_keywords(cid_kw_test)
    expect(
        len(kws_after_edit) == 2
        and next(x["trang_dich"] for x in kws_after_edit if x["tu_khoa"] == "đồng bộ đơn hàng đa kênh") == "/blog/phan-mem-quan-ly-cua-hang/",
        "sửa trang đích, kiểu khớp và xoá bớt từ khoá trong Cụm chủ đề hoạt động chính xác",
    )
    from seo import thi_truong as tt_mod
    with nk._gcon() as _c_qg:
        tt_mod.ensure(_c_qg)
        _c_qg.execute("INSERT INTO gsc_qg VALUES (?,?,?,?,?,?,?,?)",
                      ("2026-10-20", "trang_qg", "https://example.com/blog/quan-tri-ban-hang-da-kenh-la-gi/#muc-1", "", "vnm", 7, 50, 50 * 3.0))
        _c_qg.execute("INSERT INTO gsc_qg VALUES (?,?,?,?,?,?,?,?)",
                      ("2026-10-20", "trang_qg", "https://example.com/blog/quan-tri-ban-hang-da-kenh-la-gi/", "", "usa", 2, 20, 20 * 8.0))
    ser_qg_vn = ccd.cluster_series(["/blog/quan-tri-ban-hang-da-kenh-la-gi/"], date(2026, 10, 15), date(2026, 10, 25), country="vnm")
    expect(
        len(ser_qg_vn) == 1 and ser_qg_vn[0]["clicks"] == 7 and ser_qg_vn[0]["impressions"] == 50,
        "biểu đồ xu hướng Cụm chủ đề khi lọc theo Quốc gia (gsc_qg kieu='trang_qg', gộp cả #fragment) trả số chính xác",
    )

    # Kiểm thử 1 từ khoá gắn nhiều trang đích (gộp thêm URL đích mới, không ghi đè mất URL cũ và chống trùng lặp)
    from seo import tu_khoa as tk_mod
    bid_multi = tk_mod.add_set("Bộ Đa Trang Đích", "us", 10)
    tk_mod.add_keywords_bulk(bid_multi, "informational", "chinh_xac", "/blog/, /blog/bai-1/", cap_nhat_neu_co=True, gop_trang_dich=True)
    r_merge = tk_mod.add_keywords_bulk(bid_multi, "informational", "chinh_xac", "/blog/bai-1/, /blog/bai-2/", cap_nhat_neu_co=True, gop_trang_dich=True)
    r_dup = tk_mod.add_keywords_bulk(bid_multi, "informational", "chinh_xac", "/blog/bai-2/", cap_nhat_neu_co=True, gop_trang_dich=True)
    kws_multi = tk_mod.list_keywords(bid_multi)
    expect(
        len(kws_multi) == 1
        and kws_multi[0]["trang_dich"] == "/blog/, /blog/bai-1/, /blog/bai-2/"
        and r_merge["cap_nhat"] == 1
        and r_dup["bo_qua"] == 1 and r_dup["cap_nhat"] == 0,
        "1 từ khoá dẫn tới nhiều trang đích: gộp thêm URL đích mới, không ghi đè mất URL cũ và không trùng lặp",
    )

    # 3. Phát hiện sớm Suy giảm nội dung (Content Decay qua 3 chu kỳ liên tiếp)
    with nk._gcon() as _c:
        # Thêm 1 trang giảm liên tiếp qua 3 chu kỳ 10 ngày: Kỳ 1 (20 nhấp/ngày), Kỳ 2 (12 nhấp/ngày), Kỳ 3 (5 nhấp/ngày)
        for i in range(1, 31):
            d_str = str(date(2026, 10, 1) + timedelta(days=i - 1))
            clk_d = 20 if i <= 10 else (12 if i <= 20 else 5)
            imp_d = 300 if i <= 10 else (200 if i <= 20 else 100)
            pos_d = 4.0 if i <= 10 else (6.5 if i <= 20 else 9.5)
            _c.execute("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)",
                       (d_str, "trang", "https://example.com/blog/bai-dang-giam/", "", clk_d, imp_d, pos_d * imp_d))
            _c.execute("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)",
                       (d_str, "tk", "https://example.com/blog/bai-dang-giam/", "cách quản lý tồn kho", clk_d, imp_d, pos_d * imp_d))
        # Thêm 1 trang đang mở rộng từ khoá: Hiển thị tăng (4 → 42 → 64), Nhấp tăng (0 → 1 → 1), Vị trí TB loãng (7.2 → 12.0 → 28.6)
        _c.execute("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)",
                   ("2026-10-05", "trang", "https://example.com/blog/bai-dang-mo-rong/", "", 0, 4, 7.2 * 4))
        _c.execute("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)",
                   ("2026-10-15", "trang", "https://example.com/blog/bai-dang-mo-rong/", "", 1, 42, 12.0 * 42))
        _c.execute("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)",
                   ("2026-10-25", "trang", "https://example.com/blog/bai-dang-mo-rong/", "", 1, 64, 28.6 * 64))
    dc_res = sg.phan_tich_decay(cfg, so_ngay_moi_ky=10, end_date="2026-10-30")
    decay_paths = [r["path"] for r in dc_res["trang"]]
    expect(dc_res["du_du_lieu"] and "/blog/bai-dang-giam/" in decay_paths
           and "/giai-phap-pro/" not in decay_paths and "/blog/bai-dang-mo-rong/" not in decay_paths,
           "phát hiện chính xác trang suy giảm liên tiếp qua 3 chu kỳ (Content Decay), không báo nhầm trang đang tăng hoặc đang mở rộng bộ từ khoá (loãng vị trí TB)")
    expect(any(k["tu_khoa"] == "cách quản lý tồn kho" for k in dc_res["tu_khoa"]),
           "phát hiện chính xác từ khoá suy giảm liên tiếp qua 3 chu kỳ")

    # ============================================================== Kiểm thử Đợt 3 (Thông báo Email/Telegram & Xuất báo cáo ghép HTML/PDF/Excel)
    from seo import thong_bao as tb
    from seo import xuat_bao_cao as xbc
    from seo import config as seo_cfg

    print("\n=== Đợt 3: Thông báo Email/Telegram & Xuất báo cáo ghép đa trang (HTML · PDF · Excel) ===")
    _old_env_var = os.environ.get("SEO_ENV_FILE")
    try:
        os.environ["SEO_ENV_FILE"] = str(Path(_tmp_d2) / ".env.test")
        tb.luu_mat_khau_env(smtp_app_password="abcd efgh ijkl mnop", telegram_bot_token="123456:ABCDEF")
        env_loaded = seo_cfg.load_env()
        expect(env_loaded.get("SMTP_APP_PASSWORD") == "abcdefghijklmnop" and env_loaded.get("TELEGRAM_BOT_TOKEN") == "123456:ABCDEF",
               "lưu an toàn Mật khẩu ứng dụng Gmail (tự bỏ khoảng trắng) & Telegram Token vào riêng file .env")

        recs_clean, recs_err = tb.parse_recipients([
            {"email": "Sep@CongTy.com", "ten": "Sếp Tổng", "bat": True},
            {"email": "seo@congty.com", "ten": "SEO Lead", "bat": False},
            {"email": "email-sai-dinh-dang", "ten": "Lỗi", "bat": True},
        ])
        expect(len(recs_clean) == 2 and len(recs_err) == 1 and recs_clean[0]["email"] == "sep@congty.com",
               "quản lý danh sách nhiều Email người nhận: lọc email hợp lệ, bật/tắt từng người nhận")

        sample_auto = {
            "bat_dau": "2026-10-30T08:30:00",
            "ket_thuc": "2026-10-30T08:34:00",
            "viec": [
                {"ten": "Quét toàn site", "ket_qua": "ok", "loi": 2, "canh_bao": 5, "tom_tat": "64 trang · 2 lỗi đỏ", "chi_tiet": ["/bang-gia/ lỗi 404"]},
            ],
        }
        co_loi_td, subj_td, html_td, tg_td = tb.tao_noi_dung_tu_dong(sample_auto, cfg=cfg)
        expect(co_loi_td is True and "CÓ LỖI CẦN XỬ LÝ" in subj_td and "/bang-gia/" in html_td and "/bang-gia/" in tg_td,
               "tạo nội dung Email HTML & Telegram tự động khi phát hiện lỗi đỏ buổi sáng")

        ghep_res = xbc.tao_bao_cao_ghep(
            ["tong_quan", "google_gsc_ga4", "suy_giam", "topic_cluster", "tu_khoa", "nhom_url", "nhat_ky_seo"],
            cur_range=(date(2026, 10, 15), date(2026, 10, 28)),
            prev_range=(date(2026, 10, 1), date(2026, 10, 14)),
            cfg=cfg, site="live",
            tieu_de_rieng="Báo cáo Tổng hợp Gửi Sếp",
            ghi_chu_mo_dau="Tóm tắt kết quả SEO tháng 10",
        )
        expect("Báo cáo Tổng hợp Gửi Sếp" in ghep_res["html"] and "window.print()" in ghep_res["html"]
               and len(ghep_res["excel_bytes"]) > 2000,
               "ghép nhiều trang thành 1 bản báo cáo HTML xem nhanh + 1 file Excel đa sheet")

        pdf_bytes, pdf_err = xbc.html_sang_pdf(ghep_res["html"], cfg=cfg)
        expect(pdf_bytes is not None and pdf_bytes.startswith(b"%PDF") and len(pdf_bytes) > 5000,
               f"kết xuất báo cáo HTML sang file PDF chuẩn A4 ({len(pdf_bytes or b'')} bytes)")

        from bs4 import BeautifulSoup as _BS
        from seo.crawler import _link_zone as _lz

        _fab_soup = _BS(
            '<html><body><main><p><a id="in-main" href="/san-pham/">Sản phẩm</a></p></main>'
            '<footer><a id="in-ft" href="/chinh-sach/">Chính sách</a></footer>'
            '<div class="fab"><a id="out-fab" href="/lien-he/">Liên hệ</a></div></body></html>',
            "lxml",
        )
        _fz = {a["id"]: _lz(a) for a in _fab_soup.find_all("a")}
        expect(_fz["in-main"] == "noi_dung" and _fz["in-ft"] == "menu" and _fz["out-fab"] == "menu",
               "nút nổi <div class='fab'> đặt ngoài <main>/<footer> được xếp vào vùng menu thay vì nội dung")

        _legacy_soup = _BS(
            '<html><body><div class="wrapper"><p><a id="legacy-c" href="/bang-gia/">Bảng giá</a></p></div>'
            '<footer><a id="legacy-ft" href="/lien-he/">Liên hệ</a></footer></body></html>',
            "lxml",
        )
        _lz_map = {a["id"]: _lz(a) for a in _legacy_soup.find_all("a")}
        expect(_lz_map["legacy-c"] == "noi_dung" and _lz_map["legacy-ft"] == "menu",
               "trang không có <main>/<article> vẫn fallback nhận diện link bài viết là nội dung")

        from seo import geo as _geo_t
        from seo.phan_loai import loai_trang as _lt_t
        expect(_lt_t("/du-an/abc/", custom_rules=[{"mau": "/du-an/", "loai": "Sản phẩm / Dịch vụ"}]) == "Sản phẩm / Dịch vụ",
               "loai_trang hỗ trợ truyền trực tiếp danh sách dict quy tắc riêng (phan_loai_trang)")
        _pol_geo = _geo_t.cham_trang_geo(
            page("/chinh-sach/bao-mat/", mo_bai="Chính sách bảo mật thông tin người dùng " * 5, h1=["Chính sách bảo mật"]),
            lk_row={"mo_coi": False, "trang_cut": True},
            cfg=cfg,
        )
        expect(_pol_geo["diem_lien_ket"] == 15 and not any("Trang cụt" in g for g in _pol_geo["goi_y"]),
               "trang Chính sách không bị trừ điểm hay cảnh báo nhầm Trang cụt trong Kiểm toán GEO")

        # Kiểm thử Quét tuỳ chọn phần (tạm bỏ Ảnh / Link ngoài) & Quét bổ sung sau ngay trên bản quét đó
        from unittest.mock import patch as _patch
        from seo import core as _core_t

        _p_img = page(
            "/san-pham/demo/",
            images=[{"src": B + "/img/heavy.jpg", "alt": "Ảnh demo", "co_alt": True, "alt_rong": False,
                     "co_kich_thuoc": True, "loading": "", "fetchpriority": "", "trong_main": True, "vi_tri_anh": 1}],
            external_links=["https://dead-partner.example/404"],
            _text="Acme Cloud Suite có 4 gói dịch vụ",
            _html="<html><body><main><p>Acme Cloud Suite có 4 gói dịch vụ</p></main></body></html>",
        )
        _partial_run = make_run(
            [_p_img],
            da_quet={"anh": False, "tai_nguyen": True, "link_ngoai": False, "tim_link_noi_bo": True},
        )
        _partial_iss = run_checks(_partial_run, cfg)
        _part_id = store.save_run(_partial_run, _partial_iss)
        _loaded_part = store.get_run(_part_id)
        _tt_part = _core_t.trang_thai_phan_quet(_loaded_part)
        expect(_tt_part["anh"] is False and _tt_part["link_ngoai"] is False and set(_tt_part["con_thieu"]) == {"anh", "link_ngoai"},
               "trang_thai_phan_quet nhận diện đúng các phần chưa quét (Ảnh & Link ngoài)")

        with _patch("seo.crawler.Crawler.check_images", return_value={
            B + "/img/heavy.jpg": {"status": 200, "bytes": 450 * 1024, "type": "image/jpeg", "chuyen_huong": [], "final_url": B + "/img/heavy.jpg"}
        }), _patch("seo.crawler.Crawler.check_external", return_value={
            "https://dead-partner.example/404": {"status": 404, "final_url": "https://dead-partner.example/404", "loi": None}
        }):
            _bs_id, _bs_run, _bs_iss = _core_t.scan_bo_sung(_part_id, cac_phan=["anh", "link_ngoai"])

        _bs_codes = {(i["url"], i["ma"]) for i in _bs_iss}
        _tt_after = _core_t.trang_thai_phan_quet(_bs_run)
        expect(_bs_id == _part_id and not _tt_after["con_thieu"],
               "scan_bo_sung cập nhật ngay tại chỗ vào đúng bản quét gốc và đánh dấu đã đủ mọi phần")
        expect(("/san-pham/demo/", "anh-nang") in _bs_codes and ("/san-pham/demo/", "link-ngoai-gay") in _bs_codes
               and ("/san-pham/demo/", "quy-tac") in _bs_codes,
               "scan_bo_sung phát hiện thêm ảnh nặng & link ngoài 404 đồng thời bảo toàn 100% cảnh báo quy tắc nội dung từ page_sources")

        # Kiểm thử quét lại lẻ 1 URL sau khi sửa lỗi -> cap_nhat_url_vao_ban_quet_full tự động cập nhật bản quét full & xoá lỗi đã sửa
        _fixed_demo_page = page(
            "/san-pham/demo/",
            images=[],
            external_links=[],
            _text="Nội dung trang sản phẩm demo đã sửa sạch không còn từ cũ",
            _html="<html><body><main><p>Nội dung trang sản phẩm demo đã sửa sạch không còn từ cũ</p></main></body></html>",
        )
        _partial_rescan = {"site": "live", "base": B, "mode": "url", "pages": {B + "/san-pham/demo/": _fixed_demo_page}}
        _up_id, _up_run, _up_iss = _core_t.cap_nhat_url_vao_ban_quet_full("live", _partial_rescan, target_run_id=_part_id)
        _up_codes = {(i["url"], i["ma"]) for i in _up_iss}
        expect(
            _up_id == _part_id
            and ("/san-pham/demo/", "quy-tac") not in _up_codes
            and ("/san-pham/demo/", "link-ngoai-gay") not in _up_codes
            and _up_run["pages"][B + "/san-pham/demo/"]["in_sitemap"] is True,
            "cap_nhat_url_vao_ban_quet_full: sửa xong URL và quét lại thủ công tự động cập nhật trạng thái mới nhất vào bản quét toàn site",
        )

        # Kiểm thử quản lý đa dự án: doc_cau_hinh_du_an, thong_ke_nhanh & khởi tạo sạch cau-hinh.yaml cho Website B mới
        from seo import du_an as _da_t
        expect(callable(_da_t.doc_cau_hinh_du_an) and callable(_da_t.thong_ke_nhanh),
               "du_an hỗ trợ đọc cấu hình và thống kê nhanh từng dự án độc lập")
        _tmp_cfg_b = _tmp_d2 / "du-an-b" / "cau-hinh.yaml"
        _da_t._ghi_cau_hinh_du_an(
            _tmp_cfg_b,
            {"ma": "web-b", "ten": "Website B", "base": "https://web-b.example.com", "tu_khoa_thuong_hieu": ""},
            trang_chinh=["/", "/dich-vu/"],
            khoi_tao_moi=True,
        )
        from seo.config import load_config as _load_cfg_b
        _cfg_b_doc = _load_cfg_b(_tmp_cfg_b)
        expect(
            _cfg_b_doc.get("trang_chinh") == ["/", "/dich-vu/"]
            and _cfg_b_doc.get("trang_co_y_noindex") == []
            and _cfg_b_doc.get("chuyen_huong_bat_buoc") == []
            and _cfg_b_doc.get("quy_tac_noi_dung") == []
            and (_cfg_b_doc.get("cap_vi_en") or {}) == {}
            and ((_cfg_b_doc.get("schema") or {}).get("ten_mong_doi") or {}).get("Organization") == ""
            and ((_cfg_b_doc.get("google") or {}).get("tu_khoa_thuong_hieu") or "") == "",
            "tạo dự án Website B mới khởi tạo sạch 100% Trang theo dõi, Quy tắc nội dung & Thương hiệu Schema (không dính cài đặt của Website A)",
        )

        # Kiểm thử hồi quy app.py: (1) nạp lại module seo.* trước mọi câu lệnh `from seo... import` để tránh ImportError khi F5
        # và (2) không bao giờ gán trực tiếp st.session_state['da-chon-select'] sau khi selectbox đã được khởi tạo
        import ast as _ast
        _app_src = (Path(__file__).resolve().parent.parent / "app.py").read_text(encoding="utf-8")
        _app_tree = _ast.parse(_app_src)
        _reload_ln = next(
            (n.lineno for n in _ast.walk(_app_tree) if isinstance(n, _ast.Call) and _ast.unparse(n.func) == "_importlib.reload"),
            999999,
        )
        _first_seo_import_ln = min(
            n.lineno for n in _app_tree.body
            if (isinstance(n, _ast.ImportFrom) and (n.module or "").startswith("seo"))
            or (isinstance(n, _ast.Import) and any(a.name.startswith("seo") for a in n.names))
        )
        expect(_reload_ln < _first_seo_import_ln,
               "app.py tự động reload các module seo.* trong sys.modules TRƯỚC mọi câu lệnh from seo... import (chống ImportError khi F5)")

        _sb_widget_ln = next(
            n.lineno for n in _ast.walk(_app_tree)
            if isinstance(n, _ast.Call) and getattr(n.func, "attr", "") == "selectbox"
            and any(kw.arg == "key" and _ast.unparse(kw.value) == "'da-chon-select'" for kw in n.keywords)
        )
        _bad_da_assigns = []
        for _top_node in _app_tree.body:
            # Bỏ qua hàm callback _on_chon_du_an_sidebar (chạy trước khi khởi tạo widget)
            if isinstance(_top_node, _ast.FunctionDef) and _top_node.name == "_on_chon_du_an_sidebar":
                continue
            for _sub in _ast.walk(_top_node):
                if isinstance(_sub, _ast.Assign):
                    for _tg in _sub.targets:
                        if (isinstance(_tg, _ast.Subscript)
                                and _ast.unparse(_tg.value) == "st.session_state"
                                and _ast.unparse(_tg.slice) == "'da-chon-select'"
                                and (_sub.lineno > _sb_widget_ln or isinstance(_top_node, _ast.FunctionDef))):
                            _bad_da_assigns.append(_sub.lineno)
        expect(not _bad_da_assigns,
               "app.py không gán st.session_state['da-chon-select'] sau khi widget đã khởi tạo hay bên trong dialog (chống StreamlitWidgetAlreadyInstantiatedError)")

        # Kiểm thử Website 1 ngôn ngữ (Thuần Tiếng Anh, Thuần Tiếng Việt) & Đa thị trường (US + AU hreflang):
        print("\nWebsite 1 ngôn ngữ (Thuần Anh / Thuần Việt) & Đa vùng US + AU:")
        from seo.phan_loai import che_do_ngon_ngu, la_da_ngon_ngu, loai_trang, ngon_ngu
        from seo.vi_en import regional_rows, vi_en_checks
        from seo.google_data import analyze as gsc_analyze

        cfg_pure_en = copy.deepcopy(cfg)
        cfg_pure_en["trang_chinh"] = ["/", "/pricing/", "/blog/"]
        cfg_pure_en["trang_co_y_noindex"] = []
        cfg_pure_en["chuyen_huong_bat_buoc"] = []
        cfg_pure_en["quy_tac_noi_dung"] = []
        cfg_pure_en["schema"] = {"ten_mong_doi": {"Organization": "Global SaaS Inc"}}

        en_schema = [{"@context": "https://schema.org", "@graph": [
            {"@type": "Organization", "@id": B + "/#org", "name": "Global SaaS Inc", "url": B + "/", "logo": B + "/logo.png"},
            {"@type": "WebPage", "@id": B + "/pricing/#webpage", "name": "Pricing Plans", "url": B + "/pricing/",
             "inLanguage": "en-US", "dateModified": "2026-11-10T09:00:00Z", "isPartOf": {"@id": B + "/#org"}},
        ]}]
        run_pure_en = {
            "mode": "full",
            "site": "live",
            "base": B,
            "started": "2026-11-18T08:00:00",
            "sitemap_urls": [B + "/", B + "/pricing/", B + "/au/pricing/"],
            "sitemap_errors": [],
            "redirects": [],
            "robots_txt": "User-agent: *\nAllow: /\n",
            "llms_text": "# Global SaaS Inc\n",
            "image_status": {},
            "resources": {},
            "external_status": {},
            "pages": {
                B + "/": page(
                    "/", title="Global SaaS Photo Platform for Real Estate Studios",
                    meta_description="Automated cloud photo editing platform trusted by real estate studios in the US and Australia.",
                    h1=["Global SaaS Photo Platform"], html_lang="en-US",
                    internal_links=[B + "/pricing/", B + "/au/pricing/"],
                    hreflang={"en-us": B + "/", "en-au": B + "/au/", "x-default": B + "/"},
                    schema=en_schema, schema_types=["Organization", "WebPage"],
                ),
                B + "/au/": page(
                    "/au/", title="Global SaaS Photo Platform Australia Edition",
                    meta_description="Automated cloud photo editing platform tailored for Australian real estate photography teams.",
                    h1=["Global SaaS Australia"], html_lang="en-AU",
                    internal_links=[B + "/", B + "/au/pricing/"],
                    hreflang={"en-us": B + "/", "en-au": B + "/au/", "x-default": B + "/"},
                    schema=en_schema, schema_types=["Organization", "WebPage"],
                ),
                B + "/pricing/": page(
                    "/pricing/", title="Transparent Pricing Plans for Real Estate Teams",
                    meta_description="Compare flexible monthly and pay-as-you-go plans for real estate teams in USD and AUD.",
                    h1=["Pricing Plans"], html_lang="en-US",
                    internal_links=[B + "/", B + "/au/pricing/"],
                    hreflang={"en-us": B + "/pricing/", "en-au": B + "/au/pricing/", "x-default": B + "/pricing/"},
                    schema=en_schema, schema_types=["Organization", "WebPage"],
                ),
                B + "/au/pricing/": page(
                    "/au/pricing/", title="Transparent Pricing Plans in AUD for Australia",
                    meta_description="Compare flexible monthly and pay-as-you-go plans in AUD for Australian agencies and studios.",
                    h1=["Australia Pricing Plans"], html_lang="en-AU",
                    internal_links=[B + "/au/", B + "/pricing/"],
                    hreflang={"en-us": B + "/pricing/", "en-au": B + "/au/pricing/", "x-default": B + "/pricing/"},
                    schema=en_schema, schema_types=["Organization", "WebPage"],
                ),
            },
        }
        expect(che_do_ngon_ngu(cfg_pure_en, run_pure_en) == "en" and not la_da_ngon_ngu(cfg_pure_en, run_pure_en),
               "tự động nhận diện website thuần Tiếng Anh ('en', kể cả có phân nhánh đa vùng /au/)")
        expect(ngon_ngu("/pricing/", cfg=cfg_pure_en, run=run_pure_en) == "en"
               and loai_trang("/au/pricing/") == "Bảng giá" and loai_trang("/en-au/pricing/") == "Bảng giá",
               "phân loại ngôn ngữ 'en' và nhận diện loại trang cho đường dẫn mã vùng (/au/pricing/, /en-au/pricing/)")
        iss_en = run_checks(run_pure_en, cfg_pure_en)
        codes_en = {i["ma"] for i in iss_en}
        expect("lang-sai" not in codes_en and "schema-ngon-ngu" not in codes_en
               and "vien-thieu-en" not in codes_en and "vien-thieu-vi" not in codes_en,
               "website thuần Tiếng Anh (en-US / en-AU) KHÔNG bị báo lỗi giả lang-sai, schema-ngon-ngu hay thiếu bản dịch")
        reg_r = regional_rows(run_pure_en)
        expect(len(reg_r) == 4, "regional_rows trích xuất đủ 4 trang khai báo hreflang đa vùng en-us ↔ en-au")

        # Kiểm tra cặp trang hreflang đa vùng (/pricing/ en-us ↔ /au/pricing/ en-au) không bị báo nhầm là tranh từ khoá
        fake_gsc_us_au = {
            "base": B,
            "ky": ["2026-10-01", "2026-10-28"],
            "ky_truoc": ["2026-09-03", "2026-09-30"],
            "gsc": {
                "cur": {
                    "tong": [{"clicks": 50, "impressions": 500, "ctr": 0.1, "position": 5.0}],
                    "trang": [
                        {"page": B + "/pricing/", "clicks": 30, "impressions": 300, "ctr": 0.1, "position": 4.5},
                        {"page": B + "/au/pricing/", "clicks": 20, "impressions": 200, "ctr": 0.1, "position": 5.5},
                    ],
                    "tu_khoa": [{"query": "photo editing pricing", "clicks": 50, "impressions": 500, "ctr": 0.1, "position": 5.0}],
                    "tu_khoa_trang": [
                        {"query": "photo editing pricing", "page": B + "/pricing/", "clicks": 30, "impressions": 300, "ctr": 0.1, "position": 4.5},
                        {"query": "photo editing pricing", "page": B + "/au/pricing/", "clicks": 20, "impressions": 200, "ctr": 0.1, "position": 5.5},
                    ],
                },
                "prev": {"tong": [], "trang": [], "tu_khoa": [], "tu_khoa_trang": []},
            },
            "ga4": {},
        }
        an_us_au = gsc_analyze(fake_gsc_us_au, cfg_pure_en, crawl_run=run_pure_en)
        expect(len(an_us_au["tranh"]) == 0,
               "cặp trang đối ứng hreflang đa vùng (/pricing/ en-us ↔ /au/pricing/ en-au) không bị báo nhầm tranh từ khoá")

        # Kiểm tra website thuần Tiếng Việt (không có /en/) không sinh cảnh báo vien-thieu-en
        cfg_pure_vi = copy.deepcopy(cfg_pure_en)
        run_pure_vi = {
            "base": B,
            "pages": {
                B + "/": page("/", html_lang="vi"),
                B + "/bang-gia/": page("/bang-gia/", html_lang="vi"),
            },
        }
        expect(che_do_ngon_ngu(cfg_pure_vi, run_pure_vi) == "vi", "tự động nhận diện website thuần Tiếng Việt ('vi')")
        vi_only_iss = []
        vi_en_checks(run_pure_vi, cfg_pure_vi, lambda *a: vi_only_iss.append(a))
        expect(len(vi_only_iss) == 0, "website thuần Tiếng Việt không sinh cảnh báo thiếu bản EN")

        # Kiểm thử hồi quy 5 lỗi tiềm ẩn đa dự án & đa ngôn ngữ:
        from seo import bao_cao as _bc_t, google_api as _ga_t
        expect(bool(_da_t._kiem_tra_regex_thuong_hieu("[abc")) and _da_t._kiem_tra_regex_thuong_hieu("brand|brand\\s*pro") == "",
               "du_an kiểm tra cú pháp Regex cho Từ khoá thương hiệu ngay khi tạo / sửa dự án")
        _cfg_bad_rx = copy.deepcopy(cfg_pure_en)
        _cfg_bad_rx["google"] = {"tu_khoa_thuong_hieu": "[loi-cu-phap"}
        _an_bad_rx = gsc_analyze(fake_gsc_us_au, _cfg_bad_rx, crawl_run=run_pure_en)
        expect(isinstance(_an_bad_rx, dict), "google_data.analyze không văng lỗi re.error kể cả khi YAML có regex sai cú pháp")

        _fake_rep_en = {
            "google": {
                "canh_bao": [{"ma": "gsc-trang-giam", "muc_do": "canh_bao", "url": "/pricing/", "mo_ta": "Giảm 40% nhấp"}],
                "co_hoi": [{"tu_khoa": "photo editing pricing", "position": 11.2, "trang": "/pricing/"}],
                "ctr_thap": [{"path": "/pricing/"}],
            },
        }
        _cfg_en_exp = copy.deepcopy(cfg_pure_en)
        _cfg_en_exp["ngon_ngu_site"] = "en"
        _cfg_bi_exp = copy.deepcopy(cfg)
        _cfg_bi_exp["ngon_ngu_site"] = "vi_en"
        _cfg_bi_exp["tam_gac_en"] = True
        _cfg_bi_active_en = copy.deepcopy(_cfg_bi_exp)
        _cfg_bi_active_en["tam_gac_en"] = False
        _fake_rep_bi_en = {
            "google": {
                "canh_bao": [{"ma": "gsc-trang-giam", "muc_do": "canh_bao", "url": "/en/pricing/", "mo_ta": "Giảm 40% nhấp"}],
                "co_hoi": [{"tu_khoa": "ai sky replacement", "position": 10.5, "trang": "/en/products/sky-replacement/"}],
                "ctr_thap": [],
            },
        }
        from seo.phan_loai import tam_gac_en as _tam_gac_en_t
        expect(
            _tam_gac_en_t(_cfg_bi_exp) is True
            and _tam_gac_en_t(_cfg_bi_active_en) is False
            and _tam_gac_en_t(_cfg_en_exp) is False
            and len(_bc_t._viec_nen_lam(_fake_rep_en, cfg=_cfg_en_exp)) == 3
            and len(_bc_t._viec_nen_lam(_fake_rep_bi_en, cfg=_cfg_bi_exp)) == 0
            and len(_bc_t._viec_nen_lam(_fake_rep_bi_en, cfg=_cfg_bi_active_en)) == 2,
            "công tắc tam_gac_en hoạt động hai chiều: khi BẬT thì tạm gác /en/ khỏi Việc nên làm, khi TẮT thì đưa đầy đủ /en/ vào Việc nên làm",
        )

        with _patch("seo.du_an.dang_chon", return_value={"ma": "web-b", "dung_goc": False}), \
             _patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SEO_ENV_FILE", None)
            os.environ.pop("SEO_DATA_DIR", None)
            os.environ.pop("SEO_CONFIG", None)
            expect(_ga_t._allow_env_property_fallback() is False,
                   "Website phụ (dung_goc=False) không kéo nhầm GA4_PROPERTY_ID / GSC_SITE_URL của dự án gốc từ file .env")

        expect(
            'aria.includes("search console")' in _app_src and 'st-key-ds-src-' in _app_src,
            "JS tự cắt tên miền trong app.py loại trừ ô Thuộc tính Search Console (GSC_SITE_URL) và ô Tìm trong mã nguồn",
        )
        _ui_files = [Path("app.py")] + sorted(Path("ui").glob("*.py"))
        _all_ui_src = "\n".join(p.read_text(encoding="utf-8") for p in _ui_files if p.exists())
        _raw_frag_fns = []
        for _pf in _ui_files:
            if not _pf.exists():
                continue
            _pt = _ast.parse(_pf.read_text(encoding="utf-8"))
            for _n in _ast.walk(_pt):
                if isinstance(_n, _ast.FunctionDef) and any(
                    _ast.unparse(d) == "st.fragment" or _ast.unparse(d).startswith("st.fragment(")
                    for d in _n.decorator_list
                ):
                    _raw_frag_fns.append(_n.name)
        expect(
            _raw_frag_fns == ["_wrapped"] and _all_ui_src.count("@fragment_du_an") >= 7,
            "mọi @st.fragment trên giao diện đều bọc qua @fragment_du_an để cô lập dự án khi mở nhiều tab trình duyệt",
        )

        # Kiểm thử Tuỳ biến Lịch quét tự động & Tạo/Gửi báo cáo định kỳ riêng cho từng Dự án Website:
        print("\nTuỳ biến Lịch quét tự động & Báo cáo định kỳ riêng theo Dự án:")
        from seo import tu_dong as _td_t

        # 1. Chế độ 'tat' (Thủ công 100% - dự án chỉ cần Audit ban đầu)
        _cfg_manual = copy.deepcopy(cfg)
        _cfg_manual["lich_tu_dong"] = {"che_do": "tat"}
        expect(
            _td_t.due_jobs(date(2026, 11, 9), {}, cfg=_cfg_manual) == []
            and "Chỉ chạy thủ công" in _td_t.nhan_lich_ngan(_cfg_manual)
            and _td_t.run(today=date(2026, 11, 9), log=lambda *a: None, cfg=_cfg_manual).get("bo_qua") is True
            and _bc_t.cap_nhat(date(2026, 11, 9), log=None, cfg=_cfg_manual, tu_dong_chay=True) == [],
            "chế độ 'tat' (Thủ công 100%): bỏ qua hoàn toàn khi lịch sáng chạy, không tự quét và không tự sinh báo cáo",
        )

        # 2. Chế độ 'tuy_chinh' - Quét hằng tuần vào Thứ Tư (weekday=2), tắt CWV tháng, báo cáo tháng vào ngày 5
        _cfg_weekly_wed = copy.deepcopy(cfg)
        _cfg_weekly_wed["lich_tu_dong"] = {
            "che_do": "tuy_chinh",
            "tan_suat_quet": "hang_tuan",
            "thu_quet": [2],          # Thứ Tư
            "pham_vi_quet": "nhanh_cau_truc",
            "dong_bo_google": True,
            "kiem_index_url_moi": False,
            "phan_tich_google_tuan": True,
            "kiem_index_tuan": False,
            "do_cwv_tuan": False,
            "do_cwv_thang": False,
            "bao_cao_ngay": False,
            "bao_cao_tuan": True,
            "thu_bao_cao_tuan": 2,
            "bao_cao_thang": True,
            "ngay_bao_cao_thang": 5,
            "gui_thong_bao": False,
        }
        _st_w = {"tuan": "2026-W46", "thang": "2026-09"}
        # Thứ Hai 09/11/2026 (weekday=0 < 2, ngày 9 >= 5 nên có báo cáo tháng, nhưng chưa tới Thứ Tư nên chưa quét)
        _jobs_mon = _td_t.due_jobs(date(2026, 11, 9), _st_w, cfg=_cfg_weekly_wed)
        # Thứ Tư 11/11/2026 (weekday=2 >= 2 và chưa có quet_tuan -> chạy quét; tháng đã xong 2026-10)
        _jobs_wed = _td_t.due_jobs(date(2026, 11, 11), {"tuan": "2026-W46", "thang": "2026-10"}, cfg=_cfg_weekly_wed)
        # Thứ Năm 12/11/2026 sau khi Thứ Tư đã quét xong (quet_tuan='2026-W46') -> không quét lại
        _jobs_thu = _td_t.due_jobs(date(2026, 11, 12), {"tuan": "2026-W46", "quet_tuan": "2026-W46", "thang": "2026-10"}, cfg=_cfg_weekly_wed)
        expect(
            "quet" not in _jobs_mon and "thang" in _jobs_mon
            and "quet" in _jobs_wed and "url_moi" not in _jobs_wed and "index" not in _jobs_wed and "cwv" not in _jobs_wed
            and "quet" not in _jobs_thu,
            "chế độ 'tuy_chinh' (quét hằng tuần vào Thứ Tư, bật/tắt độc lập từng việc & ngày báo cáo tháng) tính đúng việc đến hạn",
        )

        # 3. Chế độ 'tuy_chinh' - Quét vào các thứ chỉ định (Thứ Ba=1, Thứ Sáu=4) & Quét hằng tháng (ngày 15)
        _cfg_days = copy.deepcopy(cfg)
        _cfg_days["lich_tu_dong"] = {
            "che_do": "tuy_chinh",
            "tan_suat_quet": "cac_thu",
            "thu_quet": [1, 4],
            "dong_bo_google": False,
            "kiem_index_url_moi": False,
            "phan_tich_google_tuan": False,
            "kiem_index_tuan": False,
            "do_cwv_tuan": False,
            "do_cwv_thang": False,
            "bao_cao_thang": False,
        }
        expect(
            _td_t.due_jobs(date(2026, 11, 9), {}, cfg=_cfg_days) == []       # Thứ Hai
            and _td_t.due_jobs(date(2026, 11, 10), {}, cfg=_cfg_days) == ["quet"]  # Thứ Ba
            and _td_t.due_jobs(date(2026, 11, 10), {"quet_ngay": "2026-11-10"}, cfg=_cfg_days) == []
            and _td_t.due_jobs(date(2026, 11, 13), {}, cfg=_cfg_days) == ["quet"], # Thứ Sáu
            "chế độ 'tuy_chinh' (quét theo các thứ chỉ định T3, T6 và tắt đồng bộ Google) hoạt động chính xác",
        )

        _cfg_monthly_q = copy.deepcopy(_cfg_days)
        _cfg_monthly_q["lich_tu_dong"]["tan_suat_quet"] = "hang_thang"
        _cfg_monthly_q["lich_tu_dong"]["ngay_quet_thang"] = 15
        expect(
            _td_t.due_jobs(date(2026, 11, 14), {}, cfg=_cfg_monthly_q) == []
            and _td_t.due_jobs(date(2026, 11, 15), {}, cfg=_cfg_monthly_q) == ["quet"]
            and _td_t.due_jobs(date(2026, 11, 20), {"quet_thang": "2026-11"}, cfg=_cfg_monthly_q) == [],
            "chế độ 'tuy_chinh' (quét 1 lần/tháng từ ngày 15) hoạt động chính xác",
        )
    finally:
        if _old_env_var is None:
            os.environ.pop("SEO_ENV_FILE", None)
        else:
            os.environ["SEO_ENV_FILE"] = _old_env_var
finally:
    store.DB_PATH = _old_db_d2
    shutil.rmtree(_tmp_d2, ignore_errors=True)

print("Tối ưu Sitemap đa nền tảng, Schema lồng nhau, Gần trùng danh mục & Lịch tự động:")
from seo.cau_truc import near_duplicates as _near_dup  # noqa: E402

# 1. Sitemap: tự đọc từ robots.txt & dò /sitemap.xml khi /sitemap_index.xml trả 404 (không báo 404 giả)
_xml_urlset = (
    b'<?xml version="1.0" encoding="UTF-8"?>'
    b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    b'<url><loc>https://example.com/</loc></url>'
    b'<url><loc>https://example.com/bang-gia/</loc></url>'
    b'</urlset>'
)


class _FakeSmCrawler(Crawler):
    def __init__(self, cfg_obj, responses):
        super().__init__(cfg_obj, "live")
        self._responses = responses

    def fetch(self, url, method="GET", max_hops=5):
        st_code, body = self._responses.get(url, (404, b""))
        resp = SimpleNamespace(status_code=st_code, content=body, text=body.decode("utf-8", "ignore"), headers={})
        return {"url": url, "status": st_code, "error": None, "chain": [], "final_url": url, "ms": 10, "resp": resp}


_sm_c1 = _FakeSmCrawler(cfg, {
    B + "/sitemap_index.xml": (404, b"Not Found"),
    B + "/sitemap.xml": (200, _xml_urlset),
})
_u1, _err1 = _sm_c1.read_sitemaps(robots_text="User-agent: *\nAllow: /\n")
expect(
    _u1 == [B + "/", B + "/bang-gia/"] and _err1 == [],
    "website dùng /sitemap.xml (không có /sitemap_index.xml) tự nhận diện đủ URL và 0 lỗi 404 giả",
)

_sm_c2 = _FakeSmCrawler(cfg, {
    B + "/custom-sitemap.xml": (200, _xml_urlset),
})
_u2, _err2 = _sm_c2.read_sitemaps(robots_text=f"User-agent: *\nSitemap: {B}/custom-sitemap.xml\n")
expect(
    _u2 == [B + "/", B + "/bang-gia/"] and _err2 == [],
    "tự động đọc đúng URL Sitemap khai báo trong /robots.txt",
)

# 2. Schema Organization lồng trong publisher / author của BlogPosting chuẩn Google Rich Results
_blog_schema = {
    "@context": "https://schema.org",
    "@type": "BlogPosting",
    "headline": "Hướng dẫn quản trị dữ liệu doanh nghiệp",
    "datePublished": "2026-11-20T08:00:00Z",
    "dateModified": "2026-11-20T08:00:00Z",
    "image": B + "/img/cover.webp",
    "inLanguage": "vi",
    "author": {"@type": "Organization", "name": "Ban biên tập Acme", "url": B},
    "publisher": {
        "@type": "Organization",
        "name": "Acme Corp",
        "logo": {"@type": "ImageObject", "url": B + "/logo.png"},
    },
}
expect(
    validate_schema([_blog_schema], {"path": "/blog/huong-dan/"}, cfg) == [],
    "Organization lồng trong publisher/author của BlogPosting không báo lỗi giả thiếu url / sameAs / contactPoint",
)
_standalone_bad_org = {"@context": "https://schema.org", "@type": "Organization", "name": "Acme Corp"}
expect(
    any(x[1] == "schema-thieu-bat-buoc" for x in validate_schema([_standalone_bad_org], {"path": "/"}, cfg)),
    "Organization độc lập cấp website thiếu url vẫn báo lỗi bắt buộc chuẩn xác",
)

# 3. Nội dung gần trùng: bỏ qua cặp trang danh mục Blog (/en/blog/ ↔ /en/blog/knowledge/) và cặp hreflang đa vùng
_dup_body = " ".join(f"enterprise workflow automation guide item{i} cloud analytics platform overview" for i in range(40))
_cat_pages = {
    B + "/en/blog/": page("/en/blog/", _main_text=_dup_body, schema_types=["CollectionPage"]),
    B + "/en/blog/knowledge/": page("/en/blog/knowledge/", _main_text=_dup_body + " category archive", schema_types=["CollectionPage"]),
    B + "/en/blog/article-one/": page("/en/blog/article-one/", _main_text=_dup_body, schema_types=["BlogPosting"]),
    B + "/en/blog/article-two/": page("/en/blog/article-two/", _main_text=_dup_body + " extra note", schema_types=["BlogPosting"]),
}
_cat_dups = [(a, b) for a, b, _ in _near_dup(_cat_pages, 0.6)]
expect(
    (B + "/en/blog/", B + "/en/blog/knowledge/") not in _cat_dups
    and (B + "/en/blog/article-one/", B + "/en/blog/article-two/") in _cat_dups,
    "không báo nhầm gần trùng giữa 2 trang danh mục Blog, vẫn bắt đúng 2 bài viết trùng nội dung",
)

# 4. Lịch tự động: không gọi trùng sync() khi bước dong_bo vừa chạy xong, và dừng sớm các bước GSC khi thiếu quyền
from seo import tu_dong as _td_opt  # noqa: E402
from seo.google_api import GoogleError as _GError  # noqa: E402

_tmp_td_opt = Path(tempfile.mkdtemp(prefix="seo-td-opt-"))
_old_td_st, _old_td_lg = _td_opt.STATE, _td_opt.LOG
try:
    _td_opt.STATE = _tmp_td_opt / "tu-dong.json"
    _td_opt.LOG = _tmp_td_opt / "tu-dong.jsonl"
    import seo.google_sync as _gs_mod
    import seo.core as _core_mod
    import seo.bao_cao as _bc_mod

    _orig_sync = _gs_mod.sync
    _orig_gsearch = _core_mod.google_search
    _orig_td_gsearch = _td_opt.google_search
    _orig_bc_cap_nhat = _bc_mod.cap_nhat
    _sync_calls = []
    _gsearch_dosync = []
    try:
        def _fake_sync(_c, progress=None, today=None):
            _sync_calls.append("sync")
            return {"gsc": ("2026-11-20", "2026-11-27", 10)}

        def _fake_gsearch(days=None, month=None, cur=None, compare="Kỳ liền trước", custom_prev=None, progress=None, do_sync=True):
            _gsearch_dosync.append(do_sync)
            if do_sync:
                _sync_calls.append("gsearch_sync")
            return (
                {"ky": ["2026-11-01", "2026-11-28"], "ky_truoc": ["2026-10-04", "2026-10-31"], "base": B, "gsc": {"cur": {}, "prev": {}}},
                {"tong": {"cur": {"clicks": 10, "impressions": 100, "ctr": 0.1, "position": 5.0}}, "issues": []},
            )

        _gs_mod.sync = _fake_sync
        _core_mod.google_search = _fake_gsearch
        _td_opt.google_search = _fake_gsearch
        _bc_mod.cap_nhat = lambda *a, **kw: []

        import seo.excel as _ex_mod
        _orig_ex_g = _ex_mod.export_google
        _ex_mod.export_google = lambda *a, **kw: _tmp_td_opt / "fake.xlsx"
        try:
            _td_opt.run(jobs=["dong_bo", "google"], today=date(2026, 11, 28), log=lambda *a: None, cfg=cfg)
            expect(
                _sync_calls == ["sync"] and _gsearch_dosync == [False],
                "lịch tự động tái sử dụng dữ liệu vừa đồng bộ (do_sync=False), không gọi API Google lặp 2 lần",
            )

            _api_attempts = []

            def _fail_perm_sync(_c, progress=None, today=None):
                _api_attempts.append("dong_bo")
                raise _GError("Search Console chưa cấp quyền cho bot@example.iam.gserviceaccount.com")

            _gs_mod.sync = _fail_perm_sync
            _entry_perm = _td_opt.run(jobs=["dong_bo", "google", "index"], today=date(2026, 11, 28), log=lambda *a: None, cfg=cfg)
            expect(
                _api_attempts == ["dong_bo"]
                and all(r["ket_qua"] == "loi" and "chưa cấp quyền" in r.get("loi_chay", "") for r in _entry_perm["viec"]),
                "khi dự án chưa cấp quyền Search Console, các bước GSC sau dừng sớm tức thì không gọi lặp lại API",
            )
        finally:
            _ex_mod.export_google = _orig_ex_g
    finally:
        _gs_mod.sync = _orig_sync
        _core_mod.google_search = _orig_gsearch
        _td_opt.google_search = _orig_td_gsearch
        _bc_mod.cap_nhat = _orig_bc_cap_nhat
finally:
    _td_opt.STATE, _td_opt.LOG = _old_td_st, _old_td_lg
    shutil.rmtree(_tmp_td_opt, ignore_errors=True)

print("AI tạo sinh (URL được AI trích dẫn) & GA4 mở rộng (Thu nạp người dùng, Sự kiện, Tỷ lệ thoát):")
from seo import ai_tao_sinh as _ats_t  # noqa: E402
from seo.google_api import _ga4_filter_expr  # noqa: E402
from seo.google_data import analyze as _analyze_t  # noqa: E402
from seo.google_sync import ai_series as _ai_series_t, build_data as _bdata_t  # noqa: E402
from seo.excel import (ai_cited_urls_table as _ai_urls_tbl, ai_platforms_table as _ai_plats_tbl,  # noqa: E402
                       ga4_channels_table as _ga4_ch_tbl, ga4_events_table as _ga4_ev_tbl,
                       ga4_user_acquisition_table as _ga4_ua_tbl)

_or_f = _ga4_filter_expr(("or", [("sessionDefaultChannelGroup", "exact", "AI Assistant"), ("sessionSource", "regex", ".*chatgpt.*")]))
expect("orGroup" in _or_f and len(_or_f["orGroup"]["expressions"]) == 2,
       "bộ lọc GA4 hỗ trợ orGroup (kết hợp kênh AI Assistant + nguồn AI regex)")

_tmp_ai = Path(tempfile.mkdtemp(prefix="seo-ai-ga4-"))
_old_db_ai = store.DB_PATH
try:
    store.DB_PATH = _tmp_ai / "seo.db"
    import seo.google_sync as _gs_ai
    with _gs_ai._con() as _cai:
        _cai.execute("INSERT INTO dong_bo VALUES ('gsc', '2026-11-01', '2026-11-28', '2026-11-29T08:00:00', 'https://example.com/')")
        _cai.execute("INSERT INTO dong_bo VALUES ('ga4', '2026-11-01', '2026-11-28', '2026-11-29T08:00:00', '999')")
        _cai.execute("INSERT INTO dong_bo VALUES ('ga4_mr', '2026-11-01', '2026-11-28', '2026-11-29T08:00:00', '999')")
        _cai.execute("INSERT INTO gsc_ngay VALUES ('2026-11-20', 'tong', '', '', 25, 400, 3200.0)")
        _cai.execute("INSERT INTO gsc_ngay VALUES ('2026-11-20', 'trang', 'https://example.com/en/pricing/', '', 12, 180, 900.0)")
        _cai.execute("INSERT INTO gsc_ngay VALUES ('2026-11-20', 'tk', 'https://example.com/en/pricing/', 'how to choose cloud analytics software for enterprise', 8, 120, 600.0)")
        # GA4 cơ bản & mở rộng
        _cai.execute("INSERT INTO ga4_ngay VALUES ('2026-11-20', 'kenh', 'Organic Search', '', 100, 80, 75, 18.0)")
        _cai.execute("INSERT INTO ga4_ngay VALUES ('2026-11-20', 'ai', 'chatgpt.com', '/en/pricing?utm_source=chatgpt.com', 6, 5, 5, 2.0)")
        _cai.execute("INSERT INTO ga4_ngay VALUES ('2026-11-21', 'ai', 'gemini.google.com', '/', 4, 4, 3, 1.0)")
        _cai.execute("INSERT INTO ga4_mo_rong VALUES ('2026-11-20', 'tong_ngay', '', '', '', 200, 150, 110, 140, 30.0, 1250, 9600.0, 480)")
        _cai.execute("INSERT INTO ga4_mo_rong VALUES ('2026-11-20', 'thu_nap_luu_luong', 'Organic Search', '', '', 100, 80, 60, 75, 18.0, 620, 5400.0, 0)")
        _cai.execute("INSERT INTO ga4_mo_rong VALUES ('2026-11-20', 'thu_nap_nguoi_dung', 'Organic Search', '', '', 95, 80, 65, 72, 16.0, 590, 5100.0, 0)")
        _cai.execute("INSERT INTO ga4_mo_rong VALUES ('2026-11-20', 'su_kien', 'page_view', '', '', 0, 150, 0, 0, 0.0, 480, 0.0, 0)")
        _cai.execute("INSERT INTO ga4_mo_rong VALUES ('2026-11-20', 'su_kien', 'cta_click', '', '', 0, 24, 0, 0, 30.0, 30, 0.0, 0)")
        _cai.execute("INSERT INTO ga4_mo_rong VALUES ('2026-11-20', 'ai_chi_tiet', 'chatgpt.com', '/en/pricing?utm_source=chatgpt.com', 'AI Assistant', 6, 5, 4, 5, 2.0, 42, 420.0, 0)")
        _cai.execute("INSERT INTO ga4_mo_rong VALUES ('2026-11-21', 'ai_chi_tiet', 'gemini.google.com', '/', 'Referral', 4, 4, 3, 3, 1.0, 28, 240.0, 0)")

    _d_ai = _bdata_t(cfg, (date(2026, 11, 15), date(2026, 11, 28)), prev=None)
    _fake_crawl = make_run([page("/"), page("/en/pricing/", title="Enterprise Pricing Plans")])
    _an_ai = _analyze_t(_d_ai, cfg, crawl_run=_fake_crawl)
    _t_ai = _an_ai["tong"]
    expect(
        _t_ai["ga4_users"] == 150
        and _t_ai["ga4_new_users"] == 110
        and int(_t_ai["ga4_key_events"]) == 30
        and _t_ai["ga4_events"] == 1250
        and abs(_t_ai["ga4_bounce_rate"] - 0.30) < 1e-6
        and _t_ai["ai"] == 10
        and _t_ai["ai_urls"] == 2,
        "tổng hợp chính xác Tổng người dùng (150), Người dùng mới (110), Sự kiện quan trọng (30), Tổng sự kiện (1250), Tỷ lệ thoát (30%) & AI (10 phiên, 2 URL)",
    )

    _res_ai = _ats_t.phan_tich_ai_tao_sinh(_d_ai, _an_ai, cfg=cfg, crawl_run=_fake_crawl, has_compare=False)
    expect(
        len(_res_ai["url_trich_dan"]) == 2
        and _res_ai["url_trich_dan"][0]["path"] == "/en/pricing/"
        and "ChatGPT (OpenAI)" in _res_ai["url_trich_dan"][0]["nen_tang"]
        and _res_ai["url_trich_dan"][0]["gsc_clicks"] == 12,
        "chuẩn hoá URL được AI trích dẫn (/en/pricing?utm_source=... → /en/pricing/), nhận diện nền tảng ChatGPT & ghép số liệu GSC",
    )
    expect(
        len(_res_ai["truy_van_hoi_thoai"]) == 1 and _res_ai["truy_van_hoi_thoai"][0]["da_co_ai"] is True,
        "nhận diện truy vấn câu hỏi hội thoại trên GSC và đánh dấu URL đã có khách từ AI",
    )

    _ch_df = _ga4_ch_tbl(_an_ai)
    _ua_df = _ga4_ua_tbl(_an_ai)
    _ev_df = _ga4_ev_tbl(_an_ai, chi_quan_trong=False)
    _au_df = _ai_urls_tbl(_res_ai, has_prev=False, co_mo_rong=True)
    _ap_df = _ai_plats_tbl(_res_ai, has_prev=False, co_mo_rong=True)
    expect(
        "Kỳ trước" not in _ch_df.columns and "Tỷ lệ thoát %" in _ch_df.columns and "Tổng sự kiện" in _ch_df.columns,
        "khi chọn 'Không so sánh', bảng GA4 tự ẩn cột Kỳ trước / ± (không báo 'mới' giả) và hiển thị đủ Tỷ lệ thoát %, Tổng sự kiện",
    )
    expect(len(_ua_df) == 1 and _ua_df.iloc[0]["Người dùng mới"] == 65, "bảng Thu nạp người dùng mới (User Acquisition) chính xác")
    expect(len(_ev_df) == 2 and int(_ev_df["Tổng số sự kiện"].sum()) == 510, "bảng Toàn bộ sự kiện & Sự kiện quan trọng chính xác")
    expect(len(_au_df) == 2 and len(_ap_df) == 2, "bảng Danh sách URL được AI trích dẫn & Nền tảng AI tạo sinh chính xác")

    _w_ai = _ai_series_t(_res_ai["ai_ngay"], "Tuần")
    expect(sum(x["sessions"] for x in _w_ai) == 10 and max(x["so_url"] for x in _w_ai) == 2,
           "gộp chuỗi biểu đồ AI tạo sinh & số URL được trích dẫn theo Tuần chính xác")

    _cid, _cerr = _ats_t.add_citation("https://example.com/en/pricing", "Google AI Overviews", truy_van="cloud pricing", ngay="2026-11-28")
    _clist = _ats_t.list_citations()
    expect(_cid is not None and not _cerr and len(_clist) == 1 and _clist[0]["url"] == "/en/pricing/",
           "Sổ ghi nhận URL được AI trích dẫn (bao gồm AI Overviews Zero-click) lưu & chuẩn hoá URL chính xác")
    _ats_t.delete_citations([_cid])
    expect(len(_ats_t.list_citations()) == 0, "xoá mục ghi nhận trích dẫn AI hoạt động chính xác")
finally:
    store.DB_PATH = _old_db_ai
    shutil.rmtree(_tmp_ai, ignore_errors=True)

# ============================================================== Kiểm thử tạo sớm Báo cáo trước bước CWV & chạy tiếp lịch bị ngắt giữa chừng
print("\n=== Tạo sớm Báo cáo trước bước CWV & chạy tiếp lịch tự động khi bị ngắt ===")
from unittest.mock import patch as _patch_td  # noqa: E402
from seo import tu_dong as _td_early  # noqa: E402

_st_half = {
    "tuan": "2026-W48", "thang": "2026-10", "cwv_thang": "2026-11",
    "quet_ngay": "2026-11-30", "quet_tuan": "2026-W49", "quet_thang": "2026-11",
    "google_tuan": "2026-W49", "index_tuan": "2026-W49", "cwv_tuan": "2026-W48",
}
_due_half = _td_early.due_jobs(date(2026, 11, 30), _st_half, cfg=cfg)
expect(
    _due_half == ["url_moi", "dong_bo", "cwv"],
    "lịch mặc định bị ngắt lúc đang đo CWV: chạy lại trong ngày không quét lại site / không gọi lại GSC & URL Inspection đã xong",
)

_tmp_td_dir = Path(tempfile.mkdtemp(prefix="seo-td-early-"))
_old_td_state, _old_td_log = _td_early.STATE, _td_early.LOG
try:
    _td_early.STATE = _tmp_td_dir / "tu-dong.json"
    _td_early.LOG = _tmp_td_dir / "tu-dong.jsonl"
    _order_events = []

    def _fake_sync(_c):
        _order_events.append("dong_bo")
        return {}

    def _fake_bc_cap_nhat(*a, **kw):
        _order_events.append("bao_cao")
        return ["ngày 30/11", "tuần 23/11"]

    def _fake_cwv_boom(*a, **kw):
        _order_events.append("cwv_start")
        raise RuntimeError("Giả lập tiến trình bị ngắt lúc đo CWV")

    _cfg_no_notify = copy.deepcopy(cfg)
    _cfg_no_notify["lich_tu_dong"] = {"che_do": "mac_dinh", "gui_thong_bao": False}
    with _patch_td("seo.google_sync.sync", side_effect=_fake_sync), \
         _patch_td("seo.bao_cao.cap_nhat", side_effect=_fake_bc_cap_nhat), \
         _patch_td("seo.tu_dong.measure_cwv", side_effect=_fake_cwv_boom), \
         _patch_td("seo.store.prune_plan", return_value=[]):
        _td_early.run(jobs=["dong_bo", "cwv"], today=date(2026, 11, 30), log=lambda *a: None, cfg=_cfg_no_notify)

    expect(
        _order_events[:3] == ["dong_bo", "bao_cao", "cwv_start"] and _order_events.count("bao_cao") == 2,
        "tu_dong.run tạo Báo cáo Ngày/Tuần/Tháng ngay sau bước đồng bộ (trước khi đo CWV) và cập nhật lại cuối phiên",
    )
finally:
    _td_early.STATE, _td_early.LOG = _old_td_state, _old_td_log
    shutil.rmtree(_tmp_td_dir, ignore_errors=True)

# ============================================================== Kiểm thử 3 nâng cấp mới: Thu gọn DB (10 ngày) · Cơ hội Internal Link · Chẩn đoán AI Overviews / Snippet
print("\n=== Thu gọn dung lượng DB (giữ 10 ngày) · Cơ hội Internal Link · Chẩn đoán AI Overviews & Đoạn trích ===")
from seo import lien_ket as _lk_t, ai_tao_sinh as _aio_t  # noqa: E402
from seo.google_data import analyze as _gd_analyze_t  # noqa: E402
from seo.excel import ai_snippet_opps_table as _sn_tbl_t, ai_zero_click_table as _zc_tbl_t, internal_link_opps_table as _il_tbl_t  # noqa: E402

_tmp_3up = Path(tempfile.mkdtemp(prefix="seo-3up-"))
_old_db_3up = store.DB_PATH
try:
    store.DB_PATH = _tmp_3up / "seo.db"
    _big_html = "<html><body><main><p>" + ("Nội dung mô phỏng dữ liệu HTML trang web dài để đo nén SQLite. " * 900) + "</p></main></body></html>"

    def _mk_heavy_run(started_iso, note="", da_quet_full=True):
        p_h = page(
            "/",
            _text="Văn bản thử nghiệm dung lượng " * 500,
            _html=_big_html + started_iso,
        )
        dq = {"anh": True, "tai_nguyen": True, "link_ngoai": da_quet_full, "tim_link_noi_bo": True}
        r_obj = make_run([p_h], started=started_iso, finished=started_iso, ghi_chu=note, da_quet=dq)
        return store.save_run(r_obj, [])

    _id_old_clean = _mk_heavy_run("2026-11-01T08:30:00")                        # > 10 ngày, không ghi chú → SẼ dọn page_sources
    _id_old_note = _mk_heavy_run("2026-11-05T08:30:00", note="Mốc đối chiếu")   # > 10 ngày nhưng CÓ ghi chú → GIỮ
    _id_old_part = _mk_heavy_run("2026-11-08T08:30:00", da_quet_full=False)     # > 10 ngày nhưng chờ Quét bổ sung → GIỮ
    _id_recent_6d = _mk_heavy_run("2026-11-24T08:30:00")                        # Trong 10 ngày gần nhất → GIỮ
    _id_today = _mk_heavy_run("2026-11-30T08:30:00")                            # Hôm nay → GIỮ

    _pol_10d = {"giu_moi_ban_ngay": 30, "sau_do": "tuan", "giu_ma_nguon_ngay": 10}
    _to_clean_ids = store.source_prune_ids(_pol_10d, today=date(2026, 11, 30))
    expect(
        _to_clean_ids == [_id_old_clean],
        "source_prune_ids (giữ 10 ngày): chỉ dọn bản cũ > 10 ngày bình thường, bảo vệ đủ bản trong 10 ngày + bản có ghi chú + bản chờ quét bổ sung",
    )
    _cp_res = store.compact_db(_pol_10d, today=date(2026, 11, 30), delete_old_runs=False, run_vacuum=True)
    expect(
        _cp_res["cleaned_src_runs"] == 1
        and store.get_page_sources(_id_old_clean) == {}
        and bool(store.get_page_sources(_id_recent_6d))
        and bool(store.get_page_sources(_id_old_note))
        and bool(store.get_page_sources(_id_old_part))
        and store.get_run(_id_old_clean) is not None,
        "compact_db dọn sạch page_sources cũ + chạy VACUUM an toàn mà vẫn giữ nguyên 100% bản ghi runs/pages lịch sử",
    )

    # 2. Kiểm thử Cơ hội Internal Link tự động theo từ khoá đích
    from seo import tu_khoa as _tk_3up
    _bo_il = _tk_3up.add_set("Bộ Giải pháp Đám mây", "vn", 10)
    _tk_3up.add_keywords_bulk(_bo_il, "bảng giá phần mềm đám mây", "chinh_xac", "/bang-gia/")

    _p_pricing = page(
        "/bang-gia/",
        title="Bảng giá phần mềm đám mây Acme",
        h1=["Bảng giá phần mềm đám mây"],
        mo_bai=(
            "Bảng giá phần mềm đám mây Acme cung cấp bốn gói dịch vụ linh hoạt từ cơ bản đến doanh nghiệp lớn, "
            "minh bạch chi phí theo tháng và năm, kèm bảng đối chiếu tính năng chi tiết giúp đội ngũ dễ dàng lựa chọn giải pháp tối ưu nhất."
        ),
        h2_texts=["Bảng so sánh giá phần mềm đám mây theo gói", "Câu hỏi thường gặp về chi phí?"],
        list_count=2,
        table_count=1,
        _html="<html><body><main><h1>Bảng giá</h1><p>Tham khảo chi tiết các gói cước dịch vụ linh hoạt cho doanh nghiệp.</p></main></body></html>",
    )
    _p_blog_opp = page(
        "/blog/kinh-nghiem-trien-khai/",
        title="Kinh nghiệm triển khai hệ thống cho doanh nghiệp",
        internal_links=[B + "/"],
        link_vi_tri={B + "/": "noi_dung"},
        _html=(
            "<html><body><main><p>Trước khi ký hợp đồng, doanh nghiệp nên đối chiếu kỹ "
            "bảng giá phần mềm đám mây giữa các nhà cung cấp để tối ưu ngân sách vận hành.</p></main></body></html>"
        ),
    )
    _p_blog_linked = page(
        "/blog/bai-da-co-link/",
        internal_links=[B + "/bang-gia/"],
        link_vi_tri={B + "/bang-gia/": "noi_dung"},
        _html="<html><body><main><p>Xem chi tiết bảng giá phần mềm đám mây tại đây.</p></main></body></html>",
    )
    _p_blog_anchor_used = page(
        "/blog/da-gan-link-khac/",
        internal_links=[B + "/"],
        link_vi_tri={B + "/": "noi_dung"},
        _html='<html><body><main><p>Tham khảo <a href="/khac/">bảng giá phần mềm đám mây</a> chi tiết.</p></main></body></html>',
    )
    _p_policy = page(
        "/chinh-sach/dieu-khoan/",
        internal_links=[B + "/"],
        link_vi_tri={B + "/": "noi_dung"},
        _html="<html><body><main><p>Điều khoản áp dụng theo bảng giá phần mềm đám mây hiện hành.</p></main></body></html>",
    )
    _il_run = make_run([_p_pricing, _p_blog_opp, _p_blog_linked, _p_blog_anchor_used, _p_policy])
    _il_id = store.save_run(_il_run, [])
    _il_loaded = store.get_run(_il_id)
    _il_out = _lk_t.co_hoi_chen_link(_il_loaded, cfg=cfg, nguon_chon=["tu_khoa"])
    _il_pairs = [(r["src_path"], r["dst_path"]) for r in _il_out["co_hoi"]]
    expect(
        _il_pairs == [("/blog/kinh-nghiem-trien-khai/", "/bang-gia/")]
        and "«bảng giá phần mềm đám mây»" in _il_out["co_hoi"][0]["trich_doan"]
        and len(_il_tbl_t(_il_out["co_hoi"])) == 1,
        "co_hoi_chen_link bắt đúng bài viết chứa từ khoá chưa gắn link, loại trừ bài đã link nội dung, chữ nằm sẵn trong thẻ <a> và trang Chính sách",
    )

    # 3. Kiểm thử Chẩn đoán gián tiếp AI Overviews / Zero-click & Chấm cấu trúc Đoạn trích
    _gsc_aio_data = {
        "base": B,
        "ky": ["2026-11-01", "2026-11-28"],
        "ky_truoc": ["2026-10-04", "2026-10-31"],
        "gsc": {
            "cur": {
                "tong": [{"clicks": 20, "impressions": 400, "ctr": 0.05, "position": 2.5}],
                "trang": [{"page": B + "/bang-gia/", "clicks": 20, "impressions": 400, "ctr": 0.05, "position": 2.5}],
                "tu_khoa": [
                    {"query": "so sánh bảng giá phần mềm đám mây tốt nhất", "clicks": 12, "impressions": 240, "ctr": 0.05, "position": 2.2},
                ],
                "tu_khoa_trang": [
                    {"query": "so sánh bảng giá phần mềm đám mây tốt nhất", "page": B + "/bang-gia/", "clicks": 12, "impressions": 240, "ctr": 0.05, "position": 2.2},
                ],
            },
            "prev": {
                "tong": [{"clicks": 38, "impressions": 220, "ctr": 0.1727, "position": 2.3}],
                "trang": [{"page": B + "/bang-gia/", "clicks": 38, "impressions": 220, "ctr": 0.1727, "position": 2.3}],
                "tu_khoa": [
                    {"query": "so sánh bảng giá phần mềm đám mây tốt nhất", "clicks": 38, "impressions": 220, "ctr": 0.1727, "position": 2.3},
                ],
                "tu_khoa_trang": [],
            },
        },
        "ga4": {"cur": {}, "prev": {}},
    }
    _an_aio = _gd_analyze_t(_gsc_aio_data, cfg, crawl_run=_il_loaded)
    _aio_res = _aio_t.phan_tich_ai_tao_sinh(_gsc_aio_data, _an_aio, cfg=cfg, crawl_run=_il_loaded, has_compare=True)
    expect(
        any(i["ma"] == "gsc-nghi-ai-zero-click" and i["url"] == "/bang-gia/" for i in _an_aio["issues"])
        and len(_aio_res["nghi_zero_click"]) == 1
        and len(_zc_tbl_t(_aio_res, has_prev=True)) == 1,
        "phát hiện từ khoá Top 1–5 giữ hạng (2.3 → 2.2) nhưng CTR sụt mạnh 17.3% → 5.0% nghi do AI Overviews / Zero-click hút nhấp",
    )
    expect(
        len(_aio_res["co_hoi_doan_trich"]) == 1
        and _aio_res["co_hoi_doan_trich"][0]["diem_cau_truc"] in (3, 4)
        and len(_sn_tbl_t(_aio_res)) == 1,
        "chấm điểm cấu trúc HTML sẵn sàng chiếm Đoạn trích (Featured Snippet & AI Overviews) cho truy vấn Top 1–10",
    )
finally:
    store.DB_PATH = _old_db_3up
    shutil.rmtree(_tmp_3up, ignore_errors=True)

# ============================================================== Kiểm thử Search Intent (Hybrid 2 lớp + Đa dự án + Gemini mock)
print("\n=== Search Intent (Lớp 1 Quy tắc VI/EN đa dự án · Lớp 2 Gemini API cache · Khoá tay · Lệch Intent) ===")
from seo import search_intent as _si_t  # noqa: E402
from seo import excel as _ex_si  # noqa: E402

_cfg_si_a = {
    "sites": {"live": {"ten": "Shop A", "base": "https://acmeshop.vn", "verify_ssl": True}},
    "google": {"tu_khoa_thuong_hieu": r"acme\s*shop|acmeshop", "gemini_model": "gemini-3.5-flash-lite"},
}
_brx_a = _si_t._build_brand_regex(_cfg_si_a)
expect(_si_t.phan_loai_quy_tac("acmeshop đăng nhập", "", _brx_a)[0] == "navigational",
       "Lớp 1 nhận diện Navigational theo thương hiệu / domain của dự án bất kỳ")
expect(_si_t.phan_loai_quy_tac("acmeshop bảng giá", "", _brx_a)[0] == "transactional",
       "Lớp 1 nhận diện Transactional khi thương hiệu đi kèm nhu cầu giá / mua")
expect(_si_t.phan_loai_quy_tac("best photo editing software vs lightroom", "", _brx_a)[0] == "commercial",
       "Lớp 1 nhận diện Commercial tiếng Anh (best / vs)")
expect(_si_t.phan_loai_quy_tac("cách chụp ảnh nội thất đẹp", "", _brx_a)[0] == "informational",
       "Lớp 1 nhận diện Informational tiếng Việt (cách / hướng dẫn)")
expect(_si_t.phan_loai_quy_tac("gói doanh nghiệp", "Bảng giá", _brx_a)[0] == "transactional",
       "Lớp 1 dùng tín hiệu loại trang đích (Bảng giá → Transactional) cho truy vấn trung tính")

_err_sec = _si_t.sanitize_ai_error("HTTP 403 key=AIzaSySecretKey1234567890abcd", api_key="AIzaSySecretKey1234567890abcd")
expect("AIzaSy" not in _err_sec and "***" in _err_sec,
       "sanitize_ai_error ẩn tuyệt đối GEMINI_API_KEY trong thông báo lỗi")

_tmp_si = Path(tempfile.mkdtemp(prefix="seo-intent-"))
_old_db_si = store.DB_PATH
try:
    store.DB_PATH = _tmp_si / "seo.db"
    import seo.google_sync as _gs_si
    with _gs_si._con() as _csi:
        _csi.execute("INSERT INTO gsc_ngay VALUES ('2026-12-01', 'tk', 'https://acmeshop.vn/blog/meo-chup/', 'mua gói chỉnh ảnh giá rẻ', 5, 100, 400.0)")
        _csi.execute("INSERT INTO gsc_ngay VALUES ('2026-12-01', 'tk', 'https://acmeshop.vn/bang-gia/', 'cách cài đặt phần mềm là gì', 2, 60, 300.0)")
        _csi.execute("INSERT INTO gsc_ngay VALUES ('2026-12-02', 'tk', 'https://acmeshop.vn/', 'acmeshop', 20, 80, 100.0)")
        _csi.execute("INSERT INTO gsc_ngay VALUES ('2026-12-02', 'tk', 'https://acmeshop.vn/san-pham/', 'so sánh phần mềm chỉnh ảnh tốt nhất', 8, 90, 450.0)")

    _res_si1 = _si_t.phan_tich_intent((date(2026, 12, 1), date(2026, 12, 5)), prev=None, cfg=_cfg_si_a, min_imp=10)
    expect(
        _res_si1["co_du_lieu"]
        and len(_res_si1["tong_hop"]) == 4
        and len(_res_si1["chi_tiet"]) == 4
        and any(x["query"] == "mua gói chỉnh ảnh giá rẻ" and x["lech_muc"] == "canh_bao" for x in _res_si1["lech_intent"])
        and any(x["query"] == "cách cài đặt phần mềm là gì" and x["lech_muc"] == "thong_tin" for x in _res_si1["lech_intent"]),
        "phát hiện chính xác Lệch Intent ưu tiên (Transactional đổ về Blog) & ghi nhận (Informational đổ về Bảng giá)",
    )

    # Khoá tay 1 từ khoá
    _si_t.luu_intent_thu_cong("so sánh phần mềm chỉnh ảnh tốt nhất", "transactional", "Khách hay mua từ khoá này")

    # Mock Gemini API (test fallback 404 model + trả JSON + không ghi đè khoá tay)
    class _FakeResp:
        def __init__(self, code, payload):
            self.status_code = code
            self._payload = payload
            self.text = str(payload)

        def json(self):
            return self._payload

    class _FakeSess:
        def __init__(self):
            self.calls = []

        def post(self, url, headers=None, json=None, timeout=30):
            self.calls.append((url, headers))
            if "gemini-3.5-flash-lite" in url:
                return _FakeResp(404, {"error": {"message": "model not found"}})
            return _FakeResp(200, {
                "candidates": [{"content": {"parts": [{"text": (
                    '[{"q": "mua gói chỉnh ảnh giá rẻ", "intent": "transactional", "reason": "Nhu cầu mua trực tiếp"},'
                    '{"q": "acmeshop", "intent": "navigational", "reason": "Tìm thương hiệu"},'
                    '{"q": "so sánh phần mềm chỉnh ảnh tốt nhất", "intent": "informational", "reason": "Không được ghi đè"}]'
                )}]}}]
            })

    _fsess = _FakeSess()
    _res_gem = _si_t.cham_bang_gemini(
        _res_si1["chi_tiet"], cfg=_cfg_si_a, api_key="AIzaFakeTestKey1234567890",
        session=_fsess, sleep_fn=lambda *_: None,
    )
    expect(
        _res_gem["ok"] and _res_gem["da_cham"] == 2 and _res_gem["model"] == "gemini-2.5-flash-lite"
        and all("x-goog-api-key" in h and "key=" not in u for u, h in _fsess.calls),
        "Gemini Lớp 2 truyền key qua Header (không trên URL), tự fallback khi model 404 & lưu cache vào seo.db",
    )
    _res_si2 = _si_t.phan_tich_intent((date(2026, 12, 1), date(2026, 12, 5)), prev=None, cfg=_cfg_si_a, min_imp=10)
    _by_q2 = {x["query"]: x for x in _res_si2["chi_tiet"]}
    expect(
        _by_q2["so sánh phần mềm chỉnh ảnh tốt nhất"]["nguon"] == "thu_cong"
        and _by_q2["so sánh phần mềm chỉnh ảnh tốt nhất"]["intent"] == "transactional"
        and _by_q2["mua gói chỉnh ảnh giá rẻ"]["nguon"] == "gemini",
        "từ khoá đã khoá thủ công không bị Gemini ghi đè; từ khoá Gemini được đọc lại từ cache",
    )
    expect(
        len(_ex_si.search_intent_summary_table(_res_si2)) == 4
        and len(_ex_si.search_intent_detail_table(_res_si2)) == 4
        and len(_ex_si.search_intent_mismatch_table(_res_si2)) >= 1,
        "xuất bảng Excel Search Intent (Tổng hợp / Lệch Intent / Chi tiết) đầy đủ cột",
    )
finally:
    store.DB_PATH = _old_db_si
    shutil.rmtree(_tmp_si, ignore_errors=True)


print("\n=== Trạng thái Việc cần làm (Bỏ qua có lý do) & Nhập CSV Backlink (Off-page) ===")
with tempfile.TemporaryDirectory() as _td_off:
    from seo import store as _st_off
    from seo import trang_thai_viec as _ttv
    from seo import backlink as _bl
    _old_db_off = _st_off.DB_PATH
    try:
        _st_off.DB_PATH = Path(_td_off) / "seo.db"

        # 1. Trạng thái Việc cần làm
        iss_w1 = {"ma": "gsc-ctr-thap", "url": "/bang-gia/", "muc_do": "canh_bao", "nhom": "CTR thấp",
                  "mo_ta": "CTR thấp 1.2% ở vị trí 4.5 (120 hiển thị)", "chi_tiet": ""}
        iss_w2 = {"ma": "gsc-ctr-thap", "url": "/bang-gia/", "muc_do": "canh_bao", "nhom": "CTR thấp",
                  "mo_ta": "CTR thấp 1.5% ở vị trí 4.2 (145 hiển thị)", "chi_tiet": ""}
        iss_other = {"ma": "gsc-tut", "url": "/blog/a/", "muc_do": "loi", "nhom": "Từ khoá tụt",
                     "mo_ta": "Từ khoá tụt hạng", "chi_tiet": ""}
        mv1 = _ttv.tao_ma_viec("google", iss_w1)
        mv2 = _ttv.tao_ma_viec("google", iss_w2)
        expect(mv1 == mv2, "khoá ma_viec ổn định qua nhiều tuần dù con số trong mô tả thay đổi")

        _ttv.luu_trang_thai(mv1, "bo_qua", ly_do="Chủ động giữ nguyên title SEO", nguon="google",
                            ma=iss_w1["ma"], url=iss_w1["url"], mo_ta=iss_w1["mo_ta"])
        vis, hid, _ = _ttv.loc_viec([iss_w2, iss_other], nguon="google", an_da_xu_ly=True)
        expect(len(vis) == 1 and len(hid) == 1 and hid[0]["_ly_do"] == "Chủ động giữ nguyên title SEO",
               "ẩn chính xác mục đã bỏ qua có lý do khỏi danh sách Việc cần làm")

        _ttv.xoa_trang_thai(mv1)
        vis2, hid2, _ = _ttv.loc_viec([iss_w2, iss_other], nguon="google", an_da_xu_ly=True)
        expect(len(vis2) == 2 and len(hid2) == 0, "khôi phục mục đã bỏ qua về lại danh sách Việc cần làm")

        # 2. Nhập CSV Backlink (Ahrefs UTF-16LE + Tab & GSC External Links) + Đối chiếu 404/301
        ahrefs_tsv = (
            "Referring page URL\tTarget URL\tAnchor\tDomain rating\tNofollow\tFirst seen\n"
            "https://photo-blog.com/hdr-guide\thttps://example.com/bang-gia/\thdr merge\t62\tfalse\t2026-11-01\n"
            "https://forum.realty.io/thread-1\thttps://example.com/trang-cu-404/\txem gia\t45\ttrue\t2026-11-05\n"
            "https://news.design.co/top-tools\thttps://example.com/san-pham/\tHDR Tool\t70\tfalse\t2026-11-10\n"
        ).encode("utf-16")
        r1 = _bl.nhap_csv(ahrefs_tsv, "ahrefs-backlinks.csv", base_url="https://example.com")
        expect(r1["ok"] and r1["nguon"] == "ahrefs_backlinks" and r1["so_dong"] == 3 and r1["so_domain"] == 3,
               "nhập chuẩn file Ahrefs Backlinks (UTF-16LE + Tab), nhận diện 3 dòng & 3 Referring Domains")

        crawl_fake = {
            "pages": [
                {"url": "https://example.com/bang-gia/", "status": 200, "noindex": False},
                {"url": "https://example.com/trang-cu-404/", "status": 404, "noindex": False},
                {"url": "https://example.com/san-pham/", "status": 301, "noindex": False},
            ]
        }
        pt1 = _bl.phan_tich(r1["import_id"], crawl_run=crawl_fake, base_url="https://example.com")
        err_paths = {x["target_path"] for x in pt1["canh_bao_loi"]}
        expect(
            pt1["tong_quan"]["dofollow"] == 2 and pt1["tong_quan"]["nofollow"] == 1
            and "/trang-cu-404/" in err_paths and "/san-pham/" in err_paths and "/bang-gia/" not in err_paths,
            "đối chiếu Backlink với bản quét Website: phát hiện chính xác link trỏ về 404 & 301, tính đúng Dofollow/Nofollow",
        )

        # Đợt nhập 2 cùng nguồn -> so sánh Domain mới / Domain mất
        ahrefs_tsv2 = (
            "Referring page URL\tTarget URL\tAnchor\tDomain rating\tNofollow\tFirst seen\n"
            "https://photo-blog.com/hdr-guide\thttps://example.com/bang-gia/\thdr merge\t62\tfalse\t2026-11-01\n"
            "https://new-partner.vn/review\thttps://example.com/\tHDR Merge\t55\tfalse\t2026-12-01\n"
        ).encode("utf-8-sig")
        r2 = _bl.nhap_csv(ahrefs_tsv2, "ahrefs-thang-12.csv", base_url="https://example.com")
        pt2 = _bl.phan_tich(r2["import_id"], crawl_run=crawl_fake, base_url="https://example.com")
        expect("new-partner.vn" in pt2["so_sanh"]["domain_moi"] and "forum.realty.io" in pt2["so_sanh"]["domain_mat"],
               "so sánh đợt nhập Backlink: nhận diện chính xác Domain mới (+1) & Domain mất")

        gsc_csv = "Target page,Incoming links,Linking sites\nhttps://example.com/,18,7\nhttps://example.com/bang-gia/,5,3\n".encode("utf-8")
        rg = _bl.nhap_csv(gsc_csv, "gsc-top-linked-pages.csv", base_url="https://example.com")
        ptg = _bl.phan_tich(rg["import_id"], crawl_run=crawl_fake)
        expect(rg["ok"] and rg["nguon"] == "gsc_pages" and ptg["tong_quan"]["tong_backlink"] == 23,
               "nhập chuẩn file GSC External Links (Top linked pages) & cộng tổng 23 liên kết ngoài")

        xl_bl = _bl.xuat_excel(pt1)
        expect(len(xl_bl) > 3000, f"xuất Excel phân tích Backlink nhiều sheet ({len(xl_bl)} bytes)")
    finally:
        _st_off.DB_PATH = _old_db_off


print("\n=== Gia cố Tác vụ chạy ngầm (retry khoá file Windows & trạng thái starting) ===")
from seo import tac_vu_nen as _tvn  # noqa: E402
from seo import config as _cfg_tvn  # noqa: E402

with tempfile.TemporaryDirectory() as _td_tvn:
    _old_dd_tvn = _cfg_tvn.DATA_DIR
    _cfg_tvn.DATA_DIR = Path(_td_tvn)
    try:
        # 1. Retry thành công khi os.replace bị PermissionError tạm thời trên Windows
        _orig_replace = os.replace
        _calls = {"n": 0}

        def _flaky_replace(src, dst):
            _calls["n"] += 1
            if _calls["n"] <= 2:
                raise PermissionError("Simulated Windows read lock")
            return _orig_replace(src, dst)

        os.replace = _flaky_replace
        try:
            _tvn._write_state({"trang_thai": "running", "buoc": 5, "tong": 10})
        finally:
            os.replace = _orig_replace
        expect(_calls["n"] == 3 and _tvn._state_path().exists(),
               "_write_state tự thử lại thành công khi gặp PermissionError tạm thời trên Windows")

        # 2. Trạng thái 'starting' mới tạo (pid=0) không bị doc_trang_thai báo lỗi giả
        from datetime import datetime as _dt_tvn
        _tvn._write_state({
            "id": "abc", "loai": "quet", "ten": "Quét thử", "pid": 0,
            "trang_thai": "starting", "bat_dau": _dt_tvn.now().isoformat(timespec="seconds"),
        })
        st_start = _tvn.doc_trang_thai()
        expect(st_start is not None and st_start["trang_thai"] == "starting" and _tvn.dang_chay(),
               "trạng thái 'starting' vừa khởi tạo không bị đánh lỗi giả khi Sidebar polling")
    finally:
        _cfg_tvn.DATA_DIR = _old_dd_tvn


print("\n=== Đọc Sitemap có <image:loc> / <video:loc> (Haravan / Shopify) ===")
from seo.crawler import Crawler as _CrSm  # noqa: E402

_sm_xml = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
    'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1" '
    'xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">'
    '  <url>'
    '    <loc>https://shop.example.com/products/dieu-hoa-a</loc>'
    '    <image:image><image:loc>https://cdn.hstatic.net/200000985182/product/a.jpg</image:loc></image:image>'
    '    <video:video><video:loc>https://cdn.hstatic.net/videos/demo.mp4</video:loc></video:video>'
    '  </url>'
    '  <url>'
    '    <loc>https://shop.example.com/products/dieu-hoa-b</loc>'
    '    <image:image><image:loc>https://cdn.hstatic.net/200000985182/product/b.webp</image:loc></image:image>'
    '  </url>'
    '  <url><loc>https://shop.example.com/static/banner.png</loc></url>'
    '</urlset>'
).encode("utf-8")


class _FakeRespSm:
    def __init__(self, content, status_code=200):
        self.content = content
        self.status_code = status_code


_cr_sm = _CrSm({"sites": {"live": {"base": "https://shop.example.com"}}, "quet": {"nghi_giua_2_lan_tai_giay": 0, "user_agent": "SEO-Test/1.0"}}, "live")
_cr_sm.fetch = lambda url: (
    {"status": 200, "resp": _FakeRespSm(_sm_xml, 200), "error": None}
    if url.endswith("/sitemap.xml")
    else {"status": 404, "resp": _FakeRespSm(b"", 404), "error": None}
)
_sm_urls, _sm_errs = _cr_sm.read_sitemaps(robots_text="User-agent: *\nSitemap: https://shop.example.com/sitemap.xml\n")
expect(
    _sm_urls == ["https://shop.example.com/products/dieu-hoa-a", "https://shop.example.com/products/dieu-hoa-b"]
    and not _sm_errs,
    "read_sitemaps chỉ lấy đúng <url>/<loc>, bỏ hoàn toàn <image:loc>, <video:loc> và URL đuôi ảnh",
)


print("\n=== Chế độ đọc JS bằng Chrome (SPA React/Vue) theo từng dự án ===")
from seo import js_renderer as _jsr_t  # noqa: E402
from http.server import HTTPServer as _HTTPSrv, BaseHTTPRequestHandler as _BaseReq  # noqa: E402
import threading as _thr_js  # noqa: E402

_js_ready, _js_ready_msg = _jsr_t.kiem_tra_san_sang()
if _js_ready:
    _spa_html = (
        "<!doctype html><html lang='vi'><head><meta charset='utf-8'><title>SPA Test</title></head>"
        "<body><div id='root'></div><script>"
        "document.getElementById('root').innerHTML = "
        "'<main><h1>Trang SPA Dựng Bằng JS</h1>"
        "<p>Nội dung chi tiết được JavaScript tạo ra sau khi tải trang thành công trên trình duyệt Chrome.</p>"
        "<a href=\"/san-pham/\">Xem sản phẩm</a></main>';"
        "</script></body></html>"
    ).encode("utf-8")

    class _SpaHandler(_BaseReq):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(_spa_html)

        def log_message(self, *args):
            pass

    _srv = _HTTPSrv(("127.0.0.1", 0), _SpaHandler)
    _port = _srv.server_address[1]
    _th = _thr_js.Thread(target=_srv.serve_forever, daemon=True)
    _th.start()
    try:
        _base_spa = f"http://127.0.0.1:{_port}"
        _cfg_static = {
            "sites": {"live": {"base": _base_spa, "verify_ssl": False}},
            "trang_chinh": ["/"], "trang_co_y_noindex": [],
            "quet": {"nghi_giua_2_lan_tai_giay": 0, "user_agent": "SEO-Test/1.0",
                     "doc_js_chrome": False, "kiem_tra_anh": False, "kiem_tra_tai_nguyen": False,
                     "kiem_tra_link_ngoai": False, "tim_them_theo_link_noi_bo": False},
        }
        _run_static = _CrSm(_cfg_static, "live").run(mode="url", urls=[f"{_base_spa}/"])
        _p_st = _run_static["pages"][f"{_base_spa}/"]
        expect(not _p_st.get("h1") and _p_st.get("so_tu", 0) == 0,
               "khi TẮT đọc JS: trang SPA chỉ thấy HTML rỗng (không có H1, 0 từ)")

        _cfg_js = dict(_cfg_static, quet=dict(_cfg_static["quet"], doc_js_chrome=True, js_cho_them_ms=300))
        _run_js = _CrSm(_cfg_js, "live").run(mode="url", urls=[f"{_base_spa}/"])
        _p_js = _run_js["pages"][f"{_base_spa}/"]
        expect(
            _p_js.get("da_render_js") is True
            and _p_js.get("h1") == ["Trang SPA Dựng Bằng JS"]
            and _p_js.get("so_tu", 0) >= 12
            and f"{_base_spa}/san-pham/" in (_p_js.get("internal_links") or []),
            "khi BẬT đọc JS (Chrome): đọc đủ H1, nội dung và link nội bộ do JavaScript tạo ra",
        )
    finally:
        _srv.shutdown()
        _srv.server_close()
else:
    print(f"  (bỏ qua test Chrome thật vì môi trường chưa sẵn sàng: {_js_ready_msg})")


print("\n=== Tóm tắt Báo cáo Tuần / Tháng & Nhận xét điều hành (Gemini AI) ===")
from seo import gemini_bao_cao as _gbc  # noqa: E402
from seo import bao_cao as _bc_ai  # noqa: E402
from seo import xuat_bao_cao as _xbc_ai  # noqa: E402

with tempfile.TemporaryDirectory() as _td_ai:
    _old_db_ai = _st_off.DB_PATH
    _st_off.DB_PATH = Path(_td_ai) / "seo.db"
    try:
        _rep_data = {
            "nguon": [{"ma": "gsc", "nguon": "Search Console", "ngay": "01/12 → 07/12", "trang_thai": "du", "ghi_chu": ""}],
            "google": {
                "tong": {
                    "cur": {"clicks": 120, "impressions": 3400, "ctr": 0.035, "position": 11.2, "phien": 95, "su_kien_moi_nguon": 14, "ai": 5},
                    "prev": {"clicks": 90, "impressions": 2900, "ctr": 0.031, "position": 12.8, "phien": 80, "su_kien_moi_nguon": 10, "ai": 2},
                },
                "tang": [{"path": "/bang-gia/", "clicks_truoc": 10, "clicks": 28}],
                "giam": [{"path": "/blog/cu/", "clicks_truoc": 15, "clicks": 6}],
            },
            "quet": {"run_id": 1, "so_url": 64, "dem": {"loi": 0, "canh_bao": 1, "thong_tin": 2}, "dem_truoc": {"loi": 1, "canh_bao": 2, "thong_tin": 2}, "moi": [], "het": []},
            "viec": [{"muc_do": "canh_bao", "viec": "Cập nhật bài /blog/cu/", "chi_tiet": "Giảm 9 lượt nhấp"}],
        }
        _bc_ai.luu("tuan", "2026-12-01", "2026-12-07", "da_chot", "Tuần tốt", _rep_data)
        _ds_bc = _bc_ai.danh_sach(["tuan"])
        _rep_obj = _bc_ai.lay(_ds_bc[0]["id"])

        class _FakeGmResp:
            def __init__(self, status_code, payload):
                self.status_code = status_code
                self._payload = payload
                self.text = ""

            def json(self):
                return self._payload

        _gm_calls = []

        class _FakeGmSess:
            def post(self, url, headers=None, json=None, timeout=45):
                _gm_calls.append((url, headers))
                if "gemini-3.5-flash-lite" in url:
                    return _FakeGmResp(404, {"error": {"message": "not found"}})
                return _FakeGmResp(200, {
                    "candidates": [{
                        "content": {
                            "parts": [{
                                "text": '{"ket_luan": "Lượt nhấp tăng 33% lên 120 và sự kiện CTA tăng 40%.", '
                                        '"diem_sang": ["Trang /bang-gia/ tăng từ 10 lên 28 nhấp"], '
                                        '"rui_ro": ["Bài /blog/cu/ giảm nhấp cần làm mới nội dung"], '
                                        '"uu_tien": ["Cập nhật lại đoạn mở bài /blog/cu/", "Chèn thêm link nội bộ về /bang-gia/", "Theo dõi nhóm từ khoá giao dịch"]}'
                            }]
                        }
                    }]
                })

        _res_gm = _gbc.tao_nhan_xet_bao_cao(
            _rep_obj,
            cfg={"sites": {"live": {"ten": "Demo Site", "base": "https://demo.example.com"}}, "tam_gac_en": True},
            api_key="AIzaFakeKeySecret123",
            model="gemini-3.5-flash-lite",
            luu_db=True,
            session=_FakeGmSess(),
        )
        expect(
            _res_gm["ok"]
            and _res_gm["model"] != "gemini-3.5-flash-lite"
            and all("AIzaFakeKeySecret123" not in u and h.get("x-goog-api-key") == "AIzaFakeKeySecret123" for u, h in _gm_calls),
            "tao_nhan_xet_bao_cao gọi Gemini qua Header (không trên URL), tự fallback model 404 & phân tích chuẩn JSON",
        )
        _rep_saved = _bc_ai.lay(_rep_obj["id"])
        expect(
            isinstance(_rep_saved["du_lieu"].get("nhan_xet_ai"), dict)
            and "120" in _rep_saved["du_lieu"]["nhan_xet_ai"]["ket_luan"],
            "lưu cố định nhận xét AI vào bảng bao_cao trong seo.db",
        )
        # Khi cap_nhat luu lai bao cao (vd. sang hom sau), nhan_xet_ai van duoc giu nguyen
        _bc_ai.luu("tuan", "2026-12-01", "2026-12-07", "da_chot", "Tuần tốt (cập nhật)", dict(_rep_data))
        _rep_kept = _bc_ai.lay(_rep_obj["id"])
        expect(bool(_rep_kept["du_lieu"].get("nhan_xet_ai")), "bảo toàn nhận xét AI khi cập nhật lại số liệu báo cáo")

        _html_ai = _xbc_ai.bao_cao_ky_sang_html(_rep_kept, cfg={"sites": {"live": {"ten": "Demo Site"}}})
        expect("Tóm tắt &amp; Nhận xét điều hành (AI)" in _html_ai or "Tóm tắt & Nhận xét điều hành (AI)" in _html_ai,
               "xuất HTML/PDF báo cáo tự động đính kèm khối Tóm tắt & Nhận xét điều hành (AI)")

        _bc_ai.cap_nhat_nhan_xet_ai(_rep_obj["id"], None)
        expect(_bc_ai.lay(_rep_obj["id"])["du_lieu"].get("nhan_xet_ai") is None, "xoá nhận xét AI hoạt động chính xác")
    finally:
        _st_off.DB_PATH = _old_db_ai


print("\nKiểm tra lại đúng 1 vấn đề (cập nhật tại chỗ, không tạo bản ghi mới, không mất nguồn cũ):")
with tempfile.TemporaryDirectory(prefix="seo-recheck-issue-") as _tmp_rc:
    import seo.core as _core_rc
    import seo.store as _st_rc
    import seo.config as _cfg_rc
    from seo.checks import run_checks as _rc_checks

    _old_db_rc = _st_rc.DB_PATH
    _old_lock_rc = _core_rc.LOCK_PATH
    _old_data_rc = _core_rc.DATA_DIR
    _old_crawler_rc = _core_rc.Crawler
    _old_load_cfg_rc = _core_rc.load_config
    _old_sync_bc_rc = _core_rc.dong_bo_bao_cao_sau_quet
    try:
        _st_rc.DB_PATH = Path(_tmp_rc) / "seo.db"
        _core_rc.DATA_DIR = Path(_tmp_rc)
        _core_rc.LOCK_PATH = Path(_tmp_rc) / "dang-chay.lock"
        _core_rc.dong_bo_bao_cao_sau_quet = lambda *a, **kw: None
        _rc_cfg = copy.deepcopy(cfg)
        _rc_cfg["sites"]["live"]["base"] = B
        _core_rc.load_config = lambda: _rc_cfg

        # Tạo bản quét full ban đầu có 4 lỗi khác nhau:
        # 1) /a/ thiếu H1, có link trỏ tới /404-cu/
        # 2) /b/ thiếu meta description (giữ nguyên nguồn HTML cũ để kiểm chứng không bị ghi đè mất)
        # 3) /404-cu/ trả mã 404
        # 4) /llms.txt không tải được (None)
        _init_pages = {
            B + "/": page("/", internal_links=[B + "/a/", B + "/b/"], _html="<html><body><h1>Home</h1></body></html>", _text="Home"),
            B + "/a/": page("/a/", h1=[], internal_links=[B + "/404-cu/"], _html="<html><body><p>A old</p></body></html>", _text="A old"),
            B + "/b/": page("/b/", meta_description="", _html="<html><body><h1>B</h1><p>Keep HTML</p></body></html>", _text="B Keep HTML"),
            B + "/404-cu/": {"url": B + "/404-cu/", "path": "/404-cu/", "in_sitemap": False, "status": 404,
                             "loi_ket_noi": None, "chuyen_huong": [], "final_url": B + "/404-cu/", "ms": 20, "content_type": "text/html"},
        }
        _init_run = {
            "site": "live", "base": B, "mode": "full",
            "started": "2026-12-18T08:00:00", "finished": "2026-12-18T08:01:00",
            "pages": _init_pages, "images": {}, "link_status": {},
            "sitemap_urls": [B + "/", B + "/a/", B + "/b/"], "sitemap_sources": {}, "sitemap_errors": [],
            "redirects": [], "resources": {}, "external_status": {},
            "robots_text": "User-agent: *\nAllow: /\nSitemap: https://example.com/sitemap_index.xml\n",
            "llms_text": None,
        }
        _init_issues = _rc_checks(_init_run, _rc_cfg)
        _rid_rc = _st_rc.save_run(_init_run, _init_issues)
        expect(len(_st_rc.list_runs("live")) == 1, "khởi tạo đúng 1 bản quét gốc")

        _fetched_urls = []
        _fake_state = {
            "llms": "# Demo Site\n> Thông tin chuẩn",
            "a_fixed": True,
            "a_removed_404_link": True,
        }

        class _FakeRecheckCrawler(Crawler):
            def __init__(self, cfg_obj, site_k, progress=None):
                super().__init__(cfg_obj, site_k, progress=progress)

            def fetch_text(self, path):
                _fetched_urls.append(path)
                if path == "/llms.txt":
                    return _fake_state["llms"]
                return "User-agent: *\nAllow: /\nSitemap: https://example.com/sitemap_index.xml\n"

            def crawl_page(self, url, in_sitemap=False):
                _fetched_urls.append(url)
                if url == B + "/a/":
                    links = [] if _fake_state["a_removed_404_link"] else [B + "/404-cu/"]
                    return page("/a/", in_sitemap=in_sitemap, h1=["Tiêu đề A mới"] if _fake_state["a_fixed"] else [],
                                internal_links=links, _html="<html><body><h1>Tiêu đề A mới</h1></body></html>", _text="Tiêu đề A mới")
                if url == B + "/404-cu/":
                    return {"url": url, "path": "/404-cu/", "in_sitemap": False, "status": 404,
                            "loi_ket_noi": None, "chuyen_huong": [], "final_url": url, "ms": 15, "content_type": "text/html"}
                return page(self.path_of(url), in_sitemap=in_sitemap)

        _core_rc.Crawler = _FakeRecheckCrawler

        # Case 1: Kiểm tra lại `llms-thieu` -> chỉ tải duy nhất /llms.txt (0 trang HTML), không tạo bản ghi mới
        _fetched_urls.clear()
        _res_llms = _core_rc.kiem_tra_lai_van_de(_rid_rc, "llms-thieu")
        expect(
            _fetched_urls == ["/llms.txt"]
            and _res_llms["truoc"] == 1 and _res_llms["sau"] == 0
            and len(_st_rc.list_runs("live")) == 1,
            "kiểm tra lại llms-thieu chỉ tải đúng /llms.txt (0 trang HTML), cập nhật tại chỗ không tạo bản mới",
        )
        # Bảo toàn html_z của /b/ (không bị ghi đè mất) và giữ nguyên lỗi thieu-meta của /b/
        _src_after_1 = _st_rc.get_page_sources(_rid_rc)
        _run_after_1 = _st_rc.get_run(_rid_rc)
        expect(
            "Keep HTML" in (_src_after_1.get(B + "/b/", {}).get("html") or "")
            and any(i["ma"] == "thieu-meta" and i["url"] == "/b/" for i in _run_after_1["issues"]),
            "bảo toàn 100% mã nguồn HTML và vấn đề của các trang không liên quan (/b/)",
        )

        # Case 2: Kiểm tra lại `thieu-h1` -> chỉ quét đúng /a/, hết lỗi thieu-h1
        _fetched_urls.clear()
        _fake_state["a_removed_404_link"] = False  # giữ link 404 ở bước này để test riêng case 3
        _res_h1 = _core_rc.kiem_tra_lai_van_de(_rid_rc, "thieu-h1")
        expect(
            _fetched_urls == [B + "/a/"]
            and _res_h1["truoc"] == 1 and _res_h1["sau"] == 0
            and len(_st_rc.list_runs("live")) == 1,
            "kiểm tra lại thieu-h1 chỉ quét đúng 1 URL (/a/), hết lỗi thieu-h1 và vẫn giữ 1 bản quét duy nhất",
        )

        # Case 3: Sửa lỗi http-404 bằng cách gỡ link trên /a/ -> quét lại http-404 tự quét /404-cu/ + trang nguồn /a/ và dọn /404-cu/
        _fetched_urls.clear()
        _fake_state["a_removed_404_link"] = True
        _res_404 = _core_rc.kiem_tra_lai_van_de(_rid_rc, "http-404")
        _run_after_3 = _st_rc.get_run(_rid_rc)
        expect(
            B + "/404-cu/" in _fetched_urls and B + "/a/" in _fetched_urls and B + "/b/" not in _fetched_urls
            and _res_404["sau"] == 0
            and (B + "/404-cu/") not in _run_after_3["pages"]
            and len(_st_rc.list_runs("live")) == 1,
            "kiểm tra lại http-404 tự kiểm tra cả trang nguồn chứa link, dọn URL 404 mồ côi khi đã gỡ link & không quét trang khác",
        )
    finally:
        _st_rc.DB_PATH = _old_db_rc
        _core_rc.LOCK_PATH = _old_lock_rc
        _core_rc.DATA_DIR = _old_data_rc
        _core_rc.Crawler = _old_crawler_rc
        _core_rc.load_config = _old_load_cfg_rc
        _core_rc.dong_bo_bao_cao_sau_quet = _old_sync_bc_rc


# ── Kiểm thử tự động phát hiện nghẽn IPv6 & fallback IPv4 (seo/net.py), timeout link ngoài & doc_khoa_dang_chay
import importlib as _imp_net  # noqa: E402
import socket as _sock_net  # noqa: E402
import urllib3.util.connection as _u3_net  # noqa: E402
from seo import net as _net_mod  # noqa: E402
from seo import core as _core_lock_mod  # noqa: E402
from seo.crawler import Crawler as _Crawler_ext  # noqa: E402

_old_net_env = os.environ.get("SEO_NET_FAMILY")
try:
    os.environ.pop("SEO_NET_FAMILY", None)
    _net_mod.reset_cache()
    _calls_net = []

    def _fake_probe_fail():
        _calls_net.append(1)
        return False

    _st_fail = _net_mod.ensure_network_ready(force=True, probe_fn=_fake_probe_fail)
    expect(
        _st_fail["family"] == "ipv4"
        and _st_fail["ipv6_ok"] is False
        and _net_mod.prefer_ipv4() is True
        and _u3_net.allowed_gai_family() == _sock_net.AF_INET,
        "seo/net: khi IPv6 nghẽn/lỗi → tự ép urllib3 dùng socket.AF_INET (IPv4)",
    )
    # Gọi lại lần 2 trong thời hạn cache → không gọi probe_fn nữa
    _st_cached = _net_mod.ensure_network_ready(probe_fn=lambda: (_calls_net.append(2) or True))
    expect(
        _st_cached["cached"] is True and len(_calls_net) == 1,
        "seo/net: cache kết quả dò mạng để không dò lặp lại trong phiên",
    )
    # Khi IPv6 thông suốt → giữ dual-stack
    _st_ok = _net_mod.ensure_network_ready(force=True, probe_fn=lambda: True)
    expect(
        _st_ok["family"] == "dual"
        and _st_ok["ipv6_ok"] is True
        and _net_mod.prefer_ipv4() is False,
        "seo/net: khi IPv6 thông suốt → giữ dual-stack mặc định",
    )
    # Biến môi trường SEO_NET_FAMILY=ipv4 ép IPv4 không cần dò
    os.environ["SEO_NET_FAMILY"] = "ipv4"
    _st_env = _net_mod.ensure_network_ready(probe_fn=lambda: True)
    expect(
        _st_env["mode"] == "ipv4" and _u3_net.allowed_gai_family() == _sock_net.AF_INET,
        "seo/net: SEO_NET_FAMILY=ipv4 ép thẳng sang IPv4",
    )
    # Reload module không bị đệ quy vô hạn trên allowed_gai_family
    os.environ.pop("SEO_NET_FAMILY", None)
    _net_mod = _imp_net.reload(_net_mod)
    _net_mod.ensure_network_ready(force=True, probe_fn=lambda: True)
    _fam_after_reload = _u3_net.allowed_gai_family()
    expect(
        _fam_after_reload in (_sock_net.AF_INET, _sock_net.AF_UNSPEC),
        "seo/net: reload module nhiều lần không gây đệ quy allowed_gai_family",
    )
finally:
    if _old_net_env is None:
        os.environ.pop("SEO_NET_FAMILY", None)
    else:
        os.environ["SEO_NET_FAMILY"] = _old_net_env
    _net_mod.reset_cache()

# Kiểm tra Crawler.check_external dùng connect timeout ngắn (5s)
_cr_ext = _Crawler_ext(cfg, "live")
_ext_timeouts = []
_orig_fetch_ext = _cr_ext.fetch
def _spy_fetch_ext(url, method="GET", max_hops=5, timeout=None):
    _ext_timeouts.append(timeout)
    return {"url": url, "status": 200, "error": None, "chain": [], "final_url": url, "ms": 10, "resp": None}
_cr_ext.fetch = _spy_fetch_ext
_cr_ext.check_external(["https://example.org/test"])
expect(
    len(_ext_timeouts) == 1 and isinstance(_ext_timeouts[0], tuple) and _ext_timeouts[0][0] == 5 and _ext_timeouts[0][1] <= 15,
    "Crawler.check_external tách connect timeout = 5s và read timeout ≤ 15s",
)

# Kiểm tra core.doc_khoa_dang_chay() đọc đúng dang-chay.lock (PID sống vs PID chết)
with tempfile.TemporaryDirectory() as _td_lk:
    _old_lk = _core_lock_mod.LOCK_PATH
    _old_dd_lk = _core_lock_mod.DATA_DIR
    try:
        _core_lock_mod.DATA_DIR = Path(_td_lk)
        _core_lock_mod.LOCK_PATH = Path(_td_lk) / "dang-chay.lock"
        expect(_core_lock_mod.doc_khoa_dang_chay() is None, "doc_khoa_dang_chay trả None khi chưa có lock")
        with _core_lock_mod.busy_lock("quet", nguon="tu_dong"):
            _lk_info = _core_lock_mod.doc_khoa_dang_chay()
            expect(
                bool(_lk_info)
                and _lk_info["kind"] == "quet"
                and _lk_info["nguon"] == "tu_dong"
                and _lk_info["pid"] == os.getpid(),
                "doc_khoa_dang_chay đọc đúng loại việc, nguồn tu_dong và PID khi lock còn sống",
            )
        # Ghi lock giả với PID đã chết
        import json as _json_lk
        _core_lock_mod.LOCK_PATH.write_text(
            _json_lk.dumps({"kind": "quet", "pid": 999999, "started": "2026-12-23T08:30:00", "nguon": "tu_dong"}),
            encoding="utf-8",
        )
        expect(_core_lock_mod.doc_khoa_dang_chay() is None, "doc_khoa_dang_chay bỏ qua lock treo có PID đã tắt")
    finally:
        _core_lock_mod.LOCK_PATH = _old_lk
        _core_lock_mod.DATA_DIR = _old_dd_lk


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
