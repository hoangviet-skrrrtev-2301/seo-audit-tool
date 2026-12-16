"""Tóm tắt Báo cáo Tuần / Tháng & Nhận xét điều hành bằng Gemini AI (1 lượt gọi / báo cáo, lưu cache vào seo.db).

Tái sử dụng kết nối Gemini API (Header x-goog-api-key, fallback model 404, ẩn key trong lỗi) từ `seo.search_intent`.
"""
import json
import re
from datetime import datetime

from . import bao_cao as bc
from . import search_intent as si
from .config import load_config


def _extract_json_object(text: str) -> dict:
    """Trích object JSON từ phản hồi Gemini (hỗ trợ cả trường hợp bọc trong ```json ... ```)."""
    s = (text or "").strip()
    if not s:
        return {}
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", s, flags=re.S)
    if m:
        s = m.group(1).strip()
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    i = s.find("{")
    j = s.rfind("}")
    if i != -1 and j > i:
        try:
            obj = json.loads(s[i : j + 1])
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return {}


def _clean_list(val, max_items: int = 4) -> list[str]:
    if not isinstance(val, list):
        return []
    out = []
    for x in val:
        t = str(x or "").strip()
        if t and t not in out:
            out.append(t[:320])
        if len(out) >= max_items:
            break
    return out


def trich_du_lieu_tom_tat(rep: dict, cfg=None) -> dict:
    """Rút gọn dữ liệu cốt lõi của 1 báo cáo Tuần / Tháng thành JSON gọn để gửi Gemini (tốn rất ít token)."""
    cfg = cfg if cfg is not None else load_config()
    d = rep.get("du_lieu") or {}
    live_cfg = (cfg.get("sites") or {}).get("live") or {}
    site_ten = (live_cfg.get("ten") or live_cfg.get("base") or "Website").strip()
    site_base = (live_cfg.get("base") or "").strip()

    payload = {
        "website": site_ten,
        "domain": site_base,
        "loai_bao_cao": bc.LOAI_TEN.get(rep.get("loai"), rep.get("loai") or ""),
        "ky_tu": rep.get("ky_tu"),
        "ky_den": rep.get("ky_den"),
        "trang_thai_so_lieu": "Đang cập nhật (chưa chốt đủ ngày)" if rep.get("trang_thai") == "tam_tinh" else "Đã chốt đủ số liệu",
        "tam_gac_en": bool(cfg.get("tam_gac_en")),
    }

    g = d.get("google") or {}
    if g and isinstance(g.get("tong"), dict):
        cur = g["tong"].get("cur") or {}
        prev = g["tong"].get("prev") or {}
        payload["google"] = {
            "ngay_du_gsc": g.get("khoang") or f"{rep.get('ky_tu')} -> {rep.get('ky_den')}",
            "gsc_clicks": {"ky_nay": cur.get("clicks"), "ky_truoc": prev.get("clicks")},
            "gsc_impressions": {"ky_nay": cur.get("impressions"), "ky_truoc": prev.get("impressions")},
            "gsc_ctr_pct": {
                "ky_nay": round((cur.get("ctr") or 0) * 100, 2),
                "ky_truoc": round((prev.get("ctr") or 0) * 100, 2),
            },
            "gsc_vi_tri_tb": {
                "ky_nay": round(cur["position"], 1) if cur.get("position") else None,
                "ky_truoc": round(prev["position"], 1) if prev.get("position") else None,
            },
            "ga4_phien_google": {"ky_nay": cur.get("phien"), "ky_truoc": prev.get("phien")},
            "ga4_su_kien_chinh": {"ky_nay": cur.get("su_kien_moi_nguon"), "ky_truoc": prev.get("su_kien_moi_nguon")},
            "ga4_ai_phien": {"ky_nay": cur.get("ai"), "ky_truoc": prev.get("ai")},
            "top_trang_tang": [
                {"url": x.get("path"), "clicks_truoc": x.get("clicks_truoc"), "clicks_nay": x.get("clicks")}
                for x in (g.get("tang") or [])[:5]
            ],
            "top_trang_giam": [
                {"url": x.get("path"), "clicks_truoc": x.get("clicks_truoc"), "clicks_nay": x.get("clicks")}
                for x in (g.get("giam") or [])[:5]
            ],
            "top_tu_khoa_tang": [
                {"tu_khoa": x.get("query"), "clicks_truoc": x.get("clicks_truoc"), "clicks_nay": x.get("clicks")}
                for x in (g.get("tk_tang") or [])[:5]
            ],
            "top_tu_khoa_tut": [
                {"tu_khoa": x.get("query"), "vi_tri_truoc": x.get("pos_truoc"), "vi_tri_nay": x.get("pos")}
                for x in (g.get("tk_tut") or [])[:5]
            ],
        }

    q = d.get("quet") or {}
    if q:
        dem = q.get("dem") or {}
        dem0 = q.get("dem_truoc") or {}
        payload["website_ky_thuat"] = {
            "so_url": q.get("so_url"),
            "loi_do": {"ky_nay": dem.get("loi"), "ky_truoc": dem0.get("loi")},
            "canh_bao": {"ky_nay": dem.get("canh_bao"), "ky_truoc": dem0.get("canh_bao")},
            "van_de_moi": [{"ten": x.get("ten"), "so_url": len(x.get("urls") or [])} for x in (q.get("moi") or [])[:5]],
            "van_de_da_het": [{"ten": x.get("ten"), "so_url": len(x.get("urls") or [])} for x in (q.get("het") or [])[:5]],
        }

    idx = d.get("index") or {}
    if idx:
        payload["index"] = {
            "tong": idx.get("tong"),
            "da_index": idx.get("da_index"),
            "chua_index": idx.get("chua_index"),
        }

    cwv = d.get("toc_do") or {}
    if cwv:
        payload["toc_do_cwv"] = {
            "tot": cwv.get("tot"),
            "can_cai_thien": cwv.get("can_cai_thien"),
            "kem": cwv.get("kem"),
        }

    viec = d.get("viec") or []
    if viec:
        payload["viec_uu_tien_hien_tai"] = [
            {"muc_do": v.get("muc_do"), "viec": v.get("viec"), "chi_tiet": (v.get("chi_tiet") or "")[:140]}
            for v in viec[:6]
        ]

    return payload


