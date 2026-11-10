"""Số liệu GEO hằng tháng cho checklist trên claude.ai (artifact AVmgksATJaaDmGugPTCMg3, collection months/YYYY-MM).

Công cụ trên máy KHÔNG ghi được vào checklist (chỉ Claude ghi qua phiên làm việc). Công cụ tính số liệu + đề xuất,
lưu du-lieu/geo/YYYY-MM.json; khi người dùng bảo "cập nhật checklist GEO", Claude đọc file này rồi ghi – CHỈ điền
ô còn trống, ô đã có số khác thì hỏi trước.
"""
import calendar
import json
from datetime import date, datetime

from . import store
from .config import DATA_DIR
from .google_sync import build_data, data_bounds
from .phan_loai import loai_trang, ngon_ngu

GEO_DIR = DATA_DIR / "geo"
CHECKLIST_URL = "https://claude.ai/artifact/AVmgksATJaaDmGugPTCMg3"


def month_range(month):
    y, m = map(int, month.split("-"))
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


def month_metrics(cfg, month):
    """Số liệu một tháng + đề xuất cho checklist. Không gọi mạng (dùng dữ liệu đã lưu)."""
    a, b = month_range(month)
    first, last = data_bounds()
    out = {"month": month, "tinh_luc": datetime.now().isoformat(timespec="seconds"),
           "ky": [str(a), str(b)], "ghi_chu_ky": "", "metrics": {}, "items": {}, "chi_tiet": {}}
    if last and b > last:
        out["ghi_chu_ky"] = f"tháng chưa hết – số liệu tới {last:%d/%m/%Y}"
    if first and a < first:
        out["ghi_chu_ky"] += ("; " if out["ghi_chu_ky"] else "") + f"Search Console có dữ liệu từ {first:%d/%m/%Y}"

    # ---- Google + GA4
    if last:
        d = build_data(cfg, (a, min(b, last)))
        t = d["gsc"]["cur"]["tong"][0]
        out["metrics"]["gscClicks"] = t["clicks"]
        out["chi_tiet"]["gsc"] = {"clicks": t["clicks"], "impressions": t["impressions"],
                                  "position": round(t["position"], 1) if t["impressions"] else None}
        ga = d.get("ga4") or {}
        if ga:
            ai = ga["cur"]["ai"]
            src = {}
            for r in ai:
                src[r["sessionSource"]] = src.get(r["sessionSource"], 0) + r["sessions"]
            out["metrics"]["aiVisits"] = sum(src.values())
            out["chi_tiet"]["ai_nguon"] = src
            out["chi_tiet"]["organic"] = sum(r["sessions"] for r in ga["cur"]["kenh"]
                                             if r["sessionDefaultChannelGroup"] == "Organic Search")

    # ---- từ lần quét toàn site gần nhất
    runs = [r for r in store.list_runs("live", limit=50) if r["mode"] == "full"]
    if runs:
        run = store.get_run(runs[0]["id"])
        iss = run["issues"]
        sch = [i for i in iss if i["nhom"] == "Schema" and i["muc_do"] in ("loi", "canh_bao")]
        n_pages = sum(1 for p in run["pages"].values() if p.get("schema_types"))
        llms_rule = [i for i in iss if i["url"] == "/llms.txt"]
        robots = [i for i in iss if i["url"] == "/robots.txt" and i["muc_do"] in ("loi", "canh_bao")]
        en_posts = sorted(p["path"] for p in run["pages"].values()
                          if loai_trang(p["path"]) == "Bài blog" and ngon_ngu(p["path"]) == "en"
                          and p.get("status") == 200 and not p.get("noindex"))
        stamp = datetime.fromisoformat(run["started"]).strftime("%d/%m")
        out["chi_tiet"]["quet"] = f"#{run['id']} ({stamp})"
        out["items"]["schema"] = {"s": "done" if not sch else "part",
                                  "note": f"Công cụ {stamp}: {n_pages} trang có JSON-LD, "
                                          + ("0 lỗi / cảnh báo schema" if not sch else f"{len(sch)} lỗi / cảnh báo schema")}
        out["items"]["llms"] = {"s": "done" if run["meta"].get("co_llms") and not llms_rule else "part",
                                "note": f"Công cụ {stamp}: llms.txt "
                                        + ("tải được" if run["meta"].get("co_llms") else "KHÔNG tải được")
                                        + (f", {len(llms_rule)} vấn đề quy tắc chữ" if llms_rule else ", đúng quy tắc chữ")}
        out["items"]["robots"] = {"s": "done" if not robots else "part",
                                  "note": f"Công cụ {stamp}: " + ("robots.txt không có vấn đề" if not robots else
                                                                  "; ".join(i["mo_ta"] for i in robots))}
        out["items"]["enposts"] = {"s": "part" if len(en_posts) < 3 else "done",
                                   "note": f"Công cụ {stamp}: {len(en_posts)} bài blog EN"}

    # ---- index thật (URL Inspection gần nhất)
    idx = store.list_google_runs("index", limit=1)
    if idx:
        ir = store.get_google_run(idx[0]["id"])
        main = set(cfg["trang_chinh"])
        res = [x for x in ir["data"]["results"] if x["path"] in main]
        ok = sum(1 for x in res if x.get("verdict") == "PASS")
        out["items"]["index"] = {"s": "done" if ok == len(res) else "part",
                                 "note": f"Công cụ {ir['started'][8:10]}/{ir['started'][5:7]}: {ok}/{len(res)} trang chính đã index"}

    # ---- việc "đo bằng GA4 / Search Console" – công cụ đã theo dõi tự động
    if "aiVisits" in out["metrics"]:
        out["items"]["ga4"] = {"s": "done", "note": "Công cụ SEO đo lượt từ công cụ AI (GA4) mỗi ngày, tự động"}
    if "gscClicks" in out["metrics"]:
        out["items"]["gsc"] = {"s": "done", "note": "Công cụ SEO lưu Search Console theo ngày, theo dõi từ khoá mục tiêu"}
    gsc = out["chi_tiet"].get("gsc") or {}
    out["notes_goi_y"] = (f"Tự động ({out['tinh_luc'][:10]}): Search Console {gsc.get('clicks', '–')} nhấp / "
                          f"{gsc.get('impressions', '–')} hiển thị, vị trí TB {gsc.get('position', '–')}; "
                          f"GA4 từ công cụ AI {out['metrics'].get('aiVisits', '–')} phiên"
                          + (f" ({out['ghi_chu_ky']})" if out["ghi_chu_ky"] else "") + ".")
    return out


