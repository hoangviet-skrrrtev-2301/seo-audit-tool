"""Chạy công cụ bằng dòng lệnh (dùng cho lịch tự động hoặc khi nhờ Claude chạy).

  python seo.py quet [--site live|local] [--nhanh]   Quét cả site (hoặc chỉ trang chính) + so với lần trước
  python seo.py kiem-url <URL> [<URL> ...]           Kiểm tra một/vài URL
  python seo.py cwv [--site live|local]              Đo Core Web Vitals các trang trong mục cwv của cau-hinh.yaml
  python seo.py google [--ngay 28 | --thang 2026-10]  Search Console + GA4 (đồng bộ theo ngày): so kỳ trước, việc cần làm, Excel
  python seo.py kiem-index [<đường dẫn> ...]         Kiểm tra index thật trong Google (mặc định trang chính)
  python seo.py ket-noi-google                       Kiểm tra kết nối Search Console / GA4
  python seo.py tu-dong [--xem] [--viec quet,google,index,cwv,thang]   Việc theo lịch (Task Scheduler gọi mỗi sáng)
  python seo.py lich-su                              Danh sách các lần quét
  python seo.py so-sanh <id cũ> <id mới>             So sánh 2 lần quét
"""
import argparse
import sys

from seo import store
from seo.checks import MUC_DO_TEN
from seo.config import load_config
from seo.core import (BusyError, cap_nhat_url_vao_ban_quet_full, compare_runs, compare_with_previous,
                      dong_bo_bao_cao_sau_quet, google_index, google_search, measure_cwv, scan, scan_bo_sung)
from seo.cwv import THIET_BI, fmt
from seo.diff import DIFF_TEN
from seo.excel import export_cwv, export_google, export_run, index_table
from seo.google_api import GoogleError, check_connection

if sys.stdout:  # chạy ẩn bằng pythonw (lịch tự động) thì không có cửa sổ → sys.stdout là None
    sys.stdout.reconfigure(encoding="utf-8")
else:
    import io
    sys.stdout = sys.stderr = io.StringIO()


def progress(done, total, msg):
    print(f"\r{msg[:100]:<100}", end="", flush=True)


def print_issues(issues, limit=40, details=False):
    for i in issues[:limit]:
        print(f"  {MUC_DO_TEN[i['muc_do']]:<12} {i['url']:<55} {i['mo_ta']}")
        if details and i["chi_tiet"]:
            for line in i["chi_tiet"].splitlines()[:10]:
                print(f"      {line[:140]}")
    if len(issues) > limit:
        print(f"  … và {len(issues) - limit} mục nữa (xem file Excel)")


def print_changes(changes, limit=40):
    if not changes:
        print("  Không có thay đổi nào.")
    for c in changes[:limit]:
        print(f"  {DIFF_TEN[c['muc_do']]:<16} {c['url']:<50} {c['loai']}")
        if c["truoc"] or c["sau"]:
            print(f"      trước: {c['truoc'][:110]}\n      sau  : {c['sau'][:110]}")


def cmd_quet(args):
    if getattr(args, "bo_sung", None) is not None:
        rid = args.bo_sung if args.bo_sung > 0 else None
        if rid is None:
            runs = store.list_runs(args.site, limit=1)
            if not runs:
                print("Chưa có lần quét nào để bổ sung.")
                return 1
            rid = runs[0]["id"]
        run_id, run, issues = scan_bo_sung(rid, progress=progress)
        print(f"\n\nĐã quét bổ sung cho lần quét #{run_id} ({len(run['pages'])} URL)")
        print_issues([i for i in issues if i["muc_do"] != "thong_tin"])
        return 0
    mode = "nhanh" if args.nhanh else "full"
    tuy_chon = {}
    if getattr(args, "bo_anh", False):
        tuy_chon["kiem_tra_anh"] = False
    if getattr(args, "bo_link_ngoai", False):
        tuy_chon["kiem_tra_link_ngoai"] = False
    if getattr(args, "bo_tai_nguyen", False):
        tuy_chon["kiem_tra_tai_nguyen"] = False
    run_id, run, issues = scan(args.site, mode, progress=progress, tuy_chon=tuy_chon or None)
    if mode == "full":
        dong_bo_bao_cao_sau_quet(args.site, run_id)
    else:
        cap_nhat_url_vao_ban_quet_full(args.site, run)
    print(f"\n\nĐã quét {len(run['pages'])} URL – lần quét #{run_id}")
    print_issues([i for i in issues if i["muc_do"] != "thong_tin"])
    prev, result = compare_with_previous(run_id)
    changes = None
    label = ""
    if prev:
        changes, moi, het = result
        label = f"lần quét #{prev}"
        print(f"\nSo với lần quét #{prev}: {len(changes)} thay đổi, {len(moi)} vấn đề mới, {len(het)} vấn đề đã hết")
        print_changes(changes)
    path = export_run(store.get_run(run_id), changes, label)
    print(f"\nBáo cáo Excel: {path}")
    serious = [i for i in issues if i["muc_do"] == "loi"]
    if changes:
        serious += [c for c in changes if c["muc_do"] == "nghiem_trong"]
    return 1 if serious else 0


