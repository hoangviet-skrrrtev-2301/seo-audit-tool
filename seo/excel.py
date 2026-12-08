"""Xuất báo cáo Excel (bao-cao/*.xlsx)."""
from datetime import datetime
from urllib.parse import urlparse

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .checks import MUC_DO_TEN
from .config import REPORT_DIR
from .cwv import DANH_GIA, TEN_CHI_SO, THIET_BI, fmt, rate
from .diff import DIFF_TEN

FILLS = {"🔴": "FDE2E1", "🟡": "FEF3C7", "🔵": "DBEAFE", "🟢": "DCFCE7"}


def pages_table(run):
    rows = []
    for u, r in run["pages"].items():
        rows.append({
            "URL": urlparse(u).path or "/",
            "Mã": r.get("status"),
            "Chuyển hướng tới": urlparse(r["final_url"]).path if r.get("chuyen_huong") else "",
            "Index": ("noindex" if r.get("noindex") else "index") if "title" in r else "",
            "Trong sitemap": "có" if r.get("in_sitemap") else "",
            "Title": r.get("title") or "",
            "Độ dài title": len(r.get("title") or ""),
            "Meta description": r.get("meta_description") or "",
            "Độ dài meta": len(r.get("meta_description") or ""),
            "H1": " | ".join(r.get("h1", [])),
            "Số H2": r.get("h2_count"),
            "Canonical": urlparse(r["canonical"]).path if r.get("canonical") else "",
            "Hreflang": ", ".join(sorted((r.get("hreflang") or {}).keys())),
            "Số từ": r.get("so_tu"),
            "Schema": ", ".join(r.get("schema_types", [])),
            "Ảnh": len(r.get("images", [])),
            "Ảnh thiếu alt": sum(1 for i in r.get("images", []) if not i["co_alt"]),
            "Link nội bộ (ra)": len(r.get("internal_links", [])),
            "Link trỏ tới (vào)": r.get("link_tro_toi"),
            "Link ra ngoài": len(r.get("external_links", [])),
            "og:image": "có" if r.get("og_image") else ("" if "title" not in r else "THIẾU"),
            "Phản hồi (ms)": r.get("ms"),
        })
    return pd.DataFrame(rows).sort_values("URL") if rows else pd.DataFrame()


def issues_table(issues):
    return pd.DataFrame([{
        "Mức độ": MUC_DO_TEN[i["muc_do"]], "Nhóm": i["nhom"], "URL": i["url"],
        "Vấn đề": i["mo_ta"], "Chi tiết": i["chi_tiet"],
    } for i in issues])


def images_table(run):
    from urllib.parse import urlparse
    usage = {}
    for rec in (run.get("pages") or {}).values():
        p_path = rec.get("path") or ""
        for img in rec.get("images") or []:
            src = img.get("src")
            if not src:
                continue
            u_info = usage.setdefault(src, {"pages": [], "no_alt": 0, "no_dim": 0, "lcp_lazy": False})
            if p_path and p_path not in u_info["pages"]:
                u_info["pages"].append(p_path)
            if not img.get("co_alt") or (img.get("alt_rong") and not urlparse(src).path.lower().endswith(".svg")):
                u_info["no_alt"] += 1
            if img.get("trong_main") and img.get("co_kich_thuoc") is False and not urlparse(src).path.lower().endswith(".svg"):
                u_info["no_dim"] += 1
            if img.get("vi_tri_anh") == 1 and img.get("loading") == "lazy":
                u_info["lcp_lazy"] = True
    rows = []
    for u, d in run.get("images", {}).items():
        kb = round(d["bytes"] / 1024) if d.get("bytes") else None
        ctype = d.get("type") or ""
        p_low = urlparse(u).path.lower()
        u_info = usage.get(u, {"pages": [], "no_alt": 0, "no_dim": 0, "lcp_lazy": False})
        notes = []
        if d.get("status", 200) >= 400 or d.get("status") == 0:
            notes.append(f"🔴 Lỗi {d.get('status')}")
        if isinstance(kb, (int, float)) and kb > 300:
            notes.append("🟡 Nặng (>300 KB)")
        elif isinstance(kb, (int, float)) and kb > 100 and (
            any(x in ctype.lower() for x in ("jpeg", "jpg", "png")) or p_low.endswith((".jpg", ".jpeg", ".png"))
        ):
            notes.append("🔵 Nên chuyển WebP")
        if u_info["lcp_lazy"]:
            notes.append("🟡 Ảnh đầu gắn lazy")
        if u_info["no_alt"]:
            notes.append("🟡 Thiếu alt")
        if u_info["no_dim"]:
            notes.append("🔵 Thiếu width/height")
        pages_list = u_info["pages"]
        if len(pages_list) <= 3:
            pages_str = ", ".join(pages_list)
        else:
            pages_str = ", ".join(pages_list[:3]) + f" (+{len(pages_list) - 3} trang)"
        rows.append({
            "Ảnh": urlparse(u).path or u,
            "Mã": d["status"],
            "Dung lượng (KB)": kb,
            "Loại": ctype.split(";")[0].replace("image/", ""),
            "Số trang": len(pages_list),
            "Trang chứa ảnh": pages_str or "–",
            "Đánh giá SEO": " · ".join(notes) if notes else "✅ Chuẩn",
        })
    return pd.DataFrame(rows).sort_values("Dung lượng (KB)", key=lambda s: pd.to_numeric(s, errors="coerce"),
                                          ascending=False) if rows else pd.DataFrame()


