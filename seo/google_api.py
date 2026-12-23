"""Gọi API Google (chỉ đọc): Search Console + GA4 Data API, xác thực bằng tài khoản dịch vụ.

Khoá nằm trong file JSON trên máy (đường dẫn ở GOOGLE_SERVICE_ACCOUNT_FILE trong .env) – không bao giờ lên GitHub.
Quyền chỉ đọc: webmasters.readonly + analytics.readonly.
"""
import json
import time
from pathlib import Path
from urllib.parse import quote

from . import net
from .config import ROOT, load_config, load_env, site_base

SCOPES = ["https://www.googleapis.com/auth/webmasters.readonly",
          "https://www.googleapis.com/auth/analytics.readonly"]
GSC = "https://www.googleapis.com/webmasters/v3"
INSPECT = "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"
GA4 = "https://analyticsdata.googleapis.com/v1beta"


class GoogleError(RuntimeError):
    """Lỗi kết nối Google – thông báo đã viết sẵn bằng tiếng Việt, dễ hiểu."""


def _allow_env_property_fallback() -> bool:
    """Chỉ dùng GSC_SITE_URL / GA4_PROPERTY_ID trong .env làm dự phòng cho dự án gốc (dung_goc=True)
    hoặc môi trường kiểm thử – tuyệt đối không để Website B mới thêm kéo nhầm GA4/GSC của Website A từ .env."""
    import os
    if os.environ.get("SEO_ENV_FILE") or os.environ.get("SEO_DATA_DIR") or os.environ.get("SEO_CONFIG"):
        return True
    try:
        from . import du_an
        cur_p = du_an.dang_chon()
        if not cur_p:
            return True
        return bool(cur_p.get("dung_goc", False))
    except Exception:
        return True


def settings():
    """Đọc .env + cấu hình dự án đang chọn → {file, email, gsc_site, ga4_property, thieu: [...]}."""
    env = load_env()
    try:
        cfg = load_config()
        g_cfg = cfg.get("google") or {}
        base_live = site_base(cfg, "live")
    except Exception:
        g_cfg, base_live = {}, ""
    gsc_default = f"{base_live}/" if base_live else ""
    use_env_fb = _allow_env_property_fallback()
    env_gsc = env.get("GSC_SITE_URL") if use_env_fb else ""
    env_ga4 = env.get("GA4_PROPERTY_ID") if use_env_fb else ""
    gsc_site = (g_cfg.get("gsc_site_url") or env_gsc or gsc_default).strip()
    ga4_prop = str(g_cfg.get("ga4_property_id") or env_ga4 or "").replace("properties/", "").strip()
    out = {"file": None, "email": None, "project": None,
           "gsc_site": gsc_site,
           "ga4_property": ga4_prop,
           "thieu": []}
    raw = env.get("GOOGLE_SERVICE_ACCOUNT_FILE", "")
    if raw:
        p = Path(raw)
        p = p if p.is_absolute() else ROOT / p
        if p.exists():
            out["file"] = p
            try:
                info = json.loads(p.read_text(encoding="utf-8"))
                out["email"] = info.get("client_email")
                out["project"] = info.get("project_id")
            except (OSError, ValueError):
                out["thieu"].append(f"File khoá {p.name} không đọc được (không phải file JSON của Google)")
        else:
            out["thieu"].append(f"Không thấy file khoá: {p}")
    else:
        out["thieu"].append("Chưa điền GOOGLE_SERVICE_ACCOUNT_FILE trong .env")
    if not out["ga4_property"]:
        out["thieu"].append("Chưa điền GA4_PROPERTY_ID trong .env (chỉ cần cho phần GA4)")
    return out


def session(s=None):
    s = s or settings()
    if not s["file"] or not s["email"]:
        raise GoogleError("Chưa kết nối Google: " + "; ".join(s["thieu"]))
    net.ensure_network_ready()
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account
    creds = service_account.Credentials.from_service_account_file(str(s["file"]), scopes=SCOPES)
    return AuthorizedSession(creds)