def cmd_kiem_url(args):
    base = load_config()["sites"][args.site]["base"].rstrip("/")
    urls = [base + u if u.startswith("/") else u for u in args.urls]
    _, run, issues = scan(args.site, "url", urls=urls, progress=progress, save=False)
    cap_nhat_url_vao_ban_quet_full(args.site, run)
    for u, r in run["pages"].items():
        print(f"\n\n== {u}  (mã {r['status']}, {r['ms']} ms)")
        if "title" in r:
            print(f"  Title  : {r['title']} ({len(r['title'] or '')} ký tự)")
            print(f"  Meta   : {r.get('meta_description')}")
            print(f"  H1     : {' | '.join(r['h1'])}")
            print(f"  Index  : {'noindex' if r['noindex'] else 'index'} · canonical {r.get('canonical')}")
            print(f"  Schema : {', '.join(r['schema_types'])}")
            print(f"  Số từ  : {r['so_tu']} · ảnh {len(r['images'])} · link nội bộ {len(r['internal_links'])}")
    print("\nVấn đề:")
    print_issues(issues, limit=200, details=True)
    return 0


def cmd_cwv(args):
    run_id, run, issues = measure_cwv(args.site, progress=progress)
    src = "PageSpeed Insights" if run["source"] == "pagespeed" else "Lighthouse trên máy này"
    print(f"\n\nĐo CWV #{run_id} – nguồn: {src}")
    print(f"  {'URL':<45} {'Thiết bị':<11} {'Điểm':>5} {'LCP':>9} {'CLS':>7} {'TBT':>8}")
    for r in run["results"]:
        if "loi" in r:
            print(f"  {r['path']:<45} {THIET_BI[r['thiet_bi']]:<11} LỖI: {r['loi'][:80]}")
            continue
        print(f"  {r['path']:<45} {THIET_BI[r['thiet_bi']]:<11} {fmt('score', r['score']):>5} "
              f"{fmt('lcp', r['lcp']):>9} {fmt('cls', r['cls']):>7} {fmt('tbt', r['tbt']):>8}")
    print("\nVấn đề:")
    if issues:
        print_issues(issues, limit=100, details=True)
    else:
        print("  Không có – mọi chỉ số đều tốt.")
    print(f"\nBáo cáo Excel: {export_cwv(run, issues)}")
    return 1 if any(i["muc_do"] == "loi" for i in issues) else 0


