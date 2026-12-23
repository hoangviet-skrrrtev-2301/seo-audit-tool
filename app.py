"""Giao diện web của công cụ SEO – chạy bằng MO-CONG-CU-SEO.bat (mở http://localhost:8501)."""
import importlib as _importlib
import io
import json
import os
import re
import subprocess
import sys as _sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from html import escape as html_escape
from pathlib import Path
from urllib.parse import quote, urlparse

import pandas as pd
import streamlit as st

# Tự động nạp mới các module trong seo/ TRƯỚC KHI `from seo... import ...` thực thi.
# Khi người dùng cập nhật mã nguồn (git pull / chép file mới) trong lúc cửa sổ Streamlit đang chạy sẵn,
# bấm F5 sẽ nạp ngay hàm mới mà không gặp lỗi ImportError do Python giữ phiên bản cũ trong sys.modules.
_MODULE_MTIMES = getattr(st, "_hdr_mod_mtimes", None)
if _MODULE_MTIMES is None:
    _MODULE_MTIMES = {}
    setattr(st, "_hdr_mod_mtimes", _MODULE_MTIMES)

_SEO_RELOAD_ORDER = (
    "seo.config", "seo.net", "seo.store", "seo.phan_loai", "seo.thi_truong", "seo.van_de",
    "seo.schema_check", "seo.cau_truc", "seo.vi_en", "seo.crawler", "seo.checks",
    "seo.diff", "seo.cwv", "seo.charts", "seo.google_api", "seo.google_data",
    "seo.google_sync", "seo.ai_tao_sinh", "seo.url_moi", "seo.ghi_chu_thay_doi", "seo.lien_ket",
    "seo.theo_trang", "seo.tu_khoa", "seo.onpage", "seo.theo_doi_url",
    "seo.cum_chu_de", "seo.suy_giam", "seo.nhat_ky_seo", "seo.tim_ma_nguon",
    "seo.nguon_du_lieu", "seo.cai_dat", "seo.geo", "seo.excel", "seo.core",
    "seo.bao_cao", "seo.chuyen_sau", "seo.search_intent", "seo.thong_bao", "seo.xuat_bao_cao",
    "seo.trang_thai_viec", "seo.backlink", "seo.tac_vu_nen",
    "seo.tong_quan", "seo.tu_dong", "seo.du_an",
)
for _mname in [*_SEO_RELOAD_ORDER, *(m for m in list(_sys.modules) if (m.startswith("seo.") or m == "ui" or m.startswith("ui.")) and m not in _SEO_RELOAD_ORDER)]:
    _mod = _sys.modules.get(_mname)
    if _mod is None:
        continue
    try:
        _mf = getattr(_mod, "__file__", None)
        _mt = os.path.getmtime(_mf) if _mf and os.path.exists(_mf) else None
        if _mt and _MODULE_MTIMES.get(_mname) != _mt:
            _importlib.reload(_mod)
            _MODULE_MTIMES[_mname] = _mt
    except Exception:
        pass

from seo import du_an, store  # noqa: E402
from seo.checks import MUC_DO_TEN  # noqa: E402
from seo.config import CONFIG_PATH, REPORT_DIR, ROOT, load_config, site_base  # noqa: E402
from seo.charts import daily_chart, history_chart  # noqa: E402
from seo.core import (BusyError, cap_nhat_url_vao_ban_quet_full, compare_runs, cwv_all_pages, cwv_latest,  # noqa: E402
                      doc_khoa_dang_chay, dong_bo_bao_cao_sau_quet, google_index, google_index_one, google_index_paths,
                      google_search, ke_hoach_kiem_tra_van_de, kiem_tra_lai_van_de, latest_full_crawl, measure_cwv,
                      parse_url_list, scan, scan_bo_sung, trang_thai_phan_quet)
from seo import url_moi  # noqa: E402
from seo import van_de as vd  # noqa: E402
from seo import thi_truong as tt  # noqa: E402
from seo import theo_doi_url as tdu  # noqa: E402
from seo import ghi_chu_thay_doi as gctd  # noqa: E402
from seo import lien_ket as lk  # noqa: E402
from seo import nhat_ky_seo as nk  # noqa: E402
from seo import cum_chu_de as ccd  # noqa: E402
from seo import suy_giam as sg  # noqa: E402
from seo import ai_tao_sinh as ats  # noqa: E402
from seo import thong_bao as tb  # noqa: E402
from seo import xuat_bao_cao as xbc  # noqa: E402
from seo import trang_thai_viec as ttv  # noqa: E402
from seo import backlink as bl  # noqa: E402
from seo import tac_vu_nen as tvn  # noqa: E402
from seo.cwv import (DANH_GIA, NGUONG, TEN_CHI_SO, THIET_BI, cwv_issues, fmt, rate, source_in_use,  # noqa: E402
                     worst_rating)
from seo.diff import DIFF_TEN  # noqa: E402
from seo.excel import (ai_cited_urls_table, ai_platforms_table, ai_snippet_opps_table, ai_table,  # noqa: E402
                       ai_zero_click_table, changes_table, ctr_table, cwv_table, export_cwv, export_google,
                       export_run, ga4_channels_table, ga4_events_table, ga4_key_events_pages_table,
                       ga4_landing_table, ga4_organic_table, ga4_source_medium_table, ga4_user_acquisition_table,
                       gsc_keywords_table, gsc_pages_table, images_table, index_table, internal_link_opps_table,
                       issues_table, pages_table, tranh_table)
from seo.google_api import GoogleError, check_connection  # noqa: E402
from seo.google_api import settings as gsettings  # noqa: E402
from seo import tu_dong  # noqa: E402
from seo.google_sync import PRESETS, SO_SANH, ai_series, compare_range, data_bounds, preset_range, series  # noqa: E402
from seo.google_sync import status as sync_status  # noqa: E402
from seo.google_sync import sync as google_sync  # noqa: E402
from seo.cau_truc import tree_rows  # noqa: E402
from seo.google_sync import page_ga4_series, page_keywords, page_series  # noqa: E402
from seo.theo_trang import bucket, timeline  # noqa: E402
from seo import tu_khoa as tk  # noqa: E402
from seo import onpage as op  # noqa: E402
from seo import geo  # noqa: E402
from seo.vi_en import compare_rows, pairs as vi_en_pairs, regional_rows, vi_en_checks  # noqa: E402
from seo.google_sync import page_clicks  # noqa: E402
from seo.phan_loai import CHE_DO_NGON_NGU_TEN, LOAI, che_do_ngon_ngu, la_da_ngon_ngu, loai_trang, ngon_ngu, tam_gac_en  # noqa: E402
from seo.google_data import analyze, gcfg, index_issues, page_queries, sort_issues  # noqa: E402

for _mname, _mod in list(_sys.modules.items()):
    if _mname.startswith("seo.") and _mname not in _MODULE_MTIMES:
        _mf = getattr(_mod, "__file__", None)
        if _mf and os.path.exists(_mf):
            _MODULE_MTIMES[_mname] = os.path.getmtime(_mf)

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


def dat_chuyen_du_an(ma_moi, msg=""):
    """Hẹn chuyển sang dự án `ma_moi` ngay đầu lượt chạy tiếp theo (trước khi mọi widget được khởi tạo)."""
    st.session_state["_pending_du_an"] = ma_moi or ""
    if msg:
        st.session_state["_pending_cd_msg"] = msg


from seo import bieu_tuong as bt_logo

_CUR_LOGO = bt_logo.lay_hien_tai()
st.set_page_config(
    page_title="Công cụ Quản trị SEO",
    page_icon=_CUR_LOGO["page_icon"],
    layout="wide",
)

_pending_da = st.session_state.pop("_pending_du_an", None)
if _pending_da is not None:
    if _pending_da:
        du_an.kich_hoat(_pending_da)
    du_an.chuyen_du_an_state(st.session_state)
    if _pending_da:
        st.session_state["da-chon-select"] = _pending_da
        st.session_state["_active_du_an"] = _pending_da
    else:
        st.session_state.pop("da-chon-select", None)
        st.session_state.pop("_active_du_an", None)
    _p_msg = st.session_state.pop("_pending_cd_msg", "")
    if _p_msg:
        st.session_state["cd-msg"] = _p_msg
    st.cache_data.clear()

