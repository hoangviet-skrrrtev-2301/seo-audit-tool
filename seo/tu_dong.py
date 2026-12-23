"""Chạy tự động theo lịch (Windows Task Scheduler gọi `seo.py tu-dong` mỗi sáng).

Hỗ trợ cấu hình lịch chạy & báo cáo định kỳ độc lập cho từng Dự án Website (mục `lich_tu_dong` trong `cau-hinh.yaml`):
  - `mac_dinh`  : Đầy đủ hằng ngày (quét toàn site + index URL mới + đồng bộ GSC/GA4 mỗi sáng; đầu tuần phân tích
                  GSC 28 ngày + kiểm tra index + đo tốc độ; từ ngày 3 báo cáo tháng + GEO; đầu tháng đo tốc độ toàn site).
  - `tuy_chinh` : Tuỳ chỉnh chi tiết tần suất quét (hằng ngày / hằng tuần theo thứ / các thứ chỉ định / hằng tháng / tắt),
                  phạm vi quét (đầy đủ / nhanh cấu trúc bỏ ảnh & link ngoài / chỉ trang chính), bật/tắt từng việc
                  (đồng bộ Google, kiểm tra Index, đo CWV) và chọn ngày tạo Báo cáo Ngày / Tuần / Tháng.
  - `tat`       : Thủ công 100% (chỉ quét & tạo báo cáo khi người dùng chủ động bấm tay – bỏ qua khi lịch sáng chạy).

Việc tuần / tháng tính theo lần chạy THÀNH CÔNG gần nhất (lưu trong du-lieu/tu-dong.json của từng dự án), nên máy tắt
thì lần bật máy sau vẫn chạy bù. Kết quả từng lần ghi vào du-lieu/tu-dong.jsonl (giao diện đọc file này).
"""
import json
import time
import traceback
from datetime import date, datetime, timedelta

from . import store
from .config import DATA_DIR, ROOT, load_config
from .core import BusyError, compare_with_previous, google_index, google_search, measure_cwv, scan

STATE = DATA_DIR / "tu-dong.json"
LOG = DATA_DIR / "tu-dong.jsonl"
TEN = {
    "dong_bo": "Lấy số liệu Search Console + GA4",
    "quet": "Quét website",
    "url_moi": "Index URL mới (Google)",
    "google": "Phân tích Search Console + GA4 (28 ngày)",
    "index": "Kiểm tra index mọi URL (Google)",
    "cwv": "Đo tốc độ trang chính (PageSpeed)",
    "cwv_moi": "Đo tốc độ trang mới phát hiện (PageSpeed)",
    "cwv_all": "Đo tốc độ toàn bộ trang (PageSpeed)",
    "thang": "Báo cáo tháng (Excel)",
    "bao_cao": "Cập nhật báo cáo định kỳ",
}

CHE_DO_LICH = {
    "mac_dinh": "Đầy đủ hằng ngày (Quét site, đồng bộ Google & báo cáo tự động)",
    "tuy_chinh": "Tuỳ chỉnh chi tiết (Chọn tần suất quét, hạng mục & ngày báo cáo)",
    "tat": "Thủ công 100% (Chỉ chạy khi bấm tay – bỏ qua khi lịch sáng chạy)",
}

CHE_DO_LICH_NGAN = {
    "mac_dinh": "🟢 Tự động hằng ngày",
    "tuy_chinh": "🔵 Lịch tuỳ chỉnh",
    "tat": "⚪ Chỉ chạy thủ công",
}

TAN_SUAT_QUET = {
    "hang_ngay": "Hằng ngày (mỗi sáng)",
    "hang_tuan": "Hằng tuần (1 lần/tuần vào thứ chỉ định)",
    "cac_thu": "Các thứ chỉ định trong tuần",
    "hang_thang": "Hằng tháng (1 lần/tháng từ ngày chỉ định)",
    "tat": "Tắt tự động quét website",
}

PHAM_VI_QUET_TU_DONG = {
    "day_du": "Đầy đủ tất cả hạng mục (HTML, Ảnh, CSS/JS, Link ngoài)",
    "nhanh_cau_truc": "Nhanh cấu trúc & nội dung (bỏ Ảnh & Link ngoài)",
    "trang_chinh": "Chỉ quét nhanh các Trang chính",
}

THU_TRONG_TUAN = {
    0: "Thứ Hai",
    1: "Thứ Ba",
    2: "Thứ Tư",
    3: "Thứ Năm",
    4: "Thứ Sáu",
    5: "Thứ Bảy",
    6: "Chủ nhật",
}

THU_NGAN = {0: "T2", 1: "T3", 2: "T4", 3: "T5", 4: "T6", 5: "T7", 6: "CN"}