def cmd_google(args):
    data, an = google_search(days=args.ngay, month=args.thang, progress=progress)
    c, p = an["tong"]["cur"], an["tong"]["prev"]
    print(f"\n\nSearch Console – {data['ky'][0]} → {data['ky'][1]} (so với {data['ky_truoc'][0]} → {data['ky_truoc'][1]})")
    print(f"  Lượt nhấp     {c['clicks']:>8}   kỳ trước {p['clicks']}")
    print(f"  Lượt hiển thị {c['impressions']:>8}   kỳ trước {p['impressions']}")
    print(f"  CTR           {c['ctr'] * 100:>7.2f}%   kỳ trước {p['ctr'] * 100:.2f}%")
    print(f"  Vị trí TB     {c['position']:>8.1f}   kỳ trước {p['position']:.1f}")
    t = an["tong"]
    if not t["co_ky_truoc"]:
        print("  (Kỳ trước chưa có dữ liệu Search Console – chưa so sánh được)")
    if "organic" in t:
        print(f"  GA4: phiên từ Google {t['organic']} (kỳ trước {t['organic_truoc']}) · từ công cụ AI {t['ai']} (kỳ trước {t['ai_truoc']})")
    elif an.get("ga4_loi"):
        print(f"  GA4: {an['ga4_loi']}")
    print(f"\nViệc cần làm ({len(an['issues'])}):")
    print_issues(an["issues"], limit=60, details=args.chi_tiet)
    idx = store.list_google_runs("index", limit=1)
    idx_run = store.get_google_run(idx[0]["id"])["data"] if idx else None
    print(f"\nBáo cáo Excel: {export_google(data, an, idx_run)}")
    return 1 if any(i["muc_do"] == "loi" for i in an["issues"]) else 0


def cmd_kiem_index(args):
    run_id, run, issues = google_index(paths=args.paths or None, progress=progress)
    print(f"\n\nKiểm tra index #{run_id} – {len(run['results'])} URL")
    for row in index_table(run).to_dict("records"):
        print(f"  {row['Trạng thái']:<20} {row['URL']:<50} {row.get('Google ghi', '')[:60]}")
    print("\nVấn đề:")
    if issues:
        print_issues(issues, limit=100, details=True)
    else:
        print("  Không có.")
    return 1 if any(i["muc_do"] == "loi" for i in issues) else 0


def cmd_ket_noi(args):
    steps, s = check_connection()
    for name, ok, note in steps:
        print(f"  {'✓' if ok else '✗'} {name:<30} {note}")
    return 0 if all(ok for _, ok, _ in steps) else 1


def cmd_tu_dong(args):
    from datetime import datetime

    from seo import du_an, tu_dong
    orig_proj = du_an.dang_chon()
    orig_ma = orig_proj["ma"] if orig_proj else None
    du_an.kich_hoat(getattr(args, "du_an", None))
    projs = [p for p in du_an.danh_sach() if p.get("base")] if not getattr(args, "du_an", None) else [du_an.dang_chon()]
    projs = [p for p in projs if p]
    if args.xem:
        if len(projs) > 1 and not getattr(args, "du_an", None):
            for proj in projs:
                du_an.kich_hoat(proj["ma"], ghi_file=False)
                due = [tu_dong.TEN.get(j, j) for j in tu_dong.due_jobs()]
                print(f"[{proj['ten']}] Lịch: {tu_dong.mo_ta_lich()}")
                print(f"  → Việc đến hạn hôm nay: {', '.join(due) if due else 'Không có (hoặc đang tắt lịch tự động)'}")
            if orig_ma:
                du_an.kich_hoat(orig_ma, ghi_file=False)
        else:
            due = [tu_dong.TEN.get(j, j) for j in tu_dong.due_jobs()]
            print("Chế độ lịch:", tu_dong.mo_ta_lich())
            print("Việc đến hạn hôm nay:", ", ".join(due) if due else "Không có (hoặc đang tắt lịch tự động)")
        print("Lịch Windows:", tu_dong.task_status() or "chưa cài (chạy CAI-LICH-TU-DONG.bat)")
        return 0
    if not projs:
        print("Chưa thiết lập website nào để chạy tự động.")
        return 0
    jobs = [j.strip() for j in args.viec.split(",")] if args.viec else None
    rc = 0
    try:
        for proj in projs:
            du_an.kich_hoat(proj["ma"], ghi_file=False)
            lich = tu_dong.get_lich_config()
            if not jobs and lich["che_do"] == "tat":
                print(f"[{proj['ten']}] Đang ở chế độ Thủ công 100% (tắt lịch tự động) → bỏ qua.")
                continue
            log_dir = du_an.config.DATA_DIR / "nhat-ky"
            log_dir.mkdir(parents=True, exist_ok=True)
            log_file = open(log_dir / f"tu-dong-{datetime.now():%Y-%m}.log", "a", encoding="utf-8")

            def log(msg, _f=log_file, _ten=proj["ten"]):
                line = f"{datetime.now():%Y-%m-%d %H:%M:%S}  [{_ten}] {msg}" if len(projs) > 1 else f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
                _f.write(line + "\n")
                _f.flush()
                print(line)

            entry = tu_dong.run(jobs=jobs, log=log)
            log_file.close()
            if any(r["ket_qua"] != "ok" or r.get("loi") for r in entry["viec"]):
                rc = 1
    finally:
        if orig_ma:
            du_an.kich_hoat(orig_ma, ghi_file=False)
    return rc


