"""Kiểm thử Đợt ④: chỉ số chính nhóm URL (sự kiện chính GA4 theo trang bấm) + lọc VI / EN. Kho dữ liệu TẠM."""
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

os.environ["SEO_DATA_DIR"] = tempfile.mkdtemp(prefix="seo-test-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from seo import theo_doi_url as tdu  # noqa: E402
from seo.google_sync import _con  # noqa: E402
from seo.phan_loai import ngon_ngu  # noqa: E402

failures = 0
B = "https://hdrmerge.com"


def expect(cond, label):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + label)
    failures += 0 if cond else 1


with _con() as con:
    con.executemany("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)", [
        ("2026-11-05", "trang", B + "/bang-gia/", "", 3, 40, 40 * 5.0),
        ("2026-11-12", "trang", B + "/bang-gia/", "", 2, 40, 40 * 6.0)])
    # ga4_ngay: date, kieu, a, b, sessions, users, engaged, key_events – kieu 'cta' = lần bấm theo trang
    con.executemany("INSERT INTO ga4_ngay VALUES (?,?,?,?,?,?,?,?)", [
        ("2026-11-03", "cta", "/bang-gia/", "", 0, 4, 0, 6),
        ("2026-11-05", "cta", "/bang-gia/", "", 0, 2, 0, 4),
        ("2026-11-12", "cta", "/bang-gia/", "", 0, 1, 0, 2),
        ("2026-11-12", "cta", "/", "", 0, 3, 0, 3),
        ("2026-11-12", "organic", "/bang-gia/", "", 5, 5, 3, 1)])   # kiểu khác – không được tính

print("Chỉ số chính nhóm URL:")
gid = tdu.add_group("Bán hàng", "", 10)
g = next(x for x in tdu.list_groups() if x["id"] == gid)
expect(g["chi_so_chinh"] == "clicks", "nhóm mới: chỉ số chính mặc định = Lượt nhấp")
tdu.set_chi_so(gid, "su_kien")
expect(next(x for x in tdu.list_groups() if x["id"] == gid)["chi_so_chinh"] == "su_kien", "đổi chỉ số chính → lưu")
tdu.set_chi_so(gid, "khong-co")
expect(next(x for x in tdu.list_groups() if x["id"] == gid)["chi_so_chinh"] == "clicks", "giá trị lạ → về mặc định")
expect(tdu.cta_tu() == "2026-11-03", "ngày đầu có dữ liệu sự kiện")

cur, prev = (date(2026, 11, 10), date(2026, 11, 16)), (date(2026, 11, 3), date(2026, 11, 9))
rows = tdu.stats(["/bang-gia/", "/"], cur, prev)
r = {x["path"]: x for x in rows}
expect(r["/bang-gia/"]["cur"]["su_kien"] == 2 and r["/bang-gia/"]["prev"]["su_kien"] == 10,
       "sự kiện theo trang bấm: kỳ này 2, kỳ trước 10 (không lẫn kiểu organic)")
expect(r["/"]["cur"]["su_kien"] == 3 and r["/"]["cur"]["nguoi_bam"] == 3, "trang chủ: 3 lần bấm, 3 người")
sm = tdu.tom_tat(rows)
expect(sm["cur"]["su_kien"] == 5 and sm["prev"]["su_kien"] == 10, "tóm tắt nhóm cộng sự kiện")
al = {a["ma"] for a in tdu.alerts(rows)}
expect("url-giam-su-kien" in al, "sự kiện giảm ≥ 50% (kỳ trước ≥ 3) → cảnh báo")

rows_old = tdu.stats(["/bang-gia/"], (date(2026, 11, 3), date(2026, 11, 9)), (date(2026, 10, 27), date(2026, 11, 2)))
expect(rows_old[0]["prev"]["su_kien"] is None and tdu.tom_tat(rows_old)["prev"]["su_kien"] is None,
       "kỳ trước có ngày trước khi có dữ liệu sự kiện → không so (None, tránh ▲ ảo)")
expect("url-giam-su-kien" not in {a["ma"] for a in tdu.alerts(rows_old)}, "không so được → không cảnh báo")

print("Nhóm gợi ý:")
tdu.tao_goi_y(["/", "/bang-gia/", "/blog/a/"])
gs = {x["ten"]: x for x in tdu.list_groups()}
expect(gs["Trang bán hàng – VI"]["chi_so_chinh"] == "su_kien" and gs["Blog – VI"]["chi_so_chinh"] == "clicks",
       "trang bán hàng → Sự kiện chính · blog → Lượt nhấp")

print("Lọc ngôn ngữ (theo đường dẫn):")
ps = ["/", "/bang-gia/", "/en/", "/en/pricing/"]
expect([p for p in ps if ngon_ngu(p) == "vi"] == ["/", "/bang-gia/"] and
       [p for p in ps if ngon_ngu(p) == "en"] == ["/en/", "/en/pricing/"], "VI / EN tách đúng")

print("Chỉ số mở rộng (Impressions, CTR, Thời gian TB trên trang) + tuỳ chỉnh hiển thị giống GA4:")
with _con() as con:
    con.executemany("INSERT INTO ga4_ngay VALUES (?,?,?,?,?,?,?,?)", [
        ("2026-11-12", "trang", "/bang-gia/", "", 10, 8, 7, 950.0),
        ("2026-11-05", "trang", "/bang-gia/", "", 5, 4, 3, 300.0)])
rows_ext = tdu.stats(["/bang-gia/"], cur, prev)
u_cur = rows_ext[0]["cur"]
expect(abs(u_cur["thoi_gian_tb"] - 95.0) < 0.01 and tdu.fmt_thoi_gian(u_cur["thoi_gian_tb"]) == "1p 35s"
       and abs(u_cur["ty_le_tuong_tac"] - 70.0) < 0.01 and abs(u_cur["ctr"] - 5.0) < 0.01,
       "tính đúng Thời gian TB trên trang (1p 35s), Tỷ lệ tương tác (70%), CTR (5%)")
g_sale = gs["Trang bán hàng – VI"]
expect(tdu.get_chi_so_hien_thi(g_sale) == ["su_kien", "clicks", "impressions", "thoi_gian_tb"],
       "mặc định 4 chỉ số xem nhanh cho nhóm bán hàng (chỉ số chính đứng đầu)")
tdu.set_chi_so_hien_thi(g_sale["id"], ["su_kien", "thoi_gian_tb", "ty_le_tuong_tac", "ctr", "impressions"])
g_sale_after = next(x for x in tdu.list_groups() if x["id"] == g_sale["id"])
expect(tdu.get_chi_so_hien_thi(g_sale_after) == ["su_kien", "thoi_gian_tb", "ty_le_tuong_tac", "ctr", "impressions"],
       "tuỳ chỉnh danh sách chỉ số hiển thị theo nhóm (lưu & đọc lại đúng thứ tự)")

print(f"\n{'TẤT CẢ ĐẠT' if not failures else f'{failures} MỤC KHÔNG ĐẠT'}")
sys.exit(1 if failures else 0)
