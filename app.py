"""Giao diện web của công cụ SEO – chạy bằng MO-CONG-CU-SEO.bat (mở http://localhost:8501)."""
import os
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from datetime import datetime, timedelta
from html import escape as html_escape
import io
from urllib.parse import quote, urlparse

import pandas as pd
import streamlit as st

from seo import du_an, store
from seo.checks import MUC_DO_TEN
from seo.config import CONFIG_PATH, REPORT_DIR, ROOT, load_config, site_base
from seo.charts import daily_chart, history_chart
from seo.core import (BusyError, compare_runs, cwv_all_pages, cwv_latest, google_index, google_index_one, google_index_paths, google_search,
                      latest_full_crawl, measure_cwv, parse_url_list, scan)
from seo import url_moi
from seo import van_de as vd
from seo import thi_truong as tt
from seo import theo_doi_url as tdu
from seo import ghi_chu_thay_doi as gctd
from seo import lien_ket as lk
from seo.cwv import (DANH_GIA, NGUONG, TEN_CHI_SO, THIET_BI, cwv_issues, fmt, rate, source_in_use,
                     worst_rating)
from seo.diff import DIFF_TEN
from seo.excel import (ai_table, changes_table, ctr_table, cwv_table, export_cwv, export_google, export_run,
                       ga4_channels_table, ga4_organic_table, gsc_keywords_table, gsc_pages_table, images_table,
                       index_table, issues_table, pages_table, tranh_table)
from seo.google_api import GoogleError, check_connection
from seo.google_api import settings as gsettings
import json

from seo import tu_dong
from seo.google_sync import PRESETS, SO_SANH, compare_range, data_bounds, preset_range, series
from seo.google_sync import status as sync_status
from seo.google_sync import sync as google_sync
from seo.cau_truc import tree_rows
from seo.google_sync import page_ga4_series, page_keywords, page_series
from seo.theo_trang import bucket, timeline
from seo import tu_khoa as tk
from seo import onpage as op
from seo import geo
from seo.vi_en import pairs as vi_en_pairs
from seo.google_sync import page_clicks
from seo.phan_loai import LOAI, loai_trang, ngon_ngu
from seo.vi_en import compare_rows, vi_en_checks
from seo.google_data import analyze, gcfg, index_issues, page_queries, sort_issues

THEME_LIGHT = {
    "theme.base": "light",
    "theme.primaryColor": "#2563eb",
    "theme.backgroundColor": "#f5f7fb",
    "theme.secondaryBackgroundColor": "#eceff5",
    "theme.textColor": "#1e293b",
    "theme.linkColor": "#2563eb",
    "theme.borderColor": "#dfe4ec",
    "theme.dataframeBorderColor": "#e6eaf0",
    "theme.dataframeHeaderBackgroundColor": "#f1f4f9",
    "theme.sidebar.backgroundColor": "#ffffff",
    "theme.sidebar.secondaryBackgroundColor": "#f1f4f9",
    "theme.sidebar.borderColor": "#e6eaf0",
}
THEME_DARK = {
    "theme.base": "dark",
    "theme.primaryColor": "#3b82f6",
    "theme.backgroundColor": "#0f172a",
    "theme.secondaryBackgroundColor": "#1e293b",
    "theme.textColor": "#e2e8f0",
    "theme.linkColor": "#7db4ff",
    "theme.borderColor": "#2a3750",
    "theme.dataframeBorderColor": "#273349",
    "theme.dataframeHeaderBackgroundColor": "#172036",
    "theme.sidebar.backgroundColor": "#0b1222",
    "theme.sidebar.secondaryBackgroundColor": "#172036",
    "theme.sidebar.borderColor": "#1f2a40",
}


def apply_streamlit_theme(mode):
    opts = THEME_DARK if mode == "dark" else THEME_LIGHT
    changed = False
    for k, v in opts.items():
        if st._config.get_option(k) != v:
            st._config.set_option(k, v)
            changed = True
    return changed


du_an.kich_hoat()
st.set_page_config(page_title="Công cụ theo dõi SEO", page_icon="🔍", layout="wide")

st.html("<style>" + (Path(__file__).parent / "giao-dien.css").read_text(encoding="utf-8") + "</style>")
# Gắn html[data-hdr-theme] = light | dark theo nút chuyển chế độ Sáng/Tối ở thanh bên (hoặc màu nền hệ thống)
st.html("""<script>
(() => {
  try {
    window.localStorage.removeItem("stActiveTheme");
    window.localStorage.removeItem("stActiveTheme-" + window.location.pathname);
    window.localStorage.removeItem("stActiveTheme-" + window.location.pathname + "-v2");
  } catch (e) {}
  const apply = () => {
    if (window.__hdrUserTheme) {
      if (document.documentElement.dataset.hdrTheme !== window.__hdrUserTheme) {
        document.documentElement.dataset.hdrTheme = window.__hdrUserTheme;
      }
      return;
    }
    const app = document.querySelector('[data-testid="stApp"]');
    if (!app) return;
    const c = (getComputedStyle(app).backgroundColor.match(/\\d+/g) || [255, 255, 255]).map(Number);
    const mode = (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) < 128 ? "dark" : "light";
    if (document.documentElement.dataset.hdrTheme !== mode) document.documentElement.dataset.hdrTheme = mode;
  };
  if (!window.__hdrTheme) window.__hdrTheme = setInterval(apply, 500);
  apply();
})();
// Bảng đặt chiều cao cố định thì khi bấm ⛶ mở rộng, Streamlit vẫn giữ chiều cao đó (vẫn phải cuộn).
// Gắn data-hdr-fs="1" lên khung đang mở rộng (position: fixed) để CSS cho bảng giãn hết màn hình.
(() => {
  if (window.__hdrFs) return;
  const mark = () => document.querySelectorAll('[data-testid="stFullScreenFrame"]').forEach(f => {
    const on = getComputedStyle(f).position === "fixed";
    if (on && f.dataset.hdrFs !== "1") f.dataset.hdrFs = "1";
    else if (!on && f.dataset.hdrFs) delete f.dataset.hdrFs;
  });
  window.__hdrFs = new MutationObserver(() => requestAnimationFrame(mark));
  window.__hdrFs.observe(document.body, { attributes: true, attributeFilter: ["style"] });
  mark();
})();
</script>""", unsafe_allow_javascript=True)

cfg = load_config()
ACTIVE_BASE = site_base(cfg, "live") or "https://example.com"
ACTIVE_HOST = urlparse(ACTIVE_BASE).netloc or "website"
MODE_TEN = {"full": "Toàn bộ site", "nhanh": "Nhanh (trang chính)", "url": "Danh sách URL"}


def fmt_time(iso):
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M") if iso else ""


NGUON_TEN = {"tu_dong": "🤖 lịch tự động", "thu_cong": "👤 bấm tay"}


THU_TEN = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]


def ngay_than_thien(iso):
    """'Hôm nay 09:55' · 'Hôm qua 08:44' · 'Thứ Bảy 07/11 08:30' (trong 7 ngày) · '28/10/2026 08:30'."""
    if not iso:
        return "–"
    t = datetime.fromisoformat(str(iso)[:19])
    d = (datetime.now().date() - t.date()).days
    gio = f"{t:%H:%M}"
    if d == 0:
        return f"Hôm nay {gio}"
    if d == 1:
        return f"Hôm qua {gio}"
    if 1 < d < 7:
        return f"{THU_TEN[t.weekday()]} {t:%d/%m} {gio}"
    return f"{t:%d/%m/%Y} {gio}"


def ten_ban_quet(r, ngan=False):
    """Tên bản quét dễ đọc (người dùng duyệt 09/11): ngày giờ trước, số # mờ ở cuối.
    'Hôm nay 09:55 · Bấm tay · Toàn site · 64 URL  (#9)'; ngan=True bỏ số URL."""
    if not r:
        return "–"
    ai = {"tu_dong": "Tự động", "thu_cong": "Bấm tay"}.get(r.get("nguon"), "")
    kieu = {"full": "Toàn site", "nhanh": "Kiểm tra nhanh", "url": "Danh sách URL"}.get(r["mode"], r["mode"])
    parts = [ngay_than_thien(r["started"]), ai, kieu] + ([] if ngan else [f"{r['n_pages']} URL"])
    out = " · ".join(p for p in parts if p)
    if r.get("ghi_chu"):
        out += f" · 📌 {r['ghi_chu']}"
    return f"{out}  (#{r['id']})"


def run_label(r):
    return ten_ban_quet(r)


def _prefs_path():
    return store.DB_PATH.parent / "giao-dien.json"


def pref(key, default=None):
    """Lựa chọn giao diện đã lưu trên máy này (cột muốn xem, kỳ báo cáo…)."""
    try:
        return json.loads(_prefs_path().read_text(encoding="utf-8")).get(key, default)
    except (OSError, ValueError):
        return default


def remember(widget_key, pref_key, default, options):
    """Nạp lựa chọn đã lưu vào ô chọn MỘT lần khi mở trang (không truyền index/default → không trễ một nhịp)."""
    if widget_key not in st.session_state:
        v = pref(pref_key, default)
        st.session_state[widget_key] = v if v in options else default


def set_pref(key, value):
    p = _prefs_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if data.get(key) != value:
        data[key] = value
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


@st.cache_data(show_spinner=False)
def cached_run(run_id):
    return store.get_run(run_id)


def op_ban_quet(site_key):
    """(lần quét toàn bộ mới nhất, pages) dùng chấm on-page – None khi chưa quét."""
    full = [r for r in store.list_runs(site_key, limit=30) if r["mode"] == "full"]
    if not full:
        return None, {}
    run_ = cached_run(full[0]["id"])
    return run_, run_["pages"]


def op_cap_tat_ca():
    """Mọi cặp (từ khoá, trang đích) trong các bộ – để biết từ khoá có bị gán cho trang khác không."""
    return [(k["tu_khoa"], k["trang_dich"]) for b in tk.list_sets() for k in tk.list_keywords(b["id"]) if k.get("trang_dich")]


def op_ghi_chu_quet(run_):
    """Dòng nguồn cho phần on-page: lần quét nào + báo khi bản quét chưa có đoạn mở bài / anchor."""
    cu = not any("mo_bai" in r for r in run_["pages"].values())
    return (f"Nguồn: **Quét website** – lần quét toàn bộ #{run_['id']} ({fmt_time(run_['started'])})"
            + (" · ⚪ bản quét này chưa lưu đoạn mở bài và chữ neo link → 2 mục đó chờ lần quét sau (lịch 8:30 hằng sáng)"
               if cu else ""))


OP_COT = {"h1": "H1", "meta": "Meta", "mo_bai": "100 chữ đầu", "anchor": "Anchor", "alt": "Alt ảnh",
          "tranh": "Không tranh", "title": "Title (ghi nhận)", "url": "URL (ghi nhận)"}   # tên cột ngắn – bảng không cuộn ngang


def op_bang(results, bo_ten=None):
    """Bảng tóm tắt điểm on-page: mỗi dòng một cặp từ khoá ↔ trang."""
    rows = []
    for r in results:
        km = {m["ma"]: m["ket_qua"] for m in r["muc"]}
        d = {"Từ khoá": r["tu_khoa"]}
        if bo_ten is not None:
            d["Bộ"] = bo_ten.get(r["tu_khoa"], "")
        d.update({"Trang đích": r["path"] or "–",
                  "Trang lấy từ": {"dat": "đã đặt", "gsc": "Google đang xếp"}.get(r.get("nguon_trang"), ""),
                  "Điểm": op.nhan_diem(r)})
        for ma, ten in OP_COT.items():
            d[ten] = op.KQ_ICON.get(km.get(ma), "") if r["muc"] else ""
        d["Ghi chú"] = r.get("loi") or ""
        rows.append(d)
    return pd.DataFrame(rows)


def op_chi_tiet(r, key):
    """Chi tiết 6 mục + 2 mục ghi nhận của một cặp từ khoá ↔ trang."""
    if r.get("loi"):
        st.warning(r["loi"])
        return
    st.markdown(f"**{md_escape(r['tu_khoa'])}** → [{r['path']}]({cfg['sites'][site]['base'].rstrip('/')}{r['path']}) · "
                f"**{op.nhan_diem(r)}** mục đạt" + (" · trang này do Google đang xếp (chưa đặt trang đích)"
                                                   if r.get("nguon_trang") == "gsc" else ""))
    tinh = {m: d for m, _, d in op.MUC}
    show_table(pd.DataFrame([{
        "Mục": m["ten"],
        "Kết quả": (op.KQ_ICON[m["ket_qua"]] + " " + op.KQ_TEN[m["ket_qua"]]) if tinh[m["ma"]]
        else "🔵 " + ("Có từ khoá" if m["ket_qua"] == op.DAT else "Có đủ chữ" if m["ket_qua"] == op.GAN else "Không có"),
        "Hiện có": m["chi_tiet"], "Việc nên làm": m["goi_y"]} for m in r["muc"]]), key, hint=True,
        column_config={"Hiện có": st.column_config.TextColumn(width="large")})


@st.cache_data(show_spinner=False)
def excel_bytes(run_id, prev_id):
    run = store.get_run(run_id)
    changes, label = None, ""
    if prev_id:
        changes, _, _ = compare_runs(prev_id, run_id)
        label = f"lần quét #{prev_id}"
    path = export_run(run, changes, label)
    return path.name, path.read_bytes()


@st.cache_data(show_spinner=False)
def period_data(a, b, compare, sync_luc, prev_a="", prev_b=""):
    """Số liệu một kỳ (tính trên dữ liệu đã lưu theo ngày). sync_luc đổi → tính lại."""
    from datetime import date as _d
    custom_prev = (_d.fromisoformat(prev_a), _d.fromisoformat(prev_b)) if (compare == "Tuỳ chỉnh" and prev_a and prev_b) else None
    return google_search(cur=(_d.fromisoformat(a), _d.fromisoformat(b)), compare=compare, custom_prev=custom_prev, do_sync=False)


@st.cache_data(show_spinner=False)
def google_excel(a, b, compare, sync_luc, index_run_id, prev_a="", prev_b=""):
    data, an = period_data(a, b, compare, sync_luc, prev_a=prev_a, prev_b=prev_b)
    irun = store.get_google_run(index_run_id) if index_run_id else None
    idx = index_issues(irun["data"], load_config()) if irun else []
    path = export_google(data, an, irun["data"] if irun else None, idx)
    return path.name, path.read_bytes()


@st.cache_data(ttl=60, show_spinner=False)
def task_info():
    return tu_dong.task_status()


HD_NGUON = ("Mỗi nguồn trả **một loại số** và vào **một lúc khác nhau**:\n\n"
            "| Nguồn | Cho biết | Có số |\n|---|---|---|\n"
            "| **Quét website** | lỗi / cảnh báo trên trang, thay đổi giữa 2 lần quét | mỗi sáng, có ngay |\n"
            "| **Search Console** | nhấp, hiển thị, CTR, vị trí, từ khoá | mỗi sáng – Google **trễ 2–3 ngày** mới đủ số |\n"
            "| **GA4** | phiên truy cập, sự kiện chính (cta_click), khách từ AI | mỗi sáng – có tới **hôm qua** |\n"
            "| **PageSpeed** | điểm tốc độ, LCP, CLS, INP | trang chính mỗi tuần, toàn bộ mỗi tháng |\n"
            "| **Index (Google)** | trang đã / chưa được Google index | mỗi tuần; URL mới mỗi sáng |\n\n"
            "Trạng thái: 🟢 **Đủ** · 🟡 **Đang cập nhật** (còn ngày chưa đủ số) · 🔴 **Cũ** (lâu chưa lấy – xem lịch "
            "tự động) · ⚪ **Chưa có**.")


def nguon_panel(key, chi=None):
    """Dải thẻ 'Tình trạng dữ liệu': mỗi nguồn – có số tới ngày nào – trạng thái (giống bảng nguồn trong Báo cáo)."""
    from seo import nguon_du_lieu as ndl
    rows = [r for r in ndl.tinh_trang(site=site) if not chi or r["ma"] in chi]
    cols = st.columns(len(rows))
    for col, r in zip(cols, rows):
        with col.container(border=True, key=f"card-ng-{key}-{r['ma']}"):
            st.markdown(f"**{r['nguon']}**  \n{ndl.TRANG_THAI[r['trang_thai']]}  \n**{r['moc']}**")
            st.caption(r["lich"] + (f" · {r['ghi_chu']}" if r["ghi_chu"] else ""), help=r["loai_so"])
            dich = NGUON_DICH.get(r["ma"])
            if dich:   # cả thẻ bấm được (nút trong suốt phủ thẻ – CSS st-key-ngbtn-) → mở vùng có dữ liệu đó
                st.button(f"Mở {dich[2]}", key=f"ngbtn-{key}-{r['ma']}", on_click=goto, args=(dich[0],),
                          kwargs=dich[1])


NGUON_NGAN = {"quet": "Quét website", "gsc": "Search Console", "ga4": "GA4", "psi": "Tốc độ", "index": "Index"}


def nguon_dong_cuoi(key):
    """Một dòng 'Nguồn dữ liệu' gọn ở cuối trang: chấm trạng thái + mốc ngày từng nguồn, bấm → mở phần dữ liệu đó."""
    from seo import nguon_du_lieu as ndl
    rows = ndl.tinh_trang(site=site)
    with st.container(key=f"nguon-dong-{key}"):
        cols = st.columns([0.9] + [1.15] * len(rows), vertical_alignment="center")
        cols[0].caption("Nguồn dữ liệu")
        for col, r in zip(cols[1:], rows):
            dich = NGUON_DICH.get(r["ma"])
            col.button(f"{ndl.TRANG_THAI[r['trang_thai']].split()[0]} {NGUON_NGAN.get(r['ma'], r['nguon'])}  \n{r['moc']}",
                       key=f"ngd-{key}-{r['ma']}", type="tertiary", on_click=goto, args=(dich[0],), kwargs=dich[1],
                       help=f"{ndl.TRANG_THAI[r['trang_thai']]} · {r['lich']}" + (f" · {r['ghi_chu']}" if r["ghi_chu"] else "")
                            + f"\n\nBấm để mở {dich[2]}.")


# Thẻ nguồn → (mục, trạng thái đặt khi chuyển, mô tả). Tab đích đặt qua "<key tab>__chuyen" (xem tab_bar),
# "_cuon_toi" = id neo để cuộn tới sau khi vẽ trang (xem cuon_toi()).
NGUON_DICH = {
    "quet": ("🔍 Quét & lịch sử", {"_cuon_toi": "neo-lich-su-quet"}, "Quét & lịch sử › Lịch sử quét"),
    "gsc": ("📈 Search Console & GA4", {"gsc-tab__chuyen": "Việc cần làm"}, "Search Console & GA4"),
    "ga4": ("📈 Search Console & GA4", {"gsc-tab__chuyen": "GA4"}, "Search Console & GA4 › tab GA4"),
    "psi": ("⚡ Tốc độ (CWV)", {}, "Tốc độ (CWV)"),
    "index": ("📈 Search Console & GA4", {"gsc-tab__chuyen": "Index"}, "Search Console & GA4 › tab Index"),
}


def neo(id_):
    """Điểm neo để cuộn tới (dùng với NGUON_DICH / _cuon_toi)."""
    st.html(f'<div id="{id_}"></div>')


def cuon_toi():
    """Cuộn tới neo đã hẹn bằng goto(..., _cuon_toi=id) – gọi ở cuối trang, chạy một lần."""
    id_ = st.session_state.pop("_cuon_toi", None)
    if id_ == "dau":
        st.html("""<script>(function(){const d=window.parent.document;setTimeout(()=>{
const m=d.querySelector('[data-testid="stMain"]');if(m)m.scrollTo({top:0});window.parent.scrollTo({top:0});},120);})();</script>""",
                unsafe_allow_javascript=True)
    elif id_:
        st.html(f"""<script>(function(){{let n=0;const t=setInterval(()=>{{const e=window.parent.document.getElementById("{id_}")||document.getElementById("{id_}");
if(e){{e.scrollIntoView({{behavior:"smooth",block:"start"}});clearInterval(t);}} if(++n>40)clearInterval(t);}},150);}})();</script>""",
                unsafe_allow_javascript=True)


def ket_noi_google_ui(mo=False):
    """Hướng dẫn kết nối Google (một lần) + nút Kiểm tra kết nối – ở ⚙️ Cài đặt › Kết nối Google; mục Search Console
    chỉ hiện khi CHƯA kết nối (đợt giao diện C, 09/11)."""
    with st.expander("Hướng dẫn kết nối Google (một lần, khoảng 10 phút)", expanded=mo):
        st.markdown(
            "**A. Tạo tài khoản dịch vụ (Google Cloud – miễn phí)**\n"
            "1. Mở https://console.cloud.google.com → chọn dự án đã tạo key PageSpeed (hoặc **New project**, đặt tên `seo-monitor`).\n"
            "2. **APIs & Services → Library** → tìm và bấm **Enable** cho 2 API: **Google Search Console API** và "
            "**Google Analytics Data API**.\n"
            "3. **IAM & Admin → Service Accounts → + Create service account** → tên `seo-tool` → **Done** "
            "(không cần chọn vai trò).\n"
            "4. Bấm vào tài khoản vừa tạo → tab **Keys → Add key → Create new key → JSON** → máy tải về một file `.json`.\n"
            "5. Đổi tên file thành **`service-account.json`** và chép vào thư mục công cụ "
            f"(`{ROOT}`). File này là khoá – **không gửi cho ai, không đưa lên mạng**.\n\n"
            "**B. Cấp quyền chỉ xem** (dùng email dạng `seo-tool@….iam.gserviceaccount.com` trong file / trang tài khoản dịch vụ)\n\n"
            f"6. **Search Console** → thuộc tính `{ACTIVE_HOST}` → **Cài đặt → Người dùng và quyền → Thêm người dùng** → "
            "dán email, quyền **Bị hạn chế**.\n"
            "7. **GA4** → **Quản trị → (thẻ Tài sản) Quản lý quyền truy cập vào tài sản → + → Thêm người dùng** → "
            "dán email, vai trò **Người xem**, bỏ tick gửi email thông báo.\n"
            "8. GA4 → **Quản trị → Thông tin về tài sản** → chép **Mã tài sản** (dãy số, ví dụ 412345678 – "
            "không phải mã G-XXXXXXXX).\n\n"
            "**C. Điền vào mục `⚙️ Cài đặt › 🌐 Dự án & Website`** (hoặc file `.env`):\n"
            f"```\nGOOGLE_SERVICE_ACCOUNT_FILE=service-account.json\nGA4_PROPERTY_ID=<mã thuộc tính>\n"
            f"GSC_SITE_URL={ACTIVE_BASE}/\n```\n"
            f"Nếu Search Console là kiểu *Miền (Domain)* thì điền `sc-domain:{ACTIVE_HOST}` "
            "(bấm Kiểm tra kết nối – công cụ sẽ liệt kê đúng tên).")
    if st.button("Kiểm tra kết nối", key="kn-google-btn"):
        steps, _ = check_connection()
        for name, ok, note in steps:
            (st.success if ok else st.error)(f"{'✓' if ok else '✗'} **{name}** – {note}")


def auto_panel():
    """Khung lịch tự động ở Tổng quan: lần chạy gần nhất + kết quả từng việc."""
    info = task_info()
    hist = tu_dong.history(limit=10)
    if not info and not hist:
        st.caption("🤖 Chưa cài lịch tự động – vào ⚙️ Cài đặt → **Cài lịch tự động** để công cụ tự quét mỗi sáng.")
        return
    with st.container(border=True, key="card-auto"):
        head = "**🤖 Lịch tự động**"
        if info:
            nxt = info.get("lan_sau")
            head += f" – mỗi sáng · lần tiếp theo {fmt_time(nxt) if nxt else '–'}"
            if info.get("trang_thai") == "Disabled":
                head += " · ⚠️ đang TẮT"
        else:
            head += " – ⚠️ lịch đã bị gỡ (có lịch sử chạy cũ)"
        st.markdown(head)
        if not hist:
            st.caption("Chưa chạy lần nào.")
            return
        last = hist[0]
        bad = [r for r in last["viec"] if r["ket_qua"] != "ok"]
        red = [r for r in last["viec"] if r.get("loi") or r.get("nghiem_trong")]
        msg = f"Lần chạy gần nhất: {fmt_time(last['bat_dau'])}"
        if bad:
            st.error(msg + f" – {len(bad)} việc KHÔNG chạy được (xem bên dưới)")
        elif red:
            st.warning(msg + " – có 🔴 lỗi / thay đổi nghiêm trọng")
        else:
            st.success(msg + " – mọi việc chạy xong, không có lỗi đỏ")
        age = (datetime.now() - datetime.fromisoformat(last["bat_dau"])).days
        if info and age >= 3:
            st.warning(f"Đã {age} ngày lịch chưa chạy – máy có tắt nhiều ngày không? Mở ⚙️ Cài đặt kiểm tra lịch.")
        for r in last["viec"]:
            ok = r["ket_qua"] == "ok"
            line = f"{'✅' if ok else '❌'} **{r['ten']}** – " + md_escape(r.get("tom_tat") if ok else r.get("loi_chay", ""))
            line += f" <span class='hdr-muted'>({r.get('giay', 0)} giây"
            line += f" · Excel {md_escape(Path(r['excel']).name)})</span>" if r.get("excel") else ")</span>"
            st.markdown(line, unsafe_allow_html=True)
            if r.get("chi_tiet"):
                with st.expander(f"Cần xem ({len(r['chi_tiet'])})"):
                    st.markdown("\n".join("- " + md_escape(x) for x in r["chi_tiet"]))
        if len(hist) > 1:
            with st.expander(f"Các lần chạy trước ({len(hist) - 1})"):
                for h in hist[1:]:
                    st.markdown(f"**{fmt_time(h['bat_dau'])}** – " + " · ".join(
                        ("✅ " if r["ket_qua"] == "ok" else "❌ ") + r["ten"] for r in h["viec"])
                        + f" · 🔴 {sum(r.get('loi') or 0 for r in h['viec'])}")


def do_scan(site, mode, urls=None, save=True, ghi_chu=""):
    bar = st.progress(0.0, text="Đang bắt đầu…")

    def progress(done, total, msg):
        bar.progress(min(done / max(total, 1), 1.0), text=msg)

    try:
        with st.spinner("Đang quét – vui lòng giữ nguyên trang này…"):
            result = scan(site, mode, urls=urls, progress=progress, save=save, ghi_chu=ghi_chu)
    except BusyError as e:
        bar.empty()
        st.warning(f"⏳ {e}")
        st.stop()
    bar.empty()
    cached_run.clear()
    return result


def do_cwv(site, pages=None):
    bar = st.progress(0.0, text="Đang bắt đầu…")

    def progress(done, total, msg):
        bar.progress(min(done / max(total, 1), 1.0), text=msg)

    try:
        with st.spinner("Đang đo tốc độ – vui lòng giữ nguyên trang này…"):
            result = measure_cwv(site, progress=progress, pages=pages)
    except BusyError as e:
        bar.empty()
        st.warning(f"⏳ {e}")
        st.stop()
    bar.empty()
    return result


@st.cache_data(show_spinner=False)
def cwv_view(site_key, latest_run_id):
    """Lần đo mới nhất của từng trang × thiết bị (tính lại khi có lần đo mới)."""
    return cwv_latest(site_key)


def cwv_now(site_key):
    lr = store.list_cwv_runs(site_key, limit=1)
    return cwv_view(site_key, lr[0]["id"] if lr else 0)


def cwv_detail(site_key, p_pick, dev_pick, cur_c, src):
    """Chỉ số + người dùng thật + phần tử LCP + gợi ý + biểu đồ lịch sử của một trang × thiết bị."""
    rec = next((r for r in (cur_c or {}).get("results", []) if r["path"] == p_pick and r["thiet_bi"] == dev_pick), None)
    if not rec:
        st.caption("Trang này chưa được đo lần nào – bấm **Đo lại trang này**.")
        return
    if "loi" in rec:
        st.error(rec["loi"])
        return
    st.caption(f"Đo lúc {fmt_time(rec['_luc'])} · {'PageSpeed' if rec['_nguon'] == 'pagespeed' else 'Lighthouse'}")
    k = st.columns(4)
    for col, m in zip(k, ("score", "lcp", "cls", "tbt")):
        r8 = rate(m, rec.get(m))
        col.metric(TEN_CHI_SO[m], fmt(m, rec.get(m)), help=DANH_GIA.get(r8, ""))
        col.caption(DANH_GIA.get(r8, ""))
    field = rec.get("thuc_te_trang")
    if field:
        st.markdown("**Người dùng thật (28 ngày, Chrome):** " + " · ".join(
            f"{m.upper()} {fmt(m, field.get(m))} {DANH_GIA.get(rate(m, field.get(m)), '')}" for m in ("lcp", "inp", "cls")))
    elif src == "pagespeed":
        st.caption("Trang này chưa đủ lượt truy cập để Google có dữ liệu người dùng thật.")
    if rec.get("lcp_phan_tu"):
        el = rec["lcp_phan_tu"]
        st.markdown(f"**Phần tử LCP** (phần lớn nhất hiện ra): {el.get('nhan') or ''}")
        st.code(el.get("snippet") or el.get("selector") or "", language="html")
    if rec.get("goi_y"):
        st.markdown("**Gợi ý cải thiện** (xếp theo thời gian tiết kiệm)")
        for t in rec["goi_y"]:
            st.markdown(f"- {t['tieu_de']}" + (f" – {t['gia_tri']}" if t["gia_tri"] else ""))
    hist = [h for h in store.cwv_history(site_key, p_pick, dev_pick) if "loi" not in h]
    if len(hist) >= 2:
        st.markdown("**Lịch sử các lần đo**")
        g = st.columns(2)
        for i, m in enumerate(("score", "lcp", "cls", "tbt")):
            with g[i % 2]:
                st.altair_chart(history_chart(hist, m, TEN_CHI_SO[m], NGUONG[m]), width="stretch")
    else:
        st.caption("Biểu đồ lịch sử hiện ra từ lần đo thứ 2 trở đi.")


NGON_NGU = ["Cả hai", "VI", "EN"]
CS_HELP = ("Chỉ số chính hiện đầu tiên ở thẻ nhóm, bảng URL xếp theo nó. Sự kiện chính = số lần khách bấm nút (GA4 cta_click) "
           "trên trang – hợp nhóm trang bán hàng; Lượt nhấp / Số URL đạt mục tiêu / Vị trí TB lấy từ Search Console – hợp nhóm blog.")


def loc_ngon_ngu(paths, nn):
    """Giữ đường dẫn theo công tắc VI / EN / Cả hai (ngôn ngữ theo đường dẫn: /en/… = EN)."""
    if nn not in ("VI", "EN"):
        return list(paths)
    return [p for p in paths if ngon_ngu(p) == nn.lower()]


def ky_card(prefix, default="28 ngày gần nhất", nn=False):
    """Khung chọn kỳ (có Tuỳ chỉnh) + so sánh (có Tuỳ chỉnh) + đơn vị biểu đồ (+ công tắc VI / EN / Cả hai khi nn) – nhớ lựa chọn.
    → (cur, prev, unit) hoặc (cur, prev, unit, ngôn ngữ) khi nn."""
    first, last = data_bounds()
    with st.container(border=True, key=f"card-ky-{prefix}"):
        if nn:
            q1, q2, q3, q4 = st.columns([2.2, 1.8, 1.6, 1.6])
            remember(f"{prefix}-nn", f"{prefix}_ngon_ngu", "Cả hai", NGON_NGU)
            lang = q4.pills("Ngôn ngữ trang", NGON_NGU, selection_mode="single", wrap=True, key=f"{prefix}-nn",
                            help="Lọc theo ngôn ngữ của trang (/en/… = EN). Mặc định Cả hai.") or "Cả hai"
            set_pref(f"{prefix}_ngon_ngu", lang)
        else:
            q1, q2, q3 = st.columns([2.2, 1.8, 1.6])
        remember(f"{prefix}-ky", f"{prefix}_ky", default, PRESETS)
        preset = q1.selectbox("Kỳ", PRESETS, key=f"{prefix}-ky")
        set_pref(f"{prefix}_ky", preset)
        if preset == "Tuỳ chỉnh":
            def_a = max(first, last - timedelta(days=27))
            rng = q1.date_input("Từ ngày → đến ngày", value=(def_a, last), min_value=first, max_value=last,
                                format="DD/MM/YYYY", key=f"{prefix}-cur-rng")
            if isinstance(rng, (tuple, list)) and len(rng) >= 2:
                cur = (min(rng[0], rng[1]), max(rng[0], rng[1]))
            elif isinstance(rng, (tuple, list)) and len(rng) == 1:
                st.info("Chọn tiếp ngày kết thúc cho kỳ tra cứu trong lịch.")
                cur = (rng[0], last)
            else:
                cur = (def_a, last)
        else:
            cur = preset_range(preset, last, first)
        remember(f"{prefix}-cmp", f"{prefix}_so_sanh", SO_SANH[0], SO_SANH)
        cmp = q2.selectbox("So sánh với", SO_SANH, key=f"{prefix}-cmp")
        set_pref(f"{prefix}_so_sanh", cmp)
        custom_prev = None
        if cmp == "Tuỳ chỉnh":
            n_days = max(1, (cur[1] - cur[0]).days + 1)
            p_end = max(first, cur[0] - timedelta(days=1))
            p_start = max(first, p_end - timedelta(days=n_days - 1))
            prng = q2.date_input("Kỳ so sánh (từ → đến)", value=(p_start, p_end), min_value=first, max_value=last,
                                 format="DD/MM/YYYY", key=f"{prefix}-prev-rng")
            if isinstance(prng, (tuple, list)) and len(prng) >= 2:
                custom_prev = (min(prng[0], prng[1]), max(prng[0], prng[1]))
            elif isinstance(prng, (tuple, list)) and len(prng) == 1:
                st.info("Chọn tiếp ngày kết thúc cho kỳ so sánh trong lịch.")
                custom_prev = (prng[0], p_end)
            else:
                custom_prev = (p_start, p_end)
        remember(f"{prefix}-unit", f"{prefix}_bieu_do", "Ngày", ["Ngày", "Tuần", "Tháng"])
        unit = q3.pills("Biểu đồ theo", ["Ngày", "Tuần", "Tháng"], selection_mode="single", wrap=True,
                        key=f"{prefix}-unit") or "Ngày"
        set_pref(f"{prefix}_bieu_do", unit)
        prev = compare_range(cur, cmp, custom_prev=custom_prev)
        thieu = bool(prev and first and prev[0] < first)      # kỳ trước có ngày chưa có dữ liệu → không so (tránh ▲ ảo)
        st.caption(f"Kỳ: **{cur[0]:%d/%m/%Y} → {cur[1]:%d/%m/%Y}** ({(cur[1] - cur[0]).days + 1} ngày)"
                   + (f" · so với {prev[0]:%d/%m/%Y} → {prev[1]:%d/%m/%Y}" if prev and not thieu else "")
                   + (f" · ⚠️ kỳ so sánh {prev[0]:%d/%m/%Y} → {prev[1]:%d/%m/%Y} có ngày chưa có dữ liệu Search Console "
                      f"(dữ liệu từ {first:%d/%m/%Y}) – chưa so sánh" if thieu else ""))
        if thieu:
            prev = None
    return (cur, prev, unit, lang) if nn else (cur, prev, unit)


def thi_truong_opts(queries=None):
    """Thị trường chọn được: tất cả + các nước có lượt hiển thị trong GSC (+ Việt Nam, Mỹ luôn có)."""
    if queries:
        codes = [c for c, _, _ in tt.quoc_gia_tu_khoa(queries=queries, limit=50)]
        all_codes = [c for c, _, _ in tt.danh_sach()]
        return [""] + list(dict.fromkeys(["vnm", "usa"] + codes + all_codes))
    codes = [c for c, _, _ in tt.danh_sach()]
    return [""] + list(dict.fromkeys(["vnm", "usa"] + codes))


def chon_thi_truong_multi(label, cur_code, key, queries=None, container=None):
    """Ô chọn nhiều quốc gia mục tiêu (để trống = Tất cả thị trường), tự động hiện các quốc gia mới có lượt hiển thị."""
    ui = container or st
    qg_stats = {c: {"impressions": imp, "clicks": clk} for c, imp, clk in tt.quoc_gia_tu_khoa(queries=queries, limit=60)}
    all_stats = {c: {"impressions": imp, "clicks": clk} for c, imp, clk in tt.danh_sach()}
    cur_list = tt.parse_codes(cur_code)
    opts = list(dict.fromkeys(["vnm", "usa"] + list(qg_stats) + list(all_stats) + cur_list))

    def _fmt_qg(c):
        st_ = qg_stats.get(c) or all_stats.get(c)
        if st_ and st_.get("impressions"):
            return f"{tt.ten(c)} ({st_['impressions']:,} hiển thị)"
        return tt.ten(c)

    picked = ui.multiselect(
        label, opts, default=[c for c in cur_list if c in opts], format_func=_fmt_qg, key=key,
        placeholder="🌍 Tất cả thị trường (chọn 1 hoặc nhiều quốc gia)",
        help="Để trống = Tất cả thị trường. Khi từ khoá có lượt tìm từ quốc gia mới trên Google, quốc gia đó tự động xuất hiện trong danh sách kèm số lượt hiển thị.")
    return tt.join_codes(picked)


