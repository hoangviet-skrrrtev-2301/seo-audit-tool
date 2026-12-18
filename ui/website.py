"""Giao diện các tab phân tích trong mục Website (Vấn đề, VI ↔ EN, Danh sách URL, Kết quả chi tiết, So sánh)."""
from ui import bind_ctx, fragment_du_an

def render_van_de(ctx):
    bind_ctx(globals(), ctx)
    tieu_de("Vấn đề", "Mọi vấn đề của một bản quét, chia nhóm Technical / On-page / Liên kết / Quy tắc riêng. "
                      "**Bấm tên vấn đề** để mở báo cáo nhanh (vì sao, cách sửa, danh sách URL, chấp nhận / bỏ qua).\n\n"
                      "Hreflang xem ở tab **VI ↔ EN**, tốc độ ở mục **Tốc độ**.")
    if not runs:
        st.info("Chưa có lần quét nào.")
        st.stop()
    ids = [r["id"] for r in runs]
    if st.session_state.get("vd-run") not in ids:
        st.session_state["vd-run"] = next((r["id"] for r in runs if r["mode"] == "full"), ids[0])
    with st.container(key="loc-vd"):
        o1, o2 = st.columns([3, 1.3], vertical_alignment="bottom")
        rid = o1.selectbox("Bản quét", ids, format_func=lambda i: run_label(next(r for r in runs if r["id"] == i)),
                           key="vd-run")
        show_ack = o2.toggle("Hiện cả vấn đề đã chấp nhận", key="vd-ack")
        meta = next(r for r in runs if r["id"] == rid)
        prev_meta = next((r for r in runs if r["id"] < rid and r["mode"] == meta["mode"]), None)
        run = cached_run(rid)
        types, cur_iss, _ = issue_types(run, cached_run(prev_meta["id"]) if prev_meta else None, cwv=False,
                                        an_chap_nhan=not show_ack)
        st.caption(f"So với: {ten_ban_quet(prev_meta, ngan=True)}" if prev_meta
                   else "Chưa có bản quét cùng kiểu trước đó để so")
        f1, f2 = st.columns([1.1, 2])
        lv_pick = f1.pills("Mức độ", list(MUC_ICON), selection_mode="multi", default=list(MUC_ICON), wrap=True,
                           format_func=lambda x: f"{MUC_DO_TEN[x]} ({len([t for t in types if t['so_url'] and t['muc_do'] == x])})",
                           key="vd-lv") or list(MUC_ICON)
        groups_vd = [g for g in vd.NHOM_LON if g != "Đa ngôn ngữ"]
        gr_pick = f2.pills("Nhóm (bỏ trống = tất cả)", groups_vd, selection_mode="multi", key="vd-gr", wrap=True,
                           format_func=lambda g: f"{vd.NHOM_ICON[g]} {g}") or groups_vd
    show_t = [t for t in types if (t["muc_do"] in lv_pick and t["so_url"]) or (not t["so_url"] and t["het"])]
    render_types(show_t, "vd", nguon=f"bản quét {ten_ban_quet(meta, ngan=True)}", groups=gr_pick, run_id=rid)
    with st.expander("Bảng chi tiết từng vấn đề (lọc theo loại trang, ngôn ngữ, tìm kiếm)"):
        show_issues([i for i in cur_iss if vd.thong_tin(i)["nhom"] in gr_pick], "vd-all",
                    default_levels=tuple(lv_pick))
    acks = vd.chap_nhan_list()
    with st.expander(f"Vấn đề đã chấp nhận ({len(acks)})"):
        if not acks:
            st.caption("Chưa chấp nhận vấn đề nào. Mở báo cáo nhanh của một vấn đề › \"Chấp nhận / bỏ qua\".")
        else:
            ack_rows = [
                {
                    "Vấn đề": vd.thong_tin(a["loai"])["ten"],
                    "Phạm vi / URL": "Cả loại" if a["url"] == "*" else a["url"],
                    "Lý do": a.get("ly_do") or "–",
                    "Ngày chấp nhận": fmt_time(a.get("ngay") or ""),
                    "_loai": a["loai"],
                    "_url": a["url"],
                }
                for a in acks
            ]
            q_ack = ""
            if len(ack_rows) > 8:
                q_ack = st.text_input("Tìm nhanh trong danh sách đã chấp nhận", placeholder="Gõ tên vấn đề, URL hoặc lý do...", key="vd-ack-q")
            qp_ack = chuan_url_tim(q_ack).lower() if q_ack else ""
            f_acks = [
                r for r in ack_rows
                if not qp_ack or qp_ack in f"{r['Vấn đề']} {r['Phạm vi / URL']} {r['Lý do']}".lower()
            ]
            if not f_acks:
                st.caption("Không có mục nào khớp từ khoá tìm kiếm.")
            else:
                df_acks = pd.DataFrame([
                    {k: r[k] for k in ("Vấn đề", "Phạm vi / URL", "Lý do", "Ngày chấp nhận")}
                    for r in f_acks
                ])
                sel_acks = show_table(
                    df_acks,
                    "vd-acks",
                    height=min(40 + 35 * len(df_acks), 380),
                    return_selected=True,
                    multi_select=True,
                ) or []
                picked_pairs = []
                for sa in sel_acks:
                    sv, su, sd = str(sa.get("Vấn đề") or ""), str(sa.get("Phạm vi / URL") or ""), str(sa.get("Ngày chấp nhận") or "")
                    for r in f_acks:
                        if r["Vấn đề"] == sv and r["Phạm vi / URL"] == su and r["Ngày chấp nhận"] == sd:
                            pair = (r["_loai"], r["_url"])
                            if pair not in picked_pairs:
                                picked_pairs.append(pair)
                            break

                if picked_pairs:
                    if st.button(f"Bỏ chấp nhận ({len(picked_pairs)} mục đã chọn)", type="primary", key="unack-bulk-btn"):
                        for loai_u, url_u in picked_pairs:
                            vd.bo_chap_nhan(loai_u, url_u)
                        run_counts.clear()
                        st.toast(f"Đã bỏ chấp nhận {len(picked_pairs)} mục.")
                        st.rerun()
                else:
                    ua1, ua2 = st.columns([3.8, 1.2], vertical_alignment="bottom")
                    ua_idx = ua1.selectbox(
                        "Chọn mục muốn bỏ chấp nhận (hoặc tích chọn nhiều dòng trực tiếp trên bảng)",
                        list(range(len(f_acks))),
                        format_func=lambda idx: f"{f_acks[idx]['Vấn đề']} — {f_acks[idx]['Phạm vi / URL']}" + (f" ({f_acks[idx]['Lý do']})" if f_acks[idx]["Lý do"] != "–" else ""),
                        key="unack-pick",
                    )
                    if ua2.button("Bỏ chấp nhận", width="stretch", key="unack-one-btn"):
                        vd.bo_chap_nhan(f_acks[ua_idx]["_loai"], f_acks[ua_idx]["_url"])
                        run_counts.clear()
                        st.toast("Đã bỏ chấp nhận mục đã chọn.")
                        st.rerun()


