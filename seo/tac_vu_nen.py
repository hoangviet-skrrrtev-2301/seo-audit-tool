"""Chạy ngầm các tác vụ nặng (Quét website, Đo CWV, Đồng bộ Google, Kiểm tra Index) bằng tiến trình con độc lập.

Ưu điểm thiết kế:
- Cô lập hoàn toàn theo từng dự án (truyền cứng `SEO_DATA_DIR`, `SEO_CONFIG`, `SEO_REPORTS_DIR` qua biến môi trường):
  người dùng chuyển tab, chuyển mục menu hoặc thậm chí chuyển sang dự án khác trên giao diện cũng KHÔNG làm ngắt
  hay ghi nhầm cơ sở dữ liệu.
- Không chặn GIL của tiến trình Streamlit chính → giao diện vẫn phản hồi mượt kể cả trên máy yếu.
- Tự kiểm tra PID còn sống, tránh kẹt trạng thái treo; hỗ trợ nút Dừng tác vụ sạch sẽ.
"""
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

from . import config, core

STATE_FILENAME = "tac-vu-nen.json"
JOB_FILENAME = "tac-vu-nen-job.json"


def _state_path() -> Path:
    return config.DATA_DIR / STATE_FILENAME


def _job_path() -> Path:
    return config.DATA_DIR / JOB_FILENAME


def _write_state(data: dict, path: Path = None) -> None:
    p = path or _state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp")
    last_err = None
    try:
        tmp.write_text(payload, encoding="utf-8")
        for attempt in range(8):
            try:
                os.replace(tmp, p)
                return
            except (PermissionError, OSError) as e:
                last_err = e
                time.sleep(0.03 * (attempt + 1))
        if last_err:
            raise last_err
    finally:
        if tmp.exists():
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


def _pid_alive(pid) -> bool:
    try:
        pid_i = int(pid)
    except (TypeError, ValueError):
        return False
    if pid_i <= 0:
        return False
    return core._pid_alive(pid_i)


def doc_trang_thai() -> dict | None:
    """Đọc trạng thái tác vụ nền hiện tại của dự án đang mở (tự phát hiện nếu tiến trình con bị tắt ngang)."""
    p = _state_path()
    if not p.exists():
        return None
    try:
        st = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    trang_thai = st.get("trang_thai")
    if trang_thai == "starting":
        try:
            age = (datetime.now() - datetime.fromisoformat(st.get("bat_dau") or "")).total_seconds()
        except Exception:
            age = 999
        if age > 15:
            st["trang_thai"] = "error"
            st["ket_thuc"] = datetime.now().isoformat(timespec="seconds")
            st["loi"] = st.get("loi") or "Không khởi động được tiến trình chạy ngầm."
            try:
                _write_state(st, p)
            except Exception:
                pass
    elif trang_thai == "running" and not _pid_alive(st.get("pid")):
        st["trang_thai"] = "error"
        st["ket_thuc"] = datetime.now().isoformat(timespec="seconds")
        st["loi"] = st.get("loi") or "Tác vụ chạy ngầm đã bị ngắt trước khi hoàn tất."
        try:
            _write_state(st, p)
        except Exception:
            pass
    return st


def dang_chay() -> bool:
    st = doc_trang_thai()
    return bool(st and st.get("trang_thai") in ("starting", "running"))


def xoa_trang_thai() -> None:
    """Ẩn thẻ thông báo khi tác vụ đã xong / lỗi / đã dừng."""
    st = doc_trang_thai()
    if st and st.get("trang_thai") in ("starting", "running"):
        return
    p = _state_path()
    try:
        p.unlink(missing_ok=True)
    except OSError:
        pass


def dung_tac_vu() -> tuple[bool, str]:
    """Dừng tiến trình chạy ngầm hiện tại (nếu đang chạy) và giải phóng khoá an toàn."""
    st = doc_trang_thai()
    if not st or st.get("trang_thai") != "running":
        return False, "Không có tác vụ nào đang chạy ngầm."
    pid = st.get("pid")
    if pid and _pid_alive(pid):
        try:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    capture_output=True,
                    timeout=10,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            else:
                os.kill(int(pid), 15)
        except Exception as e:
            return False, f"Không thể dừng tiến trình #{pid}: {e}"
    st["trang_thai"] = "cancelled"
    st["ket_thuc"] = datetime.now().isoformat(timespec="seconds")
    st["thong_bao"] = "Đã dừng theo yêu cầu người dùng."
    _write_state(st)
    # Dọn khoá lock nếu tiến trình con vừa dừng chưa kịp nhả
    lock_p = config.DATA_DIR / "dang-chay.lock"
    try:
        if lock_p.exists():
            info = json.loads(lock_p.read_text(encoding="utf-8"))
            if int(info.get("pid") or 0) == int(pid or -1):
                lock_p.unlink(missing_ok=True)
    except Exception:
        pass
    return True, "Đã dừng tác vụ chạy ngầm."


