"""Giao diện mục Từ khoá mục tiêu."""
from ui import bind_ctx, fragment_du_an

def render_tu_khoa(ctx):
    bind_ctx(globals(), ctx)
    first, last = data_bounds()
    tieu_de("Từ khoá mục tiêu", "Theo dõi theo **bộ từ khoá** – mỗi bộ có thể chọn **một hoặc nhiều quốc gia mục tiêu** "
               "và một mục tiêu vị trí (top 3 / 10 / 20), vd. \"Sản phẩm chủ lực – Việt Nam\".\n\n"
               "- **Vị trí** = vị trí TRUNG BÌNH trên Google (Search Console), không phải một lần tìm cụ thể.\n"
               "- Một từ khoá có thể dẫn tới **nhiều URL** trên Google – bảng hiện đầy đủ số URL và chi tiết từng URL.\n"
               "- **On-page**: điểm trang đích của từ khoá (thu gọn ở cuối trang, mở khi cần).\n\n"
               "Thêm / sửa / xoá từ khoá: khung **Quản lý bộ từ khoá**.",
            tom_tat=f"Nguồn: Search Console tới {last:%d/%m/%Y} · On-page: Quét website" if last else None)
    if not last:
        st.info("Chưa có dữ liệu Search Console – vào mục Search Console & GA4 bấm **Cập nhật từ Google**.")
        st.stop()
    sets = tk.list_sets()
    paths_all = [""] + cwv_all_pages(site)
    with st.expander("Quản lý bộ từ khoá" + (f" ({len(sets)} bộ)" if sets else ""), expanded=not sets, key="exp-ql-tk"):
        m1, m2, m3 = st.tabs(["Tạo bộ mới", "Thêm / sửa / xoá từ khoá", "Sửa / xoá bộ"], key="tabs-ql-tk")
        with m1:
            with st.container(border=True, key="card-form-tk-new"):
                st.html(
                    '<div class="hdr-form-head">'
                    '<span class="hdr-form-step">1</span>'
                    '<span class="hdr-form-title">Tạo bộ từ khoá mới</span>'
                    '<span class="hdr-form-sub">Đặt tên bộ, chọn quốc gia mục tiêu, mục tiêu vị trí và chỉ số chính</span>'
                    '</div>'
                )
                c1, c2, c3, c4_cs = st.columns([2.2, 2.0, 1.2, 1.4])
                nb_ten = c1.text_input("Tên bộ", key="tkb-ten", placeholder="vd. Sản phẩm chủ lực – Việt Nam")
                nb_qg = chon_thi_truong_multi("Thị trường mục tiêu (1 hoặc nhiều quốc gia)", "", "tkb-qg", container=c2)
                nb_mt = c3.selectbox("Mục tiêu", list(tk.MUC_TIEU), index=1, format_func=tk.MUC_TIEU.get, key="tkb-mt")
                nb_cs = c4_cs.selectbox("Chỉ số chính", list(tk.CHI_SO_BO), index=0, format_func=tk.CHI_SO_BO.get, key="tkb-cs")
                if st.button("Tạo bộ", type="primary", disabled=not nb_ten.strip(), key="tkb-tao"):
                    new_id = tk.add_set(nb_ten, nb_qg, nb_mt)
                    tk.set_chi_so_bo(new_id, nb_cs)
                    dat_chon_id("tkb-chon", new_id, "tkb_chon")
                    dat_chon_id("tkb-sua", new_id, "tkb_sua")
                    st.toast(f"Đã tạo bộ \"{nb_ten}\" – thêm từ khoá ở tab bên cạnh")
                    st.rerun()
        with m2:
            if not sets:
                st.caption("Tạo bộ trước.")
            else:
                @fragment_du_an
                def _khung_quan_ly_tu_khoa_bo():
                    sets_f = tk.list_sets()
                    if not sets_f:
                        st.caption("Tạo bộ trước.")
                        return
                    ids_ = [b["id"] for b in sets_f]
                    bid = chon_id_co_nho(
                        "Bộ đang làm việc", ids_, "tkb-chon", pref_key="tkb_chon",
                        sync_keys=[("tkb-sua", "tkb_sua")],
                        format_func=lambda i: next(f"{b['ten']} · {tt.ten(b['thi_truong'])}" for b in sets_f if b["id"] == i)
                    )
                    bo = next(b for b in sets_f if b["id"] == bid)
                    kws_b = tk.list_keywords(bid)

                    with st.container(border=True, key=f"card-form-tk-add-{bid}"):
                        st.html(
                            '<div class="hdr-form-head">'
                            '<span class="hdr-form-step">1</span>'
                            f'<span class="hdr-form-title">Thêm từ khoá & gắn Trang đích — {html_escape(bo["ten"])} ({len(kws_b)} từ)</span>'
                            '<span class="hdr-form-sub">Nhập 1 từ khoá hoặc dán danh sách nhiều từ khoá (1 từ khoá có thể gắn 1 hoặc nhiều trang đích)</span>'
                            '</div>'
                        )
                        a1, a2 = st.columns([2.2, 2.8])
                        in_ver = st.session_state.get(f"tk-in-ver-{bid}", 0)
                        new_kw_raw = a1.text_area(
                            "Nhập một hoặc nhiều từ khoá (mỗi dòng 1 từ, ngăn cách phẩy/chấm phẩy, hoặc `từ khoá | /url-1/, /url-2/`)",
                            key=f"tk-new-{bid}-{in_ver}", height=104,
                            placeholder="phần mềm quản lý bán hàng\ngiải pháp quản trị doanh nghiệp\nbảng giá dịch vụ")
                        new_kind = a1.selectbox("Kiểu khớp", list(tk.KIEU_KHOP), format_func=tk.KIEU_KHOP.get, key=f"tk-kind-{bid}",
                                                help="Đúng từ khoá: chỉ đúng cụm đó. Có chứa: gộp mọi cách tìm có chứa cụm đó.")
                        with a2:
                            new_pages_sel = chon_url_multi_co_loc(
                                "Trang đích mong muốn (tuỳ chọn – chọn 1 hoặc nhiều URL)",
                                [p for p in paths_all if p], f"tk-page-{bid}-{in_ver}",
                                default=[], placeholder="— để trống hoặc chọn 1 / nhiều URL đích —"
                            )
                        new_page = tk.join_trang_dich(new_pages_sel)
                        parsed_kws = tk.parse_keywords_input(new_kw_raw, default_kieu=new_kind, default_trang_dich=new_page)
                        btn_lbl = f"Thêm {len(parsed_kws)} từ khoá vào bộ" if len(parsed_kws) > 1 else "Thêm từ khoá vào bộ"
                        if st.button(btn_lbl, type="primary", disabled=not parsed_kws, key=f"tk-add-{bid}"):
                            res_b = tk.add_keywords_bulk(bid, parsed_kws, new_kind, new_page, cap_nhat_neu_co=True, gop_trang_dich=True)
                            msg_parts = [f"thêm mới {res_b.get('them_moi', res_b.get('added', 0))}"]
                            if res_b.get("cap_nhat") or res_b.get("updated"):
                                msg_parts.append(f"gộp thêm URL đích / cập nhật {res_b.get('cap_nhat', res_b.get('updated', 0))}")
                            if res_b.get("bo_qua") or res_b.get("skipped"):
                                msg_parts.append(f"giữ nguyên {res_b.get('bo_qua', res_b.get('skipped', 0))} từ đã có")
                            dat_chon_id("tkb-chon", bid, "tkb_chon")
                            st.session_state[f"tk-in-ver-{bid}"] = in_ver + 1
                            st.session_state[f"tk-ed-ver-{bid}"] = st.session_state.get(f"tk-ed-ver-{bid}", 0) + 1
                            st.session_state[f"tk-msg-{bid}"] = f"Đã lưu vào **{bo['ten']}**: " + ", ".join(msg_parts)
                            rerun_tai_cho()
                        if st.session_state.get(f"tk-msg-{bid}"):
                            st.success(st.session_state.pop(f"tk-msg-{bid}"))

                    with st.container(border=True, key=f"card-form-tk-sug-{bid}"):
                        st.html(
                            f'<div class="hdr-form-head">'
                            f'<span class="hdr-form-step">2</span>'
                            f'<span class="hdr-form-title">Gợi ý từ khoá cho bộ này ({tt.ten(bo["thi_truong"])}, 28 ngày gần nhất)</span>'
                            f'<span class="hdr-form-sub">Chọn nhanh các cụm từ đang có lượt hiển thị thực tế trên Search Console</span>'
                            f'</div>'
                        )
                        have = {k["tu_khoa"] for k in kws_b}
                        options = [("gsc", x["query"], "chinh_xac", "",
                                    f"{x['query']}  ·  {x['impressions']} hiển thị, vị trí {x['position']:.1f}, trang {x['page']}")
                                   for x in tk.suggestions(last - timedelta(days=27), last, 30, bo["thi_truong"], bid)]
                        for kw_, kind_, page_, note_ in tk.GOI_Y_CHIEN_LUOC:
                            if kw_ not in have and kw_ not in {o[1] for o in options}:
                                options.append(("cl", kw_, kind_, page_, f"{kw_}  ·  chiến lược{(' – ' + note_) if note_ else ''}"
                                                                         f"{(' – trang đích ' + page_) if page_ else ''}"))
                        opt_map = {o[1]: o for o in options}
                        pick_s = st.multiselect("Gợi ý", list(opt_map), key=f"tk-sug-{bid}",
                                                format_func=lambda q: ("[GSC] " if opt_map[q][0] == "gsc" else "[Chiến lược] ") + opt_map[q][4],
                                                placeholder="Chọn từ khoá đang có lượt hiển thị trên Search Console...",
                                                label_visibility="collapsed")
                        if st.button(f"Thêm {len(pick_s)} từ khoá gợi ý đã chọn", disabled=not pick_s, key=f"tk-add-sug-{bid}"):
                            for q in pick_s:
                                tk.add_keyword(q, opt_map[q][2], opt_map[q][3], bo_id=bid)
                            dat_chon_id("tkb-chon", bid, "tkb_chon")
                            st.session_state[f"tk-ed-ver-{bid}"] = st.session_state.get(f"tk-ed-ver-{bid}", 0) + 1
                            st.toast(f"Đã thêm {len(pick_s)} từ khoá gợi ý vào {bo['ten']}")
                            rerun_tai_cho()

                    kws_b = tk.list_keywords(bid)
                    if kws_b:
                        with st.container(border=True, key=f"card-form-tk-ed-{bid}"):
                            st.html(
                                f'<div class="hdr-form-head">'
                                f'<span class="hdr-form-step">3</span>'
                                f'<span class="hdr-form-title">Từ khoá trong bộ ({len(kws_b)} từ)</span>'
                                f'<span class="hdr-form-sub">Sửa trực tiếp Từ khoá / Kiểu khớp / Trang đích trong bảng, tích Xoá để bỏ rồi bấm Lưu</span>'
                                f'</div>'
                            )
                            kind_names = list(tk.KIEU_KHOP.values())
                            KDAT = "— không đặt —"
                            ed_df = pd.DataFrame([{"Xoá": False, "Từ khoá": k["tu_khoa"], "Kiểu khớp": tk.KIEU_KHOP.get(k["kieu"]),
                                                   "Trang đích": k["trang_dich"] or KDAT, "Ghi chú": k["ghi_chu"] or ""}
                                                  for k in kws_b])
                            ver = st.session_state.get(f"tk-ed-ver-{bid}", 0)
                            ed = st.data_editor(
                                ed_df, key=f"tk-ed-{bid}-{ver}", hide_index=True, width="stretch", num_rows="fixed",
                                column_config={
                                    "Xoá": st.column_config.CheckboxColumn(width="small"),
                                    "Từ khoá": st.column_config.TextColumn(required=True),
                                    "Kiểu khớp": st.column_config.SelectboxColumn(options=kind_names, required=True),
                                    "Trang đích": st.column_config.TextColumn(
                                        help="Nhập đường dẫn (/bang-gia/) hoặc dán URL đầy đủ; có thể nhập nhiều URL cách nhau bằng dấu phẩy"),
                                    "Ghi chú": st.column_config.TextColumn()})
                            n_del = int(ed["Xoá"].sum())

                            def _clean_cell(v, skip=None):
                                if v is None or (isinstance(v, float) and pd.isna(v)) or v == skip:
                                    return ""
                                return str(v).strip()

                            changed = [(o, n) for o, n in zip(kws_b, ed.to_dict("records")) if not n["Xoá"] and (
                                " ".join(_clean_cell(n["Từ khoá"]).lower().split()) != o["tu_khoa"]
                                or _clean_cell(n["Kiểu khớp"]) != tk.KIEU_KHOP.get(o["kieu"])
                                or tk.join_trang_dich(_clean_cell(n["Trang đích"], KDAT)) != (o["trang_dich"] or "")
                                or _clean_cell(n["Ghi chú"]) != (o["ghi_chu"] or ""))]
                            label = " · ".join(x for x in (f"sửa {len(changed)}" if changed else "",
                                                           f"xoá {n_del}" if n_del else "") if x)
                            b_ed1, b_ed2 = st.columns([1.8, 2.6])
                            if b_ed1.button(f"Lưu thay đổi ({label})" if label else "Lưu thay đổi", type="primary",
                                            disabled=not label, key=f"tk-ed-save-{bid}"):
                                rev = {v: k for k, v in tk.KIEU_KHOP.items()}
                                tk.remove_keywords([o["tu_khoa"] for o, n in zip(kws_b, ed.to_dict("records")) if n["Xoá"]], bid)
                                errs = [e for e in (tk.update_keyword(bid, o["tu_khoa"], _clean_cell(n["Từ khoá"]), rev.get(_clean_cell(n["Kiểu khớp"])),
                                                                      _clean_cell(n["Trang đích"], KDAT),
                                                                      _clean_cell(n["Ghi chú"]))
                                                    for o, n in changed) if e]
                                dat_chon_id("tkb-chon", bid, "tkb_chon")
                                st.session_state[f"tk-ed-ver-{bid}"] = ver + 1
                                if errs:
                                    st.session_state["tk-ed-loi"] = errs
                                else:
                                    st.toast(f"Đã lưu ({label})")
                                rerun_tai_cho()
                            if b_ed2.button("Cập nhật bảng báo cáo bên dưới", key=f"tk-ed-sync-main-{bid}"):
                                dat_chon_id("tkb-chon", bid, "tkb_chon")
                                st.rerun()
                            for e in st.session_state.pop("tk-ed-loi", []):
                                st.error(f"Chưa lưu được: {e}")

                _khung_quan_ly_tu_khoa_bo()
        with m3:
            if not sets:
                st.caption("Chưa có bộ nào.")
            else:
                @fragment_du_an
                def _khung_sua_xoa_bo_tk():
                    sets_f = tk.list_sets()
                    if not sets_f:
                        st.caption("Chưa có bộ nào.")
                        return
                    eid = chon_id_co_nho(
                        "Bộ", [b["id"] for b in sets_f], "tkb-sua", pref_key="tkb_sua",
                        sync_keys=[("tkb-chon", "tkb_chon")],
                        format_func=lambda i: next(f"{b['ten']} · {tt.ten(b['thi_truong'])}" for b in sets_f if b["id"] == i)
                    )
                    eb = next(b for b in sets_f if b["id"] == eid)
                    kws_eb = [k["tu_khoa"] for k in tk.list_keywords(eid)]
                    with st.container(border=True, key=f"card-form-tk-editset-{eid}"):
                        st.html(
                            '<div class="hdr-form-head">'
                            '<span class="hdr-form-step">1</span>'
                            f'<span class="hdr-form-title">Sửa thông tin hoặc xoá bộ từ khoá — {html_escape(eb["ten"])} ({eb["n"]} từ)</span>'
                            '</div>'
                        )
                        e1, e2, e3, e4_cs = st.columns([2.2, 2.0, 1.2, 1.4])
                        e_ten = e1.text_input("Tên bộ", value=eb["ten"], key=f"tkb-eten-{eid}")
                        e_qg = chon_thi_truong_multi("Thị trường mục tiêu (1 hoặc nhiều quốc gia)", eb["thi_truong"],
                                                     f"tkb-eqg-{eid}", queries=kws_eb, container=e2)
                        e_mt = e3.selectbox("Mục tiêu", list(tk.MUC_TIEU), index=list(tk.MUC_TIEU).index(eb["muc_tieu"])
                                            if eb["muc_tieu"] in tk.MUC_TIEU else 1, format_func=tk.MUC_TIEU.get,
                                            key=f"tkb-emt-{eid}")
                        cs_eb = eb.get("chi_so_chinh") if tk.hop_le_chi_so_bo(eb.get("chi_so_chinh")) else tk.CHI_SO_BO_MAC_DINH
                        cs_bo_opts = list(tk.CHI_SO_BO)
                        e_cs = e4_cs.selectbox("Chỉ số chính", cs_bo_opts, index=cs_bo_opts.index(cs_eb),
                                               format_func=tk.CHI_SO_BO.get, key=f"tkb-ecs-{eid}")
                        goi_y_qg = tk.goi_y_quoc_gia_bo(eid, last - timedelta(days=27), last)
                        cur_qgs = set(tt.parse_codes(e_qg))
                        new_qgs = [(c_, imp_, clk_) for c_, imp_, clk_ in goi_y_qg if c_ not in cur_qgs and imp_ > 0]
                        if new_qgs:
                            st.caption("Quốc gia đang có lượt tìm các từ khoá trong bộ này (GSC 28 ngày): "
                                       + " · ".join(f"{tt.ten(c_)} ({imp_:,} hiển thị, {clk_} nhấp)" for c_, imp_, clk_ in new_qgs[:8]))
                        s1, s_sync, s2 = st.columns([1.2, 2.0, 2.6])
                        if s1.button("Lưu", type="primary", key=f"tkb-luu-{eid}"):
                            tk.update_set(eid, e_ten, e_qg, e_mt)
                            tk.set_chi_so_bo(eid, e_cs)
                            dat_chon_id("tkb-sua", eid, "tkb_sua")
                            dat_chon_id("tkb-chon", eid, "tkb_chon")
                            st.session_state[f"tkb-sua-msg-{eid}"] = f"Đã cập nhật bộ **{e_ten}**"
                            rerun_tai_cho()
                        if s_sync.button("Cập nhật bảng báo cáo bên dưới", key=f"tkb-sync-main-{eid}"):
                            dat_chon_id("tkb-sua", eid, "tkb_sua")
                            st.rerun()
                        if st.session_state.get(f"tkb-sua-msg-{eid}"):
                            st.success(st.session_state.pop(f"tkb-sua-msg-{eid}"))
                        sure = s2.checkbox(f"Xoá bộ \"{eb['ten']}\" và {eb['n']} từ khoá trong bộ", key=f"tkb-xoa-ok-{eid}")
                        if s2.button("Xoá bộ", disabled=not sure, key=f"tkb-xoa-{eid}"):
                            tk.delete_set(eid)
                            st.rerun()

                _khung_sua_xoa_bo_tk()
    if not sets:
        st.info("Chưa có bộ từ khoá nào – tạo bộ đầu tiên ở khung trên (vd. \"Sản phẩm chủ lực – Việt Nam\", thị trường Việt Nam).")
        st.stop()

    cur, prev, unit, nn_tk = ky_card("tk", "7 ngày gần nhất", nn=True)
    sets_hien_thi = chon_bo_hien_thi(
        sets, "tk", "tk_bo_hien_thi", "bộ từ khoá",
        active_id_key="tkb-chon",
        format_item=lambda b: f"{b['ten']} · {tt.ten(b['thi_truong'])} ({b['n']} từ)",
    )
    op_run, op_pages = op_ban_quet(site)
    op_cap = op_cap_tat_ca()
    op_all, op_bo = [], {}                    # kết quả on-page các bộ đang hiển thị (gộp cặp trùng) – vẽ ở phần cuối trang
    if any(b["thi_truong"] for b in sets_hien_thi):
        if not tt.co_du_lieu():
            st.warning("Chưa có dữ liệu theo quốc gia – vào Search Console & GA4 bấm **Cập nhật từ Google** một lần.")
        huong_dan(QG_NOTE)
    for bo in sets_hien_thi:
        kws_b = tk.list_keywords(bo["id"])
        rows_tk = tk.stats(cur, prev, kws_b, bo["thi_truong"]) if kws_b else []
        n_bo = len(rows_tk)
        if nn_tk != "Cả hai":   # ngôn ngữ theo trang đích; chưa đặt thì theo trang Google đang xếp; không có trang → bỏ
            rows_tk = [
                k for k in rows_tk
                if any(
                    ngon_ngu(urlparse(p).path or "/") == nn_tk.lower()
                    for p in (tk.parse_trang_dich(k.get("trang_dich")) or ([k["cur"]["top_page"]] if k["cur"]["top_page"] else []))
                )
            ]
        sm = tk.tom_tat_bo(rows_tk, bo["muc_tieu"])
        al = tk.alerts(rows_tk)
        c_, p_ = sm["cur"], sm["prev"]
        onp_list = defaultdict(list)
        if op_pages and rows_tk:
            for r_ in op.cham_bo(rows_tk, op_pages, {k["tu_khoa"]: k["cur"]["top_page"] for k in rows_tk}, op_cap):
                onp_list[r_["tu_khoa"]].append(r_)
                if r_["path"] and (r_["tu_khoa"], r_["path"]) not in {(x["tu_khoa"], x["path"]) for x in op_all}:
                    op_all.append(r_)
                    op_bo[r_["tu_khoa"]] = bo["ten"]
        onp_dat_bo = sum(
            1 for kw_ in [k["tu_khoa"] for k in rows_tk]
            if onp_list.get(kw_) and any(r_.get("toi_da") and r_.get("diem") == r_.get("toi_da") for r_ in onp_list[kw_])
        )
        cs_bo = bo.get("chi_so_chinh") if tk.hop_le_chi_so_bo(bo.get("chi_so_chinh")) else tk.CHI_SO_BO_MAC_DINH
        hien_thi_bo = tk.get_chi_so_hien_thi_bo(bo)
        with st.container(border=True, key=f"card-bo-{bo['id']}"):
            hd_tk1, hd_tk2 = st.columns([4.2, 1.6], vertical_alignment="center")
            hd_tk1.html(
                f'<div class="hdr-group"><b>{html_escape(bo["ten"])}</b>'
                f'<span class="hdr-chip">{tt.ten(bo["thi_truong"])}</span>'
                f'<span class="hdr-chip">Mục tiêu: {tk.MUC_TIEU.get(bo["muc_tieu"], bo["muc_tieu"])}</span>'
                f'<span class="hdr-chip">Chỉ số chính: {html_escape(tk.CHI_SO_BO.get(cs_bo, cs_bo))}</span>'
                + (f'<span class="hdr-chip">{c_["co_so"]} / {sm["n"]} từ khoá có số (GSC)</span>' if rows_tk else "")
                + (f'<span class="hdr-chip">{nn_tk}: {len(rows_tk)} / {n_bo} từ khoá</span>' if nn_tk != "Cả hai" else "")
                + (f'<span class="hdr-chip">⚠️ {len([a for a in al if a["muc_do"] != "thong_tin"])} cảnh báo</span>'
                   if any(a["muc_do"] != "thong_tin" for a in al) else "")
                + "</div>"
            )
            cot_hien_thi_bo = get_saved_table_cols(f"tk-tbl-{bo['id']}", tk.COT_BANG_TU_KHOA)
            cot_hien_thi_tk_ct = get_saved_table_cols("tk-multi-url", COT_BANG_TK_URL_CT)
            ver_tk_pop = st.session_state.get(f"_col_ver_tk-tbl-{bo['id']}", 0)
            ver_tk_ct = st.session_state.get("_col_ver_tk-multi-url", 0)
            with hd_tk2.popover("Tuỳ chỉnh chỉ số & cột"):
                st.markdown("**1. Chọn các chỉ số hiển thị trên 4 thẻ xem nhanh** (tương tự bên Theo dõi URL):")
                cs_bo_opts = list(tk.CHI_SO_BO)
                pick_cs_bo = st.selectbox(
                    "Chỉ số chính (đứng đầu, viền nhấn)",
                    cs_bo_opts, index=cs_bo_opts.index(cs_bo),
                    format_func=tk.CHI_SO_BO.get, key=f"tk-pop-cs-{bo['id']}"
                )
                other_bo_opts = [k for k in cs_bo_opts if k != pick_cs_bo]
                default_bo_others = [k for k in hien_thi_bo if k != pick_cs_bo and k in other_bo_opts]
                if len(default_bo_others) < 3:
                    for k_ in tk.mac_dinh_hien_thi_bo(pick_cs_bo):
                        if k_ != pick_cs_bo and k_ not in default_bo_others and k_ in other_bo_opts:
                            default_bo_others.append(k_)
                pick_bo_others = st.multiselect(
                    "Các chỉ số theo dõi thêm (chọn ít nhất 3 để đủ 4 thẻ xem nhanh)",
                    other_bo_opts, default=default_bo_others,
                    format_func=tk.CHI_SO_BO.get, key=f"tk-pop-ht-{bo['id']}"
                )
                st.markdown("**2. Chọn các cột hiển thị cố định trong bảng từ khoá:**")
                selectable_cols = [c for c in tk.COT_BANG_TU_KHOA if c != "Từ khoá"]
                default_cols_bo = [c for c in cot_hien_thi_bo if c in selectable_cols]
                pick_cols_bo = st.multiselect(
                    "Các cột hiển thị (cột Từ khoá luôn cố định ở đầu)",
                    selectable_cols, default=default_cols_bo, key=f"tk-pop-cols-{bo['id']}-{ver_tk_pop}"
                )
                st.markdown("**3. Chọn các cột bảng Chi tiết từ khoá dẫn tới URL (GSC):**")
                sel_tk_ct_opts = [c for c in COT_BANG_TK_URL_CT if c != "Từ khoá"]
                def_tk_ct_cols = [c for c in cot_hien_thi_tk_ct if c in sel_tk_ct_opts]
                pick_tk_ct_cols = st.multiselect(
                    "Các cột bảng chi tiết URL (cột Từ khoá luôn cố định ở đầu)",
                    sel_tk_ct_opts, default=def_tk_ct_cols, key=f"tk-pop-ct-cols-{bo['id']}-{ver_tk_ct}"
                )
                pc1, pc2 = st.columns(2)
                if pc1.button("Lưu hiển thị bộ này", type="primary", key=f"tk-pop-save-{bo['id']}"):
                    tk.set_chi_so_bo(bo["id"], pick_cs_bo)
                    tk.set_chi_so_hien_thi_bo(bo["id"], [pick_cs_bo] + pick_bo_others)
                    set_saved_table_cols(f"tk-tbl-{bo['id']}", ["Từ khoá"] + pick_cols_bo, tk.COT_BANG_TU_KHOA)
                    set_saved_table_cols("tk-multi-url", ["Từ khoá"] + pick_tk_ct_cols, COT_BANG_TK_URL_CT)
                    st.toast(f"Đã lưu cấu hình hiển thị cho bộ \"{bo['ten']}\"")
                    st.rerun()
                if pc2.button("Khôi phục mặc định", key=f"tk-pop-reset-{bo['id']}"):
                    tk.set_chi_so_bo(bo["id"], tk.CHI_SO_BO_MAC_DINH)
                    tk.set_chi_so_hien_thi_bo(bo["id"], [])
                    set_saved_table_cols(f"tk-tbl-{bo['id']}", None, tk.COT_BANG_TU_KHOA)
                    set_saved_table_cols("tk-multi-url", None, COT_BANG_TK_URL_CT)
                    st.toast(f"Đã khôi phục mặc định cho bộ \"{bo['ten']}\"")
                    st.rerun()
            if not kws_b:
                st.caption("Bộ chưa có từ khoá – thêm ở Quản lý bộ từ khoá › Thêm / sửa / xoá từ khoá.")
                continue
            if not rows_tk:
                st.caption(f"Bộ không có từ khoá nào có trang {nn_tk} – đổi công tắc Ngôn ngữ trang ở khung kỳ phía trên.")
                continue
            the_bo = {
                "dat": lambda col: col.metric(
                    f"Đạt top {bo['muc_tieu']}", f"{c_['dat']} / {sm['n']}",
                    delta=doi(c_["dat"], p_["dat"] if prev else None),
                    help=f"Nguồn: Search Console. Số từ khoá có vị trí TB ≤ {bo['muc_tieu']} (mục tiêu của bộ).",
                ),
                "vi_tri": lambda col: vt_metric(
                    col, "Vị trí TB", f"{c_['vi_tri']:.1f}" if c_["vi_tri"] else "–",
                    c_["vi_tri"], p_["vi_tri"] if prev else None,
                    help="Nguồn: Search Console. " + VT_HELP,
                ),
                "clicks": lambda col: col.metric(
                    "Lượt nhấp", f"{c_['clicks']:,}",
                    delta=doi(c_["clicks"], p_["clicks"] if prev else None),
                    help="Nguồn: Search Console. Tổng lượt nhấp của các từ khoá trong bộ.",
                ),
                "impressions": lambda col: col.metric(
                    "Lượt hiển thị", f"{c_['impressions']:,}",
                    delta=doi(c_["impressions"], p_["impressions"] if prev else None),
                    help="Nguồn: Search Console. Tổng lượt hiển thị của các từ khoá trong bộ.",
                ),
                "ctr": lambda col: col.metric(
                    "CTR %", f"{c_['ctr']:.1f}%",
                    delta=f"{c_['ctr'] - p_['ctr']:+.1f} điểm %" if (prev and p_.get("impressions")) else None,
                    help="Nguồn: Search Console. Tỷ lệ nhấp = Lượt nhấp / Lượt hiển thị.",
                ),
                "top3": lambda col: col.metric(
                    "Top 3", f"{c_['top3']} / {sm['n']}",
                    delta=doi(c_["top3"], p_["top3"] if prev else None),
                    help="Nguồn: Search Console. Số từ khoá có vị trí TB trong Top 1–3.",
                ),
                "top10": lambda col: col.metric(
                    "Top 10 (Trang 1)", f"{c_['top10']} / {sm['n']}",
                    delta=doi(c_["top10"], p_["top10"] if prev else None),
                    help="Nguồn: Search Console. Số từ khoá có vị trí TB trong Top 1–10.",
                ),
                "co_so": lambda col: col.metric(
                    "Có số / tổng", f"{c_['co_so']} / {sm['n']}",
                    delta=doi(c_["co_so"], p_["co_so"] if prev else None),
                    help="Nguồn: Search Console. Số từ khoá có lượt hiển thị trong kỳ (từ khoá quá ít lượt tìm thì Google ẩn).",
                ),
                "dung_trang": lambda col: col.metric(
                    "Đúng trang đích", f"{c_['dung_trang']} / {sm.get('co_trang_dich') or sm['n']}",
                    delta=doi(c_["dung_trang"], p_["dung_trang"] if prev else None),
                    help="Nguồn: Search Console. Số từ khoá đang được Google xếp hạng đúng vào URL đích đã gắn.",
                ),
                "onpage_dat": lambda col: col.metric(
                    "Chuẩn On-page (6/6)", f"{onp_dat_bo} / {sm['n']}",
                    help="Nguồn: Quét website. Số từ khoá đạt tối đa 6/6 điểm On-page trên trang đích.",
                ),
            }
            quick_4_bo = [k for k in (hien_thi_bo + [k for k in tk.mac_dinh_hien_thi_bo(cs_bo) if k not in hien_thi_bo]) if k in the_bo][:4]
            m = st.columns(4)
            with m[0].container(key=f"card-cs-tk-{bo['id']}"):
                the_bo[quick_4_bo[0]](st)
            for col, k_ in zip(m[1:], quick_4_bo[1:4]):
                the_bo[k_](col)

            def trend(k):
                a, b = k["cur"]["position"], k["prev"].get("position")
                if a is None:
                    return "⚪ chưa có số"
                if b is None:
                    return "🔵 mới có số"
                d = b - a
                return "↑ lên" if d >= 1 else ("↓ xuống" if d <= -1 else "– giữ")

            def _fmt_urls_gsc(k):
                pds = k["cur"].get("pages_detail") or []
                if not pds:
                    return k["cur"].get("top_page") or ""
                if len(pds) == 1:
                    return pds[0]["page"]
                return " · ".join(f"{p['page']} (vt {p['position']:.1f}, {p['impressions']} HT)" for p in pds[:5])

            def _fmt_dung_trang(k):
                targets = tk.parse_trang_dich(k.get("trang_dich"))
                top_p = k["cur"].get("top_page")
                if not targets or not top_p:
                    return ""
                if top_p in targets:
                    return "✅"
                ranked = {p["page"] for p in (k["cur"].get("pages_detail") or [])}
                return "🟡 (URL phụ)" if (ranked & set(targets)) else "⚠️"

            def _fmt_onpage(kw):
                rs = onp_list.get(kw) or []
                if not rs:
                    return "–"
                if len(rs) == 1:
                    return op.nhan_diem(rs[0])
                return " · ".join(f"{op.nhan_diem(r)} ({r['path']})" for r in rs)

            khoa_sx_bo = {
                "clicks": lambda k: (-k["cur"]["clicks"], -k["cur"]["impressions"]),
                "impressions": lambda k: (-k["cur"]["impressions"], -k["cur"]["clicks"]),
                "ctr": lambda k: (-((k["cur"]["clicks"] / k["cur"]["impressions"]) if k["cur"]["impressions"] else 0.0), -k["cur"]["impressions"]),
                "vi_tri": lambda k: (k["cur"]["position"] or 999, -k["cur"]["impressions"]),
                "dat": lambda k: (0 if (k["cur"]["position"] and k["cur"]["position"] <= bo["muc_tieu"]) else 1, k["cur"]["position"] or 999),
                "top3": lambda k: (0 if (k["cur"]["position"] and k["cur"]["position"] <= 3) else 1, k["cur"]["position"] or 999),
                "top10": lambda k: (0 if (k["cur"]["position"] and k["cur"]["position"] <= 10) else 1, k["cur"]["position"] or 999),
                "co_so": lambda k: (0 if k["cur"]["position"] else 1, -k["cur"]["impressions"]),
                "dung_trang": lambda k: (0 if _fmt_dung_trang(k) == "✅" else 1, k["cur"]["position"] or 999),
                "onpage_dat": lambda k: (
                    -(max((r_.get("diem", 0) for r_ in (onp_list.get(k["tu_khoa"]) or [])), default=-1)),
                    k["cur"]["position"] or 999,
                ),
            }.get(cs_bo, lambda k: (k["cur"]["position"] or 999, -k["cur"]["impressions"]))

            with st.expander(f"Xem {sm['n']} từ khoá" + (f" · {len(al)} cảnh báo / ghi nhận" if al else ""), key=f"exp-tk-tbl-{bo['id']}"):
                full_tk_df = so_hoa(pd.DataFrame([{
                    "Từ khoá": k["tu_khoa"],
                    "Vị trí": round(k["cur"]["position"], 1) if k["cur"]["position"] else None,
                    "Kỳ trước": round(k["prev"]["position"], 1) if k["prev"].get("position") else None,
                    "Xu hướng": trend(k),
                    "Đạt": "✅" if k["cur"]["position"] and k["cur"]["position"] <= bo["muc_tieu"] else "",
                    "Lượt nhấp": k["cur"]["clicks"], "Lượt hiển thị": k["cur"]["impressions"],
                    "CTR %": round(k["cur"]["clicks"] / k["cur"]["impressions"] * 100, 1) if k["cur"]["impressions"] else None,
                    "Số URL (GSC)": int(k["cur"].get("so_url") or 0),
                    "Google xếp trang": k["cur"]["top_page"],
                    "Các URL xếp hạng (GSC)": _fmt_urls_gsc(k),
                    "Trang đích": k.get("trang_dich") or "",
                    "Đúng trang": _fmt_dung_trang(k),
                    "On-page": _fmt_onpage(k["tu_khoa"]),
                    "Khớp": tk.KIEU_KHOP[k["kieu"]], "Cách tìm khớp": ", ".join(k["cur"]["queries"][:8]),
                } for k in sorted(rows_tk, key=khoa_sx_bo)]), ["Vị trí", "Kỳ trước", "CTR %"])
                sel_tk_row = show_table(
                    full_tk_df,
                    f"tk-tbl-{bo['id']}",
                    column_config={"Vị trí": st.column_config.NumberColumn(format="%.1f"),
                                   "Kỳ trước": st.column_config.NumberColumn(format="%.1f"),
                                   "CTR %": st.column_config.NumberColumn(format="%.1f"),
                                   "Các URL xếp hạng (GSC)": st.column_config.TextColumn(width="large")})
                sel_kw_val = str(sel_tk_row.get("Từ khoá") or "").strip() if sel_tk_row is not None else ""
                if sel_kw_val:
                    target_kws = [k for k in rows_tk if k["tu_khoa"] == sel_kw_val]
                else:
                    target_kws = [k for k in rows_tk if (k["cur"].get("so_url") or 0) > 1]
                if target_kws:
                    if sel_kw_val:
                        n_urls_sel = len((target_kws[0]["cur"].get("pages_detail") or []) if target_kws else [])
                        st.markdown(f"**Chi tiết từ khoá `{sel_kw_val}` dẫn tới các URL trong GSC ({n_urls_sel} URL)**")
                    else:
                        st.markdown(f"**Chi tiết từ khoá dẫn tới nhiều URL trong GSC ({len(target_kws)} từ khoá)**")
                    multi_rows = []
                    for k in target_kws:
                        tot_imp = max(k["cur"]["impressions"], 1)
                        for idx_p, pd_ in enumerate(k["cur"].get("pages_detail") or [], 1):
                            multi_rows.append({
                                "Từ khoá": k["tu_khoa"],
                                "Thứ tự URL": f"#{idx_p}" + (" (Chính)" if idx_p == 1 else ""),
                                "URL trên Google": pd_["page"],
                                "Vị trí TB": round(pd_["position"], 1),
                                "Lượt nhấp": pd_["clicks"],
                                "Lượt hiển thị": pd_["impressions"],
                                "Tỷ trọng hiển thị %": round(pd_["impressions"] / tot_imp * 100, 1),
                            })
                    if multi_rows:
                        show_table(pd.DataFrame(multi_rows), f"tk-multi-url-{bo['id']}", hint=False)
                    elif sel_kw_val:
                        st.caption(f"✓ Từ khoá `{sel_kw_val}` chưa có URL xếp hạng nào trong GSC ở kỳ này.")
                if al:
                    show_issues(sort_issues(al), f"tk-al-{bo['id']}", default_levels=("loi", "canh_bao", "thong_tin"))

    with st.expander(f"Chấm điểm on-page theo từ khoá đích ({len(op_all)} từ khoá)", expanded=False, key="exp-tk-onpage"):
        huong_dan(
            "Mỗi từ khoá được chấm trên **trang đích** của nó (cột Trang đích trong Quản lý bộ từ khoá; chưa đặt thì lấy trang "
            "Google đang xếp cao nhất). 6 mục tính điểm, xếp theo mức quan trọng: H1 · meta description · 100 chữ đầu bài · "
            "anchor link nội bộ trỏ về · alt ảnh · không có trang khác nhắm cùng từ.\n\n"
            "✅ có nguyên cụm từ khoá · 🟡 có đủ các chữ nhưng không liền cụm · 🔴 chưa có · ⚪ chưa có dữ liệu.\n\n"
            "**Title và URL chỉ ghi nhận** – giữ nguyên title SEO, không đổi URL đã index. Trang **EN** chấm riêng ở tab EN"
            + (" (EN đang tạm gác – không đưa vào việc cần làm)." if tam_gac_en(cfg, op_run) else ".")
            + " Bấm một dòng để xem đủ nội dung; chọn từ khoá bên dưới để xem từng mục và việc nên làm.")
        if not op_run:
            st.info("Chưa có lần quét toàn site nào – vào Quét & lịch sử để quét.")
        elif not op_all:
            st.caption("Chưa có từ khoá nào có trang đích (đặt trang đích ở Quản lý bộ từ khoá, hoặc chờ Google xếp trang).")
        else:
            st.caption(op_ghi_chu_quet(op_run))
            if la_da_ngon_ngu(cfg, op_run):
                op_vi = [r for r in op_all if not r["en"]]
                op_en = [r for r in op_all if r["en"]]
                op_tab = tab_bar([f"Trang tiếng Việt ({len(op_vi)})", f"Trang EN ({len(op_en)})"], "tk-op-tab", "tk_op_tab")
                op_ds = op_en if op_tab.startswith("Trang EN") else op_vi
                op_key_sfx = op_tab[:8]
            else:
                op_ds = list(op_all)
                op_key_sfx = "all"
            op_ds = sorted(op_ds, key=lambda r: (r["toi_da"] == 0, r["diem"] / r["toi_da"] if r["toi_da"] else 0))
            show_table(op_bang(op_ds, op_bo), "tk-op-bang", empty="Không có từ khoá nào trong nhóm này.")
            if op_ds:
                op_chon = chon_id_co_nho(
                    "Xem chi tiết từ khoá", list(range(len(op_ds))), f"tk-op-chon-{op_key_sfx}", nav_step=True,
                    format_func=lambda i: f"{op_ds[i]['tu_khoa']}  →  {op_ds[i]['path']}  ·  {op.nhan_diem(op_ds[i])}"
                )
                op_chi_tiet(op_ds[op_chon], "tk-op-ct")

    tieu_de("Biểu đồ một từ khoá", sub=True)
    g1, g2 = st.columns([1.6, 2.4])
    sets_kw = [b for b in sets_hien_thi if b["n"]] or [b for b in sets if b["n"]]
    if sets_kw:
        cb = chon_id_co_nho(
            "Bộ", [b["id"] for b in sets_kw], "tk-chart-bo", pref_key="tk_chart_bo", container=g1,
            format_func=lambda i: next(f"{b['ten']} · {tt.ten(b['thi_truong'])}" for b in sets if b["id"] == i)
        )
        cbo = next(b for b in sets if b["id"] == cb)
        kws_c = tk.list_keywords(cb)
        kw_pick = chon_id_co_nho("Từ khoá", [k["tu_khoa"] for k in kws_c], f"tk-chart-{cb}", container=g2, nav_step=True)
        kk = next(k for k in kws_c if k["tu_khoa"] == kw_pick)
        ser = tk.series(kk["tu_khoa"], kk["kieu"], *cur, cbo["thi_truong"])
        if not ser:
            st.caption("Chưa có số liệu cho từ khoá này trong kỳ.")
        else:
            vi_tri_chart(ser, unit, kw_pick)
    thanh_xuat_nhanh_trang("tu_khoa", "tk-xbc", cur_range=cur, prev_range=prev)
    if site == "live":
        nguon_dong_cuoi("tk")
