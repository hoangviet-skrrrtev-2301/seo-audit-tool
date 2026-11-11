"""Thông báo tự động qua Email (SMTP TLS) & Telegram sau phiên chạy sáng hoặc gửi báo cáo theo yêu cầu.

Bảo mật tuyệt đối:
- Mật khẩu ứng dụng Email (`SMTP_APP_PASSWORD`) và `TELEGRAM_BOT_TOKEN` CHỈ lưu trong file `.env` trên máy
  (đã chặn trong `.gitignore`), không bao giờ ghi vào `cau-hinh.yaml`, DB hay đẩy lên GitHub.
- Kết nối trực tiếp từ máy tính của người dùng tới máy chủ SMTP (`smtp.gmail.com:587` STARTTLS), không qua trung gian.
- Hỗ trợ:
  + Bật / tắt tự động gửi Email và Telegram độc lập.
  + Chọn chế độ gửi (`moi_sang`: gửi báo cáo tóm tắt mỗi sáng sau phiên chạy tự động; `chi_khi_loi`: chỉ gửi khi phát hiện
    🔴 Lỗi đỏ mới, thay đổi nghiêm trọng hoặc suy giảm lưu lượng).
  + Quản lý danh sách **nhiều Email người nhận** (bật/tắt từng người nhận, ghi chú tên/vai trò như Sếp, SEO Lead...).
  + Đính kèm trực tiếp file Báo cáo HTML / PDF / Excel khi gửi Email.
"""
import html as _html
import re
import smtplib
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

import requests

from .config import load_config, load_env, save_env_vars

CHE_DO_GUI = {
    "moi_sang": "Mỗi sáng sau khi chạy tự động xong (Báo cáo định kỳ)",
    "chi_khi_loi": "Chỉ gửi khi phát hiện 🔴 Lỗi đỏ mới / Nghiêm trọng / Suy giảm",
}

MAC_DINH = {
    "bat_email": False,
    "che_do": "moi_sang",
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "email_gui": "",
    "ten_nguoi_gui": "Công cụ SEO HDRMerge",
    "danh_sach_nhan": [],   # [{"email": "...", "ten": "...", "bat": True}]
    "bat_telegram": False,
    "telegram_chat_id": "",
}


def get_config(cfg=None):
    """Đọc cấu hình thông báo từ `cau-hinh.yaml` + trạng thái khoá trong `.env`."""
    cfg = cfg or load_config()
    raw = cfg.get("thong_bao") or {}
    out = dict(MAC_DINH)
    for k in MAC_DINH:
        if k in raw and raw[k] is not None:
            out[k] = raw[k]
    # Chuẩn hoá danh_sach_nhan
    ds = []
    for item in (out.get("danh_sach_nhan") or []):
        if isinstance(item, str):
            em = item.strip()
            if em:
                ds.append({"email": em, "ten": "", "bat": True})
        elif isinstance(item, dict):
            em = str(item.get("email") or "").strip()
            if em:
                ds.append({
                    "email": em,
                    "ten": str(item.get("ten") or "").strip(),
                    "bat": bool(item.get("bat", True)),
                })
    out["danh_sach_nhan"] = ds
    env = load_env()
    out["co_mat_khau_email"] = bool(env.get("SMTP_APP_PASSWORD"))
    out["co_token_telegram"] = bool(env.get("TELEGRAM_BOT_TOKEN"))
    return out


def email_hop_le(email_str):
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", (email_str or "").strip()))


def parse_recipients(items):
    """Chuẩn hoá danh sách người nhận từ bảng sửa trên giao diện → (list[dict], list[str lỗi])."""
    out, errs = [], []
    seen = set()
    for r in (items or []):
        em = str(r.get("email") or "").strip().lower()
        ten = str(r.get("ten") or "").strip()
        bat = bool(r.get("bat", True))
        if not em:
            continue
        if not email_hop_le(em):
            errs.append(f"Địa chỉ email không hợp lệ: '{em}'")
            continue
        if em not in seen:
            seen.add(em)
            out.append({"email": em, "ten": ten, "bat": bat})
    return out, errs


def luu_mat_khau_env(smtp_app_password=None, telegram_bot_token=None):
    """Lưu mật khẩu ứng dụng Gmail / Telegram Bot Token vào `.env` (chỉ cập nhật khi người dùng nhập mới)."""
    updates = {}
    if smtp_app_password is not None and smtp_app_password != "********":
        # Mật khẩu ứng dụng Google thường hiển thị dạng 'xxxx xxxx xxxx xxxx' -> bỏ dấu cách
        updates["SMTP_APP_PASSWORD"] = smtp_app_password.replace(" ", "").strip()
    if telegram_bot_token is not None and telegram_bot_token != "********":
        updates["TELEGRAM_BOT_TOKEN"] = telegram_bot_token.strip()
    if updates:
        save_env_vars(updates)


