"""Chạy tự động theo lịch (Windows Task Scheduler gọi `seo.py tu-dong` mỗi sáng).

Mỗi lần chạy:
  - hằng ngày : quét toàn site (so lần trước) + kiểm tra index URL mới trong sitemap (seo/url_moi.py)
  - mỗi tuần  : lần chạy đầu tiên của tuần → thêm Search Console 28 ngày + kiểm tra index + đo tốc độ
  - mỗi tháng : từ ngày 3, nếu chưa có báo cáo tháng trước → báo cáo tháng (Excel)
                lần chạy đầu tiên của tháng → đo tốc độ TOÀN BỘ trang index được (~30–60 phút, chạy ẩn)
Việc tuần / tháng tính theo lần chạy THÀNH CÔNG gần nhất (lưu trong du-lieu/tu-dong.json), nên máy tắt hôm thứ Hai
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
TEN = {"dong_bo": "Lấy số liệu Search Console + GA4", "quet": "Quét website", "url_moi": "Index URL mới (Google)",
       "google": "Phân tích Search Console + GA4 (28 ngày)", "index": "Kiểm tra index mọi URL (Google)",
       "cwv": "Đo tốc độ trang chính (PageSpeed)", "cwv_moi": "Đo tốc độ trang mới phát hiện (PageSpeed)",
       "cwv_all": "Đo tốc độ toàn bộ trang (PageSpeed)", "thang": "Báo cáo tháng (Excel)"}


def _load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _prev_month(today):
    first = today.replace(day=1)
    return (first - timedelta(days=1)).strftime("%Y-%m")


def due_jobs(today=None, state=None):
    """Việc cần chạy hôm nay → list tên việc."""
    today = today or date.today()
    state = _load_state() if state is None else state
    jobs = ["quet", "url_moi", "dong_bo"]
    week = "%d-W%02d" % today.isocalendar()[:2]
    if state.get("tuan") != week:
        jobs += ["google", "index", "cwv"]
    if today.day >= 3 and state.get("thang") != _prev_month(today):
        jobs.append("thang")
    if (load_config().get("cwv") or {}).get("do_toan_bo_hang_thang", True) and             state.get("cwv_thang") != today.strftime("%Y-%m"):
        jobs = [j for j in jobs if j != "cwv"] + ["cwv_all"]     # đo toàn bộ đã gồm trang chính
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


def run(jobs=None, today=None, log=print):
    """Chạy các việc đến hạn. Trả về bản ghi kết quả (đã ghi vào tu-dong.jsonl)."""
    today = today or date.today()
    state = _load_state()
    jobs = jobs or due_jobs(today, state)
    started = datetime.now().isoformat(timespec="seconds")
    results = []
    cfg = load_config()
    week = "%d-W%02d" % today.isocalendar()[:2]
    weekly_ok = True
    for job in jobs:
        log(f"▶ {TEN[job]}")
        t0 = time.time()
        rec = {"viec": job, "ten": TEN[job]}
        try:
            if job == "quet":
                run_id, run, issues = _retry_busy(lambda: scan("live", "full", nguon="tu_dong"), log)
                prev, res = compare_with_previous(run_id)
                serious = [c for c in (res[0] if res else []) if c["muc_do"] == "nghiem_trong"]
                rec.update(ma=f"quét #{run_id}", loi=sum(i["muc_do"] == "loi" for i in issues),
                           canh_bao=sum(i["muc_do"] == "canh_bao" for i in issues),
                           nghiem_trong=len(serious), moi=len(res[1]) if res else 0)
                rec["tom_tat"] = (f"{len(run['pages'])} URL · 🔴 {rec['loi']} lỗi · 🟡 {rec['canh_bao']} · "
                                  f"{len(serious)} thay đổi nghiêm trọng · {rec['moi']} vấn đề mới so với #{prev}")
                rec["chi_tiet"] = [f"{i['url']} – {i['mo_ta']}" for i in issues if i["muc_do"] == "loi"][:20] + \
                                  [f"{c['url']} – {c['loai']}" for c in serious][:20]
                if rec["loi"] or serious:
                    from .excel import export_run
                    rec["excel"] = str(export_run(store.get_run(run_id), res[0] if res else None,
                                                  f"lần quét #{prev}" if prev else ""))
                # Tự động phát hiện trang index được mới chưa có trong bảng CWV để đo bổ sung ngay sau khi quét
                if "cwv_all" not in jobs and "cwv_moi" not in jobs:
                    from .core import cwv_missing_pages
                    if cwv_missing_pages("live"):
                        jobs.append("cwv_moi")
            elif job in ("google", "thang"):
                from .excel import export_google
                month = _prev_month(today) if job == "thang" else None
                data, an = google_search(month=month)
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
                rec.update(ma="đồng bộ", loi=0, canh_bao=0,
                           tom_tat=" · ".join(f"{k.upper()} {v[0]} → {v[1]} ({v[2]} dòng)" for k, v in res.items()
                                              if isinstance(v, tuple)) + (f" · GA4 lỗi: {res['ga4_loi']}" if "ga4_loi" in res else ""))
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
                run_id, crun, ci = _retry_busy(lambda: measure_cwv("live"), log)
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
                    run_id, crun, ci = _retry_busy(lambda: measure_cwv("live", pages=pages), log)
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
                run_id, crun, ci = _retry_busy(lambda: measure_cwv("live", pages=pages), log)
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
            log(traceback.format_exc())
            if job in ("google", "index", "cwv"):
                weekly_ok = False
        rec["giay"] = round(time.time() - t0)
        log(f"  {'✓' if rec['ket_qua'] == 'ok' else '✗'} {rec.get('tom_tat') or rec.get('loi_chay')}")
        results.append(rec)
        # cập nhật trạng thái ngay sau mỗi việc (lỡ bị tắt ngang thì phần đã xong không chạy lại)
        if job == "thang" and rec["ket_qua"] == "ok":
            state["thang"] = _prev_month(today)
        if job == "cwv_all" and rec["ket_qua"] == "ok":
            state["cwv_thang"] = today.strftime("%Y-%m")
        if job in ("cwv", "cwv_all") and weekly_ok and {"google", "index"} <= set(jobs):
            state["tuan"] = week
        STATE.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    # báo cáo ngày / tuần / tháng (ảnh chụp cố định – mục 📑 Báo cáo); làm TRƯỚC khi dọn bản quét để giữ bản cần dùng
    try:
        from . import bao_cao
        bao_cao.cap_nhat(today, log=log)
    except Exception as e:  # noqa: BLE001
        log(f"Tạo báo cáo lỗi: {e}")
    # dọn bản quét cũ theo quy tắc trong cau-hinh.yaml (mục luu_tru)
    try:
        old = store.prune_plan(cfg.get("luu_tru"))
        if old:
            store.delete_runs([r["id"] for r in old])
            log(f"Đã dọn {len(old)} bản quét cũ theo quy tắc lưu trữ")
    except Exception as e:  # noqa: BLE001
        log(f"Dọn bản quét cũ lỗi: {e}")
    entry = {"bat_dau": started, "ket_thuc": datetime.now().isoformat(timespec="seconds"), "viec": results}
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    try:
        from . import thong_bao
        thong_bao.gui_sau_tu_dong(entry, cfg=cfg, log=log)
    except Exception as e:  # noqa: BLE001
        log(f"Gửi thông báo tự động lỗi: {e}")
    return entry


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
