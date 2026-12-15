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
    "seo.config", "seo.store", "seo.phan_loai", "seo.thi_truong", "seo.van_de",
    "seo.schema_check", "seo.cau_truc", "seo.vi_en", "seo.crawler", "seo.checks",
    "seo.diff", "seo.cwv", "seo.charts", "seo.google_api", "seo.google_data",
    "seo.google_sync", "seo.ai_tao_sinh", "seo.url_moi", "seo.ghi_chu_thay_doi", "seo.lien_ket",
    "seo.theo_trang", "seo.tu_khoa", "seo.onpage", "seo.theo_doi_url",
    "seo.cum_chu_de", "seo.suy_giam", "seo.nhat_ky_seo", "seo.tim_ma_nguon",
    "seo.nguon_du_lieu", "seo.cai_dat", "seo.geo", "seo.excel", "seo.core",
    "seo.bao_cao", "seo.chuyen_sau", "seo.search_intent", "seo.thong_bao", "seo.xuat_bao_cao",
    "seo.tong_quan", "seo.tu_dong", "seo.du_an",
)
for _mname in [*_SEO_RELOAD_ORDER, *(m for m in list(_sys.modules) if m.startswith("seo.") and m not in _SEO_RELOAD_ORDER)]:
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
                      dong_bo_bao_cao_sau_quet, google_index, google_index_one, google_index_paths, google_search,
                      latest_full_crawl, measure_cwv, parse_url_list, scan, scan_bo_sung, trang_thai_phan_quet)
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


st.set_page_config(page_title="Công cụ Quản trị SEO", layout="wide")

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


def fragment_du_an(fn):
    """Bọc @st.fragment kèm khôi phục đúng dự án đang mở của tab hiện tại (an toàn khi mở song song nhiều tab trình duyệt)."""
    @st.fragment
    def _wrapped(*args, **kwargs):
        if st.session_state.get("_active_du_an"):
            du_an.kich_hoat(st.session_state["_active_du_an"], ghi_file=False)
        return fn(*args, **kwargs)

    return _wrapped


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


@st.cache_data(show_spinner=False)
def _cached_run_db(_db_sig, run_id, _db_mtime):
    return store.get_run(run_id)


def cached_run(run_id):
    try:
        mtime = store.DB_PATH.stat().st_mtime_ns
    except OSError:
        mtime = 0
    return _cached_run_db(str(store.DB_PATH), run_id, mtime)


cached_run.clear = _cached_run_db.clear


@_cache_theo_du_an
def cached_mocs(url, site_code):
    return nk.tat_ca_moc(url=url, site=site_code, bao_gom_tu_dong=True)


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
                        "Kết quả": f"✅ {n_ok}/{len(v_list)} việc xong" if n_ok == len(v_list) else f"⚠️ {n_ok}/{len(v_list)} việc xong",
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


def do_scan(site, mode, urls=None, save=True, ghi_chu="", tuy_chon=None, cap_nhat_full=True):
    bar = st.progress(0.0, text="Đang bắt đầu…")

    def progress(done, total, msg):
        bar.progress(min(done / max(total, 1), 1.0), text=msg)

    try:
        with st.spinner("Đang quét – vui lòng giữ nguyên trang này…"):
            run_id, run_data, issues = scan(site, mode, urls=urls, progress=progress, save=save, ghi_chu=ghi_chu, tuy_chon=tuy_chon)
            if mode == "full" and save and run_id:
                dong_bo_bao_cao_sau_quet(site, run_id)
            elif cap_nhat_full and mode in ("url", "nhanh"):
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
    bar = st.progress(0.0, text="Đang chuẩn bị quét bổ sung…")

    def progress(done, total, msg):
        bar.progress(min(done / max(total, 1), 1.0), text=msg)

    try:
        with st.spinner("Đang quét bổ sung – vui lòng giữ nguyên trang này…"):
            result = scan_bo_sung(run_id, cac_phan=cac_phan, progress=progress)
    except BusyError as e:
        bar.empty()
        st.warning(f"{e}")
        st.stop()
    bar.empty()
    cached_run.clear()
    run_counts.clear()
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
        st.warning(f"{e}")
        st.stop()
    bar.empty()
    return result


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
                   + (f" · ⚠️ kỳ so sánh {prev[0]:%d/%m/%Y} → {prev[1]:%d/%m/%Y} có ngày chưa có dữ liệu Search Console "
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
        help="Để trống = Tất cả thị trường. Có thể gộp nhiều thị trường mục tiêu (VD: 🇺🇸 Mỹ + 🇦🇺 Úc) hoặc tạo bộ riêng cho từng nước để so sánh.")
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


def doi(cur_v, prev_v, nguoc=False, fmt_s="{:+d}"):
    """Chênh lệch cho st.metric (None khi không có kỳ trước)."""
    if cur_v is None or prev_v is None:
        return None
    d = cur_v - prev_v
    return None if not d else (fmt_s.format(d) if isinstance(d, int) else f"{d:+.1f}")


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


def show_table(df, key, height=None, column_config=None, empty="Không có dòng nào.", hint=True, return_selected=False, format_map=None):
    """Bảng dữ liệu. Ô dài trong bảng bị rút gọn → bấm một dòng để xem đầy đủ ngay bên dưới. Có lưu tuỳ chọn cột hiển thị."""
    full_raw_df = df.data if hasattr(df, "data") and isinstance(df.data, pd.DataFrame) else df
    if full_raw_df is None or full_raw_df.empty:
        st.caption(f"✓ {empty}")
        return None
    all_cols = list(full_raw_df.columns)
    allow_col_select = len(all_cols) >= 3
    vis_cols = get_saved_table_cols(key, all_cols) if allow_col_select else all_cols
    raw_df = full_raw_df[vis_cols] if (allow_col_select and vis_cols != all_cols) else full_raw_df
    col_cfg = {k: v for k, v in (column_config or {}).items() if k in raw_df.columns}
    fmt_map = {k: v for k, v in (format_map or {}).items() if k in raw_df.columns}
    if fmt_map and isinstance(raw_df, pd.DataFrame):
        for col_name in raw_df.columns:
            if col_name in fmt_map:
                if col_name not in col_cfg:
                    col_cfg[col_name] = st.column_config.NumberColumn(alignment="left")
            elif pd.api.types.is_float_dtype(raw_df[col_name]):
                non_na = raw_df[col_name].dropna()
                is_whole = len(non_na) > 0 and bool((non_na % 1 == 0).all())
                if is_whole:
                    fmt_map[col_name] = lambda v: "–" if v is None or pd.isna(v) else f"{int(round(v)):,}"
                else:
                    fmt_map[col_name] = lambda v: "–" if v is None or pd.isna(v) else f"{v:,.1f}"
    kw = {"width": "stretch", "hide_index": True, "column_config": col_cfg or None, "on_select": "rerun",
          "selection_mode": ["single-row", "single-cell"], "key": f"tbl-{key}"}
    if height:
        kw["height"] = height
    elif len(raw_df) > 12:
        kw["height"] = min(40 + 35 * len(raw_df), 520)
    disp_df = raw_df.style.format(fmt_map, na_rep="–") if (fmt_map and isinstance(raw_df, pd.DataFrame)) else raw_df
    ev = st.dataframe(disp_df, **kw)
    sel = getattr(ev, "selection", None)
    # bấm ô vuông đầu dòng (rows) hoặc bấm vào bất kỳ ô nào (cells) đều mở dòng đó
    rows = list(getattr(sel, "rows", None) or []) or [c[0] for c in (getattr(sel, "cells", None) or [])]
    has_sel = bool(rows and rows[0] < len(full_raw_df))

    if allow_col_select:
        nk = _norm_tbl_key(key)
        ver = st.session_state.get(f"_col_ver_{nk}", 0)
        is_custom_cols = len(vis_cols) < len(all_cols)
        pop_lbl = f"Tuỳ chỉnh cột ({len(vis_cols)}/{len(all_cols)})" if is_custom_cols else "Tuỳ chỉnh cột"
        fc1, fc2 = st.columns([4.4, 1.4], vertical_alignment="center")
        if hint and not has_sel:
            cap_txt = "Bấm vào ô để xem đủ nội dung dòng."
            if is_custom_cols:
                cap_txt += f" · Đang hiện {len(vis_cols)}/{len(all_cols)} cột (đã lưu)."
            fc1.caption(cap_txt)
        elif is_custom_cols:
            fc1.caption(f"Đang hiện {len(vis_cols)}/{len(all_cols)} cột (đã lưu tuỳ chọn).")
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
    elif hint and not has_sel:
        st.caption("Bấm vào ô để xem đủ nội dung dòng.")

    if has_sel:
        rec = full_raw_df.iloc[rows[0]]
        if return_selected:
            return rec
        _render_row_detail_card(rec, f"card-row-{key}", format_map=format_map)
        return rec
    return None


def show_issues(issues, key, default_levels=("loi", "canh_bao")):
    if not issues:
        st.success("Không có vấn đề nào.")
        return
    cnt = Counter(i["muc_do"] for i in issues)
    levels = st.pills("Mức độ", list(MUC_DO_TEN), wrap=True, selection_mode="multi", default=list(default_levels),
                      format_func=lambda k: f"{MUC_DO_TEN[k]} ({cnt.get(k, 0)})", key=f"lv-{key}") or []
    groups = sorted({i["nhom"] for i in issues})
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
            "Alt": i["alt"] if i["co_alt"] else "⚠ KHÔNG CÓ",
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


def _cs_bang_nhom(rows, so, extra=None):
    """Bảng một cách xem chuyên sâu (nhóm → nhấp, hiển thị, CTR, vị trí, tỉ trọng, ± kỳ trước)."""
    out = []
    for r in rows:
        d = {"Nhóm": r["nhom"], "Lượt nhấp": r["clicks"]}
        if so:
            d["± nhấp"] = r["chenh_nhap"]
        d["Lượt hiển thị"] = r["impressions"]
        if so:
            d["± hiển thị"] = r["chenh_hien_thi"]
        d["CTR"] = round(r["ctr"] * 100, 1)
        d["Vị trí TB"] = round(r["position"], 1) if r["position"] else None
        d["Tỉ trọng hiển thị"] = round(r["ti_trong_hien_thi"] * 100, 1)
        d["Tỉ trọng nhấp"] = round(r["ti_trong_nhap"] * 100, 1)
        for col, k in (extra or {}).items():
            d[col] = r.get(k)
        out.append(d)
    return so_hoa(pd.DataFrame(out), ["± nhấp", "± hiển thị", "CTR", "Vị trí TB"])


CS_COLS = {"± nhấp": st.column_config.NumberColumn(format="%+d"),
           "± hiển thị": st.column_config.NumberColumn(format="%+d"),
           "CTR": st.column_config.NumberColumn(format="%.1f%%"),
           "Vị trí TB": st.column_config.NumberColumn(format="%.1f"),
           "Tỉ trọng hiển thị": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100),
           "Tỉ trọng nhấp": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100)}


def _cs_nhan_xet(lines):
    if lines:
        with st.container(border=True, key="card-cs-nx"):
            st.markdown("**Điều đáng chú ý**  \n" + "  \n".join(f"- {s}" for s in lines))


@fragment_du_an
def render_so_trich_dan_ai_fragment(known_urls):
    """Sổ theo dõi các URL được AI trích dẫn nguồn (bao gồm cả trích dẫn không nhấp từ Google AI Overviews / ChatGPT / Perplexity)."""
    cits = ats.list_citations()
    with st.expander(
        f"Sổ ghi nhận URL được AI trích dẫn ({len(cits)} mục – bao gồm Google AI Overviews / trích dẫn không nhấp)",
        expanded=False,
        key="exp-ai-cit-log",
    ):
        huong_dan(
            "Dữ liệu tự động ở bảng trên lấy từ **GA4** (ghi nhận khi người dùng bấm vào link trích dẫn từ câu trả lời AI).\n\n"
            "Với những trường hợp **Google AI Overviews, ChatGPT, Gemini, Perplexity trích dẫn URL của website** nhưng người dùng đọc trực tiếp "
            "mà không bấm vào link (Zero-click Citation), bạn có thể lưu lại tại đây để theo dõi độ phủ trích dẫn theo thời gian."
        )
        ver_c = st.session_state.get("ai-cit-ver", 0)
        with st.container(border=True, key="card-form-ai-cit"):
            c1, c2, c3 = st.columns([2.4, 1.6, 2.0])
            url_inp = c1.text_input(
                "URL được trích dẫn",
                placeholder="/bang-gia/ hoặc dán URL đầy đủ",
                key=f"ai-cit-url-{ver_c}",
            )
            plat_inp = c2.selectbox(
                "Nền tảng AI trích dẫn",
                ats.NEN_TANG_AI_GOI_Y,
                key=f"ai-cit-plat-{ver_c}",
            )
            q_inp = c3.text_input(
                "Câu hỏi / Từ khoá kiểm tra",
                placeholder="VD: phần mềm quản lý nào tốt nhất...",
                key=f"ai-cit-q-{ver_c}",
            )
            c4, c5, c6, c7 = st.columns([1.4, 1.5, 2.1, 1.2], vertical_alignment="bottom")
            d_inp = c4.date_input("Ngày ghi nhận", value=datetime.now().date(), format="DD/MM/YYYY", key=f"ai-cit-date-{ver_c}")
            pos_inp = c5.text_input("Vị trí / Kiểu trích dẫn", placeholder="Nguồn #1, Link cuối câu...", key=f"ai-cit-pos-{ver_c}")
            note_inp = c6.text_input("Ghi chú", placeholder="Tuỳ chọn", key=f"ai-cit-note-{ver_c}")
            if c7.button("Lưu ghi nhận", type="primary", width="stretch", key=f"ai-cit-save-{ver_c}"):
                u_norm = ats.chuan_url_ai(url_inp, known_paths=set(known_urls or ()), base=ACTIVE_BASE) if (url_inp or "").strip() else ""
                cid, err_c = ats.add_citation(
                    url=u_norm,
                    nen_tang=plat_inp,
                    truy_van=q_inp,
                    ngay=str(d_inp),
                    vi_tri=pos_inp,
                    ghi_chu=note_inp,
                    base=ACTIVE_BASE,
                )
                if err_c:
                    st.error(err_c)
                else:
                    st.session_state["ai-cit-ver"] = ver_c + 1
                    st.toast("Đã lưu URL được AI trích dẫn")
                    rerun_tai_cho()

        if cits:
            df_cit = pd.DataFrame([{
                "Mã": r["id"],
                "Ngày": f"{r['ngay'][8:10]}/{r['ngay'][5:7]}/{r['ngay'][:4]}" if len(r["ngay"]) >= 10 else r["ngay"],
                "URL": r["url"],
                "Nền tảng AI": r["nen_tang"],
                "Câu hỏi / Từ khoá": r["truy_van"] or "–",
                "Vị trí trích dẫn": r["vi_tri"] or "–",
                "Ghi chú": r["ghi_chu"] or "",
            } for r in cits])
            show_table(df_cit, "g-ai-cit-manual", hint=False)
            del_col1, del_col2 = st.columns([3.5, 1.3], vertical_alignment="bottom")
            del_ids = del_col1.multiselect(
                "Chọn mục cần xoá",
                [r["id"] for r in cits],
                format_func=lambda i: next(f"#{r['id']} · {r['ngay']} · {r['nen_tang']} → {r['url']}" for r in cits if r["id"] == i),
                placeholder="Chọn một hoặc nhiều mục để xoá...",
                key=f"ai-cit-del-ms-{ver_c}",
            )
            if del_col2.button("Xoá mục đã chọn", disabled=not del_ids, width="stretch", key=f"ai-cit-del-btn-{ver_c}"):
                ats.delete_citations(del_ids)
                st.session_state["ai-cit-ver"] = ver_c + 1
                st.toast(f"Đã xoá {len(del_ids)} mục ghi nhận")
                rerun_tai_cho()
        else:
            st.caption("Chưa có mục ghi nhận thủ công nào.")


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
                        "bản EN: mục VI ↔ EN.",
        cs.CACH_XEM[3]: f"Từ khoá thương hiệu = khớp mẫu `{gc['tu_khoa_thuong_hieu'] or '(chưa đặt)'}` (sửa ở `tu_khoa_thuong_hieu` trong "
                        "cau-hinh.yaml hoặc mục Cài đặt › Ngưỡng & Google).",
        cs.CACH_XEM[4]: "Ghép Search Console (lượt hiển thị, nhấp) với GA4 (phiên từ Google theo trang đích, sự kiện chính). "
                        f"\"Chỉ có lượt hiển thị\" = ≥ {gc['luot_hien_thi_toi_thieu']} lượt hiển thị, chưa có nhấp nào.",
        cs.CACH_XEM[5]: "Tự động phân nhóm Search Query (GSC) theo **4 Ý định tìm kiếm**: **Giao dịch** (mua/giá/dùng thử), "
                        "**Cân nhắc** (so sánh/review/công cụ tốt nhất), **Thông tin** (hướng dẫn/kiến thức) và **Thương hiệu**.\n\n"
                        "- **Lớp 1 (mặc định, 0 chi phí):** Bộ quy tắc VI/EN + nhận diện thương hiệu/tên miền của dự án + loại trang đích.\n"
                        "- **Lớp 2 (tuỳ chọn, Gemini API Free Tier):** Bấm **Chấm tinh bằng Gemini AI** để AI chấm các từ khoá mới "
                        "và lưu cố định vào `seo.db` riêng của dự án (nhập `GEMINI_API_KEY` trong *Cài đặt › Ngưỡng & Google*).\n"
                        "- **Khoá tay:** Sửa Intent của bất kỳ từ khoá nào bên dưới để khoá cứng, không bị ghi đè.",
        cs.CACH_XEM[6]: "Tách toàn bộ từ khoá GSC giữa **Kỳ này** và **Kỳ so sánh** thành 3 nhóm: **Từ khoá cũ** (ổn định ở cả 2 kỳ), "
                        "**Từ khoá mới** (mới bắt đầu được Google cho hiển thị) và **Từ khoá biến mất**.\n\n"
                        "Giúp giải thích ngay vì sao Vị trí TB và CTR toàn site có thể giảm nhẹ khi website mở rộng thêm nhiều từ khoá mới ở trang 2–4, "
                        "trong khi tổng lượt nhấp và hiệu suất nhóm từ khoá cũ vẫn tăng trưởng.",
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
                d[f"{short} vị trí"] = round(x["position"], 1) if x["position"] else None
            rows.append(d)
        show_table(so_hoa(pd.DataFrame(rows), ["Điện thoại vị trí", "Máy tính vị trí"]), "cs-tb-trang",
                   column_config={"Điện thoại vị trí": st.column_config.NumberColumn(format="%.1f"),
                                  "Máy tính vị trí": st.column_config.NumberColumn(format="%.1f")},
                   empty="Chưa có trang nào trong kỳ.")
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
                show_table(so_hoa(pd.DataFrame([{"Từ khoá": q["query"], "Nhấp": q["clicks"], "Hiển thị": q["impressions"],
                                                 "Vị trí TB": round(q["position"], 1) if q["position"] else None}
                                                for q in r["top"][k]]), ["Vị trí TB"]),
                           f"cs-th-{k}", column_config={"Vị trí TB": st.column_config.NumberColumn(format="%.1f")},
                           empty="Không có từ khoá nào.", hint=False)
    elif xem == cs.CACH_XEM[4]:
        r = cs.trang_khach(cur, min_impr=gc["luot_hien_thi_toi_thieu"])
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu trong kỳ này.")
            return
        dem = r["dem"]
        mc = st.columns(4)
        ngan = {"chuyen_doi": "🟢 Có sự kiện chính", "co_khach": "🟢 Mang khách thật", "lech": "🟡 GA4 chưa ghi phiên",
                "chi_hien_thi": "⚪ Chỉ có hiển thị"}
        for col, k in zip(mc, ngan):
            col.metric(ngan[k], dem[k], help=cs.NHOM_TRANG[k])
        _cs_nhan_xet(r["nhan_xet"])
        opts = [cs.NHOM_TRANG[k] for k in cs.THU_TU_NHOM if dem[k]]
        chon = st.pills("Nhóm trang", opts, selection_mode="multi", wrap=True, key="cs-nhom-trang",
                        default=[o for o in opts if o != cs.NHOM_TRANG["it"]])
        rows = [{"Trang": x["path"], "Nhóm": x["ten_nhom"], "Lượt hiển thị": x["impressions"], "Lượt nhấp": x["clicks"],
                 "Vị trí TB": round(x["position"], 1) if x["position"] else None,
                 "Phiên từ Google (GA4)": x["phien_ga4"], "Phiên tương tác": x["phien_tuong_tac"],
                 "Sự kiện chính": x["su_kien_chinh"]}
                for x in r["rows"] if x["ten_nhom"] in (chon or [])]
        show_table(so_hoa(pd.DataFrame(rows), ["Vị trí TB"]), "cs-trang",
                   column_config={"Vị trí TB": st.column_config.NumberColumn(format="%.1f")},
                   empty="Chọn ít nhất một nhóm trang.")
    elif xem == cs.CACH_XEM[5]:
        from seo import search_intent as si
        from seo import excel as ex_mod
        cfg_si = load_config()
        lang_opt = None
        if DA_NGON_NGU:
            l_chon = st.pills("Ngôn ngữ trang đích", ["Tất cả", "Tiếng Việt", "English (/en/)"],
                              selection_mode="single", default="Tất cả", key="cs-si-lang") or "Tất cả"
            lang_opt = "vi" if l_chon == "Tiếng Việt" else ("en" if l_chon.startswith("English") else None)
        min_imp_si = max(5, min(20, int(gc.get("luot_hien_thi_toi_thieu", 10))))
        r = si.phan_tich_intent(cur, prev, cfg=cfg_si, min_imp=min_imp_si, lang_filter=lang_opt)
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu từ khoá Search Console trong kỳ này. " + can_cap_nhat)
            return

        # 4 thẻ KPI theo 4 nhóm Intent
        mc = st.columns(4)
        for col, grp in zip(mc, r["tong_hop"]):
            d_val = (f"{grp['chenh_nhap']:+,} nhấp" if so and "chenh_nhap" in grp else
                     f"{grp['impressions']:,} hiển thị · {grp['so_tu_khoa']} từ khoá")
            col.metric(
                f"{grp['ngan']} (GSC)",
                f"{grp['clicks']:,} nhấp",
                delta=d_val,
                delta_color="normal" if so and "chenh_nhap" in grp else "off",
                help=f"{si.INTENT_MO_TA[grp['ma']]}\n\n"
                     f"Hiển thị: {grp['impressions']:,} ({grp['ti_trong_hien_thi']*100:.1f}%) · "
                     f"Số từ khoá: {grp['so_tu_khoa']:,}",
            )

        _cs_nhan_xet(r["nhan_xet"])

        # Thanh trạng thái Lớp 2 (Gemini AI) + Xuất Excel
        tkn = r["thong_ke_nguon"]
        has_key = bool(si.lay_gemini_key())
        cur_model = si.lay_gemini_model(cfg_si)
        st.caption(
            f"Nguồn phân loại kỳ này: **{tkn['gemini']:,}** Gemini AI · **{tkn['thu_cong']:,}** Khoá thủ công · "
            f"**{tkn['quy_tac']:,}** Quy tắc tự động"
            + (f" · Model: `{cur_model}`" if has_key else " · Chưa cấu hình `GEMINI_API_KEY` (dùng Lớp 1 tự động)")
        )
        b1, b2, b3 = st.columns([2, 1.4, 2.6])
        if b1.button(
            f"Chấm tinh bằng Gemini AI ({tkn['chua_cham_ai']:,} từ mới)",
            type="primary" if has_key and tkn["chua_cham_ai"] > 0 else "secondary",
            disabled=(not has_key or tkn["chua_cham_ai"] == 0),
            key="cs-si-run-ai",
            help="Chỉ gửi các từ khoá chưa có trong cache Gemini (tối đa 300 từ/lần, gộp 60 từ/request để tiết kiệm Free Tier).",
        ):
            st_box = st.status("Đang chấm Search Intent bằng Gemini AI…", expanded=True)
            res_ai = si.cham_bang_gemini(
                r["chi_tiet"], cfg=cfg_si, progress=lambda m: st_box.write(m)
            )
            if res_ai["ok"]:
                msg_ok = f"Đã chấm & lưu cache {res_ai['da_cham']:,} từ khoá (model `{res_ai['model']}`)."
                if res_ai["con_lai"]:
                    msg_ok += f" Còn lại {res_ai['con_lai']:,} từ khoá (bấm lần nữa để chấm tiếp)."
                st_box.update(label=msg_ok, state="complete")
                st.rerun()
            else:
                st_box.update(label="Chưa chấm hoàn tất", state="error")
                st.warning(res_ai["loi"])
        if b2.button("Xuất Excel Intent", key="cs-si-xlsx"):
            p_xlsx = ex_mod.export_search_intent(r, cur, has_prev=so)
            st.success(f"Đã lưu báo cáo Excel: `{p_xlsx.name}`")
        if not has_key:
            b3.info("Muốn chấm tinh bằng AI miễn phí? Nhập `GEMINI_API_KEY` tại **Cài đặt › Ngưỡng & Google**.")

        # Bảng tổng hợp 4 nhóm
        show_table(
            _cs_bang_nhom(r["tong_hop"], so, {"Số từ khoá": "so_tu_khoa"}),
            "cs-si-tong", column_config=CS_COLS, hint=False,
        )

        # Biểu đồ xu hướng Nhóm ra tiền (Transactional + Commercial)
        if len(r["xu_huong"]) >= 2:
            st.markdown("**Xu hướng nhóm từ khoá gần chuyển đổi (Giao dịch + Cân nhắc)**")
            c_ch1, c_ch2 = st.columns(2)
            ch_c = daily_chart(r["xu_huong"], "money_clicks", "Lượt nhấp (Giao dịch + Cân nhắc)")
            ch_i = daily_chart(r["xu_huong"], "money_impressions", "Lượt hiển thị (Giao dịch + Cân nhắc)")
            if ch_c:
                c_ch1.altair_chart(ch_c, width="stretch")
            if ch_i:
                c_ch2.altair_chart(ch_i, width="stretch")

        # Cảnh báo Lệch Intent
        if r["lech_intent"]:
            st.markdown(f"**Cảnh báo Lệch Intent ({len(r['lech_intent'])} từ khoá)**")
            df_lech = pd.DataFrame([{
                "Mức độ": "🟡 Ưu tiên" if x["lech_muc"] == "canh_bao" else "🔵 Ghi nhận",
                "Từ khoá": x["query"],
                "Ý định": x["intent_ngan"],
                "Trang đích": x["page"],
                "Loại trang": x["loai_trang"],
                "Nhấp": x["clicks"],
                "Hiển thị": x["impressions"],
                "Vị trí TB": round(x["position"], 1) if x["position"] is not None else None,
                "Gợi ý tối ưu": x["goi_y_lech"],
            } for x in r["lech_intent"]])
            show_table(
                so_hoa(df_lech, ["Vị trí TB"]), "cs-si-lech",
                column_config={"Vị trí TB": st.column_config.NumberColumn(format="%.1f")},
                hint=False,
            )

        # Chi tiết từ khoá + Khoá tay Intent
        st.markdown("**Chi tiết từ khoá theo Ý định**")
        f1, f2, f3 = st.columns([2.2, 1.5, 1.5])
        loc_intent = f1.pills(
            "Lọc nhóm Intent",
            [si.INTENT_NGAN[k] for k in si.INTENT_ORDER],
            selection_mode="multi",
            default=[si.INTENT_NGAN[k] for k in si.INTENT_ORDER],
            key="cs-si-loc-i",
        ) or []
        loc_nguon = f2.selectbox(
            "Nguồn phân loại", ["Tất cả", "Gemini AI", "Khoá thủ công", "Quy tắc tự động"],
            key="cs-si-loc-n",
        )
        tim_q = f3.text_input("Tìm từ khoá / URL", "", key="cs-si-tim").strip().lower()

        filtered = [
            x for x in r["chi_tiet"]
            if x["intent_ngan"] in loc_intent
            and (loc_nguon == "Tất cả" or x["nguon_nhan"] == loc_nguon)
            and (not tim_q or tim_q in x["query"] or tim_q in x["page"].lower())
        ]
        df_det = pd.DataFrame([{
            "Từ khoá": x["query"],
            "Ý định": x["intent_ngan"],
            "Nguồn": x["nguon_nhan"],
            "Trang đích": x["page"],
            "Loại trang": x["loai_trang"],
            "Nhấp": x["clicks"],
            "Hiển thị": x["impressions"],
            "CTR": round(x["ctr"] * 100, 1),
            "Vị trí TB": round(x["position"], 1) if x["position"] is not None else None,
            "Lệch": "🟡" if x["lech_muc"] == "canh_bao" else ("🔵" if x["lech_muc"] == "thong_tin" else ""),
            "Lý do": x["ly_do"],
        } for x in filtered[:500]])
        show_table(
            so_hoa(df_det, ["CTR", "Vị trí TB"]), "cs-si-det",
            column_config={
                "CTR": st.column_config.NumberColumn(format="%.1f%%"),
                "Vị trí TB": st.column_config.NumberColumn(format="%.1f"),
            },
            empty="Không có từ khoá khớp bộ lọc.",
        )

        # Hộp sửa & khoá cứng Intent cho từng từ khoá
        if filtered:
            with st.expander("Sửa & khoá cứng Intent cho từ khoá (không bị AI / quy tắc ghi đè)"):
                e1, e2, e3, e4 = st.columns([2.6, 1.6, 1.0, 1.0], vertical_alignment="bottom")
                q_opts = [x["query"] for x in filtered[:300]]
                q_sel = e1.selectbox("Chọn từ khoá", q_opts, key="cs-si-edit-q")
                cur_item = next((x for x in filtered if x["query"] == q_sel), None)
                i_sel = e2.selectbox(
                    "Gán Ý định mới",
                    si.INTENT_ORDER,
                    format_func=lambda k: si.INTENT_TEN[k],
                    key="cs-si-edit-i",
                )
                if e3.button("Lưu khoá tay", type="primary", key="cs-si-edit-save"):
                    si.luu_intent_thu_cong(q_sel, i_sel)
                    st.success(f"Đã khoá `{q_sel}` → **{si.INTENT_NGAN[i_sel]}**.")
                    st.rerun()
                if e4.button("Bỏ khoá", disabled=(not cur_item or cur_item["nguon"] == "quy_tac"), key="cs-si-edit-del"):
                    si.bo_khoa_intent(q_sel)
                    st.info(f"Đã đưa `{q_sel}` về phân loại tự động.")
                    st.rerun()
    else:
        r = cs.tu_khoa_cu_moi(cur, prev)
        if r.get("can_so_sanh"):
            st.info("Cần bật **So sánh** (ví dụ: *Kỳ liền trước* hoặc *Cùng kỳ năm trước*) ở thanh chọn kỳ phía trên để tách Từ khoá cũ và Từ khoá mới.")
            return
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu từ khoá trong kỳ này. " + can_cap_nhat)
            return

        sk = r["so_tu_khoa"]
        by_g = {x["ma"]: x for x in r["rows"]}
        cu_g = by_g.get("cu") or {}
        moi_g = by_g.get("moi") or {}
        mat_g = by_g.get("mat") or {}

        mc = st.columns(4)
        mc[0].metric(
            "Từ khoá có hiển thị (GSC)",
            f"{sk['cur']:,}",
            delta=f"{sk['cur'] - sk['prev']:+,} so với kỳ trước ({sk['prev']:,})",
            help="Tổng số từ khoá khác nhau có lượt hiển thị trong kỳ hiện tại so với kỳ trước.",
        )
        mc[1].metric(
            "Từ khoá cũ (ổn định)",
            f"{sk['cu']:,} từ",
            delta=f"{cu_g.get('chenh_nhap', 0):+,} nhấp ({cu_g.get('clicks_truoc', 0):,} → {cu_g.get('clicks', 0):,})",
            help="Các từ khoá xuất hiện ở cả 2 kỳ – phản ánh hiệu suất thật sau khi loại bỏ hiệu ứng loãng từ khoá mới.",
        )
        pos_m = f"vị trí TB {moi_g['position']:.1f}" if moi_g.get("position") else "chưa có vị trí"
        mc[2].metric(
            "Từ khoá mới xuất hiện",
            f"+{sk['moi']:,} từ",
            delta=f"{pos_m} · CTR {moi_g.get('ctr', 0) * 100:.1f}%",
            delta_color="off",
            help="Từ khoá hoàn toàn mới xuất hiện ở kỳ này. Khi mới lên sóng ở trang 2–4, nhóm này thường kéo Vị trí TB & CTR toàn site xuống.",
        )
        mc[3].metric(
            "Từ khoá không còn hiển thị",
            f"{sk['mat']:,} từ",
            delta=f"kỳ trước {mat_g.get('clicks_truoc', 0):,} nhấp · {mat_g.get('impressions_truoc', 0):,} hiển thị",
            delta_color="off",
            help="Từ khoá có hiển thị ở kỳ trước nhưng không xuất hiện trong kỳ này.",
        )

        _cs_nhan_xet(r["nhan_xet"])

        # Bảng tổng hợp 3 nhóm
        df_sum_cm = _cs_bang_nhom(r["rows"], True, {"Số từ khoá": "so_tu_khoa"})
        show_table(df_sum_cm, "cs-cm-tong", column_config=CS_COLS, hint=False)

        # Chi tiết từng nhóm từ khoá
        nhom_opts = ["Từ khoá mới", "Từ khoá cũ (so 2 kỳ)", "Từ khoá biến mất"]
        chon_cm = st.pills("Danh sách chi tiết", nhom_opts, selection_mode="single", default=nhom_opts[0], key="cs-cm-tab") or nhom_opts[0]
        if chon_cm.startswith("Từ khoá mới"):
            df_d = pd.DataFrame([{
                "Từ khoá": x["query"], "Trang đích": x["page"],
                "Nhấp": x["clicks"], "Hiển thị": x["impressions"],
                "CTR": round(x["ctr"] * 100, 1),
                "Vị trí TB": round(x["position"], 1) if x["position"] is not None else None,
            } for x in r["danh_sach"]["moi"]])
            show_table(
                so_hoa(df_d, ["CTR", "Vị trí TB"]), "cs-cm-moi",
                column_config={"CTR": st.column_config.NumberColumn(format="%.1f%%"),
                               "Vị trí TB": st.column_config.NumberColumn(format="%.1f")},
                empty="Không có từ khoá mới trong kỳ này.",
            )
        elif chon_cm.startswith("Từ khoá cũ"):
            df_d = pd.DataFrame([{
                "Từ khoá": x["query"], "Trang đích": x["page"],
                "Nhấp": x["clicks"], "± Nhấp": x["chenh_nhap"],
                "Hiển thị": x["impressions"], "± Hiển thị": x["chenh_hien_thi"],
                "Vị trí TB": round(x["position"], 1) if x["position"] is not None else None,
                "Vị trí kỳ trước": round(x["pos_truoc"], 1) if x["pos_truoc"] is not None else None,
            } for x in r["danh_sach"]["cu"]])
            show_table(
                so_hoa(df_d, ["Vị trí TB", "Vị trí kỳ trước"]), "cs-cm-cu",
                column_config={"Vị trí TB": st.column_config.NumberColumn(format="%.1f"),
                               "Vị trí kỳ trước": st.column_config.NumberColumn(format="%.1f")},
                empty="Không có từ khoá trùng ở cả 2 kỳ.",
            )
        else:
            df_d = pd.DataFrame([{
                "Từ khoá": x["query"], "Trang đích (kỳ trước)": x["page"],
                "Nhấp kỳ trước": x["clicks"], "Hiển thị kỳ trước": x["impressions"],
                "Vị trí TB kỳ trước": round(x["position"], 1) if x["position"] is not None else None,
            } for x in r["danh_sach"]["mat"]])
            show_table(
                so_hoa(df_d, ["Vị trí TB kỳ trước"]), "cs-cm-mat",
                column_config={"Vị trí TB kỳ trước": st.column_config.NumberColumn(format="%.1f")},
                empty="Không có từ khoá nào biến mất.",
            )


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
        df = pd.DataFrame([{"URL": i["url"], "Mới": "🔵 Mới" if i["url"] in t["moi"] else "",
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
                        issue_dialog(t, nguon)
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
                                               format_func=lambda d: f"{d} ngày trước vs {d} ngày sau",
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
    sk_da = c5.text_input("Sự kiện chuyển đổi chính GA4 (nhiều sự kiện cách nhau dấu phẩy)", value="cta_click",
                          placeholder="cta_click, sign_up, purchase, generate_lead...", key="dlg-da-sk")
    brand_da = c6.text_input("Từ khoá thương hiệu (Regex)",
                             placeholder="VD: tencongty|ten\\s*cong\\s*ty", key="dlg-da-brand")
    nn_da = c7.selectbox("Ngôn ngữ website", list(CHE_DO_NGON_NGU_TEN), format_func=CHE_DO_NGON_NGU_TEN.get, key="dlg-da-nn",
                         help="Tự động nhận diện sẽ tự phân biệt web Song ngữ (VI+EN), Thuần Việt hoặc Thuần Tiếng Anh ngay sau lần quét đầu tiên.")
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
    tc_raw = st.text_area("Danh sách trang chính ưu tiên (mỗi dòng 1 đường dẫn, dùng cho kiểm tra nhanh & đo tốc độ)",
                          value="/\n", height=90, key="dlg-da-tc")
    if st.button("✅ Tạo dự án & Bắt đầu theo dõi", type="primary", width="stretch", key="dlg-da-save"):
        tc_list = [x.strip() for x in tc_raw.replace(",", "\n").splitlines() if x.strip()] or ["/"]
        proj, err = du_an.tao_moi(
            ten=ten_da, base=base_da, gsc_site_url=gsc_da, ga4_property_id=ga4_da,
            su_kien_chinh_ga4=sk_da, tu_khoa_thuong_hieu=brand_da, trang_chinh=tc_list, ngon_ngu_site=nn_da,
            tam_gac_en=tg_en_da, che_do_lich=cd_lich_da,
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
    if st.button("Lưu thay đổi dự án này", type="primary", width="stretch", key=f"dlg-ed-save-{ma_da}"):
        _, err = du_an.cap_nhat(
            ma_da, ten=e_ten, base=e_base, local_base=e_local,
            gsc_site_url=e_gsc, ga4_property_id=e_ga4,
            su_kien_chinh_ga4=e_sk, tu_khoa_thuong_hieu=e_brand, ngon_ngu_site=e_nn,
            tam_gac_en=(False if e_nn in ("vi", "en") else e_tgen),
            che_do_lich=e_cd_lich,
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
    sb1.html(f'<div class="hdr-brand" style="margin-bottom:.3rem"><div class="logo" style="font-weight:700;font-size:1.15rem;color:var(--hdr-accent);letter-spacing:-0.03em">SEO</div><div><b>Công cụ SEO</b><span>{_brand_sub}</span></div></div>')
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
        if st.button("➕ Thiết lập Website đầu tiên", type="primary", width="stretch", key="btn-add-first-sb"):
            them_du_an_dialog()

    _valid_sites = [k for k, v in cfg["sites"].items() if (v.get("base") or "").strip()] or ["live"]
    site = st.session_state.get("site") if st.session_state.get("site") in _valid_sites else "live"
    if site != "live":
        st.caption(f"Môi trường: **{cfg['sites'][site]['ten']}**")
    st.html(nav_css())
    if st.session_state.get("nav") not in NAV_ITEMS:
        st.session_state.pop("nav", None)
    page = st.radio("Mục", NAV_ITEMS, key="nav", label_visibility="collapsed")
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

# ============================================================== Tổng quan
if page in ("🏠 Tổng quan", "Tổng quan"):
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

        # ---- Cảnh báo Suy giảm nội dung (Content Decay) trên Tổng quan
        if g:
            _ov_decay = cached_decay(14, "", run["id"] if run else 0, not tam_gac_en(cfg, run))
            if _ov_decay.get("trang"):
                with st.container(border=True, key="card-ov-decay"):
                    dc1, dc2 = st.columns([4.2, 1.4], vertical_alignment="center")
                    dc1.markdown(
                        f"**Cảnh báo Suy giảm nội dung (Content Decay): {len(_ov_decay['trang'])} trang**  \n"
                        + " · ".join(f"`{r['path']}` ({r['xu_huong_nhap']})" for r in _ov_decay["trang"][:4])
                    )
                    if dc2.button("Xem Suy giảm", width="stretch", key="ov-goto-decay"):
                        st.session_state["_goto_pending"] = ("📈 Search Console & GA4", {"gsc-tab__chuyen": f"Suy giảm ({len(_ov_decay['trang'])})"})
                        st.rerun()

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
        b1, b2, b3 = st.columns([1.4, 1.4, 2.2])
        name, data = excel_bytes(last["id"], prev["id"] if prev else None)
        b1.download_button("Tải Excel bản quét", data, file_name=name, width="stretch",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        b2.button("Quét mới / lịch sử", width="stretch", on_click=goto, args=("🔍 Quét & lịch sử",))
        with b3:
            thanh_xuat_nhanh_trang("tong_quan", "ov-xbc")
        if site == "live":
            with st.expander("Lịch tự động – lần chạy gần nhất"):
                auto_panel("auto-ov")

    # ---- Dòng nguồn dữ liệu (thu gọn, bấm được)
    if site == "live":
        nguon_dong_cuoi("ov")

# ============================================================== Quét & lịch sử
elif page in ("🔍 Quét & lịch sử", "Quét & lịch sử"):
    _info = task_info() if site == "live" else None
    _lich_qls = tu_dong.get_lich_config(cfg)
    tieu_de("Quét & lịch sử", "Công cụ **chỉ đọc** website (tải từng trang như Google), không sửa gì trên server.\n\n"
                               "- **Quét toàn bộ site**: mọi URL trong sitemap + URL tìm thấy qua link.\n"
                               "- **Phạm vi kiểm tra linh hoạt (tái sử dụng bất kỳ lúc nào)**: Chọn **Quét nhanh cấu trúc & nội dung** "
                               "khi cần soát nhanh toàn site về HTML, Title, Meta, H1, Schema, Link nội bộ & lỗi 404 (chỉ ~1 phút — dùng cả cho lần quét đầu trên site lớn lẫn sau mỗi đợt đăng bài / sửa cấu trúc); "
                               "các hạng mục nặng hơn (**Ảnh**, **Link ra ngoài**) có thể bấm **Quét bổ sung** ngay trên bản quét đó bất kỳ lúc nào.\n"
                               "- **Kiểm tra nhanh**: chỉ các trang chính, dùng ngay sau khi upload.\n"
                               "- **Quét danh sách URL**: tối đa 50 URL vừa sửa.\n\n"
                               "Mỗi lần quét lưu thành một **bản** trong Lịch sử. Ghi chú giúp nhớ bản đó quét sau việc "
                               "gì, và bản có ghi chú không bị tự dọn.\n\n" + HD_NGUON,
            tom_tat=" · ".join(x for x in (
                f"Bản mới nhất: {ten_ban_quet(runs[0], ngan=True)}" if runs else "Chưa có bản quét nào",
                f"Lịch dự án: {tu_dong.nhan_lich_ngan(cfg)}",
                f"Lịch Windows lần tới: {fmt_time(_info['lan_sau'])}" if (_info and _info.get("lan_sau") and _lich_qls["che_do"] != "tat") else "") if x))
    q_cfg_cur = cfg.get("quet") or {}
    is_first_scan = len(runs) == 0
    with st.container(border=True, key="card-scan"):
        st.markdown("**Quét mới**")
        # Tuỳ chọn phạm vi kiểm tra — tái sử dụng được cho mọi lần quét khi cần rà nhanh cấu trúc/on-page/404 toàn site
        opt_presets = [
            "Quét nhanh cấu trúc & nội dung (bỏ Ảnh & Link ngoài)",
            "Đầy đủ tất cả hạng mục",
            "Tuỳ chỉnh từng phần",
        ]
        def_preset = opt_presets[0] if is_first_scan else opt_presets[1]
        if st.session_state.get("scan-preset") not in opt_presets:
            st.session_state["scan-preset"] = def_preset
        sel_preset = st.pills(
            "Phạm vi kiểm tra khi quét",
            opt_presets,
            selection_mode="single",
            wrap=True,
            key="scan-preset",
            help="Dùng lại được mọi lúc: Trang HTML, Title, Meta, H1, Canonical, Schema, Hreflang, Liên kết nội bộ & lỗi 404 luôn được quét đầy đủ. Chế độ nhanh tạm bỏ đo dung lượng Ảnh & Link ngoài để xong nhanh gấp 3–4 lần (vẫn có thể bấm Quét bổ sung sau).",
        ) or def_preset
        if sel_preset == opt_presets[0]:
            scan_opts = {
                "tim_them_theo_link_noi_bo": bool(q_cfg_cur.get("tim_them_theo_link_noi_bo", True)),
                "kiem_tra_anh": False,
                "kiem_tra_tai_nguyen": True,
                "kiem_tra_link_ngoai": False,
            }
            st.caption("Chế độ nhanh (dùng cho lần đầu quét site lớn hoặc sau mỗi đợt đăng bài / sửa cấu trúc): Quét đầy đủ HTML, On-page, Schema, Liên kết nội bộ, lỗi 404 & CSS/JS · Tạm bỏ Ảnh & Link ngoài (có thể bấm **Quét bổ sung** bất kỳ lúc nào).")
        elif sel_preset == opt_presets[1]:
            scan_opts = {
                "tim_them_theo_link_noi_bo": bool(q_cfg_cur.get("tim_them_theo_link_noi_bo", True)),
                "kiem_tra_anh": True,
                "kiem_tra_tai_nguyen": True,
                "kiem_tra_link_ngoai": True,
            }
        else:
            oc1, oc2, oc3, oc4 = st.columns(4)
            o_disc = oc1.checkbox("Dò thêm trang theo link nội bộ", value=bool(q_cfg_cur.get("tim_them_theo_link_noi_bo", True)), key="sc-opt-disc")
            o_img = oc2.checkbox("Kiểm tra dung lượng & lỗi Ảnh (tốn thời gian nhất)", value=not is_first_scan and bool(q_cfg_cur.get("kiem_tra_anh", True)), key="sc-opt-img")
            o_res = oc3.checkbox("Kiểm tra file CSS / JS", value=bool(q_cfg_cur.get("kiem_tra_tai_nguyen", True)), key="sc-opt-res")
            o_ext = oc4.checkbox("Kiểm tra link ra ngoài", value=not is_first_scan and bool(q_cfg_cur.get("kiem_tra_link_ngoai", True)), key="sc-opt-ext")
            scan_opts = {
                "tim_them_theo_link_noi_bo": o_disc,
                "kiem_tra_anh": o_img,
                "kiem_tra_tai_nguyen": o_res,
                "kiem_tra_link_ngoai": o_ext,
            }
            skipped_lbl = [lbl for k_, lbl in [("kiem_tra_anh", "Ảnh"), ("kiem_tra_tai_nguyen", "CSS/JS"), ("kiem_tra_link_ngoai", "Link ngoài")] if not scan_opts[k_]]
            if skipped_lbl:
                st.caption(f"Đang tạm bỏ qua: **{', '.join(skipped_lbl)}** — sau khi quét xong sẽ có nút **Quét bổ sung** để kiểm tra nốt bất kỳ lúc nào.")

        b1, b2, b3 = st.columns([1.15, 1.05, 1.8])
        note = b3.text_input("Ghi chú cho lần quét (tuỳ chọn)", key="scan-note", label_visibility="collapsed",
                             placeholder="Ghi chú (tuỳ chọn), vd. sau upload bảng giá")
        if b1.button("Quét toàn bộ site", type="primary", width="stretch",
                     help="Quét mọi URL trong sitemap (+ link nội bộ nếu bật) theo phạm vi đã chọn ở trên"):
            run_id, _, _ = do_scan(site, "full", ghi_chu=note, tuy_chon=scan_opts)
            cached_decay.clear()
            cached_phan_tich_cum.clear()
            st.toast(f"Đã quét xong (lần #{run_id}) – xem Tổng quan / Vấn đề")
            st.rerun()
        if b2.button("Kiểm tra nhanh (trang chính)", width="stretch",
                     help="Dùng sau khi upload: chỉ quét các trang chính trong cau-hinh.yaml rồi so với lần quét trước"):
            run_id, _, _ = do_scan(site, "nhanh", ghi_chu=note, tuy_chon=scan_opts)
            st.toast(f"Đã kiểm tra xong (lần #{run_id})")
            st.rerun()

    # Khung nhắc & nút Quét bổ sung ngay nếu bản quét mới nhất còn hạng mục chưa kiểm tra
    TEN_PHAN_BS = {"anh": "Ảnh (lỗi 404 & dung lượng)", "tai_nguyen": "File CSS / JS", "link_ngoai": "Link ra ngoài"}
    if runs:
        latest_r_full = cached_run(runs[0]["id"])
        tt_latest = trang_thai_phan_quet(latest_r_full)
        if tt_latest["con_thieu"]:
            with st.container(border=True, key="card-scan-bosung"):
                bs1, bs2 = st.columns([2.6, 1.4], vertical_alignment="center")
                thieu_str = ", ".join(TEN_PHAN_BS[m] for m in tt_latest["con_thieu"])
                bs1.markdown(
                    f"**Bổ sung hạng mục chưa quét cho bản mới nhất (#{runs[0]['id']} · {ngay_than_thien(runs[0]['started'])})**  \n"
                    f"<span class='hdr-muted'>Bản quét này chưa kiểm tra: <b>{html_escape(thieu_str)}</b>. "
                    f"Bạn có thể quét bổ sung ngay vào đúng bản #{runs[0]['id']} mà không cần tải lại các trang HTML.</span>",
                    unsafe_allow_html=True,
                )
                pick_bs = bs1.pills(
                    "Chọn phần muốn quét bổ sung",
                    tt_latest["con_thieu"],
                    default=tt_latest["con_thieu"],
                    selection_mode="multi",
                    format_func=TEN_PHAN_BS.get,
                    key=f"bs-pills-{runs[0]['id']}",
                ) or []
                if bs2.button("Quét bổ sung ngay", type="primary", width="stretch", disabled=not pick_bs, key=f"bs-btn-{runs[0]['id']}"):
                    do_scan_bo_sung(runs[0]["id"], cac_phan=pick_bs)
                    cached_decay.clear()
                    cached_phan_tich_cum.clear()
                    st.toast(f"Đã quét bổ sung xong cho bản #{runs[0]['id']}!")
                    st.rerun()
    with st.expander("Quét danh sách URL – sau khi sửa vài trang"):
        huong_dan("Dán tối đa 50 URL (mỗi dòng một URL hoặc đường dẫn /…). Công cụ quét riêng các trang này, lưu thành "
                   "một bản quét kiểu **Danh sách URL** trong lịch sử, so với lần quét toàn bộ gần nhất và **tự động cập nhật "
                   "trạng thái mới nhất của các URL này vào bản quét toàn site hiện tại & Báo cáo Ngày**.")
        ltxt = st.text_area("Danh sách URL", key="scan-list", height=120, label_visibility="collapsed",
                            placeholder=f"{ACTIVE_BASE}/bang-gia/\n/blog/bai-vua-sua/")
        l_ok, l_bad = parse_url_list(ltxt or "", cfg["sites"][site]["base"])
        if l_bad:
            st.warning(f"Bỏ qua {len(l_bad)} dòng không thuộc website đang chọn: " + ", ".join(l_bad[:5]))
        if st.button(f"Quét {min(len(l_ok), 50)} URL", disabled=not l_ok, key="scan-list-btn"):
            base_ = cfg["sites"][site]["base"].rstrip("/")
            lfull_before = next((r for r in runs if r["mode"] == "full"), None)
            rid_, lrun_new, _ = do_scan(site, "url", urls=[base_ + x for x in l_ok[:50]], ghi_chu=note, cap_nhat_full=False)
            if lfull_before:
                ch_, moi_, het_ = compare_runs(lfull_before["id"], rid_)
                st.session_state["scan-list-diff"] = {
                    "rid": rid_,
                    "full_id": lfull_before["id"],
                    "ch": ch_,
                    "moi": moi_,
                    "het": het_,
                }
                cap_nhat_url_vao_ban_quet_full(site, lrun_new, target_run_id=lfull_before["id"])
                cached_run.clear()
                run_counts.clear()
            st.session_state["scan-list-res"] = rid_
            st.toast(f"Đã quét & cập nhật trạng thái mới nhất cho {min(len(l_ok), 50)} URL (lần #{rid_})")
            st.rerun()
        lres = st.session_state.get("scan-list-res")
        lfull = next((r for r in runs if r["mode"] == "full" and (not lres or r["id"] < lres)), None)
        if lres and lfull and any(r["id"] == lres for r in runs):
            saved_diff = st.session_state.get("scan-list-diff")
            if saved_diff and saved_diff.get("rid") == lres:
                ch_, moi_, het_ = saved_diff["ch"], saved_diff["moi"], saved_diff["het"]
            else:
                ch_, moi_, het_ = compare_runs(lfull["id"], lres)
            _lr_meta = next(r for r in runs if r["id"] == lres)
            st.markdown(f"**Kết quả:** {md_escape(ten_ban_quet(_lr_meta, ngan=True))}  \n"
                        f"so với {md_escape(ten_ban_quet(lfull, ngan=True))} · **Đã cập nhật trạng thái mới vào bản quét #{lfull['id']} & Báo cáo Ngày**  \n"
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
               "luôn giữ bản có ghi chú và 2 bản mới nhất.\n\n**Tick ô đầu dòng** để xem vấn đề / ghi chú / xoá.",
            tom_tat="Tick ô đầu dòng để xem vấn đề, ghi chú hoặc xoá bản quét.")
    if not runs:
        st.info("Chưa có lần quét nào.")
        st.stop()
    def _nhan_pham_vi_run(r_row):
        try:
            mj = json.loads(r_row.get("meta_json") or "{}")
        except (TypeError, ValueError):
            mj = {}
        dq = mj.get("da_quet")
        if not isinstance(dq, dict):
            return "Đầy đủ"
        mode_r = r_row.get("mode", "full")
        thieu = []
        if not dq.get("anh", True):
            thieu.append("Ảnh")
        if mode_r in ("full", "nhanh") and not dq.get("tai_nguyen", True):
            thieu.append("CSS/JS")
        if mode_r == "full" and not dq.get("link_ngoai", True):
            thieu.append("Link ngoài")
        return "Đầy đủ" if not thieu else f"Chưa quét: {', '.join(thieu)}"

    hcnt = {r["id"]: run_counts(r["id"]) for r in runs}
    hdf = pd.DataFrame([{
        "Bản quét": ngay_than_thien(r["started"]), "Ai chạy": {"tu_dong": "Tự động", "thu_cong": "Bấm tay"}.get(
            r.get("nguon"), ""),
        "Kiểu": {"full": "Toàn site", "nhanh": "Kiểm tra nhanh", "url": "Danh sách URL"}.get(r["mode"], r["mode"]),
        "Phạm vi": _nhan_pham_vi_run(r),
        "URL": r["n_pages"],
        "🔴 Lỗi": hcnt[r["id"]]["loi"], "🟡 Cảnh báo": hcnt[r["id"]]["canh_bao"],
        "🔵 Ghi nhận": hcnt[r["id"]]["thong_tin"],
        "Ghi chú": r.get("ghi_chu") or "", "Số": f"#{r['id']}",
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
                sel_run_full = cached_run(sel[0]["id"])
                tt_sel = trang_thai_phan_quet(sel_run_full)
                if tt_sel["con_thieu"]:
                    thieu_sel_lbl = ", ".join(TEN_PHAN_BS[m] for m in tt_sel["con_thieu"])
                    if a1.button(f"Quét bổ sung ({len(tt_sel['con_thieu'])} phần)", width="stretch", key=f"hist-bs-{sel[0]['id']}",
                                 help=f"Quét bổ sung: {thieu_sel_lbl}"):
                        do_scan_bo_sung(sel[0]["id"], cac_phan=tt_sel["con_thieu"])
                        cached_decay.clear()
                        cached_phan_tich_cum.clear()
                        st.toast(f"Đã quét bổ sung xong cho bản #{sel[0]['id']}!")
                        st.rerun()
                with a3:
                    txt = st.text_input("Ghi chú (để trống = bỏ ghi chú; bản có ghi chú không bị tự dọn)",
                                        value=sel[0].get("ghi_chu") or "", key=f"note-{sel[0]['id']}")
                    if st.button("Lưu ghi chú", key="note-save"):
                        store.set_note(sel[0]["id"], txt)
                        cached_run.clear()
                        st.rerun()
            sure = a2.checkbox(f"Chắc chắn xoá {len(sel)} bản", key="del-sure")
            if a2.button(f"Xoá {len(sel)} bản", type="primary", disabled=not sure, width="stretch"):
                store.delete_runs([r["id"] for r in sel])
                cached_run.clear()
                run_counts.clear()
                cached_decay.clear()
                cached_phan_tich_cum.clear()
                st.session_state.pop("del-sure", None)
                st.toast(f"Đã xoá {len(sel)} lần quét")
                st.rerun()
    with st.expander("Dọn theo quy tắc lưu trữ & Thu gọn dung lượng cơ sở dữ liệu"):
        plan = store.prune_plan(pol)
        db_st = store.db_storage_stats(pol)
        keep_src_d = int(pol.get("giu_ma_nguon_ngay", 10) or 10)
        st.caption(
            f"Dung lượng `seo.db` hiện tại: **{db_st['total_mb']:.1f} MB** · "
            f"Mã HTML & văn bản thô đang giữ ở **{db_st['src_runs']}** bản quét (**{db_st['src_mb']:.1f} MB**, quy tắc: giữ **{keep_src_d} ngày** gần nhất) · "
            f"Có thể giải phóng khoảng **~{db_st['estimated_save_mb']:.1f} MB**."
        )
        if not plan and db_st["estimated_save_mb"] < 0.5:
            st.success("Cơ sở dữ liệu đang gọn nhẹ, không có bản quét hay vùng trống dư thừa nào cần dọn.")
        else:
            if plan:
                st.markdown(f"Theo quy tắc, **{len(plan)} bản quét cũ** sẽ bị xoá:")
                st.markdown("\n".join(f"- {md_escape(run_label(r))}" for r in plan[:50]))
            if db_st["cleanable_src_runs"]:
                st.markdown(
                    f"Có **{db_st['cleanable_src_runs']} bản quét cũ (> {keep_src_d} ngày)** có thể dọn bớt mã HTML thô "
                    "(vẫn giữ nguyên 100% lịch sử vấn đề, chỉ số trang, báo cáo và so sánh thay đổi)."
                )
            if st.button("Dọn lưu trữ & Thu gọn dung lượng DB ngay", type="primary", key="qls-compact-db-btn"):
                res_cp = store.compact_db(pol, delete_old_runs=True, run_vacuum=True)
                cached_run.clear()
                run_counts.clear()
                cached_decay.clear()
                cached_phan_tich_cum.clear()
                st.toast(
                    f"Đã thu gọn DB: {res_cp['before_mb']:.1f} MB → {res_cp['after_mb']:.1f} MB "
                    f"(giảm {res_cp['saved_mb']:.1f} MB)"
                )
                st.rerun()
    if site == "live":
        tieu_de("Lịch tự động", sub=True, guide="Lịch Windows chạy mỗi sáng: quét website, index URL mới, lấy số liệu "
                "Google; đầu tuần thêm Search Console 28 ngày, index mọi URL, tốc độ trang chính; đầu tháng tốc độ toàn "
                "bộ trang; ngày 3 báo cáo tháng. Đổi giờ ở Cài đặt › Lịch & lưu trữ.")
        auto_panel("auto-qls")
        nguon_dong_cuoi("scan")
    _db_sz_mb = (store.DB_PATH.stat().st_size / 1048576) if store.DB_PATH.exists() else 0.0
    st.caption(f"Dữ liệu lưu tại {store.DB_PATH} ({_db_sz_mb:.1f} MB)  \n"
               f"Báo cáo Excel tại {REPORT_DIR}")

# ============================================================== Vấn đề
elif page in ("🧩 Vấn đề", "Vấn đề"):
    tieu_de("Vấn đề", "Mọi vấn đề của một bản quét, chia nhóm Technical / On-page / Liên kết / Quy tắc riêng. "
                      "**Bấm tên vấn đề** để mở báo cáo nhanh (vì sao, cách sửa, danh sách URL, chấp nhận / bỏ qua).\n\n"
                      "Hreflang xem ở tab **VI ↔ EN**, tốc độ ở mục **Tốc độ**.")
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
elif page in ("🌐 VI ↔ EN", "VI ↔ EN"):
    tieu_de("VI ↔ EN & Hreflang", "Kiểm tra khai báo `hreflang` đa ngôn ngữ / đa vùng và đối chiếu trang tiếng Việt ↔ tiếng Anh.\n\n"
                                  "- **Song ngữ VI ↔ EN**: ghép cặp trang Việt – Anh, kiểm tra chênh lệch độ dài / index / schema và theo dõi kế hoạch dịch.\n"
                                  "- **Website 1 ngôn ngữ (Thuần Việt / Thuần Anh) hoặc đa thị trường (VD: US + AU)**: không báo lỗi giả thiếu bản dịch; nếu có dùng thẻ `hreflang` theo vùng (`en-us`, `en-au`, `x-default`…) công cụ vẫn kiểm tra tự trỏ, hai chiều và đích 200.")
    full_runs = [r for r in runs if r["mode"] == "full"]
    if not full_runs:
        st.info("Chưa có lần quét toàn bộ site.")
        st.stop()
    with st.container(key="loc-vien"):
        vr = st.selectbox("Bản quét", full_runs, format_func=run_label, key="vien-run")
    run = cached_run(vr["id"])
    ml_iss = [i for i in vd.loc(run["issues"]) if vd.thong_tin(i)["nhom"] == "Đa ngôn ngữ"]
    if not la_da_ngon_ngu(cfg, run):
        ten_nn = "Tiếng Anh (English)" if che_do_ngon_ngu(cfg, run) == "en" else "Tiếng Việt"
        reg_rows = regional_rows(run)
        k = st.columns(3)
        k[0].metric("Ngôn ngữ chính của site", ten_nn)
        k[1].metric("Trang có khai báo hreflang", len(reg_rows))
        k[2].metric("Vấn đề hreflang / thẻ lang", len(ml_iss))
        if ml_iss:
            prev_full = next((r for r in full_runs if r["id"] < vr["id"]), None)
            prev_ml = [i for i in vd.loc(cached_run(prev_full["id"])["issues"]) if vd.thong_tin(i)["nhom"] == "Đa ngôn ngữ"] \
                if prev_full else None
            render_types([t for t in vd.tong_hop(ml_iss, prev_ml) if t["so_url"] or t["het"]], "vien-single",
                         nguon=f"bản quét {ten_ban_quet(vr, ngan=True)}")
        if reg_rows:
            st.markdown("**Danh sách khai báo Hreflang đa vùng trên website** (VD: `en-us`, `en-au`, `x-default`…)")
            show_table(pd.DataFrame(reg_rows), "vien-regional")
        elif not ml_iss:
            st.info(
                f"Dự án này đang vận hành **1 ngôn ngữ duy nhất ({ten_nn})** và không dùng thẻ `hreflang` đa vùng — "
                "công cụ đã tự động tắt cảnh báo thiếu bản dịch và ẩn các bộ lọc ngôn ngữ thừa.\n\n"
                "- **Nếu nhắm nhiều thị trường cùng ngôn ngữ (VD: Mỹ `US` và Úc `AU` chung 1 bộ URL)**: không bắt buộc gắn `hreflang`; "
                "bạn có thể chọn gộp `🇺🇸 Mỹ · 🇦🇺 Úc` (hoặc tách 2 bộ riêng) trong mục **Từ khoá**, **Theo dõi URL** và **Search Console › Chuyên sâu › Thị trường**.\n"
                "- **Nếu triển khai URL riêng theo vùng (VD: `/` cho `en-us` và `/au/` cho `en-au`)**: gắn thẻ `hreflang` 2 chiều, công cụ sẽ tự động kiểm tra và hiển thị bảng đối chiếu tại đây."
            )
        st.stop()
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
elif page in ("📄 Danh sách URL", "Danh sách URL"):
    tieu_de("Danh sách URL", "Mọi URL của một lần quét. Chọn **bộ xem có sẵn** để lấy ngay danh sách trang cần làm một việc "
               "(vd. thiếu meta description), mở **Tìm trong mã nguồn & nội dung** để tìm chữ / regex trên toàn site, "
               "hoặc mở **Lọc thêm & chọn cột** để lọc theo loại trang / ngôn ngữ / chọn cột. Bấm một dòng để xem đầy đủ, "
               "tải Excel đúng danh sách đang xem.")
    if not runs:
        st.info("Chưa có lần quét nào.")
        st.stop()
    ids = [r["id"] for r in runs]
    if st.session_state.get("ds-run") not in ids:
        st.session_state["ds-run"] = next((r["id"] for r in runs if r["mode"] == "full"), ids[0])
    _loc = st.container(key="loc-ds")
    _top_c1, _top_c2, _top_c3 = _loc.columns([1.8, 1.9, 1.5])
    rid = _top_c1.selectbox("Bản quét", ids, format_func=lambda i: run_label(next(r for r in runs if r["id"] == i)),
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
        "Ảnh thiếu alt / lỗi / nặng": (by_codes({"anh-thieu-alt", "anh-alt-rong", "anh-loi", "anh-nang",
                                                 "anh-lcp-lazy", "anh-thieu-kich-thuoc", "anh-dinh-dang-cu"}), None,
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
    if st.session_state.get("ds-view") not in PRESET:
        st.session_state["ds-view"] = "Tất cả URL"
    view = _top_c2.selectbox("Bộ xem có sẵn", list(PRESET), key="ds-view",
                             format_func=lambda n: f"{n} ({counts[n]})") or "Tất cả URL"
    f_q = _top_c3.text_input("Tìm nhanh URL / Title / Meta / H1", key="ds-q",
                             placeholder="Gõ hoặc dán URL đầy đủ...")
    # Chỉ hiển thị các nút bấm nhanh (pills) cho những bộ xem thực sự có URL (> 0) trên 1 dòng gọn gàng
    active_presets = [n for n in PRESET if n == "Tất cả URL" or counts[n] > 0 or n == view]
    if len(active_presets) > 1:
        def _sync_ds_chip():
            picked = st.session_state.get("ds-view-chip")
            if picked and picked in PRESET:
                st.session_state["ds-view"] = picked
        st.session_state["ds-view-chip"] = view
        _loc.pills("Bộ lọc nhanh", active_presets, selection_mode="single", wrap=True, key="ds-view-chip",
                   label_visibility="collapsed", format_func=lambda n: f"{n} ({counts[n]})",
                   on_change=_sync_ds_chip)
    set_pref("ds_bo_xem", view)
    fn, mask, cols = PRESET[view]
    vdf = df.copy()
    if fn:
        vdf["Vấn đề"] = vdf["URL"].map(lambda u: " · ".join(dict.fromkeys(i["mo_ta"] for i in fn(u))))
        vdf = vdf[vdf["Vấn đề"] != ""]
        cols = cols + ["Vấn đề"]
    elif mask is not None:
        vdf = vdf[mask]

    # ---- Khung tìm kiếm toàn văn trong mã nguồn & nội dung + lưu nhanh thành quy tắc ----
    from seo import tim_ma_nguon as tmn
    src_match_urls = None
    with _loc.expander("Tìm trong mã nguồn & nội dung (tìm chữ / regex toàn site & lưu thành quy tắc)"):
        s1, s2, s3 = st.columns([2.2, 2.2, 0.9], vertical_alignment="bottom")
        src_q = s1.text_input("Cụm từ hoặc biểu thức (Regex) cần tìm", key="ds-src-q",
                              placeholder="VD: khuyến mãi cũ, năm 2024, gtag, wp-content/...")
        src_scopes = s2.multiselect("Phạm vi tìm", list(tmn.PHAM_VI_TIM),
                                    default=["noi_dung", "title", "meta", "schema"],
                                    format_func=tmn.PHAM_VI_TIM.get, key="ds-src-scopes")
        src_rx = s3.checkbox("Dạng Regex", value=False, key="ds-src-rx",
                             help="Bật để tìm bằng biểu thức chính quy (ví dụ: \\b2024\\b|phiên\\s*bản\\s*cũ)")
        u1, u2, u3 = st.columns([1.5, 1.5, 1.5], vertical_alignment="bottom")
        src_only = u1.text_input("Chỉ áp dụng URL khớp mẫu (tuỳ chọn)", key="ds-src-only", placeholder="VD: ^/blog/")
        src_skip = u2.text_input("Loại trừ URL khớp mẫu (tuỳ chọn)", key="ds-src-skip", placeholder="VD: ^/en/")
        src_filter_tbl = u3.checkbox("Lọc luôn bảng URL bên dưới theo kết quả", value=True, key="ds-src-filter")
        if src_q.strip():
            res_src = tmn.tim_trong_ban_quet(run, src_q, pham_vi=src_scopes, dung_regex=src_rx,
                                             chi_url=src_only, tru_url=src_skip)
            if res_src["loi"]:
                st.error(res_src["loi"])
            else:
                if not res_src["co_html_tho"] and ("noi_dung" in src_scopes or "html" in src_scopes):
                    st.caption("Bản quét này được tạo trước khi nâng cấp lưu toàn văn HTML nên đang tìm trên "
                               "Title, Meta, H1, 150 chữ mở bài, chữ neo, alt ảnh, Schema và danh sách link/ảnh. "
                               "Từ lần quét mới tiếp theo sẽ lưu trọn vẹn 100% chữ & mã nguồn HTML.")
                kq_list = res_src["ket_qua"]
                if kq_list:
                    st.success(f"Tìm thấy **{len(kq_list)}** trang có chứa `{src_q.strip()}`.")
                    show_table(pd.DataFrame(kq_list), "ds-src-tbl", height=min(40 + 35 * len(kq_list), 320))
                    if src_filter_tbl:
                        src_match_urls = res_src["url_khop"]
                else:
                    st.info(f"Không có trang nào chứa `{src_q.strip()}` trong phạm vi đã chọn.")
                    if src_filter_tbl:
                        src_match_urls = set()

                with st.popover("Lưu thành Quy tắc nội dung tự động"):
                    st.caption("Lưu cụm từ này vào **Cài đặt › Quy tắc nội dung** để tự động kiểm tra ở mọi lần quét sau.")
                    r_ten = st.text_input("Tên quy tắc *", value=f"Canh cụm từ: {src_q.strip()[:40]}", key="ds-rule-ten")
                    r_muc = st.selectbox("Mức độ cảnh báo", list(MUC_DO_TEN), format_func=MUC_DO_TEN.get,
                                         index=1, key="ds-rule-muc")
                    if st.button("Lưu vào Cài đặt", type="primary", width="stretch", key="ds-rule-save"):
                        ok_r, msg_r = tmn.them_quy_tac_noi_dung(
                            ten=r_ten, cum_tu=src_q, pham_vi=src_scopes, muc_do=r_muc,
                            chi_url=src_only, tru_url=src_skip, dung_regex=src_rx
                        )
                        if ok_r:
                            st.success(msg_r)
                        else:
                            st.error(msg_r)

    all_cols = list(vdf.columns)
    with _loc.expander("Lọc thêm & chọn cột"):
        if la_da_ngon_ngu(cfg, run):
            f1, f2, f3 = st.columns([3, 1.4, 1.6])
            f_loai = f1.multiselect("Loại trang", LOAI, placeholder="Tất cả loại", key="ds-loai")
            f_lang = f2.pills("Ngôn ngữ", ["VI", "EN"], wrap=True, selection_mode="multi", key="ds-lang") or []
            f_idx = f3.pills("Index", ["index", "noindex"], wrap=True, selection_mode="multi", key="ds-idx") or []
        else:
            f1, f3 = st.columns([3.4, 1.8])
            f_loai = f1.multiselect("Loại trang", LOAI, placeholder="Tất cả loại", key="ds-loai")
            f_lang = []
            f_idx = f3.pills("Index", ["index", "noindex"], wrap=True, selection_mode="multi", key="ds-idx") or []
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
    if src_match_urls is not None:
        vdf = vdf[vdf["URL"].isin(src_match_urls)]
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
    show_table(vdf, "ds", height=min(40 + 35 * max(len(vdf), 1), 560), empty="Không có URL nào khớp – việc này đã ổn.")
    if len(vdf):
        buf = io.BytesIO()
        vdf.to_excel(buf, index=False)
        st.download_button("Tải danh sách đang xem (Excel)", buf.getvalue(),
                           f"danh-sach-url-{rid}-{datetime.now():%Y%m%d-%H%M}.xlsx", key="ds-xlsx")

# ============================================================== Kết quả quét
elif page in ("📋 Kết quả chi tiết", "Kết quả chi tiết", "Chi tiết kỹ thuật"):
    tieu_de("Chi tiết kỹ thuật", "Dữ liệu từng mặt của một bản quét: ảnh, schema (JSON-LD), chuyển hướng & sitemap, "
            "cấu trúc (độ sâu, gần trùng), CSS/JS & link ngoài.\n\nDanh sách vấn đề ở tab **Vấn đề**.")
    if not runs:
        st.info("Chưa có lần quét nào.")
        st.stop()
    with st.container(key="loc-ct"):
        chosen = st.selectbox("Bản quét", runs, format_func=run_label)
    run = cached_run(chosen["id"])
    tt_ct = trang_thai_phan_quet(run)
    t3, t5, t4, t6, t7 = st.tabs(["Ảnh", "Schema", "Chuyển hướng & sitemap", "Cấu trúc", "CSS/JS & link ngoài"])
    with t3:
        huong_dan("Kiểm toán toàn bộ ảnh trên website: dung lượng, định dạng (`WebP`/`AVIF` hay `JPG`/`PNG` cũ), "
                  "thuộc tính `alt`, `width`/`height` (tránh nhảy bố cục CLS) và ảnh đầu trang gắn `loading=\"lazy\"` (chậm LCP).\n\n"
                  "Bấm vào bất kỳ dòng ảnh nào trong bảng để **xem hình ảnh thực tế** kèm **danh sách các trang chứa ảnh đó** (bấm mở trang hoặc nhảy sang Hồ sơ trang).")
        if not tt_ct["anh"]:
            st.info(f"Bản quét #{run['id']} đã tạm bỏ qua bước kiểm tra dung lượng & lỗi Ảnh để rút ngắn thời gian quét lần đầu.")
            if st.button(f"Quét bổ sung Ảnh cho bản #{run['id']} ngay", type="primary", key=f"ct-bs-anh-{run['id']}"):
                do_scan_bo_sung(run["id"], cac_phan=["anh"])
                cached_decay.clear()
                cached_phan_tich_cum.clear()
                st.toast(f"Đã quét bổ sung Ảnh xong cho bản #{run['id']}!")
                st.rerun()
        img_df = images_table(run)
        img_issues = [i for i in run["issues"] if i["nhom"] == "Ảnh"]
        if not img_df.empty and "Đánh giá SEO" in img_df.columns:
            ic1, ic2, ic3, ic4 = st.columns([1, 1, 1, 2.2], vertical_alignment="bottom")
            ic1.metric("Tổng số ảnh", len(img_df))
            ic2.metric("Đạt chuẩn", int((img_df["Đánh giá SEO"] == "✅ Chuẩn").sum()))
            ic3.metric("Cần lưu ý", int((img_df["Đánh giá SEO"] != "✅ Chuẩn").sum()))
            f_img = ic4.pills("Lọc nhanh", ["Tất cả", "Cần lưu ý", "Nặng / Định dạng cũ", "Thiếu alt / kích thước"],
                              default="Tất cả", key="img-filter-pill") or "Tất cả"
            if f_img == "Cần lưu ý":
                img_df = img_df[img_df["Đánh giá SEO"] != "✅ Chuẩn"]
            elif f_img == "Nặng / Định dạng cũ":
                img_df = img_df[img_df["Đánh giá SEO"].str.contains("Nặng|WebP|Lỗi", regex=True)]
            elif f_img == "Thiếu alt / kích thước":
                img_df = img_df[img_df["Đánh giá SEO"].str.contains("alt|width|lazy", regex=True)]
        sel_img = show_table(img_df, "images", height=440, return_selected=True, hint=False)
        if sel_img is not None:
            img_path = str(sel_img["Ảnh"])
            base_u = run.get("base", ACTIVE_BASE).rstrip("/")
            full_img_url = img_path if img_path.startswith("http") else (base_u + img_path)
            # Tìm tất cả các trang trong bản quét có chứa ảnh này
            pages_using = []
            for p_rec in sorted((run.get("pages") or {}).values(), key=lambda x: x.get("path", "")):
                for im in p_rec.get("images") or []:
                    im_src = im.get("src") or ""
                    if im_src == full_img_url or urlparse(im_src).path == img_path:
                        pages_using.append((p_rec, im))
                        break
            with st.container(border=True, key="card-img-preview"):
                pv1, pv2 = st.columns([1.2, 2.6])
                with pv1:
                    st.markdown(f"**Xem trước ảnh** · [{md_escape(img_path)} ↗]({full_img_url})")
                    st.html(f'<div style="background:repeating-conic-gradient(#e2e8f0 0% 25%, #ffffff 0% 50%) 50% / 16px 16px;'
                            f'border:1px solid var(--hdr-line);border-radius:8px;padding:10px;text-align:center">'
                            f'<img src="{html_escape(full_img_url)}" style="max-width:100%;max-height:240px;object-fit:contain;border-radius:4px" '
                            f'alt="{html_escape(img_path)}"></div>')
                    st.caption(f"Mã: **{sel_img['Mã']}** · Dung lượng: **{sel_img['Dung lượng (KB)'] or '–'} KB** · "
                               f"Loại: **{sel_img['Loại']}** · {sel_img['Đánh giá SEO']}")
                with pv2:
                    st.markdown(f"**Trang chứa ảnh này ({len(pages_using)} trang):**")
                    if not pages_using:
                        st.caption("Không tìm thấy trang chứa ảnh này trong bản quét.")
                    else:
                        use_rows = []
                        for p_rec, im in pages_using:
                            p_p = p_rec.get("path") or "/"
                            use_rows.append({
                                "Trang": p_p,
                                "Title trang": p_rec.get("title") or "",
                                "Alt trên trang": im.get("alt") if im.get("co_alt") else "⚠ KHÔNG CÓ ALT",
                                "Width / Height": ("Có" if im.get("co_kich_thuoc") else "Thiếu") if "co_kich_thuoc" in im else "–",
                                "Loading": im.get("loading") or "mặc định",
                                "Vị trí": ("Ảnh đầu nội dung (LCP)" if im.get("vi_tri_anh") == 1
                                           else ("Nội dung" if im.get("trong_main") else "Ngoài nội dung")),
                            })
                        show_table(pd.DataFrame(use_rows), "img-pages-use", height=min(45 + 35 * len(use_rows), 260))
        else:
            st.caption("Bấm vào một dòng ảnh bất kỳ trong bảng trên để **xem hình ảnh trực tiếp** và **danh sách các trang chứa ảnh đó**.")
        if img_issues:
            with st.expander(f"Xem theo trang có vấn đề về ảnh ({len(img_issues)} mục)"):
                show_issues(img_issues, "img-iss", default_levels=("loi", "canh_bao", "thong_tin"))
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
        thieu_t7 = [x for x in ("tai_nguyen", "link_ngoai") if not tt_ct.get(x, True)]
        if thieu_t7:
            ten_t7 = ", ".join({"tai_nguyen": "File CSS/JS", "link_ngoai": "Link ra ngoài"}[x] for x in thieu_t7)
            st.info(f"Bản quét #{run['id']} chưa kiểm tra: **{ten_t7}**.")
            if st.button(f"Quét bổ sung {ten_t7} cho bản #{run['id']} ngay", type="primary", key=f"ct-bs-res-{run['id']}"):
                do_scan_bo_sung(run["id"], cac_phan=thieu_t7)
                cached_decay.clear()
                cached_phan_tich_cum.clear()
                st.toast(f"Đã quét bổ sung {ten_t7} xong cho bản #{run['id']}!")
                st.rerun()
        if not res and not ext:
            if not thieu_t7:
                st.info("Lần quét này chưa có dữ liệu CSS/JS và link ngoài.")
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
                "Loại": i["kind"].upper(), "Mã": i["status"], "KB": round(i["bytes"] / 1024) if i["bytes"] else None,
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
elif page in ("🔎 Hồ sơ trang", "Hồ sơ trang"):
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

    is_bilingual_hs = la_da_ngon_ngu(cfg, run)
    with st.container(key="loc-hs-chon"):
        nho_widget("hs-q", "")
        nho_widget("hs-loai", [])
        if is_bilingual_hs:
            nho_widget("hs-lang", [])
            c1, c2, c3 = st.columns([2.6, 2, 1.1])
            q = luu_widget("hs-q", c1.text_input("Dán URL hoặc gõ một phần đường dẫn", key="hs-q",
                                                 placeholder=f"{ACTIVE_BASE}/bang-gia/  hoặc  bang-gia"))
            f_loai = luu_widget("hs-loai", c2.multiselect("Loại trang", LOAI, key="hs-loai", placeholder="Tất cả loại"))
            f_lang = luu_widget("hs-lang", c3.pills("Ngôn ngữ", ["vi", "en"], selection_mode="multi", format_func=str.upper, key="hs-lang") or [])
        else:
            c1, c2 = st.columns([2.8, 2.2])
            q = luu_widget("hs-q", c1.text_input("Dán URL hoặc gõ một phần đường dẫn", key="hs-q",
                                                 placeholder=f"{ACTIVE_BASE}/...  hoặc  từ khoá đường dẫn"))
            f_loai = luu_widget("hs-loai", c2.multiselect("Loại trang", LOAI, key="hs-loai", placeholder="Tất cả loại"))
            f_lang = []
        qs = (q or "").strip()
        qp = (urlparse(qs).path or "/") if qs.startswith(("http://", "https://")) else qs
        opts = [p for p in all_paths if (not f_loai or loai_trang(p) in f_loai) and (not f_lang or ngon_ngu(p, cfg=cfg, run=run) in f_lang)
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
            dat_chon_id("hs-path", qp, "trang_dang_xem")
        st.session_state["hs-q-last"] = qs
        path = chon_id_co_nho(
            f"Trang ({len(opts)} trang khớp)" if (f_loai or f_lang or qp) else "Trang",
            opts, "hs-path", pref_key="trang_dang_xem", nav_step=True,
            format_func=lambda x: f"{x}   ·   {loai_trang(x)}",
        )

    rec = recs[path]
    own = vd.loc([i for i in run["issues"] if i["url"] == path])
    cnt_i = Counter(i["muc_do"] for i in own)
    twin = None
    if is_bilingual_hs:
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
    twin_note = (
        (f" · bản {'EN' if ngon_ngu(path, cfg=cfg, run=run) == 'vi' else 'VI'}: **{twin}**" if twin else " · chưa có bản ngôn ngữ còn lại")
        if is_bilingual_hs else ""
    )
    a1.caption(f"{loai_trang(path)}{twin_note} · [mở trang trên web ↗]({base}{path})  \nBản quét: {ten_ban_quet(full_runs[0], ngan=True)}")
    if a2.button("Kiểm tra lại ngay", width="stretch", key="hs-live-btn",
                 help="Tải lại trang này ngay bây giờ, đối chiếu trước/sau và tự động cập nhật trạng thái mới nhất vào bản quét toàn site & Báo cáo Ngày"):
        old_rec_snap = copy.deepcopy(rec)
        old_own_snap = copy.deepcopy(own)
        _, lrun_, liss = do_scan(site, "url", urls=[base + path], save=False, cap_nhat_full=True)
        st.session_state["hs-live"] = {"path": path, "luc": datetime.now().isoformat(timespec="seconds"),
                                       "old_rec": old_rec_snap, "old_issues": old_own_snap,
                                       "rec": next(iter(lrun_["pages"].values())), "issues": liss}
        st.toast(f"Đã kiểm tra & cập nhật trạng thái mới nhất của {path} vào bản quét #{full_runs[0]['id']}")
        st.rerun()
    live = st.session_state.get("hs-live")
    if live and live["path"] == path:
        with st.container(border=True, key="card-hs-live"):
            from seo.diff import compare as diff_compare
            old_r = {"mode": "url", "pages": {base + path: live.get("old_rec", rec)}, "issues": live.get("old_issues", own)}
            new_r = {"mode": "url", "pages": {base + path: live["rec"]}, "issues": vd.loc(live["issues"])}
            ch, moi_, het_ = diff_compare(old_r, new_r, cfg.get("trang_co_y_noindex", []))
            st.markdown(f"**Kiểm tra lại lúc {ngay_than_thien(live['luc'])}** · **Đã cập nhật trạng thái mới vào bản quét #{full_runs[0]['id']} & Báo cáo Ngày**  \n"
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
            st.success("Trang không có vấn đề nào.")
        with st.container(border=True, key="card-hs-ov-meta"):
            st.html(
                '<div class="hdr-kv-grid" style="border-top:none;margin-top:0">'
                f'<div class="hdr-kv-row"><div class="hdr-kv-key">Title ({len(rec.get("title") or "")} ký tự)</div>'
                f'<div class="hdr-kv-val">{html_escape(rec.get("title") or "–")}</div></div>'
                f'<div class="hdr-kv-row"><div class="hdr-kv-key">Meta description ({len(rec.get("meta_description") or "")} ký tự)</div>'
                f'<div class="hdr-kv-val">{html_escape(rec.get("meta_description") or "–")}</div></div>'
                f'<div class="hdr-kv-row"><div class="hdr-kv-key">H1</div>'
                f'<div class="hdr-kv-val">{html_escape(" | ".join(rec.get("h1") or []) or "–")}</div></div>'
                '</div>'
            )
    elif tab == "Google":
        if not last:
            st.info("Chưa có dữ liệu Search Console – vào mục Search Console & GA4 bấm Cập nhật.")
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
            anns_hs = render_nhat_ky_seo_expander("hs", url=path, site_code=site, cur_range=cur, last_date=last)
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
                    st.altair_chart(daily_chart(b, "clicks", f"Lượt nhấp theo {u}", annotations=anns_hs), width="stretch")
                with g2:
                    st.altair_chart(daily_chart(b, "impressions", f"Lượt hiển thị theo {u}", annotations=anns_hs), width="stretch")
                with g3:
                    ch_ = daily_chart(pos_rows, "position", f"Vị trí TB theo {u}", reverse=True, fmt=".1f", annotations=anns_hs)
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
            "Từ khoá nào có **trang đích** là trang này (đặt trong Từ khoá › Quản lý bộ từ khoá) được chấm 6 mục, xếp "
            "theo mức quan trọng: H1 · meta description · 100 chữ đầu bài · anchor link nội bộ trỏ về · alt ảnh · không "
            "có trang khác nhắm cùng từ.\n\n✅ có nguyên cụm từ khoá · 🟡 có đủ các chữ nhưng không liền cụm · 🔴 chưa có "
            "· ⚪ chưa có dữ liệu.\n\n**Title và URL chỉ ghi nhận** (🔵) – giữ nguyên title SEO, không đổi URL. "
            "Ô bên dưới để chấm thử một từ khoá bất kỳ cho trang này (không lưu)."))
        st.caption(op_ghi_chu_quet(run))
        cap_ = op_cap_tat_ca()
        gan = sorted({k for k, d in cap_ if (urlparse(d).path if d.startswith("http") else d) == path})
        thu = st.text_input("Chấm thử từ khoá khác", key="hs-op-thu", placeholder="vd. dịch vụ thiết kế website")
        kws_ = gan + ([thu.strip().lower()] if thu.strip() and thu.strip().lower() not in gan else [])
        if not kws_:
            st.info("Chưa có từ khoá nào đặt trang này làm trang đích. Đặt ở Từ khoá › Quản lý bộ từ khoá › "
                    "cột Trang đích, hoặc gõ từ khoá vào ô trên để chấm thử.")
        else:
            own_sibs = {}
            for b_ in tk.list_sets():
                for k_ in tk.list_keywords(b_["id"]):
                    tds_ = tk.parse_trang_dich(k_.get("trang_dich"))
                    if path in tds_:
                        own_sibs.setdefault(k_["tu_khoa"], set()).update(set(tds_) - {path})
            res_ = [op.cham(k_, path, run["pages"],
                            [(ck, cd) for ck, cd in cap_ if not (op.chuan(ck) == op.chuan(k_) and cd in own_sibs.get(k_, set()))])
                    for k_ in kws_]
            if len(res_) > 1:
                show_table(op_bang(res_), "hs-op-bang", hint=False)
            chon_ = kws_[0]
            if len(res_) > 1:
                chon_ = chon_id_co_nho(
                    "Xem chi tiết từ khoá", kws_, "hs-op-chon", nav_step=True,
                    format_func=lambda k_: k_ + ("  (chấm thử)" if k_ not in gan else ""),
                )
            op_chi_tiet(res_[kws_.index(chon_)], "hs-op-ct")

        st.markdown("---")
        tieu_de("Cơ hội đặt Internal Link liên quan tới trang này", sub=True, guide=(
            "Rà soát các đoạn văn nội dung (chưa gắn link) trên toàn website để tìm:\n"
            "- **Các trang khác nên trỏ link về trang này**: bài viết đang nhắc sẵn từ khoá của trang này nhưng chưa đặt link nội dung trỏ về.\n"
            "- **Các cụm từ trong trang này có thể trỏ sang trang đích khác**: từ khoá mục tiêu của trang khác đang xuất hiện trong bài này."))
        _gsc_an_hs = None
        if last:
            try:
                from seo.google_sync import build_data as _bd_hs
                _cur_hs = preset_range("28 ngày", last)
                _gsc_an_hs = analyze(_bd_hs(cfg, _cur_hs, None), cfg, crawl_run=run)
            except Exception:  # noqa: BLE001
                _gsc_an_hs = None
        hs_inc_gsc = st.toggle("Bao gồm cả từ khoá thực tế từ Search Console", value=True, key="hs-il-gsc")
        _ng_hs = ["tu_khoa", "topic_cluster"] + (["gsc"] if hs_inc_gsc else [])
        _il_in = lk.co_hoi_chen_link(run, cfg=cfg, gsc_an=_gsc_an_hs, nguon_chon=_ng_hs, loc_trang_dich=path, limit=50)["co_hoi"]
        _il_all_out = lk.co_hoi_chen_link(run, cfg=cfg, gsc_an=_gsc_an_hs, nguon_chon=_ng_hs, limit=300)["co_hoi"]
        _il_out = [r for r in _il_all_out if r["src_path"] == path][:30]
        st.markdown(f"**Trang khác đang nhắc từ khoá của `{path}` mà chưa đặt link về ({len(_il_in)})**")
        if _il_in:
            show_table(
                internal_link_opps_table(_il_in),
                "hs-il-in",
                column_config={"Trích đoạn câu văn (Ctrl+F trong bài)": st.column_config.TextColumn(width="large")},
            )
        else:
            st.caption("Chưa phát hiện trang nào nhắc từ khoá của trang này mà thiếu link nội dung (hoặc hãy bật thêm công tắc Search Console ở trên).")
        if _il_out:
            st.markdown(f"**Cụm từ có sẵn trong bài `{path}` nên gắn link sang trang đích khác ({len(_il_out)})**")
            show_table(
                internal_link_opps_table(_il_out),
                "hs-il-out",
                column_config={"Trích đoạn câu văn (Ctrl+F trong bài)": st.column_config.TextColumn(width="large")},
            )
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
        render_nhat_ky_seo_expander("hs-tl", url=path, site_code=site, last_date=last)
        tl, n_hist = timeline(path, site)
        st.caption(f"Trang có trong {n_hist} lần quét. Đối chiếu với biểu đồ Google: lượt nhấp tụt có trùng lúc sửa trang không.")
        show_table(pd.DataFrame(tl), "tt-tl", empty="Chưa có thay đổi nào giữa các lần quét.")
    if site == "live":
        nguon_dong_cuoi("hs")

# ============================================================== Liên kết nội bộ
elif page in ("🕸 Liên kết nội bộ", "Liên kết nội bộ"):
    tieu_de("Liên kết nội bộ", "Link giữa các trang của site, chia theo vị trí:\n\n"
               "- **Trong nội dung**: link đặt trong bài / trang (giá trị nhất).\n"
               "- **Khối phụ**: mục lục, bài liên quan, khung bên.\n"
               "- **Menu & chân trang**: lặp ở mọi trang.\n\n"
               "**Trang mồ côi** = không có link nội dung nào trỏ tới · **Trang cụt** = không link sang trang nào.",
            tom_tat="Nguồn: Quét website · việc chính: trang mồ côi và trang cụt")
    full_runs = [r for r in runs if r["mode"] == "full"]
    if not full_runs:
        st.info("Chưa có lần quét toàn bộ site – vào Quét & lịch sử bấm **▶ Quét toàn bộ site**.")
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

    tab = tab_bar(["Tổng quan", "Cơ hội chèn link", "Bản đồ", "Trang mồ côi", "Trang cụt", "Bảng đầy đủ"], "lk-tab", "lk_tab")
    strength_col = {"Sức mạnh nội bộ": st.column_config.ProgressColumn("Sức mạnh nội bộ", min_value=0, max_value=100,
                                                                       format="%.0f")}
    if tab == "Cơ hội chèn link":
        huong_dan(
            "**Cơ hội chèn Internal Link tự động theo Từ khoá đích:**\n\n"
            "- Quét nội dung các đoạn văn của mọi trang cho phép Index (tự động loại trừ *Chính sách*, *Liên hệ*, *Danh mục phân trang* và bỏ qua chữ đã nằm sẵn trong thẻ `<a>`).\n"
            "- Chỉ ra chính xác: **mở bài nào ra sửa** → **`Ctrl + F` tìm câu văn nào** → **bôi chữ neo nào** → **gắn link về trang đích nào**.\n"
            "- Mỗi cặp *(Trang đặt link → Trang đích)* được gom thành **1 dòng tốt nhất** để không chèn trùng nhiều link về cùng 1 đích trong một bài viết."
        )
        with st.container(key="loc-lk-co-hoi"):
            il_c1, il_c2 = st.columns([3.2, 1.8], vertical_alignment="bottom")
            il_sources = il_c1.pills(
                "Nguồn từ khoá đích",
                list(lk.NGUON_TU_KHOA_LINK),
                default=["tu_khoa", "topic_cluster"],
                selection_mode="multi",
                format_func=lk.NGUON_TU_KHOA_LINK.get,
                key="lk-il-src",
                wrap=True,
            ) or ["tu_khoa", "topic_cluster"]
            il_blog_only = il_c2.toggle(
                "Chỉ lấy Bài blog làm trang đặt link",
                value=False,
                key="lk-il-blog-only",
                help="Bật khi bạn chỉ muốn đi link từ các bài viết Blog trỏ về trang Sản phẩm / Bảng giá / Pillar.",
            )
            if la_da_ngon_ngu(cfg, lrun):
                il_f1, il_f2 = st.columns([1.3, 3.7], vertical_alignment="bottom")
                il_langs = il_f1.pills("Ngôn ngữ", ["vi", "en"], default=["vi", "en"], selection_mode="multi",
                                       format_func=str.upper, key="lk-il-lang") or ["vi", "en"]
            else:
                il_langs = ["vi", "en"]
                il_f2 = st

        _gsc_an_lk = None
        _, _last_lk = data_bounds()
        if _last_lk and ("gsc" in il_sources or "tu_khoa" in il_sources):
            try:
                from seo.google_sync import build_data as _bd_lk
                _cur_lk = preset_range("28 ngày", _last_lk)
                _gsc_an_lk = analyze(_bd_lk(cfg, _cur_lk, None), cfg, crawl_run=lrun)
            except Exception:  # noqa: BLE001
                _gsc_an_lk = None

        il_res = lk.co_hoi_chen_link(
            lrun,
            cfg=cfg,
            gsc_an=_gsc_an_lk,
            nguon_chon=il_sources,
            chi_tu_blog=il_blog_only,
            limit=500,
        )
        all_il_rows = [r for r in il_res["co_hoi"] if r["lang"] in il_langs]
        dst_avail = sorted({r["dst_path"] for r in all_il_rows})
        pick_dst_il = chon_url_co_loc(
            "Lọc theo Trang đích cần đẩy sức mạnh (tuỳ chọn)",
            dst_avail,
            "lk-il-dst",
            allow_empty=True,
            empty_label=f"— tất cả trang đích ({len(dst_avail)} URL) —",
            container=il_f2,
        ) if dst_avail else ""
        shown_il = [r for r in all_il_rows if (not pick_dst_il or r["dst_path"] == pick_dst_il)]

        if not il_res["co_noi_dung_day_du"]:
            st.info("Bản quét đang chọn là bản cũ đã được thu gọn mã nguồn HTML thô – hãy chọn bản quét mới nhất (trong 10 ngày gần đây) để dò toàn văn chính xác nhất.")
        if not il_res["so_tu_khoa_quet"]:
            st.info(
                "Chưa có cặp *(Từ khoá → Trang đích)* nào ở nguồn đang chọn. "
                "Hãy bấm chọn thêm nút **Từ khoá thực tế (GSC)** ở thanh nguồn phía trên (hoặc thêm bộ từ khoá trong mục **Từ khoá** / **Theo dõi URL**)."
            )
        else:
            st.caption(
                f"Đã quét **{il_res['so_tu_khoa_quet']}** cặp *(Từ khoá → Trang đích)* trên bản quét #{lrun['id']} · "
                f"Tìm thấy **{len(shown_il)}** cơ hội chèn link nội dung mới."
            )
            df_il = internal_link_opps_table(shown_il)
            show_table(
                df_il,
                "lk-il-table",
                empty="Không còn cơ hội chèn link nào khớp bộ lọc (các bài viết liên quan đã đặt đủ link nội dung).",
                column_config={
                    "Sức mạnh trang đặt": st.column_config.ProgressColumn("Sức mạnh trang đặt", min_value=0, max_value=100, format="%.0f"),
                    "Trích đoạn câu văn (Ctrl+F trong bài)": st.column_config.TextColumn(width="large"),
                },
            )
            if not df_il.empty:
                buf_il = io.BytesIO()
                with pd.ExcelWriter(buf_il, engine="openpyxl") as xw_il:
                    df_il.to_excel(xw_il, sheet_name="Co_Hoi_Internal_Link", index=False)
                st.download_button(
                    f"Tải danh sách {len(df_il)} cơ hội chèn link (.xlsx)",
                    buf_il.getvalue(),
                    file_name=f"co-hoi-internal-link-{datetime.now():%Y-%m-%d}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="lk-il-dl-xlsx",
                )
    elif tab == "Tổng quan":
        huong_dan("**Sức mạnh nội bộ** (0–100, trang mạnh nhất = 100) cho biết trang nhận được bao nhiêu \"sức mạnh\" qua "
                    "link nội bộ – kiểu PageRank: link trong nội dung tính nặng nhất, khối phụ vừa, menu nhẹ. Trang quan trọng "
                    "để bán hàng nên nằm nhóm đầu.")
        sales = [r for r in lk_rows if r["loai"] in ("Sản phẩm / Dịch vụ", "Bảng giá") and r["index"]]
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**10 trang mạnh nhất**")
            show_table(pd.DataFrame([{"URL": r["path"], "Loại trang": r["loai"], "Sức mạnh nội bộ": r["suc_manh"],
                                      "Link vào – nội dung": r["vao_nd"]} for r in lk_rows[:10]]),
                       "lk-top", hint=False, column_config=strength_col)
        with c2:
            st.markdown("**Trang bán hàng (Sản phẩm, Bảng giá)**")
            show_table(pd.DataFrame([{"URL": r["path"], "Hạng": lk_rows.index(r) + 1, "Sức mạnh nội bộ": r["suc_manh"],
                                      "Link vào – nội dung": r["vao_nd"]} for r in sales]),
                       "lk-sales", hint=False, column_config=strength_col)
        weak = [r for r in lk_rows if r["index"] and not r["mo_coi"] and 0 < r["vao_nd"] + r["vao_phu"] <= 2
                and r["loai"] not in ("Chính sách",) and not re.search(r"/page/\d+/?$", r["path"] or "")]
        st.markdown(f"**Trang chỉ có 1–2 link trong nội dung trỏ tới** ({len(weak)}) – nên thêm link nếu là trang quan trọng")
        show_table(pd.DataFrame([{"URL": r["path"], "Loại trang": r["loai"], "Link vào – nội dung": r["vao_nd"],
                                  "Link vào – khối phụ": r["vao_phu"], "Sức mạnh nội bộ": r["suc_manh"]} for r in weak]),
                   "lk-weak", empty="Không có.", column_config=strength_col)
    elif tab == "Bản đồ":
        with st.container(key="loc-lk-ban-do"):
            if la_da_ngon_ngu(cfg, lrun):
                f1, f2, f3 = st.columns([1.2, 2.4, 2.4])
                lk_lang = f1.pills("Ngôn ngữ", ["vi", "en"], selection_mode="multi", default=["vi", "en"],
                                   format_func=str.upper, key="lk-lang") or ["vi", "en"]
                lk_types = f2.multiselect("Loại trang", LOAI, key="lk-type", placeholder="Tất cả loại")
                lk_zones = f3.pills("Link vẽ trên bản đồ", list(lk.VI_TRI_TEN), selection_mode="multi", default=["noi_dung"],
                                    format_func=lambda z: {"noi_dung": "Trong nội dung", "phu": "Khối phụ",
                                                           "menu": "Menu & chân trang"}[z], key="lk-zone", wrap=True) or []
            else:
                f2, f3 = st.columns([2.6, 2.6])
                lk_lang = ["vi", "en"]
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
            st.iframe(lk.graph_html(lrun, shown, set(lk_zones), height=700, dark=dark), height=712)
            present = {lk._nhom_mau(r["loai"]) for r in shown}
            groups = {g: c for g, c in list(lk.MAU_LOAI.items()) + [(lk._nhom_mau("Trang khác"), lk.MAU_KHAC)]
                      if g in present}          # chú thích theo thứ tự màu cố định
            st.html('<div class="hdr-legend">' + "".join(
                f'<span><i style="background:{c[1] if dark else c[0]}"></i>{g}</span>' for g, c in groups.items())
                + '<span class="sep">Chấm to = sức mạnh nội bộ cao · viền đậm = mồ côi / cụt · viền đứt = noindex · '
                  'đường liền = trong nội dung, đứt = khối phụ, mờ = menu · khi chọn 1 trang: xanh lá = link vào, cam = link ra, tím = 2 chiều</span></div>')
    elif tab == "Trang mồ côi":
        huong_dan("**Trang mồ côi** = trang cho Google index nhưng **không bài / trang nào đặt link trong nội dung** trỏ "
                    "tới – chỉ có link ở menu / chân trang (hoặc không có link nào). Google ít coi trọng và người đọc khó "
                    "tìm tới. Cách sửa: thêm link từ các bài cùng chủ đề – cột **Nên thêm link từ** là gợi ý (cùng ngôn ngữ, "
                    "chủ đề gần nhất, chưa có link).")
        if not orphans:
            st.success("Không có trang mồ côi.")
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
            st.success("Không có trang cụt.")
        else:
            show_table(pd.DataFrame([{"URL": r["path"], "Loại trang": r["loai"], "Link vào – nội dung": r["vao_nd"],
                                      "Nên link sang": " · ".join(lk.goi_y(lrun, lk_rows, r["url"], "dich"))}
                                     for r in deadends]), "lk-dead")
    else:
        with st.container(key="loc-lk-b"):
            if la_da_ngon_ngu(cfg, lrun):
                f1, f2 = st.columns([1.2, 4])
                b_lang = f1.pills("Ngôn ngữ", ["vi", "en"], selection_mode="multi", format_func=str.upper, key="lk-b-lang") or []
                b_types = f2.multiselect("Loại trang", LOAI, key="lk-b-type", placeholder="Tất cả loại")
            else:
                b_lang = []
                b_types = st.multiselect("Loại trang", LOAI, key="lk-b-type", placeholder="Tất cả loại")
        huong_dan("**Sức mạnh nội bộ**: kiểu PageRank (trang mạnh nhất = 100). Link trong nội dung tính nặng nhất, khối phụ "
                   "vừa, menu / chân trang nhẹ.")
        show_table(lk.table([r for r in lk_rows if (not b_lang or r["lang"] in b_lang)
                             and (not b_types or r["loai"] in b_types)]), "lk-table", column_config=strength_col)
    if site == "live":
        nguon_dong_cuoi("lk")

# ============================================================== Thay đổi
elif page in ("🔄 So sánh 2 lần quét", "So sánh 2 lần quét"):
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
        hide_known and ("Đã biết" in notes.get(gctd.khoa(c), {}).get("trang_thai", "") or "Đã xử lý" in notes.get(gctd.khoa(c), {}).get("trang_thai", "")))]
    if not changes:
        st.success("Không có thay đổi nào giữa hai lần quét.")
    elif not shown:
        st.success("Không còn thay đổi nào ở bộ lọc đang chọn.")
    else:
        base_df = changes_table(shown).reset_index(drop=True)
        base_df.insert(0, "Trạng thái", [notes.get(gctd.khoa(c), {}).get("trang_thai", "") for c in shown])
        base_df["Ghi chú"] = [notes.get(gctd.khoa(c), {}).get("ghi_chu", "") for c in shown]
        st.caption("Bấm ô **Trạng thái** / **Ghi chú** để sửa – tự lưu. Chọn dòng ở khung bên dưới để xem đầy đủ nội dung Trước / Sau.")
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
            r_tt, r_gc = row["Trạng thái"], row["Ghi chú"]
            tt = "" if (r_tt is None or pd.isna(r_tt)) else str(r_tt).strip()
            gc = "" if (r_gc is None or pd.isna(r_gc)) else str(r_gc).strip()
            if tt != (n.get("trang_thai") or "") or gc != (n.get("ghi_chu") or ""):
                gctd.save(c, tt, gc)
                changed += 1
        if changed:
            st.toast(f"Đã lưu {changed} ghi chú")
        diff_opts = [-1] + list(range(len(base_df)))
        diff_pick = chon_id_co_nho(
            "Xem đầy đủ nội dung Trước / Sau của một dòng thay đổi",
            diff_opts,
            f"diff-zoom-{old['id']}-{new['id']}",
            nav_step=True,
            format_func=lambda idx: "— chọn một dòng trong bảng để phóng to xem đầy đủ —" if idx < 0 else (
                f"#{idx + 1} · {base_df.iloc[idx]['URL']} · {base_df.iloc[idx]['Thay đổi']}"
            ),
            label_visibility="collapsed",
        )
        if diff_pick >= 0:
            rec_d = ed.iloc[diff_pick]
            _render_row_detail_card(rec_d, f"card-row-diff-{old['id']}-{new['id']}")
    tieu_de(f"Vấn đề mới ({len(moi)})", sub=True)
    show_table(issues_table(moi), "diff-moi", empty="Không có vấn đề mới.")
    tieu_de(f"Vấn đề đã hết ({len(het)})", sub=True)
    show_table(issues_table(het), "diff-het", empty="Không có vấn đề nào hết.")

# ============================================================== Tốc độ - Core Web Vitals
elif page in ("⚡ Tốc độ (CWV)", "Tốc độ (CWV)", "Tốc độ - Core Web Vitals"):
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
              "Sửa một trang xong → **Đo lại trang này** ở khu Chi tiết bên dưới (hoặc trong Hồ sơ trang).\n\n"
              "Ngưỡng Google: LCP tốt ≤ 2,5 s · CLS tốt ≤ 0,1 · INP tốt ≤ 200 ms (TBT thay INP khi đo thử nghiệm).",
            tom_tat=(f"Nguồn: {'PageSpeed' if src == 'pagespeed' else 'Lighthouse'} · lần đo mới nhất từng trang · "
                     f"mới nhất {ngay_than_thien(max(luc))}, cũ nhất {ngay_than_thien(min(luc))}") if luc else
                    "Chưa đo lần nào")
    with st.container(border=True, key="card-cwv-do"):
        st.markdown("**Đo mới**")
        b1, b2, _ = st.columns([1.3, 1.5, 2.2], vertical_alignment="center")
        n1, n2 = len(main_pages) * len(devs), len(all_pages) * len(devs)
        if b1.button(f"Đo {len(main_pages)} trang chính", type="primary", width="stretch",
                     help=f"{n1} lượt đo, khoảng {max(1, n1 * 20 // 60)} phút"):
            run_id, _, _ = do_cwv(site)
            cwv_view.clear()
            st.rerun()
        if b2.button(f"Đo toàn bộ {len(all_pages)} trang", width="stretch", disabled=not all_pages,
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
        st.caption(f"{len(miss)} trang index được chưa đo lần nào – bấm **Đo toàn bộ** hoặc chờ lịch tháng.")

    # ---- Việc cần xử lý
    tieu_de(f"Việc cần xử lý ({len(issues)})", sub=True,
            guide="Vấn đề tốc độ của lần đo mới nhất từng trang. Mỗi dòng có gợi ý cải thiện theo đúng chỉ số bị chậm.")
    show_issues(issues, "cwv", default_levels=("loi", "canh_bao"))

    # ---- Chỉ số từng trang
    tieu_de("Chỉ số từng trang", sub=True, tom_tat="Bấm một dòng để xem đủ chỉ số và gợi ý.")
    with st.container(key="loc-cwv"):
        if DA_NGON_NGU:
            f1, f2, f3, f4 = st.columns([2.2, 1.2, 1.6, 2.6])
            cf_loai = f1.multiselect("Loại trang", LOAI, key="cwv-loai", placeholder="Tất cả loại")
            cf_lang = f2.pills("Ngôn ngữ", ["vi", "en"], selection_mode="multi", format_func=str.upper, key="cwv-lang") or []
            cf_dev = f3.pills("Thiết bị", devs, selection_mode="multi", format_func=THIET_BI.get, key="cwv-dev") or []
            cf_rate = f4.pills("Đánh giá", ["kem", "can_cai_thien", "tot"], selection_mode="multi", wrap=True,
                               format_func=DANH_GIA.get, key="cwv-rate") or []
        else:
            f1, f3, f4 = st.columns([2.4, 1.8, 2.8])
            cf_loai = f1.multiselect("Loại trang", LOAI, key="cwv-loai", placeholder="Tất cả loại")
            cf_lang = []
            cf_dev = f3.pills("Thiết bị", devs, selection_mode="multi", format_func=THIET_BI.get, key="cwv-dev") or []
            cf_rate = f4.pills("Đánh giá", ["kem", "can_cai_thien", "tot"], selection_mode="multi", wrap=True,
                               format_func=DANH_GIA.get, key="cwv-rate") or []
        cf_q = st.text_input("Tìm URL", key="cwv-q", placeholder="Dán URL đầy đủ hoặc gõ một phần đường dẫn, vd. bang-gia")
    cf_qp = chuan_url_tim(cf_q)
    res_f = [r for r in cur_c["results"]
             if (not cf_loai or loai_trang(r["path"]) in cf_loai) and (not cf_lang or ngon_ngu(r["path"]) in cf_lang)
             and (not cf_dev or r["thiet_bi"] in cf_dev) and (not cf_qp or cf_qp.lower() in r["path"].lower())
             and (not cf_rate or ("loi" not in r and worst_rating(r) in cf_rate))]

    def _cwv_fmt_fn(m):
        def _f(v):
            if v is None or pd.isna(v):
                return "–"
            rt = rate(m, v)
            return fmt(m, v) + (f"  {DANH_GIA[rt]}" if rt else "")
        return _f

    cwv_rows, cwv_fmt_map = [], {}
    has_luc = any(r.get("_luc") for r in res_f)
    has_field = any(r.get("thuc_te_trang") for r in res_f if "loi" not in r)
    if has_luc:
        cwv_fmt_map["Đo lúc"] = lambda v: "–" if v is None or pd.isna(v) else datetime.fromtimestamp(v).strftime("%d/%m/%Y %H:%M")
    for m in ("score", "lcp", "cls", "tbt", "fcp", "ttfb"):
        cwv_fmt_map[TEN_CHI_SO[m]] = _cwv_fmt_fn(m)
    if has_field:
        for m in ("lcp", "inp", "cls"):
            cwv_fmt_map[f"Thật – {m.upper()}"] = _cwv_fmt_fn(m)
    for r in res_f:
        field = r.get("thuc_te_trang") or {}
        row = {"URL": r["path"], "Thiết bị": THIET_BI[r["thiet_bi"]]}
        if has_luc:
            try:
                row["Đo lúc"] = datetime.fromisoformat(r["_luc"]).timestamp() if r.get("_luc") else None
            except ValueError:
                row["Đo lúc"] = None
        if "loi" in r:
            row["Ghi chú"] = r["loi"]
        else:
            for m in ("score", "lcp", "cls", "tbt", "fcp", "ttfb"):
                row[TEN_CHI_SO[m]] = r.get(m)
            if has_field:
                for m in ("lcp", "inp", "cls"):
                    row[f"Thật – {m.upper()}"] = field.get(m)
            row["Gợi ý cải thiện"] = "\n".join(f"{t['tieu_de']} {t['gia_tri']}".strip() for t in r.get("goi_y", []))
        cwv_rows.append(row)
    tdf = so_hoa(pd.DataFrame(cwv_rows), list(cwv_fmt_map)) if cwv_rows else pd.DataFrame()
    st.caption(f"Đang hiện **{len(res_f)}** / {len(cur_c['results'])} lượt đo (trang × thiết bị)")
    show_table(tdf, "cwv", column_config={"Gợi ý cải thiện": st.column_config.TextColumn(width="large")},
               empty="Không có trang nào khớp bộ lọc.", hint=False, format_map=cwv_fmt_map)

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

    c_dl1, c_dl2 = st.columns([2, 2.2])
    c_dl1.download_button("Tải Excel (lần đo mới nhất từng trang)",
                          export_cwv(cur_c, issues).read_bytes(), file_name=f"cwv-{site}-{datetime.now():%Y%m%d-%H%M}.xlsx",
                          mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    with c_dl2:
        thanh_xuat_nhanh_trang("toc_do", "cwv-xbc")
    if site == "live":
        nguon_dong_cuoi("cwv")

# ============================================================== Search Console & GA4
elif page in ("📈 Search Console & GA4", "Search Console & GA4"):
    gs = gsettings()
    gc = gcfg(cfg)
    first, last = data_bounds()
    stt = sync_status()

    def _dmy(x):
        return f"{x[8:10]}/{x[5:7]}" if x else "–"
    tieu_de("Search Console & GA4", "Dữ liệu lấy từ Google bằng quyền **chỉ xem**, lưu theo ngày trên máy này – không "
            "chạm vào server website.\n\n- Lịch tự động cập nhật **mỗi sáng**.\n- 2–3 ngày gần nhất Google còn đang chốt "
            "số (có thể tăng nhẹ ở lần sau).\n- Search Console chỉ giữ 16 tháng; dữ liệu đã lưu trên máy thì giữ mãi.\n\n"
            "Hướng dẫn kết nối Google: Cài đặt › Kết nối Google.",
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

    _sync_sig = "|".join(f"{k}:{v.get('luc', '')}" for k, v in sorted(stt.items())) or stt["gsc"]["luc"]
    data, an = period_data(str(cur[0]), str(cur[1]), cmp, _sync_sig,
                           prev_a=str(prev[0]) if prev else "", prev_b=str(prev[1]) if prev else "")
    d = data
    iruns = store.list_google_runs("index", limit=1)
    irun = store.get_google_run(iruns[0]["id"]) if iruns else None
    idx_iss = index_issues(irun["data"], cfg) if irun else []

    _full_runs_gsc = [r for r in runs if r["mode"] == "full"]
    _c_run_gsc = cached_run(_full_runs_gsc[0]["id"]) if _full_runs_gsc else None
    has_prev_cmp = prev is not None
    ai_res = ats.phan_tich_ai_tao_sinh(d, an, cfg=cfg, crawl_run=_c_run_gsc, has_compare=has_prev_cmp)
    t_ai_top = ai_res["tong"]

    t = an["tong"]
    c, p = t["cur"], t["prev"]
    so = t["co_ky_truoc"] and prev is not None
    if prev is not None and not t["co_ky_truoc"]:
        st.caption(f"Kỳ so sánh chưa có dữ liệu Search Console (có từ {first:%d/%m/%Y}) – chưa hiện ▲▼.")

    # ---- Thanh xem nhanh: Sắp xếp 2 hàng × 5 thẻ (Hàng 1: Tìm kiếm Google & AI tạo sinh · Hàng 2: Người dùng, Sự kiện GA4 & Độ phủ trích dẫn AI)
    has_ga4_top = "organic" in t
    ga_so = bool(has_prev_cmp and t.get("co_ky_truoc_ga4"))
    co_mr_top = bool(t.get("ga4_co_mo_rong"))
    if has_ga4_top:
        m1 = st.columns(5)
        m1[0].metric("Lượt nhấp (GSC)", f"{c['clicks']:,}", delta=c["clicks"] - p["clicks"] if so else None,
                     help="Nguồn: Search Console. Tổng lượt nhấp từ kết quả tìm kiếm Google.")
        m1[1].metric("Hiển thị (GSC)", f"{c['impressions']:,}", delta=c["impressions"] - p["impressions"] if so else None,
                     help="Nguồn: Search Console. Tổng lượt hiển thị trên kết quả tìm kiếm Google.")
        m1[2].metric("CTR (GSC)", f"{c['ctr'] * 100:.1f}%", delta=f"{(c['ctr'] - p['ctr']) * 100:+.1f} điểm %" if so else None,
                     help="Nguồn: Search Console. Tỷ lệ nhấp = Lượt nhấp / Hiển thị.")
        vt_metric(m1[3], "Vị trí TB (GSC)", f"{c['position']:.1f}", c["position"], p["position"] if so else None,
                  help="Nguồn: Search Console. " + VT_HELP)
        m1[4].metric(
            "Phiên AI tạo sinh (GA4)",
            f"{t['ai']:,}",
            delta=(t["ai"] - t["ai_truoc"]) if ga_so else None,
            help=(f"Nguồn: GA4. Số phiên truy cập từ các nền tảng AI tạo sinh (ChatGPT, Google Gemini, Perplexity, Claude, Copilot…) "
                  f"– chiếm {t_ai_top['ty_trong_phien'] * 100:.1f}% tổng phiên toàn site ({t_ai_top['so_nen_tang']} nền tảng AI)."),
        )

        m2 = st.columns(5)
        u_cur = int(t.get("ga4_users", 0) or 0)
        u_prev = int(t.get("ga4_users_truoc", 0) or 0)
        nu_cur = int(t.get("ga4_new_users", 0) or 0)
        ke_cur = int(round(t.get("ga4_key_events", 0) or 0))
        ke_prev = int(round(t.get("ga4_key_events_truoc", 0) or 0))
        ev_cur = int(t.get("ga4_events", 0) or 0)
        ev_prev = int(t.get("ga4_events_truoc", 0) or 0)
        m2[0].metric(
            "Tổng người dùng (GA4)",
            f"{u_cur:,}",
            delta=(u_cur - u_prev) if ga_so else None,
            help=("Nguồn: GA4 (`totalUsers` cộng theo ngày trên tên miền chính"
                  + (f" · trong đó {nu_cur:,} người dùng mới" if co_mr_top else "")
                  + ")."),
        )
        m2[1].metric(
            "Phiên từ Google (GA4)",
            f"{t['organic']:,}",
            delta=(t["organic"] - t["organic_truoc"]) if ga_so else None,
            help=(f"Nguồn: GA4. Phiên truy cập kênh Organic Search (tổng mọi kênh toàn site: {int(t.get('ga4_sessions', 0)):,} phiên · "
                  f"tỷ lệ thoát toàn site: {t.get('ga4_bounce_rate', 0) * 100:.1f}%)."),
        )
        m2[2].metric(
            "Sự kiện quan trọng (GA4)",
            f"{ke_cur:,}",
            delta=(ke_cur - ke_prev) if ga_so else None,
            help=f"Nguồn: GA4 (`keyEvents` mọi kênh). Sự kiện chính theo dõi: {gc['su_kien_chinh']}.",
        )
        m2[3].metric(
            "Tổng số sự kiện (GA4)",
            f"{ev_cur:,}" if (co_mr_top or ev_cur > 0) else "–",
            delta=(ev_cur - ev_prev) if (ga_so and co_mr_top) else None,
            help=("Nguồn: GA4 (`eventCount` – tổng mọi sự kiện tương tác diễn ra trên website)."
                  if co_mr_top else "Bấm nút 'Cập nhật từ Google' ở góc trên một lần để đồng bộ chỉ số Tổng số sự kiện từ GA4."),
        )
        m2[4].metric(
            "URL được AI trích dẫn",
            f"{t_ai_top['so_url']:,}",
            delta=(t_ai_top["so_url"] - (t_ai_top["so_url_truoc"] or 0)) if (ga_so and t_ai_top["so_url_truoc"] is not None) else None,
            help="Nguồn: GA4. Số lượng URL đích trên website được các công cụ AI tạo sinh trích dẫn và dẫn người dùng truy cập trong kỳ (xem chi tiết ở tab 'AI tạo sinh').",
        )
    else:
        m = st.columns(4)
        m[0].metric("Lượt nhấp (GSC)", f"{c['clicks']:,}", delta=c["clicks"] - p["clicks"] if so else None,
                    help="Nguồn: Search Console.")
        m[1].metric("Hiển thị (GSC)", f"{c['impressions']:,}", delta=c["impressions"] - p["impressions"] if so else None,
                    help="Nguồn: Search Console.")
        m[2].metric("CTR (GSC)", f"{c['ctr'] * 100:.1f}%", delta=f"{(c['ctr'] - p['ctr']) * 100:+.1f} điểm %" if so else None,
                    help="Nguồn: Search Console. Tỷ lệ nhấp = nhấp / hiển thị.")
        vt_metric(m[3], "Vị trí TB (GSC)", f"{c['position']:.1f}", c["position"], p["position"] if so else None,
                  help="Nguồn: Search Console. " + VT_HELP)
        if an.get("ga4_loi"):
            st.warning(f"GA4: {an['ga4_loi']}")

    anns_gsc = render_nhat_ky_seo_expander("gsc", url="", site_code=site, cur_range=cur, last_date=last)
    daily = series(d["gsc"]["cur"].get("ngay", []), unit)
    if daily:
        u = unit.lower()
        g1, g2 = st.columns(2)
        with g1:
            st.altair_chart(daily_chart(daily, "clicks", f"Lượt nhấp theo {u}", annotations=anns_gsc), width="stretch")
        with g2:
            st.altair_chart(daily_chart(daily, "impressions", f"Lượt hiển thị theo {u}", annotations=anns_gsc), width="stretch")
        if unit != "Ngày":
            st.caption(f"Mỗi điểm = tổng một {u} (điểm đầu / cuối có thể là {u} chưa trọn).")

    # ---- Thanh Tab: bổ sung tab "AI tạo sinh" ngay bên cạnh "GEO tháng"
    _skip_en_gsc = tam_gac_en(cfg, _c_run_gsc)
    decay_res = cached_decay(14, str(cur[1]), _c_run_gsc["id"] if _c_run_gsc else 0, not _skip_en_gsc)
    _gsc_an_iss = [
        i for i in an["issues"]
        if not (_skip_en_gsc and ngon_ngu(i.get("url") or "/", cfg=cfg, run=_c_run_gsc) == "en")
    ]
    all_iss = sort_issues(_gsc_an_iss + idx_iss + (decay_res.get("issues") or []))
    n_ch = len(an["co_hoi"]) + len(an["ctr_thap"]) + len(an["tranh"])
    n_dc = len(decay_res.get("trang") or [])
    gsc_tabs = [f"Việc cần làm ({len(all_iss)})", f"Suy giảm ({n_dc})", f"Cơ hội ({n_ch})", "Trang & từ khoá",
                "GA4", "Index", f"AI tạo sinh ({t_ai_top['so_url']})", "GEO tháng", "Chuyên sâu"]
    gsc_tab = tab_bar(gsc_tabs, "gsc-tab", "gsc_tab").split(" (")[0]
    gsc_idx = {
        "Việc cần làm": 0, "Suy giảm": 10, "GA4": 6, "Index": 7,
        "AI tạo sinh": 11, "GEO tháng": 8, "Chuyên sâu": 9,
    }.get(gsc_tab)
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
        if _skip_en_gsc:
            st.caption("Đang bật **Tạm gác bản tiếng Anh (/en/)**: cảnh báo Google của `/en/` được ẩn khỏi danh sách này (có thể tắt bất kỳ lúc nào trong *Cài đặt › Dự án & Website*).")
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
            st.info(an.get("ga4_loi") or "Chưa có GA4 – điền GA4_PROPERTY_ID trong .env (hoặc mục Cài đặt › Dự án & Website) rồi bấm Cập nhật từ Google.")
        else:
            huong_dan(
                f"Số liệu hành vi & chuyển đổi trên `{ACTIVE_HOST}` (đã lọc theo `hostName` chính, lưu theo ngày trên máy):\n\n"
                "- **Thu nạp người dùng (`User Acquisition`)**: Kênh đầu tiên mang người dùng mới biết tới website.\n"
                "- **Thu nạp lưu lượng (`Traffic Acquisition`)**: Kênh dẫn từng phiên truy cập vào website.\n"
                "- **Tỷ lệ thoát (`Bounce Rate`)**: Tỷ lệ phiên không có tương tác (`100% − Tỷ lệ tương tác`). Trang có ≥ 20 phiên mà tỷ lệ thoát > 60% nên rà lại nội dung đầu trang & CTA.\n"
                "- **Sự kiện quan trọng (`Key Events`)**: Các sự kiện được đánh dấu chuyển đổi quan trọng trong GA4 (như bấm nút CTA, gửi form, đăng ký)."
            )
            if not co_mr_top:
                st.info("Bấm nút **Cập nhật từ Google** ở thanh đầu trang một lần để tải đầy đủ lịch sử *Người dùng mới*, *Thu nạp người dùng*, *Tổng số sự kiện* và *Chi tiết từng sự kiện* từ GA4.")

            # 6 thẻ sức khoẻ hành vi & sự kiện GA4
            gk = st.columns(6)
            s_tot_g = int(t.get("ga4_sessions", 0) or 0)
            s_prev_g = int(t.get("ga4_sessions_truoc", 0) or 0)
            u_tot_g = int(t.get("ga4_users", 0) or 0)
            u_prev_g = int(t.get("ga4_users_truoc", 0) or 0)
            nu_tot_g = int(t.get("ga4_new_users", 0) or 0)
            nu_prev_g = int(t.get("ga4_new_users_truoc", 0) or 0)
            br_cur = float(t.get("ga4_bounce_rate", 0.0) or 0.0)
            br_prev = float(t.get("ga4_bounce_rate_truoc", 0.0) or 0.0)
            er_cur = float(t.get("ga4_engagement_rate", 0.0) or 0.0)
            sec_cur = float(t.get("ga4_avg_sec", 0.0) or 0.0)
            sec_prev = float(t.get("ga4_avg_sec_truoc", 0.0) or 0.0)
            ke_tot_g = int(round(t.get("ga4_key_events", 0) or 0))
            ke_prev_g = int(round(t.get("ga4_key_events_truoc", 0) or 0))
            ev_tot_g = int(t.get("ga4_events", 0) or 0)
            ev_prev_g = int(t.get("ga4_events_truoc", 0) or 0)

            gk[0].metric("Tổng phiên (GA4)", f"{s_tot_g:,}", delta=(s_tot_g - s_prev_g) if ga_so else None,
                         help="Tổng phiên truy cập từ mọi kênh.")
            gk[1].metric("Tổng người dùng", f"{u_tot_g:,}", delta=(u_tot_g - u_prev_g) if ga_so else None,
                         help="Tổng số người dùng hoạt động theo ngày trong kỳ.")
            gk[2].metric(
                "Người dùng mới",
                f"{nu_tot_g:,}" if co_mr_top else "–",
                delta=(nu_tot_g - nu_prev_g) if (ga_so and co_mr_top) else None,
                help=(f"Người dùng truy cập website lần đầu tiên ({(nu_tot_g / u_tot_g * 100):.1f}% tổng người dùng)."
                      if (co_mr_top and u_tot_g) else "Người dùng truy cập website lần đầu tiên trong kỳ."),
            )
            gk[3].metric(
                "Tỷ lệ thoát",
                f"{br_cur * 100:.1f}%",
                delta=(f"{(br_cur - br_prev) * 100:+.1f} điểm %" if ga_so else None),
                delta_color="inverse",
                help=f"Tỷ lệ phiên không tương tác (= 100% − {er_cur * 100:.1f}% tỷ lệ tương tác). Giảm là tốt (màu xanh).",
            )
            gk[4].metric(
                "Thời gian tương tác TB",
                ats.fmt_thoi_gian_tb(sec_cur) if sec_cur > 0 else "–",
                delta=(f"{int(round(sec_cur - sec_prev)):+d}s" if (ga_so and sec_cur > 0 and sec_prev > 0) else None),
                help=f"Thời gian tương tác trung bình mỗi phiên · Tỷ lệ tương tác: {er_cur * 100:.1f}%.",
            )
            gk[5].metric(
                "Sự kiện quan trọng",
                f"{ke_tot_g:,}",
                delta=(ke_tot_g - ke_prev_g) if ga_so else None,
                help=(f"Tổng số lượt sự kiện quan trọng (`keyEvents`) · Tổng mọi sự kiện: {ev_tot_g:,} lượt"
                      + (f" ({ev_tot_g - ev_prev_g:+,} so kỳ trước)." if (ga_so and co_mr_top) else ".")),
            )

            ga4_sub_labels = {
                1: "Thu nạp người dùng & lưu lượng",
                2: "Sự kiện quan trọng & Tổng sự kiện",
                3: "Trang đích & Tỷ lệ thoát",
            }
            ga4_sub = st.segmented_control(
                "Mảng phân tích GA4",
                [1, 2, 3],
                format_func=ga4_sub_labels.get,
                default=1,
                label_visibility="collapsed",
                key="ga4-sub-view",
            ) or 1

            if ga4_sub == 1:
                st.markdown(f"**Thu nạp lưu lượng theo Kênh phiên (`Traffic Acquisition` – chỉ `{ACTIVE_HOST}`)**")
                show_table(ga4_channels_table(an), "g-kenh", empty="Chưa có dữ liệu kênh trong kỳ này.")

                ua_df = ga4_user_acquisition_table(an)
                st.markdown("**Thu nạp người dùng mới theo Kênh đầu tiên (`User Acquisition`)**")
                if ua_df.empty:
                    st.caption("Bấm **Cập nhật từ Google** ở đầu trang để tải bảng Thu nạp người dùng mới từ GA4.")
                else:
                    show_table(ua_df, "g-ga4-user-acq")

                sm_df = ga4_source_medium_table(an)
                if not sm_df.empty:
                    st.markdown("**Chi tiết Nguồn / Phương tiện (`Source / Medium`)**")
                    show_table(sm_df, "g-ga4-src-med")

            elif ga4_sub == 2:
                st.markdown(f"**Sự kiện quan trọng (`Key Events` · đang theo dõi chính: `{gc['su_kien_chinh']}`)**")
                ke_df = ga4_events_table(an, chi_quan_trong=True)
                show_table(ke_df, "g-ga4-key-events", empty="Chưa ghi nhận sự kiện quan trọng nào trong kỳ này.")

                st.markdown("**Trang khách thực hiện Sự kiện chính nhiều nhất**")
                ke_pages_df = ga4_key_events_pages_table(an)
                show_table(
                    ke_pages_df,
                    "g-ga4-ke-pages",
                    empty="Chưa có dữ liệu sự kiện chính theo trang trong kỳ này.",
                    column_config={"Chi tiết từng sự kiện": st.column_config.TextColumn(width="medium")},
                )

                st.markdown(
                    f"**Toàn bộ Sự kiện trên website (`All Events` – tổng cộng {ev_tot_g:,} lượt sự kiện)**"
                    if co_mr_top else "**Toàn bộ Sự kiện trên website (`All Events`)**"
                )
                all_ev_df = ga4_events_table(an, chi_quan_trong=False)
                if all_ev_df.empty or not co_mr_top:
                    st.caption("Bấm **Cập nhật từ Google** ở đầu trang để đồng bộ danh sách toàn bộ sự kiện (`page_view`, `scroll`, `user_engagement`, `click`…) từ GA4.")
                if not all_ev_df.empty:
                    show_table(all_ev_df, "g-ga4-all-events")

            elif ga4_sub == 3:
                lp_mode = st.pills(
                    "Lọc trang đích",
                    ["Tất cả kênh", "Chỉ khách từ Google (Organic Search)", "Tỷ lệ thoát cao (≥ 60%, ≥ 10 phiên)"],
                    default="Tất cả kênh",
                    selection_mode="single",
                    wrap=True,
                    key="ga4-lp-filter",
                ) or "Tất cả kênh"
                if lp_mode.startswith("Chỉ khách từ Google"):
                    st.markdown("**Trang đích của khách từ Google (`Organic Search`) & Tỷ lệ thoát**")
                    show_table(ga4_organic_table(an), "g-organic", empty="Chưa có phiên nào từ Google trong kỳ này.")
                else:
                    src_lp = an["ga4"].get("trang_dich_all") or an["ga4"].get("organic") or []
                    if lp_mode.startswith("Tỷ lệ thoát cao"):
                        src_lp = [r for r in src_lp if r.get("sessions", 0) >= 10 and r.get("bounce_rate", 0.0) >= 0.6]
                        src_lp = sorted(src_lp, key=lambda r: (-r.get("bounce_rate", 0.0), -r.get("sessions", 0)))
                    st.markdown(f"**Hiệu quả Trang đích & Tỷ lệ thoát ({len(src_lp)} trang)**")
                    show_table(
                        ga4_landing_table(src_lp, has_prev=has_prev_cmp, co_mo_rong=co_mr_top),
                        "g-ga4-lp-all",
                        empty="Không có trang đích nào khớp điều kiện lọc trong kỳ này.",
                    )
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
        huong_dan(f"Dán URL (mỗi dòng một URL, hoặc đường dẫn bắt đầu bằng /). Chỉ nhận URL của `{ACTIVE_HOST}` – "
                   "Search Console chỉ kiểm tra được URL của site mình. Tối đa 300 URL/lần, ~1 giây/URL.")
        bulk_txt = st.text_area("Danh sách URL", key="idx-bulk", height=140, label_visibility="collapsed",
                                placeholder=f"{ACTIVE_BASE}/blog/bai-moi/\n/en/blog/new-post/")
        b_ok, b_bad = parse_url_list(bulk_txt or "", cfg["sites"]["live"]["base"])
        if b_bad:
            st.warning(f"Bỏ qua {len(b_bad)} dòng không thuộc {ACTIVE_HOST}: " + ", ".join(b_bad[:5])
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

        st.markdown("##### URL mới trong sitemap")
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
        huong_dan(
            "**Kiểm toán & Tối ưu GEO (Generative Engine Optimization)** độc lập ngay trên công cụ:\n\n"
            "- Tự động chấm điểm khả năng website được các công cụ AI (**ChatGPT Search**, **Perplexity**, **Google AI Overviews / Gemini**, **Claude**, **Copilot**…) thu thập, hiểu thực thể và trích dẫn nguồn.\n"
            "- Kiểm tra **8 hạng mục GEO cấp Website** (`/llms.txt`, quyền truy cập AI Bots trong `/robots.txt`, thực thể Schema JSON-LD, tín hiệu E-E-A-T ngày cập nhật/tác giả, mở bài trả lời trực tiếp, cấu trúc H1/H2, độ phủ Index thật, ngữ cảnh liên kết nội bộ).\n"
            "- Chấm **Điểm sẵn sàng GEO (0–100) cho từng trang** kèm danh sách **Việc cần làm để tối ưu GEO** cụ thể.\n"
            "- Hỗ trợ kiểm tra trực tiếp `/llms.txt` & `/robots.txt` và **tự động sinh bản mẫu `/llms.txt`** chuẩn Markdown cho bất kỳ dự án website nào."
        )
        months_g = []
        y_, m_ = last.year, last.month
        for _ in range(6):
            months_g.append(f"{y_}-{m_:02d}")
            y_, m_ = (y_ - 1, 12) if m_ == 1 else (y_, m_ - 1)
        gc1, gc2 = st.columns([2.2, 2.8], vertical_alignment="center")
        mg = gc1.selectbox("Tháng phân tích", months_g, index=0, key="geo-month")
        _def_inc_en_geo = not _skip_en_gsc
        geo_en = gc2.toggle("Bao gồm cả trang tiếng Anh (/en/)", value=_def_inc_en_geo, key=f"geo-inc-en-{int(_def_inc_en_geo)}") if la_da_ngon_ngu(cfg, _c_run_gsc) else True
        gd = geo.phan_tich_geo(cfg, month=mg, crawl_run=_c_run_gsc, bao_gom_en=geo_en)
        if gd["ghi_chu_ky"]:
            st.caption(f"⚠️ {gd['ghi_chu_ky']}")
        ct = gd["chi_tiet"]
        gsc_ct = ct.get("gsc") or {}
        gm = st.columns(5)
        geo_sc = gd["metrics"].get("geoScore")
        gm[0].metric(
            "Điểm sẵn sàng GEO",
            f"{geo_sc}/100" if geo_sc is not None else "–",
            delta=f"{ct.get('so_trang_tot', 0)}/{ct.get('tong_trang_geo', 0)} trang đạt Tốt" if ct.get("tong_trang_geo") else None,
            delta_color="off",
            help="Điểm trung bình toàn site (0–100) chấm trên 5 trụ cột: Mở bài trả lời trực tiếp (25đ) · Cấu trúc H1/H2 (20đ) · Thực thể Schema JSON-LD (25đ) · Meta Description (15đ) · Liên kết nội bộ (15đ).",
        )
        gm[1].metric(
            "Phiên từ công cụ AI (GA4)",
            gd["metrics"].get("aiVisits", "–"),
            delta=doi(gd["metrics"].get("aiVisits"), ct.get("ai_visits_truoc")),
            help="Nguồn: GA4. Số phiên truy cập từ ChatGPT, Perplexity, Gemini, Claude, Copilot, DeepSeek, Grok…",
        )
        gm[2].metric(
            "Phiên từ Google (GA4)",
            ct.get("organic", "–"),
            help="Nguồn: GA4. Phiên truy cập kênh Organic Search trong tháng.",
        )
        gm[3].metric(
            "Lượt nhấp Google (GSC)",
            gd["metrics"].get("gscClicks", "–"),
            delta=doi(gsc_ct.get("clicks"), gsc_ct.get("clicks_truoc")) if gsc_ct.get("clicks_truoc") else None,
            help="Nguồn: Search Console.",
        )
        gm[4].metric(
            "Lượt hiển thị (GSC)",
            gsc_ct.get("impressions", "–"),
            delta=doi(gsc_ct.get("impressions"), gsc_ct.get("impressions_truoc")) if gsc_ct.get("impressions_truoc") else None,
            help="Nguồn: Search Console.",
        )

        if ct.get("ai_nguon"):
            st.markdown("**Phân bổ lưu lượng theo công cụ AI (GA4):** " + " · ".join(
                f"**{k}**: {v} phiên" for k, v in sorted(ct["ai_nguon"].items(), key=lambda x: -x[1])
            ))
        if gd.get("ai_trang"):
            st.markdown(f"**Trang đích nhận khách từ công cụ AI ({len(gd['ai_trang'])} trang)**")
            show_table(pd.DataFrame(gd["ai_trang"]), "geo-ai-pages", hint=False)

        # ---- 1. Việc cần làm để tối ưu GEO
        tieu_de(f"Việc cần làm để tối ưu GEO ({len(gd['viec_can_lam'])})", sub=True,
                tom_tat="Các hạng mục kỹ thuật cấp site và các trang cần cải thiện để công cụ AI dễ thu thập & trích dẫn hơn.")
        if not gd["viec_can_lam"]:
            st.success("Website và các trang đang xét đã đạt chuẩn tối ưu GEO trên toàn bộ 8 hạng mục kiểm tra.")
        else:
            show_table(
                pd.DataFrame([{
                    "Mức độ": MUC_DO_TEN.get(v["muc_do"], v["muc_do"]),
                    "Hạng mục": v["hang_muc"],
                    "URL": v["url"],
                    "Hiện trạng / Vấn đề": v["van_de"],
                    "Việc cần làm để tối ưu GEO": v["hanh_dong"],
                } for v in gd["viec_can_lam"]]),
                "geo-todo-tbl",
                column_config={
                    "Hiện trạng / Vấn đề": st.column_config.TextColumn(width="medium"),
                    "Việc cần làm để tối ưu GEO": st.column_config.TextColumn(width="large"),
                },
            )

        # ---- 2. Bảng Kiểm toán & Checklist GEO 8 Hạng mục cấp Website
        tieu_de("Checklist Kiểm toán GEO 8 Hạng mục cấp Website", sub=True,
                tom_tat="Tự động đánh giá từ bản quét toàn site gần nhất, kiểm tra Index và dữ liệu Google.")
        TRANG_THAI_GEO = {"done": "✅ Đạt chuẩn", "part": "🟡 Cần tối ưu", "todo": "⚪ Chưa đạt"}
        if gd["checklist_rows"]:
            show_table(
                pd.DataFrame([{
                    "Hạng mục GEO": r["hang_muc"],
                    "Trạng thái": TRANG_THAI_GEO.get(r["trang_thai"], r["trang_thai"]),
                    "Hiện trạng thực tế": r["hien_trang"],
                    "Hướng dẫn & Gợi ý tối ưu": r["goi_y"],
                } for r in gd["checklist_rows"]]),
                "geo-items",
                hint=False,
                column_config={
                    "Hiện trạng thực tế": st.column_config.TextColumn(width="medium"),
                    "Hướng dẫn & Gợi ý tối ưu": st.column_config.TextColumn(width="large"),
                },
            )
        st.caption(gd["notes_goi_y"])
        if st.button("Lưu báo cáo & số liệu GEO tháng này", key="btn-geo-save-month",
                     help="Lưu kết quả kiểm toán & số liệu GEO tháng này vào du-lieu/geo/ trên máy"):
            p_saved = geo.save(gd)
            st.toast(f"Đã lưu báo cáo GEO tháng: {p_saved.name}")

        # ---- 3. Bảng chấm điểm GEO chi tiết từng trang
        if gd["rows_trang"]:
            tieu_de(f"Chấm điểm sẵn sàng GEO từng Trang ({len(gd['rows_trang'])} trang)", sub=True,
                    tom_tat="Điểm tổng 100 = Mở bài trả lời trực tiếp (25) + Cấu trúc H1/H2 (20) + Thực thể Schema (25) + Meta (15) + Liên kết nội bộ (15).")
            gf1, gf2 = st.columns([2.2, 2.8], vertical_alignment="center")
            geo_filter_lv = gf1.pills(
                "Mức đánh giá",
                ["Tất cả", "Cần tối ưu (< 85đ)", "Đạt chuẩn tốt (≥ 85đ)"],
                default="Tất cả",
                key="geo-page-lv",
            ) or "Tất cả"
            loai_avail_geo = sorted({r["loai_trang"] for r in gd["rows_trang"]}, key=lambda x: LOAI.index(x) if x in LOAI else 99)
            geo_filter_loai = gf2.multiselect("Lọc Loại trang", loai_avail_geo, placeholder="Tất cả loại trang", key="geo-page-loai")
            rows_p_geo = [
                r for r in gd["rows_trang"]
                if (geo_filter_lv == "Tất cả"
                    or (geo_filter_lv.startswith("Cần tối ưu") and r["diem"] < 85)
                    or (geo_filter_lv.startswith("Đạt chuẩn") and r["diem"] >= 85))
                and (not geo_filter_loai or r["loai_trang"] in geo_filter_loai)
            ]
            show_table(
                pd.DataFrame([{
                    "URL": r["path"],
                    "Loại trang": r["loai_trang"],
                    "Điểm GEO": r["diem"],
                    "Xếp loại": r["xep_loai"],
                    "Mở bài (/25)": r["diem_mo_bai"],
                    "Cấu trúc H1-H2 (/20)": r["diem_cau_truc"],
                    "Schema (/25)": r["diem_schema"],
                    "Meta (/15)": r["diem_meta"],
                    "Liên kết (/15)": r["diem_lien_ket"],
                    "Số từ": r["so_tu"],
                    "Số H2": r["so_h2"],
                    "Gợi ý tối ưu GEO": r["goi_y_text"],
                } for r in rows_p_geo]),
                "geo-pages-score",
                column_config={
                    "Điểm GEO": st.column_config.NumberColumn(format="%d"),
                    "Gợi ý tối ưu GEO": st.column_config.TextColumn(width="large"),
                },
                empty="Không có trang nào khớp bộ lọc.",
            )

        # ---- 4. Kiểm tra trực tiếp /llms.txt & /robots.txt (AI Bots) + Trình tạo mẫu /llms.txt tự động
        with st.expander("Kiểm tra trực tiếp /llms.txt & /robots.txt (AI Bots) · Tạo mẫu /llms.txt tự động", expanded=False, key="exp-geo-tools"):
            ai_f = ct.get("ai_files") or {}
            bt1, bt2 = st.columns([2.2, 2.8], vertical_alignment="center")
            if bt1.button("Kiểm tra trực tiếp /llms.txt & /robots.txt ngay", type="primary", width="stretch", key="btn-geo-check-live"):
                with st.spinner("Đang đọc /robots.txt và /llms.txt từ website…"):
                    geo.kiem_tra_truc_tiep_ai_files(cfg, site=site)
                st.toast("Đã cập nhật nội dung /robots.txt & /llms.txt trực tiếp từ website")
                st.rerun()
            bt2.caption(
                f"Nguồn hiện tại: **{ai_f.get('nguon') or 'bản quét gần nhất'}** · "
                f"`/robots.txt`: {'🟢 Có' if ai_f.get('co_robots') else '⚪ Chưa đọc nội dung'} · "
                f"`/llms.txt`: {'🟢 Có' if ai_f.get('co_llms') else '🔴 Chưa có'}"
            )
            if gd.get("ai_bots"):
                st.markdown("**Quyền truy cập của 8 AI Bots chính trong `/robots.txt`:**")
                show_table(
                    pd.DataFrame([{
                        "User-agent (Bot AI)": b["bot"],
                        "Công cụ AI": b["cong_cu"],
                        "Trạng thái": b["trang_thai"],
                        "Quy tắc áp dụng": b["quy_tac"],
                        "Vai trò": b["vai_tro"],
                    } for b in gd["ai_bots"]]),
                    "geo-ai-bots-tbl",
                    hint=False,
                )
            else:
                st.caption("Bấm nút **Kiểm tra trực tiếp /llms.txt & /robots.txt ngay** ở trên để phân tích chi tiết từng dòng User-agent AI Bot.")

            c_llms1, c_llms2 = st.columns(2)
            with c_llms1:
                st.markdown("**Nội dung `/llms.txt` hiện tại trên website**")
                if ai_f.get("llms_text"):
                    st.code(ai_f["llms_text"], language="markdown")
                elif ai_f.get("co_llms"):
                    st.info("Website đã có `/llms.txt` hoạt động (bản quét trước chưa lưu toàn văn nội dung – bấm nút **Kiểm tra trực tiếp** ở trên hoặc từ bản quét sáng mai sẽ hiển thị đầy đủ tại đây).")
                else:
                    st.warning("Website hiện chưa có `/llms.txt` (hoặc chưa kiểm tra). Bạn có thể tải bản mẫu tự động bên phải để đưa lên thư mục gốc của website.")
            with c_llms2:
                st.markdown("**Bản mẫu `/llms.txt` tự động từ dữ liệu quét của dự án**")
                mau_llms = geo.tao_mau_llms_txt(cfg, crawl_run=_c_run_gsc)
                st.code(mau_llms, language="markdown")
                st.download_button(
                    "Tải file llms.txt mẫu",
                    mau_llms.encode("utf-8"),
                    file_name="llms.txt",
                    mime="text/markdown",
                    width="stretch",
                    key="btn-dl-llms-template",
                )
    if gsc_idx == 9:
        xem_chuyen_sau(cur, prev if so else None, gc)
    if gsc_idx == 10:
        huong_dan(
            "**Phát hiện sớm nội dung suy giảm (Content Decay)**: khác với so sánh 1 kỳ thông thường, công cụ quét qua "
            "**3 chu kỳ liên tiếp** để tìm các trang hoặc từ khoá có xu hướng giảm đều đặn về lượt nhấp, lượt hiển thị "
            "hoặc tụt hạng liên tiếp (đã tự động loại trừ trang cố ý noindex và bài mới đăng < 28 ngày).\n\n"
            "**Việc nên làm khi phát hiện trang suy giảm:**\n"
            "- Mở trang trong `Hồ sơ trang` để xem từ khoá nào đang mất hiển thị.\n"
            "- Cập nhật lại nội dung (Content Refresh): bổ sung thông tin mới, ví dụ thực tế, sửa đoạn mở bài và meta description.\n"
            "- Tăng cường link nội bộ từ các bài Cluster liên quan trỏ về trang này, sau đó ghi lại vào **Nhật ký tối ưu SEO** để theo dõi phục hồi."
        )
        dc_col1, dc_col2 = st.columns([2.2, 2.8], vertical_alignment="center")
        dc_days = dc_col1.segmented_control("Độ dài mỗi chu kỳ so sánh", [7, 14, 28],
                                            format_func=lambda k: f"3 chu kỳ × {k} ngày",
                                            default=14, key="gsc-decay-days") or 14
        _def_inc_en_dc = not _skip_en_gsc
        dc_en = dc_col2.toggle("Bao gồm cả trang tiếng Anh (/en/)", value=_def_inc_en_dc, key=f"gsc-decay-en-{int(_def_inc_en_dc)}") if la_da_ngon_ngu(cfg, _c_run_gsc) else True
        dc_data = cached_decay(dc_days, str(cur[1]), _c_run_gsc["id"] if _c_run_gsc else 0, bao_gom_en=dc_en)
        if not dc_data["du_du_lieu"]:
            st.info("Kho dữ liệu Search Console chưa đủ số ngày lịch sử (cần tối thiểu 15 ngày) để phân tích 3 chu kỳ liên tiếp.")
        else:
            k1, k2, k3 = dc_data["ky_1"], dc_data["ky_2"], dc_data["ky_3"]
            st.caption(
                f"Đang phân tích **3 chu kỳ liên tiếp** ({dc_data['so_ngay_ky']} ngày/chu kỳ): "
                f"**Kỳ 1 ({k1[0]:%d/%m}–{k1[1]:%d/%m})** → **Kỳ 2 ({k2[0]:%d/%m}–{k2[1]:%d/%m})** → "
                f"**Kỳ 3 hiện tại ({k3[0]:%d/%m}–{k3[1]:%d/%m})**"
            )
            st.markdown(f"**Trang có xu hướng suy giảm ({len(dc_data['trang'])})**")
            if not dc_data["trang"]:
                st.success("Không phát hiện trang nào bị suy giảm liên tiếp qua 3 chu kỳ.")
            else:
                show_table(pd.DataFrame([{
                    "Mức độ": MUC_DO_TEN.get(r["muc_do"], r["muc_do"]),
                    "Trang": r["path"],
                    "Loại trang": loai_trang(r["path"]),
                    "Nhấp (Kỳ 1 → 2 → 3)": r["xu_huong_nhap"],
                    "Hiển thị (Kỳ 1 → 2 → 3)": r["xu_huong_hien_thi"],
                    "Vị trí TB (Kỳ 1 → 2 → 3)": r["xu_huong_vi_tri"],
                    "Dấu hiệu suy giảm": r["ly_do"],
                    "Việc nên làm": r["goi_y"],
                } for r in dc_data["trang"]]), "g-decay-pages",
                    column_config={"Dấu hiệu suy giảm": st.column_config.TextColumn(width="large"),
                                   "Việc nên làm": st.column_config.TextColumn(width="large")})
            st.markdown(f"**Từ khoá suy giảm qua 3 chu kỳ ({len(dc_data['tu_khoa'])})**")
            show_table(pd.DataFrame([{
                "Từ khoá": r["tu_khoa"],
                "Trang chính": r["trang"],
                "Nhấp (Kỳ 1 → 2 → 3)": r["xu_huong_nhap"],
                "Hiển thị (Kỳ 1 → 2 → 3)": r["xu_huong_hien_thi"],
                "Vị trí TB (Kỳ 1 → 2 → 3)": r["xu_huong_vi_tri"],
                "Dấu hiệu": r["ly_do"],
            } for r in dc_data["tu_khoa"]]), "g-decay-kw", empty="Không có từ khoá nào suy giảm liên tiếp qua 3 chu kỳ.")

    if gsc_idx == 11:
        huong_dan(
            "**Theo dõi AI tạo sinh (Generative AI) & những URL được AI trích dẫn:**\n\n"
            "- **Tự động từ GA4**: Bắt trọn các phiên truy cập từ kênh `AI Assistant` và các nền tảng **ChatGPT**, **Google Gemini**, **Perplexity**, **Claude**, **Microsoft Copilot**, **DeepSeek**, **Grok**, **Meta AI**, **NotebookLM**…; chuẩn hoá đường dẫn để liệt kê chính xác **những URL nào trên site đang được AI trích dẫn** kèm tỷ lệ tương tác, tỷ lệ thoát, thời gian đọc và chuyển đổi.\n"
            "- **Đối chiếu Search Console**: Ghép thứ hạng & lượt nhấp tự nhiên cho từng URL được AI trích dẫn, đồng thời lọc ra các **truy vấn câu hỏi / hội thoại dài** dễ xuất hiện trên **Google AI Overviews**.\n"
            "- **Sổ ghi nhận trích dẫn không nhấp (Zero-click)**: Lưu thêm các lần kiểm tra thực tế trên Google AI Overviews / ChatGPT khi thấy URL được trích dẫn nguồn nhưng khách đọc trực tiếp chưa bấm link.\n"
            "- Để chấm điểm kỹ thuật 8 hạng mục tối ưu cho AI Bots (`/llms.txt`, `/robots.txt`, Schema…), xem tab **GEO tháng** ngay bên cạnh."
        )
        if not an["ga4"]:
            st.info(an.get("ga4_loi") or "Chưa kết nối GA4 – điền GA4_PROPERTY_ID trong mục Cài đặt › Dự án & Website rồi bấm Cập nhật từ Google để tự động theo dõi lưu lượng & URL được AI trích dẫn.")
        else:
            ak = st.columns(5)
            ak[0].metric(
                "Phiên từ AI tạo sinh",
                f"{t_ai_top['sessions']:,}",
                delta=(t_ai_top["sessions"] - (t_ai_top["sessions_truoc"] or 0)) if (ga_so and t_ai_top["sessions_truoc"] is not None) else None,
                help=f"Nguồn: GA4. Chiếm {t_ai_top['ty_trong_phien'] * 100:.1f}% tổng phiên toàn site trong kỳ.",
            )
            ak[1].metric(
                "Người dùng từ AI",
                f"{t_ai_top['users']:,}",
                delta=(t_ai_top["users"] - (t_ai_top["users_truoc"] or 0)) if (ga_so and t_ai_top["users_truoc"] is not None) else None,
                help="Nguồn: GA4 (`totalUsers` đến từ các nền tảng AI tạo sinh).",
            )
            ak[2].metric(
                "URL được AI trích dẫn",
                f"{t_ai_top['so_url']:,}",
                delta=(t_ai_top["so_url"] - (t_ai_top["so_url_truoc"] or 0)) if (ga_so and t_ai_top["so_url_truoc"] is not None) else None,
                help=f"Số trang đích trên `{ACTIVE_HOST}` được các nền tảng AI trích dẫn và dẫn người dùng vào ({t_ai_top['so_nen_tang']} nền tảng AI).",
            )
            ak[3].metric(
                "Tỷ lệ tương tác khách AI",
                f"{t_ai_top['engagement_rate'] * 100:.1f}%" if t_ai_top["sessions"] else "–",
                help=(f"Tỷ lệ thoát khách AI: {t_ai_top['bounce_rate'] * 100:.1f}% · "
                      f"Thời gian tương tác TB: {ats.fmt_thoi_gian_tb(t_ai_top['avg_sec'])}."),
            )
            ak[4].metric(
                "Sự kiện quan trọng từ AI",
                f"{int(round(t_ai_top['key_events'])):,}",
                delta=(int(round(t_ai_top["key_events"] - (t_ai_top["key_events_truoc"] or 0)))) if (ga_so and t_ai_top["key_events_truoc"] is not None) else None,
                help="Số lượt sự kiện quan trọng (`keyEvents`) thực hiện bởi người dùng đến từ các công cụ AI tạo sinh.",
            )

            ai_daily_s = ai_series(ai_res.get("ai_ngay") or [], unit)
            if ai_daily_s and any(r["sessions"] > 0 for r in ai_daily_s):
                u_ai = unit.lower()
                ac1, ac2 = st.columns(2)
                with ac1:
                    ch_ai_s = daily_chart(ai_daily_s, "sessions", f"Phiên từ AI tạo sinh theo {u_ai}", annotations=anns_gsc)
                    if ch_ai_s is not None:
                        st.altair_chart(ch_ai_s, width="stretch")
                with ac2:
                    ch_ai_u = daily_chart(ai_daily_s, "so_url", f"Số URL được AI trích dẫn theo {u_ai}", annotations=anns_gsc)
                    if ch_ai_u is not None:
                        st.altair_chart(ch_ai_u, width="stretch")

            tieu_de(
                f"Danh sách URL được AI tạo sinh trích dẫn ({len(ai_res['url_trich_dan'])} URL)",
                sub=True,
                tom_tat="Các trang trên website được công cụ AI dẫn nguồn và mang người dùng vào trong kỳ (bấm chọn dòng để xem đủ nội dung và mở thẳng trang đích).",
            )
            df_ai_urls = ai_cited_urls_table(ai_res, has_prev=has_prev_cmp, co_mo_rong=co_mr_top)
            show_table(
                df_ai_urls,
                "g-ai-cited-urls",
                empty="Chưa ghi nhận lượt nhấp nào từ các công cụ AI tạo sinh trong kỳ đang chọn.",
                column_config={
                    "Tiêu đề trang": st.column_config.TextColumn(width="medium"),
                    "Nền tảng AI trích dẫn": st.column_config.TextColumn(width="medium"),
                },
            )

            tieu_de(
                f"Hiệu quả theo từng Nền tảng AI tạo sinh ({len(ai_res['nen_tang'])} nền tảng)",
                sub=True,
                tom_tat="Đối chiếu lưu lượng, độ tương tác, tỷ lệ thoát và chuyển đổi giữa ChatGPT, Google Gemini, Perplexity, Claude, Copilot…",
            )
            df_ai_plats = ai_platforms_table(ai_res, has_prev=has_prev_cmp, co_mo_rong=co_mr_top)
            show_table(
                df_ai_plats,
                "g-ai-platforms",
                empty="Chưa có dữ liệu theo nền tảng AI trong kỳ này.",
                column_config={"URL được trích dẫn": st.column_config.TextColumn(width="large")},
            )

        zc_list = ai_res.get("nghi_zero_click") or []
        tieu_de(
            f"Từ khoá Top 1–5 nghi bị AI Overviews / Zero-click hút nhấp ({len(zc_list)})",
            sub=True,
            tom_tat="Các từ khoá phi thương hiệu giữ vững thứ hạng Top 1–5 (hiển thị không giảm) nhưng CTR sụt mạnh ≥ 35% hoặc thấp bất thường – dấu hiệu hộp AI Overviews / Featured Snippet chiếm câu trả lời trực tiếp trên SERP.",
        )
        if zc_list:
            show_table(
                ai_zero_click_table(ai_res, has_prev=has_prev_cmp),
                "g-ai-zero-click",
                column_config={
                    "Dấu hiệu nhận diện": st.column_config.TextColumn(width="medium"),
                    "Việc nên làm": st.column_config.TextColumn(width="large"),
                },
            )
        else:
            st.success("Không phát hiện từ khoá Top 1–5 nào bị sụt giảm CTR bất thường do Zero-click / AI Overviews trong kỳ này.")

        sn_list = ai_res.get("co_hoi_doan_trich") or []
        tieu_de(
            f"Cơ hội tối ưu chiếm Đoạn trích (Featured Snippet & AI Overviews — Top 1–10) ({len(sn_list)})",
            sub=True,
            tom_tat="Đối chiếu trực tiếp các truy vấn câu hỏi / hướng dẫn / so sánh đang ở Top 1–10 với cấu trúc HTML thật của trang đích (Mở bài 40–60 chữ · H2 khớp câu hỏi · Danh sách ul/ol · Bảng table).",
        )
        if sn_list:
            show_table(
                ai_snippet_opps_table(ai_res),
                "g-ai-snippet-opps",
                column_config={
                    "Truy vấn câu hỏi / so sánh": st.column_config.TextColumn(width="medium"),
                    "Hiện trạng HTML trang đích": st.column_config.TextColumn(width="medium"),
                    "Việc cần sửa trên bài để chiếm đoạn trích": st.column_config.TextColumn(width="large"),
                },
            )
        else:
            st.caption("Chưa có truy vấn câu hỏi / so sánh nào ở Top 1–10 đủ lượt hiển thị trong kỳ này.")

        tieu_de(
            f"Toàn bộ truy vấn câu hỏi / hội thoại tiềm năng cho AI Search ({len(ai_res['truy_van_hoi_thoai'])})",
            sub=True,
            tom_tat="Tất cả các truy vấn dạng câu hỏi hoặc cụm dài từ Search Console (kể cả ngoài Top 10) dễ kích hoạt câu trả lời AI tổng hợp.",
        )
        if ai_res["truy_van_hoi_thoai"]:
            df_conv = pd.DataFrame([{
                "Truy vấn câu hỏi / hội thoại (GSC)": r["tu_khoa"],
                "URL đang xếp hạng": r["trang"] or "–",
                "Trích dẫn AI (GA4)": "🟢 Đã có khách từ AI" if r["da_co_ai"] else "⚪ Chưa có nhấp AI",
                "Điểm HTML (/4)": r.get("diem_cau_truc"),
                "Lượt nhấp (GSC)": r["clicks"],
                "Lượt hiển thị (GSC)": r["impressions"],
                "CTR %": round(r["ctr"] * 100, 1),
                "Vị trí TB": round(r["position"], 1) if r.get("position") else None,
                "Gợi ý cấu trúc bài": r.get("goi_y_toi_uu") or "",
            } for r in ai_res["truy_van_hoi_thoai"]])
            show_table(
                df_conv,
                "g-ai-conv-queries",
                column_config={
                    "Truy vấn câu hỏi / hội thoại (GSC)": st.column_config.TextColumn(width="medium"),
                    "Gợi ý cấu trúc bài": st.column_config.TextColumn(width="large"),
                },
            )
        else:
            st.caption("Chưa có truy vấn dạng câu hỏi dài nào trong kỳ đang chọn.")

        known_u_for_cit = [r["path"] for r in (_c_run_gsc["pages"].values() if _c_run_gsc else []) if r.get("path")]
        render_so_trich_dan_ai_fragment(known_u_for_cit)

    xl_name, xl_bytes = google_excel(str(cur[0]), str(cur[1]), cmp, _sync_sig, irun["id"] if irun else None,
                                     prev_a=str(prev[0]) if prev else "", prev_b=str(prev[1]) if prev else "")
    g_dl1, g_dl2 = st.columns([2.4, 2.2])
    g_dl1.download_button("Tải báo cáo Excel của kỳ này (chọn Tháng trước = báo cáo tháng)", xl_bytes, file_name=xl_name,
                          mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    with g_dl2:
        _xbc_sec = "suy_giam" if gsc_idx == 10 else ("ai_tao_sinh" if gsc_idx == 11 else ("geo" if gsc_idx == 8 else "gsc_ga4"))
        thanh_xuat_nhanh_trang(_xbc_sec, "gsc-xbc", cur_range=cur, prev_range=prev)
    if site == "live":
        nguon_dong_cuoi("gsc")

# ============================================================== Từ khoá mục tiêu
elif page in ("🎯 Từ khoá", "Từ khoá"):
    first, last = data_bounds()
    tieu_de("Từ khoá mục tiêu", "Theo dõi theo **bộ từ khoá** – mỗi bộ có thể chọn **một hoặc nhiều quốc gia mục tiêu** "
               "và một mục tiêu vị trí (top 3 / 10 / 20), vd. \"Sản phẩm chủ lực – Việt Nam\".\n\n"
               "- **Vị trí** = vị trí TRUNG BÌNH trên Google (Search Console), không phải một lần tìm cụ thể.\n"
               "- Một từ khoá có thể dẫn tới **nhiều URL** trên Google – bảng hiện đầy đủ số URL và chi tiết từng URL.\n"
               "- **On-page**: điểm trang đích của từ khoá (thu gọn ở cuối trang, mở khi cần).\n\n"
               "Thêm / sửa / xoá từ khoá: khung **Quản lý bộ từ khoá**.",
            tom_tat=f"Nguồn: Search Console tới {last:%d/%m/%Y} · On-page: Quét website" if last else None)
    if not last:
        st.info("Chưa có dữ liệu Search Console – vào mục Search Console & GA4 bấm **Cập nhật từ Google**.")
        st.stop()
    sets = tk.list_sets()
    paths_all = [""] + cwv_all_pages(site)
    with st.expander("Quản lý bộ từ khoá" + (f" ({len(sets)} bộ)" if sets else ""), expanded=not sets, key="exp-ql-tk"):
        m1, m2, m3 = st.tabs(["Tạo bộ mới", "Thêm / sửa / xoá từ khoá", "Sửa / xoá bộ"], key="tabs-ql-tk")
        with m1:
            with st.container(border=True, key="card-form-tk-new"):
                st.html(
                    '<div class="hdr-form-head">'
                    '<span class="hdr-form-step">1</span>'
                    '<span class="hdr-form-title">Tạo bộ từ khoá mới</span>'
                    '<span class="hdr-form-sub">Đặt tên bộ, chọn quốc gia mục tiêu, mục tiêu vị trí và chỉ số chính</span>'
                    '</div>'
                )
                c1, c2, c3, c4_cs = st.columns([2.2, 2.0, 1.2, 1.4])
                nb_ten = c1.text_input("Tên bộ", key="tkb-ten", placeholder="vd. Sản phẩm chủ lực – Việt Nam")
                nb_qg = chon_thi_truong_multi("Thị trường mục tiêu (1 hoặc nhiều quốc gia)", "", "tkb-qg", container=c2)
                nb_mt = c3.selectbox("Mục tiêu", list(tk.MUC_TIEU), index=1, format_func=tk.MUC_TIEU.get, key="tkb-mt")
                nb_cs = c4_cs.selectbox("Chỉ số chính", list(tk.CHI_SO_BO), index=0, format_func=tk.CHI_SO_BO.get, key="tkb-cs")
                if st.button("Tạo bộ", type="primary", disabled=not nb_ten.strip(), key="tkb-tao"):
                    new_id = tk.add_set(nb_ten, nb_qg, nb_mt)
                    tk.set_chi_so_bo(new_id, nb_cs)
                    dat_chon_id("tkb-chon", new_id, "tkb_chon")
                    dat_chon_id("tkb-sua", new_id, "tkb_sua")
                    st.toast(f"Đã tạo bộ \"{nb_ten}\" – thêm từ khoá ở tab bên cạnh")
                    st.rerun()
        with m2:
            if not sets:
                st.caption("Tạo bộ trước.")
            else:
                @fragment_du_an
                def _khung_quan_ly_tu_khoa_bo():
                    sets_f = tk.list_sets()
                    if not sets_f:
                        st.caption("Tạo bộ trước.")
                        return
                    ids_ = [b["id"] for b in sets_f]
                    bid = chon_id_co_nho(
                        "Bộ đang làm việc", ids_, "tkb-chon", pref_key="tkb_chon",
                        sync_keys=[("tkb-sua", "tkb_sua")],
                        format_func=lambda i: next(f"{b['ten']} · {tt.ten(b['thi_truong'])}" for b in sets_f if b["id"] == i)
                    )
                    bo = next(b for b in sets_f if b["id"] == bid)
                    kws_b = tk.list_keywords(bid)

                    with st.container(border=True, key=f"card-form-tk-add-{bid}"):
                        st.html(
                            '<div class="hdr-form-head">'
                            '<span class="hdr-form-step">1</span>'
                            f'<span class="hdr-form-title">Thêm từ khoá & gắn Trang đích — {html_escape(bo["ten"])} ({len(kws_b)} từ)</span>'
                            '<span class="hdr-form-sub">Nhập 1 từ khoá hoặc dán danh sách nhiều từ khoá (1 từ khoá có thể gắn 1 hoặc nhiều trang đích)</span>'
                            '</div>'
                        )
                        a1, a2 = st.columns([2.2, 2.8])
                        in_ver = st.session_state.get(f"tk-in-ver-{bid}", 0)
                        new_kw_raw = a1.text_area(
                            "Nhập một hoặc nhiều từ khoá (mỗi dòng 1 từ, ngăn cách phẩy/chấm phẩy, hoặc `từ khoá | /url-1/, /url-2/`)",
                            key=f"tk-new-{bid}-{in_ver}", height=104,
                            placeholder="phần mềm quản lý bán hàng\ngiải pháp quản trị doanh nghiệp\nbảng giá dịch vụ")
                        new_kind = a1.selectbox("Kiểu khớp", list(tk.KIEU_KHOP), format_func=tk.KIEU_KHOP.get, key=f"tk-kind-{bid}",
                                                help="Đúng từ khoá: chỉ đúng cụm đó. Có chứa: gộp mọi cách tìm có chứa cụm đó.")
                        with a2:
                            new_pages_sel = chon_url_multi_co_loc(
                                "Trang đích mong muốn (tuỳ chọn – chọn 1 hoặc nhiều URL)",
                                [p for p in paths_all if p], f"tk-page-{bid}-{in_ver}",
                                default=[], placeholder="— để trống hoặc chọn 1 / nhiều URL đích —"
                            )
                        new_page = tk.join_trang_dich(new_pages_sel)
                        parsed_kws = tk.parse_keywords_input(new_kw_raw, default_kieu=new_kind, default_trang_dich=new_page)
                        btn_lbl = f"Thêm {len(parsed_kws)} từ khoá vào bộ" if len(parsed_kws) > 1 else "Thêm từ khoá vào bộ"
                        if st.button(btn_lbl, type="primary", disabled=not parsed_kws, key=f"tk-add-{bid}"):
                            res_b = tk.add_keywords_bulk(bid, parsed_kws, new_kind, new_page, cap_nhat_neu_co=True, gop_trang_dich=True)
                            msg_parts = [f"thêm mới {res_b.get('them_moi', res_b.get('added', 0))}"]
                            if res_b.get("cap_nhat") or res_b.get("updated"):
                                msg_parts.append(f"gộp thêm URL đích / cập nhật {res_b.get('cap_nhat', res_b.get('updated', 0))}")
                            if res_b.get("bo_qua") or res_b.get("skipped"):
                                msg_parts.append(f"giữ nguyên {res_b.get('bo_qua', res_b.get('skipped', 0))} từ đã có")
                            dat_chon_id("tkb-chon", bid, "tkb_chon")
                            st.session_state[f"tk-in-ver-{bid}"] = in_ver + 1
                            st.session_state[f"tk-ed-ver-{bid}"] = st.session_state.get(f"tk-ed-ver-{bid}", 0) + 1
                            st.session_state[f"tk-msg-{bid}"] = f"Đã lưu vào **{bo['ten']}**: " + ", ".join(msg_parts)
                            rerun_tai_cho()
                        if st.session_state.get(f"tk-msg-{bid}"):
                            st.success(st.session_state.pop(f"tk-msg-{bid}"))

                    with st.container(border=True, key=f"card-form-tk-sug-{bid}"):
                        st.html(
                            f'<div class="hdr-form-head">'
                            f'<span class="hdr-form-step">2</span>'
                            f'<span class="hdr-form-title">Gợi ý từ khoá cho bộ này ({tt.ten(bo["thi_truong"])}, 28 ngày gần nhất)</span>'
                            f'<span class="hdr-form-sub">Chọn nhanh các cụm từ đang có lượt hiển thị thực tế trên Search Console</span>'
                            f'</div>'
                        )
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
                                                format_func=lambda q: ("[GSC] " if opt_map[q][0] == "gsc" else "[Chiến lược] ") + opt_map[q][4],
                                                placeholder="Chọn từ khoá đang có lượt hiển thị trên Search Console...",
                                                label_visibility="collapsed")
                        if st.button(f"Thêm {len(pick_s)} từ khoá gợi ý đã chọn", disabled=not pick_s, key=f"tk-add-sug-{bid}"):
                            for q in pick_s:
                                tk.add_keyword(q, opt_map[q][2], opt_map[q][3], bo_id=bid)
                            dat_chon_id("tkb-chon", bid, "tkb_chon")
                            st.session_state[f"tk-ed-ver-{bid}"] = st.session_state.get(f"tk-ed-ver-{bid}", 0) + 1
                            st.toast(f"Đã thêm {len(pick_s)} từ khoá gợi ý vào {bo['ten']}")
                            rerun_tai_cho()

                    kws_b = tk.list_keywords(bid)
                    if kws_b:
                        with st.container(border=True, key=f"card-form-tk-ed-{bid}"):
                            st.html(
                                f'<div class="hdr-form-head">'
                                f'<span class="hdr-form-step">3</span>'
                                f'<span class="hdr-form-title">Từ khoá trong bộ ({len(kws_b)} từ)</span>'
                                f'<span class="hdr-form-sub">Sửa trực tiếp Từ khoá / Kiểu khớp / Trang đích trong bảng, tích Xoá để bỏ rồi bấm Lưu</span>'
                                f'</div>'
                            )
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

                            def _clean_cell(v, skip=None):
                                if v is None or (isinstance(v, float) and pd.isna(v)) or v == skip:
                                    return ""
                                return str(v).strip()

                            changed = [(o, n) for o, n in zip(kws_b, ed.to_dict("records")) if not n["Xoá"] and (
                                " ".join(_clean_cell(n["Từ khoá"]).lower().split()) != o["tu_khoa"]
                                or _clean_cell(n["Kiểu khớp"]) != tk.KIEU_KHOP.get(o["kieu"])
                                or tk.join_trang_dich(_clean_cell(n["Trang đích"], KDAT)) != (o["trang_dich"] or "")
                                or _clean_cell(n["Ghi chú"]) != (o["ghi_chu"] or ""))]
                            label = " · ".join(x for x in (f"sửa {len(changed)}" if changed else "",
                                                           f"xoá {n_del}" if n_del else "") if x)
                            b_ed1, b_ed2 = st.columns([1.8, 2.6])
                            if b_ed1.button(f"Lưu thay đổi ({label})" if label else "Lưu thay đổi", type="primary",
                                            disabled=not label, key=f"tk-ed-save-{bid}"):
                                rev = {v: k for k, v in tk.KIEU_KHOP.items()}
                                tk.remove_keywords([o["tu_khoa"] for o, n in zip(kws_b, ed.to_dict("records")) if n["Xoá"]], bid)
                                errs = [e for e in (tk.update_keyword(bid, o["tu_khoa"], _clean_cell(n["Từ khoá"]), rev.get(_clean_cell(n["Kiểu khớp"])),
                                                                      _clean_cell(n["Trang đích"], KDAT),
                                                                      _clean_cell(n["Ghi chú"]))
                                                    for o, n in changed) if e]
                                dat_chon_id("tkb-chon", bid, "tkb_chon")
                                st.session_state[f"tk-ed-ver-{bid}"] = ver + 1
                                if errs:
                                    st.session_state["tk-ed-loi"] = errs
                                else:
                                    st.toast(f"Đã lưu ({label})")
                                rerun_tai_cho()
                            if b_ed2.button("Cập nhật bảng báo cáo bên dưới", key=f"tk-ed-sync-main-{bid}"):
                                dat_chon_id("tkb-chon", bid, "tkb_chon")
                                st.rerun()
                            for e in st.session_state.pop("tk-ed-loi", []):
                                st.error(f"Chưa lưu được: {e}")

                _khung_quan_ly_tu_khoa_bo()
        with m3:
            if not sets:
                st.caption("Chưa có bộ nào.")
            else:
                @fragment_du_an
                def _khung_sua_xoa_bo_tk():
                    sets_f = tk.list_sets()
                    if not sets_f:
                        st.caption("Chưa có bộ nào.")
                        return
                    eid = chon_id_co_nho(
                        "Bộ", [b["id"] for b in sets_f], "tkb-sua", pref_key="tkb_sua",
                        sync_keys=[("tkb-chon", "tkb_chon")],
                        format_func=lambda i: next(f"{b['ten']} · {tt.ten(b['thi_truong'])}" for b in sets_f if b["id"] == i)
                    )
                    eb = next(b for b in sets_f if b["id"] == eid)
                    kws_eb = [k["tu_khoa"] for k in tk.list_keywords(eid)]
                    with st.container(border=True, key=f"card-form-tk-editset-{eid}"):
                        st.html(
                            '<div class="hdr-form-head">'
                            '<span class="hdr-form-step">1</span>'
                            f'<span class="hdr-form-title">Sửa thông tin hoặc xoá bộ từ khoá — {html_escape(eb["ten"])} ({eb["n"]} từ)</span>'
                            '</div>'
                        )
                        e1, e2, e3, e4_cs = st.columns([2.2, 2.0, 1.2, 1.4])
                        e_ten = e1.text_input("Tên bộ", value=eb["ten"], key=f"tkb-eten-{eid}")
                        e_qg = chon_thi_truong_multi("Thị trường mục tiêu (1 hoặc nhiều quốc gia)", eb["thi_truong"],
                                                     f"tkb-eqg-{eid}", queries=kws_eb, container=e2)
                        e_mt = e3.selectbox("Mục tiêu", list(tk.MUC_TIEU), index=list(tk.MUC_TIEU).index(eb["muc_tieu"])
                                            if eb["muc_tieu"] in tk.MUC_TIEU else 1, format_func=tk.MUC_TIEU.get,
                                            key=f"tkb-emt-{eid}")
                        cs_eb = eb.get("chi_so_chinh") if tk.hop_le_chi_so_bo(eb.get("chi_so_chinh")) else tk.CHI_SO_BO_MAC_DINH
                        cs_bo_opts = list(tk.CHI_SO_BO)
                        e_cs = e4_cs.selectbox("Chỉ số chính", cs_bo_opts, index=cs_bo_opts.index(cs_eb),
                                               format_func=tk.CHI_SO_BO.get, key=f"tkb-ecs-{eid}")
                        goi_y_qg = tk.goi_y_quoc_gia_bo(eid, last - timedelta(days=27), last)
                        cur_qgs = set(tt.parse_codes(e_qg))
                        new_qgs = [(c_, imp_, clk_) for c_, imp_, clk_ in goi_y_qg if c_ not in cur_qgs and imp_ > 0]
                        if new_qgs:
                            st.caption("Quốc gia đang có lượt tìm các từ khoá trong bộ này (GSC 28 ngày): "
                                       + " · ".join(f"{tt.ten(c_)} ({imp_:,} hiển thị, {clk_} nhấp)" for c_, imp_, clk_ in new_qgs[:8]))
                        s1, s_sync, s2 = st.columns([1.2, 2.0, 2.6])
                        if s1.button("Lưu", type="primary", key=f"tkb-luu-{eid}"):
                            tk.update_set(eid, e_ten, e_qg, e_mt)
                            tk.set_chi_so_bo(eid, e_cs)
                            dat_chon_id("tkb-sua", eid, "tkb_sua")
                            dat_chon_id("tkb-chon", eid, "tkb_chon")
                            st.session_state[f"tkb-sua-msg-{eid}"] = f"Đã cập nhật bộ **{e_ten}**"
                            rerun_tai_cho()
                        if s_sync.button("Cập nhật bảng báo cáo bên dưới", key=f"tkb-sync-main-{eid}"):
                            dat_chon_id("tkb-sua", eid, "tkb_sua")
                            st.rerun()
                        if st.session_state.get(f"tkb-sua-msg-{eid}"):
                            st.success(st.session_state.pop(f"tkb-sua-msg-{eid}"))
                        sure = s2.checkbox(f"Xoá bộ \"{eb['ten']}\" và {eb['n']} từ khoá trong bộ", key=f"tkb-xoa-ok-{eid}")
                        if s2.button("Xoá bộ", disabled=not sure, key=f"tkb-xoa-{eid}"):
                            tk.delete_set(eid)
                            st.rerun()

                _khung_sua_xoa_bo_tk()
    if not sets:
        st.info("Chưa có bộ từ khoá nào – tạo bộ đầu tiên ở khung trên (vd. \"Sản phẩm chủ lực – Việt Nam\", thị trường Việt Nam).")
        st.stop()

    cur, prev, unit, nn_tk = ky_card("tk", "7 ngày gần nhất", nn=True)
    sets_hien_thi = chon_bo_hien_thi(
        sets, "tk", "tk_bo_hien_thi", "bộ từ khoá",
        active_id_key="tkb-chon",
        format_item=lambda b: f"{b['ten']} · {tt.ten(b['thi_truong'])} ({b['n']} từ)",
    )
    op_run, op_pages = op_ban_quet(site)
    op_cap = op_cap_tat_ca()
    op_all, op_bo = [], {}                    # kết quả on-page các bộ đang hiển thị (gộp cặp trùng) – vẽ ở phần cuối trang
    if any(b["thi_truong"] for b in sets_hien_thi):
        if not tt.co_du_lieu():
            st.warning("Chưa có dữ liệu theo quốc gia – vào Search Console & GA4 bấm **Cập nhật từ Google** một lần.")
        huong_dan(QG_NOTE)
    for bo in sets_hien_thi:
        kws_b = tk.list_keywords(bo["id"])
        rows_tk = tk.stats(cur, prev, kws_b, bo["thi_truong"]) if kws_b else []
        n_bo = len(rows_tk)
        if nn_tk != "Cả hai":   # ngôn ngữ theo trang đích; chưa đặt thì theo trang Google đang xếp; không có trang → bỏ
            rows_tk = [
                k for k in rows_tk
                if any(
                    ngon_ngu(urlparse(p).path or "/") == nn_tk.lower()
                    for p in (tk.parse_trang_dich(k.get("trang_dich")) or ([k["cur"]["top_page"]] if k["cur"]["top_page"] else []))
                )
            ]
        sm = tk.tom_tat_bo(rows_tk, bo["muc_tieu"])
        al = tk.alerts(rows_tk)
        c_, p_ = sm["cur"], sm["prev"]
        onp_list = defaultdict(list)
        if op_pages and rows_tk:
            for r_ in op.cham_bo(rows_tk, op_pages, {k["tu_khoa"]: k["cur"]["top_page"] for k in rows_tk}, op_cap):
                onp_list[r_["tu_khoa"]].append(r_)
                if r_["path"] and (r_["tu_khoa"], r_["path"]) not in {(x["tu_khoa"], x["path"]) for x in op_all}:
                    op_all.append(r_)
                    op_bo[r_["tu_khoa"]] = bo["ten"]
        onp_dat_bo = sum(
            1 for kw_ in [k["tu_khoa"] for k in rows_tk]
            if onp_list.get(kw_) and any(r_.get("toi_da") and r_.get("diem") == r_.get("toi_da") for r_ in onp_list[kw_])
        )
        cs_bo = bo.get("chi_so_chinh") if tk.hop_le_chi_so_bo(bo.get("chi_so_chinh")) else tk.CHI_SO_BO_MAC_DINH
        hien_thi_bo = tk.get_chi_so_hien_thi_bo(bo)
        with st.container(border=True, key=f"card-bo-{bo['id']}"):
            hd_tk1, hd_tk2 = st.columns([4.2, 1.6], vertical_alignment="center")
            hd_tk1.html(
                f'<div class="hdr-group"><b>{html_escape(bo["ten"])}</b>'
                f'<span class="hdr-chip">{tt.ten(bo["thi_truong"])}</span>'
                f'<span class="hdr-chip">Mục tiêu: {tk.MUC_TIEU.get(bo["muc_tieu"], bo["muc_tieu"])}</span>'
                f'<span class="hdr-chip">Chỉ số chính: {html_escape(tk.CHI_SO_BO.get(cs_bo, cs_bo))}</span>'
                + (f'<span class="hdr-chip">{c_["co_so"]} / {sm["n"]} từ khoá có số (GSC)</span>' if rows_tk else "")
                + (f'<span class="hdr-chip">{nn_tk}: {len(rows_tk)} / {n_bo} từ khoá</span>' if nn_tk != "Cả hai" else "")
                + (f'<span class="hdr-chip">⚠️ {len([a for a in al if a["muc_do"] != "thong_tin"])} cảnh báo</span>'
                   if any(a["muc_do"] != "thong_tin" for a in al) else "")
                + "</div>"
            )
            cot_hien_thi_bo = get_saved_table_cols(f"tk-tbl-{bo['id']}", tk.COT_BANG_TU_KHOA)
            cot_hien_thi_tk_ct = get_saved_table_cols("tk-multi-url", COT_BANG_TK_URL_CT)
            ver_tk_pop = st.session_state.get(f"_col_ver_tk-tbl-{bo['id']}", 0)
            ver_tk_ct = st.session_state.get("_col_ver_tk-multi-url", 0)
            with hd_tk2.popover("Tuỳ chỉnh chỉ số & cột"):
                st.markdown("**1. Chọn các chỉ số hiển thị trên 4 thẻ xem nhanh** (tương tự bên Theo dõi URL):")
                cs_bo_opts = list(tk.CHI_SO_BO)
                pick_cs_bo = st.selectbox(
                    "Chỉ số chính (đứng đầu, viền nhấn)",
                    cs_bo_opts, index=cs_bo_opts.index(cs_bo),
                    format_func=tk.CHI_SO_BO.get, key=f"tk-pop-cs-{bo['id']}"
                )
                other_bo_opts = [k for k in cs_bo_opts if k != pick_cs_bo]
                default_bo_others = [k for k in hien_thi_bo if k != pick_cs_bo and k in other_bo_opts]
                if len(default_bo_others) < 3:
                    for k_ in tk.mac_dinh_hien_thi_bo(pick_cs_bo):
                        if k_ != pick_cs_bo and k_ not in default_bo_others and k_ in other_bo_opts:
                            default_bo_others.append(k_)
                pick_bo_others = st.multiselect(
                    "Các chỉ số theo dõi thêm (chọn ít nhất 3 để đủ 4 thẻ xem nhanh)",
                    other_bo_opts, default=default_bo_others,
                    format_func=tk.CHI_SO_BO.get, key=f"tk-pop-ht-{bo['id']}"
                )
                st.markdown("**2. Chọn các cột hiển thị cố định trong bảng từ khoá:**")
                selectable_cols = [c for c in tk.COT_BANG_TU_KHOA if c != "Từ khoá"]
                default_cols_bo = [c for c in cot_hien_thi_bo if c in selectable_cols]
                pick_cols_bo = st.multiselect(
                    "Các cột hiển thị (cột Từ khoá luôn cố định ở đầu)",
                    selectable_cols, default=default_cols_bo, key=f"tk-pop-cols-{bo['id']}-{ver_tk_pop}"
                )
                st.markdown("**3. Chọn các cột bảng Chi tiết từ khoá dẫn tới URL (GSC):**")
                sel_tk_ct_opts = [c for c in COT_BANG_TK_URL_CT if c != "Từ khoá"]
                def_tk_ct_cols = [c for c in cot_hien_thi_tk_ct if c in sel_tk_ct_opts]
                pick_tk_ct_cols = st.multiselect(
                    "Các cột bảng chi tiết URL (cột Từ khoá luôn cố định ở đầu)",
                    sel_tk_ct_opts, default=def_tk_ct_cols, key=f"tk-pop-ct-cols-{bo['id']}-{ver_tk_ct}"
                )
                pc1, pc2 = st.columns(2)
                if pc1.button("Lưu hiển thị bộ này", type="primary", key=f"tk-pop-save-{bo['id']}"):
                    tk.set_chi_so_bo(bo["id"], pick_cs_bo)
                    tk.set_chi_so_hien_thi_bo(bo["id"], [pick_cs_bo] + pick_bo_others)
                    set_saved_table_cols(f"tk-tbl-{bo['id']}", ["Từ khoá"] + pick_cols_bo, tk.COT_BANG_TU_KHOA)
                    set_saved_table_cols("tk-multi-url", ["Từ khoá"] + pick_tk_ct_cols, COT_BANG_TK_URL_CT)
                    st.toast(f"Đã lưu cấu hình hiển thị cho bộ \"{bo['ten']}\"")
                    st.rerun()
                if pc2.button("Khôi phục mặc định", key=f"tk-pop-reset-{bo['id']}"):
                    tk.set_chi_so_bo(bo["id"], tk.CHI_SO_BO_MAC_DINH)
                    tk.set_chi_so_hien_thi_bo(bo["id"], [])
                    set_saved_table_cols(f"tk-tbl-{bo['id']}", None, tk.COT_BANG_TU_KHOA)
                    set_saved_table_cols("tk-multi-url", None, COT_BANG_TK_URL_CT)
                    st.toast(f"Đã khôi phục mặc định cho bộ \"{bo['ten']}\"")
                    st.rerun()
            if not kws_b:
                st.caption("Bộ chưa có từ khoá – thêm ở Quản lý bộ từ khoá › Thêm / sửa / xoá từ khoá.")
                continue
            if not rows_tk:
                st.caption(f"Bộ không có từ khoá nào có trang {nn_tk} – đổi công tắc Ngôn ngữ trang ở khung kỳ phía trên.")
                continue
            the_bo = {
                "dat": lambda col: col.metric(
                    f"Đạt top {bo['muc_tieu']}", f"{c_['dat']} / {sm['n']}",
                    delta=doi(c_["dat"], p_["dat"] if prev else None),
                    help=f"Nguồn: Search Console. Số từ khoá có vị trí TB ≤ {bo['muc_tieu']} (mục tiêu của bộ).",
                ),
                "vi_tri": lambda col: vt_metric(
                    col, "Vị trí TB", f"{c_['vi_tri']:.1f}" if c_["vi_tri"] else "–",
                    c_["vi_tri"], p_["vi_tri"] if prev else None,
                    help="Nguồn: Search Console. " + VT_HELP,
                ),
                "clicks": lambda col: col.metric(
                    "Lượt nhấp", f"{c_['clicks']:,}",
                    delta=doi(c_["clicks"], p_["clicks"] if prev else None),
                    help="Nguồn: Search Console. Tổng lượt nhấp của các từ khoá trong bộ.",
                ),
                "impressions": lambda col: col.metric(
                    "Lượt hiển thị", f"{c_['impressions']:,}",
                    delta=doi(c_["impressions"], p_["impressions"] if prev else None),
                    help="Nguồn: Search Console. Tổng lượt hiển thị của các từ khoá trong bộ.",
                ),
                "ctr": lambda col: col.metric(
                    "CTR %", f"{c_['ctr']:.1f}%",
                    delta=f"{c_['ctr'] - p_['ctr']:+.1f} điểm %" if (prev and p_.get("impressions")) else None,
                    help="Nguồn: Search Console. Tỷ lệ nhấp = Lượt nhấp / Lượt hiển thị.",
                ),
                "top3": lambda col: col.metric(
                    "Top 3", f"{c_['top3']} / {sm['n']}",
                    delta=doi(c_["top3"], p_["top3"] if prev else None),
                    help="Nguồn: Search Console. Số từ khoá có vị trí TB trong Top 1–3.",
                ),
                "top10": lambda col: col.metric(
                    "Top 10 (Trang 1)", f"{c_['top10']} / {sm['n']}",
                    delta=doi(c_["top10"], p_["top10"] if prev else None),
                    help="Nguồn: Search Console. Số từ khoá có vị trí TB trong Top 1–10.",
                ),
                "co_so": lambda col: col.metric(
                    "Có số / tổng", f"{c_['co_so']} / {sm['n']}",
                    delta=doi(c_["co_so"], p_["co_so"] if prev else None),
                    help="Nguồn: Search Console. Số từ khoá có lượt hiển thị trong kỳ (từ khoá quá ít lượt tìm thì Google ẩn).",
                ),
                "dung_trang": lambda col: col.metric(
                    "Đúng trang đích", f"{c_['dung_trang']} / {sm.get('co_trang_dich') or sm['n']}",
                    delta=doi(c_["dung_trang"], p_["dung_trang"] if prev else None),
                    help="Nguồn: Search Console. Số từ khoá đang được Google xếp hạng đúng vào URL đích đã gắn.",
                ),
                "onpage_dat": lambda col: col.metric(
                    "Chuẩn On-page (6/6)", f"{onp_dat_bo} / {sm['n']}",
                    help="Nguồn: Quét website. Số từ khoá đạt tối đa 6/6 điểm On-page trên trang đích.",
                ),
            }
            quick_4_bo = [k for k in (hien_thi_bo + [k for k in tk.mac_dinh_hien_thi_bo(cs_bo) if k not in hien_thi_bo]) if k in the_bo][:4]
            m = st.columns(4)
            with m[0].container(key=f"card-cs-tk-{bo['id']}"):
                the_bo[quick_4_bo[0]](st)
            for col, k_ in zip(m[1:], quick_4_bo[1:4]):
                the_bo[k_](col)

            def trend(k):
                a, b = k["cur"]["position"], k["prev"].get("position")
                if a is None:
                    return "⚪ chưa có số"
                if b is None:
                    return "🔵 mới có số"
                d = b - a
                return "↑ lên" if d >= 1 else ("↓ xuống" if d <= -1 else "– giữ")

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

            def _fmt_onpage(kw):
                rs = onp_list.get(kw) or []
                if not rs:
                    return "–"
                if len(rs) == 1:
                    return op.nhan_diem(rs[0])
                return " · ".join(f"{op.nhan_diem(r)} ({r['path']})" for r in rs)

            khoa_sx_bo = {
                "clicks": lambda k: (-k["cur"]["clicks"], -k["cur"]["impressions"]),
                "impressions": lambda k: (-k["cur"]["impressions"], -k["cur"]["clicks"]),
                "ctr": lambda k: (-((k["cur"]["clicks"] / k["cur"]["impressions"]) if k["cur"]["impressions"] else 0.0), -k["cur"]["impressions"]),
                "vi_tri": lambda k: (k["cur"]["position"] or 999, -k["cur"]["impressions"]),
                "dat": lambda k: (0 if (k["cur"]["position"] and k["cur"]["position"] <= bo["muc_tieu"]) else 1, k["cur"]["position"] or 999),
                "top3": lambda k: (0 if (k["cur"]["position"] and k["cur"]["position"] <= 3) else 1, k["cur"]["position"] or 999),
                "top10": lambda k: (0 if (k["cur"]["position"] and k["cur"]["position"] <= 10) else 1, k["cur"]["position"] or 999),
                "co_so": lambda k: (0 if k["cur"]["position"] else 1, -k["cur"]["impressions"]),
                "dung_trang": lambda k: (0 if _fmt_dung_trang(k) == "✅" else 1, k["cur"]["position"] or 999),
                "onpage_dat": lambda k: (
                    -(max((r_.get("diem", 0) for r_ in (onp_list.get(k["tu_khoa"]) or [])), default=-1)),
                    k["cur"]["position"] or 999,
                ),
            }.get(cs_bo, lambda k: (k["cur"]["position"] or 999, -k["cur"]["impressions"]))

            with st.expander(f"Xem {sm['n']} từ khoá" + (f" · {len(al)} cảnh báo / ghi nhận" if al else ""), key=f"exp-tk-tbl-{bo['id']}"):
                full_tk_df = so_hoa(pd.DataFrame([{
                    "Từ khoá": k["tu_khoa"],
                    "Vị trí": round(k["cur"]["position"], 1) if k["cur"]["position"] else None,
                    "Kỳ trước": round(k["prev"]["position"], 1) if k["prev"].get("position") else None,
                    "Xu hướng": trend(k),
                    "Đạt": "✅" if k["cur"]["position"] and k["cur"]["position"] <= bo["muc_tieu"] else "",
                    "Lượt nhấp": k["cur"]["clicks"], "Lượt hiển thị": k["cur"]["impressions"],
                    "CTR %": round(k["cur"]["clicks"] / k["cur"]["impressions"] * 100, 1) if k["cur"]["impressions"] else None,
                    "Số URL (GSC)": int(k["cur"].get("so_url") or 0),
                    "Google xếp trang": k["cur"]["top_page"],
                    "Các URL xếp hạng (GSC)": _fmt_urls_gsc(k),
                    "Trang đích": k.get("trang_dich") or "",
                    "Đúng trang": _fmt_dung_trang(k),
                    "On-page": _fmt_onpage(k["tu_khoa"]),
                    "Khớp": tk.KIEU_KHOP[k["kieu"]], "Cách tìm khớp": ", ".join(k["cur"]["queries"][:8]),
                } for k in sorted(rows_tk, key=khoa_sx_bo)]), ["Vị trí", "Kỳ trước", "CTR %"])
                sel_tk_row = show_table(
                    full_tk_df,
                    f"tk-tbl-{bo['id']}",
                    column_config={"Vị trí": st.column_config.NumberColumn(format="%.1f"),
                                   "Kỳ trước": st.column_config.NumberColumn(format="%.1f"),
                                   "CTR %": st.column_config.NumberColumn(format="%.1f"),
                                   "Các URL xếp hạng (GSC)": st.column_config.TextColumn(width="large")})
                sel_kw_val = str(sel_tk_row.get("Từ khoá") or "").strip() if sel_tk_row is not None else ""
                if sel_kw_val:
                    target_kws = [k for k in rows_tk if k["tu_khoa"] == sel_kw_val]
                else:
                    target_kws = [k for k in rows_tk if (k["cur"].get("so_url") or 0) > 1]
                if target_kws:
                    if sel_kw_val:
                        n_urls_sel = len((target_kws[0]["cur"].get("pages_detail") or []) if target_kws else [])
                        st.markdown(f"**Chi tiết từ khoá `{sel_kw_val}` dẫn tới các URL trong GSC ({n_urls_sel} URL)**")
                    else:
                        st.markdown(f"**Chi tiết từ khoá dẫn tới nhiều URL trong GSC ({len(target_kws)} từ khoá)**")
                    multi_rows = []
                    for k in target_kws:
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
                    if multi_rows:
                        show_table(pd.DataFrame(multi_rows), f"tk-multi-url-{bo['id']}", hint=False)
                    elif sel_kw_val:
                        st.caption(f"✓ Từ khoá `{sel_kw_val}` chưa có URL xếp hạng nào trong GSC ở kỳ này.")
                if al:
                    show_issues(sort_issues(al), f"tk-al-{bo['id']}", default_levels=("loi", "canh_bao", "thong_tin"))

    with st.expander(f"Chấm điểm on-page theo từ khoá đích ({len(op_all)} từ khoá)", expanded=False, key="exp-tk-onpage"):
        huong_dan(
            "Mỗi từ khoá được chấm trên **trang đích** của nó (cột Trang đích trong Quản lý bộ từ khoá; chưa đặt thì lấy trang "
            "Google đang xếp cao nhất). 6 mục tính điểm, xếp theo mức quan trọng: H1 · meta description · 100 chữ đầu bài · "
            "anchor link nội bộ trỏ về · alt ảnh · không có trang khác nhắm cùng từ.\n\n"
            "✅ có nguyên cụm từ khoá · 🟡 có đủ các chữ nhưng không liền cụm · 🔴 chưa có · ⚪ chưa có dữ liệu.\n\n"
            "**Title và URL chỉ ghi nhận** – giữ nguyên title SEO, không đổi URL đã index. Trang **EN** chấm riêng ở tab EN"
            + (" (EN đang tạm gác – không đưa vào việc cần làm)." if tam_gac_en(cfg, op_run) else ".")
            + " Bấm một dòng để xem đủ nội dung; chọn từ khoá bên dưới để xem từng mục và việc nên làm.")
        if not op_run:
            st.info("Chưa có lần quét toàn site nào – vào Quét & lịch sử để quét.")
        elif not op_all:
            st.caption("Chưa có từ khoá nào có trang đích (đặt trang đích ở Quản lý bộ từ khoá, hoặc chờ Google xếp trang).")
        else:
            st.caption(op_ghi_chu_quet(op_run))
            if la_da_ngon_ngu(cfg, op_run):
                op_vi = [r for r in op_all if not r["en"]]
                op_en = [r for r in op_all if r["en"]]
                op_tab = tab_bar([f"Trang tiếng Việt ({len(op_vi)})", f"Trang EN ({len(op_en)})"], "tk-op-tab", "tk_op_tab")
                op_ds = op_en if op_tab.startswith("Trang EN") else op_vi
                op_key_sfx = op_tab[:8]
            else:
                op_ds = list(op_all)
                op_key_sfx = "all"
            op_ds = sorted(op_ds, key=lambda r: (r["toi_da"] == 0, r["diem"] / r["toi_da"] if r["toi_da"] else 0))
            show_table(op_bang(op_ds, op_bo), "tk-op-bang", empty="Không có từ khoá nào trong nhóm này.")
            if op_ds:
                op_chon = chon_id_co_nho(
                    "Xem chi tiết từ khoá", list(range(len(op_ds))), f"tk-op-chon-{op_key_sfx}", nav_step=True,
                    format_func=lambda i: f"{op_ds[i]['tu_khoa']}  →  {op_ds[i]['path']}  ·  {op.nhan_diem(op_ds[i])}"
                )
                op_chi_tiet(op_ds[op_chon], "tk-op-ct")

    tieu_de("Biểu đồ một từ khoá", sub=True)
    g1, g2 = st.columns([1.6, 2.4])
    sets_kw = [b for b in sets_hien_thi if b["n"]] or [b for b in sets if b["n"]]
    if sets_kw:
        cb = chon_id_co_nho(
            "Bộ", [b["id"] for b in sets_kw], "tk-chart-bo", pref_key="tk_chart_bo", container=g1,
            format_func=lambda i: next(f"{b['ten']} · {tt.ten(b['thi_truong'])}" for b in sets if b["id"] == i)
        )
        cbo = next(b for b in sets if b["id"] == cb)
        kws_c = tk.list_keywords(cb)
        kw_pick = chon_id_co_nho("Từ khoá", [k["tu_khoa"] for k in kws_c], f"tk-chart-{cb}", container=g2, nav_step=True)
        kk = next(k for k in kws_c if k["tu_khoa"] == kw_pick)
        ser = tk.series(kk["tu_khoa"], kk["kieu"], *cur, cbo["thi_truong"])
        if not ser:
            st.caption("Chưa có số liệu cho từ khoá này trong kỳ.")
        else:
            vi_tri_chart(ser, unit, kw_pick)
    thanh_xuat_nhanh_trang("tu_khoa", "tk-xbc", cur_range=cur, prev_range=prev)
    if site == "live":
        nguon_dong_cuoi("tk")

# ============================================================== Theo dõi URL
elif page in ("🔗 Theo dõi URL", "Theo dõi URL"):
    first, last = data_bounds()
    tieu_de("Theo dõi URL & Cụm chủ đề", "Theo dõi từng URL trên Google & GA4, gom theo **Nhóm URL** hoặc xây dựng "
               "**Ma trận Cụm chủ đề (Topic Cluster)** theo chiến lược nội dung riêng.\n\n"
               "- **Nhóm URL**: gom các trang cùng mục đích (vd. Trang bán hàng, Blog), chọn thị trường, mục tiêu vị trí và **4 chỉ số xem nhanh**.\n"
               "- **Ma trận Cụm chủ đề (Topic Cluster)**: thiết kế cho **30+ bộ chủ đề**, tách rõ **Bài Pillar**, "
               "**URL Danh mục (Category)** và **Các bài Cluster**, theo dõi toàn bộ URL, từ khoá, chỉ số theo thời gian "
               "và kiểm tra liên kết nội bộ 2 chiều trong cụm.",
            tom_tat=(f"Nguồn: Search Console tới {last:%d/%m/%Y} · Hành vi & Sự kiện chính: GA4" if last else None))
    if not last:
        st.info("Chưa có dữ liệu Search Console – vào mục Search Console & GA4 bấm **Cập nhật từ Google**.")
        st.stop()
    groups = tdu.list_groups()
    clusters_all = ccd.list_clusters()
    idx_paths = cwv_all_pages(site)
    chi_so_map = tdu.danh_sach_chi_so(cfg)
    url_main_tab = tab_bar([f"Nhóm URL ({len(groups)})", f"Ma trận Cụm chủ đề – Topic Cluster ({len(clusters_all)})"],
                           "url-main-tab", "url_main_tab")

    if url_main_tab.startswith("Ma trận Cụm chủ đề"):
        huong_dan(
            "**Ma trận Cụm chủ đề (Topic Cluster)** – xây dựng và theo dõi chiến lược nội dung (hỗ trợ **30+ chủ đề** gọn gàng):\n"
            "- **Bài Pillar**: Trang đích chính của chủ đề (vd. trang sản phẩm / dịch vụ hoặc bài hướng dẫn tổng thể).\n"
            "- **URL Danh mục (Category)**: Đường dẫn tới chuyên mục chứa các bài của chủ đề, bấm mở trực tiếp.\n"
            "- **Các bài Cluster**: Các bài viết chuyên sâu bổ trợ và đặt link nội bộ trỏ về Bài Pillar.\n"
            "- **Bộ từ khoá & Chỉ số theo thời gian**: Theo dõi đầy đủ Lượt nhấp, Hiển thị, CTR, Vị trí TB, Sự kiện chính (GA4), "
            "Thời gian TB trên trang và biểu đồ xu hướng của cả cụm."
        )
        sets_tk_all = tk.list_sets()
        with st.expander("Quản lý Cụm chủ đề" + (f" ({len(clusters_all)} chủ đề)" if clusters_all else ""),
                         expanded=not clusters_all, key="exp-ql-tc"):
            tc1, tc2, tc_kw, tc3 = st.tabs([
                "Tạo bộ chủ đề mới",
                "Thêm / sửa URL Cluster",
                "Từ khoá & Trang đích của cụm",
                "Sửa / xoá bộ chủ đề",
            ], key="tabs-ql-tc")
            with tc1:
                with st.container(border=True, key="card-form-tc-1"):
                    st.html(
                        '<div class="hdr-form-head">'
                        '<span class="hdr-form-step">1</span>'
                        '<span class="hdr-form-title">Thông tin chung & Mục tiêu chủ đề</span>'
                        '<span class="hdr-form-sub">Đặt tên chủ đề, chọn thị trường, mục tiêu thứ hạng và chỉ số chính</span>'
                        '</div>'
                    )
                    r1a, r1b, r1c, r1d = st.columns([2.2, 2.0, 1.2, 1.4])
                    c_ten = r1a.text_input("Tên bộ chủ đề *", key="tc-new-ten",
                                           placeholder="vd. Chủ đề 01: Giải pháp Phần mềm Doanh nghiệp")
                    c_qg = chon_thi_truong_multi("Thị trường mục tiêu", "", "tc-new-qg", container=r1b)
                    c_mt = r1c.selectbox("Mục tiêu thứ hạng", list(tk.MUC_TIEU), index=1, format_func=tk.MUC_TIEU.get, key="tc-new-mt")
                    c_cs = r1d.selectbox("Chỉ số chính", list(chi_so_map), index=list(chi_so_map).index(tdu.CHI_SO_MAC_DINH) if tdu.CHI_SO_MAC_DINH in chi_so_map else 0,
                                         format_func=lambda k: chi_so_map.get(k, k), key="tc-new-cs")

                with st.container(border=True, key="card-form-tc-2"):
                    st.html(
                        '<div class="hdr-form-head">'
                        '<span class="hdr-form-step">2</span>'
                        '<span class="hdr-form-title">Trang trụ cột (Bài Pillar) & URL Danh mục (Category)</span>'
                        '<span class="hdr-form-sub">Chọn từ danh sách URL đã quét hoặc dán trực tiếp đường dẫn</span>'
                        '</div>'
                    )
                    r2a, r2b = st.columns(2)
                    with r2a:
                        pillar_opts = [""] + idx_paths
                        c_pillar = st.selectbox("Bài Pillar", pillar_opts, key="tc-new-pillar",
                                                format_func=lambda x: "— chọn từ website hoặc dán URL bên dưới —" if not x else f"{x} · {loai_trang(x)}")
                        c_pillar_paste = st.text_input("Hoặc dán URL Bài Pillar", key="tc-new-pillar-p",
                                                       placeholder=f"{ACTIVE_BASE}/san-pham/giai-phap-chinh/")
                    with r2b:
                        cat_only = [p for p in idx_paths if loai_trang(p) == "Blog – danh mục"]
                        cat_opts = [""] + cat_only + [p for p in idx_paths if p not in cat_only]
                        c_cat = st.selectbox("URL Danh mục (Category)", cat_opts, key="tc-new-cat",
                                             format_func=lambda x: "— chọn chuyên mục hoặc dán URL bên dưới —" if not x else f"{x} · {loai_trang(x)}")
                        c_cat_paste = st.text_input("Hoặc dán URL Danh mục (Category)", key="tc-new-cat-p",
                                                    placeholder=f"{ACTIVE_BASE}/blog/category/giai-phap/")

                with st.container(border=True, key="card-form-tc-3"):
                    st.html(
                        '<div class="hdr-form-head">'
                        '<span class="hdr-form-step">3</span>'
                        '<span class="hdr-form-title">Danh sách các bài vệ tinh (Bài Cluster)</span>'
                        '<span class="hdr-form-sub">Các bài viết chuyên sâu bổ trợ và đặt link nội bộ trỏ về Bài Pillar</span>'
                        '</div>'
                    )
                    c_clusters_sel = chon_url_multi_co_loc(
                        "Chọn các bài Cluster có sẵn", idx_paths, "tc-new-cl",
                        default=[], placeholder="Gõ tìm bài viết hoặc dán URL..."
                    )
                    c_clusters_paste = st.text_area("Hoặc dán danh sách URL bài Cluster (mỗi dòng 1 URL hoặc cách nhau dấu phẩy)",
                                                    height=76, key="tc-new-cl-paste",
                                                    placeholder=f"{ACTIVE_BASE}/blog/bai-1/\n{ACTIVE_BASE}/blog/bai-2/")

                with st.container(border=True, key="card-form-tc-4"):
                    st.html(
                        '<div class="hdr-form-head">'
                        '<span class="hdr-form-step">4</span>'
                        '<span class="hdr-form-title">Từ khoá & Phân bổ Trang đích cho từng bài trong cụm</span>'
                        '<span class="hdr-form-sub">Tự động khớp từ khoá với URL bài Pillar / Cluster tương ứng hoặc tuỳ chọn từng từ</span>'
                        '</div>'
                    )
                    r4a, r4b = st.columns([1.6, 2.8])
                    tk_bo_opts = [0] + [b["id"] for b in sets_tk_all]
                    c_bo_tk = r4a.selectbox("Gắn với Bộ từ khoá có sẵn (tuỳ chọn)", tk_bo_opts, key="tc-new-botk",
                                            format_func=lambda i: "— không gắn bộ có sẵn —" if i == 0 else next(
                                                f"{b['ten']} ({b['n']} từ)" for b in sets_tk_all if b["id"] == i))
                    c_tk_rieng = r4b.text_area(
                        "Từ khoá riêng của chủ đề này (mỗi dòng 1 từ hoặc cách nhau dấu phẩy)",
                        height=84, key="tc-new-tkrieng",
                        placeholder="phần mềm quản lý bán hàng\nhướng dẫn quản lý kho\nkinh nghiệm vận hành cửa hàng"
                    )
                    pillar_preview = ccd.parse_paths([c_pillar, c_pillar_paste])
                    cat_preview = ccd.parse_paths([c_cat, c_cat_paste])
                    cl_preview = ccd.parse_paths(list(c_clusters_sel) + [c_clusters_paste])
                    parsed_new_kws = tk.parse_keywords_input(c_tk_rieng)
                    ed_new_kw_df = None
                    if parsed_new_kws:
                        KDAT_NEW = "— không đặt —"
                        cand_urls_new = list(dict.fromkeys(pillar_preview + cl_preview + cat_preview + idx_paths))
                        url_opts_new = [KDAT_NEW] + cand_urls_new
                        preview_rows = []
                        for it in parsed_new_kws:
                            td_init = it.get("trang_dich") or ccd.goi_y_trang_dich_cho_tu_khoa(
                                it["tu_khoa"], pillars=pillar_preview, clusters=cl_preview, categories=cat_preview, ten_cum=c_ten
                            )
                            if td_init and td_init not in url_opts_new:
                                url_opts_new.append(td_init)
                            preview_rows.append({
                                "Từ khoá": it["tu_khoa"],
                                "Kiểu khớp": tk.KIEU_KHOP.get(it.get("kieu") or "chinh_xac", "Đúng từ khoá"),
                                "Trang đích (chọn bài Pillar / Cluster tương ứng)": td_init if td_init else KDAT_NEW,
                            })
                        st.caption(f"Bảng phân bổ Trang đích cho **{len(preview_rows)} từ khoá** (đã tự động gợi ý khớp theo URL bài Pillar/Cluster – bấm vào cột Trang đích để đổi sang bài bất kỳ trước khi tạo):")
                        ed_new_kw_df = st.data_editor(
                            pd.DataFrame(preview_rows), hide_index=True, width="stretch", num_rows="fixed", key="tc-new-kw-map",
                            column_config={
                                "Từ khoá": st.column_config.TextColumn(required=True),
                                "Kiểu khớp": st.column_config.SelectboxColumn(options=list(tk.KIEU_KHOP.values()), required=True),
                                "Trang đích (chọn bài Pillar / Cluster tương ứng)": st.column_config.SelectboxColumn(options=url_opts_new, required=True),
                            },
                        )

                if st.button("Tạo Bộ chủ đề", type="primary", disabled=not c_ten.strip(), key="tc-new-btn"):
                    pillar_final = ccd.join_paths([c_pillar, c_pillar_paste])
                    cat_final = ccd.join_paths([c_cat, c_cat_paste])
                    cl_final = ccd.parse_paths(list(c_clusters_sel) + [c_clusters_paste])
                    inv_kieu_new = {v: k for k, v in tk.KIEU_KHOP.items()}
                    if ed_new_kw_df is not None and not ed_new_kw_df.empty:
                        kw_items_final = []
                        for _, r_kw in ed_new_kw_df.iterrows():
                            kw_str = str(r_kw.get("Từ khoá") or "").strip()
                            if not kw_str:
                                continue
                            td_str = str(r_kw.get("Trang đích (chọn bài Pillar / Cluster tương ứng)") or "").strip()
                            if td_str == "— không đặt —":
                                td_str = ""
                            k_code = inv_kieu_new.get(str(r_kw.get("Kiểu khớp") or "").strip(), "chinh_xac")
                            kw_items_final.append({"tu_khoa": kw_str, "kieu": k_code, "trang_dich": td_str})
                        tk_rieng_final = ccd.format_tu_khoa_lines(kw_items_final)
                    else:
                        tk_rieng_final = c_tk_rieng
                    new_cid = ccd.add_cluster(
                        ten=c_ten, pillar_url=pillar_final, category_url=cat_final, cluster_urls=cl_final,
                        thi_truong=c_qg, muc_tieu=c_mt, chi_so_chinh=c_cs, bo_tu_khoa_id=c_bo_tk, tu_khoa_rieng=tk_rieng_final
                    )
                    cached_phan_tich_cum.clear()
                    dat_chon_id("tc-active-id", new_cid, "tc_active_id")
                    dat_chon_id("tc-ed-u-cid", new_cid, "tc_ed_u_cid")
                    dat_chon_id("tc-ed-k-cid", new_cid, "tc_ed_k_cid")
                    dat_chon_id("tc-ed-cid", new_cid, "tc_ed_cid")
                    st.toast(f"Đã tạo chủ đề \"{c_ten}\"")
                    st.rerun()

            with tc2:
                if not clusters_all:
                    st.caption("Hãy tạo bộ chủ đề đầu tiên ở tab bên cạnh.")
                else:
                    @fragment_du_an
                    def _khung_quan_ly_url_cum():
                        clusters_f = ccd.list_clusters()
                        if not clusters_f:
                            return
                        sel_cid_u = chon_id_co_nho(
                            "Chọn chủ đề", [c["id"] for c in clusters_f], "tc-ed-u-cid", pref_key="tc_ed_u_cid",
                            sync_keys=[("tc-ed-k-cid", "tc_ed_k_cid"), ("tc-ed-cid", "tc_ed_cid")],
                            format_func=lambda i: next(f"{c['ten']} · {tt.ten(c['thi_truong'])}" for c in clusters_f if c["id"] == i)
                        )
                        cur_c_u = next(c for c in clusters_f if c["id"] == sel_cid_u)
                        have_cl = cur_c_u["clusters"]
                        avail_cl = [p for p in idx_paths if p not in have_cl and p not in cur_c_u["pillars"] and p not in cur_c_u["categories"]]
                        u_in_ver = st.session_state.get(f"tc-u-in-ver-{sel_cid_u}", 0)
                        with st.container(border=True, key=f"card-form-tcu-add-{sel_cid_u}"):
                            st.html(
                                '<div class="hdr-form-head">'
                                '<span class="hdr-form-step">1</span>'
                                f'<span class="hdr-form-title">Thêm bài Cluster mới vào chủ đề — {html_escape(cur_c_u["ten"])} ({len(have_cl)} bài Cluster)</span>'
                                '<span class="hdr-form-sub">Chọn từ danh sách URL website hoặc dán nhanh nhiều URL</span>'
                                '</div>'
                            )
                            u_add_sel = chon_url_multi_co_loc(
                                "Chọn thêm bài Cluster từ website", avail_cl, f"tc-u-add-{sel_cid_u}-{u_in_ver}",
                                default=[], placeholder="Gõ tìm bài viết hoặc dán URL..."
                            )
                            u_add_paste = st.text_area("Hoặc dán nhanh danh sách URL bài Cluster", height=72,
                                                       key=f"tc-u-paste-{sel_cid_u}-{u_in_ver}",
                                                       placeholder="Mỗi dòng 1 URL hoặc cách nhau dấu phẩy...")
                            to_add_cl = [p for p in ccd.parse_paths(list(u_add_sel) + [u_add_paste]) if p not in have_cl]
                            if st.button(f"Thêm {len(to_add_cl)} bài Cluster" if to_add_cl else "Thêm bài Cluster",
                                         type="primary", disabled=not to_add_cl, key=f"tc-u-add-btn-{sel_cid_u}"):
                                ccd.add_cluster_urls(sel_cid_u, to_add_cl)
                                cached_phan_tich_cum.clear()
                                dat_chon_id("tc-ed-u-cid", sel_cid_u, "tc_ed_u_cid")
                                st.session_state[f"tc-u-in-ver-{sel_cid_u}"] = u_in_ver + 1
                                st.session_state[f"tc-u-ed-ver-{sel_cid_u}"] = st.session_state.get(f"tc-u-ed-ver-{sel_cid_u}", 0) + 1
                                st.session_state[f"tc-u-msg-{sel_cid_u}"] = f"Đã thêm {len(to_add_cl)} bài Cluster vào **{cur_c_u['ten']}**"
                                rerun_tai_cho()
                            if st.session_state.get(f"tc-u-msg-{sel_cid_u}"):
                                st.success(st.session_state.pop(f"tc-u-msg-{sel_cid_u}"))
                        have_cl = ccd.get_cluster(sel_cid_u)["clusters"]
                        if have_cl:
                            with st.container(border=True, key=f"card-form-tcu-ed-{sel_cid_u}"):
                                st.html(
                                    f'<div class="hdr-form-head">'
                                    f'<span class="hdr-form-step">2</span>'
                                    f'<span class="hdr-form-title">Danh sách bài Cluster hiện có ({len(have_cl)})</span>'
                                    f'<span class="hdr-form-sub">Tích ô Xoá hoặc sửa đường dẫn rồi bấm Lưu</span>'
                                    f'</div>'
                                )
                                u_ed_ver = st.session_state.get(f"tc-u-ed-ver-{sel_cid_u}", 0)
                                ed_cl = st.data_editor(
                                    pd.DataFrame([{"Xoá": False, "URL Cluster": p} for p in have_cl]),
                                    hide_index=True, width="stretch", num_rows="dynamic", key=f"tc-u-ed-{sel_cid_u}-{u_ed_ver}",
                                    column_config={"Xoá": st.column_config.CheckboxColumn(width="small"),
                                                   "URL Cluster": st.column_config.TextColumn(width="large", required=True)},
                                )
                                bu1, bu2 = st.columns([1.8, 2.6])
                                if bu1.button("Lưu danh sách bài Cluster", type="primary", key=f"tc-u-save-{sel_cid_u}"):
                                    kept = [str(r["URL Cluster"]).strip() for _, r in ed_cl.iterrows()
                                            if not r.get("Xoá") and not pd.isna(r.get("URL Cluster")) and str(r.get("URL Cluster") or "").strip()]
                                    ccd.replace_cluster_urls(sel_cid_u, kept)
                                    cached_phan_tich_cum.clear()
                                    dat_chon_id("tc-ed-u-cid", sel_cid_u, "tc_ed_u_cid")
                                    st.session_state[f"tc-u-ed-ver-{sel_cid_u}"] = u_ed_ver + 1
                                    st.toast("Đã cập nhật danh sách bài Cluster")
                                    rerun_tai_cho()
                                if bu2.button("Cập nhật bảng báo cáo cụm bên dưới", key=f"tc-u-sync-main-{sel_cid_u}"):
                                    dat_chon_id("tc-ed-u-cid", sel_cid_u, "tc_ed_u_cid")
                                    st.rerun()

                    _khung_quan_ly_url_cum()

            with tc_kw:
                if not clusters_all:
                    st.caption("Hãy tạo bộ chủ đề đầu tiên ở tab bên cạnh.")
                else:
                    @fragment_du_an
                    def _khung_quan_ly_tu_khoa_cum():
                        clusters_f = ccd.list_clusters()
                        if not clusters_f:
                            return
                        sel_cid_k = chon_id_co_nho(
                            "Chọn chủ đề để quản lý từ khoá & trang đích",
                            [c["id"] for c in clusters_f], "tc-ed-k-cid", pref_key="tc_ed_k_cid",
                            sync_keys=[("tc-ed-u-cid", "tc_ed_u_cid"), ("tc-ed-cid", "tc_ed_cid")],
                            format_func=lambda i: next(f"{c['ten']} · {tt.ten(c['thi_truong'])}" for c in clusters_f if c["id"] == i)
                        )
                        cur_c_k = next(c for c in clusters_f if c["id"] == sel_cid_k)
                        kws_c_k = ccd.list_cluster_keywords(sel_cid_k)
                        cluster_urls_k = list(dict.fromkeys(cur_c_k["pillars"] + cur_c_k["clusters"] + cur_c_k["categories"]))
                        all_url_opts_k = list(dict.fromkeys(cluster_urls_k + idx_paths))
                        KDAT_K = "— tự động khớp theo URL trong cụm —"
                        with st.container(border=True, key=f"card-form-tck-add-{sel_cid_k}"):
                            st.html(
                                '<div class="hdr-form-head">'
                                '<span class="hdr-form-step">1</span>'
                                f'<span class="hdr-form-title">Thêm từ khoá & gắn Trang đích — {html_escape(cur_c_k["ten"])} ({len(kws_c_k)} từ khoá riêng)</span>'
                                '<span class="hdr-form-sub">Tự động khớp URL trong cụm hoặc chọn 1 / nhiều trang đích cụ thể</span>'
                                '</div>'
                            )
                            ka1, ka2 = st.columns([2.2, 2.8])
                            in_ver_ck = st.session_state.get(f"tc-k-in-ver-{sel_cid_k}", 0)
                            kw_add_raw = ka1.text_area(
                                "Nhập thêm 1 hoặc nhiều từ khoá (mỗi dòng 1 từ, hoặc `từ khoá | /url-1/, /url-2/`)",
                                height=92, key=f"tc-k-add-raw-{sel_cid_k}-{in_ver_ck}",
                                placeholder="quy trình quản lý kho\ncách tối ưu chi phí vận hành"
                            )
                            kw_add_kieu = ka1.selectbox("Kiểu khớp", list(tk.KIEU_KHOP), format_func=tk.KIEU_KHOP.get, key=f"tc-k-add-kieu-{sel_cid_k}")
                            with ka2:
                                kw_add_pages_sel = chon_url_multi_co_loc(
                                    "Trang đích cho từ khoá mới (ưu tiên các bài trong cụm – chọn 1 hoặc nhiều URL)",
                                    all_url_opts_k, f"tc-k-add-page-{sel_cid_k}-{in_ver_ck}",
                                    default=[], placeholder="— để trống = tự động khớp theo URL trong cụm —"
                                )
                            kw_add_page = tk.join_trang_dich(kw_add_pages_sel)
                            parsed_add_k = tk.parse_keywords_input(kw_add_raw, default_kieu=kw_add_kieu, default_trang_dich=kw_add_page)
                            b_add_k1, b_add_k2 = st.columns([1.8, 2.2])
                            if b_add_k1.button(
                                f"Thêm {len(parsed_add_k)} từ khoá vào cụm" if len(parsed_add_k) > 1 else "Thêm từ khoá vào cụm",
                                type="primary", disabled=not parsed_add_k, key=f"tc-k-add-btn-{sel_cid_k}"
                            ):
                                res_ck = ccd.add_cluster_keywords_bulk(
                                    sel_cid_k, parsed_add_k, default_kieu=kw_add_kieu,
                                    default_trang_dich=kw_add_page, auto_match=(not kw_add_page), gop_trang_dich=True
                                )
                                cached_phan_tich_cum.clear()
                                dat_chon_id("tc-ed-k-cid", sel_cid_k, "tc_ed_k_cid")
                                st.session_state[f"tc-k-in-ver-{sel_cid_k}"] = in_ver_ck + 1
                                st.session_state[f"tc-ck-ver-{sel_cid_k}"] = st.session_state.get(f"tc-ck-ver-{sel_cid_k}", 0) + 1
                                st.session_state[f"tc-k-msg-{sel_cid_k}"] = (
                                    f"Đã thêm {res_ck['them_moi']} từ khoá, gộp URL / cập nhật {res_ck['cap_nhat']} từ khoá vào **{cur_c_k['ten']}**"
                                )
                                rerun_tai_cho()
                            if kws_c_k and b_add_k2.button("Tự động khớp lại Trang đích theo tên bài trong cụm", key=f"tc-k-automap-{sel_cid_k}"):
                                n_auto = ccd.auto_assign_cluster_keyword_targets(sel_cid_k)
                                cached_phan_tich_cum.clear()
                                dat_chon_id("tc-ed-k-cid", sel_cid_k, "tc_ed_k_cid")
                                st.session_state[f"tc-ck-ver-{sel_cid_k}"] = st.session_state.get(f"tc-ck-ver-{sel_cid_k}", 0) + 1
                                st.toast(f"Đã cập nhật trang đích cho {n_auto} từ khoá" if n_auto else "Tất cả từ khoá đã khớp đúng bài trong cụm")
                                rerun_tai_cho()
                            if st.session_state.get(f"tc-k-msg-{sel_cid_k}"):
                                st.success(st.session_state.pop(f"tc-k-msg-{sel_cid_k}"))

                        kws_c_k = ccd.list_cluster_keywords(sel_cid_k)
                        if kws_c_k:
                            with st.container(border=True, key=f"card-form-tck-ed-{sel_cid_k}"):
                                st.html(
                                    f'<div class="hdr-form-head">'
                                    f'<span class="hdr-form-step">2</span>'
                                    f'<span class="hdr-form-title">Danh sách từ khoá riêng của cụm ({len(kws_c_k)})</span>'
                                    f'<span class="hdr-form-sub">Sửa trực tiếp Trang đích (1 hoặc nhiều URL cách nhau dấu phẩy), tích Xoá để bỏ rồi bấm Lưu</span>'
                                    f'</div>'
                                )
                                KDAT_ED = "— không đặt —"
                                ed_ck_ver = st.session_state.get(f"tc-ck-ver-{sel_cid_k}", 0)
                                ed_ck_df = pd.DataFrame([
                                    {
                                        "Xoá": False,
                                        "Từ khoá": k_it["tu_khoa"],
                                        "Kiểu khớp": tk.KIEU_KHOP.get(k_it.get("kieu") or "chinh_xac", "Đúng từ khoá"),
                                        "Trang đích": k_it.get("trang_dich") or KDAT_ED,
                                        "Ghi chú": k_it.get("ghi_chu") or "",
                                    }
                                    for k_it in kws_c_k
                                ])
                                ed_ck = st.data_editor(
                                    ed_ck_df, hide_index=True, width="stretch", num_rows="dynamic",
                                    key=f"tc-ck-ed-{sel_cid_k}-{ed_ck_ver}",
                                    column_config={
                                        "Xoá": st.column_config.CheckboxColumn(width="small"),
                                        "Từ khoá": st.column_config.TextColumn(required=True),
                                        "Kiểu khớp": st.column_config.SelectboxColumn(options=list(tk.KIEU_KHOP.values()), required=True),
                                        "Trang đích": st.column_config.TextColumn(
                                            help="Nhập 1 hoặc nhiều đường dẫn (cách nhau bằng dấu phẩy, vd: /bai-1/, /bai-2/) hoặc dùng khung Thêm ở trên để chọn thêm URL"
                                        ),
                                        "Ghi chú": st.column_config.TextColumn(),
                                    },
                                )
                                b_ck1, b_ck2 = st.columns([1.8, 2.6])
                                if b_ck1.button("Lưu từ khoá của cụm", type="primary", key=f"tc-ck-save-{sel_cid_k}"):
                                    inv_kieu = {v: k for k, v in tk.KIEU_KHOP.items()}
                                    new_items = []
                                    for _, r_k in ed_ck.iterrows():
                                        if r_k.get("Xoá"):
                                            continue
                                        kw_v = "" if pd.isna(r_k.get("Từ khoá")) else str(r_k.get("Từ khoá") or "").strip()
                                        if not kw_v:
                                            continue
                                        kieu_lbl = "" if pd.isna(r_k.get("Kiểu khớp")) else str(r_k.get("Kiểu khớp") or "").strip()
                                        td_v = "" if pd.isna(r_k.get("Trang đích")) else str(r_k.get("Trang đích") or "").strip()
                                        if td_v == KDAT_ED:
                                            td_v = ""
                                        gc_v = "" if pd.isna(r_k.get("Ghi chú")) else str(r_k.get("Ghi chú") or "").strip()
                                        new_items.append({
                                            "tu_khoa": kw_v,
                                            "kieu": inv_kieu.get(kieu_lbl, "chinh_xac"),
                                            "trang_dich": td_v,
                                            "ghi_chu": gc_v,
                                        })
                                    ccd.replace_cluster_keywords(sel_cid_k, new_items)
                                    dat_chon_id("tc-ed-k-cid", sel_cid_k, "tc_ed_k_cid")
                                    st.session_state[f"tc-ck-ver-{sel_cid_k}"] = ed_ck_ver + 1
                                    cached_phan_tich_cum.clear()
                                    st.toast(f"Đã lưu {len(new_items)} từ khoá cho cụm \"{cur_c_k['ten']}\"")
                                    rerun_tai_cho()
                                if b_ck2.button("Cập nhật bảng báo cáo cụm bên dưới", key=f"tc-ck-sync-main-{sel_cid_k}"):
                                    dat_chon_id("tc-ed-k-cid", sel_cid_k, "tc_ed_k_cid")
                                    st.rerun()

                    _khung_quan_ly_tu_khoa_cum()

            with tc3:
                if not clusters_all:
                    st.caption("Chưa có bộ chủ đề nào.")
                else:
                    @fragment_du_an
                    def _khung_sua_xoa_cum_chu_de():
                        clusters_f = ccd.list_clusters()
                        if not clusters_f:
                            st.caption("Chưa có bộ chủ đề nào.")
                            return
                        sets_tk_f = tk.list_sets()
                        ed_cid = chon_id_co_nho(
                            "Chọn chủ đề cần sửa / xoá", [c["id"] for c in clusters_f], "tc-ed-cid", pref_key="tc_ed_cid",
                            sync_keys=[("tc-ed-u-cid", "tc_ed_u_cid"), ("tc-ed-k-cid", "tc_ed_k_cid")],
                            format_func=lambda i: next(f"{c['ten']} · {tt.ten(c['thi_truong'])}" for c in clusters_f if c["id"] == i)
                        )
                        ec = next(c for c in clusters_f if c["id"] == ed_cid)
                        with st.container(border=True, key=f"card-form-tce-1-{ed_cid}"):
                            st.html(
                                '<div class="hdr-form-head">'
                                '<span class="hdr-form-step">1</span>'
                                f'<span class="hdr-form-title">Thông tin chung & Mục tiêu — {html_escape(ec["ten"])}</span>'
                                '</div>'
                            )
                            e1, e2, e3, e4_cs = st.columns([2.2, 2.0, 1.2, 1.4])
                            e_ten = e1.text_input("Tên chủ đề", value=ec["ten"], key=f"tc-eten-{ed_cid}")
                            e_qg = chon_thi_truong_multi("Thị trường mục tiêu", ec["thi_truong"], f"tc-eqg-{ed_cid}", container=e2)
                            e_mt = e3.selectbox("Mục tiêu", list(tk.MUC_TIEU),
                                                index=list(tk.MUC_TIEU).index(ec["muc_tieu"]) if ec["muc_tieu"] in tk.MUC_TIEU else 1,
                                                format_func=tk.MUC_TIEU.get, key=f"tc-emt-{ed_cid}")
                            cs_cur = ec.get("chi_so_chinh") if ec.get("chi_so_chinh") in chi_so_map else tdu.CHI_SO_MAC_DINH
                            e_cs = e4_cs.selectbox("Chỉ số chính", list(chi_so_map), index=list(chi_so_map).index(cs_cur) if cs_cur in chi_so_map else 0,
                                                   format_func=lambda k: chi_so_map.get(k, k), key=f"tc-ecs-{ed_cid}")
                        with st.container(border=True, key=f"card-form-tce-2-{ed_cid}"):
                            st.html(
                                '<div class="hdr-form-head">'
                                '<span class="hdr-form-step">2</span>'
                                '<span class="hdr-form-title">Bài Pillar, URL Danh mục (Category) & Từ khoá</span>'
                                '</div>'
                            )
                            e4, e5 = st.columns(2)
                            e_pil = e4.text_input("Bài Pillar (URL hoặc đường dẫn, cách nhau dấu phẩy)",
                                                  value=ec.get("pillar_url") or "", key=f"tc-epil-{ed_cid}")
                            e_cat = e5.text_input("URL Danh mục (Category)",
                                                  value=ec.get("category_url") or "", key=f"tc-ecat-{ed_cid}")
                            e6, e7 = st.columns([1.6, 2.8])
                            tk_bo_opts = [0] + [b["id"] for b in sets_tk_f]
                            cur_bid = int(ec.get("bo_tu_khoa_id") or 0)
                            e_botk = e6.selectbox("Bộ từ khoá liên kết", tk_bo_opts,
                                                  index=tk_bo_opts.index(cur_bid) if cur_bid in tk_bo_opts else 0,
                                                  format_func=lambda i: "— không gắn —" if i == 0 else next(
                                                      f"{b['ten']} ({b['n']} từ)" for b in sets_tk_f if b["id"] == i),
                                                  key=f"tc-ebotk-{ed_cid}")
                            e_tkr = e7.text_area(
                                "Từ khoá riêng của chủ đề (cú pháp `từ khoá | /url-dich/` hoặc chỉnh ở tab Từ khoá & Trang đích của cụm)",
                                value=ec.get("tu_khoa_rieng") or "", height=68, key=f"tc-etkr-{ed_cid}"
                            )
                        b_luu, b_sync, b_xoa = st.columns([1.4, 2.0, 2.4])
                        if b_luu.button("Lưu thay đổi chủ đề", type="primary", key=f"tc-esave-{ed_cid}"):
                            ccd.update_cluster(
                                ed_cid, ten=e_ten, pillar_url=e_pil, category_url=e_cat, thi_truong=e_qg,
                                muc_tieu=e_mt, chi_so_chinh=e_cs, bo_tu_khoa_id=e_botk, tu_khoa_rieng=e_tkr
                            )
                            cached_phan_tich_cum.clear()
                            dat_chon_id("tc-ed-cid", ed_cid, "tc_ed_cid")
                            dat_chon_id("tc-ed-u-cid", ed_cid, "tc_ed_u_cid")
                            dat_chon_id("tc-ed-k-cid", ed_cid, "tc_ed_k_cid")
                            dat_chon_id("tc-active-id", ed_cid, "tc_active_id")
                            st.session_state[f"tc-ed-msg-{ed_cid}"] = f"Đã cập nhật chủ đề **{e_ten}**"
                            rerun_tai_cho()
                        if b_sync.button("Cập nhật bảng báo cáo cụm bên dưới", key=f"tc-ed-sync-main-{ed_cid}"):
                            dat_chon_id("tc-ed-cid", ed_cid, "tc_ed_cid")
                            st.rerun()
                        if st.session_state.get(f"tc-ed-msg-{ed_cid}"):
                            st.success(st.session_state.pop(f"tc-ed-msg-{ed_cid}"))
                        sure_del = b_xoa.checkbox(f"Xác nhận xoá chủ đề \"{ec['ten']}\"", key=f"tc-edel-ok-{ed_cid}")
                        if b_xoa.button("Xoá chủ đề", disabled=not sure_del, key=f"tc-edel-btn-{ed_cid}"):
                            ccd.delete_cluster(ed_cid)
                            cached_phan_tich_cum.clear()
                            st.rerun()

                    _khung_sua_xoa_cum_chu_de()

        if not clusters_all:
            st.info("Chưa có Bộ chủ đề (Topic Cluster) nào. Hãy mở khung **Quản lý Cụm chủ đề** phía trên để tạo bộ chủ đề đầu tiên theo chiến lược nội dung của bạn.")
            st.stop()

        cur_tc, prev_tc, unit_tc, nn_tc = ky_card("tc", nn=True)
        full_runs_tc = [r for r in runs if r["mode"] == "full"]
        crawl_tc = cached_run(full_runs_tc[0]["id"]) if full_runs_tc else None
        base_tc = cfg["sites"][site]["base"].rstrip("/")

        # Tính toán tổng hợp cho toàn bộ các chủ đề (hỗ trợ mượt 30+ chủ đề trong 1 bảng Master)
        all_analyses = [ccd.phan_tich_cum(c, cur_tc, prev_tc, crawl_tc) for c in clusters_all]

        tieu_de(f"Bảng Tổng quan các Cụm chủ đề ({len(clusters_all)} chủ đề)", sub=True,
                tom_tat="Bấm chọn một dòng chủ đề trong bảng (hoặc chọn ở ô tìm nhanh bên dưới) để mở hồ sơ chi tiết của chủ đề đó.")
        master_rows = []
        for an_c in all_analyses:
            c_info = an_c["cluster"]
            sm_u = an_c["tom_tat_url"]
            sm_k = an_c["tom_tat_tk"]
            lk_i = an_c["lien_ket"]
            cu_u, pr_u = sm_u["cur"], sm_u["prev"]
            d_clk = (cu_u["clicks"] - pr_u["clicks"]) if prev_tc else None
            master_rows.append({
                "Chủ đề": c_info["ten"],
                "Bài Pillar": ", ".join(c_info["pillars"]) or "— chưa đặt —",
                "URL Danh mục (Category)": ", ".join(c_info["categories"]) or "—",
                "Số bài Cluster": c_info["so_cluster"],
                "Link Cluster → Pillar": f"{lk_i['da_link_pillar']} / {lk_i['so_cluster']}" if lk_i["so_cluster"] else "–",
                "Từ khoá đạt Top": f"{sm_k['cur']['dat']} / {sm_k['n']}" if sm_k["n"] else "–",
                "Lượt nhấp (GSC)": cu_u["clicks"],
                "So kỳ trước": d_clk,
                "Lượt hiển thị": cu_u["impressions"],
                "Vị trí TB": round(cu_u["vi_tri"], 1) if cu_u["vi_tri"] else None,
                "Sự kiện chính (GA4)": cu_u["su_kien"],
                "Thời gian TB": cu_u["thoi_gian_tb"] if cu_u.get("phien") else None,
            })
        master_df = so_hoa(pd.DataFrame(master_rows), ["So kỳ trước", "Vị trí TB", "Sự kiện chính (GA4)", "Thời gian TB"])
        sel_master = show_table(
            master_df, "tc-master-tbl", return_selected=True,
            height=min(50 + 35 * len(master_df), 420),
            column_config={"So kỳ trước": st.column_config.NumberColumn(format="%+d"),
                           "Vị trí TB": st.column_config.NumberColumn(format="%.1f")},
            format_map={"Thời gian TB": lambda v: "–" if v is None or pd.isna(v) else tdu.fmt_thoi_gian(v)},
        )
        if sel_master is not None:
            picked_ten = sel_master.get("Chủ đề")
            hit_c = next((c for c in clusters_all if c["ten"] == picked_ten), None)
            if hit_c and st.session_state.get("tc-active-id") != hit_c["id"]:
                dat_chon_id("tc-active-id", hit_c["id"], "tc_active_id")

        # ---- Khu vực xem chi tiết 1 Bộ chủ đề (Selectbox có tìm kiếm nhanh trong 30+ chủ đề)
        cids_list = [c["id"] for c in clusters_all]
        active_cid = chon_id_co_nho(
            f"Chọn Cụm chủ đề để xem chi tiết ({len(clusters_all)} chủ đề)",
            cids_list, "tc-active-id", pref_key="tc_active_id",
            format_func=lambda i: next(
                f"{c['ten']}  ·  Pillar: {', '.join(c['pillars']) or '–'}  ·  Category: {', '.join(c['categories']) or '–'}"
                for c in clusters_all if c["id"] == i
            ),
        )
        active_an = next(a for a in all_analyses if a["cluster"]["id"] == active_cid)
        ac = active_an["cluster"]
        sm_u = active_an["tom_tat_url"]
        c_u, p_u = sm_u["cur"], sm_u["prev"]
        lk_i = active_an["lien_ket"]

        with st.container(border=True, key=f"card-tc-detail-{active_cid}"):
            hd1, hd2 = st.columns([4.4, 1.4], vertical_alignment="center")
            hd1.html(
                f'<div class="hdr-group"><b>{html_escape(ac["ten"])}</b>'
                f'<span class="hdr-chip">{tt.ten(ac["thi_truong"])}</span>'
                f'<span class="hdr-chip">Mục tiêu: Top {ac["muc_tieu"]}</span>'
                f'<span class="hdr-chip">Tổng: {ac["n"]} URL ({len(ac["pillars"])} Pillar · {len(ac["categories"])} Category · {ac["so_cluster"]} Cluster)</span>'
                f'<span class="hdr-chip">Liên kết về Pillar: {lk_i["da_link_pillar"]}/{lk_i["so_cluster"]} bài Cluster</span>'
                '</div>'
            )
            cs_ac = ac.get("chi_so_chinh") if ac.get("chi_so_chinh") in chi_so_map else tdu.CHI_SO_MAC_DINH
            hien_thi_ac = tdu.get_chi_so_hien_thi(ac)
            all_tc_url_cols = _cot_bang_nhom_url(
                hien_thi_ac, bool(prev_tc), chi_so_map, include_gsc_kw=False,
                prefix_cols=["Vai trò", "URL", "Link → Pillar", "Anchor text về Pillar", "Nhận link từ Pillar/Category"]
            )
            cot_tc_urls_cur = get_saved_table_cols(f"tc-urls-tbl-{active_cid}", all_tc_url_cols)
            cot_tc_kw_cur = get_saved_table_cols(f"tc-kw-tbl-{active_cid}", COT_BANG_TC_KW)
            ver_tc_u = st.session_state.get("_col_ver_tc-urls-tbl", 0)
            ver_tc_k = st.session_state.get("_col_ver_tc-kw-tbl", 0)
            with hd2.popover("Tuỳ chỉnh chỉ số & cột"):
                st.markdown("**1. Chọn các chỉ số hiển thị trên 4 thẻ xem nhanh & bảng:**")
                pick_cs_tc = st.selectbox("Chỉ số chính (đứng đầu)", list(chi_so_map),
                                          index=list(chi_so_map).index(cs_ac) if cs_ac in chi_so_map else 0,
                                          format_func=lambda k: chi_so_map.get(k, k), key=f"tc-pop-cs-{active_cid}")
                other_tc = [k for k in chi_so_map if k != pick_cs_tc]
                def_otc = [k for k in hien_thi_ac if k != pick_cs_tc and k in other_tc]
                if len(def_otc) < 3:
                    for k_ in tdu.mac_dinh_hien_thi(pick_cs_tc):
                        if k_ != pick_cs_tc and k_ not in def_otc and k_ in other_tc:
                            def_otc.append(k_)
                pick_otc = st.multiselect("Các chỉ số theo dõi thêm", other_tc, default=def_otc,
                                          format_func=lambda k: chi_so_map.get(k, k), key=f"tc-pop-ht-{active_cid}")
                st.markdown("**2. Chọn các cột hiển thị trong bảng URL của cụm:**")
                sel_tc_u_opts = [c for c in all_tc_url_cols if c != "URL"]
                def_tc_u_cols = [c for c in cot_tc_urls_cur if c in sel_tc_u_opts]
                pick_tc_u_cols = st.multiselect(
                    "Các cột bảng URL trong cụm (cột URL luôn cố định)",
                    sel_tc_u_opts, default=def_tc_u_cols, key=f"tc-pop-ucols-{active_cid}-{ver_tc_u}"
                )
                st.markdown("**3. Chọn các cột hiển thị trong bảng Từ khoá thuộc cụm:**")
                sel_tc_k_opts = [c for c in COT_BANG_TC_KW if c != "Từ khoá"]
                def_tc_k_cols = [c for c in cot_tc_kw_cur if c in sel_tc_k_opts]
                pick_tc_k_cols = st.multiselect(
                    "Các cột bảng Từ khoá thuộc cụm (cột Từ khoá luôn cố định)",
                    sel_tc_k_opts, default=def_tc_k_cols, key=f"tc-pop-kcols-{active_cid}-{ver_tc_k}"
                )
                tc_b1, tc_b2 = st.columns(2)
                if tc_b1.button("Lưu hiển thị chủ đề này", type="primary", key=f"tc-pop-save-{active_cid}"):
                    ccd.set_chi_so_hien_thi(active_cid, pick_cs_tc, [pick_cs_tc] + pick_otc)
                    keep_tc_u = [c for c in all_tc_url_cols if c == "URL" or c in pick_tc_u_cols]
                    set_saved_table_cols(f"tc-urls-tbl-{active_cid}", keep_tc_u, all_tc_url_cols)
                    set_saved_table_cols(f"tc-kw-tbl-{active_cid}", ["Từ khoá"] + pick_tc_k_cols, COT_BANG_TC_KW)
                    dat_chon_id("tc-active-id", active_cid, "tc_active_id")
                    st.toast(f"Đã lưu cấu hình hiển thị cho chủ đề \"{ac['ten']}\"")
                    st.rerun()
                if tc_b2.button("Khôi phục mặc định", key=f"tc-pop-reset-{active_cid}"):
                    ccd.set_chi_so_hien_thi(active_cid, tdu.CHI_SO_MAC_DINH, [])
                    set_saved_table_cols(f"tc-urls-tbl-{active_cid}", None, all_tc_url_cols)
                    set_saved_table_cols(f"tc-kw-tbl-{active_cid}", None, COT_BANG_TC_KW)
                    dat_chon_id("tc-active-id", active_cid, "tc_active_id")
                    st.toast(f"Đã khôi phục mặc định cho chủ đề \"{ac['ten']}\"")
                    st.rerun()

            # ---- Hiển thị TÁCH RIÊNG: Bài Pillar & URL Danh mục (Category) dẫn thẳng tới danh mục đó
            p_col, cat_col = st.columns(2)
            with p_col.container(border=True, key=f"card-tc-pil-{active_cid}"):
                st.markdown("**Bài Pillar**")
                if not ac["pillars"]:
                    st.caption("Chưa đặt bài Pillar – thêm ở Quản lý Cụm chủ đề › Sửa bộ chủ đề.")
                else:
                    for pl in ac["pillars"]:
                        pl_stat = next((r["cur"] for r in active_an["rows_url"] if r["path"] == pl), {})
                        pl_title = (lk_i["chi_tiet"].get(pl) or {}).get("title") or ""
                        st.markdown(
                            f"- **[`{pl}`]({base_tc}{pl})**  [↗ Mở trang đích]({base_tc}{pl})  \n"
                            + (f"  *{md_escape(pl_title)}*  \n" if pl_title else "")
                            + f"  Nhấp: **{pl_stat.get('clicks', 0):,}** · Hiển thị: **{pl_stat.get('impressions', 0):,}** · "
                            + f"Vị trí TB: **{pl_stat['position']:.1f}**" if pl_stat.get("position") else
                            f"- **[`{pl}`]({base_tc}{pl})**  [↗ Mở trang đích]({base_tc}{pl}) · Nhấp: **{pl_stat.get('clicks', 0)}**"
                        )
            with cat_col.container(border=True, key=f"card-tc-cat-{active_cid}"):
                st.markdown("**URL Danh mục (Category)**")
                if not ac["categories"]:
                    st.caption("Chưa đặt URL Danh mục (Category) – thêm ở Quản lý Cụm chủ đề › Sửa bộ chủ đề.")
                else:
                    for ct_p in ac["categories"]:
                        ct_stat = next((r["cur"] for r in active_an["rows_url"] if r["path"] == ct_p), {})
                        ct_title = (lk_i["chi_tiet"].get(ct_p) or {}).get("title") or ""
                        st.markdown(
                            f"- **[`{ct_p}`]({base_tc}{ct_p})**  [**↗ Mở danh mục Category này**]({base_tc}{ct_p})  \n"
                            + (f"  *{md_escape(ct_title)}*  \n" if ct_title else "")
                            + f"  Nhấp: **{ct_stat.get('clicks', 0):,}** · Hiển thị: **{ct_stat.get('impressions', 0):,}** · "
                            + (f"Vị trí TB: **{ct_stat['position']:.1f}**" if ct_stat.get("position") else "Chưa có vị trí TB")
                        )

            # ---- 4 thẻ chỉ số xem nhanh của toàn Cụm chủ đề
            the_tc = {
                "su_kien": lambda col: col.metric(chi_so_map.get("su_kien", "Sự kiện chính"), c_u["su_kien"], delta=doi(c_u["su_kien"], p_u["su_kien"] if prev_tc else None)),
                "nguoi_bam": lambda col: col.metric("Người bấm sự kiện", c_u["nguoi_bam"], delta=doi(c_u["nguoi_bam"], p_u["nguoi_bam"] if prev_tc else None)),
                "clicks": lambda col: col.metric("Lượt nhấp (Cả cụm)", f"{c_u['clicks']:,}", delta=doi(c_u["clicks"], p_u["clicks"] if prev_tc else None)),
                "impressions": lambda col: col.metric("Lượt hiển thị (Cả cụm)", f"{c_u['impressions']:,}", delta=doi(c_u["impressions"], p_u["impressions"] if prev_tc else None)),
                "ctr": lambda col: col.metric("CTR %", f"{c_u['ctr']:.1f}%", delta=f"{c_u['ctr'] - p_u['ctr']:+.1f} điểm %" if (prev_tc and p_u.get("impressions")) else None),
                "dat": lambda col: col.metric(f"URL đạt top {ac['muc_tieu']}", f"{c_u['dat']} / {sm_u['n']}", delta=doi(c_u["dat"], p_u["dat"] if prev_tc else None)),
                "vi_tri": lambda col: vt_metric(col, "Vị trí TB", f"{c_u['vi_tri']:.1f}" if c_u["vi_tri"] else "–", c_u["vi_tri"], p_u["vi_tri"] if prev_tc else None),
                "thoi_gian_tb": lambda col: col.metric("Thời gian TB trên trang", tdu.fmt_thoi_gian(c_u["thoi_gian_tb"]),
                                                       delta=f"{c_u['thoi_gian_tb'] - p_u['thoi_gian_tb']:+.0f}s" if (prev_tc and p_u.get("phien") and c_u.get("phien")) else None),
                "phien": lambda col: col.metric("Phiên truy cập (GA4)", f"{c_u['phien']:,}", delta=doi(c_u["phien"], p_u["phien"] if (prev_tc and p_u.get("phien")) else None)),
                "ty_le_tuong_tac": lambda col: col.metric("Tỷ lệ tương tác", f"{c_u['ty_le_tuong_tac']:.1f}%" if c_u.get("phien") else "–",
                                                          delta=f"{c_u['ty_le_tuong_tac'] - p_u['ty_le_tuong_tac']:+.1f} điểm %" if (prev_tc and p_u.get("phien") and c_u.get("phien")) else None),
            }
            for k_ev, lbl_ev in chi_so_map.items():
                if k_ev.startswith("ev:"):
                    the_tc[k_ev] = (lambda ek, el: lambda col: col.metric(el, c_u.get(ek, 0), delta=doi(c_u.get(ek, 0), p_u.get(ek) if prev_tc else None)))(k_ev, lbl_ev)
            q4_tc = [k for k in (hien_thi_ac + [k for k in tdu.mac_dinh_hien_thi(cs_ac) if k not in hien_thi_ac]) if k in the_tc][:4]
            m_tc = st.columns(4)
            with m_tc[0].container(key=f"card-cs-tc-{active_cid}"):
                the_tc[q4_tc[0]](st)
            for col_, k_ in zip(m_tc[1:], q4_tc[1:4]):
                the_tc[k_](col_)

            # ---- Biểu đồ theo thời gian của cả Cụm chủ đề
            ser_tc = ccd.cluster_series(ac["tat_ca_url"], *cur_tc, ac["thi_truong"], unit=unit_tc)
            if ser_tc:
                u_lbl = unit_tc.lower()
                ch1, ch2, ch3 = st.columns(3)
                with ch1:
                    st.altair_chart(daily_chart(ser_tc, "clicks", f"Lượt nhấp cụm theo {u_lbl}"), width="stretch")
                with ch2:
                    st.altair_chart(daily_chart(ser_tc, "impressions", f"Hiển thị cụm theo {u_lbl}"), width="stretch")
                with ch3:
                    pos_ch = daily_chart(ser_tc, "position", f"Vị trí TB cụm theo {u_lbl}", reverse=True, fmt=".1f")
                    if pos_ch is not None:
                        st.altair_chart(pos_ch, width="stretch")

            # ---- Bảng chi tiết tất cả URL trong cụm (Pillar, Category, Cluster) + Kiểm tra link nội bộ
            st.markdown(f"**Bảng theo dõi tất cả URL trong cụm ({len(active_an['rows_url'])} URL: Pillar, Category & Cluster)**")
            vt_order = {"pillar": 0, "category": 1, "cluster": 2}
            url_tc_rows = []
            for r in sorted(active_an["rows_url"], key=lambda x: (vt_order.get(x["vai_tro"], 9), -x["cur"]["clicks"])):
                if nn_tc != "Cả hai" and ngon_ngu(r["path"]) != nn_tc.lower():
                    continue
                lk_status = "Trang đích Pillar" if r["vai_tro"] == "pillar" else (
                    "✅ Đã trỏ về Pillar" if r["link_toi_pillar"] else "🔴 Chưa link về Pillar"
                )
                row_d = {
                    "Vai trò": r["vai_tro_nhan"],
                    "URL": r["path"],
                    "Link → Pillar": lk_status,
                    "Anchor text về Pillar": r.get("anchor_pillar") or "–",
                    "Nhận link từ Pillar/Category": "✅ Có" if r.get("nhan_tu_pillar_cat") else "⚪ Chưa",
                }
                for code_m in hien_thi_ac:
                    if code_m == "su_kien":
                        row_d[chi_so_map.get("su_kien", "Sự kiện chính")] = r["cur"]["su_kien"]
                    elif code_m.startswith("ev:"):
                        row_d[chi_so_map.get(code_m, code_m[3:])] = r["cur"].get(code_m, 0)
                    elif code_m == "nguoi_bam":
                        row_d["Người bấm sự kiện"] = r["cur"]["nguoi_bam"]
                    elif code_m == "clicks":
                        row_d["Lượt nhấp"] = r["cur"]["clicks"]
                        if prev_tc:
                            row_d["Nhấp kỳ trước"] = r["prev"]["clicks"]
                    elif code_m == "impressions":
                        row_d["Lượt hiển thị"] = r["cur"]["impressions"]
                    elif code_m == "ctr":
                        row_d["CTR %"] = r["cur"]["ctr"] if r["cur"]["impressions"] else None
                    elif code_m == "vi_tri":
                        row_d["Vị trí"] = round(r["cur"]["position"], 1) if r["cur"]["position"] else None
                        if prev_tc:
                            row_d["Kỳ trước"] = round(r["prev"]["position"], 1) if r["prev"]["position"] else None
                    elif code_m == "dat":
                        row_d["Đạt"] = "✅" if r["cur"]["position"] and r["cur"]["position"] <= ac["muc_tieu"] else ""
                    elif code_m == "thoi_gian_tb":
                        row_d["Thời gian TB"] = r["cur"]["thoi_gian_tb"] if r["cur"]["phien"] else None
                    elif code_m == "phien":
                        row_d["Phiên (GA4)"] = r["cur"]["phien"]
                    elif code_m == "ty_le_tuong_tac":
                        row_d["Tương tác %"] = r["cur"]["ty_le_tuong_tac"] if r["cur"]["phien"] else None
                url_tc_rows.append(row_d)
            show_table(so_hoa(pd.DataFrame(url_tc_rows), ["Vị trí", "Kỳ trước", "Nhấp kỳ trước", "CTR %", "Tương tác %", "Thời gian TB"]),
                       f"tc-urls-tbl-{active_cid}",
                       column_config={"Vị trí": st.column_config.NumberColumn(format="%.1f"),
                                      "Kỳ trước": st.column_config.NumberColumn(format="%.1f"),
                                      "CTR %": st.column_config.NumberColumn(format="%.1f"),
                                      "Tương tác %": st.column_config.NumberColumn(format="%.1f"),
                                      "Nhấp kỳ trước": st.column_config.NumberColumn(format="%d")},
                       format_map={"Thời gian TB": lambda v: "–" if v is None or pd.isna(v) else tdu.fmt_thoi_gian(v)})

            # ---- Bảng theo dõi Từ khoá của Cụm chủ đề
            st.markdown(f"**Từ khoá thuộc Cụm chủ đề ({len(active_an['rows_tk'])} từ khoá)**")
            if not active_an["rows_tk"]:
                st.caption("Chưa gắn Bộ từ khoá hoặc nhập Từ khoá riêng cho chủ đề này – vào Quản lý Cụm chủ đề › Từ khoá & Trang đích của cụm để thêm.")
            else:
                kw_tc_rows = []
                for k in active_an["rows_tk"]:
                    kw_tc_rows.append({
                        "Từ khoá": k["tu_khoa"],
                        "Vị trí": round(k["cur"]["position"], 1) if k["cur"]["position"] else None,
                        "Kỳ trước": round(k["prev"]["position"], 1) if k["prev"].get("position") else None,
                        "Đạt": "✅" if k["cur"]["position"] and k["cur"]["position"] <= ac["muc_tieu"] else "",
                        "Lượt nhấp": k["cur"]["clicks"],
                        "Lượt hiển thị": k["cur"]["impressions"],
                        "Trang đang xếp hạng (GSC)": k["cur"]["top_page"] or "–",
                        "Trang đích": k.get("trang_dich") or "",
                    })
                show_table(so_hoa(pd.DataFrame(kw_tc_rows), ["Vị trí", "Kỳ trước"]), f"tc-kw-tbl-{active_cid}",
                           column_config={"Vị trí": st.column_config.NumberColumn(format="%.1f"),
                                          "Kỳ trước": st.column_config.NumberColumn(format="%.1f")})
                kws_inline = ccd.list_cluster_keywords(active_cid)
                if kws_inline:
                    with st.expander(f"Chỉnh sửa nhanh từ khoá & Trang đích của chủ đề \"{ac['ten']}\" ({len(kws_inline)} từ khoá)",
                                     key=f"exp-tc-inl-{active_cid}"):
                        KDAT_INL = "— không đặt —"
                        inl_ver = st.session_state.get(f"tc-inl-ver-{active_cid}", 0)
                        inl_df = pd.DataFrame([
                            {
                                "Xoá": False,
                                "Từ khoá": k_it["tu_khoa"],
                                "Kiểu khớp": tk.KIEU_KHOP.get(k_it.get("kieu") or "chinh_xac", "Đúng từ khoá"),
                                "Trang đích": k_it.get("trang_dich") or KDAT_INL,
                                "Ghi chú": k_it.get("ghi_chu") or "",
                            }
                            for k_it in kws_inline
                        ])
                        ed_inl = st.data_editor(
                            inl_df, hide_index=True, width="stretch", num_rows="dynamic",
                            key=f"tc-inl-ed-{active_cid}-{inl_ver}",
                            column_config={
                                "Xoá": st.column_config.CheckboxColumn(width="small"),
                                "Từ khoá": st.column_config.TextColumn(required=True),
                                "Kiểu khớp": st.column_config.SelectboxColumn(options=list(tk.KIEU_KHOP.values()), required=True),
                                "Trang đích": st.column_config.TextColumn(
                                    help="Nhập 1 hoặc nhiều đường dẫn đích (cách nhau dấu phẩy, vd: /bai-1/, /bai-2/)"
                                ),
                                "Ghi chú": st.column_config.TextColumn(),
                            },
                        )
                        ib1, ib2 = st.columns([1.8, 2.6])
                        if ib1.button("Lưu thay đổi từ khoá & Trang đích", type="primary", key=f"tc-inl-save-{active_cid}"):
                            inv_k = {v: k for k, v in tk.KIEU_KHOP.items()}
                            items_inl = []
                            for _, r_i in ed_inl.iterrows():
                                if r_i.get("Xoá"):
                                    continue
                                kw_i = "" if pd.isna(r_i.get("Từ khoá")) else str(r_i.get("Từ khoá") or "").strip()
                                if not kw_i:
                                    continue
                                kieu_i = "" if pd.isna(r_i.get("Kiểu khớp")) else str(r_i.get("Kiểu khớp") or "").strip()
                                td_i = "" if pd.isna(r_i.get("Trang đích")) else str(r_i.get("Trang đích") or "").strip()
                                if td_i == KDAT_INL:
                                    td_i = ""
                                gc_i = "" if pd.isna(r_i.get("Ghi chú")) else str(r_i.get("Ghi chú") or "").strip()
                                items_inl.append({"tu_khoa": kw_i, "kieu": inv_k.get(kieu_i, "chinh_xac"), "trang_dich": td_i, "ghi_chu": gc_i})
                            ccd.replace_cluster_keywords(active_cid, items_inl)
                            dat_chon_id("tc-active-id", active_cid, "tc_active_id")
                            st.session_state[f"tc-inl-ver-{active_cid}"] = inl_ver + 1
                            cached_phan_tich_cum.clear()
                            st.toast(f"Đã cập nhật {len(items_inl)} từ khoá cho \"{ac['ten']}\"")
                            st.rerun()
                        if ib2.button("Tự động khớp lại Trang đích theo tên bài trong cụm", key=f"tc-inl-auto-{active_cid}"):
                            n_ch = ccd.auto_assign_cluster_keyword_targets(active_cid)
                            dat_chon_id("tc-active-id", active_cid, "tc_active_id")
                            st.session_state[f"tc-inl-ver-{active_cid}"] = inl_ver + 1
                            cached_phan_tich_cum.clear()
                            st.toast(f"Đã cập nhật trang đích cho {n_ch} từ khoá" if n_ch else "Tất cả từ khoá đã khớp đúng bài trong cụm")
                            st.rerun()
        thanh_xuat_nhanh_trang("topic_cluster", "tc-xbc", cur_range=cur_tc, prev_range=prev_tc)
        if site == "live":
            nguon_dong_cuoi("tc")
        st.stop()

    with st.expander("Quản lý nhóm URL" + (f" ({len(groups)} nhóm)" if groups else ""), expanded=not groups, key="exp-ql-urlg"):
        u1, u2, u3, u4 = st.tabs(["Tạo nhanh nhóm gợi ý", "Tạo nhóm", "Thêm / sửa / xoá URL", "Sửa / xoá nhóm"], key="tabs-ql-urlg")
        with u1:
            with st.container(border=True, key="card-form-urlg-goiy"):
                st.html(
                    '<div class="hdr-form-head">'
                    '<span class="hdr-form-step">1</span>'
                    '<span class="hdr-form-title">Tạo nhanh các nhóm URL gợi ý</span>'
                    '</div>'
                )
                st.markdown("Tạo sẵn: " + " · ".join(f"**{t}** ({tt.ten(q)})" for t, _, _, q in tdu.GOI_Y)
                            + " – lấy URL theo loại trang từ lần quét gần nhất. Sửa / thêm / bỏ URL sau được.")
                if st.button("Tạo các nhóm gợi ý", type="primary", disabled=not idx_paths, key="url-goi-y"):
                    n_ = tdu.tao_goi_y(idx_paths)
                    st.toast(f"Đã tạo {n_} nhóm" if n_ else "Các nhóm gợi ý đã có sẵn")
                    st.rerun()
        with u2:
            with st.container(border=True, key="card-form-urlg-new"):
                st.html(
                    '<div class="hdr-form-head">'
                    '<span class="hdr-form-step">1</span>'
                    '<span class="hdr-form-title">Tạo nhóm URL mới</span>'
                    '<span class="hdr-form-sub">Đặt tên nhóm, chọn thị trường, mục tiêu, chỉ số chính và danh sách URL</span>'
                    '</div>'
                )
                c1, c2, c3, c4_cs = st.columns([2.2, 2.0, 1.2, 1.4])
                ng_ten = c1.text_input("Tên nhóm", key="urlg-ten", placeholder="vd. Nhóm trang Sản phẩm – Việt Nam")
                ng_qg = chon_thi_truong_multi("Thị trường (1 hoặc nhiều quốc gia)", "", "urlg-qg", container=c2)
                ng_mt = c3.selectbox("Mục tiêu", list(tk.MUC_TIEU), index=1, format_func=tk.MUC_TIEU.get, key="urlg-mt")
                ng_cs = c4_cs.selectbox("Chỉ số chính", list(chi_so_map), index=list(chi_so_map).index(tdu.CHI_SO_MAC_DINH) if tdu.CHI_SO_MAC_DINH in chi_so_map else 0,
                                        format_func=chi_so_map.get, key="urlg-cs", help=CS_HELP)
                ul1, ul2 = st.columns([1.6, 2.4])
                ng_loai = ul1.multiselect("Lọc URL theo loại trang", LOAI, key="urlg-loai", placeholder="Tất cả loại trang")
                opts_ng = [p for p in idx_paths if not ng_loai or loai_trang(p) in ng_loai]
                ng_urls = ul2.multiselect("URL trong nhóm", opts_ng, key="urlg-urls",
                                          format_func=lambda p: f"{p} · {loai_trang(p)}",
                                          placeholder="Chọn URL (gõ để tìm)")
                ng_paste = st.text_input("Hoặc dán nhanh URL đầy đủ (cách nhau dấu phẩy / khoảng trắng)", key="urlg-paste",
                                         placeholder=f"{ACTIVE_BASE}/bang-gia/, {ACTIVE_BASE}/san-pham/")
                ng_pasted_paths = [tdu.chuan_path(x) for x in (ng_paste or "").replace(",", " ").split() if tdu.chuan_path(x)]
                if st.button("Tạo nhóm", type="primary", disabled=not ng_ten.strip(), key="urlg-tao"):
                    gid = tdu.add_group(ng_ten, ng_qg, ng_mt)
                    tdu.set_chi_so(gid, ng_cs)
                    tdu.add_urls(gid, list(dict.fromkeys(list(ng_urls) + ng_pasted_paths)))
                    dat_chon_id("urlg-chon", gid, "urlg_chon")
                    dat_chon_id("urlg-sua", gid, "urlg_sua")
                    st.toast(f"Đã tạo nhóm \"{ng_ten}\"")
                    st.rerun()
        with u3:
            if not groups:
                st.caption("Tạo nhóm trước.")
            else:
                @fragment_du_an
                def _khung_quan_ly_url_nhom():
                    groups_f = tdu.list_groups()
                    if not groups_f:
                        st.caption("Tạo nhóm trước.")
                        return
                    gid = chon_id_co_nho(
                        "Nhóm đang làm việc", [g["id"] for g in groups_f], "urlg-chon", pref_key="urlg_chon",
                        sync_keys=[("urlg-sua", "urlg_sua")],
                        format_func=lambda i: next(f"{g['ten']} · {tt.ten(g['thi_truong'])}" for g in groups_f if g["id"] == i)
                    )
                    grp_cur = next(g for g in groups_f if g["id"] == gid)
                    have = tdu.list_urls(gid)
                    u_in_ver = st.session_state.get(f"urlg-in-ver-{gid}", 0)
                    with st.container(border=True, key=f"card-form-urlg-add-{gid}"):
                        st.html(
                            '<div class="hdr-form-head">'
                            '<span class="hdr-form-step">1</span>'
                            f'<span class="hdr-form-title">Thêm URL vào nhóm — {html_escape(grp_cur["ten"])} ({len(have)} URL)</span>'
                            '<span class="hdr-form-sub">Chọn từ danh sách URL đã quét hoặc dán nhanh URL đầy đủ</span>'
                            '</div>'
                        )
                        al1, al2 = st.columns([1.5, 2.5])
                        add_loai = al1.multiselect("Lọc theo loại trang", LOAI, key=f"urlg-add-loai-{gid}-{u_in_ver}",
                                                   placeholder="Tất cả loại trang")
                        avail_u = [p for p in idx_paths if p not in have and (not add_loai or loai_trang(p) in add_loai)]
                        add_u = al2.multiselect("Chọn URL có sẵn để thêm", avail_u, key=f"urlg-add-{gid}-{u_in_ver}",
                                                format_func=lambda p: f"{p} · {loai_trang(p)}",
                                                placeholder="Chọn URL (gõ để tìm)")
                        paste_u = st.text_input("Hoặc dán URL đầy đủ / đường dẫn (tự động gợi ý khớp dữ liệu đã có)",
                                                key=f"urlg-paste-{gid}-{u_in_ver}",
                                                placeholder=f"{ACTIVE_BASE}/bang-gia/  hoặc  nhiều URL cách nhau dấu phẩy")
                        pasted_list = [tdu.chuan_path(x) for x in (paste_u or "").replace(",", " ").split() if tdu.chuan_path(x)]
                        if pasted_list:
                            in_crawl = [p for p in pasted_list if p in idx_paths]
                            already = [p for p in pasted_list if p in have]
                            st.caption("Chuẩn hoá đường dẫn: " + ", ".join(f"`{p}`" for p in pasted_list)
                                       + (f" · khớp {len(in_crawl)} URL đã quét" if in_crawl else "")
                                       + (f" · {len(already)} URL đã có trong nhóm" if already else ""))
                        all_to_add = [p for p in dict.fromkeys(list(add_u) + pasted_list) if p not in have]
                        if st.button(f"Thêm {len(all_to_add)} URL" if all_to_add else "Thêm URL",
                                     type="primary", disabled=not all_to_add, key=f"urlg-add-btn-{gid}"):
                            tdu.add_urls(gid, all_to_add)
                            dat_chon_id("urlg-chon", gid, "urlg_chon")
                            st.session_state[f"urlg-in-ver-{gid}"] = u_in_ver + 1
                            st.session_state[f"urlg-ed-ver-{gid}"] = st.session_state.get(f"urlg-ed-ver-{gid}", 0) + 1
                            st.session_state[f"urlg-msg-{gid}"] = f"Đã thêm {len(all_to_add)} URL vào **{grp_cur['ten']}**"
                            rerun_tai_cho()
                        if st.session_state.get(f"urlg-msg-{gid}"):
                            st.success(st.session_state.pop(f"urlg-msg-{gid}"))
                    have = tdu.list_urls(gid)
                    if have:
                        with st.container(border=True, key=f"card-form-urlg-ed-{gid}"):
                            st.html(
                                f'<div class="hdr-form-head">'
                                f'<span class="hdr-form-step">2</span>'
                                f'<span class="hdr-form-title">URL trong nhóm ({len(have)})</span>'
                                f'<span class="hdr-form-sub">Sửa đường dẫn thẳng trong bảng (dán URL đầy đủ cũng được), tích ô Xoá để bỏ</span>'
                                f'</div>'
                            )
                            uver = st.session_state.get(f"urlg-ed-ver-{gid}", 0)
                            ued = st.data_editor(
                                pd.DataFrame([{"Xoá": False, "URL": p} for p in have]), key=f"urlg-ed-{gid}-{uver}",
                                hide_index=True, width="stretch", num_rows="fixed",
                                column_config={"Xoá": st.column_config.CheckboxColumn(width="small"),
                                               "URL": st.column_config.TextColumn(required=True)})
                            recs = ued.to_dict("records")
                            u_del = [o for o, n in zip(have, recs) if n["Xoá"]]
                            u_chg = [(o, "" if pd.isna(n["URL"]) else str(n["URL"] or "").strip()) for o, n in zip(have, recs)
                                     if not n["Xoá"] and ("" if pd.isna(n["URL"]) else str(n["URL"] or "").strip()) != o]
                            ulabel = " · ".join(x for x in (f"sửa {len(u_chg)}" if u_chg else "",
                                                            f"xoá {len(u_del)}" if u_del else "") if x)
                            bu_ed1, bu_ed2 = st.columns([1.8, 2.6])
                            if bu_ed1.button(f"Lưu thay đổi ({ulabel})" if ulabel else "Lưu thay đổi", type="primary",
                                             disabled=not ulabel, key=f"urlg-ed-save-{gid}"):
                                tdu.remove_urls(gid, u_del)
                                errs = [f"{o}: {e}" for o, e in ((o, tdu.rename_url(gid, o, n)) for o, n in u_chg) if e]
                                dat_chon_id("urlg-chon", gid, "urlg_chon")
                                st.session_state[f"urlg-ed-ver-{gid}"] = uver + 1
                                if errs:
                                    st.session_state["urlg-ed-loi"] = errs
                                else:
                                    st.toast(f"Đã lưu ({ulabel})")
                                rerun_tai_cho()
                            if bu_ed2.button("Cập nhật bảng báo cáo nhóm bên dưới", key=f"urlg-ed-sync-main-{gid}"):
                                dat_chon_id("urlg-chon", gid, "urlg_chon")
                                st.rerun()
                            for e in st.session_state.pop("urlg-ed-loi", []):
                                st.error(f"Chưa lưu được: {e}")

                _khung_quan_ly_url_nhom()
        with u4:
            if not groups:
                st.caption("Chưa có nhóm nào.")
            else:
                @fragment_du_an
                def _khung_sua_xoa_nhom_url():
                    groups_f = tdu.list_groups()
                    if not groups_f:
                        st.caption("Chưa có nhóm nào.")
                        return
                    eid = chon_id_co_nho(
                        "Nhóm", [g["id"] for g in groups_f], "urlg-sua", pref_key="urlg_sua",
                        sync_keys=[("urlg-chon", "urlg_chon")],
                        format_func=lambda i: next(f"{g['ten']} · {tt.ten(g['thi_truong'])}" for g in groups_f if g["id"] == i)
                    )
                    eg = next(g for g in groups_f if g["id"] == eid)
                    with st.container(border=True, key=f"card-form-urlg-edit-{eid}"):
                        st.html(
                            '<div class="hdr-form-head">'
                            '<span class="hdr-form-step">1</span>'
                            f'<span class="hdr-form-title">Sửa thông tin hoặc xoá nhóm URL — {html_escape(eg["ten"])} ({eg["n"]} URL)</span>'
                            '</div>'
                        )
                        e1, e2, e3, e4_cs = st.columns([2.2, 2.0, 1.2, 1.4])
                        e_ten = e1.text_input("Tên nhóm", value=eg["ten"], key=f"urlg-eten-{eid}")
                        e_qg = chon_thi_truong_multi("Thị trường (1 hoặc nhiều quốc gia)", eg["thi_truong"],
                                                     f"urlg-eqg-{eid}", container=e2)
                        e_mt = e3.selectbox("Mục tiêu", list(tk.MUC_TIEU), index=list(tk.MUC_TIEU).index(eg["muc_tieu"])
                                            if eg["muc_tieu"] in tk.MUC_TIEU else 1, format_func=tk.MUC_TIEU.get,
                                            key=f"urlg-emt-{eid}")
                        cs_ = eg.get("chi_so_chinh") if tdu.hop_le_chi_so(eg.get("chi_so_chinh"), cfg) else tdu.CHI_SO_MAC_DINH
                        cs_opts = list(chi_so_map)
                        if cs_ not in cs_opts:
                            cs_opts.append(cs_)
                        e_cs = e4_cs.selectbox("Chỉ số chính", cs_opts, index=cs_opts.index(cs_),
                                               format_func=lambda k: chi_so_map.get(k, k), key=f"urlg-ecs-{eid}", help=CS_HELP)
                        s1, s_sync, s2 = st.columns([1.2, 2.0, 2.6])
                        if s1.button("Lưu", type="primary", key=f"urlg-luu-{eid}"):
                            tdu.update_group(eid, e_ten, e_qg, e_mt)
                            tdu.set_chi_so(eid, e_cs)
                            dat_chon_id("urlg-sua", eid, "urlg_sua")
                            dat_chon_id("urlg-chon", eid, "urlg_chon")
                            st.session_state[f"urlg-sua-msg-{eid}"] = f"Đã cập nhật nhóm **{e_ten}**"
                            rerun_tai_cho()
                        if s_sync.button("Cập nhật bảng báo cáo nhóm bên dưới", key=f"urlg-sync-main-{eid}"):
                            dat_chon_id("urlg-sua", eid, "urlg_sua")
                            st.rerun()
                        if st.session_state.get(f"urlg-sua-msg-{eid}"):
                            st.success(st.session_state.pop(f"urlg-sua-msg-{eid}"))
                        sure = s2.checkbox(f"Xoá nhóm \"{eg['ten']}\"", key=f"urlg-xoa-ok-{eid}")
                        if s2.button("Xoá nhóm", disabled=not sure, key=f"urlg-xoa-{eid}"):
                            tdu.delete_group(eid)
                            st.rerun()

                _khung_sua_xoa_nhom_url()
    if not groups:
        st.info("Chưa có nhóm URL nào – bấm **Tạo các nhóm gợi ý** ở khung trên để bắt đầu nhanh.")
        st.stop()

    cur, prev, unit, nn_url = ky_card("url", nn=True)
    groups_hien_thi = chon_bo_hien_thi(
        groups, "urlg", "urlg_nhom_hien_thi", "nhóm URL",
        active_id_key="urlg-chon",
        format_item=lambda g: f"{g['ten']} · {tt.ten(g['thi_truong'])} ({g['n']} URL)",
    )
    if any(g["thi_truong"] for g in groups_hien_thi):
        huong_dan(QG_NOTE)
    for grp in groups_hien_thi:
        paths_all_g = tdu.list_urls(grp["id"])
        paths_g = loc_ngon_ngu(paths_all_g, nn_url)
        cs = grp.get("chi_so_chinh") if tdu.hop_le_chi_so(grp.get("chi_so_chinh"), cfg) else tdu.CHI_SO_MAC_DINH
        hien_thi = tdu.get_chi_so_hien_thi(grp)
        rows_u = tdu.stats(paths_g, cur, prev, grp["thi_truong"])
        sm = tdu.tom_tat(rows_u, grp["muc_tieu"])
        al = tdu.alerts(rows_u)
        c_, p_ = sm["cur"], sm["prev"]
        with st.container(border=True, key=f"card-urlg-{grp['id']}"):
            hd1, hd2 = st.columns([4.4, 1.4], vertical_alignment="center")
            hd1.html(f'<div class="hdr-group"><b>{html_escape(grp["ten"])}</b>'
                     f'<span class="hdr-chip">{tt.ten(grp["thi_truong"])}</span>'
                     f'<span class="hdr-chip">Mục tiêu: {tk.MUC_TIEU.get(grp["muc_tieu"], grp["muc_tieu"])}</span>'
                     f'<span class="hdr-chip">Chỉ số chính: {html_escape(chi_so_map.get(cs, cs))}</span>'
                     + (f'<span class="hdr-chip">{c_["co_so"]} / {sm["n"]} URL có số (GSC)</span>' if paths_g else "")
                     + (f'<span class="hdr-chip">{nn_url}: {len(paths_g)} / {len(paths_all_g)} URL</span>'
                        if nn_url != "Cả hai" else "")
                     + (f'<span class="hdr-chip">⚠️ {len(al)} cảnh báo</span>' if al else "") + "</div>")
            all_url_cols_g = _cot_bang_nhom_url(hien_thi, bool(prev), chi_so_map, include_gsc_kw=True)
            cot_url_cur_g = get_saved_table_cols(f"url-tbl-{grp['id']}", all_url_cols_g)
            cot_url_kw_ct = get_saved_table_cols("url-multi-kw", COT_BANG_URL_KW_CT)
            ver_url_pop = st.session_state.get(f"_col_ver_url-tbl-{grp['id']}", 0)
            ver_url_ct = st.session_state.get("_col_ver_url-multi-kw", 0)
            with hd2.popover("Tuỳ chỉnh chỉ số & cột"):
                st.markdown("**1. Chọn các chỉ số hiển thị** (4 chỉ số đầu tiên hiện trên thẻ xem nhanh, toàn bộ hiện trong bảng chi tiết giống GA4):")
                cs_opts_pop = list(chi_so_map)
                if cs not in cs_opts_pop:
                    cs_opts_pop.append(cs)
                pick_cs_main = st.selectbox("Chỉ số chính (đứng đầu)", cs_opts_pop,
                                            index=cs_opts_pop.index(cs),
                                            format_func=lambda k: chi_so_map.get(k, k), key=f"urlg-pop-cs-{grp['id']}")
                other_opts = [k for k in cs_opts_pop if k != pick_cs_main]
                default_others = [k for k in hien_thi if k != pick_cs_main and k in other_opts]
                if len(default_others) < 3:
                    for k_ in tdu.mac_dinh_hien_thi(pick_cs_main):
                        if k_ != pick_cs_main and k_ not in default_others and k_ in other_opts:
                            default_others.append(k_)
                pick_others = st.multiselect("Các chỉ số theo dõi thêm (chọn ít nhất 3 để đủ 4 thẻ xem nhanh)",
                                             other_opts, default=default_others,
                                             format_func=lambda k: chi_so_map.get(k, k), key=f"urlg-pop-ht-{grp['id']}")
                st.markdown("**2. Chọn các cột hiển thị cố định trong bảng URL:**")
                sel_url_col_opts = [c for c in all_url_cols_g if c != "URL"]
                def_url_cols_g = [c for c in cot_url_cur_g if c in sel_url_col_opts]
                pick_url_cols_g = st.multiselect(
                    "Các cột hiển thị bảng URL (cột URL luôn cố định ở đầu)",
                    sel_url_col_opts, default=def_url_cols_g, key=f"urlg-pop-cols-{grp['id']}-{ver_url_pop}"
                )
                st.markdown("**3. Chọn các cột bảng Chi tiết từ khoá truy vấn dẫn tới URL (GSC):**")
                sel_ukw_ct_opts = [c for c in COT_BANG_URL_KW_CT if c != "URL"]
                def_ukw_ct_cols = [c for c in cot_url_kw_ct if c in sel_ukw_ct_opts]
                pick_ukw_ct_cols = st.multiselect(
                    "Các cột bảng chi tiết từ khoá (cột URL luôn cố định ở đầu)",
                    sel_ukw_ct_opts, default=def_ukw_ct_cols, key=f"urlg-pop-ct-cols-{grp['id']}-{ver_url_ct}"
                )
                ub1, ub2 = st.columns(2)
                if ub1.button("Lưu hiển thị nhóm này", type="primary", key=f"urlg-pop-save-{grp['id']}"):
                    tdu.set_chi_so(grp["id"], pick_cs_main)
                    tdu.set_chi_so_hien_thi(grp["id"], [pick_cs_main] + pick_others)
                    set_saved_table_cols(f"url-tbl-{grp['id']}", ["URL"] + pick_url_cols_g, all_url_cols_g)
                    set_saved_table_cols("url-multi-kw", ["URL"] + pick_ukw_ct_cols, COT_BANG_URL_KW_CT)
                    st.toast(f"Đã lưu cấu hình hiển thị cho nhóm \"{grp['ten']}\"")
                    st.rerun()
                if ub2.button("Khôi phục mặc định", key=f"urlg-pop-reset-{grp['id']}"):
                    tdu.set_chi_so(grp["id"], tdu.CHI_SO_MAC_DINH)
                    tdu.set_chi_so_hien_thi(grp["id"], [])
                    set_saved_table_cols(f"url-tbl-{grp['id']}", None, all_url_cols_g)
                    set_saved_table_cols("url-multi-kw", None, COT_BANG_URL_KW_CT)
                    st.toast(f"Đã khôi phục mặc định cho nhóm \"{grp['ten']}\"")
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
                    chi_so_map.get("su_kien", "Sự kiện chính"), c_["su_kien"],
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
            for ev_k in [k for k in chi_so_map if k.startswith("ev:")]:
                the[ev_k] = (lambda ek: lambda col: col.metric(
                    chi_so_map.get(ek, ek[3:]), c_.get(ek) or 0,
                    delta=doi(c_.get(ek) or 0, p_.get(ek) if (prev and p_.get("su_kien") is not None) else None),
                    help=f"Nguồn: GA4. Số lần sự kiện `{ek[3:]}` được kích hoạt trên các trang của nhóm."))(ev_k)
            quick_4 = [k for k in (hien_thi + [k for k in tdu.mac_dinh_hien_thi(cs) if k not in hien_thi]) if k in the][:4]
            m = st.columns(4)
            with m[0].container(key=f"card-cs-{grp['id']}"):     # chỉ số chính – viền màu nhấn (CSS st-key-card-cs-)
                the[quick_4[0]](st)
            for col, k_ in zip(m[1:], quick_4[1:4]):
                the[k_](col)
            if cs.startswith("ev:"):
                khoa_sx = lambda r: (-(r["cur"].get(cs) or 0), -r["cur"]["clicks"])
            else:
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
            with st.expander(f"Xem {sm['n']} URL" + (f" · {len(al)} cảnh báo" if al else ""), key=f"exp-urlg-tbl-{grp['id']}"):
                def _fmt_queries_gsc(r_):
                    qds = r_["cur"].get("queries_detail") or []
                    if not qds:
                        return ""
                    if len(qds) == 1:
                        q0 = qds[0]
                        return f"{q0['query']} (vt {q0['position']:.1f}, {q0['impressions']} HT)" if q0.get("position") else q0["query"]
                    return " · ".join(f"{q['query']} (vt {q['position']:.1f}, {q['impressions']} HT)" for q in qds[:5])

                sorted_rows_u = sorted(rows_u, key=khoa_sx)
                tbl_rows = []
                for r in sorted_rows_u:
                    row_d = {"URL": r["path"], "Loại trang": loai_trang(r["path"])}
                    for code_m in hien_thi:
                        if code_m == "su_kien":
                            row_d[chi_so_map.get("su_kien", "Sự kiện chính")] = r["cur"]["su_kien"]
                            if prev:
                                row_d["Sự kiện kỳ trước"] = r["prev"]["su_kien"]
                        elif code_m.startswith("ev:"):
                            row_d[chi_so_map.get(code_m, code_m[3:])] = r["cur"].get(code_m, 0)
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
                            row_d["Thời gian TB"] = r["cur"]["thoi_gian_tb"] if r["cur"]["phien"] else None
                        elif code_m == "phien":
                            row_d["Phiên (GA4)"] = r["cur"]["phien"]
                        elif code_m == "ty_le_tuong_tac":
                            row_d["Tương tác %"] = r["cur"]["ty_le_tuong_tac"] if r["cur"]["phien"] else None
                    row_d["Số từ khoá (GSC)"] = int(r["cur"].get("so_tu_khoa") or 0)
                    row_d["Từ khoá chính (GSC)"] = r["cur"].get("top_query") or ""
                    row_d["Các từ khoá truy vấn (GSC)"] = _fmt_queries_gsc(r)
                    tbl_rows.append(row_d)
                num_cols = ["Sự kiện kỳ trước", "Vị trí", "Kỳ trước", "Nhấp kỳ trước", "CTR %", "Tương tác %", "Thời gian TB"]
                sel_u_row = show_table(
                    so_hoa(pd.DataFrame(tbl_rows), num_cols), f"url-tbl-{grp['id']}",
                    column_config={"Vị trí": st.column_config.NumberColumn(format="%.1f"),
                                   "Kỳ trước": st.column_config.NumberColumn(format="%.1f"),
                                   "CTR %": st.column_config.NumberColumn(format="%.1f"),
                                   "Tương tác %": st.column_config.NumberColumn(format="%.1f"),
                                   "Nhấp kỳ trước": st.column_config.NumberColumn(format="%d"),
                                   "Sự kiện kỳ trước": st.column_config.NumberColumn(format="%d"),
                                   "Số từ khoá (GSC)": st.column_config.NumberColumn(format="%d"),
                                   "Sự kiện chính": st.column_config.NumberColumn(help="GA4 – số lần bấm trên trang"),
                                   "Các từ khoá truy vấn (GSC)": st.column_config.TextColumn(width="large")},
                    format_map={"Thời gian TB": lambda v: "–" if v is None or pd.isna(v) else tdu.fmt_thoi_gian(v)})
                sel_u_path = str(sel_u_row.get("URL") or "").strip() if sel_u_row is not None else ""
                if sel_u_path:
                    target_urls_kw = [r for r in sorted_rows_u if r["path"] == sel_u_path]
                else:
                    target_urls_kw = [r for r in sorted_rows_u if (r["cur"].get("so_tu_khoa") or 0) > 0]
                if target_urls_kw:
                    multi_kw_rows = []
                    for r_u in target_urls_kw:
                        qds_u = r_u["cur"].get("queries_detail") or []
                        sum_q_imp = sum(q["impressions"] for q in qds_u)
                        tot_imp_u = max(r_u["cur"].get("impressions") or 0, sum_q_imp, 1)
                        for idx_q, qd_ in enumerate(qds_u, 1):
                            multi_kw_rows.append({
                                "URL": r_u["path"],
                                "Thứ tự từ khoá": f"#{idx_q}" + (" (Chính)" if idx_q == 1 else ""),
                                "Từ khoá truy vấn (GSC)": qd_["query"],
                                "Vị trí TB": round(qd_["position"], 1) if qd_.get("position") else None,
                                "Lượt nhấp": qd_["clicks"],
                                "Lượt hiển thị": qd_["impressions"],
                                "Tỷ trọng hiển thị %": round(qd_["impressions"] / tot_imp_u * 100, 1),
                            })
                    if sel_u_path:
                        st.markdown(f"**Chi tiết từ khoá truy vấn dẫn tới URL `{sel_u_path}` trong GSC ({len(multi_kw_rows)} từ khoá)**")
                        if multi_kw_rows:
                            show_table(pd.DataFrame(multi_kw_rows), f"url-multi-kw-{grp['id']}", hint=False)
                        else:
                            st.caption(f"✓ URL `{sel_u_path}` chưa có từ khoá truy vấn nào hiển thị tên trong GSC ở kỳ này (chưa có lượt hiển thị hoặc truy vấn quá ít nên Google ẩn danh).")
                    elif multi_kw_rows:
                        st.markdown(f"**Chi tiết từ khoá truy vấn dẫn tới URL trong GSC ({len(target_urls_kw)} URL · {len(multi_kw_rows)} từ khoá)**")
                        show_table(pd.DataFrame(multi_kw_rows), f"url-multi-kw-{grp['id']}", hint=False)
                if al:
                    show_issues(al, f"url-al-{grp['id']}", default_levels=("loi", "canh_bao", "thong_tin"))

    tieu_de("Biểu đồ một URL", sub=True)
    g1, g2 = st.columns([1.8, 3.2])
    gsel = chon_id_co_nho(
        "Nhóm", [g["id"] for g in groups_hien_thi if g["n"]] or [g["id"] for g in groups if g["n"]] or [groups[0]["id"]], "url-chart-g",
        pref_key="url_chart_g", container=g1,
        format_func=lambda i: next(f"{g['ten']} · {tt.ten(g['thi_truong'])}" for g in groups if g["id"] == i)
    )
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
    thanh_xuat_nhanh_trang("nhom_url", "url-xbc", cur_range=cur, prev_range=prev)
    if site == "live":
        nguon_dong_cuoi("url")

# ============================================================== Báo cáo
elif page in ("📑 Báo cáo", "Báo cáo"):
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
                       "(thường 3 ngày trước) – mỗi số ghi rõ ngày, so cùng thứ tuần trước."
                       + ("\n\nTrang EN đang tạm gác: vẫn có số liệu riêng nhưng không đưa vào Việc nên làm (bật/tắt trong *Cài đặt › Dự án & Website*)." if TAM_GAC_EN else ""),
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
                     help="Tạo báo cáo hôm nay (nếu đã quét), tạo bù các ngày tắt máy (nếu bật) và tính lại các báo cáo "
                          "ngày / tuần / tháng còn đang cập nhật từ số liệu đã lưu trên máy"):
            with st.spinner("Đang cập nhật báo cáo…"):
                done = bc.cap_nhat(log=None, cfg=cfg)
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
            done = bc.cap_nhat(log=None, cfg=cfg)
            bar.empty()
            period_data.clear()
            st.toast("Đã đồng bộ Google & cập nhật: " + (", ".join(done) if done else "đã kiểm tra đầy đủ"))
            st.rerun()
        _cur_taobu_bc = bc.cho_phep_tao_bu_ngay(cfg)
        _bc_proj_ma = (du_an.dang_chon() or {}).get("ma") or "root"
        _new_taobu_bc = st.toggle(
            "Tự động tạo bù Báo cáo Ngày cho những ngày tắt máy (tổng hợp đủ số liệu GA4 & Search Console của ngày đó)",
            value=_cur_taobu_bc,
            key=f"bc-taobu-ngay-{_bc_proj_ma}-{st.session_state.get('cd-ver', 0)}",
            help="Khi BẬT: nếu có ngày tắt máy không quét website (vd. Chủ nhật), lần mở máy tiếp theo công cụ tự động tạo bù Báo cáo Ngày cho ngày đó với đầy đủ số liệu GA4 & Search Console từ Google và giữ trạng thái website từ bản quét gần nhất trước đó. Khi TẮT: chỉ hiển thị báo cáo của những ngày có mở máy chạy quét.",
        )
        if bool(_new_taobu_bc) != bool(_cur_taobu_bc):
            from seo import cai_dat as _cd_bc
            _cd_bc.luu({("lich_tu_dong", "tao_bu_bao_cao_ngay"): bool(_new_taobu_bc)}, ly_do="lich-luu-tru")
            st.cache_data.clear()
            cfg = load_config()
            done_bu = bc.cap_nhat(log=None, cfg=cfg)
            st.session_state["cd-ver"] = int(st.session_state.get("cd-ver", 0) or 0) + 1
            st.toast(
                ("Đã BẬT tự động tạo bù Báo cáo Ngày: " + (", ".join(done_bu) if done_bu else "đã kiểm tra đủ các ngày"))
                if _new_taobu_bc else
                "Đã TẮT tự động tạo bù Báo cáo Ngày (chỉ hiện ngày có bản quét)"
            )
            st.rerun()

    # ---------- Ghép báo cáo nhiều trang (HTML · PDF · Excel · Gửi Email)
    _gio_bc = st.session_state.get("gio_ghep_bc")
    if not isinstance(_gio_bc, list):
        _gio_bc = list(pref("gio_ghep_bc", xbc.MAC_DINH_GHEP) or xbc.MAC_DINH_GHEP)
        st.session_state["gio_ghep_bc"] = _gio_bc
    _mo_ghep = bool(st.session_state.pop("bc-mo-ghep", False))
    with st.expander(f"Ghép báo cáo nhiều trang ({len(_gio_bc)} phần)", expanded=_mo_ghep):
        huong_dan(
            "**Ghép kết quả của nhiều trang thành 1 bản báo cáo hoàn chỉnh duy nhất**:\n"
            "- **File HTML độc lập**: Mở trực tiếp trên mọi trình duyệt máy tính / điện thoại không cần cài phần mềm, có sẵn bảng biểu và nút In PDF.\n"
            "- **File PDF chuẩn A4**: Tạo tự động từ bố cục báo cáo, sẵn sàng đính kèm gửi khách hàng / cấp trên.\n"
            "- **File Excel đa sheet**: Mỗi phần được chọn sẽ nằm ở một sheet riêng biệt trong cùng 1 file `.xlsx`.\n"
            "- **Gửi thẳng qua Email**: Gửi ngay bản báo cáo tổng hợp này (kèm file HTML & PDF) tới danh sách người nhận đã cài trong `Cài đặt › Thông báo Email / Telegram`."
        )
        g_all_keys = list(xbc.CAC_PHAN_GHEP.keys())
        g_sel_default = [k for k in _gio_bc if k in g_all_keys] or list(xbc.MAC_DINH_GHEP)
        g_chon = st.multiselect(
            "Các trang / hạng mục muốn đưa vào Báo cáo tổng hợp (theo đúng thứ tự chọn)",
            g_all_keys,
            default=g_sel_default,
            format_func=lambda k: xbc.CAC_PHAN_GHEP.get(k, k),
            key="bc-ghep-sections",
        )
        if g_chon != _gio_bc:
            st.session_state["gio_ghep_bc"] = g_chon
            set_pref("gio_ghep_bc", g_chon)
        gc1, gc2, gc3 = st.columns([1.6, 1.8, 2.2])
        g_first, g_last = data_bounds()
        g_preset = gc1.selectbox("Kỳ số liệu Google / URL / Từ khoá", PRESETS, index=1 if "28 ngày gần nhất" in PRESETS else 0, key="bc-ghep-ky")
        if g_last:
            if g_preset == "Tuỳ chỉnh":
                g_rng = gc1.date_input("Khoảng ngày", value=(max(g_first, g_last - timedelta(days=27)), g_last),
                                       min_value=g_first, max_value=g_last, format="DD/MM/YYYY", key="bc-ghep-rng")
                g_cur = (min(g_rng[0], g_rng[1]), max(g_rng[0], g_rng[1])) if isinstance(g_rng, (tuple, list)) and len(g_rng) >= 2 else (g_last - timedelta(days=27), g_last)
            else:
                g_cur = preset_range(g_preset, g_last, g_first)
            g_prev = compare_range(g_cur, SO_SANH[0], g_first)
        else:
            g_cur = (date.today() - timedelta(days=27), date.today())
            g_prev = None
        g_title = gc2.text_input("Tiêu đề báo cáo (tuỳ chọn)", placeholder="Báo cáo Tổng hợp SEO & Tăng trưởng", key="bc-ghep-title")
        g_note = gc3.text_input("Ghi chú tóm tắt đầu báo cáo (tuỳ chọn)",
                                placeholder="Điểm nhấn trong kỳ, đề xuất ưu tiên...", key="bc-ghep-note")
        gb1, gb2 = st.columns([2, 2.2])
        if gb1.button(f"Tạo báo cáo ghép ({len(g_chon)} phần)", type="primary",
                      disabled=not g_chon, width="stretch", key="bc-ghep-build-btn"):
            with st.spinner("Đang tổng hợp dữ liệu từ các trang và kết xuất HTML, PDF, Excel…"):
                built = xbc.tao_bao_cao_ghep(
                    g_chon, cur_range=g_cur, prev_range=g_prev, cfg=cfg, site=site,
                    tieu_de_rieng=g_title, ghi_chu_mo_dau=g_note
                )
                pdf_bytes, pdf_err = xbc.html_sang_pdf(built["html"], cfg=cfg)
                slug_g = f"bao-cao-tong-hop-{site}-{datetime.now():%Y%m%d-%H%M}"
                st.session_state["bc-ghep-result"] = {
                    "html_str": built["html"],
                    "html_bytes": built["html"].encode("utf-8"),
                    "pdf_bytes": pdf_bytes,
                    "pdf_err": pdf_err,
                    "excel_bytes": built["excel_bytes"],
                    "slug": slug_g,
                    "tieu_de": built["tieu_de"],
                    "ky_nhan": built["ky_nhan"],
                }
            st.toast("Đã tạo xong Báo cáo ghép đa trang")
        g_res = st.session_state.get("bc-ghep-result")
        if g_res:
            dl1, dl2, dl3, dl4 = st.columns([1.3, 1.3, 1.3, 1.7])
            dl1.download_button("Tải HTML", g_res["html_bytes"],
                                file_name=f"{g_res['slug']}.html", mime="text/html",
                                width="stretch", key="bc-ghep-dl-html")
            if g_res.get("pdf_bytes"):
                dl2.download_button("Tải PDF", g_res["pdf_bytes"],
                                    file_name=f"{g_res['slug']}.pdf", mime="application/pdf",
                                    width="stretch", key="bc-ghep-dl-pdf")
            else:
                dl2.caption(g_res.get("pdf_err") or "Mở file HTML rồi bấm In PDF")
            dl3.download_button("Tải Excel", g_res["excel_bytes"],
                                file_name=f"{g_res['slug']}.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                width="stretch", key="bc-ghep-dl-xlsx")
            if dl4.button("Gửi qua Email", width="stretch", key="bc-ghep-send-mail"):
                atts = [(f"{g_res['slug']}.html", g_res["html_bytes"], "text/html")]
                if g_res.get("pdf_bytes"):
                    atts.append((f"{g_res['slug']}.pdf", g_res["pdf_bytes"], "application/pdf"))
                ok_m, msg_m = tb.gui_email(
                    subject=f"[Báo cáo SEO] {g_res['tieu_de']} ({g_res['ky_nhan']})",
                    html_body=g_res["html_str"],
                    cfg=cfg,
                    attachments=atts,
                )
                if ok_m:
                    st.success(msg_m)
                else:
                    st.error(msg_m)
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
        b1, b2 = st.columns([4.2, 2.4], vertical_alignment="center")
        with b1:
            nhan_ = f":{LOAI_MAU[rep['loai']]}-badge[{bc.LOAI_TEN[rep['loai']]}]"
            nhan_ += (" :orange-badge[Đang cập nhật]" if rep["trang_thai"] == "tam_tinh" else " :green-badge[Đã chốt]")
            if rep["loai"] == "ngay" and d.get("tao_bu"):
                nhan_ += " :blue-badge[Tạo bù ngày tắt máy]"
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
        with b2:
            rep_html_str = xbc.bao_cao_ky_sang_html(rep, cfg=cfg)
            rep_xl_bytes = xbc.bao_cao_ky_sang_excel(rep)
            rep_slug = f"bao-cao-{rep['loai']}-{rep['ky_tu']}"
            x1, x2 = st.columns(2)
            x1.download_button("Xuất HTML", rep_html_str.encode("utf-8"),
                               file_name=f"{rep_slug}.html", mime="text/html",
                               width="stretch", key=f"bc-html-dl-{rep['id']}")
            x2.download_button("Xuất Excel", rep_xl_bytes,
                               file_name=f"{rep_slug}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               width="stretch", key=f"bc-xl-dl-{rep['id']}")
            x3, x4 = st.columns(2)
            pdf_cache_k = f"bc-pdf-cache-{rep['id']}"
            if x3.button("Tạo PDF", width="stretch", key=f"bc-pdf-btn-{rep['id']}"):
                with st.spinner("Đang tạo PDF…"):
                    p_bytes, p_err = xbc.html_sang_pdf(rep_html_str, cfg=cfg)
                    st.session_state[pdf_cache_k] = (p_bytes, p_err)
            if st.session_state.get(pdf_cache_k):
                p_b, p_e = st.session_state[pdf_cache_k]
                if p_b:
                    x3.download_button("Tải PDF", p_b, file_name=f"{rep_slug}.pdf",
                                       mime="application/pdf", width="stretch", key=f"bc-pdf-dl-{rep['id']}")
                else:
                    st.caption(p_e or "Mở file HTML rồi bấm In PDF")
            if x4.button("Gửi Email", width="stretch", key=f"bc-mail-btn-{rep['id']}"):
                ok_e, msg_e = tb.gui_email(
                    subject=f"[Báo cáo SEO] {ten} {ky_nhan(meta)} – {ACTIVE_HOST}",
                    html_body=rep_html_str,
                    cfg=cfg,
                    attachments=[(f"{rep_slug}.html", rep_html_str.encode("utf-8"), "text/html")],
                )
                if ok_e:
                    st.toast(msg_e)
                else:
                    st.error(msg_e)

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
        if st.button(f"Mở trang báo cáo chi tiết (Website › Vấn đề – {MUC_DO_TEN[lv]}) →",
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

    def render_bc_quet_metrics(q_info, rep_id, ky_txt, sub_note=""):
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
        note_prefix = (f"{sub_note} · " if sub_note else "")
        st.caption(note_prefix + "Bấm vào thẻ **🔴 Lỗi**, **🟡 Cảnh báo** hoặc **🔵 Ghi nhận** ở trên để mở popup xem nhanh vấn đề & chuyển tới trang chi tiết.")

    if rep["loai"] == "ngay":
        q = d.get("quet")
        if not d.get("co_thay_doi") and not d.get("tao_bu"):
            st.success("Không có thay đổi so với hôm trước." if q and q.get("run_truoc") else
                       "Lần quét đầu tiên – chưa có hôm trước để so.")
        if q:
            if d.get("tao_bu"):
                q_sub_note = f"Dùng trạng thái bản quét gần nhất trước đó: {ngay_than_thien(q['run_luc'])} (#{q['run_id']})"
            elif q.get("run_truoc"):
                q_sub_note = f"Bản quét {ngay_than_thien(q['run_luc'])} (#{q['run_id']}) so với {ngay_than_thien(q['run_truoc_luc'])} (#{q['run_truoc']})"
            else:
                q_sub_note = f"Bản quét {ngay_than_thien(q['run_luc'])} (#{q['run_id']})"
            render_bc_quet_metrics(q, rep["id"], ky_nhan(meta), sub_note=q_sub_note)
            if q["moi"]:
                n_u_moi = sum(len(t["urls"]) for t in q["moi"])
                st.markdown(f"**Vấn đề mới ({len(q['moi'])} loại · {n_u_moi} lượt URL)**")
                show_table(
                    pd.DataFrame([{
                        "Mức độ": MUC_DO_TEN.get(t["muc_do"], t["muc_do"]),
                        "Nhóm": t.get("nhom") or "",
                        "Vấn đề mới": t["ten"],
                        "Số URL": len(t["urls"]),
                        "URL bị ảnh hưởng": ", ".join(t["urls"]),
                    } for t in q["moi"]]),
                    f"bc-moi-{rep['id']}",
                    hint=False,
                    column_config={
                        "Mức độ": st.column_config.TextColumn(width="small"),
                        "Nhóm": st.column_config.TextColumn(width="small"),
                        "Vấn đề mới": st.column_config.TextColumn(width="medium"),
                        "Số URL": st.column_config.NumberColumn(format="%d", width="small"),
                        "URL bị ảnh hưởng": st.column_config.TextColumn(width="large"),
                    },
                )
            if q["het"]:
                n_u_het = sum(len(t["urls"]) for t in q["het"])
                st.markdown(f"**Vấn đề đã hết ({len(q['het'])} loại · {n_u_het} lượt URL)**")
                show_table(
                    pd.DataFrame([{
                        "Trạng thái": "✅ Đã hết",
                        "Nhóm": t.get("nhom") or "",
                        "Vấn đề đã xử lý": t["ten"],
                        "Số URL": len(t["urls"]),
                        "URL đã hết lỗi": ", ".join(t["urls"]),
                    } for t in q["het"]]),
                    f"bc-het-{rep['id']}",
                    hint=False,
                    column_config={
                        "Trạng thái": st.column_config.TextColumn(width="small"),
                        "Nhóm": st.column_config.TextColumn(width="small"),
                        "Vấn đề đã xử lý": st.column_config.TextColumn(width="medium"),
                        "Số URL": st.column_config.NumberColumn(format="%d", width="small"),
                        "URL đã hết lỗi": st.column_config.TextColumn(width="large"),
                    },
                )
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
            st.markdown("#### Số liệu Google")
            def _delta_pill(cur_v, prev_v):
                if cur_v is None or prev_v is None:
                    return ""
                diff = round(cur_v - prev_v)
                if diff > 0:
                    return f'<span class="hdr-gg-delta is-up">▲ +{diff}</span>'
                if diff < 0:
                    return f'<span class="hdr-gg-delta is-down">▼ {diff}</span>'
                return '<span class="hdr-gg-delta is-flat">= 0</span>'

            gg_cols = st.columns(2 if (g.get("ga4") and g.get("ngay")) else 1)
            gg_idx = 0
            if g.get("ga4"):
                hq = date.fromisoformat(g["ga4_ngay"])
                x = g["ga4"]
                x0 = g.get("ga4_tuan_truoc") or {}
                st_ga_row = nguon.get("ga4")
                st_ga_badge = bc.TRANG_THAI_NGUON[st_ga_row["trang_thai"]] if st_ga_row else ""
                p_cur = int(round(x.get("phien") or 0))
                p_org = int(round(x.get("phien_google") or 0))
                p_prev = int(round(x0["phien"])) if x0.get("phien") is not None else None
                sk_cur = int(round(x.get("su_kien") or 0))
                sk_prev = int(round(x0["su_kien"])) if x0.get("su_kien") is not None else None
                with gg_cols[gg_idx].container(border=True, key=f"card-bc-gg-ga4-{rep['id']}"):
                    st.html(
                        f'<div class="hdr-gg-card">'
                        f'  <div class="hdr-gg-head">'
                        f'    <div>'
                        f'      <div class="hdr-gg-title">GA4 · {THU[hq.weekday()]} {hq:%d/%m}</div>'
                        f'      <div class="hdr-gg-sub">Ngày liền trước kỳ báo cáo</div>'
                        f'    </div>'
                        + (f'<span class="hdr-gg-status">{html_escape(st_ga_badge)}</span>' if st_ga_badge else '')
                        + f'  </div>'
                        f'  <div class="hdr-gg-grid">'
                        f'    <div class="hdr-gg-stat">'
                        f'      <div class="hdr-gg-lbl">Phiên truy cập</div>'
                        f'      <div class="hdr-gg-val-row"><span class="hdr-gg-val">{so(p_cur)}</span>{_delta_pill(p_cur, p_prev)}</div>'
                        f'      <div class="hdr-gg-note"><b>{so(p_org)}</b> phiên từ Google'
                        + (f' · cùng thứ tuần trước: <b>{so(p_prev)}</b>' if p_prev is not None else '')
                        + f'</div>'
                        f'    </div>'
                        f'    <div class="hdr-gg-stat">'
                        f'      <div class="hdr-gg-lbl">Sự kiện chính (GA4)</div>'
                        f'      <div class="hdr-gg-val-row"><span class="hdr-gg-val">{so(sk_cur)}</span>{_delta_pill(sk_cur, sk_prev)}</div>'
                        f'      <div class="hdr-gg-note">'
                        + (f'Cùng thứ tuần trước: <b>{so(sk_prev)}</b> sự kiện' if sk_prev is not None else 'Chưa có số cùng thứ tuần trước')
                        + f'</div>'
                        f'    </div>'
                        f'  </div>'
                        f'</div>'
                    )
                gg_idx += 1

            if g.get("ngay"):
                gd = date.fromisoformat(g["ngay"])
                st_gsc_row = nguon.get("gsc")
                st_gsc_badge = bc.TRANG_THAI_NGUON[st_gsc_row["trang_thai"]] if st_gsc_row else ""
                c_cur = int(g.get("clicks") or 0)
                c_prev = int(g["clicks_tuan_truoc"]) if g.get("clicks_tuan_truoc") is not None else None
                i_cur = int(g.get("impressions") or 0)
                i_prev = int(g["impressions_tuan_truoc"]) if g.get("impressions_tuan_truoc") is not None else None
                gsc_sub_lbl = (
                    "Ngày liền trước kỳ báo cáo (đã chốt đủ)"
                    if g.get("du_ngay_truoc") and str(gd) == g.get("ngay_muc_tieu")
                    else "Ngày gần nhất đã đủ số liệu"
                )
                with gg_cols[gg_idx].container(border=True, key=f"card-bc-gg-gsc-{rep['id']}"):
                    st.html(
                        f'<div class="hdr-gg-card">'
                        f'  <div class="hdr-gg-head">'
                        f'    <div>'
                        f'      <div class="hdr-gg-title">Search Console · {THU[gd.weekday()]} {gd:%d/%m}</div>'
                        f'      <div class="hdr-gg-sub">{html_escape(gsc_sub_lbl)}</div>'
                        f'    </div>'
                        + (f'<span class="hdr-gg-status">{html_escape(st_gsc_badge)}</span>' if st_gsc_badge else '')
                        + f'  </div>'
                        f'  <div class="hdr-gg-grid">'
                        f'    <div class="hdr-gg-stat">'
                        f'      <div class="hdr-gg-lbl">Lượt nhấp (GSC)</div>'
                        f'      <div class="hdr-gg-val-row"><span class="hdr-gg-val">{so(c_cur)}</span>{_delta_pill(c_cur, c_prev)}</div>'
                        f'      <div class="hdr-gg-note">'
                        + (f'Cùng thứ tuần trước: <b>{so(c_prev)}</b> nhấp' if c_prev is not None else 'Chưa có số cùng thứ tuần trước')
                        + f'</div>'
                        f'    </div>'
                        f'    <div class="hdr-gg-stat">'
                        f'      <div class="hdr-gg-lbl">Lượt hiển thị (GSC)</div>'
                        f'      <div class="hdr-gg-val-row"><span class="hdr-gg-val">{so(i_cur)}</span>{_delta_pill(i_cur, i_prev)}</div>'
                        f'      <div class="hdr-gg-note">'
                        + (f'Cùng thứ tuần trước: <b>{so(i_prev)}</b> hiển thị' if i_prev is not None else 'Chưa có số cùng thứ tuần trước')
                        + f'</div>'
                        f'    </div>'
                        f'  </div>'
                        f'</div>'
                    )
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
                "Bản": lang + (" (tạm gác – chỉ ghi nhận)" if (lang == "EN" and TAM_GAC_EN) else ""),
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
            _cs_map_bc = tdu.danh_sach_chi_so(cfg)
            show_table(pd.DataFrame([{
                "Nhóm": x["ten"], "Thị trường": x["thi_truong"],
                "Chỉ số chính": _cs_map_bc.get(x.get("chi_so_chinh"), tdu.CHI_SO.get(x.get("chi_so_chinh"), "–")),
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
            GT = {"geoScore": "Điểm sẵn sàng GEO (/100)", "gscClicks": "Lượt nhấp Search Console", "aiVisits": "Phiên từ công cụ AI (GA4)"}
            gm = st.columns(max(len(d["geo"]), 1))
            for col, (kk, vv) in zip(gm, d["geo"].items()):
                col.metric(GT.get(kk, kk), vv)

# ============================================================== Cài đặt
else:
    from seo import cai_dat as cd

    _cur_cd_proj = du_an.dang_chon() or {}
    _cd_ma = _cur_cd_proj.get("ma") or "root"
    _cd_ten = _cur_cd_proj.get("ten") or ACTIVE_HOST
    cd_ver_num = int(st.session_state.get("cd-ver", 0) or 0)
    cd_ver = f"{_cd_ma}-{cd_ver_num}"       # gắn mã dự án + số phiên bản → chuyển website là mọi tab cài đặt nạp đúng website đó

    tieu_de("Cài đặt", "Sửa cài đặt ngay tại đây – mỗi tab một nút **Lưu** (chỉ áp dụng riêng cho website đang mở). "
                       "Trước mỗi lần lưu, công cụ tự **sao lưu** file cài đặt (xem / khôi phục ở tab *Sao lưu*) và chỉ ghi "
                       f"đúng mục đã đổi, giữ nguyên ghi chú trong file.\n\nFile cài đặt của dự án đang mở: `{CONFIG_PATH}` "
                       "– vẫn mở bằng Notepad được (tab *Sao lưu*).",
            tom_tat=f"Đang chỉnh cài đặt riêng của: {_cd_ten} ({ACTIVE_HOST}) · mỗi tab một nút Lưu · tự sao lưu trước khi ghi")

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
        if ten == "lich-luu-tru":
            from seo import bao_cao as _bc_cd
            _bc_cd.cap_nhat(log=None, cfg=load_config())
        st.cache_data.clear()
        st.session_state["cd-ver"] = cd_ver_num + 1
        st.session_state["cd-msg"] = f"Đã lưu {len(doi)} mục ({ten}) cho {_cd_ten} · bản cũ sao lưu: {bk.name}"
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
                   "Thông báo Email / Telegram", "Kết nối Google", "Sao lưu"], "cd-tab", "cd_tab")
    cwv_cfg = cfg.get("cwv") or {}

    if tab == "Dự án & Website":
        huong_dan("Quản lý toàn bộ các **Dự án / Website** đang theo dõi trên công cụ này:\n\n"
                  "- **Thêm mới**: Bấm nút **➕ Thêm Website mới** ở góc phải trên.\n"
                  "- **Chuyển đổi nhanh**: Bấm **Mở dự án** ngay trên thẻ của website muốn làm việc (hoặc chọn ở góc trên thanh bên trái).\n"
                  "- **Sửa / Gỡ bỏ**: Mỗi website đều có nút **Sửa thông tin** và **Gỡ dự án** trực tiếp ngay trên thẻ dự án, thao tác độc lập cho từng website.\n"
                  "- Mỗi dự án lưu riêng kho dữ liệu (`seo.db`), file cấu hình (`cau-hinh.yaml`), bộ từ khoá, nhóm URL và báo cáo Excel.")
        all_projs = du_an.danh_sach()
        cur_p = du_an.dang_chon() or {}
        cur_ma_open = cur_p.get("ma")

        hd_c1, hd_c2 = st.columns([3.2, 1.3], vertical_alignment="center")
        hd_c1.markdown(f"#### Danh sách Website đang quản lý ({len(all_projs)} dự án)")
        if hd_c2.button("➕ Thêm Website mới", type="primary", width="stretch", key="cd-da-add-top"):
            them_du_an_dialog()

        if not all_projs:
            st.info("Chưa có dự án website nào được thiết lập. Bấm **➕ Thêm Website mới** ở trên để bắt đầu.")
        else:
            for p_item in all_projs:
                p_ma = p_item["ma"]
                is_active = (p_ma == cur_ma_open)
                tk_p = du_an.thong_ke_nhanh(p_ma)
                p_cfg_i = cfg if is_active else (du_an.doc_cau_hinh_du_an(p_ma) or {})
                g_pi = p_cfg_i.get("google") or {}
                gsc_val = g_pi.get("gsc_site_url") or p_item.get("gsc_site_url") or "–"
                ga4_raw_p = str(g_pi.get("ga4_property_id") or p_item.get("ga4_property_id") or "").strip()
                if not ga4_raw_p and p_item.get("dung_goc"):
                    from seo.config import load_env as _load_env_cd
                    _env_ga4 = str(_load_env_cd().get("GA4_PROPERTY_ID") or "").replace("properties/", "").strip()
                    ga4_val = f"{_env_ga4} (.env)" if _env_ga4 else "Chưa điền"
                else:
                    ga4_val = ga4_raw_p or "Chưa điền"
                sk_val = g_pi.get("su_kien_chinh_ga4") or g_pi.get("su_kien_chinh") or p_item.get("su_kien_chinh_ga4") or "cta_click"
                loc_val = ((p_cfg_i.get("sites") or {}).get("local") or {}).get("base") or p_item.get("local_base") or ""
                tgen_val = tam_gac_en(p_cfg_i) if p_cfg_i else bool(p_item.get("tam_gac_en", bool(p_item.get("dung_goc"))))
                lich_lbl_p = tu_dong.nhan_lich_ngan(p_cfg_i) if p_cfg_i else tu_dong.CHE_DO_LICH_NGAN.get(p_item.get("che_do_lich", "mac_dinh"), "🟢 Tự động hằng ngày")
                scan_summary = (
                    f"{tk_p['so_ban_quet']} bản quét · lần cuối {ngay_than_thien(tk_p['lan_quet_cuoi'])} ({tk_p['so_url']} URL) · {tk_p['db_mb']:.1f} MB"
                    if tk_p["so_ban_quet"] else "Chưa quét lần nào"
                )
                card_key = f"card-proj-active-{p_ma}" if is_active else f"card-proj-item-{p_ma}"
                with st.container(border=True, key=card_key):
                    r_info, r_actions = st.columns([3.3, 1.9], vertical_alignment="center")
                    badge_html = (
                        '<span class="hdr-proj-badge is-active">🟢 Đang làm việc</span>'
                        if is_active else '<span class="hdr-proj-badge">⚪ Sẵn sàng</span>'
                    )
                    r_info.html(
                        f'<div class="hdr-proj-head">'
                        f'<span class="hdr-proj-title">{html_escape(p_item.get("ten") or p_ma)}</span>'
                        f'{badge_html}'
                        f'<a class="hdr-proj-domain" href="{html_escape(p_item.get("base") or "#")}" target="_blank" rel="noopener">'
                        f'{html_escape(p_item.get("base") or "–")} ↗</a>'
                        f'</div>'
                        f'<div class="hdr-proj-meta">'
                        f'<span><b>Lịch:</b> {html_escape(lich_lbl_p)}</span>'
                        f'<span><b>GSC:</b> {html_escape(gsc_val)}</span>'
                        f'<span><b>GA4:</b> {html_escape(ga4_val)}</span>'
                        f'<span><b>Sự kiện:</b> {html_escape(sk_val)}</span>'
                        + ('<span><b>EN:</b> Đang tạm gác</span>' if tgen_val else '')
                        + (f'<span><b>Local:</b> {html_escape(loc_val)}</span>' if loc_val else '')
                        + f'<span><b>Dữ liệu:</b> {html_escape(scan_summary)}</span>'
                        f'</div>'
                    )
                    with r_actions:
                        ac1, ac2, ac3 = st.columns([1.25, 1.15, 0.95])
                        if is_active:
                            ac1.button("Đang mở", disabled=True, width="stretch", key=f"cd-p-open-{p_ma}")
                        else:
                            if ac1.button("Mở dự án", type="primary", width="stretch", key=f"cd-p-open-{p_ma}"):
                                dat_chuyen_du_an(p_ma, msg=f"Đã chuyển sang dự án \"{p_item.get('ten') or p_ma}\".")
                                st.rerun()
                        if ac2.button("Sửa", width="stretch", key=f"cd-p-edit-{p_ma}", help="Chỉnh sửa tên, URL, Search Console, GA4, từ khoá thương hiệu"):
                            sua_du_an_dialog(p_ma)
                        if ac3.button("Gỡ", width="stretch", key=f"cd-p-del-{p_ma}", help="Gỡ website này khỏi danh sách quản lý"):
                            xoa_du_an_dialog(p_ma)

                    if is_active:
                        _valid_env = [k for k, v in cfg["sites"].items() if (v.get("base") or "").strip()] or ["live"]
                        if len(_valid_env) > 1:
                            if st.session_state.get("cd-da-env-radio") not in _valid_env:
                                st.session_state["cd-da-env-radio"] = st.session_state.get("site") if st.session_state.get("site") in _valid_env else "live"
                            sel_env = st.radio(
                                "Môi trường đang xem dữ liệu (mặc định luôn là Website chính – chỉ đổi khi cần kiểm tra bản Local)",
                                _valid_env,
                                format_func=lambda k: f"{cfg['sites'][k]['ten']} ({cfg['sites'][k].get('base')})",
                                horizontal=True, key="cd-da-env-radio",
                            )
                            if sel_env != st.session_state.get("site", "live"):
                                st.session_state["site"] = sel_env
                                st.rerun()

            with st.expander(f"Chỉnh sửa nhanh Website đang mở ({cur_p.get('ten') or ACTIVE_HOST})", expanded=(len(all_projs) == 1)):
                g_cfg = cfg.get("google") or {}
                _da_sfx = cd_ver
                d1, d2 = st.columns(2)
                e_ten = d1.text_input("Tên dự án / Thương hiệu", value=cur_p.get("ten") or ACTIVE_HOST, key=f"cd-da-ten-{_da_sfx}")
                e_base = d2.text_input("URL trang chủ (Domain chính)", value=site_base(cfg, "live"), key=f"cd-da-base-{_da_sfx}")
                d3, d4 = st.columns(2)
                e_gsc = d3.text_input("Thuộc tính Search Console (GSC_SITE_URL)",
                                      value=g_cfg.get("gsc_site_url") or cur_p.get("gsc_site_url") or f"{ACTIVE_BASE}/",
                                      help="Kiểu Tiền tố URL: https://ten-mien.com/ · Kiểu Miền: sc-domain:ten-mien.com", key=f"cd-da-gsc-{_da_sfx}")
                e_ga4 = d4.text_input("Mã thuộc tính GA4 (GA4_PROPERTY_ID)",
                                      value=str(g_cfg.get("ga4_property_id") or cur_p.get("ga4_property_id") or ""),
                                      help="Dãy số trong GA4 › Quản trị › Chi tiết thuộc tính", key=f"cd-da-ga4-{_da_sfx}")
                d5, d6 = st.columns(2)
                e_sk = d5.text_input("Sự kiện chuyển đổi chính GA4 (nhiều sự kiện cách nhau dấu phẩy)",
                                     value=g_cfg.get("su_kien_chinh_ga4") or g_cfg.get("su_kien_chinh") or cur_p.get("su_kien_chinh_ga4") or "cta_click",
                                     placeholder="VD: cta_click, sign_up, purchase",
                                     key=f"cd-da-sk-{_da_sfx}")
                e_brand = d6.text_input("Từ khoá thương hiệu (Regex)",
                                        value=g_cfg.get("tu_khoa_thuong_hieu") or cur_p.get("tu_khoa_thuong_hieu") or "",
                                        placeholder="VD: tencongty|ten\\s*cong\\s*ty",
                                        key=f"cd-da-brand-{_da_sfx}")
                _cur_local_base = ((cfg.get("sites") or {}).get("local") or {}).get("base") or ""
                _cur_nn_open = str(cfg.get("ngon_ngu_site") or cur_p.get("ngon_ngu_site") or "tu_dong").strip().lower()
                if _cur_nn_open not in CHE_DO_NGON_NGU_TEN:
                    _cur_nn_open = "tu_dong"
                d7, d8 = st.columns([1.4, 1.8])
                e_nn_open = d7.selectbox(
                    "Ngôn ngữ website",
                    list(CHE_DO_NGON_NGU_TEN),
                    index=list(CHE_DO_NGON_NGU_TEN).index(_cur_nn_open),
                    format_func=CHE_DO_NGON_NGU_TEN.get,
                    key=f"cd-da-nn-{_da_sfx}",
                )
                e_local = d8.text_input("URL bản thử nghiệm (Local / Staging – để trống nếu không dùng)",
                                        value=_cur_local_base, key=f"cd-da-local-{_da_sfx}")
                _cur_cd_lich_open = tu_dong.get_lich_config(cfg)["che_do"]
                e_cd_lich_open = st.selectbox(
                    "Lịch quét & Báo cáo định kỳ tự động (tuỳ chỉnh chi tiết từng việc tại tab 'Lịch & lưu trữ')",
                    list(tu_dong.CHE_DO_LICH),
                    index=list(tu_dong.CHE_DO_LICH).index(_cur_cd_lich_open) if _cur_cd_lich_open in tu_dong.CHE_DO_LICH else 0,
                    format_func=tu_dong.CHE_DO_LICH.get,
                    key=f"cd-da-lich-{_da_sfx}",
                )
                _cur_tgen_open = tam_gac_en(cfg)
                e_tgen_open = st.toggle(
                    "Tạm gác bản tiếng Anh (/en/) khỏi \"Việc cần làm\" (tắt nút này khi bắt đầu triển khai SEO bản EN)",
                    value=_cur_tgen_open,
                    disabled=(e_nn_open in ("vi", "en")),
                    key=f"cd-da-tgen-{_da_sfx}",
                    help="Khi BẬT: công cụ vẫn theo dõi đầy đủ số liệu Search Console, GA4 & quét kỹ thuật của /en/, nhưng KHÔNG đưa cảnh báo Google / Suy giảm / GEO của /en/ vào Việc cần làm & Báo cáo. Khi bạn bắt đầu làm bản EN, chỉ cần TẮT nút này rồi bấm Lưu.",
                )
                if st.button("Lưu thông tin Website đang mở", type="primary", key=f"cd-da-save-{_da_sfx}"):
                    old_sk = g_cfg.get("su_kien_chinh_ga4") or g_cfg.get("su_kien_chinh") or cur_p.get("su_kien_chinh_ga4") or "cta_click"
                    eff_tgen_open = False if e_nn_open in ("vi", "en") else bool(e_tgen_open)
                    proj_saved = None
                    if cur_p.get("ma"):
                        proj_saved, err = du_an.cap_nhat(
                            cur_p["ma"], ten=e_ten, base=e_base, local_base=e_local,
                            gsc_site_url=e_gsc, ga4_property_id=e_ga4,
                            su_kien_chinh_ga4=e_sk, tu_khoa_thuong_hieu=e_brand, ngon_ngu_site=e_nn_open,
                            tam_gac_en=eff_tgen_open, che_do_lich=e_cd_lich_open,
                        )
                    else:
                        proj_saved, err = du_an.tao_moi(
                            ten=e_ten, base=e_base, local_base=e_local,
                            gsc_site_url=e_gsc, ga4_property_id=e_ga4,
                            su_kien_chinh_ga4=e_sk, tu_khoa_thuong_hieu=e_brand, ngon_ngu_site=e_nn_open,
                            tam_gac_en=eff_tgen_open, che_do_lich=e_cd_lich_open,
                        )
                    if err:
                        st.error(err)
                    else:
                        st.cache_data.clear()
                        msg_ok = "Đã cập nhật thông tin dự án Website."
                        if (e_sk or "").strip() != (old_sk or "").strip():
                            try:
                                with st.spinner("Đang tự động cập nhật dữ liệu sự kiện GA4 mới từ Google…"):
                                    google_sync(load_config())
                                msg_ok = f"Đã cập nhật thông tin dự án và tự động đồng bộ sự kiện GA4 ({e_sk})."
                            except GoogleError as ge:
                                msg_ok = f"Đã lưu cấu hình sự kiện ({e_sk}) – chưa đồng bộ ngay được: {ge}"
                        st.session_state["cd-ver"] = cd_ver_num + 1
                        if not cur_p.get("ma") and proj_saved:
                            dat_chuyen_du_an(proj_saved["ma"], msg=msg_ok)
                        else:
                            st.session_state["cd-msg"] = msg_ok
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
        huong_dan(f"Dán đường dẫn (`/bang-gia/`) hoặc URL đầy đủ của `{ACTIVE_HOST}` – công cụ tự đổi thành đường dẫn, bỏ dòng "
                  "trùng. **Thêm**: gõ vào dòng trống cuối bảng. **Xoá**: tick ô đầu dòng rồi bấm phím Delete (hoặc biểu "
                  "tượng thùng rác trên bảng).\n\n- **Trang chính**: dùng cho *Kiểm tra nhanh* sau upload và cảnh báo mạnh "
                  "hơn khi trang chính có vấn đề.\n- **Đo tốc độ hằng tuần**: lịch tự động đo các trang này mỗi tuần "
                  "(toàn bộ trang được đo hằng tháng).\n- **Cố ý noindex**: không báo lỗi noindex; nếu trang bỗng được "
                  "index / lọt vào sitemap thì báo lỗi.\n- **Chuyển hướng 301 bắt buộc**: URL cũ phải 301 đúng đích.\n"
                  "- **Cặp VI ↔ EN**: chỉ cần cho trang không có hreflang.\n"
                  "- **Phân loại trang riêng (tuỳ chọn)**: Công cụ đã tự động phân loại bằng cả đường dẫn URL, Schema JSON-LD "
                  "và Sitemap con (hỗ trợ cả web URL phẳng `/%postname%/`). Bạn chỉ cần thêm quy tắc ở bảng này nếu muốn ép "
                  "một nhánh đường dẫn đặc thù (vd. `/du-an/` → `Sản phẩm / Dịch vụ`) về đúng nhóm mong muốn.")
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
            st.markdown("**Quy tắc phân loại trang riêng (tuỳ chọn cho cấu trúc URL đặc thù)**")
            pl_ed = st.data_editor(
                pd.DataFrame([{"Đường dẫn / Mẫu URL": r.get("mau"), "Loại trang": r.get("loai")}
                              for r in (cfg.get("phan_loai_trang") or []) if isinstance(r, dict)],
                             columns=["Đường dẫn / Mẫu URL", "Loại trang"], dtype="object"),
                num_rows="dynamic", hide_index=True, width="stretch", key=f"cd-pl-{cd_ver}",
                column_config={
                    "Đường dẫn / Mẫu URL": st.column_config.TextColumn(
                        help="Nhập đầu đường dẫn (vd: /du-an/ hoặc /linh-vuc/) hoặc biểu thức Regex (vd: ^/khoa-hoc-)",
                    ),
                    "Loại trang": st.column_config.SelectboxColumn(options=LOAI, required=True),
                },
            )
        if st.button("Lưu trang theo dõi", type="primary", key="cd-save-1"):
            errs = []
            tc2, e = cd.kiem_danh_sach_path(tc, "Trang chính"); errs += e
            ni2, e = cd.kiem_danh_sach_path(ni, "Trang cố ý noindex"); errs += e
            ct2, e = cd.kiem_danh_sach_path(ct, "Trang đo tốc độ"); errs += e
            ch2, e = cd.chuyen_huong_tu_bang([{"tu": r["URL cũ"], "den": r["Phải về"]} for r in ch_ed.to_dict("records")]); errs += e
            cp2, e = cd.cap_vi_en_tu_bang([{"vi": r["Trang VI"], "en": r["Trang EN"]} for r in cp_ed.to_dict("records")]); errs += e
            pl2, e = cd.phan_loai_tu_bang([{"mau": r["Đường dẫn / Mẫu URL"], "loai": r["Loại trang"]} for r in pl_ed.to_dict("records")]); errs += e
            thay_doi_t1 = {
                ("trang_chinh",): (cfg["trang_chinh"], tc2),
                ("trang_co_y_noindex",): (cfg["trang_co_y_noindex"], ni2),
                ("cwv", "trang"): (cwv_cfg.get("trang") or [], ct2),
                ("chuyen_huong_bat_buoc",): (cfg["chuyen_huong_bat_buoc"], ch2),
                ("cap_vi_en",): (cfg.get("cap_vi_en") or {}, dict(cp2)),
            }
            if pl2 or cfg.get("phan_loai_trang"):
                thay_doi_t1[("phan_loai_trang",)] = (cfg.get("phan_loai_trang") or [], pl2)
            cd_luu(thay_doi_t1, errs, "trang-theo-doi")

    elif tab == "Quy tắc nội dung":
        huong_dan("Mỗi lần quét, công cụ tìm các cụm từ này trên mọi trang và báo thành vấn đề nhóm **Quy tắc riêng** – "
                  "dùng cho những thứ phải canh mãi (tên sản phẩm cũ, giá cũ, câu chữ đã bỏ).\n\n"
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
                         "chi_url": r.get("Chỉ URL"), "tru_url": r.get("Trừ URL"),
                         "muc_do": mrev.get(r.get("Mức độ"), "canh_bao")} for r in qt_ed.to_dict("records")]
            rules, errs = cd.quy_tac_tu_bang(new_rows)
            cd_luu({("quy_tac_noi_dung",): (cfg["quy_tac_noi_dung"], rules)}, errs, "quy-tac")

    elif tab == "Ngưỡng & Google":
        huong_dan("**Ngưỡng** quyết định khi nào công cụ ghi nhận / cảnh báo. Title dài chỉ được **ghi nhận**, công cụ không "
                  "bao giờ đề xuất đổi title.\n\n**Mẫu từ khoá thương hiệu** (regex): từ khoá khớp mẫu không tính vào "
                  "\"tranh từ khoá\" và \"CTR thấp\", và tách riêng ở tab Chuyên sâu (ví dụ: `tencongty|ten\\s*cong\\s*ty`).")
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
        tgen_ng = st.toggle(
            "Tạm gác bản tiếng Anh (/en/) khỏi \"Việc cần làm\" (chỉ áp dụng khi website song ngữ VI + EN)",
            value=tam_gac_en(cfg),
            disabled=(not DA_NGON_NGU),
            key=f"cd-g-tgen-{cd_ver}",
            help="Khi BẬT: vẫn thu thập đầy đủ số liệu Search Console, GA4 & quét lỗi cho /en/, nhưng tạm ẩn cảnh báo Google / Suy giảm / GEO của /en/ khỏi Việc cần làm & Báo cáo. Khi bắt đầu triển khai SEO bản EN, bạn chỉ cần TẮT công tắc này.",
        )
        st.markdown("**Tên thương hiệu trong schema**")
        s1, s2 = st.columns(2)
        org = s1.text_input("Organization", sc.get("Organization", ""), key=f"cd-s-org-{cd_ver}")
        app_ = s2.text_input("SoftwareApplication", sc.get("SoftwareApplication", ""), key=f"cd-s-app-{cd_ver}")
        st.markdown("**Gemini AI – Chấm tinh Search Intent (tuỳ chọn, dùng chung cho mọi dự án)**")
        from seo import search_intent as _si_cd
        from seo.config import save_env_vars as _save_env_cd
        _cur_gkey = _si_cd.lay_gemini_key()
        _cur_gmod = _si_cd.lay_gemini_model(cfg)
        gm1, gm2, gm3 = st.columns([2.2, 1.8, 1.2], vertical_alignment="bottom")
        gkey_in = gm1.text_input(
            "GEMINI_API_KEY (lưu vào .env · " + ("🟢 đã cấu hình" if _cur_gkey else "⚪ chưa có") + ")",
            value="",
            type="password",
            placeholder="Dán key mới từ Google AI Studio (để trống = giữ nguyên key cũ)",
            key=f"cd-g-gemkey-{cd_ver}",
        )
        gmod_in = gm2.text_input(
            "Model Gemini (mặc định: gemini-3.5-flash-lite)",
            value=_cur_gmod,
            key=f"cd-g-gemmod-{cd_ver}",
            help="Hỗ trợ Free Tier: gemini-3.5-flash-lite, gemini-2.5-flash-lite, gemini-2.5-flash.",
        )
        if gm3.button("Kiểm tra Gemini", key=f"cd-g-gemtest-{cd_ver}"):
            _res_gt = _si_cd.kiem_tra_gemini(api_key=gkey_in.strip() or _cur_gkey, model=gmod_in.strip() or _cur_gmod, cfg=cfg)
            if _res_gt["ok"]:
                st.success(f"Kết nối Gemini thành công (model `{_res_gt['model']}`)."
                           + (" (tự chuyển sang model khả dụng)" if _res_gt.get("fallback") else ""))
            else:
                st.error(_res_gt["loi"])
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
                       ("google", "gemini_model"): (gg.get("gemini_model"), gmod_in.strip() or _si_cd.DEFAULT_GEMINI_MODEL),
                       ("schema", "ten_mong_doi", "Organization"): (sc.get("Organization"), org.strip()),
                       ("schema", "ten_mong_doi", "SoftwareApplication"): (sc.get("SoftwareApplication"), app_.strip())})
            if not errs and gkey_in.strip():
                _save_env_cd({"GEMINI_API_KEY": gkey_in.strip()})
                st.toast("Đã lưu GEMINI_API_KEY vào file .env.")
            if DA_NGON_NGU:
                ch[("tam_gac_en",)] = (tam_gac_en(cfg), bool(tgen_ng))
                if not errs and tam_gac_en(cfg) != bool(tgen_ng):
                    _reg_ng = du_an._read_registry()
                    if _reg_ng.get("danh_sach") and (cur_p_ng := du_an.dang_chon()):
                        for _it in _reg_ng["danh_sach"]:
                            if _it.get("ma") == cur_p_ng["ma"]:
                                _it["tam_gac_en"] = bool(tgen_ng)
                        du_an._write_registry(_reg_ng)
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
        huong_dan(
            f"Tách rõ **Giờ chạy chung trên máy tính (Windows Task Scheduler)** và **Lịch quét & Báo cáo định kỳ riêng của từng Website**:\n\n"
            f"- **Giờ chạy trên Windows (mặc định {gio_cu})**: Mỗi sáng đúng giờ này, Windows gọi công cụ kiểm tra qua danh sách các dự án. "
            "Nếu máy đang tắt lúc đó, Windows sẽ **tự chạy bù ngay khi bật máy**.\n"
            "- **Chế độ chạy riêng cho từng Dự án Website**:\n"
            "  1. **Đầy đủ hằng ngày**: Quét toàn site, đồng bộ GSC/GA4 mỗi sáng; đầu tuần phân tích GSC 28 ngày, kiểm tra Index, đo CWV; tự động tạo Báo cáo Ngày / Tuần (chốt Thứ Tư) / Tháng (ngày 3).\n"
            "  2. **Tuỳ chỉnh chi tiết**: Dành cho dự án duy trì nhẹ / vệ tinh — tự chọn tần suất quét (hằng ngày / hằng tuần theo thứ / các thứ chỉ định / hằng tháng / tắt quét), chọn kiểu quét (đầy đủ / nhanh cấu trúc bỏ ảnh & link ngoài / trang chính), bật/tắt từng việc và chọn thứ/ngày tạo báo cáo.\n"
            "  3. **Thủ công 100%**: Dành cho dự án chỉ cần Audit ban đầu — hoàn toàn không tự quét hay sinh báo cáo vào buổi sáng, chỉ chạy khi bạn chủ động bấm tay.\n\n"
            "- **Lưu trữ bản quét**: Trong N ngày gần nhất giữ mọi bản; cũ hơn giữ 1 bản mỗi tuần (hoặc mỗi tháng). Luôn giữ bản có ghi chú, bản gắn với báo cáo tuần/tháng và 2 bản mới nhất."
        )

        with st.container(border=True, key="card-cd-win-task"):
            st.markdown("#### 1. Giờ chạy tự động chung trên máy tính (Windows Task Scheduler)")
            if info:
                st.success(f"Đã cài lịch Windows · trạng thái **{info.get('trang_thai')}** · lần chạy trước: **{fmt_time(info.get('lan_truoc')) or '–'}** · "
                           f"lần tiếp theo: **{fmt_time(info.get('lan_sau')) or '–'}**")
            else:
                st.info("Chưa cài lịch tự động trên Windows (bấm nút **Cài lịch tự động** bên dưới để công cụ tự động kiểm tra các dự án mỗi sáng).")
            from datetime import time as dtime
            l0, l1, l2, l3 = st.columns([1.1, 1.2, 1.1, 1.1], vertical_alignment="bottom")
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
            if info and l2.button("Gỡ lịch Windows", width="stretch"):
                out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1, "go"],
                                     capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                task_info.clear()
                st.info(out.stdout.strip())
            if l3.button("Mở nhật ký chạy", width="stretch"):
                d = tu_dong.DATA_DIR / "nhat-ky"
                d.mkdir(parents=True, exist_ok=True)
                os.startfile(d)

        lich_cfg = tu_dong.get_lich_config(cfg)
        raw_lich_old = cfg.get("lich_tu_dong") or {}
        with st.container(border=True, key="card-cd-lich-proj"):
            st.markdown(f"#### 2. Lịch quét & Báo cáo định kỳ riêng của: {_cd_ten} (`{ACTIVE_HOST}`)")
            che_do_keys = list(tu_dong.CHE_DO_LICH)
            cur_cd_idx = che_do_keys.index(lich_cfg["che_do"]) if lich_cfg["che_do"] in che_do_keys else 0
            sel_che_do = st.radio(
                "Chế độ vận hành tự động của dự án này",
                che_do_keys,
                index=cur_cd_idx,
                format_func=tu_dong.CHE_DO_LICH.get,
                key=f"cd-lich-chedo-{cd_ver}",
            )

            new_lich_dict = dict(lich_cfg)
            new_lich_dict["che_do"] = sel_che_do

            if sel_che_do == "tat":
                st.info(
                    f"Dự án **{_cd_ten}** sẽ ở chế độ **Thủ công 100%**: Khi lịch Windows chạy mỗi sáng, công cụ sẽ bỏ qua dự án này "
                    "(không tự quét trang, không tự tạo báo cáo định kỳ). Bạn vẫn có thể bấm quét website, đồng bộ Google và xuất báo cáo bất kỳ lúc nào."
                )
            elif sel_che_do == "mac_dinh":
                st.caption(
                    "**Lịch mặc định đang áp dụng:** Quét toàn site + Đồng bộ Search Console & GA4 + Kiểm tra URL mới mỗi sáng · "
                    "Đầu tuần thêm Phân tích GSC 28 ngày, Kiểm tra Index toàn site & Đo tốc độ trang chính · "
                    "Tự động tạo Báo cáo Ngày, Báo cáo Tuần (chốt sáng Thứ Tư khi đủ số GSC), Báo cáo Tháng & Kiểm toán GEO (từ ngày 3 hằng tháng)."
                )
                new_lich_dict["tao_bu_bao_cao_ngay"] = st.toggle(
                    "Tự động tạo bù Báo cáo Ngày cho những ngày tắt máy (tổng hợp đủ số liệu GA4 & Search Console của ngày đó)",
                    value=bool(lich_cfg.get("tao_bu_bao_cao_ngay", True)),
                    key=f"cd-lich-taobungay-md-{cd_ver}",
                    help="Khi BẬT: nếu có ngày máy tắt không quét website (vd. Chủ nhật), lần mở máy tiếp theo công cụ tự động tạo bù Báo cáo Ngày cho ngày đó. Khi TẮT: chỉ tạo Báo cáo Ngày cho những ngày có chạy quét website.",
                )
            else:
                st.markdown("**A. Tần suất & Phạm vi Quét Website tự động**")
                q_c1, q_c2, q_c3 = st.columns([1.6, 1.8, 2.0])
                ts_keys = list(tu_dong.TAN_SUAT_QUET)
                cur_ts = lich_cfg["tan_suat_quet"] if lich_cfg["tan_suat_quet"] in ts_keys else "hang_ngay"
                sel_ts = q_c1.selectbox(
                    "Tần suất quét website",
                    ts_keys,
                    index=ts_keys.index(cur_ts),
                    format_func=tu_dong.TAN_SUAT_QUET.get,
                    key=f"cd-lich-ts-{cd_ver}",
                )
                new_lich_dict["tan_suat_quet"] = sel_ts

                if sel_ts == "hang_tuan":
                    cur_w0 = lich_cfg["thu_quet"][0] if lich_cfg["thu_quet"] else 0
                    sel_w0 = q_c2.selectbox(
                        "Thứ quét trong tuần",
                        list(tu_dong.THU_TRONG_TUAN),
                        index=list(tu_dong.THU_TRONG_TUAN).index(cur_w0) if cur_w0 in tu_dong.THU_TRONG_TUAN else 0,
                        format_func=tu_dong.THU_TRONG_TUAN.get,
                        key=f"cd-lich-thu1-{cd_ver}",
                    )
                    new_lich_dict["thu_quet"] = [int(sel_w0)]
                elif sel_ts == "cac_thu":
                    sel_w_multi = q_c2.multiselect(
                        "Chọn các thứ quét trong tuần",
                        list(tu_dong.THU_TRONG_TUAN),
                        default=[x for x in lich_cfg["thu_quet"] if x in tu_dong.THU_TRONG_TUAN] or [0],
                        format_func=tu_dong.THU_TRONG_TUAN.get,
                        key=f"cd-lich-thun-{cd_ver}",
                    )
                    new_lich_dict["thu_quet"] = sorted(int(x) for x in (sel_w_multi or [0]))
                elif sel_ts == "hang_thang":
                    sel_dom_q = q_c2.number_input(
                        "Ngày quét trong tháng (1–28)",
                        min_value=1, max_value=28, value=int(lich_cfg["ngay_quet_thang"]),
                        key=f"cd-lich-ngayq-{cd_ver}",
                    )
                    new_lich_dict["ngay_quet_thang"] = int(sel_dom_q)
                else:
                    q_c2.caption("Quét đều đặn mỗi sáng." if sel_ts == "hang_ngay" else "Đã tắt tự động quét HTML (vẫn có thể đồng bộ GSC/GA4 bên dưới).")

                pv_keys = list(tu_dong.PHAM_VI_QUET_TU_DONG)
                cur_pv = lich_cfg["pham_vi_quet"] if lich_cfg["pham_vi_quet"] in pv_keys else "day_du"
                sel_pv = q_c3.selectbox(
                    "Phạm vi mỗi lần quét tự động",
                    pv_keys,
                    index=pv_keys.index(cur_pv),
                    format_func=tu_dong.PHAM_VI_QUET_TU_DONG.get,
                    disabled=(sel_ts == "tat"),
                    key=f"cd-lich-pv-{cd_ver}",
                )
                new_lich_dict["pham_vi_quet"] = sel_pv

                st.markdown("**B. Các hạng mục Đồng bộ Google, Kiểm tra Index & Đo tốc độ (CWV)**")
                hm1, hm2, hm3 = st.columns(3)
                new_lich_dict["dong_bo_google"] = hm1.toggle(
                    "Đồng bộ Search Console + GA4 hằng ngày",
                    value=bool(lich_cfg["dong_bo_google"]),
                    key=f"cd-lich-dbgg-{cd_ver}",
                )
                new_lich_dict["kiem_index_url_moi"] = hm1.toggle(
                    "Kiểm tra Index URL mới trong Sitemap",
                    value=bool(lich_cfg["kiem_index_url_moi"]),
                    key=f"cd-lich-urlmoi-{cd_ver}",
                )
                new_lich_dict["phan_tich_google_tuan"] = hm2.toggle(
                    "Phân tích GSC + GA4 (28 ngày) & xuất Excel mỗi tuần",
                    value=bool(lich_cfg["phan_tich_google_tuan"]),
                    key=f"cd-lich-ggtuan-{cd_ver}",
                )
                new_lich_dict["kiem_index_tuan"] = hm2.toggle(
                    "Kiểm tra Index toàn bộ URL mỗi tuần",
                    value=bool(lich_cfg["kiem_index_tuan"]),
                    key=f"cd-lich-idxtuan-{cd_ver}",
                )
                new_lich_dict["do_cwv_tuan"] = hm3.toggle(
                    "Đo tốc độ (CWV) trang chính mỗi tuần (+ trang mới)",
                    value=bool(lich_cfg["do_cwv_tuan"]),
                    key=f"cd-lich-cwvtuan-{cd_ver}",
                )
                new_lich_dict["do_cwv_thang"] = hm3.toggle(
                    "Đo tốc độ (CWV) toàn bộ trang mỗi tháng",
                    value=bool(lich_cfg["do_cwv_thang"]),
                    key=f"cd-lich-cwvthang-{cd_ver}",
                )

                st.markdown("**C. Tạo Báo cáo định kỳ & Gửi thông báo tự động**")
                bc1, bc2, bc3 = st.columns(3)
                with bc1:
                    new_lich_dict["bao_cao_ngay"] = st.toggle(
                        "Tự động tạo Báo cáo Ngày",
                        value=bool(lich_cfg["bao_cao_ngay"]),
                        key=f"cd-lich-bcngay-{cd_ver}",
                        help="Tạo báo cáo ngày sau mỗi ngày có bản quét toàn site (giữ 90 ngày).",
                    )
                    new_lich_dict["tao_bu_bao_cao_ngay"] = st.toggle(
                        "Tự động tạo bù Báo cáo Ngày cho ngày tắt máy",
                        value=bool(lich_cfg.get("tao_bu_bao_cao_ngay", True)),
                        disabled=not new_lich_dict["bao_cao_ngay"],
                        key=f"cd-lich-taobungay-tc-{cd_ver}",
                        help="Khi BẬT: tự động tạo bù Báo cáo Ngày cho những ngày tắt máy không quét website (lấy đủ số liệu GA4 & Search Console của ngày đó).",
                    )
                    new_lich_dict["gui_thong_bao"] = st.toggle(
                        "Gửi Email / Telegram sau khi chạy xong",
                        value=bool(lich_cfg["gui_thong_bao"]),
                        key=f"cd-lich-guitb-{cd_ver}",
                        help="Áp dụng khi đã bật Email hoặc Telegram ở tab 'Thông báo Email / Telegram'.",
                    )
                with bc2:
                    new_lich_dict["bao_cao_tuan"] = st.toggle(
                        "Tự động tạo & chốt Báo cáo Tuần",
                        value=bool(lich_cfg["bao_cao_tuan"]),
                        key=f"cd-lich-bctuan-{cd_ver}",
                    )
                    cur_thu_bct = int(lich_cfg.get("thu_bao_cao_tuan", 2))
                    new_lich_dict["thu_bao_cao_tuan"] = int(st.selectbox(
                        "Thứ tạo / chốt Báo cáo Tuần",
                        list(tu_dong.THU_TRONG_TUAN),
                        index=list(tu_dong.THU_TRONG_TUAN).index(cur_thu_bct) if cur_thu_bct in tu_dong.THU_TRONG_TUAN else 2,
                        format_func=lambda k: f"{tu_dong.THU_TRONG_TUAN[k]}" + (" (Khuyên dùng – đủ số GSC cả tuần)" if k == 2 else ""),
                        disabled=not new_lich_dict["bao_cao_tuan"],
                        key=f"cd-lich-thubct-{cd_ver}",
                    ))
                with bc3:
                    new_lich_dict["bao_cao_thang"] = st.toggle(
                        "Tự động tạo Báo cáo Tháng & GEO",
                        value=bool(lich_cfg["bao_cao_thang"]),
                        key=f"cd-lich-bcthang-{cd_ver}",
                    )
                    new_lich_dict["ngay_bao_cao_thang"] = int(st.number_input(
                        "Ngày tạo Báo cáo Tháng (1–28)",
                        min_value=1, max_value=28, value=int(lich_cfg.get("ngay_bao_cao_thang", 3)),
                        disabled=not new_lich_dict["bao_cao_thang"],
                        key=f"cd-lich-ngaybcth-{cd_ver}",
                        help="Mặc định ngày 3 hằng tháng (khi Search Console đã trả đủ số liệu tới ngày cuối cùng của tháng trước).",
                    ))

            preview_cfg = dict(cfg)
            preview_cfg["lich_tu_dong"] = new_lich_dict
            due_preview = [tu_dong.TEN.get(j, j) for j in tu_dong.due_jobs(cfg=preview_cfg)]
            st.caption(
                f"**Tóm tắt lịch của {_cd_ten}:** {tu_dong.mo_ta_lich(preview_cfg)}  \n"
                + ("**Việc đến hạn ở lần chạy tới:** " + ", ".join(due_preview) if due_preview else "**Việc đến hạn ở lần chạy tới:** Không có việc tự động (hoặc đã xong trong kỳ).")
            )

        with st.container(border=True, key="card-cd-luu-tru"):
            st.markdown("#### 3. Lưu trữ bản quét cũ & Tự động thu gọn dung lượng cơ sở dữ liệu")
            lt = cfg.get("luu_tru") or {}
            SAU = {"tuan": "Mỗi tuần giữ 1 bản", "thang": "Mỗi tháng giữ 1 bản", "tat_ca": "Không xoá bản nào"}
            r1, r2, r3 = st.columns([1.2, 1.5, 1.5])
            giu = r1.number_input("Giữ mọi bản trong (ngày)", 7, 365, int(lt.get("giu_moi_ban_ngay", 30)), key=f"cd-lt-n-{cd_ver}")
            sau = r2.selectbox("Cũ hơn thì", list(SAU), format_func=SAU.get,
                               index=list(SAU).index(lt.get("sau_do", "tuan")) if lt.get("sau_do") in SAU else 0,
                               key=f"cd-lt-s-{cd_ver}")
            giu_src = r3.number_input(
                "Giữ mã HTML & văn bản thô (ngày)",
                3, 180, int(lt.get("giu_ma_nguon_ngay", 10) or 10),
                key=f"cd-lt-src-{cd_ver}",
                help="Mã HTML & văn bản thô (page_sources) chiếm ~80% dung lượng DB. Giữ trong 10 ngày gần nhất (+ bản có ghi chú & 2 bản mới nhất) là dư dả cho Tìm mã nguồn & Cơ hội chèn link, trong khi lịch sử vấn đề / chỉ số / báo cáo vẫn giữ nguyên vĩnh viễn.",
            )
            pol_preview = {"giu_moi_ban_ngay": int(giu), "sau_do": sau, "giu_ma_nguon_ngay": int(giu_src)}
            n_xoa = len(store.prune_plan(pol_preview))
            db_st_cd = store.db_storage_stats(pol_preview)
            lt_c1, lt_c2 = st.columns([3.0, 1.4], vertical_alignment="center")
            lt_c1.caption(
                f"Dung lượng `seo.db` hiện tại: **{db_st_cd['total_mb']:.1f} MB** (mã nguồn thô: {db_st_cd['src_mb']:.1f} MB / {db_st_cd['src_runs']} bản) · "
                f"Lần dọn tới sẽ xoá **{n_xoa}** bản cũ, dọn HTML thô của **{db_st_cd['cleanable_src_runs']}** bản (> {int(giu_src)} ngày) "
                f"và giải phóng **~{db_st_cd['estimated_save_mb']:.1f} MB**."
            )
            if lt_c2.button(
                f"Thu gọn dung lượng DB ngay (~{db_st_cd['estimated_save_mb']:.1f} MB)",
                width="stretch",
                disabled=(n_xoa == 0 and db_st_cd["estimated_save_mb"] < 0.3),
                key=f"cd-btn-compact-db-{cd_ver}",
            ):
                res_cp_cd = store.compact_db(pol_preview, delete_old_runs=True, run_vacuum=True)
                cached_run.clear()
                run_counts.clear()
                st.toast(
                    f"Đã thu gọn DB: {res_cp_cd['before_mb']:.1f} MB → {res_cp_cd['after_mb']:.1f} MB "
                    f"(giảm {res_cp_cd['saved_mb']:.1f} MB)"
                )
                st.rerun()

        b_l1, b_l2 = st.columns([1.8, 1.6])
        if b_l1.button("Lưu lịch chạy & quy tắc lưu trữ", type="primary", width="stretch", key="cd-save-5"):
            if sel_che_do == "tat":
                lich_to_save = {"che_do": "tat"}
            elif sel_che_do == "mac_dinh":
                lich_to_save = {
                    "che_do": "mac_dinh",
                    "tao_bu_bao_cao_ngay": bool(new_lich_dict.get("tao_bu_bao_cao_ngay", True)),
                }
            else:
                lich_to_save = {
                    "che_do": "tuy_chinh",
                    "tan_suat_quet": new_lich_dict["tan_suat_quet"],
                    "thu_quet": list(new_lich_dict["thu_quet"]),
                    "ngay_quet_thang": int(new_lich_dict["ngay_quet_thang"]),
                    "pham_vi_quet": new_lich_dict["pham_vi_quet"],
                    "dong_bo_google": bool(new_lich_dict["dong_bo_google"]),
                    "kiem_index_url_moi": bool(new_lich_dict["kiem_index_url_moi"]),
                    "phan_tich_google_tuan": bool(new_lich_dict["phan_tich_google_tuan"]),
                    "kiem_index_tuan": bool(new_lich_dict["kiem_index_tuan"]),
                    "do_cwv_tuan": bool(new_lich_dict["do_cwv_tuan"]),
                    "do_cwv_thang": bool(new_lich_dict["do_cwv_thang"]),
                    "bao_cao_ngay": bool(new_lich_dict["bao_cao_ngay"]),
                    "tao_bu_bao_cao_ngay": bool(new_lich_dict.get("tao_bu_bao_cao_ngay", True)),
                    "bao_cao_tuan": bool(new_lich_dict["bao_cao_tuan"]),
                    "thu_bao_cao_tuan": int(new_lich_dict["thu_bao_cao_tuan"]),
                    "bao_cao_thang": bool(new_lich_dict["bao_cao_thang"]),
                    "ngay_bao_cao_thang": int(new_lich_dict["ngay_bao_cao_thang"]),
                    "gui_thong_bao": bool(new_lich_dict["gui_thong_bao"]),
                }
            ch_lt = {
                ("luu_tru", "giu_moi_ban_ngay"): (lt.get("giu_moi_ban_ngay"), int(giu)),
                ("luu_tru", "sau_do"): (lt.get("sau_do"), sau),
                ("luu_tru", "giu_ma_nguon_ngay"): (lt.get("giu_ma_nguon_ngay", 10), int(giu_src)),
                ("lich_tu_dong",): (raw_lich_old, lich_to_save),
            }
            if sel_che_do == "tuy_chinh":
                ch_lt[("cwv", "do_toan_bo_hang_thang")] = (cwv_cfg.get("do_toan_bo_hang_thang", True), bool(new_lich_dict["do_cwv_thang"]))
            _reg_l = du_an._read_registry()
            if _reg_l.get("danh_sach") and (cur_p_l := du_an.dang_chon()):
                for _it in _reg_l["danh_sach"]:
                    if _it.get("ma") == cur_p_l["ma"]:
                        _it["che_do_lich"] = sel_che_do
                du_an._write_registry(_reg_l)
            cd_luu(ch_lt, [], "lich-luu-tru")
        if b_l2.button("Mở thư mục báo cáo Excel", width="stretch"):
            REPORT_DIR.mkdir(parents=True, exist_ok=True)
            os.startfile(REPORT_DIR)

    elif tab == "Thông báo Email / Telegram":
        huong_dan(
            "**Tự động gửi thông báo kết quả quét & báo cáo SEO qua Email / Telegram** – hoàn toàn chủ động, an toàn bảo mật:\n\n"
            "1. **Về bảo mật (Security)**:\n"
            "   - Công cụ gửi trực tiếp từ máy tính của bạn tới máy chủ Gmail (`smtp.gmail.com:587`) qua kết nối mã hoá **TLS**, không đi qua bất kỳ bên thứ ba nào.\n"
            "   - Bạn dùng **Mật khẩu ứng dụng Google (App Password 16 ký tự)** thay vì mật khẩu Gmail chính.\n"
            "   - Mật khẩu ứng dụng và Token Telegram **chỉ lưu trong file `.env` trên máy bạn** (đã chặn tuyệt đối trong `.gitignore`, không bao giờ lọt vào `cau-hinh.yaml` hay GitHub).\n\n"
            "2. **Cách lấy Mật khẩu ứng dụng Gmail (1 phút)**:\n"
            "   - Mở [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords) (cần bật Xác minh 2 bước trên Gmail).\n"
            "   - Đặt tên ứng dụng `SEO Audit Tool` → bấm **Tạo** → copy 16 ký tự dán vào ô **Mật khẩu ứng dụng** bên dưới.\n\n"
            "3. **Hỗ trợ nhiều Email người nhận**:\n"
            "   - Thêm không giới hạn email nhận (của bạn, Sếp, đồng nghiệp), có nút **Đang nhận** để bật / tắt từng người nhận bất kỳ lúc nào."
        )
        tb_cfg = tb.get_config(cfg)
        with st.container(border=True, key="card-cd-email"):
            st.markdown("#### Cấu hình gửi thông báo & báo cáo qua Email")
            e1, e2, e3 = st.columns([1.4, 2.2, 1.8])
            bat_em = e1.toggle("Bật gửi thông báo qua Email", value=tb_cfg["bat_email"], key=f"cd-tb-bat-em-{cd_ver}")
            che_do_em = e2.selectbox(
                "Khi nào tự động gửi (sau khi lịch sáng chạy xong)",
                list(tb.CHE_DO_GUI),
                index=list(tb.CHE_DO_GUI).index(tb_cfg["che_do"]) if tb_cfg["che_do"] in tb.CHE_DO_GUI else 0,
                format_func=tb.CHE_DO_GUI.get,
                key=f"cd-tb-chedo-{cd_ver}",
            )
            ten_gui = e3.text_input("Tên hiển thị người gửi", value=tb_cfg["ten_nguoi_gui"], key=f"cd-tb-tengui-{cd_ver}")

            s1, s2, s3, s4 = st.columns([2.2, 2.2, 1.4, 1.0])
            em_gui = s1.text_input("Email dùng để gửi đi (Gmail)", value=tb_cfg["email_gui"],
                                   placeholder="ten-ban@gmail.com", key=f"cd-tb-emgui-{cd_ver}")
            pw_hint = "Đã lưu trong .env – để trống nếu giữ nguyên" if tb_cfg["co_mat_khau_email"] else "Nhập 16 ký tự App Password của Google"
            em_pass = s2.text_input("Mật khẩu ứng dụng Google (chỉ lưu vào .env)", type="password",
                                    placeholder=pw_hint, key=f"cd-tb-empass-{cd_ver}",
                                    help="Chỉ lưu riêng trong file .env trên máy, không ghi vào cau-hinh.yaml.")
            smtp_h = s3.text_input("Máy chủ SMTP", value=tb_cfg["smtp_host"], key=f"cd-tb-host-{cd_ver}")
            smtp_p = s4.number_input("Cổng", 1, 65535, int(tb_cfg["smtp_port"] or 587), key=f"cd-tb-port-{cd_ver}")

            st.markdown("**Danh sách Email người nhận** *(thêm nhiều email ở dòng cuối bảng · tích/bỏ tích cột **Đang nhận** để bật/tắt từng người)*")
            rec_rows = [{
                "Đang nhận": bool(r.get("bat", True)),
                "Email người nhận": r.get("email") or "",
                "Tên / Vai trò (tuỳ chọn)": r.get("ten") or "",
            } for r in tb_cfg["danh_sach_nhan"]]
            rec_ed = st.data_editor(
                pd.DataFrame(rec_rows, columns=["Đang nhận", "Email người nhận", "Tên / Vai trò (tuỳ chọn)"]),
                num_rows="dynamic", hide_index=True, width="stretch", key=f"cd-tb-rec-{cd_ver}",
                column_config={
                    "Đang nhận": st.column_config.CheckboxColumn("Đang nhận", default=True, width="small"),
                    "Email người nhận": st.column_config.TextColumn("Email người nhận", width="large", required=True,
                                                                    help="VD: sep@congty.com hoặc ban@gmail.com"),
                    "Tên / Vai trò (tuỳ chọn)": st.column_config.TextColumn("Tên / Vai trò (tuỳ chọn)", width="medium",
                                                                            help="VD: Sếp Tổng, Trưởng nhóm SEO..."),
                },
            )
            add_fast = st.text_input("Hoặc dán nhanh nhiều Email cách nhau dấu phẩy / chấm phẩy",
                                     placeholder="sep@congty.com, dongnghiep@congty.com", key=f"cd-tb-fast-{cd_ver}")

        with st.container(border=True, key="card-cd-tele"):
            st.markdown("#### Thông báo qua Telegram Bot (tuỳ chọn)")
            t1, t2, t3 = st.columns([1.4, 2.3, 1.8])
            bat_tg = t1.toggle("Bật gửi Telegram", value=tb_cfg["bat_telegram"], key=f"cd-tb-bat-tg-{cd_ver}")
            tg_hint = "Đã lưu trong .env – để trống nếu giữ nguyên" if tb_cfg["co_token_telegram"] else "Dán Bot Token từ @BotFather"
            tg_tok = t2.text_input("Telegram Bot Token (chỉ lưu vào .env)", type="password",
                                   placeholder=tg_hint, key=f"cd-tb-tgtok-{cd_ver}")
            tg_chat = t3.text_input("Telegram Chat ID", value=tb_cfg["telegram_chat_id"],
                                    placeholder="VD: -100123456789 hoặc 987654321", key=f"cd-tb-tgchat-{cd_ver}")

        def _collect_rec_items():
            def _s(v):
                return "" if (v is None or (isinstance(v, float) and pd.isna(v))) else str(v).strip()
            items = [{
                "bat": bool(r.get("Đang nhận", True)) if not pd.isna(r.get("Đang nhận", True)) else True,
                "email": _s(r.get("Email người nhận")),
                "ten": _s(r.get("Tên / Vai trò (tuỳ chọn)")),
            } for r in rec_ed.to_dict("records") if _s(r.get("Email người nhận"))]
            if add_fast.strip():
                for part in add_fast.replace(";", ",").split(","):
                    part = part.strip()
                    if part:
                        items.append({"email": part, "ten": "", "bat": True})
            return tb.parse_recipients(items)

        b_sv, b_test_em, b_test_tg = st.columns([1.8, 1.6, 1.6])
        if b_sv.button("Lưu cài đặt Thông báo", type="primary", width="stretch", key="cd-tb-save"):
            clean_recs, errs_r = _collect_rec_items()
            if bat_em and not em_gui.strip():
                errs_r.append("Vui lòng nhập Email dùng để gửi đi (Gmail).")
            if errs_r:
                for er in errs_r:
                    st.error(er)
            else:
                if em_pass.strip() or tg_tok.strip():
                    tb.luu_mat_khau_env(smtp_app_password=em_pass.strip() or None, telegram_bot_token=tg_tok.strip() or None)
                old_tb = cfg.get("thong_bao") or {}
                new_tb = {
                    "bat_email": bool(bat_em),
                    "che_do": che_do_em,
                    "smtp_host": smtp_h.strip() or "smtp.gmail.com",
                    "smtp_port": int(smtp_p or 587),
                    "email_gui": em_gui.strip(),
                    "ten_nguoi_gui": ten_gui.strip() or "Công cụ SEO",
                    "danh_sach_nhan": clean_recs,
                    "bat_telegram": bool(bat_tg),
                    "telegram_chat_id": tg_chat.strip(),
                }
                if cd._thuan(old_tb) != cd._thuan(new_tb):
                    cd_luu({("thong_bao",): (old_tb, new_tb)}, [], "thong-bao")
                else:
                    st.session_state["cd-ver"] = cd_ver_num + 1
                    st.session_state["cd-msg"] = "Đã cập nhật mật khẩu / token thông báo vào file .env."
                    st.rerun()

        if b_test_em.button("Gửi thử Email", width="stretch", key="cd-tb-test-em"):
            if em_pass.strip():
                tb.luu_mat_khau_env(smtp_app_password=em_pass.strip())
            clean_recs, _ = _collect_rec_items()
            active_to = [r["email"] for r in clean_recs if r.get("bat", True)]
            tmp_cfg = dict(cfg)
            tmp_cfg["thong_bao"] = {
                "bat_email": True,
                "smtp_host": smtp_h.strip() or "smtp.gmail.com",
                "smtp_port": int(smtp_p or 587),
                "email_gui": em_gui.strip(),
                "ten_nguoi_gui": ten_gui.strip() or "Công cụ SEO",
                "danh_sach_nhan": clean_recs,
            }
            hist_td = tu_dong.history(limit=1)
            sample_entry = hist_td[0] if hist_td else {"bat_dau": datetime.now().isoformat(timespec="seconds"), "ket_thuc": datetime.now().isoformat(timespec="seconds"), "viec": [{"ten": "Kiểm tra gửi Email", "ket_qua": "ok", "tom_tat": "Kết nối SMTP hoạt động tốt"}]}
            _, subj, html_b, txt_b = tb.tao_noi_dung_tu_dong(sample_entry, cfg=tmp_cfg)
            atts_t = tb.dinh_kem_bao_cao_ngay(tmp_cfg)
            with st.spinner("Đang kết nối SMTP và gửi thử Email…"):
                ok_t, msg_t = tb.gui_email(f"[Gửi thử] {subj}", html_b, text_body=txt_b, recipients=active_to, attachments=atts_t, cfg=tmp_cfg)
            if ok_t:
                st.success(msg_t)
            else:
                st.error(msg_t)

        if b_test_tg.button("Gửi thử Telegram", width="stretch", key="cd-tb-test-tg"):
            if tg_tok.strip():
                tb.luu_mat_khau_env(telegram_bot_token=tg_tok.strip())
            tmp_cfg = dict(cfg)
            tmp_cfg["thong_bao"] = {"bat_telegram": True, "telegram_chat_id": tg_chat.strip()}
            hist_td = tu_dong.history(limit=1)
            sample_entry = hist_td[0] if hist_td else {"bat_dau": datetime.now().isoformat(timespec="seconds"), "ket_thuc": datetime.now().isoformat(timespec="seconds"), "viec": [{"ten": "Kiểm tra Telegram", "ket_qua": "ok", "tom_tat": "Kết nối Telegram hoạt động tốt"}]}
            _, _, _, txt_b = tb.tao_noi_dung_tu_dong(sample_entry, cfg=tmp_cfg)
            with st.spinner("Đang gửi thử tin nhắn Telegram…"):
                ok_tg, msg_tg = tb.gui_telegram(f"<b>[Gửi thử]</b>\n{txt_b}", cfg=tmp_cfg)
            if ok_tg:
                st.success(msg_tg)
            else:
                st.error(msg_tg)

    else:
        huong_dan("- **Tự tạo bản sao lưu ngay**: Bấm bất kỳ lúc nào bạn muốn chủ động cất giữ một mốc cài đặt (có thể ghi chú tên mốc để dễ nhận biết sau này).\n"
                  "- **Tự động sao lưu**: Mỗi lần bấm **Lưu** ở các tab, công cụ tự động chép file cài đặt cũ vào đây trước (giữ 50 bản gần nhất).\n"
                  "- **Khôi phục** một bản: file đang dùng cũng được sao lưu trước, nên luôn quay lại được.\n\n"
                  "Người quen sửa file có thể mở thẳng `cau-hinh.yaml` bằng Notepad: sửa xong lưu file rồi bấm **Tải lại**.")
        with st.container(border=True, key="card-cd-bk-manual"):
            m1, m2 = st.columns([3.2, 1.4], vertical_alignment="bottom")
            bk_note_raw = m1.text_input(
                "Tự tạo bản sao lưu cài đặt hiện tại (ghi chú tuỳ chọn)",
                placeholder="VD: Bản chuẩn trước khi chỉnh quy tắc tháng 12 (để trống cũng được)",
                key=f"cd-bk-note-{cd_ver}",
            )
            if m2.button("Tự tạo bản sao lưu ngay", type="primary", width="stretch", key=f"cd-bk-create-{cd_ver}"):
                clean_note = re.sub(r'[\\/:*?"<>|\r\n]+', "", (bk_note_raw or "").strip()).strip().replace(" ", "_")[:40]
                ly_do_tc = f"thu-cong-{clean_note}" if clean_note else "thu-cong"
                bk_new = cd.sao_luu(CONFIG_PATH, ly_do=ly_do_tc)
                st.session_state["cd-ver"] = cd_ver_num + 1
                st.session_state["cd-msg"] = (
                    f"Đã tạo bản sao lưu mới: `{bk_new.name}`"
                    + (f" ({bk_note_raw.strip()})" if bk_note_raw.strip() else "")
                )
                st.rerun()
        b1, b2, b3, _ = st.columns([1.1, 1.1, 1.2, 1.8])
        if b1.button("Mở file cài đặt", width="stretch"):
            os.startfile(CONFIG_PATH)
        if b2.button("Tải lại", width="stretch"):
            st.cache_data.clear()
            st.rerun()
        if b3.button("Mở thư mục sao lưu", width="stretch"):
            cd.backup_dir().mkdir(parents=True, exist_ok=True)
            os.startfile(cd.backup_dir())
        ds = cd.danh_sach_sao_luu()
        if not ds:
            st.caption("Chưa có bản sao lưu nào – bấm **Tự tạo bản sao lưu ngay** ở trên hoặc bấm Lưu ở một tab cài đặt.")
        else:
            LD = {"trang-theo-doi": "Trang theo dõi", "quy-tac": "Quy tắc nội dung", "nguong-google": "Ngưỡng & Google",
                  "quet-toc-do": "Quét & tốc độ", "luu-tru": "Lưu trữ", "lich-luu-tru": "Lịch & lưu trữ",
                  "thong-bao": "Thông báo Email / Telegram",
                  "them-quy-tac-nhanh": "Thêm quy tắc nhanh", "truoc-khoi-phuc": "Trước khi khôi phục",
                  "thu-cong": "Sao lưu thủ công"}
            opts = {p.name: p for p in ds}

            def nhan(n):
                t, ld = cd.thoi_diem_sao_luu(n)
                if not ld:
                    suffix = ""
                elif ld == "truoc-khoi-phuc":
                    suffix = " · trước khi khôi phục"
                elif ld == "thu-cong":
                    suffix = " · sao lưu thủ công"
                elif ld.startswith("thu-cong-"):
                    ghi_chu_tc = ld[len("thu-cong-"):].replace("_", " ")
                    suffix = f" · sao lưu thủ công ({ghi_chu_tc})"
                elif ld in LD:
                    suffix = f" · trước khi lưu {LD[ld]}"
                else:
                    suffix = f" · {ld}"
                return (t.strftime("%d/%m/%Y %H:%M:%S") if t else n) + suffix
            k1, k2, k3 = st.columns([3, 1.2, 1.2], vertical_alignment="bottom")
            chon = k1.selectbox(f"Bản sao lưu ({len(ds)})", list(opts), format_func=nhan, key=f"cd-bk-{cd_ver}")
            sure = k2.checkbox("Chắc chắn khôi phục", key=f"cd-bk-sure-{cd_ver}")
            if k3.button("Khôi phục bản này", type="primary", disabled=not sure, width="stretch"):
                e = cd.khoi_phuc(chon)
                if e:
                    st.error(e)
                else:
                    st.cache_data.clear()
                    st.session_state["cd-ver"] = cd_ver_num + 1
                    st.session_state.pop(f"cd-bk-sure-{cd_ver}", None)
                    st.session_state["cd-msg"] = f"Đã khôi phục bản {nhan(chon)} (bản đang dùng đã được sao lưu trước)."
                    st.rerun()
            import difflib
            hien_tai = CONFIG_PATH.read_text(encoding="utf-8").splitlines()
            cu = opts[chon].read_text(encoding="utf-8").splitlines()
            diff = [l for l in difflib.unified_diff(cu, hien_tai, "bản sao lưu", "đang dùng", n=0, lineterm="")
                    if not l.startswith(("---", "+++", "@@"))]
            with st.expander(f"Khác với cài đặt đang dùng ({len(diff)} dòng)"):
                st.code("\n".join(diff) or "Giống hệt cài đặt đang dùng.", language="diff")

if globals().get("TRONG_WEBSITE"):
    st.markdown("---")
    thanh_xuat_nhanh_trang("website", "web-xbc")
    nguon_dong_cuoi("web")

cuon_toi()   # cuộn tới neo đã hẹn khi bấm thẻ "Tình trạng dữ liệu" (NGUON_DICH)
