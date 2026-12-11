"""Mô hình liên kết nội bộ: đồ thị trang → trang, chỉ số từng trang, bản đồ tương tác (vis-network).

Vị trí link (crawler ghi trong `link_vi_tri` từ 06/11/2026):
  noi_dung = link trong nội dung bài / trang · phu = mục lục, bài liên quan, khung bên · menu = đầu / chân trang, breadcrumb.
Bản quét cũ chưa có `link_vi_tri` → ƯỚC LƯỢNG: link có trên ≥ 50% số trang = menu, còn lại = nội dung.
"""
import json
import math
from collections import defaultdict

from .phan_loai import loai_trang, ngon_ngu

VI_TRI_TEN = {"noi_dung": "Trong nội dung", "phu": "Khối phụ (mục lục, bài liên quan)", "menu": "Menu & chân trang"}

# Màu loại trang: bảng màu phân loại chuẩn (thứ tự cố định), 2 loại ít quan trọng gộp màu xám "Khác"
_MAU = [("Trang chủ", "#2a78d6", "#3987e5"), ("Sản phẩm / Dịch vụ", "#eb6834", "#d95926"),
        ("Bảng giá", "#1baf7a", "#199e70"), ("Bài blog", "#eda100", "#c98500"),
        ("Blog – danh mục", "#e87ba4", "#d55181"), ("Giới thiệu / Liên hệ / FAQ", "#008300", "#008300"),
        ("Landing", "#6250d6", "#9085e9")]
MAU_KHAC = ("#9a9994", "#8a8984")
MAU_LOAI = {name: (light, dark) for name, light, dark in _MAU}


def _nhom_mau(loai):
    return loai if loai in MAU_LOAI else "Khác (chính sách, trang khác)"


def graph(run):
    """→ (nodes {url: rec}, edges [(src, dst, vi_tri)], uoc_luong: bool). Chỉ trang HTML trả 200, link đã đi qua chuyển hướng."""
    pages = run["pages"]
    nodes = {u: p for u, p in pages.items()
             if p.get("status") == 200 and not p.get("chuyen_huong") and "title" in p}

    def resolve(u):
        p = pages.get(u)
        if p and p.get("chuyen_huong"):
            u = p.get("final_url") or u
        return u if u in nodes else None

    has_zone = any("link_vi_tri" in p for p in nodes.values())
    freq = defaultdict(int)
    if not has_zone:
        for p in nodes.values():
            for d in set(p.get("internal_links") or []):
                freq[d] += 1
    n = max(len(nodes), 1)
    edges = {}
    for src, p in nodes.items():
        zones = p.get("link_vi_tri") or {}
        for d in p.get("internal_links") or []:
            dst = resolve(d)
            if not dst or dst == src:
                continue
            z = zones.get(d) if has_zone else ("menu" if freq[d] >= 0.5 * n else "noi_dung")
            z = z or "noi_dung"
            rank = {"noi_dung": 3, "phu": 2, "menu": 1}
            if rank[z] > rank.get(edges.get((src, dst)), 0):
                edges[(src, dst)] = z
    return nodes, [(s, d, z) for (s, d), z in edges.items()], not has_zone


TRONG_SO = {"noi_dung": 1.0, "phu": 0.6, "menu": 0.25}


def pagerank(nodes, edges, d=0.85, iters=60, weights=TRONG_SO):
    """PageRank nội bộ có trọng số: link trong nội dung nặng nhất, menu / chân trang nhẹ (kiểu "người đọc hợp lý":
    link biên tập viên đặt trong bài được bấm nhiều hơn link lặp ở mọi trang). Trang không link ra chia đều.
    → {url: 0–100, trang mạnh nhất = 100}."""
    ids = list(nodes)
    if not ids:
        return {}
    out = defaultdict(dict)
    for s, t, z in edges:
        out[s][t] = weights.get(z, 1.0)
    n = len(ids)
    pr = dict.fromkeys(ids, 1 / n)
    for _ in range(iters):
        dangling = sum(pr[u] for u in ids if not out[u])
        new = dict.fromkeys(ids, (1 - d) / n + d * dangling / n)
        for u in ids:
            tot = sum(out[u].values())
            for v, w in out[u].items():
                new[v] += d * pr[u] * w / tot
        pr = new
    top = max(pr.values()) or 1
    return {u: round(100 * v / top, 1) for u, v in pr.items()}


def metrics(run):
    """Chỉ số từng trang → list dict (đã sắp theo sức mạnh giảm dần)."""
    nodes, edges, est = graph(run)
    pr = pagerank(nodes, edges)
    vao = defaultdict(lambda: defaultdict(set))
    ra = defaultdict(lambda: defaultdict(set))
    for s, t, z in edges:
        vao[t][z].add(s)
        ra[s][z].add(t)
    rows = []
    for u, p in nodes.items():
        idx = not p.get("noindex")
        v_nd, v_phu, v_menu = (len(vao[u][k]) for k in ("noi_dung", "phu", "menu"))
        r_nd, r_phu = len(ra[u]["noi_dung"]), len(ra[u]["phu"])
        loai_u = loai_trang(u, rec=p)
        mo_coi = idx and loai_u != "Trang chủ" and v_nd + v_phu == 0
        cut = idx and r_nd + r_phu == 0
        rows.append({"url": u, "path": p.get("path") or u, "loai": loai_u, "lang": ngon_ngu(u), "index": idx,
                     "suc_manh": pr.get(u, 0), "vao_nd": v_nd, "vao_phu": v_phu, "vao_menu": v_menu,
                     "vao_tong": len(set().union(*vao[u].values())) if vao[u] else 0,
                     "ra_nd": r_nd, "ra_tong": len(set().union(*ra[u].values())) if ra[u] else 0,
                     "do_sau": p.get("do_sau"), "mo_coi": mo_coi, "trang_cut": cut})
    rows.sort(key=lambda r: -r["suc_manh"])
    return rows, est


def table(rows):
    import pandas as pd
    return pd.DataFrame([{
        "URL": r["path"], "Loại trang": r["loai"], "Ngôn ngữ": r["lang"].upper(), "Index": "index" if r["index"] else "noindex",
        "Sức mạnh nội bộ": r["suc_manh"], "Link vào – nội dung": r["vao_nd"], "Link vào – khối phụ": r["vao_phu"],
        "Link vào – menu": r["vao_menu"], "Link ra – nội dung": r["ra_nd"],
        "Cách trang chủ": r["do_sau"],
        "Ghi chú": " · ".join(x for x in ["🟡 mồ côi (không link nội dung nào trỏ tới)" if r["mo_coi"] else "",
                                          "🟡 trang cụt (không link ra trong nội dung)" if r["trang_cut"] else ""] if x),
    } for r in rows])


def _gan_cum_chu_de(rows, clusters=None):
    """Ánh xạ mỗi URL trong `rows` sang (ten_cum, vai_tro) từ danh sách Topic Cluster (nếu có)."""
    if clusters is None:
        try:
            from . import cum_chu_de as ccd
            clusters = ccd.list_clusters()
        except Exception:  # noqa: BLE001
            clusters = []
    by_path = {}
    for c in clusters or []:
        ten = (c.get("ten") or "").strip()
        if not ten:
            continue
        for role, key in (("pillar", "pillars"), ("category", "categories"), ("cluster", "clusters")):
            for p in c.get(key) or []:
                np = _chuan_path(p)
                if np and np not in by_path:
                    by_path[np] = (ten, role)
    out = {}
    has_tc = False
    for r in rows:
        np = _chuan_path(r.get("path") or r.get("url") or "")
        if np in by_path:
            out[r["url"]] = by_path[np]
            has_tc = True
        else:
            out[r["url"]] = (_nhom_mau(r["loai"]), "")
    return out, has_tc


