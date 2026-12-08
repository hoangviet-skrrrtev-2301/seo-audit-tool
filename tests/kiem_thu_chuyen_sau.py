"""Kiểm thử 🔬 Xem chuyên sâu (seo/chuyen_sau.py): thị trường, thiết bị, VI ↔ EN, thương hiệu, trang mang khách.

Chạy trên kho dữ liệu TẠM (không đụng du-lieu/seo.db). kiem_thu.py tự chạy file này.
"""
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

os.environ["SEO_DATA_DIR"] = tempfile.mkdtemp(prefix="seo-test-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from seo import chuyen_sau as cs  # noqa: E402

failures = 0


def expect(cond, label):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + label)
    failures += 0 if cond else 1


B = "https://example.com"
CUR = (date(2026, 10, 8), date(2026, 10, 14))
PREV = (date(2026, 10, 1), date(2026, 10, 7))
cur_days = [f"2026-10-{d:02d}" for d in range(8, 15)]
prev_days = [f"2026-10-{d:02d}" for d in range(1, 8)]

with cs._con() as con:
    gsc, qg, tb, ga = [], [], [], []
    for ds in cur_days + prev_days:
        now = ds in cur_days
        # tổng 20 nhấp / 200 hiển thị mỗi ngày (kỳ trước 10 / 200)
        gsc.append((ds, "tong", "", "", 20 if now else 10, 200, 5.0 * 200))
        gsc += [(ds, "trang", B + "/", "", 12 if now else 6, 80, 3.0 * 80),
                (ds, "trang", B + "/en/", "", 1, 100, 8.0 * 100),           # EN: nhiều hiển thị, CTR thấp
                (ds, "trang", B + "/bang-gia/", "", 7 if now else 3, 10, 4.0 * 10),
                (ds, "trang", B + "/blog/bai-moi/", "", 0, 10, 15.0 * 10)]
        # từ khoá xem được: 8 thương hiệu + 6 không thương hiệu nhấp; 120 hiển thị (80 ẩn)
        gsc += [(ds, "tk", B + "/", "acmecorp", 8 if now else 4, 40, 1.0 * 40),
                (ds, "tk", B + "/bang-gia/", "phần mềm quản lý bán hàng", 6 if now else 2, 80, 6.0 * 80)]
        qg += [(ds, "trang_qg", B + "/", "", "vnm", 15 if now else 8, 100, 3.0 * 100),
               (ds, "trang_qg", B + "/en/", "", "usa", 1, 80, 9.0 * 80),
               (ds, "trang_qg", B + "/en/", "", "ind", 0, 5, 20.0 * 5)]
        tb += [(ds, "tb", "", "MOBILE", 2, 100, 9.0 * 100),                 # điện thoại: CTR 2% < 1/2 máy tính
               (ds, "tb", "", "DESKTOP", 18, 100, 4.0 * 100),
               (ds, "tb_trang", B + "/", "MOBILE", 1, 40, 9.0 * 40),
               (ds, "tb_trang", B + "/", "DESKTOP", 11, 40, 2.0 * 40)]
        if now:
            ga += [(ds, "organic", "/", "", 10, 8, 6, 1),
                   (ds, "organic", "/bang-gia", "", 0, 0, 0, 0),           # GA4 không có dấu / cuối
                   (ds, "organic", "/en", "", 1, 1, 1, 0),
                   (ds, "organic", "(not set)", "", 2, 2, 0, 0)]
    con.executemany("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)", gsc)
    con.executemany("INSERT INTO gsc_qg VALUES (?,?,?,?,?,?,?,?)", qg)
    con.executemany("INSERT INTO gsc_tb VALUES (?,?,?,?,?,?,?)", tb)
    con.executemany("INSERT INTO ga4_ngay VALUES (?,?,?,?,?,?,?,?)", ga)

print("Đường dẫn:")
expect(cs._path(B + "/bang-gia/") == "/bang-gia/" and cs._path("/bang-gia") == "/bang-gia/" and cs._path("/en") == "/en/",
       "URL Search Console và trang đích GA4 (không có / cuối) về cùng một đường dẫn")
expect(cs._path("/llms.txt") == "/llms.txt" and cs._path("(not set)") == "(not set)", "file và (not set) giữ nguyên")

print("Thị trường:")
r = cs.thi_truong(CUR, PREV)
by = {x["ma"]: x for x in r["rows"]}
expect([x["ma"] for x in r["rows"]][:2] == ["vnm", "usa"], "sắp theo lượt hiển thị")
expect(by["vnm"]["clicks"] == 105 and by["vnm"]["clicks_truoc"] == 56 and by["vnm"]["chenh_nhap"] == 49, "cộng kỳ + chênh lệch")
expect(abs(by["usa"]["position"] - 9.0) < 1e-9, "vị trí trung bình theo lượt hiển thị")
expect(any("Mỹ" in s and "CTR" in s for s in r["nhan_xet"]), "nhận xét thị trường nhiều hiển thị CTR thấp")
expect(any("Việt Nam" in s and "tăng" in s for s in r["nhan_xet"]), "nhận xét thị trường tăng")
expect(not cs.thi_truong((date(2026, 9, 1), date(2026, 9, 7)))["co_du_lieu"], "kỳ không có dữ liệu → co_du_lieu False")

