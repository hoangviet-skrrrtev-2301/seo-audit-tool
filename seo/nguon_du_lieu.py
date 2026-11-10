"""Tình trạng từng NGUỒN DỮ LIỆU – mỗi nguồn trả một loại số, vào một lúc khác nhau:

  Quét website   công cụ tự đọc hdrmerge.com            mỗi sáng                     → có ngay
  Search Console Google: nhấp, hiển thị, vị trí          mỗi sáng lấy về              → trễ 2–3 ngày mới đủ số
  GA4            Google: phiên, sự kiện chính (cta_click) mỗi sáng lấy về              → có tới hôm qua
  PageSpeed      Google: tốc độ từng trang               trang chính / tuần, toàn bộ / tháng
  Index          Google URL Inspection                   mỗi tuần (mọi URL sitemap)

Dùng chung cho Tổng quan, Quét & lịch sử, Báo cáo – cùng 4 trạng thái (TRANG_THAI) để dễ nhìn, dễ so.
Chỉ đọc dữ liệu đã lưu trên máy.
"""
from datetime import date, datetime, timedelta

from . import store

TRANG_THAI = {"du": "🟢 Đủ", "dang_cap_nhat": "🟡 Đang cập nhật", "cu": "🔴 Cũ", "chua_co": "⚪ Chưa có"}
NGAY_CHUA_DU = 2          # giống seo/bao_cao.py: 2 ngày gần nhất của Search Console còn thiếu số


def _d(x):
    return date.fromisoformat(str(x)[:10]) if x else None


def _ngay(x):
    return _d(x).strftime("%d/%m") if x else "–"


def tinh_trang(today=None, site="live"):
    """→ list {ma, nguon, loai_so, lich, moc, trang_thai, ghi_chu} theo thứ tự cố định."""
    from .google_sync import status
    today = today or date.today()
    st_ = status()
    out = []

    # --- quét website
    runs = [r for r in store.list_runs(site=site, limit=50) if r["mode"] == "full"]
    r = runs[0] if runs else None
    age = (today - _d(r["started"])).days if r else None
    out.append({"ma": "quet", "nguon": "Quét website", "loai_so": "lỗi / cảnh báo trên trang, thay đổi giữa 2 lần quét",
                "lich": "mỗi sáng (công cụ tự đọc website)",
                "moc": f"{_ngay(r['started'])} {r['started'][11:16]} (#{r['id']})" if r else "–",
                "trang_thai": "chua_co" if not r else ("du" if age <= 1 else "cu"),
                "ghi_chu": "" if not r or age <= 1 else f"đã {age} ngày chưa quét – kiểm tra lịch tự động"})

    # --- Search Console
    g = st_.get("gsc")
    if g:
        last, luc = _d(g["den"]), _d(g["luc"])
        du = last - timedelta(days=NGAY_CHUA_DU)
        old = (today - luc).days > 1
        out.append({"ma": "gsc", "nguon": "Search Console", "loai_so": "lượt nhấp, hiển thị, CTR, vị trí, từ khoá",
                    "lich": "mỗi sáng · Google trễ 2–3 ngày", "moc": f"số đủ tới {du:%d/%m}",
                    "trang_thai": "cu" if old else "du",
                    "ghi_chu": (f"lấy lần cuối {luc:%d/%m} – kiểm tra lịch tự động" if old else
                                f"{_ngay(du + timedelta(days=1))} – {last:%d/%m} có số nhưng chưa đủ (bình thường)")})
    else:
        out.append({"ma": "gsc", "nguon": "Search Console", "loai_so": "lượt nhấp, hiển thị, CTR, vị trí, từ khoá",
                    "lich": "mỗi sáng", "moc": "–", "trang_thai": "chua_co", "ghi_chu": "chưa kết nối Google"})

    # --- GA4
    a = st_.get("ga4")
    if a:
        den = _d(a["den"])
        old = (today - den).days > 2
        out.append({"ma": "ga4", "nguon": "GA4", "loai_so": "phiên truy cập, sự kiện chính (cta_click), khách từ AI",
                    "lich": "mỗi sáng · có tới hôm qua", "moc": f"số tới {den:%d/%m}",
                    "trang_thai": "cu" if old else "du",
                    "ghi_chu": "kiểm tra lịch tự động" if old else "hôm qua có thể còn cộng thêm chút ít trong 24–48 giờ"})
    else:
        out.append({"ma": "ga4", "nguon": "GA4", "loai_so": "phiên truy cập, sự kiện chính (cta_click)",
                    "lich": "mỗi sáng", "moc": "–", "trang_thai": "chua_co", "ghi_chu": "chưa kết nối GA4"})

    # --- PageSpeed
    latest = {}
    for x in store.cwv_all_results(site):                      # mới → cũ
        if "loi" not in x:
            latest.setdefault((x["path"], x["thiet_bi"]), x)
    if latest:
        luc = sorted(str(x.get("_luc", ""))[:10] for x in latest.values())
        moi, cu_nhat = _d(luc[-1]), _d(luc[0])
        n_trang = len({k[0] for k in latest})
        old = (today - moi).days > 8
        out.append({"ma": "psi", "nguon": "PageSpeed (tốc độ)", "loai_so": "điểm tốc độ, LCP, CLS, INP từng trang",
                    "lich": "trang chính mỗi tuần · toàn bộ mỗi tháng", "moc": f"đo {moi:%d/%m} · {n_trang} trang",
                    "trang_thai": "cu" if old else "du",
                    "ghi_chu": ("lâu chưa đo – kiểm tra lịch tự động" if old else
                                f"trang đo lâu nhất: {cu_nhat:%d/%m}" if cu_nhat != moi else "")})
    else:
        out.append({"ma": "psi", "nguon": "PageSpeed (tốc độ)", "loai_so": "điểm tốc độ từng trang",
                    "lich": "mỗi tuần", "moc": "–", "trang_thai": "chua_co", "ghi_chu": "chưa đo lần nào"})

    # --- Index
    ir = store.list_google_runs("index", limit=1)
    if ir:
        k = _d(ir[0]["started"])
        old = (today - k).days > 8
        out.append({"ma": "index", "nguon": "Index (Google)", "loai_so": "trang nào Google đã / chưa index",
                    "lich": "mỗi tuần · URL mới: mỗi sáng", "moc": f"kiểm tra {k:%d/%m}",
                    "trang_thai": "cu" if old else "du", "ghi_chu": "lâu chưa kiểm tra – xem lịch tự động" if old else ""})
    else:
        out.append({"ma": "index", "nguon": "Index (Google)", "loai_so": "trang nào Google đã / chưa index",
                    "lich": "mỗi tuần", "moc": "–", "trang_thai": "chua_co", "ghi_chu": "chưa kiểm tra lần nào"})
    return out