def graph_html(run, rows, zones, height=680, dark=False, clusters=None, layout="force"):
    """HTML bản đồ tương tác (vis-network 9.1.9 từ jsDelivr).
    zones = vị trí link muốn vẽ; nút = các trang trong rows; layout = 'force' | 'depth' | 'cluster'."""
    nodes_all, edges, _ = graph(run)
    keep = {r["url"] for r in rows}
    cum_map, has_tc = _gan_cum_chu_de(rows, clusters=clusters)
    top_ids = {r["url"] for r in sorted(rows, key=lambda x: -x["suc_manh"])[:15]}
    important_types = {"Trang chủ", "Sản phẩm / Dịch vụ", "Bảng giá", "Blog – danh mục", "Landing"}
    groups = {}
    nd = []
    for r in rows:
        g = _nhom_mau(r["loai"])
        groups[g] = MAU_LOAI.get(r["loai"], MAU_KHAC)
        label = r["path"].rstrip("/").rsplit("/", 1)[-1] or ("/en/" if r["path"].startswith("/en") else "/")
        cl_name, cl_role = cum_map.get(r["url"], (g, ""))
        do_sau = r.get("do_sau")
        depth_str = f"Tầng {do_sau}" if isinstance(do_sau, int) else "Chưa rõ"
        title = (f"{r['path']}\n{r['loai']} · {r['lang'].upper()} · {'index' if r['index'] else 'noindex'}\n"
                 f"Sức mạnh nội bộ: {r['suc_manh']} · Cách trang chủ: {depth_str}\n"
                 f"Link vào: nội dung {r['vao_nd']} · khối phụ {r['vao_phu']} · menu {r['vao_menu']}\n"
                 f"Link ra trong nội dung: {r['ra_nd']}"
                 + (f"\nCụm chủ đề: {cl_name}" if cl_role else "")
                 + ("\n🟡 Trang mồ côi" if r["mo_coi"] else "") + ("\n🟡 Trang cụt" if r["trang_cut"] else ""))
        imp = (r["url"] in top_ids) or (r["loai"] in important_types) or (cl_role == "pillar")
        nd.append({"id": r["url"], "path": r["path"], "label": label[:28], "title": title, "group": g,
                   "loai": r["loai"], "lang": r["lang"].upper(), "index": bool(r["index"]),
                   "suc_manh": r["suc_manh"], "vao_nd": r["vao_nd"], "vao_phu": r["vao_phu"],
                   "vao_menu": r["vao_menu"], "ra_nd": r["ra_nd"],
                   "do_sau": do_sau if isinstance(do_sau, int) else None,
                   "mo_coi": bool(r["mo_coi"]), "trang_cut": bool(r["trang_cut"]),
                   "cluster": cl_name, "cluster_role": cl_role, "important": bool(imp),
                   "value": round(1 + math.sqrt(max(r["suc_manh"], 0.1)), 2),
                   "shapeProperties": {"borderDashes": [3, 3] if not r["index"] else False},
                   "borderWidth": 3 if (r["mo_coi"] or r["trang_cut"]) else 1})
    ed = [{"from": s, "to": t, "z": z} for s, t, z in edges if z in zones and s in keep and t in keep]
    layout_mode = layout if layout in ("force", "depth", "cluster") else "force"
    data = json.dumps({"nodes": nd, "edges": ed, "groups": groups, "has_tc": has_tc,
                       "layout": layout_mode}, ensure_ascii=False).replace("</", "<\\/")
    return _TEMPLATE.replace("__DATA__", data).replace("__H__", str(height)).replace("__DARK__", "true" if dark else "false")