def chuan_url_tim(s):
    """Dán URL đầy đủ (https://example.com/bang-gia/?...) hoặc gõ một phần đường dẫn → chuỗi đường dẫn chuẩn để lọc/khớp."""
    s = (s or "").strip().strip('"<>')
    if not s:
        return ""
    if s.startswith(("http://", "https://")) or (ACTIVE_HOST and ACTIVE_HOST.lower() in s.lower()) or "localhost" in s.lower():
        u = urlparse(s if "://" in s else "https://" + s)
        return (u.path or "/").split("#")[0]
    return s.split("#")[0]


def chon_url_co_loc(label, paths, key, allow_empty=False, empty_label="— không đặt —", help=None, container=None):
    """Chọn 1 URL có hỗ trợ: lọc theo Loại trang + dán URL đầy đủ / gõ tìm nhanh + tự gợi ý khớp dữ liệu đã có."""
    ui = container or st
    clean_paths = [p for p in paths if p]
    c1, c2 = ui.columns([1.4, 2.2])
    f_loai = c1.multiselect("Loại trang", LOAI, key=f"{key}-loai", placeholder="Tất cả loại trang")
    q_raw = c2.text_input("Dán URL đầy đủ hoặc gõ tìm nhanh", key=f"{key}-q",
                          placeholder=f"{ACTIVE_BASE}/... hoặc gõ từ khoá")
    qp = chuan_url_tim(q_raw)
    matched = [p for p in clean_paths if (not f_loai or loai_trang(p) in f_loai)
               and (not qp or qp.lower() in p.lower() or p.lower() in qp.lower())]
    # Nếu người dùng dán một URL hợp lệ chưa có trong danh sách thì vẫn cho phép chọn/thêm
    pasted_exact = tdu.chuan_path(q_raw) if (q_raw and ("/" in q_raw or q_raw.startswith("http"))) else ""
    if pasted_exact and pasted_exact not in matched:
        matched = [pasted_exact] + matched
    opts = ([""] + matched) if allow_empty else (matched or clean_paths[:1] or [""])
    # Tự chọn khớp chính xác khi vừa dán URL
    if pasted_exact and pasted_exact in opts and st.session_state.get(f"{key}-last-q") != q_raw:
        st.session_state[key] = pasted_exact
    elif qp and len(matched) == 1 and st.session_state.get(f"{key}-last-q") != q_raw:
        st.session_state[key] = matched[0]
    st.session_state[f"{key}-last-q"] = q_raw
    if st.session_state.get(key) not in opts:
        st.session_state[key] = opts[0]
    lbl = f"{label} ({len(matched)} URL khớp)" if (f_loai or qp) else label
    return ui.selectbox(lbl, opts, key=key, help=help,
                        format_func=lambda x: empty_label if not x else f"{x}   ·   {loai_trang(x)}")


def doi(cur_v, prev_v, nguoc=False, fmt_s="{:+d}"):
    """Chênh lệch cho st.metric (None khi không có kỳ trước)."""
    if cur_v is None or prev_v is None:
        return None
    d = cur_v - prev_v
    return None if not d else (fmt_s.format(d) if isinstance(d, int) else f"{d:+.1f}")


VT_HELP = "Vị trí trên Google: số càng nhỏ càng tốt (1 = đứng đầu). Số giảm = lên hạng (xanh), số tăng = tụt hạng (đỏ)."


def vt_metric(col, label, value, cur_v, prev_v, help=VT_HELP):
    """Thẻ Vị trí TB: vị trí giảm = LÊN hạng → ↑ xanh "lên 2.2 bậc"; tăng = tụt → ↓ đỏ (người dùng 09/11)."""
    kw = {}
    if cur_v and prev_v:
        d = round(prev_v - cur_v, 1)          # dương = lên hạng
        if d:
            kw = {"delta": f"{'lên' if d > 0 else 'tụt'} {abs(d):.1f} bậc",
                  "delta_color": "green" if d > 0 else "red", "delta_arrow": "up" if d > 0 else "down"}
    col.metric(label, value, help=help, **kw)


def so_hoa(df, cols):
    """Cột số có ô trống → để trống (không hiện chữ None)."""
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def vi_tri_chart(ser, unit, title):
    b = bucket(ser, unit, ["clicks", "impressions", "ps"])
    for r in b:
        r["position"] = r["ps"] / r["impressions"] if r["impressions"] else None
    u = unit.lower()
    g1, g2 = st.columns(2)
    with g1:
        st.altair_chart(daily_chart(b, "position", f"{title} – vị trí TB theo {u} (càng cao càng tốt)", reverse=True,
                                    fmt=".1f"), width="stretch")
    with g2:
        st.altair_chart(daily_chart(b, "impressions", f"{title} – lượt hiển thị theo {u}"), width="stretch")


QG_NOTE = ("Số liệu theo **một quốc gia** chỉ gồm các cách tìm Google không ẩn (Google ẩn cách tìm quá ít người dùng) "
           "nên thường thấp hơn số **Tất cả thị trường**.")


def issue_counts(issues):
    c = Counter(i["muc_do"] for i in issues)
    return c.get("loi", 0), c.get("canh_bao", 0), c.get("thong_tin", 0)


def md_escape(text):
    """Giữ nguyên chữ khi hiển thị bằng markdown (URL, regex, dấu * _ … không bị hiểu thành định dạng)."""
    text = str(text)
    for ch in "\\`*_{}[]<>#|~$":
        text = text.replace(ch, "\\" + ch)
    return text


def huong_dan(text):
    """Giải thích cách dùng: gọn trong nút ⓘ, bấm mới mở popup – trang chỉ còn phần làm việc."""
    import hashlib
    with st.container(key="hd-" + hashlib.md5(text.encode("utf-8")).hexdigest()[:10]):
        with st.popover("ⓘ Hướng dẫn"):
            st.markdown(text)


def tieu_de(title, guide=None, sub=False, tom_tat=None):
    """Đầu trang (khu 1): tiêu đề + nút ⓘ Hướng dẫn bên phải + MỘT dòng tóm tắt (dữ liệu tới ngày nào…) bên dưới.
    sub=True → tiêu đề một khu trong trang (có vạch phân cách phía trên – CSS .hdr-khu).
    Trang con trong 🧩 Website (tab) không lặp tiêu đề lớn – tên tab đã là tiêu đề."""
    if not sub and globals().get("TRONG_WEBSITE") and title != "Website":
        if guide or tom_tat:
            c1, c2 = st.columns([5, 1], vertical_alignment="center")
            if tom_tat:
                c1.caption(tom_tat)
            if guide:
                with c2:
                    huong_dan(guide)
        return
    show = st.subheader if sub else st.title
    import hashlib
    with st.container(key=("khu-" if sub else "dau-trang-") + hashlib.md5(title.encode("utf-8")).hexdigest()[:10]):
        if not guide:
            show(title)
        else:
            c1, c2 = st.columns([5, 1], vertical_alignment="center")
            with c1:
                show(title)
            with c2:
                huong_dan(guide)
        if tom_tat:
            st.caption(tom_tat)


def trang_url(val):
    """Ô là đường dẫn (/blog/…) hoặc URL đầy đủ của website đang chọn → URL mở được; còn lại trả ""."""
    v = str(val).strip() if isinstance(val, str) else ""
    if not v or " " in v or "\n" in v:
        return ""
    base = cfg["sites"].get(st.session_state.get("site") or "live", cfg["sites"]["live"])["base"].rstrip("/")
    if v.startswith("/") and not v.startswith("//"):
        return base + quote(v, safe="/?=&#%:-_.~")
    return v if v.startswith(base + "/") or v == base else ""


def show_table(df, key, height=None, column_config=None, empty="Không có dòng nào.", hint=True):
    """Bảng dữ liệu. Ô dài trong bảng bị rút gọn → bấm một dòng để xem đầy đủ ngay bên dưới."""
    if df is None or df.empty:
        st.caption(f"✓ {empty}")
        return
    kw = {"width": "stretch", "hide_index": True, "column_config": column_config, "on_select": "rerun",
          "selection_mode": ["single-row", "single-cell"], "key": f"tbl-{key}"}
    if height:
        kw["height"] = height
    elif len(df) > 12:
        kw["height"] = min(40 + 35 * len(df), 520)
    ev = st.dataframe(df, **kw)
    sel = getattr(ev, "selection", None)
    # bấm ô vuông đầu dòng (rows) hoặc bấm vào bất kỳ ô nào (cells) đều mở dòng đó
    rows = list(getattr(sel, "rows", None) or []) or [c[0] for c in (getattr(sel, "cells", None) or [])]
    if rows and rows[0] < len(df):
        rec = df.iloc[rows[0]]
        with st.container(border=True, key=f"card-row-{key}"):
            links = [(col, trang_url(val)) for col, val in rec.items() if trang_url(val)]
            if links:
                c1, c2 = st.columns([3, 1.2], vertical_alignment="center")
                c1.caption("Nội dung đầy đủ của dòng đang chọn")
                c2.link_button("Mở trang ↗", links[0][1], width="stretch", help=links[0][1])
            else:
                st.caption("Nội dung đầy đủ của dòng đang chọn")
            for col, val in rec.items():
                if val is None or (isinstance(val, float) and pd.isna(val)) or str(val).strip() == "":
                    continue
                u = trang_url(val)
                if u:  # đường dẫn / URL của site → bấm mở trang đích (tab mới)
                    st.markdown(f"**{md_escape(col)}:** [{md_escape(val)} ↗]({u})")
                    continue
                text = md_escape(val).replace("\n", "  \n")
                long = "\n" in str(val) or len(str(val)) > 90
                st.markdown(f"**{md_escape(col)}:**  \n{text}" if long else f"**{md_escape(col)}:** {text}")
    elif hint:
        st.caption("Bấm vào ô để xem đủ nội dung dòng.")


def show_issues(issues, key, default_levels=("loi", "canh_bao")):
    if not issues:
        st.success("Không có vấn đề nào. 🎉")
        return
    cnt = Counter(i["muc_do"] for i in issues)
    levels = st.pills("Mức độ", list(MUC_DO_TEN), wrap=True, selection_mode="multi", default=list(default_levels),
                      format_func=lambda k: f"{MUC_DO_TEN[k]} ({cnt.get(k, 0)})", key=f"lv-{key}") or []
    c2, c3, c4, c5 = st.columns([2, 2, 1.4, 2.4])
    groups = sorted({i["nhom"] for i in issues})
    pick = c2.multiselect("Nhóm", groups, key=f"gr-{key}", placeholder="Tất cả nhóm")
    loai = c3.multiselect("Loại trang", LOAI, key=f"lt-{key}", placeholder="Tất cả loại")
    lang = c4.pills("Ngôn ngữ", ["VI", "EN"], wrap=True, selection_mode="multi", key=f"ng-{key}") or []
    q = c5.text_input("Tìm theo URL / nội dung", key=f"q-{key}", placeholder="Dán URL đầy đủ hoặc gõ từ khoá")
    qp = chuan_url_tim(q)
    rows = [i for i in issues if i["muc_do"] in levels and (not pick or i["nhom"] in pick)
            and (not loai or loai_trang(i["url"]) in loai)
            and (not lang or ngon_ngu(i["url"]).upper() in lang)
            and (not qp or qp.lower() in (i["url"] + i["mo_ta"] + i["chi_tiet"]).lower())]
    if not rows:
        st.success(f"Không có mục nào ở mức độ / nhóm đã chọn (tổng {len(issues)} mục – bấm thêm mức độ ở trên để xem).")
        return
    st.caption(f"Đang hiện {len(rows)} / {len(issues)} mục")
    show_table(issues_table(rows), f"iss-{key}",
               column_config={
                              "Chi tiết": st.column_config.TextColumn(width="large")})


def page_detail(rec):
    st.markdown(f"#### {rec['path']}")
    if "title" not in rec:
        st.write(f"Mã {rec['status']}", f"→ {rec['final_url']}" if rec.get("chuyen_huong") else "")
        return
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Mã trạng thái", rec["status"])
    c2.metric("Index", "noindex" if rec["noindex"] else "index")
    c3.metric("Số từ", rec.get("so_tu", 0))
    c4.metric("Link trỏ tới", rec.get("link_tro_toi", "–"),
              help="Số trang trên site có link tới trang này (chỉ có khi quét toàn bộ site)")
    st.markdown(f"**Title** ({len(rec['title'] or '')} ký tự): {rec['title']}")
    st.markdown(f"**Meta description** ({len(rec.get('meta_description') or '')} ký tự): "
                f"{rec.get('meta_description') or '_(trống)_'}")
    st.markdown(f"**H1:** {' | '.join(rec['h1']) or '_(không có)_'} · **Số H2:** {rec['h2_count']}")
    st.markdown(f"**Canonical:** {rec.get('canonical') or '_(không có)_'}")
    if rec.get("hreflang"):
        st.markdown("**Hreflang:** " + " · ".join(f"`{k}` {urlparse(v).path}" for k, v in sorted(rec["hreflang"].items())))
    st.markdown(f"**Schema:** {', '.join(rec.get('schema_types', [])) or '_(không có)_'}")
    st.markdown(f"**og:image:** {rec.get('og_image') or '_(không có)_'}")
    with st.expander(f"Ảnh trên trang ({len(rec['images'])})"):
        show_table(pd.DataFrame([{"Ảnh": urlparse(i['src']).path, "Alt": i["alt"] if i["co_alt"] else "⚠ KHÔNG CÓ"}
                                 for i in rec["images"]]), f"img-{rec['path']}", empty="Trang không có ảnh.")
    with st.expander(f"Link nội bộ ({len(rec['internal_links'])}) · link ra ngoài ({len(rec['external_links'])})"):
        st.write("\n".join(f"- {urlparse(u).path}" for u in rec["internal_links"]))
        st.write("\n".join(f"- {u}" for u in rec["external_links"]))


# ============================================================== Menu + báo cáo nhanh vấn đề
# Menu gộp còn 11 mục (đợt giao diện A, người dùng duyệt 09/11). 5 mục cũ cùng xem MỘT bản quét → tab trong "🧩 Website"
# (WEB_TABS: tên tab → tên mục cũ; phần vẽ từng trang vẫn dùng tên mục cũ trong chuỗi elif bên dưới).
NAV = [("", ["🏠 Tổng quan", "📑 Báo cáo"]),
       ("Website", ["🧩 Website", "🕸 Liên kết nội bộ", "⚡ Tốc độ (CWV)"]),
       ("Google", ["📈 Search Console & GA4", "🎯 Từ khoá", "🔗 Theo dõi URL"]),
       ("Từng trang", ["🔎 Hồ sơ trang"]),
       ("", ["🔍 Quét & lịch sử", "⚙️ Cài đặt"])]
NAV_ITEMS = [x for _, g in NAV for x in g]
WEB_TABS = {"Vấn đề": "🧩 Vấn đề", "Danh sách URL": "📄 Danh sách URL", "Chi tiết kỹ thuật": "📋 Kết quả chi tiết",
            "So sánh 2 lần quét": "🔄 So sánh 2 lần quét", "VI ↔ EN": "🌐 VI ↔ EN"}
WEB_MUC = {v: k for k, v in WEB_TABS.items()}   # tên mục cũ → tab
MUC_ICON = {"loi": "🔴", "canh_bao": "🟡", "thong_tin": "🔵"}


def nav_css():
    """Tiêu đề nhóm trong menu trái (chèn bằng CSS trước mục đầu tiên của mỗi nhóm)."""
    css, i = [], 0
    for title, items in NAV:
        if i:
            sel = f'.st-key-nav [data-testid="stRadioGroup"] > div:nth-child({i + 1})'   # mỗi mục nằm trong 1 div riêng
            css.append(f"{sel}{{margin-top:{'1.55rem' if title else '.9rem'};overflow:visible}}")
            if title:
                css.append(f'{sel}::before{{content:"{title.upper()}";position:absolute;left:.7rem;top:-1.25rem;'
                           "font-size:.66rem;font-weight:600;letter-spacing:.08em;color:var(--hdr-muted)}")
            else:
                css.append(f"{sel}::before{{content:'';position:absolute;left:.4rem;right:.4rem;top:-.5rem;"
                           "border-top:1px solid var(--hdr-line)}")
            css.append(f"{sel}{{position:relative}}")
        i += len(items)
    return "<style>" + "".join(css) + "</style>"


def goto(page_name, **state):
    """Chuyển mục (dùng làm on_click – chạy trước khi vẽ lại nên được phép đổi giá trị menu).
    Tên mục cũ đã gộp vào 🧩 Website (Vấn đề, Danh sách URL…) → mở mục Website đúng tab."""
    if page_name in WEB_MUC:
        st.session_state["web-tab__chuyen"] = WEB_MUC[page_name]
        page_name = "🧩 Website"
    st.session_state["nav"] = page_name
    st.session_state["_cuon_toi"] = "dau"        # mở mục mới từ đầu trang (trừ khi state hẹn neo khác)
    for k, v in state.items():
        st.session_state[k] = v


@st.cache_data(show_spinner=False)
def run_counts(run_id):
    """Số vấn đề của một lần quét theo cùng cách tính với Tổng quan (bỏ thiếu bản EN / vấn đề đã chấp nhận)."""
    return vd.dem_muc(vd.loc(store.get_run(run_id)["issues"]))


def tab_bar(labels, key, pref_key=None):
    """Thanh tab NHỚ tab đang mở (cả khi mở lại công cụ). Trả về tên tab đang mở – chỉ vẽ nội dung tab đó."""
    # Đọc tab đã nhớ MỘT lần mỗi phiên rồi giữ cố định: nếu `default` đổi theo mỗi lần bấm, Streamlit coi đó là
    # thanh tab mới → dựng lại và nuốt mất lần bấm kế tiếp (chuyển tab lúc được lúc không).
    # Tên tab có thể kèm số đếm "Việc cần làm (6)" → so theo TÊN GỐC (bỏ phần " (…)") để số đổi vẫn nhớ đúng tab.
    def goc(x):
        return (x or "").split(" (")[0]

    def tim(name):
        return next((lb for lb in labels if goc(lb) == goc(name)), None) if name else None

    init_key = f"{key}__mac_dinh"
    jump = tim(st.session_state.pop(f"{key}__chuyen", None))   # goto(..., **{"<key>__chuyen": "GA4"})
    if jump:
        st.session_state[init_key] = jump
        st.session_state[key] = jump
    elif st.session_state.get(init_key) not in labels:
        # lần đầu trong phiên, hoặc số đếm trên tên tab đã đổi → giữ tab đang mở
        st.session_state[init_key] = (tim(st.session_state.get(key)) or tim(st.session_state.get(init_key))
                                      or tim(pref(pref_key) if pref_key else None) or labels[0])
        if st.session_state.get(key) not in labels:
            st.session_state.pop(key, None)
    default = st.session_state[init_key]
    st.tabs(labels, key=key, default=default, on_change="rerun")
    cur = st.session_state.get(key)
    cur = cur if cur in labels else default
    if pref_key:
        set_pref(pref_key, goc(cur))
    return cur


def delta_html(t):
    if t["chenh"] is None:
        return ""
    if t["chenh"] > 0:
        return f'<span class="hdr-up">▲ +{t["chenh"]}</span>'
    if t["chenh"] < 0:
        return f'<span class="hdr-down">▼ {t["chenh"]}</span>'
    return '<span class="hdr-same">= không đổi</span>'


def _vt(x):
    """Vị trí TB hiển thị gọn: 4.8 · không có số → "–" (thay chữ None)."""
    return f"{x:.1f}" if x else "–"


def _cs_bang_nhom(rows, so, extra=None):
    """Bảng một cách xem chuyên sâu (nhóm → nhấp, hiển thị, CTR, vị trí, tỉ trọng, ± kỳ trước)."""
    out = []
    for r in rows:
        d = {"Nhóm": r["nhom"], "Lượt nhấp": r["clicks"]}
        if so:
            d["± nhấp"] = f"{r['chenh_nhap']:+d}"
        d["Lượt hiển thị"] = r["impressions"]
        if so:
            d["± hiển thị"] = f"{r['chenh_hien_thi']:+d}"
        d["CTR"] = f"{r['ctr'] * 100:.1f}%"
        d["Vị trí TB"] = _vt(r["position"])
        d["Tỉ trọng hiển thị"] = round(r["ti_trong_hien_thi"] * 100, 1)
        d["Tỉ trọng nhấp"] = round(r["ti_trong_nhap"] * 100, 1)
        for col, k in (extra or {}).items():
            d[col] = r.get(k)
        out.append(d)
    return pd.DataFrame(out)


CS_COLS = {"Tỉ trọng hiển thị": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100),
           "Tỉ trọng nhấp": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100)}


def _cs_nhan_xet(lines):
    if lines:
        with st.container(border=True, key="card-cs-nx"):
            st.markdown("**Điều đáng chú ý**  \n" + "  \n".join(f"- {s}" for s in lines))


def xem_chuyen_sau(cur, prev, gc):
    """Tab 🔬 Chuyên sâu của mục Search Console & GA4 – chỉ tính cách xem đang chọn."""
    from seo import chuyen_sau as cs
    remember("cs-xem", "cs_xem", cs.CACH_XEM[0], cs.CACH_XEM)
    c_xem, c_hd = st.columns([5, 1], vertical_alignment="bottom")
    xem = c_xem.pills("Cách xem", cs.CACH_XEM, selection_mode="single", wrap=True, key="cs-xem") or cs.CACH_XEM[0]
    set_pref("cs_xem", xem)
    hd = {
        cs.CACH_XEM[0]: f"Mỗi quốc gia một dòng ({cs.TOP_QG} nước nhiều hiển thị nhất, còn lại gộp \"Các nước khác\"). "
                        "Số theo quốc gia chỉ gồm lượt tìm Google cho xem nên thấp hơn tổng ở đầu trang một chút.",
        cs.CACH_XEM[1]: "Tách Search Console theo điện thoại / máy tính, tổng và từng trang. Máy tính bảng ít lượt nên "
                        "không tách cột riêng (vẫn tính trong bảng tổng).",
        cs.CACH_XEM[2]: "Trang có đường dẫn bắt đầu bằng /en/ là bản tiếng Anh, còn lại là bản tiếng Việt. Cột GA4 = phiên "
                        "từ Google (Organic Search) theo trang đích.\n\nGhép cặp từng trang VI ↔ EN, hreflang và kế hoạch "
                        "bản EN: mục 🌐 VI ↔ EN.",
        cs.CACH_XEM[3]: f"Từ khoá thương hiệu = khớp mẫu `{gc['tu_khoa_thuong_hieu']}` (sửa ở `tu_khoa_thuong_hieu` trong "
                        "cau-hinh.yaml). \"hdr merge\" đứng riêng là thuật ngữ nhiếp ảnh chung nên tính là không thương hiệu.",
        cs.CACH_XEM[4]: "Ghép Search Console (lượt hiển thị, nhấp) với GA4 (phiên từ Google theo trang đích, sự kiện chính). "
                        f"\"Chỉ có lượt hiển thị\" = ≥ {gc['luot_hien_thi_toi_thieu']} lượt hiển thị, chưa có nhấp nào.",
    }
    with c_hd:
        huong_dan("Phần **tuỳ chọn** khi cần xem sâu: tách số liệu Search Console / GA4 theo thị trường, thiết bị, "
                  "bản VI / EN, từ khoá thương hiệu, và trang nào thật sự mang khách. Cùng kỳ báo cáo đã chọn ở trên."
                  f"\n\n**{xem}:** " + hd.get(xem, ""))
    so = prev is not None
    can_cap_nhat = "Bấm **Cập nhật từ Google** ở đầu trang một lần để lấy dữ liệu này."

    if xem == cs.CACH_XEM[0]:
        r = cs.thi_truong(cur, prev)
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu theo quốc gia trong kỳ này. " + can_cap_nhat)
            return
        _cs_nhan_xet(r["nhan_xet"])
        show_table(_cs_bang_nhom(r["rows"], so), "cs-qg", column_config=CS_COLS)
    elif xem == cs.CACH_XEM[1]:
        r = cs.thiet_bi(cur, prev)
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu theo thiết bị (mới thêm 07/11/2026). " + can_cap_nhat
                    + " Lần đầu lấy lại tối đa 16 tháng, khoảng 10–20 giây.")
            return
        _cs_nhan_xet(r["nhan_xet"])
        show_table(_cs_bang_nhom(r["rows"], so), "cs-tb", column_config=CS_COLS, hint=False)
        st.markdown("**Từng trang theo thiết bị**")
        rows = []
        for p in cs.thiet_bi_trang(cur):
            d = {"Trang": p["path"]}
            for dev, short in (("MOBILE", "Điện thoại"), ("DESKTOP", "Máy tính")):
                x = p.get(dev) or {"clicks": 0, "impressions": 0, "position": None}
                d[f"{short} nhấp"] = x["clicks"]
                d[f"{short} hiển thị"] = x["impressions"]
                d[f"{short} vị trí"] = _vt(x["position"])
            rows.append(d)
        show_table(pd.DataFrame(rows), "cs-tb-trang", empty="Chưa có trang nào trong kỳ.")
    elif xem == cs.CACH_XEM[2]:
        r = cs.ngon_ngu(cur, prev)
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu trong kỳ này.")
            return
        _cs_nhan_xet(r["nhan_xet"])
        show_table(_cs_bang_nhom(r["rows"], so, {"Phiên từ Google (GA4)": "phien_ga4",
                                                  "Phiên tương tác": "phien_tuong_tac",
                                                  "Sự kiện chính": "su_kien_chinh"}),
                   "cs-ng", column_config=CS_COLS, hint=False)
    elif xem == cs.CACH_XEM[3]:
        r = cs.thuong_hieu(cur, prev, gc["tu_khoa_thuong_hieu"])
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu trong kỳ này.")
            return
        _cs_nhan_xet(r["nhan_xet"])
        show_table(_cs_bang_nhom(r["rows"], so), "cs-th", column_config=CS_COLS, hint=False)
        c1, c2 = st.columns(2)
        for col, k, title in ((c1, "non", "Từ khoá không thương hiệu nhiều hiển thị nhất"),
                              (c2, "brand", "Từ khoá thương hiệu")):
            with col:
                st.markdown(f"**{title}**")
                show_table(pd.DataFrame([{"Từ khoá": q["query"], "Nhấp": q["clicks"], "Hiển thị": q["impressions"],
                                          "Vị trí TB": _vt(q["position"])}
                                         for q in r["top"][k]]), f"cs-th-{k}", empty="Không có từ khoá nào.", hint=False)
    else:
        r = cs.trang_khach(cur, min_impr=gc["luot_hien_thi_toi_thieu"])
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu trong kỳ này.")
            return
        dem = r["dem"]
        mc = st.columns(4)
        ngan = {"chuyen_doi": "⭐ Có sự kiện chính", "co_khach": "🟢 Mang khách thật", "lech": "🟡 GA4 chưa ghi phiên",
                "chi_hien_thi": "⚪ Chỉ có hiển thị"}
        for col, k in zip(mc, ngan):
            col.metric(ngan[k], dem[k], help=cs.NHOM_TRANG[k])
        _cs_nhan_xet(r["nhan_xet"])
        opts = [cs.NHOM_TRANG[k] for k in cs.THU_TU_NHOM if dem[k]]
        chon = st.pills("Nhóm trang", opts, selection_mode="multi", wrap=True, key="cs-nhom-trang",
                        default=[o for o in opts if o != cs.NHOM_TRANG["it"]])
        rows = [{"Trang": x["path"], "Nhóm": x["ten_nhom"], "Lượt hiển thị": x["impressions"], "Lượt nhấp": x["clicks"],
                 "Vị trí TB": _vt(x["position"]),
                 "Phiên từ Google (GA4)": x["phien_ga4"], "Phiên tương tác": x["phien_tuong_tac"],
                 "Sự kiện chính": x["su_kien_chinh"]}
                for x in r["rows"] if x["ten_nhom"] in (chon or [])]
        show_table(pd.DataFrame(rows), "cs-trang", empty="Chọn ít nhất một nhóm trang.")


@st.dialog("Báo cáo nhanh", width="large")
def issue_dialog(t, nguon=""):
    st.markdown(f"### {MUC_ICON[t['muc_do']]} {md_escape(t['ten'])}")
    st.caption(f"{vd.NHOM_ICON.get(t['nhom'], '')} {t['nhom']} › {t['nhom_con']} · {MUC_DO_TEN[t['muc_do']]}"
               + (f" · {nguon}" if nguon else ""))
    m = st.columns(3)
    m[0].metric("URL bị ảnh hưởng", t["so_url"], delta=t["chenh"] if t["chenh"] else None, delta_color="inverse",
                help="Mũi tên = tăng / giảm so với lần quét trước")
    m[1].metric("Mới so với lần trước", len(t["moi"]) if t["truoc"] is not None else "–")
    m[2].metric("Đã hết", len(t["het"]) if t["truoc"] is not None else "–")
    if t["vi_sao"]:
        st.markdown(f"**Là gì – vì sao quan trọng:** {t['vi_sao']}")
    if t["cach_sua"]:
        st.markdown(f"**Cách sửa:** {t['cach_sua']}")
    if t["items"]:
        df = pd.DataFrame([{"URL": i["url"], "Mới": "🆕" if i["url"] in t["moi"] else "",
                            "Mức độ": MUC_DO_TEN[i["muc_do"]], "Mô tả": i["mo_ta"], "Chi tiết": i.get("chi_tiet", "")}
                           for i in sorted(t["items"], key=lambda x: (x["url"] not in t["moi"], x["url"]))])
        show_table(df, f"dlg-{t['loai']}")
        buf = io.BytesIO()
        df.to_excel(buf, index=False)
        st.download_button("Tải danh sách (Excel)", buf.getvalue(), f"van-de-{t['loai'].split(':')[0]}.xlsx",
                           key=f"dlg-x-{t['loai']}")
    if t["het"]:
        st.success("Đã hết ở lần quét này: " + ", ".join(t["het"][:30]) + (" …" if len(t["het"]) > 30 else ""))
    if t["items"]:
        with st.expander("Chấp nhận / bỏ qua vấn đề này"):
            st.caption("Vấn đề đã chấp nhận được ẩn khỏi Tổng quan và mục Vấn đề (vẫn xem lại được ở mục Vấn đề › "
                       "\"Đã chấp nhận\"). Dùng cho vấn đề cố ý hoặc để làm sau.")
            urls = st.multiselect("URL muốn chấp nhận – bỏ trống = cả loại này (kể cả URL xuất hiện sau này)",
                                  sorted({i["url"] for i in t["items"]}), key=f"dlg-u-{t['loai']}")
            ly_do = st.text_input("Lý do", key=f"dlg-l-{t['loai']}", placeholder="vd. cố ý giữ nguyên / sẽ làm sau")
            if st.button("Chấp nhận", key=f"dlg-b-{t['loai']}"):
                vd.chap_nhan(t["loai"], urls or ["*"], ly_do)
                run_counts.clear()
                st.rerun()


def render_types(types, key, nguon="", groups=None):
    """Danh sách loại vấn đề, chia theo nhóm lớn → nhóm con. Bấm tên loại → báo cáo nhanh."""
    shown_any = False
    for nhom in vd.NHOM_LON:
        if groups and nhom not in groups:
            continue
        ts = [t for t in types if t["nhom"] == nhom]
        if not ts:
            continue
        shown_any = True
        cur = [t for t in ts if t["so_url"]]
        cnt = Counter(t["muc_do"] for t in cur)
        with st.container(border=True, key=f"card-g-{key}-{vd.NHOM_LON.index(nhom)}"):
            st.html(f'<div class="hdr-group"><b>{vd.NHOM_ICON[nhom]} {nhom}</b>'
                    + "".join(f'<span class="hdr-chip">{MUC_ICON[k]} {cnt[k]} loại</span>' for k in MUC_ICON if cnt.get(k))
                    + f'<div class="hdr-group-desc">{vd.NHOM_MO_TA[nhom]}</div></div>')
            subs = list(dict.fromkeys(t["nhom_con"] for t in ts))
            for sub in subs:
                st.html(f'<div class="hdr-sub">{sub}</div>')
                for t in [x for x in ts if x["nhom_con"] == sub]:
                    c = st.columns([7.2, 1.3, 1.5], vertical_alignment="center")
                    lab = (f"{MUC_ICON[t['muc_do']]} {t['ten']}" if t["so_url"] else f"✅ {t['ten']} – đã hết")
                    if c[0].button(lab, key=f"bt-{key}-{t['loai']}", type="tertiary"):
                        issue_dialog(t, nguon)
                    c[1].html(f'<div class="hdr-num">{t["so_url"]} <small>URL</small></div>')
                    c[2].html(f'<div class="hdr-delta">{delta_html(t)}</div>')
    if not shown_any:
        st.success("Không có vấn đề nào ở mức độ / nhóm đã chọn. 🎉")


def issue_types(run, prev_run=None, cwv=True, an_chap_nhan=True):
    """Loại vấn đề của một lần quét (+ lần đo tốc độ gần nhất), so với lần quét trước."""
    acks = {(a["loai"], a["url"]) for a in vd.chap_nhan_list()}
    cur = vd.loc(run["issues"], an_chap_nhan, acks)
    prev = vd.loc(prev_run["issues"], an_chap_nhan, acks) if prev_run else None
    if cwv:
        c0, c1 = cwv_now(run.get("site", "live"))      # lần đo mới nhất của từng trang (gộp mọi lần đo)
        if c0:
            cur = cur + vd.loc(cwv_issues(c0, c1), an_chap_nhan, acks)
            if prev is not None and c1 and c1["results"]:
                prev = prev + vd.loc(cwv_issues(c1), an_chap_nhan, acks)
    return vd.tong_hop(cur, prev, acks), cur, prev


# ============================================================== Quản lý Đa dự án & Thanh bên
@st.dialog("➕ Thêm Website / Dự án SEO mới", width="large")
def them_du_an_dialog():
    st.caption("Mỗi dự án website có kho dữ liệu (`seo.db`), cấu hình (`cau-hinh.yaml`), bộ từ khoá, nhóm URL và báo cáo độc lập. "
               "Bạn có thể chuyển đổi qua lại giữa các website bất kỳ lúc nào ở góc trên thanh bên trái.")
    c1, c2 = st.columns(2)
    ten_da = c1.text_input("Tên dự án / Thương hiệu *", placeholder="VD: Dự án Bất động sản, Shop Thời trang...", key="dlg-da-ten")
    base_da = c2.text_input("URL trang chủ (Domain chính) *", placeholder="https://ten-mien-cua-ban.com", key="dlg-da-base")
    c3, c4 = st.columns(2)
    gsc_da = c3.text_input("Thuộc tính Search Console (GSC_SITE_URL)",
                           placeholder="Để trống = tự lấy https://ten-mien.../ (hoặc điền sc-domain:...)", key="dlg-da-gsc")
    ga4_da = c4.text_input("Mã thuộc tính GA4 (GA4_PROPERTY_ID)",
                           placeholder="Dãy số trong GA4 › Quản trị › Chi tiết thuộc tính", key="dlg-da-ga4")
    c5, c6 = st.columns(2)
    sk_da = c5.text_input("Sự kiện chuyển đổi chính GA4", value="cta_click",
                          placeholder="cta_click, purchase, generate_lead...", key="dlg-da-sk")
    brand_da = c6.text_input("Từ khoá thương hiệu (Regex)",
                             placeholder="VD: tencongty|ten\\s*cong\\s*ty", key="dlg-da-brand")
    tc_raw = st.text_area("Danh sách trang chính ưu tiên (mỗi dòng 1 đường dẫn, dùng cho kiểm tra nhanh & đo tốc độ)",
                          value="/\n", height=90, key="dlg-da-tc")
    if st.button("✅ Tạo dự án & Bắt đầu theo dõi", type="primary", width="stretch", key="dlg-da-save"):
        tc_list = [x.strip() for x in tc_raw.replace(",", "\n").splitlines() if x.strip()] or ["/"]
        proj, err = du_an.tao_moi(
            ten=ten_da, base=base_da, gsc_site_url=gsc_da, ga4_property_id=ga4_da,
            su_kien_chinh_ga4=sk_da, tu_khoa_thuong_hieu=brand_da, trang_chinh=tc_list
        )
        if err:
            st.error(err)
        else:
            st.cache_data.clear()
            st.session_state["da-chon-select"] = proj["ma"]
            st.rerun()


_pending_goto = st.session_state.pop("_goto_pending", None)
if _pending_goto:
    goto(_pending_goto[0], **_pending_goto[1])