def bat_dau(loai: str, ten: str, params: dict, du_an_ten: str = "") -> tuple[bool, str]:
    """Khởi chạy 1 tác vụ nặng trong tiến trình con riêng biệt.
    Trả về `(ok: bool, thong_bao: str)`."""
    cur = doc_trang_thai()
    if cur and cur.get("trang_thai") in ("starting", "running"):
        return False, f"Đang có tác vụ '{cur.get('ten')}' chạy ngầm (bắt đầu lúc {cur.get('bat_dau', '')[11:19]}). Vui lòng đợi xong hoặc bấm Dừng."

    lock_p = config.DATA_DIR / "dang-chay.lock"
    if lock_p.exists():
        try:
            linfo = json.loads(lock_p.read_text(encoding="utf-8"))
        except Exception:
            linfo = {}
        if linfo.get("pid") and _pid_alive(linfo["pid"]):
            return False, f"Đang có tiến trình khác sử dụng dữ liệu ({core.TEN_VIEC.get(linfo.get('kind'), 'đang chạy')}). Vui lòng thử lại sau."
        try:
            lock_p.unlink(missing_ok=True)
        except OSError:
            pass

    job_id = uuid.uuid4().hex[:8]
    now = datetime.now().isoformat(timespec="seconds")
    job_payload = {
        "id": job_id,
        "loai": loai,
        "ten": ten,
        "du_an_ten": du_an_ten,
        "params": params or {},
    }
    jp = _job_path()
    jp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(job_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    init_state = {
        "id": job_id,
        "loai": loai,
        "ten": ten,
        "du_an_ten": du_an_ten,
        "pid": 0,
        "trang_thai": "starting",
        "bat_dau": now,
        "ket_thuc": "",
        "buoc": 0,
        "tong": 1,
        "thong_bao": "Đang khởi động tiến trình chạy ngầm…",
        "ket_qua": "",
        "loi": "",
    }
    _write_state(init_state)

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["SEO_DATA_DIR"] = str(config.DATA_DIR.resolve())
    env["SEO_CONFIG"] = str(config.CONFIG_PATH.resolve())
    env["SEO_REPORTS_DIR"] = str(config.REPORT_DIR.resolve())

    kwargs = {
        "cwd": str(config.ROOT.resolve()),
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0)
            | getattr(subprocess, "DETACHED_PROCESS", 0)
        )

    try:
        proc = subprocess.Popen(
            [sys.executable, "-m", "seo.tac_vu_nen", str(jp.resolve())],
            **kwargs,
        )
        init_state["pid"] = proc.pid
        init_state["trang_thai"] = "running"
        _write_state(init_state)
        return True, f"Đã bắt đầu chạy ngầm: {ten}. Bạn có thể chuyển sang trang khác làm việc bình thường."
    except Exception as e:
        init_state["trang_thai"] = "error"
        init_state["ket_thuc"] = datetime.now().isoformat(timespec="seconds")
        init_state["loi"] = f"Không thể khởi chạy tiến trình nền: {e}"
        _write_state(init_state)
        return False, init_state["loi"]