_TEMPLATE = r"""<!doctype html><html><head><meta charset="utf-8">
<script src="https://cdn.jsdelivr.net/npm/vis-network@9.1.9/standalone/umd/vis-network.min.js"></script>
<style>
  *{box-sizing:border-box}
  html,body{margin:0;padding:0;background:transparent;font-family:"Be Vietnam Pro","Source Sans",system-ui,sans-serif}
  #wrap{position:relative;height:__H__px;border-radius:14px;border:1px solid var(--line);background:var(--card);overflow:hidden}
  #wrap:fullscreen{height:100vh;border-radius:0;border:none}
  #net{position:absolute;inset:0}
  #topbar{position:absolute;left:10px;right:10px;top:10px;display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;pointer-events:none;z-index:10}
  .tb-group{display:flex;align-items:center;gap:6px;flex-wrap:wrap;pointer-events:auto}
  #search-box{position:relative;width:250px;max-width:44vw}
  #search-in{width:100%;font:12px/1.3 inherit;padding:6px 26px 6px 10px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--ink);outline:none;box-shadow:0 1px 4px rgba(0,0,0,.05)}
  #search-in:focus{border-color:var(--accent)}
  #search-clr{position:absolute;right:6px;top:50%;transform:translateY(-50%);border:none;background:transparent;color:var(--muted);cursor:pointer;font-size:13px;display:none;padding:0 4px}
  #search-dd{position:absolute;left:0;right:0;top:calc(100% + 4px);max-height:240px;overflow-y:auto;background:var(--card);border:1px solid var(--line);border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.15);display:none;z-index:30}
  .s-item{padding:6px 10px;font-size:12px;cursor:pointer;border-bottom:1px solid var(--line-soft);display:flex;justify-content:space-between;gap:8px;align-items:center}
  .s-item:last-child{border-bottom:none}
  .s-item:hover,.s-item.act{background:var(--accent-soft);color:var(--accent)}
  .s-path{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1}
  .s-meta{font-size:10.5px;color:var(--muted);flex-shrink:0}
  .seg{display:inline-flex;background:var(--bg-soft);border:1px solid var(--line);border-radius:8px;padding:2px;gap:2px}
  .seg button,.act-btn{font:12px/1.2 inherit;padding:5px 9px;border-radius:6px;border:1px solid transparent;background:transparent;color:var(--muted);cursor:pointer;white-space:nowrap}
  .seg button:hover{color:var(--ink)}
  .seg button.active{background:var(--card);color:var(--accent);border-color:var(--line);font-weight:600;box-shadow:0 1px 2px rgba(0,0,0,.06)}
  .act-btn{background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:5px 10px}
  .act-btn:hover{border-color:var(--accent);color:var(--accent)}
  .act-btn.on{background:var(--accent-soft);color:var(--accent);border-color:var(--accent)}
  #info{position:absolute;left:12px;bottom:10px;right:12px;font-size:11.5px;color:var(--muted);pointer-events:none;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;z-index:5}
  #dir-legend{display:none;align-items:center;gap:10px;background:var(--card);border:1px solid var(--line);padding:3px 9px;border-radius:999px;font-size:11.5px;color:var(--ink);pointer-events:auto}
  #dir-legend span{display:inline-flex;align-items:center;gap:4px}
  #dir-legend i{display:inline-block;width:12px;height:3px;border-radius:2px}
  #panel{position:absolute;right:10px;top:52px;bottom:38px;width:290px;max-width:82vw;background:var(--card);border:1px solid var(--line);border-radius:12px;box-shadow:0 8px 26px rgba(0,0,0,.14);display:none;flex-direction:column;z-index:20;overflow:hidden}
  #panel-hd{padding:10px 12px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
  #panel-path{font-size:12.5px;font-weight:600;color:var(--ink);word-break:break-all;line-height:1.35}
  #panel-close{border:none;background:transparent;color:var(--muted);cursor:pointer;font-size:16px;line-height:1;padding:0 2px}
  #panel-close:hover{color:var(--ink)}
  #panel-meta{padding:8px 12px;border-bottom:1px solid var(--line-soft);font-size:11.5px;color:var(--muted);display:flex;flex-wrap:wrap;gap:5px;align-items:center}
  .badge{display:inline-block;padding:2px 7px;border-radius:999px;font-size:11px;background:var(--bg-soft);color:var(--ink);border:1px solid var(--line)}
  .badge-warn{background:rgba(234,179,8,.14);color:#a16207;border-color:rgba(234,179,8,.4)}
  .dark .badge-warn{color:#fde047}
  #panel-open{display:inline-block;margin-left:auto;font-size:11.5px;color:var(--accent);text-decoration:none;font-weight:600}
  #panel-open:hover{text-decoration:underline}
  #panel-tabs{display:flex;border-bottom:1px solid var(--line);background:var(--bg-soft)}
  .ptab{flex:1;border:none;background:transparent;padding:7px 4px;font:11.5px inherit;color:var(--muted);cursor:pointer;border-bottom:2px solid transparent}
  .ptab.active{color:var(--ink);font-weight:600;border-bottom-color:var(--accent);background:var(--card)}
  .dot-in{color:var(--c-in)} .dot-out{color:var(--c-out)} .dot-both{color:var(--c-both)}
  #panel-list{flex:1;overflow-y:auto;padding:6px 8px}
  .plink{width:100%;text-align:left;border:none;background:transparent;padding:6px 7px;border-radius:6px;cursor:pointer;display:flex;justify-content:space-between;align-items:center;gap:6px;font:11.5px/1.3 inherit;color:var(--ink)}
  .plink:hover{background:var(--accent-soft);color:var(--accent)}
  .plink-p{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1}
  .plink-z{font-size:10px;color:var(--muted);flex-shrink:0}
  .pempty{padding:14px 8px;text-align:center;font-size:11.5px;color:var(--muted)}
  div.vis-tooltip{white-space:pre-line;font:12px/1.5 "Be Vietnam Pro",sans-serif;background:var(--card);color:var(--ink);
       border:1px solid var(--line);border-radius:8px;padding:8px 10px;box-shadow:0 4px 14px rgba(0,0,0,.15)}
  .light{--card:#ffffff;--bg-soft:#f8fafc;--line:#e2e8f0;--line-soft:#f1f5f9;--ink:#1e293b;--muted:#64748b;--accent:#2563eb;--accent-soft:#eff6ff;--c-in:#16a34a;--c-out:#ea580c;--c-both:#7c3aed}
  .dark{--card:#162036;--bg-soft:#0f172a;--line:#26324a;--line-soft:#1e293b;--ink:#e2e8f0;--muted:#94a3b8;--accent:#60a5fa;--accent-soft:rgba(96,165,250,.15);--c-in:#4ade80;--c-out:#fb923c;--c-both:#a78bfa}
</style></head><body>
<div id="wrap">
  <div id="net"></div>
  <div id="topbar">
    <div class="tb-group">
      <div id="search-box">
        <input id="search-in" type="text" placeholder="Tìm &amp; phóng tới URL..." autocomplete="off">
        <button id="search-clr" title="Xoá tìm kiếm">×</button>
        <div id="search-dd"></div>
      </div>
      <div class="seg" id="layout-seg" title="Đổi cách sắp xếp sơ đồ">
        <button data-l="force" class="active">Tự do</button>
        <button data-l="depth">Theo tầng độ sâu</button>
        <button data-l="cluster">Gom theo cụm</button>
      </div>
    </div>
    <div class="tb-group">
      <button class="act-btn" id="btn-lbl" title="Bật/tắt hiện tất cả tên URL">Hiện hết tên</button>
      <button class="act-btn" id="btn-reset" title="Bỏ chọn, xem lại toàn bộ">Xem toàn bộ</button>
      <button class="act-btn" id="btn-png" title="Tải ảnh PNG của sơ đồ">Ảnh PNG</button>
      <button class="act-btn" id="btn-fs" title="Phóng to toàn màn hình">Toàn màn hình</button>
    </div>
  </div>
  <div id="panel">
    <div id="panel-hd"><div id="panel-path"></div><button id="panel-close" title="Đóng">×</button></div>
    <div id="panel-meta"></div>
    <div id="panel-tabs">
      <button class="ptab active" data-t="in"><span class="dot-in">●</span> Vào (<span id="cnt-in">0</span>)</button>
      <button class="ptab" data-t="out"><span class="dot-out">●</span> Ra (<span id="cnt-out">0</span>)</button>
      <button class="ptab" data-t="both"><span class="dot-both">●</span> 2 chiều (<span id="cnt-both">0</span>)</button>
    </div>
    <div id="panel-list"></div>
  </div>
  <div id="info">
    <span id="hint">Rê chuột xem nhanh · bấm một trang xem link vào/ra · lăn chuột phóng to để hiện đủ tên</span>
    <div id="dir-legend">
      <span><i style="background:var(--c-in)"></i>Link vào</span>
      <span><i style="background:var(--c-out)"></i>Link ra</span>
      <span><i style="background:var(--c-both)"></i>2 chiều</span>
    </div>
  </div>
</div>
<script>
const D = __DATA__;
let dark = __DARK__;
try { const t = window.parent.document.documentElement.dataset.hdrTheme; if (t) dark = t === "dark"; } catch (e) {}
document.body.className = dark ? "dark" : "light";

const ink = dark ? "#e2e8f0" : "#1e293b";
const muted = dark ? "#94a3b8" : "#64748b";
const bgCard = dark ? "#162036" : "#ffffff";
const C_IN = dark ? "#4ade80" : "#16a34a";
const C_OUT = dark ? "#fb923c" : "#ea580c";
const C_BOTH = dark ? "#a78bfa" : "#7c3aed";
const ZC = {
  noi_dung: dark ? "rgba(148,163,184,.34)" : "rgba(71,85,105,.26)",
  phu: dark ? "rgba(148,163,184,.22)" : "rgba(100,116,139,.18)",
  menu: dark ? "rgba(148,163,184,.10)" : "rgba(100,116,139,.09)"
};
const ZNAME = {noi_dung: "Nội dung", phu: "Khối phụ", menu: "Menu"};
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

const groups = {};
for (const [g, c] of Object.entries(D.groups)) {
  const col = dark ? c[1] : c[0];
  groups[g] = {color: {background: col, border: dark ? "#0f172a" : "#ffffff",
                       highlight: {background: col, border: ink}, hover: {background: col, border: ink}}};
}

const nodeById = {};
D.nodes.forEach(n => { nodeById[n.id] = n; });

const baseFont = {color: ink, size: 12, strokeWidth: 3, strokeColor: bgCard};
let showAllLabels = false;
let selectedId = null;
let selectedNeighbors = new Set();
let currentLayout = D.layout || "force";
let forcePos = null;
let overlayGuides = null; // {type: 'depth', lanes: [...]} | {type: 'cluster', boxes: [...]}

const nodes = new vis.DataSet(D.nodes.map(n => ({
  ...n, _label: n.label, label: n.important ? n.label : "", shape: "dot", font: baseFont
})));
const edges = new vis.DataSet(D.edges.map((e, i) => ({
  id: i, from: e.from, to: e.to, z: e.z,
  color: {color: ZC[e.z], highlight: dark ? "#60a5fa" : "#2563eb", hover: dark ? "#60a5fa" : "#2563eb"},
  dashes: e.z === "phu" ? [4, 4] : false,
  width: e.z === "menu" ? 0.55 : (e.z === "phu" ? 0.8 : 0.95),
  arrows: {to: {enabled: true, scaleFactor: 0.42}}
})));

const net = new vis.Network(document.getElementById("net"), {nodes, edges}, {
  groups,
  nodes: {scaling: {min: 7, max: 32}},
  edges: {smooth: {type: "continuous", roundness: 0.25}, selectionWidth: 1.5},
  physics: {
    solver: "forceAtlas2Based",
    forceAtlas2Based: {gravitationalConstant: -115, centralGravity: 0.008, springLength: 175, springConstant: 0.05, damping: 0.45, avoidOverlap: 0.85},
    stabilization: {iterations: 450, updateInterval: 25}
  },
  interaction: {hover: true, tooltipDelay: 120, navigationButtons: false, keyboard: false}
});

function refreshLabels(hoverId) {
  const scale = net.getScale();
  const zoomed = scale >= 0.72;
  const ups = [];
  nodes.forEach(n => {
    const want = showAllLabels || zoomed || n.important || n.id === hoverId ||
                 (selectedId && selectedNeighbors.has(n.id));
    const lbl = want ? n._label : "";
    if (n.label !== lbl) ups.push({id: n.id, label: lbl});
  });
  if (ups.length) nodes.update(ups);
}

net.once("stabilizationIterationsDone", () => {
  net.setOptions({physics: false});
  forcePos = net.getPositions();
  if (currentLayout !== "force") applyLayout(currentLayout, false);
  else { net.fit({animation: false}); refreshLabels(null); }
});

net.on("zoom", () => refreshLabels(null));
net.on("hoverNode", p => refreshLabels(p.node));
net.on("blurNode", () => refreshLabels(null));

// ---- Vẽ khung phân tầng / vòng cụm trên canvas ----
net.on("beforeDrawing", ctx => {
  if (!overlayGuides) return;
  ctx.save();
  if (overlayGuides.type === "depth") {
    const {lanes, minX, maxX} = overlayGuides;
    ctx.font = '600 13px "Be Vietnam Pro", sans-serif';
    lanes.forEach(l => {
      ctx.strokeStyle = dark ? "rgba(148,163,184,0.16)" : "rgba(100,116,139,0.18)";
      ctx.lineWidth = 1;
      ctx.setLineDash([6, 6]);
      ctx.beginPath();
      ctx.moveTo(minX - 60, l.y);
      ctx.lineTo(maxX + 60, l.y);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = dark ? "rgba(226,232,240,0.65)" : "rgba(30,41,59,0.58)";
      ctx.textAlign = "left";
      ctx.fillText(l.title, minX - 54, l.y - 12);
    });
  } else if (overlayGuides.type === "cluster") {
    ctx.font = '600 13px "Be Vietnam Pro", sans-serif';
    overlayGuides.boxes.forEach(b => {
      ctx.fillStyle = dark ? "rgba(30,41,59,0.38)" : "rgba(241,245,249,0.62)";
      ctx.strokeStyle = dark ? "rgba(148,163,184,0.22)" : "rgba(148,163,184,0.38)";
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.arc(b.cx, b.cy, b.r, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = dark ? "rgba(226,232,240,0.78)" : "rgba(30,41,59,0.72)";
      ctx.textAlign = "center";
      ctx.fillText(b.title, b.cx, b.cy - b.r - 10);
    });
  }
  ctx.restore();
});

// ---- 3 chế độ bố cục ----
function computeDepthLayout() {
  const buckets = new Map();
  const keyOf = n => {
    if (n.do_sau === 0 || n.loai === "Trang chủ") return 0;
    if (typeof n.do_sau === "number") return Math.min(n.do_sau, 4);
    return 99;
  };
  D.nodes.forEach(n => {
    const k = keyOf(n);
    if (!buckets.has(k)) buckets.set(k, []);
    buckets.get(k).push(n);
  });
  const keys = Array.from(buckets.keys()).sort((a, b) => a - b);
  const titleOf = k => k === 0 ? "Tầng 0 · Trang chủ" : (k === 4 ? "Tầng 4+ (quá sâu)" : (k === 99 ? "Chưa rõ độ sâu / Mồ côi" : `Tầng ${k}`));
  const pos = {};
  const lanes = [];
  let y = 0, minX = -320, maxX = 320;
  keys.forEach(k => {
    const list = buckets.get(k).slice().sort((a, b) => (a.group.localeCompare(b.group)) || (b.suc_manh - a.suc_manh));
    const perRow = Math.max(12, Math.min(20, Math.ceil(Math.sqrt(list.length) * 3)));
    const rowsN = Math.ceil(list.length / perRow);
    lanes.push({y: y - 34, title: `${titleOf(k)} (${list.length})`});
    const gapX = 115, gapY = 74;
    for (let r = 0; r < rowsN; r++) {
      const slice = list.slice(r * perRow, (r + 1) * perRow);
      const w = (slice.length - 1) * gapX;
      slice.forEach((n, idx) => {
        const x = -w / 2 + idx * gapX + (r % 2 ? 28 : 0);
        const ny = y + r * gapY;
        pos[n.id] = {x, y: ny};
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
      });
    }
    y += rowsN * gapY + 115;
  });
  return {pos, guides: {type: "depth", lanes, minX, maxX}};
}

function computeClusterLayout() {
  const buckets = new Map();
  D.nodes.forEach(n => {
    const k = n.cluster || n.group || "Khác";
    if (!buckets.has(k)) buckets.set(k, []);
    buckets.get(k).push(n);
  });
  const entries = Array.from(buckets.entries()).sort((a, b) => b[1].length - a[1].length);
  const cols = Math.max(1, Math.ceil(Math.sqrt(entries.length)));
  const pos = {};
  const boxes = [];
  const cell = 430;
  entries.forEach(([name, list], idx) => {
    list.sort((a, b) => ((b.cluster_role === "pillar") - (a.cluster_role === "pillar")) || (b.suc_manh - a.suc_manh));
    const col = idx % cols, row = Math.floor(idx / cols);
    const cx = col * cell, cy = row * cell;
    let maxR = 65;
    list.forEach((n, i) => {
      if (i === 0) {
        pos[n.id] = {x: cx, y: cy};
      } else {
        const ring = i <= 8 ? 1 : (i <= 22 ? 2 : 3);
        const inRing = ring === 1 ? Math.min(8, list.length - 1) : (ring === 2 ? Math.min(14, list.length - 9) : Math.max(1, list.length - 23));
        const idxInRing = ring === 1 ? i - 1 : (ring === 2 ? i - 9 : i - 23);
        const r = ring * 68 + (ring > 1 ? 10 : 0);
        const ang = (idxInRing / inRing) * Math.PI * 2 + ring * 0.4;
        pos[n.id] = {x: cx + Math.cos(ang) * r, y: cy + Math.sin(ang) * r};
        if (r + 36 > maxR) maxR = r + 36;
      }
    });
    boxes.push({cx, cy, r: Math.min(maxR, 195), title: `${name} (${list.length})`});
  });
  return {pos, guides: {type: "cluster", boxes}};
}

function applyLayout(mode, animate = true) {
  currentLayout = mode;
  document.querySelectorAll("#layout-seg button").forEach(b => b.classList.toggle("active", b.dataset.l === mode));
  net.setOptions({physics: false});
  let posMap = null;
  if (mode === "force") {
    overlayGuides = null;
    posMap = forcePos;
  } else if (mode === "depth") {
    const res = computeDepthLayout();
    posMap = res.pos;
    overlayGuides = res.guides;
  } else {
    const res = computeClusterLayout();
    posMap = res.pos;
    overlayGuides = res.guides;
  }
  if (posMap) {
    nodes.update(D.nodes.map(n => posMap[n.id] ? {id: n.id, x: posMap[n.id].x, y: posMap[n.id].y} : {id: n.id}));
  }
  net.redraw();
  net.fit({animation: animate ? {duration: 380, easingFunction: "easeInOutQuad"} : false});
  setTimeout(() => refreshLabels(null), animate ? 420 : 60);
}

document.querySelectorAll("#layout-seg button").forEach(b => {
  b.onclick = () => applyLayout(b.dataset.l, true);
});

// ---- Tách màu Link VÀO / RA / 2 CHIỀU + Thẻ chi tiết ----
const panel = document.getElementById("panel");
const dirLegend = document.getElementById("dir-legend");
let panelData = {in: [], out: [], both: []};
let activePanelTab = "in";

function renderPanelList() {
  const box = document.getElementById("panel-list");
  const list = panelData[activePanelTab] || [];
  if (!list.length) {
    box.innerHTML = '<div class="pempty">Không có liên kết nào trong mục này.</div>';
    return;
  }
  box.innerHTML = "";
  list.forEach(item => {
    const btn = document.createElement("button");
    btn.className = "plink";
    btn.title = item.path;
    btn.innerHTML = `<span class="plink-p">${esc(item.path)}</span><span class="plink-z">${esc(ZNAME[item.z] || "")}</span>`;
    btn.onclick = () => focusNode(item.id);
    box.appendChild(btn);
  });
}

document.querySelectorAll(".ptab").forEach(t => {
  t.onclick = () => {
    activePanelTab = t.dataset.t;
    document.querySelectorAll(".ptab").forEach(x => x.classList.toggle("active", x.dataset.t === activePanelTab));
    renderPanelList();
  };
});

function selectNode(id) {
  const info = nodeById[id];
  if (!info) return;
  selectedId = id;
  const inMap = new Map(), outMap = new Map();
  D.edges.forEach(e => {
    if (e.to === id && e.from !== id) inMap.set(e.from, e.z);
    if (e.from === id && e.to !== id) outMap.set(e.to, e.z);
  });
  const bothSet = new Set();
  inMap.forEach((_, u) => { if (outMap.has(u)) bothSet.add(u); });

  selectedNeighbors = new Set([id, ...inMap.keys(), ...outMap.keys()]);
  edges.update(edges.get().map(e => {
    const isIn = e.to === id && e.from !== id;
    const isOut = e.from === id && e.to !== id;
    if (!isIn && !isOut) return {id: e.id, hidden: true};
    const peer = isIn ? e.from : e.to;
    const col = bothSet.has(peer) ? C_BOTH : (isIn ? C_IN : C_OUT);
    return {id: e.id, hidden: false, width: 2.1, color: {color: col, highlight: col, hover: col}};
  }));
  nodes.update(nodes.get().map(n => ({
    id: n.id, opacity: selectedNeighbors.has(n.id) ? 1 : 0.14
  })));
  refreshLabels(id);

  // Cập nhật thẻ chi tiết
  document.getElementById("panel-path").textContent = info.path;
  const meta = document.getElementById("panel-meta");
  const dStr = typeof info.do_sau === "number" ? `Tầng ${info.do_sau}` : "Chưa rõ tầng";
  let badges = `<span class="badge">${esc(info.loai)}</span><span class="badge">SM: ${esc(info.suc_manh)}</span><span class="badge">${esc(dStr)}</span>`;
  if (info.mo_coi) badges += `<span class="badge badge-warn">Mồ côi</span>`;
  if (info.trang_cut) badges += `<span class="badge badge-warn">Trang cụt</span>`;
  if (!info.index) badges += `<span class="badge badge-warn">noindex</span>`;
  badges += `<a id="panel-open" href="${esc(info.id)}" target="_blank" rel="noopener">Mở trang ↗</a>`;
  meta.innerHTML = badges;

  const toList = (map, filterFn) => Array.from(map.entries())
    .filter(([u]) => filterFn(u))
    .map(([u, z]) => ({id: u, path: (nodeById[u] && nodeById[u].path) || u, z, sm: (nodeById[u] && nodeById[u].suc_manh) || 0}))
    .sort((a, b) => b.sm - a.sm);

  panelData = {
    in: toList(inMap, u => !bothSet.has(u)),
    out: toList(outMap, u => !bothSet.has(u)),
    both: toList(inMap, u => bothSet.has(u))
  };
  document.getElementById("cnt-in").textContent = panelData.in.length;
  document.getElementById("cnt-out").textContent = panelData.out.length;
  document.getElementById("cnt-both").textContent = panelData.both.length;
  if (!panelData[activePanelTab].length) {
    activePanelTab = panelData.in.length ? "in" : (panelData.out.length ? "out" : "both");
    document.querySelectorAll(".ptab").forEach(x => x.classList.toggle("active", x.dataset.t === activePanelTab));
  }
  renderPanelList();
  panel.style.display = "flex";
  dirLegend.style.display = "inline-flex";
}

function reset() {
  selectedId = null;
  selectedNeighbors = new Set();
  panel.style.display = "none";
  dirLegend.style.display = "none";
  nodes.update(nodes.get().map(n => ({id: n.id, opacity: 1})));
  edges.update(edges.get().map(e => ({
    id: e.id, hidden: false,
    width: e.z === "menu" ? 0.55 : (e.z === "phu" ? 0.8 : 0.95),
    color: {color: ZC[e.z], highlight: dark ? "#60a5fa" : "#2563eb", hover: dark ? "#60a5fa" : "#2563eb"}
  })));
  refreshLabels(null);
}

function focusNode(id) {
  net.selectNodes([id]);
  selectNode(id);
  net.focus(id, {scale: Math.max(net.getScale(), 1.1), animation: {duration: 420, easingFunction: "easeInOutQuad"}});
}

net.on("click", p => {
  if (!p.nodes.length) { reset(); return; }
  selectNode(p.nodes[0]);
});
document.getElementById("panel-close").onclick = () => { net.unselectAll(); reset(); };

// ---- Tìm & phóng tới URL ----
const sIn = document.getElementById("search-in");
const sClr = document.getElementById("search-clr");
const sDd = document.getElementById("search-dd");
let sHits = [], sIdx = -1;

function renderSearch() {
  const q = sIn.value.trim().toLowerCase();
  sClr.style.display = q ? "block" : "none";
  if (!q) { sDd.style.display = "none"; sHits = []; sIdx = -1; return; }
  sHits = D.nodes.filter(n => n.path.toLowerCase().includes(q) || n.loai.toLowerCase().includes(q))
                 .sort((a, b) => b.suc_manh - a.suc_manh).slice(0, 12);
  if (!sHits.length) {
    sDd.innerHTML = '<div class="pempty">Không thấy URL khớp.</div>';
    sDd.style.display = "block";
    return;
  }
  sIdx = 0;
  sDd.innerHTML = "";
  sHits.forEach((n, i) => {
    const el = document.createElement("div");
    el.className = "s-item" + (i === 0 ? " act" : "");
    el.innerHTML = `<span class="s-path">${esc(n.path)}</span><span class="s-meta">SM ${esc(n.suc_manh)}</span>`;
    el.onmousedown = ev => { ev.preventDefault(); pickSearch(n); };
    sDd.appendChild(el);
  });
  sDd.style.display = "block";
}
function pickSearch(n) {
  sIn.value = n.path;
  sClr.style.display = "block";
  sDd.style.display = "none";
  focusNode(n.id);
}
sIn.oninput = renderSearch;
sIn.onfocus = renderSearch;
sIn.onblur = () => setTimeout(() => { sDd.style.display = "none"; }, 140);
sIn.onkeydown = ev => {
  if (!sHits.length) return;
  if (ev.key === "ArrowDown") { ev.preventDefault(); sIdx = (sIdx + 1) % sHits.length; }
  else if (ev.key === "ArrowUp") { ev.preventDefault(); sIdx = (sIdx - 1 + sHits.length) % sHits.length; }
  else if (ev.key === "Enter") { ev.preventDefault(); pickSearch(sHits[Math.max(0, sIdx)]); return; }
  else if (ev.key === "Escape") { sDd.style.display = "none"; return; }
  else return;
  sDd.querySelectorAll(".s-item").forEach((el, i) => el.classList.toggle("act", i === sIdx));
};
sClr.onclick = () => { sIn.value = ""; sClr.style.display = "none"; sDd.style.display = "none"; net.unselectAll(); reset(); };

// ---- Nút thanh công cụ ----
const btnLbl = document.getElementById("btn-lbl");
btnLbl.onclick = () => {
  showAllLabels = !showAllLabels;
  btnLbl.classList.toggle("on", showAllLabels);
  refreshLabels(selectedId);
};
document.getElementById("btn-reset").onclick = () => {
  net.unselectAll();
  reset();
  net.fit({animation: true});
};
document.getElementById("btn-png").onclick = () => {
  const src = document.querySelector("#net canvas");
  if (!src) return;
  const out = document.createElement("canvas");
  out.width = src.width; out.height = src.height;
  const ctx = out.getContext("2d");
  ctx.fillStyle = bgCard;
  ctx.fillRect(0, 0, out.width, out.height);
  ctx.drawImage(src, 0, 0);
  const a = document.createElement("a");
  a.download = "ban-do-lien-ket-noi-bo.png";
  a.href = out.toDataURL("image/png");
  a.click();
};
const btnFs = document.getElementById("btn-fs");
const wrap = document.getElementById("wrap");
btnFs.onclick = async () => {
  try {
    if (!document.fullscreenElement) {
      if (window.frameElement) window.frameElement.setAttribute("allowfullscreen", "true");
      await wrap.requestFullscreen();
    } else {
      await document.exitFullscreen();
    }
  } catch (e) {
    try {
      const html = "<!doctype html>" + document.documentElement.outerHTML;
      const url = URL.createObjectURL(new Blob([html], {type: "text/html;charset=utf-8"}));
      window.open(url, "_blank");
    } catch (e2) {
      window.alert("Trình duyệt đang giới hạn chế độ toàn màn hình trong khung nhúng.");
    }
  }
};
document.addEventListener("fullscreenchange", () => {
  btnFs.textContent = document.fullscreenElement ? "Thu nhỏ" : "Toàn màn hình";
  setTimeout(() => { net.redraw(); net.fit({animation: false}); }, 120);
});
</script></body></html>"""