MAC_DINH_LICH = {
    "che_do": "mac_dinh",
    "tan_suat_quet": "hang_ngay",
    "thu_quet": [0],
    "ngay_quet_thang": 1,
    "pham_vi_quet": "day_du",
    "dong_bo_google": True,
    "kiem_index_url_moi": True,
    "phan_tich_google_tuan": True,
    "kiem_index_tuan": True,
    "do_cwv_tuan": True,
    "do_cwv_thang": True,
    "bao_cao_ngay": True,
    "tao_bu_bao_cao_ngay": True,
    "bao_cao_tuan": True,
    "thu_bao_cao_tuan": 2,
    "bao_cao_thang": True,
    "ngay_bao_cao_thang": 3,
    "gui_thong_bao": True,
}


def get_lich_config(cfg=None) -> dict:
    """Đọc và chuẩn hoá cấu hình `lich_tu_dong` của dự án (tương thích ngược 100% khi file cấu hình chưa có mục này)."""
    cfg = cfg if isinstance(cfg, dict) else load_config()
    raw = cfg.get("lich_tu_dong")
    if isinstance(raw, str):
        raw = {"che_do": raw.strip().lower()}
    elif not isinstance(raw, dict):
        raw = {}

    out = dict(MAC_DINH_LICH)
    out["do_cwv_thang"] = bool((cfg.get("cwv") or {}).get("do_toan_bo_hang_thang", True))
    for k, default_val in MAC_DINH_LICH.items():
        if k in raw and raw[k] is not None:
            if isinstance(default_val, bool):
                out[k] = bool(raw[k])
            elif isinstance(default_val, int):
                try:
                    out[k] = int(raw[k])
                except (TypeError, ValueError):
                    out[k] = default_val
            else:
                out[k] = raw[k]

    che_do = str(out.get("che_do") or "mac_dinh").strip().lower()
    if che_do not in CHE_DO_LICH:
        che_do = "mac_dinh"
    out["che_do"] = che_do

    ts = str(out.get("tan_suat_quet") or "hang_ngay").strip().lower()
    if ts not in TAN_SUAT_QUET:
        ts = "hang_ngay"
    out["tan_suat_quet"] = ts

    pv = str(out.get("pham_vi_quet") or "day_du").strip().lower()
    if pv not in PHAM_VI_QUET_TU_DONG:
        pv = "day_du"
    out["pham_vi_quet"] = pv

    raw_thu = out.get("thu_quet")
    if isinstance(raw_thu, int):
        thu_list = [raw_thu]
    elif isinstance(raw_thu, (list, tuple)):
        thu_list = []
        for x in raw_thu:
            try:
                v = int(x)
                if 0 <= v <= 6 and v not in thu_list:
                    thu_list.append(v)
            except (TypeError, ValueError):
                pass
    else:
        thu_list = [0]
    out["thu_quet"] = sorted(thu_list) if thu_list else [0]
    out["ngay_quet_thang"] = max(1, min(28, int(out.get("ngay_quet_thang") or 1)))
    out["thu_bao_cao_tuan"] = max(0, min(6, int(out.get("thu_bao_cao_tuan") if out.get("thu_bao_cao_tuan") is not None else 2)))
    out["ngay_bao_cao_thang"] = max(1, min(28, int(out.get("ngay_bao_cao_thang") or 3)))

    if che_do == "mac_dinh":
        tao_bu_ngay = bool(out.get("tao_bu_bao_cao_ngay", True))
        out.update(
            tan_suat_quet="hang_ngay",
            pham_vi_quet="day_du",
            dong_bo_google=True,
            kiem_index_url_moi=True,
            phan_tich_google_tuan=True,
            kiem_index_tuan=True,
            do_cwv_tuan=True,
            do_cwv_thang=bool((cfg.get("cwv") or {}).get("do_toan_bo_hang_thang", True)),
            bao_cao_ngay=True,
            tao_bu_bao_cao_ngay=tao_bu_ngay,
            bao_cao_tuan=True,
            thu_bao_cao_tuan=2,
            bao_cao_thang=True,
            ngay_bao_cao_thang=3,
            gui_thong_bao=True,
        )
    return out


def nhan_lich_ngan(cfg=None) -> str:
    """Nhãn ngắn gọn hiển thị trên thẻ dự án & thanh tóm tắt."""
    lich = get_lich_config(cfg)
    cd = lich["che_do"]
    if cd == "tat":
        return CHE_DO_LICH_NGAN["tat"]
    if cd == "mac_dinh":
        return CHE_DO_LICH_NGAN["mac_dinh"]
    ts = lich["tan_suat_quet"]
    if ts == "hang_ngay":
        q_lbl = "Quét hằng ngày"
    elif ts == "hang_tuan":
        q_lbl = f"Quét mỗi {THU_TRONG_TUAN.get(lich['thu_quet'][0], 'Thứ Hai')}"
    elif ts == "cac_thu":
        q_lbl = "Quét " + ",".join(THU_NGAN.get(t, "T2") for t in lich["thu_quet"])
    elif ts == "hang_thang":
        q_lbl = f"Quét ngày {lich['ngay_quet_thang']} hằng tháng"
    else:
        q_lbl = "Tắt quét tự động"
    return f"🔵 Lịch tuỳ chỉnh ({q_lbl})"


