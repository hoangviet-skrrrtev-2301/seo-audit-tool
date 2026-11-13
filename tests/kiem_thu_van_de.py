"""Kiểm thử phân nhóm vấn đề, so sánh với lần trước, chấp nhận / bỏ qua. Chạy trên kho dữ liệu TẠM."""
import ast
import os
import sys
import tempfile
from pathlib import Path

os.environ["SEO_DATA_DIR"] = tempfile.mkdtemp(prefix="seo-test-")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from seo import van_de as vd  # noqa: E402

failures = 0


def expect(cond, label):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + label)
    failures += 0 if cond else 1


print("Mọi mã vấn đề đều có nhóm:")
codes = set()
for f in ["seo/checks.py", "seo/cau_truc.py", "seo/vi_en.py", "seo/schema_check.py", "seo/cwv.py"]:
    for n in ast.walk(ast.parse((ROOT / f).read_text(encoding="utf-8"))):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.replace("-", "").isalnum() \
                and "-" in n.value and n.value.islower() and n.value.split("-")[0] in {
                    "thieu", "title", "meta", "h1", "nhieu", "noi", "anh", "link", "mo", "trang", "khong", "robots",
                    "sitemap", "noindex", "canonical", "hreflang", "lang", "schema", "tai", "chuoi", "llms", "ket",
                    "vien", "cwv", "quy", "301"}:
            codes.add(n.value)
unknown = sorted(c for c in codes if vd.thong_tin(c)["nhom_con"] == "Khác" and c not in vd.KHONG_TINH)
expect(not unknown, f"không còn mã nào rơi vào nhóm 'Khác' ({len(codes)} mã) {unknown[:8]}")
expect(vd.thong_tin("http-404")["ten"] == "Trang trả mã 404" and vd.thong_tin("http-404")["nhom"] == "Technical",
       "mã http-xxx → Technical, tên theo mã")
expect(vd.thong_tin("schema-ngay-sai")["nhom"] == "On-page", "schema → On-page")


def iss(url, ma, muc="canh_bao", mo_ta="x"):
    return {"url": url, "ma": ma, "muc_do": muc, "nhom": "", "mo_ta": mo_ta, "chi_tiet": ""}


print("Tổng hợp + so sánh:")
cur = [iss("/a/", "thieu-meta"), iss("/b/", "thieu-meta"), iss("/c/", "link-gay", "loi"),
       iss("/x/", "quy-tac", "loi", "Còn nhắc Legacy Sync Module [noi_dung]"),
       iss("/vi/", "vien-thieu-en", "thong_tin")]
prev = [iss("/a/", "thieu-meta"), iss("/d/", "anh-loi", "loi")]
T = {t["loai"]: t for t in vd.tong_hop(vd.loc(cur), vd.loc(prev))}
expect("vien-thieu-en" not in T, "thiếu bản EN không tính là vấn đề (theo dõi riêng ở VI ↔ EN)")
expect(T["thieu-meta"]["so_url"] == 2 and T["thieu-meta"]["chenh"] == 1 and T["thieu-meta"]["moi"] == ["/b/"],
       "đếm URL, chênh lệch +1, URL mới")
expect(T["anh-loi"]["so_url"] == 0 and T["anh-loi"]["het"] == ["/d/"], "loại đã hết so với lần trước vẫn hiện (✅ đã hết)")
expect("quy-tac:Còn nhắc Legacy Sync Module" in T, "mỗi quy tắc riêng là một loại")
order = [t["nhom"] for t in vd.tong_hop(vd.loc(cur))]
expect(order == sorted(order, key=vd.NHOM_LON.index), "sắp theo thứ tự nhóm Technical → On-page → Liên kết …")
expect(vd.dem_muc(vd.loc(cur)) == {"loi": 2, "canh_bao": 2, "thong_tin": 0}, "đếm theo mức độ")

print("Chấp nhận / bỏ qua:")
vd.chap_nhan("thieu-meta", ["/a/"], "cố ý")
expect([i["url"] for i in vd.loc(cur) if i["ma"] == "thieu-meta"] == ["/b/"], "chấp nhận 1 URL → chỉ ẩn URL đó")
vd.chap_nhan("link-gay", ["*"])
expect(not [i for i in vd.loc(cur + [iss("/moi/", "link-gay", "loi")]) if i["ma"] == "link-gay"],
       "chấp nhận cả loại → ẩn cả URL xuất hiện sau này")
expect(len([i for i in vd.loc(cur, an_chap_nhan=False) if i["ma"] == "link-gay"]) == 1, "bật 'hiện cả đã chấp nhận' vẫn thấy")
vd.bo_chap_nhan("link-gay", "*")
expect(len([i for i in vd.loc(cur) if i["ma"] == "link-gay"]) == 1, "bỏ chấp nhận → hiện lại")
expect(len(vd.chap_nhan_list()) == 1 and vd.chap_nhan_list()[0]["ly_do"] == "cố ý", "lưu lý do")

print("Ghi chú thay đổi + gợi ý link:")
from seo import ghi_chu_thay_doi as gctd  # noqa: E402
c = {"url": "/a/", "loai": "H1 thay đổi", "truoc": "Y", "sau": "X"}
gctd.save(c, gctd.TRANG_THAI[1], "upload bảng giá")
expect(gctd.load()[gctd.khoa(dict(c, truoc="Z"))]["ghi_chu"] == "upload bảng giá",
       "ghi chú gắn với (URL, loại, giá trị sau) – giữ khi so 2 bản khác có cùng thay đổi")
gctd.save(c, "", "")
expect(gctd.khoa(c) not in gctd.load(), "xoá trạng thái + ghi chú → bỏ dòng")
from seo import lien_ket as lk  # noqa: E402
B = "https://example.com"
P = {B + p: {"url": B + p, "path": p, "status": 200, "chuyen_huong": [], "title": t, "h1": [t], "noindex": False,
             "internal_links": [B + x for x in links], "link_vi_tri": {B + x: "noi_dung" for x in links}}
     for p, t, links in [("/", "Trang chủ", ["/blog/quan-ly-kho/"]), ("/blog/quan-ly-kho/", "Hướng dẫn quản lý kho hàng", []),
                         ("/blog/meo-kho-hang/", "Mẹo quản lý kho hàng", ["/"]), ("/blog/ke-toan/", "Nghiệp vụ kế toán", ["/"])]}
lrun = {"base": B, "pages": P}
rows_, _ = lk.metrics(lrun)
expect(lk.goi_y(lrun, rows_, B + "/blog/meo-kho-hang/", "nguon")[0] == "/blog/quan-ly-kho/",
       "gợi ý trang nên link tới trang mồ côi: chủ đề gần nhất đứng đầu")

if __name__ == "__main__":
    print(f"\n{'TẤT CẢ ĐẠT' if not failures else f'{failures} MỤC KHÔNG ĐẠT'}")
    sys.exit(1 if failures else 0)