def _run_worker(job_file: str) -> int:
    """Hàm thực thi bên trong tiến trình con độc lập."""
    jp = Path(job_file)
    job = json.loads(jp.read_text(encoding="utf-8"))
    state_p = _state_path()

    st = {
        "id": job["id"],
        "loai": job["loai"],
        "ten": job["ten"],
        "du_an_ten": job.get("du_an_ten") or "",
        "pid": os.getpid(),
        "trang_thai": "running",
        "bat_dau": datetime.now().isoformat(timespec="seconds"),
        "ket_thuc": "",
        "buoc": 0,
        "tong": 1,
        "thong_bao": "Đang bắt đầu…",
        "ket_qua": "",
        "loi": "",
    }
    _write_state(st, state_p)

    def _prog(done, total, msg=""):
        st["buoc"] = int(done or 0)
        st["tong"] = max(1, int(total or 1))
        if msg:
            st["thong_bao"] = str(msg)[:180]
        try:
            _write_state(st, state_p)
        except OSError:
            pass

    params = job.get("params") or {}
    loai = job["loai"]
    try:
        cfg = config.load_config()
        if loai == "quet":
            site_k = params.get("site", "live")
            mode_k = params.get("mode", "full")
            save_k = bool(params.get("save", True))
            run_id, run_data, issues = core.scan(
                site=site_k,
                mode=mode_k,
                urls=params.get("urls"),
                save=save_k,
                progress=_prog,
                ghi_chu=params.get("ghi_chu", ""),
                tuy_chon=params.get("tuy_chon"),
            )
            if mode_k == "full" and save_k and run_id:
                core.dong_bo_bao_cao_sau_quet(site_k, run_id)
            elif bool(params.get("cap_nhat_full", True)) and mode_k in ("url", "nhanh"):
                core.cap_nhat_url_vao_ban_quet_full(site_k, run_data)
            pages_obj = run_data.get("pages") if isinstance(run_data, dict) else {}
            n_p = len(pages_obj or [])
            n_err = sum(1 for i in (issues or []) if i.get("muc_do") == "loi")
            n_cb = sum(1 for i in (issues or []) if i.get("muc_do") == "canh_bao")
            st["ket_qua"] = f"Quét xong #{run_id or ''}: {n_p} URL · 🔴 {n_err} lỗi · 🟡 {n_cb} cảnh báo."

        elif loai == "quet_bo_sung":
            run_id, _, _ = core.scan_bo_sung(
                run_id=int(params["run_id"]),
                cac_phan=params.get("cac_phan"),
                progress=_prog,
            )
            st["ket_qua"] = f"Đã quét bổ sung xong cho bản quét #{run_id}."

        elif loai == "quet_van_de":
            res_vd = core.kiem_tra_lai_van_de(
                run_id=int(params["run_id"]),
                loai_van_de=params["loai_van_de"],
                urls=params.get("urls"),
                extra_urls=params.get("extra_urls"),
                progress=_prog,
            )
            n_het = len(res_vd.get("da_het") or [])
            n_con = int(res_vd.get("sau") or 0)
            ten_vd = params.get("ten_van_de") or res_vd.get("loai") or ""
            if n_con == 0:
                st["ket_qua"] = f"Đã kiểm tra lại '{ten_vd}' trên bản #{res_vd['run_id']}: Đã hết hoàn toàn (trước {res_vd['truoc']} → 0 URL)."
            else:
                st["ket_qua"] = f"Đã kiểm tra lại '{ten_vd}' trên bản #{res_vd['run_id']}: Đã hết {n_het} · Còn {n_con} URL."

        elif loai == "cwv":
            _, cwv_run, _ = core.measure_cwv(
                site=params.get("site", "live"),
                pages=params.get("pages"),
                progress=_prog,
            )
            res_list = (cwv_run or {}).get("results") or []
            n_kem = sum(1 for x in res_list if x.get("danh_gia") == "kem")
            st["ket_qua"] = f"Đo CWV xong: {len(res_list)} lượt đo · {n_kem} lượt đánh giá Kém."

        elif loai == "google_sync":
            from . import bao_cao, google_sync
            out = google_sync.sync(cfg, progress=_prog)
            _prog(7, 7, "Đang cập nhật Báo cáo Ngày / Tuần / Tháng…")
            try:
                bao_cao.cap_nhat(log=None, cfg=cfg)
            except Exception:
                pass
            parts = []
            if "gsc" in out and isinstance(out["gsc"], tuple):
                parts.append(f"GSC {out['gsc'][2]:,} dòng")
            if "ga4" in out and isinstance(out["ga4"], tuple):
                parts.append(f"GA4 {out['ga4'][2]:,} dòng")
            st["ket_qua"] = "Đã cập nhật Google xong" + (f" ({' · '.join(parts)})." if parts else ".")

        elif loai == "kiem_index":
            paths = params.get("paths")
            if paths:
                res_list = core.google_index_paths(paths, progress=_prog)
                st["ket_qua"] = f"Đã kiểm tra Index Google cho {len(res_list or [])} URL."
            else:
                _, idx_run, _ = core.google_index(progress=_prog)
                n_u = len((idx_run or {}).get("pages") or [])
                st["ket_qua"] = f"Đã kiểm tra Index Google toàn bộ {n_u} URL."
        else:
            raise ValueError(f"Không hỗ trợ loại tác vụ nền: {loai}")

        st["trang_thai"] = "done"
        st["buoc"] = st["tong"]
        st["thong_bao"] = st["ket_qua"]
        st["ket_thuc"] = datetime.now().isoformat(timespec="seconds")
        _write_state(st, state_p)
        return 0

    except core.BusyError as e:
        st["trang_thai"] = "error"
        st["ket_thuc"] = datetime.now().isoformat(timespec="seconds")
        st["loi"] = str(e)
        st["thong_bao"] = str(e)
        _write_state(st, state_p)
        return 2
    except Exception as e:
        from . import cwv as _cwv
        err_msg = _cwv.sanitize_cwv_error(e)
        st["trang_thai"] = "error"
        st["ket_thuc"] = datetime.now().isoformat(timespec="seconds")
        st["loi"] = err_msg
        st["thong_bao"] = err_msg
        _write_state(st, state_p)
        return 1
    finally:
        try:
            jp.unlink(missing_ok=True)
        except OSError:
            pass


if __name__ == "__main__":
    if len(sys.argv) >= 2:
        raise SystemExit(_run_worker(sys.argv[1]))