def cmd_lich_su(args):
    for r in store.list_runs(limit=30):
        print(f"  #{r['id']:<4} {r['started']}  {r['site']:<6} {r['mode']:<6} {r['n_pages']:>4} URL  "
              f"🔴{r['n_loi']} 🟡{r['n_canh_bao']} 🔵{r['n_thong_tin']}")
    return 0


def cmd_so_sanh(args):
    changes, moi, het = compare_runs(args.cu, args.moi)
    print_changes(changes, limit=500)
    print(f"\nVấn đề mới: {len(moi)} · vấn đề đã hết: {len(het)}")
    return 0


def main():
    from seo import du_an
    p = argparse.ArgumentParser(description="Công cụ Quản trị SEO (hỗ trợ đa dự án)")
    p.add_argument("--du-an", help="Mã dự án website muốn chạy (bỏ trống = dự án đang chọn)")
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("quet")
    q.add_argument("--site", default="live")
    q.add_argument("--nhanh", action="store_true")
    q.add_argument("--bo-anh", action="store_true", help="tạm bỏ kiểm tra dung lượng & lỗi ảnh (quét nhanh hơn, có thể bổ sung sau)")
    q.add_argument("--bo-link-ngoai", action="store_true", help="tạm bỏ kiểm tra link ra ngoài")
    q.add_argument("--bo-tai-nguyen", action="store_true", help="tạm bỏ kiểm tra file CSS/JS")
    q.add_argument("--bo-sung", nargs="?", const=0, type=int, help="quét bổ sung các phần còn thiếu cho bản quét mới nhất (hoặc truyền ID bản quét)")
    q.set_defaults(fn=cmd_quet)
    k = sub.add_parser("kiem-url")
    k.add_argument("urls", nargs="+")
    k.add_argument("--site", default="live")
    k.set_defaults(fn=cmd_kiem_url)
    w = sub.add_parser("cwv")
    w.add_argument("--site", default="live")
    w.set_defaults(fn=cmd_cwv)
    gg = sub.add_parser("google")
    gg.add_argument("--ngay", type=int, help="số ngày gần nhất (mặc định theo cau-hinh.yaml, 28)")
    gg.add_argument("--thang", help="báo cáo theo tháng, vd. 2026-10 (so với tháng trước đó)")
    gg.add_argument("--chi-tiet", action="store_true")
    gg.set_defaults(fn=cmd_google)
    ki = sub.add_parser("kiem-index")
    ki.add_argument("paths", nargs="*")
    ki.set_defaults(fn=cmd_kiem_index)
    sub.add_parser("ket-noi-google").set_defaults(fn=cmd_ket_noi)
    td = sub.add_parser("tu-dong")
    td.add_argument("--xem", action="store_true", help="chỉ xem việc đến hạn + trạng thái lịch, không chạy")
    td.add_argument("--viec", help="ép chạy các việc này (cách nhau dấu phẩy)")
    td.set_defaults(fn=cmd_tu_dong)
    sub.add_parser("lich-su").set_defaults(fn=cmd_lich_su)
    s = sub.add_parser("so-sanh")
    s.add_argument("cu", type=int)
    s.add_argument("moi", type=int)
    s.set_defaults(fn=cmd_so_sanh)
    args = p.parse_args()
    from seo import du_an
    du_an.kich_hoat(getattr(args, "du_an", None))
    try:
        sys.exit(args.fn(args))
    except BusyError as e:
        print(f"\n{e}")
        sys.exit(2)
    except GoogleError as e:
        print(f"\n✗ {e}")
        sys.exit(3)


if __name__ == "__main__":
    main()
