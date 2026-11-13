"""Kiểm thử chấm điểm on-page theo từ khoá đích (seo/onpage.py) – dữ liệu giả lập, không gọi mạng."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from seo import onpage as op  # noqa: E402

failures = 0


def expect(cond, label):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + label)
    failures += 0 if cond else 1


B = "https://example.com"


def page(path, **kw):
    r = {"url": B + path, "final_url": B + path, "path": path, "status": 200, "noindex": False, "html_lang": "vi",
         "title": "", "meta_description": "", "h1": [], "images": [], "mo_bai": "", "anchor_noi_bo": {}}
    r.update(kw)
    return B + path, r


pages = dict([
    page("/san-pham/cham-soc-khach-hang/", title="Customer Care: Hệ thống tiếp nhận yêu cầu - Acme Corp",
         h1=["Chăm sóc tự động cho khách hàng doanh nghiệp"],
         meta_description="Chăm sóc khách hàng doanh nghiệp tự động, phản hồi đa kênh.",
         mo_bai=" ".join(["chữ"] * 120) + " chăm sóc khách hàng doanh nghiệp",
         images=[{"src": B + "/a.webp", "alt": "Chăm sóc khách hàng doanh nghiệp đa kênh"},
                 {"src": B + "/icon.svg", "alt": ""}]),
    page("/blog/bai-a/", h1=["Bài A"], title="Bài A",
         anchor_noi_bo={B + "/san-pham/cham-soc-khach-hang/": ["Chăm sóc khách hàng doanh nghiệp"]}),
    page("/blog/bai-b/", h1=["Cách chăm sóc khách hàng doanh nghiệp hiệu quả"], title="Bài B",
         anchor_noi_bo={B + "/san-pham/cham-soc-khach-hang/": ["Xem chi tiết"]}),
    page("/en/products/customer-care/", html_lang="en", h1=["Chăm sóc khách hàng doanh nghiệp"], title="x"),
    page("/blog/page/2/", h1=["chăm sóc khách hàng doanh nghiệp"]),
    page("/an/", noindex=True, h1=["chăm sóc khách hàng doanh nghiệp"]),
])

print("So khớp cụm từ:")
expect(op.khop("Quản lý kho", "Cách quản lý kho doanh nghiệp") == op.DAT, "không phân biệt hoa thường → đạt")
expect(op.khop("chăm sóc khách hàng doanh nghiệp", "Chăm sóc tự động cho khách hàng doanh nghiệp") == op.GAN, "đủ chữ, không liền cụm → gần đạt")
expect(op.khop("quản lý", "quản lý, CRM") == op.DAT, "bỏ dấu câu")
expect(op.khop("crm", "crmsystem") == op.CHUA, "không khớp nửa chữ")

print("Chấm một trang:")
r = op.cham("chăm sóc khách hàng doanh nghiệp", "/san-pham/cham-soc-khach-hang/", pages)
k = {m["ma"]: m["ket_qua"] for m in r["muc"]}
expect(k["h1"] == op.GAN, "H1 gần đạt")
expect(k["meta"] == op.DAT, "meta đạt")
expect(k["mo_bai"] == op.CHUA, "từ khoá nằm sau chữ thứ 100 → chưa đạt")
expect(k["anchor"] == op.DAT, "anchor từ /blog/bai-a/ → đạt")
expect(k["alt"] == op.DAT, "alt ảnh đạt (bỏ qua icon svg)")
expect(k["tranh"] == op.CHUA and "/blog/bai-b/" in r["muc"][5]["chi_tiet"], "trang tranh: /blog/bai-b/ (H1)")
expect("/en/" not in r["muc"][5]["chi_tiet"] and "/page/2/" not in r["muc"][5]["chi_tiet"]
       and "/an/" not in r["muc"][5]["chi_tiet"], "không tính trang EN, trang phân trang, trang noindex")
expect(r["diem"] == 3 and r["toi_da"] == 6 and op.nhan_diem(r) == "3/6", "điểm 3/6 (title, URL không tính)")
expect(k["title"] != op.DAT and r["muc"][6]["goi_y"] == "", "title chỉ ghi nhận – không gợi ý đổi")
expect(k["url"] == op.CHUA and r["muc"][7]["goi_y"] == "", "URL ghi nhận (so không dấu) – không gợi ý đổi")
expect(r["en"] is False, "trang VI")

print("Bộ từ khoá:")
cap = [("chăm sóc khách hàng doanh nghiệp", "/blog/bai-a/")]
rs = op.cham_bo([{"tu_khoa": "chăm sóc khách hàng doanh nghiệp", "trang_dich": B + "/san-pham/cham-soc-khach-hang/"},
                 {"tu_khoa": "customer care", "trang_dich": ""},
                 {"tu_khoa": "không có", "trang_dich": ""},
                 {"tu_khoa": "x", "trang_dich": "/khong-ton-tai/"}],
                pages, top_pages={"customer care": "/en/products/customer-care/"}, cap_khac=cap)
expect(rs[0]["path"] == "/san-pham/cham-soc-khach-hang/", "trang đích dạng URL đầy đủ → đường dẫn")
expect("bộ khác" in rs[0]["muc"][5]["chi_tiet"], "từ khoá gán cho trang khác trong bộ khác → tranh")
expect(rs[1]["nguon_trang"] == "gsc" and rs[1]["en"], "chưa đặt trang đích → dùng trang Google xếp, nhận ra EN")
expect(rs[2]["toi_da"] == 0 and rs[2]["loi"], "không có trang → không chấm, có lý do")
expect(rs[3]["loi"].startswith("Trang đích không có"), "trang đích không có trong bản quét")

print("Một từ khoá dẫn tới nhiều trang đích:")
rs_multi = op.cham_bo(
    [{"tu_khoa": "chăm sóc khách hàng doanh nghiệp", "trang_dich": "/san-pham/cham-soc-khach-hang/, /blog/bai-a/"}],
    pages,
    cap_khac=[("chăm sóc khách hàng doanh nghiệp", "/san-pham/cham-soc-khach-hang/"), ("chăm sóc khách hàng doanh nghiệp", "/blog/bai-a/")],
)
expect(len(rs_multi) == 2 and rs_multi[0]["path"] == "/san-pham/cham-soc-khach-hang/" and rs_multi[1]["path"] == "/blog/bai-a/",
       "1 từ khoá có 2 trang đích → chấm riêng 2 dòng")
expect("bộ khác" not in rs_multi[0]["muc"][5]["chi_tiet"] and "bộ khác" not in rs_multi[1]["muc"][5]["chi_tiet"],
       "các trang đích cùng 1 từ khoá không tự báo tranh nhau là 'bộ khác'")

print("Bản quét cũ (chưa lưu mở bài / anchor):")
old = {u: {k_: v for k_, v in r_.items() if k_ not in ("mo_bai", "anchor_noi_bo")} for u, r_ in pages.items()}
r = op.cham("chăm sóc khách hàng doanh nghiệp", "/san-pham/cham-soc-khach-hang/", old)
k = {m["ma"]: m["ket_qua"] for m in r["muc"]}
expect(k["mo_bai"] == op.KHONG_RO and k["anchor"] == op.KHONG_RO and r["toi_da"] == 4, "2 mục ⚪ chưa có dữ liệu, chấm trên 4")

print(f"\n{'TẤT CẢ ĐẠT' if not failures else f'{failures} MỤC KHÔNG ĐẠT'}")
sys.exit(1 if failures else 0)