du_an.kich_hoat(st.session_state.get("_active_du_an") or None, ghi_file=False)
CONFIG_PATH = du_an.config.CONFIG_PATH
REPORT_DIR = du_an.config.REPORT_DIR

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
// Tự động cắt bỏ tên miền (https://ten-mien.com/...) khi dán URL đầy đủ vào ô tìm kiếm của bảng (Type to search)
// hoặc các ô tìm URL để lọc khớp ngay với cột đường dẫn (/duong-dan/).
(() => {
  if (window.__hdrUrlStrip) return;
  window.__hdrUrlStrip = true;
  const stripDomain = (raw) => {
    if (!raw || typeof raw !== "string") return raw;
    const s = raw.trim();
    const m = s.match(/^https?:\\/\\/[^/\\s]+(\\/[^\\s]*)?$/i);
    if (!m) return raw;
    return m[1] || "/";
  };
  const setReactInputValue = (el, val) => {
    const proto = el instanceof HTMLTextAreaElement ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
    const prev = el.value;
    if (setter) setter.call(el, val);
    else el.value = val;
    if (el._valueTracker) el._valueTracker.setValue(prev);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  };
  const shouldStripInput = (el) => {
    if (!el || (el.tagName !== "INPUT" && el.tagName !== "TEXTAREA")) return false;
    if (el.closest('[class*="st-key-ds-src-"], [class*="st-key-cd-da-"], [class*="st-key-dlg-da-"], [class*="st-key-dlg-ed-"], [class*="st-key-ob-"], [class*="st-key-cd-qt-"]')) return false;
    const ph = (el.getAttribute("placeholder") || "").toLowerCase();
    const aria = (el.getAttribute("aria-label") || "").toLowerCase();
    if (aria.includes("search console") || aria.includes("gsc_site_url") || aria.includes("cần tìm") || aria.includes("domain chính") || aria.includes("bản thử nghiệm")) return false;
    if (el.closest('[data-testid="stDataFrame"], .gdg-search-bar')) return true;
    if (ph.includes("type to search") || aria.includes("tìm nhanh") || aria.includes("tìm url") || aria.includes("tìm kiếm hoặc dán url") || aria.includes("dán url đầy đủ hoặc gõ") || aria.includes("dán url hoặc gõ") || aria.includes("tìm theo url")) return true;
    return false;
  };
  const attachDoc = (doc) => {
    if (!doc || doc.__hdrUrlStripAttached) return;
    doc.__hdrUrlStripAttached = true;
    doc.addEventListener("paste", (e) => {
      const el = e.target;
      if (!shouldStripInput(el)) return;
      const text = (e.clipboardData || window.clipboardData)?.getData("text");
      if (!text) return;
      const cleaned = stripDomain(text);
      if (cleaned !== text) {
        e.preventDefault();
        const start = el.selectionStart ?? el.value.length;
        const end = el.selectionEnd ?? el.value.length;
        const nextVal = el.value.slice(0, start) + cleaned + el.value.slice(end);
        setReactInputValue(el, nextVal);
      }
    }, true);
    doc.addEventListener("input", (e) => {
      const el = e.target;
      if (!shouldStripInput(el)) return;
      const val = el.value || "";
      if (/^https?:\\/\\/[^/\\s]+\\//i.test(val.trim())) {
        const cleaned = stripDomain(val);
        if (cleaned !== val) setReactInputValue(el, cleaned);
      }
    }, true);
  };
  attachDoc(document);
  try { if (window.parent && window.parent.document) attachDoc(window.parent.document); } catch (e) {}
})();
// Tăng tốc duyệt danh sách URL / Trang bằng bàn phím (Enter + Down / Up & Alt + ↑/↓) trên toàn bộ thanh chọn:
// 1. Khi mở menu thả xuống [role="listbox"], tự cuộn & đặt con trỏ sáng (highlight) đúng dòng URL đang chọn
//    (thay vì bị nhảy con trỏ về dòng đầu tiên sau khi chuyển tab).
// 2. Sau khi nhấn Enter chọn URL mới hoặc bấm ◀ / ▶, giữ nguyên tiêu điểm bàn phím (focus) ở thanh Trang để nhấn Enter + Down liên hoàn.
// 3. Hỗ trợ phím tắt nhanh Alt + ↓ (trang tiếp theo) và Alt + ↑ (trang trước) ở mọi khối có thanh điều hướng ◀ / ▶.
(() => {
  const attachSelectEnhancer = (win) => {
    if (!win || !win.document || win.__hdrSelectEnhanced) return;
    win.__hdrSelectEnhanced = true;
    const doc = win.document;

    const getStKeyClass = (el) => {
      if (!el) return "";
      let cur = el;
      while (cur && cur !== doc.body) {
        const cls = Array.from(cur.classList || []).find((c) => c.startsWith("st-key-") && !c.startsWith("st-key-urlbar-") && !c.startsWith("st-key-loc-") && !c.startsWith("st-key-card-"));
        if (cls) return cls;
        cur = cur.parentElement;
      }
      return "";
    };

    const getUrlbarClass = (el) => {
      const box = el?.closest?.('[class*="st-key-urlbar-"]');
      if (!box) return "";
      return Array.from(box.classList || []).find((c) => c.startsWith("st-key-urlbar-")) || "";
    };

    const parseRatioFromSelect = (sb) => {
      if (!sb) return null;
      const lbl = sb.querySelector("label")?.textContent || "";
      const m = lbl.match(/(\\d+)\\s*\\/\\s*(\\d+)/);
      if (!m) return null;
      const idx = parseInt(m[1], 10) - 1;
      const total = parseInt(m[2], 10);
      return total > 0 && idx >= 0 ? { idx, total } : null;
    };

    const getSelectInput = (root) => {
      if (!root) return null;
      return root.querySelector('input[role="combobox"], [data-baseweb="select"] input, input');
    };

    const syncListboxCursor = (lb) => {
      if (!lb || lb.dataset.hdrCursorSynced === "1") return;
      lb.dataset.hdrCursorSynced = "1";
      const activeSb = doc.activeElement?.closest?.('[data-testid="stSelectbox"]');
      const ratio = parseRatioFromSelect(activeSb);

      const activateSelected = () => {
        const sel = lb.querySelector('[role="option"][aria-selected="true"], [role="option"][data-selected="true"]');
        if (!sel) return false;
        try { sel.scrollIntoView({ block: "nearest" }); } catch (e) {}
        if (typeof win.PointerEvent === "function") {
          const pInit = { bubbles: true, cancelable: true, view: win, pointerType: "mouse", isPrimary: true, clientX: 10, clientY: 10 };
          sel.dispatchEvent(new win.PointerEvent("pointerover", pInit));
          sel.dispatchEvent(new win.PointerEvent("pointerenter", { ...pInit, bubbles: false }));
          sel.dispatchEvent(new win.PointerEvent("pointermove", pInit));
        }
        const mInit = { bubbles: true, cancelable: true, view: win, relatedTarget: doc.body };
        sel.dispatchEvent(new win.MouseEvent("mouseover", mInit));
        sel.dispatchEvent(new win.MouseEvent("mousemove", mInit));
        return true;
      };

      if (!activateSelected() && ratio && lb.scrollHeight > lb.clientHeight) {
        lb.scrollTop = Math.max(0, ((ratio.idx + 0.5) / ratio.total) * lb.scrollHeight - lb.clientHeight / 2);
        win.requestAnimationFrame(() => {
          win.requestAnimationFrame(() => { activateSelected(); });
        });
      } else {
        win.requestAnimationFrame(() => { activateSelected(); });
      }
    };

    const obs = new win.MutationObserver((muts) => {
      for (const m of muts) {
        for (const n of m.addedNodes) {
          if (n.nodeType !== 1) continue;
          const lbs = n.matches?.('[role="listbox"]') ? [n] : Array.from(n.querySelectorAll?.('[role="listbox"]') || []);
          lbs.forEach(syncListboxCursor);
        }
      }
      if (win.__hdrFocusRestore && Date.now() - win.__hdrFocusRestore.ts < 2000) {
        const ae = doc.activeElement;
        if (!ae || ae === doc.body || ae.tagName === "IFRAME") {
          const targetBox = doc.querySelector(`.${win.__hdrFocusRestore.key}`);
          const targetInp = getSelectInput(targetBox);
          if (targetInp) {
            targetInp.focus({ preventScroll: true });
          }
        }
      }
    });
    obs.observe(doc.body, { childList: true, subtree: true });

    doc.addEventListener("focusin", (e) => {
      const ub = getUrlbarClass(e.target);
      if (ub) win.__hdrLastUrlbar = ub;
    }, true);

    doc.addEventListener("keydown", (e) => {
      if (e.altKey && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
        let bar = win.__hdrLastUrlbar ? doc.querySelector(`.${win.__hdrLastUrlbar}`) : null;
        if (!bar || bar.offsetParent === null) {
          const bars = Array.from(doc.querySelectorAll('[class*="st-key-urlbar-"]')).filter((el) => el.offsetParent !== null);
          bar = bars[0] || null;
        }
        if (bar) {
          const sfx = e.key === "ArrowDown" ? "__next" : "__prev";
          const btn = bar.querySelector(`[class*="${sfx}"] button:not(:disabled)`);
          if (btn) {
            e.preventDefault();
            e.stopPropagation();
            const sbKey = getStKeyClass(bar.querySelector('[data-testid="stSelectbox"]'));
            if (sbKey) win.__hdrFocusRestore = { key: sbKey, ts: Date.now() };
            btn.click();
            return;
          }
        }
      }
      if (e.key === "Enter") {
        const sb = e.target?.closest?.('[data-testid="stSelectbox"]');
        if (sb) {
          const inp = getSelectInput(sb);
          const isOpen = inp?.getAttribute("aria-expanded") === "true" || !!doc.querySelector('[role="listbox"]');
          if (!isOpen) {
            const toggleBtn = sb.querySelector(".react-aria-ComboBox button, button");
            if (toggleBtn) {
              e.preventDefault();
              e.stopPropagation();
              toggleBtn.click();
              return;
            }
          } else {
            const sbKey = getStKeyClass(sb);
            if (sbKey) {
              win.__hdrFocusRestore = { key: sbKey, ts: Date.now() };
              setTimeout(() => {
                const nextInp = getSelectInput(doc.querySelector(`.${sbKey}`));
                if (nextInp && (!doc.activeElement || doc.activeElement === doc.body)) {
                  nextInp.focus({ preventScroll: true });
                }
              }, 120);
            }
          }
        }
      }
    }, true);

    doc.addEventListener("mousedown", (e) => {
      const opt = e.target?.closest?.('[role="option"]');
      if (opt) {
        const activeSb = doc.activeElement?.closest?.('[data-testid="stSelectbox"]');
        const sbKey = getStKeyClass(activeSb);
        if (sbKey) win.__hdrFocusRestore = { key: sbKey, ts: Date.now() };
      }
    }, true);
  };
  try { attachSelectEnhancer(window.parent || window); } catch (e) { attachSelectEnhancer(window); }
})();
</script>""", unsafe_allow_javascript=True)

cfg = load_config()
CHE_DO_NN = che_do_ngon_ngu(cfg)
DA_NGON_NGU = la_da_ngon_ngu(cfg)
TAM_GAC_EN = tam_gac_en(cfg)
ACTIVE_BASE = site_base(cfg, "live") or "https://ten-mien.com"
ACTIVE_HOST = urlparse(ACTIVE_BASE).netloc or "ten-mien.com"
MODE_TEN = {"full": "Toàn bộ site", "nhanh": "Nhanh (trang chính)", "url": "Danh sách URL"}


def fmt_time(iso):
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M") if iso else ""


NGUON_TEN = {"tu_dong": "Lịch tự động", "thu_cong": "Bấm tay"}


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
        out += f" · {r['ghi_chu']}"
    return f"{out}  (#{r['id']})"


def run_label(r):
    return ten_ban_quet(r)


GLOBAL_PREFS_PATH = du_an.ROOT_DATA_DIR / "giao-dien.json"


def _prefs_path() -> Path:
    """Đường dẫn file lựa chọn giao diện theo đúng dự án đang mở (kể cả bên trong @fragment_du_an)."""
    return store.DB_PATH.parent / "giao-dien.json"


def pref(key, default=None):
    """Lựa chọn giao diện đã lưu trên máy này (cột muốn xem, kỳ báo cáo…)."""
    p_cur = _prefs_path()
    try:
        data = json.loads(p_cur.read_text(encoding="utf-8"))
        if key in data:
            return data[key]
    except (OSError, ValueError):
        pass
    if key == "che_do_mau" and GLOBAL_PREFS_PATH != p_cur:
        try:
            return json.loads(GLOBAL_PREFS_PATH.read_text(encoding="utf-8")).get(key, default)
        except (OSError, ValueError):
            pass
    return default


def remember(widget_key, pref_key, default, options):
    """Nạp lựa chọn đã lưu vào ô chọn MỘT lần khi mở trang (không truyền index/default → không trễ một nhịp)."""
    if widget_key not in st.session_state:
        v = pref(pref_key, default)
        st.session_state[widget_key] = v if v in options else default


def set_pref(key, value):
    p_cur = _prefs_path()
    for p_file in ([p_cur, GLOBAL_PREFS_PATH] if key == "che_do_mau" and GLOBAL_PREFS_PATH != p_cur else [p_cur]):
        try:
            data = json.loads(p_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if data.get(key) != value:
            data[key] = value
            p_file.parent.mkdir(parents=True, exist_ok=True)
            p_file.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def dat_chon_id(key, val, pref_key=None):
    """Đặt và khoá ID đang chọn cho selectbox có nhớ (an toàn gọi cả trước lẫn sau khi vẽ widget)."""
    st.session_state[f"{key}__chuyen"] = val
    st.session_state[f"{key}__saved"] = val
    if pref_key:
        set_pref(pref_key, val)


from ui import fragment_du_an  # noqa: E402


def rerun_tai_cho():
    """Rerun nhanh trong phạm vi fragment nếu đang ở lượt chạy fragment; ngược lại rerun toàn trang an toàn."""
    from streamlit.runtime.scriptrunner_utils.script_run_context import get_script_run_ctx
    ctx = get_script_run_ctx()
    if ctx and getattr(ctx, "fragment_ids_this_run", None):
        st.rerun(scope="fragment")
    else:
        st.rerun()


def nho_widget(key, default_val=None):
    """Khôi phục giá trị đã nhập của bộ lọc (ô tìm, multiselect, pills) sau khi chuyển tab/trang bị Streamlit xoá tạm."""
    sk = f"{key}__saved"
    if key not in st.session_state:
        if sk in st.session_state:
            st.session_state[key] = st.session_state[sk]
        elif default_val is not None:
            st.session_state[key] = default_val


def luu_widget(key, val):
    st.session_state[f"{key}__saved"] = val
    return val


def chon_id_co_nho(label, ids, key, format_func=str, pref_key=None, container=None, sync_keys=None, nav_step=False, **kwargs):
    """Selectbox chọn ID (bộ từ khoá, nhóm URL, cụm chủ đề, trang…) giữ nguyên mục đang làm việc,
    không bao giờ nhảy về mục đầu tiên khi chuyển tab hoặc khi số lượng phần tử / nhãn hiển thị thay đổi.
    Khi `nav_step=True`: tích hợp bộ đếm vị trí (X / N) và hai nút ◀ / ▶ lùi/tiến nhanh từng dòng (hỗ trợ cả phím Alt + ↑/↓)."""
    ui = container or st
    ids = list(ids)
    if not ids:
        return None
    saved_key = f"{key}__saved"
    jump_val = st.session_state.pop(f"{key}__chuyen", None)
    saved_val = st.session_state.get(saved_key)
    raw_val = st.session_state.get(key)
    if jump_val in ids:
        cur_id = jump_val
    elif saved_val in ids:
        cur_id = saved_val
    elif raw_val in ids:
        cur_id = raw_val
    else:
        p_val = pref(pref_key) if pref_key else None
        cur_id = p_val if p_val in ids else ids[0]
    st.session_state[key] = cur_id
    st.session_state[saved_key] = cur_id
    user_on_change = kwargs.pop("on_change", None)

    def _on_sel_change():
        v = st.session_state.get(key)
        if v in ids:
            st.session_state[saved_key] = v
            if pref_key:
                set_pref(pref_key, v)
            for sk, sp in (sync_keys or []):
                dat_chon_id(sk, v, sp)
        if user_on_change:
            user_on_change()

    if nav_step and len(ids) > 1:
        has_empty_head = ids[0] in ("", -1, None)
        cur_idx = ids.index(cur_id)
        min_idx = 1 if (has_empty_head and len(ids) > 1) else 0
        real_total = len(ids) - (1 if has_empty_head else 0)
        real_pos = cur_idx if has_empty_head else (cur_idx + 1)
        lbl_vis = kwargs.get("label_visibility", "visible")
        if lbl_vis == "visible" and real_total > 0:
            pos_txt = f"{real_pos} / {real_total}" if real_pos > 0 else f"0 / {real_total}"
            lbl_show = f"{label}  ·  {pos_txt}" if label else pos_txt
        else:
            lbl_show = label
        prev_target = ids[max(min_idx, cur_idx - 1)]
        next_target = ids[min(len(ids) - 1, cur_idx + 1)]
        with ui.container(key=f"urlbar-{key}"):
            c_sb, c_prev, c_next = st.columns([11.5, 0.72, 0.72], gap="small", vertical_alignment="bottom")
            val = c_sb.selectbox(lbl_show, ids, key=key, format_func=format_func, on_change=_on_sel_change, **kwargs)
            c_prev.button(
                "◀", key=f"{key}__prev", width="stretch",
                disabled=(cur_idx <= min_idx),
                help="Mục trước đó (phím tắt: Alt + ↑)",
                on_click=dat_chon_id, args=(key, prev_target, pref_key),
            )
            c_next.button(
                "▶", key=f"{key}__next", width="stretch",
                disabled=(cur_idx >= len(ids) - 1),
                help="Mục tiếp theo (phím tắt: Alt + ↓)",
                on_click=dat_chon_id, args=(key, next_target, pref_key),
            )
    else:
        val = ui.selectbox(label, ids, key=key, format_func=format_func, on_change=_on_sel_change, **kwargs)
    if val not in ids:
        val = cur_id
    st.session_state[saved_key] = val
    if pref_key:
        set_pref(pref_key, val)
    return val


def chon_bo_hien_thi(items, key_prefix, pref_key, ten_don_vi, active_id_key=None, format_item=None):
    """Thanh tuỳ chỉnh hiển thị (X / Tổng số) cho trang Từ khoá và Nhóm URL.
    Lưu cố định danh sách ID đang theo dõi vào giao-dien.json; tự động bật các bộ/nhóm mới tạo."""
    if not items:
        return []
    all_ids = [b["id"] for b in items]
    raw_saved = pref(pref_key)
    if isinstance(raw_saved, dict):
        saved_ids = [i for i in raw_saved.get("ids", []) if i in all_ids]
        known_ids = set(raw_saved.get("known", []))
        for i in all_ids:
            if i not in known_ids and i not in saved_ids:
                saved_ids.append(i)
    elif isinstance(raw_saved, list):
        saved_ids = [i for i in raw_saved if i in all_ids]
    else:
        saved_ids = list(all_ids)
    if not saved_ids:
        saved_ids = list(all_ids)

    sel_set = set(saved_ids)
    sel_items = [b for b in items if b["id"] in sel_set]
    fmt_fn = format_item or (lambda b: f"{b['ten']} ({b.get('n', 0)})")

    with st.container(border=True, key=f"card-loc-ht-{key_prefix}"):
        c_info, c_act = st.columns([4.1, 1.7], vertical_alignment="center")
        if len(sel_items) == len(items):
            chips_html = f'<span class="hdr-chip">Tất cả {len(items)} {html_escape(ten_don_vi)}</span>'
            for b in sel_items[:6]:
                chips_html += f'<span class="hdr-chip">{html_escape(b["ten"])}</span>'
            if len(sel_items) > 6:
                chips_html += f'<span class="hdr-chip">+{len(sel_items) - 6}</span>'
        else:
            chips_html = ""
            for b in sel_items[:8]:
                chips_html += f'<span class="hdr-chip">{html_escape(b["ten"])}</span>'
            if len(sel_items) > 8:
                chips_html += f'<span class="hdr-chip">+{len(sel_items) - 8}</span>'
        c_info.html(
            f'<div class="hdr-group">'
            f'<b>Đang hiển thị: {len(sel_items)} / {len(items)} {html_escape(ten_don_vi)}</b>'
            f'{chips_html}'
            f'</div>'
        )
        with c_act.popover(f"Tuỳ chỉnh hiển thị ({len(sel_items)}/{len(items)})", width="stretch"):
            st.markdown(f"**Chọn {ten_don_vi} muốn hiển thị trên trang thống kê** (tự động nhớ cho những lần mở sau):")
            ms_ver = st.session_state.get(f"{key_prefix}-ht-ver", 0)
            pick_ids = st.multiselect(
                f"Danh sách {ten_don_vi} ({len(items)})",
                all_ids,
                default=saved_ids,
                key=f"{key_prefix}-ht-ms-{ms_ver}",
                format_func=lambda i: next(fmt_fn(b) for b in items if b["id"] == i),
                placeholder=f"Chọn 1 hoặc nhiều {ten_don_vi} để hiển thị...",
            )
            b1, b2, b3 = st.columns([1.2, 1.3, 1.5])
            if b1.button("Lưu hiển thị", type="primary", disabled=not pick_ids, key=f"{key_prefix}-ht-save", width="stretch"):
                ordered_pick = [i for i in all_ids if i in set(pick_ids)]
                set_pref(pref_key, {"ids": ordered_pick, "known": all_ids})
                st.session_state[f"{key_prefix}-ht-ver"] = ms_ver + 1
                st.rerun()
            if b2.button(f"Hiện tất cả ({len(items)})", disabled=(len(sel_items) == len(items)), key=f"{key_prefix}-ht-all", width="stretch"):
                set_pref(pref_key, {"ids": all_ids, "known": all_ids})
                st.session_state[f"{key_prefix}-ht-ver"] = ms_ver + 1
                st.rerun()
            active_id = None
            if active_id_key:
                active_id = (
                    st.session_state.get(f"{active_id_key}__saved")
                    or st.session_state.get(active_id_key)
                    or pref(active_id_key.replace("-", "_"))
                )
            if active_id not in all_ids:
                active_id = all_ids[0]
            if b3.button("Chỉ mục đang sửa", key=f"{key_prefix}-ht-cur", width="stretch",
                         help=f"Chỉ hiển thị đúng {ten_don_vi} đang chọn ở khung Quản lý phía trên"):
                set_pref(pref_key, {"ids": [active_id], "known": all_ids})
                st.session_state[f"{key_prefix}-ht-ver"] = ms_ver + 1
                st.rerun()
    return sel_items


def _cache_theo_du_an(fn):
    """Bọc @st.cache_data tự động gắn đường dẫn DB dự án hiện tại (không lẫn cache giữa các dự án) và giữ nguyên .clear()."""
    @st.cache_data(show_spinner=False)
    def _cached(_db_sig, *args, **kwargs):
        return fn(*args, **kwargs)

    def _wrapper(*args, **kwargs):
        return _cached(str(store.DB_PATH), *args, **kwargs)

    _wrapper.clear = _cached.clear
    return _wrapper


def _db_mtime_sig():
    """Chữ ký thay đổi của SQLite gồm cả file chính lẫn file `-wal` (chế độ WAL trên Windows)."""
    parts = []
    for p in (store.DB_PATH, store.DB_PATH.with_name(store.DB_PATH.name + "-wal")):
        try:
            st_ = p.stat()
            parts.append((st_.st_mtime_ns, st_.st_size))
        except OSError:
            parts.append((0, 0))
    return tuple(parts)


@st.cache_data(show_spinner=False)
def _cached_run_db(_db_sig, run_id, _db_mtime):
    return store.get_run(run_id)


def cached_run(run_id):
    return _cached_run_db(str(store.DB_PATH), run_id, _db_mtime_sig())


cached_run.clear = _cached_run_db.clear


@st.cache_data(show_spinner=False)
def _cached_mocs_db(_db_sig, url, site_code, _db_mtime):
    return nk.tat_ca_moc(url=url, site=site_code, bao_gom_tu_dong=True)


def cached_mocs(url, site_code):
    return _cached_mocs_db(str(store.DB_PATH), url, site_code, _db_mtime_sig())


cached_mocs.clear = _cached_mocs_db.clear


@_cache_theo_du_an
def cached_danh_gia_truoc_sau(ngay, url, so_ngay, last_date_str):
    from datetime import date as _d
    last_date = _d.fromisoformat(last_date_str) if last_date_str else None
    return nk.danh_gia_truoc_sau(ngay, url=url, so_ngay=so_ngay, last_date=last_date)


@_cache_theo_du_an
def cached_decay(so_ngay, end_date_str, run_id, bao_gom_en=False):
    crawl_run = store.get_run(run_id) if run_id else None
    from datetime import date as _d
    end_date = _d.fromisoformat(end_date_str) if end_date_str else None
    return sg.phan_tich_decay(cfg, so_ngay_moi_ky=so_ngay, end_date=end_date, crawl_run=crawl_run, bao_gom_en=bao_gom_en)


@_cache_theo_du_an
def cached_phan_tich_cum(cid, cur_a, cur_b, prev_a, prev_b, crawl_id):
    c = ccd.get_cluster(cid)
    if not c:
        return None
    crawl_tc = store.get_run(crawl_id) if crawl_id else None
    from datetime import date as _d
    cur_tc = (_d.fromisoformat(cur_a), _d.fromisoformat(cur_b)) if (cur_a and cur_b) else None
    prev_tc = (_d.fromisoformat(prev_a), _d.fromisoformat(prev_b)) if (prev_a and prev_b) else None
    return ccd.phan_tich_cum(c, cur_tc, prev_tc, crawl_tc)


def op_ban_quet(site_key):
    """(lần quét toàn bộ mới nhất, pages) dùng chấm on-page – None khi chưa quét."""
    full = [r for r in store.list_runs(site_key, limit=30) if r["mode"] == "full"]
    if not full:
        return None, {}
    run_ = cached_run(full[0]["id"])
    return run_, run_["pages"]


def op_cap_tat_ca():
    """Mọi cặp (từ khoá, trang đích) trong các bộ – để biết từ khoá có bị gán cho trang khác không."""
    out = []
    for b in tk.list_sets():
        for k in tk.list_keywords(b["id"]):
            for p in tk.parse_trang_dich(k.get("trang_dich")):
                out.append((k["tu_khoa"], p))
    return out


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


@_cache_theo_du_an
def excel_bytes(run_id, prev_id):
    run = store.get_run(run_id)
    changes, label = None, ""
    if prev_id:
        changes, _, _ = compare_runs(prev_id, run_id)
        label = f"lần quét #{prev_id}"
    path = export_run(run, changes, label)
    return path.name, path.read_bytes()


@_cache_theo_du_an
def period_data(a, b, compare, sync_luc, prev_a="", prev_b=""):
    """Số liệu một kỳ (tính trên dữ liệu đã lưu theo ngày). sync_luc đổi → tính lại."""
    from datetime import date as _d
    custom_prev = (_d.fromisoformat(prev_a), _d.fromisoformat(prev_b)) if (compare == "Tuỳ chỉnh" and prev_a and prev_b) else None
    return google_search(cur=(_d.fromisoformat(a), _d.fromisoformat(b)), compare=compare, custom_prev=custom_prev, do_sync=False)


@_cache_theo_du_an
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
    "quet": ("Quét & lịch sử", {"_cuon_toi": "neo-lich-su-quet"}, "Quét & lịch sử › Lịch sử quét"),
    "gsc": ("Search Console & GA4", {"gsc-tab__chuyen": "Việc cần làm"}, "Search Console & GA4"),
    "ga4": ("Search Console & GA4", {"gsc-tab__chuyen": "GA4"}, "Search Console & GA4 › tab GA4"),
    "psi": ("Tốc độ - Core Web Vitals", {}, "Tốc độ - Core Web Vitals"),
    "index": ("Search Console & GA4", {"gsc-tab__chuyen": "Index"}, "Search Console & GA4 › tab Index"),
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
    chỉ hiện khi CHƯA kết nối."""
    _gsc_domain = ACTIVE_HOST or "ten-mien-cua-ban.com"
    _gsc_prefix = f"{ACTIVE_BASE.rstrip('/')}/" if ACTIVE_BASE else "https://ten-mien-cua-ban.com/"
    with st.expander("Hướng dẫn kết nối Google (một lần, khoảng 10 phút)", expanded=mo):
        st.markdown(
            "**A. Tạo tài khoản dịch vụ (Google Cloud – miễn phí)**\n"
            "1. Mở https://console.cloud.google.com → chọn dự án đã tạo key PageSpeed (hoặc **New project**, đặt tên ví dụ `seo-analytics`).\n"
            "2. **APIs & Services → Library** → tìm và bấm **Enable** cho 2 API: **Google Search Console API** và "
            "**Google Analytics Data API**.\n"
            "3. **IAM & Admin → Service Accounts → + Create service account** → tên `seo-tool` → **Done** "
            "(không cần chọn vai trò).\n"
            "4. Bấm vào tài khoản vừa tạo → tab **Keys → Add key → Create new key → JSON** → máy tải về một file `.json`.\n"
            "5. Đổi tên file thành **`service-account.json`** và chép vào thư mục công cụ "
            f"(`{ROOT}`). File này là khoá – **không gửi cho ai, không đưa lên mạng**.\n\n"
            "**B. Cấp quyền chỉ xem** (dùng email dạng `seo-tool@….iam.gserviceaccount.com` trong file / trang tài khoản dịch vụ)\n\n"
            f"6. **Search Console** → thuộc tính `{_gsc_domain}` → **Cài đặt → Người dùng và quyền → Thêm người dùng** → "
            "dán email, quyền **Bị hạn chế**.\n"
            "7. **GA4** → **Quản trị → (thẻ Tài sản) Quản lý quyền truy cập vào tài sản → + → Thêm người dùng** → "
            "dán email, vai trò **Người xem**, bỏ tick gửi email thông báo.\n"
            "8. GA4 → **Quản trị → Thông tin về tài sản** → chép **Mã tài sản** (dãy số, ví dụ `412345678` – "
            "không phải mã đo lường dạng `G-XXXXXXXXXX`).\n\n"
            "**C. Điền vào file `.env`** (chép `.env.example` thành `.env` nếu chưa có, mở bằng Notepad):\n"
            f"```\nGOOGLE_SERVICE_ACCOUNT_FILE=service-account.json\nGA4_PROPERTY_ID=<mã thuộc tính>\n"
            f"GSC_SITE_URL=sc-domain:{_gsc_domain}\n```\n"
            f"Nếu Search Console của anh/chị là kiểu *Tiền tố URL* thì dòng cuối là `GSC_SITE_URL={_gsc_prefix}` "
            "(bấm Kiểm tra kết nối – công cụ sẽ liệt kê đúng tên).")
    if st.button("Kiểm tra kết nối", key="kn-google-btn"):
        steps, _ = check_connection()
        for name, ok, note in steps:
            (st.success if ok else st.error)(f"{'✓' if ok else '✗'} **{name}** – {note}")


