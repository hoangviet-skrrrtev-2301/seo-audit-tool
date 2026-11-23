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
    DATA_DIR.mkdir(parents=True, exist_ok=True)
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


def scan(site="live", mode="full", urls=None, progress=None, save=True, nguon="thu_cong", ghi_chu="", tuy_chon=None):
    """Quét và lưu. Trả về (run_id hoặc None, run, issues). Kiểm 1 URL (save=False) không cần khoá.

    nguon: thu_cong (anh/chị bấm) | tu_dong (lịch). ghi_chu: bản có ghi chú không bị tự dọn.
    tuy_chon: dict ghi đè tạm thời các hạng mục quét (kiem_tra_anh, kiem_tra_tai_nguyen, kiem_tra_link_ngoai, tim_them_theo_link_noi_bo).
    """
    cfg = load_config()
    crawler = Crawler(cfg, site, progress=progress)
    if not save:
        run = crawler.run(mode=mode, urls=urls, tuy_chon=tuy_chon)
        return None, run, run_checks(run, cfg)
    with busy_lock("quet"):
        run = crawler.run(mode=mode, urls=urls, tuy_chon=tuy_chon)
        issues = run_checks(run, cfg)
        run["nguon"], run["ghi_chu"] = nguon, ghi_chu
        run_id = store.save_run(run, issues)
    return run_id, run, issues


def trang_thai_phan_quet(run):
    """Kiểm tra một bản quét đã lưu đã thực hiện đủ các phần phụ (ảnh, CSS/JS, link ngoài) chưa.
    Trả về dict {'anh': bool, 'tai_nguyen': bool, 'link_ngoai': bool, 'con_thieu': [ma, ...]}."""
    if not run:
        return {"anh": True, "tai_nguyen": True, "link_ngoai": True, "con_thieu": []}
    meta = run.get("meta") or {}
    dq = meta.get("da_quet")
    mode = run.get("mode", "full")
    pages = run.get("pages") or {}
    if isinstance(dq, dict):
        has_anh = bool(dq.get("anh", True))
        has_res = bool(dq.get("tai_nguyen", True)) if mode in ("full", "nhanh") else True
        has_ext = bool(dq.get("link_ngoai", True)) if mode == "full" else True
    else:
        # Bản quét cũ (trước khi có cờ da_quet): mặc định suy ra từ dữ liệu có sẵn
        any_img_tag = any(r.get("images") for r in pages.values())
        has_anh = bool(run.get("images")) or not any_img_tag
        any_res_tag = any(r.get("resources") for r in pages.values())
        has_res = bool(meta.get("resources")) or not any_res_tag or mode not in ("full", "nhanh")
        any_ext_tag = any(r.get("external_links") for r in pages.values())
        has_ext = bool(meta.get("external_status")) or not any_ext_tag or mode != "full"
    missing = []
    if not has_anh:
        missing.append("anh")
    if mode in ("full", "nhanh") and not has_res:
        missing.append("tai_nguyen")
    if mode == "full" and not has_ext:
        missing.append("link_ngoai")
    return {"anh": has_anh, "tai_nguyen": has_res, "link_ngoai": has_ext, "con_thieu": missing}


def _restore_page_sources_for_checks(pages, sources):
    """Khôi phục các trường tạm (_text, _main_text, _meta_text, _schema_raw) từ page_sources để run_checks không mất cảnh báo cũ."""
    from bs4 import BeautifulSoup
    for u, rec in pages.items():
        if rec.get("_text") and rec.get("_main_text") and "_schema_raw" in rec:
            continue
        src_info = (sources or {}).get(u) or {}
        txt = rec.get("_text") or src_info.get("text") or ""
        htm = rec.get("_html") or src_info.get("html") or ""
        rec["_text"] = txt
        if htm and "title" in rec:
            try:
                soup = BeautifulSoup(htm, "lxml")
                body = soup.body or soup
                for t_el in body.find_all(["script", "style", "noscript", "template", "svg"]):
                    t_el.decompose()
                main_el = soup.find("main") or soup.find("article") or body
                rec["_main_text"] = " ".join(main_el.get_text(" ", strip=True).replace("\xa0", " ").split())
            except Exception:
                rec["_main_text"] = txt
        else:
            rec["_main_text"] = txt
        rec["_meta_text"] = " ".join(filter(None, [
            rec.get("meta_description"), rec.get("og_description"), rec.get("og_title")
        ]))
        raw_sc = [json.dumps(b, ensure_ascii=False) for b in (rec.get("schema") or [])]
        rec["_schema_raw"] = "\n".join(raw_sc).replace("\xa0", " ").replace("\\u00a0", " ")