def save(data):
    GEO_DIR.mkdir(parents=True, exist_ok=True)
    path = GEO_DIR / f"{data['month']}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def load(month):
    try:
        return json.loads((GEO_DIR / f"{month}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def merge_plan(checklist_doc, data):
    """So số liệu công cụ với checklist hiện có → (ghi được: dict, khác cần hỏi: list).

    Chỉ điền ô trống: metrics rỗng (""/None) và việc còn 'todo' chưa có ghi chú. Ô đã có giá trị khác → cần hỏi.
    """
    cur = checklist_doc or {}
    cm, ci = cur.get("metrics") or {}, cur.get("items") or {}
    fill = {"metrics": {}, "items": {}}
    ask = []
    for k, v in data["metrics"].items():
        old = cm.get(k)
        if old in ("", None):
            fill["metrics"][k] = v
        elif str(old) != str(v):
            ask.append(f"metrics.{k}: checklist {old} – công cụ {v}")
    for k, v in data["items"].items():
        old = ci.get(k) or {}
        if not old or (old.get("s") == "todo" and not (old.get("note") or "").strip()):
            fill["items"][k] = v
        elif old.get("s") != v["s"]:
            ask.append(f"items.{k}: checklist {old.get('s')} \"{old.get('note', '')[:60]}\" – công cụ {v['s']} \"{v['note'][:60]}\"")
    return fill, ask
