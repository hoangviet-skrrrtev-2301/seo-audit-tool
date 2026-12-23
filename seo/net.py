"""Tối ưu kết nối mạng dùng chung: tự động phát hiện nghẽn tuyến IPv6 và chuyển sang IPv4 (`AF_INET`).

Bối cảnh thực tế:
- Khi mạng Internet có cấp địa chỉ IPv6 nhưng tuyến IPv6 quốc tế bị nhà mạng bóp / đứt định tuyến,
  `urllib3` / `requests` / `google-auth` / `smtplib` mặc định thử kết nối IPv6 (`AF_UNSPEC`) trước,
  treo ở trạng thái `SynSent` hết 20 giây timeout rồi mới chuyển sang IPv4 (~40 ms), làm chậm 3×–6×
  quá trình quét website, đo CWV PageSpeed và đồng bộ Search Console / GA4.
- Module này dò nhanh khả năng kết nối TCP IPv6 trong ~1.2 giây (cache 30 phút trong bộ nhớ tiến trình):
  + Nếu IPv6 thông suốt → giữ nguyên dual-stack mặc định (`AF_UNSPEC`).
  + Nếu IPv6 bị treo / không khả dụng → tự động ép `urllib3` và kết nối SMTP dùng `AF_INET` (IPv4).
- Có thể ép thủ công qua biến môi trường `SEO_NET_FAMILY`: `auto` (mặc định) | `ipv4` | `dual`.
"""
import os
import smtplib
import socket
import threading
import time

import urllib3.util.connection as _u3_conn

CACHE_TTL_SECONDS = 1800  # 30 phút tự dò lại 1 lần (đề phòng đổi mạng Wi-Fi / nhà mạng hết nghẽn)
PROBE_TIMEOUT_SECONDS = 1.2
PROBE_TARGETS = (
    ("www.googleapis.com", 443),
    ("2606:4700:4700::1111", 443),
)

_LOCK = threading.Lock()
_ORIG_ALLOWED_GAI_FAMILY = getattr(_u3_conn, "_seo_orig_allowed_gai_family", None)
if _ORIG_ALLOWED_GAI_FAMILY is None:
    _ORIG_ALLOWED_GAI_FAMILY = _u3_conn.allowed_gai_family
    _u3_conn._seo_orig_allowed_gai_family = _ORIG_ALLOWED_GAI_FAMILY
_PATCHED = False
_STATE = {
    "checked_at": 0.0,
    "ipv6_ok": None,   # True | False | None (chưa dò)
    "mode": "auto",    # auto | ipv4 | dual
}


def probe_ipv6(timeout: float = PROBE_TIMEOUT_SECONDS, targets=PROBE_TARGETS) -> bool:
    """Dò nhanh kết nối TCP IPv6 tới đích quốc tế trong `timeout` giây. Trả True nếu thông suốt."""
    if not getattr(socket, "has_ipv6", False):
        return False
    for host, port in targets:
        try:
            infos = socket.getaddrinfo(host, port, socket.AF_INET6, socket.SOCK_STREAM)
        except OSError:
            continue
        for family, socktype, proto, _, sockaddr in infos[:1]:
            sock = None
            try:
                sock = socket.socket(family, socktype, proto)
                sock.settimeout(timeout)
                sock.connect(sockaddr)
                return True
            except OSError:
                continue
            finally:
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass
        # Đã có bản ghi AAAA cho host đầu tiên nhưng kết nối đều lỗi/timeout → tuyến IPv6 đang nghẽn
        if infos:
            return False
    return False


def _allowed_gai_family() -> socket.AddressFamily:
    mode = _STATE.get("mode")
    if mode == "ipv4":
        return socket.AF_INET
    if mode == "dual":
        return _ORIG_ALLOWED_GAI_FAMILY()
    if _STATE.get("ipv6_ok") is False:
        return socket.AF_INET
    return _ORIG_ALLOWED_GAI_FAMILY()