# ---------------------------------------------------------------- gợi ý thêm link
_STOP = set("và của cho các với một những là có được trong khi này đó để từ theo bằng như "
            "the and for with your how what".split())


def _words(rec, extra_stop=()):
    import re
    stop = _STOP | set(extra_stop)
    text = " ".join([rec.get("title") or "", " ".join(rec.get("h1") or []), (rec.get("path") or "").replace("-", " ")])
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) > 2 and w not in stop}


def goi_y(run, rows, url, huong="nguon", n=3):
    """Gợi ý link: huong="nguon" → trang NÊN LINK TỚI `url` (cho trang mồ côi);
    huong="dich" → trang mà `url` nên link sang (cho trang cụt). Cùng ngôn ngữ, index được, chưa có link nội dung,
    xếp theo độ giống chủ đề (chữ trong title / H1 / đường dẫn) rồi sức mạnh nội bộ."""
    import re
    from urllib.parse import urlparse
    host_words = set(re.findall(r"[a-z0-9]+", urlparse(run.get("base") or "").netloc.lower())) - {"www", "com", "vn", "net", "org"}
    nodes, edges, _ = graph(run)
    have = {(s, t) for s, t, z in edges if z in ("noi_dung", "phu")}
    me = nodes.get(url) or {}
    mw = _words(me, host_words)
    lang = ngon_ngu(url)
    out = []
    for r in rows:
        u = r["url"]
        if u == url or not r["index"] or r["lang"] != lang:
            continue
        if (huong == "nguon" and (u, url) in have) or (huong == "dich" and (url, u) in have):
            continue
        w = _words(nodes.get(u) or {}, host_words)
        sim = len(mw & w) / len(mw | w) if (mw | w) else 0
        out.append((sim, r["suc_manh"], r["path"]))
    out.sort(key=lambda x: (-x[0], -x[1]))
    return [p for s, _, p in out[:n] if s > 0] or [p for _, _, p in sorted(out, key=lambda x: -x[1])[:n]]


