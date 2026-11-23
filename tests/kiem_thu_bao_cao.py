"""Kiểm thử mục 📑 Báo cáo: kỳ tuần / tháng, tạm tính → đã chốt, báo cáo ngày, giữ 90 ngày, giữ bản quét, việc nên làm."""
import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ["SEO_DATA_DIR"] = tempfile.mkdtemp(prefix="seo-test-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from seo import bao_cao as bc  # noqa: E402
from seo import store  # noqa: E402
from seo.google_sync import _con  # noqa: E402

failures = 0
B = "https://example.com"


def expect(cond, label):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + label)
    failures += 0 if cond else 1


def run(started, issues, n=3):
    pages = {f"{B}/p{i}/": {"url": f"{B}/p{i}/", "path": f"/p{i}/", "status": 200} for i in range(n)}
    return store.save_run({"site": "live", "base": B, "mode": "full", "started": started, "finished": started,
                           "pages": pages}, issues)


def iss(url, ma, muc="canh_bao"):
    return {"url": url, "muc_do": muc, "nhom": "On-page", "ma": ma, "mo_ta": f"vấn đề {ma}", "chi_tiet": ""}


print("Kỳ báo cáo:")
expect(bc.tuan_cua(date(2026, 11, 7)) == (date(2026, 11, 2), date(2026, 11, 8)), "tuần = thứ Hai → Chủ nhật")
expect(bc.thang_cua(date(2026, 2, 10)) == (date(2026, 2, 1), date(2026, 2, 28)), "tháng 2 có 28 ngày")
expect(bc.ky_truoc("tuan", date(2026, 11, 2), date(2026, 11, 8)) == (date(2026, 10, 26), date(2026, 11, 1)), "tuần trước")
expect(bc.ky_truoc("thang", date(2026, 3, 1), date(2026, 3, 31)) == (date(2026, 2, 1), date(2026, 2, 28)), "tháng trước")
expect(bc._lang("/en/") == "EN" and bc._lang("/en") == "EN" and bc._lang("/enjoy/") == "VI", "tách VI / EN theo đường dẫn")

# dữ liệu Search Console: 26/10 → 08/11 mỗi ngày 10 hiển thị, 2 nhấp
with _con() as con:
    d = date(2026, 10, 26)
    while d <= date(2026, 11, 8):
        con.execute("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)", (str(d), "tong", "", "", 2, 10, 10 * 5.0))
        con.execute("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)", (str(d), "trang", B + "/p1/", "", 2, 10, 10 * 5.0))
        d += timedelta(days=1)

print("Chỉ tính ngày đã đủ số liệu, so đúng số ngày đó của kỳ trước:")
st1, tom = bc.tao_ky("tuan", date(2026, 11, 2), last=date(2026, 11, 8))     # sáng thứ Hai: Google có tới Chủ nhật
rep1 = bc.lay(bc.danh_sach(["tuan"])[0]["id"])["du_lieu"]
expect(st1 == "tam_tinh" and rep1["so_ngay_du"] == 5 and rep1["ngay_du"] == ["2026-11-02", "2026-11-06"],
       "sáng thứ Hai: chỉ tính T2–T6 (5/7 ngày), T7 + CN chưa đủ số liệu → đang cập nhật")
expect(rep1["so_voi"] == ["2026-10-26", "2026-10-30"] and "10 nhấp (+0)" in tom and "đủ 5/7 ngày (T2–T6)" in tom,
       "so với T2–T6 tuần trước (cùng số ngày) → không báo giảm giả")
ng = {x["ma"]: x for x in rep1["nguon"]}
expect(set(ng) == {"quet", "gsc", "ga4", "psi", "index"} and ng["gsc"]["trang_thai"] == "dang_cap_nhat"
       and "T7–CN chưa đủ" in ng["gsc"]["ghi_chu"] and ng["gsc"]["ngay"] == "02/11 – 06/11 (5/7 ngày)",
       "bảng nguồn dữ liệu: Search Console đang cập nhật, ghi rõ ngày + ngày còn thiếu")
expect(ng["psi"]["trang_thai"] == "chua_co" and ng["quet"]["trang_thai"] == "chua_co"
       and "GSC 🟡" in bc.danh_sach(["tuan"])[0]["nguon_ngan"], "nguồn chưa có ghi ⚪, danh sách có tóm tắt nguồn")
st_t, _ = bc.tao_ky("tuan", date(2026, 11, 2), last=date(2026, 11, 9))
expect(st_t == "tam_tinh" and bc.lay(bc.danh_sach(["tuan"])[0]["id"])["du_lieu"]["so_ngay_du"] == 6,
       "sáng thứ Ba: đủ T2–T7 (6/7), báo cáo được ghi đè")