def render_vi_en(ctx):
    bind_ctx(globals(), ctx)
    tieu_de("VI ↔ EN & Hreflang", "Kiểm tra khai báo `hreflang` đa ngôn ngữ / đa vùng và đối chiếu trang tiếng Việt ↔ tiếng Anh.\n\n"
                                  "- **Song ngữ VI ↔ EN**: ghép cặp trang Việt – Anh, kiểm tra chênh lệch độ dài / index / schema và theo dõi kế hoạch dịch.\n"
                                  "- **Website 1 ngôn ngữ (Thuần Việt / Thuần Anh) hoặc đa thị trường (VD: US + AU)**: không báo lỗi giả thiếu bản dịch; nếu có dùng thẻ `hreflang` theo vùng (`en-us`, `en-au`, `x-default`…) công cụ vẫn kiểm tra tự trỏ, hai chiều và đích 200.")
    full_runs = [r for r in runs if r["mode"] == "full"]
    if not full_runs:
        st.info("Chưa có lần quét toàn bộ site.")
        st.stop()
    with st.container(key="loc-vien"):
        vr = st.selectbox("Bản quét", full_runs, format_func=run_label, key="vien-run")
    run = cached_run(vr["id"])
    ml_iss = [i for i in vd.loc(run["issues"]) if vd.thong_tin(i)["nhom"] == "Đa ngôn ngữ"]
    if not la_da_ngon_ngu(cfg, run):
        ten_nn = "Tiếng Anh (English)" if che_do_ngon_ngu(cfg, run) == "en" else "Tiếng Việt"
        reg_rows = regional_rows(run)
        k = st.columns(3)
        k[0].metric("Ngôn ngữ chính của site", ten_nn)
        k[1].metric("Trang có khai báo hreflang", len(reg_rows))
        k[2].metric("Vấn đề hreflang / thẻ lang", len(ml_iss))
        if ml_iss:
            prev_full = next((r for r in full_runs if r["id"] < vr["id"]), None)
            prev_ml = [i for i in vd.loc(cached_run(prev_full["id"])["issues"]) if vd.thong_tin(i)["nhom"] == "Đa ngôn ngữ"] \
                if prev_full else None
            render_types([t for t in vd.tong_hop(ml_iss, prev_ml) if t["so_url"] or t["het"]], "vien-single",
                         nguon=f"bản quét {ten_ban_quet(vr, ngan=True)}", run_id=vr["id"])
        if reg_rows:
            st.markdown("**Danh sách khai báo Hreflang đa vùng trên website** (VD: `en-us`, `en-au`, `x-default`…)")
            show_table(pd.DataFrame(reg_rows), "vien-regional")
        elif not ml_iss:
            st.info(
                f"Dự án này đang vận hành **1 ngôn ngữ duy nhất ({ten_nn})** và không dùng thẻ `hreflang` đa vùng — "
                "công cụ đã tự động tắt cảnh báo thiếu bản dịch và ẩn các bộ lọc ngôn ngữ thừa.\n\n"
                "- **Nếu nhắm nhiều thị trường cùng ngôn ngữ (VD: Mỹ `US` và Úc `AU` chung 1 bộ URL)**: không bắt buộc gắn `hreflang`; "
                "bạn có thể chọn gộp `🇺🇸 Mỹ · 🇦🇺 Úc` (hoặc tách 2 bộ riêng) trong mục **Từ khoá**, **Theo dõi URL** và **Search Console › Chuyên sâu › Thị trường**.\n"
                "- **Nếu triển khai URL riêng theo vùng (VD: `/` cho `en-us` và `/au/` cho `en-au`)**: gắn thẻ `hreflang` 2 chiều, công cụ sẽ tự động kiểm tra và hiển thị bảng đối chiếu tại đây."
            )
        st.stop()
    try:
        clicks = page_clicks(28)
    except Exception:  # noqa: BLE001 – chưa kết nối Google vẫn so được
        clicks = {}
    cp_, vi_only, en_only = vi_en_pairs(run, cfg)
    k = st.columns(4)
    k[0].metric("Cặp VI ↔ EN", len(cp_))
    k[1].metric("Chưa có bản EN", len(vi_only), help="Theo dõi riêng ở tab Kế hoạch bản EN – không tính là vấn đề")
    k[2].metric("Trang EN chưa có bản VI", len(en_only))
    ml_iss = [i for i in vd.loc(run["issues"]) if vd.thong_tin(i)["nhom"] == "Đa ngôn ngữ"]
    k[3].metric("Vấn đề hreflang / lệch", len(ml_iss))
    tv1, tv2, tv3 = st.tabs(["Hreflang & lệch VI/EN", "Kế hoạch bản EN", "Các cặp trang"])
    with tv1:
        huong_dan("Hreflang (khai báo bản dịch cho Google), thẻ lang, và chênh lệch giữa 2 bản (độ dài, index, schema). "
                   "Bấm tên vấn đề để xem báo cáo nhanh.")
        prev_full = next((r for r in full_runs if r["id"] < vr["id"]), None)
        prev_ml = [i for i in vd.loc(cached_run(prev_full["id"])["issues"]) if vd.thong_tin(i)["nhom"] == "Đa ngôn ngữ"] \
            if prev_full else None
        render_types([t for t in vd.tong_hop(ml_iss, prev_ml) if t["so_url"] or t["het"]], "vien",
                     nguon=f"bản quét {ten_ban_quet(vr, ngan=True)}", run_id=vr["id"])
    with tv2:
        huong_dan("Trang tiếng Việt chưa có bản tiếng Anh – theo dõi để lên kế hoạch dịch, KHÔNG tính là vấn đề. "
                   "Xếp theo lượt nhấp Google 28 ngày: trang nhiều người xem nên dịch trước.")
        base = run["base"].rstrip("/")
        plan_rows = []
        for p in vi_only:
            rec = run["pages"].get(base + p) or {}
            plan_rows.append({"Trang VI": p, "Nhấp Google 28 ngày": clicks.get(p, 0), "Loại trang": loai_trang(p),
                              "Số từ": rec.get("so_tu"), "Title": rec.get("title") or ""})
        plan_rows.sort(key=lambda r: (-(r["Nhấp Google 28 ngày"] or 0), r["Trang VI"]))
        lp = st.multiselect("Loại trang", LOAI, placeholder="Tất cả loại", key="vien-plan-loai")
        show_table(pd.DataFrame([r for r in plan_rows if not lp or r["Loại trang"] in lp]), "vien-plan",
                   empty="Mọi trang tiếng Việt đều đã có bản tiếng Anh.")
        if en_only:
            st.markdown("**Trang tiếng Anh chưa có bản tiếng Việt**")
            st.markdown("\n".join(f"- {md_escape(p)}" for p in en_only))
    with tv3:
        huong_dan("Ghép cặp theo hreflang (trang không có hreflang: theo bảng đường dẫn, thêm cặp riêng ở cau-hinh.yaml "
                   "mục cap_vi_en). So độ dài, cấu trúc, index và lượt nhấp Google 28 ngày.")
        rows = compare_rows(run, cfg, clicks)
        f1, f2 = st.columns([2, 3])
        show = f1.pills("Hiện", ["Có đủ 2 bản", "Chỉ có VI", "Chỉ có EN"], selection_mode="multi", wrap=True,
                        key="vien-show") or []
        loai_v = f2.multiselect("Loại trang", LOAI, placeholder="Tất cả loại", key="vien-loai")

        def kind(r):
            return "Chỉ có VI" if r["Trang EN"].startswith("—") else "Chỉ có EN" if r["Trang VI"].startswith("—") \
                else "Có đủ 2 bản"
        rows = [r for r in rows if (not show or kind(r) in show) and (not loai_v or r["Loại trang"] in loai_v)]
        show_table(pd.DataFrame(rows), "vien", empty="Không có trang nào khớp bộ lọc.")