# ---------------------------------------------------------------- phát hiện Cơ hội Internal Link tự động theo Từ khoá đích
NGUON_TU_KHOA_LINK = {
    "tu_khoa": "Từ khoá mục tiêu",
    "topic_cluster": "Ma trận Cụm chủ đề",
    "gsc": "Từ khoá thực tế (GSC)",
}

_SKIP_SRC_PATH_RX = ("/lien-he/", "/en/contact/", "/contact/")
_PARAS_CACHE: dict[tuple, dict[str, list[str]]] = {}


def _chuan_path(raw_u: str, base: str = "") -> str:
    from urllib.parse import urlparse

    s = (raw_u or "").strip()
    if not s:
        return ""
    if s.startswith(("http://", "https://")):
        if base and not s.lower().startswith(base.rstrip("/").lower()):
            return ""
        s = urlparse(s).path or "/"
    else:
        s = s.split("?", 1)[0].split("#", 1)[0] or "/"
    if not s.startswith("/"):
        s = "/" + s
    return s


def _doan_van_chua_link(rec: dict, src_item: dict | None = None) -> list[str]:
    """Trích các đoạn văn/ý liệt kê trong vùng nội dung chính CHƯA nằm trong thẻ `<a>` (bỏ menu/header/footer/aside).
    Thay thế `<a>...</a>` bằng dấu ngăn `[đã gắn link]` để không bắt nhầm chữ đã có link và không ghép dính 2 vế quanh link."""
    import re
    from bs4 import BeautifulSoup

    src_item = src_item or {}
    html_raw = src_item.get("html") or rec.get("_html") or ""
    if html_raw:
        try:
            soup = BeautifulSoup(html_raw, "lxml")
            body = soup.body or soup
            for t in body.find_all(["script", "style", "noscript", "template", "svg", "form", "button"]):
                t.decompose()
            main = soup.find("main") or soup.find("article") or soup.find(attrs={"role": "main"}) or body
            for t_nav in main.find_all(["nav", "aside", "footer"]):
                t_nav.decompose()
            sec_rx = re.compile(r"(author|bio|related|post-nav|share|social|comment|breadcrumb|pagination|toc)", re.I)
            for blk in list(main.find_all(["div", "section"])):
                if not getattr(blk, "attrs", None):
                    continue
                cls_id = " ".join([*(blk.get("class") or []), blk.get("id") or ""])
                if cls_id and sec_rx.search(cls_id):
                    blk.decompose()
            for a_el in main.find_all("a"):
                a_el.replace_with(" [·] ")
            paras = []
            for el in main.find_all(["p", "li", "td"]):
                if el.find_parent(["nav", "aside", "header", "footer"]) or el.find(["p", "li"]):
                    continue
                txt = re.sub(r"\s+", " ", el.get_text(" ", strip=True).replace("\xa0", " ")).strip()
                if len(txt) >= 25:
                    paras.append(txt)
            if paras:
                return paras
        except Exception:  # noqa: BLE001
            pass

    txt_fallback = src_item.get("text") or rec.get("_main_text") or rec.get("_text") or rec.get("mo_bai") or ""
    txt_clean = re.sub(r"\s+", " ", txt_fallback.replace("\xa0", " ")).strip()
    return [txt_clean] if txt_clean else []


