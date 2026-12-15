"""Giao diện mục Tốc độ - Core Web Vitals."""
from ui import bind_ctx, fragment_du_an

def render_toc_do(ctx):
    bind_ctx(globals(), ctx)
    c = cfg.get("cwv") or {}
    src = source_in_use(cfg)
    if site != "live" and src == "pagespeed":
        src = "lighthouse"
    devs = c.get("thiet_bi", ["mobile", "desktop"])
    main_pages = c.get("trang") or cfg["trang_chinh"]
    all_pages = cwv_all_pages(site)
    cur_c, prev_c = cwv_now(site)
    luc = [r["_luc"] for r in (cur_c or {}).get("results", []) if r.get("_luc")]
    tieu_de("Tốc độ – Core Web Vitals",
            ("Nguồn: **PageSpeed Insights của Google** (thêm số người dùng thật khi trang đủ lượt truy cập)."
             if src == "pagespeed" else "Nguồn: **Lighthouse chạy trên máy này** (chỉ số đo thử nghiệm).")
            + "\n\nBảng gộp **lần đo mới nhất của từng trang**: đo trang chính, đo toàn bộ hay đo lại một trang đều "
              "chỉ cập nhật đúng trang đó.\n\nLịch tự động: trang chính **mỗi tuần**, toàn bộ trang **đầu mỗi tháng**.\n\n"
              "Sửa một trang xong → **Đo lại trang này** ở khu Chi tiết bên dưới (hoặc trong Hồ sơ trang).\n\n"
              "Ngưỡng Google: LCP tốt ≤ 2,5 s · CLS tốt ≤ 0,1 · INP tốt ≤ 200 ms (TBT thay INP khi đo thử nghiệm).",
            tom_tat=(f"Nguồn: {'PageSpeed' if src == 'pagespeed' else 'Lighthouse'} · lần đo mới nhất từng trang · "
                     f"mới nhất {ngay_than_thien(max(luc))}, cũ nhất {ngay_than_thien(min(luc))}") if luc else
                    "Chưa đo lần nào")
    with st.container(border=True, key="card-cwv-do"):
        st.markdown("**Đo mới**")
        b1, b2, _ = st.columns([1.3, 1.5, 2.2], vertical_alignment="center")
        n1, n2 = len(main_pages) * len(devs), len(all_pages) * len(devs)
        if b1.button(f"Đo {len(main_pages)} trang chính", type="primary", width="stretch",
                     help=f"{n1} lượt đo, khoảng {max(1, n1 * 20 // 60)} phút"):
            run_id, _, _ = do_cwv(site)
            cwv_view.clear()
            st.rerun()
        if b2.button(f"Đo toàn bộ {len(all_pages)} trang", width="stretch", disabled=not all_pages,
                     help=f"Mọi trang index được của lần quét toàn bộ gần nhất – {n2} lượt, khoảng "
                          f"{max(1, n2 * 20 // 60)} phút. Phải giữ cửa sổ này mở tới khi xong."):
            run_id, _, _ = do_cwv(site, pages=all_pages)
            cwv_view.clear()
            st.rerun()

    if not cur_c:
        st.info("Chưa có lần đo nào.")
        st.stop()
    issues = vd.loc(cwv_issues(cur_c, prev_c))
    measured = {r["path"] for r in cur_c["results"]}
    miss = [p for p in all_pages if p not in measured]
    ok = [r for r in cur_c["results"] if "loi" not in r]
    # ---- Số chính: mỗi thiết bị một khung 3 số (xếp theo chỉ số TỆ NHẤT của mỗi trang)
    dcols = st.columns(len(devs))
    for col, device in zip(dcols, devs):
        rows = [r for r in ok if r["thiet_bi"] == device]
        with col.container(border=True, key=f"card-cwv-tb-{device}"):
            st.markdown(f"**{THIET_BI[device]}** · {len(rows)} trang")
            if not rows:
                st.caption("Chưa đo.")
                continue
            cnt = Counter(worst_rating(r) for r in rows)
            m = st.columns(3)
            m[0].metric("Kém", cnt.get("kem", 0), help="Số trang có ít nhất một chỉ số ở mức Kém.")
            m[1].metric("Cần cải thiện", cnt.get("can_cai_thien", 0))
            m[2].metric("Điểm thấp nhất", min(r["score"] for r in rows))
    if miss:
        st.caption(f"{len(miss)} trang index được chưa đo lần nào – bấm **Đo toàn bộ** hoặc chờ lịch tháng.")

    # ---- Việc cần xử lý
    tieu_de(f"Việc cần xử lý ({len(issues)})", sub=True,
            guide="Vấn đề tốc độ của lần đo mới nhất từng trang. Mỗi dòng có gợi ý cải thiện theo đúng chỉ số bị chậm.")
    show_issues(issues, "cwv", default_levels=("loi", "canh_bao"))

    # ---- Chỉ số từng trang
    tieu_de("Chỉ số từng trang", sub=True, tom_tat="Bấm một dòng để xem đủ chỉ số và gợi ý.")
    with st.container(key="loc-cwv"):
        if DA_NGON_NGU:
            f1, f2, f3, f4 = st.columns([2.2, 1.2, 1.6, 2.6])
            cf_loai = f1.multiselect("Loại trang", LOAI, key="cwv-loai", placeholder="Tất cả loại")
            cf_lang = f2.pills("Ngôn ngữ", ["vi", "en"], selection_mode="multi", format_func=str.upper, key="cwv-lang") or []
            cf_dev = f3.pills("Thiết bị", devs, selection_mode="multi", format_func=THIET_BI.get, key="cwv-dev") or []
            cf_rate = f4.pills("Đánh giá", ["kem", "can_cai_thien", "tot"], selection_mode="multi", wrap=True,
                               format_func=DANH_GIA.get, key="cwv-rate") or []
        else:
            f1, f3, f4 = st.columns([2.4, 1.8, 2.8])
            cf_loai = f1.multiselect("Loại trang", LOAI, key="cwv-loai", placeholder="Tất cả loại")
            cf_lang = []
            cf_dev = f3.pills("Thiết bị", devs, selection_mode="multi", format_func=THIET_BI.get, key="cwv-dev") or []
            cf_rate = f4.pills("Đánh giá", ["kem", "can_cai_thien", "tot"], selection_mode="multi", wrap=True,
                               format_func=DANH_GIA.get, key="cwv-rate") or []
        cf_q = st.text_input("Tìm URL", key="cwv-q", placeholder="Dán URL đầy đủ hoặc gõ một phần đường dẫn, vd. bang-gia")
    cf_qp = chuan_url_tim(cf_q)
    res_f = [r for r in cur_c["results"]
             if (not cf_loai or loai_trang(r["path"]) in cf_loai) and (not cf_lang or ngon_ngu(r["path"]) in cf_lang)
             and (not cf_dev or r["thiet_bi"] in cf_dev) and (not cf_qp or cf_qp.lower() in r["path"].lower())
             and (not cf_rate or ("loi" not in r and worst_rating(r) in cf_rate))]

    def _cwv_fmt_fn(m):
        def _f(v):
            if v is None or pd.isna(v):
                return "–"
            rt = rate(m, v)
            return fmt(m, v) + (f"  {DANH_GIA[rt]}" if rt else "")
        return _f

    cwv_rows, cwv_fmt_map = [], {}
    has_luc = any(r.get("_luc") for r in res_f)
    has_field = any(r.get("thuc_te_trang") for r in res_f if "loi" not in r)
    if has_luc:
        cwv_fmt_map["Đo lúc"] = lambda v: "–" if v is None or pd.isna(v) else datetime.fromtimestamp(v).strftime("%d/%m/%Y %H:%M")
    for m in ("score", "lcp", "cls", "tbt", "fcp", "ttfb"):
        cwv_fmt_map[TEN_CHI_SO[m]] = _cwv_fmt_fn(m)
    if has_field:
        for m in ("lcp", "inp", "cls"):
            cwv_fmt_map[f"Thật – {m.upper()}"] = _cwv_fmt_fn(m)
    for r in res_f:
        field = r.get("thuc_te_trang") or {}
        row = {"URL": r["path"], "Thiết bị": THIET_BI[r["thiet_bi"]]}
        if has_luc:
            try:
                row["Đo lúc"] = datetime.fromisoformat(r["_luc"]).timestamp() if r.get("_luc") else None
            except ValueError:
                row["Đo lúc"] = None
        if "loi" in r:
            row["Ghi chú"] = r["loi"]
        else:
            for m in ("score", "lcp", "cls", "tbt", "fcp", "ttfb"):
                row[TEN_CHI_SO[m]] = r.get(m)
            if has_field:
                for m in ("lcp", "inp", "cls"):
                    row[f"Thật – {m.upper()}"] = field.get(m)
            row["Gợi ý cải thiện"] = "\n".join(f"{t['tieu_de']} {t['gia_tri']}".strip() for t in r.get("goi_y", []))
        cwv_rows.append(row)
    tdf = so_hoa(pd.DataFrame(cwv_rows), list(cwv_fmt_map)) if cwv_rows else pd.DataFrame()
    st.caption(f"Đang hiện **{len(res_f)}** / {len(cur_c['results'])} lượt đo (trang × thiết bị)")
    show_table(tdf, "cwv", column_config={"Gợi ý cải thiện": st.column_config.TextColumn(width="large")},
               empty="Không có trang nào khớp bộ lọc.", hint=False, format_map=cwv_fmt_map)

    # ---- Chi tiết một trang
    tieu_de("Chi tiết & lịch sử một trang", sub=True)
    with st.container(key="loc-cwv-1"):
        paths = sorted({r["path"] for r in cur_c["results"]} | set(all_pages), key=lambda x: (LOAI.index(loai_trang(x)), x))
        p_pick = chon_url_co_loc("Trang", paths, "cwv-pick", allow_empty=False)
        d2, d3 = st.columns([2, 1.4], vertical_alignment="bottom")
        dev_pick = d2.segmented_control("Thiết bị", devs, format_func=THIET_BI.get, key="cwv-dev-pick",
                                        default=devs[0]) or devs[0]
        if d3.button("Đo lại trang này", width="stretch", help="Đo riêng trang này (mọi thiết bị) – khoảng 1 phút"):
            do_cwv(site, pages=[p_pick])
            cwv_view.clear()
            st.rerun()
    cwv_detail(site, p_pick, dev_pick, cur_c, src)

    c_dl1, c_dl2 = st.columns([2, 2.2])
    c_dl1.download_button("Tải Excel (lần đo mới nhất từng trang)",
                          export_cwv(cur_c, issues).read_bytes(), file_name=f"cwv-{site}-{datetime.now():%Y%m%d-%H%M}.xlsx",
                          mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    with c_dl2:
        thanh_xuat_nhanh_trang("toc_do", "cwv-xbc")
    if site == "live":
        nguon_dong_cuoi("cwv")
