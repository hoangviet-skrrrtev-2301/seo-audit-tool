"""Kiểm thử phần Search Console + GA4 bằng dữ liệu giả lập (không gọi Google).

Chạy:  .venv\\Scripts\\python tests\\kiem_thu_google.py   (kiem_thu.py cũng tự chạy file này)
"""
import os
import sys
from datetime import date
from pathlib import Path

os.environ.setdefault("SEO_CONFIG", str(Path(__file__).resolve().parent / "cau-hinh-mau-kiem-thu.yaml"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from seo import google_api  # noqa: E402
from seo.config import load_config  # noqa: E402
from seo.google_data import analyze, index_issues, periods  # noqa: E402

B = "https://example.com"
cfg = load_config()
failures = 0


def expect(cond, label):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + label)
    failures += 0 if cond else 1


def gr(**kw):
    r = {"clicks": 0, "impressions": 0, "position": 1.0}
    r.update(kw)
    r["ctr"] = r["clicks"] / r["impressions"] if r["impressions"] else 0
    return r


def crawl_page(path, **kw):
    rec = {"url": B + path, "path": path, "status": 200, "chuyen_huong": [], "noindex": False, "in_sitemap": True}
    rec.update(kw)
    return rec


print("Search Console + GA4:")
cur_p, prev_p = periods(28, today=date(2026, 11, 6))
expect(cur_p == (date(2026, 10, 7), date(2026, 11, 3)) and prev_p == (date(2026, 9, 9), date(2026, 10, 6)),
       "kỳ 28 ngày kết thúc hôm nay − 3, kỳ trước liền kề")
expect(periods(month="2026-01") == ((date(2026, 1, 1), date(2026, 1, 31)), (date(2025, 12, 1), date(2025, 12, 31))),
       "báo cáo tháng 01 so với tháng 12 năm trước")

gdata = {
    "base": B, "gsc_site": "sc-domain:example.com", "ky": ["2026-10-07", "2026-11-03"],
    "ky_truoc": ["2026-09-09", "2026-10-06"], "kieu": "28 ngày",
    "gsc": {
        "cur": {
            "tong": [gr(clicks=100, impressions=5000, position=9)],
            "ngay": [gr(date=f"2026-10-{d:02d}", clicks=d % 7, impressions=150 + d * 3, position=9) for d in range(7, 32)],
            "trang": [gr(page=B + "/", clicks=50, impressions=1500, position=3),
                      gr(page=B + "/#faq", clicks=10, impressions=500, position=5),
                      gr(page=B + "/bang-gia/", clicks=2, impressions=300, position=6),
                      gr(page=B + "/san-pham/ban-cu/", clicks=1, impressions=50, position=9),
                      gr(page=B + "/affiliate/", impressions=10, position=30)],
            "tu_khoa": [gr(query="quản lý đơn hàng", clicks=1, impressions=200, position=12),
                        gr(query="acme cloud", clicks=5, impressions=44, position=37.4),
                        gr(query="acmecorp", clicks=42, impressions=527, position=8.7),
                        gr(query="bảng giá crm", impressions=30, position=15)],
            "tu_khoa_trang": [
                gr(query="quản lý đơn hàng", page=B + "/blog/cach-quan-ly-don-hang/", clicks=1, impressions=200,
                   position=12),
                gr(query="phần mềm quản lý bán hàng", page=B + "/san-pham/", clicks=2, impressions=400, position=3),
                gr(query="quản lý kho hàng", page=B + "/san-pham/quan-ly-kho/", clicks=5, impressions=100,
                   position=6),
                gr(query="quản lý kho hàng", page=B + "/blog/x/", clicks=1, impressions=80, position=9),
                gr(query="acmecorp", page=B + "/", clicks=40, impressions=300, position=1),
                gr(query="acmecorp", page=B + "/san-pham/", clicks=10, impressions=200, position=2),
                gr(query="sales management software", page=B + "/en/", clicks=1, impressions=50, position=8),
                gr(query="acme cloud", page=B + "/en/", clicks=5, impressions=33, position=19.5),
                gr(query="acme cloud", page=B + "/en/about-us/", impressions=6, position=69),
                gr(query="acme cloud", page=B + "/en/blog/", impressions=5, position=73),
                gr(query="acmecorp", page=B + "/en/", clicks=2, impressions=27, position=9),
                gr(query="sales management software", page=B + "/", clicks=0, impressions=50, position=9)]},
        "prev": {"tong": [gr(clicks=120, impressions=4000, position=10)],
                 "trang": [gr(page=B + "/", clicks=55, impressions=1800, position=3),
                           gr(page=B + "/bang-gia/", clicks=30, impressions=400, position=4)],
                 "tu_khoa": [gr(query="bảng giá crm", clicks=8, impressions=50, position=4)]}},
    "ga4": {
        "cur": {"kenh": [{"sessionDefaultChannelGroup": "Organic Search", "sessions": 300, "totalUsers": 250,
                          "engagedSessions": 150, "keyEvents": 4}],
                "trang_dich_organic": [{"landingPage": "/", "sessions": 100, "engagedSessions": 30,
                                        "engagementRate": 0.3, "keyEvents": 1}],
                "ai": [{"sessionSource": "chatgpt.com", "landingPage": "/", "sessions": 7, "engagedSessions": 5,
                        "keyEvents": 1},
                       {"sessionSource": "chatgpt.com", "landingPage": "/bang-gia/", "sessions": 3,
                        "engagedSessions": 3, "keyEvents": 0}]},
        "prev": {"kenh": [{"sessionDefaultChannelGroup": "Organic Search", "sessions": 280, "totalUsers": 230,
                           "engagedSessions": 140, "keyEvents": 3}], "trang_dich_organic": [], "ai": []}}}
crawl = {"pages": {B + p: crawl_page(p) for p in ("/", "/blog/moi/")}}
crawl["pages"][B + "/affiliate/"] = crawl_page("/affiliate/", noindex=True)
crawl["pages"][B + "/chinh-sach/bao-mat-du-lieu/"] = crawl_page("/chinh-sach/bao-mat-du-lieu/")
crawl["pages"][B + "/san-pham/cham-soc-khach-hang/"] = crawl_page("/san-pham/cham-soc-khach-hang/")
crawl["pages"][B + "/blog/bai-moi/"] = crawl_page("/blog/bai-moi/", schema=[{"@graph": [
    {"@type": "BlogPosting", "datePublished": "2026-11-04T08:00:00+07:00"}]}])
crawl["pages"][B + "/blog/bai-cu/"] = crawl_page("/blog/bai-cu/", schema=[{"@graph": [
    {"@type": "BlogPosting", "datePublished": "2026-09-01T08:00:00+07:00"}]}])

an = analyze(gdata, cfg, crawl)
gi = {(i["url"], i["ma"]): i for i in an["issues"]}
expect(next(r for r in an["pages"] if r["path"] == "/")["clicks"] == 60, "gộp URL có #fragment vào trang gốc")
expect(gi.get(("/bang-gia/", "gsc-trang-giam"), {}).get("muc_do") == "loi", "trang chính mất ≥ 50% lượt nhấp → lỗi")
expect(("/san-pham/ban-cu/", "gsc-url-cu") in gi, "URL cũ đã 301 vẫn hiển thị → ghi nhận")
expect(("/affiliate/", "gsc-noindex-hien") in gi, "trang cố ý noindex vẫn hiển thị → ghi nhận")
expect(("/blog/cach-quan-ly-don-hang/", "gsc-co-hoi-top10") in gi, "từ khoá vị trí 8–20 → cơ hội top 10")
expect(("/san-pham/", "gsc-ctr-thap") in gi, "vị trí 3 mà CTR 0,5% → CTR thấp")
expect(("/", "gsc-ctr-thap") not in gi, "từ khoá thương hiệu không tính CTR thấp")
expect([i["muc_do"] for i in an["issues"]] == sorted((i["muc_do"] for i in an["issues"]),
       key=["loi", "canh_bao", "thong_tin"].index), "việc cần làm xếp 🔴 → 🟡 → 🔵")
expect("giữ nguyên title" in gi.get(("/san-pham/", "gsc-ctr-thap"), {}).get("chi_tiet", ""),
       "gợi ý CTR không đề xuất đổi title")
tranh_q = {r["tu_khoa"] for r in an["tranh"]}
expect("quản lý kho hàng" in tranh_q, "2 trang tiếng Việt cùng từ khoá → tranh từ khoá")
expect("acmecorp" not in tranh_q, "từ khoá thương hiệu không tính tranh từ khoá")
expect("sales management software" not in tranh_q, "trang VI + EN cùng từ khoá không tính tranh")
expect(any(i["ma"] == "gsc-tu-khoa-tut" and "bảng giá crm" in i["mo_ta"] for i in an["issues"]),
       "từ khoá tụt khỏi top 10")
expect(("/blog/moi/", "gsc-chua-hien-thi") in gi, "trang trong sitemap chưa có lượt hiển thị")
expect(("/affiliate/", "gsc-chua-hien-thi") not in gi, "trang noindex không bị báo chưa hiển thị")
expect(("/blog/bai-moi/", "gsc-chua-hien-thi") not in gi and ("/blog/bai-cu/", "gsc-chua-hien-thi") in gi,
       "bài đăng trong 14 ngày cuối kỳ không bị báo chưa hiển thị, bài cũ thì có")
expect(("/chinh-sach/bao-mat-du-lieu/", "gsc-chua-hien-thi") not in gi, "trang chính sách không bị báo chưa hiển thị")
expect(("/san-pham/cham-soc-khach-hang/", "gsc-chua-hien-thi") not in gi, "URL mới thay URL cũ không bị báo chưa hiển thị")
co = {k["tu_khoa"] for k in an["co_hoi"]}
expect("acme cloud" in co, "từ khoá không khớp mẫu thương hiệu: trang /en/ vị trí 19,5 → cơ hội dù vị trí gộp 37")
expect("acmecorp" not in co, "từ khoá thương hiệu không tính cơ hội top 10")
expect(an["tong"]["co_ky_truoc"] and not analyze({**gdata, "gsc": {**gdata["gsc"], "prev": {"tong": [gr()]}}}, cfg)["tong"]["co_ky_truoc"],
       "nhận biết kỳ trước chưa có dữ liệu")
expect(("/", "ga4-tuong-tac-thap") in gi, "GA4: khách từ Google ít tương tác")
expect(an["tong"]["ai"] == 10 and an["ga4"]["ai"][0]["nguon"] == "chatgpt.com", "GA4: gom lượt từ công cụ AI")
expect(an["tong"]["organic"] == 300 and an["tong"]["organic_truoc"] == 280, "GA4: phiên từ Google 2 kỳ")
expect(analyze({**gdata, "ga4": {"loi": "x"}}, cfg)["ga4_loi"] == "x", "GA4 lỗi vẫn phân tích được Search Console")
expect(analyze({**gdata, "ga4": None}, cfg)["ga4"] == {}, "chưa có GA4 vẫn chạy")

irun = {"base": B, "results": [
    {"path": "/", "verdict": "PASS", "coverage": "Submitted and indexed", "user_canonical": B + "/",
     "google_canonical": B + "/"},
    {"path": "/bang-gia/", "verdict": "NEUTRAL", "coverage": "Crawled - currently not indexed"},
    {"path": "/blog/x/", "verdict": "PASS", "user_canonical": B + "/blog/x/", "google_canonical": B + "/blog/y/"},
    {"path": "/affiliate/", "verdict": "PASS"},
    {"path": "/lp-khuyen-mai/", "verdict": "NEUTRAL"},
    {"path": "/z/", "verdict": "FAIL", "robots": "DISALLOWED", "last_crawl": "2026-01-01T00:00:00Z"},
    {"path": "/loi/", "loi": "403"}]}
ii = {(i["url"], i["ma"]): i["muc_do"] for i in index_issues(irun, cfg)}
expect(ii.get(("/bang-gia/", "idx-chua-index")) == "loi", "trang chính chưa index → lỗi")
expect(ii.get(("/blog/x/", "idx-canonical")) == "canh_bao", "Google chọn canonical khác")
expect(ii.get(("/affiliate/", "idx-noindex-lai-index")) == "loi", "trang cố ý noindex lại được index → lỗi")
expect(not any(u == "/lp-khuyen-mai/" for u, _ in ii), "trang cố ý noindex chưa index → không báo")
expect(("/z/", "idx-robots") in ii and ("/z/", "idx-lau-chua-thu-thap") in ii, "robots chặn + lâu chưa thu thập")
expect(not any(u == "/" for u, _ in ii), "trang đã index đúng canonical → không báo")

from seo.excel import index_table
from seo.google_data import viet_hoa_coverage
expect(viet_hoa_coverage("Submitted and indexed") == "Đã được gửi và lập chỉ mục"
       and viet_hoa_coverage("Discovered - currently not indexed") == "Đã phát hiện thấy – hiện chưa được lập chỉ mục"
       and viet_hoa_coverage("Excluded by ‘noindex’ tag") == "Bị loại trừ bởi thẻ 'noindex'"
       and viet_hoa_coverage("URL is unknown to Google") == "Google không xác định được URL",
       "đồng bộ toàn bộ thông báo trạng thái Index của Google sang tiếng Việt")
itbl = index_table(irun)
expect(list(itbl["Google ghi"][:2]) == ["Đã được gửi và lập chỉ mục", "Đã thu thập dữ liệu – hiện chưa được lập chỉ mục"],
       "bảng Index hiển thị cột Google ghi đồng bộ tiếng Việt")


class FakeResp:
    def __init__(self, code, body):
        self.status_code, self._b, self.text = code, body, str(body)

    def json(self):
        return self._b


class FakeSess:
    def __init__(self, replies):
        self.replies, self.bodies = list(replies), []

    def post(self, url, json=None, timeout=None):
        self.bodies.append(json)
        return self.replies.pop(0)


gs = {"gsc_site": "sc-domain:example.com", "ga4_property": "123", "email": "x@y.iam.gserviceaccount.com"}
row = {"keys": ["a"], "clicks": 1, "impressions": 2, "ctr": .5, "position": 3}
fs = FakeSess([FakeResp(200, {"rows": [row, row]}), FakeResp(200, {"rows": [row]})])
rows = google_api.gsc_query(fs, gs, "2026-10-01", "2026-10-28", ["query"], page_regex="^x", row_limit=2)
expect(len(rows) == 3 and fs.bodies[1]["startRow"] == 2 and rows[0]["query"] == "a", "Search Console tự lật trang")
expect(fs.bodies[0]["dimensionFilterGroups"][0]["filters"][0]["operator"] == "includingRegex",
       "lọc chỉ trang domain chính")
fs = FakeSess([FakeResp(200, {"rows": [{"dimensionValues": [{"value": "/"}],
                                         "metricValues": [{"value": "12"}, {"value": "0.5"}]}]})])
r = google_api.ga4_report(fs, gs, "a", "b", ["landingPage"], ["sessions", "engagementRate"],
                          filters=[("hostName", "exact", "example.com"), ("x", "regex", ".*")])
expect(r == [{"landingPage": "/", "sessions": 12, "engagementRate": 0.5}]
       and len(fs.bodies[0]["dimensionFilter"]["andGroup"]["expressions"]) == 2, "GA4 đọc số + ghép bộ lọc")
for msg, want in (("Google Search Console API has not been used in project 1", "chưa được bật"),
                  ("User does not have sufficient permission", "Người dùng và quyền")):
    fs = FakeSess([FakeResp(403, {"error": {"message": msg}})])
    try:
        google_api.gsc_query(fs, gs, "a", "b", [])
        expect(False, f"lỗi Google dễ hiểu: {want}")
    except google_api.GoogleError as e:
        expect(want in str(e), f"lỗi Google dễ hiểu: {want}")

if __name__ == "__main__":
    print(f"\n{'TẤT CẢ ĐẠT' if not failures else f'{failures} MỤC KHÔNG ĐẠT'}")
    sys.exit(1 if failures else 0)