def _trich_cau_chua_tu_khoa(text: str, match_obj, radius: int = 75) -> str:
    import re

    s = max(0, match_obj.start() - radius)
    e = min(len(text), match_obj.end() + radius)
    pre = re.sub(r"\s+", " ", text[s:match_obj.start()]).lstrip()
    kw_hit = re.sub(r"\s+", " ", text[match_obj.start():match_obj.end()]).strip()
    post = re.sub(r"\s+", " ", text[match_obj.end():e]).rstrip()
    out = f"{'…' if s > 0 else ''}{pre} «{kw_hit}» {post}{'…' if e < len(text) else ''}"
    return re.sub(r"\s+", " ", out.replace("[·]", "…")).strip()


def thu_thap_tu_khoa_dich(
    run: dict,
    cfg: dict | None = None,
    gsc_an: dict | None = None,
    nguon_chon: list[str] | tuple[str, ...] | None = None,
) -> list[dict]:
    """Gom danh sách cặp `(tu_khoa, dst_path, nguon)` từ 3 nguồn (có lọc trang hợp lệ Index 200).
    Trả về list[{tu_khoa, dst_path, dst_url, nguon, nguon_ma}]."""
    import re
    from . import cum_chu_de as ccd, tu_khoa as tk

    if not run or not isinstance(run.get("pages"), dict):
        return []
    base = (run.get("base") or "").rstrip("/")
    nguon_set = set(nguon_chon or ("tu_khoa", "topic_cluster"))
    nodes, _, _ = graph(run)
    path_to_url = {}
    for u, p in nodes.items():
        if not p.get("noindex"):
            pth = p.get("path") or _chuan_path(u, base)
            path_to_url[pth] = u
            if pth != "/" and pth.endswith("/"):
                path_to_url.setdefault(pth.rstrip("/"), u)
            elif pth != "/":
                path_to_url.setdefault(pth + "/", u)

    def _resolve_dst(raw_p: str) -> tuple[str, str]:
        cp = _chuan_path(raw_p, base)
        if not cp or cp not in path_to_url:
            return "", ""
        u_full = path_to_url[cp]
        real_p = nodes[u_full].get("path") or _chuan_path(u_full, base)
        return real_p, u_full

    gsc_top_page = {}
    if gsc_an and isinstance(gsc_an.get("keywords"), list):
        for gk in gsc_an["keywords"]:
            gq = (gk.get("tu_khoa") or "").strip().lower()
            if gq and gk.get("trang_chinh"):
                gsc_top_page.setdefault(gq, gk["trang_chinh"])

    by_pair = {}

    def _add_kw(kw_raw: str, dst_raw: str, label: str, code: str):
        kw_clean = re.sub(r"\s+", " ", (kw_raw or "").strip())
        if len(kw_clean) < 3 or kw_clean.startswith(("http://", "https://", "/")):
            return
        # Bỏ từ đơn quá ngắn dễ nhiễu (< 4 ký tự nếu chỉ có 1 từ)
        if " " not in kw_clean and len(kw_clean) < 4:
            return
        dp, du = _resolve_dst(dst_raw)
        if not dp:
            return
        key = (kw_clean.lower(), dp)
        cur = by_pair.get(key)
        if not cur:
            by_pair[key] = {
                "tu_khoa": kw_clean,
                "dst_path": dp,
                "dst_url": du,
                "nguon_list": [label],
                "nguon_codes": {code},
            }
        else:
            if label not in cur["nguon_list"]:
                cur["nguon_list"].append(label)
            cur["nguon_codes"].add(code)

    if "tu_khoa" in nguon_set:
        try:
            for bo in tk.list_sets():
                for k in tk.list_keywords(bo["id"]):
                    tds = tk.parse_trang_dich(k.get("trang_dich"))
                    if not tds:
                        fb_p = gsc_top_page.get((k.get("tu_khoa") or "").strip().lower(), "")
                        tds = [fb_p] if fb_p else []
                    for td in tds:
                        _add_kw(k["tu_khoa"], td, f"Từ khoá ({bo['ten']})", "tu_khoa")
        except Exception:  # noqa: BLE001
            pass

    if "topic_cluster" in nguon_set:
        try:
            for cl in ccd.list_clusters():
                for ck in ccd.danh_sach_tu_khoa_cum(cl):
                    td = ck.get("trang_dich") or (cl["pillars"][0] if cl.get("pillars") else "")
                    if td:
                        _add_kw(ck["tu_khoa"], td, f"Cụm chủ đề ({cl['ten']})", "topic_cluster")
        except Exception:  # noqa: BLE001
            pass

    if "gsc" in nguon_set and gsc_an and isinstance(gsc_an.get("keywords"), list):
        min_imp = int(((cfg or {}).get("google") or {}).get("luot_hien_thi_toi_thieu", 20) or 20)
        custom_pl = (cfg or {}).get("phan_loai_trang")
        for gk in gsc_an["keywords"]:
            if gk.get("thuong_hieu"):
                continue
            imp = int(gk.get("hien_thi_trang") or gk.get("impressions") or 0)
            q_str = (gk.get("tu_khoa") or "").strip()
            tp = gk.get("trang_chinh") or ""
            if imp < min_imp or len(q_str) < 5 or not tp:
                continue
            dp, du = _resolve_dst(tp)
            if not dp:
                continue
            loai_dst = loai_trang(dp, rec=nodes.get(du), custom_rules=custom_pl)
            if loai_dst in ("Chính sách", "Blog – danh mục") or any(dp.startswith(x) for x in _SKIP_SRC_PATH_RX):
                continue
            _add_kw(q_str, dp, f"GSC ({imp} hiển thị)", "gsc")

    out = []
    for item in by_pair.values():
        out.append({
            "tu_khoa": item["tu_khoa"],
            "dst_path": item["dst_path"],
            "dst_url": item["dst_url"],
            "nguon": " · ".join(item["nguon_list"][:2]),
            "nguon_codes": item["nguon_codes"],
        })
    return out


