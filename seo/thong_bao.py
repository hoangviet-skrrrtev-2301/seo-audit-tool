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

from . import net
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
    "ten_nguoi_gui": "Công cụ Quản trị SEO",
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
        with net.FastSMTP(host, port, timeout=25) as server:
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
        net.ensure_network_ready()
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


def _fmt_num(val):
    try:
        return f"{int(round(float(val))):,}"
    except Exception:
        return "0"


def _fmt_delta_pct(cur, prev):
    try:
        c, p = float(cur or 0), float(prev or 0)
    except Exception:
        return ""
    if p <= 0:
        return ""
    pct = round((c - p) / p * 100)
    if pct > 0:
        return f"<span style='color:#15803d;font-weight:600'>▲ +{pct}%</span>"
    if pct < 0:
        return f"<span style='color:#dc2626;font-weight:600'>▼ {pct}%</span>"
    return "<span style='color:#64748b'>0%</span>"


def _fmt_delta_pos(cur_pos, prev_pos):
    try:
        c, p = float(cur_pos or 0), float(prev_pos or 0)
    except Exception:
        return ""
    if c <= 0 or p <= 0:
        return ""
    diff = round(p - c, 1)  # dương = tăng hạng (số vị trí nhỏ hơn là tốt hơn)
    if diff >= 0.2:
        return f"<span style='color:#15803d;font-weight:600'>▲ +{diff:.1f} bậc</span>"
    if diff <= -0.2:
        return f"<span style='color:#dc2626;font-weight:600'>▼ {diff:.1f} bậc</span>"
    return "<span style='color:#64748b'>giữ hạng</span>"


def _fmt_date_vn(iso_str):
    if not iso_str:
        return ""
    s = str(iso_str)[:10]
    parts = s.split("-")
    if len(parts) == 3:
        return f"{parts[2]}/{parts[1]}"
    return s


def _url_link(base, path_or_url, max_len=68):
    raw = str(path_or_url or "").strip()
    if not raw:
        return ""
    if raw.startswith(("http://", "https://")):
        href = raw
        label = raw.replace(base.rstrip("/"), "") or "/" if base else raw
    else:
        href = (base.rstrip("/") + raw) if base else raw
        label = raw
    disp = label if len(label) <= max_len else (label[: max_len - 1] + "…")
    if href.startswith(("http://", "https://")):
        return f"<a href='{_html.escape(href)}' style='color:#1d4ed8;text-decoration:none' target='_blank'>{_html.escape(disp)}</a>"
    return _html.escape(disp)


def _thu_thap_ngu_canh_seo(cfg):
    """Thu thập nhanh dữ liệu SEO mới nhất (Báo cáo Ngày, GSC 7 ngày đã đủ, Từ khoá mục tiêu, Suy giảm)
    để làm giàu nội dung Email & Telegram buổi sáng. An toàn tuyệt đối nếu DB trống."""
    out = {"rep_meta": None, "rep_data": None, "gsc_7d": None, "tk_alerts": [], "sg_items": []}
    try:
        from . import bao_cao
        ds_ngay = [r for r in (bao_cao.danh_sach() or []) if r.get("loai") == "ngay"]
        if ds_ngay:
            meta = ds_ngay[0]
            full = bao_cao.lay(meta["id"])
            if full and isinstance(full.get("du_lieu"), dict):
                out["rep_meta"] = meta
                out["rep_data"] = full["du_lieu"]
    except Exception:
        pass

    try:
        from datetime import timedelta
        from . import google_sync, suy_giam, tu_khoa
        bounds = google_sync.data_bounds()
        if bounds and bounds[1]:
            nd = suy_giam.ngay_du(bounds[1])
            c_end = nd
            c_start = c_end - timedelta(days=6)
            p_end = c_start - timedelta(days=1)
            p_start = p_end - timedelta(days=6)
            gd = google_sync.build_data(cfg, (c_start, c_end), (p_start, p_end))
            g_cur = (gd.get("gsc") or {}).get("cur") or {}
            g_prev = (gd.get("gsc") or {}).get("prev") or {}
            t_cur = (g_cur.get("tong") or [{}])[0]
            t_prev = (g_prev.get("tong") or [{}])[0]
            if t_cur and (t_cur.get("impressions") or t_cur.get("clicks")):
                prev_map = {
                    (p.get("page") or ""): p
                    for p in (g_prev.get("trang") or [])
                }
                top_pages = []
                for p in sorted(
                    g_cur.get("trang") or [],
                    key=lambda x: (x.get("clicks") or 0, x.get("impressions") or 0),
                    reverse=True,
                )[:5]:
                    url_p = p.get("page") or ""
                    pp = prev_map.get(url_p) or {}
                    top_pages.append({
                        "page": url_p,
                        "clicks": int(p.get("clicks") or 0),
                        "prev_clicks": int(pp.get("clicks") or 0),
                        "impressions": int(p.get("impressions") or 0),
                        "position": float(p.get("position") or 0),
                    })
                out["gsc_7d"] = {
                    "tu": c_start.isoformat(),
                    "den": c_end.isoformat(),
                    "prev_tu": p_start.isoformat(),
                    "prev_den": p_end.isoformat(),
                    "cur": t_cur,
                    "prev": t_prev,
                    "top_pages": top_pages,
                }

            # Cảnh báo Từ khoá mục tiêu (chỉ lấy mức lỗi / cảnh báo thực sự)
            st_rows = tu_khoa.stats((c_start, c_end), (p_start, p_end))
            if st_rows:
                raw_al = tu_khoa.alerts(st_rows) or []
                imp_al = [a for a in raw_al if a.get("muc_do") in ("loi", "canh_bao")]
                imp_al.sort(key=lambda x: 0 if x.get("muc_do") == "loi" else 1)
                out["tk_alerts"] = imp_al[:5]

            # Cảnh báo Suy giảm nội dung 14 ngày (tôn trọng công tắc tam_gac_en)
            sg = suy_giam.phan_tich_decay(cfg, so_ngay_moi_ky=14)
            if isinstance(sg, dict) and sg.get("du_du_lieu"):
                sg_rows = list(sg.get("trang") or [])
                sg_rows.sort(key=lambda x: (0 if x.get("muc_do") == "loi" else 1, x.get("pct_clicks") or 0))
                out["sg_items"] = sg_rows[:5]
    except Exception:
        pass

    return out