_ds_du_an = du_an.danh_sach()
_cur_du_an = du_an.dang_chon()

with st.sidebar:
    sb1, sb2 = st.columns([1.85, 1.35], vertical_alignment="center")
    _brand_sub = html_escape(_cur_du_an["ten"] if _cur_du_an else "Đa dự án SEO")
    sb1.html(f'<div class="hdr-brand" style="margin-bottom:.3rem"><div class="logo">🔍</div><div><b>Công cụ SEO</b><span>{_brand_sub}</span></div></div>')
    cur_theme = pref("che_do_mau", "light")
    if cur_theme not in ("light", "dark"):
        cur_theme = "light"
    if apply_streamlit_theme(cur_theme):
        st.rerun()
    if sb2.button("🌙 Tối" if cur_theme == "light" else "☀️ Sáng", key="btn-theme-toggle", width="stretch",
                  help="Chuyển đổi giao diện Sáng (Light) / Tối (Dark)"):
        cur_theme = "dark" if cur_theme == "light" else "light"
        set_pref("che_do_mau", cur_theme)
        apply_streamlit_theme(cur_theme)
        st.rerun()
    st.html(f"<script>window.__hdrUserTheme='{cur_theme}';document.documentElement.dataset.hdrTheme='{cur_theme}';</script>",
            unsafe_allow_javascript=True)

    # Khối chọn nhanh giữa nhiều Website / Dự án + nút ➕ Thêm web
    if _ds_du_an:
        _ma_list = [x["ma"] for x in _ds_du_an]
        _ma_map = {x["ma"]: f"🌐 {x['ten']} ({urlparse(x['base']).netloc or x['base']})" for x in _ds_du_an}
        _cur_ma = _cur_du_an["ma"] if _cur_du_an else _ma_list[0]
        if st.session_state.get("da-chon-select") not in _ma_list:
            st.session_state["da-chon-select"] = _cur_ma
        pcol1, pcol2 = st.columns([2.35, 0.85], vertical_alignment="bottom")
        sel_ma = pcol1.selectbox("Dự án Website", _ma_list, format_func=lambda m: _ma_map.get(m, m),
                                 key="da-chon-select", help="Chuyển đổi nhanh giữa các website đang theo dõi")
        if pcol2.button("➕", key="btn-add-proj-sb", width="stretch", help="Thêm một website / dự án mới để theo dõi"):
            them_du_an_dialog()
        if sel_ma != _cur_ma:
            du_an.kich_hoat(sel_ma)
            st.cache_data.clear()
            st.rerun()

    _valid_sites = [k for k, v in cfg["sites"].items() if (v.get("base") or "").strip()] or ["live"]
    if len(_valid_sites) > 1:
        site = st.radio("Môi trường", _valid_sites, format_func=lambda k: cfg["sites"][k]["ten"], key="site")
    else:
        site = _valid_sites[0]
    st.html(nav_css())
    if st.session_state.get("nav") not in NAV_ITEMS:
        st.session_state.pop("nav", None)
    page = st.radio("Mục", NAV_ITEMS, key="nav", label_visibility="collapsed")
    st.markdown("---")
    st.html('<div class="hdr-side-note">🔒 Công cụ chỉ <b>đọc</b> website, không sửa gì trên server.</div>')

# Nếu mới tải công cụ về và chưa thiết lập website nào → hiển thị màn hình Khởi tạo dự án đầu tiên
if du_an.chua_co_website():
    tieu_de("Chào mừng đến với Công cụ Theo dõi Hiệu quả SEO",
            "Phiên bản mã nguồn chuẩn chưa gắn sẵn website nào. Hãy điền thông tin website đầu tiên của bạn bên dưới để bắt đầu.")
    with st.container(border=True, key="card-first-setup"):
        st.markdown("### 🚀 Thiết lập Website đầu tiên (chỉ mất 30 giây)")
        st.caption("Bạn có thể thêm nhiều website khác và chuyển đổi qua lại bất kỳ lúc nào ở góc trên thanh bên trái hoặc mục **⚙️ Cài đặt**.")
        f1, f2 = st.columns(2)
        w_ten = f1.text_input("1. Tên dự án / Thương hiệu *", placeholder="VD: Website Công ty, Dự án Bất động sản...", key="init-da-ten")
        w_base = f2.text_input("2. URL trang chủ (Domain chính) *", placeholder="https://ten-mien-cua-ban.com", key="init-da-base")
        f3, f4 = st.columns(2)
        w_gsc = f3.text_input("3. Thuộc tính Search Console (tuỳ chọn)",
                              placeholder="Để trống = tự dùng https://ten-mien.../ (hoặc sc-domain:...)", key="init-da-gsc")
        w_ga4 = f4.text_input("4. Mã thuộc tính GA4 – Property ID (tuỳ chọn)",
                              placeholder="VD: 412345678 (lấy trong GA4 › Quản trị › Chi tiết thuộc tính)", key="init-da-ga4")
        f5, f6 = st.columns(2)
        w_sk = f5.text_input("5. Sự kiện chuyển đổi chính GA4", value="cta_click",
                             placeholder="cta_click, purchase, generate_lead...", key="init-da-sk")
        w_brand = f6.text_input("6. Từ khoá thương hiệu – Regex (tuỳ chọn)",
                                placeholder="VD: tencongty|ten\\s*cong\\s*ty", key="init-da-brand")
        w_tc = st.text_area("7. Các trang quan trọng cần ưu tiên theo dõi (mỗi dòng 1 đường dẫn, dùng cho Kiểm tra nhanh & đo tốc độ CWV)",
                            value="/\n", height=100, key="init-da-tc")
        if st.button("✅ Lưu thiết lập & Bắt đầu theo dõi Website này", type="primary", width="stretch", key="init-da-submit"):
            tc_list = [x.strip() for x in w_tc.replace(",", "\n").splitlines() if x.strip()] or ["/"]
            proj, err = du_an.tao_moi(
                ten=w_ten, base=w_base, gsc_site_url=w_gsc, ga4_property_id=w_ga4,
                su_kien_chinh_ga4=w_sk, tu_khoa_thuong_hieu=w_brand, trang_chinh=tc_list
            )
            if err:
                st.error(err)
            else:
                st.cache_data.clear()
                st.rerun()
    st.stop()

runs = store.list_runs(site)

# 🧩 Website = 5 trang cũ dạng tab: vẽ đầu trang chung + thanh tab, rồi đổi `page` sang tên mục cũ của tab đang mở
TRONG_WEBSITE = page == "🧩 Website"
if TRONG_WEBSITE:
    _lr = next((r for r in runs if r["mode"] == "full"), None)
    tieu_de("Website", "Mọi thứ của **bản quét website**: vấn đề, danh sách URL, chi tiết kỹ thuật (ảnh, schema, "
            "chuyển hướng, cấu trúc), so sánh 2 lần quét, cặp VI ↔ EN.\n\nNguồn: **Quét website** – công cụ tự đọc "
            f"{ACTIVE_HOST}, không có số liệu Google. Quét mới ở 🔍 Quét & lịch sử.",
            tom_tat=(f"Bản quét mới nhất: {ten_ban_quet(_lr)}" if _lr else "Chưa có bản quét toàn site"))
    page = WEB_TABS[tab_bar(list(WEB_TABS), "web-tab", "web_tab")]