def dong_bo_bao_cao_sau_quet(site="live", run_id=None):
    """Tự động cập nhật lại Báo cáo Ngày và dòng tóm tắt Lịch tự động hôm nay ngay sau khi quét hoặc cập nhật bản quét."""
    if site != "live":
        return
    try:
        from . import bao_cao, tu_dong
        cfg = load_config()
        bao_cao.cap_nhat(log=None, cfg=cfg)
        tu_dong.dong_bo_tom_tat_quet_hom_nay(run_id)
    except Exception:  # noqa: BLE001
        pass


def cap_nhat_url_vao_ban_quet_full(site="live", partial_run=None, target_run_id=None):
    """Gộp kết quả mới nhất của các URL vừa quét lại (từ Kiểm tra lại ngay, Quét danh sách URL hoặc Kiểm tra nhanh)
    vào bản quét toàn site (`mode='full'`) mới nhất của `site`, tính lại toàn bộ `issues` và đồng bộ Báo cáo Ngày."""
    from .cau_truc import click_depth
    if not partial_run or not partial_run.get("pages"):
        return None
    cfg = load_config()
    if target_run_id is None:
        full_runs = [r for r in store.list_runs(site=site, limit=50) if r["mode"] == "full"]
        if not full_runs:
            return None
        target_run_id = full_runs[0]["id"]
    old_run = store.get_run(target_run_id)
    if not old_run or old_run.get("mode") != "full":
        return None

    pages = dict(old_run["pages"])
    meta = dict(old_run.get("meta") or {})
    sources = store.get_page_sources(target_run_id)
    _restore_page_sources_for_checks(pages, sources)

    sitemap_set = set(meta.get("sitemap_urls") or [])
    sitemap_sources = dict(meta.get("sitemap_sources") or {})
    for u, new_rec in (partial_run.get("pages") or {}).items():
        old_rec = pages.get(u) or {}
        merged_rec = dict(new_rec)
        if u in sitemap_set or old_rec.get("in_sitemap"):
            merged_rec["in_sitemap"] = True
        if not merged_rec.get("nguon_sitemap"):
            p_u = merged_rec.get("path") or ""
            merged_rec["nguon_sitemap"] = old_rec.get("nguon_sitemap") or sitemap_sources.get(p_u)
        if merged_rec.get("do_sau") is None and old_rec.get("do_sau") is not None:
            merged_rec["do_sau"] = old_rec.get("do_sau")
        pages[u] = merged_rec
    _restore_page_sources_for_checks(pages, sources)

    base = old_run.get("base") or partial_run.get("base") or ""
    if base:
        for u, d in click_depth(pages, base).items():
            if u in pages:
                pages[u]["do_sau"] = d

    images_data = dict(old_run.get("images") or {})
    images_data.update(partial_run.get("images") or {})
    link_status = dict(meta.get("link_status") or {})
    link_status.update(partial_run.get("link_status") or {})
    for u in pages:
        link_status.pop(u, None)
    resources_data = dict(meta.get("resources") or {})
    resources_data.update(partial_run.get("resources") or {})
    external_data = dict(meta.get("external_status") or {})
    external_data.update(partial_run.get("external_status") or {})
    redirects_data = partial_run.get("redirects") if partial_run.get("redirects") else (meta.get("redirects") or [])
    robots_txt = partial_run.get("robots_text") if partial_run.get("robots_text") is not None else meta.get("robots_text")
    llms_txt = partial_run.get("llms_text") if partial_run.get("llms_text") is not None else meta.get("llms_text")

    rebuilt = {
        "id": target_run_id,
        "site": site,
        "base": base,
        "mode": "full",
        "started": old_run["started"],
        "finished": datetime.now().isoformat(timespec="seconds"),
        "nguon": old_run.get("nguon", "thu_cong"),
        "ghi_chu": old_run.get("ghi_chu", ""),
        "meta": meta,
        "pages": pages,
        "images": images_data,
        "link_status": link_status,
        "sitemap_urls": meta.get("sitemap_urls") or [],
        "sitemap_sources": sitemap_sources,
        "sitemap_errors": meta.get("sitemap_errors") or [],
        "redirects": redirects_data,
        "resources": resources_data,
        "external_status": external_data,
        "robots_text": robots_txt,
        "llms_text": llms_txt,
        "da_quet": meta.get("da_quet"),
    }
    issues = run_checks(rebuilt, cfg)
    store.update_run_in_place(target_run_id, rebuilt, issues)
    dong_bo_bao_cao_sau_quet(site, target_run_id)
    return target_run_id, store.get_run(target_run_id), issues