def dinh_kem_bao_cao_ngay(cfg=None):
    """Xuất file HTML Báo cáo Ngày mới nhất để đính kèm vào Email tự động / Email gửi thử."""
    try:
        from . import bao_cao, xuat_bao_cao
        cfg = cfg or load_config()
        ds_ngay = [r for r in (bao_cao.danh_sach() or []) if r.get("loai") == "ngay"]
        if not ds_ngay:
            return []
        rep = bao_cao.lay(ds_ngay[0]["id"])
        if not rep:
            return []
        html_str = xuat_bao_cao.bao_cao_ky_sang_html(rep, cfg=cfg)
        ky_tu = rep.get("ky_tu") or datetime.now().strftime("%Y-%m-%d")
        return [(f"bao-cao-ngay-{ky_tu}.html", html_str.encode("utf-8"), "text/html")]
    except Exception:
        return []


def tao_noi_dung_tu_dong(entry, cfg=None, bao_gom_ngu_canh=True):
    """Tạo tiêu đề, nội dung HTML và nội dung Text từ kết quả chạy tự động buổi sáng (`entry` của `tu_dong.run()`),
    tự động kết hợp Báo cáo Ngày, số liệu Google (GA4 hôm qua & GSC 7 ngày đã đủ), Index mới và cảnh báo Từ khoá / Suy giảm.
    Trả về `(co_loi_nghiem_trong: bool, subject: str, html_body: str, tg_text: str)`."""
    cfg = cfg or load_config()
    site_cfg = cfg.get("sites", {}).get("live", {}) or {}
    site_name = (site_cfg.get("ten") or "Website").strip()
    base_url = (site_cfg.get("base") or "").rstrip("/")
    viec = entry.get("viec") or []
    tong_loi = sum(int(v.get("loi") or 0) for v in viec)
    tong_cb = sum(int(v.get("canh_bao") or 0) for v in viec)
    tong_nt = sum(int(v.get("nghiem_trong") or 0) for v in viec)
    loi_chay = [v for v in viec if v.get("ket_qua") == "loi"]

    ctx = _thu_thap_ngu_canh_seo(cfg) if bao_gom_ngu_canh else {
        "rep_meta": None, "rep_data": None, "gsc_7d": None, "tk_alerts": [], "sg_items": [],
    }
    rep_d = ctx.get("rep_data") or {}
    quet_d = rep_d.get("quet") or {}
    nghiem_trong_list = rep_d.get("nghiem_trong") or []
    url_moi_d = rep_d.get("url_moi") or {}
    g_day = rep_d.get("google") or {}
    nguon_list = rep_d.get("nguon") or []
    gsc_7d = ctx.get("gsc_7d")
    tk_alerts = ctx.get("tk_alerts") or []
    sg_items = ctx.get("sg_items") or []

    # Nếu chưa có tổng lỗi từ entry nhưng báo cáo ngày có lỗi đỏ / thay đổi nghiêm trọng
    if not tong_loi and quet_d:
        tong_loi = int((quet_d.get("dem") or {}).get("loi") or 0)
    if not tong_cb and quet_d:
        tong_cb = int((quet_d.get("dem") or {}).get("canh_bao") or 0)
    if not tong_nt and nghiem_trong_list:
        tong_nt = len(nghiem_trong_list)

    co_van_de_nang = bool(tong_loi > 0 or tong_nt > 0 or loi_chay)
    van_de_moi = quet_d.get("moi") or []
    van_de_het = quet_d.get("het") or []

    ngay_str = datetime.now().strftime("%d/%m/%Y")
    if co_van_de_nang:
        status_badge = "🔴 CÓ LỖI CẦN XỬ LÝ"
        badge_bg, badge_fg = "#fef2f2", "#b91c1c"
    elif van_de_moi or tk_alerts or sg_items:
        status_badge = f"🟡 CẦN CHÚ Ý ({tong_cb} cảnh báo)"
        badge_bg, badge_fg = "#fffbeb", "#b45309"
    else:
        status_badge = "✅ ỔN ĐỊNH"
        badge_bg, badge_fg = "#f0fdf4", "#15803d"

    subject = f"[SEO {site_name}] Bản tin sáng {ngay_str} – {status_badge}"

    tg_lines = [
        f"<b>Bản tin SEO buổi sáng – {_html.escape(site_name)} ({ngay_str})</b>",
        f"Trạng thái: <b>{status_badge}</b>",
    ]

    sections_html = []

    # ── PHẦN 1: SỨC KHOẺ WEBSITE & VIỆC CẦN XỬ LÝ HÔM NAY ──
    if quet_d or nghiem_trong_list:
        dem = quet_d.get("dem") or {}
        dem_tr = quet_d.get("dem_truoc") or {}
        so_url = int(quet_d.get("so_url") or 0)
        cb_now = int(dem.get("canh_bao") or 0)
        cb_tr = int(dem_tr.get("canh_bao") or 0)
        loi_now = int(dem.get("loi") or 0)
        loi_tr = int(dem_tr.get("loi") or 0)
        cb_diff = cb_now - cb_tr
        loi_diff = loi_now - loi_tr
        cb_diff_s = f" ({'+' if cb_diff > 0 else ''}{cb_diff})" if dem_tr and cb_diff != 0 else ""
        loi_diff_s = f" ({'+' if loi_diff > 0 else ''}{loi_diff})" if dem_tr and loi_diff != 0 else ""

        run_note = ""
        if quet_d.get("run_id"):
            run_note = f"Quét #{quet_d['run_id']}"
            if quet_d.get("run_truoc"):
                run_note += f" so với #{quet_d['run_truoc']} ({_fmt_date_vn(quet_d.get('run_truoc_luc'))})"

        kpi_web = f"""
        <table style="width:100%;border-collapse:separate;border-spacing:8px 0;margin:0 -8px 14px -8px">
          <tr>
            <td style="width:25%;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px">
              <div style="font-size:11px;color:#64748b;text-transform:uppercase">Tổng trang quét</div>
              <div style="font-size:20px;font-weight:700;color:#0f172a;margin-top:2px">{so_url}</div>
            </td>
            <td style="width:25%;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px">
              <div style="font-size:11px;color:#64748b;text-transform:uppercase">🔴 Lỗi đỏ</div>
              <div style="font-size:20px;font-weight:700;color:{'#dc2626' if loi_now else '#15803d'};margin-top:2px">{loi_now}<span style="font-size:12px;font-weight:600">{_html.escape(loi_diff_s)}</span></div>
            </td>
            <td style="width:25%;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px">
              <div style="font-size:11px;color:#64748b;text-transform:uppercase">🟡 Cảnh báo</div>
              <div style="font-size:20px;font-weight:700;color:{'#d97706' if cb_now else '#15803d'};margin-top:2px">{cb_now}<span style="font-size:12px;font-weight:600">{_html.escape(cb_diff_s)}</span></div>
            </td>
            <td style="width:25%;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px">
              <div style="font-size:11px;color:#64748b;text-transform:uppercase">Thay đổi lớn</div>
              <div style="font-size:20px;font-weight:700;color:{'#dc2626' if nghiem_trong_list else '#0f172a'};margin-top:2px">{len(nghiem_trong_list)}</div>
            </td>
          </tr>
        </table>"""

        tg_lines.append(
            f"\n<b>1. Sức khoẻ Website</b> ({_html.escape(run_note)})\n"
            f"• {so_url} URL · 🔴 {loi_now} lỗi{loi_diff_s} · 🟡 {cb_now} cảnh báo{cb_diff_s} · {len(nghiem_trong_list)} thay đổi nghiêm trọng"
        )

        web_details = []
        # Thay đổi nghiêm trọng trên trang
        if nghiem_trong_list:
            nt_rows = []
            for nt in nghiem_trong_list[:10]:
                u_lk = _url_link(base_url, nt.get("url") or "")
                loai_nt = _html.escape(str(nt.get("loai") or nt.get("mo_ta") or ""))
                ct_nt = _html.escape(str(nt.get("chi_tiet") or ""))
                nt_rows.append(
                    f"<tr><td style='padding:7px 10px;border-bottom:1px solid #fee2e2'>{u_lk}</td>"
                    f"<td style='padding:7px 10px;border-bottom:1px solid #fee2e2;color:#b91c1c;font-weight:600'>{loai_nt}</td>"
                    f"<td style='padding:7px 10px;border-bottom:1px solid #fee2e2;color:#475569;font-size:13px'>{ct_nt}</td></tr>"
                )
                tg_lines.append(f"  🔴 {nt.get('url')}: {nt.get('loai') or nt.get('mo_ta')}")
            web_details.append(
                "<div style='margin-top:10px'><div style='font-size:13px;font-weight:700;color:#b91c1c;margin-bottom:6px'>🔴 Thay đổi nghiêm trọng trên trang:</div>"
                "<table style='width:100%;border-collapse:collapse;background:#fff;border:1px solid #fecaca;border-radius:8px;font-size:13px'>"
                "<thead><tr style='background:#fef2f2;text-align:left'><th style='padding:7px 10px'>URL</th><th style='padding:7px 10px'>Thay đổi</th><th style='padding:7px 10px'>Chi tiết</th></tr></thead>"
                f"<tbody>{''.join(nt_rows)}</tbody></table></div>"
            )

        # Vấn đề mới phát sinh
        if van_de_moi:
            moi_rows = []
            for m in van_de_moi[:10]:
                md = m.get("muc_do") or "thong_tin"
                ic = "🔴" if md == "loi" else ("🟡" if md == "canh_bao" else "🔵")
                nhom = _html.escape(str(m.get("nhom") or ""))
                ten_vd = _html.escape(str(m.get("ten") or ""))
                urls = m.get("urls") or []
                links_html = " · ".join(_url_link(base_url, u, max_len=45) for u in urls[:8])
                if len(urls) > 8:
                    links_html += f" <span style='color:#64748b'>(+{len(urls) - 8} trang)</span>"
                moi_rows.append(
                    f"<tr><td style='padding:7px 10px;border-bottom:1px solid #e2e8f0;white-space:nowrap'>{ic} {nhom}</td>"
                    f"<td style='padding:7px 10px;border-bottom:1px solid #e2e8f0;font-weight:600;color:#0f172a'>{ten_vd} <span style='color:#64748b;font-weight:400'>({len(urls)} trang)</span></td>"
                    f"<td style='padding:7px 10px;border-bottom:1px solid #e2e8f0;font-size:12.5px;line-height:1.6'>{links_html}</td></tr>"
                )
                tg_lines.append(f"  {ic} Mới: {_html.escape(str(m.get('ten') or ''))} ({len(urls)} trang: {', '.join(urls[:4])})")
            web_details.append(
                "<div style='margin-top:10px'><div style='font-size:13px;font-weight:700;color:#0f172a;margin-bottom:6px'>Vấn đề mới phát sinh cần kiểm tra:</div>"
                "<table style='width:100%;border-collapse:collapse;background:#fff;border:1px solid #e2e8f0;border-radius:8px;font-size:13px'>"
                "<thead><tr style='background:#f1f5f9;text-align:left'><th style='padding:7px 10px'>Nhóm</th><th style='padding:7px 10px'>Vấn đề</th><th style='padding:7px 10px'>URL bị ảnh hưởng</th></tr></thead>"
                f"<tbody>{''.join(moi_rows)}</tbody></table></div>"
            )
        elif not nghiem_trong_list:
            web_details.append(
                "<div style='background:#f0fdf4;border:1px solid #bbf7d0;border-radius:8px;padding:10px 12px;font-size:13px;color:#166534'>"
                "✅ Không phát sinh lỗi mới hay thay đổi nghiêm trọng nào so với lần quét trước.</div>"
            )

        # Vấn đề đã hết
        if van_de_het:
            het_items = []
            for h_it in van_de_het[:6]:
                urls_h = h_it.get("urls") or []
                het_items.append(f"<li><b>{_html.escape(str(h_it.get('ten') or ''))}</b> ({len(urls_h)} trang)</li>")
            web_details.append(
                "<div style='margin-top:10px;background:#f0fdf4;border:1px solid #bbf7d0;border-radius:8px;padding:8px 12px;font-size:13px;color:#166534'>"
                f"<b>✅ Vấn đề đã hết ({len(van_de_het)}):</b><ul style='margin:4px 0 0 18px;padding:0'>{''.join(het_items)}</ul></div>"
            )

        sections_html.append(
            "<div style='margin-top:16px'>"
            f"<h3 style='margin:0 0 4px 0;font-size:15px;color:#0f172a'>1. Sức khoẻ Website &amp; Việc cần kiểm tra</h3>"
            f"<div style='font-size:12px;color:#64748b;margin-bottom:10px'>Nguồn: Quét website ({_html.escape(run_note)})</div>"
            f"{kpi_web}{''.join(web_details)}</div>"
        )

    # ── PHẦN 2: INDEX GOOGLE (URL MỚI / VỪA ĐƯỢC INDEX / QUÁ HẠN) ──
    um_moi = url_moi_d.get("moi") or []
    um_idx = url_moi_d.get("vua_index") or []
    um_qh = url_moi_d.get("qua_han") or []
    if um_moi or um_idx or um_qh:
        idx_blocks = []
        tg_lines.append("\n<b>2. Index Google (URL mới)</b>")
        if um_idx:
            li_idx = "".join(f"<li style='margin-bottom:3px'>{_url_link(base_url, u)}</li>" for u in um_idx[:10])
            idx_blocks.append(
                f"<div style='margin-bottom:8px'><span style='color:#15803d;font-weight:700'>✅ {len(um_idx)} URL vừa được Google index:</span>"
                f"<ul style='margin:4px 0 0 18px;padding:0;font-size:13px'>{li_idx}</ul></div>"
            )
            tg_lines.append(f"  ✅ {len(um_idx)} URL vừa được index: {', '.join(um_idx[:4])}")
        if um_moi:
            li_m = "".join(f"<li style='margin-bottom:3px'>{_url_link(base_url, u)}</li>" for u in um_moi[:10])
            idx_blocks.append(
                f"<div style='margin-bottom:8px'><span style='color:#1d4ed8;font-weight:700'>🔵 {len(um_moi)} URL mới xuất hiện trong Sitemap:</span>"
                f"<ul style='margin:4px 0 0 18px;padding:0;font-size:13px'>{li_m}</ul></div>"
            )
            tg_lines.append(f"  🔵 {len(um_moi)} URL mới trong sitemap: {', '.join(um_moi[:4])}")
        if um_qh:
            li_qh = "".join(f"<li style='margin-bottom:3px'>{_url_link(base_url, u)}</li>" for u in um_qh[:10])
            idx_blocks.append(
                f"<div><span style='color:#b45309;font-weight:700'>🟡 {len(um_qh)} URL quá hạn chưa được Google index:</span>"
                f"<ul style='margin:4px 0 0 18px;padding:0;font-size:13px'>{li_qh}</ul></div>"
            )
            tg_lines.append(f"  🟡 {len(um_qh)} URL quá hạn chưa index: {', '.join(um_qh[:4])}")
        sections_html.append(
            "<div style='margin-top:18px;background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:14px 16px'>"
            "<h3 style='margin:0 0 8px 0;font-size:15px;color:#0f172a'>2. Tiến độ Index Google</h3>"
            f"{''.join(idx_blocks)}</div>"
        )

    # ── PHẦN 3: HIỆU QUẢ GOOGLE (GA4 HÔM QUA + SEARCH CONSOLE 7 NGÀY ĐÃ ĐỦ) ──
    ga4_now = g_day.get("ga4") or {}
    ga4_prev = g_day.get("ga4_tuan_truoc") or {}
    has_ga4 = bool(ga4_now and any(ga4_now.get(k) for k in ("phien", "phien_google", "su_kien")))
    if has_ga4 or gsc_7d:
        g_blocks = []
        tg_lines.append("\n<b>3. Hiệu quả Google (GA4 &amp; Search Console)</b>")

        if has_ga4:
            ga4_ngay_s = _fmt_date_vn(g_day.get("ga4_ngay"))
            ga4_tt = next((n.get("trang_thai") for n in nguon_list if n.get("ma") == "ga4"), "dang_cap_nhat")
            ga4_badge = "🟢 Đủ số liệu" if ga4_tt == "du" else "🟡 Đang cập nhật"
            p_now, p_prev = ga4_now.get("phien") or 0, ga4_prev.get("phien") or 0
            pg_now, pg_prev = ga4_now.get("phien_google") or 0, ga4_prev.get("phien_google") or 0
            sk_now, sk_prev = ga4_now.get("su_kien") or 0, ga4_prev.get("su_kien") or 0
            g_blocks.append(
                f"<div style='font-size:12.5px;color:#475569;margin-bottom:6px'><b>GA4 ngày {ga4_ngay_s}</b> · {ga4_badge} · so cùng thứ tuần trước</div>"
                "<table style='width:100%;border-collapse:separate;border-spacing:8px 0;margin:0 -8px 14px -8px'><tr>"
                f"<td style='width:33.3%;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px'>"
                f"<div style='font-size:11px;color:#64748b'>Tổng phiên (GA4)</div>"
                f"<div style='font-size:19px;font-weight:700;color:#0f172a;margin-top:2px'>{_fmt_num(p_now)}</div>"
                f"<div style='font-size:12px;margin-top:2px'>{_fmt_delta_pct(p_now, p_prev)} <span style='color:#94a3b8'>(trước: {_fmt_num(p_prev)})</span></div></td>"
                f"<td style='width:33.3%;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px'>"
                f"<div style='font-size:11px;color:#64748b'>Phiên từ Google (GA4)</div>"
                f"<div style='font-size:19px;font-weight:700;color:#0f172a;margin-top:2px'>{_fmt_num(pg_now)}</div>"
                f"<div style='font-size:12px;margin-top:2px'>{_fmt_delta_pct(pg_now, pg_prev)} <span style='color:#94a3b8'>(trước: {_fmt_num(pg_prev)})</span></div></td>"
                f"<td style='width:33.3%;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px'>"
                f"<div style='font-size:11px;color:#64748b'>Sự kiện chính (GA4)</div>"
                f"<div style='font-size:19px;font-weight:700;color:#0f172a;margin-top:2px'>{_fmt_num(sk_now)}</div>"
                f"<div style='font-size:12px;margin-top:2px'>{_fmt_delta_pct(sk_now, sk_prev)} <span style='color:#94a3b8'>(trước: {_fmt_num(sk_prev)})</span></div></td>"
                "</tr></table>"
            )
            tg_lines.append(
                f"• GA4 ({ga4_ngay_s}, {ga4_badge}): {_fmt_num(p_now)} phiên · {_fmt_num(pg_now)} từ Google · {_fmt_num(sk_now)} sự kiện chính"
            )

        if gsc_7d:
            tc, tp = gsc_7d["cur"], gsc_7d["prev"]
            tu_s, den_s = _fmt_date_vn(gsc_7d["tu"]), _fmt_date_vn(gsc_7d["den"])
            ptu_s, pden_s = _fmt_date_vn(gsc_7d["prev_tu"]), _fmt_date_vn(gsc_7d["prev_den"])
            c_clk, p_clk = tc.get("clicks") or 0, tp.get("clicks") or 0
            c_imp, p_imp = tc.get("impressions") or 0, tp.get("impressions") or 0
            c_ctr, p_ctr = (tc.get("ctr") or 0) * 100, (tp.get("ctr") or 0) * 100
            c_pos, p_pos = tc.get("position") or 0, tp.get("position") or 0
            g_blocks.append(
                f"<div style='font-size:12.5px;color:#475569;margin-bottom:6px'><b>Search Console 7 ngày đã đủ ({tu_s} → {den_s})</b> · 🟢 Đủ số liệu · so với {ptu_s} → {pden_s}</div>"
                "<table style='width:100%;border-collapse:separate;border-spacing:8px 0;margin:0 -8px 12px -8px'><tr>"
                f"<td style='width:25%;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px'>"
                f"<div style='font-size:11px;color:#64748b'>Lượt nhấp (GSC)</div>"
                f"<div style='font-size:19px;font-weight:700;color:#0f172a;margin-top:2px'>{_fmt_num(c_clk)}</div>"
                f"<div style='font-size:12px;margin-top:2px'>{_fmt_delta_pct(c_clk, p_clk)}</div></td>"
                f"<td style='width:25%;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px'>"
                f"<div style='font-size:11px;color:#64748b'>Hiển thị (GSC)</div>"
                f"<div style='font-size:19px;font-weight:700;color:#0f172a;margin-top:2px'>{_fmt_num(c_imp)}</div>"
                f"<div style='font-size:12px;margin-top:2px'>{_fmt_delta_pct(c_imp, p_imp)}</div></td>"
                f"<td style='width:25%;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px'>"
                f"<div style='font-size:11px;color:#64748b'>CTR (GSC)</div>"
                f"<div style='font-size:19px;font-weight:700;color:#0f172a;margin-top:2px'>{c_ctr:.1f}%</div>"
                f"<div style='font-size:12px;margin-top:2px'>{_fmt_delta_pct(c_ctr, p_ctr)}</div></td>"
                f"<td style='width:25%;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px'>"
                f"<div style='font-size:11px;color:#64748b'>Vị trí TB (GSC)</div>"
                f"<div style='font-size:19px;font-weight:700;color:#0f172a;margin-top:2px'>{c_pos:.1f}</div>"
                f"<div style='font-size:12px;margin-top:2px'>{_fmt_delta_pos(c_pos, p_pos)}</div></td>"
                "</tr></table>"
            )
            tg_lines.append(
                f"• GSC 7 ngày đã đủ ({tu_s}→{den_s}): {_fmt_num(c_clk)} nhấp · {_fmt_num(c_imp)} hiển thị · CTR {c_ctr:.1f}% · Vị trí {c_pos:.1f}"
            )

            top_pages = gsc_7d.get("top_pages") or []
            if top_pages:
                tp_rows = []
                for tp_it in top_pages:
                    d_clk = tp_it["clicks"] - tp_it["prev_clicks"]
                    d_str = (
                        f"<span style='color:#15803d'>+{d_clk}</span>" if d_clk > 0 else (
                            f"<span style='color:#dc2626'>{d_clk}</span>" if d_clk < 0 else "<span style='color:#94a3b8'>0</span>"
                        )
                    )
                    tp_rows.append(
                        f"<tr><td style='padding:6px 10px;border-bottom:1px solid #e2e8f0'>{_url_link(base_url, tp_it['page'], max_len=55)}</td>"
                        f"<td style='padding:6px 10px;border-bottom:1px solid #e2e8f0;text-align:right;font-weight:600'>{_fmt_num(tp_it['clicks'])} ({d_str})</td>"
                        f"<td style='padding:6px 10px;border-bottom:1px solid #e2e8f0;text-align:right'>{_fmt_num(tp_it['impressions'])}</td>"
                        f"<td style='padding:6px 10px;border-bottom:1px solid #e2e8f0;text-align:right'>{tp_it['position']:.1f}</td></tr>"
                    )
                g_blocks.append(
                    "<div style='font-size:12.5px;font-weight:600;color:#334155;margin:6px 0'>Top 5 trang mang về nhiều lượt nhấp nhất (7 ngày đã đủ):</div>"
                    "<table style='width:100%;border-collapse:collapse;background:#fff;border:1px solid #e2e8f0;border-radius:8px;font-size:12.5px'>"
                    "<thead><tr style='background:#f1f5f9'><th style='padding:6px 10px;text-align:left'>Trang</th><th style='padding:6px 10px;text-align:right'>Nhấp (±)</th><th style='padding:6px 10px;text-align:right'>Hiển thị</th><th style='padding:6px 10px;text-align:right'>Vị trí</th></tr></thead>"
                    f"<tbody>{''.join(tp_rows)}</tbody></table>"
                )

        sections_html.append(
            "<div style='margin-top:18px'>"
            "<h3 style='margin:0 0 8px 0;font-size:15px;color:#0f172a'>3. Hiệu quả Google (GA4 &amp; Search Console)</h3>"
            f"{''.join(g_blocks)}</div>"
        )

    # ── PHẦN 4: CẢNH BÁO TỪ KHOÁ MỤC TIÊU & SUY GIẢM NỘI DUNG ──
    if tk_alerts or sg_items:
        al_blocks = []
        tg_lines.append("\n<b>4. Cảnh báo Từ khoá &amp; Suy giảm</b>")
        if tk_alerts:
            li_tk = []
            for a in tk_alerts:
                ic = "🔴" if a.get("muc_do") == "loi" else "🟡"
                u_s = f" ({_url_link(base_url, a['url'], max_len=42)})" if a.get("url") else ""
                li_tk.append(f"<li style='margin-bottom:4px'>{ic} {_html.escape(str(a.get('mo_ta') or ''))}{u_s}</li>")
                tg_lines.append(f"  {ic} {_html.escape(str(a.get('mo_ta') or ''))}")
            al_blocks.append(
                "<div style='margin-bottom:10px'><div style='font-size:13px;font-weight:700;color:#0f172a;margin-bottom:4px'>Từ khoá mục tiêu cần chú ý (7 ngày đã đủ):</div>"
                f"<ul style='margin:0 0 0 18px;padding:0;font-size:13px;color:#334155'>{''.join(li_tk)}</ul></div>"
            )
        if sg_items:
            li_sg = []
            for s in sg_items:
                ic = "🔴" if s.get("muc_do") == "loi" else "🟡"
                p_lk = _url_link(base_url, s.get("path") or "", max_len=48)
                ly_do = _html.escape(str(s.get("ly_do") or ""))
                li_sg.append(f"<li style='margin-bottom:4px'>{ic} {p_lk} — <span style='color:#475569'>{ly_do}</span></li>")
                tg_lines.append(f"  {ic} Suy giảm: {s.get('path')} ({s.get('ly_do')})")
            al_blocks.append(
                "<div><div style='font-size:13px;font-weight:700;color:#0f172a;margin-bottom:4px'>Trang có dấu hiệu suy giảm liên tiếp (3 chu kỳ 14 ngày):</div>"
                f"<ul style='margin:0 0 0 18px;padding:0;font-size:13px;color:#334155'>{''.join(li_sg)}</ul></div>"
            )
        sections_html.append(
            "<div style='margin-top:18px;background:#fffbeb;border:1px solid #fde68a;border-radius:10px;padding:14px 16px'>"
            "<h3 style='margin:0 0 8px 0;font-size:15px;color:#92400e'>4. Cảnh báo Từ khoá &amp; Suy giảm nội dung</h3>"
            f"{''.join(al_blocks)}</div>"
        )

    # ── PHẦN 5: TRẠNG THÁI PHIÊN CHẠY TỰ ĐỘNG (RÚT GỌN Ở CUỐI) ──
    rows_html = []
    for v in viec:
        icon = "✅" if v.get("ket_qua") == "ok" else "❌"
        ten = _html.escape(v.get("ten") or v.get("viec") or "")
        tom = _html.escape(v.get("tom_tat") or v.get("loi_chay") or "")
        rows_html.append(
            f"<tr><td style='padding:6px 10px;border-bottom:1px solid #e2e8f0;font-weight:600;white-space:nowrap'>{icon} {ten}</td>"
            f"<td style='padding:6px 10px;border-bottom:1px solid #e2e8f0;color:#475569'>{tom}</td></tr>"
        )
        for ct in (v.get("chi_tiet") or [])[:5]:
            tg_lines.append(f"  • {_html.escape(str(ct))}")

    chi_tiet_html = ""
    all_details = [ct for v in viec for ct in (v.get("chi_tiet") or [])]
    if all_details:
        items_li = "".join(f"<li style='margin-bottom:3px'>{_html.escape(str(x))}</li>" for x in all_details[:15])
        chi_tiet_html = f"<div style='margin-top:10px;font-size:13px'><b style='color:#1e293b'>Ghi chú chi tiết từ phiên chạy:</b><ul style='margin:4px 0 0 18px;padding:0;color:#334155'>{items_li}</ul></div>"

    if rows_html:
        sections_html.append(
            "<div style='margin-top:18px'>"
            "<div style='font-size:12.5px;font-weight:700;color:#475569;margin-bottom:6px'>Nhật ký phiên chạy tự động sáng nay</div>"
            "<table style='width:100%;border-collapse:collapse;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;font-size:12.5px'>"
            f"<tbody>{''.join(rows_html)}</tbody></table>{chi_tiet_html}</div>"
        )

    tg_lines.append("\n📎 Mở công cụ SEO hoặc file Báo cáo Ngày HTML đính kèm để xem chi tiết.")

    html_body = f"""<!doctype html><html><body style="font-family:'Segoe UI',Arial,sans-serif;color:#1e293b;line-height:1.5;max-width:740px;margin:0 auto;padding:16px;background:#f1f5f9">
    <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;padding:20px">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:8px;border-bottom:1px solid #e2e8f0;padding-bottom:12px">
        <div>
          <h2 style="margin:0 0 4px 0;color:#0f172a;font-size:19px">Bản tin SEO buổi sáng – {_html.escape(site_name)}</h2>
          <div style="color:#64748b;font-size:12.5px">Ngày {ngay_str} · Phiên chạy: {_html.escape(entry.get('bat_dau', ''))} → {_html.escape(entry.get('ket_thuc', ''))}</div>
        </div>
        <span style="display:inline-block;background:{badge_bg};color:{badge_fg};font-weight:700;font-size:12.5px;padding:5px 10px;border-radius:999px;border:1px solid #e2e8f0">{status_badge}</span>
      </div>
      {''.join(sections_html)}
      <p style="margin:18px 0 0 0;padding-top:12px;border-top:1px solid #e2e8f0;font-size:12px;color:#64748b">
        📎 File <b>Báo cáo Ngày HTML</b> đầy đủ được đính kèm theo email này (nếu có). Gửi tự động từ Công cụ SEO nội bộ.
      </p>
    </div></body></html>"""

    return co_van_de_nang, subject, html_body, "\n".join(tg_lines)