def changes_table(changes):
    return pd.DataFrame([{"Mức độ": DIFF_TEN[c["muc_do"]], "URL": c["url"], "Thay đổi": c["loai"],
                          "Trước": c["truoc"], "Sau": c["sau"]} for c in changes])


def cwv_table(run):
    rows = []
    for r in run["results"]:
        field = r.get("thuc_te_trang") or {}
        row = {"URL": r["path"], "Thiết bị": THIET_BI[r["thiet_bi"]]}
        if "loi" in r:
            row["Ghi chú"] = r["loi"]
        else:
            for m in ("score", "lcp", "cls", "tbt", "fcp", "ttfb"):
                rt = rate(m, r.get(m))
                row[TEN_CHI_SO[m]] = fmt(m, r.get(m)) + (f"  {DANH_GIA[rt]}" if rt else "")
            if field:
                for m in ("lcp", "inp", "cls"):
                    rt = rate(m, field.get(m))
                    row[f"Thật – {m.upper()}"] = fmt(m, field.get(m)) + (f"  {DANH_GIA[rt]}" if rt else "")
            row["Gợi ý cải thiện"] = "\n".join(f"{t['tieu_de']} {t['gia_tri']}".strip() for t in r.get("goi_y", []))
        rows.append(row)
    return pd.DataFrame(rows)


def export_cwv(run, issues):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.fromisoformat(run["started"]).strftime("%Y-%m-%d-%H%M")
    path = REPORT_DIR / f"cwv-{run['site']}-{stamp}.xlsx"
    summary = pd.DataFrame([("Website", run["base"]),
                            ("Nguồn đo", "PageSpeed Insights (Google)" if run["source"] == "pagespeed"
                             else "Lighthouse trên máy này"),
                            ("Bắt đầu", run["started"]), ("Kết thúc", run["finished"]),
                            ("Số lượt đo", len(run["results"]))], columns=["Mục", "Giá trị"])
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, df in (("Tổng quan", summary), ("Chỉ số", cwv_table(run)), ("Vấn đề", issues_table(issues))):
            df.to_excel(xw, sheet_name=name, index=False)
            _style(xw.sheets[name], df)
    return path


def _style(ws, df):
    ws.freeze_panes = "A2"
    if df.empty:
        return
    ws.auto_filter.ref = ws.dimensions
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F2937")
    for idx, col in enumerate(df.columns, 1):
        width = max([len(str(col))] + [len(str(v).split("\n")[0]) for v in df[col].head(300)])
        ws.column_dimensions[get_column_letter(idx)].width = min(max(width + 2, 8), 70)
    for row in ws.iter_rows(min_row=2):
        first = str(row[0].value or "")
        for emoji, color in FILLS.items():
            if first.startswith(emoji):
                row[0].fill = PatternFill("solid", fgColor=color)
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=isinstance(c.value, str) and "\n" in c.value)


def export_run(run, changes=None, compare_label=""):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.fromisoformat(run["started"]).strftime("%Y-%m-%d-%H%M")
    path = REPORT_DIR / f"quet-{run['site']}-{run['mode']}-{stamp}.xlsx"
    issues = run["issues"]
    summary = pd.DataFrame([
        ("Website", run["base"]), ("Kiểu quét", run["mode"]), ("Bắt đầu", run["started"]),
        ("Kết thúc", run["finished"]), ("Số URL đã quét", len(run["pages"])),
        ("🔴 Lỗi", sum(i["muc_do"] == "loi" for i in issues)),
        ("🟡 Cảnh báo", sum(i["muc_do"] == "canh_bao" for i in issues)),
        ("🔵 Ghi nhận", sum(i["muc_do"] == "thong_tin" for i in issues)),
    ] + ([("So sánh với", compare_label)] if compare_label else []), columns=["Mục", "Giá trị"])
    sheets = [("Tổng quan", summary), ("Vấn đề", issues_table(issues)), ("Trang", pages_table(run)),
              ("Ảnh", images_table(run))]
    if changes is not None:
        sheets.insert(2, ("Thay đổi", changes_table(changes)))
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, df in sheets:
            df.to_excel(xw, sheet_name=name, index=False)
            _style(xw.sheets[name], df)
    return path


# ---------------------------------------------------------------- Search Console + GA4
def _num(x, nd=1):
    return round(x, nd) if isinstance(x, (int, float)) else x


