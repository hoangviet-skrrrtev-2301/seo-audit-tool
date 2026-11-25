"""Phát hiện sớm nội dung suy giảm (Content Decay) – quét lịch sử Search Console qua 3 chu kỳ liên tiếp.

Khác với cảnh báo giảm 1 kỳ thông thường (`gsc-trang-giam`), Content Decay nhận diện các trang / từ khoá có:
1. **Giảm liên tiếp qua 3 chu kỳ** (Kỳ T-2 > Kỳ T-1 > Kỳ hiện tại) về lượt nhấp hoặc lượt hiển thị (mức giảm tổng ≥ 30%).
2. **Suy giảm mạnh so với đỉnh (Peak Decay)**: Kỳ T-2 hoặc T-1 đạt đỉnh lưu lượng ổn định nhưng kỳ hiện tại rơi ≥ 40%
   kèm vị trí trung bình tụt ≥ 2.5 bậc.

Tự động loại trừ:
- Trang cố ý `noindex` (`trang_co_y_noindex`), URL cũ đã 301 (`chuyen_huong_bat_buoc`).
- Trang tiếng Anh (`/en/...`) trong mục Việc cần làm (theo nguyên tắc tạm gác EN, hoặc có tuỳ chọn xem riêng).
- Bài mới đăng trong vòng 28 ngày gần đây (từ `datePublished` trong schema).
"""
from collections import defaultdict
from datetime import date, timedelta
from urllib.parse import urlparse

from .bao_cao import ngay_du
from .checks import CANH_BAO, LOI, THONG_TIN
from .google_sync import _con


from .phan_loai import che_do_ngon_ngu, ngon_ngu, tam_gac_en


def _path(url):
    return urlparse(url or "").path or "/"


def _lang(path, cfg=None, run=None):
    return ngon_ngu(path or "/", cfg=cfg, run=run)


def _agg_pages(con, a, b):
    rows = con.execute(
        "SELECT page, SUM(clicks) c, SUM(impressions) i, SUM(pos_sum) p FROM gsc_ngay "
        "WHERE kieu = 'trang' AND date BETWEEN ? AND ? GROUP BY page",
        (str(a), str(b)),
    ).fetchall()
    out = defaultdict(lambda: [0, 0, 0.0])
    for r in rows:
        p = _path(r["page"])
        x = out[p]
        x[0] += int(r["c"] or 0)
        x[1] += int(r["i"] or 0)
        x[2] += float(r["p"] or 0.0)
    res = {}
    for p, (c, i, ps) in out.items():
        res[p] = {"clicks": c, "impressions": i, "position": (ps / i) if i > 0 else None}
    return res


def _agg_queries(con, a, b):
    rows = con.execute(
        "SELECT query, page, SUM(clicks) c, SUM(impressions) i, SUM(pos_sum) p FROM gsc_ngay "
        "WHERE kieu = 'tk' AND date BETWEEN ? AND ? GROUP BY query, page",
        (str(a), str(b)),
    ).fetchall()
    out = defaultdict(lambda: [0, 0, 0.0, defaultdict(int)])
    for r in rows:
        q = r["query"]
        p = _path(r["page"])
        x = out[q]
        c, i, ps = int(r["c"] or 0), int(r["i"] or 0), float(r["p"] or 0.0)
        x[0] += c
        x[1] += i
        x[2] += ps
        x[3][p] += i
    res = {}
    for q, (c, i, ps, pages_imp) in out.items():
        top_p = max(pages_imp.items(), key=lambda kv: kv[1])[0] if pages_imp else ""
        res[q] = {"clicks": c, "impressions": i, "position": (ps / i) if i > 0 else None, "top_page": top_p}
    return res


