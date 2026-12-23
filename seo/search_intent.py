"""Phân nhóm Search Query (GSC) theo Ý định tìm kiếm (Search Intent – Hybrid 2 lớp, hỗ trợ đa dự án).

4 nhóm Intent chuẩn SEO:
  - transactional : Giao dịch / Mua hàng (mua, giá, dùng thử, tải, đăng ký, báo giá…)
  - commercial    : Cân nhắc / So sánh (review, so sánh, tốt nhất, top, phần mềm/dịch vụ…)
  - informational : Thông tin / Tìm hiểu (cách, hướng dẫn, là gì, mẹo, định nghĩa, sửa lỗi…)
  - navigational  : Thương hiệu / Điều hướng (tên thương hiệu, tên miền, đăng nhập…)

Cơ chế Hybrid 2 lớp:
  - Lớp 1 (mặc định, 0 chi phí, tức thì): Bộ quy tắc từ điển VI + EN + nhận diện thương hiệu/tên miền
    của từng dự án + tín hiệu loại trang đích (`phan_loai.loai_trang`).
  - Lớp 2 (tuỳ chọn, Gemini API Free Tier): Gửi batch 60 từ khoá mới lên Gemini Flash
    (`GEMINI_API_KEY` trong `.env`, truyền qua HTTP Header `x-goog-api-key`), tự fallback model nếu cần,
    lưu cache vĩnh viễn vào bảng `gsc_intent` riêng của từng dự án trong `seo.db`.
  - Khoá tay (`nguon = 'thu_cong'`): Người dùng sửa trực tiếp 1 từ khoá → khoá cứng, không bị ghi đè.
"""
import json
import re
import time
from collections import defaultdict
from datetime import datetime
from urllib.parse import urlparse

import requests

from . import net
from .config import load_config, load_env, site_base
from .phan_loai import che_do_ngon_ngu, loai_trang, ngon_ngu
from .store import connect

INTENT_ORDER = ["transactional", "commercial", "informational", "navigational"]

INTENT_TEN = {
    "transactional": "Giao dịch (Transactional)",
    "commercial": "Cân nhắc (Commercial)",
    "informational": "Thông tin (Informational)",
    "navigational": "Thương hiệu (Navigational)",
}

INTENT_NGAN = {
    "transactional": "Giao dịch",
    "commercial": "Cân nhắc",
    "informational": "Thông tin",
    "navigational": "Thương hiệu",
}

INTENT_MO_TA = {
    "transactional": "Người tìm có nhu cầu hành động rõ ràng: mua hàng, xem bảng giá, đăng ký, dùng thử, tải về hoặc liên hệ báo giá.",
    "commercial": "Người tìm đang so sánh giải pháp, xem đánh giá, tìm công cụ / dịch vụ tốt nhất trước khi ra quyết định.",
    "informational": "Người tìm muốn tìm hiểu kiến thức, xem hướng dẫn, định nghĩa, mẹo xử lý hoặc giải đáp thắc mắc.",
    "navigational": "Người tìm gõ trực tiếp tên thương hiệu, tên công cụ, tên miền hoặc trang đăng nhập của website.",
}