def _delta(new, old):
    if not old:
        return "mới" if new else ""
    return f"{(new - old) / old * 100:+.0f}%"


def gsc_pages_table(an):
    return pd.DataFrame([{
        "URL": r["path"], "Lượt nhấp": r["clicks"], "Kỳ trước": r["clicks_truoc"], "± nhấp": _delta(r["clicks"], r["clicks_truoc"]),
        "Lượt hiển thị": r["impressions"], "Hiển thị kỳ trước": r["impressions_truoc"],
        "CTR %": round(r["ctr"] * 100, 1), "Vị trí TB": _num(r["position"]), "Vị trí kỳ trước": _num(r["position_truoc"]),
    } for r in an["pages"]])


def gsc_keywords_table(rows):
    return pd.DataFrame([{
        "Từ khoá": k["tu_khoa"], "Thương hiệu": "✓" if k["thuong_hieu"] else "", "Trang nhận nhiều hiển thị nhất": k["trang_chinh"],
        "Lượt nhấp": k["clicks"], "Kỳ trước": k["clicks_truoc"], "Lượt hiển thị": k["impressions"],
        "Hiển thị kỳ trước": k["impressions_truoc"], "CTR %": round(k["ctr"] * 100, 1),
        "Vị trí TB": _num(k["position"]), "Vị trí kỳ trước": _num(k["position_truoc"]),
    } for k in rows])


def ctr_table(an):
    return pd.DataFrame([{"URL": r["path"], "Hiển thị (top 10)": r["impressions"], "Lượt nhấp": r["clicks"],
                          "Nhấp kỳ vọng theo vị trí": r["ky_vong"], "Từ khoá chính": r["tu_khoa"]} for r in an["ctr_thap"]])


def tranh_table(an):
    return pd.DataFrame([{"Từ khoá": r["tu_khoa"], "Tổng hiển thị": r["hien_thi"], "Các trang tranh nhau": r["trang"]}
                         for r in an["tranh"]])


def ga4_organic_table(an):
    from .ai_tao_sinh import fmt_thoi_gian_tb
    has_prev = bool(an["ga4"].get("has_prev", True))
    rows = []
    for r in an["ga4"].get("organic", []):
        d = {
            "URL": r["path"],
            "Phiên từ Google": r["sessions"],
        }
        if has_prev:
            d["Kỳ trước"] = r.get("sessions_truoc") or 0
            d["±"] = _delta(r["sessions"], r.get("sessions_truoc") or 0)
        d.update({
            "Người dùng": r.get("users", 0),
            "Tỷ lệ tương tác %": round(r["engagement"] * 100, 1),
            "Tỷ lệ thoát %": round(r.get("bounce_rate", max(0.0, 1.0 - r["engagement"])) * 100, 1),
            "Thời gian TB": fmt_thoi_gian_tb(r.get("avg_sec", 0)),
            "Sự kiện quan trọng": int(round(r["key_events"] or 0)),
        })
        if r.get("events"):
            d["Tổng sự kiện"] = int(r["events"])
        rows.append(d)
    return pd.DataFrame(rows)


def ga4_landing_table(rows_lp, has_prev=True, co_mo_rong=False):
    from .ai_tao_sinh import fmt_thoi_gian_tb
    out = []
    for r in rows_lp or []:
        s_cnt = r["sessions"]
        ke = float(r.get("key_events", 0) or 0.0)
        d = {"URL": r["path"], "Phiên": s_cnt}
        if has_prev:
            p0 = r.get("sessions_truoc") or 0
            d["Kỳ trước"] = p0
            d["±"] = _delta(s_cnt, p0)
        d["Người dùng"] = r.get("users", 0)
        if co_mo_rong:
            d["Người dùng mới"] = r.get("new_users", 0)
        d.update({
            "Tỷ lệ tương tác %": round(r.get("engagement", 0.0) * 100, 1),
            "Tỷ lệ thoát %": round(r.get("bounce_rate", 0.0) * 100, 1),
            "Thời gian TB": fmt_thoi_gian_tb(r.get("avg_sec", 0.0)),
            "Sự kiện quan trọng": int(round(ke)),
            "Tỷ lệ SK quan trọng %": round((ke / s_cnt) * 100, 1) if s_cnt else 0.0,
        })
        if co_mo_rong:
            d["Tổng sự kiện"] = int(r.get("events", 0) or 0)
        out.append(d)
    return pd.DataFrame(out)