def _fmt_giay_ngan(s):
    s = int(round(s or 0))
    if s <= 0:
        return "–"
    if s < 60:
        return f"{s}s"
    m, sec = divmod(s, 60)
    return f"{m}p {sec:02d}s" if sec else f"{m}p"


def _gon_tom_tat_viec_tu_dong(r):
    """Làm gọn câu tóm tắt của việc tự động (đặc biệt là 'dong_bo' có nhiều bảng con GSC_QG, GSC_TB, GA4_CTA...)."""
    if r.get("ket_qua") != "ok":
        return str(r.get("loi_chay") or "Lỗi khi chạy")
    txt = str(r.get("tom_tat") or "").strip()
    if not txt:
        return "Đã hoàn thành"
    if r.get("viec") == "dong_bo" or "GSC_QG" in txt or "GA4_CTA" in txt:
        gsc_sum, ga4_sum = 0, 0
        gsc_rng, ga4_rng = "", ""
        for m in re.finditer(r"(GSC(?:_[A-Z]+)?|GA4(?:_[A-Z]+)?)\s+(\d{4}-\d{2}-\d{2})\s*→\s*(\d{4}-\d{2}-\d{2})\s*\((\d+)\s*dòng\)", txt):
            kind, d1, d2, cnt = m.group(1), m.group(2), m.group(3), int(m.group(4))
            rng_short = f"{d1[8:10]}/{d1[5:7]} → {d2[8:10]}/{d2[5:7]}"
            if kind.startswith("GSC"):
                gsc_sum += cnt
                gsc_rng = gsc_rng or rng_short
            else:
                ga4_sum += cnt
                ga4_rng = ga4_rng or rng_short
        if gsc_rng or ga4_rng:
            parts = []
            if gsc_rng:
                parts.append(f"Search Console ({gsc_rng}): {gsc_sum:,} dòng")
            if ga4_rng:
                parts.append(f"GA4 ({ga4_rng}): {ga4_sum:,} dòng")
            return " · ".join(parts)
    # Chuẩn hoá khoảng ngày YYYY-MM-DD → YYYY-MM-DD ở đầu câu thành DD/MM → DD/MM cho gọn
    txt = re.sub(
        r"(\d{4})-(\d{2})-(\d{2})\s*→\s*(\d{4})-(\d{2})-(\d{2})",
        lambda m: f"{m.group(3)}/{m.group(2)} → {m.group(6)}/{m.group(5)}/{m.group(4)}",
        txt,
    )
    return txt


def auto_panel(key_prefix="auto"):
    """Khung lịch tự động ở Tổng quan & Quét & lịch sử: chế độ lịch của dự án + bảng kết quả gọn gàng."""
    info = task_info()
    hist = tu_dong.history(limit=10)
    lich_cur = tu_dong.get_lich_config(cfg)
    with st.container(border=True, key=f"card-{key_prefix}"):
        head = f"**Lịch tự động của dự án:** {tu_dong.nhan_lich_ngan(cfg)}"
        if info and lich_cur["che_do"] != "tat":
            nxt = info.get("lan_sau")
            head += f" · Giờ chạy Windows: lần tiếp theo **{fmt_time(nxt) if nxt else '–'}**"
            if info.get("trang_thai") == "Disabled":
                head += " · (Task Windows đang TẮT)"
        elif not info and lich_cur["che_do"] != "tat":
            head += " · (Chưa cài lịch Windows – cài tại Cài đặt › Lịch & lưu trữ)"
        st.markdown(head)
        if lich_cur["che_do"] == "tat":
            st.info("Dự án này đang đặt chế độ **Thủ công 100%** (chỉ quét website & tạo báo cáo khi bấm tay, bỏ qua khi lịch sáng chạy). "
                    "Bạn có thể đổi sang chạy tự động định kỳ bất kỳ lúc nào tại mục **Cài đặt › Lịch & lưu trữ**.")
        if not hist:
            if lich_cur["che_do"] != "tat":
                st.caption("Chưa có lịch sử chạy tự động cho dự án này.")
            return
        last = hist[0]
        bad = [r for r in last["viec"] if r["ket_qua"] != "ok"]
        red = [r for r in last["viec"] if r.get("loi") or r.get("nghiem_trong")]
        msg = f"Lần chạy gần nhất: **{fmt_time(last['bat_dau'])}** ({len(last['viec'])} hạng mục)"
        if bad:
            st.error(msg + f" – {len(bad)} việc KHÔNG chạy được (xem bảng bên dưới)")
        elif red:
            st.warning(msg + " – có 🔴 lỗi / thay đổi nghiêm trọng cần kiểm tra")
        else:
            st.success(msg + " – mọi việc chạy xong, không có lỗi đỏ")
        age = (datetime.now() - datetime.fromisoformat(last["bat_dau"])).days
        if info and lich_cur["che_do"] != "tat" and age >= 3:
            st.warning(f"Đã {age} ngày lịch chưa chạy – máy có tắt nhiều ngày không? Mở Cài đặt › Lịch & lưu trữ để kiểm tra.")

        job_rows = []
        ct_rows = []
        for r in last["viec"]:
            ok = r["ket_qua"] == "ok"
            ct_list = r.get("chi_tiet") or []
            if not ok:
                st_lbl = "🔴 Lỗi chạy"
            elif r.get("loi") or r.get("nghiem_trong"):
                st_lbl = "🔴 Có lỗi / thay đổi"
            elif ct_list or r.get("canh_bao"):
                st_lbl = "🟡 Có lưu ý"
            else:
                st_lbl = "✅ Xong"
            job_rows.append({
                "Hạng mục": r["ten"],
                "Trạng thái": st_lbl,
                "Kết quả tóm tắt": _gon_tom_tat_viec_tu_dong(r),
                "Thời gian": _fmt_giay_ngan(r.get("giay")),
                "Cần xem": f"{len(ct_list)} mục" if ct_list else "–",
                "File Excel": Path(r["excel"]).name if r.get("excel") else "–",
            })
            for item_txt in ct_list:
                s_item = str(item_txt).strip()
                if " – " in s_item:
                    u_part, note_part = s_item.split(" – ", 1)
                else:
                    u_part, note_part = "", s_item
                ct_rows.append({
                    "Hạng mục": r["ten"],
                    "URL / Đối tượng": u_part.strip() or "–",
                    "Nội dung cần kiểm tra": note_part.strip(),
                })
        show_table(
            pd.DataFrame(job_rows),
            f"{key_prefix}-jobs",
            hint=False,
            column_config={
                "Hạng mục": st.column_config.TextColumn(width="medium"),
                "Trạng thái": st.column_config.TextColumn(width="small"),
                "Kết quả tóm tắt": st.column_config.TextColumn(width="large"),
                "Thời gian": st.column_config.TextColumn(width="small"),
                "Cần xem": st.column_config.TextColumn(width="small"),
            },
        )
        if ct_rows:
            with st.expander(f"Chi tiết các mục cần xem trong lần chạy này ({len(ct_rows)} mục)", expanded=False):
                show_table(
                    pd.DataFrame(ct_rows),
                    f"{key_prefix}-ct",
                    hint=False,
                    column_config={
                        "Hạng mục": st.column_config.TextColumn(width="medium"),
                        "URL / Đối tượng": st.column_config.TextColumn(width="medium"),
                        "Nội dung cần kiểm tra": st.column_config.TextColumn(width="large"),
                    },
                )
        if len(hist) > 1:
            with st.expander(f"Các lần chạy trước ({len(hist) - 1})"):
                prev_rows = []
                for h in hist[1:]:
                    v_list = h.get("viec") or []
                    n_ok = sum(1 for r in v_list if r.get("ket_qua") == "ok")
                    n_red = sum(int(r.get("loi") or 0) for r in v_list)
                    prev_rows.append({
                        "Thời điểm": fmt_time(h["bat_dau"]),
                        "Kết quả": f"✅ {n_ok}/{len(v_list)} việc xong" if n_ok == len(v_list) else f"🟡 {n_ok}/{len(v_list)} việc xong",
                        "Lỗi đỏ": n_red,
                        "Các hạng mục đã chạy": " · ".join(r["ten"] for r in v_list),
                    })
                show_table(
                    pd.DataFrame(prev_rows),
                    f"{key_prefix}-hist",
                    hint=False,
                    column_config={
                        "Thời điểm": st.column_config.TextColumn(width="small"),
                        "Kết quả": st.column_config.TextColumn(width="small"),
                        "Lỗi đỏ": st.column_config.NumberColumn(format="%d", width="small"),
                        "Các hạng mục đã chạy": st.column_config.TextColumn(width="large"),
                    },
                )


def chay_tac_vu_nen(loai, ten, params):
    """Khởi chạy tác vụ nặng trong tiến trình con chạy ngầm (chuyển mục/tab thoải mái) và cập nhật Sidebar."""
    du_an_ten = (du_an.dang_chon() or {}).get("ten") or ACTIVE_HOST
    ok, msg = tvn.bat_dau(loai, ten, params, du_an_ten=du_an_ten)
    if ok:
        st.toast(msg)
        st.rerun()
    else:
        st.warning(msg)
        st.stop()


def do_scan(site, mode, urls=None, save=True, ghi_chu="", tuy_chon=None, cap_nhat_full=True):
    # Quét có lưu DB (toàn site, kiểm tra nhanh, quét danh sách URL) → chạy ngầm tiến trình con để chuyển trang thoải mái
    if save:
        ten_mode = {
            "full": "Quét toàn bộ website",
            "nhanh": "Kiểm tra nhanh (trang chính)",
            "url": f"Quét danh sách {len(urls or [])} URL",
        }.get(mode, f"Quét website ({mode})")
        chay_tac_vu_nen(
            "quet",
            ten_mode,
            {
                "site": site,
                "mode": mode,
                "urls": urls,
                "save": True,
                "ghi_chu": ghi_chu,
                "tuy_chon": tuy_chon,
                "cap_nhat_full": cap_nhat_full,
            },
        )
    bar = st.progress(0.0, text="Đang bắt đầu…")

    def progress(done, total, msg):
        bar.progress(min(done / max(total, 1), 1.0), text=msg)

    try:
        with st.spinner("Đang kiểm tra trang…"):
            run_id, run_data, issues = scan(site, mode, urls=urls, progress=progress, save=save, ghi_chu=ghi_chu, tuy_chon=tuy_chon)
            if cap_nhat_full and mode in ("url", "nhanh"):
                cap_nhat_url_vao_ban_quet_full(site, run_data)
    except BusyError as e:
        bar.empty()
        st.warning(f"{e}")
        st.stop()
    bar.empty()
    cached_run.clear()
    run_counts.clear()
    return run_id, run_data, issues


def do_scan_bo_sung(run_id, cac_phan=None):
    chay_tac_vu_nen(
        "quet_bo_sung",
        f"Quét bổ sung cho bản #{run_id}",
        {"run_id": run_id, "cac_phan": cac_phan},
    )


def do_cwv(site, pages=None):
    n_p = len(pages) if pages else len((cfg.get("cwv") or {}).get("trang") or [])
    ten_cwv = f"Đo tốc độ CWV ({n_p} trang)" if n_p else "Đo tốc độ CWV"
    chay_tac_vu_nen("cwv", ten_cwv, {"site": site, "pages": pages})


@_cache_theo_du_an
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
    """Khung chọn kỳ (có Tuỳ chỉnh) + so sánh (có Tuỳ chỉnh) + đơn vị biểu đồ (+ công tắc VI / EN / Cả hai khi site song ngữ) – nhớ lựa chọn.
    → (cur, prev, unit) hoặc (cur, prev, unit, ngôn ngữ) khi nn."""
    first, last = data_bounds()
    lang = "Cả hai"
    with st.container(border=True, key=f"card-ky-{prefix}"):
        if nn and DA_NGON_NGU:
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
                   + (f" · 🟡 kỳ so sánh {prev[0]:%d/%m/%Y} → {prev[1]:%d/%m/%Y} có ngày chưa có dữ liệu Search Console "
                      f"(dữ liệu từ {first:%d/%m/%Y}) – chưa so sánh" if thieu else ""))
        if thieu:
            prev = None
    return (cur, prev, unit, lang) if nn else (cur, prev, unit)


def thi_truong_opts(queries=None):
    """Thị trường chọn được: tất cả + các nước có lượt hiển thị trong GSC (+ nhóm thị trường phổ biến VN, Mỹ, Úc, Anh, Canada, Singapore)."""
    seed = ["usa", "aus", "gbr", "can", "sgp", "vnm"] if CHE_DO_NN == "en" else ["vnm", "usa", "aus", "gbr", "can", "sgp"]
    if queries:
        codes = [c for c, _, _ in tt.quoc_gia_tu_khoa(queries=queries, limit=50)]
        all_codes = [c for c, _, _ in tt.danh_sach()]
        return [""] + list(dict.fromkeys(seed + codes + all_codes))
    codes = [c for c, _, _ in tt.danh_sach()]
    return [""] + list(dict.fromkeys(seed + codes))


def chon_thi_truong_multi(label, cur_code, key, queries=None, container=None):
    """Ô chọn nhiều quốc gia mục tiêu (để trống = Tất cả thị trường), tự động hiện các quốc gia mới có lượt hiển thị."""
    ui = container or st
    qg_stats = {c: {"impressions": imp, "clicks": clk} for c, imp, clk in tt.quoc_gia_tu_khoa(queries=queries, limit=60)}
    all_stats = {c: {"impressions": imp, "clicks": clk} for c, imp, clk in tt.danh_sach()}
    cur_list = tt.parse_codes(cur_code)
    seed = ["usa", "aus", "gbr", "can", "sgp", "vnm"] if CHE_DO_NN == "en" else ["vnm", "usa", "aus", "gbr", "can", "sgp"]
    opts = list(dict.fromkeys(seed + list(qg_stats) + list(all_stats) + cur_list))

    def _fmt_qg(c):
        st_ = qg_stats.get(c) or all_stats.get(c)
        if st_ and st_.get("impressions"):
            return f"{tt.ten(c)} ({st_['impressions']:,} hiển thị)"
        return tt.ten(c)

    picked = ui.multiselect(
        label, opts, default=[c for c in cur_list if c in opts], format_func=_fmt_qg, key=key,
        placeholder="Tất cả thị trường (chọn 1 hoặc nhiều quốc gia, VD: Mỹ + Úc)",
        help="Để trống = Tất cả thị trường (khuyên dùng cho bài blog mới hoặc trang traffic còn nhỏ vì Google Search Console API tự ẩn nhiều dòng khi lọc thêm chiều Quốc gia theo từng ngày). Chỉ nên chọn quốc gia cụ thể (VD: Mỹ + Úc) cho trang đa vùng hoặc trang có lượng hiển thị lớn.")
    return tt.join_codes(picked)