def mo_ta_lich(cfg=None) -> str:
    """Câu mô tả chi tiết lịch chạy tự động & báo cáo định kỳ của dự án hiện tại."""
    lich = get_lich_config(cfg)
    cd = lich["che_do"]
    if cd == "tat":
        return "Thủ công 100% – chỉ quét website và tạo báo cáo khi bấm tay (bỏ qua khi lịch sáng Windows chạy)."
    if cd == "mac_dinh":
        bu_sfx = " (có tạo bù ngày tắt máy)" if lich.get("tao_bu_bao_cao_ngay", True) else ""
        return (
            "Đầy đủ hằng ngày: Quét toàn site + Đồng bộ GSC/GA4 + Kiểm tra URL mới mỗi sáng · "
            "Đầu tuần phân tích GSC 28 ngày, kiểm tra Index & đo tốc độ · "
            f"Báo cáo Ngày{bu_sfx} / Tuần (chốt Thứ Tư) / Tháng (ngày 3)."
        )
    parts = []
    ts = lich["tan_suat_quet"]
    pv_sfx = ""
    if lich["pham_vi_quet"] == "nhanh_cau_truc":
        pv_sfx = " (nhanh cấu trúc, bỏ Ảnh & Link ngoài)"
    elif lich["pham_vi_quet"] == "trang_chinh":
        pv_sfx = " (chỉ trang chính)"
    if ts == "hang_ngay":
        parts.append(f"Quét website hằng ngày{pv_sfx}")
    elif ts == "hang_tuan":
        parts.append(f"Quét website mỗi {THU_TRONG_TUAN.get(lich['thu_quet'][0], 'Thứ Hai')}{pv_sfx}")
    elif ts == "cac_thu":
        ds_t = ", ".join(THU_TRONG_TUAN.get(t, "Thứ Hai") for t in lich["thu_quet"])
        parts.append(f"Quét website vào {ds_t}{pv_sfx}")
    elif ts == "hang_thang":
        parts.append(f"Quét website ngày {lich['ngay_quet_thang']} hằng tháng{pv_sfx}")
    else:
        parts.append("Tắt tự động quét website")

    if lich["dong_bo_google"]:
        parts.append("Đồng bộ GSC/GA4 mỗi sáng")
    bc_parts = []
    if lich["bao_cao_ngay"]:
        bc_parts.append("Ngày" + (" (tạo bù ngày tắt máy)" if lich.get("tao_bu_bao_cao_ngay", True) else ""))
    if lich["bao_cao_tuan"]:
        bc_parts.append(f"Tuần ({THU_TRONG_TUAN.get(lich['thu_bao_cao_tuan'], 'Thứ Tư')})")
    if lich["bao_cao_thang"]:
        bc_parts.append(f"Tháng (ngày {lich['ngay_bao_cao_thang']})")
    parts.append("Báo cáo: " + (", ".join(bc_parts) if bc_parts else "Tắt tự động tạo"))
    return " · ".join(parts)


def _load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _prev_month(today):
    first = today.replace(day=1)
    return (first - timedelta(days=1)).strftime("%Y-%m")