def gui_sau_tu_dong(entry, cfg=None, log=print):
    """Được gọi tự động ở cuối `tu_dong.run()`. Kiểm tra bật/tắt và chế độ gửi rồi gửi Email (kèm file Báo cáo Ngày HTML) / Telegram."""
    cfg = cfg or load_config()
    tb = get_config(cfg)
    if not tb.get("bat_email") and not tb.get("bat_telegram"):
        return []
    co_loi, subject, html_body, tg_text = tao_noi_dung_tu_dong(entry, cfg)
    if tb.get("che_do") == "chi_khi_loi" and not co_loi:
        if log:
            log("Thông báo: Không có lỗi đỏ mới (chế độ 'Chỉ gửi khi có lỗi') → bỏ qua gửi.")
        return []
    ket_qua = []
    if tb.get("bat_email"):
        atts = dinh_kem_bao_cao_ngay(cfg)
        ok, msg = gui_email(subject, html_body, text_body=tg_text, attachments=atts, cfg=cfg)
        ket_qua.append(("email", ok, msg))
        if log:
            log(f"Email: {msg}")
    if tb.get("bat_telegram"):
        ok, msg = gui_telegram(tg_text, cfg=cfg)
        ket_qua.append(("telegram", ok, msg))
        if log:
            log(f"Telegram: {msg}")
    return ket_qua
