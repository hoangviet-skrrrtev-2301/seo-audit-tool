"""Báo cáo NGÀY / TUẦN / THÁNG – ảnh chụp cố định lưu trong seo.db (bảng bao_cao), xem lại bao lâu cũng đúng số lúc đó.

- Ngày  : sau lần quét toàn site trong ngày – vấn đề mới / đã hết, thay đổi nghiêm trọng, URL mới & index, lịch tự động
          có lỗi không, 1 dòng Search Console. Giữ 90 ngày.
- Tuần  : thứ Hai → Chủ nhật của tuần đã trọn, tạo ở lần chạy đầu tuần. Tháng: trọn tháng, tạo từ ngày 3.
          Search Console / GA4 so kỳ trước (tách VI / EN), trang tăng / giảm, bộ từ khoá, nhóm URL, vấn đề website mới /
          đã hết trong kỳ, index, tốc độ, "Việc nên làm". Tháng thêm số liệu GEO. Giữ mãi + giữ bản quét gắn với chúng.
- MỘT quy tắc cho số liệu Google: chỉ tính NGÀY ĐÃ ĐỦ SỐ LIỆU = trễ ≥ NGAY_CHUA_DU ngày so với ngày gần nhất có dữ liệu
  (Google trả số cho 1–2 ngày gần nhất nhưng còn thiếu – vd. 06/11 mới 13 hiển thị so với ~40 bình thường), và so với
  ĐÚNG SỐ NGÀY ĐÓ của kỳ trước (T2–T6 tuần này so T2–T6 tuần trước) → không bao giờ báo giảm giả vì thiếu ngày.
  Kỳ chưa đủ ngày = "đang cập nhật", tính lại mỗi sáng (ghi đè) cho tới khi đủ → "đã chốt", không đổi nữa.
  Sáng thứ Hai: đủ T2–T6 (5/7 ngày) · đủ cả tuần từ sáng thứ Tư. Tháng: sáng ngày 3 đã đủ cả tháng.
Chỉ đọc dữ liệu đã lưu trên máy – không gọi Google, không chạm website.
"""
import calendar
import json
from collections import Counter
from datetime import date, datetime, timedelta

from . import store
from .config import load_config