def due_jobs(today=None, state=None, cfg=None):
    """Việc cần chạy hôm nay theo cấu hình lịch của dự án → list tên việc."""
    today = today or date.today()
    state = _load_state() if state is None else state
    cfg = cfg if isinstance(cfg, dict) else load_config()
    lich = get_lich_config(cfg)
    if lich["che_do"] == "tat":
        return []

    week = "%d-W%02d" % today.isocalendar()[:2]
    if lich["che_do"] == "mac_dinh":
        jobs = []
        if state.get("quet_ngay") != str(today):
            jobs.append("quet")
        jobs += ["url_moi", "dong_bo"]
        if state.get("tuan") != week:
            if state.get("google_tuan") != week:
                jobs.append("google")
            if state.get("index_tuan") != week:
                jobs.append("index")
            if state.get("cwv_tuan") != week:
                jobs.append("cwv")
        if today.day >= 3 and state.get("thang") != _prev_month(today):
            jobs.append("thang")
        if (cfg.get("cwv") or {}).get("do_toan_bo_hang_thang", True) and state.get("cwv_thang") != today.strftime("%Y-%m"):
            jobs = [j for j in jobs if j != "cwv"] + ["cwv_all"]     # đo toàn bộ đã gồm trang chính
        return jobs

    # Chế độ tuỳ chỉnh chi tiết (tuy_chinh)
    jobs = []
    ts = lich["tan_suat_quet"]
    should_quet = False
    if ts == "hang_ngay":
        should_quet = state.get("quet_ngay") != str(today)
    elif ts == "hang_tuan":
        target_wd = lich["thu_quet"][0] if lich["thu_quet"] else 0
        if today.weekday() >= target_wd and state.get("quet_tuan") != week:
            should_quet = True
    elif ts == "cac_thu":
        if today.weekday() in lich["thu_quet"] and state.get("quet_ngay") != str(today):
            should_quet = True
    elif ts == "hang_thang":
        if today.day >= lich["ngay_quet_thang"] and state.get("quet_thang") != today.strftime("%Y-%m"):
            should_quet = True

    if should_quet:
        jobs.append("quet")
    if lich["kiem_index_url_moi"]:
        jobs.append("url_moi")
    if lich["dong_bo_google"]:
        jobs.append("dong_bo")

    # Việc hằng tuần (tính theo từng hạng mục được bật để chạy bù nếu đầu tuần tắt máy)
    w_done = (state.get("tuan") == week)
    if lich["phan_tich_google_tuan"] and not (w_done or state.get("google_tuan") == week):
        jobs.append("google")
    if lich["kiem_index_tuan"] and not (w_done or state.get("index_tuan") == week):
        jobs.append("index")
    if lich["do_cwv_tuan"] and not (w_done or state.get("cwv_tuan") == week):
        jobs.append("cwv")

    if lich["bao_cao_thang"] and today.day >= lich["ngay_bao_cao_thang"] and state.get("thang") != _prev_month(today):
        jobs.append("thang")
    if lich["do_cwv_thang"] and state.get("cwv_thang") != today.strftime("%Y-%m"):
        jobs = [j for j in jobs if j != "cwv"] + ["cwv_all"]
    return jobs


def _retry_busy(fn, log, wait_min=30):
    """Người dùng đang bấm quét / đo trong giao diện → chờ, thử lại mỗi 2 phút (tối đa 30 phút)."""
    deadline = time.time() + wait_min * 60
    while True:
        try:
            return fn()
        except BusyError as e:
            if time.time() > deadline:
                raise
            log(f"  {e} – thử lại sau 2 phút")
            time.sleep(120)


