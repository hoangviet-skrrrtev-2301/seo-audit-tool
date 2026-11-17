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


def graph_html(run, rows, zones, height=680, dark=False):
    """HTML bản đồ tương tác (vis-network 9.1.9 từ jsDelivr). zones = vị trí link muốn vẽ; nút = các trang trong rows."""
    nodes_all, edges, _ = graph(run)
    keep = {r["url"] for r in rows}
    groups = {}
    nd = []
    for r in rows:
        g = _nhom_mau(r["loai"])
        groups[g] = MAU_LOAI.get(r["loai"], MAU_KHAC)
        label = r["path"].rstrip("/").rsplit("/", 1)[-1] or ("/en/" if r["path"].startswith("/en") else "/")
        title = (f"{r['path']}\n{r['loai']} · {r['lang'].upper()} · {'index' if r['index'] else 'noindex'}\n"
                 f"Sức mạnh nội bộ: {r['suc_manh']}\n"
                 f"Link vào: nội dung {r['vao_nd']} · khối phụ {r['vao_phu']} · menu {r['vao_menu']}\n"
                 f"Link ra trong nội dung: {r['ra_nd']}"
                 + ("\n🟡 Trang mồ côi" if r["mo_coi"] else "") + ("\n🟡 Trang cụt" if r["trang_cut"] else ""))
        nd.append({"id": r["url"], "label": label[:28], "title": title, "group": g,
                   "value": round(1 + math.sqrt(max(r["suc_manh"], 0.1)), 2),
                   "shapeProperties": {"borderDashes": [3, 3] if not r["index"] else False},
                   "borderWidth": 3 if (r["mo_coi"] or r["trang_cut"]) else 1})
    ed = [{"from": s, "to": t, "z": z} for s, t, z in edges if z in zones and s in keep and t in keep]
    data = json.dumps({"nodes": nd, "edges": ed, "groups": groups}, ensure_ascii=False).replace("</", "<\\/")
    return _TEMPLATE.replace("__DATA__", data).replace("__H__", str(height)).replace("__DARK__", "true" if dark else "false")


_TEMPLATE = r"""<!doctype html><html><head><meta charset="utf-8">
<script src="https://cdn.jsdelivr.net/npm/vis-network@9.1.9/standalone/umd/vis-network.min.js"></script>
<style>
  html,body{margin:0;padding:0;background:transparent;font-family:"Be Vietnam Pro","Source Sans",sans-serif}
  #wrap{position:relative;height:__H__px;border-radius:14px;border:1px solid var(--line);background:var(--card);overflow:hidden}
  #net{position:absolute;inset:0}
  #info{position:absolute;left:12px;bottom:10px;font-size:12px;color:var(--muted);pointer-events:none}
  #btn{position:absolute;right:10px;top:10px;font:12px inherit;padding:5px 10px;border-radius:8px;border:1px solid var(--line);
       background:var(--card);color:var(--ink);cursor:pointer}
  div.vis-tooltip{white-space:pre-line;font:12px/1.5 "Be Vietnam Pro",sans-serif;background:var(--card);color:var(--ink);
       border:1px solid var(--line);border-radius:8px;padding:8px 10px;box-shadow:0 4px 14px rgba(0,0,0,.15)}
  .light{--card:#fff;--line:#e3e8ef;--ink:#1e293b;--muted:#64748b}
  .dark{--card:#162036;--line:#26324a;--ink:#e2e8f0;--muted:#94a3b8}
</style></head><body>
<div id="wrap"><div id="net"></div><button id="btn" title="Bỏ chọn, xem lại toàn bộ">Xem toàn bộ</button>
<div id="info">Rê chuột vào chấm để xem chi tiết · bấm một trang để chỉ hiện link của trang đó · lăn chuột để phóng to</div></div>
<script>
const D = __DATA__;
let dark = __DARK__;
try { const t = window.parent.document.documentElement.dataset.hdrTheme; if (t) dark = t === "dark"; } catch (e) {}
document.body.className = dark ? "dark" : "light";
const ink = dark ? "#e2e8f0" : "#1e293b";
const ZC = {noi_dung: dark ? "rgba(148,163,184,.55)" : "rgba(71,85,105,.45)",
            phu: dark ? "rgba(148,163,184,.35)" : "rgba(100,116,139,.3)",
            menu: dark ? "rgba(148,163,184,.14)" : "rgba(100,116,139,.12)"};
const groups = {};
for (const [g, c] of Object.entries(D.groups)) {
  const col = dark ? c[1] : c[0];
  groups[g] = {color: {background: col, border: dark ? "#0f172a" : "#ffffff",
                       highlight: {background: col, border: ink}, hover: {background: col, border: ink}}};
}
const nodes = new vis.DataSet(D.nodes.map(n => ({...n, shape: "dot", font: {color: ink, size: 12, strokeWidth: 3,
                                                  strokeColor: dark ? "#162036" : "#ffffff"}})));
const edges = new vis.DataSet(D.edges.map((e, i) => ({id: i, from: e.from, to: e.to, z: e.z,
  color: {color: ZC[e.z], highlight: dark ? "#60a5fa" : "#2563eb", hover: dark ? "#60a5fa" : "#2563eb"},
  dashes: e.z === "phu" ? [4, 4] : false, width: e.z === "menu" ? 0.6 : 1,
  arrows: {to: {enabled: true, scaleFactor: 0.45}}})));
const net = new vis.Network(document.getElementById("net"), {nodes, edges}, {
  groups, nodes: {scaling: {min: 7, max: 34}},
  edges: {smooth: {type: "continuous"}, selectionWidth: 1.5},
  physics: {solver: "forceAtlas2Based", forceAtlas2Based: {gravitationalConstant: -60, springLength: 110, avoidOverlap: 0.4},
            stabilization: {iterations: 400}},
  interaction: {hover: true, tooltipDelay: 120, navigationButtons: false, keyboard: false}
});
net.once("stabilizationIterationsDone", () => { net.setOptions({physics: false}); net.fit(); });
function reset() {
  nodes.update(nodes.get().map(n => ({id: n.id, opacity: 1})));
  edges.update(edges.get().map(e => ({id: e.id, hidden: false})));
}
net.on("click", p => {
  if (!p.nodes.length) { reset(); return; }
  const id = p.nodes[0];
  const keepN = new Set([id]);
  edges.update(edges.get().map(e => {
    const on = e.from === id || e.to === id;
    if (on) { keepN.add(e.from); keepN.add(e.to); }
    return {id: e.id, hidden: !on};
  }));
  nodes.update(nodes.get().map(n => ({id: n.id, opacity: keepN.has(n.id) ? 1 : 0.15})));
});
document.getElementById("btn").onclick = () => { net.unselectAll(); reset(); net.fit({animation: true}); };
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
