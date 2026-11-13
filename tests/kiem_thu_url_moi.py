"""Kiểm thử theo dõi URL mới trong sitemap + đọc danh sách URL dán vào. Chạy trên kho dữ liệu TẠM, không gọi Google."""
import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ["SEO_DATA_DIR"] = tempfile.mkdtemp(prefix="seo-test-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from seo import url_moi  # noqa: E402
from seo.core import parse_url_list  # noqa: E402

B = "https://example.com"
failures = 0


def expect(cond, label):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + label)
    failures += 0 if cond else 1


def run(*paths):
    return {"base": B, "meta": {"sitemap_urls": [B + p for p in paths]}}


print("Danh sách URL dán vào:")
ok, bad = parse_url_list("https://example.com/blog/a/\n/en/x/ , example.com/bang-gia/#faq\nhttps://www.example.com/\n"
                         "https://other-site.org/x/\nhttps://example.com/blog/a/", B)
expect(ok == ["/blog/a/", "/en/x/", "/bang-gia/", "/"], "nhận URL đầy đủ, đường dẫn /, thiếu https, có www; bỏ #, bỏ trùng")
expect(bad == ["https://other-site.org/x/"], "URL của site khác bị bỏ qua")

print("URL mới trong sitemap:")
d0 = date(2026, 11, 7)
expect(url_moi.detect(run("/", "/blog/a/"), d0) == [], "lần chạy đầu: chỉ ghi nhận URL đang có, không coi là mới")
expect(url_moi.detect(run("/", "/blog/a/", "/blog/moi/", "/blog/moi2/"), d0) == ["/blog/moi/", "/blog/moi2/"],
       "lần sau: URL chưa từng thấy = URL mới")
expect(url_moi.detect(run("/", "/blog/a/", "/blog/moi/", "/blog/moi2/"), d0) == [], "không báo mới lần 2")
expect(url_moi.due(d0) == ["/blog/moi/", "/blog/moi2/"], "URL mới đến hạn kiểm tra ngay hôm thấy")

CHUA = {"verdict": "NEUTRAL", "coverage": "Đã phát hiện – hiện chưa được lập chỉ mục"}
url_moi.record("/blog/moi/", CHUA, d0)
url_moi.record("/blog/moi2/", CHUA, d0)
r = {x["path"]: x for x in url_moi.all_rows()}
expect(r["/blog/moi/"]["next_check"] == (d0 + timedelta(days=3)).isoformat(), "chưa index → hẹn kiểm tra lại sau 3 ngày")
expect(url_moi.due(d0 + timedelta(days=2)) == [], "chưa tới hạn thì không kiểm tra")

d5 = d0 + timedelta(days=5)                          # máy tắt 2 ngày → chạy bù
expect(len(url_moi.due(d5)) == 2, "máy tắt lỡ ngày hẹn → lần chạy sau kiểm tra bù")
url_moi.record("/blog/moi/", {"verdict": "PASS", "coverage": "Đã được gửi và lập chỉ mục"}, d5)
url_moi.record("/blog/moi2/", {"loi": "Google 503"}, d5)
r = {x["path"]: x for x in url_moi.all_rows()}
expect(r["/blog/moi/"]["trang_thai"] == "da_index" and r["/blog/moi/"]["indexed_on"] == d5.isoformat()
       and r["/blog/moi/"]["next_check"] is None, "đã index → ghi ngày, thôi theo dõi")
expect(r["/blog/moi2/"]["next_check"] == (d5 + timedelta(days=1)).isoformat() and r["/blog/moi2/"]["lan_kiem"] == 1,
       "lỗi kết nối Google → thử lại hôm sau, không tính một lần kiểm tra")
url_moi.record("/blog/moi2/", CHUA, d5 + timedelta(days=1))
r = {x["path"]: x for x in url_moi.all_rows()}
expect(r["/blog/moi2/"]["next_check"] == (d0 + timedelta(days=7)).isoformat(), "lịch kế tiếp: ngày thứ 7")
url_moi.record("/blog/moi2/", CHUA, d0 + timedelta(days=7))
url_moi.record("/blog/moi2/", CHUA, d0 + timedelta(days=14))
r = {x["path"]: x for x in url_moi.all_rows()}
expect(r["/blog/moi2/"]["trang_thai"] == "qua_han" and r["/blog/moi2/"]["next_check"] is None,
       "ngày 14 vẫn chưa index → quá hạn, thôi kiểm tra riêng")
rows = {x["URL"]: x for x in url_moi.table_rows(d0 + timedelta(days=14))}
expect(rows["/blog/moi/"]["Index sau"] == "5 ngày", "bảng: số ngày từ lúc thấy tới lúc index")

url_moi.detect(run("/", "/blog/a/", "/blog/moi/", "/blog/moi2/", "/blog/moi3/"), d0 + timedelta(days=15))
url_moi.detect(run("/", "/blog/a/", "/blog/moi/", "/blog/moi2/"), d0 + timedelta(days=16))
r = {x["path"]: x for x in url_moi.all_rows()}
expect(r["/blog/moi3/"]["trang_thai"] == "roi_sitemap", "URL rời sitemap trước khi index → thôi theo dõi")
expect(url_moi.detect({"base": B, "meta": {}}, d0) == [], "lần quét không đọc được sitemap → không làm gì")

if __name__ == "__main__":
    print(f"\n{'TẤT CẢ ĐẠT' if not failures else f'{failures} MỤC KHÔNG ĐẠT'}")
    sys.exit(1 if failures else 0)
