"""Đọc nội dung trang web sau khi chạy JavaScript bằng Chrome headless (dùng cho web React / Vue / Angular SPA).

Tái sử dụng duy nhất 1 tiến trình Chrome cho cả phiên quét (giao tiếp JSON-lines qua stdin/stdout với
`seo/js_render_worker.js`), tự động fallback về HTML tĩnh nếu một trang bị timeout hoặc máy chưa có Chrome/Node.
"""
import json
import os
import queue
import shutil
import subprocess
import threading
from pathlib import Path

from . import config

WORKER_JS = Path(__file__).resolve().with_name("js_render_worker.js")


def find_browser(cfg=None) -> str | None:
    """Tìm đường dẫn trình duyệt Chrome hoặc Edge trên máy."""
    candidates = []
    if cfg and isinstance(cfg, dict):
        cwv_chrome = (cfg.get("cwv") or {}).get("chrome")
        if cwv_chrome:
            candidates.append(cwv_chrome)
    if os.environ.get("CHROME_PATH"):
        candidates.append(os.environ["CHROME_PATH"])
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", "")
        candidates.extend([
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.join(local_app, r"Google\Chrome\Application\chrome.exe"),
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ])
    else:
        candidates.extend([
            "/usr/bin/google-chrome",
            "/usr/bin/chromium",
            "/usr/bin/chromium-browser",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        ])
    for c in candidates:
        if c and Path(c).is_file():
            return str(Path(c))
    for cmd in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        found = shutil.which(cmd)
        if found:
            return found
    return None


def find_node_modules() -> list[str]:
    """Các thư mục node_modules có thể chứa `puppeteer-core`."""
    dirs = []
    p_root = config.ROOT / "node_modules"
    if (p_root / "puppeteer-core").is_dir():
        dirs.append(str(p_root))
    temp_lh = Path(os.environ.get("TEMP", "")) / "lh" / "node_modules"
    if (temp_lh / "puppeteer-core").is_dir() and str(temp_lh) not in dirs:
        dirs.append(str(temp_lh))
    return dirs


def kiem_tra_san_sang(cfg=None) -> tuple[bool, str]:
    """Kiểm tra máy có đủ Node.js, puppeteer-core và Chrome/Edge để bật Chế độ đọc JS hay không."""
    node = shutil.which("node")
    if not node:
        return False, "Chưa tìm thấy Node.js trên máy (cần Node.js để chạy Chrome đọc JS)."
    nm = find_node_modules()
    if not nm:
        return False, "Chưa cài `puppeteer-core` trong node_modules (chạy lại CAI-DAT.bat hoặc `npm install`)."
    browser = find_browser(cfg)
    if not browser:
        return False, "Chưa tìm thấy trình duyệt Google Chrome hoặc Microsoft Edge trên máy."
    if not WORKER_JS.is_file():
        return False, f"Thiếu file worker: {WORKER_JS.name}"
    ten_trinh_duyet = "Chrome" if "chrome" in Path(browser).name.lower() else "Edge"
    return True, f"Sẵn sàng ({ten_trinh_duyet} + Node.js)"


class JsRenderer:
    """Quản lý vòng đời 1 tiến trình Chrome headless duy nhất cho cả phiên quét."""

    def __init__(self, cfg=None, verify_ssl=True, user_agent=""):
        self.cfg = cfg or {}
        self.verify_ssl = bool(verify_ssl)
        self.user_agent = user_agent or ""
        self._proc = None
        self._q = None
        self._reader = None
        self._disabled_reason = None

    def _start(self) -> bool:
        if self._disabled_reason:
            return False
        if self._proc is not None and self._proc.poll() is None:
            return True
        ok, msg = kiem_tra_san_sang(self.cfg)
        if not ok:
            self._disabled_reason = msg
            return False
        browser = find_browser(self.cfg)
        nm = find_node_modules()
        env = os.environ.copy()
        sep = ";" if os.name == "nt" else ":"
        old_np = env.get("NODE_PATH", "")
        env["NODE_PATH"] = sep.join(nm + ([old_np] if old_np else []))
        env["CHROME_PATH"] = browser
        env["IGNORE_HTTPS_ERRORS"] = "0" if self.verify_ssl else "1"

        kwargs = {
            "cwd": str(config.ROOT),
            "env": env,
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.DEVNULL,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "bufsize": 1,
        }
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            self._proc = subprocess.Popen(["node", str(WORKER_JS)], **kwargs)
        except Exception as e:
            self._disabled_reason = f"Không khởi chạy được Chrome JS worker: {e}"
            self._proc = None
            return False

        self._q = queue.Queue()

        def _pump():
            try:
                assert self._proc and self._proc.stdout
                for line in self._proc.stdout:
                    self._q.put(line)
            except Exception:
                pass
            finally:
                self._q.put(None)

        self._reader = threading.Thread(target=_pump, daemon=True)
        self._reader.start()
        return True

    def render(self, url: str, timeout_s: float = 20.0, wait_ms: int = 1500) -> tuple[str | None, str | None]:
        """Trả về `(html, loi)`. Nếu `html` khác None thì render thành công."""
        if not self._start():
            return None, self._disabled_reason or "Chrome đọc JS chưa sẵn sàng."
        req = {
            "url": url,
            "timeout_ms": int(max(5.0, float(timeout_s)) * 1000),
            "wait_ms": int(max(0, int(wait_ms))),
            "user_agent": self.user_agent,
        }
        try:
            assert self._proc and self._proc.stdin
            self._proc.stdin.write(json.dumps(req, ensure_ascii=False) + "\n")
            self._proc.stdin.flush()
        except Exception as e:
            self.close()
            return None, f"Lỗi gửi yêu cầu tới Chrome: {e}"

        hard_timeout = max(12.0, float(timeout_s) + (int(wait_ms) / 1000.0) + 12.0)
        try:
            line = self._q.get(timeout=hard_timeout)
        except queue.Empty:
            self.close()
            return None, f"Quá thời gian chờ Chrome dựng trang ({int(hard_timeout)}s)."

        if line is None:
            self.close()
            return None, "Tiến trình Chrome đọc JS đã đóng đột ngột."

        try:
            data = json.loads(line)
        except Exception as e:
            return None, f"Phản hồi từ Chrome không hợp lệ: {e}"

        if data.get("ok") and isinstance(data.get("html"), str):
            return data["html"], None
        return None, str(data.get("error") or "Không đọc được DOM sau khi chạy JS.")

    def close(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is None:
            return
        try:
            if proc.poll() is None and proc.stdin:
                proc.stdin.write('{"cmd":"quit"}\n')
                proc.stdin.flush()
                proc.stdin.close()
            proc.wait(timeout=3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