def scan_bo_sung(run_id, cac_phan=None, progress=None):
    """Quét bổ sung các hạng mục còn thiếu ('anh', 'tai_nguyen', 'link_ngoai') cho một bản quét đã lưu,
    khôi phục dữ liệu chữ/HTML từ `page_sources` để tính lại toàn bộ `issues` chính xác 100% và lưu đè vào đúng `run_id`."""
    from urllib.parse import urlparse

    cfg = load_config()
    old_run = store.get_run(run_id)
    if not old_run:
        raise ValueError(f"Không tìm thấy bản quét #{run_id}.")
    site = old_run.get("site") or "live"
    mode = old_run.get("mode") or "full"
    tt = trang_thai_phan_quet(old_run)
    targets = list(cac_phan or tt["con_thieu"])
    if not targets:
        return run_id, old_run, old_run.get("issues") or []

    crawler = Crawler(cfg, site, progress=progress)
    with busy_lock("quet"):
        pages = old_run["pages"]
        meta = dict(old_run.get("meta") or {})
        dq = dict(meta.get("da_quet") or {
            "anh": tt["anh"],
            "tai_nguyen": tt["tai_nguyen"],
            "link_ngoai": tt["link_ngoai"],
            "tim_link_noi_bo": True,
        })

        # 1. Quét bổ sung các phần được yêu cầu
        images_data = dict(old_run.get("images") or {})
        if "anh" in targets:
            imgs = sorted({i["src"] for rec in pages.values() for i in (rec.get("images") or []) if i.get("src")})
            if imgs:
                images_data.update(crawler.check_images(imgs))
            dq["anh"] = True

        resources_data = dict(meta.get("resources") or {})
        if "tai_nguyen" in targets and mode in ("full", "nhanh"):
            kinds = {}
            for rec in pages.values():
                for x in rec.get("resources") or []:
                    u_res = x.get("url") or ""
                    if u_res and crawler.is_internal(u_res) and not urlparse(u_res).path.startswith("/cdn-cgi/"):
                        kinds.setdefault(u_res, x.get("kind") or "js")
            if kinds:
                resources_data.update(crawler.check_assets(kinds, "file CSS/JS"))
            dq["tai_nguyen"] = True

        external_data = dict(meta.get("external_status") or {})
        if "link_ngoai" in targets and mode == "full":
            ext = sorted({e for rec in pages.values() for e in (rec.get("external_links") or []) if e})
            if ext:
                external_data.update(crawler.check_external(ext))
            dq["link_ngoai"] = True

        # 2. Khôi phục các trường tạm (_text, _main_text, _meta_text, _schema_raw) từ page_sources để run_checks không mất cảnh báo cũ
        sources = store.get_page_sources(run_id)
        _restore_page_sources_for_checks(pages, sources)

        robots_txt = meta.get("robots_text")
        if robots_txt is None and meta.get("co_robots") and mode in ("full", "nhanh"):
            robots_txt = crawler.fetch_text("/robots.txt")
        llms_txt = meta.get("llms_text")
        if llms_txt is None and meta.get("co_llms") and mode in ("full", "nhanh"):
            llms_txt = crawler.fetch_text("/llms.txt")

        rebuilt = {
            "id": run_id,
            "site": site,
            "base": old_run.get("base") or crawler.base,
            "mode": mode,
            "started": old_run["started"],
            "finished": datetime.now().isoformat(timespec="seconds"),
            "nguon": old_run.get("nguon", "thu_cong"),
            "ghi_chu": old_run.get("ghi_chu", ""),
            "meta": meta,
            "pages": pages,
            "images": images_data,
            "link_status": meta.get("link_status") or {},
            "sitemap_urls": meta.get("sitemap_urls") or [],
            "sitemap_sources": meta.get("sitemap_sources") or {},
            "sitemap_errors": meta.get("sitemap_errors") or [],
            "redirects": meta.get("redirects") or [],
            "resources": resources_data,
            "external_status": external_data,
            "robots_text": robots_txt,
            "llms_text": llms_txt,
            "da_quet": dq,
        }
        issues = run_checks(rebuilt, cfg)
        store.update_run_in_place(run_id, rebuilt, issues)
        dong_bo_bao_cao_sau_quet(site, run_id)
    return run_id, store.get_run(run_id), issues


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