def chuan_url_tim(s):
    """Dán URL đầy đủ (https://ten-mien.com/bang-gia/?...) hoặc gõ một phần đường dẫn → chuỗi đường dẫn chuẩn để lọc/khớp."""
    s = (s or "").strip().strip('"<>')
    if not s:
        return ""
    if s.startswith(("http://", "https://")) or (ACTIVE_HOST and ACTIVE_HOST.lower() in s.lower()) or "localhost" in s.lower():
        u = urlparse(s if "://" in s else "https://" + s)
        return (u.path or "/").split("#")[0]
    return s.split("#")[0]


def chon_url_co_loc(label, paths, key, allow_empty=False, empty_label="— không đặt —", help=None, container=None, pref_key=None, nav_step=True):
    """Chọn 1 URL có hỗ trợ: lọc theo Loại trang + dán URL đầy đủ / gõ tìm nhanh + giữ nguyên URL đang chọn khi chuyển tab + nút ◀ / ▶."""
    ui = container or st
    clean_paths = [p for p in paths if p]
    c1, c2 = ui.columns([1.4, 2.2])
    nho_widget(f"{key}-loai", [])
    nho_widget(f"{key}-q", "")
    f_loai = luu_widget(f"{key}-loai", c1.multiselect("Loại trang", LOAI, key=f"{key}-loai", placeholder="Tất cả loại trang"))
    q_raw = luu_widget(f"{key}-q", c2.text_input("Dán URL đầy đủ hoặc gõ tìm nhanh", key=f"{key}-q",
                                                 placeholder=f"{ACTIVE_BASE}/... hoặc gõ từ khoá"))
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
        dat_chon_id(key, pasted_exact, pref_key)
    elif qp and len(matched) == 1 and st.session_state.get(f"{key}-last-q") != q_raw:
        dat_chon_id(key, matched[0], pref_key)
    st.session_state[f"{key}-last-q"] = q_raw
    lbl = f"{label} ({len(matched)} URL khớp)" if (f_loai or qp) else label
    return chon_id_co_nho(
        lbl, opts, key, pref_key=pref_key, container=ui, nav_step=nav_step, help=help,
        format_func=lambda x: empty_label if not x else f"{x}   ·   {loai_trang(x)}",
    )


def doi(cur_v, prev_v, nguoc=False, fmt_s="{:+,d}"):
    """Định dạng chênh lệch thống nhất cho mọi thẻ KPI: luôn có dấu +/- rõ ràng kèm giá trị kỳ trước `(từ X)`.
    VD: `+157 (từ 141)` hoặc `-1,863 (từ 10,303)` → phân biệt rạch ròi đâu là mức cộng/trừ, đâu là số gốc kỳ trước."""
    if cur_v is None or prev_v is None:
        return None
    try:
        cf, pf = float(cur_v), float(prev_v)
    except (TypeError, ValueError):
        return None
    is_int_like = (abs(cf - round(cf)) < 1e-6) and (abs(pf - round(pf)) < 1e-6)
    if is_int_like:
        ci, pi = int(round(cf)), int(round(pf))
        d = ci - pi
        if not d:
            return None
        return f"{d:+,d} (từ {pi:,})"
    d = cf - pf
    if abs(d) < 1e-6:
        return None
    return f"{d:+.1f} (từ {pf:,.1f})"


def chon_url_multi_co_loc(label, paths, key, default=None, placeholder="Gõ tên bài hoặc dán URL..."):
    """Chọn nhiều URL hỗ trợ: lọc nhanh theo Loại trang + ô tìm kiếm/dán URL (hỗ trợ dán cả URL đầy đủ https://...)."""
    clean_paths = [p for p in paths if p]
    c1, c2 = st.columns([1.4, 2.2])
    f_loai = c1.multiselect("Lọc loại trang", LOAI, key=f"{key}-loai", placeholder="Tất cả loại")
    q_raw = c2.text_input("Tìm kiếm hoặc dán URL", key=f"{key}-q",
                          placeholder="vd. san-pham, bang-gia hoặc dán https://...")
    qp = chuan_url_tim(q_raw)
    pasted_exact = tdu.chuan_path(q_raw) if (q_raw and ("/" in q_raw or q_raw.startswith("http"))) else ""

    matched = [p for p in clean_paths if (not f_loai or loai_trang(p) in f_loai)
               and (not qp or qp.lower() in p.lower() or p.lower() in qp.lower())]
    if pasted_exact and pasted_exact not in matched:
        matched = [pasted_exact] + matched

    # Đảm bảo các URL đã được chọn từ trước không bị mất khỏi options (giữ default cố định để Streamlit không dựng lại widget)
    init_def = list(default or [])
    cur_selected = st.session_state.get(key)
    if cur_selected is None:
        cur_selected = init_def
    all_opts = list(dict.fromkeys(list(cur_selected) + init_def + matched))

    # Tự động tick thêm vào danh sách chọn nếu người dùng dán đúng 1 URL đầy đủ
    if pasted_exact and pasted_exact in all_opts and st.session_state.get(f"{key}-last-q") != q_raw:
        if pasted_exact not in cur_selected:
            cur_selected = list(cur_selected) + [pasted_exact]
            st.session_state[key] = cur_selected
    st.session_state[f"{key}-last-q"] = q_raw

    lbl = f"{label} ({len(matched)} bài khớp)" if (f_loai or qp) else label
    return st.multiselect(
        lbl, all_opts, default=init_def, key=key,
        format_func=lambda p: f"{p} · {loai_trang(p)}",
        placeholder=placeholder,
    )


VT_HELP = "Vị trí trên Google: số càng nhỏ càng tốt (1 = đứng đầu). Số giảm = lên hạng (xanh), số tăng = tụt hạng (đỏ)."