def render_danh_sach_url(ctx):
    bind_ctx(globals(), ctx)
    tieu_de("Danh sách URL", "Mọi URL của một lần quét. Chọn **bộ xem có sẵn** để lấy ngay danh sách trang cần làm một việc "
               "(vd. thiếu meta description), mở **Tìm trong mã nguồn & nội dung** để tìm chữ / regex trên toàn site, "
               "hoặc mở **Lọc thêm & chọn cột** để lọc theo loại trang / ngôn ngữ / chọn cột. Bấm một dòng để xem đầy đủ, "
               "tải Excel đúng danh sách đang xem.")
    if not runs:
        st.info("Chưa có lần quét nào.")
        st.stop()
    ids = [r["id"] for r in runs]
    if st.session_state.get("ds-run") not in ids:
        st.session_state["ds-run"] = next((r["id"] for r in runs if r["mode"] == "full"), ids[0])
    _loc = st.container(key="loc-ds")
    _top_c1, _top_c2, _top_c3 = _loc.columns([1.8, 1.9, 1.5])
    rid = _top_c1.selectbox("Bản quét", ids, format_func=lambda i: run_label(next(r for r in runs if r["id"] == i)),
                            key="ds-run")
    run = cached_run(rid)
    df = pages_table(run).reset_index(drop=True)
    if df.empty:
        st.info("Lần quét không có URL nào.")
        st.stop()
    iss_by_url = defaultdict(list)
    for i in vd.loc(run["issues"]):
        iss_by_url[i["url"]].append(i)
    df.insert(1, "Loại trang", df["URL"].map(loai_trang))
    df.insert(2, "Ngôn ngữ", df["URL"].map(lambda u: ngon_ngu(u).upper()))
    df["🔴 Lỗi"] = df["URL"].map(lambda u: sum(i["muc_do"] == "loi" for i in iss_by_url[u]))
    df["🟡 Cảnh báo"] = df["URL"].map(lambda u: sum(i["muc_do"] == "canh_bao" for i in iss_by_url[u]))
    df["🔵 Ghi nhận"] = df["URL"].map(lambda u: sum(i["muc_do"] == "thong_tin" for i in iss_by_url[u]))
    code = pd.to_numeric(df["Mã"], errors="coerce").fillna(0)

    def by_codes(codes, prefix=None):
        def f(u):
            return [i for i in iss_by_url[u] if i["ma"] in codes or (prefix and i["ma"].startswith(prefix))]
        return f

    # (tên, hàm chọn vấn đề của trang HOẶC mặt nạ pandas, cột)
    PRESET = {
        "Tất cả URL": (None, None, ["URL", "Loại trang", "Ngôn ngữ", "Mã", "Index", "Trong sitemap", "Title",
                                    "🔴 Lỗi", "🟡 Cảnh báo"]),
        "Có lỗi / cảnh báo": (None, (df["🔴 Lỗi"] + df["🟡 Cảnh báo"]) > 0,
                              ["URL", "Loại trang", "🔴 Lỗi", "🟡 Cảnh báo", "🔵 Ghi nhận"]),
        "Thiếu meta description": (by_codes({"thieu-meta"}), None, ["URL", "Loại trang", "Title"]),
        "Meta dài / ngắn / trùng": (by_codes({"meta-dai", "meta-ngan", "meta-trung"}), None,
                                    ["URL", "Meta description", "Độ dài meta"]),
        "Title thiếu / dài / ngắn / trùng": (by_codes({"thieu-title", "title-dai", "title-ngan", "title-trung"}), None,
                                             ["URL", "Title", "Độ dài title"]),
        "H1 thiếu / nhiều / trùng": (by_codes({"thieu-h1", "nhieu-h1", "h1-rong", "h1-trung"}), None,
                                     ["URL", "H1", "Số H2"]),
        "Ảnh thiếu alt / lỗi / nặng": (by_codes({"anh-thieu-alt", "anh-alt-rong", "anh-loi", "anh-nang",
                                                 "anh-lcp-lazy", "anh-thieu-kich-thuoc", "anh-dinh-dang-cu"}), None,
                                       ["URL", "Ảnh", "Ảnh thiếu alt"]),
        "Nội dung mỏng / gần trùng": (by_codes({"noi-dung-mong", "noi-dung-gan-trung"}), None,
                                      ["URL", "Loại trang", "Số từ"]),
        "Canonical": (by_codes({"thieu-canonical", "canonical-khac", "canonical-loi"}), None, ["URL", "Canonical"]),
        "Schema": (by_codes({"thieu-schema"}, "schema-"), None, ["URL", "Schema"]),
        "Thiếu og:image": (by_codes({"thieu-og-image"}), None, ["URL", "og:image"]),
        "Noindex": (None, df["Index"] == "noindex", ["URL", "Loại trang", "Index", "Trong sitemap"]),
        "Không có trong sitemap": (None, (df["Trong sitemap"] != "có") & (code == 200) & (df["Index"] == "index"),
                                   ["URL", "Loại trang", "Link trỏ tới (vào)"]),
        "Chuyển hướng 3xx": (None, (code >= 300) & (code < 400), ["URL", "Mã", "Chuyển hướng tới"]),
        "Lỗi 4xx / 5xx": (None, (code >= 400) | (code == 0), ["URL", "Mã"]),
    }
    counts = {}
    for name, (fn, mask, _) in PRESET.items():
        counts[name] = int(df["URL"].map(lambda u: bool(fn(u))).sum()) if fn else (int(mask.sum()) if mask is not None
                                                                                    else len(df))
    remember("ds-view", "ds_bo_xem", "Tất cả URL", list(PRESET))
    if st.session_state.get("ds-view") not in PRESET:
        st.session_state["ds-view"] = "Tất cả URL"
    view = _top_c2.selectbox("Bộ xem có sẵn", list(PRESET), key="ds-view",
                             format_func=lambda n: f"{n} ({counts[n]})") or "Tất cả URL"
    f_q = _top_c3.text_input("Tìm nhanh URL / Title / Meta / H1", key="ds-q",
                             placeholder="Gõ hoặc dán URL đầy đủ...")
    # Chỉ hiển thị các nút bấm nhanh (pills) cho những bộ xem thực sự có URL (> 0) trên 1 dòng gọn gàng
    active_presets = [n for n in PRESET if n == "Tất cả URL" or counts[n] > 0 or n == view]
    if len(active_presets) > 1:
        def _sync_ds_chip():
            picked = st.session_state.get("ds-view-chip")
            if picked and picked in PRESET:
                st.session_state["ds-view"] = picked
        st.session_state["ds-view-chip"] = view
        _loc.pills("Bộ lọc nhanh", active_presets, selection_mode="single", wrap=True, key="ds-view-chip",
                   label_visibility="collapsed", format_func=lambda n: f"{n} ({counts[n]})",
                   on_change=_sync_ds_chip)
    set_pref("ds_bo_xem", view)
    fn, mask, cols = PRESET[view]
    vdf = df.copy()
    if fn:
        vdf["Vấn đề"] = vdf["URL"].map(lambda u: " · ".join(dict.fromkeys(i["mo_ta"] for i in fn(u))))
        vdf = vdf[vdf["Vấn đề"] != ""]
        cols = cols + ["Vấn đề"]
    elif mask is not None:
        vdf = vdf[mask]

    # ---- Khung tìm kiếm toàn văn trong mã nguồn & nội dung + lưu nhanh thành quy tắc ----
    from seo import tim_ma_nguon as tmn
    src_match_urls = None
    with _loc.expander("Tìm trong mã nguồn & nội dung (tìm chữ / regex toàn site & lưu thành quy tắc)"):
        s1, s2, s3 = st.columns([2.2, 2.2, 0.9], vertical_alignment="bottom")
        src_q = s1.text_input("Cụm từ hoặc biểu thức (Regex) cần tìm", key="ds-src-q",
                              placeholder="VD: khuyến mãi cũ, năm 2024, gtag, wp-content/...")
        src_scopes = s2.multiselect("Phạm vi tìm", list(tmn.PHAM_VI_TIM),
                                    default=["noi_dung", "title", "meta", "schema"],
                                    format_func=tmn.PHAM_VI_TIM.get, key="ds-src-scopes")
        src_rx = s3.checkbox("Dạng Regex", value=False, key="ds-src-rx",
                             help="Bật để tìm bằng biểu thức chính quy (ví dụ: \\b2024\\b|phiên\\s*bản\\s*cũ)")
        u1, u2, u3 = st.columns([1.5, 1.5, 1.5], vertical_alignment="bottom")
        src_only = u1.text_input("Chỉ áp dụng URL khớp mẫu (tuỳ chọn)", key="ds-src-only", placeholder="VD: ^/blog/")
        src_skip = u2.text_input("Loại trừ URL khớp mẫu (tuỳ chọn)", key="ds-src-skip", placeholder="VD: ^/en/")
        src_filter_tbl = u3.checkbox("Lọc luôn bảng URL bên dưới theo kết quả", value=True, key="ds-src-filter")
        if src_q.strip():
            res_src = tmn.tim_trong_ban_quet(run, src_q, pham_vi=src_scopes, dung_regex=src_rx,
                                             chi_url=src_only, tru_url=src_skip)
            if res_src["loi"]:
                st.error(res_src["loi"])
            else:
                if not res_src["co_html_tho"] and ("noi_dung" in src_scopes or "html" in src_scopes):
                    st.caption("Bản quét này được tạo trước khi nâng cấp lưu toàn văn HTML nên đang tìm trên "
                               "Title, Meta, H1, 150 chữ mở bài, chữ neo, alt ảnh, Schema và danh sách link/ảnh. "
                               "Từ lần quét mới tiếp theo sẽ lưu trọn vẹn 100% chữ & mã nguồn HTML.")
                kq_list = res_src["ket_qua"]
                if kq_list:
                    st.success(f"Tìm thấy **{len(kq_list)}** trang có chứa `{src_q.strip()}`.")
                    show_table(pd.DataFrame(kq_list), "ds-src-tbl", height=min(40 + 35 * len(kq_list), 320))
                    if src_filter_tbl:
                        src_match_urls = res_src["url_khop"]
                else:
                    st.info(f"Không có trang nào chứa `{src_q.strip()}` trong phạm vi đã chọn.")
                    if src_filter_tbl:
                        src_match_urls = set()

                with st.popover("Lưu thành Quy tắc nội dung tự động"):
                    st.caption("Lưu cụm từ này vào **Cài đặt › Quy tắc nội dung** để tự động kiểm tra ở mọi lần quét sau.")
                    r_ten = st.text_input("Tên quy tắc *", value=f"Canh cụm từ: {src_q.strip()[:40]}", key="ds-rule-ten")
                    r_muc = st.selectbox("Mức độ cảnh báo", list(MUC_DO_TEN), format_func=MUC_DO_TEN.get,
                                         index=1, key="ds-rule-muc")
                    if st.button("Lưu vào Cài đặt", type="primary", width="stretch", key="ds-rule-save"):
                        ok_r, msg_r = tmn.them_quy_tac_noi_dung(
                            ten=r_ten, cum_tu=src_q, pham_vi=src_scopes, muc_do=r_muc,
                            chi_url=src_only, tru_url=src_skip, dung_regex=src_rx
                        )
                        if ok_r:
                            st.success(msg_r)
                        else:
                            st.error(msg_r)

    all_cols = list(vdf.columns)
    with _loc.expander("Lọc thêm & chọn cột"):
        if la_da_ngon_ngu(cfg, run):
            f1, f2, f3 = st.columns([3, 1.4, 1.6])
            f_loai = f1.multiselect("Loại trang", LOAI, placeholder="Tất cả loại", key="ds-loai")
            f_lang = f2.pills("Ngôn ngữ", ["VI", "EN"], wrap=True, selection_mode="multi", key="ds-lang") or []
            f_idx = f3.pills("Index", ["index", "noindex"], wrap=True, selection_mode="multi", key="ds-idx") or []
        else:
            f1, f3 = st.columns([3.4, 1.8])
            f_loai = f1.multiselect("Loại trang", LOAI, placeholder="Tất cả loại", key="ds-loai")
            f_lang = []
            f_idx = f3.pills("Index", ["index", "noindex"], wrap=True, selection_mode="multi", key="ds-idx") or []
        VIEWS = {
            "Theo bộ xem": None,
            "Cơ bản": ["URL", "Loại trang", "Ngôn ngữ", "Mã", "Index", "Trong sitemap", "Title", "🔴 Lỗi", "🟡 Cảnh báo"],
            "On-page": ["URL", "Title", "Độ dài title", "Meta description", "Độ dài meta", "H1", "Số H2", "Số từ"],
            "Kỹ thuật": ["URL", "Mã", "Chuyển hướng tới", "Index", "Trong sitemap", "Canonical", "Hreflang", "Schema",
                         "Phản hồi (ms)"],
            "Link & ảnh": ["URL", "Link nội bộ (ra)", "Link trỏ tới (vào)", "Link ra ngoài", "Ảnh", "Ảnh thiếu alt",
                           "og:image"],
            "Tất cả cột": all_cols,
            "Tuỳ chọn riêng": "rieng",
        }
        cv = st.pills("Cột hiển thị", list(VIEWS), selection_mode="single", wrap=True, key="ds-cols-view",
                      default="Theo bộ xem") or "Theo bộ xem"
        if cv == "Tuỳ chọn riêng":
            if "ds-cols" not in st.session_state:
                st.session_state["ds-cols"] = [c for c in pref("trang_cot_rieng", VIEWS["Cơ bản"]) if c in all_cols] \
                    or VIEWS["Cơ bản"]
            show_cols = st.multiselect("Chọn cột (thứ tự cột = thứ tự chọn)", all_cols, key="ds-cols")
            set_pref("trang_cot_rieng", show_cols)
        else:
            show_cols = VIEWS[cv] or cols
    if src_match_urls is not None:
        vdf = vdf[vdf["URL"].isin(src_match_urls)]
    if f_loai:
        vdf = vdf[vdf["Loại trang"].isin(f_loai)]
    if f_lang:
        vdf = vdf[vdf["Ngôn ngữ"].isin(f_lang)]
    if f_idx:
        vdf = vdf[vdf["Index"].isin(f_idx)]
    if f_q:
        f_qp = chuan_url_tim(f_q)
        hay = (vdf["URL"] + " " + vdf["Title"] + " " + vdf["Meta description"] + " " + vdf["H1"]).str.lower()
        vdf = vdf[hay.str.contains(f_qp.lower(), regex=False)]
    show_cols = [c for c in show_cols if c in vdf.columns] or ["URL"]
    if fn and "Vấn đề" not in show_cols:
        show_cols.append("Vấn đề")
    vdf = vdf.reset_index(drop=True)[show_cols]
    st.caption(f"**{len(vdf)}** / {len(df)} URL")
    show_table(vdf, "ds", height=min(40 + 35 * max(len(vdf), 1), 560), empty="Không có URL nào khớp – việc này đã ổn.")
    if len(vdf):
        buf = io.BytesIO()
        vdf.to_excel(buf, index=False)
        st.download_button("Tải danh sách đang xem (Excel)", buf.getvalue(),
                           f"danh-sach-url-{rid}-{datetime.now():%Y%m%d-%H%M}.xlsx", key="ds-xlsx")