def _explain(resp, what, s):
    """Đổi lỗi HTTP của Google thành câu dễ hiểu."""
    try:
        msg = resp.json().get("error", {}).get("message", "")
    except ValueError:
        msg = resp.text[:200]
    low = msg.lower()
    email = s.get("email") or "email tài khoản dịch vụ"
    if resp.status_code == 403 and ("has not been used" in low or "is disabled" in low):
        api = "Google Search Console API" if what == "gsc" else "Google Analytics Data API"
        return f"{api} chưa được bật trong dự án Google Cloud – bật ở APIs & Services → Library rồi thử lại sau 2 phút. ({msg[:160]})"
    if resp.status_code in (401, 403):
        if what == "gsc":
            return (f"Search Console chưa cấp quyền cho {email}: Search Console → Cài đặt → Người dùng và quyền → "
                    f"Thêm người dùng → dán email này, quyền Bị hạn chế. Kiểm tra GSC_SITE_URL = {s.get('gsc_site')}. ({msg[:160]})")
        return (f"GA4 chưa cấp quyền cho {email}: GA4 → Quản trị → Quản lý quyền truy cập thuộc tính → + → dán email này, "
                f"vai trò Người xem. Kiểm tra GA4_PROPERTY_ID = {s.get('ga4_property')}. ({msg[:160]})")
    if resp.status_code == 429:
        return f"Google báo vượt hạn mức gọi API – thử lại sau ít phút. ({msg[:160]})"
    if resp.status_code == 400 and what == "ga4" and "property" in low:
        return f"GA4_PROPERTY_ID không đúng (phải là dãy số, xem GA4 → Quản trị → Chi tiết thuộc tính). ({msg[:160]})"
    return f"Google trả lỗi {resp.status_code}: {msg[:300]}"


def _post(sess, url, body, what, s, retries=3):
    for attempt in range(retries):
        resp = sess.post(url, json=body, timeout=60)
        if resp.status_code in (429, 500, 503) and attempt < retries - 1:
            time.sleep(5 * (attempt + 1))
            continue
        if resp.status_code != 200:
            raise GoogleError(_explain(resp, what, s))
        return resp.json()


# ---------------------------------------------------------------- Search Console
def gsc_sites(sess, s):
    resp = sess.get(f"{GSC}/sites", timeout=30)
    if resp.status_code != 200:
        raise GoogleError(_explain(resp, "gsc", s))
    return [x["siteUrl"] for x in resp.json().get("siteEntry", [])]


def gsc_query(sess, s, start, end, dimensions, page_regex=None, row_limit=25000, max_rows=200000,
              data_state="final"):
    """Search Analytics – trả danh sách {keys..., clicks, impressions, ctr, position}. Tự lật trang."""
    url = f"{GSC}/sites/{quote(s['gsc_site'], safe='')}/searchAnalytics/query"
    rows, start_row = [], 0
    while True:
        body = {"startDate": str(start), "endDate": str(end), "dimensions": dimensions,
                "rowLimit": row_limit, "startRow": start_row, "dataState": data_state}
        if page_regex:
            body["dimensionFilterGroups"] = [{"filters": [
                {"dimension": "page", "operator": "includingRegex", "expression": page_regex}]}]
        data = _post(sess, url, body, "gsc", s)
        batch = data.get("rows", [])
        for r in batch:
            rec = dict(zip(dimensions, r.get("keys", [])))
            rec.update(clicks=r["clicks"], impressions=r["impressions"], ctr=r["ctr"], position=r["position"])
            rows.append(rec)
        if len(batch) < row_limit or len(rows) >= max_rows:
            return rows
        start_row += row_limit


def gsc_inspect(sess, s, url, lang="vi"):
    """URL Inspection – trạng thái index thật trong Google của một URL (hạn mức 2000 URL/ngày)."""
    data = _post(sess, INSPECT, {"inspectionUrl": url, "siteUrl": s["gsc_site"], "languageCode": lang}, "gsc", s)
    r = data.get("inspectionResult", {}).get("indexStatusResult", {})
    return {
        "verdict": r.get("verdict"),                      # PASS | NEUTRAL | FAIL | PARTIAL
        "coverage": r.get("coverageState"),               # câu mô tả (theo languageCode)
        "robots": r.get("robotsTxtState"),                # ALLOWED | DISALLOWED
        "indexing": r.get("indexingState"),               # INDEXING_ALLOWED | BLOCKED_BY_META_TAG …
        "fetch": r.get("pageFetchState"),                 # SUCCESSFUL | NOT_FOUND | …
        "last_crawl": r.get("lastCrawlTime"),
        "google_canonical": r.get("googleCanonical"),
        "user_canonical": r.get("userCanonical"),
        "crawled_as": r.get("crawledAs"),
        "sitemaps": r.get("sitemap") or [],
        "link": data.get("inspectionResult", {}).get("inspectionResultLink"),
    }


