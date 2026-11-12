"""Ghép các bước: quét → kiểm tra → lưu → so sánh."""
import json
from collections import Counter
import os
from contextlib import contextmanager
from datetime import datetime

from . import store
from .checks import run_checks
from .config import DATA_DIR, load_config
from .crawler import Crawler
from .cwv import cwv_issues, run_cwv
from .diff import compare
from .google_data import analyze, fetch, index_issues, inspect_pages

LOCK_PATH = DATA_DIR / "dang-chay.lock"
TEN_VIEC = {"quet": "quét site", "cwv": "đo tốc độ"}


class BusyError(RuntimeError):
    """Đang có một lượt quét / đo khác chạy (giao diện hoặc dòng lệnh)."""


def _pid_alive(pid):
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        k32.GetExitCodeProcess(handle, ctypes.byref(code))
        k32.CloseHandle(handle)
        return code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


@contextmanager
def busy_lock(kind):
    """Chỉ cho một lượt quét / đo chạy một lúc – hai lượt chồng nhau làm lệch số đo tốc độ và nặng server."""
    DATA_DIR.mkdir(exist_ok=True)
    for _ in range(2):
        try:
            fd = os.open(LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                info = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                info = {}
            if info.get("pid") and _pid_alive(info["pid"]):
                raise BusyError(f"Đang {TEN_VIEC.get(info.get('kind'), 'chạy')} (bắt đầu "
                                f"{info.get('started', '?')[11:16]}). Chờ lượt đó xong rồi thử lại.")
            LOCK_PATH.unlink(missing_ok=True)  # lượt trước bị tắt ngang → khoá cũ
    else:
        raise BusyError("Không tạo được khoá chạy – thử lại sau ít giây.")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"kind": kind, "pid": os.getpid(), "started": datetime.now().isoformat(timespec="seconds")}, f)
    try:
        yield
    finally:
        LOCK_PATH.unlink(missing_ok=True)


def scan(site="live", mode="full", urls=None, progress=None, save=True, nguon="thu_cong", ghi_chu=""):
    """Quét và lưu. Trả về (run_id hoặc None, run, issues). Kiểm 1 URL (save=False) không cần khoá.

    nguon: thu_cong (anh/chị bấm) | tu_dong (lịch). ghi_chu: bản có ghi chú không bị tự dọn.
    """
    cfg = load_config()
    crawler = Crawler(cfg, site, progress=progress)
    if not save:
        run = crawler.run(mode=mode, urls=urls)
        return None, run, run_checks(run, cfg)
    with busy_lock("quet"):
        run = crawler.run(mode=mode, urls=urls)
        issues = run_checks(run, cfg)
        run["nguon"], run["ghi_chu"] = nguon, ghi_chu
        run_id = store.save_run(run, issues)
    return run_id, run, issues


def measure_cwv(site="live", progress=None, pages=None):
    """Đo CWV các trang trong cau-hinh.yaml và lưu. Trả về (run_id, run, issues)."""
    cfg = load_config()
    with busy_lock("cwv"):
        run = run_cwv(cfg, site, progress=progress, pages=pages)
        runs = store.list_cwv_runs(site, limit=1)
        previous = store.get_cwv_run(runs[0]["id"]) if runs else None
        issues = cwv_issues(run, previous)
        run_id = store.save_cwv_run(run)
    return run_id, run, issues


def cwv_latest(site="live"):
    """Gộp mọi lần đo: lần đo MỚI NHẤT của từng (trang, thiết bị) – đo trang chính hằng tuần, đo toàn bộ hằng tháng
    hay đo lại một trang đều cập nhật đúng trang đó. → (cur, prev) dạng lần đo {site, base, source, started, finished,
    results}; prev = lần đo liền trước của từng trang (cùng nguồn) để phát hiện tụt điểm."""
    cfg = load_config()
    allr = store.cwv_all_results(site)
    latest, prev = {}, {}
    for x in allr:
        k = (x["path"], x["thiet_bi"])
        if k not in latest:
            latest[k] = x
        elif k not in prev and "loi" not in x and x["_nguon"] == latest[k]["_nguon"]:
            prev[k] = x
    if not latest:
        return None, None
    src = Counter(x["_nguon"] for x in latest.values()).most_common(1)[0][0]
    times = sorted(x["_luc"] for x in latest.values())
    base = cfg["sites"].get(site, {}).get("base", "")
    cur = {"site": site, "base": base, "source": src, "started": times[-1], "finished": times[-1],
           "tu": times[0], "results": sorted(latest.values(), key=lambda r: (r["path"], r["thiet_bi"]))}
    prv = {"site": site, "base": base, "source": src, "started": times[0], "finished": times[0],
           "results": list(prev.values())}
    return cur, prv


def cwv_all_pages(site="live"):
    """Mọi trang index được (mã 200, không noindex) của lần quét toàn bộ gần nhất – dùng cho đo tốc độ toàn bộ."""
    run = latest_full_crawl(site)
    if not run:
        return []
    return sorted(r["path"] for r in run["pages"].values()
                  if r.get("status") == 200 and not r.get("chuyen_huong") and "title" in r and not r.get("noindex"))