def run(jobs=None, today=None, log=print, cfg=None):
    """Chạy các việc đến hạn. Trả về bản ghi kết quả (đã ghi vào tu-dong.jsonl)."""
    today = today or date.today()
    cfg = cfg if isinstance(cfg, dict) else load_config()
    lich = get_lich_config(cfg)
    state = _load_state()
    started = datetime.now().isoformat(timespec="seconds")
    if jobs is None and lich["che_do"] == "tat":
        log("Dự án đang đặt chế độ Thủ công 100% (tắt lịch tự động) → bỏ qua.")
        return {"bat_dau": started, "ket_thuc": started, "viec": [], "bo_qua": True}

    from .google_api import GoogleError

    jobs = list(jobs) if jobs is not None else due_jobs(today, state, cfg=cfg)
    results = []
    week = "%d-W%02d" % today.isocalendar()[:2]
    weekly_ok = True
    synced_in_run = False
    gsc_perm_error = None
    early_bc_job = "dong_bo" if "dong_bo" in jobs else ("quet" if "quet" in jobs else None)
    early_bc_ran = False
    post_early_jobs = False
    done_bc = []
    for job in jobs:
        log(f"▶ {TEN.get(job, job)}")
        t0 = time.time()
        rec = {"viec": job, "ten": TEN.get(job, job)}
        try:
            if job in ("url_moi", "dong_bo", "google", "thang", "index") and gsc_perm_error:
                raise GoogleError(gsc_perm_error)
            if job == "quet":
                pv_quet = lich.get("pham_vi_quet", "day_du") if lich["che_do"] == "tuy_chinh" else "day_du"
                if pv_quet == "trang_chinh":
                    run_id, run_data, issues = _retry_busy(lambda: scan("live", "nhanh", nguon="tu_dong"), log)
                elif pv_quet == "nhanh_cau_truc":
                    run_id, run_data, issues = _retry_busy(
                        lambda: scan("live", "full", nguon="tu_dong", tuy_chon={"kiem_tra_anh": False, "kiem_tra_link_ngoai": False}),
                        log,
                    )
                else:
                    run_id, run_data, issues = _retry_busy(lambda: scan("live", "full", nguon="tu_dong"), log)
                from . import van_de as vd
                prev, res = compare_with_previous(run_id)
                serious = [c for c in (res[0] if res else []) if c["muc_do"] == "nghiem_trong"]
                issues_loc = vd.loc(issues)
                moi_loc = vd.loc(res[1]) if res else []
                rec.update(ma=f"quét #{run_id}", loi=sum(i["muc_do"] == "loi" for i in issues_loc),
                           canh_bao=sum(i["muc_do"] == "canh_bao" for i in issues_loc),
                           nghiem_trong=len(serious), moi=len(moi_loc))
                rec["tom_tat"] = (f"{len(run_data['pages'])} URL · 🔴 {rec['loi']} lỗi · 🟡 {rec['canh_bao']} cảnh báo · "
                                  f"{len(serious)} thay đổi nghiêm trọng · {rec['moi']} vấn đề mới so với #{prev}")
                rec["chi_tiet"] = [f"{i['url']} – {i['mo_ta']}" for i in issues_loc if i["muc_do"] == "loi"][:20] + \
                                  [f"{c['url']} – {c['loai']}" for c in serious][:20]
                if rec["loi"] or serious:
                    from .excel import export_run
                    rec["excel"] = str(export_run(store.get_run(run_id), res[0] if res else None,
                                                  f"lần quét #{prev}" if prev else ""))
                # Tự động phát hiện trang index được mới chưa có trong bảng CWV để đo bổ sung ngay sau khi quét
                if (lich.get("do_cwv_tuan", True) or lich.get("do_cwv_thang", True)) and "cwv_all" not in jobs and "cwv_moi" not in jobs:
                    from .core import cwv_missing_pages
                    if cwv_missing_pages("live"):
                        jobs.append("cwv_moi")
            elif job in ("google", "thang"):
                from .excel import export_google
                month = _prev_month(today) if job == "thang" else None
                data, an = google_search(month=month, do_sync=not synced_in_run)
                synced_in_run = True
                idx = store.list_google_runs("index", limit=1)
                irun = store.get_google_run(idx[0]["id"]) if idx else None
                from .google_data import index_issues
                ii = index_issues(irun["data"], cfg) if irun else []
                c = an["tong"]["cur"]
                rec.update(ma=f"google {data['ky'][0]}→{data['ky'][1]}", loi=sum(i["muc_do"] == "loi" for i in an["issues"]),
                           canh_bao=sum(i["muc_do"] == "canh_bao" for i in an["issues"]),
                           tom_tat=f"{data['ky'][0]} → {data['ky'][1]}: {c['clicks']} nhấp · {c['impressions']} hiển thị · "
                                   f"vị trí {c['position']:.1f} · {len(an['issues'])} việc cần làm",
                           chi_tiet=[f"{i['url']} – {i['mo_ta']}" for i in an["issues"] if i["muc_do"] != "thong_tin"][:20],
                           excel=str(export_google(data, an, irun["data"] if irun else None, ii)))
                if job == "thang":            # kiểm toán & số liệu GEO tháng trước (độc lập)
                    from . import geo
                    gm_data = geo.month_metrics(cfg, month)
                    gfile = geo.save(gm_data)
                    geo_loi = sum(1 for v in gm_data.get("viec_can_lam", []) if v.get("muc_do") == "loi")
                    geo_cb = sum(1 for v in gm_data.get("viec_can_lam", []) if v.get("muc_do") == "canh_bao")
                    rec["loi"] += geo_loi
                    rec["canh_bao"] += geo_cb
                    rec["tom_tat"] += (f" · GEO {gm_data['metrics'].get('geoScore', '–')}/100đ "
                                       f"({len(gm_data.get('viec_can_lam', []))} việc tối ưu, lưu {gfile.name})")
                    for v in gm_data.get("viec_can_lam", [])[:5]:
                        if v.get("muc_do") in ("loi", "canh_bao") and len(rec["chi_tiet"]) < 25:
                            rec["chi_tiet"].append(f"[GEO] {v['url']} – {v['van_de']}")
            elif job == "url_moi":
                from . import url_moi
                from .core import latest_full_crawl
                lrun = latest_full_crawl("live")
                new = url_moi.detect(lrun, today) if lrun else []
                n, newly, late = url_moi.check_due(today)
                rec.update(ma="url mới", loi=0, canh_bao=len(late),
                           tom_tat=(f"{len(new)} URL mới trong sitemap · kiểm tra {n} URL · {newly} vừa được index"
                                    + (f" · {len(late)} quá 14 ngày chưa index" if late else "")),
                           chi_tiet=[f"{p} – URL mới" for p in new][:20] +
                                    [f"{p} – quá 14 ngày chưa index, nên yêu cầu lập chỉ mục trong Search Console" for p in late][:20])
            elif job == "dong_bo":
                from .google_sync import sync
                res = sync(cfg)
                synced_in_run = True
                gsc_rows = sum(v[2] for k, v in res.items() if isinstance(v, tuple) and k.startswith("gsc"))
                ga4_rows = sum(v[2] for k, v in res.items() if isinstance(v, tuple) and k.startswith("ga4"))
                gsc_rng = next((f"{str(v[0])[8:10]}/{str(v[0])[5:7]} → {str(v[1])[8:10]}/{str(v[1])[5:7]}"
                                for k, v in res.items() if isinstance(v, tuple) and k.startswith("gsc")), "")
                ga4_rng = next((f"{str(v[0])[8:10]}/{str(v[0])[5:7]} → {str(v[1])[8:10]}/{str(v[1])[5:7]}"
                                for k, v in res.items() if isinstance(v, tuple) and k.startswith("ga4")), "")
                parts_db = []
                if gsc_rng:
                    parts_db.append(f"Search Console ({gsc_rng}): {gsc_rows:,} dòng")
                if ga4_rng:
                    parts_db.append(f"GA4 ({ga4_rng}): {ga4_rows:,} dòng")
                if "ga4_loi" in res:
                    parts_db.append(f"GA4 lỗi: {res['ga4_loi']}")
                rec.update(ma="đồng bộ", loi=0, canh_bao=0,
                           tom_tat=" · ".join(parts_db) or "Đã kiểm tra đồng bộ Google")
            elif job == "index":
                run_id, irun, ii = google_index()
                ok = sum(1 for r in irun["results"] if r.get("verdict") == "PASS")
                rec.update(ma=f"index #{run_id}", loi=sum(i["muc_do"] == "loi" for i in ii),
                           canh_bao=sum(i["muc_do"] == "canh_bao" for i in ii),
                           tom_tat=f"{ok}/{len(irun['results'])} URL đã index (gồm cả trang cố ý noindex)",
                           chi_tiet=[f"{i['url']} – {i['mo_ta']}" for i in ii if i["muc_do"] != "thong_tin"][:20])
            elif job == "cwv":
                from .cwv import worst_rating
                from .excel import export_cwv
                run_id, crun, ci = _retry_busy(lambda: measure_cwv("live", nguon="tu_dong"), log)
                ok = [r for r in crun["results"] if "loi" not in r]
                kem = [r for r in ok if worst_rating(r) == "kem"]
                rec.update(ma=f"cwv #{run_id}", loi=sum(i["muc_do"] == "loi" for i in ci),
                           canh_bao=sum(i["muc_do"] == "canh_bao" for i in ci),
                           tom_tat=f"{len(ok)} lượt đo · điểm thấp nhất {min((r['score'] for r in ok), default='–')} · "
                                   f"{len(kem)} trang Kém",
                           chi_tiet=[f"{i['url']} – {i['mo_ta']}" for i in ci if i["muc_do"] == "loi"][:20],
                           excel=str(export_cwv(crun, ci)))
            elif job == "cwv_moi":
                from .core import cwv_missing_pages
                from .cwv import worst_rating
                pages = cwv_missing_pages("live")
                if not pages:
                    rec.update(ma="cwv mới", loi=0, canh_bao=0, tom_tat="Tất cả trang index được đã có số đo tốc độ")
                else:
                    run_id, crun, ci = _retry_busy(lambda: measure_cwv("live", pages=pages, nguon="tu_dong"), log)
                    ok = [r for r in crun["results"] if "loi" not in r]
                    rec.update(ma=f"cwv #{run_id}", loi=sum(i["muc_do"] == "loi" for i in ci),
                               canh_bao=sum(i["muc_do"] == "canh_bao" for i in ci),
                               tom_tat=f"{len(pages)} trang mới · {len(ok)} lượt đo · điểm thấp nhất "
                                       f"{min((r['score'] for r in ok), default='–')} · "
                                       f"{sum(worst_rating(r) == 'kem' for r in ok)} lượt Kém",
                               chi_tiet=[f"{i['url']} – {i['mo_ta']}" for i in ci if i["muc_do"] == "loi"][:20])
            elif job == "cwv_all":
                from .core import cwv_all_pages
                from .cwv import worst_rating
                pages = cwv_all_pages("live")
                run_id, crun, ci = _retry_busy(lambda: measure_cwv("live", pages=pages, nguon="tu_dong"), log)
                ok = [r for r in crun["results"] if "loi" not in r]
                rec.update(ma=f"cwv #{run_id}", loi=sum(i["muc_do"] == "loi" for i in ci),
                           canh_bao=sum(i["muc_do"] == "canh_bao" for i in ci),
                           tom_tat=f"{len(pages)} trang · {len(ok)} lượt đo · điểm thấp nhất "
                                   f"{min((r['score'] for r in ok), default='–')} · "
                                   f"{sum(worst_rating(r) == 'kem' for r in ok)} lượt Kém",
                           chi_tiet=[f"{i['url']} – {i['mo_ta']}" for i in ci if i["muc_do"] == "loi"][:20])
            rec["ket_qua"] = "ok"
        except Exception as e:  # noqa: BLE001 – một việc lỗi không chặn việc khác
            rec.update(ket_qua="loi", loi_chay=f"{type(e).__name__}: {e}"[:500])
            if isinstance(e, GoogleError):
                msg_ge = str(e)
                if any(k in msg_ge for k in ("Search Console chưa cấp quyền", "Chưa kết nối Google", "Search Console API chưa được bật")):
                    gsc_perm_error = msg_ge
            else:
                log(traceback.format_exc())
            if job in ("google", "index", "cwv"):
                weekly_ok = False
        rec["giay"] = round(time.time() - t0)
        log(f"  {'✓' if rec['ket_qua'] == 'ok' else '✗'} {rec.get('tom_tat') or rec.get('loi_chay')}")
        results.append(rec)
        # cập nhật trạng thái ngay sau mỗi việc (lỡ bị tắt ngang thì phần đã xong không chạy lại)
        if job == "quet" and rec["ket_qua"] == "ok":
            state["quet_ngay"] = str(today)
            state["quet_tuan"] = week
            state["quet_thang"] = today.strftime("%Y-%m")
        if job == "google" and rec["ket_qua"] == "ok":
            state["google_tuan"] = week
        if job == "index" and rec["ket_qua"] == "ok":
            state["index_tuan"] = week
        if job in ("cwv", "cwv_all") and rec["ket_qua"] == "ok":
            state["cwv_tuan"] = week
        if job == "thang" and rec["ket_qua"] == "ok":
            state["thang"] = _prev_month(today)
        if job == "cwv_all" and rec["ket_qua"] == "ok":
            state["cwv_thang"] = today.strftime("%Y-%m")
        if job in ("cwv", "cwv_all", "google", "index") and weekly_ok:
            if lich["che_do"] == "mac_dinh":
                if (state.get("google_tuan") == week and state.get("index_tuan") == week
                        and state.get("cwv_tuan") == week):
                    state["tuan"] = week
            else:
                w_req = []
                if lich["phan_tich_google_tuan"]:
                    w_req.append(state.get("google_tuan") == week)
                if lich["kiem_index_tuan"]:
                    w_req.append(state.get("index_tuan") == week)
                if lich["do_cwv_tuan"]:
                    w_req.append(state.get("cwv_tuan") == week)
                if w_req and all(w_req):
                    state["tuan"] = week
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        # Tạo sớm báo cáo ngày / tuần / tháng ngay sau khi Quét + Đồng bộ Google xong (~15–20 phút đầu),
        # để không phải chờ bước đo tốc độ CWV kéo dài và không mất báo cáo nếu tiến trình bị ngắt giữa chừng.
        if early_bc_ran:
            post_early_jobs = True
        elif job == early_bc_job:
            try:
                from . import bao_cao
                done_bc = bao_cao.cap_nhat(today, log=log, cfg=cfg, tu_dong_chay=True) or []
                early_bc_ran = True
            except Exception as e:  # noqa: BLE001
                log(f"Tạo báo cáo sớm lỗi: {e}")
    # Cập nhật lại báo cáo ở cuối lượt chạy nếu có thêm kết quả Index / CWV / GEO mới; làm TRƯỚC khi dọn bản quét
    if not early_bc_ran or post_early_jobs:
        try:
            from . import bao_cao
            done_bc = (bao_cao.cap_nhat(today, log=log, cfg=cfg, tu_dong_chay=True) or []) or done_bc
        except Exception as e:  # noqa: BLE001
            log(f"Tạo báo cáo lỗi: {e}")
    if not results and done_bc:
        results.append({
            "viec": "bao_cao",
            "ten": TEN["bao_cao"],
            "ma": "báo cáo",
            "ket_qua": "ok",
            "loi": 0,
            "canh_bao": 0,
            "tom_tat": ", ".join(done_bc),
            "giay": 0,
        })
    # dọn bản quét cũ + thu gọn mã nguồn thô (> giu_ma_nguon_ngay, mặc định 10 ngày) + nén VACUUM định kỳ
    try:
        luu_tru_cfg = cfg.get("luu_tru") or {}
        old = store.prune_plan(luu_tru_cfg, today=today)
        if old:
            store.delete_runs([r["id"] for r in old])
            log(f"Đã dọn {len(old)} bản quét cũ theo quy tắc lưu trữ")
        n_src_clean = store.prune_page_sources(luu_tru_cfg, today=today)
        if n_src_clean:
            keep_src_d = int(luu_tru_cfg.get("giu_ma_nguon_ngay", 10) or 10)
            log(f"Đã dọn mã HTML/văn bản thô của {n_src_clean} bản quét cũ (> {keep_src_d} ngày)")
        st_db = store.db_storage_stats(luu_tru_cfg, today=today)
        if state.get("vacuum_tuan") != week or st_db.get("freelist_mb", 0) >= 8.0:
            b_mb, a_mb = store.vacuum_db()
            state["vacuum_tuan"] = week
            STATE.parent.mkdir(parents=True, exist_ok=True)
            STATE.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
            if b_mb - a_mb >= 0.5:
                log(f"Đã nén thu gọn cơ sở dữ liệu: {b_mb:.1f} MB → {a_mb:.1f} MB (giảm {b_mb - a_mb:.1f} MB)")
    except Exception as e:  # noqa: BLE001
        log(f"Dọn bản quét cũ / thu gọn DB lỗi: {e}")
    entry = {"bat_dau": started, "ket_thuc": datetime.now().isoformat(timespec="seconds"), "viec": results}
    if results:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        if lich.get("gui_thong_bao", True):
            try:
                from . import thong_bao
                thong_bao.gui_sau_tu_dong(entry, cfg=cfg, log=log)
            except Exception as e:  # noqa: BLE001
                log(f"Gửi thông báo tự động lỗi: {e}")
    return entry