NGUON_NHAN = {
    "thu_cong": "Khoá thủ công",
    "gemini": "Gemini AI",
    "quy_tac": "Quy tắc tự động",
}

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_SUGGESTED_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
]
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS gsc_intent (
    query TEXT PRIMARY KEY,
    intent TEXT NOT NULL,
    nguon TEXT NOT NULL,
    model TEXT DEFAULT '',
    ly_do TEXT DEFAULT '',
    cap_nhat TEXT NOT NULL
);
"""

# ---------------------------------------------------------------- Từ điển Lớp 1 (VI + EN)
_RX_TRANS = re.compile(
    r"(?:"
    r"\b(?:bảng giá|bang gia|báo giá|bao gia|giá bán|gia ban|giá cả|gia ca|bao nhiêu tiền|bao nhieu tien|"
    r"mua|đặt mua|dat mua|đăng ký|dang ky|dùng thử|dung thu|miễn phí|mien phi|tải về|tai ve|tải xuống|tai xuong|"
    r"tải|khuyến mãi|khuyen mai|ưu đãi|uu dai|mã giảm giá|ma giam gia|voucher|giảm giá|giam gia|"
    r"thuê|đặt lịch|dat lich|báo phí|bao phi|nâng cấp|nang cap|thanh toán|thanh toan|gói dịch vụ|goi dich vu|"
    r"liên hệ|lien he|tư vấn|tu van|cài đặt|cai dat|trải nghiệm|trai nghiem|dùng ngay|dung ngay)\b"
    r"|"
    r"\b(?:price|prices|pricing|cost|costs|buy|purchase|order|subscribe|subscription|plan|plans|"
    r"free trial|trial|download|downloads|sign up|signup|get started|discount|coupon|deal|deals|promo|"
    r"hire|quote|book|booking|demo|install|checkout|pay|payment|upgrade|license|free online|online tool)\b"
    r")",
    re.I,
)

# Cụm giao dịch mạnh (ưu tiên kể cả khi có tên thương hiệu: vd "hdr merge pricing", "hdr merge bảng giá")
_RX_BRAND_TRANS = re.compile(
    r"\b(?:bảng giá|bang gia|báo giá|bao gia|giá|mua|đăng ký|dang ky|dùng thử|dung thu|tải|download|"
    r"price|pricing|cost|buy|purchase|plan|plans|trial|free trial|discount|coupon|subscribe|sign up|signup)\b",
    re.I,
)

_RX_COMM = re.compile(
    r"(?:"
    r"\b(?:so sánh|so sanh|đánh giá|danh gia|review|reviews|tốt nhất|tot nhat|hàng đầu|hang dau|"
    r"nên dùng|nen dung|nên chọn|nen chon|nên mua|nen mua|thay thế|thay the|ưu nhược điểm|uu nhuoc diem|"
    r"có tốt không|co tot khong|uy tín|uy tin|chuyên nghiệp|chuyen nghiep|giải pháp|giai phap|"
    r"phần mềm|phan mem|công cụ|cong cu|ứng dụng|ung dung|dịch vụ|dich vu|top\s*\d+|loại nào|loai nao|"
    r"chất lượng|chat luong|hiệu quả nhất|hieu qua nhat)\b"
    r"|"
    r"\b(?:best|top\s*\d*|compare|comparison|vs\.?|versus|alternative|alternatives|pros and cons|"
    r"worth it|recommended|which\s+(?:is|one|tool|software|app)|software|tool|tools|app|apps|platform|"
    r"service|services|agency|provider|solution|solutions|generator|converter|editor|enhancer|merger)\b"
    r")",
    re.I,
)

_RX_INFO = re.compile(
    r"(?:"
    r"\b(?:là gì|la gi|cách|cach|hướng dẫn|huong dan|mẹo|meo|bí quyết|bi quyet|kinh nghiệm|kinh nghiem|"
    r"tại sao|tai sao|vì sao|vi sao|khi nào|khi nao|ở đâu|o dau|như thế nào|nhu the nao|làm sao|lam sao|"
    r"làm thế nào|lam the nao|ví dụ|vi du|khái niệm|khai niem|định nghĩa|dinh nghia|phân biệt|phan biet|"
    r"khắc phục|khac phuc|sửa lỗi|sua loi|kiến thức|kien thuc|cẩm nang|cam nang|tài liệu|tai lieu|"
    r"kỹ thuật|ky thuat|thông số|thong so|nguyên lý|nguyen ly|lưu ý|luu y|quy trình|quy trinh|"
    r"học|tìm hiểu|tim hieu|giải thích|giai thich|câu hỏi thường gặp)\b"
    r"|"
    r"\b(?:how to|how do|how does|what is|what are|why is|why do|when to|where to|guide|guides|tutorial|"
    r"tutorials|tips|tricks|examples|example|meaning|definition|explain|explained|difference between|"
    r"learn|fix|error|issue|problem|ideas|checklist|template|steps|workflow|basics|beginner|beginners|"
    r"faq|faqs|meaning of|types of)\b"
    r")",
    re.I,
)

_RX_NAV_HINT = re.compile(
    r"\b(?:đăng nhập|dang nhap|login|log in|sign in|signin|trang chủ|trang chu|homepage|official|chính thức|"
    r"hotline|địa chỉ|dia chi|tuyển dụng|tuyen dung|careers|support|hỗ trợ|ho tro|account|tài khoản|tai khoan)\b",
    re.I,
)

# Loại trang đích kỳ vọng cho từng nhóm Intent (dùng phát hiện Lệch Intent)
_TRANG_BAN_HANG = {"Bảng giá", "Sản phẩm / Dịch vụ", "Landing", "Trang chủ"}
_TRANG_NOI_DUNG = {"Bài blog", "Blog – danh mục"}


def _con():
    from .google_sync import _con as gsync_con
    con = gsync_con()
    con.executescript(_SCHEMA)
    return con


def _path(url: str) -> str:
    p = urlparse(url).path if "://" in (url or "") else (url or "").split("?")[0].split("#")[0]
    if not p.startswith("/"):
        return "/" + p if p else "/"
    return p if p.endswith("/") or "." in p.rsplit("/", 1)[-1] else p + "/"


def _norm_query(q: str) -> str:
    return " ".join((q or "").strip().lower().split())


def _build_brand_regex(cfg: dict):
    """Ghép regex thương hiệu của dự án hiện tại + gốc tên miền (áp dụng cho mọi dự án)."""
    parts = []
    gg = (cfg or {}).get("google") or {}
    brx = (gg.get("tu_khoa_thuong_hieu") or "").strip()
    if brx:
        try:
            re.compile(brx, re.I)
            parts.append(f"(?:{brx})")
        except re.error:
            pass
    try:
        base = site_base(cfg, "live") if cfg else ""
    except Exception:
        base = ""
    host = (urlparse(base).hostname or "").lower().removeprefix("www.")
    if host:
        parts.append(re.escape(host))
        stem = host.split(".")[0]
        if len(stem) >= 4:
            parts.append(rf"\b{re.escape(stem)}\b")
    if not parts:
        return re.compile(r"(?!x)x")
    try:
        return re.compile("|".join(parts), re.I)
    except re.error:
        return re.compile(r"(?!x)x")


def lay_gemini_key(env=None) -> str:
    env = env if env is not None else load_env()
    return (env.get("GEMINI_API_KEY") or "").strip()


def lay_gemini_model(cfg=None) -> str:
    cfg = cfg if cfg is not None else load_config()
    gg = (cfg or {}).get("google") or {}
    return (gg.get("gemini_model") or "").strip() or DEFAULT_GEMINI_MODEL


def sanitize_ai_error(err, api_key: str = "") -> str:
    """Ẩn tuyệt đối GEMINI_API_KEY và Việt hoá thông báo lỗi mạng/timeout/quota."""
    if isinstance(err, requests.exceptions.Timeout):
        return "Quá thời gian chờ phản hồi từ Gemini API (timeout). Bạn thử lại sau ít phút."
    if isinstance(err, requests.exceptions.ConnectionError):
        return "Không kết nối được tới Gemini API (kiểm tra lại kết nối mạng trên máy)."
    msg = str(err or "")
    if api_key:
        msg = msg.replace(api_key, "***")
    msg = re.sub(r"([?&]key=)[^&\s\"']+", r"\1***", msg, flags=re.I)
    msg = re.sub(r"AIza[0-9A-Za-z_-]{15,}", "***", msg)
    return msg


# ---------------------------------------------------------------- Lớp 1: Quy tắc tức thì
def phan_loai_quy_tac(query: str, page_type: str = "", brand_rx=None) -> tuple[str, str]:
    """Phân loại 1 truy vấn bằng quy tắc VI/EN + loại trang đích. Trả (intent, ly_do)."""
    q = _norm_query(query)
    if not q:
        return "informational", "Truy vấn trống"

    # 1. Thương hiệu / Điều hướng
    if brand_rx is not None and brand_rx.search(q):
        if _RX_BRAND_TRANS.search(q):
            return "transactional", "Thương hiệu kèm nhu cầu giá / mua / dùng thử"
        return "navigational", "Khớp tên thương hiệu / tên miền dự án"

    # 2. Câu hỏi / hướng dẫn rất rõ → Informational (ưu tiên trước từ chung như 'tool'/'phần mềm')
    has_info = bool(_RX_INFO.search(q))
    has_trans = bool(_RX_TRANS.search(q))
    has_comm = bool(_RX_COMM.search(q))

    if has_trans and not re.search(r"\b(?:là gì|la gi|what is|what are|định nghĩa|definition)\b", q, re.I):
        return "transactional", "Chứa tín hiệu giao dịch / giá / dùng thử / tải"

    if has_info and not has_comm:
        return "informational", "Chứa tín hiệu tìm hiểu / hướng dẫn / câu hỏi"

    if has_comm:
        if has_info and re.search(r"\b(?:cách|hướng dẫn|how to|tutorial|guide)\b", q, re.I):
            return "informational", "Truy vấn hướng dẫn cách làm"
        return "commercial", "Chứa tín hiệu so sánh / đánh giá / tìm công cụ-dịch vụ"

    if _RX_NAV_HINT.search(q):
        return "navigational", "Tín hiệu tìm trang đăng nhập / hỗ trợ / chính thức"

    # 3. Tín hiệu bổ trợ từ loại trang đích Google đang xếp hạng
    if page_type in ("Bảng giá", "Landing"):
        return "transactional", f"Suy luận từ trang đích ({page_type})"
    if page_type == "Sản phẩm / Dịch vụ":
        return "commercial", f"Suy luận từ trang đích ({page_type})"
    if page_type in ("Bài blog", "Blog – danh mục"):
        return "informational", f"Suy luận từ trang đích ({page_type})"
    if page_type == "Giới thiệu / Liên hệ / FAQ":
        return "informational", f"Suy luận từ trang đích ({page_type})"
    return "informational", "Mặc định (truy vấn tìm hiểu chung)"


# ---------------------------------------------------------------- Cache SQLite (gsc_intent)
def doc_cache_intent(queries=None) -> dict:
    """Đọc bảng gsc_intent → {query_norm: {intent, nguon, model, ly_do, cap_nhat}}."""
    with _con() as con:
        if queries:
            qs = list({_norm_query(q) for q in queries if _norm_query(q)})
            if not qs:
                return {}
            out = {}
            for i in range(0, len(qs), 400):
                chunk = qs[i:i + 400]
                ph = ",".join("?" for _ in chunk)
                for r in con.execute(f"SELECT * FROM gsc_intent WHERE query IN ({ph})", chunk):
                    out[r["query"]] = dict(r)
            return out
        return {r["query"]: dict(r) for r in con.execute("SELECT * FROM gsc_intent")}


def luu_intent_thu_cong(query: str, intent: str, ly_do: str = "Người dùng chọn thủ công") -> bool:
    """Khoá cứng Intent cho 1 từ khoá (nguon='thu_cong'). Không bị AI hay quy tắc ghi đè."""
    q = _norm_query(query)
    if not q or intent not in INTENT_ORDER:
        return False
    now = datetime.now().isoformat(timespec="seconds")
    with _con() as con:
        con.execute(
            "INSERT OR REPLACE INTO gsc_intent (query, intent, nguon, model, ly_do, cap_nhat) VALUES (?,?,?,?,?,?)",
            (q, intent, "thu_cong", "", (ly_do or "Người dùng chọn thủ công")[:200], now),
        )
    return True


def bo_khoa_intent(query: str) -> bool:
    """Xoá bản ghi cache/khoá tay của 1 từ khoá để quay về phân loại tự động."""
    q = _norm_query(query)
    if not q:
        return False
    with _con() as con:
        cur = con.execute("DELETE FROM gsc_intent WHERE query = ?", (q,))
    return cur.rowcount > 0


def xoa_cache_gemini() -> int:
    """Xoá toàn bộ cache do Gemini chấm (giữ nguyên 100% các từ khoá đã khoá thủ công)."""
    with _con() as con:
        cur = con.execute("DELETE FROM gsc_intent WHERE nguon != 'thu_cong'")
    return cur.rowcount


def _luu_batch_gemini(items: list[dict], model: str):
    """Lưu batch kết quả Gemini vào bảng gsc_intent (tuyệt đối không ghi đè nguon='thu_cong')."""
    if not items:
        return 0
    now = datetime.now().isoformat(timespec="seconds")
    saved = 0
    with _con() as con:
        for it in items:
            q = _norm_query(it.get("query") or "")
            intent = (it.get("intent") or "").strip().lower()
            if not q or intent not in INTENT_ORDER:
                continue
            row = con.execute("SELECT nguon FROM gsc_intent WHERE query = ?", (q,)).fetchone()
            if row and row["nguon"] == "thu_cong":
                continue
            con.execute(
                "INSERT OR REPLACE INTO gsc_intent (query, intent, nguon, model, ly_do, cap_nhat) VALUES (?,?,?,?,?,?)",
                (q, intent, "gemini", model, str(it.get("ly_do") or "")[:200], now),
            )
            saved += 1
    return saved


# ---------------------------------------------------------------- Lớp 2: Gemini API
def _extract_json_array(text: str) -> list:
    s = (text or "").strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.I)
        s = re.sub(r"\s*```$", "", s)
    try:
        data = json.loads(s)
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            return data["items"]
    except Exception:
        pass
    m = re.search(r"\[[\s\S]*\]", s)
    if m:
        try:
            data = json.loads(m.group(0))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def _goi_gemini_raw(prompt: str, api_key: str, model: str, timeout: int = 45, session=None):
    """Gọi REST API Gemini (truyền key qua HTTP Header x-goog-api-key). Trả (text, status_code, err_msg)."""
    if session is None:
        net.ensure_network_ready()
    http = session or requests
    url = GEMINI_ENDPOINT.format(model=model)
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }
    try:
        resp = http.post(url, headers=headers, json=payload, timeout=timeout)
    except Exception as e:
        return None, 0, sanitize_ai_error(e, api_key)

    if resp.status_code == 200:
        try:
            data = resp.json()
            cands = data.get("candidates") or []
            parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
            text = "".join(str(p.get("text") or "") for p in parts)
            return text, 200, ""
        except Exception as e:
            return None, 200, f"Phản hồi Gemini không hợp lệ: {sanitize_ai_error(e, api_key)}"

    # Phân loại mã lỗi HTTP phổ biến
    detail = ""
    try:
        err_obj = resp.json().get("error") or {}
        detail = err_obj.get("message") or ""
    except Exception:
        detail = (resp.text or "")[:200]
    detail = sanitize_ai_error(detail, api_key)

    if resp.status_code in (400, 401, 403):
        return None, resp.status_code, (
            f"Khoá GEMINI_API_KEY không hợp lệ hoặc chưa được cấp quyền (HTTP {resp.status_code}). {detail}".strip()
        )
    if resp.status_code == 404:
        return None, 404, f"Model `{model}` chưa khả dụng trên tài khoản này (HTTP 404)."
    if resp.status_code == 429:
        return None, 429, (
            "Đã chạm giới hạn tốc độ / hạn mức miễn phí (HTTP 429). "
            "Công cụ đã lưu các đợt chấm xong trước đó; bạn có thể chờ 1 phút rồi bấm chấm tiếp."
        )
    return None, resp.status_code, f"Lỗi Gemini API (HTTP {resp.status_code}): {detail}".strip()


def kiem_tra_gemini(api_key: str = None, model: str = None, cfg=None, session=None) -> dict:
    """Kiểm tra kết nối nhanh tới Gemini API (tự thử model dự phòng nếu model hiện tại trả 404)."""
    key = (api_key if api_key is not None else lay_gemini_key()).strip()
    if not key:
        return {"ok": False, "model": model or lay_gemini_model(cfg),
                "loi": "Chưa có GEMINI_API_KEY trong file .env."}
    chosen = (model or lay_gemini_model(cfg)).strip() or DEFAULT_GEMINI_MODEL
    candidates = [chosen] + [m for m in GEMINI_SUGGESTED_MODELS if m != chosen]
    last_err = ""
    for m in candidates:
        txt, code, err = _goi_gemini_raw(
            'Return JSON array: [{"ok": true}]',
            key, m, timeout=20, session=session,
        )
        if code == 200 and txt is not None:
            return {"ok": True, "model": m, "fallback": (m != chosen), "loi": ""}
        last_err = err
        if code != 404:
            break
    return {"ok": False, "model": chosen, "loi": last_err or "Không kết nối được Gemini API."}


def cham_bang_gemini(
    items: list[dict],
    cfg=None,
    api_key: str = None,
    model: str = None,
    batch_size: int = 60,
    max_queries: int = 300,
    progress=None,
    session=None,
    sleep_fn=time.sleep,
) -> dict:
    """Chấm Search Intent bằng Gemini AI cho danh sách query mới (chưa có cache Gemini / chưa khoá tay).

    items: [{"query": str, "page": str, "loai_trang": str, "impressions": int}]
    Trả {"ok": bool, "da_cham": int, "con_lai": int, "model": str, "loi": str}.
    """
    cfg = cfg if cfg is not None else load_config()
    key = (api_key if api_key is not None else lay_gemini_key()).strip()
    chosen_model = (model or lay_gemini_model(cfg)).strip() or DEFAULT_GEMINI_MODEL
    if not key:
        return {"ok": False, "da_cham": 0, "con_lai": len(items), "model": chosen_model,
                "loi": "Chưa cấu hình GEMINI_API_KEY trong file .env (vào Cài đặt › Ngưỡng & Google để nhập)."}

    # Lọc bỏ query đã có trong cache (thu_cong hoặc gemini) và trùng lặp
    cache = doc_cache_intent()
    todo = []
    seen = set()
    for it in sorted(items, key=lambda x: -(x.get("impressions") or 0)):
        qn = _norm_query(it.get("query") or "")
        if not qn or qn in seen:
            continue
        if qn in cache and cache[qn].get("nguon") in ("thu_cong", "gemini"):
            continue
        seen.add(qn)
        todo.append({
            "q": qn,
            "page": it.get("page") or "/",
            "type": it.get("loai_trang") or "",
        })

    if not todo:
        return {"ok": True, "da_cham": 0, "con_lai": 0, "model": chosen_model,
                "loi": ""}

    target = todo[:max(1, int(max_queries))]
    remaining_after_cap = max(0, len(todo) - len(target))

    # Ngữ cảnh đa dự án (tự lấy từ cfg hiện tại)
    try:
        domain = urlparse(site_base(cfg, "live")).hostname or ""
    except Exception:
        domain = ""
    lang_mode = che_do_ngon_ngu(cfg)
    brand_hint = ((cfg or {}).get("google") or {}).get("tu_khoa_thuong_hieu") or domain

    active_model = chosen_model
    fallback_queue = [m for m in GEMINI_SUGGESTED_MODELS if m != chosen_model]
    total_saved = 0
    total_batches = (len(target) + batch_size - 1) // batch_size

    for b_idx in range(total_batches):
        chunk = target[b_idx * batch_size:(b_idx + 1) * batch_size]
        if progress:
            progress(f"Đang chấm Gemini đợt {b_idx + 1}/{total_batches} ({len(chunk)} từ khoá · model {active_model})…")

        prompt = (
            "You are an SEO Search Intent classifier.\n"
            f"Website context: domain='{domain}', language_mode='{lang_mode}', brand_pattern='{brand_hint}'.\n"
            "Classify each Google Search Console query into EXACTLY ONE of 4 intents:\n"
            "- transactional: user wants to buy, check pricing, subscribe, sign up, download, try free, hire, or get a quote.\n"
            "- commercial: user is comparing options, reading reviews, searching for best tools/software/services/alternatives.\n"
            "- informational: user wants to learn, read guides/tutorials, definitions, tips, troubleshooting, or general info.\n"
            "- navigational: user searches for the website brand/domain/login/official page (unless clearly asking for pricing/buy).\n\n"
            "Return ONLY a valid JSON array matching each input item:\n"
            '[{"q": "<exact input q>", "intent": "transactional|commercial|informational|navigational", '
            '"reason": "<very short Vietnamese reason <= 10 words>"}]\n\n'
            "Input queries:\n"
            + json.dumps(chunk, ensure_ascii=False)
        )

        # Gọi API có hỗ trợ retry 429 + fallback 404 model
        text, code, err = None, 0, ""
        attempts = 0
        while attempts < 3:
            attempts += 1
            text, code, err = _goi_gemini_raw(prompt, key, active_model, timeout=50, session=session)
            if code == 200 and text is not None:
                break
            if code == 404 and fallback_queue:
                active_model = fallback_queue.pop(0)
                attempts -= 1  # thử lại ngay với model dự phòng
                continue
            if code == 429 and attempts < 3:
                if progress:
                    progress(f"Chạm giới hạn Free Tier (429), đang chờ {4 * attempts} giây rồi thử lại…")
                sleep_fn(4 * attempts)
                continue
            break

        if code != 200 or text is None:
            con_lai = (len(target) - b_idx * batch_size) + remaining_after_cap
            return {
                "ok": total_saved > 0,
                "da_cham": total_saved,
                "con_lai": con_lai,
                "model": active_model,
                "loi": err or "Không nhận được kết quả từ Gemini.",
            }

        parsed = _extract_json_array(text)
        to_save = []
        for row in parsed:
            if not isinstance(row, dict):
                continue
            qn = _norm_query(row.get("q") or row.get("query") or "")
            intent = str(row.get("intent") or "").strip().lower()
            reason = str(row.get("reason") or row.get("ly_do") or "").strip()
            if qn and intent in INTENT_ORDER:
                to_save.append({"query": qn, "intent": intent, "ly_do": reason})
        total_saved += _luu_batch_gemini(to_save, active_model)

        # Nghỉ nhẹ giữa các batch để thân thiện với Free Tier RPM
        if b_idx + 1 < total_batches:
            sleep_fn(1.0)

    return {
        "ok": True,
        "da_cham": total_saved,
        "con_lai": remaining_after_cap,
        "model": active_model,
        "loi": "",
    }


# ---------------------------------------------------------------- Phân tích & Cảnh báo Lệch Intent
def _kiem_tra_lech_intent(intent: str, page_type: str, impressions: int, min_imp: int) -> tuple[str, str]:
    """Kiểm tra lệch giữa Ý định tìm kiếm và Loại trang đích. Trả (muc_do: ''|'canh_bao'|'thong_tin', goi_y)."""
    if impressions < min_imp or not page_type:
        return "", ""
    if intent in ("transactional", "commercial") and page_type in _TRANG_NOI_DUNG:
        return (
            "canh_bao",
            f"Khách có ý định {INTENT_NGAN[intent].lower()} nhưng Google đang xếp {page_type} → "
            "cân nhắc đặt CTA / link nội bộ nổi bật trỏ sang trang Sản phẩm hoặc Bảng giá, "
            "hoặc tối ưu trang bán hàng để đón đúng từ khoá này.",
        )
    if intent == "transactional" and page_type in ("Chính sách", "Giới thiệu / Liên hệ / FAQ"):
        return (
            "canh_bao",
            f"Từ khoá giao dịch đang đổ về trang {page_type} → kiểm tra lại điều hướng và tối ưu trang Bảng giá / Sản phẩm.",
        )
    if intent == "informational" and page_type in ("Bảng giá", "Landing"):
        return (
            "thong_tin",
            f"Khách đang tìm hiểu thông tin nhưng trang đích là {page_type} (ít nội dung giải thích) → "
            "cân nhắc bổ sung bài hướng dẫn chi tiết trên Blog và liên kết về trang sản phẩm.",
        )
    return "", ""


def _stat(x):
    c, i, p = x if x else (0, 0, 0.0)
    return {"clicks": c, "impressions": i, "ctr": c / i if i else 0.0, "position": p / i if i else None}


def phan_tich_intent(cur, prev=None, cfg=None, min_imp: int = 10, lang_filter: str = None) -> dict:
    """Phân tích toàn diện Search Intent trong kỳ `cur` (và so sánh `prev` nếu có).

    Không gọi mạng; đọc trực tiếp từ bảng `gsc_ngay` + cache `gsc_intent` trong `seo.db`.
    """
    cfg = cfg if cfg is not None else load_config()
    brand_rx = _build_brand_regex(cfg)

    sql = "SELECT date, page, query, clicks, impressions, pos_sum FROM gsc_ngay WHERE kieu = 'tk' AND date BETWEEN ? AND ?"
    with _con() as con:
        cur_rows = [dict(r) for r in con.execute(sql, (str(cur[0]), str(cur[1])))]
        prev_rows = [dict(r) for r in con.execute(sql, (str(prev[0]), str(prev[1])))] if prev else []

    if not cur_rows:
        return {
            "co_du_lieu": False,
            "tong_hop": [],
            "chi_tiet": [],
            "lech_intent": [],
            "xu_huong": [],
            "thong_ke_nguon": {"thu_cong": 0, "gemini": 0, "quy_tac": 0, "chua_cham_ai": 0},
            "nhan_xet": [],
        }

    # Gom theo query → tổng chỉ số + trang đích chính (nhiều hiển thị nhất)
    def _agg_queries(rows):
        q_tot = defaultdict(lambda: [0, 0, 0.0])
        q_pages = defaultdict(lambda: defaultdict(int))
        for r in rows:
            p = _path(r["page"])
            if lang_filter and ngon_ngu(p, cfg=cfg) != lang_filter:
                continue
            qn = _norm_query(r["query"])
            if not qn:
                continue
            x = q_tot[qn]
            x[0] += r["clicks"]
            x[1] += r["impressions"]
            x[2] += r["pos_sum"]
            q_pages[qn][p] += r["impressions"]
        return q_tot, q_pages

    cur_tot, cur_pages = _agg_queries(cur_rows)
    prev_tot, prev_pages = _agg_queries(prev_rows) if prev else ({}, {})

    all_queries = set(cur_tot.keys()) | set(prev_tot.keys())
    cache = doc_cache_intent(all_queries)

    # Giải quyết Intent cho mọi query (Ưu tiên: thu_cong > gemini > quy_tac)
    custom_rules = (cfg or {}).get("phan_loai_trang")
    resolved = {}
    for qn in all_queries:
        pages_map = cur_pages.get(qn) or prev_pages.get(qn) or {}
        top_page = max(pages_map.items(), key=lambda kv: kv[1])[0] if pages_map else "/"
        ptype = loai_trang(top_page, custom_rules=custom_rules)
        c_rec = cache.get(qn)
        if c_rec and c_rec.get("intent") in INTENT_ORDER and c_rec.get("nguon") in ("thu_cong", "gemini"):
            intent = c_rec["intent"]
            nguon = c_rec["nguon"]
            ly_do = c_rec.get("ly_do") or ""
            model = c_rec.get("model") or ""
        else:
            intent, ly_do = phan_loai_quy_tac(qn, page_type=ptype, brand_rx=brand_rx)
            nguon = "quy_tac"
            model = ""
        resolved[qn] = {
            "intent": intent,
            "nguon": nguon,
            "ly_do": ly_do,
            "model": model,
            "page": top_page,
            "loai_trang": ptype,
        }

    # 1. Bảng chi tiết từng từ khoá trong kỳ hiện tại + Cảnh báo Lệch Intent
    chi_tiet = []
    lech_intent = []
    grp_cur = {k: [0, 0, 0.0] for k in INTENT_ORDER}
    grp_prev = {k: [0, 0, 0.0] for k in INTENT_ORDER}
    grp_cnt = {k: 0 for k in INTENT_ORDER}
    nguon_cnt = {"thu_cong": 0, "gemini": 0, "quy_tac": 0}

    for qn, vals in cur_tot.items():
        info = resolved[qn]
        intent = info["intent"]
        st_cur = _stat(vals)
        grp_cur[intent][0] += vals[0]
        grp_cur[intent][1] += vals[1]
        grp_cur[intent][2] += vals[2]
        grp_cnt[intent] += 1
        nguon_cnt[info["nguon"]] = nguon_cnt.get(info["nguon"], 0) + 1

        lech_muc, goi_y = _kiem_tra_lech_intent(intent, info["loai_trang"], st_cur["impressions"], min_imp)
        rec = {
            "query": qn,
            "intent": intent,
            "intent_ten": INTENT_TEN[intent],
            "intent_ngan": INTENT_NGAN[intent],
            "nguon": info["nguon"],
            "nguon_nhan": NGUON_NHAN.get(info["nguon"], info["nguon"]),
            "model": info["model"],
            "ly_do": info["ly_do"],
            "page": info["page"],
            "loai_trang": info["loai_trang"],
            "clicks": st_cur["clicks"],
            "impressions": st_cur["impressions"],
            "ctr": st_cur["ctr"],
            "position": st_cur["position"],
            "lech_muc": lech_muc,
            "lech_intent": bool(lech_muc),
            "goi_y_lech": goi_y,
        }
        chi_tiet.append(rec)
        if lech_muc:
            lech_intent.append(rec)

    chi_tiet.sort(key=lambda r: (-r["impressions"], -r["clicks"], r["query"]))
    lech_intent.sort(key=lambda r: (0 if r["lech_muc"] == "canh_bao" else 1, -r["impressions"], -r["clicks"]))

    # Kỳ trước (nếu có)
    if prev:
        for qn, vals in prev_tot.items():
            intent = resolved[qn]["intent"]
            grp_prev[intent][0] += vals[0]
            grp_prev[intent][1] += vals[1]
            grp_prev[intent][2] += vals[2]

    # 2. Tổng hợp 4 nhóm Intent
    tot_i = sum(x[1] for x in grp_cur.values())
    tot_c = sum(x[0] for x in grp_cur.values())
    tong_hop = []
    for k in INTENT_ORDER:
        a = _stat(grp_cur[k])
        row = {
            "ma": k,
            "nhom": INTENT_TEN[k],
            "ngan": INTENT_NGAN[k],
            "so_tu_khoa": grp_cnt[k],
            **a,
            "ti_trong_hien_thi": a["impressions"] / tot_i if tot_i else 0.0,
            "ti_trong_nhap": a["clicks"] / tot_c if tot_c else 0.0,
        }
        if prev is not None:
            b = _stat(grp_prev[k])
            row.update(
                clicks_truoc=b["clicks"],
                impressions_truoc=b["impressions"],
                chenh_nhap=a["clicks"] - b["clicks"],
                chenh_hien_thi=a["impressions"] - b["impressions"],
            )
        tong_hop.append(row)

    # 3. Chuỗi xu hướng theo ngày (Nhóm ra tiền = Transactional + Commercial vs Thông tin vs Thương hiệu)
    by_day = defaultdict(lambda: {
        "money_clicks": 0, "money_impressions": 0,
        "info_clicks": 0, "info_impressions": 0,
        "nav_clicks": 0, "nav_impressions": 0,
    })
    for r in cur_rows:
        p = _path(r["page"])
        if lang_filter and ngon_ngu(p, cfg=cfg) != lang_filter:
            continue
        qn = _norm_query(r["query"])
        if qn not in resolved:
            continue
        intent = resolved[qn]["intent"]
        d = by_day[r["date"]]
        if intent in ("transactional", "commercial"):
            d["money_clicks"] += r["clicks"]
            d["money_impressions"] += r["impressions"]
        elif intent == "informational":
            d["info_clicks"] += r["clicks"]
            d["info_impressions"] += r["impressions"]
        else:
            d["nav_clicks"] += r["clicks"]
            d["nav_impressions"] += r["impressions"]

    xu_huong = [{"date": dt, **vals} for dt, vals in sorted(by_day.items())]

    # 4. Nhận xét tự động tiếng Việt (không đề xuất đổi Title / URL)
    nhan_xet = []
    by_k = {r["ma"]: r for r in tong_hop}
    money_c = by_k["transactional"]["clicks"] + by_k["commercial"]["clicks"]
    money_i = by_k["transactional"]["impressions"] + by_k["commercial"]["impressions"]
    if tot_i:
        pct_mi = money_i / tot_i * 100
        pct_mc = (money_c / tot_c * 100) if tot_c else 0.0
        nhan_xet.append(
            f"🔵 Nhóm từ khoá **gần chuyển đổi (Giao dịch + Cân nhắc)** chiếm **{pct_mi:.1f}%** lượt hiển thị "
            f"({money_i:,}) và **{pct_mc:.1f}%** lượt nhấp ({money_c:,})."
        )
    if prev is not None:
        prev_mc = by_k["transactional"].get("clicks_truoc", 0) + by_k["commercial"].get("clicks_truoc", 0)
        diff_mc = money_c - prev_mc
        if diff_mc > 0:
            nhan_xet.append(f"🟢 Lượt nhấp nhóm **Giao dịch + Cân nhắc** tăng **+{diff_mc:,}** so với kỳ trước ({prev_mc:,} → {money_c:,}).")
        elif diff_mc < 0 and prev_mc >= 5:
            nhan_xet.append(f"🟡 Lượt nhấp nhóm **Giao dịch + Cân nhắc** giảm **{diff_mc:,}** so với kỳ trước ({prev_mc:,} → {money_c:,}) – xem chi tiết các từ khoá Giao dịch/Cân nhắc bên dưới.")
    so_lech_cb = sum(1 for x in lech_intent if x["lech_muc"] == "canh_bao")
    if so_lech_cb:
        nhan_xet.append(
            f"🟡 Phát hiện **{so_lech_cb} từ khoá lệch Intent ưu tiên** (khách tìm mua / so sánh nhưng Google đang xếp bài Blog hoặc trang phụ) – "
            "xem bảng **Cảnh báo Lệch Intent** để bổ sung CTA / liên kết nội bộ về trang Sản phẩm & Bảng giá."
        )

    thong_ke_nguon = {
        "thu_cong": nguon_cnt.get("thu_cong", 0),
        "gemini": nguon_cnt.get("gemini", 0),
        "quy_tac": nguon_cnt.get("quy_tac", 0),
        "chua_cham_ai": nguon_cnt.get("quy_tac", 0),
    }

    return {
        "co_du_lieu": bool(chi_tiet),
        "tong_hop": tong_hop,
        "chi_tiet": chi_tiet,
        "lech_intent": lech_intent,
        "xu_huong": xu_huong,
        "thong_ke_nguon": thong_ke_nguon,
        "nhan_xet": nhan_xet,
    }
