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


def doc_khoa_dang_chay():
    """Kiểm tra file `dang-chay.lock` xem có tiến trình ngoài giao diện (lịch tự động / CLI) đang chạy không."""
    if not LOCK_PATH.exists():
        return None
    try:
        info = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    pid = info.get("pid")
    try:
        pid_i = int(pid)
    except (TypeError, ValueError):
        return None
    if pid_i <= 0 or not _pid_alive(pid_i):
        return None
    kind = str(info.get("kind") or "")
    started = str(info.get("started") or "")
    return {
        "kind": kind,
        "ten": TEN_VIEC.get(kind, "chạy tác vụ"),
        "pid": pid_i,
        "started": started,
        "bat_dau_gio": started[11:16] if len(started) >= 16 else "",
        "nguon": str(info.get("nguon") or ""),
    }


@contextmanager
def busy_lock(kind, nguon=""):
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
        json.dump(
            {
                "kind": kind,
                "pid": os.getpid(),
                "started": datetime.now().isoformat(timespec="seconds"),
                "nguon": nguon or "",
            },
            f,
        )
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
    with busy_lock("quet", nguon=nguon):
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
    """Khôi phục các trường tạm (_text, _main_text, _meta_text, _schema_raw) từ page_sources để run_checks không mất cảnh báo cũ.
    Gắn `_restored_source = True` cho các trang cũ để `store.update_run_in_place` không ghi đè mất `html_z` đã lưu."""
    from bs4 import BeautifulSoup
    for u, rec in pages.items():
        if rec.get("_text") and rec.get("_main_text") and "_schema_raw" in rec:
            continue
        src_info = (sources or {}).get(u) or {}
        txt = rec.get("_text") or src_info.get("text") or ""
        htm = rec.get("_html") or src_info.get("html") or ""
        if "_html" not in rec:
            rec["_restored_source"] = True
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
        tach_luong = bool(cfg.get("tach_luong_vi_en", False))
        for u, d in click_depth(pages, base, tach_luong=tach_luong).items():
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


# ---------------------------------------------------------------- Kiểm tra lại đúng 1 vấn đề (cập nhật tại chỗ)
_ROBOTS_CODES = {
    "robots-thieu", "robots-khong-sitemap", "robots-chan",
    "robots-chan-ai-bot", "robots-chan-tai-nguyen", "robots-chan-sitemap",
}
_SITEMAP_CODES = {"sitemap-loi", "noindex-trong-sitemap", "thieu-trong-sitemap", "sitemap-chuyen-huong"}
_REDIRECT_CODES = {"301-sai-ma", "301-sai-dich", "301-dich-loi", "301-nhieu-buoc"}
_ASSET_CODES = {"tai-nguyen-loi", "tai-nguyen-nang"}
_IMAGE_CHECK_CODES = {"anh-loi", "anh-nang", "anh-dinh-dang-cu"}
_INTERNAL_TARGET_CODES = {"link-gay", "link-qua-chuyen-huong", "canonical-loi", "hreflang-loi"}
_INBOUND_FIX_CODES = {"mo-coi", "trang-qua-sau", "khong-toi-tu-trang-chu"}
_PAIR_CODES = {"hreflang-mot-chieu", "vien-en-ngan", "vien-noindex-lech", "vien-schema-lech"}
_SPECIAL_PATHS = {"/robots.txt", "/llms.txt", "/sitemap_index.xml", "/sitemap.xml", "/wp-sitemap.xml"}


def _to_full_url(base, path_or_url):
    b = (base or "").rstrip("/")
    s = (path_or_url or "").strip()
    if not s:
        return ""
    if s.startswith(("http://", "https://")):
        return s
    if not s.startswith("/"):
        s = "/" + s
    return b + s


