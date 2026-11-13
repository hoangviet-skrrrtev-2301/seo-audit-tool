"""Kiểm thử dữ liệu Search Console / GA4 lưu theo ngày: chọn kỳ, kỳ so sánh, ghép số, gộp tuần / tháng.

Chạy trên kho dữ liệu TẠM (không đụng du-lieu/seo.db). kiem_thu.py tự chạy file này.
"""
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

os.environ["SEO_DATA_DIR"] = tempfile.mkdtemp(prefix="seo-test-")
os.environ.setdefault("SEO_CONFIG", str(Path(__file__).resolve().parent / "cau-hinh-mau-kiem-thu.yaml"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from seo import google_sync as gs  # noqa: E402
from seo.config import load_config  # noqa: E402
from seo.google_data import analyze  # noqa: E402

failures = 0


def expect(cond, label):
    global failures
    print(("  ✓ " if cond else "  ✗ ") + label)
    failures += 0 if cond else 1


print("Dữ liệu theo ngày (Search Console / GA4):")
last = date(2026, 11, 5)      # thứ Năm
expect(gs.preset_range("7 ngày gần nhất", last) == (date(2026, 10, 30), last), "7 ngày gần nhất")
expect(gs.preset_range("Tuần trước", last) == (date(2026, 10, 26), date(2026, 11, 1)), "tuần trước = thứ Hai → Chủ nhật đã trọn")
expect(gs.preset_range("Tuần trước", date(2026, 11, 8)) == (date(2026, 11, 2), date(2026, 11, 8)),
       "dữ liệu tới Chủ nhật → tuần trước là chính tuần đó")
expect(gs.preset_range("Tháng trước", last) == (date(2026, 10, 1), date(2026, 10, 31)), "tháng trước")
expect(gs.preset_range("Tháng này", last) == (date(2026, 11, 1), last), "tháng này (tới ngày có dữ liệu)")
expect(gs.preset_range("3 tháng gần nhất", last) == (date(2026, 8, 6), last), "3 tháng gần nhất")
expect(gs.compare_range((date(2026, 10, 1), date(2026, 10, 31)), "Kỳ liền trước") == (date(2026, 9, 1), date(2026, 9, 30)),
       "trọn tháng 10 so với trọn tháng 9 (không phải 31 ngày trước)")
expect(gs.compare_range((date(2026, 3, 1), date(2026, 3, 31)), "Kỳ liền trước") == (date(2026, 2, 1), date(2026, 2, 28)),
       "tháng 3 so với tháng 2 (28 ngày)")
expect(gs.compare_range((date(2026, 10, 26), date(2026, 11, 1)), "Kỳ liền trước") == (date(2026, 10, 19), date(2026, 10, 25)),
       "tuần so với tuần liền trước")
expect(gs.compare_range((date(2026, 10, 1), date(2026, 10, 31)), "Cùng kỳ năm trước") == (date(2025, 10, 1), date(2025, 10, 31)),
       "cùng kỳ năm trước")
expect(gs.compare_range((date(2026, 10, 1), date(2026, 10, 31)), "Không so sánh") is None, "không so sánh")

B = "https://example.com"
with gs._con() as con:
    rows = []
    for d in range(1, 15):
        ds = f"2026-10-{d:02d}"
        rows += [(ds, "tong", "", "", d, 10 * d, 5.0 * 10 * d),
                 (ds, "trang", B + "/", "", d, 10 * d, 5.0 * 10 * d),
                 (ds, "tk", B + "/", "cloud sync", d, 10 * d, 20.0 * 10 * d)]
    con.executemany("INSERT INTO gsc_ngay VALUES (?,?,?,?,?,?,?)", rows)
    con.executemany("INSERT INTO ga4_ngay VALUES (?,?,?,?,?,?,?,?)",
                    [(f"2026-10-{d:02d}", "kenh", "Organic Search", "", 10, 8, 5, 1) for d in range(1, 15)]
                    + [(f"2026-10-{d:02d}", "ai", "chatgpt.com", "/", 1, 1, 1, 0) for d in range(8, 15)])
    con.execute("INSERT INTO dong_bo VALUES ('gsc', '2026-10-01', '2026-10-14', 'x', 'https://example.com/')")
    con.execute("INSERT INTO dong_bo VALUES ('ga4', '2026-10-01', '2026-10-14', 'x', '1')")
cfg = load_config()
data = gs.build_data(cfg, (date(2026, 10, 8), date(2026, 10, 14)), (date(2026, 10, 1), date(2026, 10, 7)))
t = data["gsc"]["cur"]["tong"][0]
expect(t["clicks"] == sum(range(8, 15)) and t["impressions"] == 10 * sum(range(8, 15)) and abs(t["position"] - 5) < 1e-9,
       "cộng lượt nhấp / hiển thị, vị trí tính trung bình theo lượt hiển thị")
expect(data["gsc"]["prev"]["tong"][0]["clicks"] == sum(range(1, 8)), "kỳ so sánh lấy đúng ngày")
expect(len(data["gsc"]["cur"]["ngay"]) == 7 and data["gsc"]["cur"]["tu_khoa_trang"][0]["position"] == 20, "từ khoá × trang")
an = analyze(data, cfg)
expect(an["tong"]["organic"] == 70 and an["tong"]["organic_truoc"] == 70 and an["tong"]["ai"] == 7 and an["tong"]["ai_truoc"] == 0,
       "GA4: phiên từ Google + từ công cụ AI theo kỳ")
expect(an["tong"]["co_ky_truoc"], "nhận biết có dữ liệu kỳ trước")
w = gs.series(gs.build_data(cfg, (date(2026, 10, 1), date(2026, 10, 14)))["gsc"]["cur"]["ngay"], "Tuần")
expect([r["date"] for r in w] == ["2026-09-28", "2026-10-05", "2026-10-12"] and w[1]["clicks"] == sum(range(5, 12)),
       "gộp theo tuần (bắt đầu thứ Hai)")
m = gs.series(gs.build_data(cfg, (date(2026, 10, 1), date(2026, 10, 14)))["gsc"]["cur"]["ngay"], "Tháng")
expect(len(m) == 1 and m[0]["clicks"] == sum(range(1, 15)), "gộp theo tháng")
expect(gs.build_data(cfg, (date(2026, 10, 1), date(2026, 10, 31)))["kieu"] == "tháng 2026-10", "trọn tháng ghi là báo cáo tháng")

print("Dọn bản quét cũ:")
from seo import store  # noqa: E402


def fake_run(started, mode="full", note=""):
    return store.save_run({"site": "live", "base": B, "mode": mode, "started": started, "finished": started,
                           "pages": {}, "images": {}, "nguon": "tu_dong", "ghi_chu": note}, [])


ids = {d: fake_run(f"2026-09-{d:02d}T08:30:00") for d in range(1, 29)}   # tháng 9: mỗi ngày 1 bản
noted = fake_run("2026-09-02T15:00:00", note="sau upload giá mới")
recent = [fake_run(f"2026-11-{d:02d}T08:30:00") for d in (1, 2, 3)]
plan = {r["id"] for r in store.prune_plan({"giu_moi_ban_ngay": 30, "sau_do": "tuan"}, today=date(2026, 11, 6))}
expect(noted not in plan, "bản có ghi chú luôn được giữ")
expect(not plan & set(recent), "bản trong 30 ngày gần nhất được giữ hết")
expect(ids[6] not in plan and ids[13] not in plan and ids[5] in plan and ids[1] in plan,
       "cũ hơn 30 ngày: mỗi tuần giữ bản cuối (Chủ nhật 06/09, 13/09), xoá các bản khác")
expect(len(plan) == 28 - 5, "01–28/09 (5 tuần) → giữ 5 bản, xoá 23")
expect(store.prune_plan({"sau_do": "tat_ca"}, today=date(2026, 11, 6)) == [], "tat_ca = không xoá gì")
plan_m = {r["id"] for r in store.prune_plan({"giu_moi_ban_ngay": 30, "sau_do": "thang"}, today=date(2026, 11, 6))}
expect(len(plan_m) == 27 and ids[28] not in plan_m, "theo tháng: giữ 1 bản cuối tháng 9")

print(f"\n{'TẤT CẢ ĐẠT' if not failures else f'{failures} MỤC KHÔNG ĐẠT'}")
sys.exit(1 if failures else 0)
