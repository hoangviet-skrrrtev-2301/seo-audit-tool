"""Biểu đồ lịch sử CWV: mỗi chỉ số một biểu đồ nhỏ, một chuỗi, một trục, có vạch ngưỡng tốt / kém."""
from datetime import datetime

import altair as alt
import pandas as pd

from .cwv import fmt

SERIES = "#3b82f6"     # màu chuỗi duy nhất – đọc rõ trên cả nền sáng lẫn nền tối
TEXT_2 = "#8a94a6"     # chữ phụ (xám trung tính, hợp cả 2 chế độ)
GRID = "rgba(138,148,166,0.22)"   # lưới mờ
RULE = "#8a94a6"       # vạch ngưỡng


def history_chart(history, metric, title, thresholds):
    df = pd.DataFrame([{
        "Thời gian": datetime.fromisoformat(h["started"]),
        "Giá trị": h.get(metric),
        "Hiển thị": fmt(metric, h.get(metric)),
        "Nguồn": "PageSpeed" if h["source"] == "pagespeed" else "Lighthouse",
    } for h in history if h.get(metric) is not None])
    good, poor = thresholds
    axis = alt.Axis(gridColor=GRID, domain=False, tickColor=GRID, labelColor=TEXT_2, titleColor=TEXT_2)
    x = alt.X("Thời gian:T", title=None, axis=alt.Axis(format="%d/%m", grid=False, labelColor=TEXT_2,
                                                        domainColor=GRID, tickColor=GRID))
    top = max(df["Giá trị"].max(), poor) * 1.1 if metric != "score" else 100
    y = alt.Y("Giá trị:Q", title=None, axis=axis, scale=alt.Scale(domain=[0, top]))
    tooltip = [alt.Tooltip("Thời gian:T", format="%d/%m/%Y %H:%M"), alt.Tooltip("Hiển thị:N", title=title),
               alt.Tooltip("Nguồn:N")]

    base = alt.Chart(df)
    line = base.mark_line(color=SERIES, strokeWidth=2).encode(x=x, y=y)
    points = base.mark_point(color=SERIES, filled=True, size=64, strokeWidth=0).encode(
        x=x, y=y, tooltip=tooltip)
    hit = base.mark_point(size=500, opacity=0).encode(x=x, y=y, tooltip=tooltip)  # vùng rê chuột lớn hơn điểm

    marks = pd.DataFrame([{"v": good, "nhan": "tốt"}, {"v": poor, "nhan": "kém"}])
    rules = alt.Chart(marks).mark_rule(color=RULE, strokeDash=[4, 4], strokeWidth=1).encode(y="v:Q")
    labels = alt.Chart(marks).mark_text(align="left", dx=4, dy=-6, color=TEXT_2, fontSize=11).encode(
        y="v:Q", x=alt.value(0), text="nhan:N")

    return (rules + labels + line + points + hit).properties(title=title, height=190).configure_view(
        strokeWidth=0).configure_title(fontSize=13, anchor="start")


def daily_chart(rows, metric, title, reverse=False, fmt=",", annotations=None):
    """Search Console theo ngày – một chỉ số, một chuỗi (lượt nhấp và hiển thị vẽ 2 biểu đồ riêng, không 2 trục).
    Nếu có `annotations` (danh sách mốc Nhật ký tối ưu SEO `[{"ngay": "YYYY-MM-DD", "mo_ta": ..., "nguon_nhan": ...}]`),
    hiển thị thêm các vạch dọc đứt nét đánh dấu thời điểm tối ưu trên biểu đồ."""
    df = pd.DataFrame([{"Ngày": datetime.fromisoformat(r["date"]), "Giá trị": r[metric]} for r in rows
                       if r.get(metric) is not None])
    if df.empty:
        return None
    x = alt.X("Ngày:T", title=None, axis=alt.Axis(format="%d/%m", grid=False, labelColor=TEXT_2,
                                                   domainColor=GRID, tickColor=GRID))
    y = alt.Y("Giá trị:Q", title=None, axis=alt.Axis(gridColor=GRID, domain=False, tickColor=GRID,
                                                       labelColor=TEXT_2),
              # vị trí: số nhỏ = tốt → đảo trục để vị trí 1 nằm trên cùng
              scale=alt.Scale(zero=not reverse, reverse=reverse))
    tooltip = [alt.Tooltip("Ngày:T", format="%d/%m/%Y"), alt.Tooltip("Giá trị:Q", title=title, format=fmt)]
    base = alt.Chart(df)
    line = base.mark_line(color=SERIES, strokeWidth=2).encode(x=x, y=y)
    hover = alt.selection_point(fields=["Ngày"], nearest=True, on="pointerover", empty=False)
    hit = base.mark_point(size=400, opacity=0).encode(x=x, y=y, tooltip=tooltip).add_params(hover)
    dot = base.mark_point(color=SERIES, filled=True, size=64, strokeWidth=0).encode(
        x=x, y=y, opacity=alt.condition(hover, alt.value(1), alt.value(0)))
    rule = base.mark_rule(color=RULE, strokeWidth=1).encode(x=x, opacity=alt.condition(hover, alt.value(1), alt.value(0)))
    layers = rule + line + dot + hit
    if annotations:
        d_min, d_max = df["Ngày"].min(), df["Ngày"].max()
        ann_rows = []
        for a in annotations:
            try:
                dt = datetime.fromisoformat(str(a["ngay"])[:10])
            except Exception:
                continue
            if d_min <= dt <= d_max:
                ann_rows.append({
                    "Ngày": dt,
                    "Mốc tối ưu": str(a.get("mo_ta") or ""),
                    "Nguồn": str(a.get("nguon_nhan") or ""),
                })
        if ann_rows:
            adf = pd.DataFrame(ann_rows)
            ann_rule = alt.Chart(adf).mark_rule(color="#f59e0b", strokeDash=[4, 3], strokeWidth=1.5).encode(
                x="Ngày:T",
                tooltip=[alt.Tooltip("Ngày:T", format="%d/%m/%Y"), alt.Tooltip("Nguồn:N"), alt.Tooltip("Mốc tối ưu:N")],
            )
            layers = layers + ann_rule
    return layers.properties(title=title, height=190).configure_view(
        strokeWidth=0).configure_title(fontSize=13, anchor="start")