# ---------------------------------------------------------------- GA4
def _ga4_filter_expr(item):
    """Chuyển 1 điều kiện lọc sang cấu trúc `FilterExpression` của GA4 Data API.
    Hỗ trợ `(field, 'exact'|'regex', value)` hoặc `('or', [danh_sách_điều_kiện])`."""
    if isinstance(item, (tuple, list)) and len(item) == 2 and item[0] == "or":
        sub = [_ga4_filter_expr(x) for x in item[1] if x]
        return sub[0] if len(sub) == 1 else {"orGroup": {"expressions": sub}}
    d, kind, v = item
    return {
        "filter": {
            "fieldName": d,
            "stringFilter": {
                "matchType": "FULL_REGEXP" if kind == "regex" else "EXACT",
                "value": v,
                "caseSensitive": False,
            },
        }
    }


def ga4_report(sess, s, start, end, dimensions, metrics, filters=None, limit=10000, order_metric=None):
    """runReport – trả danh sách dict {dimension: giá trị, metric: số}.

    filters: list (dimension, kiểu, giá trị) với kiểu 'exact' | 'regex' (hoặc ('or', [...])) – ghép bằng AND.
    """
    if not s["ga4_property"]:
        raise GoogleError("Chưa điền GA4_PROPERTY_ID trong .env")
    body = {"dateRanges": [{"startDate": str(start), "endDate": str(end)}],
            "dimensions": [{"name": d} for d in dimensions],
            "metrics": [{"name": m} for m in metrics], "limit": limit, "keepEmptyRows": False}
    if filters:
        exprs = [_ga4_filter_expr(item) for item in filters]
        body["dimensionFilter"] = exprs[0] if len(exprs) == 1 else {"andGroup": {"expressions": exprs}}
    if order_metric:
        body["orderBys"] = [{"metric": {"metricName": order_metric}, "desc": True}]
    data = _post(sess, f"{GA4}/properties/{s['ga4_property']}:runReport", body, "ga4", s)
    out = []
    for r in data.get("rows", []):
        rec = {d: v["value"] for d, v in zip(dimensions, r.get("dimensionValues", []))}
        for m, v in zip(metrics, r.get("metricValues", [])):
            x = float(v["value"])
            rec[m] = int(x) if x.is_integer() and m not in ("engagementRate",) else x
        out.append(rec)
    return out


def check_connection():
    """Kiểm tra từng bước – trả list (bước, ok, ghi chú). Không ném lỗi."""
    s = settings()
    steps = []
    steps.append(("File khoá tài khoản dịch vụ", bool(s["file"] and s["email"]),
                  s["email"] or "; ".join(x for x in s["thieu"] if "GA4" not in x)))
    if not s["email"]:
        return steps, s
    try:
        sess = session(s)
    except Exception as e:  # noqa: BLE001 – hiện nguyên văn cho người dùng
        steps.append(("Đăng nhập Google bằng khoá", False, str(e)[:300]))
        return steps, s
    try:
        sites = gsc_sites(sess, s)
        ok = s["gsc_site"] in sites
        note = (f"Thấy {s['gsc_site']}" if ok else
                f"Tài khoản dịch vụ thấy: {', '.join(sites) or '(chưa có site nào – chưa thêm quyền trong Search Console)'}"
                f" – GSC_SITE_URL hiện là {s['gsc_site']}")
        steps.append(("Search Console", ok, note))
    except GoogleError as e:
        steps.append(("Search Console", False, str(e)))
    if s["ga4_property"]:
        try:
            rows = ga4_report(sess, s, "7daysAgo", "yesterday", [], ["sessions"])
            steps.append(("GA4", True, f"Thuộc tính {s['ga4_property']}: {rows[0]['sessions'] if rows else 0} phiên 7 ngày qua"))
        except GoogleError as e:
            steps.append(("GA4", False, str(e)))
    else:
        steps.append(("GA4", False, "Chưa điền GA4_PROPERTY_ID trong .env"))
    return steps, s
