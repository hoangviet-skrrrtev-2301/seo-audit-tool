"""Giao diện mục Hồ sơ trang & Liên kết nội bộ."""
import copy
from ui import bind_ctx, fragment_du_an

def render_ho_so_trang(ctx):
    bind_ctx(globals(), ctx)
    tieu_de("Hồ sơ trang", "Mọi thông tin của **một trang** ở một chỗ: vấn đề, Google, GA4, từ khoá đích, nội dung & mã, "
               "tốc độ, index, lịch sử thay đổi." + chr(10)*2 + "Dán URL hoặc gõ một phần đường dẫn để chọn trang. Công cụ "
               "nhớ trang và tab đang xem cho lần mở sau." + chr(10)*2 + "Vừa sửa trang → bấm **Kiểm tra lại ngay** để so "
               "với bản quét.",
            tom_tat="Chọn trang ở thanh bên dưới · vừa sửa trang thì bấm Kiểm tra lại ngay")
    full_runs = [r for r in runs if r["mode"] == "full"]
    if not full_runs:
        st.info("Chưa có lần quét toàn site nào.")
        st.stop()
    run = cached_run(full_runs[0]["id"])
    recs = {r["path"]: r for r in run["pages"].values()}
    all_paths = sorted(recs, key=lambda x: (LOAI.index(loai_trang(x)), x))
    base = cfg["sites"][site]["base"].rstrip("/")

    is_bilingual_hs = la_da_ngon_ngu(cfg, run)
    with st.container(key="loc-hs-chon"):
        nho_widget("hs-q", "")
        nho_widget("hs-loai", [])
        if is_bilingual_hs:
            nho_widget("hs-lang", [])
            c1, c2, c3 = st.columns([2.6, 2, 1.1])
            q = luu_widget("hs-q", c1.text_input("Dán URL hoặc gõ một phần đường dẫn", key="hs-q",
                                                 placeholder=f"{ACTIVE_BASE}/bang-gia/  hoặc  bang-gia"))
            f_loai = luu_widget("hs-loai", c2.multiselect("Loại trang", LOAI, key="hs-loai", placeholder="Tất cả loại"))
            f_lang = luu_widget("hs-lang", c3.pills("Ngôn ngữ", ["vi", "en"], selection_mode="multi", format_func=str.upper, key="hs-lang") or [])
        else:
            c1, c2 = st.columns([2.8, 2.2])
            q = luu_widget("hs-q", c1.text_input("Dán URL hoặc gõ một phần đường dẫn", key="hs-q",
                                                 placeholder=f"{ACTIVE_BASE}/...  hoặc  từ khoá đường dẫn"))
            f_loai = luu_widget("hs-loai", c2.multiselect("Loại trang", LOAI, key="hs-loai", placeholder="Tất cả loại"))
            f_lang = []
        qs = (q or "").strip()
        qp = (urlparse(qs).path or "/") if qs.startswith(("http://", "https://")) else qs
        opts = [p for p in all_paths if (not f_loai or loai_trang(p) in f_loai) and (not f_lang or ngon_ngu(p, cfg=cfg, run=run) in f_lang)
                and (not qp or qp.lower() in p.lower())]
        if not opts:
            st.warning("Không có trang nào khớp trong lần quét gần nhất. Nếu là URL mới đăng: bấm kiểm tra trực tiếp.")
            live_url = base + qp if qp.startswith("/") else qs
            if qs and urlparse(live_url).netloc.lower() == urlparse(base).netloc.lower() and \
                    st.button("Kiểm tra trực tiếp URL này", type="primary"):
                _, lrun_, liss = do_scan(site, "url", urls=[live_url], save=False)
                lrec = next(iter(lrun_["pages"].values()))
                show_issues(liss, "hs-live-new", default_levels=("loi", "canh_bao", "thong_tin"))
                page_detail(lrec)
            st.stop()
        if qp in recs and st.session_state.get("hs-q-last") != qs:          # dán đúng URL → chọn luôn trang đó
            dat_chon_id("hs-path", qp, "trang_dang_xem")
        st.session_state["hs-q-last"] = qs
        path = chon_id_co_nho(
            f"Trang ({len(opts)} trang khớp)" if (f_loai or f_lang or qp) else "Trang",
            opts, "hs-path", pref_key="trang_dang_xem", nav_step=True,
            format_func=lambda x: f"{x}   ·   {loai_trang(x)}",
        )

    rec = recs[path]
    own = vd.loc([i for i in run["issues"] if i["url"] == path])
    cnt_i = Counter(i["muc_do"] for i in own)
    twin = None
    if is_bilingual_hs:
        cp, _, _ = vi_en_pairs(run, cfg)
        twin = next((x["en"] for x in cp if x["vi"] == path), None) or next((x["vi"] for x in cp if x["en"] == path), None)
    k1 = st.columns(3)
    k1[0].metric("Mã HTTP", rec.get("status"))
    k1[1].metric("Trạng thái Index", ("noindex" if rec.get("noindex") else "index") if "title" in rec else "–")
    k1[2].metric("Lỗi / cảnh báo", f"{cnt_i.get('loi', 0)} / {cnt_i.get('canh_bao', 0)}", help="🔴 lỗi / 🟡 cảnh báo của trang này trong bản quét")
    k2 = st.columns(3)
    k2[0].metric("Cách trang chủ", f"{rec['do_sau']} nhấp" if rec.get("do_sau") is not None else "–")
    k2[1].metric("Link nội bộ trỏ tới", rec.get("link_tro_toi", "–"))
    k2[2].metric("Số từ nội dung", rec.get("so_tu", "–"))
    a1, a2 = st.columns([4, 1.6], vertical_alignment="center")
    twin_note = (
        (f" · bản {'EN' if ngon_ngu(path, cfg=cfg, run=run) == 'vi' else 'VI'}: **{twin}**" if twin else " · chưa có bản ngôn ngữ còn lại")
        if is_bilingual_hs else ""
    )
    a1.caption(f"{loai_trang(path)}{twin_note} · [mở trang trên web ↗]({base}{path})  \nBản quét: {ten_ban_quet(full_runs[0], ngan=True)}")
    if a2.button("Kiểm tra lại ngay", width="stretch", key="hs-live-btn",
                 help="Tải lại trang này ngay bây giờ, đối chiếu trước/sau và tự động cập nhật trạng thái mới nhất vào bản quét toàn site & Báo cáo Ngày"):
        old_rec_snap = copy.deepcopy(rec)
        old_own_snap = copy.deepcopy(own)
        _, lrun_, liss = do_scan(site, "url", urls=[base + path], save=False, cap_nhat_full=True)
        st.session_state["hs-live"] = {"path": path, "luc": datetime.now().isoformat(timespec="seconds"),
                                       "old_rec": old_rec_snap, "old_issues": old_own_snap,
                                       "rec": next(iter(lrun_["pages"].values())), "issues": liss}
        st.toast(f"Đã kiểm tra & cập nhật trạng thái mới nhất của {path} vào bản quét #{full_runs[0]['id']}")
        st.rerun()
    live = st.session_state.get("hs-live")
    if live and live["path"] == path:
        with st.container(border=True, key="card-hs-live"):
            from seo.diff import compare as diff_compare
            old_r = {"mode": "url", "pages": {base + path: live.get("old_rec", rec)}, "issues": live.get("old_issues", own)}
            new_r = {"mode": "url", "pages": {base + path: live["rec"]}, "issues": vd.loc(live["issues"])}
            ch, moi_, het_ = diff_compare(old_r, new_r, cfg.get("trang_co_y_noindex", []))
            st.markdown(f"**Kiểm tra lại lúc {ngay_than_thien(live['luc'])}** · **Đã cập nhật trạng thái mới vào bản quét #{full_runs[0]['id']} & Báo cáo Ngày**  \n"
                        f"{len(ch)} thay đổi · {len(moi_)} vấn đề mới · {len(het_)} vấn đề đã hết")
            if ch:
                show_table(changes_table(ch), "hs-live-ch", hint=False)
            if het_:
                st.success("Đã hết: " + " · ".join(md_escape(i["mo_ta"]) for i in het_))
            if moi_:
                st.error("Mới: " + " · ".join(md_escape(i["mo_ta"]) for i in moi_))
            if not (ch or moi_ or het_):
                st.caption("Trang không khác lần quét.")

    HS_TABS = ["Tổng quan", "Google", "GA4", "Từ khoá đích", "Nội dung & mã", "Tốc độ & index", "Lịch sử thay đổi"]
    tab = tab_bar(HS_TABS, "hs-tab", "hs_tab")
    first, last = data_bounds()
    if tab in ("Google", "GA4") and last:
        cur, prev, unit = ky_card("tt", "28 ngày gần nhất")
    if tab == "Tổng quan":
        prev_full = cached_run(full_runs[1]["id"]) if len(full_runs) > 1 else None
        prev_own = vd.loc([i for i in prev_full["issues"] if i["url"] == path]) if prev_full else None
        tys = [t for t in vd.tong_hop(own, prev_own) if t["so_url"] or t["het"]]
        if tys:
            render_types(tys, "hs", nguon=f"trang {path} · bản quét {ten_ban_quet(full_runs[0], ngan=True)}", run_id=full_runs[0]["id"])
        else:
            st.success("Trang không có vấn đề nào.")
        with st.container(border=True, key="card-hs-ov-meta"):
            st.html(
                '<div class="hdr-kv-grid" style="border-top:none;margin-top:0">'
                f'<div class="hdr-kv-row"><div class="hdr-kv-key">Title ({len(rec.get("title") or "")} ký tự)</div>'
                f'<div class="hdr-kv-val">{html_escape(rec.get("title") or "–")}</div></div>'
                f'<div class="hdr-kv-row"><div class="hdr-kv-key">Meta description ({len(rec.get("meta_description") or "")} ký tự)</div>'
                f'<div class="hdr-kv-val">{html_escape(rec.get("meta_description") or "–")}</div></div>'
                f'<div class="hdr-kv-row"><div class="hdr-kv-key">H1</div>'
                f'<div class="hdr-kv-val">{html_escape(" | ".join(rec.get("h1") or []) or "–")}</div></div>'
                '</div>'
            )
    elif tab == "Google":
        if not last:
            st.info("Chưa có dữ liệu Search Console – vào mục Search Console & GA4 bấm Cập nhật.")
        else:
            ser = page_series(path, base, *cur)
            ser0 = page_series(path, base, *prev) if prev else []

            def tot(rows):
                c_, i_ = sum(r["clicks"] for r in rows), sum(r["impressions"] for r in rows)
                pos = sum(r["position"] * r["impressions"] for r in rows) / i_ if i_ else None
                return c_, i_, pos
            c1, i1, p1 = tot(ser)
            c0, i0, p0 = tot(ser0)
            has0 = bool(i0)
            m = st.columns(4)
            m[0].metric("Lượt nhấp", c1, delta=c1 - c0 if has0 else None)
            m[1].metric("Lượt hiển thị", i1, delta=i1 - i0 if has0 else None)
            m[2].metric("CTR", f"{c1 / i1 * 100:.1f}%" if i1 else "–")
            vt_metric(m[3], "Vị trí TB", f"{p1:.1f}" if p1 else "–", p1, p0 if has0 else None)
            anns_hs = render_nhat_ky_seo_expander("hs", url=path, site_code=site, cur_range=cur, last_date=last)
            if not ser:
                st.caption("Trang chưa có lượt hiển thị nào trên Google trong kỳ này.")
            else:
                b = bucket(ser, unit, ["clicks", "impressions"])
                pos_rows = []
                for r in bucket([{**x, "ps": x["position"] * x["impressions"]} for x in ser], unit, ["ps", "impressions"]):
                    pos_rows.append({"date": r["date"], "position": r["ps"] / r["impressions"] if r["impressions"] else None})
                u = unit.lower()
                g1, g2, g3 = st.columns(3)
                with g1:
                    st.altair_chart(daily_chart(b, "clicks", f"Lượt nhấp theo {u}", annotations=anns_hs), width="stretch")
                with g2:
                    st.altair_chart(daily_chart(b, "impressions", f"Lượt hiển thị theo {u}", annotations=anns_hs), width="stretch")
                with g3:
                    ch_ = daily_chart(pos_rows, "position", f"Vị trí TB theo {u}", reverse=True, fmt=".1f", annotations=anns_hs)
                    if ch_ is not None:
                        st.altair_chart(ch_, width="stretch")
            st.markdown("**Từ khoá đưa khách tới trang này**")
            show_table(pd.DataFrame([{"Từ khoá": x["query"], "Lượt nhấp": x["clicks"], "Lượt hiển thị": x["impressions"],
                                      "CTR %": round(x["clicks"] / x["impressions"] * 100, 1) if x["impressions"] else 0,
                                      "Vị trí TB": round(x["position"], 1)} for x in page_keywords(path, base, *cur)]),
                       "tt-kw", empty="Chưa có từ khoá nào trong kỳ (Google ẩn từ khoá quá ít lượt tìm).")
    elif tab == "GA4":
        if not last:
            st.info("Chưa có dữ liệu GA4.")
        else:
            gs_ = page_ga4_series(path, *cur)
            gs0 = page_ga4_series(path, *prev) if prev else []
            s1, s0 = sum(r["sessions"] for r in gs_), sum(r["sessions"] for r in gs0)
            e1 = sum(r["engaged"] for r in gs_)
            m = st.columns(3)
            m[0].metric("Phiên từ Google vào trang", s1, delta=s1 - s0 if s0 else None)
            m[1].metric("Tỷ lệ tương tác", f"{e1 / s1 * 100:.0f}%" if s1 else "–",
                        help="Phiên có tương tác ≥ 10 giây, hoặc xem ≥ 2 trang, hoặc có sự kiện chính")
            m[2].metric("Sự kiện chính", int(sum(r["key_events"] for r in gs_)))
            if gs_:
                st.altair_chart(daily_chart(bucket(gs_, unit, ["sessions"]), "sessions",
                                            f"Phiên từ Google theo {unit.lower()}"), width="stretch")
            else:
                st.caption("Chưa có phiên nào từ Google vào trang này trong kỳ.")
    elif tab == "Từ khoá đích":
        tieu_de("Chấm điểm on-page theo từ khoá đích", sub=True, guide=(
            "Từ khoá nào có **trang đích** là trang này (đặt trong Từ khoá › Quản lý bộ từ khoá) được chấm 6 mục, xếp "
            "theo mức quan trọng: H1 · meta description · 100 chữ đầu bài · anchor link nội bộ trỏ về · alt ảnh · không "
            "có trang khác nhắm cùng từ.\n\n✅ có nguyên cụm từ khoá · 🟡 có đủ các chữ nhưng không liền cụm · 🔴 chưa có "
            "· ⚪ chưa có dữ liệu.\n\n**Title và URL chỉ ghi nhận** (🔵) – giữ nguyên title SEO, không đổi URL. "
            "Ô bên dưới để chấm thử một từ khoá bất kỳ cho trang này (không lưu)."))
        st.caption(op_ghi_chu_quet(run))
        cap_ = op_cap_tat_ca()
        gan = sorted({k for k, d in cap_ if (urlparse(d).path if d.startswith("http") else d) == path})
        thu = st.text_input("Chấm thử từ khoá khác", key="hs-op-thu", placeholder="vd. dịch vụ thiết kế website")
        kws_ = gan + ([thu.strip().lower()] if thu.strip() and thu.strip().lower() not in gan else [])
        if not kws_:
            st.info("Chưa có từ khoá nào đặt trang này làm trang đích. Đặt ở Từ khoá › Quản lý bộ từ khoá › "
                    "cột Trang đích, hoặc gõ từ khoá vào ô trên để chấm thử.")
        else:
            own_sibs = {}
            for b_ in tk.list_sets():
                for k_ in tk.list_keywords(b_["id"]):
                    tds_ = tk.parse_trang_dich(k_.get("trang_dich"))
                    if path in tds_:
                        own_sibs.setdefault(k_["tu_khoa"], set()).update(set(tds_) - {path})
            res_ = [op.cham(k_, path, run["pages"],
                            [(ck, cd) for ck, cd in cap_ if not (op.chuan(ck) == op.chuan(k_) and cd in own_sibs.get(k_, set()))])
                    for k_ in kws_]
            if len(res_) > 1:
                show_table(op_bang(res_), "hs-op-bang", hint=False)
            chon_ = kws_[0]
            if len(res_) > 1:
                chon_ = chon_id_co_nho(
                    "Xem chi tiết từ khoá", kws_, "hs-op-chon", nav_step=True,
                    format_func=lambda k_: k_ + ("  (chấm thử)" if k_ not in gan else ""),
                )
            op_chi_tiet(res_[kws_.index(chon_)], "hs-op-ct")

        st.markdown("---")
        tieu_de("Cơ hội đặt Internal Link liên quan tới trang này", sub=True, guide=(
            "Rà soát các đoạn văn nội dung (chưa gắn link) trên toàn website để tìm:\n"
            "- **Các trang khác nên trỏ link về trang này**: bài viết đang nhắc sẵn từ khoá của trang này nhưng chưa đặt link nội dung trỏ về.\n"
            "- **Các cụm từ trong trang này có thể trỏ sang trang đích khác**: từ khoá mục tiêu của trang khác đang xuất hiện trong bài này."))
        _gsc_an_hs = None
        if last:
            try:
                from seo.google_sync import build_data as _bd_hs
                _cur_hs = preset_range("28 ngày", last)
                _gsc_an_hs = analyze(_bd_hs(cfg, _cur_hs, None), cfg, crawl_run=run)
            except Exception:  # noqa: BLE001
                _gsc_an_hs = None
        hs_inc_gsc = st.toggle("Bao gồm cả từ khoá thực tế từ Search Console", value=True, key="hs-il-gsc")
        _ng_hs = ["tu_khoa", "topic_cluster"] + (["gsc"] if hs_inc_gsc else [])
        _il_in = lk.co_hoi_chen_link(run, cfg=cfg, gsc_an=_gsc_an_hs, nguon_chon=_ng_hs, loc_trang_dich=path, limit=50)["co_hoi"]
        _il_all_out = lk.co_hoi_chen_link(run, cfg=cfg, gsc_an=_gsc_an_hs, nguon_chon=_ng_hs, limit=300)["co_hoi"]
        _il_out = [r for r in _il_all_out if r["src_path"] == path][:30]
        st.markdown(f"**Trang khác đang nhắc từ khoá của `{path}` mà chưa đặt link về ({len(_il_in)})**")
        if _il_in:
            show_table(
                internal_link_opps_table(_il_in),
                "hs-il-in",
                column_config={"Trích đoạn câu văn (Ctrl+F trong bài)": st.column_config.TextColumn(width="large")},
            )
        else:
            st.caption("Chưa phát hiện trang nào nhắc từ khoá của trang này mà thiếu link nội dung (hoặc hãy bật thêm công tắc Search Console ở trên).")
        if _il_out:
            st.markdown(f"**Cụm từ có sẵn trong bài `{path}` nên gắn link sang trang đích khác ({len(_il_out)})**")
            show_table(
                internal_link_opps_table(_il_out),
                "hs-il-out",
                column_config={"Trích đoạn câu văn (Ctrl+F trong bài)": st.column_config.TextColumn(width="large")},
            )
    elif tab == "Nội dung & mã":
        page_detail(rec)
        if rec.get("schema"):
            with st.expander(f"JSON-LD (schema) của trang ({len(rec['schema'])} khối)"):
                for block in rec["schema"]:
                    st.json(block, expanded=2)
    elif tab == "Tốc độ & index":
        cur_c, _ = cwv_now(site)
        st.markdown("**Tốc độ** – lần đo mới nhất của trang này")
        devs_ = (cfg.get("cwv") or {}).get("thiet_bi", ["mobile", "desktop"])
        hc1, hc2 = st.columns([3, 1.5], vertical_alignment="bottom")
        dv = hc1.segmented_control("Thiết bị", devs_, format_func=THIET_BI.get, key="hs-cwv-dev",
                                   default=devs_[0]) or devs_[0]
        if hc2.button("Đo lại tốc độ trang này", width="stretch", key="hs-cwv-btn",
                      help="Đo riêng trang này (mọi thiết bị, khoảng 1 phút) – dùng sau khi sửa trang"):
            do_cwv(site, pages=[path])
            cwv_view.clear()
            st.rerun()
        cwv_detail(site, path, dv, cur_c, source_in_use(cfg))
        st.markdown("---")
        found = None
        for ir in store.list_google_runs("index", limit=20):
            gr = store.get_google_run(ir["id"])
            hit = [x for x in gr["data"]["results"] if x["path"] == path]
            if hit:
                found = (gr, hit[0])
                break
        if found:
            when = found[1].get("kiem_luc") or found[0]["started"]
            st.markdown(f"**Index trong Google** – kiểm tra {fmt_time(when)}")
            show_table(index_table({"base": found[0]["data"]["base"], "results": [found[1]]}), "tt-idx", hint=False)
        else:
            st.caption("Chưa kiểm tra index thật cho trang này. Bấm nút dưới, hoặc chờ lịch tự động "
                       "(mỗi tuần kiểm tra mọi URL trong sitemap).")
        if site == "live" and st.button("Kiểm tra index trang này với Google", key="tt-idx-btn",
                                        help="Hỏi Google (URL Inspection, chỉ đọc) cho đúng trang này – vài giây"):
            try:
                with st.spinner(f"Đang hỏi Google về {path} …"):
                    google_index_one(path)
                st.toast("Đã cập nhật trạng thái index")
                st.rerun()
            except GoogleError as e:
                st.error(str(e))
    elif tab == "Lịch sử thay đổi":
        render_nhat_ky_seo_expander("hs-tl", url=path, site_code=site, last_date=last)
        tl, n_hist = timeline(path, site)
        st.caption(f"Trang có trong {n_hist} lần quét. Đối chiếu với biểu đồ Google: lượt nhấp tụt có trùng lúc sửa trang không.")
        show_table(pd.DataFrame(tl), "tt-tl", empty="Chưa có thay đổi nào giữa các lần quét.")
    if site == "live":
        nguon_dong_cuoi("hs")