def ga4_channels_table(an):
    from .ai_tao_sinh import fmt_thoi_gian_tb
    ga = an.get("ga4") or {}
    has_prev = bool(ga.get("has_prev", True))
    co_mr = bool(ga.get("co_mo_rong"))
    src_rows = ga.get("thu_nap_luu_luong")
    if src_rows is None:
        prev = ga.get("kenh_truoc", {})
        return pd.DataFrame([{
            "Kênh": r["sessionDefaultChannelGroup"],
            "Phiên": r["sessions"],
            **({"Kỳ trước": prev.get(r["sessionDefaultChannelGroup"], {}).get("sessions", 0),
                "±": _delta(r["sessions"], prev.get(r["sessionDefaultChannelGroup"], {}).get("sessions", 0))} if has_prev else {}),
            "Người dùng": r["totalUsers"],
            "Phiên có tương tác": r["engagedSessions"],
            "Tỷ lệ thoát %": round(max(0.0, 1.0 - (r["engagedSessions"] / r["sessions"] if r["sessions"] else 0.0)) * 100, 1),
            "Sự kiện quan trọng": int(round(r["keyEvents"] or 0)),
        } for r in ga.get("kenh", [])])

    tot_s = sum(r["sessions"] for r in src_rows) or 0
    out = []
    for r in src_rows:
        s_cnt = r["sessions"]
        ke = float(r.get("key_events", 0) or 0.0)
        d = {"Kênh phiên": r["kenh"], "Phiên": s_cnt}
        if has_prev:
            p0 = r.get("sessions_truoc") or 0
            d["Kỳ trước"] = p0
            d["±"] = _delta(s_cnt, p0)
        d["Tỷ trọng %"] = round((s_cnt / tot_s) * 100, 1) if tot_s else 0.0
        d["Người dùng"] = r["users"]
        if co_mr:
            d["Người dùng mới"] = r["new_users"]
        d.update({
            "Tỷ lệ tương tác %": round(r["engagement_rate"] * 100, 1),
            "Tỷ lệ thoát %": round(r["bounce_rate"] * 100, 1),
        })
        if co_mr or r.get("avg_sec"):
            d["Thời gian TB"] = fmt_thoi_gian_tb(r.get("avg_sec", 0.0))
        d["Sự kiện quan trọng"] = int(round(ke))
        d["Tỷ lệ SK quan trọng %"] = round((ke / s_cnt) * 100, 1) if s_cnt else 0.0
        if co_mr:
            d["Tổng sự kiện"] = int(r.get("events", 0) or 0)
        out.append(d)
    return pd.DataFrame(out)


def ga4_user_acquisition_table(an):
    from .ai_tao_sinh import fmt_thoi_gian_tb
    ga = an.get("ga4") or {}
    has_prev = bool(ga.get("has_prev", True))
    rows = ga.get("thu_nap_nguoi_dung") or []
    tot_nu = sum(r["new_users"] for r in rows) or 0
    out = []
    for r in rows:
        nu = r["new_users"]
        d = {"Kênh người dùng đầu tiên": r["kenh"], "Người dùng mới": nu}
        if has_prev:
            p0 = r.get("new_users_truoc") or 0
            d["Kỳ trước"] = p0
            d["±"] = _delta(nu, p0)
        d.update({
            "Tỷ trọng %": round((nu / tot_nu) * 100, 1) if tot_nu else 0.0,
            "Tổng người dùng": r["users"],
            "Phiên": r["sessions"],
            "Tỷ lệ tương tác %": round(r["engagement_rate"] * 100, 1),
            "Tỷ lệ thoát %": round(r["bounce_rate"] * 100, 1),
            "Thời gian TB": fmt_thoi_gian_tb(r.get("avg_sec", 0.0)),
            "Sự kiện quan trọng": int(round(r["key_events"] or 0)),
            "Tổng sự kiện": int(r.get("events", 0) or 0),
        })
        out.append(d)
    return pd.DataFrame(out)


def ga4_source_medium_table(an):
    from .ai_tao_sinh import fmt_thoi_gian_tb
    ga = an.get("ga4") or {}
    has_prev = bool(ga.get("has_prev", True))
    rows = ga.get("nguon_phuong_tien") or []
    out = []
    for r in rows[:100]:
        s_cnt = r["sessions"]
        d = {"Nguồn / Phương tiện": r["nguon_pt"], "Phiên": s_cnt}
        if has_prev:
            p0 = r.get("sessions_truoc") or 0
            d["Kỳ trước"] = p0
            d["±"] = _delta(s_cnt, p0)
        d.update({
            "Người dùng": r["users"],
            "Người dùng mới": r["new_users"],
            "Tỷ lệ tương tác %": round(r["engagement_rate"] * 100, 1),
            "Tỷ lệ thoát %": round(r["bounce_rate"] * 100, 1),
            "Thời gian TB": fmt_thoi_gian_tb(r.get("avg_sec", 0.0)),
            "Sự kiện quan trọng": int(round(r["key_events"] or 0)),
            "Tổng sự kiện": int(r.get("events", 0) or 0),
        })
        out.append(d)
    return pd.DataFrame(out)