def dong_bo_tom_tat_quet_hom_nay(run_id=None):
    """Khi người dùng quét lại (toàn site, bổ sung hoặc quét lại các URL vừa sửa) trong cùng ngày với lần chạy tự động
    gần nhất, cập nhật lại dòng tóm tắt 'Quét website' trong du-lieu/tu-dong.jsonl để khung Lịch tự động phản ánh
    đúng tình trạng mới nhất sau khi đã sửa lỗi."""
    if not LOG.exists():
        return False
    try:
        from . import van_de as vd
        lines = LOG.read_text(encoding="utf-8").splitlines()
        if not lines:
            return False
        last_entry = json.loads(lines[-1])
        entry_day = (last_entry.get("bat_dau") or "")[:10]
        full_runs = [r for r in store.list_runs("live", limit=20) if r["mode"] == "full"]
        if not full_runs:
            return False
        cur_meta = next((r for r in full_runs if r["id"] == run_id), full_runs[0])
        if cur_meta["started"][:10] != entry_day and str(date.today()) != entry_day:
            return False
        q_viec = next((v for v in (last_entry.get("viec") or []) if v.get("viec") == "quet"), None)
        if not q_viec:
            return False
        run_obj = store.get_run(cur_meta["id"])
        if not run_obj:
            return False
        issues_loc = vd.loc(run_obj["issues"])
        prev, res = compare_with_previous(cur_meta["id"])
        serious = [c for c in (res[0] if res else []) if c["muc_do"] == "nghiem_trong"]
        moi_loc = vd.loc(res[1]) if res else []
        n_loi = sum(i["muc_do"] == "loi" for i in issues_loc)
        n_cb = sum(i["muc_do"] == "canh_bao" for i in issues_loc)
        q_viec.update(
            ma=f"quét #{cur_meta['id']}",
            loi=n_loi,
            canh_bao=n_cb,
            nghiem_trong=len(serious),
            moi=len(moi_loc),
            tom_tat=(f"{len(run_obj['pages'])} URL · 🔴 {n_loi} lỗi · 🟡 {n_cb} cảnh báo · "
                     f"{len(serious)} thay đổi nghiêm trọng · {len(moi_loc)} vấn đề mới"
                     + (f" so với #{prev}" if prev else "")),
            chi_tiet=([f"{i['url']} – {i['mo_ta']}" for i in issues_loc if i["muc_do"] == "loi"][:20]
                      + [f"{c['url']} – {c['loai']}" for c in serious][:20]),
        )
        lines[-1] = json.dumps(last_entry, ensure_ascii=False)
        LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return True
    except Exception:  # noqa: BLE001
        return False