st2, _ = bc.tao_ky("tuan", date(2026, 11, 2), last=date(2026, 11, 10))
lst = bc.danh_sach(["tuan"])
expect(st2 == "da_chot" and len(lst) == 1 and lst[0]["trang_thai"] == "da_chot",
       "sáng thứ Tư: đủ cả tuần → đã chốt, vẫn chỉ 1 bản báo cáo cho tuần đó")
st3, _ = bc.tao_ky("thang", date(2026, 10, 1), last=date(2026, 11, 2))     # sáng ngày 3: Google có tới ngày 2
expect(st3 == "da_chot", "báo cáo tháng sáng ngày 3 đã đủ cả tháng → đã chốt ngay")

print("Báo cáo ngày + giữ bản quét:")
r1 = run("2026-11-05T08:30:00", [iss(f"{B}/p1/", "meta-dai")])
r2 = run("2026-11-06T08:30:00", [iss(f"{B}/p2/", "title-ngan", "loi")])
r3 = run("2026-11-06T15:00:00", [iss(f"{B}/p2/", "title-ngan", "loi")])
tom = bc.tao_ngay(date(2026, 11, 6))
rep = bc.lay(bc.danh_sach(["ngay"])[0]["id"])["du_lieu"]
expect(rep["quet"]["run_id"] == r3 and rep["quet"]["run_truoc"] == r1,
       "báo cáo ngày = bản quét cuối ngày so với bản cuối của NGÀY TRƯỚC")
expect(len(rep["quet"]["moi"]) == 1 and len(rep["quet"]["het"]) == 1 and rep["co_thay_doi"], "vấn đề mới / đã hết")
expect(bc.tao_ngay(date(2026, 11, 4)) is None, "ngày không quét → không có báo cáo ngày")
# Kiểm tra báo cáo ngày: khi dữ liệu ngày hôm qua chưa đủ → tam_tinh, phiên sau đủ dữ liệu → tự động ghi đè thành da_chot
r_08 = run("2026-11-08T08:30:00", [])
bc.tao_ngay(date(2026, 11, 8))   # hom_qua = 07/11 > ngay_du(08/11) = 06/11 → đang cập nhật
b08_truoc = next(x for x in bc.danh_sach(["ngay"]) if x["ky_tu"] == "2026-11-08")
expect(b08_truoc["trang_thai"] == "tam_tinh", "báo cáo ngày khi GSC hôm qua chưa chốt → trạng thái Đang cập nhật (tam_tinh)")
with _con() as con:
    con.execute("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)", ("2026-11-09", "tong", "", "", 5, 25, 25 * 4.0))
bc.cap_nhat(date(2026, 11, 9), log=None)   # lúc này ngay_du(09/11) = 07/11 == hom_qua của báo cáo 08/11
b08_list = [x for x in bc.danh_sach(["ngay"]) if x["ky_tu"] == "2026-11-08"]
expect(len(b08_list) == 1 and b08_list[0]["id"] == b08_truoc["id"] and b08_list[0]["trang_thai"] == "da_chot",
       "phiên sau đủ dữ liệu → ghi đè tại chỗ báo cáo ngày (giữ nguyên ID, không tạo bản mới) và chuyển sang Đã chốt")
expect(bc.lay(b08_list[0]["id"])["du_lieu"]["google"]["ngay"] == "2026-11-07",
       "báo cáo ngày thống kê đúng dữ liệu Google của ngày hôm qua (07/11)")