def ga4_events_table(an, chi_quan_trong=False):
    ga = an.get("ga4") or {}
    has_prev = bool(ga.get("has_prev", True))
    rows = [r for r in (ga.get("su_kien") or []) if (not chi_quan_trong or r.get("la_quan_trong"))]
    tot_ke = sum(r["key_events"] for r in rows) or 0.0
    tot_ev = sum(r["event_count"] for r in rows) or 0
    out = []
    for r in rows:
        ev_c = int(r["event_count"] or 0)
        ke_c = int(round(r["key_events"] or 0))
        u_c = int(r["users"] or 0)
        if chi_quan_trong:
            val_main = ke_c if ke_c > 0 else ev_c
            p0 = int(round((r.get("key_events_truoc") if ke_c > 0 else r.get("event_count_truoc")) or 0))
            d = {"Sự kiện quan trọng": r["ten_su_kien"], "Số lượt sự kiện quan trọng": val_main}
            if has_prev:
                d["Kỳ trước"] = p0
                d["±"] = _delta(val_main, p0)
            d.update({
                "Tổng số lượt kích hoạt": ev_c,
                "Người thực hiện": u_c,
                "Tỷ trọng %": round((val_main / (tot_ke or tot_ev)) * 100, 1) if (tot_ke or tot_ev) else 0.0,
            })
        else:
            d = {
                "Tên sự kiện": r["ten_su_kien"],
                "Phân loại": "🟢 Sự kiện quan trọng" if r.get("la_quan_trong") else "⚪ Sự kiện thường",
                "Tổng số sự kiện": ev_c,
            }
            if has_prev:
                p0 = int(r.get("event_count_truoc") or 0)
                d["Kỳ trước"] = p0
                d["±"] = _delta(ev_c, p0)
            d.update({
                "Người dùng": u_c,
                "Sự kiện / người": round(ev_c / u_c, 1) if u_c else 0.0,
                "Tính là SK quan trọng": ke_c,
            })
        out.append(d)
    return pd.DataFrame(out)


def ga4_key_events_pages_table(an):
    ga = an.get("ga4") or {}
    has_prev = bool(ga.get("has_prev", True))
    out = []
    for r in (ga.get("su_kien_trang") or []):
        ke = int(round(r["key_events"] or 0))
        d = {"URL": r["path"], "Sự kiện chính": ke}
        if has_prev:
            p0 = int(round(r.get("key_events_truoc") or 0))
            d["Kỳ trước"] = p0
            d["±"] = _delta(ke, p0)
        d.update({
            "Người bấm": r["users"],
            "Phiên trên trang": r.get("sessions") or None,
            "Tỷ lệ bấm / phiên %": round(r["ty_le_bam"] * 100, 1) if r.get("ty_le_bam") is not None else None,
            "Chi tiết từng sự kiện": r.get("chi_tiet") or "",
        })
        out.append(d)
    return pd.DataFrame(out)


def ai_table(an):
    return pd.DataFrame([{"Nguồn AI": r["nguon"], "Phiên": r["sessions"], "Người dùng": r.get("users", 0),
                          "Sự kiện quan trọng": int(round(r["key_events"] or 0)), "Trang đích": r["trang"]}
                         for r in an["ga4"].get("ai", [])])


def ai_cited_urls_table(ai_res, has_prev=True, co_mo_rong=False):
    from .ai_tao_sinh import fmt_thoi_gian_tb
    out = []
    for r in (ai_res.get("url_trich_dan") or []):
        d = {
            "URL": r["path"],
            "Loại trang": r["loai_trang"],
            "Tiêu đề trang": r["title"] or "–",
            "Nền tảng AI trích dẫn": r["nen_tang"],
            "Số nguồn AI": r["so_nen_tang"],
            "Phiên từ AI": r["sessions"],
        }
        if has_prev:
            p0 = r.get("sessions_truoc") or 0
            d["Kỳ trước"] = p0
            d["±"] = _delta(r["sessions"], p0)
        d["Người dùng"] = r["users"]
        if co_mo_rong:
            d["Người dùng mới"] = r["new_users"]
        d.update({
            "Tỷ lệ tương tác %": round(r["engagement_rate"] * 100, 1),
            "Tỷ lệ thoát %": round(r["bounce_rate"] * 100, 1),
        })
        if co_mo_rong or r.get("avg_sec"):
            d["Thời gian TB"] = fmt_thoi_gian_tb(r.get("avg_sec", 0.0))
        d["Sự kiện quan trọng"] = int(round(r["key_events"] or 0))
        if co_mo_rong:
            d["Tổng sự kiện"] = int(r.get("events", 0) or 0)
        d.update({
            "Nhấp Google (GSC)": r["gsc_clicks"],
            "Vị trí TB (GSC)": _num(r["gsc_position"]) if r.get("gsc_position") else None,
        })
        out.append(d)
    return pd.DataFrame(out)