def history(limit=30):
    """Các lần chạy tự động gần nhất, mới → cũ."""
    if not LOG.exists():
        return []
    lines = LOG.read_text(encoding="utf-8").splitlines()[-limit:]
    out = []
    for line in reversed(lines):
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def task_status():
    """Trạng thái lịch trong Windows Task Scheduler → dict hoặc None nếu chưa cài."""
    import subprocess
    ps = (f"$t = Get-ScheduledTask -TaskName '{TASK_NAME}' -ErrorAction SilentlyContinue; if ($t) {{ "
          "$i = $t | Get-ScheduledTaskInfo; [pscustomobject]@{ trang_thai = [string]$t.State; "
          "lan_truoc = if ($i.LastRunTime.Year -gt 2000) { $i.LastRunTime.ToString('s') } else { '' }; "
          "ma_ket_qua = $i.LastTaskResult; lan_sau = if ($i.NextRunTime) { $i.NextRunTime.ToString('s') } else { '' } "
          "} | ConvertTo-Json -Compress }")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True,
                             timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        text = out.stdout.decode("utf-8", "replace").strip()
        return json.loads(text) if text else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def _detect_task_name() -> str:
    try:
        import re
        ps1 = (ROOT / "lich-tu-dong.ps1").read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"\$name\s*=\s*['\"]([^'\"]+)['\"]", ps1)
        if m and m.group(1).strip():
            return m.group(1).strip()
    except OSError:
        pass
    return "SEO Tool - tu dong"


TASK_NAME = _detect_task_name()
