"""Kiểm thử bộ từ khoá theo thị trường, theo dõi URL theo nhóm, tốc độ gộp lần đo mới nhất. Kho dữ liệu TẠM."""
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

os.environ["SEO_DATA_DIR"] = tempfile.mkdtemp(prefix="seo-test-")
os.environ.setdefault("SEO_CONFIG", str(Path(__file__).resolve().parent / "cau-hinh-mau-kiem-thu.yaml"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from seo import store  # noqa: E402
from seo import theo_doi_url as tdu  # noqa: E402
from seo import thi_truong as tt  # noqa: E402
from seo import tu_khoa as tk  # noqa: E402
from seo.google_sync import _con  # noqa: E402

failures = 0
B = "https://example.com"


def expect(cond, label):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + label)
    failures += 0 if cond else 1


d1, d2 = "2026-11-01", "2026-11-02"
with _con() as con:
    tt.ensure(con)
    # danh sách phẳng cũ → phải được chuyển vào bộ "Chung"
    con.executescript(tk.SCHEMA)
    con.execute("INSERT INTO tu_khoa VALUES ('cloud crm', 'chinh_xac', '/en/', '', '2026-11-01')")
    rows = [  # date, kieu, page, query, clicks, impressions, pos_sum
        (d1, "tk", B + "/en/", "cloud crm", 2, 100, 100 * 8.0), (d2, "tk", B + "/en/", "cloud crm", 3, 100, 100 * 6.0),
        (d1, "trang", B + "/bang-gia/", "", 5, 50, 50 * 4.0), (d2, "trang", B + "/bang-gia/", "", 1, 50, 50 * 9.0),
        (d1, "tong", "", "", 7, 150, 0), (d2, "tong", "", "", 4, 150, 0)]
    con.executemany("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)", rows)
    con.executemany("INSERT INTO gsc_qg VALUES (?,?,?,?,?,?,?,?)", [
        (d1, "tk_qg", B + "/en/", "cloud crm", "usa", 1, 40, 40 * 12.0),
        (d2, "tk_qg", B + "/en/", "cloud crm", "usa", 2, 60, 60 * 5.0),
        (d1, "tk_qg", B + "/en/", "cloud crm", "vnm", 1, 60, 60 * 5.0),
        (d1, "trang_qg", B + "/bang-gia/", "", "vnm", 4, 30, 30 * 3.0)])

print("Bộ từ khoá:")
sets = tk.list_sets()
expect(len(sets) == 1 and sets[0]["ten"] == "Chung" and sets[0]["n"] == 1, "danh sách cũ tự chuyển vào bộ \"Chung\"")
us = tk.add_set("Mỹ", "usa", 3)
tk.add_keyword("Cloud  CRM", "chinh_xac", "/en/", bo_id=us)
expect([k["tu_khoa"] for k in tk.list_keywords(us)] == ["cloud crm"], "cùng từ khoá nằm được ở 2 bộ (chuẩn hoá chữ)")
st_all = tk.stats((date(2026, 11, 1), date(2026, 11, 2)), keywords=tk.list_keywords(sets[0]["id"]))
st_us = tk.stats((date(2026, 11, 1), date(2026, 11, 2)), keywords=tk.list_keywords(us), country="usa")
expect(st_all[0]["cur"]["impressions"] == 200 and abs(st_all[0]["cur"]["position"] - 7.0) < 0.01,
       "mọi thị trường: dùng dữ liệu toàn cầu")
expect(st_us[0]["cur"]["impressions"] == 100 and abs(st_us[0]["cur"]["position"] - 7.8) < 0.01,
       "thị trường Mỹ: chỉ dữ liệu quốc gia usa")
sm = tk.tom_tat_bo(st_us, 3)
expect(sm["cur"]["co_so"] == 1 and sm["cur"]["dat"] == 0 and sm["cur"]["top10"] == 1, "tóm tắt bộ: đạt mục tiêu top 3 / top 10")
tk.delete_set(us)
expect(len(tk.list_sets()) == 1 and not tk.list_keywords(us), "xoá bộ xoá luôn từ khoá trong bộ")

print("Theo dõi URL:")
n = tdu.tao_goi_y(["/", "/bang-gia/", "/san-pham/", "/blog/a/", "/en/", "/en/pricing/"])
gs = {g["ten"]: g for g in tdu.list_groups()}
expect(n == 3 and gs["Trang bán hàng – VI"]["n"] == 3 and gs["Blog – VI"]["thi_truong"] == "vnm",
       "tạo nhóm gợi ý theo loại trang + ngôn ngữ (bỏ nhóm không có URL)")
expect(tdu.tao_goi_y(["/"]) == 0, "không tạo trùng nhóm")
rows_u = tdu.stats(["/bang-gia/"], (date(2026, 11, 2), date(2026, 11, 2)), (date(2026, 11, 1), date(2026, 11, 1)))
expect(rows_u[0]["cur"]["clicks"] == 1 and rows_u[0]["prev"]["position"] == 4.0, "số liệu URL theo kỳ + kỳ trước")
al = {a["ma"] for a in tdu.alerts(rows_u)}
expect({"url-tut", "url-giam-nhap"} <= al, "cảnh báo URL tụt vị trí 4 → 9 và giảm nhấp 5 → 1")
al_noise = tdu.alerts([
    {"path": "/lien-he/", "cur": {"clicks": 0, "impressions": 0, "position": None}, "prev": {"clicks": 0, "impressions": 1, "position": 35.0}},
    {"path": "/san-pham/mat-index/", "cur": {"clicks": 0, "impressions": 0, "position": None}, "prev": {"clicks": 1, "impressions": 15, "position": 8.0}},
])
expect([a["url"] for a in al_noise if a["ma"] == "url-mat"] == ["/san-pham/mat-index/"],
       "chỉ cảnh báo mất hết lượt hiển thị (url-mat) khi kỳ trước có ≥ 10 hiển thị, bỏ qua trang chỉ có 1 hiển thị ngẫu nhiên")
vn = tdu.stats(["/bang-gia/"], (date(2026, 11, 1), date(2026, 11, 2)), country="vnm")
expect(vn[0]["cur"]["impressions"] == 30, "nhóm thị trường Việt Nam dùng dữ liệu quốc gia")
expect([c for c, _, _ in tt.danh_sach()] == ["vnm"] and tt.ten("usa") == "🇺🇸 Mỹ" and "Tất cả" in tt.ten(""),
       "danh sách thị trường + tên hiển thị")

print("Tốc độ – lần đo mới nhất của từng trang:")
from seo.core import cwv_latest, cwv_missing_pages  # noqa: E402


def cwv_run(started, results, source="pagespeed"):
    store.save_cwv_run({"site": "live", "base": B, "source": source, "started": started, "finished": started,
                        "results": results})


cwv_run("2026-11-01T08:00:00", [{"path": "/", "thiet_bi": "mobile", "score": 90},
                                {"path": "/bang-gia/", "thiet_bi": "mobile", "score": 80}])
cwv_run("2026-11-02T08:00:00", [{"path": "/", "thiet_bi": "mobile", "score": 70}])        # đo lại riêng trang chủ
cur, prv = cwv_latest("live")
got = {r["path"]: r["score"] for r in cur["results"]}
expect(got == {"/": 70, "/bang-gia/": 80}, "đo lại 1 trang chỉ cập nhật trang đó, trang khác giữ lần đo cũ")
expect({r["path"]: r["score"] for r in prv["results"]} == {"/": 90}, "lần đo liền trước của trang (để báo tụt điểm)")
store.save_run({
    "site": "live", "base": B, "mode": "full", "started": "2026-11-03T08:00:00", "finished": "2026-11-03T08:04:00",
    "pages": {
        B + "/": {"path": "/", "status": 200, "title": "Home", "noindex": False},
        B + "/bai-moi/": {"path": "/bai-moi/", "status": 200, "title": "New", "noindex": False},
        B + "/an/": {"path": "/an/", "status": 200, "title": "Hidden", "noindex": True},
    }
}, [])
cwv_run("2026-11-02T09:00:00", [{"path": "/", "thiet_bi": "desktop", "score": 95}])
expect(cwv_missing_pages("live") == ["/bai-moi/"], "tự động phát hiện đúng trang index được mới chưa có số đo CWV")

print("Sửa / xoá từng từ khoá và từng URL:")
sb = tk.add_set("Sửa thử", "vnm", 10)
tk.add_keyword("Quản  Lý", "chinh_xac", "", bo_id=sb)
tk.add_keyword("crm tool", "chua", "/", bo_id=sb)
expect(tk.update_keyword(sb, "quản lý", "Quản lý kho hàng", "chua", "/san-pham/", "Gói 1") == "",
       "sửa chữ + kiểu khớp + trang đích + ghi chú")
kw_ = {k["tu_khoa"]: k for k in tk.list_keywords(sb)}
expect("quản lý kho hàng" in kw_ and "quản lý" not in kw_ and kw_["quản lý kho hàng"]["kieu"] == "chua"
       and kw_["quản lý kho hàng"]["trang_dich"] == "/san-pham/", "từ khoá mới thay từ khoá cũ, chữ thường")
expect(tk.update_keyword(sb, "crm tool", "quản lý kho hàng", "chua") != "", "không cho trùng từ khoá trong bộ")
expect(tk.update_keyword(sb, "crm tool", "   ", "chua") != "", "không cho từ khoá trống")
tk.remove_keywords(["crm tool"], sb)
expect([k["tu_khoa"] for k in tk.list_keywords(sb)] == ["quản lý kho hàng"], "xoá một từ khoá")
gu = tdu.add_group("Sửa URL thử", "", 10)
tdu.add_urls(gu, ["/a/", "/b/"])
expect(tdu.rename_url(gu, "/a/", "https://example.com/a-moi/") == "" and tdu.list_urls(gu) == ["/a-moi/", "/b/"],
       "đổi URL (dán URL đầy đủ → đường dẫn)")
expect(tdu.rename_url(gu, "/b/", "/a-moi/") != "", "không cho trùng URL trong nhóm")
expect(tdu.rename_url(gu, "/b/", "https://other-site.org/x/") != "" and tdu.rename_url(gu, "/b/", "abc") != "",
       "từ chối URL site khác / không phải đường dẫn")
tdu.remove_urls(gu, ["/b/"])
expect(tdu.list_urls(gu) == ["/a-moi/"], "xoá một URL")

print("Đa quốc gia + tự động gợi ý quốc gia + nhập nhiều từ khoá + 1 từ khoá nhiều URL:")
with _con() as con:
    con.executemany("INSERT INTO gsc_qg VALUES (?,?,?,?,?,?,?,?)", [
        (d1, "tk_qg", B + "/en/products/", "cloud crm", "usa", 3, 20, 20 * 4.0),
        (d2, "tk_qg", B + "/en/", "cloud crm", "aus", 2, 50, 50 * 3.0)])
b_multi = tk.add_set("Quốc tế EN", ["usa", "vnm"], 10)
res_bulk = tk.add_keywords_bulk(b_multi, "cloud crm\nsales software | /en/products/ | chua\nCloud CRM\nsales software")
expect(res_bulk["them_moi"] == 2 and res_bulk["bo_qua"] == 0 and len(tk.list_keywords(b_multi)) == 2,
       "nhập nhiều từ khoá 1 lúc: tự loại trùng trong danh sách nhập")
res_dup = tk.add_keywords_bulk(b_multi, ["cloud crm", "customer care"])
expect(res_dup["them_moi"] == 1 and res_dup["bo_qua"] == 1 and len(tk.list_keywords(b_multi)) == 3,
       "nhập lại từ khoá đã có trong bộ → bỏ qua, không tạo trùng lặp")
qg_auto = [c for c, _, _ in tk.goi_y_quoc_gia_bo(b_multi)]
expect(set(qg_auto) == {"usa", "vnm", "aus"},
       "tự động phát hiện thêm quốc gia mới (aus) khi có truy vấn từ khoá EN trong GSC")
st_multi = tk.stats((date(2026, 11, 1), date(2026, 11, 2)), keywords=tk.list_keywords(b_multi), country="usa,vnm")
hdr_row = next(x for x in st_multi if x["tu_khoa"] == "cloud crm")["cur"]
# d1 usa: 2 URL (/en/ imp 40 pos 12, /en/products/ imp 20 pos 4) → gộp d1 usa: imp=max(40,20)=40, pos=min(12,4)=4, clicks=1+3=4
# d2 usa: /en/ imp 60 pos 5, clicks=2
# d1 vnm: /en/ imp 60 pos 5, clicks=1
# Tổng usa+vnm: clicks = 4+2+1 = 7, impressions = 40+60+60 = 160
expect(hdr_row["clicks"] == 7 and hdr_row["impressions"] == 160 and hdr_row["so_url"] == 2,
       "gộp đa quốc gia chính xác (không nhân đôi hiển thị cùng quốc gia, cộng đúng giữa các quốc gia)")
expect([p["page"] for p in hdr_row["pages_detail"]] == ["/en/", "/en/products/"],
       "1 từ khoá dẫn tới nhiều URL: lưu đầy đủ danh sách URL xếp hạng kèm số liệu từng URL")

tk.set_chi_so_bo(b_multi, "clicks")
tk.set_chi_so_hien_thi_bo(b_multi, ["clicks", "ctr", "impressions", "dung_trang"])
b_info = next(x for x in tk.list_sets() if x["id"] == b_multi)
expect(b_info["chi_so_chinh"] == "clicks" and tk.get_chi_so_hien_thi_bo(b_info) == ["clicks", "ctr", "impressions", "dung_trang"],
       "lưu và đọc đúng 4 chỉ số tuỳ chỉnh (chỉ số chính đứng đầu) của bộ từ khoá")
sm_multi = tk.tom_tat_bo(st_multi, 10)
expect(abs(sm_multi["cur"]["ctr"] - 7 / 160 * 100.0) < 1e-6 and "dung_trang" in sm_multi["cur"],
       "tom_tat_bo tính đầy đủ CTR % và số từ khoá đúng trang đích")
with _con() as con:
    con.executemany("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)", [
        (d1, "tk", B + "/en/", "acmecorp", 4, 30, 30 * 2.0),
    ])
    con.executemany("INSERT INTO gsc_qg VALUES (?,?,?,?,?,?,?,?)", [
        (d1, "tk_qg", B + "/en/", "acmecorp", "usa", 4, 25, 25 * 2.0),
    ])
st_u_kw_all = tdu.stats(["/en/", "/bang-gia/"], (date(2026, 11, 1), date(2026, 11, 2)))
en_cur_all = next(r for r in st_u_kw_all if r["path"] == "/en/")["cur"]
expect(en_cur_all["so_tu_khoa"] == 2 and en_cur_all["top_query"] == "cloud crm"
       and [q["query"] for q in en_cur_all["queries_detail"]] == ["cloud crm", "acmecorp"]
       and en_cur_all["queries_detail"][0]["impressions"] == 200
       and en_cur_all["queries_detail"][1]["impressions"] == 30,
       "1 URL trong Theo dõi URL (mọi thị trường): lưu đầy đủ danh sách từ khoá truy vấn dẫn tới URL đó kèm số liệu")
st_u_kw_qg = tdu.stats(["/en/"], (date(2026, 11, 1), date(2026, 11, 2)), country="usa,vnm")
en_cur_qg = st_u_kw_qg[0]["cur"]
expect(en_cur_qg["so_tu_khoa"] == 2
       and [q["query"] for q in en_cur_qg["queries_detail"]] == ["cloud crm", "acmecorp"]
       and en_cur_qg["queries_detail"][0]["impressions"] == 160
       and en_cur_qg["queries_detail"][1]["impressions"] == 25,
       "1 URL trong Theo dõi URL (theo quốc gia): gộp chính xác các từ khoá truy vấn dẫn tới URL theo thị trường")

gid = tdu.list_groups()[0]["id"]
sample_url_cols = ["URL", "Loại trang", "Lượt nhấp", "Lượt hiển thị", "Vị trí", "Đạt", "Số từ khoá (GSC)"]
tdu.set_cot_hien_thi_url(gid, ["URL", "Lượt nhấp", "Vị trí"], sample_url_cols)
g_info = next(g for g in tdu.list_groups() if g["id"] == gid)
expect(tdu.get_cot_hien_thi_url(g_info, sample_url_cols) == ["URL", "Lượt nhấp", "Vị trí"],
       "lưu và đọc đúng danh sách cột hiển thị tuỳ chọn của bảng Nhóm URL")
expect(tdu.get_cot_hien_thi_url(g_info, sample_url_cols + ["CTR %"]) == ["URL", "Lượt nhấp", "Vị trí", "CTR %"],
       "cột chỉ số mới bật thêm tự động hiển thị mà không làm mất cấu hình ẩn các cột cũ")
tdu.set_cot_hien_thi_url(gid, [])
g_info_reset = next(g for g in tdu.list_groups() if g["id"] == gid)
expect(tdu.get_cot_hien_thi_url(g_info_reset, sample_url_cols) == sample_url_cols,
       "khôi phục mặc định hiển thị tất cả cột của bảng Nhóm URL")

if __name__ == "__main__":
    print(f"\n{'TẤT CẢ ĐẠT' if not failures else f'{failures} MỤC KHÔNG ĐẠT'}")
    sys.exit(1 if failures else 0)
