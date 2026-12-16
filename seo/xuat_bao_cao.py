"""Xuất báo cáo SEO ra HTML tương tác (mở xem nhanh trên trình duyệt / điện thoại), PDF (qua Chrome/Edge headless)
và Excel nhiều sheet – hỗ trợ cả:
1. Xuất 1 Báo cáo cố định (Ngày / Tuần / Tháng trong mục `📑 Báo cáo`).
2. **Trình ghép Báo cáo đa trang (Multi-page Custom Report Builder)**: Cho phép tích chọn kết quả của nhiều trang
   (`🏠 Tổng quan`, `📈 Search Console & Suy giảm`, `🎯 Ma trận Cụm chủ đề – Topic Cluster`, `🔑 Bộ từ khoá mục tiêu`,
   `🔗 Nhóm URL theo dõi`, `🧩 Vấn đề kỹ thuật & On-page Website`, `⚡ Tốc độ Core Web Vitals`, `📝 Nhật ký tối ưu SEO`)
   vào **1 bản báo cáo duy nhất** (HTML / PDF / Excel) để gửi cho sếp hoặc khách hàng xem nhanh.
"""
import html as _html
import io
import os
import subprocess
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from . import bao_cao as bc
from . import cum_chu_de as ccd
from . import nhat_ky_seo as nk
from . import suy_giam as sg
from . import theo_doi_url as tdu
from . import thi_truong as tt
from . import tong_quan as tq
from . import tu_khoa as tk
from . import van_de as vd
from .config import load_config, site_base

CAC_PHAN_GHEP = {
    "tong_quan": "Tổng quan & Chỉ số chính",
    "gsc_ga4": "Search Console, GA4 & Cơ hội tăng trưởng",
    "search_intent": "Ý định tìm kiếm (Search Intent) & Lệch Intent",
    "ai_tao_sinh": "AI tạo sinh & URL được AI trích dẫn",
    "suy_giam": "Cảnh báo Suy giảm nội dung (Content Decay)",
    "topic_cluster": "Ma trận Cụm chủ đề (Topic Cluster)",
    "tu_khoa": "Bộ từ khoá mục tiêu",
    "nhom_url": "Nhóm URL theo dõi",
    "website": "Sức khoẻ kỹ thuật & Vấn đề Website",
    "toc_do": "Tốc độ Core Web Vitals",
    "geo": "Kiểm toán & Tối ưu GEO (AI Search)",
    "nhat_ky": "Nhật ký tối ưu SEO & Hiệu quả Trước/Sau",
}

MAC_DINH_GHEP = ["tong_quan", "gsc_ga4", "suy_giam", "topic_cluster", "tu_khoa", "website"]

_HTML_CSS = """
  :root { --bg:#f8fafc; --card:#ffffff; --line:#e2e8f0; --ink:#0f172a; --muted:#64748b; --primary:#2563eb; }
  * { box-sizing: border-box; }
  body { margin:0; padding:24px 16px; background:var(--bg); color:var(--ink);
         font-family:'Be Vietnam Pro','Segoe UI',system-ui,-apple-system,sans-serif; font-size:13.5px; line-height:1.55; }
  .wrap { max-width:1080px; margin:0 auto; }
  .header { background:linear-gradient(135deg,#0f172a 0%,#1e3a8a 100%); color:#fff; padding:26px 28px;
            border-radius:16px; margin-bottom:20px; box-shadow:0 4px 16px rgba(15,23,42,.08); }
  .header h1 { margin:0 0 6px 0; font-size:22px; font-weight:700; letter-spacing:-0.01em; }
  .header .sub { color:#cbd5e1; font-size:13px; margin:0; }
  .badges { margin-top:12px; display:flex; flex-wrap:wrap; gap:8px; }
  .badge { display:inline-block; padding:3px 10px; border-radius:99px; font-size:11.5px; font-weight:600;
           background:rgba(255,255,255,.15); color:#fff; }
  .sec { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:20px 22px;
         margin-bottom:16px; page-break-inside:avoid; box-shadow:0 1px 3px rgba(15,23,42,.03); }
  .sec h2 { margin:0 0 12px 0; font-size:16.5px; color:#0f172a; border-bottom:1px solid var(--line); padding-bottom:8px; }
  .sec h3 { margin:14px 0 8px 0; font-size:14px; color:#1e293b; }
  .cards { display:grid; grid-template-columns:repeat(auto-fit,minmax(165px,1fr)); gap:12px; margin:10px 0 14px 0; }
  .card { border:1px solid var(--line); border-radius:10px; padding:12px 14px; background:#f8fafc; }
  .card .lbl { font-size:11.5px; color:var(--muted); font-weight:600; text-transform:uppercase; letter-spacing:.02em; }
  .card .val { font-size:21px; font-weight:700; color:#0f172a; margin-top:4px; }
  .card .delta { font-size:12px; font-weight:600; margin-top:2px; color:#475569; }
  .delta.up { color:#16a34a; }
  .delta.down { color:#dc2626; }
  table { width:100%; border-collapse:collapse; font-size:12.5px; margin-top:8px; }
  th { background:#f1f5f9; color:#334155; font-weight:600; text-align:left; padding:8px 10px; border-bottom:2px solid var(--line); }
  td { padding:7px 10px; border-bottom:1px solid #f1f5f9; color:#1e293b; vertical-align:top; word-break:break-word; }
  tr:nth-child(even) td { background:#fcfcfd; }
  .todo-list { margin:6px 0 0 0; padding-left:18px; }
  .todo-list li { margin-bottom:6px; }
  .muted { color:var(--muted); font-size:12px; }
  .footer { text-align:center; color:var(--muted); font-size:12px; margin-top:24px; padding-top:12px; border-top:1px solid var(--line); }
  @media print {
    body { background:#fff; padding:0; }
    .header { -webkit-print-color-adjust:exact; print-color-adjust:exact; }
    .sec { box-shadow:none; border:1px solid #cbd5e1; margin-bottom:12px; }
    .no-print { display:none !important; }
  }
"""


def _esc(val):
    return _html.escape(str(val if val is not None else ""))


def _fmt_num(x):
    if x is None or x == "":
        return "–"
    if isinstance(x, float):
        return f"{x:,.1f}"
    if isinstance(x, int):
        return f"{x:,}"
    return str(x)