GIU_BAO_CAO_NGAY = 90          # người dùng chốt 07/11/2026
NGAY_CHUA_DU = 2               # 2 ngày gần nhất có dữ liệu Google còn thiếu số → chưa tính
THU_NGAN = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
TUAN_BU = 8                    # lần đầu: tạo bù báo cáo cho tối đa 8 tuần đã qua
LOAI_TEN = {"ngay": "Ngày", "tuan": "Tuần", "thang": "Tháng"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS bao_cao (
    id INTEGER PRIMARY KEY AUTOINCREMENT, loai TEXT, ky_tu TEXT, ky_den TEXT, tao_luc TEXT, cap_nhat TEXT,
    trang_thai TEXT, tom_tat TEXT, du_lieu TEXT, UNIQUE (loai, ky_tu)
);
"""


def _con():
    con = store.connect()
    con.executescript(SCHEMA)
    return con


def _now():
    return datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------- lưu / đọc
def luu(loai, a, b, trang_thai, tom_tat, du_lieu):
    with _con() as con:
        old = con.execute("SELECT tao_luc, du_lieu FROM bao_cao WHERE loai = ? AND ky_tu = ?", (loai, str(a))).fetchone()
        # Giữ lại nhận xét AI đã tạo (nếu bản mới chưa gán đè) để cập nhật số liệu buổi sáng không làm mất nhận xét
        if old and isinstance(du_lieu, dict) and "nhan_xet_ai" not in du_lieu:
            try:
                old_d = json.loads(old["du_lieu"]) if old["du_lieu"] else {}
                if isinstance(old_d, dict) and old_d.get("nhan_xet_ai"):
                    du_lieu = dict(du_lieu)
                    du_lieu["nhan_xet_ai"] = old_d["nhan_xet_ai"]
            except Exception:
                pass
        con.execute("INSERT OR REPLACE INTO bao_cao (id, loai, ky_tu, ky_den, tao_luc, cap_nhat, trang_thai, tom_tat, du_lieu) "
                    "VALUES ((SELECT id FROM bao_cao WHERE loai = ? AND ky_tu = ?), ?, ?, ?, ?, ?, ?, ?, ?)",
                    (loai, str(a), loai, str(a), str(b), old["tao_luc"] if old else _now(), _now(), trang_thai, tom_tat,
                     json.dumps(du_lieu, ensure_ascii=False, default=str)))


def cap_nhat_nhan_xet_ai(bc_id, nhan_xet):
    """Lưu (hoặc xoá khi nhan_xet=None) khối `nhan_xet_ai` vào bản ghi báo cáo `bc_id`."""
    with _con() as con:
        row = con.execute("SELECT du_lieu FROM bao_cao WHERE id = ?", (int(bc_id),)).fetchone()
        if not row:
            return False
        d = json.loads(row["du_lieu"]) if row["du_lieu"] else {}
        if nhan_xet:
            d["nhan_xet_ai"] = nhan_xet
        else:
            d.pop("nhan_xet_ai", None)
        con.execute("UPDATE bao_cao SET du_lieu = ?, cap_nhat = ? WHERE id = ?",
                    (json.dumps(d, ensure_ascii=False, default=str), _now(), int(bc_id)))
    return True


def danh_sach(loai=None):
    """Báo cáo mới → cũ (không kèm dữ liệu chi tiết)."""
    q = ("SELECT id, loai, ky_tu, ky_den, tao_luc, cap_nhat, trang_thai, tom_tat, "
         "json_extract(du_lieu, '$.nguon_ngan') nguon_ngan FROM bao_cao")
    args = ()
    if loai:
        q += f" WHERE loai IN ({','.join('?' * len(loai))})"
        args = tuple(loai)
    with _con() as con:
        return [dict(r) for r in con.execute(q + " ORDER BY ky_den DESC, CASE loai WHEN 'thang' THEN 0 WHEN 'tuan' "
                                                 "THEN 1 ELSE 2 END", args)]


def lay(bc_id):
    with _con() as con:
        r = con.execute("SELECT * FROM bao_cao WHERE id = ?", (bc_id,)).fetchone()
    if not r:
        return None
    out = dict(r)
    out["du_lieu"] = json.loads(out["du_lieu"])
    return out


def _co(loai, a):
    with _con() as con:
        r = con.execute("SELECT trang_thai FROM bao_cao WHERE loai = ? AND ky_tu = ?", (loai, str(a))).fetchone()
    return r["trang_thai"] if r else None


def don_bao_cao_ngay(today=None, giu=GIU_BAO_CAO_NGAY):
    """Xoá báo cáo ngày cũ hơn `giu` ngày → số bản đã xoá. Báo cáo tuần / tháng không bao giờ tự xoá."""
    cut = str((today or date.today()) - timedelta(days=giu))
    with _con() as con:
        return con.execute("DELETE FROM bao_cao WHERE loai = 'ngay' AND ky_den < ?", (cut,)).rowcount


def run_can_giu():
    """id bản quét mà báo cáo tuần / tháng dùng → không bị dọn theo quy tắc lưu trữ."""
    try:
        with _con() as con:
            rows = con.execute("SELECT du_lieu FROM bao_cao WHERE loai IN ('tuan', 'thang')").fetchall()
    except Exception:  # noqa: BLE001
        return set()
    out = set()
    for r in rows:
        q = (json.loads(r["du_lieu"]).get("quet") or {})
        out |= {x for x in (q.get("run_id"), q.get("run_truoc")) if x}
    return out


# ---------------------------------------------------------------- kỳ
def tuan_cua(d):
    """Thứ Hai → Chủ nhật chứa ngày d."""
    a = d - timedelta(days=d.weekday())
    return a, a + timedelta(days=6)


def thang_cua(d):
    a = d.replace(day=1)
    return a, a.replace(day=calendar.monthrange(a.year, a.month)[1])


def ky_truoc(loai, a, b):
    if loai == "tuan":
        return a - timedelta(days=7), b - timedelta(days=7)
    return thang_cua(a - timedelta(days=1))


def _lang(path, cfg=None):
    from .phan_loai import ngon_ngu
    return ngon_ngu(path or "/", cfg=cfg).upper()


def _runs_full():
    return [r for r in store.list_runs(site="live", limit=100000) if r["mode"] == "full"]   # mới → cũ


# ---------------------------------------------------------------- các phần dùng chung
def _phan_quet(run_moi, run_cu):
    """So 2 bản quét → loại vấn đề mới / đã hết + số lỗi / cảnh báo (bỏ vấn đề đã chấp nhận, giống Tổng quan)."""
    from . import van_de as vd
    if not run_moi:
        return None
    new = store.get_run(run_moi["id"])
    old = store.get_run(run_cu["id"]) if run_cu else None
    cur = vd.loc(new["issues"])
    prev = vd.loc(old["issues"]) if old else None
    types = vd.tong_hop(cur, prev)
    moi = [{"ten": t["ten"], "nhom": t["nhom"], "muc_do": t["muc_do"], "urls": t["moi"]} for t in types if t["moi"]]
    het = [{"ten": t["ten"], "nhom": t["nhom"], "urls": t["het"]} for t in types if t["het"]]
    dem = vd.dem_muc(cur)
    return {"run_id": new["id"], "run_luc": new["started"], "run_truoc": old["id"] if old else None,
            "run_truoc_luc": old["started"] if old else None, "so_url": len(new["pages"]),
            "dem": dem, "dem_truoc": vd.dem_muc(prev) if prev is not None else None,
            "moi": sorted(moi, key=lambda x: ("loi", "canh_bao", "thong_tin").index(x["muc_do"])), "het": het}


def _phan_google(cfg, cur, prev, last):
    """Search Console + GA4 của kỳ (đã lưu trên máy) – tổng, VI / EN, trang tăng / giảm, cơ hội, CTR thấp, cảnh báo."""
    from .google_data import analyze
    from .google_sync import build_data
    if not last or cur[0] > last:
        return None
    cur_ = (cur[0], min(cur[1], last))
    data = build_data(cfg, cur_, prev)
    an = analyze(data, cfg)
    t = an["tong"]
    ga = data.get("ga4") or {}

    def ga_sum(part, key, lang=None):
        rows = (ga.get(part) or {}).get("trang_dich_organic", [])
        return sum(r.get(key, 0) or 0 for r in rows if lang is None or _lang(r["landingPage"]) == lang)

    def kenh_sum(part, key):
        return sum(r.get(key, 0) or 0 for r in (ga.get(part) or {}).get("kenh", []))

    tong = {"cur": {**t["cur"], "phien": t.get("organic"), "su_kien": ga_sum("cur", "keyEvents"),
                    "su_kien_moi_nguon": kenh_sum("cur", "keyEvents"), "ai": t.get("ai")},
            "prev": {**t["prev"], "phien": t.get("organic_truoc"), "su_kien": ga_sum("prev", "keyEvents"),
                     "su_kien_moi_nguon": kenh_sum("prev", "keyEvents"), "ai": t.get("ai_truoc")}}
    ngon_ngu = {}
    for lang in ("VI", "EN"):
        ps = [p for p in an["pages"] if _lang(p["path"]) == lang]
        imp, imp0 = sum(p["impressions"] for p in ps), sum(p["impressions_truoc"] for p in ps)
        ngon_ngu[lang] = {
            "clicks": sum(p["clicks"] for p in ps), "clicks_truoc": sum(p["clicks_truoc"] for p in ps),
            "impressions": imp, "impressions_truoc": imp0,
            "position": (sum((p["position"] or 0) * p["impressions"] for p in ps) / imp) if imp else None,
            "phien": ga_sum("cur", "sessions", lang), "phien_truoc": ga_sum("prev", "sessions", lang),
            "su_kien": ga_sum("cur", "keyEvents", lang), "su_kien_truoc": ga_sum("prev", "keyEvents", lang)}
    pages = [{"path": p["path"], "clicks": p["clicks"], "clicks_truoc": p["clicks_truoc"],
              "chenh": p["clicks"] - p["clicks_truoc"], "position": p["position"], "position_truoc": p["position_truoc"]}
             for p in an["pages"]]
    tang = sorted([p for p in pages if p["chenh"] > 0], key=lambda p: -p["chenh"])[:5]
    giam = sorted([p for p in pages if p["chenh"] < 0], key=lambda p: p["chenh"])[:5]
    co_hoi = sorted([{"tu_khoa": k["tu_khoa"], "trang": k.get("trang_chinh") or "",
                      "position": k.get("vi_tri_trang") or k.get("position"),
                      "impressions": k.get("hien_thi_trang") or k.get("impressions")} for k in an["co_hoi"]],
                    key=lambda k: -(k["impressions"] or 0))[:8]
    ctr = [{"path": r["path"], "clicks": r["clicks"], "impressions": r["impressions"], "ky_vong": r["ky_vong"],
            "tu_khoa": r.get("tu_khoa", "")} for r in an["ctr_thap"][:8]]
    return {"ky": [str(cur_[0]), str(cur_[1])], "ky_truoc": [str(prev[0]), str(prev[1])], "tong": tong,
            "co_ky_truoc": t["co_ky_truoc"], "ngon_ngu": ngon_ngu, "tang": tang, "giam": giam,
            "co_hoi": co_hoi, "ctr_thap": ctr,
            "canh_bao": [i for i in an["issues"] if i["muc_do"] != "thong_tin"][:20]}


def _phan_tu_khoa(cur, prev):
    from . import thi_truong as tt
    from . import tu_khoa as tk
    out = []
    for bo in tk.list_sets():
        kws = tk.list_keywords(bo["id"])
        if not kws:
            continue
        rows = tk.stats(cur, prev, kws, bo["thi_truong"])
        al = [a for a in tk.alerts(rows) if a["ma"] != "tk-chua-co"]
        out.append({"ten": bo["ten"], "thi_truong": tt.ten(bo["thi_truong"]), "muc_tieu": bo["muc_tieu"],
                    "tom_tat": tk.tom_tat_bo(rows, bo["muc_tieu"]), "canh_bao": al[:10],
                    "tang": [{"tu_khoa": k["tu_khoa"], "truoc": k["prev"]["position"], "nay": k["cur"]["position"]}
                             for k in rows if k["cur"]["position"] and k["prev"].get("position")
                             and k["prev"]["position"] - k["cur"]["position"] >= 2][:10]})
    return out


def _phan_nhom_url(cur, prev):
    from . import theo_doi_url as tdu
    from . import thi_truong as tt
    out = []
    for g in tdu.list_groups():
        paths = tdu.list_urls(g["id"])
        if not paths:
            continue
        rows = tdu.stats(paths, cur, prev, g["thi_truong"])
        out.append({"ten": g["ten"], "thi_truong": tt.ten(g["thi_truong"]), "muc_tieu": g["muc_tieu"],
                    "chi_so_chinh": g.get("chi_so_chinh") or tdu.CHI_SO_MAC_DINH,
                    "tom_tat": tdu.tom_tat(rows, g["muc_tieu"]), "canh_bao": tdu.alerts(rows)[:10]})
    return out


def _phan_index(cfg, b):
    from . import url_moi
    from .google_data import index_issues
    out = {"chua_index": [], "kiem_luc": None,
           "qua_han": [r["path"] for r in url_moi.all_rows() if r["trang_thai"] == "qua_han"],
           "moi_index": [{"path": r["path"], "ngay": r["indexed_on"]} for r in url_moi.all_rows()
                         if r["indexed_on"] and r["indexed_on"] <= str(b)][:10]}
    runs = [r for r in store.list_google_runs("index", limit=50) if r["started"][:10] <= str(b)]
    if runs:
        irun = store.get_google_run(runs[0]["id"])
        out["kiem_luc"] = runs[0]["started"]
        out["chua_index"] = [{"url": i["url"], "mo_ta": i["mo_ta"], "muc_do": i["muc_do"]}
                             for i in index_issues(irun["data"], cfg) if i["muc_do"] != "thong_tin"][:20]
    return out


def _phan_toc_do(b):
    from .cwv import worst_rating
    latest = {}
    for x in store.cwv_all_results("live"):                      # mới → cũ
        if "loi" in x or str(x.get("_luc", ""))[:10] > str(b):
            continue
        latest.setdefault((x["path"], x["thiet_bi"]), x)
    if not latest:
        return None
    rt = {k: worst_rating(x) for k, x in latest.items()}
    c = Counter(rt.values())
    luc = sorted(str(x.get("_luc", ""))[:10] for x in latest.values())
    return {"tu": luc[0], "den": luc[-1], "so_luot": len(latest), "tot": c.get("tot", 0), "can_cai_thien": c.get("can_cai_thien", 0), "kem": c.get("kem", 0),
            "diem_thap_nhat": min((x.get("score") for x in latest.values() if x.get("score") is not None), default=None),
            "trang_kem": sorted({f"{p} ({'điện thoại' if d == 'mobile' else 'máy tính'})" for (p, d), r in rt.items()
                                 if r == "kem"})[:10]}


from .nguon_du_lieu import TRANG_THAI as TRANG_THAI_NGUON  # noqa: E402 – cùng nhãn ở Tổng quan / Quét / Báo cáo
TEN_NGAN = {"quet": "Quét", "gsc": "GSC", "ga4": "GA4", "psi": "Tốc độ", "index": "Index"}


def _ngay(x):
    return date.fromisoformat(str(x)[:10]).strftime("%d/%m") if x else ""


def _khoang(a, b):
    return _ngay(a) if str(a)[:10] == str(b)[:10] else f"{_ngay(a)} – {_ngay(b)}"


def _ga4_den():
    from .google_sync import status
    st_ = status().get("ga4")
    return date.fromisoformat(st_["den"]) if st_ else None


def _nguon_ngan(rows):
    return " · ".join(f"{TEN_NGAN[r['ma']]} {TRANG_THAI_NGUON[r['trang_thai']].split()[0]}" for r in rows)


def _nguon_ky(d, a, b):
    """Bảng 'Nguồn dữ liệu' của báo cáo tuần / tháng: mỗi nguồn – dữ liệu ngày nào – trạng thái – ghi chú."""
    rows = []
    q = d.get("quet")
    rows.append({"ma": "quet", "nguon": "Quét website (công cụ)", "ngay": _ngay(q["run_luc"]) if q else "",
                 "trang_thai": "du" if q else "chua_co",
                 "ghi_chu": (f"bản quét cuối kỳ #{q['run_id']}" + (f", so với #{q['run_truoc']}" if q.get("run_truoc") else ""))
                 if q else "chưa có bản quét trong kỳ (công cụ quét từ 05/11/2026)"})
    n, so_ngay = d.get("so_ngay_du") or 0, d.get("so_ngay")
    st_g = "chua_co" if not n else ("du" if n == so_ngay else "dang_cap_nhat")
    thieu = ""
    if n and n < so_ngay:
        t0 = a + timedelta(days=n)
        thieu = (f"{THU_NGAN[t0.weekday()]}–{THU_NGAN[b.weekday()]}" if d["loai"] == "tuan" else _khoang(t0, b))             + " chưa đủ số liệu, chưa tính – tự cập nhật mỗi sáng"
    ngay_g = _khoang(*d["ngay_du"]) + f" ({n}/{so_ngay} ngày)" if n else ""
    rows.append({"ma": "gsc", "nguon": "Search Console", "ngay": ngay_g, "trang_thai": st_g,
                 "ghi_chu": thieu or ("" if n else "chưa có ngày nào đủ số liệu")})
    ga4_den = _ga4_den()
    if not ga4_den or not n:
        st_a = "chua_co"
    elif st_g == "du" and ga4_den >= date.fromisoformat(d["ngay_du"][1]):
        st_a = "du"
    else:
        st_a = "dang_cap_nhat"
    rows.append({"ma": "ga4", "nguon": "GA4", "ngay": ngay_g if st_a != "chua_co" else "", "trang_thai": st_a,
                 "ghi_chu": ("cùng ngày với Search Console để so sánh được" if st_a == "du" else
                             "đang cập nhật cho khớp kỳ với Search Console – tự ghi đè phiên sau" if st_a == "dang_cap_nhat"
                             else "chưa có số liệu GA4")})
    td = d.get("toc_do")
    st_p = "chua_co" if not td else ("du" if td["den"] >= str(a) else "cu")
    rows.append({"ma": "psi", "nguon": "PageSpeed (tốc độ)", "ngay": _khoang(td["tu"], td["den"]) if td else "",
                 "trang_thai": st_p,
                 "ghi_chu": (f"lần đo mới nhất của từng trang, {td['so_luot']} lượt" if st_p == "du" else
                             "lần đo gần nhất trước kỳ – chưa đo lại trong kỳ" if td else "chưa đo lần nào")})
    ix = d.get("index") or {}
    k = ix.get("kiem_luc")
    st_i = "chua_co" if not k else ("du" if k[:10] >= str(a) else "cu")
    rows.append({"ma": "index", "nguon": "Index (Google URL Inspection)", "ngay": _ngay(k) if k else "", "trang_thai": st_i,
                 "ghi_chu": "lần kiểm tra mọi URL sitemap gần nhất" if st_i == "du" else
                 "lần kiểm tra gần nhất trước kỳ" if k else "chưa kiểm tra lần nào"})
    return rows


def _viec_nen_lam(d, cfg=None):
    """Danh sách việc ưu tiên rút ra từ báo cáo (tối đa 10).
    Khi tuỳ chọn `tam_gac_en` đang BẬT trên site song ngữ (vi_en), trang EN chỉ ghi nhận – không đưa vào việc cần làm.
    Khi `tam_gac_en` TẮT (hoặc site 1 ngôn ngữ), đưa đầy đủ cả trang EN vào việc cần làm."""
    from .phan_loai import tam_gac_en
    skip_en = tam_gac_en(cfg)

    def _is_main_lang(u):
        return not (skip_en and _lang(u, cfg=cfg) == "EN")

    viec = []

    def add(muc, text, chi_tiet=""):
        viec.append({"muc_do": muc, "viec": text, "chi_tiet": chi_tiet})
    q = d.get("quet") or {}
    for t in q.get("moi", []):
        if t["muc_do"] == "loi":
            add("loi", f"Sửa lỗi website mới: {t['ten']} ({len(t['urls'])} URL)", ", ".join(t["urls"][:5]))
    for i in (d.get("index") or {}).get("chua_index", []):
        if i["muc_do"] == "loi":
            add("loi", f"{i['url']}: {i['mo_ta']}", "Search Console → Kiểm tra URL → Yêu cầu lập chỉ mục")
    for p in (d.get("index") or {}).get("qua_han", [])[:3]:
        add("canh_bao", f"{p}: quá 14 ngày chưa index – yêu cầu lập chỉ mục + thêm link nội bộ")
    g = d.get("google") or {}
    for i in g.get("canh_bao", []):
        if i.get("ma") == "gsc-trang-giam" and _is_main_lang(i["url"]):
            add(i["muc_do"], f"{i['url']}: {i['mo_ta']}", "Xem Hồ sơ trang › Google + Lịch sử thay đổi")
    for bo in d.get("tu_khoa") or []:
        for a in bo["canh_bao"]:
            if a["ma"] in ("tk-tut", "tk-mat", "tk-sai-trang") and _is_main_lang(a["url"]):
                add("canh_bao", f"Bộ \"{bo['ten']}\": {a['mo_ta']}")
    for gr in d.get("nhom_url") or []:
        for a in gr["canh_bao"]:
            if _is_main_lang(a["url"]):
                add("canh_bao", f"Nhóm \"{gr['ten']}\" – {a['url']}: {a['mo_ta']}")
    for p in ((d.get("toc_do") or {}).get("trang_kem") or [])[:3]:
        add("canh_bao", f"Tốc độ Kém: {p} – xem gợi ý ở Tốc độ, sửa xong đo lại trang đó")
    for gv in (d.get("geo_viec") or [])[:4]:
        if gv.get("muc_do") in ("loi", "canh_bao") and _is_main_lang(gv.get("url", "/")):
            add(gv["muc_do"], f"[GEO] {gv['url']}: {gv['van_de']}", gv.get("hanh_dong", ""))
    for k in [k for k in g.get("co_hoi", []) if _is_main_lang(k["trang"])][:3]:
        add("thong_tin", f"Cơ hội lên top 10: \"{k['tu_khoa']}\" (vị trí {k['position']:.1f}) – {k['trang']}",
            "Bổ sung nội dung đúng ý tìm kiếm + thêm link nội bộ có chữ neo là từ khoá")
    for r in [r for r in g.get("ctr_thap", []) if _is_main_lang(r["path"])][:2]:
        add("thong_tin", f"CTR thấp: {r['path']} – viết lại meta description (giữ nguyên title SEO)")
    order = {"loi": 0, "canh_bao": 1, "thong_tin": 2}
    seen, out = set(), []
    for v in sorted(viec, key=lambda v: order[v["muc_do"]]):
        if v["viec"] not in seen:
            seen.add(v["viec"])
            out.append(v)
    return out[:10]


# ---------------------------------------------------------------- tạo báo cáo
def ngay_du(last):
    """Ngày cuối cùng đã đủ số liệu Google: ưu tiên ngày Google báo đã chốt thật sự (dataState='final' trong bảng
    dong_bo 'gsc_chot' khi đồng bộ thủ công hoặc tự động), nếu chưa có thì tính last - NGAY_CHUA_DU."""
    if not last:
        return None
    fallback = last - timedelta(days=NGAY_CHUA_DU)
    try:
        from .google_sync import status
        chot = (status().get("gsc_chot") or {}).get("den")
        if chot:
            d_chot = date.fromisoformat(chot)
            return min(last, max(fallback, d_chot))
    except Exception:  # noqa: BLE001
        pass
    return fallback


def tao_ky(loai, a, cfg=None, last=None, bo_qua_rong=False):
    """Báo cáo tuần (a = thứ Hai) / tháng (a = ngày 1) → (trạng thái, tóm tắt).
    bo_qua_rong: kỳ chưa có lượt hiển thị Google nào và chưa có bản quét → không lưu, trả (None, "")."""
    from .google_sync import data_bounds
    cfg = cfg or load_config()
    if last is None:
        _, last = data_bounds()
    a, b = (tuan_cua(a) if loai == "tuan" else thang_cua(a))
    pa, pb = ky_truoc(loai, a, b)
    runs = _runs_full()
    r_end = next((r for r in runs if r["started"][:10] <= str(b)), None)
    r_start = next((r for r in runs if r["started"][:10] < str(a)), None)
    if r_end and r_start is None:              # chưa có bản quét trước kỳ → so với bản đầu tiên trong kỳ
        trong_ky = [r for r in runs if str(a) <= r["started"][:10] <= str(b)]
        r_start = trong_ky[-1] if len(trong_ky) > 1 else None
    if r_start and r_end and r_start["id"] == r_end["id"]:
        r_start = None
    # chỉ tính ngày đã đủ số liệu, so với đúng số ngày đó của kỳ trước
    du = min(b, ngay_du(last)) if last else None
    so_ngay = (b - a).days + 1
    n = (du - a).days + 1 if du and du >= a else 0
    cur, prev = ((a, du), (pa, pa + timedelta(days=n - 1))) if n else (None, None)
    d = {"loai": loai, "ky": [str(a), str(b)], "ky_truoc": [str(pa), str(pb)],
         "du_lieu_google_den": str(last) if last else None,
         "ngay_du": [str(a), str(du)] if n else None, "so_ngay_du": n, "so_ngay": so_ngay,
         "so_voi": [str(prev[0]), str(prev[1])] if n else None,
         "google": _phan_google(cfg, cur, prev, last) if n else None,
         "tu_khoa": _phan_tu_khoa(cur, prev) if n else [],
         "nhom_url": _phan_nhom_url(cur, prev) if n else [],
         "quet": _phan_quet(r_end, r_start) if r_end and r_end["started"][:10] >= str(a - timedelta(days=7)) else None,
         "index": _phan_index(cfg, b), "toc_do": _phan_toc_do(b)}
    if loai == "thang":
        try:
            from . import geo
            gm_rep = geo.month_metrics(cfg, f"{a:%Y-%m}")
            d["geo"] = gm_rep.get("metrics")
            d["geo_viec"] = (gm_rep.get("viec_can_lam") or [])[:10]
        except Exception:  # noqa: BLE001
            d["geo"] = None
            d["geo_viec"] = []
    if bo_qua_rong and not d["quet"] and not ((d["google"] or {}).get("tong", {}).get("cur", {}).get("impressions")):
        return None, ""
    d["viec"] = _viec_nen_lam(d, cfg=cfg)
    d["nguon"] = _nguon_ky(d, a, b)
    d["nguon_ngan"] = _nguon_ngan(d["nguon"])
    chot = (n == so_ngay) and all(r["trang_thai"] != "dang_cap_nhat" for r in d["nguon"])
    g = d["google"]
    if g:
        c, p = g["tong"]["cur"], g["tong"]["prev"]
        tom = (f"{c['clicks']} nhấp ({c['clicks'] - p['clicks']:+d}) · {c['impressions']} hiển thị"
               + (f" · vị trí {c['position']:.1f}" if c["impressions"] else ""))
        if c.get("su_kien_moi_nguon"):
            tom += f" · {c['su_kien_moi_nguon']:.0f} sự kiện chính"
    else:
        tom = "Chưa có ngày nào đủ số liệu Google"
    if n and not chot:
        tom += f" · đủ {n}/{so_ngay} ngày" + (f" ({THU_NGAN[0]}–{THU_NGAN[du.weekday()]})" if loai == "tuan" else
                                             f" (tới {du:%d/%m})")
    tom += f" · {len(d['viec'])} việc nên làm"
    luu(loai, a, b, "da_chot" if chot else "tam_tinh", tom, d)
    return ("da_chot" if chot else "tam_tinh"), tom


def cho_phep_tao_bu_ngay(cfg=None) -> bool:
    """Kiểm tra cài đặt có cho phép tự động tạo bù Báo cáo Ngày cho những ngày tắt máy không (mặc định True)."""
    from . import tu_dong
    cfg = cfg if isinstance(cfg, dict) else load_config()
    return bool(tu_dong.get_lich_config(cfg).get("tao_bu_bao_cao_ngay", True))


def tao_ngay(day, cfg=None, cho_phep_bu=False):
    """Báo cáo ngày từ bản quét toàn site MỚI NHẤT của ngày đó → tóm tắt, hoặc None nếu ngày đó không quét.
    Khi `cho_phep_bu=True`: nếu ngày `day` không có bản quét (do tắt máy) nhưng đã có bản quét ở các ngày trước đó,
    tự động tạo bù Báo cáo Ngày cho `day` (tổng hợp đủ số liệu GA4 & Search Console của ngày liền trước và giữ
    trạng thái website theo bản quét gần nhất trước đó)."""
    from . import url_moi
    from .core import compare_runs
    from .google_sync import _con as gcon, _gsc_period, data_bounds
    from . import tu_dong
    runs = _runs_full()
    r = next((x for x in runs if x["started"][:10] == str(day)), None)
    la_tao_bu = False
    if not r:
        if not cho_phep_bu:
            return None
        r = next((x for x in runs if x["started"][:10] < str(day)), None)
        if not r:
            return None
        la_tao_bu = True
    # so với bản quét cuối cùng của NGÀY TRƯỚC (không so 2 lần quét trong cùng một ngày; ngày tạo bù giữ nguyên bản quét r)
    prev = r if la_tao_bu else next((x for x in runs if x["started"][:10] < str(day)), None)
    quet = _phan_quet(r, prev)
    if quet and la_tao_bu:
        quet["tao_bu"] = True
    nghiem = []
    if prev and not la_tao_bu:
        changes, _, _ = compare_runs(prev["id"], r["id"])
        nghiem = [{"url": c["url"], "loai": c["loai"], "truoc": c.get("truoc", ""), "sau": c.get("sau", "")}
                  for c in changes if c["muc_do"] == "nghiem_trong"][:20]
    um = url_moi.all_rows()
    url = {"moi": [x["path"] for x in um if x["first_seen"] == str(day)],
           "vua_index": [x["path"] for x in um if x["indexed_on"] == str(day)],
           "qua_han": [x["path"] for x in um if x["trang_thai"] == "qua_han"
                       and (not x.get("first_seen") or x["first_seen"] <= str(day))]}
    loi_chay = []
    for e in tu_dong.history(limit=60):
        if e["bat_dau"][:10] == str(day):
            loi_chay += [{"ten": v["ten"], "loi": v.get("loi_chay", "")} for v in e["viec"] if v.get("ket_qua") == "loi"]
    # Google trong báo cáo ngày: thống kê dữ liệu của NGÀY TRƯỚC ĐÓ (hom_qua = day - 1) cho cả GA4 và Search Console.
    # Khi dữ liệu ngày hôm qua còn đang cập nhật (do Google trả chậm 1–3 ngày), đánh dấu 'tam_tinh' (Đang cập nhật);
    # ở các phiên chạy định kỳ hôm sau / hôm sau nữa (hoặc khi người dùng bấm cập nhật thủ công chiều/tối cùng ngày),
    # khi có đủ dữ liệu sẽ tự động ghi đè tại chỗ (không tạo bản mới) và chuyển sang 'da_chot' (Đã chốt).
    google = None
    _, last = data_bounds()
    ga4_den = _ga4_den()
    hom_qua = day - timedelta(days=1)
    gsc_du = bool(last and ngay_du(last) >= hom_qua)
    with gcon() as con:
        def ga4_ngay(dd):
            r_ = con.execute("SELECT SUM(sessions) s, SUM(key_events) k FROM ga4_ngay WHERE kieu = 'kenh' AND date = ?",
                             (str(dd),)).fetchone()
            o_ = con.execute("SELECT SUM(sessions) s FROM ga4_ngay WHERE kieu = 'kenh' AND date = ? AND a = 'Organic Search'",
                             (str(dd),)).fetchone()
            return {"phien": r_["s"], "su_kien": r_["k"], "phien_google": o_["s"]}
        ga = ga4_ngay(hom_qua)
        google = {"ga4_ngay": str(hom_qua), "ga4": ga if ga["phien"] is not None else None,
                  "ga4_tuan_truoc": ga4_ngay(hom_qua - timedelta(days=7))}
        if last:
            t_hq = _gsc_period(con, hom_qua, hom_qua, full=False)["tong"][0]
            if gsc_du or t_hq["impressions"] > 0:
                gd = hom_qua
                t = t_hq
            else:
                gd = min(ngay_du(last), hom_qua)
                t = _gsc_period(con, gd, gd, full=False)["tong"][0]
            t0 = _gsc_period(con, gd - timedelta(days=7), gd - timedelta(days=7), full=False)["tong"][0]
            google.update(ngay=str(gd), ngay_muc_tieu=str(hom_qua), du_ngay_truoc=gsc_du,
                          clicks=t["clicks"], impressions=t["impressions"],
                          clicks_tuan_truoc=t0["clicks"], impressions_tuan_truoc=t0["impressions"])
    d = {"loai": "ngay", "ky": [str(day), str(day)], "tao_bu": la_tao_bu, "quet": quet, "nghiem_trong": nghiem,
         "url_moi": url, "loi_chay": loi_chay, "google": google}
    n_moi = sum(len(t["urls"]) for t in quet["moi"]) if quet else 0
    n_het = sum(len(t["urls"]) for t in quet["het"]) if quet else 0
    d["co_thay_doi"] = bool(n_moi or n_het or nghiem or url["moi"] or url["vua_index"] or loi_chay)
    g = google or {}
    co_ga4_cfg = bool(ga4_den is not None)
    if not g.get("ga4"):
        if co_ga4_cfg and (ga4_den < hom_qua or not gsc_du):
            st_ga4 = "dang_cap_nhat"
            ghi_ga4 = f"ngày {_ngay(hom_qua)} đang cập nhật từ GA4 – tự ghi đè phiên sau"
        else:
            st_ga4 = "chua_co"
            ghi_ga4 = f"chưa có số liệu GA4 ngày {_ngay(hom_qua)}" if co_ga4_cfg else "chưa kết nối GA4"
    elif (ga4_den and ga4_den > hom_qua) or gsc_du:
        st_ga4, ghi_ga4 = "du", f"dữ liệu ngày {_ngay(hom_qua)} đã chốt đầy đủ"
    else:
        st_ga4 = "dang_cap_nhat"
        ghi_ga4 = f"ngày {_ngay(hom_qua)} đang cập nhật – GA4 có thể còn cộng thêm trong 24–48 giờ, tự ghi đè phiên sau"
    if not g.get("ngay"):
        st_gsc, ghi_gsc = "chua_co", "chưa có số liệu"
    elif gsc_du:
        st_gsc, ghi_gsc = "du", f"dữ liệu ngày {_ngay(hom_qua)} đã chốt đầy đủ"
    else:
        st_gsc = "dang_cap_nhat"
        ghi_gsc = (f"ngày {_ngay(hom_qua)} đang cập nhật – tự ghi đè khi Google trả đủ"
                   if g.get("ngay") == str(hom_qua) else
                   f"tạm hiển thị ngày {_ngay(g.get('ngay'))} đã đủ – ngày {_ngay(hom_qua)} đang cập nhật, tự ghi đè phiên sau")
    if la_tao_bu:
        nguon_quet_row = {
            "ma": "quet",
            "nguon": "Quét website (công cụ)",
            "ngay": f"{_ngay(r['started'])} (bù #{r['id']})",
            "trang_thai": "du",
            "ghi_chu": (f"ngày {_ngay(day)} tắt máy không quét mới – giữ trạng thái từ bản quét #{r['id']} "
                        f"({_ngay(r['started'])} {r['started'][11:16]})"),
        }
    else:
        nguon_quet_row = {
            "ma": "quet",
            "nguon": "Quét website (công cụ)",
            "ngay": f"{_ngay(r['started'])} {r['started'][11:16]}",
            "trang_thai": "du",
            "ghi_chu": f"bản quét #{r['id']}" + (f", so với #{prev['id']} ({_ngay(prev['started'])})" if prev
                                                 else ", lần quét đầu tiên"),
        }
    d["nguon"] = [
        nguon_quet_row,
        {"ma": "ga4", "nguon": "GA4", "ngay": _ngay(g.get("ga4_ngay")) if g.get("ga4") else "",
         "trang_thai": st_ga4, "ghi_chu": ghi_ga4},
        {"ma": "gsc", "nguon": "Search Console", "ngay": _ngay(g.get("ngay")) if g.get("ngay") else "",
         "trang_thai": st_gsc, "ghi_chu": ghi_gsc}]
    d["nguon_ngan"] = _nguon_ngan(d["nguon"])
    chot_ngay = all(x["trang_thai"] != "dang_cap_nhat" for x in d["nguon"])
    st_bc = "da_chot" if chot_ngay else "tam_tinh"
    if la_tao_bu:
        gg_parts = []
        if g.get("ga4") and g["ga4"].get("phien") is not None:
            gg_parts.append(f"GA4 {_ngay(hom_qua)}: {int(round(g['ga4']['phien'] or 0))} phiên")
        if g.get("ngay") and g.get("clicks") is not None:
            gg_parts.append(f"GSC {_ngay(g['ngay'])}: {int(g['clicks'] or 0)} nhấp, {int(g['impressions'] or 0)} hiển thị")
        gg_txt = (" · " + " · ".join(gg_parts)) if gg_parts else ""
        tom = (f"Tạo bù (ngày tắt máy · dùng Quét #{quet['run_id']} ngày {_ngay(r['started'])}): "
               f"{quet['so_url']} URL · {quet['dem']['loi']} lỗi · {quet['dem']['canh_bao']} cảnh báo{gg_txt}")
    else:
        tom = (f"Quét #{quet['run_id']}: {quet['so_url']} URL · {quet['dem']['loi']} lỗi · {quet['dem']['canh_bao']} cảnh báo"
               + (f" · {n_moi} vấn đề mới · {n_het} đã hết" if (n_moi or n_het) else "")
               + (f" · {len(nghiem)} thay đổi nghiêm trọng" if nghiem else "")
               + (f" · {len(url['moi'])} URL mới" if url["moi"] else "")
               + (f" · {len(loi_chay)} việc tự động lỗi" if loi_chay else "")
               + ("" if d["co_thay_doi"] else (" · lần quét đầu tiên" if not prev else " · không có thay đổi")))
    luu("ngay", day, day, st_bc, tom, d)
    return tom


def _ky_can_cap_nhat_lai(loai, today):
    """Các kỳ báo cáo đang ở trạng thái 'tam_tinh' (hoặc báo cáo ngày gần đây còn nguồn đang cập nhật / mới có bù GA4)
    cần được tính lại và ghi đè tại chỗ khi dữ liệu GA4/GSC về đủ."""
    from .google_sync import _con as gcon
    out = set()
    cut7 = str(today - timedelta(days=7))
    cut30 = str(today - timedelta(days=30))
    dates_with_ga4 = set()
    if loai == "ngay":
        try:
            with gcon() as gc_:
                dates_with_ga4 = {
                    r["date"] for r in gc_.execute(
                        "SELECT DISTINCT date FROM ga4_ngay WHERE kieu = 'kenh' AND date >= ?", (cut30,)
                    )
                }
        except Exception:  # noqa: BLE001
            pass
    with _con() as con:
        for r in con.execute("SELECT ky_tu, trang_thai, du_lieu FROM bao_cao WHERE loai = ?", (loai,)):
            if r["trang_thai"] == "tam_tinh":
                out.add(date.fromisoformat(r["ky_tu"]))
            elif loai == "ngay" and r["ky_tu"] >= cut30:
                try:
                    dl = json.loads(r["du_lieu"] or "{}")
                    hq = str(date.fromisoformat(r["ky_tu"]) - timedelta(days=1))
                    g = dl.get("google") or {}
                    ng = dl.get("nguon") or []
                    if r["ky_tu"] >= cut7 and (
                        any(x.get("trang_thai") == "dang_cap_nhat" for x in ng)
                        or (g.get("ngay") and g.get("ngay") != hq)
                    ):
                        out.add(date.fromisoformat(r["ky_tu"]))
                    elif not g.get("ga4") and hq in dates_with_ga4:
                        out.add(date.fromisoformat(r["ky_tu"]))
                except Exception:  # noqa: BLE001
                    pass
    return sorted(out)


def cap_nhat(today=None, log=print, cfg=None, tu_dong_chay=False):
    """Gọi sau mỗi lần chạy tự động (và nút "Cập nhật báo cáo"): tạo báo cáo hôm nay, kiểm tra & ghi đè các báo cáo
    ngày / tuần / tháng đang cập nhật ('tam_tinh') khi dữ liệu GA4/GSC đã về đủ (không tạo bản mới), tạo bù lần đầu,
    dọn báo cáo ngày quá 90 ngày. → danh sách việc đã làm.
    Khi `tu_dong_chay=True`: tôn trọng cấu hình bật/tắt từng loại báo cáo và thứ/ngày tạo báo cáo trong `lich_tu_dong`."""
    from . import tu_dong
    from .google_sync import data_bounds
    today = today or date.today()
    cfg = cfg if isinstance(cfg, dict) else load_config()
    lich = tu_dong.get_lich_config(cfg)
    if tu_dong_chay and lich["che_do"] == "tat":
        return []
    do_ngay = True if not tu_dong_chay else bool(lich.get("bao_cao_ngay", True))
    do_tuan = True if not tu_dong_chay else bool(lich.get("bao_cao_tuan", True))
    do_thang = True if not tu_dong_chay else bool(lich.get("bao_cao_thang", True))
    is_custom_auto = bool(tu_dong_chay and lich["che_do"] == "tuy_chinh")

    first, last = data_bounds()
    done = []
    lan_dau = not danh_sach()
    cho_bu = cho_phep_tao_bu_ngay(cfg)
    # ngày: hôm nay + các ngày gần đây còn đang cập nhật dữ liệu GA4/GSC (ghi đè tại chỗ, không tạo bản mới)
    # + tự động tạo bù cho các ngày tắt máy (nếu bật `tao_bu_bao_cao_ngay`)
    if do_ngay:
        if not cho_bu:
            with _con() as con:
                n_xoa_bu = con.execute(
                    "DELETE FROM bao_cao WHERE loai = 'ngay' AND json_extract(du_lieu, '$.tao_bu') = 1"
                ).rowcount
            if n_xoa_bu:
                done.append(f"ẩn {n_xoa_bu} báo cáo ngày tạo bù")
        cut_date = today - timedelta(days=GIU_BAO_CAO_NGAY)
        cut = str(cut_date)
        runs_all = _runs_full()
        scan_days = {date.fromisoformat(r["started"][:10]) for r in runs_all if cut <= r["started"][:10] <= str(today)}
        with _con() as con:
            existing_ngay = {
                date.fromisoformat(r["ky_tu"]): bool(r["is_bu"])
                for r in con.execute(
                    "SELECT ky_tu, json_extract(du_lieu, '$.tao_bu') is_bu FROM bao_cao WHERE loai = 'ngay'"
                )
            }
        if lan_dau:
            days_set = set(scan_days)
        else:
            days_set = {today, *_ky_can_cap_nhat_lai("ngay", today)}
            for sd in scan_days:
                if sd not in existing_ngay or existing_ngay.get(sd):
                    days_set.add(sd)
        if cho_bu and runs_all:
            first_run_d = min(date.fromisoformat(r["started"][:10]) for r in runs_all)
            d_cur = max(first_run_d, cut_date)
            while d_cur < today:
                if d_cur not in existing_ngay:
                    days_set.add(d_cur)
                d_cur += timedelta(days=1)
        for dd in sorted(days_set):
            allow_bu_dd = bool(cho_bu and dd < today and dd not in scan_days)
            if tao_ngay(dd, cfg, cho_phep_bu=allow_bu_dd):
                st_d = _co("ngay", dd)
                sfx_bu = " (tạo bù)" if allow_bu_dd else ""
                done.append(f"ngày {dd:%d/%m}{sfx_bu}" + (" (đang cập nhật)" if st_d == "tam_tinh" else ""))
    # tuần: tuần đã trọn gần nhất + mọi tuần còn 'tam_tinh' (+ bù lần đầu)
    if do_tuan:
        tuan_nay, _ = tuan_cua(today)
        thu_bc_tuan = int(lich.get("thu_bao_cao_tuan", 2) or 0)
        if is_custom_auto and not lan_dau and today.weekday() < thu_bc_tuan:
            # Chờ tới đúng thứ chỉ định trong tuần mới khởi tạo báo cáo tuần vừa qua (vẫn cập nhật các tuần cũ đang tam_tinh)
            w_set = set(_ky_can_cap_nhat_lai("tuan", today))
            prev_2w = tuan_nay - timedelta(days=14)
            if _co("tuan", prev_2w) is None:
                w_set.add(prev_2w)
        else:
            w_set = {tuan_nay - timedelta(days=7 * i) for i in range(1, (TUAN_BU if lan_dau else 1) + 1)}
            w_set |= set(_ky_can_cap_nhat_lai("tuan", today))
        for a in sorted(w_set, reverse=True):
            if first and a + timedelta(days=6) < first:
                continue
            if _co("tuan", a) != "da_chot":
                st_, _ = tao_ky("tuan", a, cfg, last, bo_qua_rong=lan_dau)
                if st_ is None:
                    continue
                done.append(f"tuần {a:%d/%m}" + (" (tạm tính)" if st_ == "tam_tinh" else ""))
    # tháng: tháng vừa trọn + mọi tháng còn 'tam_tinh'
    if do_thang:
        m_a, _ = thang_cua(thang_cua(today)[0] - timedelta(days=1))          # tháng trước
        ngay_bc_thang = int(lich.get("ngay_bao_cao_thang", 3) or 1) if is_custom_auto else 1
        m_set = (
            {m_a, *_ky_can_cap_nhat_lai("thang", today)}
            if (today.day >= ngay_bc_thang or lan_dau)
            else set(_ky_can_cap_nhat_lai("thang", today))
        )
        if lan_dau and first:
            x = m_a
            while True:
                x, _ = thang_cua(x - timedelta(days=1))
                if thang_cua(x)[1] < first:
                    break
                m_set.add(x)
        for a in sorted(m_set, reverse=True):
            if first and thang_cua(a)[1] < first:
                continue
            if _co("thang", a) != "da_chot":
                st_, _ = tao_ky("thang", a, cfg, last, bo_qua_rong=lan_dau)
                if st_ is None:
                    continue
                done.append(f"tháng {a:%m/%Y}" + (" (tạm tính)" if st_ == "tam_tinh" else ""))
    n = don_bao_cao_ngay(today)
    if n:
        done.append(f"dọn {n} báo cáo ngày quá {GIU_BAO_CAO_NGAY} ngày")
    if done and log:
        log("Báo cáo: " + ", ".join(done))
    return done