def render_ket_qua_chi_tiet(ctx):
    bind_ctx(globals(), ctx)
    tieu_de("Chi tiết kỹ thuật", "Dữ liệu từng mặt của một bản quét: ảnh, schema (JSON-LD), chuyển hướng & sitemap, "
            "cấu trúc (độ sâu, gần trùng), CSS/JS & link ngoài.\n\nDanh sách vấn đề ở tab **Vấn đề**.")
    if not runs:
        st.info("Chưa có lần quét nào.")
        st.stop()
    with st.container(key="loc-ct"):
        chosen = st.selectbox("Bản quét", runs, format_func=run_label)
    run = cached_run(chosen["id"])
    tt_ct = trang_thai_phan_quet(run)
    t3, t5, t4, t6, t7 = st.tabs(["Ảnh", "Schema", "Chuyển hướng & sitemap", "Cấu trúc", "CSS/JS & link ngoài"])
    with t3:
        huong_dan("Kiểm toán toàn bộ ảnh trên website: dung lượng, định dạng (`WebP`/`AVIF` hay `JPG`/`PNG` cũ), "
                  "thuộc tính `alt`, `width`/`height` (tránh nhảy bố cục CLS) và ảnh đầu trang gắn `loading=\"lazy\"` (chậm LCP).\n\n"
                  "Bấm vào bất kỳ dòng ảnh nào trong bảng để **xem hình ảnh thực tế** kèm **danh sách các trang chứa ảnh đó** (bấm mở trang hoặc nhảy sang Hồ sơ trang).")
        if not tt_ct["anh"]:
            st.info(f"Bản quét #{run['id']} đã tạm bỏ qua bước kiểm tra dung lượng & lỗi Ảnh để rút ngắn thời gian quét lần đầu.")
            if st.button(f"Quét bổ sung Ảnh cho bản #{run['id']} ngay", type="primary", key=f"ct-bs-anh-{run['id']}"):
                do_scan_bo_sung(run["id"], cac_phan=["anh"])
                cached_decay.clear()
                cached_phan_tich_cum.clear()
                st.toast(f"Đã quét bổ sung Ảnh xong cho bản #{run['id']}!")
                st.rerun()
        img_df = images_table(run)
        img_issues = [i for i in run["issues"] if i["nhom"] == "Ảnh"]
        if not img_df.empty and "Đánh giá SEO" in img_df.columns:
            ic1, ic2, ic3 = st.columns(3)
            ic1.metric("Tổng số ảnh", len(img_df))
            ic2.metric("Đạt chuẩn", int((img_df["Đánh giá SEO"] == "✅ Chuẩn").sum()))
            ic3.metric("Cần lưu ý", int((img_df["Đánh giá SEO"] != "✅ Chuẩn").sum()))
            f_img = st.pills("Lọc nhanh", ["Tất cả", "Cần lưu ý", "Nặng / Định dạng cũ", "Thiếu alt / kích thước"],
                             default="Tất cả", wrap=True, key="img-filter-pill") or "Tất cả"
            if f_img == "Cần lưu ý":
                img_df = img_df[img_df["Đánh giá SEO"] != "✅ Chuẩn"]
            elif f_img == "Nặng / Định dạng cũ":
                img_df = img_df[img_df["Đánh giá SEO"].str.contains("Nặng|WebP|Lỗi", regex=True)]
            elif f_img == "Thiếu alt / kích thước":
                img_df = img_df[img_df["Đánh giá SEO"].str.contains("alt|width|lazy", regex=True)]
        sel_img = show_table(img_df, "images", height=440, return_selected=True, hint=False)
        if sel_img is not None:
            img_path = str(sel_img["Ảnh"])
            base_u = run.get("base", ACTIVE_BASE).rstrip("/")
            full_img_url = img_path if img_path.startswith("http") else (base_u + img_path)
            # Tìm tất cả các trang trong bản quét có chứa ảnh này
            pages_using = []
            for p_rec in sorted((run.get("pages") or {}).values(), key=lambda x: x.get("path", "")):
                for im in p_rec.get("images") or []:
                    im_src = im.get("src") or ""
                    if im_src == full_img_url or urlparse(im_src).path == img_path:
                        pages_using.append((p_rec, im))
                        break
            with st.container(border=True, key="card-img-preview"):
                pv1, pv2 = st.columns([1.2, 2.6])
                with pv1:
                    st.markdown(f"**Xem trước ảnh** · [{md_escape(img_path)} ↗]({full_img_url})")
                    st.html(f'<div style="background:repeating-conic-gradient(#e2e8f0 0% 25%, #ffffff 0% 50%) 50% / 16px 16px;'
                            f'border:1px solid var(--hdr-line);border-radius:8px;padding:10px;text-align:center">'
                            f'<img src="{html_escape(full_img_url)}" style="max-width:100%;max-height:240px;object-fit:contain;border-radius:4px" '
                            f'alt="{html_escape(img_path)}"></div>')
                    st.caption(f"Mã: **{sel_img['Mã']}** · Dung lượng: **{sel_img['Dung lượng (KB)'] or '–'} KB** · "
                               f"Loại: **{sel_img['Loại']}** · {sel_img['Đánh giá SEO']}")
                with pv2:
                    st.markdown(f"**Trang chứa ảnh này ({len(pages_using)} trang):**")
                    if not pages_using:
                        st.caption("Không tìm thấy trang chứa ảnh này trong bản quét.")
                    else:
                        use_rows = []
                        for p_rec, im in pages_using:
                            p_p = p_rec.get("path") or "/"
                            use_rows.append({
                                "Trang": p_p,
                                "Title trang": p_rec.get("title") or "",
                                "Alt trên trang": im.get("alt") if im.get("co_alt") else "Thiếu Alt",
                                "Width / Height": ("Có" if im.get("co_kich_thuoc") else "Thiếu") if "co_kich_thuoc" in im else "–",
                                "Loading": im.get("loading") or "mặc định",
                                "Vị trí": ("Ảnh đầu nội dung (LCP)" if im.get("vi_tri_anh") == 1
                                           else ("Nội dung" if im.get("trong_main") else "Ngoài nội dung")),
                            })
                        show_table(pd.DataFrame(use_rows), "img-pages-use", height=min(45 + 35 * len(use_rows), 260))
        else:
            st.caption("Bấm vào một dòng ảnh bất kỳ trong bảng trên để **xem hình ảnh trực tiếp** và **danh sách các trang chứa ảnh đó**.")
        if img_issues:
            with st.expander(f"Xem theo trang có vấn đề về ảnh ({len(img_issues)} mục)"):
                show_issues(img_issues, "img-iss", default_levels=("loi", "canh_bao", "thong_tin"))
    with t5:
        huong_dan("Kiểm tra theo từng loại schema (trường bắt buộc / nên có), tham chiếu @id, ngày, URL, "
                   "ngôn ngữ, tên thương hiệu, ký tự HTML mã hoá. Không báo thiếu FAQPage / điểm đánh giá (đã chốt không cần).")
        schema_issues = [i for i in run["issues"] if i["nhom"] == "Schema"]
        per_page = Counter(i["url"] for i in schema_issues if i["muc_do"] != "thong_tin")
        show_table(pd.DataFrame([{
            "URL": r["path"], "Loại schema": ", ".join(r.get("schema_types", [])),
            "Vấn đề (lỗi + cảnh báo)": per_page.get(r["path"], 0),
        } for r in sorted(run["pages"].values(), key=lambda r: r["path"]) if "title" in r and not r.get("chuyen_huong")]),
            "schema-pages", height=360)
        show_issues(schema_issues, "schema", default_levels=("loi", "canh_bao", "thong_tin"))
        pick_s = chon_url_co_loc("Xem JSON-LD của một trang",
                                 sorted(r["path"] for r in run["pages"].values() if r.get("schema")),
                                 "schema-pick", allow_empty=True, empty_label="— chọn một trang —")
        if pick_s and any(r["path"] == pick_s for r in run["pages"].values()):
            rec = next(r for r in run["pages"].values() if r["path"] == pick_s)
            for block in rec["schema"]:
                st.json(block, expanded=2)
    with t4:
        reds = run["meta"].get("redirects") or []
        if reds:
            st.markdown("**URL cũ phải chuyển hướng 301**")
            show_table(pd.DataFrame(reds).rename(columns={
                "tu": "Từ", "den_mong_doi": "Đích mong đợi", "status_dau": "Mã", "den_thuc_te": "Đích thực tế",
                "status_cuoi": "Mã đích", "so_buoc": "Số bước"}), "redirects")
        sm = run["meta"].get("sitemap_urls") or []
        st.markdown(f"**Sitemap:** {len(sm)} URL")
        for e in run["meta"].get("sitemap_errors") or []:
            st.error(e)
    with t6:
        huong_dan("Cây thư mục của site: mỗi nhánh có bao nhiêu trang, index / noindex, lỗi, và cách trang chủ bao nhiêu "
                   "lần nhấp (nên ≤ 3). Trang càng sâu càng ít được Google thu thập và khách tìm thấy.")
        if run["mode"] != "full" or not any("do_sau" in r for r in run["pages"].values()):
            st.info("Lần quét này chưa có dữ liệu cấu trúc (chỉ có từ lần **quét toàn site** sau ngày 06/11/2026).")
        else:
            idx_pages = [r for r in run["pages"].values() if r.get("status") == 200 and not r.get("chuyen_huong")
                         and "title" in r and not r.get("noindex")]
            dd = Counter(r.get("do_sau") for r in idx_pages)
            k = st.columns(4)
            k[0].metric("Trang index được", len(idx_pages))
            k[1].metric("≤ 3 lần nhấp", sum(v for d_, v in dd.items() if d_ is not None and d_ <= 3))
            k[2].metric("4 lần nhấp trở lên", sum(v for d_, v in dd.items() if d_ is not None and d_ > 3))
            k[3].metric("Không tới được từ trang chủ", dd.get(None, 0),
                        help="Chỉ tìm thấy qua sitemap / trang lẻ – không có chuỗi link nào từ trang chủ dẫn tới")
            show_table(pd.DataFrame(tree_rows(run)), "tree")
            st.markdown("**Vấn đề cấu trúc & trùng lặp**")
            show_issues([i for i in run["issues"] if i["nhom"] in ("Cấu trúc", "Nội dung") or
                         i["ma"] in ("h1-trung", "title-trung", "meta-trung", "mo-coi")], "struct",
                        default_levels=("loi", "canh_bao", "thong_tin"))
    with t7:
        res = run["meta"].get("resources") or {}
        ext = run["meta"].get("external_status") or {}
        thieu_t7 = [x for x in ("tai_nguyen", "link_ngoai") if not tt_ct.get(x, True)]
        if thieu_t7:
            ten_t7 = ", ".join({"tai_nguyen": "File CSS/JS", "link_ngoai": "Link ra ngoài"}[x] for x in thieu_t7)
            st.info(f"Bản quét #{run['id']} chưa kiểm tra: **{ten_t7}**.")
            if st.button(f"Quét bổ sung {ten_t7} cho bản #{run['id']} ngay", type="primary", key=f"ct-bs-res-{run['id']}"):
                do_scan_bo_sung(run["id"], cac_phan=thieu_t7)
                cached_decay.clear()
                cached_phan_tich_cum.clear()
                st.toast(f"Đã quét bổ sung {ten_t7} xong cho bản #{run['id']}!")
                st.rerun()
        if not res and not ext:
            if not thieu_t7:
                st.info("Lần quét này chưa có dữ liệu CSS/JS và link ngoài.")
        else:
            used, ext_used = Counter(), Counter()
            for r in run["pages"].values():
                for x in r.get("resources", []):
                    used[x["url"]] += 1
                for e in r.get("external_links", []):
                    ext_used[e] += 1
            st.markdown(f"**File CSS / JS của site** ({len(res)} file)")
            show_table(pd.DataFrame([{
                "File": urlparse(u).path + (("?" + urlparse(u).query) if urlparse(u).query else ""),
                "Loại": i["kind"].upper(), "Mã": i["status"], "KB": round(i["bytes"] / 1024) if i["bytes"] else None,
                "Số trang dùng": used.get(u, 0),
                "Đánh giá": "🔴 Lỗi" if (i["status"] == 0 or i["status"] >= 400) else "✅ Đạt",
            } for u, i in sorted(res.items(), key=lambda kv: -kv[1]["bytes"])]), "res", empty="Không có file CSS/JS.")
            st.markdown(f"**Link ra ngoài** ({len(ext)} địa chỉ)")
            huong_dan("Chỉ báo lỗi khi 404/410 hoặc tên miền không tồn tại. Mạng xã hội hay trả 403/429 cho công cụ "
                       "tự động (chặn bot) – trình duyệt thật vẫn mở được, không tính là lỗi.")

            def verdict(i):
                st_ = i["status"]
                if st_ in (404, 410) or (st_ == 0 and "Resolution" in (i.get("loi") or "")):
                    return "🔴 Hỏng"
                if st_ in (401, 403, 429, 999) or st_ == 0:
                    return "⚪ không kiểm tra được (bị chặn bot / hết thời gian)"
                return "✅ Hoạt động" if st_ < 400 else f"🟡 Mã {st_}"
            show_table(pd.DataFrame([{"Link": u, "Mã": i["status"], "Đánh giá": verdict(i),
                                      "Đích cuối": i.get("final_url") if i.get("final_url") != u else "",
                                      "Số trang có link": ext_used.get(u, 0)} for u, i in sorted(ext.items())]),
                       "ext", empty="Site không có link ra ngoài.")
            show_issues([i for i in run["issues"] if i["nhom"] == "Tài nguyên" or i["ma"] == "link-ngoai-gay"],
                        "res-iss", default_levels=("loi", "canh_bao", "thong_tin"))