def phan_tich_decay(cfg, so_ngay_moi_ky=14, end_date=None, crawl_run=None, bao_gom_en=None):
    """Phân tích xu hướng suy giảm qua 3 chu kỳ liên tiếp (mỗi chu kỳ `so_ngay_moi_ky` ngày, mặc định 14 ngày).
    Nếu kho dữ liệu chưa đủ 3 chu kỳ 14 ngày (42 ngày), tự động co xuống chu kỳ ngắn hơn (tối thiểu 5 ngày/chu kỳ)
    để phát hiện sớm ngay trên dữ liệu hiện có.
    Nếu `bao_gom_en=None`, tự động lấy theo tuỳ chọn `not tam_gac_en(cfg, crawl_run)`.

    Trả về:
      {
        'du_du_lieu': bool,
        'so_ngay_ky': int,
        'ky_1': (a1, b1),  # Kỳ xa nhất (T-2)
        'ky_2': (a2, b2),  # Kỳ giữa (T-1)
        'ky_3': (a3, b3),  # Kỳ hiện tại (T)
        'trang': list[dict],
        'tu_khoa': list[dict],
        'issues': list[dict],
      }
    """
    if bao_gom_en is None:
        bao_gom_en = not tam_gac_en(cfg, crawl_run)
    is_pure_en = che_do_ngon_ngu(cfg, crawl_run) == "en"
    if is_pure_en:
        bao_gom_en = True
    with _con() as con:
        r_bounds = con.execute("SELECT MIN(date) a, MAX(date) b FROM gsc_ngay WHERE kieu = 'tong'").fetchone()
        if not r_bounds or not r_bounds["b"]:
            return {"du_du_lieu": False, "so_ngay_ky": 0, "trang": [], "tu_khoa": [], "issues": []}
        first_d = date.fromisoformat(r_bounds["a"])
        last_d = date.fromisoformat(end_date[:10]) if isinstance(end_date, str) else (end_date or ngay_du(date.fromisoformat(r_bounds["b"])))
        if last_d < first_d:
            last_d = date.fromisoformat(r_bounds["b"])

        total_avail = (last_d - first_d).days + 1
        if total_avail < 15:
            return {"du_du_lieu": False, "so_ngay_ky": 0, "trang": [], "tu_khoa": [], "issues": []}

        k_days = min(int(so_ngay_moi_ky), total_avail // 3)
        k_days = max(k_days, 5)

        # Kỳ 3 (hiện tại): last_d - k_days + 1 -> last_d
        k3 = (last_d - timedelta(days=k_days - 1), last_d)
        # Kỳ 2 (T-1): k3[0] - k_days -> k3[0] - 1
        k2 = (k3[0] - timedelta(days=k_days), k3[0] - timedelta(days=1))
        # Kỳ 1 (T-2): k2[0] - k_days -> k2[0] - 1
        k1 = (k2[0] - timedelta(days=k_days), k2[0] - timedelta(days=1))

        p1 = _agg_pages(con, *k1)
        p2 = _agg_pages(con, *k2)
        p3 = _agg_pages(con, *k3)

        q1 = _agg_queries(con, *k1)
        q2 = _agg_queries(con, *k2)
        q3 = _agg_queries(con, *k3)

    main_pages = set(cfg.get("trang_chinh") or [])
    noindex_pages = set(cfg.get("trang_co_y_noindex") or [])
    old_urls = {r["tu"] for r in (cfg.get("chuyen_huong_bat_buoc") or [])}

    recent_pages = set()
    if crawl_run and crawl_run.get("pages"):
        from .google_data import _date_published
        cut_28 = str(last_d - timedelta(days=28))
        for u, rec in crawl_run["pages"].items():
            pub = _date_published(rec)
            if pub and pub >= cut_28:
                recent_pages.add(rec.get("path") or _path(u))

    trang_decay = []
    issues = []

    all_paths = set(p1) | set(p2) | set(p3)
    for p in all_paths:
        if p in noindex_pages or p in old_urls or p in recent_pages:
            continue
        if not bao_gom_en and _lang(p, cfg, crawl_run) == "en":
            continue
        d1 = p1.get(p, {"clicks": 0, "impressions": 0, "position": None})
        d2 = p2.get(p, {"clicks": 0, "impressions": 0, "position": None})
        d3 = p3.get(p, {"clicks": 0, "impressions": 0, "position": None})

        c1, c2, c3 = d1["clicks"], d2["clicks"], d3["clicks"]
        i1, i2, i3 = d1["impressions"], d2["impressions"], d3["impressions"]
        pos1, pos2, pos3 = d1["position"], d2["position"], d3["position"]

        peak_c = max(c1, c2)
        peak_i = max(i1, i2)
        if peak_c < 4 and peak_i < 30:
            continue

        ly_do = []
        muc = None

        # 1. Giảm lượt nhấp liên tiếp 3 chu kỳ (c1 > c2 > c3) và mất >= 30% so với k1
        if c1 >= 5 and c1 > c2 > c3 and c3 <= c1 * 0.7:
            pct = round((c3 - c1) / c1 * 100)
            ly_do.append(f"Lượt nhấp giảm liên tiếp 3 kỳ ({c1} → {c2} → {c3}, {pct}%)")
            muc = LOI if (p in main_pages and c3 <= c1 * 0.5) else CANH_BAO

        # 2. Giảm mạnh so với đỉnh (c1 hoặc c2 >= 8, c3 <= 60% peak)
        elif peak_c >= 8 and c3 <= peak_c * 0.6 and (c2 < c1 or c3 < c2):
            pct = round((c3 - peak_c) / peak_c * 100)
            ly_do.append(f"Lượt nhấp sụt {pct}% so với đỉnh ({c1} → {c2} → {c3})")
            muc = LOI if (p in main_pages and c3 <= peak_c * 0.45) else CANH_BAO

        # 3. Lượt hiển thị giảm liên tiếp 3 kỳ (i1 > i2 > i3) và mất >= 35%
        if i1 >= 35 and i1 > i2 > i3 and i3 <= i1 * 0.65:
            pct_i = round((i3 - i1) / i1 * 100)
            ly_do.append(f"Hiển thị giảm liên tiếp 3 kỳ ({i1} → {i2} → {i3}, {pct_i}%)")
            if not muc:
                muc = CANH_BAO

        # 4. Thứ hạng trung bình rớt liên tiếp qua 3 kỳ (>= 2.5 bậc)
        # Loại trừ hiện tượng "loãng vị trí" khi trang mới mở rộng thêm bộ từ khoá hiển thị
        # (Kỳ 1 nền hiển thị còn thấp < 15, hoặc cả hiển thị lẫn lượt nhấp Kỳ 3 vẫn đang tăng / giữ đỉnh so với Kỳ 1–2)
        dang_mo_rong = (i3 >= peak_i and c3 >= peak_c)
        if (
            pos1 and pos2 and pos3
            and pos1 < pos2 < pos3
            and (pos3 - pos1) >= 2.5
            and peak_i >= 25
            and i1 >= 15
            and not dang_mo_rong
        ):
            ly_do.append(f"Vị trí TB tụt dần qua 3 kỳ ({pos1:.1f} → {pos2:.1f} → {pos3:.1f})")
            if not muc:
                muc = CANH_BAO

        if not ly_do:
            continue

        pct_click = round((c3 - peak_c) / peak_c * 100) if peak_c > 0 else 0
        pct_imp = round((i3 - peak_i) / peak_i * 100) if peak_i > 0 else 0
        goi_y = (
            "Làm mới nội dung (Content Refresh): cập nhật số liệu / ví dụ mới, bổ sung đoạn trả lời các truy vấn "
            "đang mất hiển thị, kiểm tra lại meta description và tăng cường link nội bộ từ các bài Cluster liên quan."
        )
        item = {
            "path": p,
            "muc_do": muc or CANH_BAO,
            "clicks_1": c1, "clicks_2": c2, "clicks_3": c3,
            "imp_1": i1, "imp_2": i2, "imp_3": i3,
            "pos_1": pos1, "pos_2": pos2, "pos_3": pos3,
            "pct_clicks": pct_click,
            "pct_imp": pct_imp,
            "xu_huong_nhap": f"{c1} → {c2} → {c3} ({pct_click:+d}%)" if peak_c else f"{c1} → {c2} → {c3}",
            "xu_huong_hien_thi": f"{i1} → {i2} → {i3} ({pct_imp:+d}%)" if peak_i else f"{i1} → {i2} → {i3}",
            "xu_huong_vi_tri": f"{pos1:.1f} → {pos2:.1f} → {pos3:.1f}" if (pos1 and pos2 and pos3) else "–",
            "ly_do": " · ".join(ly_do),
            "goi_y": goi_y,
        }
        trang_decay.append(item)
        if bao_gom_en or _lang(p, cfg, crawl_run) == "vi":
            issues.append({
                "url": p,
                "muc_do": item["muc_do"],
                "nhom": "Suy giảm (Content Decay)",
                "ma": "gsc-content-decay",
                "mo_ta": f"Suy giảm nội dung qua 3 kỳ ({k_days} ngày/kỳ): {item['ly_do']}",
                "chi_tiet": f"Chu kỳ 1 ({k1[0]:%d/%m}–{k1[1]:%d/%m}) → Chu kỳ 2 ({k2[0]:%d/%m}–{k2[1]:%d/%m}) → "
                            f"Chu kỳ 3 ({k3[0]:%d/%m}–{k3[1]:%d/%m}).\nViệc nên làm: {goi_y}",
            })

    trang_decay.sort(key=lambda x: (0 if x["muc_do"] == LOI else 1, x["pct_clicks"], -x["imp_1"]))

    # Phân tích từ khoá suy giảm liên tiếp
    tk_decay = []
    all_qs = set(q1) | set(q2) | set(q3)
    for q in all_qs:
        d1 = q1.get(q, {"clicks": 0, "impressions": 0, "position": None, "top_page": ""})
        d2 = q2.get(q, {"clicks": 0, "impressions": 0, "position": None, "top_page": ""})
        d3 = q3.get(q, {"clicks": 0, "impressions": 0, "position": None, "top_page": ""})
        top_p = d3["top_page"] or d2["top_page"] or d1["top_page"]
        if not bao_gom_en and _lang(top_p, cfg, crawl_run) == "en":
            continue
        c1, c2, c3 = d1["clicks"], d2["clicks"], d3["clicks"]
        i1, i2, i3 = d1["impressions"], d2["impressions"], d3["impressions"]
        pos1, pos2, pos3 = d1["position"], d2["position"], d3["position"]
        peak_c, peak_i = max(c1, c2), max(i1, i2)
        if peak_c < 3 and peak_i < 25:
            continue
        ly_do_q = []
        if c1 >= 3 and c1 > c2 > c3 and c3 <= c1 * 0.65:
            ly_do_q.append(f"Nhấp giảm 3 kỳ ({c1} → {c2} → {c3})")
        elif i1 >= 25 and i1 > i2 > i3 and i3 <= i1 * 0.65:
            ly_do_q.append(f"Hiển thị giảm 3 kỳ ({i1} → {i2} → {i3})")
        dang_mo_rong_q = (i3 >= peak_i and c3 >= peak_c)
        if (
            pos1 and pos2 and pos3
            and pos1 < pos2 < pos3
            and (pos3 - pos1) >= 2.5
            and peak_i >= 20
            and i1 >= 10
            and not dang_mo_rong_q
        ):
            ly_do_q.append(f"Hạng tụt dần ({pos1:.1f} → {pos2:.1f} → {pos3:.1f})")
        if ly_do_q:
            tk_decay.append({
                "tu_khoa": q,
                "trang": top_p,
                "xu_huong_nhap": f"{c1} → {c2} → {c3}",
                "xu_huong_hien_thi": f"{i1} → {i2} → {i3}",
                "xu_huong_vi_tri": f"{pos1:.1f} → {pos2:.1f} → {pos3:.1f}" if (pos1 and pos2 and pos3) else "–",
                "ly_do": " · ".join(ly_do_q),
            })
    tk_decay.sort(key=lambda x: x["xu_huong_nhap"], reverse=True)

    return {
        "du_du_lieu": True,
        "so_ngay_ky": k_days,
        "ky_1": k1,
        "ky_2": k2,
        "ky_3": k3,
        "trang": trang_decay,
        "tu_khoa": tk_decay,
        "issues": issues,
    }