def ai_platforms_table(ai_res, has_prev=True, co_mo_rong=False):
    from .ai_tao_sinh import fmt_thoi_gian_tb
    out = []
    for r in (ai_res.get("nen_tang") or []):
        d = {
            "Nền tảng AI": r["nen_tang"],
            "Nguồn gốc (GA4)": r["nguon_goc"],
            "Số URL trích dẫn": r["so_url"],
            "Phiên": r["sessions"],
        }
        if has_prev:
            p0 = r.get("sessions_truoc") or 0
            d["Kỳ trước"] = p0
            d["±"] = _delta(r["sessions"], p0)
        d["Người dùng"] = r["users"]
        if co_mo_rong:
            d["Người dùng mới"] = r["new_users"]
        d.update({
            "Tỷ lệ tương tác %": round(r["engagement_rate"] * 100, 1),
            "Tỷ lệ thoát %": round(r["bounce_rate"] * 100, 1),
        })
        if co_mo_rong or r.get("avg_sec"):
            d["Thời gian TB"] = fmt_thoi_gian_tb(r.get("avg_sec", 0.0))
        d["Sự kiện quan trọng"] = int(round(r["key_events"] or 0))
        if co_mo_rong:
            d["Tổng sự kiện"] = int(r.get("events", 0) or 0)
        d["URL được trích dẫn"] = r["top_urls"]
        out.append(d)
    return pd.DataFrame(out)


def ai_zero_click_table(ai_res, has_prev=True):
    """Bảng từ khoá Top 1–5 giữ hạng nhưng sụt CTR mạnh nghi bị AI Overviews / Zero-click chiếm nhấp."""
    out = []
    for r in (ai_res.get("nghi_zero_click") or []):
        d = {
            "Từ khoá (GSC)": r["tu_khoa"],
            "Trang đích": r["trang"] or "–",
            "Vị trí TB": _num(r["position"]) if r.get("position") else None,
        }
        if has_prev:
            d["Vị trí trước"] = _num(r["position_truoc"]) if r.get("position_truoc") else None
        d.update({
            "Lượt nhấp": r["clicks"],
            "Lượt hiển thị": r["impressions"],
            "CTR %": round(r["ctr"] * 100, 1),
        })
        if has_prev and r.get("ctr_truoc") is not None:
            d["CTR kỳ trước %"] = round(r["ctr_truoc"] * 100, 1)
        d.update({
            "Nhấp hụt ước tính": r.get("mat_nhap_uoc_tinh", 0),
            "Dấu hiệu nhận diện": r["dau_hieu"],
            "Việc nên làm": r["hanh_dong"],
        })
        out.append(d)
    return pd.DataFrame(out)


def ai_snippet_opps_table(ai_res):
    """Bảng chấm độ sẵn sàng chiếm Đoạn trích nổi bật (Featured Snippet & AI Overviews) cho truy vấn Top 1–10."""
    out = []
    for r in (ai_res.get("co_hoi_doan_trich") or []):
        out.append({
            "Truy vấn câu hỏi / so sánh": r["tu_khoa"],
            "URL đang xếp hạng": r["trang"] or "–",
            "Vị trí TB": _num(r["position"]) if r.get("position") else None,
            "Lượt nhấp": r["clicks"],
            "Lượt hiển thị": r["impressions"],
            "CTR %": round(r["ctr"] * 100, 1),
            "Điểm cấu trúc (/4)": r.get("diem_cau_truc"),
            "Hiện trạng HTML trang đích": r.get("chi_tiet_cau_truc") or "–",
            "Việc cần sửa trên bài để chiếm đoạn trích": r.get("goi_y_toi_uu") or "–",
        })
    return pd.DataFrame(out)


def internal_link_opps_table(opps_list):
    """Bảng Cơ hội chèn Internal Link tự động theo từ khoá đích."""
    out = []
    for r in (opps_list or []):
        out.append({
            "Trang đặt link (mở bài này sửa)": r["src_path"],
            "Loại trang đặt": r["src_loai"],
            "Sức mạnh trang đặt": round(float(r.get("src_suc_manh") or 0), 1),
            "Chữ neo gợi ý (có sẵn trong bài)": r["tu_khoa"],
            "Trỏ về Trang đích": r["dst_path"],
            "Loại trang đích": r["dst_loai"],
            "Link nội dung đang có": int(r.get("dst_vao_nd") or 0),
            "Trích đoạn câu văn (Ctrl+F trong bài)": r["trich_doan"],
            "Nguồn từ khoá": r["nguon"],
            "Chữ neo phụ (nếu có)": r.get("anchor_phu_str") or "",
        })
    return pd.DataFrame(out)


INDEX_TEN = {"PASS": "🟢 Đã index", "NEUTRAL": "⚪ Chưa index", "FAIL": "🔴 Lỗi", "PARTIAL": "🟡 Một phần"}