def _to_path(url_or_path):
    from urllib.parse import urlparse
    s = (url_or_path or "").strip()
    if not s:
        return ""
    if s.startswith(("http://", "https://")):
        p = urlparse(s)
        return (p.path or "/") + (("?" + p.query) if p.query else "")
    return s if s.startswith("/") else "/" + s


def ke_hoach_kiem_tra_van_de(run, loai_van_de, urls=None, extra_urls=None):
    """Phân tích phạm vi tối thiểu cần tải lại để kiểm tra đúng 1 loại vấn đề trên bản quét `run`.
    Trả về dict mô tả rõ các hạng mục sẽ kiểm tra (không gọi mạng)."""
    from urllib.parse import urlparse
    from . import van_de as vd

    base = (run.get("base") or "").rstrip("/")
    pages = run.get("pages") or {}
    meta = run.get("meta") or {}
    ma = (loai_van_de or "").split(":", 1)[0]

    matched_items = [i for i in (run.get("issues") or []) if vd.loai(i) == loai_van_de]
    if urls is not None:
        pick_set = {_to_path(u) for u in urls if u}
        matched_items = [i for i in matched_items if _to_path(i.get("url")) in pick_set]

    issue_paths = list(dict.fromkeys(_to_path(i.get("url")) for i in matched_items if i.get("url")))
    if urls is not None and not issue_paths:
        issue_paths = list(dict.fromkeys(_to_path(u) for u in urls if u))

    is_cwv = ma.startswith("cwv-")
    check_robots = ma in _ROBOTS_CODES
    check_llms = (ma == "llms-thieu") or (ma == "quy-tac" and "/llms.txt" in issue_paths)
    check_redirects = ma in _REDIRECT_CODES
    check_assets = ma in _ASSET_CODES
    check_images = ma in _IMAGE_CHECK_CODES
    check_external = (ma == "link-ngoai-gay")
    check_internal_targets = ma in _INTERNAL_TARGET_CODES
    can_nguon_link = ma in _INBOUND_FIX_CODES
    is_http_err = ma.startswith("http-") or ma == "ket-noi"

    sitemap_set = set(meta.get("sitemap_urls") or [])
    check_sitemap = (ma in _SITEMAP_CODES) or (
        is_http_err and any(_to_full_url(base, p) in sitemap_set for p in issue_paths)
    )

    # Danh sách file CSS/JS cụ thể cần đo lại (nếu là tai-nguyen-loi / tai-nguyen-nang)
    asset_kinds = {}
    if check_assets:
        res_map = meta.get("resources") or {}
        wanted_res_paths = set()
        for it in matched_items:
            first_line = (it.get("chi_tiet") or "").splitlines()[0].strip() if it.get("chi_tiet") else ""
            if first_line:
                wanted_res_paths.add(first_line)
        for res_url, info in res_map.items():
            p_res = _to_path(res_url)
            if not wanted_res_paths or res_url in wanted_res_paths or p_res in wanted_res_paths:
                asset_kinds[res_url] = info.get("kind") or ("css" if p_res.lower().endswith(".css") else "js")

    # Danh sách URL đích cần kiểm tra lại trạng thái (link-gay, link-qua-chuyen-huong, canonical-loi, hreflang-loi)
    target_urls = []
    if check_internal_targets:
        for it in matched_items:
            ct = (it.get("chi_tiet") or "").strip()
            if not ct:
                continue
            first_part = ct.splitlines()[0].split("→")[0].strip()
            if first_part.startswith("/") or first_part.startswith(("http://", "https://")):
                fu = _to_full_url(base, first_part)
                if fu and fu not in target_urls:
                    target_urls.append(fu)

    # Danh sách trang HTML cần gọi crawl_page()
    page_urls = []
    def _add_page(u_or_p):
        p = _to_path(u_or_p)
        if not p or p in _SPECIAL_PATHS:
            return
        fu = _to_full_url(base, p)
        if fu and fu not in page_urls:
            page_urls.append(fu)

    if is_cwv:
        page_urls = []
    elif check_robots or check_redirects or ma in ("llms-thieu", "sitemap-loi"):
        # Chỉ cần đọc file /robots.txt, /llms.txt, sitemap XML hoặc kiểm tra danh sách 301 → KHÔNG quét trang HTML
        page_urls = []
    elif check_assets and asset_kinds:
        # Đã xác định chính xác file CSS/JS trong meta.resources → chỉ kiểm tra lại đúng các file đó
        page_urls = []
    elif can_nguon_link:
        # Trang mồ côi / quá sâu: sửa bằng cách thêm link trên trang khác trỏ về
        extras = [x for x in (extra_urls or []) if (x or "").strip()]
        if extras:
            for ex in extras:
                _add_page(ex)
        else:
            _add_page("/")
            if any(p.startswith("/en/") or p == "/en" for p in issue_paths):
                _add_page("/en/")
    else:
        for p in issue_paths:
            _add_page(p)
        if is_http_err:
            # Thêm các trang nguồn đang có link nội bộ trỏ tới URL lỗi (tối đa 20 trang nguồn)
            # để nếu người dùng sửa bằng cách gỡ link hỏng thì công cụ phát hiện và dọn URL 404 luôn
            err_fulls = {_to_full_url(base, p) for p in issue_paths if p not in _SPECIAL_PATHS}
            inbound_srcs = []
            for src_u, rec in pages.items():
                if src_u in err_fulls:
                    continue
                if any(t in err_fulls for t in (rec.get("internal_links") or [])):
                    inbound_srcs.append(src_u)
            for src_u in sorted(inbound_srcs)[:20]:
                _add_page(src_u)
        elif ma in _PAIR_CODES:
            # Thêm luôn trang đối ứng (hreflang / VI ↔ EN) để kiểm tra đồng bộ cả 2 phía
            for it in matched_items:
                ct = (it.get("chi_tiet") or "").strip()
                first_line = ct.splitlines()[0].strip() if ct else ""
                if first_line.startswith("/") or first_line.startswith(("http://", "https://")):
                    _add_page(first_line)
                fu = _to_full_url(base, it.get("url"))
                rec = pages.get(fu) or {}
                for hl_u in (rec.get("hreflang") or {}).values():
                    if hl_u and urlparse(hl_u).netloc == urlparse(base).netloc:
                        _add_page(hl_u)
        for ex in (extra_urls or []):
            if (ex or "").strip():
                _add_page(ex)

    # Câu mô tả gọn phạm vi kiểm tra cho người dùng
    parts = []
    if is_cwv:
        parts.append(f"đo lại tốc độ CWV cho {len(issue_paths)} trang")
    else:
        if check_robots:
            parts.append("tải lại /robots.txt")
        if check_llms:
            parts.append("tải lại /llms.txt")
        if check_sitemap:
            parts.append("đọc lại Sitemap")
        if check_redirects:
            parts.append("kiểm tra lại danh sách chuyển hướng 301")
        if check_assets and asset_kinds:
            parts.append(f"kiểm tra lại {len(asset_kinds)} file CSS/JS")
        if page_urls:
            parts.append(f"quét lại {len(page_urls)} URL liên quan")
        if check_images:
            parts.append("kiểm tra ảnh trên các URL đó")
        if check_external:
            parts.append("kiểm tra link ra ngoài trên các URL đó")
        if target_urls:
            parts.append(f"kiểm tra {len(target_urls)} URL đích")

    return {
        "loai": loai_van_de,
        "ma": ma,
        "is_cwv": is_cwv,
        "issue_paths": issue_paths,
        "check_robots": check_robots,
        "check_llms": check_llms,
        "check_sitemap": check_sitemap,
        "check_redirects": check_redirects,
        "check_assets": check_assets,
        "asset_kinds": asset_kinds,
        "check_images": check_images,
        "check_external": check_external,
        "check_internal_targets": check_internal_targets,
        "target_urls": target_urls,
        "can_nguon_link": can_nguon_link,
        "is_http_err": is_http_err,
        "page_urls": page_urls,
        "mo_ta": " · ".join(parts) if parts else "kiểm tra lại vấn đề",
    }