def danh_sach_email_active(cfg=None):
    """Trả về list địa chỉ email đang bật nhận thông báo."""
    tb = get_config(cfg)
    return [r["email"] for r in tb["danh_sach_nhan"] if r.get("bat", True) and email_hop_le(r.get("email"))]


def gui_email(subject, html_body, text_body="", recipients=None, attachments=None, cfg=None):
    """Gửi email qua SMTP STARTTLS tới danh sách `recipients` (mặc định lấy các email đang bật trong cài đặt).
    attachments: list các tuple `(filename, bytes_data, mime_type)` hoặc đường dẫn `Path`.
    Trả về `(ok: bool, thong_bao: str)`."""
    tb = get_config(cfg)
    env = load_env()
    app_pw = (env.get("SMTP_APP_PASSWORD") or "").replace(" ", "").strip()
    sender = (tb.get("email_gui") or "").strip()
    host = (tb.get("smtp_host") or "smtp.gmail.com").strip()
    port = int(tb.get("smtp_port") or 587)
    to_list = recipients if recipients is not None else danh_sach_email_active(cfg)
    to_list = [e.strip() for e in to_list if email_hop_le(e)]

    if not sender or not email_hop_le(sender):
        return False, "Chưa cấu hình địa chỉ Email gửi đi (ví dụ: ten-cua-ban@gmail.com)."
    if not app_pw:
        return False, "Chưa nhập Mật khẩu ứng dụng (App Password 16 ký tự) trong mục Cài đặt › Thông báo."
    if not to_list:
        return False, "Chưa có địa chỉ Email người nhận nào đang bật."

    msg = EmailMessage()
    ten_gui = (tb.get("ten_nguoi_gui") or "Công cụ SEO").strip()
    msg["Subject"] = subject
    msg["From"] = f"{ten_gui} <{sender}>"
    msg["To"] = ", ".join(to_list)
    plain = text_body or re.sub(r"<[^>]+>", "", html_body or "")
    msg.set_content(plain)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    for att in (attachments or []):
        if isinstance(att, (str, Path)):
            p = Path(att)
            if p.exists():
                data = p.read_bytes()
                fname = p.name
                mtype = "application/pdf" if fname.endswith(".pdf") else (
                    "text/html" if fname.endswith(".html") else "application/octet-stream"
                )
                maintype, subtype = mtype.split("/", 1)
                msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=fname)
        elif isinstance(att, (tuple, list)) and len(att) >= 2:
            fname, data = att[0], att[1]
            mtype = att[2] if len(att) >= 3 else "application/octet-stream"
            maintype, subtype = mtype.split("/", 1)
            if isinstance(data, str):
                data = data.encode("utf-8")
            msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=fname)

    try:
        with smtplib.SMTP(host, port, timeout=25) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(sender, app_pw)
            server.send_message(msg)
        return True, f"Đã gửi email thành công tới {len(to_list)} người nhận ({', '.join(to_list)})."
    except smtplib.SMTPAuthenticationError:
        return False, (
            "Máy chủ Email từ chối đăng nhập (535 Authentication Failed). "
            "Hãy kiểm tra lại địa chỉ Gmail gửi đi và đảm bảo bạn dùng Mật khẩu ứng dụng 16 ký tự của Google "
            "(không phải mật khẩu đăng nhập Gmail thông thường)."
        )
    except Exception as e:
        return False, f"Lỗi khi gửi Email ({type(e).__name__}): {e}"


def gui_telegram(text_msg, cfg=None):
    """Gửi tin nhắn tóm tắt qua Telegram Bot API. Trả về `(ok: bool, thong_bao: str)`."""
    tb = get_config(cfg)
    env = load_env()
    token = (env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    chat_id = str(tb.get("telegram_chat_id") or "").strip()
    if not token or not chat_id:
        return False, "Chưa điền TELEGRAM_BOT_TOKEN (trong .env) hoặc Chat ID."
    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text_msg, "parse_mode": "HTML", "disable_web_page_preview": True},
            timeout=15,
        )
        if resp.status_code == 200:
            return True, f"Đã gửi thông báo Telegram tới Chat ID {chat_id}."
        return False, f"Telegram trả lỗi {resp.status_code}: {resp.text[:200]}"
    except Exception as e:
        return False, f"Lỗi kết nối Telegram: {e}"