print("Thiết bị:")
r = cs.thiet_bi(CUR, PREV)
by = {x["ma"]: x for x in r["rows"]}
expect(by["DESKTOP"]["clicks"] == 126 and by["MOBILE"]["nhom"] in ("📱 Điện thoại", "Điện thoại"), "tổng theo thiết bị + tên tiếng Việt")
expect(any("điện thoại" in s and "CTR" in s for s in r["nhan_xet"]), "cảnh báo CTR điện thoại thấp")
expect(any("Vị trí trên điện thoại" in s for s in r["nhan_xet"]), "cảnh báo vị trí điện thoại thấp hơn > 3")
tp = cs.thiet_bi_trang(CUR)
expect(tp[0]["path"] == "/" and tp[0]["MOBILE"]["clicks"] == 7, "trang × thiết bị")

print("VI ↔ EN:")
r = cs.ngon_ngu(CUR, PREV)
by = {x["ma"]: x for x in r["rows"]}
expect(by["vi"]["clicks"] == (12 + 7) * 7 and by["en"]["impressions"] == 700, "tách theo /en/")
expect(by["vi"]["phien_ga4"] == 70 and by["en"]["phien_ga4"] == 7 and by["vi"]["su_kien_chinh"] == 7,
       "ghép phiên GA4 theo ngôn ngữ, bỏ (not set)")
expect(any("Bản EN" in s and "meta description" in s for s in r["nhan_xet"]), "nhận xét EN CTR thấp → meta description")

print("Thương hiệu:")
r = cs.thuong_hieu(CUR, PREV, r"acmecorp|acme\s*cloud\s*suite|acmeportal")
by = {x["ma"]: x for x in r["rows"]}
expect(by["brand"]["clicks"] == 56 and by["non"]["clicks"] == 42, "tách thương hiệu / không thương hiệu")
expect(by["an"]["clicks"] == 140 - 98 and by["an"]["impressions"] == 1400 - 840, "phần từ khoá Google ẩn = tổng − xem được")
expect(r["top"]["non"][0]["query"] == "phần mềm quản lý bán hàng" and r["top"]["brand"][0]["query"] == "acmecorp", "top từ khoá")
expect(any("chưa biết thương hiệu" in s for s in r["nhan_xet"]), "tỉ trọng nhấp không thương hiệu")
expect(any("tăng 14 → 42" in s for s in r["nhan_xet"]), "nhấp không thương hiệu tăng so với kỳ trước")
expect(not any("title" in s.lower() or "đổi url" in s.lower() for k in ("thuong_hieu",)
               for s in r["nhan_xet"]), "không đề xuất đổi title / URL")

print("Trang mang khách:")
r = cs.trang_khach(CUR)
by = {x["path"]: x for x in r["rows"]}
expect(by["/"]["nhom"] == "chuyen_doi" and by["/"]["phien_ga4"] == 70, "trang có sự kiện chính")
expect(by["/en/"]["nhom"] == "co_khach", "trang có phiên GA4 → mang khách thật")
expect(by["/bang-gia/"]["nhom"] == "lech", "có nhấp GSC nhưng GA4 0 phiên → lệch")
expect(by["/blog/bai-moi/"]["nhom"] == "chi_hien_thi" and by["/blog/bai-moi/"]["impressions"] == 70, "chỉ có hiển thị")
expect(r["khong_ro"] == 14 and "(not set)" not in by, "(not set) đếm riêng")
expect([x["nhom"] for x in r["rows"]] == ["chuyen_doi", "co_khach", "lech", "chi_hien_thi"], "sắp theo nhóm")
expect(all("title" not in s.lower() for s in r["nhan_xet"]), "nhận xét không nhắc đổi title")

print("Từ khoá cũ / mới:")
expect(cs.tu_khoa_cu_moi(CUR, None)["can_so_sanh"] is True, "yêu cầu bật So sánh khi prev=None")
with cs._con() as con:
    con.execute("INSERT OR REPLACE INTO gsc_ngay VALUES ('2026-10-10', 'tk', 'https://example.com/blog/moi/', 'từ khoá mới toanh', 1, 80, 2800.0)")
    con.execute("INSERT OR REPLACE INTO gsc_ngay VALUES ('2026-10-03', 'tk', 'https://example.com/blog/cu/', 'từ khoá đã biến mất', 2, 40, 600.0)")
r = cs.tu_khoa_cu_moi(CUR, PREV)
sk = r["so_tu_khoa"]
expect(r["co_du_lieu"] and sk["cu"] >= 1 and sk["moi"] >= 1 and sk["mat"] >= 1,
       "tách đúng 3 nhóm Từ khoá cũ / Từ khoá mới / Từ khoá biến mất")
expect(any(x["query"] == "từ khoá mới toanh" for x in r["danh_sach"]["moi"])
       and any(x["query"] == "từ khoá đã biến mất" for x in r["danh_sach"]["mat"]),
       "danh sách chi tiết từng nhóm chính xác")

print(f"\n{'TẤT CẢ ĐẠT' if not failures else f'{failures} MỤC KHÔNG ĐẠT'}")
sys.exit(1 if failures else 0)