def _df_to_html_table(df: pd.DataFrame, max_rows=50):
    if df is None or df.empty:
        return '<p class="muted">Không có dữ liệu trong mục này.</p>'
    sub = df.head(max_rows)
    ths = "".join(f"<th>{_esc(c)}</th>" for c in sub.columns)
    trs = []
    for _, row in sub.iterrows():
        tds = "".join(f"<td>{_esc('–' if pd.isna(v) else v)}</td>" for v in row)
        trs.append(f"<tr>{tds}</tr>")
    more = f'<p class="muted">Đang hiển thị {len(sub)} / {len(df)} dòng.</p>' if len(df) > max_rows else ""
    return f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table>{more}"


def _find_browser_exe(cfg=None):
    """Tìm trình duyệt Chrome hoặc Edge có sẵn trên Windows để in HTML sang PDF chuẩn xác."""
    cfg = cfg or load_config()
    custom = (cfg.get("cwv") or {}).get("chrome")
    candidates = [
        custom,
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for c in candidates:
        if c and Path(c).exists():
            return str(c)
    return None


def html_sang_pdf(html_str: str, cfg=None) -> tuple[bytes | None, str]:
    """Chuyển chuỗi HTML thành file PDF (bytes) bằng Chrome / Edge headless.
    Trả về `(pdf_bytes, loi_str)`."""
    exe = _find_browser_exe(cfg)
    if not exe:
        return None, "Không tìm thấy Google Chrome hoặc Microsoft Edge trên máy để xuất PDF (bạn vẫn tải được bản HTML và bấm Ctrl+P → Lưu PDF)."
    tmp_dir = Path(tempfile.mkdtemp(prefix="seo-pdf-"))
    html_path = tmp_dir / "report.html"
    pdf_path = tmp_dir / "report.pdf"
    try:
        html_path.write_text(html_str, encoding="utf-8")
        cmd = [
            exe,
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            html_path.as_uri(),
        ]
        subprocess.run(
            cmd, capture_output=True, timeout=40,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if pdf_path.exists() and pdf_path.stat().st_size > 100:
            return pdf_path.read_bytes(), ""
        return None, "Không tạo được file PDF từ trình duyệt headless."
    except Exception as e:
        return None, f"Lỗi khi tạo PDF: {e}"
    finally:
        try:
            for f in tmp_dir.glob("*"):
                f.unlink(missing_ok=True)
            tmp_dir.rmdir()
        except Exception:
            pass


# ============================================================== 1. Xuất từ Báo cáo cố định (Ngày / Tuần / Tháng)
def bao_cao_ky_sang_html(rep: dict, cfg=None) -> str:
    """Chuyển một bản ghi báo cáo trong `📑 Báo cáo` (`bc.lay(id)`) thành trang HTML độc lập đẹp mắt."""
    cfg = cfg or load_config()
    site_name = (cfg.get("sites", {}).get("live", {}).get("ten") or "Website").strip()
    d = rep["du_lieu"]
    loai = rep["loai"]
    loai_ten = bc.LOAI_TEN.get(loai, loai)
    tt_nhan = "Đang cập nhật" if rep.get("trang_thai") == "tam_tinh" else "Đã chốt"
    ky_str = f"{rep['ky_tu']} → {rep['ky_den']}" if rep["ky_tu"] != rep["ky_den"] else rep["ky_tu"]

    sections = []

    # Tóm tắt & Nhận xét điều hành (Gemini AI) – tự động đưa lên đầu nếu đã tạo
    nx_ai = d.get("nhan_xet_ai")
    if isinstance(nx_ai, dict) and (nx_ai.get("ket_luan") or nx_ai.get("diem_sang") or nx_ai.get("rui_ro") or nx_ai.get("uu_tien")):
        parts_ai = []
        if nx_ai.get("ket_luan"):
            parts_ai.append(f"<p style='font-size:14px;line-height:1.6;margin:0 0 10px'><b>Kết luận:</b> {_esc(nx_ai['ket_luan'])}</p>")
        ds_li = "".join(f"<li>{_esc(x)}</li>" for x in (nx_ai.get("diem_sang") or []))
        rr_li = "".join(f"<li>{_esc(x)}</li>" for x in (nx_ai.get("rui_ro") or []))
        if ds_li or rr_li:
            parts_ai.append(
                "<div style='display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:8px 0'>"
                f"<div><h3 style='margin:0 0 6px'>Điểm sáng</h3><ul style='margin:0;padding-left:18px'>{ds_li or '<li>–</li>'}</ul></div>"
                f"<div><h3 style='margin:0 0 6px'>Rủi ro / Cần lưu ý</h3><ul style='margin:0;padding-left:18px'>{rr_li or '<li>–</li>'}</ul></div>"
                "</div>"
            )
        ut_li = "".join(f"<li>{_esc(x)}</li>" for x in (nx_ai.get("uu_tien") or []))
        if ut_li:
            parts_ai.append(f"<h3 style='margin:10px 0 6px'>Việc ưu tiên kỳ tới</h3><ol class='todo-list'>{ut_li}</ol>")
        meta_ai = f"Nguồn: Gemini AI ({_esc(nx_ai.get('model') or 'gemini')}) · tạo lúc {_esc(nx_ai.get('tao_luc') or '')}"
        parts_ai.append(f"<div class='muted' style='margin-top:8px;font-size:11.5px'>{meta_ai}</div>")
        sections.append(f'<div class="sec"><h2>Tóm tắt & Nhận xét điều hành (AI)</h2>{"".join(parts_ai)}</div>')

    # Nguồn dữ liệu
    if d.get("nguon"):
        df_ng = pd.DataFrame([{
            "Nguồn dữ liệu": r["nguon"],
            "Ngày dữ liệu": r["ngay"] or "–",
            "Trạng thái": bc.TRANG_THAI_NGUON.get(r["trang_thai"], r["trang_thai"]),
            "Ghi chú": r.get("ghi_chu") or "",
        } for r in d["nguon"]])
        sections.append(f'<div class="sec"><h2>Tình trạng Nguồn dữ liệu</h2>{_df_to_html_table(df_ng)}</div>')

    # Việc nên làm
    if d.get("viec"):
        ICON = {"loi": "🔴", "canh_bao": "🟡", "thong_tin": "🔵"}
        lis = "".join(
            f"<li><b>{ICON.get(v['muc_do'], '•')} {_esc(v['viec'])}</b>"
            + (f"<br><span class='muted'>{_esc(v['chi_tiet'])}</span>" if v.get("chi_tiet") else "")
            + "</li>"
            for v in d["viec"]
        )
        sections.append(f'<div class="sec"><h2>Việc nên làm ưu tiên ({len(d["viec"])})</h2><ol class="todo-list">{lis}</ol></div>')

    # Google Search Console & GA4
    g = d.get("google")
    if g and loai in ("tuan", "thang"):
        c, p = g["tong"]["cur"], g["tong"]["prev"]
        cards_html = f"""
        <div class="cards">
          <div class="card"><div class="lbl">Lượt nhấp (GSC)</div><div class="val">{_fmt_num(c.get('clicks'))}</div><div class="delta">Kỳ trước: {_fmt_num(p.get('clicks'))}</div></div>
          <div class="card"><div class="lbl">Hiển thị (GSC)</div><div class="val">{_fmt_num(c.get('impressions'))}</div><div class="delta">Kỳ trước: {_fmt_num(p.get('impressions'))}</div></div>
          <div class="card"><div class="lbl">CTR (GSC)</div><div class="val">{(c.get('ctr') or 0)*100:.1f}%</div><div class="delta">Kỳ trước: {(p.get('ctr') or 0)*100:.1f}%</div></div>
          <div class="card"><div class="lbl">Vị trí TB</div><div class="val">{f"{c['position']:.1f}" if c.get('position') else '–'}</div><div class="delta">Kỳ trước: {f"{p['position']:.1f}" if p.get('position') else '–'}</div></div>
          <div class="card"><div class="lbl">Phiên Google (GA4)</div><div class="val">{_fmt_num(c.get('phien'))}</div><div class="delta">Kỳ trước: {_fmt_num(p.get('phien'))}</div></div>
          <div class="card"><div class="lbl">Sự kiện CTA (GA4)</div><div class="val">{_fmt_num(c.get('su_kien_moi_nguon'))}</div><div class="delta">Kỳ trước: {_fmt_num(p.get('su_kien_moi_nguon'))}</div></div>
        </div>
        """
        tang_html = _df_to_html_table(pd.DataFrame([{"Trang tăng": x["path"], "Nhấp": f"{x['clicks_truoc']} → {x['clicks']}"} for x in g.get("tang", [])]))
        giam_html = _df_to_html_table(pd.DataFrame([{"Trang giảm": x["path"], "Nhấp": f"{x['clicks_truoc']} → {x['clicks']}"} for x in g.get("giam", [])]))
        sections.append(f'<div class="sec"><h2>Search Console & GA4</h2>{cards_html}<h3>Trang tăng lượt nhấp</h3>{tang_html}<h3>Trang giảm lượt nhấp</h3>{giam_html}</div>')
    elif g and loai == "ngay":
        ga = g.get("ga4") or {}
        ga0 = g.get("ga4_tuan_truoc") or {}
        cards_html = f"""
        <div class="cards">
          <div class="card"><div class="lbl">Phiên GA4 ({_esc(g.get('ga4_ngay'))})</div><div class="val">{_fmt_num(ga.get('phien'))}</div><div class="delta">{_fmt_num(ga.get('phien_google'))} từ Google · Tuần trước: {_fmt_num(ga0.get('phien'))}</div></div>
          <div class="card"><div class="lbl">Sự kiện chính GA4 ({_esc(g.get('ga4_ngay'))})</div><div class="val">{_fmt_num(ga.get('su_kien'))}</div><div class="delta">Cùng thứ tuần trước: {_fmt_num(ga0.get('su_kien'))}</div></div>
          <div class="card"><div class="lbl">Nhấp GSC ({_esc(g.get('ngay'))})</div><div class="val">{_fmt_num(g.get('clicks'))}</div><div class="delta">Cùng thứ tuần trước: {_fmt_num(g.get('clicks_tuan_truoc'))}</div></div>
          <div class="card"><div class="lbl">Hiển thị GSC ({_esc(g.get('ngay'))})</div><div class="val">{_fmt_num(g.get('impressions'))}</div><div class="delta">Cùng thứ tuần trước: {_fmt_num(g.get('impressions_tuan_truoc'))}</div></div>
        </div>
        """
        sections.append(f'<div class="sec"><h2>Số liệu Google</h2>{cards_html}</div>')

    # Bộ từ khoá & Nhóm URL
    if d.get("tu_khoa"):
        df_tk = pd.DataFrame([{
            "Bộ từ khoá": b["ten"], "Thị trường": b["thi_truong"],
            "Có số / Tổng": f"{b['tom_tat']['cur']['co_so']} / {b['tom_tat']['n']}",
            "Đạt mục tiêu": f"{b['tom_tat']['prev']['dat']} → {b['tom_tat']['cur']['dat']} (top {b['muc_tieu']})",
            "Vị trí TB": f"{b['tom_tat']['cur']['vi_tri']:.1f}" if b["tom_tat"]["cur"].get("vi_tri") else "–",
            "Lượt nhấp": f"{b['tom_tat']['prev']['clicks']} → {b['tom_tat']['cur']['clicks']}",
        } for b in d["tu_khoa"]])
        sections.append(f'<div class="sec"><h2>Bộ từ khoá mục tiêu</h2>{_df_to_html_table(df_tk)}</div>')

    if d.get("nhom_url"):
        df_nu = pd.DataFrame([{
            "Nhóm URL": x["ten"], "Thị trường": x["thi_truong"],
            "URL có số": f"{x['tom_tat']['cur']['co_so']} / {x['tom_tat']['n']}",
            "Đạt mục tiêu": f"{x['tom_tat']['prev']['dat']} → {x['tom_tat']['cur']['dat']}",
            "Lượt nhấp": f"{x['tom_tat']['prev']['clicks']} → {x['tom_tat']['cur']['clicks']}",
            "Sự kiện chính (GA4)": f"{x['tom_tat']['prev'].get('su_kien')} → {x['tom_tat']['cur'].get('su_kien')}",
        } for x in d["nhom_url"]])
        sections.append(f'<div class="sec"><h2>Nhóm URL theo dõi</h2>{_df_to_html_table(df_nu)}</div>')

    # Quét website
    q = d.get("quet")
    if q:
        dem = q["dem"]
        q_cards = f"""
        <div class="cards">
          <div class="card"><div class="lbl">Bản quét</div><div class="val">#{q['run_id']}</div><div class="delta">{q['so_url']} URL</div></div>
          <div class="card"><div class="lbl">🔴 Lỗi đỏ</div><div class="val">{dem['loi']}</div></div>
          <div class="card"><div class="lbl">🟡 Cảnh báo</div><div class="val">{dem['canh_bao']}</div></div>
          <div class="card"><div class="lbl">🔵 Ghi nhận</div><div class="val">{dem['thong_tin']}</div></div>
        </div>
        """
        moi_df = pd.DataFrame([{"Mức độ": t["muc_do"], "Vấn đề mới": t["ten"], "Số URL": len(t["urls"]), "URL": ", ".join(t["urls"][:6])} for t in q.get("moi", [])])
        sections.append(f'<div class="sec"><h2>Quét kỹ thuật Website</h2>{q_cards}<h3>Vấn đề mới phát sinh</h3>{_df_to_html_table(moi_df)}</div>')

    if loai == "thang" and d.get("geo"):
        gm = d["geo"]
        geo_cards = f"""
        <div class="cards">
          <div class="card"><div class="lbl">Điểm sẵn sàng GEO</div><div class="val">{_esc(gm.get('geoScore', '–'))}/100</div></div>
          <div class="card"><div class="lbl">Phiên từ công cụ AI (GA4)</div><div class="val">{_fmt_num(gm.get('aiVisits'))}</div></div>
          <div class="card"><div class="lbl">Nhấp Google (GSC)</div><div class="val">{_fmt_num(gm.get('gscClicks'))}</div></div>
        </div>
        """
        gv_html = ""
        if d.get("geo_viec"):
            gv_df = pd.DataFrame([{"Mức độ": v["muc_do"], "URL": v["url"], "Vấn đề": v["van_de"], "Việc cần làm": v["hanh_dong"]} for v in d["geo_viec"]])
            gv_html = f"<h3>Việc cần làm tối ưu GEO</h3>{_df_to_html_table(gv_df)}"
        sections.append(f'<div class="sec"><h2>Kiểm toán & Số liệu GEO tháng</h2>{geo_cards}{gv_html}</div>')

    badges_list = [f"Loại: Báo cáo {loai_ten}", f"Kỳ: {ky_str}", f"Trạng thái: {tt_nhan}"]
    if d.get("tao_bu"):
        badges_list.append("Tạo bù ngày tắt máy")
    badges_list.append(f"Xuất lúc: {datetime.now():%d/%m/%Y %H:%M}")
    return _wrap_html_doc(
        title=f"Báo cáo SEO {loai_ten} ({ky_str}) – {site_name}",
        subtitle=f"Tóm tắt: {rep.get('tom_tat') or ''}",
        badges=badges_list,
        sections_html="".join(sections),
    )


def bao_cao_ky_sang_excel(rep: dict) -> bytes:
    """Chuyển một bản ghi báo cáo trong `📑 Báo cáo` thành file Excel nhiều sheet."""
    d = rep["du_lieu"]
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        if d.get("nguon"):
            pd.DataFrame(d["nguon"]).to_excel(writer, sheet_name="Nguon_Du_Lieu", index=False)
        if d.get("viec"):
            pd.DataFrame(d["viec"]).to_excel(writer, sheet_name="Viec_Nen_Lam", index=False)
        g = d.get("google") or {}
        if g.get("tang") or g.get("giam"):
            pd.DataFrame((g.get("tang") or []) + (g.get("giam") or [])).to_excel(writer, sheet_name="Trang_GSC", index=False)
        if d.get("tu_khoa"):
            pd.DataFrame([{
                "Bộ": b["ten"], "Thị trường": b["thi_truong"],
                "Có số": b["tom_tat"]["cur"]["co_so"], "Tổng": b["tom_tat"]["n"],
                "Đạt": b["tom_tat"]["cur"]["dat"], "Vị trí TB": b["tom_tat"]["cur"]["vi_tri"],
                "Lượt nhấp": b["tom_tat"]["cur"]["clicks"],
            } for b in d["tu_khoa"]]).to_excel(writer, sheet_name="Bo_Tu_Khoa", index=False)
        if d.get("nhom_url"):
            pd.DataFrame([{
                "Nhóm": x["ten"], "Thị trường": x["thi_truong"],
                "URL có số": x["tom_tat"]["cur"]["co_so"], "Tổng URL": x["tom_tat"]["n"],
                "Đạt": x["tom_tat"]["cur"]["dat"], "Lượt nhấp": x["tom_tat"]["cur"]["clicks"],
                "Hiển thị": x["tom_tat"]["cur"]["impressions"],
                "Sự kiện chính (GA4)": x["tom_tat"]["cur"].get("su_kien"),
            } for x in d["nhom_url"]]).to_excel(writer, sheet_name="Nhom_URL", index=False)
        q = d.get("quet") or {}
        if q.get("moi"):
            pd.DataFrame([{"Mức độ": t["muc_do"], "Loại vấn đề": t["ten"], "Số URL": len(t["urls"]), "URL": ", ".join(t["urls"])}
                          for t in q["moi"]]).to_excel(writer, sheet_name="Van_De_Moi", index=False)
        if d.get("geo"):
            pd.DataFrame([d["geo"]]).to_excel(writer, sheet_name="GEO_Thang", index=False)
        if not writer.sheets:
            pd.DataFrame([{"Tóm tắt": rep.get("tom_tat") or "Báo cáo trống"}]).to_excel(writer, sheet_name="Tong_Quan", index=False)
    return buf.getvalue()


# ============================================================== 2. Trình ghép Báo cáo đa trang (Multi-page Report Builder)
def tao_bao_cao_ghep(cac_phan: list[str], cur_range=None, prev_range=None, cfg=None, site="live", tieu_de_rieng="", ghi_chu_mo_dau="") -> tuple[str, bytes]:
    """Ghép kết quả của nhiều trang được chọn trong `cac_phan` thành:
    - `html_str`: Trang báo cáo HTML tổng hợp (có nút In / Lưu PDF nhanh cho sếp).
    - `excel_bytes`: File Excel tổng hợp nhiều sheet tương ứng với từng phần đã chọn.
    """
    from . import store
    from .core import cwv_latest
    from .cwv import worst_rating
    from .google_data import analyze
    from .google_sync import build_data, data_bounds

    cfg = cfg or load_config()
    base = site_base(cfg, site)
    site_name = (cfg.get("sites", {}).get(site, {}).get("ten") or base or "Website").strip()
    first_d, last_d = data_bounds()
    if not cur_range:
        if last_d:
            cur_range = (last_d - timedelta(days=27), last_d)
            prev_range = (cur_range[0] - timedelta(days=28), cur_range[0] - timedelta(days=1))
        else:
            today = date.today()
            cur_range = (today - timedelta(days=27), today)
            prev_range = None

    runs = [r for r in store.list_runs(site=site, limit=20) if r["mode"] == "full"]
    latest_run = store.get_run(runs[0]["id"]) if runs else None
    prev_run = store.get_run(runs[1]["id"]) if len(runs) > 1 else None

    html_sections = []
    excel_sheets = {}

    if ghi_chu_mo_dau.strip():
        html_sections.append(
            f'<div class="sec"><h2>Tóm tắt điều hành (Executive Summary)</h2>'
            f'<p style="white-space:pre-line;margin:0">{_esc(ghi_chu_mo_dau.strip())}</p></div>'
        )

    # 1. Tổng quan
    if "tong_quan" in cac_phan:
        sc = tq.so_chinh()
        g_ov, a_ov = sc.get("gsc"), sc.get("ga4")
        c_clk = g_ov["cur"]["clicks"] if g_ov else "–"
        c_pos = f"{g_ov['cur']['position']:.1f}" if (g_ov and g_ov["cur"].get("position")) else "–"
        c_sk = a_ov["cur"]["su_kien"] if a_ov else "–"
        dem_iss = vd.dem_muc(vd.loc(latest_run["issues"])) if latest_run else {"loi": 0, "canh_bao": 0, "thong_tin": 0}
        ov_cards = f"""
        <div class="cards">
          <div class="card"><div class="lbl">Lượt nhấp (7 ngày)</div><div class="val">{_fmt_num(c_clk)}</div></div>
          <div class="card"><div class="lbl">Vị trí TB (7 ngày)</div><div class="val">{c_pos}</div></div>
          <div class="card"><div class="lbl">Sự kiện CTA (GA4 7d)</div><div class="val">{_fmt_num(c_sk)}</div></div>
          <div class="card"><div class="lbl">🔴 Lỗi Website</div><div class="val">{dem_iss['loi']}</div><div class="delta">🟡 {dem_iss['canh_bao']} cảnh báo</div></div>
        </div>
        """
        html_sections.append(f'<div class="sec"><h2>1. Tổng quan Sức khoẻ SEO</h2>{ov_cards}</div>')
        excel_sheets["Tong_Quan"] = pd.DataFrame([{
            "Chỉ số": "Tổng quan 7 ngày", "Lượt nhấp GSC": c_clk, "Vị trí TB": c_pos,
            "Sự kiện chính GA4": c_sk, "Lỗi đỏ Website": dem_iss["loi"], "Cảnh báo Website": dem_iss["canh_bao"],
        }])

    # 2. Search Console & GA4
    if ("gsc_ga4" in cac_phan or "google_gsc_ga4" in cac_phan) and last_d:
        gdata = build_data(cfg, cur_range, prev_range)
        an = analyze(gdata, cfg, crawl_run=latest_run)
        tc, tp = an["tong"]["cur"], an["tong"]["prev"]
        g_cards = f"""
        <div class="cards">
          <div class="card"><div class="lbl">Lượt nhấp ({cur_range[0]:%d/%m}–{cur_range[1]:%d/%m})</div><div class="val">{_fmt_num(tc['clicks'])}</div><div class="delta">Kỳ trước: {_fmt_num(tp['clicks'])}</div></div>
          <div class="card"><div class="lbl">Lượt hiển thị</div><div class="val">{_fmt_num(tc['impressions'])}</div><div class="delta">Kỳ trước: {_fmt_num(tp['impressions'])}</div></div>
          <div class="card"><div class="lbl">CTR %</div><div class="val">{tc['ctr']*100:.1f}%</div></div>
          <div class="card"><div class="lbl">Vị trí TB</div><div class="val">{tc['position']:.1f}</div></div>
          <div class="card"><div class="lbl">Tổng người dùng (GA4)</div><div class="val">{_fmt_num(an['tong'].get('ga4_users', '–'))}</div></div>
          <div class="card"><div class="lbl">Phiên Organic (GA4)</div><div class="val">{_fmt_num(an['tong'].get('organic', '–'))}</div></div>
          <div class="card"><div class="lbl">Sự kiện quan trọng (GA4)</div><div class="val">{_fmt_num(int(round(an['tong'].get('ga4_key_events', 0)))) if 'ga4_key_events' in an['tong'] else '–'}</div></div>
          <div class="card"><div class="lbl">Tổng số sự kiện (GA4)</div><div class="val">{_fmt_num(an['tong'].get('ga4_events', '–'))}</div></div>
          <div class="card"><div class="lbl">Phiên AI tạo sinh (GA4)</div><div class="val">{_fmt_num(an['tong'].get('ai', '–'))}</div></div>
          <div class="card"><div class="lbl">URL được AI trích dẫn</div><div class="val">{_fmt_num(an['tong'].get('ai_urls', '–'))}</div></div>
        </div>
        """
        df_top_pages = pd.DataFrame([{
            "Trang": r["path"], "Lượt nhấp": r["clicks"], "Nhấp kỳ trước": r["clicks_truoc"],
            "Lượt hiển thị": r["impressions"], "Vị trí TB": round(r["position"], 1) if r.get("position") else None,
        } for r in an["pages"][:25]])
        df_co_hoi = pd.DataFrame([{
            "Từ khoá cơ hội (Top 8–20)": k["tu_khoa"], "Trang đích": k["trang_chinh"],
            "Vị trí": round(k["vi_tri_trang"] or k["position"], 1), "Lượt hiển thị": k["impressions"],
        } for k in an["co_hoi"][:20]])
        html_sections.append(
            f'<div class="sec"><h2>Search Console & GA4 ({cur_range[0]:%d/%m/%Y} → {cur_range[1]:%d/%m/%Y})</h2>'
            f'{g_cards}<h3>Top Trang nhận lưu lượng từ Google</h3>{_df_to_html_table(df_top_pages, 20)}'
            f'<h3>Cơ hội đẩy lên Top 10 (Vị trí 8–20)</h3>{_df_to_html_table(df_co_hoi, 15)}</div>'
        )
        excel_sheets["GSC_Trang"] = df_top_pages
        if not df_co_hoi.empty:
            excel_sheets["GSC_Co_Hoi"] = df_co_hoi

    # 2a. Ý định tìm kiếm (Search Intent)
    if "search_intent" in cac_phan and last_d:
        from . import search_intent as si_mod
        from .excel import search_intent_detail_table, search_intent_mismatch_table, search_intent_summary_table
        si_res = si_mod.phan_tich_intent(cur_range, prev_range, cfg=cfg)
        if si_res.get("co_du_lieu"):
            by_i = {r["ma"]: r for r in si_res["tong_hop"]}
            si_cards = '<div class="cards">' + "".join(
                f'<div class="card"><div class="lbl">{_html.escape(r["ngan"])}</div>'
                f'<div class="val">{_fmt_num(r["clicks"])} nhấp</div>'
                f'<div class="delta">{_fmt_num(r["impressions"])} hiển thị · {r["so_tu_khoa"]} từ khoá</div></div>'
                for r in si_res["tong_hop"]
            ) + '</div>'
            df_si_sum = search_intent_summary_table(si_res, has_prev=bool(prev_range))
            df_si_lech = search_intent_mismatch_table(si_res, limit=25)
            df_si_det = search_intent_detail_table(si_res, limit=100)
            extra_si = (
                f'<h3>Cảnh báo Lệch Intent ({len(si_res["lech_intent"])} từ khoá)</h3>'
                f'{_df_to_html_table(df_si_lech, 20)}'
                if not df_si_lech.empty else ""
            )
            html_sections.append(
                f'<div class="sec"><h2>Ý định tìm kiếm – Search Intent ({cur_range[0]:%d/%m/%Y} → {cur_range[1]:%d/%m/%Y})</h2>'
                f'{si_cards}<h3>Phân bổ theo 4 nhóm Ý định</h3>{_df_to_html_table(df_si_sum, 10)}{extra_si}</div>'
            )
            excel_sheets["Intent_Tong_Hop"] = df_si_sum
            if not df_si_lech.empty:
                excel_sheets["Intent_Lech"] = df_si_lech
            if not df_si_det.empty:
                excel_sheets["Intent_Chi_Tiet"] = df_si_det

    # 2b. AI tạo sinh & URL được AI trích dẫn
    if "ai_tao_sinh" in cac_phan and last_d:
        from . import ai_tao_sinh as ats_mod
        from .excel import ai_cited_urls_table, ai_platforms_table, ai_snippet_opps_table, ai_zero_click_table
        gdata_ai = build_data(cfg, cur_range, prev_range)
        an_ai = analyze(gdata_ai, cfg, crawl_run=latest_run)
        has_prev_ai = bool(prev_range)
        ai_res_g = ats_mod.phan_tich_ai_tao_sinh(gdata_ai, an_ai, cfg=cfg, crawl_run=latest_run, has_compare=has_prev_ai)
        t_ai = ai_res_g["tong"]
        co_mr_ai = bool(ai_res_g.get("co_mo_rong"))
        ai_cards_h = f"""
        <div class="cards">
          <div class="card"><div class="lbl">Phiên từ AI tạo sinh</div><div class="val">{_fmt_num(t_ai['sessions'])}</div></div>
          <div class="card"><div class="lbl">Người dùng từ AI</div><div class="val">{_fmt_num(t_ai['users'])}</div></div>
          <div class="card"><div class="lbl">URL được AI trích dẫn</div><div class="val">{_fmt_num(t_ai['so_url'])}</div></div>
          <div class="card"><div class="lbl">Nền tảng AI dẫn khách</div><div class="val">{_fmt_num(t_ai['so_nen_tang'])}</div></div>
          <div class="card"><div class="lbl">Nghi Zero-click / AIO</div><div class="val">{_fmt_num(t_ai.get('so_nghi_zero_click', 0))}</div></div>
          <div class="card"><div class="lbl">Cơ hội Đoạn trích</div><div class="val">{_fmt_num(t_ai.get('so_co_hoi_doan_trich', 0))}</div></div>
        </div>
        """
        df_ai_u = ai_cited_urls_table(ai_res_g, has_prev=has_prev_ai, co_mo_rong=co_mr_ai)
        df_ai_p = ai_platforms_table(ai_res_g, has_prev=has_prev_ai, co_mo_rong=co_mr_ai)
        df_ai_zc = ai_zero_click_table(ai_res_g, has_prev=has_prev_ai)
        df_ai_sn = ai_snippet_opps_table(ai_res_g)
        extra_ai_h = ""
        if not df_ai_zc.empty:
            extra_ai_h += f'<h3>Từ khoá Top 1–5 nghi bị AI Overviews / Zero-click hút nhấp</h3>{_df_to_html_table(df_ai_zc, 15)}'
        if not df_ai_sn.empty:
            extra_ai_h += f'<h3>Cơ hội tối ưu chiếm Đoạn trích (Featured Snippet & AI Overviews)</h3>{_df_to_html_table(df_ai_sn, 15)}'
        html_sections.append(
            f'<div class="sec"><h2>AI tạo sinh & URL được AI trích dẫn ({cur_range[0]:%d/%m/%Y} → {cur_range[1]:%d/%m/%Y})</h2>'
            f'{ai_cards_h}<h3>Danh sách URL được AI trích dẫn (GA4)</h3>{_df_to_html_table(df_ai_u, 25)}'
            f'<h3>Hiệu quả theo Nền tảng AI</h3>{_df_to_html_table(df_ai_p, 15)}{extra_ai_h}</div>'
        )
        if not df_ai_u.empty:
            excel_sheets["URL_AI_Trich_Dan"] = df_ai_u
        if not df_ai_p.empty:
            excel_sheets["Nen_Tang_AI"] = df_ai_p
        if not df_ai_zc.empty:
            excel_sheets["Nghi_Zero_Click_AIO"] = df_ai_zc
        if not df_ai_sn.empty:
            excel_sheets["Co_Hoi_Doan_Trich"] = df_ai_sn

    # 3. Suy giảm nội dung (Content Decay)
    if "suy_giam" in cac_phan and last_d:
        dc = sg.phan_tich_decay(cfg, so_ngay_moi_ky=14, end_date=cur_range[1], crawl_run=latest_run)
        df_dc = pd.DataFrame([{
            "Trang": r["path"], "Nhấp (Kỳ 1 → 2 → 3)": r["xu_huong_nhap"],
            "Hiển thị (Kỳ 1 → 2 → 3)": r["xu_huong_hien_thi"],
            "Vị trí TB": r["xu_huong_vi_tri"], "Dấu hiệu suy giảm": r["ly_do"],
        } for r in dc.get("trang", [])])
        html_sections.append(
            f'<div class="sec"><h2>Phát hiện sớm Suy giảm nội dung – Content Decay ({len(df_dc)} trang)</h2>'
            f'{_df_to_html_table(df_dc, 25)}</div>'
        )
        if not df_dc.empty:
            excel_sheets["Content_Decay"] = df_dc

    # 4. Ma trận Cụm chủ đề (Topic Cluster)
    if "topic_cluster" in cac_phan:
        clusters = ccd.list_clusters()
        tc_rows = []
        for c in clusters:
            an_c = ccd.phan_tich_cum(c, cur_range, prev_range, latest_run)
            cu_u = an_c["tom_tat_url"]["cur"]
            lk_i = an_c["lien_ket"]
            tc_rows.append({
                "Chủ đề (Topic Cluster)": c["ten"],
                "Bài Pillar": ", ".join(c["pillars"]) or "–",
                "URL Danh mục (Category)": ", ".join(c["categories"]) or "–",
                "Số bài Cluster": c["so_cluster"],
                "Link Cluster → Pillar": f"{lk_i['da_link_pillar']}/{lk_i['so_cluster']}" if lk_i["so_cluster"] else "–",
                "Lượt nhấp (Cụm)": cu_u["clicks"],
                "Lượt hiển thị (Cụm)": cu_u["impressions"],
                "Vị trí TB": round(cu_u["vi_tri"], 1) if cu_u["vi_tri"] else None,
                "Sự kiện CTA (GA4)": cu_u["su_kien"],
            })
        df_tc = pd.DataFrame(tc_rows)
        html_sections.append(
            f'<div class="sec"><h2>Ma trận Cụm chủ đề – Topic Cluster ({len(df_tc)} chủ đề)</h2>'
            f'{_df_to_html_table(df_tc, 40)}</div>'
        )
        if not df_tc.empty:
            excel_sheets["Topic_Clusters"] = df_tc

    # 5. Bộ từ khoá mục tiêu
    if "tu_khoa" in cac_phan and last_d:
        tk_rows = []
        for bo in tk.list_sets():
            kws = tk.list_keywords(bo["id"])
            if not kws:
                continue
            st_k = tk.stats(cur_range, prev_range, kws, bo["thi_truong"])
            sm_k = tk.tom_tat_bo(st_k, bo["muc_tieu"])
            tk_rows.append({
                "Bộ từ khoá": bo["ten"], "Thị trường": tt.ten(bo["thi_truong"]),
                "Số từ khoá": sm_k["n"], f"Đạt Top {bo['muc_tieu']}": sm_k["cur"]["dat"],
                "Top 3": sm_k["cur"]["top3"],
                "Vị trí TB": round(sm_k["cur"]["vi_tri"], 1) if sm_k["cur"]["vi_tri"] else None,
                "Lượt nhấp": sm_k["cur"]["clicks"],
            })
        df_tk = pd.DataFrame(tk_rows)
        html_sections.append(f'<div class="sec"><h2>Bộ từ khoá mục tiêu ({len(df_tk)} bộ)</h2>{_df_to_html_table(df_tk)}</div>')
        if not df_tk.empty:
            excel_sheets["Bo_Tu_Khoa"] = df_tk

    # 6. Nhóm URL theo dõi
    if "nhom_url" in cac_phan and last_d:
        nu_rows = []
        for grp in tdu.list_groups():
            pths = tdu.list_urls(grp["id"])
            if not pths:
                continue
            st_u = tdu.stats(pths, cur_range, prev_range, grp["thi_truong"])
            sm_u = tdu.tom_tat(st_u, grp["muc_tieu"])
            cu = sm_u["cur"]
            nu_rows.append({
                "Nhóm URL": grp["ten"], "Thị trường": tt.ten(grp["thi_truong"]),
                "Số URL": sm_u["n"], "Lượt nhấp": cu["clicks"], "Lượt hiển thị": cu["impressions"],
                "Vị trí TB": round(cu["vi_tri"], 1) if cu["vi_tri"] else None,
                "Sự kiện CTA (GA4)": cu["su_kien"],
                "Thời gian TB": tdu.fmt_thoi_gian(cu["thoi_gian_tb"]) if cu.get("phien") else "–",
            })
        df_nu = pd.DataFrame(nu_rows)
        html_sections.append(f'<div class="sec"><h2>Nhóm URL theo dõi ({len(df_nu)} nhóm)</h2>{_df_to_html_table(df_nu)}</div>')
        if not df_nu.empty:
            excel_sheets["Nhom_URL"] = df_nu

    # 7. Sức khoẻ kỹ thuật & Vấn đề Website
    if ("website" in cac_phan or "website_van_de" in cac_phan) and latest_run:
        cur_iss = vd.loc(latest_run["issues"])
        prev_iss = vd.loc(prev_run["issues"]) if prev_run else None
        types = [t for t in vd.tong_hop(cur_iss, prev_iss) if t["so_url"]]
        df_iss = pd.DataFrame([{
            "Mức độ": t["muc_do"].upper(), "Nhóm": t["nhom"], "Vấn đề": t["ten"],
            "Số URL bị ảnh hưởng": t["so_url"], "Cách sửa": t["cach_sua"],
        } for t in types])
        html_sections.append(
            f'<div class="sec"><h2>Sức khoẻ kỹ thuật & On-page Website (Bản quét #{latest_run["id"]} · {len(latest_run["pages"])} URL)</h2>'
            f'{_df_to_html_table(df_iss, 30)}</div>'
        )
        if not df_iss.empty:
            excel_sheets["Van_De_Website"] = df_iss

    # 8. Tốc độ Core Web Vitals
    if "toc_do" in cac_phan:
        cur_c, _ = cwv_latest(site)
        if cur_c and cur_c.get("results"):
            ok_r = [r for r in cur_c["results"] if "loi" not in r]
            df_cwv = pd.DataFrame([{
                "Trang": r["path"], "Thiết bị": r["thiet_bi"], "Điểm": r.get("score"),
                "LCP (ms)": round(r["lcp"]) if r.get("lcp") else None,
                "CLS": round(r["cls"], 3) if r.get("cls") is not None else None,
                "TBT (ms)": round(r["tbt"]) if r.get("tbt") is not None else None,
                "Đánh giá": worst_rating(r),
            } for r in ok_r])
            html_sections.append(f'<div class="sec"><h2>Tốc độ Core Web Vitals ({len(df_cwv)} lượt đo)</h2>{_df_to_html_table(df_cwv, 30)}</div>')
            if not df_cwv.empty:
                excel_sheets["Toc_Do_CWV"] = df_cwv

    # 8b. Kiểm toán & Tối ưu GEO (AI Search)
    if "geo" in cac_phan:
        from . import geo as geo_mod
        m_str = f"{cur_range[1].year}-{cur_range[1].month:02d}"
        gd_ghep = geo_mod.phan_tich_geo(cfg, month=m_str, crawl_run=latest_run)
        gm_m = gd_ghep.get("metrics") or {}
        geo_cards_h = f"""
        <div class="cards">
          <div class="card"><div class="lbl">Điểm sẵn sàng GEO</div><div class="val">{_esc(gm_m.get('geoScore', '–'))}/100</div></div>
          <div class="card"><div class="lbl">Phiên từ công cụ AI (GA4)</div><div class="val">{_fmt_num(gm_m.get('aiVisits'))}</div></div>
          <div class="card"><div class="lbl">Lượt nhấp Google (GSC)</div><div class="val">{_fmt_num(gm_m.get('gscClicks'))}</div></div>
        </div>
        """
        df_geo_ck = pd.DataFrame([{
            "Hạng mục GEO": r["hang_muc"],
            "Trạng thái": {"done": "Đạt chuẩn", "part": "Cần tối ưu", "todo": "Chưa đạt"}.get(r["trang_thai"], r["trang_thai"]),
            "Hiện trạng": r["hien_trang"],
            "Hướng dẫn tối ưu": r["goi_y"],
        } for r in gd_ghep.get("checklist_rows", [])])
        html_sections.append(f'<div class="sec"><h2>Kiểm toán & Tối ưu GEO (AI Search)</h2>{geo_cards_h}{_df_to_html_table(df_geo_ck, 20)}</div>')
        if not df_geo_ck.empty:
            excel_sheets["Kiem_Toan_GEO"] = df_geo_ck

    # 9. Nhật ký tối ưu SEO
    if "nhat_ky" in cac_phan or "nhat_ky_seo" in cac_phan:
        mocs = nk.tat_ca_moc(site=site, bao_gom_tu_dong=True)[:30]
        nk_rows = []
        for m_ in mocs:
            ev = nk.danh_gia_truoc_sau(m_["ngay"], url=m_.get("url") or "", so_ngay=14, last_date=last_d)
            kq = "Chờ số liệu" if (not ev or ev["trang_thai"] == "chua_co_sau") else (
                f"{ev['truoc']['clicks']} → {ev['sau']['clicks']} ({ev['chenh_clicks']:+d} nhấp)"
            )
            nk_rows.append({
                "Ngày": m_["ngay"], "Nguồn": m_["nguon_nhan"], "URL": m_.get("url") or "Toàn site",
                "Hạng mục": m_.get("hang_muc") or "", "Nội dung tối ưu": m_["mo_ta"],
                "Hiệu quả 14d Trước → Sau": kq,
            })
        df_nk = pd.DataFrame(nk_rows)
        html_sections.append(f'<div class="sec"><h2>Nhật ký tối ưu SEO & Đánh giá Trước/Sau</h2>{_df_to_html_table(df_nk, 25)}</div>')
        if not df_nk.empty:
            excel_sheets["Nhat_Ky_SEO"] = df_nk

    title = (tieu_de_rieng or "").strip() or f"Báo cáo Tổng hợp SEO – {site_name}"
    ky_lbl = f"{cur_range[0]:%d/%m/%Y} → {cur_range[1]:%d/%m/%Y}"
    html_out = _wrap_html_doc(
        title=title,
        subtitle=f"Báo cáo ghép {len(cac_phan)} chuyên mục · Kỳ phân tích: {ky_lbl}",
        badges=[f"Website: {site_name}", f"Kỳ: {ky_lbl}", f"Số phần: {len(cac_phan)}", f"Xuất lúc: {datetime.now():%d/%m/%Y %H:%M}"],
        sections_html="".join(html_sections),
    )

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        if not excel_sheets:
            pd.DataFrame([{"Ghi chú": "Báo cáo trống"}]).to_excel(writer, sheet_name="Bao_Cao", index=False)
        else:
            for sh_name, df_sh in excel_sheets.items():
                df_sh.to_excel(writer, sheet_name=sh_name[:31], index=False)
    return {
        "html": html_out,
        "excel_bytes": buf.getvalue(),
        "tieu_de": title,
        "ky_nhan": ky_lbl,
    }


def _wrap_html_doc(title, subtitle, badges, sections_html):
    badges_html = "".join(f'<span class="badge">{_esc(b)}</span>' for b in (badges or []))
    return f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>{_esc(title)}</title>
  <style>{_HTML_CSS}</style>
</head>
<body>
  <div class="wrap">
    <div class="header">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px">
        <div>
          <h1>{_esc(title)}</h1>
          <p class="sub">{_esc(subtitle)}</p>
        </div>
        <button class="no-print" onclick="window.print()" style="background:#fff;color:#0f172a;border:0;padding:8px 14px;border-radius:8px;font-weight:600;cursor:pointer;font-size:12.5px">In / Lưu PDF</button>
      </div>
      <div class="badges">{badges_html}</div>
    </div>
    {sections_html}
    <div class="footer">Báo cáo được trích xuất tự động từ Công cụ Quản trị & Kiểm toán SEO nội bộ.</div>
  </div>
</body>
</html>"""