def render_so_sanh(ctx):
    bind_ctx(globals(), ctx)
    tieu_de("So sánh 2 lần quét", "Cho biết **trên site có gì khác đi** giữa 2 bản quét (title, H1, meta, canonical, mã "
               "phản hồi, số từ, schema…) – kể cả khi không phải lỗi.\n\nKhác tab **Vấn đề** (cái gì đang sai trong MỘT "
               "bản quét).\n\nMỗi thay đổi đánh được **trạng thái + ghi chú** (vd. \"sửa chủ động khi upload bảng giá\") "
               "– lưu lại cho những lần so sau.")
    if len(runs) < 2:
        st.info("Cần ít nhất 2 lần quét để so sánh.")
        st.stop()
    with st.container(key="loc-diff"):
        c1, c2 = st.columns(2)
        new = c1.selectbox("Bản mới", runs, index=0, format_func=run_label)
        older = [r for r in runs if r["id"] < new["id"]]
        if not older:
            st.info("Không có bản quét nào cũ hơn bản đã chọn.")
            st.stop()
        old = c2.selectbox("So với bản cũ", older, index=0, format_func=run_label)
        if old["mode"] != new["mode"]:
            st.caption("Hai bản khác kiểu quét → chỉ so các URL có ở cả hai bản.")
        changes, moi, het = compare_runs(old["id"], new["id"])
        notes = gctd.load()
        dcnt = Counter(c["muc_do"] for c in changes)
        f1, f2 = st.columns([3, 2], vertical_alignment="bottom")
        levels = f1.pills("Mức độ", list(DIFF_TEN), wrap=True, selection_mode="multi", default=list(DIFF_TEN),
                          format_func=lambda k: f"{DIFF_TEN[k]} ({dcnt.get(k, 0)})", key="diff-lv") or []
        hide_known = f2.toggle("Ẩn thay đổi đã \"Đã biết\" / \"Đã xử lý\"", key="diff-hide")
    k = st.columns(3)
    k[0].metric("Thay đổi trên trang", len(changes), help=" · ".join(f"{DIFF_TEN[x]} {dcnt.get(x, 0)}" for x in DIFF_TEN))
    k[1].metric("Vấn đề mới", len(moi))
    k[2].metric("Vấn đề đã hết", len(het))
    tieu_de("Thay đổi trên trang", sub=True)
    shown = [c for c in changes if c["muc_do"] in levels and not (
        hide_known and ("Đã biết" in notes.get(gctd.khoa(c), {}).get("trang_thai", "") or "Đã xử lý" in notes.get(gctd.khoa(c), {}).get("trang_thai", "")))]
    if not changes:
        st.success("Không có thay đổi nào giữa hai lần quét.")
    elif not shown:
        st.success("Không còn thay đổi nào ở bộ lọc đang chọn.")
    else:
        base_df = changes_table(shown).reset_index(drop=True)
        base_df.insert(0, "Trạng thái", [notes.get(gctd.khoa(c), {}).get("trang_thai", "") for c in shown])
        base_df["Ghi chú"] = [notes.get(gctd.khoa(c), {}).get("ghi_chu", "") for c in shown]
        st.caption("Bấm ô **Trạng thái** / **Ghi chú** để sửa – tự lưu. Chọn dòng ở khung bên dưới để xem đầy đủ nội dung Trước / Sau.")
        ed = st.data_editor(
            base_df, hide_index=True, width="stretch", key=f"diff-ed-{old['id']}-{new['id']}",
            height=min(40 + 35 * len(base_df), 560),
            disabled=[c for c in base_df.columns if c not in ("Trạng thái", "Ghi chú")],
            column_config={"Trạng thái": st.column_config.SelectboxColumn("Trạng thái", options=gctd.TRANG_THAI,
                                                                          width="medium"),
                           "Ghi chú": st.column_config.TextColumn("Ghi chú", width="large"),
                           "Trước": st.column_config.TextColumn(width="large"),
                           "Sau": st.column_config.TextColumn(width="large")})
        changed = 0
        for c, (_, row) in zip(shown, ed.iterrows()):
            n = notes.get(gctd.khoa(c), {})
            r_tt, r_gc = row["Trạng thái"], row["Ghi chú"]
            tt = "" if (r_tt is None or pd.isna(r_tt)) else str(r_tt).strip()
            gc = "" if (r_gc is None or pd.isna(r_gc)) else str(r_gc).strip()
            if tt != (n.get("trang_thai") or "") or gc != (n.get("ghi_chu") or ""):
                gctd.save(c, tt, gc)
                changed += 1
        if changed:
            st.toast(f"Đã lưu {changed} ghi chú")
        diff_opts = [-1] + list(range(len(base_df)))
        diff_pick = chon_id_co_nho(
            "Xem đầy đủ nội dung Trước / Sau của một dòng thay đổi",
            diff_opts,
            f"diff-zoom-{old['id']}-{new['id']}",
            nav_step=True,
            format_func=lambda idx: "— chọn một dòng trong bảng để phóng to xem đầy đủ —" if idx < 0 else (
                f"#{idx + 1} · {base_df.iloc[idx]['URL']} · {base_df.iloc[idx]['Thay đổi']}"
            ),
            label_visibility="collapsed",
        )
        if diff_pick >= 0:
            rec_d = ed.iloc[diff_pick]
            _render_row_detail_card(rec_d, f"card-row-diff-{old['id']}-{new['id']}")
    tieu_de(f"Vấn đề mới ({len(moi)})", sub=True)
    show_table(issues_table(moi), "diff-moi", empty="Không có vấn đề mới.")
    tieu_de(f"Vấn đề đã hết ({len(het)})", sub=True)
    show_table(issues_table(het), "diff-het", empty="Không có vấn đề nào hết.")