# ============================================================== Tổng quan
if page == "🏠 Tổng quan":
    # Bố cục (đợt giao diện A, duyệt 09/11): 1 đầu trang · 2 số chính (Google + website) · 3 việc cần xử lý ·
    # 4 chi tiết (so với lần quét trước, Excel, lịch tự động) · dòng nguồn dữ liệu cuối trang (bấm được).
    from seo import tong_quan as tq
    sc = tq.so_chinh()
    full_runs = [r for r in runs if r["mode"] == "full"]
    last = full_runs[0] if full_runs else None
    prev = full_runs[1] if len(full_runs) > 1 else None

    def _k(a, b):
        return f"{a:%d/%m} – {b:%d/%m}"

    g, a = sc["gsc"], sc["ga4"]
    tieu_de("Tổng quan", "**Hàng số chính** – 7 ngày gần nhất so 7 ngày trước:\n"
                         "- Lượt nhấp, Vị trí TB: **Search Console**, chỉ tính ngày đã đủ số liệu (Google trễ 2–3 ngày).\n"
                         "- Sự kiện chính: **GA4** (cta_click, mọi nguồn khách) tới hôm qua.\n"
                         "- Lỗi website: **Quét website** + **PageSpeed**, so lần quét trước.\n"
                         "- Tốc độ: số trang **Kém** trên điện thoại (lần đo mới nhất từng trang).\n\n"
                         "**Việc cần xử lý**: bấm tên vấn đề để xem vì sao, cách sửa, danh sách URL.\n\n"
                         "**Nguồn dữ liệu** (cuối trang): chấm màu cho biết mỗi nguồn còn mới không – bấm để mở.\n\n"
            + HD_NGUON,
            tom_tat=" · ".join(x for x in (
                f"Google: {_k(*g['ky'])}" if g else "",
                f"GA4: {_k(*a['ky'])}" if a else "",
                f"Quét website: {ngay_than_thien(last['started'])}" if last else "") if x))

    # ---- Khu 2: số chính
    types, cur_iss, prev_iss = ([], [], None)
    run = prun = None
    if last:
        run = cached_run(last["id"])
        prun = cached_run(prev["id"]) if prev else None
        types, cur_iss, prev_iss = issue_types(run, prun)
    dc, dp = (vd.dem_muc(cur_iss) if last else None), (vd.dem_muc(prev_iss) if prev_iss is not None else None)
    c0, _ = cwv_now(site)
    kem = sorted({r["path"] for r in ((c0 or {}).get("results") or [])
                  if r.get("thiet_bi") == "mobile" and "loi" not in r and worst_rating(r) == "kem"})
    m = st.columns(5)
    if g:
        m[0].metric("Lượt nhấp Google", g["cur"]["clicks"],
                    delta=doi(g["cur"]["clicks"], g["prev"]["clicks"]) if g["prev"] else None,
                    help=f"Search Console {_k(*g['ky'])} so {_k(*g['ky_truoc'])}.")
        vt_metric(m[1], "Vị trí TB", _vt(g["cur"]["position"]), g["cur"]["position"],
                  g["prev"]["position"] if g["prev"] else None,
                  help=f"Search Console {_k(*g['ky'])} so {_k(*g['ky_truoc'])}. " + VT_HELP)
    else:
        m[0].metric("Lượt nhấp Google", "–", help="Chưa có dữ liệu Search Console.")
        m[1].metric("Vị trí TB", "–")
    if a:
        m[2].metric("Sự kiện chính", a["cur"]["su_kien"],
                    delta=doi(a["cur"]["su_kien"], a["prev"]["su_kien"]) if a["prev"] else None,
                    help=f"GA4 {_k(*a['ky'])} – số lần khách bấm cta_click, mọi nguồn khách."
                         + ("" if a["prev"] else f" Chưa so được: sự kiện chính có từ "
                            f"{(a['su_kien_tu'] or '')[8:]}/{(a['su_kien_tu'] or '')[5:7]}."))
    else:
        m[2].metric("Sự kiện chính", "–", help="Chưa có dữ liệu GA4.")
    if dc:
        d_loi = (dc["loi"] - dp["loi"]) if dp else None
        m[3].metric("Lỗi website", dc["loi"], delta=d_loi or None, delta_color="inverse",
                    help=f"🔴 lỗi trên website (quét + tốc độ). Ngoài ra 🟡 {dc['canh_bao']} cảnh báo · "
                         f"🔵 {dc['thong_tin']} ghi nhận. Mũi tên đỏ = tăng so lần quét trước.")
    else:
        m[3].metric("Lỗi website", "–", help="Chưa có lần quét toàn site.")
    m[4].metric("Trang tốc độ Kém", len(kem) if c0 else "–",
                help="Trên điện thoại, lần đo mới nhất từng trang: " + (", ".join(kem) if kem else "không có trang Kém."))

    if not last:
        st.info("Chưa có lần quét toàn site – bấm nút dưới để quét lần đầu (3–5 phút).")
        st.button("Quét website ngay", type="primary", on_click=goto, args=("🔍 Quét & lịch sử",))
    else:
        # Lần kiểm tra nhanh mới hơn lần quét toàn bộ → báo riêng
        if runs[0]["mode"] in ("nhanh", "url") and len(runs) > 1:
            quick, before = runs[0], runs[1]
            changes, moi, _ = compare_runs(before["id"], quick["id"])
            serious = [c for c in changes if c["muc_do"] == "nghiem_trong"]
            with st.container(border=True, key="card-quick"):
                st.markdown(f"**Kiểm tra nhanh gần nhất:** {md_escape(ten_ban_quet(quick, ngan=True))}  \n"
                            f"so với {md_escape(ten_ban_quet(before, ngan=True))}")
                if serious or moi:
                    st.error(f"{len(serious)} thay đổi nghiêm trọng · {len(moi)} vấn đề mới")
                    if serious:
                        show_table(changes_table(serious), "quick-serious")
                    if moi:
                        show_table(issues_table(moi), "quick-moi")
                else:
                    st.success(f"Không có thay đổi nghiêm trọng hay vấn đề mới ({len(changes)} thay đổi nhỏ).")

        # ---- Khu 3: việc cần xử lý
        tieu_de("Việc cần xử lý", sub=True,
                guide="Mỗi dòng là một loại vấn đề · số URL · ▲ / ▼ so với lần quét trước.\n\n"
                      "**Bấm tên vấn đề** để mở báo cáo nhanh: vì sao quan trọng, cách sửa, danh sách URL, tải Excel, "
                      "chấp nhận / bỏ qua.",
                tom_tat=f"Bản quét {ten_ban_quet(last, ngan=True)}"
                        + (f"  ·  so với {ten_ban_quet(prev, ngan=True)}" if prev else ""))
        with st.container(key="loc-ov"):
            f1, f2 = st.columns([1.1, 2])
            lv_pick = f1.pills("Mức độ", list(MUC_ICON), selection_mode="multi", default=["loi", "canh_bao"], wrap=True,
                               format_func=lambda x: f"{MUC_DO_TEN[x]} ({len([t for t in types if t['so_url'] and t['muc_do'] == x])})",
                               key="ov-lv") or list(MUC_ICON)
            gr_pick = f2.pills("Nhóm (bỏ trống = tất cả)", vd.NHOM_LON, selection_mode="multi", key="ov-gr", wrap=True,
                               format_func=lambda g_: f"{vd.NHOM_ICON[g_]} {g_}") or None
        show_t = [t for t in types if (t["muc_do"] in lv_pick and t["so_url"]) or (not t["so_url"] and t["het"])]
        render_types(show_t, "ov", nguon=f"bản quét {ten_ban_quet(last, ngan=True)}", groups=gr_pick)

        # ---- Khu 4: chi tiết
        tieu_de("So với lần quét trước", sub=True)
        if prev:
            changes, moi, het = compare_runs(prev["id"], last["id"])
            serious = [c for c in changes if c["muc_do"] == "nghiem_trong"]
            c1, c2 = st.columns([4, 1.4], vertical_alignment="center")
            c1.markdown(f"**{len(changes)}** thay đổi trên trang" + (f" (**🔴 {len(serious)} nghiêm trọng**)" if serious else "")
                        + f"  \n**{len([t for t in types if t['moi']])}** loại vấn đề có URL mới · "
                          f"**{len([t for t in types if t['het']])}** loại đã hết")
            c2.button("Xem so sánh", width="stretch", on_click=goto, args=("🔄 So sánh 2 lần quét",))
        else:
            st.caption("Chưa có lần quét trước để so.")
        b1, b2, _ = st.columns([1.4, 1.4, 2.2])
        name, data = excel_bytes(last["id"], prev["id"] if prev else None)
        b1.download_button("Tải Excel bản quét", data, file_name=name, width="stretch",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        b2.button("Quét mới / lịch sử", width="stretch", on_click=goto, args=("🔍 Quét & lịch sử",))
        if site == "live":
            with st.expander("Lịch tự động – lần chạy gần nhất"):
                auto_panel()

    # ---- Dòng nguồn dữ liệu (thu gọn, bấm được)
    if site == "live":
        nguon_dong_cuoi("ov")

# ============================================================== Quét & lịch sử
elif page == "🔍 Quét & lịch sử":
    _info = task_info() if site == "live" else None
    tieu_de("Quét & lịch sử", "Công cụ **chỉ đọc** website (tải từng trang như Google), không sửa gì trên server.\n\n"
                               "- **Quét toàn bộ site**: mọi URL trong sitemap + URL tìm thấy qua link (3–5 phút).\n"
                               "- **Kiểm tra nhanh**: chỉ các trang chính, dùng ngay sau khi upload (1–2 phút).\n"
                               "- **Quét danh sách URL**: tối đa 50 URL vừa sửa.\n\n"
                               "Mỗi lần quét lưu thành một **bản** trong Lịch sử. Ghi chú 📌 giúp nhớ bản đó quét sau việc "
                               "gì, và bản có ghi chú không bị tự dọn.\n\n" + HD_NGUON,
            tom_tat=" · ".join(x for x in (
                f"Bản mới nhất: {ten_ban_quet(runs[0], ngan=True)}" if runs else "Chưa có bản quét nào",
                f"Lịch tự động lần tới: {fmt_time(_info['lan_sau'])}" if _info and _info.get("lan_sau") else "") if x))
    with st.container(border=True, key="card-scan"):
        st.markdown("**Quét mới**")
        b1, b2, b3 = st.columns([1, 1, 2])
        note = b3.text_input("Ghi chú cho lần quét (tuỳ chọn)", key="scan-note", label_visibility="collapsed",
                             placeholder="📌 Ghi chú (tuỳ chọn), vd. sau upload bảng giá")
        if b1.button("▶ Quét toàn bộ site", type="primary", width="stretch",
                     help="Mọi URL trong sitemap + URL tìm thấy qua link – khoảng 3–5 phút"):
            run_id, _, _ = do_scan(site, "full", ghi_chu=note)
            st.toast(f"Đã quét xong (lần #{run_id}) – xem Tổng quan / Vấn đề")
            st.rerun()
        if b2.button("Kiểm tra nhanh", width="stretch",
                     help="Dùng sau khi upload: chỉ quét các trang chính trong cau-hinh.yaml rồi so với lần quét trước – "
                          "khoảng 1–2 phút"):
            run_id, _, _ = do_scan(site, "nhanh", ghi_chu=note)
            st.toast(f"Đã kiểm tra xong (lần #{run_id})")
            st.rerun()
    with st.expander("Quét danh sách URL – sau khi sửa vài trang"):
        huong_dan("Dán tối đa 50 URL (mỗi dòng một URL hoặc đường dẫn /…). Công cụ quét riêng các trang này, lưu thành "
                   "một bản quét kiểu **Danh sách URL** trong lịch sử, và so với lần quét toàn bộ gần nhất.")
        ltxt = st.text_area("Danh sách URL", key="scan-list", height=120, label_visibility="collapsed",
                            placeholder=f"{ACTIVE_BASE}/bang-gia/\n/blog/bai-vua-sua/")
        l_ok, l_bad = parse_url_list(ltxt or "", cfg["sites"][site]["base"])
        if l_bad:
            st.warning(f"Bỏ qua {len(l_bad)} dòng không thuộc website đang chọn: " + ", ".join(l_bad[:5]))
        if st.button(f"▶ Quét {min(len(l_ok), 50)} URL", disabled=not l_ok, key="scan-list-btn"):
            base_ = cfg["sites"][site]["base"].rstrip("/")
            rid_, _, _ = do_scan(site, "url", urls=[base_ + x for x in l_ok[:50]], ghi_chu=note)
            st.session_state["scan-list-res"] = rid_
            run_counts.clear()
            st.toast(f"Đã quét {min(len(l_ok), 50)} URL (lần #{rid_})")
        lres = st.session_state.get("scan-list-res")
        lfull = next((r for r in runs if r["mode"] == "full" and (not lres or r["id"] < lres)), None)
        if lres and lfull and any(r["id"] == lres for r in runs):
            ch_, moi_, het_ = compare_runs(lfull["id"], lres)
            _lr_meta = next(r for r in runs if r["id"] == lres)
            st.markdown(f"**Kết quả:** {md_escape(ten_ban_quet(_lr_meta, ngan=True))}  \n"
                        f"so với {md_escape(ten_ban_quet(lfull, ngan=True))}  \n"
                        f"{len(ch_)} thay đổi · {len(moi_)} vấn đề mới · {len(het_)} vấn đề đã hết")
            if ch_:
                show_table(changes_table(ch_), "scan-list-ch", hint=False)
            if moi_:
                show_table(issues_table(moi_), "scan-list-moi", hint=False)
            st.button("Xem mọi vấn đề của lần quét này", on_click=goto, args=("🧩 Vấn đề",),
                      kwargs={"vd-run": lres}, key="scan-list-goto")
    pol = cfg.get("luu_tru") or {}
    neo("neo-lich-su-quet")
    tieu_de("Lịch sử quét", sub=True, guide="Mỗi lần quét là **một bản**, không ghi đè bản cũ. Tổng quan luôn so **bản toàn "
               "site mới nhất** với **bản toàn site ngay trước nó**.\n\n"
               f"Tự dọn: giữ mọi bản trong {pol.get('giu_moi_ban_ngay', 30)} ngày; cũ hơn thì "
               f"{dict(tuan='mỗi tuần giữ 1 bản', thang='mỗi tháng giữ 1 bản', tat_ca='không xoá').get(pol.get('sau_do', 'tuan'))}; "
               "luôn giữ bản có 📌 ghi chú và 2 bản mới nhất.\n\n**Tick ô đầu dòng** để xem vấn đề / ghi chú / xoá.",
            tom_tat="Tick ô đầu dòng để xem vấn đề, ghi chú hoặc xoá bản quét.")
    if not runs:
        st.info("Chưa có lần quét nào.")
        st.stop()
    hcnt = {r["id"]: run_counts(r["id"]) for r in runs}
    hdf = pd.DataFrame([{
        "Bản quét": ngay_than_thien(r["started"]), "Ai chạy": {"tu_dong": "Tự động", "thu_cong": "Bấm tay"}.get(
            r.get("nguon"), ""),
        "Kiểu": {"full": "Toàn site", "nhanh": "Kiểm tra nhanh", "url": "Danh sách URL"}.get(r["mode"], r["mode"]),
        "URL": r["n_pages"],
        "🔴 Lỗi": hcnt[r["id"]]["loi"], "🟡 Cảnh báo": hcnt[r["id"]]["canh_bao"],
        "🔵 Ghi nhận": hcnt[r["id"]]["thong_tin"],
        "📌 Ghi chú": r.get("ghi_chu") or "", "Số": f"#{r['id']}",
    } for r in runs])
    ev = st.dataframe(hdf, hide_index=True, width="stretch", on_select="rerun", selection_mode="multi-row",
                      key="hist-tbl", height=min(40 + 35 * len(hdf), 460))
    sel = [runs[i] for i in (getattr(getattr(ev, "selection", None), "rows", None) or []) if i < len(runs)]
    if sel:
        with st.container(border=True, key="card-hist-act"):
            st.markdown(f"**Đã chọn {len(sel)} bản:**  \n" + "  \n".join(md_escape(ten_ban_quet(r, ngan=True)) for r in sel))
            a1, a2, a3 = st.columns([1.3, 1.3, 2.4])
            if len(sel) == 1:
                a1.button("Xem vấn đề bản này", width="stretch", on_click=goto,
                          args=("🧩 Vấn đề",), kwargs={"vd-run": sel[0]["id"]})
                with a3:
                    txt = st.text_input("📌 Ghi chú (để trống = bỏ ghi chú; bản có ghi chú không bị tự dọn)",
                                        value=sel[0].get("ghi_chu") or "", key=f"note-{sel[0]['id']}")
                    if st.button("Lưu ghi chú", key="note-save"):
                        store.set_note(sel[0]["id"], txt)
                        cached_run.clear()
                        st.rerun()
            sure = a2.checkbox(f"Chắc chắn xoá {len(sel)} bản", key="del-sure")
            if a2.button(f"Xoá {len(sel)} bản", type="primary", disabled=not sure, width="stretch"):
                store.delete_runs([r["id"] for r in sel])
                cached_run.clear()
                st.session_state.pop("del-sure", None)
                st.toast(f"Đã xoá {len(sel)} lần quét")
                st.rerun()
    with st.expander("Dọn theo quy tắc lưu trữ"):
        plan = store.prune_plan(pol)
        if not plan:
            st.success("Không có bản nào cần dọn theo quy tắc hiện tại.")
        else:
            st.markdown(f"Theo quy tắc, **{len(plan)} bản** sẽ bị xoá:")
            st.markdown("\n".join(f"- {md_escape(run_label(r))}" for r in plan[:50]))
            if st.button(f"Dọn {len(plan)} bản ngay"):
                store.delete_runs([r["id"] for r in plan])
                cached_run.clear()
                st.rerun()
    if site == "live":
        tieu_de("Lịch tự động", sub=True, guide="Lịch Windows chạy mỗi sáng: quét website, index URL mới, lấy số liệu "
                "Google; đầu tuần thêm Search Console 28 ngày, index mọi URL, tốc độ trang chính; đầu tháng tốc độ toàn "
                "bộ trang; ngày 3 báo cáo tháng. Đổi giờ ở ⚙️ Cài đặt › Lịch & lưu trữ.")
        auto_panel()
        nguon_dong_cuoi("scan")
    st.caption(f"Dữ liệu lưu tại {store.DB_PATH} ({store.DB_PATH.stat().st_size / 1e6:.1f} MB)  \n"
               f"Báo cáo Excel tại {REPORT_DIR}")

# ============================================================== Vấn đề
elif page == "🧩 Vấn đề":
    tieu_de("Vấn đề", "Mọi vấn đề của một bản quét, chia nhóm Technical / On-page / Liên kết / Quy tắc riêng. "
                      "**Bấm tên vấn đề** để mở báo cáo nhanh (vì sao, cách sửa, danh sách URL, chấp nhận / bỏ qua).\n\n"
                      "Hreflang xem ở tab **VI ↔ EN**, tốc độ ở mục **⚡ Tốc độ**.")
    if not runs:
        st.info("Chưa có lần quét nào.")
        st.stop()
    ids = [r["id"] for r in runs]
    if st.session_state.get("vd-run") not in ids:
        st.session_state["vd-run"] = next((r["id"] for r in runs if r["mode"] == "full"), ids[0])
    with st.container(key="loc-vd"):
        o1, o2 = st.columns([3, 1.3], vertical_alignment="bottom")
        rid = o1.selectbox("Bản quét", ids, format_func=lambda i: run_label(next(r for r in runs if r["id"] == i)),
                           key="vd-run")
        show_ack = o2.toggle("Hiện cả vấn đề đã chấp nhận", key="vd-ack")
        meta = next(r for r in runs if r["id"] == rid)
        prev_meta = next((r for r in runs if r["id"] < rid and r["mode"] == meta["mode"]), None)
        run = cached_run(rid)
        types, cur_iss, _ = issue_types(run, cached_run(prev_meta["id"]) if prev_meta else None, cwv=False,
                                        an_chap_nhan=not show_ack)
        st.caption(f"So với: {ten_ban_quet(prev_meta, ngan=True)}" if prev_meta
                   else "Chưa có bản quét cùng kiểu trước đó để so")
        f1, f2 = st.columns([1.1, 2])
        lv_pick = f1.pills("Mức độ", list(MUC_ICON), selection_mode="multi", default=list(MUC_ICON), wrap=True,
                           format_func=lambda x: f"{MUC_DO_TEN[x]} ({len([t for t in types if t['so_url'] and t['muc_do'] == x])})",
                           key="vd-lv") or list(MUC_ICON)
        groups_vd = [g for g in vd.NHOM_LON if g != "Đa ngôn ngữ"]
        gr_pick = f2.pills("Nhóm (bỏ trống = tất cả)", groups_vd, selection_mode="multi", key="vd-gr", wrap=True,
                           format_func=lambda g: f"{vd.NHOM_ICON[g]} {g}") or groups_vd
    show_t = [t for t in types if (t["muc_do"] in lv_pick and t["so_url"]) or (not t["so_url"] and t["het"])]
    render_types(show_t, "vd", nguon=f"bản quét {ten_ban_quet(meta, ngan=True)}", groups=gr_pick)
    with st.expander("Bảng chi tiết từng vấn đề (lọc theo loại trang, ngôn ngữ, tìm kiếm)"):
        show_issues([i for i in cur_iss if vd.thong_tin(i)["nhom"] in gr_pick], "vd-all",
                    default_levels=tuple(lv_pick))
    acks = vd.chap_nhan_list()
    with st.expander(f"Vấn đề đã chấp nhận ({len(acks)})"):
        if not acks:
            st.caption("Chưa chấp nhận vấn đề nào. Mở báo cáo nhanh của một vấn đề › \"Chấp nhận / bỏ qua\".")
        for a in acks:
            c = st.columns([5, 1.2], vertical_alignment="center")
            c[0].markdown(f"**{md_escape(vd.thong_tin(a['loai'])['ten'])}** · "
                          + ("cả loại" if a["url"] == "*" else md_escape(a["url"]))
                          + (f" · _{md_escape(a['ly_do'])}_" if a["ly_do"] else "") + f" · {fmt_time(a['ngay'])}")
            if c[1].button("Bỏ chấp nhận", key=f"unack-{a['loai']}-{a['url']}"):
                vd.bo_chap_nhan(a["loai"], a["url"])
                run_counts.clear()
                st.rerun()

# ============================================================== VI ↔ EN
elif page == "🌐 VI ↔ EN":
    tieu_de("VI ↔ EN", "Ghép trang tiếng Việt với bản tiếng Anh (theo hreflang).\n\n"
                       "- **Hreflang & lệch**: lỗi khai báo bản dịch, chênh lệch độ dài / index / schema giữa 2 bản.\n"
                       "- **Kế hoạch bản EN**: trang VI chưa có bản EN – chỉ để lên kế hoạch, không tính là vấn đề.\n"
                       "- **Các cặp trang**: so từng cặp.")
    full_runs = [r for r in runs if r["mode"] == "full"]
    if not full_runs:
        st.info("Chưa có lần quét toàn bộ site.")
        st.stop()
    with st.container(key="loc-vien"):
        vr = st.selectbox("Bản quét", full_runs, format_func=run_label, key="vien-run")
    run = cached_run(vr["id"])
    try:
        clicks = page_clicks(28)
    except Exception:  # noqa: BLE001 – chưa kết nối Google vẫn so được
        clicks = {}
    cp_, vi_only, en_only = vi_en_pairs(run, cfg)
    k = st.columns(4)
    k[0].metric("Cặp VI ↔ EN", len(cp_))
    k[1].metric("Chưa có bản EN", len(vi_only), help="Theo dõi riêng ở tab Kế hoạch bản EN – không tính là vấn đề")
    k[2].metric("Trang EN chưa có bản VI", len(en_only))
    ml_iss = [i for i in vd.loc(run["issues"]) if vd.thong_tin(i)["nhom"] == "Đa ngôn ngữ"]
    k[3].metric("Vấn đề hreflang / lệch", len(ml_iss))
    tv1, tv2, tv3 = st.tabs(["Hreflang & lệch VI/EN", "Kế hoạch bản EN", "Các cặp trang"])
    with tv1:
        huong_dan("Hreflang (khai báo bản dịch cho Google), thẻ lang, và chênh lệch giữa 2 bản (độ dài, index, schema). "
                   "Bấm tên vấn đề để xem báo cáo nhanh.")
        prev_full = next((r for r in full_runs if r["id"] < vr["id"]), None)
        prev_ml = [i for i in vd.loc(cached_run(prev_full["id"])["issues"]) if vd.thong_tin(i)["nhom"] == "Đa ngôn ngữ"] \
            if prev_full else None
        render_types([t for t in vd.tong_hop(ml_iss, prev_ml) if t["so_url"] or t["het"]], "vien",
                     nguon=f"bản quét {ten_ban_quet(vr, ngan=True)}")
    with tv2:
        huong_dan("Trang tiếng Việt chưa có bản tiếng Anh – theo dõi để lên kế hoạch dịch, KHÔNG tính là vấn đề. "
                   "Xếp theo lượt nhấp Google 28 ngày: trang nhiều người xem nên dịch trước.")
        base = run["base"].rstrip("/")
        plan_rows = []
        for p in vi_only:
            rec = run["pages"].get(base + p) or {}
            plan_rows.append({"Trang VI": p, "Nhấp Google 28 ngày": clicks.get(p, 0), "Loại trang": loai_trang(p),
                              "Số từ": rec.get("so_tu"), "Title": rec.get("title") or ""})
        plan_rows.sort(key=lambda r: (-(r["Nhấp Google 28 ngày"] or 0), r["Trang VI"]))
        lp = st.multiselect("Loại trang", LOAI, placeholder="Tất cả loại", key="vien-plan-loai")
        show_table(pd.DataFrame([r for r in plan_rows if not lp or r["Loại trang"] in lp]), "vien-plan",
                   empty="Mọi trang tiếng Việt đều đã có bản tiếng Anh.")
        if en_only:
            st.markdown("**Trang tiếng Anh chưa có bản tiếng Việt**")
            st.markdown("\n".join(f"- {md_escape(p)}" for p in en_only))
    with tv3:
        huong_dan("Ghép cặp theo hreflang (trang không có hreflang: theo bảng đường dẫn, thêm cặp riêng ở cau-hinh.yaml "
                   "mục cap_vi_en). So độ dài, cấu trúc, index và lượt nhấp Google 28 ngày.")
        rows = compare_rows(run, cfg, clicks)
        f1, f2 = st.columns([2, 3])
        show = f1.pills("Hiện", ["Có đủ 2 bản", "Chỉ có VI", "Chỉ có EN"], selection_mode="multi", wrap=True,
                        key="vien-show") or []
        loai_v = f2.multiselect("Loại trang", LOAI, placeholder="Tất cả loại", key="vien-loai")

        def kind(r):
            return "Chỉ có VI" if r["Trang EN"].startswith("—") else "Chỉ có EN" if r["Trang VI"].startswith("—") \
                else "Có đủ 2 bản"
        rows = [r for r in rows if (not show or kind(r) in show) and (not loai_v or r["Loại trang"] in loai_v)]
        show_table(pd.DataFrame(rows), "vien", empty="Không có trang nào khớp bộ lọc.")

# ============================================================== Danh sách URL
elif page == "📄 Danh sách URL":
    tieu_de("Danh sách URL", "Mọi URL của một lần quét. Chọn **bộ xem có sẵn** để lấy ngay danh sách trang cần làm một việc "
               "(vd. thiếu meta description), hoặc mở *Bộ lọc & cột* để tự lọc. Bấm một dòng để xem đầy đủ, "
               "tải Excel đúng danh sách đang xem.")
    if not runs:
        st.info("Chưa có lần quét nào.")
        st.stop()
    ids = [r["id"] for r in runs]
    if st.session_state.get("ds-run") not in ids:
        st.session_state["ds-run"] = next((r["id"] for r in runs if r["mode"] == "full"), ids[0])
    _loc = st.container(key="loc-ds")
    rid = _loc.selectbox("Bản quét", ids, format_func=lambda i: run_label(next(r for r in runs if r["id"] == i)),
                         key="ds-run")
    run = cached_run(rid)
    df = pages_table(run).reset_index(drop=True)
    if df.empty:
        st.info("Lần quét không có URL nào.")
        st.stop()
    iss_by_url = defaultdict(list)
    for i in vd.loc(run["issues"]):
        iss_by_url[i["url"]].append(i)
    df.insert(1, "Loại trang", df["URL"].map(loai_trang))
    df.insert(2, "Ngôn ngữ", df["URL"].map(lambda u: ngon_ngu(u).upper()))
    df["🔴 Lỗi"] = df["URL"].map(lambda u: sum(i["muc_do"] == "loi" for i in iss_by_url[u]))
    df["🟡 Cảnh báo"] = df["URL"].map(lambda u: sum(i["muc_do"] == "canh_bao" for i in iss_by_url[u]))
    df["🔵 Ghi nhận"] = df["URL"].map(lambda u: sum(i["muc_do"] == "thong_tin" for i in iss_by_url[u]))
    code = pd.to_numeric(df["Mã"], errors="coerce").fillna(0)

    def by_codes(codes, prefix=None):
        def f(u):
            return [i for i in iss_by_url[u] if i["ma"] in codes or (prefix and i["ma"].startswith(prefix))]
        return f

    # (tên, hàm chọn vấn đề của trang HOẶC mặt nạ pandas, cột)
    PRESET = {
        "Tất cả URL": (None, None, ["URL", "Loại trang", "Ngôn ngữ", "Mã", "Index", "Trong sitemap", "Title",
                                    "🔴 Lỗi", "🟡 Cảnh báo"]),
        "Có lỗi / cảnh báo": (None, (df["🔴 Lỗi"] + df["🟡 Cảnh báo"]) > 0,
                              ["URL", "Loại trang", "🔴 Lỗi", "🟡 Cảnh báo", "🔵 Ghi nhận"]),
        "Thiếu meta description": (by_codes({"thieu-meta"}), None, ["URL", "Loại trang", "Title"]),
        "Meta dài / ngắn / trùng": (by_codes({"meta-dai", "meta-ngan", "meta-trung"}), None,
                                    ["URL", "Meta description", "Độ dài meta"]),
        "Title thiếu / dài / ngắn / trùng": (by_codes({"thieu-title", "title-dai", "title-ngan", "title-trung"}), None,
                                             ["URL", "Title", "Độ dài title"]),
        "H1 thiếu / nhiều / trùng": (by_codes({"thieu-h1", "nhieu-h1", "h1-rong", "h1-trung"}), None,
                                     ["URL", "H1", "Số H2"]),
        "Ảnh thiếu alt / lỗi / nặng": (by_codes({"anh-thieu-alt", "anh-alt-rong", "anh-loi", "anh-nang"}), None,
                                       ["URL", "Ảnh", "Ảnh thiếu alt"]),
        "Nội dung mỏng / gần trùng": (by_codes({"noi-dung-mong", "noi-dung-gan-trung"}), None,
                                      ["URL", "Loại trang", "Số từ"]),
        "Canonical": (by_codes({"thieu-canonical", "canonical-khac", "canonical-loi"}), None, ["URL", "Canonical"]),
        "Schema": (by_codes({"thieu-schema"}, "schema-"), None, ["URL", "Schema"]),
        "Thiếu og:image": (by_codes({"thieu-og-image"}), None, ["URL", "og:image"]),
        "Noindex": (None, df["Index"] == "noindex", ["URL", "Loại trang", "Index", "Trong sitemap"]),
        "Không có trong sitemap": (None, (df["Trong sitemap"] != "có") & (code == 200) & (df["Index"] == "index"),
                                   ["URL", "Loại trang", "Link trỏ tới (vào)"]),
        "Chuyển hướng 3xx": (None, (code >= 300) & (code < 400), ["URL", "Mã", "Chuyển hướng tới"]),
        "Lỗi 4xx / 5xx": (None, (code >= 400) | (code == 0), ["URL", "Mã"]),
    }
    counts = {}
    for name, (fn, mask, _) in PRESET.items():
        counts[name] = int(df["URL"].map(lambda u: bool(fn(u))).sum()) if fn else (int(mask.sum()) if mask is not None
                                                                                    else len(df))
    remember("ds-view", "ds_bo_xem", "Tất cả URL", list(PRESET))
    view = _loc.pills("Bộ xem có sẵn", list(PRESET), selection_mode="single", wrap=True, key="ds-view",
                    format_func=lambda n: f"{n} ({counts[n]})") or "Tất cả URL"
    set_pref("ds_bo_xem", view)
    fn, mask, cols = PRESET[view]
    vdf = df.copy()
    if fn:
        vdf["Vấn đề"] = vdf["URL"].map(lambda u: " · ".join(dict.fromkeys(i["mo_ta"] for i in fn(u))))
        vdf = vdf[vdf["Vấn đề"] != ""]
        cols = cols + ["Vấn đề"]
    elif mask is not None:
        vdf = vdf[mask]

    all_cols = list(vdf.columns)
    with _loc.expander("Lọc thêm & chọn cột"):
        f1, f2, f3 = st.columns([3, 1.4, 1.6])
        f_loai = f1.multiselect("Loại trang", LOAI, placeholder="Tất cả loại", key="ds-loai")
        f_lang = f2.pills("Ngôn ngữ", ["VI", "EN"], wrap=True, selection_mode="multi", key="ds-lang") or []
        f_idx = f3.pills("Index", ["index", "noindex"], wrap=True, selection_mode="multi", key="ds-idx") or []
        f_q = st.text_input("Tìm trong URL / title / meta / H1", key="ds-q")
        VIEWS = {
            "Theo bộ xem": None,
            "Cơ bản": ["URL", "Loại trang", "Ngôn ngữ", "Mã", "Index", "Trong sitemap", "Title", "🔴 Lỗi", "🟡 Cảnh báo"],
            "On-page": ["URL", "Title", "Độ dài title", "Meta description", "Độ dài meta", "H1", "Số H2", "Số từ"],
            "Kỹ thuật": ["URL", "Mã", "Chuyển hướng tới", "Index", "Trong sitemap", "Canonical", "Hreflang", "Schema",
                         "Phản hồi (ms)"],
            "Link & ảnh": ["URL", "Link nội bộ (ra)", "Link trỏ tới (vào)", "Link ra ngoài", "Ảnh", "Ảnh thiếu alt",
                           "og:image"],
            "Tất cả cột": all_cols,
            "Tuỳ chọn riêng": "rieng",
        }
        cv = st.pills("Cột hiển thị", list(VIEWS), selection_mode="single", wrap=True, key="ds-cols-view",
                      default="Theo bộ xem") or "Theo bộ xem"
        if cv == "Tuỳ chọn riêng":
            if "ds-cols" not in st.session_state:
                st.session_state["ds-cols"] = [c for c in pref("trang_cot_rieng", VIEWS["Cơ bản"]) if c in all_cols] \
                    or VIEWS["Cơ bản"]
            show_cols = st.multiselect("Chọn cột (thứ tự cột = thứ tự chọn)", all_cols, key="ds-cols")
            set_pref("trang_cot_rieng", show_cols)
        else:
            show_cols = VIEWS[cv] or cols
    if f_loai:
        vdf = vdf[vdf["Loại trang"].isin(f_loai)]
    if f_lang:
        vdf = vdf[vdf["Ngôn ngữ"].isin(f_lang)]
    if f_idx:
        vdf = vdf[vdf["Index"].isin(f_idx)]
    if f_q:
        f_qp = chuan_url_tim(f_q)
        hay = (vdf["URL"] + " " + vdf["Title"] + " " + vdf["Meta description"] + " " + vdf["H1"]).str.lower()
        vdf = vdf[hay.str.contains(f_qp.lower(), regex=False)]
    show_cols = [c for c in show_cols if c in vdf.columns] or ["URL"]
    if fn and "Vấn đề" not in show_cols:
        show_cols.append("Vấn đề")
    vdf = vdf.reset_index(drop=True)[show_cols]
    st.caption(f"**{len(vdf)}** / {len(df)} URL")
    show_table(vdf, "ds", height=min(40 + 35 * max(len(vdf), 1), 560), empty="Không có URL nào khớp – việc này đã ổn. 🎉")
    if len(vdf):
        buf = io.BytesIO()
        vdf.to_excel(buf, index=False)
        st.download_button("Tải danh sách đang xem (Excel)", buf.getvalue(),
                           f"danh-sach-url-{rid}-{datetime.now():%Y%m%d-%H%M}.xlsx", key="ds-xlsx")

# ============================================================== Kết quả quét
elif page == "📋 Kết quả chi tiết":
    tieu_de("Chi tiết kỹ thuật", "Dữ liệu từng mặt của một bản quét: ảnh, schema (JSON-LD), chuyển hướng & sitemap, "
            "cấu trúc (độ sâu, gần trùng), CSS/JS & link ngoài.\n\nDanh sách vấn đề ở tab **Vấn đề**.")
    if not runs:
        st.info("Chưa có lần quét nào.")
        st.stop()
    with st.container(key="loc-ct"):
        chosen = st.selectbox("Bản quét", runs, format_func=run_label)
    run = cached_run(chosen["id"])
    t3, t5, t4, t6, t7 = st.tabs(["Ảnh", "Schema", "Chuyển hướng & sitemap", "Cấu trúc", "CSS/JS & link ngoài"])
    with t3:
        show_table(images_table(run), "images", height=520)
    with t5:
        huong_dan("Kiểm tra theo từng loại schema (trường bắt buộc / nên có), tham chiếu @id, ngày, URL, "
                   "ngôn ngữ, tên thương hiệu, ký tự HTML mã hoá. Không báo thiếu FAQPage / điểm đánh giá (đã chốt không cần).")
        schema_issues = [i for i in run["issues"] if i["nhom"] == "Schema"]
        per_page = Counter(i["url"] for i in schema_issues if i["muc_do"] != "thong_tin")
        show_table(pd.DataFrame([{
            "URL": r["path"], "Loại schema": ", ".join(r.get("schema_types", [])),
            "Vấn đề (lỗi + cảnh báo)": per_page.get(r["path"], 0),
        } for r in sorted(run["pages"].values(), key=lambda r: r["path"]) if "title" in r and not r.get("chuyen_huong")]),
            "schema-pages", height=360)
        show_issues(schema_issues, "schema", default_levels=("loi", "canh_bao", "thong_tin"))
        pick_s = chon_url_co_loc("Xem JSON-LD của một trang",
                                 sorted(r["path"] for r in run["pages"].values() if r.get("schema")),
                                 "schema-pick", allow_empty=True, empty_label="— chọn một trang —")
        if pick_s and any(r["path"] == pick_s for r in run["pages"].values()):
            rec = next(r for r in run["pages"].values() if r["path"] == pick_s)
            for block in rec["schema"]:
                st.json(block, expanded=2)
    with t4:
        reds = run["meta"].get("redirects") or []
        if reds:
            st.markdown("**URL cũ phải chuyển hướng 301**")
            show_table(pd.DataFrame(reds).rename(columns={
                "tu": "Từ", "den_mong_doi": "Đích mong đợi", "status_dau": "Mã", "den_thuc_te": "Đích thực tế",
                "status_cuoi": "Mã đích", "so_buoc": "Số bước"}), "redirects")
        sm = run["meta"].get("sitemap_urls") or []
        st.markdown(f"**Sitemap:** {len(sm)} URL")
        for e in run["meta"].get("sitemap_errors") or []:
            st.error(e)
    with t6:
        huong_dan("Cây thư mục của site: mỗi nhánh có bao nhiêu trang, index / noindex, lỗi, và cách trang chủ bao nhiêu "
                   "lần nhấp (nên ≤ 3). Trang càng sâu càng ít được Google thu thập và khách tìm thấy.")
        if run["mode"] != "full" or not any("do_sau" in r for r in run["pages"].values()):
            st.info("Lần quét này chưa có dữ liệu cấu trúc (chỉ có từ lần **quét toàn site** sau ngày 06/11/2026).")
        else:
            idx_pages = [r for r in run["pages"].values() if r.get("status") == 200 and not r.get("chuyen_huong")
                         and "title" in r and not r.get("noindex")]
            dd = Counter(r.get("do_sau") for r in idx_pages)
            k = st.columns(4)
            k[0].metric("Trang index được", len(idx_pages))
            k[1].metric("≤ 3 lần nhấp", sum(v for d_, v in dd.items() if d_ is not None and d_ <= 3))
            k[2].metric("4 lần nhấp trở lên", sum(v for d_, v in dd.items() if d_ is not None and d_ > 3))
            k[3].metric("Không tới được từ trang chủ", dd.get(None, 0),
                        help="Chỉ tìm thấy qua sitemap / trang lẻ – không có chuỗi link nào từ trang chủ dẫn tới")
            show_table(pd.DataFrame(tree_rows(run)), "tree")
            st.markdown("**Vấn đề cấu trúc & trùng lặp**")
            show_issues([i for i in run["issues"] if i["nhom"] in ("Cấu trúc", "Nội dung") or
                         i["ma"] in ("h1-trung", "title-trung", "meta-trung", "mo-coi")], "struct",
                        default_levels=("loi", "canh_bao", "thong_tin"))
    with t7:
        res = run["meta"].get("resources") or {}
        ext = run["meta"].get("external_status") or {}
        if not res and not ext:
            st.info("Lần quét này chưa kiểm tra CSS/JS và link ngoài (có từ lần quét toàn site sau ngày 06/11/2026).")
        else:
            used, ext_used = Counter(), Counter()
            for r in run["pages"].values():
                for x in r.get("resources", []):
                    used[x["url"]] += 1
                for e in r.get("external_links", []):
                    ext_used[e] += 1
            st.markdown(f"**File CSS / JS của site** ({len(res)} file)")
            show_table(pd.DataFrame([{
                "File": urlparse(u).path + (("?" + urlparse(u).query) if urlparse(u).query else ""),
                "Loại": i["kind"].upper(), "Mã": i["status"], "KB": round(i["bytes"] / 1024) if i["bytes"] else "",
                "Số trang dùng": used.get(u, 0),
                "Đánh giá": "❌ lỗi" if (i["status"] == 0 or i["status"] >= 400) else "✅",
            } for u, i in sorted(res.items(), key=lambda kv: -kv[1]["bytes"])]), "res", empty="Không có file CSS/JS.")
            st.markdown(f"**Link ra ngoài** ({len(ext)} địa chỉ)")
            huong_dan("Chỉ báo lỗi khi 404/410 hoặc tên miền không tồn tại. Mạng xã hội hay trả 403/429 cho công cụ "
                       "tự động (chặn bot) – trình duyệt thật vẫn mở được, không tính là lỗi.")

            def verdict(i):
                st_ = i["status"]
                if st_ in (404, 410) or (st_ == 0 and "Resolution" in (i.get("loi") or "")):
                    return "❌ hỏng"
                if st_ in (401, 403, 429, 999) or st_ == 0:
                    return "⚪ không kiểm tra được (bị chặn bot / hết thời gian)"
                return "✅ hoạt động" if st_ < 400 else f"⚠️ mã {st_}"
            show_table(pd.DataFrame([{"Link": u, "Mã": i["status"], "Đánh giá": verdict(i),
                                      "Đích cuối": i.get("final_url") if i.get("final_url") != u else "",
                                      "Số trang có link": ext_used.get(u, 0)} for u, i in sorted(ext.items())]),
                       "ext", empty="Site không có link ra ngoài.")
            show_issues([i for i in run["issues"] if i["nhom"] == "Tài nguyên" or i["ma"] == "link-ngoai-gay"],
                        "res-iss", default_levels=("loi", "canh_bao", "thong_tin"))

# ============================================================== Hồ sơ trang
elif page == "🔎 Hồ sơ trang":
    tieu_de("Hồ sơ trang", "Mọi thông tin của **một trang** ở một chỗ: vấn đề, Google, GA4, từ khoá đích, nội dung & mã, "
               "tốc độ, index, lịch sử thay đổi." + chr(10)*2 + "Dán URL hoặc gõ một phần đường dẫn để chọn trang. Công cụ "
               "nhớ trang và tab đang xem cho lần mở sau." + chr(10)*2 + "Vừa sửa trang → bấm **Kiểm tra lại ngay** để so "
               "với bản quét.",
            tom_tat="Chọn trang ở thanh bên dưới · vừa sửa trang thì bấm Kiểm tra lại ngay")
    full_runs = [r for r in runs if r["mode"] == "full"]
    if not full_runs:
        st.info("Chưa có lần quét toàn site nào.")
        st.stop()
    run = cached_run(full_runs[0]["id"])
    recs = {r["path"]: r for r in run["pages"].values()}
    all_paths = sorted(recs, key=lambda x: (LOAI.index(loai_trang(x)), x))
    base = cfg["sites"][site]["base"].rstrip("/")

    with st.container(key="loc-hs-chon"):
        c1, c2, c3 = st.columns([2.6, 2, 1.1])
        q = c1.text_input("Dán URL hoặc gõ một phần đường dẫn", key="hs-q",
                          placeholder=f"{ACTIVE_BASE}/bang-gia/  hoặc  bang-gia")
        f_loai = c2.multiselect("Loại trang", LOAI, key="hs-loai", placeholder="Tất cả loại")
        f_lang = c3.pills("Ngôn ngữ", ["vi", "en"], selection_mode="multi", format_func=str.upper, key="hs-lang") or []
        qs = (q or "").strip()
        qp = (urlparse(qs).path or "/") if qs.startswith(("http://", "https://")) else qs
        opts = [p for p in all_paths if (not f_loai or loai_trang(p) in f_loai) and (not f_lang or ngon_ngu(p) in f_lang)
                and (not qp or qp.lower() in p.lower())]
        if not opts:
            st.warning("Không có trang nào khớp trong lần quét gần nhất. Nếu là URL mới đăng: bấm kiểm tra trực tiếp.")
            live_url = base + qp if qp.startswith("/") else qs
            if qs and urlparse(live_url).netloc.lower() == urlparse(base).netloc.lower() and \
                    st.button("Kiểm tra trực tiếp URL này", type="primary"):
                _, lrun_, liss = do_scan(site, "url", urls=[live_url], save=False)
                lrec = next(iter(lrun_["pages"].values()))
                show_issues(liss, "hs-live-new", default_levels=("loi", "canh_bao", "thong_tin"))
                page_detail(lrec)
            st.stop()
        if qp in recs and st.session_state.get("hs-q-last") != qs:          # dán đúng URL → chọn luôn trang đó
            st.session_state["hs-path"] = qp
        st.session_state["hs-q-last"] = qs
        if st.session_state.get("hs-path") not in opts:
            saved = pref("trang_dang_xem", "/")
            st.session_state["hs-path"] = saved if saved in opts else opts[0]
        path = st.selectbox(f"Trang ({len(opts)} trang khớp)", opts, key="hs-path",
                            format_func=lambda x: f"{x}   ·   {loai_trang(x)}")
        set_pref("trang_dang_xem", path)

    rec = recs[path]
    own = vd.loc([i for i in run["issues"] if i["url"] == path])
    cnt_i = Counter(i["muc_do"] for i in own)
    cp, _, _ = vi_en_pairs(run, cfg)
    twin = next((x["en"] for x in cp if x["vi"] == path), None) or next((x["vi"] for x in cp if x["en"] == path), None)
    k = st.columns(6)
    k[0].metric("Mã", rec.get("status"))
    k[1].metric("Index", ("noindex" if rec.get("noindex") else "index") if "title" in rec else "–")
    k[2].metric("Cách trang chủ", f"{rec['do_sau']} nhấp" if rec.get("do_sau") is not None else "–")
    k[3].metric("Link trỏ tới", rec.get("link_tro_toi", "–"))
    k[4].metric("Số từ", rec.get("so_tu", "–"))
    k[5].metric("Lỗi / cảnh báo", f"{cnt_i.get('loi', 0)} / {cnt_i.get('canh_bao', 0)}", help="🔴 lỗi / 🟡 cảnh báo của trang này trong bản quét")
    a1, a2 = st.columns([4, 1.6], vertical_alignment="center")
    a1.caption(f"{loai_trang(path)} · "
               + (f"bản {'EN' if ngon_ngu(path) == 'vi' else 'VI'}: **{twin}**" if twin else "chưa có bản ngôn ngữ còn lại")
               + f" · [mở trang trên web ↗]({base}{path})  \nBản quét: {ten_ban_quet(full_runs[0], ngan=True)}")
    if a2.button("Kiểm tra lại ngay", width="stretch", key="hs-live-btn",
                 help="Tải trang ngay bây giờ (không lưu) và so với lần quét – dùng sau khi vừa sửa trang"):
        _, lrun_, liss = do_scan(site, "url", urls=[base + path], save=False)
        st.session_state["hs-live"] = {"path": path, "luc": datetime.now().isoformat(timespec="seconds"),
                                       "rec": next(iter(lrun_["pages"].values())), "issues": liss}
    live = st.session_state.get("hs-live")
    if live and live["path"] == path:
        with st.container(border=True, key="card-hs-live"):
            from seo.diff import compare as diff_compare
            old_r = {"mode": "url", "pages": {base + path: rec}, "issues": own}
            new_r = {"mode": "url", "pages": {base + path: live["rec"]}, "issues": vd.loc(live["issues"])}
            ch, moi_, het_ = diff_compare(old_r, new_r, cfg.get("trang_co_y_noindex", []))
            st.markdown(f"**Kiểm tra lại lúc {ngay_than_thien(live['luc'])}**  \n"
                        f"so với bản quét {md_escape(ten_ban_quet(full_runs[0], ngan=True))}  \n"
                        f"{len(ch)} thay đổi · {len(moi_)} vấn đề mới · {len(het_)} vấn đề đã hết")
            if ch:
                show_table(changes_table(ch), "hs-live-ch", hint=False)
            if het_:
                st.success("Đã hết: " + " · ".join(md_escape(i["mo_ta"]) for i in het_))
            if moi_:
                st.error("Mới: " + " · ".join(md_escape(i["mo_ta"]) for i in moi_))
            if not (ch or moi_ or het_):
                st.caption("Trang không khác lần quét.")

    HS_TABS = ["Tổng quan", "Google", "GA4", "Từ khoá đích", "Nội dung & mã", "Tốc độ & index", "Lịch sử thay đổi"]
    tab = tab_bar(HS_TABS, "hs-tab", "hs_tab")
    first, last = data_bounds()
    if tab in ("Google", "GA4") and last:
        cur, prev, unit = ky_card("tt", "28 ngày gần nhất")
    if tab == "Tổng quan":
        prev_full = cached_run(full_runs[1]["id"]) if len(full_runs) > 1 else None
        prev_own = vd.loc([i for i in prev_full["issues"] if i["url"] == path]) if prev_full else None
        tys = [t for t in vd.tong_hop(own, prev_own) if t["so_url"] or t["het"]]
        if tys:
            render_types(tys, "hs", nguon=f"trang {path} · bản quét {ten_ban_quet(full_runs[0], ngan=True)}")
        else:
            st.success("Trang không có vấn đề nào. 🎉")
        st.markdown(f"**Title** ({len(rec.get('title') or '')} ký tự): {md_escape(rec.get('title') or '–')}  \n"
                    f"**Meta description** ({len(rec.get('meta_description') or '')} ký tự): "
                    f"{md_escape(rec.get('meta_description') or '–')}  \n"
                    f"**H1:** {md_escape(' | '.join(rec.get('h1') or []) or '–')}")
    elif tab == "Google":
        if not last:
            st.info("Chưa có dữ liệu Search Console – vào mục 📈 Search Console & GA4 bấm Cập nhật.")
        else:
            ser = page_series(path, base, *cur)
            ser0 = page_series(path, base, *prev) if prev else []

            def tot(rows):
                c_, i_ = sum(r["clicks"] for r in rows), sum(r["impressions"] for r in rows)
                pos = sum(r["position"] * r["impressions"] for r in rows) / i_ if i_ else None
                return c_, i_, pos
            c1, i1, p1 = tot(ser)
            c0, i0, p0 = tot(ser0)
            has0 = bool(i0)
            m = st.columns(4)
            m[0].metric("Lượt nhấp", c1, delta=c1 - c0 if has0 else None)
            m[1].metric("Lượt hiển thị", i1, delta=i1 - i0 if has0 else None)
            m[2].metric("CTR", f"{c1 / i1 * 100:.1f}%" if i1 else "–")
            vt_metric(m[3], "Vị trí TB", f"{p1:.1f}" if p1 else "–", p1, p0 if has0 else None)
            if not ser:
                st.caption("Trang chưa có lượt hiển thị nào trên Google trong kỳ này.")
            else:
                b = bucket(ser, unit, ["clicks", "impressions"])
                pos_rows = []
                for r in bucket([{**x, "ps": x["position"] * x["impressions"]} for x in ser], unit, ["ps", "impressions"]):
                    pos_rows.append({"date": r["date"], "position": r["ps"] / r["impressions"] if r["impressions"] else None})
                u = unit.lower()
                g1, g2, g3 = st.columns(3)
                with g1:
                    st.altair_chart(daily_chart(b, "clicks", f"Lượt nhấp theo {u}"), width="stretch")
                with g2:
                    st.altair_chart(daily_chart(b, "impressions", f"Lượt hiển thị theo {u}"), width="stretch")
                with g3:
                    ch_ = daily_chart(pos_rows, "position", f"Vị trí TB theo {u}", reverse=True, fmt=".1f")
                    if ch_ is not None:
                        st.altair_chart(ch_, width="stretch")
            st.markdown("**Từ khoá đưa khách tới trang này**")
            show_table(pd.DataFrame([{"Từ khoá": x["query"], "Lượt nhấp": x["clicks"], "Lượt hiển thị": x["impressions"],
                                      "CTR %": round(x["clicks"] / x["impressions"] * 100, 1) if x["impressions"] else 0,
                                      "Vị trí TB": round(x["position"], 1)} for x in page_keywords(path, base, *cur)]),
                       "tt-kw", empty="Chưa có từ khoá nào trong kỳ (Google ẩn từ khoá quá ít lượt tìm).")
    elif tab == "GA4":
        if not last:
            st.info("Chưa có dữ liệu GA4.")
        else:
            gs_ = page_ga4_series(path, *cur)
            gs0 = page_ga4_series(path, *prev) if prev else []
            s1, s0 = sum(r["sessions"] for r in gs_), sum(r["sessions"] for r in gs0)
            e1 = sum(r["engaged"] for r in gs_)
            m = st.columns(3)
            m[0].metric("Phiên từ Google vào trang", s1, delta=s1 - s0 if s0 else None)
            m[1].metric("Tỷ lệ tương tác", f"{e1 / s1 * 100:.0f}%" if s1 else "–",
                        help="Phiên có tương tác ≥ 10 giây, hoặc xem ≥ 2 trang, hoặc có sự kiện chính")
            m[2].metric("Sự kiện chính", int(sum(r["key_events"] for r in gs_)))
            if gs_:
                st.altair_chart(daily_chart(bucket(gs_, unit, ["sessions"]), "sessions",
                                            f"Phiên từ Google theo {unit.lower()}"), width="stretch")
            else:
                st.caption("Chưa có phiên nào từ Google vào trang này trong kỳ.")
    elif tab == "Từ khoá đích":
        tieu_de("Chấm điểm on-page theo từ khoá đích", sub=True, guide=(
            "Từ khoá nào có **trang đích** là trang này (đặt trong 🎯 Từ khoá › Quản lý bộ từ khoá) được chấm 6 mục, xếp "
            "theo mức quan trọng: H1 · meta description · 100 chữ đầu bài · anchor link nội bộ trỏ về · alt ảnh · không "
            "có trang khác nhắm cùng từ.\n\n✅ có nguyên cụm từ khoá · 🟡 có đủ các chữ nhưng không liền cụm · 🔴 chưa có "
            "· ⚪ chưa có dữ liệu.\n\n**Title và URL chỉ ghi nhận** (🔵) – giữ nguyên title SEO, không đổi URL. "
            "Ô bên dưới để chấm thử một từ khoá bất kỳ cho trang này (không lưu)."))
        st.caption(op_ghi_chu_quet(run))
        cap_ = op_cap_tat_ca()
        gan = sorted({k for k, d in cap_ if (urlparse(d).path if d.startswith("http") else d) == path})
        thu = st.text_input("Chấm thử từ khoá khác", key="hs-op-thu", placeholder="vd. thay trời ảnh bất động sản")
        kws_ = gan + ([thu.strip().lower()] if thu.strip() and thu.strip().lower() not in gan else [])
        if not kws_:
            st.info("Chưa có từ khoá nào đặt trang này làm trang đích. Đặt ở 🎯 Từ khoá › Quản lý bộ từ khoá › "
                    "cột Trang đích, hoặc gõ từ khoá vào ô trên để chấm thử.")
        else:
            res_ = [op.cham(k_, path, run["pages"], cap_) for k_ in kws_]
            if len(res_) > 1:
                show_table(op_bang(res_), "hs-op-bang", hint=False)
            chon_ = kws_[0]
            if len(res_) > 1:
                chon_ = st.selectbox("Xem chi tiết từ khoá", kws_, key="hs-op-chon",
                                     format_func=lambda k_: k_ + ("  (chấm thử)" if k_ not in gan else ""))
            op_chi_tiet(res_[kws_.index(chon_)], "hs-op-ct")
    elif tab == "Nội dung & mã":
        page_detail(rec)
        if rec.get("schema"):
            with st.expander(f"JSON-LD (schema) của trang ({len(rec['schema'])} khối)"):
                for block in rec["schema"]:
                    st.json(block, expanded=2)
    elif tab == "Tốc độ & index":
        cur_c, _ = cwv_now(site)
        st.markdown("**Tốc độ** – lần đo mới nhất của trang này")
        devs_ = (cfg.get("cwv") or {}).get("thiet_bi", ["mobile", "desktop"])
        hc1, hc2 = st.columns([3, 1.5], vertical_alignment="bottom")
        dv = hc1.segmented_control("Thiết bị", devs_, format_func=THIET_BI.get, key="hs-cwv-dev",
                                   default=devs_[0]) or devs_[0]
        if hc2.button("Đo lại tốc độ trang này", width="stretch", key="hs-cwv-btn",
                      help="Đo riêng trang này (mọi thiết bị, khoảng 1 phút) – dùng sau khi sửa trang"):
            do_cwv(site, pages=[path])
            cwv_view.clear()
            st.rerun()
        cwv_detail(site, path, dv, cur_c, source_in_use(cfg))
        st.markdown("---")
        found = None
        for ir in store.list_google_runs("index", limit=20):
            gr = store.get_google_run(ir["id"])
            hit = [x for x in gr["data"]["results"] if x["path"] == path]
            if hit:
                found = (gr, hit[0])
                break
        if found:
            when = found[1].get("kiem_luc") or found[0]["started"]
            st.markdown(f"**Index trong Google** – kiểm tra {fmt_time(when)}")
            show_table(index_table({"base": found[0]["data"]["base"], "results": [found[1]]}), "tt-idx", hint=False)
        else:
            st.caption("Chưa kiểm tra index thật cho trang này. Bấm nút dưới, hoặc chờ lịch tự động "
                       "(mỗi tuần kiểm tra mọi URL trong sitemap).")
        if site == "live" and st.button("Kiểm tra index trang này với Google", key="tt-idx-btn",
                                        help="Hỏi Google (URL Inspection, chỉ đọc) cho đúng trang này – vài giây"):
            try:
                with st.spinner(f"Đang hỏi Google về {path} …"):
                    google_index_one(path)
                st.toast("Đã cập nhật trạng thái index")
                st.rerun()
            except GoogleError as e:
                st.error(str(e))
    elif tab == "Lịch sử thay đổi":
        tl, n_hist = timeline(path, site)
        st.caption(f"Trang có trong {n_hist} lần quét. Đối chiếu với biểu đồ Google: lượt nhấp tụt có trùng lúc sửa trang không.")
        show_table(pd.DataFrame(tl), "tt-tl", empty="Chưa có thay đổi nào giữa các lần quét.")

# ============================================================== Liên kết nội bộ
elif page == "🕸 Liên kết nội bộ":
    tieu_de("Liên kết nội bộ", "Link giữa các trang của site, chia theo vị trí:\n\n"
               "- **Trong nội dung**: link đặt trong bài / trang (giá trị nhất).\n"
               "- **Khối phụ**: mục lục, bài liên quan, khung bên.\n"
               "- **Menu & chân trang**: lặp ở mọi trang.\n\n"
               "**Trang mồ côi** = không có link nội dung nào trỏ tới · **Trang cụt** = không link sang trang nào.",
            tom_tat="Nguồn: Quét website · việc chính: trang mồ côi và trang cụt")
    full_runs = [r for r in runs if r["mode"] == "full"]
    if not full_runs:
        st.info("Chưa có lần quét toàn bộ site – vào 🔍 Quét & lịch sử bấm **▶ Quét toàn bộ site**.")
        st.stop()
    with st.container(key="loc-lk"):
        lr = st.selectbox("Bản quét", full_runs, format_func=run_label, key="lk-run")
    lrun = cached_run(lr["id"])
    lk_rows, lk_est = lk.metrics(lrun)
    _, lk_edges, _ = lk.graph(lrun)
    if lk_est:
        st.warning("Lần quét này có từ trước khi công cụ ghi vị trí link, nên đang **ước lượng**: link có trên ≥ 50% số trang "
                   "= menu, còn lại = trong nội dung (không tách được khối phụ). Chọn bản quét từ 06/11/2026 15:44 (#6) "
                   "trở về sau để có số chính xác.")
    zc = Counter(z for _, _, z in lk_edges)
    orphans = [r for r in lk_rows if r["mo_coi"]]
    deadends = [r for r in lk_rows if r["trang_cut"]]
    k = st.columns(5)       # việc chính (mồ côi, cụt) đứng đầu
    k[0].metric("Trang mồ côi", len(orphans), help="Trang index được nhưng không có link nào trong nội dung / khối phụ "
                                                      "trỏ tới (chỉ có link menu hoặc không có gì).")
    k[1].metric("Trang cụt", len(deadends), help="Trang index được nhưng không link sang trang nào trong nội dung / "
                                                    "khối phụ – người đọc tới đây là dừng.")
    k[2].metric("Link nội dung", zc.get("noi_dung", 0), help="Số cặp trang → trang (một trang link nhiều lần tới cùng "
                                                                "trang chỉ tính 1)")
    k[3].metric("Link khối phụ", zc.get("phu", 0))
    k[4].metric("Trang", len(lk_rows))

    tab = tab_bar(["Tổng quan", "Bản đồ", "Trang mồ côi", "Trang cụt", "Bảng đầy đủ"], "lk-tab", "lk_tab")
    strength_col = {"Sức mạnh nội bộ": st.column_config.ProgressColumn("Sức mạnh nội bộ", min_value=0, max_value=100,
                                                                       format="%.0f")}
    if tab == "Tổng quan":
        huong_dan("**Sức mạnh nội bộ** (0–100, trang mạnh nhất = 100) cho biết trang nhận được bao nhiêu \"sức mạnh\" qua "
                    "link nội bộ – kiểu PageRank: link trong nội dung tính nặng nhất, khối phụ vừa, menu nhẹ. Trang quan trọng "
                    "để bán hàng nên nằm nhóm đầu.")
        sales = [r for r in lk_rows if r["loai"] in ("Sản phẩm / Mode", "Bảng giá") and r["index"]]
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**🏆 10 trang mạnh nhất**")
            show_table(pd.DataFrame([{"URL": r["path"], "Loại trang": r["loai"], "Sức mạnh nội bộ": r["suc_manh"],
                                      "Link vào – nội dung": r["vao_nd"]} for r in lk_rows[:10]]),
                       "lk-top", hint=False, column_config=strength_col)
        with c2:
            st.markdown("**💰 Trang bán hàng (Sản phẩm, Bảng giá)**")
            show_table(pd.DataFrame([{"URL": r["path"], "Hạng": lk_rows.index(r) + 1, "Sức mạnh nội bộ": r["suc_manh"],
                                      "Link vào – nội dung": r["vao_nd"]} for r in sales]),
                       "lk-sales", hint=False, column_config=strength_col)
        weak = [r for r in lk_rows if r["index"] and not r["mo_coi"] and 0 < r["vao_nd"] + r["vao_phu"] <= 2
                and r["loai"] not in ("Chính sách",)]
        st.markdown(f"**🔗 Trang chỉ có 1–2 link trong nội dung trỏ tới** ({len(weak)}) – nên thêm link nếu là trang quan trọng")
        show_table(pd.DataFrame([{"URL": r["path"], "Loại trang": r["loai"], "Link vào – nội dung": r["vao_nd"],
                                  "Link vào – khối phụ": r["vao_phu"], "Sức mạnh nội bộ": r["suc_manh"]} for r in weak]),
                   "lk-weak", empty="Không có.", column_config=strength_col)
    elif tab == "Bản đồ":
        with st.container(key="loc-lk-ban-do"):
            f1, f2, f3 = st.columns([1.2, 2.4, 2.4])
            lk_lang = f1.pills("Ngôn ngữ", ["vi", "en"], selection_mode="multi", default=["vi", "en"],
                               format_func=str.upper, key="lk-lang") or ["vi", "en"]
            lk_types = f2.multiselect("Loại trang", LOAI, key="lk-type", placeholder="Tất cả loại")
            lk_zones = f3.pills("Link vẽ trên bản đồ", list(lk.VI_TRI_TEN), selection_mode="multi", default=["noi_dung"],
                                format_func=lambda z: {"noi_dung": "Trong nội dung", "phu": "Khối phụ",
                                                       "menu": "Menu & chân trang"}[z], key="lk-zone", wrap=True) or []
            g1, g2 = st.columns([1.8, 4.2])
            lk_noidx = g1.toggle("Hiện trang noindex", value=True, key="lk-noidx")
            lk_prob = g2.toggle("Chỉ trang mồ côi / trang cụt (và trang nối với chúng)", value=False, key="lk-prob")
        shown = [r for r in lk_rows if r["lang"] in lk_lang and (not lk_types or r["loai"] in lk_types)
                 and (lk_noidx or r["index"])]
        if lk_prob:
            bad = {r["url"] for r in shown if r["mo_coi"] or r["trang_cut"]}
            near = {t for s, t, z in lk_edges if s in bad and z in lk_zones} | \
                   {s for s, t, z in lk_edges if t in bad and z in lk_zones}
            shown = [r for r in shown if r["url"] in bad | near]
        if not shown:
            st.info("Không có trang nào khớp bộ lọc.")
        else:
            dark = getattr(getattr(st.context, "theme", None), "type", None) == "dark"
            st.iframe(lk.graph_html(lrun, shown, set(lk_zones), height=660, dark=dark), height=672)
            present = {lk._nhom_mau(r["loai"]) for r in shown}
            groups = {g: c for g, c in list(lk.MAU_LOAI.items()) + [(lk._nhom_mau("Trang khác"), lk.MAU_KHAC)]
                      if g in present}          # chú thích theo thứ tự màu cố định
            st.html('<div class="hdr-legend">' + "".join(
                f'<span><i style="background:{c[1] if dark else c[0]}"></i>{g}</span>' for g, c in groups.items())
                + '<span class="sep">Chấm to = sức mạnh nội bộ cao · viền đậm = mồ côi / cụt · viền đứt = noindex · '
                  'đường liền = trong nội dung, đứt = khối phụ, mờ = menu</span></div>')
    elif tab == "Trang mồ côi":
        huong_dan("**Trang mồ côi** = trang cho Google index nhưng **không bài / trang nào đặt link trong nội dung** trỏ "
                    "tới – chỉ có link ở menu / chân trang (hoặc không có link nào). Google ít coi trọng và người đọc khó "
                    "tìm tới. Cách sửa: thêm link từ các bài cùng chủ đề – cột **Nên thêm link từ** là gợi ý (cùng ngôn ngữ, "
                    "chủ đề gần nhất, chưa có link).")
        if not orphans:
            st.success("Không có trang mồ côi. 🎉")
        else:
            huong_dan("Trang danh mục / chính sách chỉ có link menu là bình thường – có thể bỏ qua.")
            show_table(pd.DataFrame([{"URL": r["path"], "Loại trang": r["loai"], "Link từ menu": r["vao_menu"],
                                      "Sức mạnh nội bộ": r["suc_manh"],
                                      "Nên thêm link từ": " · ".join(lk.goi_y(lrun, lk_rows, r["url"], "nguon"))}
                                     for r in orphans]), "lk-orphan", column_config=strength_col)
    elif tab == "Trang cụt":
        huong_dan("**Trang cụt** = trang index được nhưng **không link sang trang nào trong nội dung** – người đọc tới đây "
                    "không có bước tiếp theo (đọc thêm, xem sản phẩm, bảng giá). Cột **Nên link sang** là gợi ý.")
        if not deadends:
            st.success("Không có trang cụt. 🎉")
        else:
            show_table(pd.DataFrame([{"URL": r["path"], "Loại trang": r["loai"], "Link vào – nội dung": r["vao_nd"],
                                      "Nên link sang": " · ".join(lk.goi_y(lrun, lk_rows, r["url"], "dich"))}
                                     for r in deadends]), "lk-dead")
    else:
        f1, f2 = st.columns([1.2, 4])
        b_lang = f1.pills("Ngôn ngữ", ["vi", "en"], selection_mode="multi", format_func=str.upper, key="lk-b-lang") or []
        b_types = f2.multiselect("Loại trang", LOAI, key="lk-b-type", placeholder="Tất cả loại")
        huong_dan("**Sức mạnh nội bộ**: kiểu PageRank (trang mạnh nhất = 100). Link trong nội dung tính nặng nhất, khối phụ "
                   "vừa, menu / chân trang nhẹ.")
        show_table(lk.table([r for r in lk_rows if (not b_lang or r["lang"] in b_lang)
                             and (not b_types or r["loai"] in b_types)]), "lk-table", column_config=strength_col)

# ============================================================== Thay đổi
elif page == "🔄 So sánh 2 lần quét":
    tieu_de("So sánh 2 lần quét", "Cho biết **trên site có gì khác đi** giữa 2 bản quét (title, H1, meta, canonical, mã "
               "phản hồi, số từ, schema…) – kể cả khi không phải lỗi.\n\nKhác tab **Vấn đề** (cái gì đang sai trong MỘT "
               "bản quét).\n\nMỗi thay đổi đánh được **trạng thái + ghi chú** (vd. \"sửa chủ động khi upload bảng giá\") "
               "– lưu lại cho những lần so sau.")
    if len(runs) < 2:
        st.info("Cần ít nhất 2 lần quét để so sánh.")
        st.stop()
    with st.container(key="loc-diff"):
        c1, c2 = st.columns(2)
        new = c1.selectbox("Bản mới", runs, index=0, format_func=run_label)
        older = [r for r in runs if r["id"] < new["id"]]
        if not older:
            st.info("Không có bản quét nào cũ hơn bản đã chọn.")
            st.stop()
        old = c2.selectbox("So với bản cũ", older, index=0, format_func=run_label)
        if old["mode"] != new["mode"]:
            st.caption("Hai bản khác kiểu quét → chỉ so các URL có ở cả hai bản.")
        changes, moi, het = compare_runs(old["id"], new["id"])
        notes = gctd.load()
        dcnt = Counter(c["muc_do"] for c in changes)
        f1, f2 = st.columns([3, 2], vertical_alignment="bottom")
        levels = f1.pills("Mức độ", list(DIFF_TEN), wrap=True, selection_mode="multi", default=list(DIFF_TEN),
                          format_func=lambda k: f"{DIFF_TEN[k]} ({dcnt.get(k, 0)})", key="diff-lv") or []
        hide_known = f2.toggle("Ẩn thay đổi đã \"Đã biết\" / \"Đã xử lý\"", key="diff-hide")
    k = st.columns(3)
    k[0].metric("Thay đổi trên trang", len(changes), help=" · ".join(f"{DIFF_TEN[x]} {dcnt.get(x, 0)}" for x in DIFF_TEN))
    k[1].metric("Vấn đề mới", len(moi))
    k[2].metric("Vấn đề đã hết", len(het))
    tieu_de("Thay đổi trên trang", sub=True)
    shown = [c for c in changes if c["muc_do"] in levels and not (
        hide_known and notes.get(gctd.khoa(c), {}).get("trang_thai", "").startswith(("✅", "🛠")))]
    if not changes:
        st.success("Không có thay đổi nào giữa hai lần quét.")
    elif not shown:
        st.success("Không còn thay đổi nào ở bộ lọc đang chọn.")
    else:
        base_df = changes_table(shown).reset_index(drop=True)
        base_df.insert(0, "Trạng thái", [notes.get(gctd.khoa(c), {}).get("trang_thai", "") for c in shown])
        base_df["Ghi chú"] = [notes.get(gctd.khoa(c), {}).get("ghi_chu", "") for c in shown]
        st.caption("Bấm ô **Trạng thái** / **Ghi chú** để sửa – tự lưu.")
        ed = st.data_editor(
            base_df, hide_index=True, width="stretch", key=f"diff-ed-{old['id']}-{new['id']}",
            height=min(40 + 35 * len(base_df), 560),
            disabled=[c for c in base_df.columns if c not in ("Trạng thái", "Ghi chú")],
            column_config={"Trạng thái": st.column_config.SelectboxColumn("Trạng thái", options=gctd.TRANG_THAI,
                                                                          width="medium"),
                           "Ghi chú": st.column_config.TextColumn("Ghi chú", width="large"),
                           "Trước": st.column_config.TextColumn(width="large"),
                           "Sau": st.column_config.TextColumn(width="large")})
        changed = 0
        for c, (_, row) in zip(shown, ed.iterrows()):
            n = notes.get(gctd.khoa(c), {})
            tt, gc = row["Trạng thái"] or "", row["Ghi chú"] or ""
            if tt != n.get("trang_thai", "") or gc != n.get("ghi_chu", ""):
                gctd.save(c, tt, gc)
                changed += 1
        if changed:
            st.toast(f"Đã lưu {changed} ghi chú")
    tieu_de(f"Vấn đề mới ({len(moi)})", sub=True)
    show_table(issues_table(moi), "diff-moi", empty="Không có vấn đề mới.")
    tieu_de(f"Vấn đề đã hết ({len(het)})", sub=True)
    show_table(issues_table(het), "diff-het", empty="Không có vấn đề nào hết.")

# ============================================================== Tốc độ (CWV)
elif page == "⚡ Tốc độ (CWV)":
    c = cfg.get("cwv") or {}
    src = source_in_use(cfg)
    if site != "live" and src == "pagespeed":
        src = "lighthouse"
    devs = c.get("thiet_bi", ["mobile", "desktop"])
    main_pages = c.get("trang") or cfg["trang_chinh"]
    all_pages = cwv_all_pages(site)
    cur_c, prev_c = cwv_now(site)
    luc = [r["_luc"] for r in (cur_c or {}).get("results", []) if r.get("_luc")]
    tieu_de("Tốc độ – Core Web Vitals",
            ("Nguồn: **PageSpeed Insights của Google** (thêm số người dùng thật khi trang đủ lượt truy cập)."
             if src == "pagespeed" else "Nguồn: **Lighthouse chạy trên máy này** (chỉ số đo thử nghiệm).")
            + "\n\nBảng gộp **lần đo mới nhất của từng trang**: đo trang chính, đo toàn bộ hay đo lại một trang đều "
              "chỉ cập nhật đúng trang đó.\n\nLịch tự động: trang chính **mỗi tuần**, toàn bộ trang **đầu mỗi tháng**.\n\n"
              "Sửa một trang xong → **Đo lại trang này** ở khu Chi tiết bên dưới (hoặc trong 🔎 Hồ sơ trang).\n\n"
              "Ngưỡng Google: LCP tốt ≤ 2,5 s · CLS tốt ≤ 0,1 · INP tốt ≤ 200 ms (TBT thay INP khi đo thử nghiệm).",
            tom_tat=(f"Nguồn: {'PageSpeed' if src == 'pagespeed' else 'Lighthouse'} · lần đo mới nhất từng trang · "
                     f"mới nhất {ngay_than_thien(max(luc))}, cũ nhất {ngay_than_thien(min(luc))}") if luc else
                    "Chưa đo lần nào")
    with st.container(border=True, key="card-cwv-do"):
        st.markdown("**Đo mới**")
        b1, b2, _ = st.columns([1.3, 1.5, 2.2], vertical_alignment="center")
        n1, n2 = len(main_pages) * len(devs), len(all_pages) * len(devs)
        if b1.button(f"▶ Đo {len(main_pages)} trang chính", type="primary", width="stretch",
                     help=f"{n1} lượt đo, khoảng {max(1, n1 * 20 // 60)} phút"):
            run_id, _, _ = do_cwv(site)
            cwv_view.clear()
            st.rerun()
        if b2.button(f"▶ Đo toàn bộ {len(all_pages)} trang", width="stretch", disabled=not all_pages,
                     help=f"Mọi trang index được của lần quét toàn bộ gần nhất – {n2} lượt, khoảng "
                          f"{max(1, n2 * 20 // 60)} phút. Phải giữ cửa sổ này mở tới khi xong."):
            run_id, _, _ = do_cwv(site, pages=all_pages)
            cwv_view.clear()
            st.rerun()

    if not cur_c:
        st.info("Chưa có lần đo nào.")
        st.stop()
    issues = vd.loc(cwv_issues(cur_c, prev_c))
    measured = {r["path"] for r in cur_c["results"]}
    miss = [p for p in all_pages if p not in measured]
    ok = [r for r in cur_c["results"] if "loi" not in r]
    # ---- Số chính: mỗi thiết bị một khung 3 số (xếp theo chỉ số TỆ NHẤT của mỗi trang)
    dcols = st.columns(len(devs))
    for col, device in zip(dcols, devs):
        rows = [r for r in ok if r["thiet_bi"] == device]
        with col.container(border=True, key=f"card-cwv-tb-{device}"):
            st.markdown(f"**{THIET_BI[device]}** · {len(rows)} trang")
            if not rows:
                st.caption("Chưa đo.")
                continue
            cnt = Counter(worst_rating(r) for r in rows)
            m = st.columns(3)
            m[0].metric("Kém", cnt.get("kem", 0), help="Số trang có ít nhất một chỉ số ở mức Kém.")
            m[1].metric("Cần cải thiện", cnt.get("can_cai_thien", 0))
            m[2].metric("Điểm thấp nhất", min(r["score"] for r in rows))
    if miss:
        st.caption(f"⏳ {len(miss)} trang index được chưa đo lần nào – bấm **Đo toàn bộ** hoặc chờ lịch tháng.")

    # ---- Việc cần xử lý
    tieu_de(f"Việc cần xử lý ({len(issues)})", sub=True,
            guide="Vấn đề tốc độ của lần đo mới nhất từng trang. Mỗi dòng có gợi ý cải thiện theo đúng chỉ số bị chậm.")
    show_issues(issues, "cwv", default_levels=("loi", "canh_bao"))

    # ---- Chỉ số từng trang
    tieu_de("Chỉ số từng trang", sub=True, tom_tat="Bấm một dòng để xem đủ chỉ số và gợi ý.")
    with st.container(key="loc-cwv"):
        f1, f2, f3, f4 = st.columns([2.2, 1.2, 1.6, 2.6])
        cf_loai = f1.multiselect("Loại trang", LOAI, key="cwv-loai", placeholder="Tất cả loại")
        cf_lang = f2.pills("Ngôn ngữ", ["vi", "en"], selection_mode="multi", format_func=str.upper, key="cwv-lang") or []
        cf_dev = f3.pills("Thiết bị", devs, selection_mode="multi", format_func=THIET_BI.get, key="cwv-dev") or []
        cf_rate = f4.pills("Đánh giá", ["kem", "can_cai_thien", "tot"], selection_mode="multi", wrap=True,
                           format_func=DANH_GIA.get, key="cwv-rate") or []
        cf_q = st.text_input("Tìm URL", key="cwv-q", placeholder="Dán URL đầy đủ hoặc gõ một phần đường dẫn, vd. bang-gia")
    cf_qp = chuan_url_tim(cf_q)
    res_f = [r for r in cur_c["results"]
             if (not cf_loai or loai_trang(r["path"]) in cf_loai) and (not cf_lang or ngon_ngu(r["path"]) in cf_lang)
             and (not cf_dev or r["thiet_bi"] in cf_dev) and (not cf_qp or cf_qp.lower() in r["path"].lower())
             and (not cf_rate or ("loi" not in r and worst_rating(r) in cf_rate))]
    tdf = cwv_table({"results": res_f})
    if not tdf.empty:
        tdf.insert(2, "Đo lúc", [fmt_time(r["_luc"]) for r in res_f])
    st.caption(f"Đang hiện **{len(res_f)}** / {len(cur_c['results'])} lượt đo (trang × thiết bị)")
    show_table(tdf, "cwv", column_config={"Gợi ý cải thiện": st.column_config.TextColumn(width="large")},
               empty="Không có trang nào khớp bộ lọc.", hint=False)

    # ---- Chi tiết một trang
    tieu_de("Chi tiết & lịch sử một trang", sub=True)
    with st.container(key="loc-cwv-1"):
        paths = sorted({r["path"] for r in cur_c["results"]} | set(all_pages), key=lambda x: (LOAI.index(loai_trang(x)), x))
        p_pick = chon_url_co_loc("Trang", paths, "cwv-pick", allow_empty=False)
        d2, d3 = st.columns([2, 1.4], vertical_alignment="bottom")
        dev_pick = d2.segmented_control("Thiết bị", devs, format_func=THIET_BI.get, key="cwv-dev-pick",
                                        default=devs[0]) or devs[0]
        if d3.button("Đo lại trang này", width="stretch", help="Đo riêng trang này (mọi thiết bị) – khoảng 1 phút"):
            do_cwv(site, pages=[p_pick])
            cwv_view.clear()
            st.rerun()
    cwv_detail(site, p_pick, dev_pick, cur_c, src)

    st.download_button("Tải Excel (lần đo mới nhất từng trang)",
                       export_cwv(cur_c, issues).read_bytes(), file_name=f"cwv-{site}-{datetime.now():%Y%m%d-%H%M}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ============================================================== Search Console & GA4
elif page == "📈 Search Console & GA4":
    gs = gsettings()
    gc = gcfg(cfg)
    first, last = data_bounds()
    stt = sync_status()

    def _dmy(x):
        return f"{x[8:10]}/{x[5:7]}" if x else "–"
    tieu_de("Search Console & GA4", "Dữ liệu lấy từ Google bằng quyền **chỉ xem**, lưu theo ngày trên máy này – không "
            "chạm vào server website.\n\n- Lịch tự động cập nhật **mỗi sáng**.\n- 2–3 ngày gần nhất Google còn đang chốt "
            "số (có thể tăng nhẹ ở lần sau).\n- Search Console chỉ giữ 16 tháng; dữ liệu đã lưu trên máy thì giữ mãi.\n\n"
            "Hướng dẫn kết nối Google: ⚙️ Cài đặt › Kết nối Google.",
            tom_tat=(f"Search Console {first:%d/%m/%Y} → {last:%d/%m/%Y}"
                     + (f" · GA4 tới {_dmy(stt['ga4']['den'])}" if "ga4" in stt else "")
                     + f" · cập nhật {ngay_than_thien(stt['gsc']['luc'])}") if last else None)
    if not gs["email"]:
        st.info("Chưa kết nối Google. Làm theo hướng dẫn dưới đây một lần (khoảng 10 phút), rồi bấm **Kiểm tra kết nối**.")
        ket_noi_google_ui(mo=True)
        st.stop()

    # ---- Thanh bộ lọc: kỳ · so sánh · biểu đồ + nút cập nhật
    with st.container(border=True, key="card-ky-google"):
        p1, p2, p3, p4 = st.columns([2.2, 1.8, 1.6, 1.4], vertical_alignment="bottom")
        if p4.button("Cập nhật từ Google", type="primary", width="stretch",
                     help="Lấy phần dữ liệu còn thiếu (vài giây). Không chạm vào server website."):
            bar = st.progress(0.0, text="Đang bắt đầu…")
            try:
                google_sync(cfg, progress=lambda d, t_, m_: bar.progress(min(d / max(t_, 1), 1.0), text=m_))
            except GoogleError as e:
                bar.empty()
                st.error(str(e))
                st.stop()
            bar.empty()
            period_data.clear()
            st.toast("Đã cập nhật dữ liệu từ Google")
            st.rerun()
        if not last:
            st.info("Chưa có dữ liệu trên máy. Bấm **Cập nhật từ Google** (lần đầu lấy tối đa 16 tháng, khoảng 10 giây).")
            st.stop()
        remember("gsc-ky", "gsc_ky", "28 ngày gần nhất", PRESETS)
        preset = p1.selectbox("Kỳ báo cáo", PRESETS, key="gsc-ky")
        set_pref("gsc_ky", preset)
        if preset == "Tuỳ chỉnh":
            from datetime import timedelta as _td
            rng = p1.date_input("Từ ngày → đến ngày", value=(max(first, last - _td(days=27)), last),
                                min_value=first, max_value=last, format="DD/MM/YYYY", key="gsc-cur-rng")
            if not isinstance(rng, (tuple, list)) or len(rng) < 2:
                st.info("Chọn tiếp ngày kết thúc trong lịch.")
                st.stop()
            cur = (min(rng[0], rng[1]), max(rng[0], rng[1]))
        else:
            cur = preset_range(preset, last, first)
        remember("gsc-cmp", "gsc_so_sanh", SO_SANH[0], SO_SANH)
        cmp = p2.selectbox("So sánh với", SO_SANH, key="gsc-cmp")
        set_pref("gsc_so_sanh", cmp)
        custom_prev = None
        if cmp == "Tuỳ chỉnh":
            n_days = max(1, (cur[1] - cur[0]).days + 1)
            p_end = max(first, cur[0] - timedelta(days=1))
            p_start = max(first, p_end - timedelta(days=n_days - 1))
            prng = p2.date_input("Kỳ so sánh (từ → đến)", value=(p_start, p_end),
                                 min_value=first, max_value=last, format="DD/MM/YYYY", key="gsc-prev-rng")
            if isinstance(prng, (tuple, list)) and len(prng) >= 2:
                custom_prev = (min(prng[0], prng[1]), max(prng[0], prng[1]))
            elif isinstance(prng, (tuple, list)) and len(prng) == 1:
                st.info("Chọn tiếp ngày kết thúc cho kỳ so sánh trong lịch.")
                custom_prev = (prng[0], p_end)
            else:
                custom_prev = (p_start, p_end)
        remember("gsc-unit", "gsc_bieu_do", "Ngày", ["Ngày", "Tuần", "Tháng"])
        unit = p3.pills("Biểu đồ theo", ["Ngày", "Tuần", "Tháng"], wrap=True, selection_mode="single", key="gsc-unit") or "Ngày"
        set_pref("gsc_bieu_do", unit)
        prev = compare_range(cur, cmp, custom_prev=custom_prev)
        st.caption(f"Kỳ đang xem: **{cur[0]:%d/%m/%Y} → {cur[1]:%d/%m/%Y}** ({(cur[1] - cur[0]).days + 1} ngày)"
                   + (f" · so với {prev[0]:%d/%m/%Y} → {prev[1]:%d/%m/%Y}" if prev else " · không so sánh")
                   + (f"  \n⚠️ dữ liệu chỉ có từ {first:%d/%m/%Y}" if cur[0] < first else ""))

    data, an = period_data(str(cur[0]), str(cur[1]), cmp, stt["gsc"]["luc"],
                           prev_a=str(prev[0]) if prev else "", prev_b=str(prev[1]) if prev else "")
    d = data
    iruns = store.list_google_runs("index", limit=1)
    irun = store.get_google_run(iruns[0]["id"]) if iruns else None
    idx_iss = index_issues(irun["data"], cfg) if irun else []

    t = an["tong"]
    c, p = t["cur"], t["prev"]
    so = t["co_ky_truoc"] and prev is not None
    if prev is not None and not t["co_ky_truoc"]:
        st.caption(f"ℹ️ Kỳ so sánh chưa có dữ liệu Search Console (có từ {first:%d/%m/%Y}) – chưa hiện ▲▼.")
    # ---- Số chính: 4 số Search Console + 2 số GA4 trên một hàng
    m = st.columns(6)
    m[0].metric("Lượt nhấp", f"{c['clicks']:,}", delta=c["clicks"] - p["clicks"] if so else None,
                help="Nguồn: Search Console.")
    m[1].metric("Hiển thị", f"{c['impressions']:,}", delta=c["impressions"] - p["impressions"] if so else None,
                help="Nguồn: Search Console.")
    m[2].metric("CTR", f"{c['ctr'] * 100:.1f}%", delta=f"{(c['ctr'] - p['ctr']) * 100:+.1f} điểm %" if so else None,
                help="Nguồn: Search Console. Tỷ lệ nhấp = nhấp / hiển thị.")
    vt_metric(m[3], "Vị trí TB", f"{c['position']:.1f}", c["position"], p["position"] if so else None,
              help="Nguồn: Search Console. " + VT_HELP)
    if "organic" in t:
        ga_so = so and bool(t["organic_truoc"] or t["ai_truoc"])  # kỳ trước chưa có dữ liệu → không hiện ±
        m[4].metric("Phiên từ Google", t["organic"], delta=t["organic"] - t["organic_truoc"] if ga_so else None,
                    help="Nguồn: GA4 – phiên kênh Organic Search.")
        m[5].metric("Khách từ AI", t["ai"], delta=t["ai"] - t["ai_truoc"] if ga_so else None,
                    help="Nguồn: GA4 – phiên từ ChatGPT, Perplexity, Gemini, Copilot, Claude… "
                         "(ghi vào checklist GEO hằng tháng, aiVisits).")
    elif an.get("ga4_loi"):
        st.warning(f"GA4: {an['ga4_loi']}")
    daily = series(d["gsc"]["cur"].get("ngay", []), unit)
    if daily:
        u = unit.lower()
        g1, g2 = st.columns(2)
        with g1:
            st.altair_chart(daily_chart(daily, "clicks", f"Lượt nhấp theo {u}"), width="stretch")
        with g2:
            st.altair_chart(daily_chart(daily, "impressions", f"Lượt hiển thị theo {u}"), width="stretch")
        if unit != "Ngày":
            st.caption(f"Mỗi điểm = tổng một {u} (điểm đầu / cuối có thể là {u} chưa trọn).")

    # ---- Tab: 10 phần cũ gom còn 7 tab; tab "Cơ hội" và "Trang & từ khoá" có nút chọn phần con.
    # gsc_idx = số thứ tự phần cũ (0 Việc cần làm · 1 Cơ hội top 10 · 2 CTR thấp · 3 Tranh từ khoá · 4 Trang · 5 Từ khoá ·
    # 6 GA4 · 7 Index · 8 GEO tháng · 9 Chuyên sâu) – các khối bên dưới giữ nguyên, chỉ đổi điều kiện.
    all_iss = sort_issues(an["issues"] + idx_iss)
    n_ch = len(an["co_hoi"]) + len(an["ctr_thap"]) + len(an["tranh"])
    gsc_tabs = [f"Việc cần làm ({len(all_iss)})", f"Cơ hội ({n_ch})", "Trang & từ khoá", "GA4", "Index", "GEO tháng",
                "Chuyên sâu"]
    gsc_tab = tab_bar(gsc_tabs, "gsc-tab", "gsc_tab").split(" (")[0]
    gsc_idx = {"Việc cần làm": 0, "GA4": 6, "Index": 7, "GEO tháng": 8, "Chuyên sâu": 9}.get(gsc_tab)
    if gsc_tab == "Cơ hội":
        # giá trị cố định (1/2/3), số đếm chỉ ở nhãn – để `default` không đổi theo dữ liệu (tránh nuốt lần bấm)
        ten_ = {1: f"Cơ hội top 10 ({len(an['co_hoi'])})", 2: f"CTR thấp ({len(an['ctr_thap'])})",
                3: f"Tranh từ khoá ({len(an['tranh'])})"}
        gsc_idx = st.segmented_control("Phần", [1, 2, 3], key="gsc-sub-ch", label_visibility="collapsed",
                                       format_func=ten_.get, default=1) or 1
    elif gsc_tab == "Trang & từ khoá":
        sub_ = {"Trang": 4, "Từ khoá": 5}
        pick_ = st.segmented_control("Phần", list(sub_), key="gsc-sub-tk", label_visibility="collapsed",
                                     default="Trang") or "Trang"
        gsc_idx = sub_[pick_]
    if gsc_idx == 0:
        huong_dan("🔴 cần xử lý ngay · 🟡 nên xem · 🔵 cơ hội / ghi nhận. Mở rộng cột Chi tiết để xem từ khoá và việc nên làm.")
        show_issues(all_iss, "google", default_levels=("loi", "canh_bao", "thong_tin"))
    if gsc_idx == 1:
        huong_dan(f"Từ khoá ở vị trí 8–20 (cuối trang 1 – trang 2) có ≥ {gc['luot_hien_thi_toi_thieu']} lượt hiển thị: "
                   "gần lên top nhất, đáng đầu tư nội dung + link nội bộ trước.")
        show_table(gsc_keywords_table(an["co_hoi"]), "g-cohoi", empty="Chưa có từ khoá nào ở vị trí 8–20 đủ lượt hiển thị.")
    if gsc_idx == 2:
        huong_dan("Trang đứng top 10 nhưng lượt nhấp < một nửa mức thường gặp ở vị trí đó → viết lại meta description "
                   "(giữ nguyên title SEO).")
        show_table(ctr_table(an), "g-ctr", empty="Không có trang nào CTR thấp bất thường.")
    if gsc_idx == 3:
        huong_dan("Từ khoá có ≥ 2 trang cùng ngôn ngữ cùng nhận nhiều lượt hiển thị (đã bỏ từ khoá thương hiệu "
                   "và cặp trang VI ↔ EN). Không tự gộp / đổi URL – chọn trang chính rồi chỉnh nội dung + link nội bộ.")
        show_table(tranh_table(an), "g-tranh", empty="Không có từ khoá nào bị nhiều trang tranh nhau.",
                     column_config={"Các trang tranh nhau": st.column_config.TextColumn(width="large")})
    if gsc_idx == 4:
        show_table(gsc_pages_table(an), "g-pages")
        pick = chon_url_co_loc("Từ khoá của một trang", [r["path"] for r in an["pages"]], "gsc-page",
                               allow_empty=True, empty_label="— chọn một trang —")
        if pick:
            rows = [{"Từ khoá": q, "Lượt nhấp": dd["clicks"], "Lượt hiển thị": dd["impressions"],
                     "Vị trí TB": round(dd["position"], 1)}
                    for q, dd in sorted(page_queries(d, pick).items(), key=lambda kv: -kv[1]["impressions"])]
            show_table(pd.DataFrame(rows), "g-page-kw", empty="Trang này chưa có từ khoá trong kỳ.")
    if gsc_idx == 5:
        hide_brand = st.toggle("Ẩn từ khoá thương hiệu", value=False)
        kw = [k for k in an["keywords"] if not (hide_brand and k["thuong_hieu"])]
        show_table(gsc_keywords_table(kw), "g-kw")
    if gsc_idx == 6:
        if not an["ga4"]:
            st.info(an.get("ga4_loi") or "Chưa có GA4 – điền GA4_PROPERTY_ID trong ⚙️ Cài đặt (hoặc .env) rồi lấy dữ liệu lại.")
        else:
            st.markdown(f"**Kênh** (chỉ {ACTIVE_HOST}, đã lọc lưu lượng nội bộ theo bộ lọc GA4)")
            show_table(ga4_channels_table(an), "g-kenh", hint=False)
            st.markdown("**Trang đích của khách từ Google**")
            show_table(ga4_organic_table(an), "g-organic", empty="Chưa có phiên nào từ Google.")
            st.markdown("**Khách từ công cụ AI** (ChatGPT, Perplexity, Gemini, Copilot, Claude…)")
            ai_df = ai_table(an)
            if ai_df.empty:
                st.caption("Chưa có lượt nào trong kỳ này.")
            else:
                show_table(ai_df, "g-ai")
    if gsc_idx == 7:
        huong_dan("Trạng thái index THẬT trong Google (URL Inspection) – mọi URL trong sitemap + trang cố ý noindex "
                   "(lịch tự động kiểm tra mỗi tuần). "
                   "Hạn mức Google 2000 URL/ngày; mỗi URL ~1 giây.")
        if st.button("Kiểm tra index ngay"):
            bar = st.progress(0.0, text="Đang bắt đầu…")
            try:
                rid, _, _ = google_index(progress=lambda dn, tt, mm: bar.progress(min(dn / max(tt, 1), 1.0), text=mm))
            except GoogleError as e:
                bar.empty()
                st.error(str(e))
                st.stop()
            bar.empty()
            st.toast(f"Đã kiểm tra index (lần #{rid})")
            st.rerun()
        if irun:
            st.markdown(f"Lần kiểm tra gần nhất: {fmt_time(irun['started'])} · {irun['kieu']} "
                        "(trang kiểm tra lẻ / hàng loạt sau đó được gộp vào đây)")
            show_table(index_table(irun["data"]), "g-index")
        else:
            st.info("Chưa kiểm tra lần nào.")

        st.markdown("##### Kiểm tra danh sách URL")
        huong_dan("Dán URL (mỗi dòng một URL, hoặc đường dẫn bắt đầu bằng /). Chỉ nhận URL của hdrmerge.com – "
                   "Search Console chỉ kiểm tra được URL của site mình. Tối đa 300 URL/lần, ~1 giây/URL.")
        bulk_txt = st.text_area("Danh sách URL", key="idx-bulk", height=140, label_visibility="collapsed",
                                placeholder="https://hdrmerge.com/blog/bai-moi/\n/en/blog/new-post/")
        b_ok, b_bad = parse_url_list(bulk_txt or "", cfg["sites"]["live"]["base"])
        if b_bad:
            st.warning(f"Bỏ qua {len(b_bad)} dòng không thuộc hdrmerge.com: " + ", ".join(b_bad[:5])
                       + (" …" if len(b_bad) > 5 else ""))
        if st.button(f"Kiểm tra {len(b_ok[:300])} URL", disabled=not b_ok, key="idx-bulk-btn"):
            bar = st.progress(0.0, text="Đang bắt đầu…")
            try:
                st.session_state["idx-bulk-res"] = google_index_paths(
                    b_ok[:300], progress=lambda dn, tt, mm: bar.progress(min(dn / max(tt, 1), 1.0), text=mm))
            except GoogleError as e:
                st.error(str(e))
            bar.empty()
        bres = st.session_state.get("idx-bulk-res")
        if bres:
            bdf = index_table({"base": cfg["sites"]["live"]["base"].rstrip("/"), "results": bres})
            n_ok = sum(1 for r in bres if r.get("verdict") == "PASS")
            st.markdown(f"**Kết quả: {n_ok}/{len(bres)} URL đã index**")
            show_table(bdf, "g-index-bulk")
            buf = io.BytesIO()
            bdf.to_excel(buf, index=False)
            st.download_button("Tải Excel", buf.getvalue(), f"index-{datetime.now():%Y-%m-%d-%H%M}.xlsx",
                               key="idx-bulk-xlsx")

        st.markdown("##### 🆕 URL mới trong sitemap")
        huong_dan("Lịch tự động mỗi sáng so sitemap với các URL đã biết. URL mới được kiểm tra index ngay, rồi sau 3, 7 và "
                   "14 ngày cho tới khi Google index. Quá 14 ngày chưa index → nên vào Search Console bấm "
                   "\"Yêu cầu lập chỉ mục\".")
        um = url_moi.all_rows()
        if um:
            show_table(pd.DataFrame(url_moi.table_rows()), "g-url-moi")
            late_rows = [r for r in um if r["trang_thai"] in ("qua_han", "dang_theo_doi") and r["lan_kiem"]]
            if late_rows:
                st.markdown("Mở thẳng Search Console để yêu cầu lập chỉ mục: " + " · ".join(
                    f"[{r['path']}](https://search.google.com/search-console/inspect?resource_id="
                    f"{quote(gsettings()['gsc_site'], safe='')}&id={quote(cfg['sites']['live']['base'].rstrip('/') + r['path'], safe='')})"
                    for r in late_rows[:15]))
        else:
            st.info("Chưa có URL mới. Lần chạy tự động đầu tiên chỉ ghi nhận các URL đang có; "
                    "từ lần sau, bài / trang mới thêm vào sitemap sẽ hiện ở đây.")
    if gsc_idx == 8:
        huong_dan("Số liệu cho **checklist GEO hằng tháng** trên claude.ai. Công cụ tính từ dữ liệu đã lưu (Search Console, "
                   "GA4, lần quét gần nhất, kiểm tra index). Muốn ghi vào checklist: nói với Claude "
                   "**\"cập nhật checklist GEO tháng …\"** – Claude chỉ điền ô còn trống, ô đã có số khác thì hỏi trước. "
                   "Lịch tự động lưu số liệu tháng trước vào ngày 3 hằng tháng.")
        months_g = []
        y_, m_ = last.year, last.month
        for _ in range(6):
            months_g.append(f"{y_}-{m_:02d}")
            y_, m_ = (y_ - 1, 12) if m_ == 1 else (y_, m_ - 1)
        mg = st.selectbox("Tháng", months_g, index=1 if len(months_g) > 1 else 0, key="geo-month")
        gd = geo.month_metrics(cfg, mg)
        if gd["ghi_chu_ky"]:
            st.caption(f"⚠️ {gd['ghi_chu_ky']}")
        ct = gd["chi_tiet"]
        gm = st.columns(4)
        gm[0].metric("Lượt nhấp Google (gscClicks)", gd["metrics"].get("gscClicks", "–"))
        gm[1].metric("Lượt hiển thị", (ct.get("gsc") or {}).get("impressions", "–"))
        gm[2].metric("Phiên từ công cụ AI (aiVisits)", gd["metrics"].get("aiVisits", "–"))
        gm[3].metric("Phiên từ Google (GA4)", ct.get("organic", "–"))
        if ct.get("ai_nguon"):
            st.markdown("**Nguồn AI:** " + " · ".join(f"{k} {v}" for k, v in sorted(ct["ai_nguon"].items(), key=lambda x: -x[1])))
        st.markdown("**Đề xuất cho các việc trong checklist** (trạng thái hiện tại của site)")
        show_table(pd.DataFrame([{"Việc": k, "Trạng thái": {"done": "✅ xong", "part": "🟡 một phần", "todo": "⬜ chưa"}.get(v["s"], v["s"]),
                                  "Ghi chú": v["note"]} for k, v in gd["items"].items()]), "geo-items", hint=False)
        st.caption("Ghi chú gợi ý cho ô notes: " + gd["notes_goi_y"])
        if st.button("Lưu số liệu tháng này", help="Lưu vào du-lieu/geo/ để Claude đọc khi cập nhật checklist"):
            st.toast(f"Đã lưu {geo.save(gd).name}")
        st.markdown(f"[Mở checklist GEO trên claude.ai]({geo.CHECKLIST_URL})")
    if gsc_idx == 9:
        xem_chuyen_sau(cur, prev if so else None, gc)

    xl_name, xl_bytes = google_excel(str(cur[0]), str(cur[1]), cmp, stt["gsc"]["luc"], irun["id"] if irun else None,
                                     prev_a=str(prev[0]) if prev else "", prev_b=str(prev[1]) if prev else "")
    st.download_button("Tải báo cáo Excel của kỳ này (chọn Tháng trước = báo cáo tháng)", xl_bytes, file_name=xl_name,
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ============================================================== Từ khoá mục tiêu
elif page == "🎯 Từ khoá":
    first, last = data_bounds()
    tieu_de("Từ khoá mục tiêu", "Theo dõi theo **bộ từ khoá** – mỗi bộ có thể chọn **một hoặc nhiều quốc gia mục tiêu** "
               "và một mục tiêu vị trí (top 3 / 10 / 20), vd. \"Mode – Mỹ & Anh\".\n\n"
               "- **Vị trí** = vị trí TRUNG BÌNH trên Google (Search Console), không phải một lần tìm cụ thể.\n"
               "- Một từ khoá có thể dẫn tới **nhiều URL** trên Google – bảng hiện đầy đủ số URL và chi tiết từng URL.\n"
               "- **On-page**: điểm trang đích của từ khoá (thu gọn ở cuối trang, mở khi cần).\n\n"
               "Thêm / sửa / xoá từ khoá: khung **Quản lý bộ từ khoá**.",
            tom_tat=f"Nguồn: Search Console tới {last:%d/%m/%Y} · On-page: Quét website" if last else None)
    if not last:
        st.info("Chưa có dữ liệu Search Console – vào mục 📈 Search Console & GA4 bấm **Cập nhật từ Google**.")
        st.stop()
    sets = tk.list_sets()
    paths_all = [""] + cwv_all_pages(site)
    with st.expander("Quản lý bộ từ khoá" + (f" ({len(sets)} bộ)" if sets else ""), expanded=not sets):
        m1, m2, m3 = st.tabs(["Tạo bộ mới", "Thêm / sửa / xoá từ khoá", "Sửa / xoá bộ"])
        with m1:
            c1, c2, c3 = st.columns([2.2, 2.4, 1.4])
            nb_ten = c1.text_input("Tên bộ", key="tkb-ten", placeholder="vd. Mode – Mỹ & Anh")
            nb_qg = chon_thi_truong_multi("Thị trường mục tiêu (1 hoặc nhiều quốc gia)", "", "tkb-qg", container=c2)
            nb_mt = c3.selectbox("Mục tiêu", list(tk.MUC_TIEU), index=1, format_func=tk.MUC_TIEU.get, key="tkb-mt")
            if st.button("Tạo bộ", type="primary", disabled=not nb_ten.strip(), key="tkb-tao"):
                new_id = tk.add_set(nb_ten, nb_qg, nb_mt)
                st.session_state["tkb-chon"] = new_id
                st.toast(f"Đã tạo bộ \"{nb_ten}\" – thêm từ khoá ở tab bên cạnh")
                st.rerun()
        with m2:
            if not sets:
                st.caption("Tạo bộ trước.")
            else:
                ids_ = [b["id"] for b in sets]
                if st.session_state.get("tkb-chon") not in ids_:
                    st.session_state["tkb-chon"] = ids_[0]
                bid = st.selectbox("Bộ", ids_, key="tkb-chon", format_func=lambda i: next(
                    f"{b['ten']} · {tt.ten(b['thi_truong'])} · {b['n']} từ" for b in sets if b["id"] == i))
                bo = next(b for b in sets if b["id"] == bid)
                kws_b = tk.list_keywords(bid)
                a1, a2 = st.columns([2.2, 2.8])
                new_kw_raw = a1.text_area(
                    "Nhập một hoặc nhiều từ khoá (mỗi dòng 1 từ khoá, hoặc ngăn cách bằng dấu phẩy / chấm phẩy)",
                    key="tk-new", height=108,
                    placeholder="chỉnh màu ảnh nội thất\nhdr merge bất động sản\nchỉnh ảnh kiến trúc")
                new_kind = a1.selectbox("Kiểu khớp", list(tk.KIEU_KHOP), format_func=tk.KIEU_KHOP.get, key="tk-kind",
                                        help="Đúng từ khoá: chỉ đúng cụm đó. Có chứa: gộp mọi cách tìm có chứa cụm đó.")
                with a2:
                    new_page = chon_url_co_loc(
                        "Trang đích mong muốn (tuỳ chọn)", [p for p in paths_all if p], "tk-page",
                        allow_empty=True, empty_label="— không đặt —",
                        help="Đặt trang đích → công cụ báo khi Google xếp trang khác cho từ khoá này. Có thể lọc theo Loại trang hoặc dán URL đầy đủ.")
                parsed_kws = tk.parse_keywords_input(new_kw_raw)
                btn_lbl = f"Thêm {len(parsed_kws)} từ khoá" if len(parsed_kws) > 1 else "Thêm từ khoá"
                if st.button(btn_lbl, type="primary", disabled=not parsed_kws, key="tk-add"):
                    res_b = tk.add_keywords_bulk(bid, parsed_kws, new_kind, new_page)
                    msg_parts = [f"thêm mới {res_b['added']}"]
                    if res_b["updated"]:
                        msg_parts.append(f"cập nhật {res_b['updated']}")
                    if res_b["skipped"]:
                        msg_parts.append(f"bỏ qua {res_b['skipped']} trùng")
                    st.toast(f"Đã xử lý vào {bo['ten']}: " + ", ".join(msg_parts))
                    st.rerun()
                st.markdown(f"**Gợi ý cho bộ này** ({tt.ten(bo['thi_truong'])}, 28 ngày gần nhất)")
                have = {k["tu_khoa"] for k in kws_b}
                options = [("gsc", x["query"], "chinh_xac", "",
                            f"{x['query']}  ·  {x['impressions']} hiển thị, vị trí {x['position']:.1f}, trang {x['page']}")
                           for x in tk.suggestions(last - timedelta(days=27), last, 30, bo["thi_truong"], bid)]
                for kw_, kind_, page_, note_ in tk.GOI_Y_CHIEN_LUOC:
                    if kw_ not in have and kw_ not in {o[1] for o in options}:
                        options.append(("cl", kw_, kind_, page_, f"{kw_}  ·  chiến lược{(' – ' + note_) if note_ else ''}"
                                                                 f"{(' – trang đích ' + page_) if page_ else ''}"))
                opt_map = {o[1]: o for o in options}
                pick_s = st.multiselect("Gợi ý", list(opt_map), key=f"tk-sug-{bid}",
                                        format_func=lambda q: ("🔎 " if opt_map[q][0] == "gsc" else "🎯 ") + opt_map[q][4],
                                        placeholder="🔎 = đang có lượt hiển thị · 🎯 = từ khoá chiến lược",
                                        label_visibility="collapsed")
                if st.button(f"Thêm {len(pick_s)} từ khoá đã chọn", disabled=not pick_s, key="tk-add-sug"):
                    for q in pick_s:
                        tk.add_keyword(q, opt_map[q][2], opt_map[q][3], bo_id=bid)
                    st.rerun()
                if kws_b:
                    st.markdown(f"**Từ khoá trong bộ ({len(kws_b)})** – sửa thẳng trong bảng (Trang đích có thể dán URL đầy đủ "
                                "hoặc nhiều URL cách nhau dấu phẩy), tích ô Xoá để bỏ, rồi bấm Lưu thay đổi")
                    kind_names = list(tk.KIEU_KHOP.values())
                    KDAT = "— không đặt —"
                    ed_df = pd.DataFrame([{"Xoá": False, "Từ khoá": k["tu_khoa"], "Kiểu khớp": tk.KIEU_KHOP.get(k["kieu"]),
                                           "Trang đích": k["trang_dich"] or KDAT, "Ghi chú": k["ghi_chu"] or ""}
                                          for k in kws_b])
                    ver = st.session_state.get(f"tk-ed-ver-{bid}", 0)
                    ed = st.data_editor(
                        ed_df, key=f"tk-ed-{bid}-{ver}", hide_index=True, width="stretch", num_rows="fixed",
                        column_config={
                            "Xoá": st.column_config.CheckboxColumn(width="small"),
                            "Từ khoá": st.column_config.TextColumn(required=True),
                            "Kiểu khớp": st.column_config.SelectboxColumn(options=kind_names, required=True),
                            "Trang đích": st.column_config.TextColumn(
                                help="Nhập đường dẫn (/bang-gia/) hoặc dán URL đầy đủ; có thể nhập nhiều URL cách nhau bằng dấu phẩy"),
                            "Ghi chú": st.column_config.TextColumn()})
                    n_del = int(ed["Xoá"].sum())
                    changed = [(o, n) for o, n in zip(kws_b, ed.to_dict("records")) if not n["Xoá"] and (
                        " ".join(str(n["Từ khoá"] or "").lower().split()) != o["tu_khoa"]
                        or n["Kiểu khớp"] != tk.KIEU_KHOP.get(o["kieu"])
                        or tk.join_trang_dich("" if n["Trang đích"] in (None, KDAT) else n["Trang đích"]) != (o["trang_dich"] or "")
                        or (n["Ghi chú"] or "") != (o["ghi_chu"] or ""))]
                    label = " · ".join(x for x in (f"sửa {len(changed)}" if changed else "",
                                                   f"xoá {n_del}" if n_del else "") if x)
                    if st.button(f"Lưu thay đổi ({label})" if label else "Lưu thay đổi", type="primary",
                                 disabled=not label, key=f"tk-ed-save-{bid}"):
                        rev = {v: k for k, v in tk.KIEU_KHOP.items()}
                        tk.remove_keywords([o["tu_khoa"] for o, n in zip(kws_b, ed.to_dict("records")) if n["Xoá"]], bid)
                        errs = [e for e in (tk.update_keyword(bid, o["tu_khoa"], n["Từ khoá"], rev.get(n["Kiểu khớp"]),
                                                              "" if n["Trang đích"] in (None, KDAT) else n["Trang đích"],
                                                              n["Ghi chú"] or "")
                                            for o, n in changed) if e]
                        st.session_state[f"tk-ed-ver-{bid}"] = ver + 1
                        if errs:
                            st.session_state["tk-ed-loi"] = errs
                        else:
                            st.toast(f"Đã lưu ({label})")
                        st.rerun()
                    for e in st.session_state.pop("tk-ed-loi", []):
                        st.error(f"Chưa lưu được: {e}")
        with m3:
            if not sets:
                st.caption("Chưa có bộ nào.")
            else:
                eid = st.selectbox("Bộ", [b["id"] for b in sets], key="tkb-sua",
                                   format_func=lambda i: next(b["ten"] for b in sets if b["id"] == i))
                eb = next(b for b in sets if b["id"] == eid)
                kws_eb = [k["tu_khoa"] for k in tk.list_keywords(eid)]
                e1, e2, e3 = st.columns([2.2, 2.4, 1.4])
                e_ten = e1.text_input("Tên bộ", value=eb["ten"], key=f"tkb-eten-{eid}")
                e_qg = chon_thi_truong_multi("Thị trường mục tiêu (1 hoặc nhiều quốc gia)", eb["thi_truong"],
                                             f"tkb-eqg-{eid}", queries=kws_eb, container=e2)
                e_mt = e3.selectbox("Mục tiêu", list(tk.MUC_TIEU), index=list(tk.MUC_TIEU).index(eb["muc_tieu"])
                                    if eb["muc_tieu"] in tk.MUC_TIEU else 1, format_func=tk.MUC_TIEU.get,
                                    key=f"tkb-emt-{eid}")
                goi_y_qg = tk.goi_y_quoc_gia_bo(eid, last - timedelta(days=27), last)
                cur_qgs = set(tt.parse_codes(e_qg))
                new_qgs = [(c_, imp_, clk_) for c_, imp_, clk_ in goi_y_qg if c_ not in cur_qgs and imp_ > 0]
                if new_qgs:
                    st.caption("💡 **Quốc gia đang có lượt tìm các từ khoá trong bộ này (GSC 28 ngày):** "
                               + " · ".join(f"{tt.ten(c_)} ({imp_:,} hiển thị, {clk_} nhấp)" for c_, imp_, clk_ in new_qgs[:8]))
                s1, s2 = st.columns([1, 3])
                if s1.button("Lưu", key="tkb-luu"):
                    tk.update_set(eid, e_ten, e_qg, e_mt)
                    st.rerun()
                sure = s2.checkbox(f"Xoá bộ \"{eb['ten']}\" và {eb['n']} từ khoá trong bộ", key=f"tkb-xoa-ok-{eid}")
                if s2.button("Xoá bộ", disabled=not sure, key="tkb-xoa"):
                    tk.delete_set(eid)
                    st.rerun()
    if not sets:
        st.info("Chưa có bộ từ khoá nào – tạo bộ đầu tiên ở khung trên (vd. \"Mode – Việt Nam\", thị trường Việt Nam).")
        st.stop()

    cur, prev, unit, nn_tk = ky_card("tk", "7 ngày gần nhất", nn=True)
    op_run, op_pages = op_ban_quet(site)
    op_cap = op_cap_tat_ca()
    op_all, op_bo = [], {}                    # kết quả on-page mọi bộ (gộp cặp trùng) – vẽ ở phần cuối trang
    if any(b["thi_truong"] for b in sets):
        if not tt.co_du_lieu():
            st.warning("Chưa có dữ liệu theo quốc gia – vào 📈 Search Console & GA4 bấm **Cập nhật từ Google** một lần.")
        huong_dan(QG_NOTE)
    for bo in sets:
        kws_b = tk.list_keywords(bo["id"])
        rows_tk = tk.stats(cur, prev, kws_b, bo["thi_truong"]) if kws_b else []
        n_bo = len(rows_tk)
        if nn_tk != "Cả hai":   # ngôn ngữ theo trang đích; chưa đặt thì theo trang Google đang xếp; không có trang → bỏ
            rows_tk = [k for k in rows_tk if (tk.parse_trang_dich(k.get("trang_dich"))[:1] or [k["cur"]["top_page"]])[0]
                       and ngon_ngu(urlparse((tk.parse_trang_dich(k.get("trang_dich"))[:1] or [k["cur"]["top_page"]])[0]).path or "/") == nn_tk.lower()]
        sm = tk.tom_tat_bo(rows_tk, bo["muc_tieu"])
        al = tk.alerts(rows_tk)
        c_, p_ = sm["cur"], sm["prev"]
        onp = {}
        if op_pages and rows_tk:
            # Dùng trang đích đầu tiên để chấm on-page (hoặc trang Google đang xếp cao nhất nếu chưa đặt)
            rows_op = [{**k, "trang_dich": (tk.parse_trang_dich(k.get("trang_dich"))[:1] or [""])[0]} for k in rows_tk]
            for r_ in op.cham_bo(rows_op, op_pages, {k["tu_khoa"]: k["cur"]["top_page"] for k in rows_tk}, op_cap):
                onp[r_["tu_khoa"]] = r_
                if r_["path"] and (r_["tu_khoa"], r_["path"]) not in {(x["tu_khoa"], x["path"]) for x in op_all}:
                    op_all.append(r_)
                    op_bo[r_["tu_khoa"]] = bo["ten"]
        with st.container(border=True, key=f"card-bo-{bo['id']}"):
            st.html(f'<div class="hdr-group"><b>🎯 {html_escape(bo["ten"])}</b>'
                    f'<span class="hdr-chip">{tt.ten(bo["thi_truong"])}</span>'
                    f'<span class="hdr-chip">Mục tiêu: {tk.MUC_TIEU.get(bo["muc_tieu"], bo["muc_tieu"])}</span>'
                    + (f'<span class="hdr-chip">{nn_tk}: {len(rows_tk)} / {n_bo} từ khoá</span>' if nn_tk != "Cả hai" else "")
                    + (f'<span class="hdr-chip">⚠️ {len([a for a in al if a["muc_do"] != "thong_tin"])} cảnh báo</span>'
                       if any(a["muc_do"] != "thong_tin" for a in al) else "") + "</div>")
            if not kws_b:
                st.caption("Bộ chưa có từ khoá – thêm ở Quản lý bộ từ khoá › Thêm / sửa / xoá từ khoá.")
                continue
            if not rows_tk:
                st.caption(f"Bộ không có từ khoá nào có trang {nn_tk} – đổi công tắc Ngôn ngữ trang ở khung kỳ phía trên.")
                continue
            m = st.columns(5)
            m[0].metric("Có số / tổng", f"{c_['co_so']} / {sm['n']}",
                        help="Từ khoá có lượt hiển thị trong kỳ (từ khoá quá ít lượt tìm thì Google ẩn)")
            m[1].metric(f"Đạt top {bo['muc_tieu']}", c_["dat"], delta=doi(c_["dat"], p_["dat"] if prev else None),
                        help=f"Số từ khoá có vị trí TB ≤ {bo['muc_tieu']} (mục tiêu của bộ).")
            m[2].metric("Top 3", c_["top3"], delta=doi(c_["top3"], p_["top3"] if prev else None))
            vt_metric(m[3], "Vị trí TB", f"{c_['vi_tri']:.1f}" if c_["vi_tri"] else "–", c_["vi_tri"],
                      p_["vi_tri"] if prev else None)
            m[4].metric("Lượt nhấp", c_["clicks"], delta=doi(c_["clicks"], p_["clicks"] if prev else None))

            def trend(k):
                a, b = k["cur"]["position"], k["prev"].get("position")
                if a is None:
                    return "⚪ chưa có số"
                if b is None:
                    return "🆕 mới có số"
                d = b - a
                return "⬆️ lên" if d >= 1 else ("⬇️ xuống" if d <= -1 else "➖ giữ")

            def _fmt_urls_gsc(k):
                pds = k["cur"].get("pages_detail") or []
                if not pds:
                    return k["cur"].get("top_page") or ""
                if len(pds) == 1:
                    return pds[0]["page"]
                return " · ".join(f"{p['page']} (vt {p['position']:.1f}, {p['impressions']} HT)" for p in pds[:5])

            def _fmt_dung_trang(k):
                targets = tk.parse_trang_dich(k.get("trang_dich"))
                top_p = k["cur"].get("top_page")
                if not targets or not top_p:
                    return ""
                if top_p in targets:
                    return "✅"
                ranked = {p["page"] for p in (k["cur"].get("pages_detail") or [])}
                return "🟡 (URL phụ)" if (ranked & set(targets)) else "⚠️"

            with st.expander(f"Xem {sm['n']} từ khoá" + (f" · {len(al)} cảnh báo / ghi nhận" if al else "")):
                show_table(so_hoa(pd.DataFrame([{
                    "Từ khoá": k["tu_khoa"],
                    "Vị trí": round(k["cur"]["position"], 1) if k["cur"]["position"] else None,
                    "Kỳ trước": round(k["prev"]["position"], 1) if k["prev"].get("position") else None,
                    "Xu hướng": trend(k),
                    "Đạt": "✅" if k["cur"]["position"] and k["cur"]["position"] <= bo["muc_tieu"] else "",
                    "Lượt nhấp": k["cur"]["clicks"], "Lượt hiển thị": k["cur"]["impressions"],
                    "Số URL (GSC)": k["cur"].get("so_url") or None,
                    "Google xếp trang": k["cur"]["top_page"],
                    "Các URL xếp hạng (GSC)": _fmt_urls_gsc(k),
                    "Trang đích": k.get("trang_dich") or "",
                    "Đúng trang": _fmt_dung_trang(k),
                    "On-page": op.nhan_diem(onp[k["tu_khoa"]]) if k["tu_khoa"] in onp else "–",
                    "Khớp": tk.KIEU_KHOP[k["kieu"]], "Cách tìm khớp": ", ".join(k["cur"]["queries"][:8]),
                } for k in rows_tk]), ["Vị trí", "Kỳ trước", "Số URL (GSC)"]), f"tk-tbl-{bo['id']}",
                    column_config={"Vị trí": st.column_config.NumberColumn(format="%.1f"),
                                   "Kỳ trước": st.column_config.NumberColumn(format="%.1f"),
                                   "Các URL xếp hạng (GSC)": st.column_config.TextColumn(width="large")})
                multi_kws = [k for k in rows_tk if (k["cur"].get("so_url") or 0) > 1]
                if multi_kws:
                    st.markdown(f"**🔗 Chi tiết từ khoá dẫn tới nhiều URL trong GSC ({len(multi_kws)} từ khoá)**")
                    multi_rows = []
                    for k in multi_kws:
                        tot_imp = max(k["cur"]["impressions"], 1)
                        for idx_p, pd_ in enumerate(k["cur"].get("pages_detail") or [], 1):
                            multi_rows.append({
                                "Từ khoá": k["tu_khoa"],
                                "Thứ tự URL": f"#{idx_p}" + (" (Chính)" if idx_p == 1 else ""),
                                "URL trên Google": pd_["page"],
                                "Vị trí TB": round(pd_["position"], 1),
                                "Lượt nhấp": pd_["clicks"],
                                "Lượt hiển thị": pd_["impressions"],
                                "Tỷ trọng hiển thị %": round(pd_["impressions"] / tot_imp * 100, 1),
                            })
                    show_table(pd.DataFrame(multi_rows), f"tk-multi-url-{bo['id']}", hint=False)
                if al:
                    show_issues(sort_issues(al), f"tk-al-{bo['id']}", default_levels=("loi", "canh_bao", "thong_tin"))

    with st.expander(f"Chấm điểm on-page theo từ khoá đích ({len(op_all)} từ khoá – mở khi cần)", expanded=False):
        huong_dan(
            "Mỗi từ khoá được chấm trên **trang đích** của nó (cột Trang đích trong Quản lý bộ từ khoá; chưa đặt thì lấy trang "
            "Google đang xếp cao nhất). 6 mục tính điểm, xếp theo mức quan trọng: H1 · meta description · 100 chữ đầu bài · "
            "anchor link nội bộ trỏ về · alt ảnh · không có trang khác nhắm cùng từ.\n\n"
            "✅ có nguyên cụm từ khoá · 🟡 có đủ các chữ nhưng không liền cụm · 🔴 chưa có · ⚪ chưa có dữ liệu.\n\n"
            "**Title và URL chỉ ghi nhận** – giữ nguyên title SEO, không đổi URL đã index. Trang **EN** chấm riêng ở tab EN "
            "(EN đang tạm gác – không đưa vào việc cần làm). Bấm một dòng để xem đủ nội dung; chọn từ khoá bên dưới để xem "
            "từng mục và việc nên làm.")
        if not op_run:
            st.info("Chưa có lần quét toàn site nào – vào 🔍 Quét & lịch sử để quét.")
        elif not op_all:
            st.caption("Chưa có từ khoá nào có trang đích (đặt trang đích ở Quản lý bộ từ khoá, hoặc chờ Google xếp trang).")
        else:
            st.caption(op_ghi_chu_quet(op_run))
            op_vi = [r for r in op_all if not r["en"]]
            op_en = [r for r in op_all if r["en"]]
            op_tab = tab_bar([f"Trang tiếng Việt ({len(op_vi)})", f"Trang EN ({len(op_en)})"], "tk-op-tab", "tk_op_tab")
            op_ds = op_en if op_tab.startswith("Trang EN") else op_vi
            op_ds = sorted(op_ds, key=lambda r: (r["toi_da"] == 0, r["diem"] / r["toi_da"] if r["toi_da"] else 0))
            show_table(op_bang(op_ds, op_bo), "tk-op-bang", empty="Không có từ khoá nào trong nhóm này.")
            if op_ds:
                op_chon = st.selectbox("Xem chi tiết từ khoá", list(range(len(op_ds))), key=f"tk-op-chon-{op_tab[:8]}",
                                       format_func=lambda i: f"{op_ds[i]['tu_khoa']}  →  {op_ds[i]['path']}  ·  "
                                                             f"{op.nhan_diem(op_ds[i])}")
                op_chi_tiet(op_ds[op_chon], "tk-op-ct")

    tieu_de("Biểu đồ một từ khoá", sub=True)
    g1, g2 = st.columns(2)
    sets_kw = [b for b in sets if b["n"]]
    if sets_kw:
        cb = g1.selectbox("Bộ", [b["id"] for b in sets_kw], key="tk-chart-bo",
                          format_func=lambda i: next(f"{b['ten']} · {tt.ten(b['thi_truong'])}" for b in sets if b["id"] == i))
        cbo = next(b for b in sets if b["id"] == cb)
        kws_c = tk.list_keywords(cb)
        kw_pick = g2.selectbox("Từ khoá", [k["tu_khoa"] for k in kws_c], key=f"tk-chart-{cb}")
        kk = next(k for k in kws_c if k["tu_khoa"] == kw_pick)
        ser = tk.series(kk["tu_khoa"], kk["kieu"], *cur, cbo["thi_truong"])
        if not ser:
            st.caption("Chưa có số liệu cho từ khoá này trong kỳ.")
        else:
            vi_tri_chart(ser, unit, kw_pick)

# ============================================================== Theo dõi URL
elif page == "🔗 Theo dõi URL":
    first, last = data_bounds()
    tieu_de("Theo dõi URL", "Theo dõi từng URL trên Google & GA4, gom theo **nhóm** – mỗi nhóm chọn một hoặc nhiều thị trường, "
               "mục tiêu vị trí và **chỉ số chính** (vd. \"Trang bán hàng – VI\" theo Sự kiện chính).\n\n"
               "- **4 chỉ số xem nhanh** hiện trên hàng thẻ đầu mỗi nhóm (chỉ số chính đứng đầu, viền xanh).\n"
               "- Bấm **⚙️ Tuỳ chỉnh chỉ số hiển thị** ở mỗi nhóm để bật/tắt thêm chỉ số chuyên sâu (Lượt hiển thị, CTR, "
               "Thời gian TB trên trang, Phiên truy cập, Tỷ lệ tương tác…) giống báo cáo GA4.\n\n"
               "Tạo / sửa nhóm: khung **Quản lý nhóm URL**.",
            tom_tat=(f"Nguồn: Search Console tới {last:%d/%m/%Y} · Hành vi & Sự kiện chính: GA4" if last else None))
    if not last:
        st.info("Chưa có dữ liệu Search Console – vào mục 📈 Search Console & GA4 bấm **Cập nhật từ Google**.")
        st.stop()
    groups = tdu.list_groups()
    idx_paths = cwv_all_pages(site)
    with st.expander("Quản lý nhóm URL" + (f" ({len(groups)} nhóm)" if groups else ""), expanded=not groups):
        u1, u2, u3, u4 = st.tabs(["Tạo nhanh nhóm gợi ý", "Tạo nhóm", "Thêm / sửa / xoá URL", "Sửa / xoá nhóm"])
        with u1:
            st.markdown("Tạo sẵn: " + " · ".join(f"**{t}** ({tt.ten(q)})" for t, _, _, q in tdu.GOI_Y)
                        + " – lấy URL theo loại trang từ lần quét gần nhất. Sửa / thêm / bỏ URL sau được.")
            if st.button("Tạo các nhóm gợi ý", type="primary", disabled=not idx_paths, key="url-goi-y"):
                n_ = tdu.tao_goi_y(idx_paths)
                st.toast(f"Đã tạo {n_} nhóm" if n_ else "Các nhóm gợi ý đã có sẵn")
                st.rerun()
        with u2:
            c1, c2, c3 = st.columns([2.2, 2.4, 1.4])
            ng_ten = c1.text_input("Tên nhóm", key="urlg-ten", placeholder="vd. Trang Mode – Mỹ")
            ng_qg = chon_thi_truong_multi("Thị trường (1 hoặc nhiều quốc gia)", "", "urlg-qg", container=c2)
            ng_mt = c3.selectbox("Mục tiêu", list(tk.MUC_TIEU), index=1, format_func=tk.MUC_TIEU.get, key="urlg-mt")
            ul1, ul2 = st.columns([1.6, 2.4])
            ng_loai = ul1.multiselect("Lọc URL theo loại trang", LOAI, key="urlg-loai", placeholder="Tất cả loại trang")
            opts_ng = [p for p in idx_paths if not ng_loai or loai_trang(p) in ng_loai]
            ng_urls = ul2.multiselect("URL trong nhóm", opts_ng, key="urlg-urls",
                                      format_func=lambda p: f"{p} · {loai_trang(p)}",
                                      placeholder="Chọn URL (gõ để tìm)")
            ng_paste = st.text_input("Hoặc dán nhanh URL đầy đủ (cách nhau dấu phẩy / khoảng trắng)", key="urlg-paste",
                                     placeholder="https://hdrmerge.com/bang-gia/, https://hdrmerge.com/vi/")
            ng_pasted_paths = [tdu.chuan_path(x) for x in (ng_paste or "").replace(",", " ").split() if tdu.chuan_path(x)]
            ng_cs = st.selectbox("Chỉ số chính", list(tdu.CHI_SO), index=list(tdu.CHI_SO).index(tdu.CHI_SO_MAC_DINH),
                                 format_func=tdu.CHI_SO.get, key="urlg-cs", help=CS_HELP)
            if st.button("Tạo nhóm", type="primary", disabled=not ng_ten.strip(), key="urlg-tao"):
                gid = tdu.add_group(ng_ten, ng_qg, ng_mt)
                tdu.set_chi_so(gid, ng_cs)
                tdu.add_urls(gid, list(dict.fromkeys(list(ng_urls) + ng_pasted_paths)))
                st.rerun()
        with u3:
            if not groups:
                st.caption("Tạo nhóm trước.")
            else:
                gid = st.selectbox("Nhóm", [g["id"] for g in groups], key="urlg-chon",
                                   format_func=lambda i: next(f"{g['ten']} · {g['n']} URL" for g in groups if g["id"] == i))
                have = tdu.list_urls(gid)
                al1, al2 = st.columns([1.5, 2.5])
                add_loai = al1.multiselect("Lọc theo loại trang", LOAI, key=f"urlg-add-loai-{gid}",
                                           placeholder="Tất cả loại trang")
                avail_u = [p for p in idx_paths if p not in have and (not add_loai or loai_trang(p) in add_loai)]
                add_u = al2.multiselect("Chọn URL có sẵn để thêm", avail_u, key=f"urlg-add-{gid}",
                                        format_func=lambda p: f"{p} · {loai_trang(p)}",
                                        placeholder="Chọn URL (gõ để tìm)")
                paste_u = st.text_input("Hoặc dán URL đầy đủ / đường dẫn (tự động gợi ý khớp dữ liệu đã có)",
                                        key=f"urlg-paste-{gid}",
                                        placeholder="https://hdrmerge.com/bang-gia/  hoặc  nhiều URL cách nhau dấu phẩy")
                pasted_list = [tdu.chuan_path(x) for x in (paste_u or "").replace(",", " ").split() if tdu.chuan_path(x)]
                if pasted_list:
                    in_crawl = [p for p in pasted_list if p in idx_paths]
                    already = [p for p in pasted_list if p in have]
                    st.caption("🔎 Chuẩn hoá đường dẫn: " + ", ".join(f"`{p}`" for p in pasted_list)
                               + (f" · khớp {len(in_crawl)} URL đã quét" if in_crawl else "")
                               + (f" · {len(already)} URL đã có trong nhóm" if already else ""))
                all_to_add = [p for p in dict.fromkeys(list(add_u) + pasted_list) if p not in have]
                if st.button(f"Thêm {len(all_to_add)} URL" if all_to_add else "Thêm", disabled=not all_to_add, key="urlg-add-btn"):
                    tdu.add_urls(gid, all_to_add)
                    st.rerun()
                if have:
                    st.markdown(f"**URL trong nhóm ({len(have)})** – sửa đường dẫn thẳng trong bảng (dán URL đầy đủ "
                                "cũng được), tích ô Xoá để bỏ, rồi bấm Lưu thay đổi")
                    uver = st.session_state.get(f"urlg-ed-ver-{gid}", 0)
                    ued = st.data_editor(
                        pd.DataFrame([{"Xoá": False, "URL": p} for p in have]), key=f"urlg-ed-{gid}-{uver}",
                        hide_index=True, width="stretch", num_rows="fixed",
                        column_config={"Xoá": st.column_config.CheckboxColumn(width="small"),
                                       "URL": st.column_config.TextColumn(required=True)})
                    recs = ued.to_dict("records")
                    u_del = [o for o, n in zip(have, recs) if n["Xoá"]]
                    u_chg = [(o, str(n["URL"] or "").strip()) for o, n in zip(have, recs)
                             if not n["Xoá"] and str(n["URL"] or "").strip() != o]
                    ulabel = " · ".join(x for x in (f"sửa {len(u_chg)}" if u_chg else "",
                                                    f"xoá {len(u_del)}" if u_del else "") if x)
                    if st.button(f"Lưu thay đổi ({ulabel})" if ulabel else "Lưu thay đổi", type="primary",
                                 disabled=not ulabel, key=f"urlg-ed-save-{gid}"):
                        tdu.remove_urls(gid, u_del)
                        errs = [f"{o}: {e}" for o, e in ((o, tdu.rename_url(gid, o, n)) for o, n in u_chg) if e]
                        st.session_state[f"urlg-ed-ver-{gid}"] = uver + 1
                        if errs:
                            st.session_state["urlg-ed-loi"] = errs
                        else:
                            st.toast(f"Đã lưu ({ulabel})")
                        st.rerun()
                    for e in st.session_state.pop("urlg-ed-loi", []):
                        st.error(f"Chưa lưu được: {e}")
        with u4:
            if not groups:
                st.caption("Chưa có nhóm nào.")
            else:
                eid = st.selectbox("Nhóm", [g["id"] for g in groups], key="urlg-sua",
                                   format_func=lambda i: next(g["ten"] for g in groups if g["id"] == i))
                eg = next(g for g in groups if g["id"] == eid)
                e1, e2, e3 = st.columns([2.2, 2.4, 1.4])
                e_ten = e1.text_input("Tên nhóm", value=eg["ten"], key=f"urlg-eten-{eid}")
                e_qg = chon_thi_truong_multi("Thị trường (1 hoặc nhiều quốc gia)", eg["thi_truong"],
                                             f"urlg-eqg-{eid}", container=e2)
                e_mt = e3.selectbox("Mục tiêu", list(tk.MUC_TIEU), index=list(tk.MUC_TIEU).index(eg["muc_tieu"])
                                    if eg["muc_tieu"] in tk.MUC_TIEU else 1, format_func=tk.MUC_TIEU.get,
                                    key=f"urlg-emt-{eid}")
                cs_ = eg.get("chi_so_chinh") if eg.get("chi_so_chinh") in tdu.CHI_SO else tdu.CHI_SO_MAC_DINH
                e_cs = st.selectbox("Chỉ số chính", list(tdu.CHI_SO), index=list(tdu.CHI_SO).index(cs_),
                                    format_func=tdu.CHI_SO.get, key=f"urlg-ecs-{eid}", help=CS_HELP)
                s1, s2 = st.columns([1, 3])
                if s1.button("Lưu", key="urlg-luu"):
                    tdu.update_group(eid, e_ten, e_qg, e_mt)
                    tdu.set_chi_so(eid, e_cs)
                    st.rerun()
                sure = s2.checkbox(f"Xoá nhóm \"{eg['ten']}\"", key=f"urlg-xoa-ok-{eid}")
                if s2.button("Xoá nhóm", disabled=not sure, key="urlg-xoa"):
                    tdu.delete_group(eid)
                    st.rerun()
    if not groups:
        st.info("Chưa có nhóm URL nào – bấm **Tạo các nhóm gợi ý** ở khung trên để bắt đầu nhanh.")
        st.stop()

    cur, prev, unit, nn_url = ky_card("url", nn=True)
    if any(g["thi_truong"] for g in groups):
        huong_dan(QG_NOTE)
    for grp in groups:
        paths_all_g = tdu.list_urls(grp["id"])
        paths_g = loc_ngon_ngu(paths_all_g, nn_url)
        cs = grp.get("chi_so_chinh") if grp.get("chi_so_chinh") in tdu.CHI_SO else tdu.CHI_SO_MAC_DINH
        hien_thi = tdu.get_chi_so_hien_thi(grp)
        rows_u = tdu.stats(paths_g, cur, prev, grp["thi_truong"])
        sm = tdu.tom_tat(rows_u, grp["muc_tieu"])
        al = tdu.alerts(rows_u)
        c_, p_ = sm["cur"], sm["prev"]
        with st.container(border=True, key=f"card-urlg-{grp['id']}"):
            hd1, hd2 = st.columns([4.4, 1.4], vertical_alignment="center")
            hd1.html(f'<div class="hdr-group"><b>🔗 {html_escape(grp["ten"])}</b>'
                     f'<span class="hdr-chip">{tt.ten(grp["thi_truong"])}</span>'
                     f'<span class="hdr-chip">Mục tiêu: {tk.MUC_TIEU.get(grp["muc_tieu"], grp["muc_tieu"])}</span>'
                     f'<span class="hdr-chip">Chỉ số chính: {tdu.CHI_SO[cs]}</span>'
                     + (f'<span class="hdr-chip">{c_["co_so"]} / {sm["n"]} URL có số (GSC)</span>' if paths_g else "")
                     + (f'<span class="hdr-chip">{nn_url}: {len(paths_g)} / {len(paths_all_g)} URL</span>'
                        if nn_url != "Cả hai" else "")
                     + (f'<span class="hdr-chip">⚠️ {len(al)} cảnh báo</span>' if al else "") + "</div>")
            with hd2.popover("⚙️ Tuỳ chỉnh chỉ số"):
                st.markdown("**Chọn các chỉ số hiển thị** (4 chỉ số đầu tiên hiện trên thẻ xem nhanh, toàn bộ hiện trong bảng chi tiết giống GA4):")
                pick_cs_main = st.selectbox("Chỉ số chính (đứng đầu)", list(tdu.CHI_SO),
                                            index=list(tdu.CHI_SO).index(cs),
                                            format_func=tdu.CHI_SO.get, key=f"urlg-pop-cs-{grp['id']}")
                other_opts = [k for k in tdu.CHI_SO if k != pick_cs_main]
                default_others = [k for k in hien_thi if k != pick_cs_main and k in other_opts]
                if len(default_others) < 3:
                    for k_ in tdu.mac_dinh_hien_thi(pick_cs_main):
                        if k_ != pick_cs_main and k_ not in default_others:
                            default_others.append(k_)
                pick_others = st.multiselect("Các chỉ số theo dõi thêm (chọn ít nhất 3 để đủ 4 thẻ xem nhanh)",
                                             other_opts, default=default_others,
                                             format_func=tdu.CHI_SO.get, key=f"urlg-pop-ht-{grp['id']}")
                if st.button("Lưu hiển thị nhóm này", type="primary", key=f"urlg-pop-save-{grp['id']}"):
                    tdu.set_chi_so(grp["id"], pick_cs_main)
                    tdu.set_chi_so_hien_thi(grp["id"], [pick_cs_main] + pick_others)
                    st.rerun()
            if not paths_all_g:
                st.caption("Nhóm chưa có URL – thêm ở Quản lý nhóm URL › Thêm / sửa / xoá URL.")
                continue
            if not paths_g:
                st.caption(f"Nhóm không có URL {nn_url} – đổi công tắc Ngôn ngữ trang ở khung kỳ phía trên.")
                continue
            # 4 thẻ xem nhanh: chỉ số chính đứng đầu (khung nổi bật), tiếp theo là 3 chỉ số do người dùng chọn
            the = {
                "su_kien": lambda col: col.metric(
                    "Sự kiện chính", c_["su_kien"],
                    delta=doi(c_["su_kien"], p_["su_kien"] if prev else None),
                    help=f"Nguồn: GA4. Số lần khách bấm {gcfg(cfg)['su_kien_chinh']} trên các trang của nhóm. Có dữ liệu từ "
                         + (f"{tdu.cta_tu()[8:]}/{tdu.cta_tu()[5:7]}/{tdu.cta_tu()[:4]}" if tdu.cta_tu() else "lần đồng bộ tới")
                         + " – kỳ so sánh trước ngày đó thì không so."),
                "nguoi_bam": lambda col: col.metric(
                    "Người bấm sự kiện", c_["nguoi_bam"],
                    delta=doi(c_["nguoi_bam"], p_["nguoi_bam"] if prev else None),
                    help="Nguồn: GA4. Số người dùng bấm sự kiện chính trên các trang của nhóm."),
                "clicks": lambda col: col.metric("Lượt nhấp", f"{c_['clicks']:,}", help="Nguồn: Search Console.",
                                                 delta=doi(c_["clicks"], p_["clicks"] if prev else None)),
                "impressions": lambda col: col.metric("Lượt hiển thị", f"{c_['impressions']:,}", help="Nguồn: Search Console.",
                                                      delta=doi(c_["impressions"], p_["impressions"] if prev else None)),
                "ctr": lambda col: col.metric(
                    "CTR %", f"{c_['ctr']:.1f}%", help="Nguồn: Search Console. Tỷ lệ nhấp = Lượt nhấp / Lượt hiển thị.",
                    delta=f"{c_['ctr'] - p_['ctr']:+.1f} điểm %" if (prev and p_.get("impressions")) else None),
                "dat": lambda col: col.metric(f"Đạt top {grp['muc_tieu']}", f"{c_['dat']} / {sm['n']}",
                                              help=f"Nguồn: Search Console. Số URL có vị trí TB ≤ {grp['muc_tieu']}.",
                                              delta=doi(c_["dat"], p_["dat"] if prev else None)),
                "vi_tri": lambda col: vt_metric(col, "Vị trí TB", f"{c_['vi_tri']:.1f}" if c_["vi_tri"] else "–",
                                                c_["vi_tri"], p_["vi_tri"] if prev else None,
                                                help="Nguồn: Search Console. " + VT_HELP),
                "thoi_gian_tb": lambda col: col.metric(
                    "Thời gian TB trên trang", tdu.fmt_thoi_gian(c_["thoi_gian_tb"]),
                    delta=f"{c_['thoi_gian_tb'] - p_['thoi_gian_tb']:+.0f}s" if (prev and p_.get("phien") and c_.get("phien")) else None,
                    help="Nguồn: GA4. Thời gian tương tác trung bình mỗi phiên trên trang (userEngagementDuration / sessions)."),
                "phien": lambda col: col.metric(
                    "Phiên truy cập", f"{c_['phien']:,}",
                    delta=doi(c_["phien"], p_["phien"] if (prev and p_.get("phien")) else None),
                    help="Nguồn: GA4. Tổng số phiên truy cập vào các trang trong nhóm."),
                "ty_le_tuong_tac": lambda col: col.metric(
                    "Tỷ lệ tương tác", f"{c_['ty_le_tuong_tac']:.1f}%" if c_.get("phien") else "–",
                    delta=f"{c_['ty_le_tuong_tac'] - p_['ty_le_tuong_tac']:+.1f} điểm %" if (prev and p_.get("phien") and c_.get("phien")) else None,
                    help="Nguồn: GA4. Tỷ lệ phiên tương tác (engagedSessions / sessions)."),
            }
            quick_4 = (hien_thi + [k for k in tdu.mac_dinh_hien_thi(cs) if k not in hien_thi])[:4]
            m = st.columns(4)
            with m[0].container(key=f"card-cs-{grp['id']}"):     # chỉ số chính – viền màu nhấn (CSS st-key-card-cs-)
                the[quick_4[0]](st)
            for col, k_ in zip(m[1:], quick_4[1:4]):
                the[k_](col)
            khoa_sx = {
                "su_kien": lambda r: (-(r["cur"]["su_kien"] or 0), -r["cur"]["clicks"]),
                "nguoi_bam": lambda r: (-(r["cur"]["nguoi_bam"] or 0), -r["cur"]["clicks"]),
                "clicks": lambda r: (-r["cur"]["clicks"], -r["cur"]["impressions"]),
                "impressions": lambda r: (-r["cur"]["impressions"], -r["cur"]["clicks"]),
                "ctr": lambda r: (-r["cur"]["ctr"], -r["cur"]["impressions"]),
                "dat": lambda r: (r["cur"]["position"] or 999,),
                "vi_tri": lambda r: (r["cur"]["position"] or 999,),
                "thoi_gian_tb": lambda r: (-r["cur"]["thoi_gian_tb"], -r["cur"]["phien"]),
                "phien": lambda r: (-r["cur"]["phien"], -r["cur"]["clicks"]),
                "ty_le_tuong_tac": lambda r: (-r["cur"]["ty_le_tuong_tac"], -r["cur"]["phien"]),
            }.get(cs, lambda r: (-r["cur"]["clicks"],))
            with st.expander(f"Xem {sm['n']} URL" + (f" · {len(al)} cảnh báo" if al else "")):
                tbl_rows = []
                for r in sorted(rows_u, key=khoa_sx):
                    row_d = {"URL": r["path"], "Loại trang": loai_trang(r["path"])}
                    for code_m in hien_thi:
                        if code_m == "su_kien":
                            row_d["Sự kiện chính"] = r["cur"]["su_kien"]
                            if prev:
                                row_d["Sự kiện kỳ trước"] = r["prev"]["su_kien"]
                        elif code_m == "nguoi_bam":
                            row_d["Người bấm sự kiện"] = r["cur"]["nguoi_bam"]
                        elif code_m == "clicks":
                            row_d["Lượt nhấp"] = r["cur"]["clicks"]
                            if prev:
                                row_d["Nhấp kỳ trước"] = r["prev"]["clicks"]
                        elif code_m == "impressions":
                            row_d["Lượt hiển thị"] = r["cur"]["impressions"]
                        elif code_m == "ctr":
                            row_d["CTR %"] = r["cur"]["ctr"] if r["cur"]["impressions"] else None
                        elif code_m == "vi_tri":
                            row_d["Vị trí"] = round(r["cur"]["position"], 1) if r["cur"]["position"] else None
                            if prev:
                                row_d["Kỳ trước"] = round(r["prev"]["position"], 1) if r["prev"]["position"] else None
                        elif code_m == "dat":
                            row_d["Đạt"] = "✅" if r["cur"]["position"] and r["cur"]["position"] <= grp["muc_tieu"] else ""
                        elif code_m == "thoi_gian_tb":
                            row_d["Thời gian TB"] = tdu.fmt_thoi_gian(r["cur"]["thoi_gian_tb"]) if r["cur"]["phien"] else "–"
                        elif code_m == "phien":
                            row_d["Phiên (GA4)"] = r["cur"]["phien"]
                        elif code_m == "ty_le_tuong_tac":
                            row_d["Tương tác %"] = r["cur"]["ty_le_tuong_tac"] if r["cur"]["phien"] else None
                    tbl_rows.append(row_d)
                num_cols = ["Sự kiện kỳ trước", "Vị trí", "Kỳ trước", "Nhấp kỳ trước", "CTR %", "Tương tác %"]
                show_table(so_hoa(pd.DataFrame(tbl_rows), num_cols), f"url-tbl-{grp['id']}",
                           column_config={"Vị trí": st.column_config.NumberColumn(format="%.1f"),
                                          "Kỳ trước": st.column_config.NumberColumn(format="%.1f"),
                                          "Sự kiện chính": st.column_config.NumberColumn(help="GA4 – số lần bấm trên trang")})
                if al:
                    show_issues(al, f"url-al-{grp['id']}", default_levels=("loi", "canh_bao", "thong_tin"))

    tieu_de("Biểu đồ một URL", sub=True)
    g1, g2 = st.columns([1.8, 3.2])
    gsel = g1.selectbox("Nhóm", [g["id"] for g in groups if g["n"]] or [groups[0]["id"]], key="url-chart-g",
                        format_func=lambda i: next(f"{g['ten']} · {tt.ten(g['thi_truong'])}" for g in groups if g["id"] == i))
    gg = next(g for g in groups if g["id"] == gsel)
    pths = tdu.list_urls(gsel)
    if pths:
        with g2:
            up = chon_url_co_loc("URL", pths, f"url-chart-{gsel}", allow_empty=False)
        ser = tdu.series(up, *cur, gg["thi_truong"])
        if not ser:
            st.caption("URL chưa có lượt hiển thị nào trong kỳ (trên thị trường này).")
        else:
            vi_tri_chart(ser, unit, up)

# ============================================================== Báo cáo
elif page == "📑 Báo cáo":
    from datetime import date
    from seo import bao_cao as bc

    tieu_de("Báo cáo", "Ảnh chụp cố định theo **ngày / tuần / tháng** – xem lại sau nhiều tháng vẫn đúng số lúc đó.\n\n"
                       "- **Ngày**: sau lần quét mỗi sáng – vấn đề mới / đã hết so với hôm trước, thay đổi nghiêm trọng, "
                       "URL mới, lịch tự động có lỗi không. Giữ **90 ngày**.\n"
                       "- **Tuần** (thứ Hai → Chủ nhật, tạo ở lần chạy đầu tuần) và **Tháng** (tạo từ ngày 3): Search "
                       "Console + GA4 so kỳ trước (tách VI / EN), trang tăng / giảm, bộ từ khoá, nhóm URL, vấn đề website "
                       "trong kỳ, index, tốc độ và **Việc nên làm**. Giữ **mãi mãi**.\n\n"
                       "**Số liệu Google**: Google trả số cho 1–2 ngày gần nhất nhưng còn thiếu, nên báo cáo **chỉ tính "
                       "những ngày đã đủ số liệu** và so với **đúng những ngày đó** của kỳ trước (vd. sáng thứ Hai: T2–T6 "
                       "tuần này so T2–T6 tuần trước) – không báo giảm giả vì thiếu ngày. Kỳ chưa đủ ngày ghi **Đang cập "
                       "nhật** và được tính lại mỗi sáng (ghi đè), đủ ngày thì chuyển **Đã chốt** và không đổi nữa: "
                       "tuần đủ từ sáng thứ Tư, tháng đủ ngay sáng ngày 3.\n\n"
                       "**Báo cáo ngày**: GA4 của **hôm qua** + Search Console của ngày gần nhất **đã đủ số liệu** "
                       "(thường 3 ngày trước) – mỗi số ghi rõ ngày, so cùng thứ tuần trước.\n\n"
                       "Trang EN đang tạm gác: vẫn có số liệu riêng nhưng không đưa vào Việc nên làm.",
            tom_tat="Chọn một dòng trong danh sách để xem báo cáo · tuần chốt sáng thứ Tư, tháng chốt ngày 3")
    LOAI_MAU = {"ngay": "gray", "tuan": "blue", "thang": "violet"}
    THU = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]

    def ky_nhan(r):
        a, b = date.fromisoformat(r["ky_tu"]), date.fromisoformat(r["ky_den"])
        if r["loai"] == "ngay":
            return f"{a:%d/%m/%Y} ({THU[a.weekday()]})"
        if r["loai"] == "tuan":
            return f"Tuần {a:%d/%m} – {b:%d/%m/%Y}"
        return f"Tháng {a:%m/%Y}"

    with st.container(key="loc-bc"):
        f1, f2, f3 = st.columns([3.4, 1.3, 1.7], vertical_alignment="bottom")
    loai = f1.pills("Loại báo cáo", list(bc.LOAI_TEN), selection_mode="multi", default=list(bc.LOAI_TEN),
                    format_func=bc.LOAI_TEN.get, key="bc-loai") or list(bc.LOAI_TEN)
    if f2.button("Cập nhật báo cáo", width="stretch",
                 help="Tạo báo cáo hôm nay (nếu đã quét), tính lại các báo cáo ngày / tuần / tháng còn đang cập nhật "
                      "từ số liệu đã lưu trên máy"):
        with st.spinner("Đang cập nhật báo cáo…"):
            done = bc.cap_nhat(log=None)
        st.toast("Đã cập nhật: " + (", ".join(done) if done else "không có gì mới"))
    if f3.button("Đồng bộ Google & Cập nhật", type="primary", width="stretch",
                 disabled=not gsettings().get("email"),
                 help="Lấy dữ liệu mới nhất từ Google (GSC + GA4) ngay lúc này rồi ghi đè lại các báo cáo Đang cập nhật "
                      "(dùng khi kiểm tra lại vào buổi chiều/tối mà không cần chờ sáng hôm sau)"):
        bar = st.progress(0.0, text="Đang đồng bộ dữ liệu từ Google…")
        try:
            google_sync(cfg, progress=lambda d_, t_, m_: bar.progress(min(d_ / max(t_, 1), 1.0), text=m_))
        except GoogleError as e:
            bar.empty()
            st.error(str(e))
            st.stop()
        bar.progress(0.95, text="Đang ghi đè các báo cáo còn thiếu dữ liệu…")
        done = bc.cap_nhat(log=None)
        bar.empty()
        period_data.clear()
        st.toast("Đã đồng bộ Google & cập nhật: " + (", ".join(done) if done else "đã kiểm tra đầy đủ"))
        st.rerun()
    ds = bc.danh_sach(loai)
    if not ds:
        st.info("Chưa có báo cáo nào – bấm **Cập nhật báo cáo**, hoặc chờ lần chạy tự động sáng mai.")
        st.stop()
    bdf = pd.DataFrame([{"Loại": bc.LOAI_TEN[r["loai"]], "Kỳ": ky_nhan(r),
                         "Trạng thái": "Đang cập nhật" if r["trang_thai"] == "tam_tinh" else "Đã chốt",
                         "Nguồn dữ liệu": r.get("nguon_ngan") or "", "Tóm tắt": r["tom_tat"]} for r in ds])
    ev = st.dataframe(bdf, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                      key="bc-tbl", height=min(40 + 35 * len(bdf), 290),
                      column_config={"Loại": st.column_config.TextColumn(width="small"),
                                     "Tóm tắt": st.column_config.TextColumn(width="large")})
    st.caption("Cột Nguồn dữ liệu: Quét = quét website · GSC = Search Console · Tốc độ = PageSpeed · Index = Google  \n"
               "🟢 Đủ · 🟡 Đang cập nhật · 🔴 Cũ · ⚪ Chưa có")
    rows_sel = list(getattr(getattr(ev, "selection", None), "rows", None) or [])
    if rows_sel and rows_sel[0] < len(ds):
        st.session_state["bc-id"] = ds[rows_sel[0]]["id"]
    cur_id = st.session_state.get("bc-id")
    meta = next((r for r in ds if r["id"] == cur_id), ds[0])
    rep = bc.lay(meta["id"])
    d = rep["du_lieu"]

    # ---------- đầu báo cáo
    with st.container(border=True, key="card-bc-head"):
        b1, b2 = st.columns([5, 1.6], vertical_alignment="center")
        with b1:
            nhan_ = f":{LOAI_MAU[rep['loai']]}-badge[{bc.LOAI_TEN[rep['loai']]}]"
            nhan_ += (" :orange-badge[Đang cập nhật]" if rep["trang_thai"] == "tam_tinh" else " :green-badge[Đã chốt]")
            st.markdown(nhan_)
            ten = {"ngay": "Báo cáo ngày", "tuan": "Tổng kết", "thang": "Tổng kết"}[rep["loai"]]
            st.markdown(f"### {ten} {ky_nhan(meta).lower() if rep['loai'] != 'ngay' else ky_nhan(meta)}")
            if rep["loai"] != "ngay":
                kt = [date.fromisoformat(x) for x in (d.get("so_voi") or d["ky_truoc"])]
                nd = [date.fromisoformat(x) for x in d["ngay_du"]] if d.get("ngay_du") else None
                st.caption((f"Số liệu Google: {nd[0]:%d/%m} – {nd[1]:%d/%m} ({d['so_ngay_du']}/{d['so_ngay']} ngày) · "
                            if nd else "") + f"so với {kt[0]:%d/%m} – {kt[1]:%d/%m/%Y}"
                           + f" · cập nhật {fmt_time(rep['cap_nhat'])}")
            else:
                st.caption(f"Tạo lúc {fmt_time(rep['cap_nhat'])}")
        if rep["loai"] != "ngay" and d.get("google"):
            xk = f"bc-xlsx-{rep['id']}"
            if b2.button("Tạo file Excel", width="stretch", key=f"{xk}-btn",
                         help="Số liệu Search Console + GA4 của kỳ này (dùng số liệu đã lưu trên máy)"):
                from seo.excel import export_google
                g_ky = [date.fromisoformat(x) for x in d["google"]["ky"]]
                data_, an_ = google_search(cur=tuple(g_ky), do_sync=False)
                st.session_state[xk] = str(export_google(data_, an_))
            if st.session_state.get(xk) and Path(st.session_state[xk]).exists():
                b2.download_button("Tải Excel", Path(st.session_state[xk]).read_bytes(), Path(st.session_state[xk]).name,
                                   width="stretch", key=f"{xk}-dl",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    nguon = {x["ma"]: x for x in d.get("nguon") or []}
    if nguon:
        if rep["loai"] != "ngay" and rep["trang_thai"] == "tam_tinh":
            st.caption("Số liệu Google chỉ tính những ngày đã đủ, ▲▼ so với đúng những ngày đó của kỳ trước.  \n"
                       "Báo cáo tự cập nhật mỗi sáng tới khi đủ" + (" (sáng thứ Tư)." if rep["loai"] == "tuan" else "."))
        with st.expander("Nguồn dữ liệu của báo cáo · " + " ".join(
                f"{bc.TRANG_THAI_NGUON[x['trang_thai']].split()[0]} {x['nguon'].split(' (')[0]}" for x in nguon.values())):
            show_table(pd.DataFrame([{"Nguồn": x["nguon"], "Dữ liệu ngày": x["ngay"] or "–",
                                      "Trạng thái": bc.TRANG_THAI_NGUON[x["trang_thai"]], "Ghi chú": x["ghi_chu"]}
                                     for x in nguon.values()]), f"bc-nguon-{rep['id']}", hint=False,
                       column_config={"Ghi chú": st.column_config.TextColumn(width="large")})

    def nguon_dong(ma):
        """Dòng nhỏ dưới tiêu đề mỗi phần: nguồn · dữ liệu ngày nào · trạng thái."""
        x = nguon.get(ma)
        if x:
            st.caption(f"Nguồn: **{x['nguon']}** · {x['ngay'] or 'chưa có'} · {bc.TRANG_THAI_NGUON[x['trang_thai']]}")

    def so(x, nd=0):
        return "–" if x is None else (f"{x:,.{nd}f}".replace(",", "."))

    def doi(a, b):
        return None if a is None or b is None else a - b

    def ds_url(urls, n=8):
        return ", ".join(urls[:n]) + (f" … (+{len(urls) - n})" if len(urls) > n else "")

    @st.dialog("Xem nhanh vấn đề trong báo cáo", width="large")
    def bc_issues_dialog(q_info, lv, ky_txt=""):
        run_id = q_info.get("run_id")
        run_obj = store.get_run(run_id) if run_id else None
        st.markdown(f"### {MUC_DO_TEN[lv]} ({q_info['dem'].get(lv, 0)}) · {ky_txt}")
        st.caption(f"Bản quét: {ngay_than_thien(q_info.get('run_luc'))} (#{run_id})")
        goto_kw = {"vd-lv": [lv]}
        if run_id:
            goto_kw["vd-run"] = run_id
        if st.button(f"Mở trang báo cáo chi tiết (🧩 Website › Vấn đề – {MUC_DO_TEN[lv]}) →",
                     type="primary", width="stretch", key=f"bc-dlg-goto-{run_id}-{lv}"):
            st.session_state["_goto_pending"] = ("🧩 Vấn đề", goto_kw)
            st.rerun()
        if run_obj:
            iss_all = [i for i in vd.loc(run_obj["issues"]) if i["muc_do"] == lv]
            if not iss_all:
                st.success(f"Không có vấn đề nào ở mức {MUC_DO_TEN[lv]} trong bản quét #{run_id}.")
            else:
                tys = [t for t in vd.tong_hop(iss_all) if t["so_url"]]
                st.markdown(f"**Tóm tắt theo loại ({len(tys)} loại · {len(iss_all)} mục):**")
                show_table(pd.DataFrame([{
                    "Nhóm": f"{vd.NHOM_ICON.get(t['nhom'], '')} {t['nhom']}",
                    "Vấn đề": t["ten"],
                    "Số URL": t["so_url"],
                    "URL tiêu biểu": ds_url(sorted({i["url"] for i in t["items"]}), 4),
                    "Cách sửa": t.get("cach_sua") or "",
                } for t in tys]), f"bc-dlg-tys-{run_id}-{lv}", hint=False)
                with st.expander(f"Xem danh sách chi tiết từng URL ({len(iss_all)} dòng)", expanded=len(iss_all) <= 15):
                    show_table(issues_table(iss_all), f"bc-dlg-iss-{run_id}-{lv}", hint=False)
        else:
            moi_lv = [t for t in (q_info.get("moi") or []) if t.get("muc_do") == lv]
            if moi_lv:
                st.markdown("**Vấn đề mới ghi nhận trong báo cáo:**")
                for t in moi_lv:
                    st.markdown(f"- {MUC_ICON[lv]} **{md_escape(t['ten'])}** – {md_escape(ds_url(t['urls']))}")
            else:
                st.info("Bản quét gốc đã được dọn theo quy tắc lưu trữ; bấm nút trên để mở trang Vấn đề.")

    def render_bc_quet_metrics(q_info, rep_id, ky_txt):
        k = st.columns(4)
        with k[0].container(border=True, key=f"card-bc-url-{rep_id}"):
            st.metric("URL đã quét", q_info["so_url"])
        for col, lv in zip(k[1:4], ("loi", "canh_bao", "thong_tin")):
            with col.container(border=True, key=f"card-bc-lv-{rep_id}-{lv}"):
                st.metric(MUC_DO_TEN[lv], q_info["dem"][lv],
                          delta=doi(q_info["dem"][lv], (q_info.get("dem_truoc") or {}).get(lv)) or None,
                          delta_color="inverse",
                          help="Bấm vào thẻ này để mở popup xem nhanh các vấn đề và chuyển tới trang báo cáo chi tiết.")
                if st.button(f"Xem nhanh {MUC_DO_TEN[lv]}", key=f"bclvbtn-{rep_id}-{lv}"):
                    bc_issues_dialog(q_info, lv, ky_txt)
        st.caption("💡 Bấm vào thẻ **🔴 Lỗi**, **🟡 Cảnh báo** hoặc **🔵 Ghi nhận** ở trên để mở popup xem nhanh vấn đề & chuyển tới trang chi tiết.")

    if rep["loai"] == "ngay":
        q = d.get("quet")
        if not d.get("co_thay_doi"):
            st.success("Không có thay đổi so với hôm trước." if q and q.get("run_truoc") else
                       "Lần quét đầu tiên – chưa có hôm trước để so.")
        if q:
            render_bc_quet_metrics(q, rep["id"], ky_nhan(meta))
            if q.get("run_truoc"):
                st.caption(f"Bản quét {ngay_than_thien(q['run_luc'])} (#{q['run_id']})  \n"
                           f"so với {ngay_than_thien(q['run_truoc_luc'])} (#{q['run_truoc']})")
            if q["moi"]:
                st.markdown("**Vấn đề mới**")
                for t in q["moi"]:
                    st.markdown(f"- {MUC_ICON[t['muc_do']]} **{md_escape(t['ten'])}** – {md_escape(ds_url(t['urls']))}")
            if q["het"]:
                st.markdown("**Đã hết**")
                for t in q["het"]:
                    st.markdown(f"- ✅ {md_escape(t['ten'])} – {md_escape(ds_url(t['urls']))}")
        if d.get("nghiem_trong"):
            st.markdown("**Thay đổi nghiêm trọng trên trang**")
            show_table(pd.DataFrame([{"URL": c["url"], "Thay đổi": c["loai"], "Trước": c["truoc"], "Sau": c["sau"]}
                                     for c in d["nghiem_trong"]]), f"bc-ng-{rep['id']}", hint=False)
        um = d.get("url_moi") or {}
        if um.get("moi") or um.get("vua_index"):
            st.markdown("**URL mới trong sitemap**")
            if um.get("moi"):
                st.markdown("- Mới: " + md_escape(ds_url(um["moi"])))
            if um.get("vua_index"):
                st.markdown("- ✅ Vừa được Google index: " + md_escape(ds_url(um["vua_index"])))
        if um.get("qua_han"):
            st.warning("Quá 14 ngày chưa index: " + ds_url(um["qua_han"]))
        for e in d.get("loi_chay") or []:
            st.error(f"Lịch tự động lỗi – {e['ten']}: {e['loi']}")
        g = d.get("google") or {}
        if g.get("ga4") or g.get("ngay"):
            st.markdown("**Google**")
            if g.get("ga4"):
                hq, x, x0 = date.fromisoformat(g["ga4_ngay"]), g["ga4"], g.get("ga4_tuan_truoc") or {}
                st.markdown(f"- GA4 hôm qua ({THU[hq.weekday()]} {hq:%d/%m}): **{x['phien'] or 0}** phiên "
                            f"(**{x['phien_google'] or 0}** từ Google) · **{(x['su_kien'] or 0):.0f}** sự kiện chính – cùng "
                            f"thứ tuần trước: {x0.get('phien') or 0} phiên · {(x0.get('su_kien') or 0):.0f} sự kiện chính")
            if g.get("ngay"):
                gd = date.fromisoformat(g["ngay"])
                st.markdown(f"- Search Console {THU[gd.weekday()]} {gd:%d/%m} (ngày gần nhất đã đủ số liệu): "
                            f"**{g['clicks']}** nhấp · **{g['impressions']}** hiển thị – cùng thứ tuần trước: "
                            f"{g['clicks_tuan_truoc']} nhấp · {g['impressions_tuan_truoc']} hiển thị")
    else:
        # ---------- Việc nên làm
        st.markdown("#### Việc nên làm")
        if d.get("viec"):
            for i, v in enumerate(d["viec"], 1):
                st.markdown(f"{i}. {MUC_ICON[v['muc_do']]} {md_escape(v['viec'])}"
                            + (f"  \n   <span style='color:var(--hdr-muted)'>{md_escape(v['chi_tiet'])}</span>"
                               if v.get("chi_tiet") else ""), unsafe_allow_html=True)
        else:
            st.success("Không có việc gấp trong kỳ này.")

        # ---------- Google
        g = d.get("google")
        st.markdown("#### Search Console")
        nguon_dong("gsc")
        if not g:
            st.info("Chưa có ngày nào đủ số liệu Search Console trong kỳ này.")
        else:
            c, p = g["tong"]["cur"], g["tong"]["prev"]
            cmp_ = g.get("co_ky_truoc")
            m = st.columns(4)
            m[0].metric("Lượt nhấp", so(c["clicks"]), delta=doi(c["clicks"], p["clicks"]) if cmp_ else None)
            m[1].metric("Lượt hiển thị", so(c["impressions"]), delta=doi(c["impressions"], p["impressions"]) if cmp_ else None)
            m[2].metric("CTR", f"{c['ctr'] * 100:.1f}%",
                        delta=f"{(c['ctr'] - p['ctr']) * 100:+.1f} điểm %" if cmp_ else None)
            vt_metric(m[3], "Vị trí TB", _vt(c["position"] if c["impressions"] else None),
                      c["position"] if c["impressions"] else None,
                      p["position"] if cmp_ and p["impressions"] else None)
            st.markdown("#### GA4")
            nguon_dong("ga4")
            m = st.columns(4)
            m[0].metric("Phiên từ Google", so(c.get("phien")), help="Phiên có kênh Organic Search",
                        delta=doi(c.get("phien"), p.get("phien")) if cmp_ else None)
            m[1].metric("Sự kiện chính – mọi nguồn", so(c.get("su_kien_moi_nguon")),
                        delta=doi(c.get("su_kien_moi_nguon"), p.get("su_kien_moi_nguon")) if cmp_ else None,
                        help="Sự kiện chính GA4 (cta_click) từ mọi nguồn truy cập – có từ 03/11/2026")
            m[2].metric("Sự kiện chính – từ Google", so(c.get("su_kien")),
                        delta=doi(c.get("su_kien"), p.get("su_kien")) if cmp_ else None)
            m[3].metric("Phiên từ công cụ AI", so(c.get("ai")), delta=doi(c.get("ai"), p.get("ai")) if cmp_ else None)
            nn = g["ngon_ngu"]
            st.markdown("**Tách VI / EN** (Search Console + GA4, cùng ngày)")
            show_table(pd.DataFrame([{
                "Bản": lang + (" (tạm gác – chỉ ghi nhận)" if lang == "EN" else ""),
                "Nhấp (GSC)": f"{x['clicks_truoc']} → {x['clicks']}",
                "Hiển thị (GSC)": f"{x['impressions_truoc']} → {x['impressions']}",
                "Vị trí TB (GSC)": _vt(x["position"]), "Phiên từ Google (GA4)": f"{x['phien_truoc']} → {x['phien']}",
                "Sự kiện chính từ Google (GA4)": f"{x['su_kien_truoc']:.0f} → {x['su_kien']:.0f}"}
                for lang, x in nn.items()]), f"bc-nn-{rep['id']}", hint=False)
            st.caption("Số Search Console theo trang (VI / EN) cộng lại có thể lớn hơn tổng ở trên – Google đếm theo từng trang.")
            t1, t2 = st.columns(2)
            with t1:
                st.markdown("**Trang tăng lượt nhấp** (GSC)")
                show_table(pd.DataFrame([{"Trang": x["path"], "Nhấp": f"{x['clicks_truoc']} → {x['clicks']}",
                                          "Vị trí": _vt(x["position"])} for x in g["tang"]]),
                           f"bc-tang-{rep['id']}", empty="Không có trang nào tăng.", hint=False)
            with t2:
                st.markdown("**Trang giảm lượt nhấp** (GSC)")
                show_table(pd.DataFrame([{"Trang": x["path"], "Nhấp": f"{x['clicks_truoc']} → {x['clicks']}",
                                          "Vị trí": _vt(x["position"])} for x in g["giam"]]),
                           f"bc-giam-{rep['id']}", empty="Không có trang nào giảm.", hint=False)
            if g.get("co_hoi") or g.get("ctr_thap"):
                with st.expander(f"Cơ hội top 10 ({len(g.get('co_hoi', []))}) · CTR thấp ({len(g.get('ctr_thap', []))})"):
                    show_table(pd.DataFrame([{"Từ khoá": k["tu_khoa"], "Trang": k["trang"], "Vị trí": _vt(k["position"]),
                                              "Hiển thị": k["impressions"]} for k in g.get("co_hoi", [])]),
                               f"bc-ch-{rep['id']}", empty="Không có từ khoá ở vị trí 8–20.", hint=False)
                    show_table(pd.DataFrame([{"Trang": r["path"], "Nhấp": r["clicks"], "Kỳ vọng": r["ky_vong"],
                                              "Hiển thị": r["impressions"], "Từ khoá": r["tu_khoa"]}
                                             for r in g.get("ctr_thap", [])]),
                               f"bc-ctr-{rep['id']}", empty="Không có trang CTR thấp.", hint=False)
                    st.caption("CTR thấp → chỉ viết lại meta description, giữ nguyên title SEO.")

        # ---------- Từ khoá + nhóm URL
        if d.get("tu_khoa"):
            st.markdown("#### Bộ từ khoá")
            nguon_dong("gsc")
            show_table(pd.DataFrame([{
                "Bộ": b["ten"], "Thị trường": b["thi_truong"], "Từ khoá có số": f"{b['tom_tat']['cur']['co_so']} / {b['tom_tat']['n']}",
                f"Đạt mục tiêu": f"{b['tom_tat']['prev']['dat']} → {b['tom_tat']['cur']['dat']} (top {b['muc_tieu']})",
                "Top 3": f"{b['tom_tat']['prev']['top3']} → {b['tom_tat']['cur']['top3']}",
                "Vị trí TB": f"{_vt(b['tom_tat']['prev']['vi_tri'])} → {_vt(b['tom_tat']['cur']['vi_tri'])}",
                "Nhấp": f"{b['tom_tat']['prev']['clicks']} → {b['tom_tat']['cur']['clicks']}"} for b in d["tu_khoa"]]),
                f"bc-tk-{rep['id']}", hint=False)
            al = [(b["ten"], a) for b in d["tu_khoa"] for a in b["canh_bao"]]
            up = [(b["ten"], x) for b in d["tu_khoa"] for x in b.get("tang", [])]
            if al or up:
                with st.expander(f"Từ khoá lên hạng ({len(up)}) · cảnh báo ({len(al)})"):
                    for ten_, x in up:
                        st.markdown(f"- ▲ **{md_escape(x['tu_khoa'])}** ({md_escape(ten_)}): {_vt(x['truoc'])} → {_vt(x['nay'])}")
                    for ten_, a in al:
                        st.markdown(f"- {MUC_ICON[a['muc_do']]} {md_escape(a['mo_ta'])} ({md_escape(ten_)})")
        if d.get("nhom_url"):
            st.markdown("#### Nhóm URL")
            nguon_dong("gsc")
            if any("su_kien" in x["tom_tat"]["cur"] for x in d["nhom_url"]):
                nguon_dong("ga4")

            def _sk(x):
                c0, p0 = x["tom_tat"]["cur"].get("su_kien"), x["tom_tat"]["prev"].get("su_kien")
                if c0 is None and "su_kien" not in x["tom_tat"]["cur"]:
                    return "–"      # báo cáo tạo trước 09/11 (chưa có chỉ số này)
                return f"{'–' if p0 is None else p0} → {c0}"
            show_table(pd.DataFrame([{
                "Nhóm": x["ten"], "Thị trường": x["thi_truong"],
                "Chỉ số chính": tdu.CHI_SO.get(x.get("chi_so_chinh"), "–"),
                "Sự kiện chính (GA4)": _sk(x),
                "URL có số": f"{x['tom_tat']['cur']['co_so']} / {x['tom_tat']['n']}",
                "Đạt mục tiêu": f"{x['tom_tat']['prev']['dat']} → {x['tom_tat']['cur']['dat']} (top {x['muc_tieu']})",
                "Vị trí TB": f"{_vt(x['tom_tat']['prev']['vi_tri'])} → {_vt(x['tom_tat']['cur']['vi_tri'])}",
                "Nhấp": f"{x['tom_tat']['prev']['clicks']} → {x['tom_tat']['cur']['clicks']}",
                "Hiển thị": f"{x['tom_tat']['prev']['impressions']} → {x['tom_tat']['cur']['impressions']}"}
                for x in d["nhom_url"]]), f"bc-nhom-{rep['id']}", hint=False)
            al = [(x["ten"], a) for x in d["nhom_url"] for a in x["canh_bao"]]
            if al:
                with st.expander(f"Cảnh báo URL ({len(al)})"):
                    for ten_, a in al:
                        st.markdown(f"- {MUC_ICON[a['muc_do']]} {md_escape(a['url'])}: {md_escape(a['mo_ta'])} "
                                    f"({md_escape(ten_)})")

        # ---------- Website, index, tốc độ
        st.markdown("#### Website")
        nguon_dong("quet")
        q = d.get("quet")
        if not q:
            st.caption("Chưa có bản quét cho kỳ này (công cụ bắt đầu quét từ 05/11/2026).")
        else:
            render_bc_quet_metrics(q, f"{rep['id']}-ky", ky_nhan(meta))
            st.caption(f"Bản quét cuối kỳ: {ngay_than_thien(q['run_luc'])} (#{q['run_id']})"
                       + (f"  \nso với {ngay_than_thien(q['run_truoc_luc'])} (#{q['run_truoc']})" if q.get("run_truoc") else ""))
            if q["moi"] or q["het"]:
                w1, w2 = st.columns(2)
                with w1:
                    st.markdown(f"**Vấn đề mới trong kỳ ({len(q['moi'])})**")
                    for t in q["moi"]:
                        st.markdown(f"- {MUC_ICON[t['muc_do']]} {md_escape(t['ten'])} ({len(t['urls'])} URL)")
                with w2:
                    st.markdown(f"**Đã xử lý xong ({len(q['het'])})**")
                    for t in q["het"]:
                        st.markdown(f"- ✅ {md_escape(t['ten'])} ({len(t['urls'])} URL)")
        i1, i2 = st.columns(2)
        with i1:
            st.markdown("#### Index")
            nguon_dong("index")
            ix = d.get("index") or {}
            if ix.get("chua_index"):
                for x in ix["chua_index"]:
                    st.markdown(f"- {MUC_ICON[x['muc_do']]} {md_escape(x['url'])}: {md_escape(x['mo_ta'])}")
            elif ix.get("kiem_luc"):
                st.markdown("Mọi URL đã kiểm tra đều ổn.")
            else:
                st.caption("Chưa có lần kiểm tra index nào trong kỳ.")
            if ix.get("qua_han"):
                st.warning("Quá 14 ngày chưa index: " + ds_url(ix["qua_han"]))
        with i2:
            st.markdown("#### Tốc độ")
            nguon_dong("psi")
            td = d.get("toc_do")
            if not td:
                st.caption("Chưa có lần đo tốc độ nào trong kỳ.")
            else:
                st.markdown(f"{td['so_luot']} lượt đo (trang × thiết bị) · 🟢 Tốt **{td['tot']}** · "
                            f"🟡 Cần cải thiện **{td['can_cai_thien']}** · 🔴 Kém **{td['kem']}** · điểm thấp nhất "
                            f"**{so(td['diem_thap_nhat'])}**")
                for p_ in td.get("trang_kem") or []:
                    st.markdown(f"- 🔴 {md_escape(p_)}")
        if rep["loai"] == "thang" and d.get("geo"):
            st.markdown("#### Số liệu GEO tháng")
            GT = {"gscClicks": "Lượt nhấp Search Console", "aiVisits": "Phiên từ công cụ AI (GA4)"}
            gm = st.columns(max(len(d["geo"]), 1))
            for col, (kk, vv) in zip(gm, d["geo"].items()):
                col.metric(GT.get(kk, kk), vv)

# ============================================================== Cài đặt
else:
    from seo import cai_dat as cd

    tieu_de("Cài đặt", "Sửa cài đặt ngay tại đây – mỗi tab một nút **Lưu**. Trước mỗi lần lưu, công cụ tự **sao lưu** "
                       "file cài đặt (xem / khôi phục ở tab *Sao lưu*) và chỉ ghi đúng mục đã đổi, giữ nguyên ghi chú "
                       f"trong file.\n\nFile gốc: `{CONFIG_PATH}` – vẫn mở bằng Notepad được (tab *Sao lưu*).",
            tom_tat="Mỗi tab một nút Lưu · tự sao lưu trước khi ghi · kết nối Google ở tab Kết nối Google")
    cd_ver = st.session_state.get("cd-ver", 0)       # tăng sau mỗi lần lưu → bảng sửa được làm mới

    def cd_luu(thay_doi, errs, ten):
        """Lưu các mục đã đổi; báo lỗi nếu có. thay_doi: {keys: (cũ, mới)}."""
        if errs:
            for e in errs:
                st.error(e)
            return
        doi = {k: moi for k, (cu, moi) in thay_doi.items() if cd._thuan(cu) != cd._thuan(moi)}
        if not doi:
            st.info("Chưa có gì thay đổi.")
            return
        bk, err = cd.luu(doi, ly_do=ten)
        if err:
            st.error(err)
            return
        st.session_state["cd-ver"] = cd_ver + 1
        st.session_state["cd-msg"] = f"Đã lưu {len(doi)} mục ({ten}) · bản cũ sao lưu: {bk.name}"
        st.rerun()

    if st.session_state.get("cd-msg"):
        st.success(st.session_state.pop("cd-msg"))

    def cd_ds(label, items, key, help_=None):
        """Bảng sửa một danh sách đường dẫn (thêm dòng ở cuối bảng, chọn dòng + Delete để xoá)."""
        ed = st.data_editor(pd.DataFrame({label: list(items or [])}, dtype="object"), num_rows="dynamic", hide_index=True,
                            width="stretch", key=f"{key}-{cd_ver}",
                            column_config={label: st.column_config.TextColumn(label, width="large", help=help_)})
        return [str(x).strip() for x in ed[label].tolist() if x is not None and str(x).strip()]

    tab = tab_bar(["Dự án & Website", "Trang theo dõi", "Quy tắc nội dung", "Ngưỡng & Google", "Quét & tốc độ", "Lịch & lưu trữ",
                   "Kết nối Google", "Sao lưu"], "cd-tab", "cd_tab")
    cwv_cfg = cfg.get("cwv") or {}

    if tab == "Dự án & Website":
        huong_dan("Quản lý các **Dự án / Website** đang theo dõi trên công cụ này:\n\n"
                  "- Mỗi dự án có kho dữ liệu (`seo.db`), file cấu hình (`cau-hinh.yaml`), bộ từ khoá, nhóm URL và báo cáo Excel độc lập.\n"
                  "- Bạn có thể **chuyển nhanh giữa các website** bằng ô chọn **Dự án Website** ở góc trên thanh bên trái.\n"
                  "- Bấm **➕ Thêm Website mới** để bắt đầu theo dõi thêm một dự án khác.")
        cur_p = du_an.dang_chon() or {}
        with st.container(border=True, key="card-cd-duan"):
            st.markdown(f"#### Website đang làm việc: **{md_escape(cur_p.get('ten') or ACTIVE_HOST)}**")
            g_cfg = cfg.get("google") or {}
            d1, d2 = st.columns(2)
            e_ten = d1.text_input("Tên dự án / Thương hiệu", value=cur_p.get("ten") or ACTIVE_HOST, key="cd-da-ten")
            e_base = d2.text_input("URL trang chủ (Domain chính)", value=site_base(cfg, "live"), key="cd-da-base")
            d3, d4 = st.columns(2)
            e_gsc = d3.text_input("Thuộc tính Search Console (GSC_SITE_URL)",
                                  value=g_cfg.get("gsc_site_url") or cur_p.get("gsc_site_url") or f"{ACTIVE_BASE}/",
                                  help="Kiểu Tiền tố URL: https://ten-mien.com/ · Kiểu Miền: sc-domain:ten-mien.com", key="cd-da-gsc")
            e_ga4 = d4.text_input("Mã thuộc tính GA4 (GA4_PROPERTY_ID)",
                                  value=str(g_cfg.get("ga4_property_id") or cur_p.get("ga4_property_id") or ""),
                                  help="Dãy số trong GA4 › Quản trị › Chi tiết thuộc tính", key="cd-da-ga4")
            d5, d6 = st.columns(2)
            e_sk = d5.text_input("Sự kiện chuyển đổi chính GA4",
                                 value=g_cfg.get("su_kien_chinh_ga4") or cur_p.get("su_kien_chinh_ga4") or "cta_click",
                                 key="cd-da-sk")
            e_local = d6.text_input("URL bản thử nghiệm (Local / Staging – tuỳ chọn)",
                                    value=((cfg.get("sites") or {}).get("local") or {}).get("base") or "",
                                    key="cd-da-local")
            b_save, b_add = st.columns([1.6, 1.4])
            if b_save.button("Lưu thông tin Website này", type="primary", width="stretch", key="cd-da-save"):
                if cur_p.get("ma"):
                    _, err = du_an.cap_nhat(
                        cur_p["ma"], ten=e_ten, base=e_base, local_base=e_local,
                        gsc_site_url=e_gsc, ga4_property_id=e_ga4, su_kien_chinh_ga4=e_sk
                    )
                else:
                    _, err = du_an.tao_moi(
                        ten=e_ten, base=e_base, local_base=e_local,
                        gsc_site_url=e_gsc, ga4_property_id=e_ga4, su_kien_chinh_ga4=e_sk
                    )
                if err:
                    st.error(err)
                else:
                    st.cache_data.clear()
                    st.session_state["cd-msg"] = "Đã cập nhật thông tin dự án Website."
                    st.rerun()
            if b_add.button("➕ Thêm Website / Dự án mới", width="stretch", key="cd-da-add"):
                them_du_an_dialog()

        all_projs = du_an.danh_sach()
        if len(all_projs) > 1:
            st.markdown("#### Danh sách tất cả Website đang quản lý")
            show_table(pd.DataFrame([{
                "Mã": p["ma"], "Tên dự án": p["ten"], "Domain": p["base"],
                "Search Console": p.get("gsc_site_url") or "–", "GA4 Property": p.get("ga4_property_id") or "–",
                "Trạng thái": "🟢 Đang mở" if p["ma"] == cur_p.get("ma") else "⚪",
            } for p in all_projs]), "cd-da-list", hint=False)
            with st.expander("Gỡ một dự án khỏi danh sách"):
                other_projs = [p for p in all_projs if p["ma"] != cur_p.get("ma")]
                if other_projs:
                    del_ma = st.selectbox("Chọn dự án muốn gỡ", [p["ma"] for p in other_projs],
                                          format_func=lambda m: next((f"{p['ten']} ({p['base']})" for p in other_projs if p["ma"] == m), m),
                                          key="cd-da-del-sel")
                    del_data = st.checkbox("Xoá luôn toàn bộ dữ liệu quét & báo cáo của dự án này trên ổ cứng", value=False, key="cd-da-del-data")
                    if st.button("Gỡ dự án đã chọn", key="cd-da-del-btn"):
                        du_an.xoa(del_ma, xoa_du_lieu=del_data)
                        st.cache_data.clear()
                        st.rerun()
    elif tab == "Kết nối Google":
        _gs = gsettings()
        if _gs["email"]:
            st.success(f"Đã kết nối bằng tài khoản dịch vụ **{_gs['email']}** (quyền chỉ xem).  \n"
                       f"Search Console: `{_gs.get('gsc_site') or '–'}` · GA4: `{_gs.get('ga4_property') or 'chưa điền'}`")
        else:
            st.info("Chưa kết nối Google – làm theo hướng dẫn bên dưới.")
        ket_noi_google_ui(mo=not _gs["email"])
    elif tab == "Trang theo dõi":
        huong_dan(f"Dán đường dẫn (`/bang-gia/`) hoặc URL đầy đủ của {ACTIVE_HOST} – công cụ tự đổi thành đường dẫn, bỏ dòng "
                  "trùng. **Thêm**: gõ vào dòng trống cuối bảng. **Xoá**: tick ô đầu dòng rồi bấm phím Delete (hoặc biểu "
                  "tượng thùng rác trên bảng).\n\n- **Trang chính**: dùng cho *Kiểm tra nhanh* sau upload và cảnh báo mạnh "
                  "hơn khi trang chính có vấn đề.\n- **Đo tốc độ hằng tuần**: lịch tự động đo các trang này mỗi tuần "
                  "(toàn bộ trang được đo hằng tháng).\n- **Cố ý noindex**: không báo lỗi noindex; nếu trang bỗng được "
                  "index / lọt vào sitemap thì báo lỗi.\n- **Chuyển hướng 301 bắt buộc**: URL cũ phải 301 đúng đích.\n"
                  "- **Cặp VI ↔ EN**: chỉ cần cho trang không có hreflang.")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Trang chính**")
            tc = cd_ds("Đường dẫn", cfg["trang_chinh"], "cd-tc")
            st.markdown("**Trang cố ý noindex**")
            ni = cd_ds("Đường dẫn", cfg["trang_co_y_noindex"], "cd-ni")
        with c2:
            st.markdown("**Trang đo tốc độ hằng tuần**")
            ct = cd_ds("Đường dẫn", cwv_cfg.get("trang") or [], "cd-cwv")
            st.markdown("**Chuyển hướng 301 bắt buộc**")
            ch_ed = st.data_editor(pd.DataFrame([{"URL cũ": r.get("tu"), "Phải về": r.get("den")}
                                                 for r in cfg["chuyen_huong_bat_buoc"]] or [{"URL cũ": None, "Phải về": None}][:0],
                                                columns=["URL cũ", "Phải về"], dtype="object"),
                                   num_rows="dynamic", hide_index=True, width="stretch", key=f"cd-ch-{cd_ver}")
            st.markdown("**Cặp VI ↔ EN thêm**")
            cp_ed = st.data_editor(pd.DataFrame([{"Trang VI": k, "Trang EN": v} for k, v in (cfg.get("cap_vi_en") or {}).items()],
                                                columns=["Trang VI", "Trang EN"], dtype="object"),
                                   num_rows="dynamic", hide_index=True, width="stretch", key=f"cd-cp-{cd_ver}")
        if st.button("Lưu trang theo dõi", type="primary", key="cd-save-1"):
            errs = []
            tc2, e = cd.kiem_danh_sach_path(tc, "Trang chính"); errs += e
            ni2, e = cd.kiem_danh_sach_path(ni, "Trang cố ý noindex"); errs += e
            ct2, e = cd.kiem_danh_sach_path(ct, "Trang đo tốc độ"); errs += e
            ch2, e = cd.chuyen_huong_tu_bang([{"tu": r["URL cũ"], "den": r["Phải về"]} for r in ch_ed.to_dict("records")]); errs += e
            cp2, e = cd.cap_vi_en_tu_bang([{"vi": r["Trang VI"], "en": r["Trang EN"]} for r in cp_ed.to_dict("records")]); errs += e
            cd_luu({("trang_chinh",): (cfg["trang_chinh"], tc2), ("trang_co_y_noindex",): (cfg["trang_co_y_noindex"], ni2),
                    ("cwv", "trang"): (cwv_cfg.get("trang") or [], ct2),
                    ("chuyen_huong_bat_buoc",): (cfg["chuyen_huong_bat_buoc"], ch2),
                    ("cap_vi_en",): (cfg.get("cap_vi_en") or {}, dict(cp2))}, errs, "trang-theo-doi")

    elif tab == "Quy tắc nội dung":
        huong_dan("Mỗi lần quét, công cụ tìm các cụm từ này trên mọi trang và báo thành vấn đề nhóm **Quy tắc riêng** – "
                  "dùng cho những thứ phải canh mãi (tên Mode cũ, giá cũ, câu chữ đã bỏ).\n\n"
                  "- **Cụm từ cần tìm**: không phân biệt hoa thường. Viết dạng biểu thức (regex): `|` = hoặc, `\\s+` = "
                  "khoảng trắng, `\\b` = ranh giới từ, `\\.` = dấu chấm thật.\n- **Tìm trong**: Nội dung (chữ khách "
                  "thấy), Title, Meta (description + og), Schema (JSON-LD), llms.txt.\n- **Chỉ URL / Trừ URL**: chỉ áp "
                  "dụng / bỏ qua đường dẫn khớp mẫu, vd. `/blog/.+`.\n\nQuy tắc mới có hiệu lực từ **lần quét sau**.")
        mrev = {v: k for k, v in MUC_DO_TEN.items()}
        rows = [{"Tên quy tắc": r.get("ten"), "Cụm từ cần tìm": r.get("cum_tu"),
                 **{nhan: p in (r.get("pham_vi") or ["noi_dung"]) for p, nhan in cd.PHAM_VI.items()},
                 "Chỉ URL": r.get("chi_url") or "", "Trừ URL": r.get("tru_url") or "",
                 "Mức độ": MUC_DO_TEN.get(r.get("muc_do", "canh_bao"))} for r in cfg["quy_tac_noi_dung"]]
        cols = ["Tên quy tắc", "Cụm từ cần tìm", "Mức độ", *cd.PHAM_VI.values(), "Chỉ URL", "Trừ URL"]
        qt_ed = st.data_editor(
            pd.DataFrame(rows, columns=cols), num_rows="dynamic", hide_index=True, width="stretch", key=f"cd-qt-{cd_ver}",
            column_config={"Tên quy tắc": st.column_config.TextColumn(width="medium", required=True),
                           "Cụm từ cần tìm": st.column_config.TextColumn(width="medium", required=True),
                           **{n: st.column_config.CheckboxColumn(n, default=(n == "Nội dung"), width="small")
                              for n in cd.PHAM_VI.values()},
                           "Mức độ": st.column_config.SelectboxColumn(options=list(MUC_DO_TEN.values()), required=True,
                                                                      default=MUC_DO_TEN["canh_bao"])})
        if st.button("Lưu quy tắc", type="primary", key="cd-save-2"):
            new_rows = [{"ten": r["Tên quy tắc"], "cum_tu": r["Cụm từ cần tìm"],
                         "pham_vi": [p for p, n in cd.PHAM_VI.items() if r.get(n) is True],
                         "chi_url": r.get("Chỉ URL") or "", "tru_url": r.get("Trừ URL") or "",
                         "muc_do": mrev.get(r.get("Mức độ"), "canh_bao")} for r in qt_ed.to_dict("records")]
            rules, errs = cd.quy_tac_tu_bang(new_rows)
            cd_luu({("quy_tac_noi_dung",): (cfg["quy_tac_noi_dung"], rules)}, errs, "quy-tac")

    elif tab == "Ngưỡng & Google":
        huong_dan("**Ngưỡng** quyết định khi nào công cụ ghi nhận / cảnh báo. Title dài chỉ được **ghi nhận**, công cụ không "
                  "bao giờ đề xuất đổi title.\n\n**Mẫu từ khoá thương hiệu** (regex): từ khoá khớp mẫu không tính vào "
                  "\"tranh từ khoá\" và \"CTR thấp\", và tách riêng ở tab Chuyên sâu. \"hdr merge\" đứng một mình là "
                  "thuật ngữ nhiếp ảnh chung nên không nằm trong mẫu.")
        ng, gg = cfg["nguong"], cfg.get("google") or {}
        sc = ((cfg.get("schema") or {}).get("ten_mong_doi") or {})
        NG = [("title_ngan_toi_thieu", "Title ngắn hơn (ký tự)", 10, 100), ("title_dai_toi_da", "Title dài hơn (ký tự)", 30, 120),
              ("meta_ngan_toi_thieu", "Meta ngắn hơn (ký tự)", 30, 200), ("meta_dai_toi_da", "Meta dài hơn (ký tự)", 80, 320),
              ("so_tu_it", "Bài blog ít hơn (từ) = nội dung mỏng", 50, 3000),
              ("do_sau_toi_da", "Trang cách trang chủ quá (lần nhấp)", 1, 10),
              ("gan_trung", "Nội dung gần trùng từ (0–1)", 0.3, 1.0),
              ("en_ngan_toi_thieu", "Bản EN ngắn dưới (so với VI, 0–1)", 0.1, 1.0),
              ("css_nang_kb", "File CSS nặng hơn (KB)", 20, 2000), ("js_nang_kb", "File JS nặng hơn (KB)", 20, 3000)]
        st.markdown("**Ngưỡng kiểm tra**")
        moi_ng = {}
        cols = st.columns(4)
        for i, (k, nhan, lo, hi) in enumerate(NG):
            v = ng.get(k, lo)
            fl = isinstance(lo, float) or isinstance(v, float)
            moi_ng[k] = cols[i % 4].number_input(nhan, min_value=float(lo) if fl else int(lo),
                                                 max_value=float(hi) if fl else int(hi), value=float(v) if fl else int(v),
                                                 step=0.05 if fl else 1, key=f"cd-ng-{k}-{cd_ver}")
        st.markdown("**Search Console & GA4**")
        g1, g2, g3 = st.columns(3)
        so_ngay = g1.number_input("Kỳ mặc định (ngày)", 7, 90, int(gg.get("so_ngay", 28)), key=f"cd-g-ngay-{cd_ver}")
        luot = g2.number_input("Bỏ qua từ khoá / trang ít hơn (lượt hiển thị)", 0, 1000,
                               int(gg.get("luot_hien_thi_toi_thieu", 20)), key=f"cd-g-luot-{cd_ver}")
        KI = {"sitemap": "Mọi URL trong sitemap", "trang_chinh": "Chỉ trang chính + trang noindex"}
        kiem = g3.selectbox("Kiểm tra index hằng tuần", list(KI), format_func=KI.get,
                            index=list(KI).index(gg.get("kiem_index", "sitemap")) if gg.get("kiem_index") in KI else 0,
                            key=f"cd-g-ki-{cd_ver}")
        th = st.text_input("Mẫu từ khoá thương hiệu (regex)", gg.get("tu_khoa_thuong_hieu", ""), key=f"cd-g-th-{cd_ver}")
        ai = st.text_input("Nguồn tính là công cụ AI trong GA4 (regex)", gg.get("nguon_ai", ""), key=f"cd-g-ai-{cd_ver}")
        bq = st.text_input("Trang không báo \"chưa có lượt hiển thị\" (regex đường dẫn)", gg.get("bo_qua_chua_hien_thi", ""),
                           key=f"cd-g-bq-{cd_ver}")
        st.markdown("**Tên thương hiệu trong schema**")
        s1, s2 = st.columns(2)
        org = s1.text_input("Organization", sc.get("Organization", ""), key=f"cd-s-org-{cd_ver}")
        app_ = s2.text_input("SoftwareApplication", sc.get("SoftwareApplication", ""), key=f"cd-s-app-{cd_ver}")
        if st.button("Lưu ngưỡng & Google", type="primary", key="cd-save-3"):
            errs = [e for e in (cd.kiem_regex(th, "Mẫu thương hiệu"), cd.kiem_regex(ai, "Nguồn AI"),
                                cd.kiem_regex(bq, "Trang bỏ qua")) if e]
            if moi_ng["title_ngan_toi_thieu"] >= moi_ng["title_dai_toi_da"] or \
                    moi_ng["meta_ngan_toi_thieu"] >= moi_ng["meta_dai_toi_da"]:
                errs.append("Ngưỡng \"ngắn hơn\" phải nhỏ hơn ngưỡng \"dài hơn\".")
            ch = {("nguong", k): (ng.get(k), v) for k, v in moi_ng.items()}
            ch.update({("google", "so_ngay"): (gg.get("so_ngay"), int(so_ngay)),
                       ("google", "luot_hien_thi_toi_thieu"): (gg.get("luot_hien_thi_toi_thieu"), int(luot)),
                       ("google", "kiem_index"): (gg.get("kiem_index"), kiem),
                       ("google", "tu_khoa_thuong_hieu"): (gg.get("tu_khoa_thuong_hieu"), th.strip()),
                       ("google", "nguon_ai"): (gg.get("nguon_ai"), ai.strip()),
                       ("google", "bo_qua_chua_hien_thi"): (gg.get("bo_qua_chua_hien_thi"), bq.strip()),
                       ("schema", "ten_mong_doi", "Organization"): (sc.get("Organization"), org.strip()),
                       ("schema", "ten_mong_doi", "SoftwareApplication"): (sc.get("SoftwareApplication"), app_.strip())})
            cd_luu(ch, errs, "nguong-google")

    elif tab == "Quét & tốc độ":
        huong_dan("Cách công cụ tải trang khi quét – giữ nhẹ cho server (mặc định nghỉ 0,5 giây giữa 2 lần tải ≈ tối đa "
                  "2 trang/giây). Công cụ chỉ **đọc** website.\n\n**Nguồn đo tốc độ**: *Tự động* = có khoá PageSpeed trong "
                  ".env thì dùng PageSpeed của Google (có thêm dữ liệu người dùng thật), không có thì đo bằng Lighthouse "
                  "trên máy này.")
        q = cfg.get("quet") or {}
        st.markdown("**Quét website**")
        q1, q2, q3, q4 = st.columns(4)
        nghi = q1.number_input("Nghỉ giữa 2 lần tải (giây)", 0.0, 5.0, float(q.get("nghi_giua_2_lan_tai_giay", 0.5)), 0.1,
                               key=f"cd-q-nghi-{cd_ver}")
        cho = q2.number_input("Chờ tối đa mỗi trang (giây)", 5, 120, int(q.get("thoi_gian_cho_toi_da_giay", 20)),
                              key=f"cd-q-cho-{cd_ver}")
        toida = q3.number_input("Số trang tối đa", 10, 5000, int(q.get("so_trang_toi_da", 400)), key=f"cd-q-max-{cd_ver}")
        anh_kb = q4.number_input("Ảnh nặng hơn (KB) → cảnh báo", 50, 5000, int(q.get("anh_qua_nang_kb", 300)),
                                 key=f"cd-q-anh-{cd_ver}")
        t1, t2, t3, t4 = st.columns(4)
        TG = [("tim_them_theo_link_noi_bo", "Tìm thêm trang theo link nội bộ", t1), ("kiem_tra_anh", "Kiểm tra ảnh", t2),
              ("kiem_tra_tai_nguyen", "Kiểm tra file CSS / JS", t3), ("kiem_tra_link_ngoai", "Kiểm tra link ra ngoài", t4)]
        bat = {k: col.toggle(nhan, bool(q.get(k, True)), key=f"cd-q-{k}-{cd_ver}") for k, nhan, col in TG}
        st.markdown("**Không quét các đường dẫn bắt đầu bằng**")
        bo_qua = cd_ds("Đầu đường dẫn", q.get("bo_qua_duong_dan") or [], "cd-q-bq")
        st.markdown("**Đo tốc độ**")
        NGUON = {"tu_dong": "Tự động", "pagespeed": "PageSpeed của Google", "lighthouse": "Lighthouse trên máy này"}
        TB = {"mobile": "Điện thoại", "desktop": "Máy tính"}
        w1, w2, w3 = st.columns(3)
        nguon = w1.selectbox("Nguồn đo", list(NGUON), format_func=NGUON.get,
                             index=list(NGUON).index(cwv_cfg.get("nguon", "tu_dong")) if cwv_cfg.get("nguon") in NGUON else 0,
                             key=f"cd-w-nguon-{cd_ver}")
        tb = w2.multiselect("Thiết bị", list(TB), [x for x in cwv_cfg.get("thiet_bi", ["mobile", "desktop"]) if x in TB],
                            format_func=TB.get, key=f"cd-w-tb-{cd_ver}")
        toan_bo = w3.toggle("Đo toàn bộ trang mỗi tháng", bool(cwv_cfg.get("do_toan_bo_hang_thang", True)),
                            key=f"cd-w-all-{cd_ver}")
        if st.button("Lưu cách quét & đo", type="primary", key="cd-save-4"):
            errs = [] if tb else ["Chọn ít nhất một thiết bị để đo tốc độ."]
            bq2 = [x if x.startswith("/") else "/" + x for x in bo_qua]
            ch = {("quet", "nghi_giua_2_lan_tai_giay"): (q.get("nghi_giua_2_lan_tai_giay"), round(float(nghi), 2)),
                  ("quet", "thoi_gian_cho_toi_da_giay"): (q.get("thoi_gian_cho_toi_da_giay"), int(cho)),
                  ("quet", "so_trang_toi_da"): (q.get("so_trang_toi_da"), int(toida)),
                  ("quet", "anh_qua_nang_kb"): (q.get("anh_qua_nang_kb"), int(anh_kb)),
                  ("quet", "bo_qua_duong_dan"): (q.get("bo_qua_duong_dan") or [], bq2),
                  ("cwv", "nguon"): (cwv_cfg.get("nguon"), nguon), ("cwv", "thiet_bi"): (cwv_cfg.get("thiet_bi"), tb),
                  ("cwv", "do_toan_bo_hang_thang"): (cwv_cfg.get("do_toan_bo_hang_thang"), bool(toan_bo))}
            ch.update({("quet", k): (q.get(k), bool(v)) for k, v in bat.items()})
            cd_luu(ch, errs, "quet-toc-do")

    elif tab == "Lịch & lưu trữ":
        info = task_info()
        gio_cu = (info or {}).get("lan_sau", "")[11:16] or "08:30"
        huong_dan(f"Mỗi ngày lúc **{gio_cu}** quét toàn site (cả thứ Bảy, Chủ nhật). Lần chạy đầu mỗi tuần thêm **Search "
                  "Console + GA4, kiểm tra index, đo tốc độ**. Từ **ngày 3** hằng tháng: **báo cáo tháng trước** (Excel "
                  "trong thư mục báo cáo); lần chạy đầu tháng đo tốc độ toàn bộ trang.\n\nMáy tắt đúng giờ → Windows "
                  "**chạy bù ngay khi bật máy**. Việc tuần / tháng tính theo lần chạy thành công gần nhất nên không bị "
                  "mất. Chạy ẩn, chỉ ĐỌC website.\n\n**Lưu trữ bản quét**: trong N ngày gần nhất giữ mọi bản; cũ hơn "
                  "giữ 1 bản mỗi tuần (hoặc mỗi tháng). Luôn giữ bản có ghi chú và 2 bản mới nhất. Số liệu Search "
                  "Console / GA4 theo ngày **không bao giờ bị xoá**.")
        st.markdown("**Lịch tự động**")
        if info:
            st.success(f"Đã cài · trạng thái {info.get('trang_thai')} · lần trước {fmt_time(info.get('lan_truoc')) or '–'} · "
                       f"lần tiếp theo {fmt_time(info.get('lan_sau')) or '–'}")
        else:
            st.info("Chưa cài lịch tự động.")
        from datetime import time as dtime
        l0, l1, l2, l3 = st.columns([1, 1, 1, 1], vertical_alignment="bottom")
        hh, mm = (int(x) for x in gio_cu.split(":"))
        gio = l0.time_input("Giờ chạy mỗi ngày", dtime(hh, mm), step=900, key="cd-gio")
        ps1 = str(Path(__file__).with_name("lich-tu-dong.ps1"))
        if l1.button("Cài lịch tự động" if not info else "Cài lại lịch (đổi giờ)", type="primary" if not info else "secondary",
                     width="stretch"):
            out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1, "cai",
                                  gio.strftime("%H:%M")],
                                 capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            task_info.clear()
            (st.success if out.returncode == 0 else st.error)((out.stdout + out.stderr).strip()[-600:])
        if info and l2.button("Gỡ lịch tự động", width="stretch"):
            out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1, "go"],
                                 capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            task_info.clear()
            st.info(out.stdout.strip())
        if l3.button("Mở nhật ký chạy", width="stretch"):
            d = tu_dong.DATA_DIR / "nhat-ky"
            d.mkdir(parents=True, exist_ok=True)
            os.startfile(d)
        st.caption("Việc đến hạn ở lần chạy tới: " + ", ".join(tu_dong.TEN[j] for j in tu_dong.due_jobs()))

        st.markdown("**Lưu trữ bản quét cũ**")
        lt = cfg.get("luu_tru") or {}
        SAU = {"tuan": "Mỗi tuần giữ 1 bản", "thang": "Mỗi tháng giữ 1 bản", "tat_ca": "Không xoá bản nào"}
        r1, r2, r3 = st.columns([1, 1, 2], vertical_alignment="bottom")
        giu = r1.number_input("Giữ mọi bản trong (ngày)", 7, 365, int(lt.get("giu_moi_ban_ngay", 30)), key=f"cd-lt-n-{cd_ver}")
        sau = r2.selectbox("Cũ hơn thì", list(SAU), format_func=SAU.get,
                           index=list(SAU).index(lt.get("sau_do", "tuan")) if lt.get("sau_do") in SAU else 0,
                           key=f"cd-lt-s-{cd_ver}")
        if r3.button("Lưu quy tắc lưu trữ", type="primary", key="cd-save-5"):
            cd_luu({("luu_tru", "giu_moi_ban_ngay"): (lt.get("giu_moi_ban_ngay"), int(giu)),
                    ("luu_tru", "sau_do"): (lt.get("sau_do"), sau)}, [], "luu-tru")
        n_xoa = len(store.prune_plan({"giu_moi_ban_ngay": int(giu), "sau_do": sau}))
        st.caption(f"Theo quy tắc đang chọn, lần dọn tới sẽ xoá **{n_xoa}** bản quét" +
                   (" (xem trước ở 🔍 Quét & lịch sử › Dọn theo quy tắc lưu trữ)." if n_xoa else "."))
        c1, _ = st.columns([1, 3])
        if c1.button("Mở thư mục báo cáo", width="stretch"):
            REPORT_DIR.mkdir(exist_ok=True)
            os.startfile(REPORT_DIR)

    else:
        huong_dan("Mỗi lần bấm **Lưu** ở các tab, công cụ chép file cài đặt cũ vào đây trước (giữ 50 bản gần nhất). "
                  "**Khôi phục** một bản: file đang dùng cũng được sao lưu trước, nên luôn quay lại được.\n\n"
                  "Người quen sửa file có thể mở thẳng `cau-hinh.yaml` bằng Notepad: sửa xong lưu file rồi bấm "
                  "**Tải lại**.")
        b1, b2, b3, _ = st.columns([1, 1, 1, 2])
        if b1.button("Mở file cài đặt", width="stretch"):
            os.startfile(CONFIG_PATH)
        if b2.button("Tải lại", width="stretch"):
            st.rerun()
        if b3.button("Mở thư mục sao lưu", width="stretch"):
            cd.backup_dir().mkdir(parents=True, exist_ok=True)
            os.startfile(cd.backup_dir())
        ds = cd.danh_sach_sao_luu()
        if not ds:
            st.caption("Chưa có bản sao lưu nào – bản đầu tiên được tạo ở lần bấm Lưu đầu tiên.")
        else:
            LD = {"trang-theo-doi": "Trang theo dõi", "quy-tac": "Quy tắc nội dung", "nguong-google": "Ngưỡng & Google",
                  "quet-toc-do": "Quét & tốc độ", "luu-tru": "Lưu trữ", "truoc-khoi-phuc": "Trước khi khôi phục"}
            opts = {p.name: p for p in ds}

            def nhan(n):
                t, ld = cd.thoi_diem_sao_luu(n)
                return (t.strftime("%d/%m/%Y %H:%M:%S") if t else n) + (f" · trước khi lưu {LD.get(ld, ld)}" if ld else "")
            k1, k2, k3 = st.columns([3, 1.2, 1.2], vertical_alignment="bottom")
            chon = k1.selectbox(f"Bản sao lưu ({len(ds)})", list(opts), format_func=nhan, key="cd-bk")
            sure = k2.checkbox("Chắc chắn khôi phục", key="cd-bk-sure")
            if k3.button("Khôi phục bản này", type="primary", disabled=not sure, width="stretch"):
                e = cd.khoi_phuc(chon)
                if e:
                    st.error(e)
                else:
                    st.session_state["cd-ver"] = cd_ver + 1
                    st.session_state.pop("cd-bk-sure", None)
                    st.session_state["cd-msg"] = f"Đã khôi phục bản {nhan(chon)} (bản đang dùng đã được sao lưu trước)."
                    st.rerun()
            import difflib
            hien_tai = CONFIG_PATH.read_text(encoding="utf-8").splitlines()
            cu = opts[chon].read_text(encoding="utf-8").splitlines()
            diff = [l for l in difflib.unified_diff(cu, hien_tai, "bản sao lưu", "đang dùng", n=0, lineterm="")
                    if not l.startswith(("---", "+++", "@@"))]
            with st.expander(f"Khác với cài đặt đang dùng ({len(diff)} dòng)"):
                st.code("\n".join(diff) or "Giống hệt cài đặt đang dùng.", language="diff")

cuon_toi()   # cuộn tới neo đã hẹn khi bấm thẻ "Tình trạng dữ liệu" (NGUON_DICH)