def tao_noi_dung_tu_dong(entry, cfg=None):
    """Tạo tiêu đề, nội dung HTML và nội dung Text từ kết quả chạy tự động buổi sáng (`entry` của `tu_dong.run()`).
    Trả về `(co_loi_nghiem_trong: bool, subject: str, html_body: str, tg_text: str)`."""
    cfg = cfg or load_config()
    site_name = (cfg.get("sites", {}).get("live", {}).get("ten") or "Website").strip()
    viec = entry.get("viec") or []
    tong_loi = sum(int(v.get("loi") or 0) for v in viec)
    tong_cb = sum(int(v.get("canh_bao") or 0) for v in viec)
    tong_nt = sum(int(v.get("nghiem_trong") or 0) for v in viec)
    loi_chay = [v for v in viec if v.get("ket_qua") == "loi"]
    co_van_de_nang = bool(tong_loi > 0 or tong_nt > 0 or loi_chay)

    ngay_str = datetime.now().strftime("%d/%m/%Y")
    status_badge = "🔴 CÓ LỖI CẦN XỬ LÝ" if co_van_de_nang else "✅ ỔN ĐỊNH"
    subject = f"[SEO {site_name}] Báo cáo tự động {ngay_str} – {status_badge}"

    rows_html = []
    tg_lines = [f"<b>📊 Báo cáo SEO tự động – {_html.escape(site_name)} ({ngay_str})</b>", f"Trạng thái: <b>{status_badge}</b>\n"]
    for v in viec:
        icon = "✅" if v.get("ket_qua") == "ok" else "❌"
        ten = _html.escape(v.get("ten") or v.get("viec") or "")
        tom = _html.escape(v.get("tom_tat") or v.get("loi_chay") or "")
        rows_html.append(
            f"<tr><td style='padding:8px 12px;border-bottom:1px solid #e2e8f0;font-weight:600'>{icon} {ten}</td>"
            f"<td style='padding:8px 12px;border-bottom:1px solid #e2e8f0'>{tom}</td></tr>"
        )
        tg_lines.append(f"{icon} <b>{ten}</b>: {tom}")
        for ct in (v.get("chi_tiet") or [])[:5]:
            tg_lines.append(f"   • {_html.escape(str(ct))}")

    chi_tiet_html = ""
    all_details = [ct for v in viec for ct in (v.get("chi_tiet") or [])]
    if all_details:
        items_li = "".join(f"<li style='margin-bottom:4px'>{_html.escape(str(x))}</li>" for x in all_details[:15])
        chi_tiet_html = f"<h3 style='color:#1e293b;font-size:15px;margin-top:20px'>Chi tiết cần chú ý:</h3><ul style='color:#334155;font-size:14px'>{items_li}</ul>"

    html_body = f"""<!doctype html><html><body style="font-family:'Segoe UI',Arial,sans-serif;color:#1e293b;line-height:1.5;max-width:720px;margin:0 auto;padding:16px">
    <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;padding:20px">
      <h2 style="margin:0 0 8px 0;color:#0f172a">📊 Báo cáo SEO tự động – {_html.escape(site_name)}</h2>
      <p style="margin:0 0 16px 0;color:#64748b;font-size:13px">Thời gian: {_html.escape(entry.get('bat_dau', ''))} → {_html.escape(entry.get('ket_thuc', ''))} · Tổng hợp: <b>🔴 {tong_loi} lỗi</b> · <b>🟡 {tong_cb} cảnh báo</b></p>
      <table style="width:100%;border-collapse:collapse;background:#ffffff;border-radius:8px;overflow:hidden;font-size:14px">
        <thead><tr style="background:#f1f5f9;text-align:left"><th style="padding:10px 12px">Hạng mục chạy</th><th style="padding:10px 12px">Kết quả tóm tắt</th></tr></thead>
        <tbody>{''.join(rows_html)}</tbody>
      </table>
      {chi_tiet_html}
      <p style="margin-top:20px;font-size:12px;color:#94a3b8">Gửi tự động từ Công cụ SEO nội bộ (chỉ đọc dữ liệu, an toàn tuyệt đối).</p>
    </div></body></html>"""

    return co_van_de_nang, subject, html_body, "\n".join(tg_lines)


def gui_sau_tu_dong(entry, cfg=None, log=print):
    """Được gọi tự động ở cuối `tu_dong.run()`. Kiểm tra bật/tắt và chế độ gửi rồi gửi Email / Telegram."""
    cfg = cfg or load_config()
    tb = get_config(cfg)
    if not tb.get("bat_email") and not tb.get("bat_telegram"):
        return []
    co_loi, subject, html_body, tg_text = tao_noi_dung_tu_dong(entry, cfg)
    if tb.get("che_do") == "chi_khi_loi" and not co_loi:
        if log:
            log("🔔 Thông báo: Không có lỗi đỏ mới (chế độ 'Chỉ gửi khi có lỗi') → bỏ qua gửi.")
        return []
    ket_qua = []
    if tb.get("bat_email"):
        ok, msg = gui_email(subject, html_body, cfg=cfg)
        ket_qua.append(("email", ok, msg))
        if log:
            log(f"🔔 Email: {msg}")
    if tb.get("bat_telegram"):
        ok, msg = gui_telegram(tg_text, cfg=cfg)
        ket_qua.append(("telegram", ok, msg))
        if log:
            log(f"🔔 Telegram: {msg}")
    return ket_qua