b07_bu = [x for x in bc.danh_sach(["ngay"]) if x["ky_tu"] == "2026-11-07"]
expect(
    len(b07_bu) == 1
    and bc.lay(b07_bu[0]["id"])["du_lieu"].get("tao_bu") is True
    and "Tạo bù" in b07_bu[0]["tom_tat"]
    and bc.lay(b07_bu[0]["id"])["du_lieu"]["google"]["ngay"] == "2026-11-06",
    "tự động tạo bù Báo cáo Ngày cho ngày tắt máy (07/11) với đầy đủ số liệu Google ngày 06/11 và giữ trạng thái bản quét #3",
)
# Khi tắt công tắc tao_bu_bao_cao_ngay -> ẩn/xoá báo cáo ngày tạo bù; khi bật lại -> tự động tạo bù lại
bc.cap_nhat(date(2026, 11, 9), log=None, cfg={"lich_tu_dong": {"che_do": "mac_dinh", "tao_bu_bao_cao_ngay": False}})
expect(
    not any(x["ky_tu"] == "2026-11-07" for x in bc.danh_sach(["ngay"])),
    "khi TẮT công tắc tao_bu_bao_cao_ngay → không tạo bù và tự ẩn báo cáo của ngày tắt máy",
)
bc.cap_nhat(date(2026, 11, 9), log=None, cfg={"lich_tu_dong": {"che_do": "mac_dinh", "tao_bu_bao_cao_ngay": True}})
expect(
    any(x["ky_tu"] == "2026-11-07" for x in bc.danh_sach(["ngay"])),
    "khi BẬT lại công tắc tao_bu_bao_cao_ngay → tự động tạo bù lại báo cáo ngày tắt máy",
)
# Kiểm tra báo cáo ngày đã chốt nhưng lúc đó GA4 tạm thiếu ('chua_co'), sau đó ga4_ngay đồng bộ bù → tự động ghi đè bổ sung GA4 🟢 Đủ
with _con() as con:
    con.execute("INSERT OR REPLACE INTO dong_bo VALUES ('ga4', '2026-10-26', '2026-11-09', '2026-11-10T08:30:00', '123456')")
    con.execute("INSERT INTO ga4_ngay VALUES (?,?,?,?,?,?,?,?)", ("2026-11-07", "kenh", "Organic Search", "", 19, 14, 15, 6.0))
bc.cap_nhat(date(2026, 11, 10), log=None)
b08_after_ga4 = bc.lay(b08_list[0]["id"])["du_lieu"]
ng_b08 = {x["ma"]: x for x in b08_after_ga4["nguon"]}
expect(
    b08_after_ga4["google"]["ga4"]["phien"] == 19
    and ng_b08["ga4"]["trang_thai"] == "du"
    and "07/11" in ng_b08["ga4"]["ghi_chu"]
    and "hôm qua" not in ng_b08["ga4"]["ghi_chu"],
    "khi dữ liệu GA4 về trễ sau khi GSC đã chốt → tự động ghi đè bổ sung GA4 (🟢 Đủ) và ghi rõ ngày 07/11 thay vì 'hôm qua'",
)
bc.luu("ngay", date(2026, 7, 1), date(2026, 7, 1), "da_chot", "cũ", {})
expect(bc.don_bao_cao_ngay(date(2026, 11, 7)) == 1 and all(r["ky_tu"] != "2026-07-01" for r in bc.danh_sach()),
       "báo cáo ngày quá 90 ngày bị dọn, tuần / tháng giữ nguyên")
bc.luu("tuan", date(2026, 9, 7), date(2026, 9, 13), "da_chot", "giữ", {"quet": {"run_id": r1, "run_truoc": None}})
expect(r1 in bc.run_can_giu(), "bản quét gắn với báo cáo tuần được đánh dấu giữ")
old = [x["id"] for x in store.prune_plan({"giu_moi_ban_ngay": 0, "sau_do": "thang"}, today=date(2027, 1, 1))]
expect(r1 not in old, "quy tắc dọn bản quét không xoá bản báo cáo tuần đang dùng")

print("Việc nên làm:")
v = bc._viec_nen_lam({
    "quet": {"moi": [{"ten": "Lỗi 404", "muc_do": "loi", "urls": ["/a/"]}]},
    "google": {"canh_bao": [{"ma": "gsc-trang-giam", "url": "/en/x/", "muc_do": "canh_bao", "mo_ta": "giảm"},
                            {"ma": "gsc-trang-giam", "url": "/vi-y/", "muc_do": "canh_bao", "mo_ta": "giảm"}],
               "co_hoi": [{"tu_khoa": "hdr", "trang": "/en/", "position": 9.0}],
               "ctr_thap": [{"path": "/bang-gia/"}]},
    "tu_khoa": [{"ten": "Chung", "canh_bao": [{"ma": "tk-tut", "url": "/en/", "mo_ta": "tụt EN"},
                                               {"ma": "tk-tut", "url": "/", "mo_ta": "tụt VI"}]}]})
txt = " | ".join(x["viec"] for x in v)
expect(v[0]["muc_do"] == "loi" and "Lỗi 404" in v[0]["viec"], "lỗi website mới đứng đầu")
expect("/en/x/" not in txt and "tụt EN" not in txt and "\"hdr\"" not in txt, "trang EN (tạm gác) không vào việc nên làm")
expect("/vi-y/" in txt and "tụt VI" in txt and "meta description" in txt, "việc của trang VI vẫn có, CTR thấp → meta description")

if __name__ == "__main__":
    print(f"\n{'TẤT CẢ ĐẠT' if not failures else f'{failures} MỤC KHÔNG ĐẠT'}")
    sys.exit(1 if failures else 0)