def co_hoi_chen_link(
    run: dict,
    cfg: dict | None = None,
    sources: dict | None = None,
    gsc_an: dict | None = None,
    nguon_chon: list[str] | tuple[str, ...] | None = None,
    chi_tu_blog: bool = False,
    loc_trang_dich: str = "",
    limit: int = 300,
) -> dict:
    """Rà soát nội dung các trang cho phép Index để phát hiện cơ hội chèn Internal Link tự động theo từ khoá đích.
    Mỗi cặp `(Trang đặt link → Trang đích)` được gom thành 1 dòng hành động rõ ràng (ưu tiên cụm từ khoá dài/chính xác nhất)
    để tránh chèn trùng nhiều link về cùng 1 đích trong 1 bài viết.
    """
    import re
    from . import store

    if not run or not isinstance(run.get("pages"), dict):
        return {"co_hoi": [], "so_tu_khoa_quet": 0, "co_noi_dung_day_du": False}

    nodes, edges, _ = graph(run)
    if sources is None and run.get("id"):
        cache_key = (str(store.DB_PATH), int(run["id"]), len(run["pages"]))
    else:
        cache_key = None

    paras_by_url = _PARAS_CACHE.get(cache_key) if cache_key else None
    if paras_by_url is None:
        if sources is None and run.get("id"):
            try:
                sources = store.get_page_sources(run["id"])
            except Exception:  # noqa: BLE001
                sources = {}
        sources = sources or {}
        paras_by_url = {u: _doan_van_chua_link(rec, sources.get(u)) for u, rec in nodes.items() if not rec.get("noindex")}
        if cache_key is not None:
            if len(_PARAS_CACHE) >= 8:
                _PARAS_CACHE.clear()
            _PARAS_CACHE[cache_key] = paras_by_url
    co_day_du = bool(sources) or any(bool(v) for v in (paras_by_url or {}).values()) or any(
        "_html" in r or "_text" in r for r in run["pages"].values()
    )

    kw_targets = thu_thap_tu_khoa_dich(run, cfg=cfg, gsc_an=gsc_an, nguon_chon=nguon_chon)
    if loc_trang_dich:
        kw_targets = [x for x in kw_targets if x["dst_path"] == loc_trang_dich]
    if not kw_targets:
        return {"co_hoi": [], "so_tu_khoa_quet": 0, "co_noi_dung_day_du": co_day_du}

    lk_rows, _ = metrics(run)
    row_by_url = {r["url"]: r for r in lk_rows}
    # Chỉ loại trừ khi trang nguồn ĐÃ CÓ link trong nội dung ('noi_dung') trỏ tới trang đích
    have_content_link = {(s, t) for s, t, z in edges if z == "noi_dung"}
    custom_pl = (cfg or {}).get("phan_loai_trang")

    # Biên dịch regex tên công cụ / thương hiệu dài hơn (vd: "Acme Cloud Suite", "Brand Pro") để không cắt nửa tên thương hiệu làm anchor chung
    brand_parts = []
    _g_brx = str((((cfg or {}).get("google") or {}).get("tu_khoa_thuong_hieu") or "")).strip()
    if _g_brx:
        brand_parts.append(f"(?:{_g_brx})")
    for _sc_val in (((cfg or {}).get("schema") or {}).get("ten_mong_doi") or {}).values():
        _sv = str(_sc_val or "").strip()
        if len(_sv) >= 4:
            brand_parts.append(re.escape(_sv))
            brand_parts.append(re.escape(_sv) + r"\s+pro")
    brand_enclose_rx = None
    if brand_parts:
        try:
            brand_enclose_rx = re.compile("|".join(brand_parts), re.I)
        except re.error:
            brand_enclose_rx = None

    # Biên dịch regex ranh giới từ cho từng từ khoá độc nhất
    unique_kws = {x["tu_khoa"].lower(): x["tu_khoa"] for x in kw_targets}
    kw_rx_map = {}
    for kw_low, kw_orig in unique_kws.items():
        try:
            kw_rx_map[kw_low] = re.compile(r"(?<!\w)" + re.escape(kw_orig) + r"(?!\w)", re.I)
        except re.error:
            continue

    # Chuẩn bị danh sách đoạn văn chưa gắn link của từng trang nguồn hợp lệ
    src_pages = []
    for u, rec in nodes.items():
        if rec.get("noindex"):
            continue
        p_src = rec.get("path") or _chuan_path(u, run.get("base") or "")
        if re.search(r"/page/\d+/?$", p_src) or any(p_src == x or p_src.startswith(x) for x in _SKIP_SRC_PATH_RX):
            continue
        loai_s = loai_trang(u, rec=rec, custom_rules=custom_pl)
        if loai_s in ("Chính sách", "Blog – danh mục"):
            continue
        if chi_tu_blog and loai_s != "Bài blog":
            continue
        paras = paras_by_url.get(u) or []
        if not paras:
            continue
        src_pages.append({
            "url": u,
            "path": p_src,
            "title": rec.get("title") or (rec.get("h1") or [""])[0] or p_src,
            "loai": loai_s,
            "lang": ngon_ngu(u, cfg=cfg, run=run),
            "suc_manh": (row_by_url.get(u) or {}).get("suc_manh", 0.0),
            "paras": paras,
            "full_lower": "\n".join(paras).lower(),
        })

    # Tự động bỏ các đoạn văn mẫu lặp lại y hệt trên ≥ 3 trang (khung tác giả, hộp CTA chân bài dùng chung)
    if len(src_pages) >= 5:
        para_freq = defaultdict(int)
        for sp in src_pages:
            for pr_u in set(sp["paras"]):
                para_freq[pr_u] += 1
        boilerplate_paras = {pr_u for pr_u, cnt in para_freq.items() if cnt >= 3}
        if boilerplate_paras:
            for sp in src_pages:
                sp["paras"] = [pr_u for pr_u in sp["paras"] if pr_u not in boilerplate_paras]
                sp["full_lower"] = "\n".join(sp["paras"]).lower()

    # Khớp từng cặp (src_page, kw_target), gom theo (src_path, dst_path) để 1 bài chỉ gợi ý 1 link tốt nhất về 1 đích
    grouped = {}
    for kt in kw_targets:
        kw_low = kt["tu_khoa"].lower()
        rx = kw_rx_map.get(kw_low)
        if not rx:
            continue
        dst_u = kt["dst_url"]
        dst_p = kt["dst_path"]
        dst_rec = nodes.get(dst_u) or {}
        dst_lang = ngon_ngu(dst_u, cfg=cfg, run=run)
        dst_loai = loai_trang(dst_u, rec=dst_rec, custom_rules=custom_pl)
        dst_vao_nd = (row_by_url.get(dst_u) or {}).get("vao_nd", 0)

        for sp in src_pages:
            if sp["url"] == dst_u or sp["lang"] != dst_lang:
                continue
            if (sp["url"], dst_u) in have_content_link:
                continue
            if kw_low not in sp["full_lower"]:
                continue
            hit_count = 0
            first_snippet = ""
            for pr_txt in sp["paras"]:
                raw_matches = list(rx.finditer(pr_txt))
                if not raw_matches:
                    continue
                if brand_enclose_rx is not None:
                    b_spans = [(bm.start(), bm.end()) for bm in brand_enclose_rx.finditer(pr_txt)]
                    matches = [
                        m for m in raw_matches
                        if not any(bs <= m.start() and be >= m.end() and (be - bs) > (m.end() - m.start()) for bs, be in b_spans)
                    ]
                else:
                    matches = raw_matches
                if matches:
                    hit_count += len(matches)
                    if not first_snippet:
                        first_snippet = _trich_cau_chua_tu_khoa(pr_txt, matches[0])
            if not hit_count:
                continue

            pair_key = (sp["path"], dst_p)
            cand_score = (
                1 if "tu_khoa" in kt["nguon_codes"] else (0.8 if "topic_cluster" in kt["nguon_codes"] else 0.5),
                len(kt["tu_khoa"].split()),
                len(kt["tu_khoa"]),
                hit_count,
            )
            cur = grouped.get(pair_key)
            if not cur:
                grouped[pair_key] = {
                    "_best_score": cand_score,
                    "src_path": sp["path"],
                    "src_title": sp["title"],
                    "src_loai": sp["loai"],
                    "src_suc_manh": sp["suc_manh"],
                    "lang": sp["lang"],
                    "tu_khoa": kt["tu_khoa"],
                    "so_lan_nhac": hit_count,
                    "dst_path": dst_p,
                    "dst_loai": dst_loai,
                    "dst_vao_nd": dst_vao_nd,
                    "trich_doan": first_snippet,
                    "nguon": kt["nguon"],
                    "anchor_phu": [],
                }
            else:
                if cand_score > cur["_best_score"]:
                    if cur["tu_khoa"] not in cur["anchor_phu"]:
                        cur["anchor_phu"].append(cur["tu_khoa"])
                    cur.update(
                        _best_score=cand_score,
                        tu_khoa=kt["tu_khoa"],
                        so_lan_nhac=hit_count,
                        trich_doan=first_snippet,
                        nguon=kt["nguon"],
                    )
                elif kt["tu_khoa"] != cur["tu_khoa"] and kt["tu_khoa"] not in cur["anchor_phu"]:
                    cur["anchor_phu"].append(kt["tu_khoa"])

    # Xếp thứ tự ưu tiên SEO: Trang đích bán hàng (Sản phẩm / Bảng giá) → Bài viết/Pillar → Trang chủ để sau cùng
    def _uu_tien_sort(item):
        is_money = 2 if item["dst_loai"] in ("Sản phẩm / Dịch vụ", "Bảng giá") else (1 if item["dst_loai"] != "Trang chủ" else 0)
        need_links = 1 if item["dst_vao_nd"] <= 2 else 0
        return (-is_money, -need_links, -float(item["src_suc_manh"] or 0), -int(item["so_lan_nhac"] or 0), item["dst_path"])

    rows_out = []
    for it in sorted(grouped.values(), key=_uu_tien_sort)[:limit]:
        it.pop("_best_score", None)
        it["anchor_phu_str"] = ", ".join(it["anchor_phu"][:4])
        rows_out.append(it)

    return {
        "co_hoi": rows_out,
        "so_tu_khoa_quet": len(kw_targets),
        "co_noi_dung_day_du": co_day_du,
    }