def kiem_tra_lai_van_de(run_id, loai_van_de, urls=None, extra_urls=None, progress=None):
    """Chỉ quét lại đúng phần dữ liệu liên quan tới `loai_van_de` và cập nhật tại chỗ vào đúng bản quét `run_id`
    (KHÔNG tạo bản quét mới, KHÔNG làm mất dữ liệu / cảnh báo của các trang và phần khác)."""
    from . import van_de as vd
    from .cau_truc import click_depth

    cfg = load_config()
    old_run = store.get_run(run_id)
    if not old_run:
        raise ValueError(f"Không tìm thấy bản quét #{run_id}.")
    site = old_run.get("site") or "live"
    mode = old_run.get("mode") or "full"
    base = (old_run.get("base") or cfg["sites"].get(site, {}).get("base") or "").rstrip("/")

    plan = ke_hoach_kiem_tra_van_de(old_run, loai_van_de, urls=urls, extra_urls=extra_urls)
    if plan["is_cwv"]:
        raise ValueError("Vấn đề Core Web Vitals cần dùng chức năng Đo lại tốc độ (CWV).")

    truoc_urls = {
        _to_path(i["url"])
        for i in (old_run.get("issues") or [])
        if vd.loai(i) == loai_van_de and i.get("url")
    }

    crawler = Crawler(cfg, site, progress=progress)
    with busy_lock("quet"):
        pages = dict(old_run.get("pages") or {})
        meta = dict(old_run.get("meta") or {})
        images_data = dict(old_run.get("images") or {})
        link_status = dict(meta.get("link_status") or {})
        resources_data = dict(meta.get("resources") or {})
        external_data = dict(meta.get("external_status") or {})
        redirects_data = list(meta.get("redirects") or [])
        sitemap_urls = list(meta.get("sitemap_urls") or [])
        sitemap_sources = dict(meta.get("sitemap_sources") or {})
        sitemap_errors = list(meta.get("sitemap_errors") or [])
        robots_txt = meta.get("robots_text")
        llms_txt = meta.get("llms_text")

        # Khôi phục nguồn HTML/text cũ trước cho toàn bộ trang chưa quét lại (gắn _restored_source = True)
        sources = store.get_page_sources(run_id)
        _restore_page_sources_for_checks(pages, sources)

        # 1. Tải lại robots.txt (nếu cần)
        if plan["check_robots"]:
            crawler.progress(0, 1, "Đang tải lại /robots.txt…")
            robots_txt = crawler.fetch_text("/robots.txt")

        # 2. Tải lại llms.txt (nếu cần)
        if plan["check_llms"]:
            crawler.progress(0, 1, "Đang tải lại /llms.txt…")
            llms_txt = crawler.fetch_text("/llms.txt")

        # 3. Đọc lại Sitemap (nếu cần) và đồng bộ cờ in_sitemap cho toàn bộ pages
        if plan["check_sitemap"]:
            crawler.progress(0, 1, "Đang đọc lại Sitemap…")
            rt_for_sm = robots_txt if robots_txt is not None else crawler.fetch_text("/robots.txt")
            sm_urls, sm_errors = crawler.read_sitemaps(robots_text=rt_for_sm)
            sitemap_urls = sm_urls
            sitemap_errors = sm_errors
            sitemap_sources = dict(getattr(crawler, "sitemap_sources", {}) or {})
            sm_set = set(sitemap_urls)
            for u, rec in pages.items():
                rec["in_sitemap"] = u in sm_set
                p_u = rec.get("path") or _to_path(u)
                if rec["in_sitemap"]:
                    rec["nguon_sitemap"] = sitemap_sources.get(p_u) or rec.get("nguon_sitemap")
                else:
                    rec["nguon_sitemap"] = None

        # 4. Kiểm tra lại danh sách 301 bắt buộc (nếu cần)
        if plan["check_redirects"]:
            redirects_data = []
            items_301 = cfg.get("chuyen_huong_bat_buoc") or []
            for idx_r, item in enumerate(items_301, 1):
                crawler.progress(idx_r, max(len(items_301), 1), f"Kiểm tra chuyển hướng {idx_r}/{len(items_301)}: {item['tu']}")
                r = crawler.fetch(crawler.full(item["tu"]))
                redirects_data.append({
                    "tu": item["tu"], "den_mong_doi": item["den"],
                    "status_dau": r["chain"][0]["status"] if r["chain"] else r["status"],
                    "den_thuc_te": crawler.path_of(r["final_url"]), "status_cuoi": r["status"],
                    "so_buoc": len(r["chain"]),
                })

        # 5. Quét lại đúng các trang HTML liên quan
        sitemap_set = set(sitemap_urls)
        crawled_pages = {}
        if plan["page_urls"]:
            crawler._use_js_now = bool(crawler.doc_js_chrome)
            total_p = len(plan["page_urls"])
            try:
                for idx_p, u in enumerate(plan["page_urls"], 1):
                    crawler.progress(idx_p, total_p, f"Kiểm tra trang {idx_p}/{total_p}: {_to_path(u)}")
                    old_rec = pages.get(u) or {}
                    in_sm = (u in sitemap_set) if sitemap_set else bool(old_rec.get("in_sitemap"))
                    new_rec = crawler.crawl_page(u, in_sitemap=in_sm)
                    p_u = new_rec.get("path") or _to_path(u)
                    if in_sm:
                        new_rec["nguon_sitemap"] = sitemap_sources.get(p_u) or old_rec.get("nguon_sitemap")
                    if new_rec.get("do_sau") is None and old_rec.get("do_sau") is not None:
                        new_rec["do_sau"] = old_rec.get("do_sau")
                    pages[u] = new_rec
                    crawled_pages[u] = new_rec
                    link_status.pop(u, None)
            finally:
                crawler._close_js_renderer()

        # 6. Kiểm tra lại đúng các URL đích của link hỏng / chuyển hướng / canonical / hreflang
        if plan["check_internal_targets"] and plan["target_urls"]:
            in_pages_targets = [u for u in plan["target_urls"] if u in pages and u not in crawled_pages]
            ext_link_targets = [u for u in plan["target_urls"] if u not in pages]
            if in_pages_targets:
                crawler._use_js_now = bool(crawler.doc_js_chrome)
                try:
                    for idx_t, u in enumerate(in_pages_targets, 1):
                        crawler.progress(idx_t, len(in_pages_targets), f"Kiểm tra URL đích {idx_t}/{len(in_pages_targets)}: {_to_path(u)}")
                        old_rec = pages.get(u) or {}
                        in_sm = (u in sitemap_set) if sitemap_set else bool(old_rec.get("in_sitemap"))
                        new_rec = crawler.crawl_page(u, in_sitemap=in_sm)
                        pages[u] = new_rec
                        crawled_pages[u] = new_rec
                        link_status.pop(u, None)
                finally:
                    crawler._close_js_renderer()
            if ext_link_targets:
                link_status.update(crawler.check_links(ext_link_targets))

        # 7. Kiểm tra lại đúng file CSS/JS bị báo lỗi/nặng
        if plan["check_assets"] and plan["asset_kinds"]:
            resources_data.update(crawler.check_assets(plan["asset_kinds"], "file CSS/JS"))

        # 8. Kiểm tra lại ảnh trên các trang vừa quét (cho nhóm lỗi ảnh)
        if plan["check_images"] and crawled_pages:
            imgs = sorted({i["src"] for rec in crawled_pages.values() for i in (rec.get("images") or []) if i.get("src")})
            if imgs:
                images_data.update(crawler.check_images(imgs))

        # 9. Kiểm tra lại link ngoài trên các trang vừa quét (cho nhóm link-ngoai-gay)
        if plan["check_external"] and crawled_pages:
            ext = sorted({e for rec in crawled_pages.values() for e in (rec.get("external_links") or []) if e})
            if ext:
                external_data.update(crawler.check_external(ext))

        # 10. Với nhóm 4xx/5xx/ket-noi: nếu URL lỗi đã bị gỡ khỏi sitemap và không còn trang nào link tới → dọn khỏi pages
        if plan["is_http_err"]:
            protected = {_to_full_url(base, p) for p in (cfg.get("trang_chinh") or []) + (cfg.get("trang_co_y_noindex") or [])}
            all_linked = {t for src_u, rec in pages.items() for t in (rec.get("internal_links") or []) if t != src_u}
            for p_err in plan["issue_paths"]:
                u_err = _to_full_url(base, p_err)
                rec_err = pages.get(u_err)
                if not rec_err:
                    continue
                st_err = rec_err.get("status", 0)
                if (st_err == 0 or st_err >= 400) and u_err not in sitemap_set and u_err not in protected and u_err not in all_linked:
                    pages.pop(u_err, None)

        # 11. Tính lại độ sâu nhấp chuột nếu bản full có cập nhật trang
        if mode == "full" and base and (crawled_pages or plan["check_sitemap"]):
            tach_luong = bool(cfg.get("tach_luong_vi_en", False))
            for u, d in click_depth(pages, base, tach_luong=tach_luong).items():
                if u in pages:
                    pages[u]["do_sau"] = d

        rebuilt = {
            "id": run_id,
            "site": site,
            "base": base,
            "mode": mode,
            "started": old_run["started"],
            "finished": datetime.now().isoformat(timespec="seconds"),
            "nguon": old_run.get("nguon", "thu_cong"),
            "ghi_chu": old_run.get("ghi_chu", ""),
            "meta": meta,
            "pages": pages,
            "images": images_data,
            "link_status": link_status,
            "sitemap_urls": sitemap_urls,
            "sitemap_sources": sitemap_sources,
            "sitemap_errors": sitemap_errors,
            "redirects": redirects_data,
            "resources": resources_data,
            "external_status": external_data,
            "robots_text": robots_txt,
            "llms_text": llms_txt,
            "da_quet": meta.get("da_quet"),
        }
        issues = run_checks(rebuilt, cfg)
        store.update_run_in_place(run_id, rebuilt, issues)

        # Chỉ đồng bộ Báo cáo Ngày / Lịch tự động nếu đây là bản full mới nhất của live
        if site == "live" and mode == "full":
            latest_full = [r for r in store.list_runs(site="live", limit=20) if r["mode"] == "full"]
            if latest_full and latest_full[0]["id"] == run_id:
                dong_bo_bao_cao_sau_quet(site, run_id)

    sau_urls = {
        _to_path(i["url"])
        for i in issues
        if vd.loai(i) == loai_van_de and i.get("url")
    }
    return {
        "run_id": run_id,
        "loai": loai_van_de,
        "truoc": len(truoc_urls),
        "sau": len(sau_urls),
        "da_het": sorted(truoc_urls - sau_urls),
        "con_lai": sorted(sau_urls),
        "phat_sinh": sorted(sau_urls - truoc_urls),
        "da_kiem_tra": plan["mo_ta"],
        "so_trang_quet": len(plan["page_urls"]),
    }


def measure_cwv(site="live", progress=None, pages=None, nguon=""):
    """Đo CWV các trang trong cau-hinh.yaml và lưu. Trả về (run_id, run, issues)."""
    cfg = load_config()
    with busy_lock("cwv", nguon=nguon):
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