def index_table(run):
    from .google_data import viet_hoa_coverage
    rows = []
    for r in run["results"]:
        if "loi" in r:
            rows.append({"URL": r["path"], "Trạng thái": "⚪ Không kiểm tra được", "Google ghi": r["loi"][:200]})
            continue
        gcan = r.get("google_canonical") or ""
        rows.append({"URL": r["path"], "Trạng thái": INDEX_TEN.get(r.get("verdict"), r.get("verdict") or ""),
                     "Google ghi": viet_hoa_coverage(r.get("coverage")),
                     "Thu thập gần nhất": (r.get("last_crawl") or "")[:10],
                     "Canonical Google chọn": gcan.replace(run["base"], "") or "",
                     "Thu thập bằng": {"MOBILE": "điện thoại", "DESKTOP": "máy tính"}.get(r.get("crawled_as"), "")})
    return pd.DataFrame(rows)


def export_google(d, an, index_run=None, idx_issues=None):
    """Báo cáo Search Console + GA4 của một kỳ (chọn trọn tháng = báo cáo tháng)."""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    path = REPORT_DIR / f"google-{d['ky'][0]}_{d['ky'][1]}-{stamp}.xlsx"
    t = an["tong"]
    c, p = t["cur"], t["prev"]
    rows = [("Kỳ báo cáo", f"{d['ky'][0]} → {d['ky'][1]} ({d['kieu']})"),
            ("So với kỳ", (f"{d['ky_truoc'][0]} → {d['ky_truoc'][1]}" if d["ky_truoc"][0] else "không so sánh")
                          + ("" if t.get("co_ky_truoc", True) else " (chưa có dữ liệu – chưa so sánh được)")),
            ("Search Console", d["gsc_site"] + " (chỉ trang trên " + d["base"] + ")"),
            ("Lượt nhấp", f"{c['clicks']}  (kỳ trước {p['clicks']}, {_delta(c['clicks'], p['clicks'])})"),
            ("Lượt hiển thị", f"{c['impressions']}  (kỳ trước {p['impressions']}, {_delta(c['impressions'], p['impressions'])})"),
            ("CTR", f"{c['ctr'] * 100:.2f}%  (kỳ trước {p['ctr'] * 100:.2f}%)"),
            ("Vị trí trung bình", f"{c['position']:.1f}  (kỳ trước {p['position']:.1f})")]
    if "organic" in t:
        rows += [
            ("Tổng số người dùng (GA4)", f"{t.get('ga4_users', 0)}  (kỳ trước {t.get('ga4_users_truoc', 0)})"),
            ("Phiên từ Google (GA4)", f"{t['organic']}  (kỳ trước {t['organic_truoc']})"),
            ("Số lượt sự kiện quan trọng (GA4)", f"{int(round(t.get('ga4_key_events', 0)))}  (kỳ trước {int(round(t.get('ga4_key_events_truoc', 0)))})"),
            ("Tổng số sự kiện (GA4)", f"{t.get('ga4_events', 0)}  (kỳ trước {t.get('ga4_events_truoc', 0)})"),
            ("Tỷ lệ thoát (GA4)", f"{t.get('ga4_bounce_rate', 0) * 100:.1f}%"),
            ("Phiên từ AI tạo sinh (GA4)", f"{t['ai']}  (kỳ trước {t['ai_truoc']})"),
            ("Số URL được AI trích dẫn (GA4)", f"{t.get('ai_urls', 0)} URL"),
        ]
    elif an.get("ga4_loi"):
        rows.append(("GA4", an["ga4_loi"]))
    from .google_data import sort_issues
    issues = sort_issues(list(an["issues"]) + list(idx_issues or []))
    for k, name in (("loi", "🔴 Lỗi"), ("canh_bao", "🟡 Cảnh báo"), ("thong_tin", "🔵 Ghi nhận / cơ hội")):
        rows.append((name, sum(i["muc_do"] == k for i in issues)))
    sheets = [("Tổng quan", pd.DataFrame(rows, columns=["Mục", "Giá trị"])),
              ("Việc cần làm", issues_table(issues)),
              ("Cơ hội top 10", gsc_keywords_table(an["co_hoi"])),
              ("CTR thấp", ctr_table(an)), ("Tranh từ khoá", tranh_table(an)),
              ("Trang (GSC)", gsc_pages_table(an)), ("Từ khoá (GSC)", gsc_keywords_table(an["keywords"]))]
    if an["ga4"]:
        from . import store
        from .ai_tao_sinh import phan_tich_ai_tao_sinh
        has_prev_ex = bool(an["ga4"].get("has_prev", True))
        co_mr_ex = bool(an["ga4"].get("co_mo_rong"))
        _fr_ex = [r for r in store.list_runs("live", limit=10) if r["mode"] == "full"]
        _crun_ex = store.get_run(_fr_ex[0]["id"]) if _fr_ex else None
        ai_res_ex = phan_tich_ai_tao_sinh(d, an, crawl_run=_crun_ex, has_compare=has_prev_ex)
        sheets += [
            ("Thu nạp lưu lượng (GA4)", ga4_channels_table(an)),
            ("Trang đích Google (GA4)", ga4_organic_table(an)),
            ("URL AI trích dẫn (GA4)", ai_cited_urls_table(ai_res_ex, has_prev=has_prev_ex, co_mo_rong=co_mr_ex)),
            ("Nền tảng AI (GA4)", ai_platforms_table(ai_res_ex, has_prev=has_prev_ex, co_mo_rong=co_mr_ex)),
        ]
        zc_df = ai_zero_click_table(ai_res_ex, has_prev=has_prev_ex)
        if not zc_df.empty:
            sheets.append(("Nghi Zero-click AIO", zc_df))
        sn_df = ai_snippet_opps_table(ai_res_ex)
        if not sn_df.empty:
            sheets.append(("Cơ hội Đoạn trích", sn_df))
        ua_df = ga4_user_acquisition_table(an)
        if not ua_df.empty:
            sheets.append(("Thu nạp người dùng (GA4)", ua_df))
        ev_df = ga4_events_table(an)
        if not ev_df.empty:
            sheets.append(("Sự kiện (GA4)", ev_df))
    if index_run:
        sheets.append(("Index", index_table(index_run)))
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, df in sheets:
            df.to_excel(xw, sheet_name=name, index=False)
            _style(xw.sheets[name], df)
    return path