def cwv_missing_pages(site="live"):
    """Danh sách trang index được của lần quét toàn bộ gần nhất nhưng chưa có đủ số đo CWV trên các thiết bị."""
    all_pages = cwv_all_pages(site)
    if not all_pages:
        return []
    cfg = load_config()
    devs = set((cfg.get("cwv") or {}).get("thiet_bi") or ["mobile", "desktop"])
    cur, _ = cwv_latest(site)
    if not cur:
        return list(all_pages)
    have_by_page = {}
    for r in cur.get("results", []):
        if "loi" not in r and r.get("path"):
            have_by_page.setdefault(r["path"], set()).add(r.get("thiet_bi"))
    return [p for p in all_pages if not (devs <= have_by_page.get(p, set()))]


def compare_runs(old_id, new_id):
    cfg = load_config()
    old, new = store.get_run(old_id), store.get_run(new_id)
    return compare(old, new, noindex_list=set(cfg["trang_co_y_noindex"]))


def compare_with_previous(run_id):
    run = store.get_run(run_id)
    prev = store.previous_run_id(run_id, run["site"])
    if not prev:
        return None, None
    return prev, compare_runs(prev, run_id)


# ---------------------------------------------------------------- Search Console + GA4
def latest_full_crawl(site="live"):
    runs = [r for r in store.list_runs(site, limit=30) if r["mode"] == "full"]
    return store.get_run(runs[0]["id"]) if runs else None


def google_search(days=None, month=None, cur=None, compare="Kỳ liền trước", custom_prev=None, progress=None, do_sync=True):
    """Search Console + GA4 cho một kỳ. Đồng bộ phần còn thiếu từ Google rồi tính trên dữ liệu đã lưu theo ngày.

    cur = (từ, đến) kiểu date; không có thì: month "YYYY-MM" (trọn tháng) hoặc days ngày gần nhất.
    custom_prev = (từ, đến) kiểu date khi compare == "Tuỳ chỉnh".
    Trả về (data, phân tích). Không chạm vào server website.
    """
    import calendar
    from datetime import date, timedelta

    from .google_data import gcfg
    from .google_sync import build_data, compare_range, data_bounds, sync
    cfg = load_config()
    if do_sync:
        sync(cfg, progress=progress)
    first, last = data_bounds()
    if last is None:
        from .google_api import GoogleError
        raise GoogleError("Chưa có dữ liệu Search Console nào – bấm Cập nhật dữ liệu từ Google.")
    if cur is None:
        if month:
            y, m = map(int, month.split("-"))
            cur = (date(y, m, 1), min(date(y, m, calendar.monthrange(y, m)[1]), last))
        else:
            n = days or gcfg(cfg)["so_ngay"]
            cur = (last - timedelta(days=n - 1), last)
    data = build_data(cfg, cur, compare_range(cur, compare, custom_prev=custom_prev))
    data["dong_bo_den"] = str(last)
    return data, analyze(data, cfg, latest_full_crawl())


def google_index(paths=None, progress=None):
    """Kiểm tra index thật từng URL (URL Inspection) rồi lưu. Trả về (run_id, run, vấn đề)."""
    cfg = load_config()
    started = datetime.now().isoformat(timespec="seconds")
    run = inspect_pages(cfg, paths=paths, progress=progress)
    run["kieu"] = f"{len(run['results'])} URL"
    for r in run["results"]:
        r["kiem_luc"] = started
    run_id = store.save_google_run("index", run, started)
    return run_id, run, index_issues(run, cfg)


def google_index_paths(paths, progress=None):
    """Kiểm tra index thật cho một số trang rồi GỘP vào lần kiểm tra index gần nhất
    (không tạo lần mới – tránh lần mới chỉ có vài URL che mất danh sách đầy đủ ở tab Index). Trả về kết quả từng URL."""
    cfg = load_config()
    now = datetime.now().isoformat(timespec="seconds")
    res = inspect_pages(cfg, paths=list(paths), progress=progress)
    hits = [dict(r, kiem_luc=now) for r in res["results"]]
    done = {h["path"] for h in hits}
    last = store.list_google_runs("index", limit=1)
    if last:
        gr = store.get_google_run(last[0]["id"])
        data = gr["data"]
        data["results"] = [r for r in data["results"] if r["path"] not in done] + hits
        data["kieu"] = f"{len(data['results'])} URL"
        store.update_google_run(gr["id"], data)
    else:
        store.save_google_run("index", {"base": res["base"], "results": hits, "kieu": f"{len(hits)} URL"}, now)
    return hits


def google_index_one(path):
    return google_index_paths([path])[0]


def parse_url_list(text, base):
    """Danh sách dán vào (mỗi dòng / dấu cách / dấu phẩy một URL) → (đường dẫn hợp lệ, dòng bị bỏ qua).
    Chỉ nhận URL thuộc site (Search Console chỉ kiểm tra được URL của property)."""
    from urllib.parse import urlparse
    host = urlparse(base).netloc.lower()
    ok, bad = [], []
    for tok in text.replace(",", " ").split():
        tok = tok.strip().strip('"<>')
        if not tok:
            continue
        if tok.startswith("/"):
            ok.append(tok.split("#")[0])
            continue
        u = urlparse(tok if "://" in tok else "https://" + tok)
        if u.netloc.lower() in (host, "www." + host):
            ok.append((u.path or "/") + (f"?{u.query}" if u.query else ""))
        else:
            bad.append(tok)
    return list(dict.fromkeys(ok)), bad
