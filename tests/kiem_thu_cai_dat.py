"""Kiểm thử trang Cài đặt: ghi cau-hinh.yaml giữ ghi chú, sao lưu, kiểm tra giá trị, khôi phục. Chạy trên BẢN SAO file."""
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ["SEO_DATA_DIR"] = tempfile.mkdtemp(prefix="seo-test-")
os.environ.setdefault("SEO_CONFIG", str(Path(__file__).resolve().parent / "cau-hinh-mau-kiem-thu.yaml"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import yaml  # noqa: E402

from seo import cai_dat as cd  # noqa: E402
from seo.config import CONFIG_PATH  # noqa: E402

failures = 0


def expect(cond, label):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + label)
    failures += 0 if cond else 1


tmp = Path(tempfile.mkdtemp(prefix="seo-cfg-")) / "cau-hinh.yaml"
shutil.copy2(CONFIG_PATH, tmp)
goc = tmp.read_bytes()

print("Ghi file cài đặt:")
bk, err = cd.luu({("nguong", "meta_dai_toi_da"): 155,
                  ("trang_chinh",): ["/", "/bang-gia/", "/blog/moi/"],
                  ("google", "tu_khoa_thuong_hieu"): r"acmecorp|acme\s*cloud?",
                  ("luu_tru", "giu_moi_ban_ngay"): 45}, path=tmp)
txt = tmp.read_text(encoding="utf-8")
cfg = yaml.safe_load(txt)
expect(not err and bk and bk.exists() and bk.read_bytes() == goc, "sao lưu đúng bản cũ trước khi ghi")
expect(cfg["nguong"]["meta_dai_toi_da"] == 155 and cfg["trang_chinh"] == ["/", "/bang-gia/", "/blog/moi/"]
       and cfg["luu_tru"]["giu_moi_ban_ngay"] == 45, "giá trị mới đọc lại đúng")
expect(cfg["google"]["tu_khoa_thuong_hieu"] == r"acmecorp|acme\s*cloud?", "regex có dấu \\ giữ nguyên")
expect("meta_dai_toi_da: 155" in txt and "# chỉ GHI NHẬN" in txt
       and "# =====================================================================" in txt, "giữ ghi chú # trong file")
expect("giu_moi_ban_ngay: 45    # trong 30 ngày" in txt, "giữ ghi chú cuối dòng của giá trị vừa sửa")
expect(b"\r\n" in tmp.read_bytes() if b"\r\n" in goc else True, "giữ kiểu xuống dòng của file gốc")
expect('- "/blog/moi/"' in txt, "danh sách giữ kiểu chuỗi có ngoặc kép")
expect(cfg["quy_tac_noi_dung"] == yaml.safe_load(goc.decode("utf-8"))["quy_tac_noi_dung"], "phần không sửa giữ nguyên")

print("Quy tắc nội dung, chuyển hướng, cặp VI ↔ EN:")
rules, errs = cd.quy_tac_tu_bang([
    {"ten": "Giá cũ 99k", "cum_tu": r"99\.?000", "pham_vi": ["noi_dung", "meta"], "muc_do": "loi"},
    {"ten": "", "cum_tu": ""},
    {"ten": "Mẫu hỏng", "cum_tu": "(abc"}])
expect(len(rules) == 2 and len(errs) == 1 and "Mẫu hỏng" not in errs[0] or "(abc" in errs[0], "báo lỗi regex hỏng, bỏ dòng trống")
rules, errs = cd.quy_tac_tu_bang([{"ten": "Giá cũ 99k", "cum_tu": r"99\.?000", "pham_vi": ["noi_dung", "meta"],
                                   "tru_url": "/blog/", "muc_do": "loi"}])
redir, e2 = cd.chuyen_huong_tu_bang([{"tu": "https://example.com/cu/", "den": "/moi/"}, {"tu": "/x/", "den": ""}])
pairs, e3 = cd.cap_vi_en_tu_bang([{"vi": "/gioi-thieu/", "en": "/en/about/"}])
expect(redir and redir[0]["tu"] == "/cu/" and len(e2) == 1, "chuyển hướng: URL đầy đủ → đường dẫn, báo dòng thiếu đích")
_, err = cd.luu({("quy_tac_noi_dung",): rules, ("chuyen_huong_bat_buoc",): redir, ("cap_vi_en",): dict(pairs)}, path=tmp)
txt = tmp.read_text(encoding="utf-8")
cfg = yaml.safe_load(txt)
expect(not err and cfg["quy_tac_noi_dung"][0]["pham_vi"] == ["noi_dung", "meta"] and cfg["quy_tac_noi_dung"][0]["muc_do"] == "loi",
       "ghi quy tắc mới")
expect("pham_vi: [noi_dung, meta]" in txt and '{tu: /cu/, den: /moi/}' in txt.replace('"', ""), "giữ kiểu viết gọn [..] / {..}")
expect(cfg["cap_vi_en"] == {"/gioi-thieu/": "/en/about/"}, "ghi cặp VI ↔ EN")

print("Kiểm tra giá trị:")
p, e = cd.kiem_danh_sach_path(["/a/", "https://example.com/b/", "abc", "/a/"], "Trang chính")
expect(p == ["/a/", "/b/"] and len(e) == 1, "đường dẫn: chuẩn hoá, bỏ trùng, báo dòng sai")
expect(cd.kiem_regex("abc(") != "" and cd.kiem_regex("acme|cloud") == "", "kiểm tra regex")

print("Sao lưu & khôi phục:")
ds = cd.danh_sach_sao_luu()
expect(len(ds) == 2, "mỗi lần lưu có 1 bản sao lưu")
expect(cd.khoi_phuc(ds[-1].name, path=tmp) == "" and tmp.read_bytes() == goc, "khôi phục bản đầu tiên = file gốc")
expect(len(cd.danh_sach_sao_luu()) == 3, "khôi phục cũng sao lưu bản đang dùng trước")
bk_tc = cd.sao_luu(tmp, ly_do="thu-cong-ban_chuan")
t_tc, ld_tc = cd.thoi_diem_sao_luu(bk_tc.name)
expect(bk_tc.exists() and t_tc is not None and ld_tc == "thu-cong-ban_chuan",
       "tự tạo bản sao lưu thủ công kèm ghi chú (thu-cong-...)")

print("Phân loại trang thông minh 2 lớp (Schema + Sitemap con + Quy tắc riêng):")
from seo import config as seo_cfg, phan_loai, store  # noqa: E402

# 1. Kiểm thử URL phẳng /%postname%/ nhận diện qua Schema JSON-LD & Sitemap con trong DB
store.save_run({
    "site": "live", "base": "https://example.com", "mode": "full",
    "started": "2026-11-17T08:30:00", "finished": "2026-11-17T08:35:00",
    "sitemap_sources": {
        "/bai-viet-khong-schema/": "post-sitemap.xml",
        "/may-loc-khong-khi-x1/": "product-sitemap.xml",
        "/chuyen-muc-suc-khoe/": "category-sitemap.xml",
    },
    "pages": {
        "https://example.com/kinh-nghiem-chon-sofa/": {"path": "/kinh-nghiem-chon-sofa/", "status": 200, "schema_types": ["BlogPosting"]},
        "https://example.com/phan-mem-ke-toan-pro/": {"path": "/phan-mem-ke-toan-pro/", "status": 200, "schema_types": ["SoftwareApplication"]},
        "https://example.com/blog/kien-thuc-noi-that/": {"path": "/blog/kien-thuc-noi-that/", "status": 200, "schema_types": ["CollectionPage"]},
        "https://example.com/bai-viet-khong-schema/": {"path": "/bai-viet-khong-schema/", "status": 200, "schema_types": ["WebPage"]},
        "https://example.com/may-loc-khong-khi-x1/": {"path": "/may-loc-khong-khi-x1/", "status": 200, "schema_types": ["WebPage"]},
        "https://example.com/chuyen-muc-suc-khoe/": {"path": "/chuyen-muc-suc-khoe/", "status": 200, "schema_types": ["WebPage"]},
    },
}, [])
phan_loai.xoa_bo_nho_dem()
expect(phan_loai.loai_trang("/kinh-nghiem-chon-sofa/") == "Bài blog", "URL phẳng có Schema BlogPosting → Bài blog")
expect(phan_loai.loai_trang("/phan-mem-ke-toan-pro/") == "Sản phẩm / Dịch vụ", "URL phẳng có Schema SoftwareApplication → Sản phẩm / Dịch vụ")
expect(phan_loai.loai_trang("/blog/kien-thuc-noi-that/") == "Blog – danh mục", "/blog/<chuyen-muc>/ có CollectionPage → Blog – danh mục")
expect(phan_loai.loai_trang("/bai-viet-khong-schema/") == "Bài blog", "URL phẳng nằm trong post-sitemap.xml → Bài blog")
expect(phan_loai.loai_trang("/may-loc-khong-khi-x1/") == "Sản phẩm / Dịch vụ", "URL phẳng nằm trong product-sitemap.xml → Sản phẩm / Dịch vụ")
expect(phan_loai.loai_trang("/chuyen-muc-suc-khoe/") == "Blog – danh mục", "URL phẳng nằm trong category-sitemap.xml → Blog – danh mục")
expect(phan_loai.loai_trang("/tin-tuc/cap-nhat-thi-truong/") == "Bài blog" and phan_loai.loai_trang("/gioi-thieu/") == "Giới thiệu / Liên hệ / FAQ",
       "mở rộng từ điển đường dẫn phổ biến (/tin-tuc/, /gioi-thieu/)")

# 2. Kiểm thử Lớp 2: Quy tắc phân loại riêng do người dùng cấu hình trong Cài đặt
pl_rules, pl_errs = cd.phan_loai_tu_bang([
    {"mau": "https://example.com/linh-vuc/", "loai": "Sản phẩm / Dịch vụ"},
    {"mau": r"^/ho-so-nang-luc/", "loai": "Giới thiệu / Liên hệ / FAQ"},
    {"mau": "(loi-regex", "loai": "Bài blog"},
])
expect(len(pl_rules) == 2 and len(pl_errs) == 1 and pl_rules[0]["mau"] == "/linh-vuc/",
       "phan_loai_tu_bang: chuẩn hoá URL đầy đủ thành đường dẫn và bắt lỗi regex hỏng")
old_cfg_global = seo_cfg.CONFIG_PATH
try:
    seo_cfg.CONFIG_PATH = tmp
    cd.CONFIG_PATH = tmp
    _, err_pl = cd.luu({("phan_loai_trang",): pl_rules[:2]}, path=tmp)
    expect(not err_pl and phan_loai.loai_trang("/linh-vuc/thiet-ke-kien-truc/") == "Sản phẩm / Dịch vụ"
           and phan_loai.loai_trang("/ho-so-nang-luc/2026/") == "Giới thiệu / Liên hệ / FAQ",
           "quy tắc phân loại riêng trong Cài đặt được ưu tiên áp dụng ngay sau khi lưu")
finally:
    seo_cfg.CONFIG_PATH = old_cfg_global
    cd.CONFIG_PATH = old_cfg_global
    phan_loai.xoa_bo_nho_dem()

if __name__ == "__main__":
    print(f"\n{'TẤT CẢ ĐẠT' if not failures else f'{failures} MỤC KHÔNG ĐẠT'}")
    sys.exit(1 if failures else 0)