def vt_metric(col, label, value, cur_v, prev_v, help=VT_HELP):
    """Thẻ Vị trí TB: vị trí giảm = LÊN hạng → ↑ xanh "lên 2.2 bậc (từ 13.0)"; tăng = tụt → ↓ đỏ."""
    kw = {}
    if cur_v and prev_v:
        d = round(prev_v - cur_v, 1)          # dương = lên hạng
        if d:
            kw = {"delta": f"{'lên' if d > 0 else 'tụt'} {abs(d):.1f} bậc (từ {prev_v:.1f})",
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


def trang_urls_multi(val):
    """Nếu một ô chứa 1 hoặc nhiều đường dẫn (cách nhau dấu phẩy, vd: '/blog/, /san-pham/') → trả về list[(nhan, url)]."""
    u1 = trang_url(val)
    if u1:
        return [(str(val).strip(), u1)]
    if not isinstance(val, str) or ("," not in val and ";" not in val):
        return []
    parts = [p.strip() for p in val.replace(";", ",").split(",") if p.strip()]
    if not parts:
        return []
    out = []
    for p in parts:
        up = trang_url(p)
        if not up:
            return []
        out.append((p, up))
    return out


pd.set_option("styler.render.max_elements", 200000)

COT_BANG_TK_URL_CT = [
    "Từ khoá", "Thứ tự URL", "URL trên Google", "Vị trí TB", "Lượt nhấp", "Lượt hiển thị", "Tỷ trọng hiển thị %"
]
COT_BANG_URL_KW_CT = [
    "URL", "Thứ tự từ khoá", "Từ khoá truy vấn (GSC)", "Vị trí TB", "Lượt nhấp", "Lượt hiển thị", "Tỷ trọng hiển thị %"
]
COT_BANG_TC_KW = [
    "Từ khoá", "Vị trí", "Kỳ trước", "Đạt", "Lượt nhấp", "Lượt hiển thị", "Trang đang xếp hạng (GSC)", "Trang đích"
]


def _cot_bang_nhom_url(hien_thi, has_prev, chi_so_map, include_gsc_kw=True, prefix_cols=None):
    """Danh sách tất cả cột của bảng Nhóm URL hoặc bảng URL trong Cụm chủ đề theo cấu hình chỉ số hiện tại."""
    cols = list(prefix_cols) if prefix_cols else ["URL", "Loại trang"]
    for code_m in (hien_thi or []):
        if code_m == "su_kien":
            cols.append(chi_so_map.get("su_kien", "Sự kiện chính"))
            if has_prev and include_gsc_kw:
                cols.append("Sự kiện kỳ trước")
        elif code_m.startswith("ev:"):
            cols.append(chi_so_map.get(code_m, code_m[3:]))
        elif code_m == "nguoi_bam":
            cols.append("Người bấm sự kiện")
        elif code_m == "clicks":
            cols.append("Lượt nhấp")
            if has_prev:
                cols.append("Nhấp kỳ trước")
        elif code_m == "impressions":
            cols.append("Lượt hiển thị")
        elif code_m == "ctr":
            cols.append("CTR %")
        elif code_m == "vi_tri":
            cols.append("Vị trí")
            if has_prev:
                cols.append("Kỳ trước")
        elif code_m == "dat":
            cols.append("Đạt")
        elif code_m == "thoi_gian_tb":
            cols.append("Thời gian TB")
        elif code_m == "phien":
            cols.append("Phiên (GA4)")
        elif code_m == "ty_le_tuong_tac":
            cols.append("Tương tác %")
    if include_gsc_kw:
        cols.extend(["Số từ khoá (GSC)", "Từ khoá chính (GSC)", "Các từ khoá truy vấn (GSC)"])
    return list(dict.fromkeys(cols))


def _norm_tbl_key(key):
    """Chuẩn hoá khoá bảng để lưu cấu hình cột hiển thị dùng chung cho các bảng chi tiết động."""
    k = str(key or "").strip()
    k = re.sub(r"^tk-multi-url-\d+$", "tk-multi-url", k)
    k = re.sub(r"^url-multi-kw-\d+$", "url-multi-kw", k)
    k = re.sub(r"^tc-urls-tbl-\d+$", "tc-urls-tbl", k)
    k = re.sub(r"^tc-kw-tbl-\d+$", "tc-kw-tbl", k)
    k = re.sub(r"^bc-dlg-iss-\d+-", "bc-dlg-iss-", k)
    k = re.sub(r"^bc-(nn|tang|giam|ch|ctr)-\d+$", r"bc-\1", k)
    k = re.sub(r"^img-/.*$", "img-page", k)
    return k


def get_saved_table_cols(key, all_cols):
    """Trả về danh sách cột hiển thị đã lưu của bảng `key` (mặc định hiện tất cả `all_cols`)."""
    all_cols = list(all_cols or [])
    if not all_cols:
        return []
    nk = _norm_tbl_key(key)
    cot_map = pref("cot_bang", {})
    if not isinstance(cot_map, dict):
        cot_map = {}
    entry = cot_map.get(nk)
    if not entry:
        m_tk = re.match(r"^tk-tbl-(\d+)$", str(key))
        if m_tk:
            bo_id = int(m_tk.group(1))
            bo_obj = next((b for b in tk.list_sets() if b["id"] == bo_id), None)
            if bo_obj and bo_obj.get("cot_hien_thi"):
                db_cols = tk.get_cot_hien_thi(bo_obj)
                res = [c for c in all_cols if c in db_cols]
                return res if res else all_cols
        m_url = re.match(r"^url-tbl-(\d+)$", str(key))
        if m_url:
            grp_id = int(m_url.group(1))
            grp_obj = next((g for g in tdu.list_groups() if g["id"] == grp_id), None)
            if grp_obj and grp_obj.get("cot_hien_thi"):
                res = tdu.get_cot_hien_thi_url(grp_obj, all_cols)
                return res if res else all_cols
        return all_cols
    if isinstance(entry, dict):
        saved_cols = entry.get("cols") or []
        known_cols = entry.get("known") or saved_cols
        res = [c for c in all_cols if c in saved_cols or c not in known_cols]
    elif isinstance(entry, list):
        res = [c for c in all_cols if c in entry]
    else:
        res = all_cols
    return res if res else all_cols


def set_saved_table_cols(key, picked_cols, all_cols=None):
    """Lưu danh sách cột hiển thị cho bảng `key` vào giao-dien.json (và đồng bộ DB nếu là bảng TK/URL)."""
    nk = _norm_tbl_key(key)
    cot_map = pref("cot_bang", {})
    if not isinstance(cot_map, dict):
        cot_map = {}
    else:
        cot_map = dict(cot_map)
    all_cols = list(all_cols or [])
    if picked_cols is None:
        cot_map.pop(nk, None)
    else:
        clean_picked = [c for c in picked_cols if c]
        if not clean_picked and all_cols:
            clean_picked = [all_cols[0]]
        if all_cols and len(clean_picked) >= len(all_cols) and set(clean_picked) >= set(all_cols):
            cot_map.pop(nk, None)
        else:
            old_entry = cot_map.get(nk)
            old_known = old_entry.get("known", []) if isinstance(old_entry, dict) else []
            merged_known = list(dict.fromkeys(list(old_known) + all_cols + clean_picked))
            cot_map[nk] = {"cols": clean_picked, "known": merged_known}
        picked_cols = clean_picked
    set_pref("cot_bang", cot_map)
    st.session_state[f"_col_ver_{nk}"] = st.session_state.get(f"_col_ver_{nk}", 0) + 1
    m_tk = re.match(r"^tk-tbl-(\d+)$", str(key))
    if m_tk:
        bo_id = int(m_tk.group(1))
        tk.set_cot_hien_thi(bo_id, tk.COT_BANG_TU_KHOA if picked_cols is None else picked_cols)
    m_url = re.match(r"^url-tbl-(\d+)$", str(key))
    if m_url:
        grp_id = int(m_url.group(1))
        tdu.set_cot_hien_thi_url(grp_id, [] if picked_cols is None else picked_cols, all_cols)


def _render_row_detail_card(rec, card_key, format_map=None):
    """Hiển thị khung 'Nội dung đầy đủ của dòng đang chọn' dạng lưới cặp Trường – Giá trị đồng bộ, dễ đọc."""
    with st.container(border=True, key=card_key):
        links = []
        for col, val in rec.items():
            for lbl_u, full_u in trang_urls_multi(val):
                links.append((col, lbl_u, full_u))
        if links:
            c1, c2 = st.columns([3.4, 1.1], vertical_alignment="center")
            c1.html('<div class="hdr-row-head"><span class="hdr-row-badge">Nội dung đầy đủ của dòng đang chọn</span></div>')
            c2.link_button("Mở trang ↗", links[0][2], width="stretch", help=links[0][2])
        else:
            st.html('<div class="hdr-row-head"><span class="hdr-row-badge">Nội dung đầy đủ của dòng đang chọn</span></div>')
        kv_rows_html = []
        for col, val in rec.items():
            if val is None or (isinstance(val, (float, pd.Timestamp)) and pd.isna(val)) or str(val).strip() == "":
                continue
            col_esc = html_escape(str(col))
            multi_u = trang_urls_multi(val)
            if multi_u:
                links_html = " <span class='hdr-muted'>·</span> ".join(
                    f'<a class="hdr-kv-link" href="{html_escape(full_u)}" target="_blank" rel="noopener">{html_escape(lbl_u)} ↗</a>'
                    for lbl_u, full_u in multi_u
                )
                kv_rows_html.append(
                    f'<div class="hdr-kv-row"><div class="hdr-kv-key">{col_esc}</div><div class="hdr-kv-val">{links_html}</div></div>'
                )
                continue
            disp_val = format_map[col](val) if (format_map and col in format_map) else (
                val.strftime("%d/%m/%Y %H:%M") if isinstance(val, pd.Timestamp) else val
            )
            val_esc = html_escape(str(disp_val)).replace("\n", "<br>")
            kv_rows_html.append(
                f'<div class="hdr-kv-row"><div class="hdr-kv-key">{col_esc}</div><div class="hdr-kv-val">{val_esc}</div></div>'
            )
        if kv_rows_html:
            st.html('<div class="hdr-kv-grid">' + "".join(kv_rows_html) + '</div>')


def show_table(df, key, height=None, column_config=None, empty="Không có dòng nào.", hint=True, return_selected=False, format_map=None, multi_select=False):
    """Bảng dữ liệu chuẩn toàn site:
    - Tự ẩn chữ 'None'/NaN kỹ thuật sang '–' sạch đẹp.
    - Nút 'Tuỳ chỉnh cột' gọn ngay góc trên bên phải bảng (có lưu tuỳ chọn cột hiển thị).
    - Hỗ trợ chọn 1 dòng (mặc định) hoặc nhiều dòng (`multi_select=True`)."""
    full_raw_df = df.data if hasattr(df, "data") and isinstance(df.data, pd.DataFrame) else df
    if full_raw_df is None or full_raw_df.empty:
        st.caption(empty)
        return [] if multi_select else None
    all_cols = list(full_raw_df.columns)
    allow_col_select = len(all_cols) >= 5
    vis_cols = get_saved_table_cols(key, all_cols) if allow_col_select else all_cols
    raw_df = full_raw_df[vis_cols].copy() if (allow_col_select and vis_cols != all_cols) else (
        full_raw_df.copy() if isinstance(full_raw_df, pd.DataFrame) else full_raw_df
    )
    col_cfg = {k: v for k, v in (column_config or {}).items() if k in raw_df.columns}
    fmt_map = {k: v for k, v in (format_map or {}).items() if k in raw_df.columns}

    # Làm sạch chuỗi "None"/"nan" ở cột văn bản và chuẩn hoá số float (không bao giờ hiện .000000 hay None)
    if isinstance(raw_df, pd.DataFrame):
        for col_name in raw_df.columns:
            if raw_df[col_name].dtype == object:
                raw_df[col_name] = raw_df[col_name].map(
                    lambda v: "–" if (v is None or (isinstance(v, float) and pd.isna(v)) or (isinstance(v, str) and v.strip() in ("None", "nan", "NaN"))) else v
                )
        has_na_any = len(raw_df) <= 1500 and bool(raw_df.isna().any().any())
        if fmt_map or has_na_any:
            for col_name in raw_df.columns:
                if col_name in fmt_map:
                    if col_name not in col_cfg:
                        col_cfg[col_name] = st.column_config.NumberColumn(alignment="left")
                elif pd.api.types.is_float_dtype(raw_df[col_name]) and col_name not in col_cfg:
                    non_na = raw_df[col_name].dropna()
                    is_whole = len(non_na) > 0 and bool((non_na % 1 == 0).all())
                    if is_whole:
                        fmt_map[col_name] = lambda v: "–" if v is None or pd.isna(v) else f"{int(round(v)):,}"
                    else:
                        fmt_map[col_name] = lambda v: "–" if v is None or pd.isna(v) else f"{v:,.1f}"

    kw = {
        "width": "stretch",
        "hide_index": True,
        "column_config": col_cfg or None,
        "on_select": "rerun",
        "selection_mode": "multi-row" if multi_select else ["single-row", "single-cell"],
        "key": f"tbl-{key}",
    }
    if height:
        kw["height"] = height
    elif len(raw_df) > 12:
        kw["height"] = min(40 + 35 * len(raw_df), 520)

    if isinstance(raw_df, pd.DataFrame):
        if fmt_map:
            disp_df = raw_df.style.format(fmt_map, na_rep="–")
        elif len(raw_df) <= 1500 and bool(raw_df.isna().any().any()):
            disp_df = raw_df.style.format(na_rep="–")
        else:
            disp_df = raw_df
    else:
        disp_df = raw_df

    ev = st.dataframe(disp_df, **kw)
    sel = getattr(ev, "selection", None)
    # bấm ô vuông đầu dòng (rows) hoặc bấm vào bất kỳ ô nào (cells) đều mở dòng đó
    rows = list(getattr(sel, "rows", None) or []) or [c[0] for c in (getattr(sel, "cells", None) or [])]
    valid_rows = [i for i in rows if 0 <= i < len(full_raw_df)]

    # Đặt thanh gợi ý + nút Tuỳ chỉnh cột (chỉ cho bảng >= 5 cột) ngay dưới đáy bảng để không bị thanh toolbar nổi góc trên của st.dataframe đè lên
    if allow_col_select:
        nk = _norm_tbl_key(key)
        ver = st.session_state.get(f"_col_ver_{nk}", 0)
        is_custom_cols = len(vis_cols) < len(all_cols)
        pop_lbl = f"Tuỳ chỉnh cột ({len(vis_cols)}/{len(all_cols)})" if is_custom_cols else "Tuỳ chỉnh cột"
        fc1, fc2 = st.columns([4.4, 1.4], vertical_alignment="center")
        cap_parts = []
        if hint and not valid_rows:
            cap_parts.append("Tích chọn một hoặc nhiều dòng để thao tác." if multi_select else "Bấm vào dòng để xem đủ nội dung.")
        if is_custom_cols:
            cap_parts.append(f"Đang hiện {len(vis_cols)}/{len(all_cols)} cột (đã lưu)")
        if cap_parts:
            fc1.caption(" · ".join(cap_parts))
        with fc2.popover(pop_lbl, width="stretch"):
            st.markdown("**Chọn các cột hiển thị trong bảng** (tự động nhớ cho những lần mở sau):")
            picked_ms = st.multiselect(
                "Các cột hiển thị",
                all_cols,
                default=[c for c in vis_cols if c in all_cols],
                key=f"tbl-cols-ms-{key}-{ver}",
            )
            if st.button("Lưu cột hiển thị", type="primary", width="stretch", key=f"tbl-cols-save-{key}"):
                final_cols = [c for c in all_cols if c in picked_ms] or [all_cols[0]]
                set_saved_table_cols(key, final_cols, all_cols)
                st.toast(f"Đã lưu hiển thị {len(final_cols)}/{len(all_cols)} cột cho bảng này")
                st.rerun()
            if is_custom_cols:
                if st.button("Hiện tất cả cột (mặc định)", width="stretch", key=f"tbl-cols-reset-{key}"):
                    set_saved_table_cols(key, None, all_cols)
                    st.toast("Đã khôi phục tất cả cột của bảng")
                    st.rerun()
    elif hint and not valid_rows:
        st.caption("Tích chọn một hoặc nhiều dòng để thao tác." if multi_select else "Bấm vào dòng để xem đủ nội dung.")

    if multi_select:
        recs = [full_raw_df.iloc[i] for i in valid_rows]
        if return_selected:
            return recs
        if len(recs) == 1:
            _render_row_detail_card(recs[0], f"card-row-{key}", format_map=format_map)
        return recs

    if valid_rows:
        rec = full_raw_df.iloc[valid_rows[0]]
        if return_selected:
            return rec
        _render_row_detail_card(rec, f"card-row-{key}", format_map=format_map)
        return rec
    return None


def show_issues(issues, key, default_levels=("loi", "canh_bao"), enable_status=True):
    if not issues:
        st.success("Không có vấn đề nào.")
        return

    da_an = []
    if enable_status:
        # Đếm trước số mục đã bỏ qua / đã xử lý để hiện trên công tắc
        _, _pre_an, _ = ttv.loc_viec(issues, nguon=key, an_da_xu_ly=True)
        an_key = f"iss-hide-{key}"
        c_lv, c_hide = st.columns([4.2, 1.8], vertical_alignment="bottom")
        an_da_xong = c_hide.toggle(
            f"Ẩn đã bỏ qua / đã xong ({len(_pre_an)})",
            value=True,
            key=an_key,
        )
        view_issues, da_an, _ = ttv.loc_viec(issues, nguon=key, an_da_xu_ly=an_da_xong)
    else:
        c_lv = st
        view_issues = list(issues)

    cnt = Counter(i["muc_do"] for i in view_issues)
    levels = c_lv.pills("Mức độ", list(MUC_DO_TEN), wrap=True, selection_mode="multi", default=list(default_levels),
                        format_func=lambda k: f"{MUC_DO_TEN[k]} ({cnt.get(k, 0)})", key=f"lv-{key}") or []
    groups = sorted({i["nhom"] for i in view_issues})
    if DA_NGON_NGU:
        c2, c3, c4, c5 = st.columns([2, 2, 1.4, 2.4])
        pick = c2.multiselect("Nhóm", groups, key=f"gr-{key}", placeholder="Tất cả nhóm")
        loai = c3.multiselect("Loại trang", LOAI, key=f"lt-{key}", placeholder="Tất cả loại")
        lang = c4.pills("Ngôn ngữ", ["VI", "EN"], wrap=True, selection_mode="multi", key=f"ng-{key}") or []
        q = c5.text_input("Tìm theo URL / nội dung", key=f"q-{key}", placeholder="Dán URL đầy đủ hoặc gõ từ khoá")
    else:
        c2, c3, c5 = st.columns([2, 2, 2.8])
        pick = c2.multiselect("Nhóm", groups, key=f"gr-{key}", placeholder="Tất cả nhóm")
        loai = c3.multiselect("Loại trang", LOAI, key=f"lt-{key}", placeholder="Tất cả loại")
        lang = []
        q = c5.text_input("Tìm theo URL / nội dung", key=f"q-{key}", placeholder="Dán URL đầy đủ hoặc gõ từ khoá")
    qp = chuan_url_tim(q)
    rows = [i for i in view_issues if i["muc_do"] in levels and (not pick or i["nhom"] in pick)
            and (not loai or loai_trang(i["url"]) in loai)
            and (not lang or ngon_ngu(i["url"]).upper() in lang)
            and (not qp or qp.lower() in (i["url"] + i["mo_ta"] + i["chi_tiet"]).lower())]

    if not rows:
        if enable_status and da_an and not view_issues:
            st.success(f"Tất cả {len(da_an)} mục đều đã được đánh dấu xử lý hoặc bỏ qua.")
        else:
            st.success(f"Không có mục nào ở mức độ / nhóm đã chọn (tổng {len(view_issues)} mục đang mở – bấm thêm mức độ ở trên để xem).")
    else:
        st.caption(f"Đang hiện {len(rows)} / {len(view_issues)} mục" + (f" · đã ẩn {len(da_an)} mục bỏ qua/xong" if da_an else ""))
        df_iss = issues_table(rows)
        if enable_status:
            has_st = any((r.get("_trang_thai") or "chua_xu_ly") != "chua_xu_ly" for r in rows)
            has_ld = any(bool(r.get("_ly_do")) for r in rows)
            if has_st:
                df_iss.insert(
                    1,
                    "Trạng thái",
                    [
                        ttv.TRANG_THAI.get(r.get("_trang_thai", "chua_xu_ly"), "")
                        if (r.get("_trang_thai") or "chua_xu_ly") != "chua_xu_ly" else ""
                        for r in rows
                    ],
                )
            if has_ld:
                df_iss.insert(
                    2 if has_st else 1,
                    "Ghi chú / Lý do",
                    [r.get("_ly_do") or "" for r in rows],
                )
        sel_recs = show_table(
            df_iss,
            f"iss-{key}",
            column_config={"Chi tiết": st.column_config.TextColumn(width="large")},
            return_selected=True,
            multi_select=enable_status,
        )
        if not enable_status:
            sel_recs = []
        elif not isinstance(sel_recs, list):
            sel_recs = [sel_recs] if sel_recs is not None else []

        if enable_status:
            def _match_row_idx(rec_obj):
                su = str(rec_obj.get("URL") if "URL" in rec_obj else (rec_obj.get("Trang") or "")).strip()
                sm = str(rec_obj.get("Vấn đề") or "").strip()
                for idx, r in enumerate(rows):
                    if str(r.get("url") or "").strip() == su and str(r.get("mo_ta") or "").strip() == sm:
                        return idx
                if su:
                    for idx, r in enumerate(rows):
                        if str(r.get("url") or "").strip() == su:
                            return idx
                return None

            sel_indices = []
            for sr in sel_recs:
                mi = _match_row_idx(sr)
                if mi is not None and mi not in sel_indices:
                    sel_indices.append(mi)

            has_sel = bool(sel_indices)
            exp_lbl = (
                f"Đánh dấu trạng thái / Bỏ qua có lý do (đang chọn {len(sel_indices)} mục trên bảng)"
                if len(sel_indices) > 1
                else "Đánh dấu trạng thái / Bỏ qua có lý do"
            )
            with st.expander(exp_lbl, expanded=has_sel):
                st_opts = ["bo_qua", "dang_xu_ly", "da_xong", "chua_xu_ly"]
                if len(sel_indices) > 1:
                    preview_urls = ", ".join((rows[i].get("url") or "(chung)") for i in sel_indices[:6])
                    if len(sel_indices) > 6:
                        preview_urls += f" … (+{len(sel_indices) - 6} mục)"
                    st.caption(f"Áp dụng hàng loạt cho **{len(sel_indices)} mục đã tích trên bảng**: {preview_urls}")
                    target_items = [rows[i] for i in sel_indices]
                    w_sfx = f"bulk-{len(sel_indices)}"
                    st_def = 0
                    cur_ld = ""
                else:
                    opts_idx = list(range(len(rows)))
                    def _fmt_viec(idx):
                        r = rows[idx]
                        u = r.get("url") or "(chung)"
                        mt = (r.get("mo_ta") or "")[:72]
                        tt_cur = r.get("_trang_thai") or "chua_xu_ly"
                        tag = f" [{ttv.TRANG_THAI[tt_cur]}]" if tt_cur != "chua_xu_ly" else ""
                        return f"{MUC_ICON.get(r.get('muc_do', 'thong_tin'), '')} {u} — {mt}{tag}"

                    pick_key = f"ttv-pick-{key}"
                    last_sel_key = f"ttv-last-sel-{key}"
                    if len(sel_indices) == 1:
                        mi0 = sel_indices[0]
                        sel_sig = rows[mi0]["_ma_viec"]
                        if st.session_state.get(last_sel_key) != sel_sig:
                            st.session_state[pick_key] = mi0
                            st.session_state[last_sel_key] = sel_sig
                    else:
                        st.session_state.pop(last_sel_key, None)

                    if pick_key in st.session_state and st.session_state[pick_key] not in opts_idx:
                        st.session_state[pick_key] = 0

                    pick_idx = st.selectbox(
                        "Chọn mục cần đánh dấu (hoặc tích chọn 1 hay nhiều dòng trực tiếp trên bảng)",
                        opts_idx,
                        format_func=_fmt_viec,
                        key=pick_key,
                    )
                    cur_item = rows[pick_idx]
                    target_items = [cur_item]
                    w_sfx = cur_item["_ma_viec"]
                    cur_tt = cur_item.get("_trang_thai") or "chua_xu_ly"
                    cur_ld = cur_item.get("_ly_do") or ""
                    st_def = st_opts.index(cur_tt) if cur_tt in st_opts else 0

                f1, f2, f3 = st.columns([1.8, 3.2, 1.3], vertical_alignment="bottom")
                new_tt = f1.selectbox(
                    "Trạng thái",
                    st_opts,
                    index=st_def,
                    format_func=ttv.TRANG_THAI.get,
                    key=f"ttv-st-{key}-{w_sfx}",
                )
                new_ld = f2.text_input(
                    "Lý do / Ghi chú",
                    value=cur_ld,
                    placeholder="VD: Chủ động giữ nguyên · Đã giao content · Chờ đợt cập nhật sau",
                    key=f"ttv-ld-{key}-{w_sfx}",
                )
                btn_lbl = f"Lưu ({len(target_items)} mục)" if len(target_items) > 1 else "Lưu trạng thái"
                if f3.button(btn_lbl, type="primary", width="stretch", key=f"ttv-sv-{key}"):
                    for it_save in target_items:
                        ttv.luu_trang_thai(
                            ma_viec=it_save["_ma_viec"],
                            trang_thai=new_tt,
                            ly_do=new_ld,
                            nguon=key,
                            ma=it_save.get("ma") or "",
                            url=it_save.get("url") or "",
                            mo_ta=it_save.get("mo_ta") or "",
                        )
                    st.toast(f"Đã lưu trạng thái '{ttv.TRANG_THAI[new_tt]}' cho {len(target_items)} mục.")
                    st.rerun()

    if enable_status and da_an:
        with st.expander(f"Đã bỏ qua / Đã xử lý ({len(da_an)} mục)", expanded=False):
            df_an = pd.DataFrame([
                {
                    "Trạng thái": ttv.TRANG_THAI.get(r.get("_trang_thai", ""), ""),
                    "Lý do / Ghi chú": r.get("_ly_do") or "–",
                    "Trang": r.get("url") or "",
                    "Vấn đề": r.get("mo_ta") or "",
                    "Cập nhật": fmt_time(r.get("_cap_nhat_tt") or ""),
                }
                for r in da_an
            ])
            rs_recs = show_table(df_an, f"iss-an-{key}", hint=True, return_selected=True, multi_select=True) or []
            rs_indices = []
            for rr in rs_recs:
                ru = str(rr.get("Trang") or "").strip()
                rm = str(rr.get("Vấn đề") or "").strip()
                for idx, r in enumerate(da_an):
                    if str(r.get("url") or "").strip() == ru and str(r.get("mo_ta") or "").strip() == rm and idx not in rs_indices:
                        rs_indices.append(idx)
                        break

            if rs_indices:
                if st.button(f"Khôi phục {len(rs_indices)} mục đã chọn về Việc cần làm", type="primary", key=f"ttv-rs-bulk-{key}"):
                    for idx in rs_indices:
                        ttv.xoa_trang_thai(da_an[idx]["_ma_viec"])
                    st.toast(f"Đã khôi phục {len(rs_indices)} mục về danh sách Việc cần làm.")
                    st.rerun()
            else:
                c_rs1, c_rs2 = st.columns([3.8, 1.2], vertical_alignment="bottom")
                rs_idx = c_rs1.selectbox(
                    "Chọn mục muốn khôi phục (hoặc tích chọn nhiều dòng trên bảng)",
                    list(range(len(da_an))),
                    format_func=lambda idx: f"{ttv.TRANG_THAI.get(da_an[idx].get('_trang_thai', ''), '')} · {da_an[idx].get('url') or '(chung)'} — {(da_an[idx].get('mo_ta') or '')[:65]}",
                    key=f"ttv-rs-pick-{key}",
                )
                if c_rs2.button("Khôi phục", width="stretch", key=f"ttv-rs-btn-{key}"):
                    ttv.xoa_trang_thai(da_an[rs_idx]["_ma_viec"])
                    st.toast("Đã khôi phục mục về danh sách Việc cần làm.")
                    st.rerun()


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
    _meta_rows = [
        (f"Title ({len(rec.get('title') or '')} ký tự)", html_escape(rec.get("title") or "—")),
        (f"Meta description ({len(rec.get('meta_description') or '')} ký tự)", html_escape(rec.get("meta_description") or "(trống)")),
        ("H1 · Số H2", f"{html_escape(' | '.join(rec.get('h1') or []) or '(không có)')}  <span class='hdr-muted'>·  Số H2: {rec.get('h2_count', 0)}</span>"),
        ("Canonical", html_escape(rec.get("canonical") or "(không có)")),
    ]
    if rec.get("hreflang"):
        _hl_txt = " · ".join(f"<code>{html_escape(k)}</code> {html_escape(urlparse(v).path)}" for k, v in sorted(rec["hreflang"].items()))
        _meta_rows.append(("Hreflang", _hl_txt))
    _meta_rows.append(("Schema JSON-LD", html_escape(", ".join(rec.get("schema_types", [])) or "(không có)")))
    _meta_rows.append(("og:image", html_escape(rec.get("og_image") or "(không có)")))
    with st.container(border=True, key=f"card-pmeta-{rec['path']}"):
        st.html(
            '<div class="hdr-kv-grid" style="border-top:none;margin-top:0">'
            + "".join(f'<div class="hdr-kv-row"><div class="hdr-kv-key">{k_}</div><div class="hdr-kv-val">{v_}</div></div>' for k_, v_ in _meta_rows)
            + '</div>'
        )
    with st.expander(f"Ảnh trên trang ({len(rec['images'])})"):
        show_table(pd.DataFrame([{
            "Ảnh": urlparse(i["src"]).path,
            "Alt": i["alt"] if i["co_alt"] else "Thiếu Alt",
            "Width / Height": ("Có" if i["co_kich_thuoc"] else "Thiếu") if "co_kich_thuoc" in i else "–",
            "Loading": i.get("loading") or "mặc định",
            "Vị trí": "Nội dung" if i.get("trong_main") else ("Ngoài nội dung" if "trong_main" in i else "–"),
        } for i in rec["images"]]), f"img-{rec['path']}", empty="Trang không có ảnh.")
    with st.expander(f"Link nội bộ ({len(rec['internal_links'])}) · link ra ngoài ({len(rec['external_links'])})"):
        st.write("\n".join(f"- {urlparse(u).path}" for u in rec["internal_links"]))
        st.write("\n".join(f"- {u}" for u in rec["external_links"]))


# ============================================================== Menu + báo cáo nhanh vấn đề
# Menu gộp còn 11 mục (đợt giao diện A, người dùng duyệt 09/11). 5 mục cũ cùng xem MỘT bản quét → tab trong "🧩 Website"
# (WEB_TABS: tên tab → tên mục cũ; phần vẽ từng trang vẫn dùng tên mục cũ trong chuỗi elif bên dưới).
NAV = [("", ["Tổng quan", "Báo cáo"]),
       ("Website", ["Website", "Liên kết nội bộ", "Tốc độ - Core Web Vitals"]),
       ("Google", ["Search Console & GA4", "Từ khoá", "Theo dõi URL"]),
       ("Từng trang", ["Hồ sơ trang"]),
       ("", ["Quét & lịch sử", "Cài đặt"])]
NAV_ITEMS = [x for _, g in NAV for x in g]
WEB_TABS = {"Vấn đề": "Vấn đề", "Danh sách URL": "Danh sách URL", "Chi tiết kỹ thuật": "Kết quả chi tiết",
            "So sánh 2 lần quét": "So sánh 2 lần quét", "VI ↔ EN": "VI ↔ EN"}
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


CLEAN_PAGE_NAMES = {
    "🏠 Tổng quan": "Tổng quan", "📑 Báo cáo": "Báo cáo", "🧩 Website": "Website",
    "🕸 Liên kết nội bộ": "Liên kết nội bộ", "⚡ Tốc độ (CWV)": "Tốc độ - Core Web Vitals",
    "Tốc độ (CWV)": "Tốc độ - Core Web Vitals",
    "📈 Search Console & GA4": "Search Console & GA4", "🎯 Từ khoá": "Từ khoá",
    "🔗 Theo dõi URL": "Theo dõi URL", "🔎 Hồ sơ trang": "Hồ sơ trang",
    "🔍 Quét & lịch sử": "Quét & lịch sử", "⚙️ Cài đặt": "Cài đặt",
    "🧩 Vấn đề": "Vấn đề", "📄 Danh sách URL": "Danh sách URL",
    "📋 Kết quả chi tiết": "Kết quả chi tiết", "🔄 So sánh 2 lần quét": "So sánh 2 lần quét",
    "🌐 VI ↔ EN": "VI ↔ EN",
}


def goto(page_name, **state):
    """Chuyển mục (dùng làm on_click – chạy trước khi vẽ lại nên được phép đổi giá trị menu).
    Tên mục cũ đã gộp vào Website (Vấn đề, Danh sách URL…) → mở mục Website đúng tab."""
    page_name = CLEAN_PAGE_NAMES.get(page_name, page_name)
    if page_name in WEB_MUC:
        st.session_state["web-tab__chuyen"] = WEB_MUC[page_name]
        page_name = "Website"
    st.session_state["nav"] = page_name
    st.session_state["_cuon_toi"] = "dau"        # mở mục mới từ đầu trang (trừ khi state hẹn neo khác)
    for k, v in state.items():
        st.session_state[k] = v


@_cache_theo_du_an
def run_counts(run_id):
    """Số vấn đề của một lần quét theo cùng cách tính với Tổng quan (bỏ thiếu bản EN / vấn đề đã chấp nhận)."""
    r = store.get_run(run_id)
    return vd.dem_muc(vd.loc(r["issues"])) if r else {"loi": 0, "canh_bao": 0, "thong_tin": 0}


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
    labels_key = f"{key}__labels"
    labels_tup = tuple(labels)
    labels_changed = st.session_state.get(labels_key) != labels_tup
    jump = tim(st.session_state.pop(f"{key}__chuyen", None))   # goto(..., **{"<key>__chuyen": "GA4"})
    if jump:
        st.session_state[init_key] = jump
        st.session_state[key] = jump
    elif labels_changed or st.session_state.get(init_key) not in labels:
        # Lần đầu trong phiên, hoặc danh sách nhãn tab đổi (vd. đổi khung thời gian làm số đếm trên tab khác đổi):
        # Streamlit sẽ dựng lại st.tabs theo `default`, nên phải đồng bộ `default` về ĐÚNG tab đang mở.
        active = (tim(st.session_state.get(key)) or tim(st.session_state.get(init_key))
                  or tim(pref(pref_key) if pref_key else None) or labels[0])
        st.session_state[init_key] = active
        st.session_state[key] = active
    st.session_state[labels_key] = labels_tup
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




@st.dialog("Báo cáo nhanh", width="large")
def issue_dialog(t, nguon="", run_id=None):
    st.markdown(f"### {MUC_ICON[t['muc_do']]} {md_escape(t['ten'])}")
    st.caption(f"{vd.NHOM_ICON.get(t['nhom'], '')} {t['nhom']} › {t['nhom_con']} · {MUC_DO_TEN[t['muc_do']]}"
               + (f" · {nguon}" if nguon else ""))
    m = st.columns(3)
    m[0].metric("URL bị ảnh hưởng", t["so_url"], delta=doi(t["so_url"], t["truoc"]) if t["truoc"] is not None else None,
                delta_color="inverse", help="Mũi tên = tăng / giảm so với lần quét trước")
    m[1].metric("Mới so với lần trước", len(t["moi"]) if t["truoc"] is not None else "–")
    m[2].metric("Đã hết", len(t["het"]) if t["truoc"] is not None else "–")
    if t["vi_sao"]:
        st.markdown(f"**Là gì – vì sao quan trọng:** {t['vi_sao']}")
    if t["cach_sua"]:
        st.markdown(f"**Cách sửa:** {t['cach_sua']}")
    if t["items"]:
        df = pd.DataFrame([{"URL": i["url"], "Mới": "🔵 Mới" if i["url"] in t["moi"] else "",
                            "Mức độ": MUC_DO_TEN[i["muc_do"]], "Mô tả": i["mo_ta"], "Chi tiết": i.get("chi_tiet", "")}
                           for i in sorted(t["items"], key=lambda x: (x["url"] not in t["moi"], x["url"]))])
        show_table(df, f"dlg-{t['loai']}")

        # ---- Kiểm tra lại đúng vấn đề này (cập nhật tại chỗ, không tạo bản quét mới)
        is_cwv_issue = str(t.get("loai") or "").startswith("cwv-")
        dlg_run = cached_run(run_id) if (run_id and not is_cwv_issue) else None
        pick_recheck_urls = None
        extra_recheck_urls = None
        plan_rc = None
        if dlg_run:
            plan_rc = ke_hoach_kiem_tra_van_de(dlg_run, t["loai"])
            all_iss_urls = sorted({i["url"] for i in t["items"] if i.get("url")})
            if plan_rc["can_nguon_link"]:
                raw_extra = st.text_input(
                    "URL trang bạn vừa thêm link tới trang này (cách nhau dấu phẩy · bỏ trống = quét trang chủ /)",
                    key=f"dlg-rc-src-{t['loai']}",
                    placeholder="/blog/, /san-pham/...",
                )
                extra_recheck_urls = [x.strip() for x in (raw_extra or "").split(",") if x.strip()]
                plan_rc = ke_hoach_kiem_tra_van_de(dlg_run, t["loai"], extra_urls=extra_recheck_urls)
            elif len(all_iss_urls) > 1 and plan_rc["page_urls"]:
                with st.expander(f"Tuỳ chọn phạm vi kiểm tra lại (mặc định kiểm tra tất cả {len(all_iss_urls)} URL)"):
                    sel_u = st.multiselect(
                        "Chỉ kiểm tra lại các URL vừa sửa (bỏ trống = kiểm tra tất cả)",
                        all_iss_urls,
                        key=f"dlg-rc-u-{t['loai']}",
                    )
                    if sel_u:
                        pick_recheck_urls = sel_u
                        plan_rc = ke_hoach_kiem_tra_van_de(dlg_run, t["loai"], urls=pick_recheck_urls)

        buf = io.BytesIO()
        df.to_excel(buf, index=False)
        a_col1, a_col2 = st.columns([1.8, 1.2])
        if is_cwv_issue:
            cwv_paths = sorted({i["url"] for i in t["items"] if i.get("url")})
            if a_col1.button(f"Đo lại tốc độ CWV ({len(cwv_paths)} trang)", type="primary", width="stretch",
                             key=f"dlg-rc-cwv-{t['loai']}"):
                do_cwv(site, pages=cwv_paths)
        elif dlg_run and plan_rc:
            run_bg = len(plan_rc["page_urls"]) > 15
            btn_rc_lbl = (
                f"Kiểm tra lại vấn đề này ({len(plan_rc['page_urls'])} trang · chạy ngầm)"
                if run_bg
                else "Kiểm tra lại vấn đề này"
            )
            if a_col1.button(btn_rc_lbl, type="primary", width="stretch", key=f"dlg-rc-{t['loai']}",
                             help=f"Chỉ {plan_rc['mo_ta']}. Cập nhật trực tiếp vào bản quét #{run_id}, không tạo bản ghi mới."):
                if run_bg:
                    chay_tac_vu_nen(
                        "quet_van_de",
                        f"Kiểm tra lại: {t['ten']} (#{run_id})",
                        {
                            "run_id": run_id,
                            "loai_van_de": t["loai"],
                            "ten_van_de": t["ten"],
                            "urls": pick_recheck_urls,
                            "extra_urls": extra_recheck_urls,
                        },
                    )
                else:
                    bar_rc = st.progress(0.0, text=f"Đang {plan_rc['mo_ta']}…")

                    def _rc_prog(done, total, msg):
                        bar_rc.progress(min(done / max(total, 1), 1.0), text=msg)

                    try:
                        res_rc = kiem_tra_lai_van_de(
                            run_id,
                            t["loai"],
                            urls=pick_recheck_urls,
                            extra_urls=extra_recheck_urls,
                            progress=_rc_prog,
                        )
                    except BusyError as e:
                        bar_rc.empty()
                        st.warning(str(e))
                        st.stop()
                    except Exception as e:
                        bar_rc.empty()
                        st.error(f"Không kiểm tra lại được: {e}")
                        st.stop()
                    bar_rc.empty()
                    cached_run.clear()
                    run_counts.clear()
                    cached_decay.clear()
                    cached_phan_tich_cum.clear()
                    n_het = len(res_rc["da_het"])
                    n_con = res_rc["sau"]
                    if n_con == 0:
                        st.toast(f"Đã hết hoàn toàn '{t['ten']}' trên bản #{run_id} (trước {res_rc['truoc']} → 0 URL).")
                    else:
                        st.toast(f"Đã kiểm tra lại '{t['ten']}' trên bản #{run_id}: Hết {n_het} · Còn {n_con} URL.")
                    st.rerun()
        a_col2.download_button("Tải danh sách (Excel)", buf.getvalue(), f"van-de-{t['loai'].split(':')[0]}.xlsx",
                               width="stretch", key=f"dlg-x-{t['loai']}")
        if dlg_run and plan_rc:
            st.caption(f"Phạm vi kiểm tra lại: **{plan_rc['mo_ta']}** · Cập nhật tại chỗ vào bản quét `#{run_id}` (không tạo bản quét mới).")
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


def render_types(types, key, nguon="", groups=None, run_id=None):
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
            st.html(f'<div class="hdr-group"><b>{nhom}</b>'
                    + "".join(f'<span class="hdr-chip">{MUC_ICON[k]} {cnt[k]} loại</span>' for k in MUC_ICON if cnt.get(k))
                    + f'<div class="hdr-group-desc">{vd.NHOM_MO_TA[nhom]}</div></div>')
            subs = list(dict.fromkeys(t["nhom_con"] for t in ts))
            for sub in subs:
                st.html(f'<div class="hdr-sub">{sub}</div>')
                for t in [x for x in ts if x["nhom_con"] == sub]:
                    c = st.columns([7.2, 1.3, 1.5], vertical_alignment="center")
                    lab = (f"{MUC_ICON[t['muc_do']]} {t['ten']}" if t["so_url"] else f"✅ {t['ten']} – đã hết")
                    if c[0].button(lab, key=f"bt-{key}-{t['loai']}", type="tertiary"):
                        issue_dialog(t, nguon, run_id=run_id)
                    c[1].html(f'<div class="hdr-num">{t["so_url"]} <small>URL</small></div>')
                    c[2].html(f'<div class="hdr-delta">{delta_html(t)}</div>')
    if not shown_any:
        st.success("Không có vấn đề nào ở mức độ / nhóm đã chọn.")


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


def render_nhat_ky_seo_expander(key_prefix, url="", site_code="live", cur_range=None, last_date=None):
    """Khung thu gọn cho Nhật ký tối ưu SEO (Tự động + Thủ công) & Đánh giá Trước/Sau."""
    mocs = cached_mocs(url=url, site_code=site_code)
    n_manual = sum(1 for x in mocs if x["nguon"] == "thu_cong")
    n_auto = sum(1 for x in mocs if x["nguon"] == "tu_dong")
    lbl = f"Nhật ký tối ưu SEO ({len(mocs)} mốc: {n_auto} tự động · {n_manual} ghi chú)"
    anns_for_chart = []
    with st.expander(lbl, expanded=False, key=f"exp-{key_prefix}-nk"):
        huong_dan(
            "Kết hợp **2 nguồn ghi nhận tối ưu**:\n"
            "- **Tự động phát hiện (từ các bản quét website)**: Tự động ghi lại ngày trang có thay đổi Title, Meta description, "
            "H1, số từ nội dung, Schema hoặc Canonical giữa các lần quét.\n"
            "- **Ghi chú thủ công**: Bạn tự ghi lại các việc tối ưu khác (đi backlink, sửa mở bài, tối ưu CTA, cập nhật bài viết…).\n\n"
            "**Đánh giá hiệu quả Trước vs Sau**: Tự động so sánh Lượt nhấp, Hiển thị, Vị trí TB và Sự kiện chính (GA4) trong "
            "**14 ngày trước mốc tối ưu** so với **14 ngày sau mốc tối ưu** (hoặc số ngày hiện có)."
        )
        c_left, c_right = st.columns([2.2, 2.8], vertical_alignment="center")
        show_on_chart = c_left.toggle("Hiển thị vạch mốc tối ưu trên biểu đồ thời gian", value=True, key=f"{key_prefix}-nk-chart")
        so_ngay_ss = c_right.segmented_control("Chu kỳ đánh giá Trước / Sau", [7, 14, 28],
                                               format_func=lambda d: f"{d} ngày",
                                               default=14, key=f"{key_prefix}-nk-days") or 14
        if show_on_chart:
            anns_for_chart = mocs

        with st.popover("Thêm ghi chú tối ưu"):
            st.markdown("**Ghi nhận việc tối ưu đã thực hiện**")
            f1, f2 = st.columns(2)
            in_ngay = f1.date_input("Ngày thực hiện", value=last_date or datetime.now().date(), format="DD/MM/YYYY", key=f"{key_prefix}-nk-date")
            in_hm = f2.selectbox("Hạng mục tối ưu", nk.HANG_MUC, key=f"{key_prefix}-nk-hm")
            in_url = st.text_input("URL áp dụng (để trống = toàn site)", value=url or "", key=f"{key_prefix}-nk-url",
                                   placeholder="/bang-gia/ hoặc https://...")
            in_tk = st.text_input("Từ khoá mục tiêu liên quan (tuỳ chọn)", key=f"{key_prefix}-nk-tk",
                                  placeholder="vd. phần mềm quản lý bán hàng")
            in_mota = st.text_input("Việc đã làm *", key=f"{key_prefix}-nk-mota",
                                    placeholder="vd. Viết lại meta description + thêm 3 link nội bộ từ bài blog")
            in_gc = st.text_area("Ghi chú chi tiết (tuỳ chọn)", height=68, key=f"{key_prefix}-nk-gc")
            if st.button("Lưu vào Nhật ký tối ưu", type="primary", disabled=not in_mota.strip(), key=f"{key_prefix}-nk-save"):
                nk.them(in_ngay, in_mota, url=in_url, tu_khoa=in_tk, hang_muc=in_hm, ghi_chu=in_gc)
                cached_mocs.clear()
                cached_danh_gia_truoc_sau.clear()
                st.toast("Đã lưu mốc tối ưu SEO")
                st.rerun()

        if not mocs:
            st.caption("Chưa có mốc thay đổi tự động hay ghi chú tối ưu nào.")
        else:
            rows_nk = []
            ld_str = str(last_date) if last_date else ""
            for m_ in mocs[:50]:
                ev = cached_danh_gia_truoc_sau(m_["ngay"], url=m_.get("url") or url or "", so_ngay=so_ngay_ss, last_date_str=ld_str)
                if not ev or ev["trang_thai"] == "chua_co_sau":
                    kq_nhap = "Chờ số liệu sau tối ưu"
                    kq_ht = "–"
                    kq_vt = "–"
                    kq_sk = "–"
                else:
                    t_c, s_c = ev["truoc"]["clicks"], ev["sau"]["clicks"]
                    t_i, s_i = ev["truoc"]["impressions"], ev["sau"]["impressions"]
                    t_p, s_p = ev["truoc"]["position"], ev["sau"]["position"]
                    t_k, s_k = ev["truoc"]["su_kien"], ev["sau"]["su_kien"]
                    d_c = ev["chenh_clicks"]
                    d_i = ev["chenh_impressions"]
                    kq_nhap = f"{t_c} → {s_c} ({d_c:+d})" + (f" [{ev['so_ngay']}d]" if ev["trang_thai"] != "du" else "")
                    kq_ht = f"{t_i:,} → {s_i:,} ({d_i:+,d})"
                    kq_vt = f"{t_p:.1f} → {s_p:.1f}" if (t_p and s_p) else "–"
                    kq_sk = f"{t_k} → {s_k} ({ev['chenh_su_kien']:+d})"
                rows_nk.append({
                    "Ngày": f"{m_['ngay'][8:10]}/{m_['ngay'][5:7]}/{m_['ngay'][:4]}",
                    "Nguồn": m_["nguon_nhan"],
                    "URL": m_.get("url") or "Toàn site",
                    "Hạng mục": m_.get("hang_muc") or "",
                    "Nội dung tối ưu": m_.get("mo_ta") or "",
                    f"Nhấp ({so_ngay_ss}d Trước → Sau)": kq_nhap,
                    "Hiển thị (Trước → Sau)": kq_ht,
                    "Vị trí TB": kq_vt,
                    "Sự kiện CTA": kq_sk,
                    "Chi tiết": m_.get("ghi_chu") or "",
                })
            show_table(pd.DataFrame(rows_nk), f"{key_prefix}-nk-tbl")
            manual_items = [x for x in mocs if x["nguon"] == "thu_cong"]
            if manual_items:
                with st.popover("Xoá ghi chú thủ công"):
                    del_id = st.selectbox(
                        "Chọn ghi chú muốn xoá",
                        [x["id"] for x in manual_items],
                        format_func=lambda i: next(f"{x['ngay']} · {x.get('url') or 'Toàn site'} · {x['mo_ta']}" for x in manual_items if x["id"] == i),
                        key=f"{key_prefix}-nk-del-sel",
                    )
                    if st.button("Xoá ghi chú này", key=f"{key_prefix}-nk-del-btn"):
                        nk.xoa(del_id)
                        cached_mocs.clear()
                        cached_danh_gia_truoc_sau.clear()
                        st.rerun()
    return anns_for_chart


def thanh_xuat_nhanh_trang(ma_phan: str, key_prefix: str, cur_range=None, prev_range=None):
    """Khung nhỏ gọn ở các trang cho phép xuất nhanh HTML / PDF / Excel hoặc thêm vào báo cáo ghép."""
    gio = st.session_state.get("gio_ghep_bc")
    if not isinstance(gio, list):
        gio = list(pref("gio_ghep_bc", xbc.MAC_DINH_GHEP) or xbc.MAC_DINH_GHEP)
        st.session_state["gio_ghep_bc"] = gio
    ten_phan = xbc.CAC_PHAN_GHEP.get(ma_phan, ma_phan)
    in_cart = ma_phan in gio
    with st.popover(f"Xuất báo cáo ({len(gio)} phần ghép)"):
        st.markdown(f"**Xuất nhanh phần: {ten_phan}**")
        chk = st.checkbox(f"Đưa phần \"{ten_phan}\" vào Báo cáo ghép", value=in_cart, key=f"{key_prefix}-chk-cart")
        if chk != in_cart:
            if chk and ma_phan not in gio:
                gio.append(ma_phan)
            elif not chk and ma_phan in gio:
                gio.remove(ma_phan)
            st.session_state["gio_ghep_bc"] = gio
            set_pref("gio_ghep_bc", gio)
            st.rerun()
        c1, c2 = st.columns(2)
        if c1.button("Tạo HTML / PDF / Excel mục này", type="primary", width="stretch", key=f"{key_prefix}-prep-btn"):
            with st.spinner("Đang kết xuất HTML, PDF & Excel…"):
                res_x = xbc.tao_bao_cao_ghep(
                    [ma_phan], cur_range=cur_range, prev_range=prev_range, cfg=cfg, site=site,
                    tieu_de_rieng=f"Báo cáo – {ten_phan}"
                )
                pdf_b, pdf_err = xbc.html_sang_pdf(res_x["html"], cfg=cfg)
                st.session_state[f"{key_prefix}-xbc-cache"] = {
                    "html": res_x["html"].encode("utf-8"),
                    "excel": res_x["excel_bytes"],
                    "pdf": pdf_b,
                    "pdf_err": pdf_err,
                    "slug": f"{ma_phan}-{datetime.now():%Y%m%d-%H%M}",
                }
        if c2.button(f"Mở Ghép báo cáo ({len(gio)} phần) →", width="stretch", key=f"{key_prefix}-goto-ghep"):
            st.session_state["_goto_pending"] = ("📑 Báo cáo", {"bc-mo-ghep": True})
            st.rerun()
        cached_x = st.session_state.get(f"{key_prefix}-xbc-cache")
        if cached_x:
            d1, d2, d3 = st.columns(3)
            d1.download_button("Tải HTML", cached_x["html"], file_name=f"bao-cao-{cached_x['slug']}.html",
                               mime="text/html", width="stretch", key=f"{key_prefix}-dl-html")
            if cached_x.get("pdf"):
                d2.download_button("Tải PDF", cached_x["pdf"], file_name=f"bao-cao-{cached_x['slug']}.pdf",
                                   mime="application/pdf", width="stretch", key=f"{key_prefix}-dl-pdf")
            else:
                d2.caption(cached_x.get("pdf_err") or "Mở file HTML rồi bấm In / Lưu PDF")
            d3.download_button("Tải Excel", cached_x["excel"], file_name=f"bao-cao-{cached_x['slug']}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               width="stretch", key=f"{key_prefix}-dl-xlsx")


# ============================================================== Quản lý Đa dự án & Thanh bên
@st.dialog("Thêm Website / Dự án SEO mới", width="large")
def them_du_an_dialog():
    st.caption("Mỗi dự án website có kho dữ liệu (`seo.db`), cấu hình (`cau-hinh.yaml`), bộ từ khoá, nhóm URL và báo cáo độc lập. "
               "Bạn có thể chuyển đổi qua lại giữa các website bất kỳ lúc nào ở góc trên thanh bên trái.")
    c1, c2 = st.columns(2)
    ten_da = c1.text_input("Tên dự án / Thương hiệu *", placeholder="VD: Website Công ty, Cửa hàng Trực tuyến...", key="dlg-da-ten")
    base_da = c2.text_input("URL trang chủ (Domain chính) *", placeholder="https://ten-mien-cua-ban.com", key="dlg-da-base")
    c3, c4 = st.columns(2)
    gsc_da = c3.text_input("Thuộc tính Search Console (GSC_SITE_URL)",
                           placeholder="Để trống = tự lấy https://ten-mien.../ (hoặc điền sc-domain:...)", key="dlg-da-gsc")
    ga4_da = c4.text_input("Mã thuộc tính GA4 (GA4_PROPERTY_ID)",
                           placeholder="Dãy số trong GA4 › Quản trị › Chi tiết thuộc tính", key="dlg-da-ga4")
    c5, c6, c7 = st.columns([1.4, 1.4, 1.6])
    sk_da = c5.text_input("Sự kiện chuyển đổi chính GA4 (cách nhau dấu phẩy)", value="cta_click",
                          placeholder="cta_click, contact_click, generate_lead...", key="dlg-da-sk")
    brand_da = c6.text_input("Từ khoá thương hiệu (Regex)",
                             placeholder="VD: tencongty|ten\\s*cong\\s*ty", key="dlg-da-brand")
    nn_da = c7.selectbox("Ngôn ngữ website", list(CHE_DO_NGON_NGU_TEN), format_func=CHE_DO_NGON_NGU_TEN.get, key="dlg-da-nn",
                         help="Tự động nhận diện sẽ tự phân biệt web Song ngữ (VI+EN), Thuần Việt hoặc Thuần Tiếng Anh ngay sau lần quét đầu tiên.")
    sk_phu_da = st.text_input(
        "Hành vi quan tâm mua hàng GA4 (tuỳ chọn · tách riêng, không cộng vào Sự kiện chính)",
        value="",
        placeholder="VD: pricing_group_select, plan_details_open, before_after_use, faq_open...",
        key="dlg-da-sk-phu",
    )
    cd_lich_da = st.selectbox(
        "Lịch quét & Báo cáo định kỳ tự động",
        list(tu_dong.CHE_DO_LICH),
        index=0,
        format_func=tu_dong.CHE_DO_LICH.get,
        key="dlg-da-lich",
        help="Chọn 'Thủ công 100%' cho dự án chỉ cần Audit ban đầu (chỉ quét khi bấm tay). Chọn 'Tuỳ chỉnh chi tiết' hoặc 'Đầy đủ hằng ngày' cho dự án theo dõi thường xuyên (chỉnh chi tiết tại Cài đặt › Lịch & lưu trữ).",
    )
    tg_en_da = st.toggle(
        "Tạm gác bản tiếng Anh (/en/) khỏi \"Việc cần làm\" (chỉ áp dụng khi web song ngữ VI + EN)",
        value=False,
        key="dlg-da-tgen",
        help="Khi BẬT: vẫn thu thập đầy đủ số liệu Search Console, GA4 & quét lỗi kỹ thuật cho /en/, nhưng tạm ẩn cảnh báo Google / Suy giảm / GEO của /en/ khỏi Việc cần làm.",
    )
    js_da = st.toggle(
        "Chế độ đọc JS bằng Chrome (chỉ bật cho web React / Vue / Angular SPA)",
        value=False,
        key="dlg-da-js",
        help="Mặc định TẮT cho web thường (WordPress, Haravan, Shopify, Next.js SSR) để quét nhanh. Chỉ bật nếu website dựng nội dung hoàn toàn bằng JavaScript trên trình duyệt.",
    )
    tc_raw = st.text_area("Danh sách trang chính ưu tiên (mỗi dòng 1 đường dẫn, dùng cho kiểm tra nhanh & đo tốc độ)",
                          value="/\n", height=90, key="dlg-da-tc")
    if st.button("✅ Tạo dự án & Bắt đầu theo dõi", type="primary", width="stretch", key="dlg-da-save"):
        tc_list = [x.strip() for x in tc_raw.replace(",", "\n").splitlines() if x.strip()] or ["/"]
        proj, err = du_an.tao_moi(
            ten=ten_da, base=base_da, gsc_site_url=gsc_da, ga4_property_id=ga4_da,
            su_kien_chinh_ga4=sk_da, su_kien_phu_ga4=sk_phu_da, tu_khoa_thuong_hieu=brand_da, trang_chinh=tc_list, ngon_ngu_site=nn_da,
            tam_gac_en=tg_en_da, che_do_lich=cd_lich_da, doc_js_chrome=js_da,
        )
        if err:
            st.error(err)
        else:
            dat_chuyen_du_an(proj["ma"], msg=f"Đã tạo và chuyển sang dự án \"{proj['ten']}\".")
            st.rerun()


@st.dialog("Sửa thông tin Website / Dự án", width="large")
def sua_du_an_dialog(ma_da):
    all_projs_d = du_an.danh_sach()
    p_info = next((x for x in all_projs_d if x["ma"] == ma_da), None)
    if not p_info:
        st.error("Không tìm thấy dự án.")
        return
    p_cfg = du_an.doc_cau_hinh_du_an(ma_da) or {}
    g_p = p_cfg.get("google") or {}
    cur_open_ma = (du_an.dang_chon() or {}).get("ma")
    st.markdown(f"**Đang chỉnh sửa dự án:** `{p_info['ten']}`")
    c1, c2 = st.columns(2)
    e_ten = c1.text_input("Tên dự án / Thương hiệu *", value=p_info.get("ten") or "", key=f"dlg-ed-ten-{ma_da}")
    e_base = c2.text_input("URL trang chủ (Domain chính) *", value=site_base(p_cfg, "live") or p_info.get("base") or "", key=f"dlg-ed-base-{ma_da}")
    c3, c4 = st.columns(2)
    e_gsc = c3.text_input(
        "Thuộc tính Search Console (GSC_SITE_URL)",
        value=g_p.get("gsc_site_url") or p_info.get("gsc_site_url") or f"{(p_info.get('base') or '').rstrip('/')}/",
        help="Kiểu Tiền tố URL: https://ten-mien.com/ · Kiểu Miền: sc-domain:ten-mien.com",
        key=f"dlg-ed-gsc-{ma_da}",
    )
    e_ga4 = c4.text_input(
        "Mã thuộc tính GA4 (GA4_PROPERTY_ID)",
        value=str(g_p.get("ga4_property_id") or p_info.get("ga4_property_id") or ""),
        help="Dãy số trong GA4 › Quản trị › Chi tiết thuộc tính",
        key=f"dlg-ed-ga4-{ma_da}",
    )
    c5, c6 = st.columns(2)
    old_sk_val = g_p.get("su_kien_chinh_ga4") or g_p.get("su_kien_chinh") or p_info.get("su_kien_chinh_ga4") or "cta_click"
    e_sk = c5.text_input(
        "Sự kiện chuyển đổi chính GA4 (cách nhau dấu phẩy)",
        value=old_sk_val,
        placeholder="VD: cta_click, sign_up, purchase",
        key=f"dlg-ed-sk-{ma_da}",
    )
    e_brand = c6.text_input(
        "Từ khoá thương hiệu (Regex)",
        value=g_p.get("tu_khoa_thuong_hieu") or p_info.get("tu_khoa_thuong_hieu") or "",
        placeholder="VD: tencongty|ten\\s*cong\\s*ty",
        key=f"dlg-ed-brand-{ma_da}",
    )
    old_sk_phu_val = g_p.get("su_kien_phu_ga4") or g_p.get("su_kien_phu") or p_info.get("su_kien_phu_ga4") or ""
    e_sk_phu = st.text_input(
        "Hành vi quan tâm mua hàng GA4 (tuỳ chọn · tách riêng, không cộng vào Sự kiện chính)",
        value=old_sk_phu_val,
        placeholder="VD: pricing_group_select, plan_details_open, before_after_use, faq_open...",
        key=f"dlg-ed-sk-phu-{ma_da}",
    )
    cur_loc = ((p_cfg.get("sites") or {}).get("local") or {}).get("base") or p_info.get("local_base") or ""
    cur_nn_p = str(p_cfg.get("ngon_ngu_site") or p_info.get("ngon_ngu_site") or "tu_dong").strip().lower()
    if cur_nn_p not in CHE_DO_NGON_NGU_TEN:
        cur_nn_p = "tu_dong"
    c7, c8 = st.columns([1.4, 1.8])
    e_nn = c7.selectbox(
        "Ngôn ngữ website",
        list(CHE_DO_NGON_NGU_TEN),
        index=list(CHE_DO_NGON_NGU_TEN).index(cur_nn_p),
        format_func=CHE_DO_NGON_NGU_TEN.get,
        key=f"dlg-ed-nn-{ma_da}",
    )
    e_local = c8.text_input(
        "URL bản thử nghiệm (Local / Staging – để trống nếu không dùng)",
        value=cur_loc,
        key=f"dlg-ed-loc-{ma_da}",
    )
    cur_cd_lich_p = tu_dong.get_lich_config(p_cfg)["che_do"]
    e_cd_lich = st.selectbox(
        "Lịch quét & Báo cáo định kỳ tự động",
        list(tu_dong.CHE_DO_LICH),
        index=list(tu_dong.CHE_DO_LICH).index(cur_cd_lich_p) if cur_cd_lich_p in tu_dong.CHE_DO_LICH else 0,
        format_func=tu_dong.CHE_DO_LICH.get,
        key=f"dlg-ed-lich-{ma_da}",
        help="Tuỳ chỉnh chi tiết từng hạng mục quét & ngày tạo báo cáo tại tab Cài đặt › Lịch & lưu trữ.",
    )
    _cur_tgen_p = bool(p_cfg.get("tam_gac_en") if "tam_gac_en" in p_cfg else p_info.get("tam_gac_en", bool(p_info.get("dung_goc"))))
    e_tgen = st.toggle(
        "Tạm gác bản tiếng Anh (/en/) khỏi \"Việc cần làm\" (chỉ áp dụng khi website song ngữ VI + EN)",
        value=_cur_tgen_p,
        disabled=(e_nn in ("vi", "en")),
        key=f"dlg-ed-tgen-{ma_da}",
        help="Khi BẬT: vẫn thu thập đầy đủ số liệu Search Console, GA4 & quét lỗi cho /en/, nhưng tạm ẩn cảnh báo Google / Suy giảm / GEO của /en/ khỏi Việc cần làm. Khi bắt đầu làm SEO bản EN, bạn chỉ cần TẮT công tắc này.",
    )
    _cur_js_p = bool((p_cfg.get("quet") or {}).get("doc_js_chrome", p_info.get("doc_js_chrome", False)))
    e_js = st.toggle(
        "Chế độ đọc JS bằng Chrome (chỉ bật cho web React / Vue / Angular SPA)",
        value=_cur_js_p,
        key=f"dlg-ed-js-{ma_da}",
        help="Bật khi website dựng nội dung bằng JavaScript phía trình duyệt (SPA). Có thể tinh chỉnh thêm thời gian chờ JS tại Cài đặt › Quét & tốc độ.",
    )
    if st.button("Lưu thay đổi dự án này", type="primary", width="stretch", key=f"dlg-ed-save-{ma_da}"):
        _, err = du_an.cap_nhat(
            ma_da, ten=e_ten, base=e_base, local_base=e_local,
            gsc_site_url=e_gsc, ga4_property_id=e_ga4,
            su_kien_chinh_ga4=e_sk, su_kien_phu_ga4=e_sk_phu, tu_khoa_thuong_hieu=e_brand, ngon_ngu_site=e_nn,
            tam_gac_en=(False if e_nn in ("vi", "en") else e_tgen),
            che_do_lich=e_cd_lich, doc_js_chrome=e_js,
        )
        if err:
            st.error(err)
        else:
            st.cache_data.clear()
            msg_ok = f"Đã lưu cập nhật thông tin dự án \"{e_ten.strip() or ma_da}\"."
            if ma_da == cur_open_ma and (e_sk or "").strip() != (old_sk_val or "").strip():
                try:
                    with st.spinner("Đang tự động cập nhật dữ liệu sự kiện GA4 mới từ Google…"):
                        google_sync(load_config())
                    msg_ok = f"Đã lưu dự án và tự động đồng bộ sự kiện GA4 ({e_sk})."
                except GoogleError as ge:
                    msg_ok = f"Đã lưu sự kiện ({e_sk}) – chưa đồng bộ ngay được: {ge}"
            st.session_state["cd-ver"] = st.session_state.get("cd-ver", 0) + 1
            st.session_state["cd-msg"] = msg_ok
            st.rerun()


@st.dialog("Xoá / Gỡ Website khỏi danh sách theo dõi", width="medium")
def xoa_du_an_dialog(ma_da):
    all_projs_d = du_an.danh_sach()
    p_info = next((x for x in all_projs_d if x["ma"] == ma_da), None)
    if not p_info:
        st.error("Không tìm thấy dự án.")
        return
    is_root_p = bool(p_info.get("dung_goc"))
    tk_info = du_an.thong_ke_nhanh(ma_da)
    st.markdown(f"Bạn đang chuẩn bị gỡ dự án: **{md_escape(p_info['ten'])}** (`{p_info['base']}`)")
    if tk_info["so_ban_quet"]:
        st.caption(f"Dự án này đang lưu **{tk_info['so_ban_quet']} bản quét** (kho dữ liệu `{tk_info['db_mb']:.1f} MB`).")
    if is_root_p:
        st.info("Đây là dự án sử dụng thư mục gốc của công cụ: khi gỡ khỏi danh sách, file cấu hình & cơ sở dữ liệu gốc trên ổ cứng vẫn được giữ an toàn.")
        del_disk = False
    else:
        del_disk = st.checkbox(
            "Xoá luôn toàn bộ dữ liệu quét, lịch sử GSC/GA4 & báo cáo của dự án này trên ổ cứng",
            value=False,
            key=f"dlg-del-disk-{ma_da}",
        )
    sure_del = st.checkbox(f"Tôi chắc chắn muốn gỡ dự án \"{p_info['ten']}\"", key=f"dlg-del-sure-{ma_da}")
    c1, c2 = st.columns(2)
    if c1.button("Xác nhận gỡ dự án", type="primary", disabled=not sure_del, width="stretch", key=f"dlg-del-ok-{ma_da}"):
        du_an.xoa(ma_da, xoa_du_lieu=del_disk)
        nxt_p = du_an.dang_chon()
        dat_chuyen_du_an(nxt_p["ma"] if nxt_p else "", msg=f"Đã gỡ dự án \"{p_info['ten']}\".")
        st.rerun()
    if c2.button("Huỷ", width="stretch", key=f"dlg-del-cancel-{ma_da}"):
        st.rerun()


_pending_goto = st.session_state.pop("_goto_pending", None)
if _pending_goto:
    goto(_pending_goto[0], **_pending_goto[1])

_ds_du_an = du_an.danh_sach()
_cur_du_an = du_an.dang_chon()


def _on_chon_du_an_sidebar():
    picked = st.session_state.get("da-chon-select")
    if picked:
        du_an.kich_hoat(picked)
        du_an.chuyen_du_an_state(st.session_state)
        st.session_state["da-chon-select"] = picked
        st.session_state["_active_du_an"] = picked
        st.cache_data.clear()


with st.sidebar:
    sb1, sb2 = st.columns([1.85, 1.35], vertical_alignment="center")
    _brand_sub = html_escape(_cur_du_an["ten"] if _cur_du_an else ACTIVE_HOST)
    _logo_uri = _CUR_LOGO["data_uri"]
    sb1.html(
        f'<div class="hdr-brand" style="margin-bottom:.3rem">'
        f'<img src="{_logo_uri}" alt="Logo" style="width:36px;height:36px;border-radius:10px;object-fit:cover;display:block;flex-shrink:0;box-shadow:0 2px 6px rgba(15,23,42,.15)">'
        f'<div><b>Công cụ SEO</b><span>{_brand_sub}</span></div></div>'
    )
    cur_theme = pref("che_do_mau", "light")
    if cur_theme not in ("light", "dark"):
        cur_theme = "light"
    if apply_streamlit_theme(cur_theme):
        st.rerun()
    if sb2.button("Tối" if cur_theme == "light" else "Sáng", key="btn-theme-toggle", width="stretch",
                  help="Chuyển đổi giao diện Sáng (Light) / Tối (Dark)"):
        cur_theme = "dark" if cur_theme == "light" else "light"
        set_pref("che_do_mau", cur_theme)
        apply_streamlit_theme(cur_theme)
        st.rerun()
    st.html(f"<script>window.__hdrUserTheme='{cur_theme}';document.documentElement.dataset.hdrTheme='{cur_theme}';</script>",
            unsafe_allow_javascript=True)

    # Khối chọn nhanh giữa nhiều Website / Dự án + nút + Thêm web
    if _ds_du_an:
        _ma_list = [x["ma"] for x in _ds_du_an]
        _ma_map = {x["ma"]: f"{x['ten']} ({urlparse(x['base']).netloc or x['base']})" for x in _ds_du_an}
        _cur_ma = _cur_du_an["ma"] if _cur_du_an else _ma_list[0]
        if st.session_state.get("da-chon-select") not in _ma_list or st.session_state.get("_active_du_an") != _cur_ma:
            st.session_state["da-chon-select"] = _cur_ma
            st.session_state["_active_du_an"] = _cur_ma
        pcol1, pcol2 = st.columns([2.35, 0.85], vertical_alignment="bottom")
        pcol1.selectbox(
            "Dự án Website", _ma_list, format_func=lambda m: _ma_map.get(m, m),
            key="da-chon-select", on_change=_on_chon_du_an_sidebar,
            help="Chuyển đổi nhanh giữa các website đang theo dõi",
        )
        if pcol2.button("+", key="btn-add-proj-sb", width="stretch", help="Thêm một website / dự án mới để theo dõi"):
            them_du_an_dialog()
    else:
        if st.button("Thiết lập Website đầu tiên", type="primary", width="stretch", key="btn-add-first-sb"):
            them_du_an_dialog()

    _valid_sites = [k for k, v in cfg["sites"].items() if (v.get("base") or "").strip()] or ["live"]
    site = st.session_state.get("site") if st.session_state.get("site") in _valid_sites else "live"
    if site != "live":
        st.caption(f"Môi trường: **{cfg['sites'][site]['ten']}**")
    st.html(nav_css())
    if st.session_state.get("nav") not in NAV_ITEMS:
        st.session_state.pop("nav", None)
    page = st.radio("Mục", NAV_ITEMS, key="nav", label_visibility="collapsed")

    def _render_sidebar_bg_body(in_fragment=False):
        st_bg = tvn.doc_trang_thai()
        _rerun_all = (lambda: st.rerun(scope="app")) if in_fragment else st.rerun
        if not st_bg:
            lock_info = doc_khoa_dang_chay()
            if not lock_info:
                if st.session_state.pop("_sb_lock_seen_pid", None):
                    st.cache_data.clear()
                    _rerun_all()
                return
            st.session_state["_sb_lock_seen_pid"] = lock_info.get("pid")
            tieu_de_lock = (
                "🔵 Lịch tự động đang chạy"
                if lock_info.get("nguon") == "tu_dong"
                else "🔵 Đang chạy ngầm (Lịch tự động / CLI)"
            )
            ten_viec = (lock_info.get("ten") or "chạy tác vụ").capitalize()
            gio_bd = lock_info.get("bat_dau_gio") or ""
            mo_ta_lock = f"{ten_viec} (bắt đầu {gio_bd})…" if gio_bd else f"{ten_viec}…"
            with st.container(border=True, key="card-sb-bg-task"):
                st.markdown(f"**{tieu_de_lock}**  \n{md_escape(mo_ta_lock)}")
                st.caption("Số liệu sẽ tự cập nhật khi chạy xong.")
                if st.button("Tải lại ngay", width="stretch", key="sb-lock-refresh"):
                    st.cache_data.clear()
                    _rerun_all()
            return
        tt_bg = st_bg.get("trang_thai")
        if tt_bg == "done" and st.session_state.get("_tvn_auto_refreshed") != st_bg.get("id"):
            st.session_state["_tvn_auto_refreshed"] = st_bg.get("id")
            st.cache_data.clear()
            _rerun_all()
        with st.container(border=True, key="card-sb-bg-task"):
            if tt_bg in ("starting", "running"):
                st.markdown(f"**🔵 Đang chạy ngầm**  \n{md_escape(st_bg.get('ten') or '')}")
                buoc = int(st_bg.get("buoc") or 0)
                tong = max(1, int(st_bg.get("tong") or 1))
                st.progress(min(buoc / tong, 1.0))
                st.caption(st_bg.get("thong_bao") or "Đang xử lý…")
                if st.button("Dừng tác vụ", width="stretch", key="sb-bg-stop"):
                    ok_s, msg_s = tvn.dung_tac_vu()
                    st.toast(msg_s)
                    _rerun_all()
            elif tt_bg == "done":
                st.markdown(f"**✅ Hoàn tất:** {md_escape(st_bg.get('ten') or '')}")
                if st_bg.get("ket_qua"):
                    st.caption(st_bg["ket_qua"])
                b_rf, b_hd = st.columns([1.6, 1.0])
                if b_rf.button("Tải số mới", type="primary", width="stretch", key="sb-bg-refresh"):
                    st.cache_data.clear()
                    tvn.xoa_trang_thai()
                    _rerun_all()
                if b_hd.button("Ẩn", width="stretch", key="sb-bg-hide"):
                    tvn.xoa_trang_thai()
                    _rerun_all()
            else:
                lbl_err = "🔴 Lỗi chạy ngầm" if tt_bg == "error" else "🟡 Đã dừng"
                st.markdown(f"**{lbl_err}:** {md_escape(st_bg.get('ten') or '')}")
                st.caption(st_bg.get("loi") or st_bg.get("thong_bao") or "")
                if st.button("Đóng", width="stretch", key="sb-bg-close"):
                    tvn.xoa_trang_thai()
                    _rerun_all()

    @fragment_du_an(run_every=3)
    def _sidebar_bg_polling():
        _render_sidebar_bg_body(in_fragment=True)

    _cur_bg = tvn.doc_trang_thai()
    _cur_lock = None if _cur_bg else doc_khoa_dang_chay()
    if _cur_bg:
        if _cur_bg.get("trang_thai") in ("starting", "running"):
            _sidebar_bg_polling()
        else:
            _render_sidebar_bg_body(in_fragment=False)
    elif _cur_lock:
        _sidebar_bg_polling()

    st.markdown("---")
    st.html('<div class="hdr-side-note">Công cụ chỉ <b>đọc</b> website, không sửa gì trên server.</div>')

if du_an.chua_co_website() and page not in ("⚙️ Cài đặt", "Cài đặt"):
    tieu_de("Thiết lập Website đầu tiên",
            "Công cụ chưa gắn với website nào trên máy tính này. Chỉ mất 30 giây điền thông tin dưới đây để bắt đầu quét & theo dõi chỉ số SEO.")
    with st.container(border=True, key="card-onboard-first"):
        st.html(
            '<div class="hdr-form-head">'
            '<span class="hdr-form-step">1</span>'
            '<span class="hdr-form-title">Khởi tạo Dự án Website đầu tiên</span>'
            '<span class="hdr-form-sub">Tạo kho dữ liệu và cấu hình riêng cho dự án</span>'
            '</div>'
        )
        ob1, ob2 = st.columns(2)
        ob_ten = ob1.text_input("Tên dự án / Thương hiệu *", placeholder="VD: Website Công ty, Cửa hàng Trực tuyến...", key="ob-ten")
        ob_base = ob2.text_input("URL trang chủ (Domain chính) *", placeholder="https://ten-mien-cua-ban.com", key="ob-base")
        ob3, ob4 = st.columns(2)
        ob_gsc = ob3.text_input("Thuộc tính Search Console (GSC_SITE_URL)",
                                placeholder="Để trống = tự lấy https://ten-mien.../ (hoặc sc-domain:...)", key="ob-gsc")
        ob_ga4 = ob4.text_input("Mã thuộc tính GA4 (GA4_PROPERTY_ID)",
                                placeholder="Dãy số trong GA4 › Quản trị › Chi tiết thuộc tính", key="ob-ga4")
        ob5, ob6, ob7 = st.columns([1.4, 1.4, 1.6])
        ob_sk = ob5.text_input("Sự kiện chuyển đổi chính GA4 (cách nhau dấu phẩy)", value="cta_click", key="ob-sk")
        ob_brand = ob6.text_input("Từ khoá thương hiệu (Regex)", placeholder="VD: tencongty|ten\\s*cong\\s*ty", key="ob-brand")
        ob_nn = ob7.selectbox("Ngôn ngữ website", list(CHE_DO_NGON_NGU_TEN), format_func=CHE_DO_NGON_NGU_TEN.get, key="ob-nn")
        ob_tc = st.text_area("Các trang quan trọng cần ưu tiên theo dõi (mỗi dòng 1 đường dẫn)", value="/\n", height=80, key="ob-tc")
        if st.button("Tạo dự án & Bắt đầu theo dõi ngay", type="primary", width="stretch", key="ob-submit"):
            tc_list_ob = [x.strip() for x in ob_tc.replace(",", "\n").splitlines() if x.strip()] or ["/"]
            proj_ob, err_ob = du_an.tao_moi(
                ten=ob_ten, base=ob_base, gsc_site_url=ob_gsc, ga4_property_id=ob_ga4,
                su_kien_chinh_ga4=ob_sk, tu_khoa_thuong_hieu=ob_brand, trang_chinh=tc_list_ob, ngon_ngu_site=ob_nn,
            )
            if err_ob:
                st.error(err_ob)
            else:
                dat_chuyen_du_an(proj_ob["ma"], msg=f"Đã tạo dự án \"{proj_ob['ten']}\".")
                st.rerun()
    st.stop()

runs = store.list_runs(site)

# Website = 5 trang cũ dạng tab: vẽ đầu trang chung + thanh tab, rồi đổi `page` sang tên mục cũ của tab đang mở
TRONG_WEBSITE = page in ("🧩 Website", "Website")
if TRONG_WEBSITE:
    _lr = next((r for r in runs if r["mode"] == "full"), None)
    tieu_de("Website", "Mọi thứ của **bản quét website**: vấn đề, danh sách URL, chi tiết kỹ thuật (ảnh, schema, "
            "chuyển hướng, cấu trúc), so sánh 2 lần quét, cặp VI ↔ EN.\n\nNguồn: **Quét website** – công cụ tự đọc "
            f"`{ACTIVE_HOST}`, không có số liệu Google. Quét mới ở Quét & lịch sử.",
            tom_tat=(f"Bản quét mới nhất: {ten_ban_quet(_lr)}" if _lr else "Chưa có bản quét toàn site"))
    page = WEB_TABS[tab_bar(list(WEB_TABS), "web-tab", "web_tab")]

# ============================================================== Điều phối trang (lazy import theo trang đang mở)
_ctx = globals()
if page in ("🏠 Tổng quan", "Tổng quan"):
    import ui.tong_quan as _ui_mod
    _ui_mod.render_tong_quan(_ctx)
elif page in ("🔍 Quét & lịch sử", "Quét & lịch sử"):
    import ui.tong_quan as _ui_mod
    _ui_mod.render_quet_lich_su(_ctx)
elif page in ("🧩 Vấn đề", "Vấn đề"):
    import ui.website as _ui_mod
    _ui_mod.render_van_de(_ctx)
elif page in ("🌐 VI ↔ EN", "VI ↔ EN"):
    import ui.website as _ui_mod
    _ui_mod.render_vi_en(_ctx)
elif page in ("📄 Danh sách URL", "Danh sách URL"):
    import ui.website as _ui_mod
    _ui_mod.render_danh_sach_url(_ctx)
elif page in ("📋 Kết quả chi tiết", "Kết quả chi tiết", "Chi tiết kỹ thuật"):
    import ui.website as _ui_mod
    _ui_mod.render_ket_qua_chi_tiet(_ctx)
elif page in ("🔎 Hồ sơ trang", "Hồ sơ trang"):
    import ui.ho_so_lien_ket as _ui_mod
    _ui_mod.render_ho_so_trang(_ctx)
elif page in ("🕸 Liên kết nội bộ", "Liên kết nội bộ"):
    import ui.ho_so_lien_ket as _ui_mod
    _ui_mod.render_lien_ket(_ctx)
elif page in ("🔄 So sánh 2 lần quét", "So sánh 2 lần quét"):
    import ui.website as _ui_mod
    _ui_mod.render_so_sanh(_ctx)
elif page in ("⚡ Tốc độ (CWV)", "Tốc độ (CWV)", "Tốc độ - Core Web Vitals"):
    import ui.toc_do as _ui_mod
    _ui_mod.render_toc_do(_ctx)
elif page in ("📈 Search Console & GA4", "Search Console & GA4"):
    import ui.google_gsc as _ui_mod
    _ui_mod.render_search_console(_ctx)
elif page in ("🎯 Từ khoá", "Từ khoá"):
    import ui.tu_khoa as _ui_mod
    _ui_mod.render_tu_khoa(_ctx)
elif page in ("🔗 Theo dõi URL", "Theo dõi URL"):
    import ui.theo_doi_url as _ui_mod
    _ui_mod.render_theo_doi_url(_ctx)
elif page in ("📑 Báo cáo", "Báo cáo"):
    import ui.bao_cao as _ui_mod
    _ui_mod.render_bao_cao(_ctx)
else:
    import ui.cai_dat as _ui_mod
    _ui_mod.render_cai_dat(_ctx)


if globals().get("TRONG_WEBSITE"):
    st.markdown("---")
    thanh_xuat_nhanh_trang("website", "web-xbc")
    nguon_dong_cuoi("web")

cuon_toi()   # cuộn tới neo đã hẹn khi bấm thẻ "Tình trạng dữ liệu" (NGUON_DICH)