def render_lien_ket(ctx):
    bind_ctx(globals(), ctx)
    tieu_de("Liên kết nội bộ", "Link giữa các trang của site, chia theo vị trí:\n\n"
               "- **Trong nội dung**: link đặt trong bài / trang (giá trị nhất).\n"
               "- **Khối phụ**: mục lục, bài liên quan, khung bên.\n"
               "- **Menu & chân trang**: lặp ở mọi trang.\n\n"
               "**Trang mồ côi** = không có link nội dung nào trỏ tới · **Trang cụt** = không link sang trang nào.",
            tom_tat="Nguồn: Quét website · việc chính: trang mồ côi và trang cụt")
    full_runs = [r for r in runs if r["mode"] == "full"]
    if not full_runs:
        st.info("Chưa có lần quét toàn bộ site – vào Quét & lịch sử bấm **Quét toàn bộ site**.")
        st.stop()
    with st.container(key="loc-lk"):
        lr = st.selectbox("Bản quét", full_runs, format_func=run_label, key="lk-run")
    lrun = cached_run(lr["id"])
    lk_rows, lk_est = lk.metrics(lrun)
    _, lk_edges, _ = lk.graph(lrun)
    if lk_est:
        st.warning("Lần quét này có từ trước khi công cụ ghi vị trí link, nên đang **ước lượng**: link có trên ≥ 50% số trang "
                   "= menu, còn lại = trong nội dung (không tách được khối phụ). Chọn bản quét từ 06/11/2026 15:44 (#6) "
                   "trở về sau để có số chính xác.")
    zc = Counter(z for _, _, z in lk_edges)
    orphans = [r for r in lk_rows if r["mo_coi"]]
    deadends = [r for r in lk_rows if r["trang_cut"]]
    k = st.columns(5)       # việc chính (mồ côi, cụt) đứng đầu
    k[0].metric("Trang mồ côi", len(orphans), help="Trang index được nhưng không có link nào trong nội dung / khối phụ "
                                                      "trỏ tới (chỉ có link menu hoặc không có gì).")
    k[1].metric("Trang cụt", len(deadends), help="Trang index được nhưng không link sang trang nào trong nội dung / "
                                                    "khối phụ – người đọc tới đây là dừng.")
    k[2].metric("Link nội dung", zc.get("noi_dung", 0), help="Số cặp trang → trang (một trang link nhiều lần tới cùng "
                                                                "trang chỉ tính 1)")
    k[3].metric("Link khối phụ", zc.get("phu", 0))
    k[4].metric("Trang", len(lk_rows))

    tab = tab_bar(["Tổng quan", "Cơ hội chèn link", "Bản đồ", "Trang mồ côi", "Trang cụt", "Bảng đầy đủ", "Backlink"], "lk-tab", "lk_tab")
    strength_col = {"Sức mạnh nội bộ": st.column_config.ProgressColumn("Sức mạnh nội bộ", min_value=0, max_value=100,
                                                                       format="%.0f")}
    if tab == "Cơ hội chèn link":
        huong_dan(
            "**Cơ hội chèn Internal Link tự động theo Từ khoá đích:**\n\n"
            "- Quét nội dung các đoạn văn của mọi trang cho phép Index (tự động loại trừ *Chính sách*, *Liên hệ*, *Danh mục phân trang* và bỏ qua chữ đã nằm sẵn trong thẻ `<a>`).\n"
            "- Chỉ ra chính xác: **mở bài nào ra sửa** → **`Ctrl + F` tìm câu văn nào** → **bôi chữ neo nào** → **gắn link về trang đích nào**.\n"
            "- Mỗi cặp *(Trang đặt link → Trang đích)* được gom thành **1 dòng tốt nhất** để không chèn trùng nhiều link về cùng 1 đích trong một bài viết."
        )
        with st.container(key="loc-lk-co-hoi"):
            il_c1, il_c2 = st.columns([3.2, 1.8], vertical_alignment="bottom")
            il_sources = il_c1.pills(
                "Nguồn từ khoá đích",
                list(lk.NGUON_TU_KHOA_LINK),
                default=["tu_khoa", "topic_cluster"],
                selection_mode="multi",
                format_func=lk.NGUON_TU_KHOA_LINK.get,
                key="lk-il-src",
                wrap=True,
            ) or ["tu_khoa", "topic_cluster"]
            il_blog_only = il_c2.toggle(
                "Chỉ lấy Bài blog làm trang đặt link",
                value=False,
                key="lk-il-blog-only",
                help="Bật khi bạn chỉ muốn đi link từ các bài viết Blog trỏ về trang Sản phẩm / Bảng giá / Pillar.",
            )
            if la_da_ngon_ngu(cfg, lrun):
                il_f1, il_f2 = st.columns([1.3, 3.7], vertical_alignment="bottom")
                il_langs = il_f1.pills("Ngôn ngữ", ["vi", "en"], default=["vi", "en"], selection_mode="multi",
                                       format_func=str.upper, key="lk-il-lang") or ["vi", "en"]
            else:
                il_langs = ["vi", "en"]
                il_f2 = st

        _gsc_an_lk = None
        _, _last_lk = data_bounds()
        if _last_lk and ("gsc" in il_sources or "tu_khoa" in il_sources):
            try:
                from seo.google_sync import build_data as _bd_lk
                _cur_lk = preset_range("28 ngày", _last_lk)
                _gsc_an_lk = analyze(_bd_lk(cfg, _cur_lk, None), cfg, crawl_run=lrun)
            except Exception:  # noqa: BLE001
                _gsc_an_lk = None

        il_res = lk.co_hoi_chen_link(
            lrun,
            cfg=cfg,
            gsc_an=_gsc_an_lk,
            nguon_chon=il_sources,
            chi_tu_blog=il_blog_only,
            limit=500,
        )
        all_il_rows = [r for r in il_res["co_hoi"] if r["lang"] in il_langs]
        dst_avail = sorted({r["dst_path"] for r in all_il_rows})
        pick_dst_il = chon_url_co_loc(
            "Lọc theo Trang đích cần đẩy sức mạnh (tuỳ chọn)",
            dst_avail,
            "lk-il-dst",
            allow_empty=True,
            empty_label=f"— tất cả trang đích ({len(dst_avail)} URL) —",
            container=il_f2,
        ) if dst_avail else ""
        shown_il = [r for r in all_il_rows if (not pick_dst_il or r["dst_path"] == pick_dst_il)]

        if not il_res["co_noi_dung_day_du"]:
            st.info("Bản quét đang chọn là bản cũ đã được thu gọn mã nguồn HTML thô – hãy chọn bản quét mới nhất (trong 10 ngày gần đây) để dò toàn văn chính xác nhất.")
        if not il_res["so_tu_khoa_quet"]:
            st.info(
                "Chưa có cặp *(Từ khoá → Trang đích)* nào ở nguồn đang chọn. "
                "Hãy bấm chọn thêm nút **Từ khoá thực tế (GSC)** ở thanh nguồn phía trên (hoặc thêm bộ từ khoá trong mục **Từ khoá** / **Theo dõi URL**)."
            )
        else:
            st.caption(
                f"Đã quét **{il_res['so_tu_khoa_quet']}** cặp *(Từ khoá → Trang đích)* trên bản quét #{lrun['id']} · "
                f"Tìm thấy **{len(shown_il)}** cơ hội chèn link nội dung mới."
            )
            df_il = internal_link_opps_table(shown_il)
            show_table(
                df_il,
                "lk-il-table",
                empty="Không còn cơ hội chèn link nào khớp bộ lọc (các bài viết liên quan đã đặt đủ link nội dung).",
                column_config={
                    "Sức mạnh trang đặt": st.column_config.ProgressColumn("Sức mạnh trang đặt", min_value=0, max_value=100, format="%.0f"),
                    "Trích đoạn câu văn (Ctrl+F trong bài)": st.column_config.TextColumn(width="large"),
                },
            )
            if not df_il.empty:
                buf_il = io.BytesIO()
                with pd.ExcelWriter(buf_il, engine="openpyxl") as xw_il:
                    df_il.to_excel(xw_il, sheet_name="Co_Hoi_Internal_Link", index=False)
                st.download_button(
                    f"Tải danh sách {len(df_il)} cơ hội chèn link (.xlsx)",
                    buf_il.getvalue(),
                    file_name=f"co-hoi-internal-link-{datetime.now():%Y-%m-%d}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="lk-il-dl-xlsx",
                )
    elif tab == "Tổng quan":
        huong_dan("**Sức mạnh nội bộ** (0–100, trang mạnh nhất = 100) cho biết trang nhận được bao nhiêu \"sức mạnh\" qua "
                    "link nội bộ – kiểu PageRank: link trong nội dung tính nặng nhất, khối phụ vừa, menu nhẹ. Trang quan trọng "
                    "để bán hàng nên nằm nhóm đầu.")
        sales = [r for r in lk_rows if r["loai"] in ("Sản phẩm / Dịch vụ", "Bảng giá") and r["index"]]
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**10 trang mạnh nhất**")
            show_table(pd.DataFrame([{"URL": r["path"], "Loại trang": r["loai"], "Sức mạnh nội bộ": r["suc_manh"],
                                      "Link vào – nội dung": r["vao_nd"]} for r in lk_rows[:10]]),
                       "lk-top", hint=False, column_config=strength_col)
        with c2:
            st.markdown("**Trang bán hàng (Sản phẩm, Bảng giá)**")
            show_table(pd.DataFrame([{"URL": r["path"], "Hạng": lk_rows.index(r) + 1, "Sức mạnh nội bộ": r["suc_manh"],
                                      "Link vào – nội dung": r["vao_nd"]} for r in sales]),
                       "lk-sales", hint=False, column_config=strength_col)
        weak = [r for r in lk_rows if r["index"] and not r["mo_coi"] and 0 < r["vao_nd"] + r["vao_phu"] <= 2
                and r["loai"] not in ("Chính sách",) and not re.search(r"/page/\d+/?$", r["path"] or "")]
        st.markdown(f"**Trang chỉ có 1–2 link trong nội dung trỏ tới** ({len(weak)}) – nên thêm link nếu là trang quan trọng")
        show_table(pd.DataFrame([{"URL": r["path"], "Loại trang": r["loai"], "Link vào – nội dung": r["vao_nd"],
                                  "Link vào – khối phụ": r["vao_phu"], "Sức mạnh nội bộ": r["suc_manh"]} for r in weak]),
                   "lk-weak", empty="Không có.", column_config=strength_col)
    elif tab == "Bản đồ":
        with st.container(key="loc-lk-ban-do"):
            if la_da_ngon_ngu(cfg, lrun):
                f1, f2, f3 = st.columns([1.2, 2.4, 2.4])
                lk_lang = f1.pills("Ngôn ngữ", ["vi", "en"], selection_mode="multi", default=["vi", "en"],
                                   format_func=str.upper, key="lk-lang") or ["vi", "en"]
                lk_types = f2.multiselect("Loại trang", LOAI, key="lk-type", placeholder="Tất cả loại")
                lk_zones = f3.pills("Link vẽ trên bản đồ", list(lk.VI_TRI_TEN), selection_mode="multi", default=["noi_dung"],
                                    format_func=lambda z: {"noi_dung": "Trong nội dung", "phu": "Khối phụ",
                                                           "menu": "Menu & chân trang"}[z], key="lk-zone", wrap=True) or []
            else:
                f2, f3 = st.columns([2.6, 2.6])
                lk_lang = ["vi", "en"]
                lk_types = f2.multiselect("Loại trang", LOAI, key="lk-type", placeholder="Tất cả loại")
                lk_zones = f3.pills("Link vẽ trên bản đồ", list(lk.VI_TRI_TEN), selection_mode="multi", default=["noi_dung"],
                                    format_func=lambda z: {"noi_dung": "Trong nội dung", "phu": "Khối phụ",
                                                           "menu": "Menu & chân trang"}[z], key="lk-zone", wrap=True) or []
            g1, g2 = st.columns([1.8, 4.2])
            lk_noidx = g1.toggle("Hiện trang noindex", value=True, key="lk-noidx")
            lk_prob = g2.toggle("Chỉ trang mồ côi / trang cụt (và trang nối với chúng)", value=False, key="lk-prob")
        shown = [r for r in lk_rows if r["lang"] in lk_lang and (not lk_types or r["loai"] in lk_types)
                 and (lk_noidx or r["index"])]
        if lk_prob:
            bad = {r["url"] for r in shown if r["mo_coi"] or r["trang_cut"]}
            near = {t for s, t, z in lk_edges if s in bad and z in lk_zones} | \
                   {s for s, t, z in lk_edges if t in bad and z in lk_zones}
            shown = [r for r in shown if r["url"] in bad | near]
        if not shown:
            st.info("Không có trang nào khớp bộ lọc.")
        else:
            dark = getattr(getattr(st.context, "theme", None), "type", None) == "dark"
            st.iframe(lk.graph_html(lrun, shown, set(lk_zones), height=700, dark=dark), height=712)
            present = {lk._nhom_mau(r["loai"]) for r in shown}
            groups = {g: c for g, c in list(lk.MAU_LOAI.items()) + [(lk._nhom_mau("Trang khác"), lk.MAU_KHAC)]
                      if g in present}          # chú thích theo thứ tự màu cố định
            st.html('<div class="hdr-legend">' + "".join(
                f'<span><i style="background:{c[1] if dark else c[0]}"></i>{g}</span>' for g, c in groups.items())
                + '<span class="sep">Chấm to = sức mạnh nội bộ cao · viền đậm = mồ côi / cụt · viền đứt = noindex · '
                  'đường liền = trong nội dung, đứt = khối phụ, mờ = menu · khi chọn 1 trang: xanh lá = link vào, cam = link ra, tím = 2 chiều</span></div>')
    elif tab == "Trang mồ côi":
        huong_dan("**Trang mồ côi** = trang cho Google index nhưng **không bài / trang nào đặt link trong nội dung** trỏ "
                    "tới – chỉ có link ở menu / chân trang (hoặc không có link nào). Google ít coi trọng và người đọc khó "
                    "tìm tới. Cách sửa: thêm link từ các bài cùng chủ đề – cột **Nên thêm link từ** là gợi ý (cùng ngôn ngữ, "
                    "chủ đề gần nhất, chưa có link).")
        if not orphans:
            st.success("Không có trang mồ côi.")
        else:
            huong_dan("Trang danh mục / chính sách chỉ có link menu là bình thường – có thể bỏ qua.")
            show_table(pd.DataFrame([{"URL": r["path"], "Loại trang": r["loai"], "Link từ menu": r["vao_menu"],
                                      "Sức mạnh nội bộ": r["suc_manh"],
                                      "Nên thêm link từ": " · ".join(lk.goi_y(lrun, lk_rows, r["url"], "nguon"))}
                                     for r in orphans]), "lk-orphan", column_config=strength_col)
    elif tab == "Trang cụt":
        huong_dan("**Trang cụt** = trang index được nhưng **không link sang trang nào trong nội dung** – người đọc tới đây "
                    "không có bước tiếp theo (đọc thêm, xem sản phẩm, bảng giá). Cột **Nên link sang** là gợi ý.")
        if not deadends:
            st.success("Không có trang cụt.")
        else:
            show_table(pd.DataFrame([{"URL": r["path"], "Loại trang": r["loai"], "Link vào – nội dung": r["vao_nd"],
                                      "Nên link sang": " · ".join(lk.goi_y(lrun, lk_rows, r["url"], "dich"))}
                                     for r in deadends]), "lk-dead")
    elif tab == "Backlink":
        huong_dan(
            "**Theo dõi Backlink (Off-page) bằng file CSV — không tốn phí API:**\n\n"
            "- **Google Search Console:** Mở GSC → mục **Liên kết (Links)** → bấm **Xuất → CSV** (*Trang được liên kết nhiều nhất*, *Trang web liên kết hàng đầu* hoặc *Liên kết mới nhất*).\n"
            "- **Ahrefs / Semrush:** Mở *Backlinks* hoặc *Referring Domains* → bấm **Export CSV** (hỗ trợ cả UTF-8 và UTF-16LE của Ahrefs).\n"
            "- Công cụ tự nhận diện định dạng, lưu lịch sử từng đợt nhập, **tự đối chiếu với bản quét Website** để báo ngay các backlink đang trỏ vào trang lỗi **404 / 301 / noindex** và so sánh **Domain mới / mất** với lần nhập trước."
        )
        with st.container(border=True, key="card-bl-up"):
            st.markdown("**Nhập file CSV Backlink mới**")
            up1, up2, up3 = st.columns([3.0, 2.0, 1.3], vertical_alignment="bottom")
            bl_files = up1.file_uploader(
                "Chọn 1 hoặc nhiều file CSV / TSV (GSC External Links, Ahrefs, Semrush…)",
                type=["csv", "tsv", "txt"],
                accept_multiple_files=True,
                key="bl-uploader",
            )
            bl_note = up2.text_input("Ghi chú đợt nhập (tuỳ chọn)", placeholder="VD: Export GSC tháng 12 / Ahrefs Q4", key="bl-note")
            if up3.button("Nhập dữ liệu", type="primary", width="stretch", key="bl-imp-btn", disabled=not bl_files):
                ok_cnt, msgs = 0, []
                _bl_base = site_base(cfg, site)
                for uf in (bl_files or []):
                    res_imp = bl.nhap_csv(uf.getvalue(), uf.name, base_url=_bl_base, ghi_chu=bl_note)
                    if res_imp.get("ok"):
                        ok_cnt += 1
                        msgs.append(f"✅ **{uf.name}** ({res_imp['nguon_nhan']}): {res_imp['so_dong']:,} dòng · {res_imp['so_domain']:,} domain")
                    else:
                        msgs.append(f"🔴 **{uf.name}**: {res_imp.get('loi')}")
                if ok_cnt:
                    st.session_state["bl-msg"] = "  \n".join(msgs)
                    st.rerun()
                else:
                    st.error("  \n".join(msgs))
        if st.session_state.get("bl-msg"):
            st.success(st.session_state.pop("bl-msg"))

        ds_bl = bl.danh_sach_nhap()
        if not ds_bl:
            st.info("Chưa có dữ liệu Backlink nào. Tải lên file CSV từ Google Search Console (Links → Export) hoặc Ahrefs ở khung trên để bắt đầu theo dõi.")
        else:
            b1, b2, b3 = st.columns([3.4, 1.1, 1.0], vertical_alignment="bottom")
            pick_imp = b1.selectbox(
                "Đợt nhập dữ liệu Backlink",
                ds_bl,
                format_func=lambda d: (
                    f"#{d['id']} · {fmt_time(d['nhap_luc'])} · {bl.NGUON_NHAN.get(d['nguon'], d['nguon'])} "
                    f"({d['so_dong']:,} dòng · {d['so_domain']:,} domain)"
                    + (f" — {d['ghi_chu']}" if d.get("ghi_chu") else "")
                ),
                key="bl-pick-imp",
            )
            bl_res = bl.phan_tich(pick_imp["id"], crawl_run=lrun, base_url=site_base(cfg, site))
            b2.download_button(
                "Xuất Excel",
                bl.xuat_excel(bl_res),
                file_name=f"backlinks-{ACTIVE_HOST}-{pick_imp['id']}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                width="stretch",
                key=f"bl-xl-{pick_imp['id']}",
            )
            if b3.button("Xoá đợt này", width="stretch", key=f"bl-del-{pick_imp['id']}"):
                bl.xoa_dot_nhap(pick_imp["id"])
                st.toast(f"Đã xoá đợt nhập Backlink #{pick_imp['id']}.")
                st.rerun()

            tq = bl_res["tong_quan"]
            bk1 = st.columns(3)
            bk1[0].metric("Tổng Backlink", f"{tq['tong_backlink']:,}")
            bk1[1].metric("Referring Domains", f"{tq['so_domain']:,}")
            bk1[2].metric("Trang đích nhận link", f"{tq['so_trang_dich']:,}")
            bk2 = st.columns(3)
            bk2[0].metric("Tỷ lệ Dofollow", f"{tq['ty_le_dofollow']:.1f}%" if tq["ty_le_dofollow"] is not None else "—")
            bk2[1].metric("DR trung bình", f"{tq['dr_tb']:.1f}" if tq["dr_tb"] is not None else "—")
            bk2[2].metric(
                "Trang đích lỗi",
                tq["so_trang_loi"],
                help="Số trang đích đang có backlink trỏ về nhưng trạng thái trên site là 404 / 301 / noindex",
            )

            ss_bl = bl_res.get("so_sanh") or {}
            if bl_res.get("prev_meta") and (ss_bl.get("domain_moi") or ss_bl.get("domain_mat")):
                pm = bl_res["prev_meta"]
                st.caption(
                    f"So với đợt #{pm['id']} ({fmt_time(pm['nhap_luc'])}): "
                    f"▲ +{len(ss_bl['domain_moi'])} domain mới · ▼ -{len(ss_bl['domain_mat'])} domain mất"
                )
                with st.expander(f"Xem danh sách Domain mới ({len(ss_bl['domain_moi'])}) / mất ({len(ss_bl['domain_mat'])})", expanded=False):
                    dm1, dm2 = st.columns(2)
                    dm1.markdown("**▲ Domain mới xuất hiện:**  \n" + (", ".join(f"`{d}`" for d in ss_bl["domain_moi"][:40]) or "Không có"))
                    dm2.markdown("**▼ Domain không còn trong đợt này:**  \n" + (", ".join(f"`{d}`" for d in ss_bl["domain_mat"][:40]) or "Không có"))

            bl_sub = st.segmented_control(
                "Góc nhìn Backlink",
                ["err", "dom", "tgt", "anc"],
                default="err" if bl_res["canh_bao_loi"] else ("dom" if bl_res["top_domains"] else "tgt"),
                format_func={
                    "err": f"Cần sửa – Trang lỗi ({len(bl_res['canh_bao_loi'])})",
                    "dom": f"Referring Domains ({len(bl_res['top_domains'])})",
                    "tgt": f"Trang đích ({len(bl_res['top_targets'])})",
                    "anc": f"Anchor & Chi tiết ({len(bl_res['chi_tiet'])})",
                }.get,
                label_visibility="collapsed",
                key=f"bl-sub-tab-{pick_imp['id']}",
            ) or "dom"

            if bl_sub == "err":
                if not bl_res["canh_bao_loi"]:
                    st.success("Không phát hiện backlink nào đang trỏ về trang lỗi 404 / 301 / noindex trên website.")
                else:
                    show_table(
                        pd.DataFrame([
                            {
                                "Trang đích": r["target_path"],
                                "Trạng thái trên site": r["trang_thai_site"],
                                "Số backlink": r["so_link"],
                                "Số domain": r["so_domain"],
                                "Gợi ý xử lý": r["goi_y"],
                            }
                            for r in bl_res["canh_bao_loi"]
                        ]),
                        f"bl-err-{pick_imp['id']}",
                        column_config={"Gợi ý xử lý": st.column_config.TextColumn(width="large")},
                    )
            elif bl_sub == "dom":
                if not bl_res["top_domains"]:
                    st.info("File CSV này không có cột Tên miền nguồn (ví dụ file GSC *Top linked pages* chỉ thống kê theo Trang đích — chuyển sang mục **Trang đích** để xem).")
                else:
                    show_table(
                        pd.DataFrame([
                            {
                                "Tên miền nguồn": r["domain"],
                                "DR": r["dr"] if r["dr"] is not None else None,
                                "Số backlink": r["so_link"],
                                "Dofollow": r["dofollow"],
                                "Nofollow": r["nofollow"],
                                "Số trang đích": r["so_trang_dich"],
                            }
                            for r in bl_res["top_domains"]
                        ]),
                        f"bl-dom-{pick_imp['id']}",
                    )
            elif bl_sub == "tgt":
                if not bl_res["top_targets"]:
                    st.info("File CSV này không có cột URL đích (ví dụ file GSC *Top linking sites* chỉ thống kê theo Tên miền nguồn — chuyển sang mục **Referring Domains** để xem).")
                else:
                    show_table(
                        pd.DataFrame([
                            {
                                "Trang đích": r["target_path"],
                                "Trạng thái trên site": r["trang_thai_site"],
                                "Số backlink": r["so_link"],
                                "Số domain": r["so_domain"],
                                "Dofollow": r["dofollow"],
                                "Anchor phổ biến": r["anchor_chinh"],
                            }
                            for r in bl_res["top_targets"]
                        ]),
                        f"bl-tgt-{pick_imp['id']}",
                    )
            else:
                if bl_res["top_anchors"]:
                    st.markdown("**Phân bổ Anchor Text (Top 30)**")
                    show_table(
                        pd.DataFrame([
                            {
                                "Anchor Text": r["anchor"],
                                "Số backlink": r["so_link"],
                                "Số domain": r["so_domain"],
                                "Tỷ lệ (%)": r["ty_le"],
                            }
                            for r in bl_res["top_anchors"][:30]
                        ]),
                        f"bl-anc-{pick_imp['id']}",
                        hint=False,
                    )
                st.markdown("**Danh sách Backlink chi tiết**")
                fl1, fl2 = st.columns([1.6, 3.0])
                nf_pick = fl1.pills(
                    "Thuộc tính link",
                    ["Tất cả", "Dofollow", "Nofollow"],
                    default="Tất cả",
                    key="bl-det-nf",
                ) or "Tất cả"
                bl_q = fl2.text_input("Tìm theo domain, URL nguồn, URL đích hoặc anchor", key="bl-det-q")
                det_rows = []
                for r in bl_res["chi_tiet"]:
                    if nf_pick == "Dofollow" and r.get("nofollow") != 0:
                        continue
                    if nf_pick == "Nofollow" and r.get("nofollow") != 1:
                        continue
                    if bl_q.strip():
                        hay = f"{r.get('source_domain', '')} {r.get('source_url', '')} {r.get('target_path', '')} {r.get('anchor', '')}".lower()
                        if bl_q.strip().lower() not in hay:
                            continue
                    det_rows.append({
                        "Tên miền nguồn": r.get("source_domain") or "",
                        "URL nguồn": r.get("source_url") or "",
                        "Trang đích": r.get("target_path") or "",
                        "Anchor": r.get("anchor") or "",
                        "DR": r.get("dr"),
                        "Loại": "Dofollow" if r.get("nofollow") == 0 else ("Nofollow" if r.get("nofollow") == 1 else "—"),
                        "Số link": r.get("link_count") or 1,
                        "Phát hiện": r.get("first_seen") or "",
                    })
                show_table(pd.DataFrame(det_rows[:2000]), f"bl-det-{pick_imp['id']}")
    else:
        with st.container(key="loc-lk-b"):
            if la_da_ngon_ngu(cfg, lrun):
                f1, f2 = st.columns([1.2, 4])
                b_lang = f1.pills("Ngôn ngữ", ["vi", "en"], selection_mode="multi", format_func=str.upper, key="lk-b-lang") or []
                b_types = f2.multiselect("Loại trang", LOAI, key="lk-b-type", placeholder="Tất cả loại")
            else:
                b_lang = []
                b_types = st.multiselect("Loại trang", LOAI, key="lk-b-type", placeholder="Tất cả loại")
        huong_dan("**Sức mạnh nội bộ**: kiểu PageRank (trang mạnh nhất = 100). Link trong nội dung tính nặng nhất, khối phụ "
                   "vừa, menu / chân trang nhẹ.")
        show_table(lk.table([r for r in lk_rows if (not b_lang or r["lang"] in b_lang)
                             and (not b_types or r["loai"] in b_types)]), "lk-table", column_config=strength_col)
    if site == "live":
        nguon_dong_cuoi("lk")
