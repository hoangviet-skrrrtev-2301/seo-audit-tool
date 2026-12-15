"""Giao diện mục Tổng quan & Quét và lịch sử."""
from ui import bind_ctx, fragment_du_an

def render_tong_quan(ctx):
    bind_ctx(globals(), ctx)
    from seo import tong_quan as tq
    sc = tq.so_chinh()
    full_runs = [r for r in runs if r["mode"] == "full"]
    last = full_runs[0] if full_runs else None
    prev = full_runs[1] if len(full_runs) > 1 else None

    def _k(a, b):
        return f"{a:%d/%m} – {b:%d/%m}"

    g, a = sc["gsc"], sc["ga4"]
    tieu_de("Tổng quan", "**Hàng số chính** – 7 ngày gần nhất so 7 ngày trước:\n"
                         "- Lượt nhấp, Vị trí TB: **Search Console**, chỉ tính ngày đã đủ số liệu (Google trễ 2–3 ngày).\n"
                         "- Sự kiện chính: **GA4** (cta_click, mọi nguồn khách) tới hôm qua.\n"
                         "- Lỗi website: **Quét website** + **PageSpeed**, so lần quét trước.\n"
                         "- Tốc độ: số trang **Kém** trên điện thoại (lần đo mới nhất từng trang).\n\n"
                         "**Việc cần xử lý**: bấm tên vấn đề để xem vì sao, cách sửa, danh sách URL.\n\n"
                         "**Nguồn dữ liệu** (cuối trang): chấm màu cho biết mỗi nguồn còn mới không – bấm để mở.\n\n"
            + HD_NGUON,
            tom_tat=" · ".join(x for x in (
                f"Google: {_k(*g['ky'])}" if g else "",
                f"GA4: {_k(*a['ky'])}" if a else "",
                f"Quét website: {ngay_than_thien(last['started'])}" if last else "") if x))

    # ---- Khu 2: số chính
    types, cur_iss, prev_iss = ([], [], None)
    run = prun = None
    if last:
        run = cached_run(last["id"])
        prun = cached_run(prev["id"]) if prev else None
        types, cur_iss, prev_iss = issue_types(run, prun)
    dc, dp = (vd.dem_muc(cur_iss) if last else None), (vd.dem_muc(prev_iss) if prev_iss is not None else None)
    c0, _ = cwv_now(site)
    kem = sorted({r["path"] for r in ((c0 or {}).get("results") or [])
                  if r.get("thiet_bi") == "mobile" and "loi" not in r and worst_rating(r) == "kem"})
    m = st.columns(5)
    if g:
        m[0].metric("Lượt nhấp Google", g["cur"]["clicks"],
                    delta=doi(g["cur"]["clicks"], g["prev"]["clicks"]) if g["prev"] else None,
                    help=f"Search Console {_k(*g['ky'])} so {_k(*g['ky_truoc'])}.")
        vt_metric(m[1], "Vị trí TB", _vt(g["cur"]["position"]), g["cur"]["position"],
                  g["prev"]["position"] if g["prev"] else None,
                  help=f"Search Console {_k(*g['ky'])} so {_k(*g['ky_truoc'])}. " + VT_HELP)
    else:
        m[0].metric("Lượt nhấp Google", "–", help="Chưa có dữ liệu Search Console.")
        m[1].metric("Vị trí TB", "–")
    if a:
        m[2].metric("Sự kiện chính", a["cur"]["su_kien"],
                    delta=doi(a["cur"]["su_kien"], a["prev"]["su_kien"]) if a["prev"] else None,
                    help=f"GA4 {_k(*a['ky'])} – số lần khách bấm cta_click, mọi nguồn khách."
                         + ("" if a["prev"] else f" Chưa so được: sự kiện chính có từ "
                            f"{(a['su_kien_tu'] or '')[8:]}/{(a['su_kien_tu'] or '')[5:7]}."))
    else:
        m[2].metric("Sự kiện chính", "–", help="Chưa có dữ liệu GA4.")
    if dc:
        d_loi = (dc["loi"] - dp["loi"]) if dp else None
        m[3].metric("Lỗi website", dc["loi"], delta=d_loi or None, delta_color="inverse",
                    help=f"🔴 lỗi trên website (quét + tốc độ). Ngoài ra 🟡 {dc['canh_bao']} cảnh báo · "
                         f"🔵 {dc['thong_tin']} ghi nhận. Mũi tên đỏ = tăng so lần quét trước.")
    else:
        m[3].metric("Lỗi website", "–", help="Chưa có lần quét toàn site.")
    m[4].metric("Trang tốc độ Kém", len(kem) if c0 else "–",
                help="Trên điện thoại, lần đo mới nhất từng trang: " + (", ".join(kem) if kem else "không có trang Kém."))

    if not last:
        st.info("Chưa có lần quét toàn site – bấm nút dưới để quét lần đầu (3–5 phút).")
        st.button("Quét website ngay", type="primary", on_click=goto, args=("🔍 Quét & lịch sử",))
    else:
        # Lần kiểm tra nhanh mới hơn lần quét toàn bộ → báo riêng
        if runs[0]["mode"] in ("nhanh", "url") and len(runs) > 1:
            quick, before = runs[0], runs[1]
            changes, moi, _ = compare_runs(before["id"], quick["id"])
            serious = [c for c in changes if c["muc_do"] == "nghiem_trong"]
            with st.container(border=True, key="card-quick"):
                st.markdown(f"**Kiểm tra nhanh gần nhất:** {md_escape(ten_ban_quet(quick, ngan=True))}  \n"
                            f"so với {md_escape(ten_ban_quet(before, ngan=True))}")
                if serious or moi:
                    st.error(f"{len(serious)} thay đổi nghiêm trọng · {len(moi)} vấn đề mới")
                    if serious:
                        show_table(changes_table(serious), "quick-serious")
                    if moi:
                        show_table(issues_table(moi), "quick-moi")
                else:
                    st.success(f"Không có thay đổi nghiêm trọng hay vấn đề mới ({len(changes)} thay đổi nhỏ).")

        # ---- Khu 3: việc cần xử lý
        tieu_de("Việc cần xử lý", sub=True,
                guide="Mỗi dòng là một loại vấn đề · số URL · ▲ / ▼ so với lần quét trước.\n\n"
                      "**Bấm tên vấn đề** để mở báo cáo nhanh: vì sao quan trọng, cách sửa, danh sách URL, tải Excel, "
                      "chấp nhận / bỏ qua.",
                tom_tat=f"Bản quét {ten_ban_quet(last, ngan=True)}"
                        + (f"  ·  so với {ten_ban_quet(prev, ngan=True)}" if prev else ""))
        with st.container(key="loc-ov"):
            f1, f2 = st.columns([1.1, 2])
            lv_pick = f1.pills("Mức độ", list(MUC_ICON), selection_mode="multi", default=["loi", "canh_bao"], wrap=True,
                               format_func=lambda x: f"{MUC_DO_TEN[x]} ({len([t for t in types if t['so_url'] and t['muc_do'] == x])})",
                               key="ov-lv") or list(MUC_ICON)
            gr_pick = f2.pills("Nhóm (bỏ trống = tất cả)", vd.NHOM_LON, selection_mode="multi", key="ov-gr", wrap=True,
                               format_func=lambda g_: f"{vd.NHOM_ICON[g_]} {g_}") or None
        show_t = [t for t in types if (t["muc_do"] in lv_pick and t["so_url"]) or (not t["so_url"] and t["het"])]
        render_types(show_t, "ov", nguon=f"bản quét {ten_ban_quet(last, ngan=True)}", groups=gr_pick)

        # ---- Cảnh báo Suy giảm nội dung (Content Decay) trên Tổng quan
        if g:
            _ov_decay = cached_decay(14, "", run["id"] if run else 0, not tam_gac_en(cfg, run))
            if _ov_decay.get("trang"):
                with st.container(border=True, key="card-ov-decay"):
                    dc1, dc2 = st.columns([4.2, 1.4], vertical_alignment="center")
                    dc1.markdown(
                        f"**Cảnh báo Suy giảm nội dung (Content Decay): {len(_ov_decay['trang'])} trang**  \n"
                        + " · ".join(f"`{r['path']}` ({r['xu_huong_nhap']})" for r in _ov_decay["trang"][:4])
                    )
                    if dc2.button("Xem Suy giảm", width="stretch", key="ov-goto-decay"):
                        st.session_state["_goto_pending"] = ("📈 Search Console & GA4", {"gsc-tab__chuyen": f"Suy giảm ({len(_ov_decay['trang'])})"})
                        st.rerun()

        # ---- Khu 4: chi tiết
        tieu_de("So với lần quét trước", sub=True)
        if prev:
            changes, moi, het = compare_runs(prev["id"], last["id"])
            serious = [c for c in changes if c["muc_do"] == "nghiem_trong"]
            c1, c2 = st.columns([4, 1.4], vertical_alignment="center")
            c1.markdown(f"**{len(changes)}** thay đổi trên trang" + (f" (**🔴 {len(serious)} nghiêm trọng**)" if serious else "")
                        + f"  \n**{len([t for t in types if t['moi']])}** loại vấn đề có URL mới · "
                          f"**{len([t for t in types if t['het']])}** loại đã hết")
            c2.button("Xem so sánh", width="stretch", on_click=goto, args=("🔄 So sánh 2 lần quét",))
        else:
            st.caption("Chưa có lần quét trước để so.")
        b1, b2, b3 = st.columns([1.4, 1.4, 2.2])
        name, data = excel_bytes(last["id"], prev["id"] if prev else None)
        b1.download_button("Tải Excel bản quét", data, file_name=name, width="stretch",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        b2.button("Quét mới / lịch sử", width="stretch", on_click=goto, args=("🔍 Quét & lịch sử",))
        with b3:
            thanh_xuat_nhanh_trang("tong_quan", "ov-xbc")
        if site == "live":
            with st.expander("Lịch tự động – lần chạy gần nhất"):
                auto_panel("auto-ov")

    # ---- Dòng nguồn dữ liệu (thu gọn, bấm được)
    if site == "live":
        nguon_dong_cuoi("ov")


def render_quet_lich_su(ctx):
    bind_ctx(globals(), ctx)
    _info = task_info() if site == "live" else None
    _lich_qls = tu_dong.get_lich_config(cfg)
    tieu_de("Quét & lịch sử", "Công cụ **chỉ đọc** website (tải từng trang như Google), không sửa gì trên server.\n\n"
                               "- **Quét toàn bộ site**: mọi URL trong sitemap + URL tìm thấy qua link.\n"
                               "- **Phạm vi kiểm tra linh hoạt (tái sử dụng bất kỳ lúc nào)**: Chọn **Quét nhanh cấu trúc & nội dung** "
                               "khi cần soát nhanh toàn site về HTML, Title, Meta, H1, Schema, Link nội bộ & lỗi 404 (chỉ ~1 phút — dùng cả cho lần quét đầu trên site lớn lẫn sau mỗi đợt đăng bài / sửa cấu trúc); "
                               "các hạng mục nặng hơn (**Ảnh**, **Link ra ngoài**) có thể bấm **Quét bổ sung** ngay trên bản quét đó bất kỳ lúc nào.\n"
                               "- **Kiểm tra nhanh**: chỉ các trang chính, dùng ngay sau khi upload.\n"
                               "- **Quét danh sách URL**: tối đa 50 URL vừa sửa.\n\n"
                               "Mỗi lần quét lưu thành một **bản** trong Lịch sử. Ghi chú giúp nhớ bản đó quét sau việc "
                               "gì, và bản có ghi chú không bị tự dọn.\n\n" + HD_NGUON,
            tom_tat=" · ".join(x for x in (
                f"Bản mới nhất: {ten_ban_quet(runs[0], ngan=True)}" if runs else "Chưa có bản quét nào",
                f"Lịch dự án: {tu_dong.nhan_lich_ngan(cfg)}",
                f"Lịch Windows lần tới: {fmt_time(_info['lan_sau'])}" if (_info and _info.get("lan_sau") and _lich_qls["che_do"] != "tat") else "") if x))
    q_cfg_cur = cfg.get("quet") or {}
    is_first_scan = len(runs) == 0
    with st.container(border=True, key="card-scan"):
        st.markdown("**Quét mới**")
        # Tuỳ chọn phạm vi kiểm tra — tái sử dụng được cho mọi lần quét khi cần rà nhanh cấu trúc/on-page/404 toàn site
        opt_presets = [
            "Quét nhanh cấu trúc & nội dung (bỏ Ảnh & Link ngoài)",
            "Đầy đủ tất cả hạng mục",
            "Tuỳ chỉnh từng phần",
        ]
        def_preset = opt_presets[0] if is_first_scan else opt_presets[1]
        if st.session_state.get("scan-preset") not in opt_presets:
            st.session_state["scan-preset"] = def_preset
        sel_preset = st.pills(
            "Phạm vi kiểm tra khi quét",
            opt_presets,
            selection_mode="single",
            wrap=True,
            key="scan-preset",
            help="Dùng lại được mọi lúc: Trang HTML, Title, Meta, H1, Canonical, Schema, Hreflang, Liên kết nội bộ & lỗi 404 luôn được quét đầy đủ. Chế độ nhanh tạm bỏ đo dung lượng Ảnh & Link ngoài để xong nhanh gấp 3–4 lần (vẫn có thể bấm Quét bổ sung sau).",
        ) or def_preset
        if sel_preset == opt_presets[0]:
            scan_opts = {
                "tim_them_theo_link_noi_bo": bool(q_cfg_cur.get("tim_them_theo_link_noi_bo", True)),
                "kiem_tra_anh": False,
                "kiem_tra_tai_nguyen": True,
                "kiem_tra_link_ngoai": False,
            }
            st.caption("Chế độ nhanh (dùng cho lần đầu quét site lớn hoặc sau mỗi đợt đăng bài / sửa cấu trúc): Quét đầy đủ HTML, On-page, Schema, Liên kết nội bộ, lỗi 404 & CSS/JS · Tạm bỏ Ảnh & Link ngoài (có thể bấm **Quét bổ sung** bất kỳ lúc nào).")
        elif sel_preset == opt_presets[1]:
            scan_opts = {
                "tim_them_theo_link_noi_bo": bool(q_cfg_cur.get("tim_them_theo_link_noi_bo", True)),
                "kiem_tra_anh": True,
                "kiem_tra_tai_nguyen": True,
                "kiem_tra_link_ngoai": True,
            }
        else:
            oc1, oc2, oc3, oc4 = st.columns(4)
            o_disc = oc1.checkbox("Dò thêm trang theo link nội bộ", value=bool(q_cfg_cur.get("tim_them_theo_link_noi_bo", True)), key="sc-opt-disc")
            o_img = oc2.checkbox("Kiểm tra dung lượng & lỗi Ảnh (tốn thời gian nhất)", value=not is_first_scan and bool(q_cfg_cur.get("kiem_tra_anh", True)), key="sc-opt-img")
            o_res = oc3.checkbox("Kiểm tra file CSS / JS", value=bool(q_cfg_cur.get("kiem_tra_tai_nguyen", True)), key="sc-opt-res")
            o_ext = oc4.checkbox("Kiểm tra link ra ngoài", value=not is_first_scan and bool(q_cfg_cur.get("kiem_tra_link_ngoai", True)), key="sc-opt-ext")
            scan_opts = {
                "tim_them_theo_link_noi_bo": o_disc,
                "kiem_tra_anh": o_img,
                "kiem_tra_tai_nguyen": o_res,
                "kiem_tra_link_ngoai": o_ext,
            }
            skipped_lbl = [lbl for k_, lbl in [("kiem_tra_anh", "Ảnh"), ("kiem_tra_tai_nguyen", "CSS/JS"), ("kiem_tra_link_ngoai", "Link ngoài")] if not scan_opts[k_]]
            if skipped_lbl:
                st.caption(f"Đang tạm bỏ qua: **{', '.join(skipped_lbl)}** — sau khi quét xong sẽ có nút **Quét bổ sung** để kiểm tra nốt bất kỳ lúc nào.")

        b1, b2, b3 = st.columns([1.15, 1.05, 1.8])
        note = b3.text_input("Ghi chú cho lần quét (tuỳ chọn)", key="scan-note", label_visibility="collapsed",
                             placeholder="Ghi chú (tuỳ chọn), vd. sau upload bảng giá")
        if b1.button("Quét toàn bộ site", type="primary", width="stretch",
                     help="Quét mọi URL trong sitemap (+ link nội bộ nếu bật) theo phạm vi đã chọn ở trên"):
            run_id, _, _ = do_scan(site, "full", ghi_chu=note, tuy_chon=scan_opts)
            cached_decay.clear()
            cached_phan_tich_cum.clear()
            st.toast(f"Đã quét xong (lần #{run_id}) – xem Tổng quan / Vấn đề")
            st.rerun()
        if b2.button("Kiểm tra nhanh (trang chính)", width="stretch",
                     help="Dùng sau khi upload: chỉ quét các trang chính trong cau-hinh.yaml rồi so với lần quét trước"):
            run_id, _, _ = do_scan(site, "nhanh", ghi_chu=note, tuy_chon=scan_opts)
            st.toast(f"Đã kiểm tra xong (lần #{run_id})")
            st.rerun()

    # Khung nhắc & nút Quét bổ sung ngay nếu bản quét mới nhất còn hạng mục chưa kiểm tra
    TEN_PHAN_BS = {"anh": "Ảnh (lỗi 404 & dung lượng)", "tai_nguyen": "File CSS / JS", "link_ngoai": "Link ra ngoài"}
    if runs:
        latest_r_full = cached_run(runs[0]["id"])
        tt_latest = trang_thai_phan_quet(latest_r_full)
        if tt_latest["con_thieu"]:
            with st.container(border=True, key="card-scan-bosung"):
                bs1, bs2 = st.columns([2.6, 1.4], vertical_alignment="center")
                thieu_str = ", ".join(TEN_PHAN_BS[m] for m in tt_latest["con_thieu"])
                bs1.markdown(
                    f"**Bổ sung hạng mục chưa quét cho bản mới nhất (#{runs[0]['id']} · {ngay_than_thien(runs[0]['started'])})**  \n"
                    f"<span class='hdr-muted'>Bản quét này chưa kiểm tra: <b>{html_escape(thieu_str)}</b>. "
                    f"Bạn có thể quét bổ sung ngay vào đúng bản #{runs[0]['id']} mà không cần tải lại các trang HTML.</span>",
                    unsafe_allow_html=True,
                )
                pick_bs = bs1.pills(
                    "Chọn phần muốn quét bổ sung",
                    tt_latest["con_thieu"],
                    default=tt_latest["con_thieu"],
                    selection_mode="multi",
                    format_func=TEN_PHAN_BS.get,
                    key=f"bs-pills-{runs[0]['id']}",
                ) or []
                if bs2.button("Quét bổ sung ngay", type="primary", width="stretch", disabled=not pick_bs, key=f"bs-btn-{runs[0]['id']}"):
                    do_scan_bo_sung(runs[0]["id"], cac_phan=pick_bs)
                    cached_decay.clear()
                    cached_phan_tich_cum.clear()
                    st.toast(f"Đã quét bổ sung xong cho bản #{runs[0]['id']}!")
                    st.rerun()
    with st.expander("Quét danh sách URL – sau khi sửa vài trang"):
        huong_dan("Dán tối đa 50 URL (mỗi dòng một URL hoặc đường dẫn /…). Công cụ quét riêng các trang này, lưu thành "
                   "một bản quét kiểu **Danh sách URL** trong lịch sử, so với lần quét toàn bộ gần nhất và **tự động cập nhật "
                   "trạng thái mới nhất của các URL này vào bản quét toàn site hiện tại & Báo cáo Ngày**.")
        ltxt = st.text_area("Danh sách URL", key="scan-list", height=120, label_visibility="collapsed",
                            placeholder=f"{ACTIVE_BASE}/bang-gia/\n/blog/bai-vua-sua/")
        l_ok, l_bad = parse_url_list(ltxt or "", cfg["sites"][site]["base"])
        if l_bad:
            st.warning(f"Bỏ qua {len(l_bad)} dòng không thuộc website đang chọn: " + ", ".join(l_bad[:5]))
        if st.button(f"Quét {min(len(l_ok), 50)} URL", disabled=not l_ok, key="scan-list-btn"):
            base_ = cfg["sites"][site]["base"].rstrip("/")
            lfull_before = next((r for r in runs if r["mode"] == "full"), None)
            rid_, lrun_new, _ = do_scan(site, "url", urls=[base_ + x for x in l_ok[:50]], ghi_chu=note, cap_nhat_full=False)
            if lfull_before:
                ch_, moi_, het_ = compare_runs(lfull_before["id"], rid_)
                st.session_state["scan-list-diff"] = {
                    "rid": rid_,
                    "full_id": lfull_before["id"],
                    "ch": ch_,
                    "moi": moi_,
                    "het": het_,
                }
                cap_nhat_url_vao_ban_quet_full(site, lrun_new, target_run_id=lfull_before["id"])
                cached_run.clear()
                run_counts.clear()
            st.session_state["scan-list-res"] = rid_
            st.toast(f"Đã quét & cập nhật trạng thái mới nhất cho {min(len(l_ok), 50)} URL (lần #{rid_})")
            st.rerun()
        lres = st.session_state.get("scan-list-res")
        lfull = next((r for r in runs if r["mode"] == "full" and (not lres or r["id"] < lres)), None)
        if lres and lfull and any(r["id"] == lres for r in runs):
            saved_diff = st.session_state.get("scan-list-diff")
            if saved_diff and saved_diff.get("rid") == lres:
                ch_, moi_, het_ = saved_diff["ch"], saved_diff["moi"], saved_diff["het"]
            else:
                ch_, moi_, het_ = compare_runs(lfull["id"], lres)
            _lr_meta = next(r for r in runs if r["id"] == lres)
            st.markdown(f"**Kết quả:** {md_escape(ten_ban_quet(_lr_meta, ngan=True))}  \n"
                        f"so với {md_escape(ten_ban_quet(lfull, ngan=True))} · **Đã cập nhật trạng thái mới vào bản quét #{lfull['id']} & Báo cáo Ngày**  \n"
                        f"{len(ch_)} thay đổi · {len(moi_)} vấn đề mới · {len(het_)} vấn đề đã hết")
            if ch_:
                show_table(changes_table(ch_), "scan-list-ch", hint=False)
            if moi_:
                show_table(issues_table(moi_), "scan-list-moi", hint=False)
            st.button("Xem mọi vấn đề của lần quét này", on_click=goto, args=("🧩 Vấn đề",),
                      kwargs={"vd-run": lres}, key="scan-list-goto")
    pol = cfg.get("luu_tru") or {}
    neo("neo-lich-su-quet")
    tieu_de("Lịch sử quét", sub=True, guide="Mỗi lần quét là **một bản**, không ghi đè bản cũ. Tổng quan luôn so **bản toàn "
               "site mới nhất** với **bản toàn site ngay trước nó**.\n\n"
               f"Tự dọn: giữ mọi bản trong {pol.get('giu_moi_ban_ngay', 30)} ngày; cũ hơn thì "
               f"{dict(tuan='mỗi tuần giữ 1 bản', thang='mỗi tháng giữ 1 bản', tat_ca='không xoá').get(pol.get('sau_do', 'tuan'))}; "
               "luôn giữ bản có ghi chú và 2 bản mới nhất.\n\n**Tick ô đầu dòng** để xem vấn đề / ghi chú / xoá.",
            tom_tat="Tick ô đầu dòng để xem vấn đề, ghi chú hoặc xoá bản quét.")
    if not runs:
        st.info("Chưa có lần quét nào.")
        st.stop()
    def _nhan_pham_vi_run(r_row):
        try:
            mj = json.loads(r_row.get("meta_json") or "{}")
        except (TypeError, ValueError):
            mj = {}
        dq = mj.get("da_quet")
        if not isinstance(dq, dict):
            return "Đầy đủ"
        mode_r = r_row.get("mode", "full")
        thieu = []
        if not dq.get("anh", True):
            thieu.append("Ảnh")
        if mode_r in ("full", "nhanh") and not dq.get("tai_nguyen", True):
            thieu.append("CSS/JS")
        if mode_r == "full" and not dq.get("link_ngoai", True):
            thieu.append("Link ngoài")
        return "Đầy đủ" if not thieu else f"Chưa quét: {', '.join(thieu)}"

    hcnt = {r["id"]: run_counts(r["id"]) for r in runs}
    hdf = pd.DataFrame([{
        "Bản quét": ngay_than_thien(r["started"]), "Ai chạy": {"tu_dong": "Tự động", "thu_cong": "Bấm tay"}.get(
            r.get("nguon"), ""),
        "Kiểu": {"full": "Toàn site", "nhanh": "Kiểm tra nhanh", "url": "Danh sách URL"}.get(r["mode"], r["mode"]),
        "Phạm vi": _nhan_pham_vi_run(r),
        "URL": r["n_pages"],
        "🔴 Lỗi": hcnt[r["id"]]["loi"], "🟡 Cảnh báo": hcnt[r["id"]]["canh_bao"],
        "🔵 Ghi nhận": hcnt[r["id"]]["thong_tin"],
        "Ghi chú": r.get("ghi_chu") or "", "Số": f"#{r['id']}",
    } for r in runs])
    ev = st.dataframe(hdf, hide_index=True, width="stretch", on_select="rerun", selection_mode="multi-row",
                      key="hist-tbl", height=min(40 + 35 * len(hdf), 460))
    sel = [runs[i] for i in (getattr(getattr(ev, "selection", None), "rows", None) or []) if i < len(runs)]
    if sel:
        with st.container(border=True, key="card-hist-act"):
            st.markdown(f"**Đã chọn {len(sel)} bản:**  \n" + "  \n".join(md_escape(ten_ban_quet(r, ngan=True)) for r in sel))
            a1, a2, a3 = st.columns([1.3, 1.3, 2.4])
            if len(sel) == 1:
                a1.button("Xem vấn đề bản này", width="stretch", on_click=goto,
                          args=("🧩 Vấn đề",), kwargs={"vd-run": sel[0]["id"]})
                sel_run_full = cached_run(sel[0]["id"])
                tt_sel = trang_thai_phan_quet(sel_run_full)
                if tt_sel["con_thieu"]:
                    thieu_sel_lbl = ", ".join(TEN_PHAN_BS[m] for m in tt_sel["con_thieu"])
                    if a1.button(f"Quét bổ sung ({len(tt_sel['con_thieu'])} phần)", width="stretch", key=f"hist-bs-{sel[0]['id']}",
                                 help=f"Quét bổ sung: {thieu_sel_lbl}"):
                        do_scan_bo_sung(sel[0]["id"], cac_phan=tt_sel["con_thieu"])
                        cached_decay.clear()
                        cached_phan_tich_cum.clear()
                        st.toast(f"Đã quét bổ sung xong cho bản #{sel[0]['id']}!")
                        st.rerun()
                with a3:
                    txt = st.text_input("Ghi chú (để trống = bỏ ghi chú; bản có ghi chú không bị tự dọn)",
                                        value=sel[0].get("ghi_chu") or "", key=f"note-{sel[0]['id']}")
                    if st.button("Lưu ghi chú", key="note-save"):
                        store.set_note(sel[0]["id"], txt)
                        cached_run.clear()
                        st.rerun()
            sure = a2.checkbox(f"Chắc chắn xoá {len(sel)} bản", key="del-sure")
            if a2.button(f"Xoá {len(sel)} bản", type="primary", disabled=not sure, width="stretch"):
                store.delete_runs([r["id"] for r in sel])
                cached_run.clear()
                run_counts.clear()
                cached_decay.clear()
                cached_phan_tich_cum.clear()
                st.session_state.pop("del-sure", None)
                st.toast(f"Đã xoá {len(sel)} lần quét")
                st.rerun()
    with st.expander("Dọn theo quy tắc lưu trữ & Thu gọn dung lượng cơ sở dữ liệu"):
        plan = store.prune_plan(pol)
        db_st = store.db_storage_stats(pol)
        keep_src_d = int(pol.get("giu_ma_nguon_ngay", 10) or 10)
        st.caption(
            f"Dung lượng `seo.db` hiện tại: **{db_st['total_mb']:.1f} MB** · "
            f"Mã HTML & văn bản thô đang giữ ở **{db_st['src_runs']}** bản quét (**{db_st['src_mb']:.1f} MB**, quy tắc: giữ **{keep_src_d} ngày** gần nhất) · "
            f"Có thể giải phóng khoảng **~{db_st['estimated_save_mb']:.1f} MB**."
        )
        if not plan and db_st["estimated_save_mb"] < 0.5:
            st.success("Cơ sở dữ liệu đang gọn nhẹ, không có bản quét hay vùng trống dư thừa nào cần dọn.")
        else:
            if plan:
                st.markdown(f"Theo quy tắc, **{len(plan)} bản quét cũ** sẽ bị xoá:")
                st.markdown("\n".join(f"- {md_escape(run_label(r))}" for r in plan[:50]))
            if db_st["cleanable_src_runs"]:
                st.markdown(
                    f"Có **{db_st['cleanable_src_runs']} bản quét cũ (> {keep_src_d} ngày)** có thể dọn bớt mã HTML thô "
                    "(vẫn giữ nguyên 100% lịch sử vấn đề, chỉ số trang, báo cáo và so sánh thay đổi)."
                )
            if st.button("Dọn lưu trữ & Thu gọn dung lượng DB ngay", type="primary", key="qls-compact-db-btn"):
                res_cp = store.compact_db(pol, delete_old_runs=True, run_vacuum=True)
                cached_run.clear()
                run_counts.clear()
                cached_decay.clear()
                cached_phan_tich_cum.clear()
                st.toast(
                    f"Đã thu gọn DB: {res_cp['before_mb']:.1f} MB → {res_cp['after_mb']:.1f} MB "
                    f"(giảm {res_cp['saved_mb']:.1f} MB)"
                )
                st.rerun()
    if site == "live":
        tieu_de("Lịch tự động", sub=True, guide="Lịch Windows chạy mỗi sáng: quét website, index URL mới, lấy số liệu "
                "Google; đầu tuần thêm Search Console 28 ngày, index mọi URL, tốc độ trang chính; đầu tháng tốc độ toàn "
                "bộ trang; ngày 3 báo cáo tháng. Đổi giờ ở Cài đặt › Lịch & lưu trữ.")
        auto_panel("auto-qls")
        nguon_dong_cuoi("scan")
    _db_sz_mb = (store.DB_PATH.stat().st_size / 1048576) if store.DB_PATH.exists() else 0.0
    st.caption(f"Dữ liệu lưu tại {store.DB_PATH} ({_db_sz_mb:.1f} MB)  \n"
               f"Báo cáo Excel tại {REPORT_DIR}")