def _tao_prompt(data_compact: dict) -> str:
    quy_tac = [
        "Viết hoàn toàn bằng tiếng Việt tự nhiên, súc tích, đúng phong cách báo cáo điều hành cho lãnh đạo / chuyên gia SEO.",
        "Chỉ dựa trên số liệu thật có trong JSON; KHÔNG bịa đặt số liệu hay URL không có trong dữ liệu.",
        "Nếu trạng thái báo cáo là 'Đang cập nhật', hãy nhắc ngắn gọn ở cuối kết luận rằng số liệu Google vẫn đang tiếp tục chốt.",
        "TUYỆT ĐỐI KHÔNG đề xuất đổi Title SEO hoặc đổi đường dẫn URL (đây là nguyên tắc cố định của dự án).",
    ]
    if data_compact.get("tam_gac_en"):
        quy_tac.append("Bản tiếng Anh (/en/) hiện đang tạm gác: không đưa việc sửa trang /en/ vào danh sách 3 việc ưu tiên.")

    schema_txt = (
        '{\n'
        '  "ket_luan": "1-2 câu tổng kết ngắn gọn nhất bức tranh SEO của kỳ này (có dẫn con số chính).",\n'
        '  "diem_sang": ["tối đa 3 gạch đầu dòng về điểm tích cực / tăng trưởng nổi bật"],\n'
        '  "rui_ro": ["tối đa 3 gạch đầu dòng về sụt giảm / vấn đề kỹ thuật / rủi ro cần chú ý"],\n'
        '  "uu_tien": ["đúng 3 việc cụ thể, hành động được ngay trong kỳ tới"]\n'
        '}'
    )
    return (
        "Bạn là chuyên gia SEO cấp cao đang viết phần Tóm tắt điều hành (Executive Summary) cho báo cáo SEO định kỳ.\n\n"
        "Quy tắc bắt buộc:\n- " + "\n- ".join(quy_tac) + "\n\n"
        "Hãy trả về DUY NHẤT một object JSON hợp lệ đúng cấu trúc sau (không thêm văn bản ngoài JSON):\n"
        f"{schema_txt}\n\n"
        "Dữ liệu báo cáo:\n"
        + json.dumps(data_compact, ensure_ascii=False)
    )


def tao_nhan_xet_bao_cao(
    rep: dict,
    cfg=None,
    api_key: str = None,
    model: str = None,
    luu_db: bool = True,
    session=None,
) -> dict:
    """Gọi Gemini AI (đúng 1 lượt gọi) để tạo Tóm tắt & Nhận xét điều hành cho báo cáo Tuần / Tháng.

    Trả về: `{"ok": bool, "nhan_xet": dict | None, "model": str, "loi": str}`.
    """
    cfg = cfg if cfg is not None else load_config()
    key = (api_key if api_key is not None else si.lay_gemini_key()).strip()
    chosen = (model or si.lay_gemini_model(cfg)).strip() or si.DEFAULT_GEMINI_MODEL
    if not key:
        return {
            "ok": False,
            "nhan_xet": None,
            "model": chosen,
            "loi": "Chưa cấu hình GEMINI_API_KEY trong file .env (vào Cài đặt › Ngưỡng & Google để nhập).",
        }

    compact = trich_du_lieu_tom_tat(rep, cfg=cfg)
    prompt = _tao_prompt(compact)
    candidates = [chosen] + [m for m in si.GEMINI_SUGGESTED_MODELS if m != chosen]
    last_err = ""
    used_model = chosen
    raw_text = None

    for m in candidates:
        txt, code, err = si._goi_gemini_raw(prompt, key, m, timeout=45, session=session)
        if code == 200 and txt is not None:
            used_model = m
            raw_text = txt
            break
        last_err = err
        if code != 404:
            break

    if raw_text is None:
        return {
            "ok": False,
            "nhan_xet": None,
            "model": used_model,
            "loi": si.sanitize_ai_error(last_err or "Không nhận được phản hồi từ Gemini AI.", key),
        }

    obj = _extract_json_object(raw_text)
    ket_luan = str(obj.get("ket_luan") or "").strip()[:600]
    diem_sang = _clean_list(obj.get("diem_sang"), max_items=4)
    rui_ro = _clean_list(obj.get("rui_ro"), max_items=4)
    uu_tien = _clean_list(obj.get("uu_tien"), max_items=4)

    if not ket_luan and not diem_sang and not rui_ro and not uu_tien:
        return {
            "ok": False,
            "nhan_xet": None,
            "model": used_model,
            "loi": "Phản hồi Gemini không đúng định dạng JSON nhận xét. Vui lòng thử bấm tạo lại.",
        }

    nhan_xet = {
        "ket_luan": ket_luan,
        "diem_sang": diem_sang,
        "rui_ro": rui_ro,
        "uu_tien": uu_tien,
        "model": used_model,
        "tao_luc": datetime.now().isoformat(timespec="seconds"),
        "trang_thai_ky": rep.get("trang_thai") or "",
    }
    if luu_db and rep.get("id"):
        bc.cap_nhat_nhan_xet_ai(rep["id"], nhan_xet)
    return {"ok": True, "nhan_xet": nhan_xet, "model": used_model, "loi": ""}