def search_intent_summary_table(intent_res, has_prev=False):
    rows = []
    for r in intent_res.get("tong_hop") or []:
        rec = {
            "Nhóm ý định (Search Intent)": r["nhom"],
            "Số từ khoá": r["so_tu_khoa"],
            "Lượt nhấp (GSC)": r["clicks"],
            "Tỉ trọng nhấp": f"{r['ti_trong_nhap'] * 100:.1f}%",
            "Lượt hiển thị (GSC)": r["impressions"],
            "Tỉ trọng hiển thị": f"{r['ti_trong_hien_thi'] * 100:.1f}%",
            "CTR": f"{r['ctr'] * 100:.2f}%",
            "Vị trí TB": round(r["position"], 1) if r.get("position") is not None else None,
        }
        if has_prev and "chenh_nhap" in r:
            rec["± Nhấp kỳ trước"] = r["chenh_nhap"]
            rec["± Hiển thị kỳ trước"] = r["chenh_hien_thi"]
        rows.append(rec)
    return pd.DataFrame(rows)


def search_intent_detail_table(intent_res, limit=None):
    items = intent_res.get("chi_tiet") or []
    if limit:
        items = items[:limit]
    return pd.DataFrame([{
        "Từ khoá": r["query"],
        "Ý định (Intent)": r["intent_ten"],
        "Nguồn phân loại": r["nguon_nhan"],
        "Trang đích chính": r["page"],
        "Loại trang": r["loai_trang"],
        "Lượt nhấp": r["clicks"],
        "Lượt hiển thị": r["impressions"],
        "CTR": f"{r['ctr'] * 100:.2f}%",
        "Vị trí TB": round(r["position"], 1) if r.get("position") is not None else None,
        "Lệch Intent": ("🟡 Ưu tiên" if r["lech_muc"] == "canh_bao" else ("🔵 Ghi nhận" if r["lech_muc"] == "thong_tin" else "")),
        "Lý do phân loại": r["ly_do"],
    } for r in items])


def search_intent_mismatch_table(intent_res, limit=None):
    items = intent_res.get("lech_intent") or []
    if limit:
        items = items[:limit]
    return pd.DataFrame([{
        "Mức độ": "🟡 Ưu tiên" if r["lech_muc"] == "canh_bao" else "🔵 Ghi nhận",
        "Từ khoá": r["query"],
        "Ý định (Intent)": r["intent_ten"],
        "Trang đích hiện tại": r["page"],
        "Loại trang hiện tại": r["loai_trang"],
        "Lượt nhấp": r["clicks"],
        "Lượt hiển thị": r["impressions"],
        "Vị trí TB": round(r["position"], 1) if r.get("position") is not None else None,
        "Gợi ý tối ưu": r["goi_y_lech"],
    } for r in items])


def export_search_intent(intent_res, cur_range, has_prev=False):
    """Xuất Excel báo cáo Search Intent (Tổng hợp + Cảnh báo Lệch Intent + Chi tiết từ khoá)."""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    path = REPORT_DIR / f"search-intent-{cur_range[0]}_{cur_range[1]}-{stamp}.xlsx"
    sheets = [
        ("Tổng hợp Intent", search_intent_summary_table(intent_res, has_prev=has_prev)),
        ("Cảnh báo Lệch Intent", search_intent_mismatch_table(intent_res)),
        ("Chi tiết từ khoá", search_intent_detail_table(intent_res)),
    ]
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, df in sheets:
            df.to_excel(xw, sheet_name=name, index=False)
            _style(xw.sheets[name], df)
    return path