def _install_urllib3_patch() -> None:
    global _PATCHED
    if not _PATCHED:
        _u3_conn.allowed_gai_family = _allowed_gai_family
        _PATCHED = True


def reset_cache() -> None:
    """Xoá cache trạng thái dò mạng (chủ yếu dùng trong kiểm thử tự động)."""
    with _LOCK:
        _STATE["checked_at"] = 0.0
        _STATE["ipv6_ok"] = None
        _STATE["mode"] = "auto"


def prefer_ipv4() -> bool:
    """True nếu tiến trình hiện đang ưu tiên đi thẳng qua IPv4."""
    mode = _STATE.get("mode")
    if mode == "ipv4":
        return True
    if mode == "dual":
        return False
    return _STATE.get("ipv6_ok") is False


def ensure_network_ready(force: bool = False, probe_fn=None) -> dict:
    """Đảm bảo cấu hình IPv4/IPv6 tối ưu cho toàn bộ kết nối `urllib3`/`requests`/`google-auth`.

    Trả về dict trạng thái: `{"mode": ..., "ipv6_ok": bool|None, "family": "ipv4"|"dual", "cached": bool}`.
    """
    env_mode = (os.environ.get("SEO_NET_FAMILY") or "auto").strip().lower()
    if env_mode not in ("auto", "ipv4", "dual"):
        env_mode = "auto"

    now = time.monotonic()
    with _LOCK:
        _install_urllib3_patch()
        if env_mode == "ipv4":
            _STATE["mode"] = "ipv4"
            _STATE["ipv6_ok"] = False
            _STATE["checked_at"] = now
            return {"mode": "ipv4", "ipv6_ok": False, "family": "ipv4", "cached": False}
        if env_mode == "dual":
            _STATE["mode"] = "dual"
            _STATE["ipv6_ok"] = True
            _STATE["checked_at"] = now
            return {"mode": "dual", "ipv6_ok": True, "family": "dual", "cached": False}

        _STATE["mode"] = "auto"
        if (
            not force
            and _STATE["ipv6_ok"] is not None
            and (now - _STATE["checked_at"]) < CACHE_TTL_SECONDS
        ):
            fam = "dual" if _STATE["ipv6_ok"] else "ipv4"
            return {"mode": "auto", "ipv6_ok": _STATE["ipv6_ok"], "family": fam, "cached": True}

    # Thực hiện dò ngoài lock để không chặn các luồng khác
    fn = probe_fn or probe_ipv6
    try:
        ok_v6 = bool(fn())
    except Exception:
        ok_v6 = False

    with _LOCK:
        _install_urllib3_patch()
        _STATE["mode"] = "auto"
        _STATE["ipv6_ok"] = ok_v6
        _STATE["checked_at"] = time.monotonic()
        fam = "dual" if ok_v6 else "ipv4"
        return {"mode": "auto", "ipv6_ok": ok_v6, "family": fam, "cached": False}


def create_connection_fast(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None):
    """Tương tự `socket.create_connection`, nhưng đi thẳng IPv4 nếu tuyến IPv6 đang bị nghẽn."""
    if not prefer_ipv4():
        return socket.create_connection(address, timeout=timeout, source_address=source_address)
    host, port = address
    err = None
    for res in socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM):
        af, socktype, proto, _, sa = res
        sock = None
        try:
            sock = socket.socket(af, socktype, proto)
            if timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
                sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(sa)
            err = None
            return sock
        except OSError as exc:
            err = exc
            if sock is not None:
                sock.close()
    if err is not None:
        raise err
    raise OSError("Không tìm thấy địa chỉ IPv4 phù hợp cho " + str(host))


class FastSMTP(smtplib.SMTP):
    """`smtplib.SMTP` tự dùng kết nối IPv4 khi tuyến IPv6 bị nghẽn, vẫn giữ nguyên hostname cho TLS."""

    def _get_socket(self, host, port, timeout):
        ensure_network_ready()
        return create_connection_fast((host, port), timeout=timeout, source_address=self.source_address)
