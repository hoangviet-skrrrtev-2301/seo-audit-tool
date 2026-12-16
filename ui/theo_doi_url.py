"""Giao diện mục Theo dõi URL & Topic Cluster."""
from ui import bind_ctx, fragment_du_an

def render_theo_doi_url(ctx):
    bind_ctx(globals(), ctx)
    first, last = data_bounds()
    tieu_de("Theo dõi URL & Cụm chủ đề", "Theo dõi từng URL trên Google & GA4, gom theo **Nhóm URL** hoặc xây dựng "
               "**Ma trận Cụm chủ đề (Topic Cluster)** theo chiến lược nội dung riêng.\n\n"
               "- **Nhóm URL**: gom các trang cùng mục đích (vd. Trang bán hàng, Blog), chọn thị trường, mục tiêu vị trí và **4 chỉ số xem nhanh**.\n"
               "- **Ma trận Cụm chủ đề (Topic Cluster)**: thiết kế cho **30+ bộ chủ đề**, tách rõ **Bài Pillar**, "
               "**URL Danh mục (Category)** và **Các bài Cluster**, theo dõi toàn bộ URL, từ khoá, chỉ số theo thời gian "
               "và kiểm tra liên kết nội bộ 2 chiều trong cụm.\n\n"
               "- **Lưu ý khi chọn Thị trường (Quốc gia):** Với các **bài blog mới hoặc nhóm trang 1 ngôn ngữ có traffic còn nhỏ** "
               "(vd. Blog tiếng Việt `/blog/...`), nên để **Tất cả thị trường (trống)**. Do ngưỡng bảo mật người dùng (*Privacy Threshold*) "
               "của Google Search Console API, khi lọc thêm theo từng quốc gia trên dữ liệu theo ngày, Google sẽ ẩn bớt hoặc ẩn trắng các bài "
               "có ít hiển thị/ngày khiến số liệu thấp hơn nhiều so với bảng *Search Console & GA4 › Trang & từ khoá*. Chỉ nên lọc quốc gia cụ thể "
               "(VN, US, AU…) cho nhóm trang đa vùng hoặc trang có lượng hiển thị lớn.",
            tom_tat=(f"Nguồn: Search Console tới {last:%d/%m/%Y} · Hành vi & Sự kiện chính: GA4" if last else None))
    if not last:
        st.info("Chưa có dữ liệu Search Console – vào mục Search Console & GA4 bấm **Cập nhật từ Google**.")
        st.stop()
    groups = tdu.list_groups()
    clusters_all = ccd.list_clusters()
    idx_paths = cwv_all_pages(site)
    chi_so_map = tdu.danh_sach_chi_so(cfg)
    url_main_tab = tab_bar([f"Nhóm URL ({len(groups)})", f"Ma trận Cụm chủ đề – Topic Cluster ({len(clusters_all)})"],
                           "url-main-tab", "url_main_tab")

    if url_main_tab.startswith("Ma trận Cụm chủ đề"):
        huong_dan(
            "**Ma trận Cụm chủ đề (Topic Cluster)** – xây dựng và theo dõi chiến lược nội dung (hỗ trợ **30+ chủ đề** gọn gàng):\n"
            "- **Bài Pillar**: Trang đích chính của chủ đề (vd. trang sản phẩm / dịch vụ hoặc bài hướng dẫn tổng thể).\n"
            "- **URL Danh mục (Category)**: Đường dẫn tới chuyên mục chứa các bài của chủ đề, bấm mở trực tiếp.\n"
            "- **Các bài Cluster**: Các bài viết chuyên sâu bổ trợ và đặt link nội bộ trỏ về Bài Pillar.\n"
            "- **Bộ từ khoá & Chỉ số theo thời gian**: Theo dõi đầy đủ Lượt nhấp, Hiển thị, CTR, Vị trí TB, Sự kiện chính (GA4), "
            "Thời gian TB trên trang và biểu đồ xu hướng của cả cụm.\n"
            "- **Lưu ý chọn Thị trường:** Với cụm chủ đề 1 ngôn ngữ / bài blog mới có traffic còn nhỏ, nên để **Tất cả thị trường (trống)** "
            "để tránh Google Search Console API ẩn bớt dữ liệu theo ngưỡng bảo mật (*Privacy Threshold*) khi cắt theo Quốc gia."
        )
        sets_tk_all = tk.list_sets()
        with st.expander("Quản lý Cụm chủ đề" + (f" ({len(clusters_all)} chủ đề)" if clusters_all else ""),
                         expanded=not clusters_all, key="exp-ql-tc"):
            tc1, tc2, tc_kw, tc3 = st.tabs([
                "Tạo bộ chủ đề mới",
                "Thêm / sửa URL Cluster",
                "Từ khoá & Trang đích của cụm",
                "Sửa / xoá bộ chủ đề",
            ], key="tabs-ql-tc")
            with tc1:
                with st.container(border=True, key="card-form-tc-1"):
                    st.html(
                        '<div class="hdr-form-head">'
                        '<span class="hdr-form-step">1</span>'
                        '<span class="hdr-form-title">Thông tin chung & Mục tiêu chủ đề</span>'
                        '<span class="hdr-form-sub">Đặt tên chủ đề, chọn thị trường, mục tiêu thứ hạng và chỉ số chính</span>'
                        '</div>'
                    )
                    r1a, r1b, r1c, r1d = st.columns([2.2, 2.0, 1.2, 1.4])
                    c_ten = r1a.text_input("Tên bộ chủ đề *", key="tc-new-ten",
                                           placeholder="vd. Chủ đề 01: Giải pháp Phần mềm Doanh nghiệp")
                    c_qg = chon_thi_truong_multi("Thị trường mục tiêu", "", "tc-new-qg", container=r1b)
                    c_mt = r1c.selectbox("Mục tiêu thứ hạng", list(tk.MUC_TIEU), index=1, format_func=tk.MUC_TIEU.get, key="tc-new-mt")
                    c_cs = r1d.selectbox("Chỉ số chính", list(chi_so_map), index=list(chi_so_map).index(tdu.CHI_SO_MAC_DINH) if tdu.CHI_SO_MAC_DINH in chi_so_map else 0,
                                         format_func=lambda k: chi_so_map.get(k, k), key="tc-new-cs")

                with st.container(border=True, key="card-form-tc-2"):
                    st.html(
                        '<div class="hdr-form-head">'
                        '<span class="hdr-form-step">2</span>'
                        '<span class="hdr-form-title">Trang trụ cột (Bài Pillar) & URL Danh mục (Category)</span>'
                        '<span class="hdr-form-sub">Chọn từ danh sách URL đã quét hoặc dán trực tiếp đường dẫn</span>'
                        '</div>'
                    )
                    r2a, r2b = st.columns(2)
                    with r2a:
                        pillar_opts = [""] + idx_paths
                        c_pillar = st.selectbox("Bài Pillar", pillar_opts, key="tc-new-pillar",
                                                format_func=lambda x: "— chọn từ website hoặc dán URL bên dưới —" if not x else f"{x} · {loai_trang(x)}")
                        c_pillar_paste = st.text_input("Hoặc dán URL Bài Pillar", key="tc-new-pillar-p",
                                                       placeholder=f"{ACTIVE_BASE}/san-pham/giai-phap-chinh/")
                    with r2b:
                        cat_only = [p for p in idx_paths if loai_trang(p) == "Blog – danh mục"]
                        cat_opts = [""] + cat_only + [p for p in idx_paths if p not in cat_only]
                        c_cat = st.selectbox("URL Danh mục (Category)", cat_opts, key="tc-new-cat",
                                             format_func=lambda x: "— chọn chuyên mục hoặc dán URL bên dưới —" if not x else f"{x} · {loai_trang(x)}")
                        c_cat_paste = st.text_input("Hoặc dán URL Danh mục (Category)", key="tc-new-cat-p",
                                                    placeholder=f"{ACTIVE_BASE}/blog/category/giai-phap/")

                with st.container(border=True, key="card-form-tc-3"):
                    st.html(
                        '<div class="hdr-form-head">'
                        '<span class="hdr-form-step">3</span>'
                        '<span class="hdr-form-title">Danh sách các bài vệ tinh (Bài Cluster)</span>'
                        '<span class="hdr-form-sub">Các bài viết chuyên sâu bổ trợ và đặt link nội bộ trỏ về Bài Pillar</span>'
                        '</div>'
                    )
                    c_clusters_sel = chon_url_multi_co_loc(
                        "Chọn các bài Cluster có sẵn", idx_paths, "tc-new-cl",
                        default=[], placeholder="Gõ tìm bài viết hoặc dán URL..."
                    )
                    c_clusters_paste = st.text_area("Hoặc dán danh sách URL bài Cluster (mỗi dòng 1 URL hoặc cách nhau dấu phẩy)",
                                                    height=76, key="tc-new-cl-paste",
                                                    placeholder=f"{ACTIVE_BASE}/blog/bai-1/\n{ACTIVE_BASE}/blog/bai-2/")

                with st.container(border=True, key="card-form-tc-4"):
                    st.html(
                        '<div class="hdr-form-head">'
                        '<span class="hdr-form-step">4</span>'
                        '<span class="hdr-form-title">Từ khoá & Phân bổ Trang đích cho từng bài trong cụm</span>'
                        '<span class="hdr-form-sub">Tự động khớp từ khoá với URL bài Pillar / Cluster tương ứng hoặc tuỳ chọn từng từ</span>'
                        '</div>'
                    )
                    r4a, r4b = st.columns([1.6, 2.8])
                    tk_bo_opts = [0] + [b["id"] for b in sets_tk_all]
                    c_bo_tk = r4a.selectbox("Gắn với Bộ từ khoá có sẵn (tuỳ chọn)", tk_bo_opts, key="tc-new-botk",
                                            format_func=lambda i: "— không gắn bộ có sẵn —" if i == 0 else next(
                                                f"{b['ten']} ({b['n']} từ)" for b in sets_tk_all if b["id"] == i))
                    c_tk_rieng = r4b.text_area(
                        "Từ khoá riêng của chủ đề này (mỗi dòng 1 từ hoặc cách nhau dấu phẩy)",
                        height=84, key="tc-new-tkrieng",
                        placeholder="phần mềm quản lý bán hàng\nhướng dẫn quản lý kho\nkinh nghiệm vận hành cửa hàng"
                    )
                    pillar_preview = ccd.parse_paths([c_pillar, c_pillar_paste])
                    cat_preview = ccd.parse_paths([c_cat, c_cat_paste])
                    cl_preview = ccd.parse_paths(list(c_clusters_sel) + [c_clusters_paste])
                    parsed_new_kws = tk.parse_keywords_input(c_tk_rieng)
                    ed_new_kw_df = None
                    if parsed_new_kws:
                        KDAT_NEW = "— không đặt —"
                        cand_urls_new = list(dict.fromkeys(pillar_preview + cl_preview + cat_preview + idx_paths))
                        url_opts_new = [KDAT_NEW] + cand_urls_new
                        preview_rows = []
                        for it in parsed_new_kws:
                            td_init = it.get("trang_dich") or ccd.goi_y_trang_dich_cho_tu_khoa(
                                it["tu_khoa"], pillars=pillar_preview, clusters=cl_preview, categories=cat_preview, ten_cum=c_ten
                            )
                            if td_init and td_init not in url_opts_new:
                                url_opts_new.append(td_init)
                            preview_rows.append({
                                "Từ khoá": it["tu_khoa"],
                                "Kiểu khớp": tk.KIEU_KHOP.get(it.get("kieu") or "chinh_xac", "Đúng từ khoá"),
                                "Trang đích (chọn bài Pillar / Cluster tương ứng)": td_init if td_init else KDAT_NEW,
                            })
                        st.caption(f"Bảng phân bổ Trang đích cho **{len(preview_rows)} từ khoá** (đã tự động gợi ý khớp theo URL bài Pillar/Cluster – bấm vào cột Trang đích để đổi sang bài bất kỳ trước khi tạo):")
                        ed_new_kw_df = st.data_editor(
                            pd.DataFrame(preview_rows), hide_index=True, width="stretch", num_rows="fixed", key="tc-new-kw-map",
                            column_config={
                                "Từ khoá": st.column_config.TextColumn(required=True),
                                "Kiểu khớp": st.column_config.SelectboxColumn(options=list(tk.KIEU_KHOP.values()), required=True),
                                "Trang đích (chọn bài Pillar / Cluster tương ứng)": st.column_config.SelectboxColumn(options=url_opts_new, required=True),
                            },
                        )

                if st.button("Tạo Bộ chủ đề", type="primary", disabled=not c_ten.strip(), key="tc-new-btn"):
                    pillar_final = ccd.join_paths([c_pillar, c_pillar_paste])
                    cat_final = ccd.join_paths([c_cat, c_cat_paste])
                    cl_final = ccd.parse_paths(list(c_clusters_sel) + [c_clusters_paste])
                    inv_kieu_new = {v: k for k, v in tk.KIEU_KHOP.items()}
                    if ed_new_kw_df is not None and not ed_new_kw_df.empty:
                        kw_items_final = []
                        for _, r_kw in ed_new_kw_df.iterrows():
                            kw_str = str(r_kw.get("Từ khoá") or "").strip()
                            if not kw_str:
                                continue
                            td_str = str(r_kw.get("Trang đích (chọn bài Pillar / Cluster tương ứng)") or "").strip()
                            if td_str == "— không đặt —":
                                td_str = ""
                            k_code = inv_kieu_new.get(str(r_kw.get("Kiểu khớp") or "").strip(), "chinh_xac")
                            kw_items_final.append({"tu_khoa": kw_str, "kieu": k_code, "trang_dich": td_str})
                        tk_rieng_final = ccd.format_tu_khoa_lines(kw_items_final)
                    else:
                        tk_rieng_final = c_tk_rieng
                    new_cid = ccd.add_cluster(
                        ten=c_ten, pillar_url=pillar_final, category_url=cat_final, cluster_urls=cl_final,
                        thi_truong=c_qg, muc_tieu=c_mt, chi_so_chinh=c_cs, bo_tu_khoa_id=c_bo_tk, tu_khoa_rieng=tk_rieng_final
                    )
                    cached_phan_tich_cum.clear()
                    dat_chon_id("tc-active-id", new_cid, "tc_active_id")
                    dat_chon_id("tc-ed-u-cid", new_cid, "tc_ed_u_cid")
                    dat_chon_id("tc-ed-k-cid", new_cid, "tc_ed_k_cid")
                    dat_chon_id("tc-ed-cid", new_cid, "tc_ed_cid")
                    st.toast(f"Đã tạo chủ đề \"{c_ten}\"")
                    st.rerun()

            with tc2:
                if not clusters_all:
                    st.caption("Hãy tạo bộ chủ đề đầu tiên ở tab bên cạnh.")
                else:
                    @fragment_du_an
                    def _khung_quan_ly_url_cum():
                        clusters_f = ccd.list_clusters()
                        if not clusters_f:
                            return
                        sel_cid_u = chon_id_co_nho(
                            "Chọn chủ đề", [c["id"] for c in clusters_f], "tc-ed-u-cid", pref_key="tc_ed_u_cid",
                            sync_keys=[("tc-ed-k-cid", "tc_ed_k_cid"), ("tc-ed-cid", "tc_ed_cid")],
                            format_func=lambda i: next(f"{c['ten']} · {tt.ten(c['thi_truong'])}" for c in clusters_f if c["id"] == i)
                        )
                        cur_c_u = next(c for c in clusters_f if c["id"] == sel_cid_u)
                        have_cl = cur_c_u["clusters"]
                        avail_cl = [p for p in idx_paths if p not in have_cl and p not in cur_c_u["pillars"] and p not in cur_c_u["categories"]]
                        u_in_ver = st.session_state.get(f"tc-u-in-ver-{sel_cid_u}", 0)
                        with st.container(border=True, key=f"card-form-tcu-add-{sel_cid_u}"):
                            st.html(
                                '<div class="hdr-form-head">'
                                '<span class="hdr-form-step">1</span>'
                                f'<span class="hdr-form-title">Thêm bài Cluster mới vào chủ đề — {html_escape(cur_c_u["ten"])} ({len(have_cl)} bài Cluster)</span>'
                                '<span class="hdr-form-sub">Chọn từ danh sách URL website hoặc dán nhanh nhiều URL</span>'
                                '</div>'
                            )
                            u_add_sel = chon_url_multi_co_loc(
                                "Chọn thêm bài Cluster từ website", avail_cl, f"tc-u-add-{sel_cid_u}-{u_in_ver}",
                                default=[], placeholder="Gõ tìm bài viết hoặc dán URL..."
                            )
                            u_add_paste = st.text_area("Hoặc dán nhanh danh sách URL bài Cluster", height=72,
                                                       key=f"tc-u-paste-{sel_cid_u}-{u_in_ver}",
                                                       placeholder="Mỗi dòng 1 URL hoặc cách nhau dấu phẩy...")
                            to_add_cl = [p for p in ccd.parse_paths(list(u_add_sel) + [u_add_paste]) if p not in have_cl]
                            if st.button(f"Thêm {len(to_add_cl)} bài Cluster" if to_add_cl else "Thêm bài Cluster",
                                         type="primary", disabled=not to_add_cl, key=f"tc-u-add-btn-{sel_cid_u}"):
                                ccd.add_cluster_urls(sel_cid_u, to_add_cl)
                                cached_phan_tich_cum.clear()
                                dat_chon_id("tc-ed-u-cid", sel_cid_u, "tc_ed_u_cid")
                                st.session_state[f"tc-u-in-ver-{sel_cid_u}"] = u_in_ver + 1
                                st.session_state[f"tc-u-ed-ver-{sel_cid_u}"] = st.session_state.get(f"tc-u-ed-ver-{sel_cid_u}", 0) + 1
                                st.session_state[f"tc-u-msg-{sel_cid_u}"] = f"Đã thêm {len(to_add_cl)} bài Cluster vào **{cur_c_u['ten']}**"
                                rerun_tai_cho()
                            if st.session_state.get(f"tc-u-msg-{sel_cid_u}"):
                                st.success(st.session_state.pop(f"tc-u-msg-{sel_cid_u}"))
                        have_cl = ccd.get_cluster(sel_cid_u)["clusters"]
                        if have_cl:
                            with st.container(border=True, key=f"card-form-tcu-ed-{sel_cid_u}"):
                                st.html(
                                    f'<div class="hdr-form-head">'
                                    f'<span class="hdr-form-step">2</span>'
                                    f'<span class="hdr-form-title">Danh sách bài Cluster hiện có ({len(have_cl)})</span>'
                                    f'<span class="hdr-form-sub">Tích ô Xoá hoặc sửa đường dẫn rồi bấm Lưu</span>'
                                    f'</div>'
                                )
                                u_ed_ver = st.session_state.get(f"tc-u-ed-ver-{sel_cid_u}", 0)
                                ed_cl = st.data_editor(
                                    pd.DataFrame([{"Xoá": False, "URL Cluster": p} for p in have_cl]),
                                    hide_index=True, width="stretch", num_rows="dynamic", key=f"tc-u-ed-{sel_cid_u}-{u_ed_ver}",
                                    column_config={"Xoá": st.column_config.CheckboxColumn(width="small"),
                                                   "URL Cluster": st.column_config.TextColumn(width="large", required=True)},
                                )
                                bu1, bu2 = st.columns([1.8, 2.6])
                                if bu1.button("Lưu danh sách bài Cluster", type="primary", key=f"tc-u-save-{sel_cid_u}"):
                                    kept = [str(r["URL Cluster"]).strip() for _, r in ed_cl.iterrows()
                                            if not r.get("Xoá") and not pd.isna(r.get("URL Cluster")) and str(r.get("URL Cluster") or "").strip()]
                                    ccd.replace_cluster_urls(sel_cid_u, kept)
                                    cached_phan_tich_cum.clear()
                                    dat_chon_id("tc-ed-u-cid", sel_cid_u, "tc_ed_u_cid")
                                    st.session_state[f"tc-u-ed-ver-{sel_cid_u}"] = u_ed_ver + 1
                                    st.toast("Đã cập nhật danh sách bài Cluster")
                                    rerun_tai_cho()
                                if bu2.button("Cập nhật bảng báo cáo cụm bên dưới", key=f"tc-u-sync-main-{sel_cid_u}"):
                                    dat_chon_id("tc-ed-u-cid", sel_cid_u, "tc_ed_u_cid")
                                    st.rerun()

                    _khung_quan_ly_url_cum()

            with tc_kw:
                if not clusters_all:
                    st.caption("Hãy tạo bộ chủ đề đầu tiên ở tab bên cạnh.")
                else:
                    @fragment_du_an
                    def _khung_quan_ly_tu_khoa_cum():
                        clusters_f = ccd.list_clusters()
                        if not clusters_f:
                            return
                        sel_cid_k = chon_id_co_nho(
                            "Chọn chủ đề để quản lý từ khoá & trang đích",
                            [c["id"] for c in clusters_f], "tc-ed-k-cid", pref_key="tc_ed_k_cid",
                            sync_keys=[("tc-ed-u-cid", "tc_ed_u_cid"), ("tc-ed-cid", "tc_ed_cid")],
                            format_func=lambda i: next(f"{c['ten']} · {tt.ten(c['thi_truong'])}" for c in clusters_f if c["id"] == i)
                        )
                        cur_c_k = next(c for c in clusters_f if c["id"] == sel_cid_k)
                        kws_c_k = ccd.list_cluster_keywords(sel_cid_k)
                        cluster_urls_k = list(dict.fromkeys(cur_c_k["pillars"] + cur_c_k["clusters"] + cur_c_k["categories"]))
                        all_url_opts_k = list(dict.fromkeys(cluster_urls_k + idx_paths))
                        KDAT_K = "— tự động khớp theo URL trong cụm —"
                        with st.container(border=True, key=f"card-form-tck-add-{sel_cid_k}"):
                            st.html(
                                '<div class="hdr-form-head">'
                                '<span class="hdr-form-step">1</span>'
                                f'<span class="hdr-form-title">Thêm từ khoá & gắn Trang đích — {html_escape(cur_c_k["ten"])} ({len(kws_c_k)} từ khoá riêng)</span>'
                                '<span class="hdr-form-sub">Tự động khớp URL trong cụm hoặc chọn 1 / nhiều trang đích cụ thể</span>'
                                '</div>'
                            )
                            ka1, ka2 = st.columns([2.2, 2.8])
                            in_ver_ck = st.session_state.get(f"tc-k-in-ver-{sel_cid_k}", 0)
                            kw_add_raw = ka1.text_area(
                                "Nhập thêm 1 hoặc nhiều từ khoá (mỗi dòng 1 từ, hoặc `từ khoá | /url-1/, /url-2/`)",
                                height=92, key=f"tc-k-add-raw-{sel_cid_k}-{in_ver_ck}",
                                placeholder="quy trình quản lý kho\ncách tối ưu chi phí vận hành"
                            )
                            kw_add_kieu = ka1.selectbox("Kiểu khớp", list(tk.KIEU_KHOP), format_func=tk.KIEU_KHOP.get, key=f"tc-k-add-kieu-{sel_cid_k}")
                            with ka2:
                                kw_add_pages_sel = chon_url_multi_co_loc(
                                    "Trang đích cho từ khoá mới (ưu tiên các bài trong cụm – chọn 1 hoặc nhiều URL)",
                                    all_url_opts_k, f"tc-k-add-page-{sel_cid_k}-{in_ver_ck}",
                                    default=[], placeholder="— để trống = tự động khớp theo URL trong cụm —"
                                )
                            kw_add_page = tk.join_trang_dich(kw_add_pages_sel)
                            parsed_add_k = tk.parse_keywords_input(kw_add_raw, default_kieu=kw_add_kieu, default_trang_dich=kw_add_page)
                            b_add_k1, b_add_k2 = st.columns([1.8, 2.2])
                            if b_add_k1.button(
                                f"Thêm {len(parsed_add_k)} từ khoá vào cụm" if len(parsed_add_k) > 1 else "Thêm từ khoá vào cụm",
                                type="primary", disabled=not parsed_add_k, key=f"tc-k-add-btn-{sel_cid_k}"
                            ):
                                res_ck = ccd.add_cluster_keywords_bulk(
                                    sel_cid_k, parsed_add_k, default_kieu=kw_add_kieu,
                                    default_trang_dich=kw_add_page, auto_match=(not kw_add_page), gop_trang_dich=True
                                )
                                cached_phan_tich_cum.clear()
                                dat_chon_id("tc-ed-k-cid", sel_cid_k, "tc_ed_k_cid")
                                st.session_state[f"tc-k-in-ver-{sel_cid_k}"] = in_ver_ck + 1
                                st.session_state[f"tc-ck-ver-{sel_cid_k}"] = st.session_state.get(f"tc-ck-ver-{sel_cid_k}", 0) + 1
                                st.session_state[f"tc-k-msg-{sel_cid_k}"] = (
                                    f"Đã thêm {res_ck['them_moi']} từ khoá, gộp URL / cập nhật {res_ck['cap_nhat']} từ khoá vào **{cur_c_k['ten']}**"
                                )
                                rerun_tai_cho()
                            if kws_c_k and b_add_k2.button("Tự động khớp lại Trang đích theo tên bài trong cụm", key=f"tc-k-automap-{sel_cid_k}"):
                                n_auto = ccd.auto_assign_cluster_keyword_targets(sel_cid_k)
                                cached_phan_tich_cum.clear()
                                dat_chon_id("tc-ed-k-cid", sel_cid_k, "tc_ed_k_cid")
                                st.session_state[f"tc-ck-ver-{sel_cid_k}"] = st.session_state.get(f"tc-ck-ver-{sel_cid_k}", 0) + 1
                                st.toast(f"Đã cập nhật trang đích cho {n_auto} từ khoá" if n_auto else "Tất cả từ khoá đã khớp đúng bài trong cụm")
                                rerun_tai_cho()
                            if st.session_state.get(f"tc-k-msg-{sel_cid_k}"):
                                st.success(st.session_state.pop(f"tc-k-msg-{sel_cid_k}"))

                        kws_c_k = ccd.list_cluster_keywords(sel_cid_k)
                        if kws_c_k:
                            with st.container(border=True, key=f"card-form-tck-ed-{sel_cid_k}"):
                                st.html(
                                    f'<div class="hdr-form-head">'
                                    f'<span class="hdr-form-step">2</span>'
                                    f'<span class="hdr-form-title">Danh sách từ khoá riêng của cụm ({len(kws_c_k)})</span>'
                                    f'<span class="hdr-form-sub">Sửa trực tiếp Trang đích (1 hoặc nhiều URL cách nhau dấu phẩy), tích Xoá để bỏ rồi bấm Lưu</span>'
                                    f'</div>'
                                )
                                KDAT_ED = "— không đặt —"
                                ed_ck_ver = st.session_state.get(f"tc-ck-ver-{sel_cid_k}", 0)
                                ed_ck_df = pd.DataFrame([
                                    {
                                        "Xoá": False,
                                        "Từ khoá": k_it["tu_khoa"],
                                        "Kiểu khớp": tk.KIEU_KHOP.get(k_it.get("kieu") or "chinh_xac", "Đúng từ khoá"),
                                        "Trang đích": k_it.get("trang_dich") or KDAT_ED,
                                        "Ghi chú": k_it.get("ghi_chu") or "",
                                    }
                                    for k_it in kws_c_k
                                ])
                                ed_ck = st.data_editor(
                                    ed_ck_df, hide_index=True, width="stretch", num_rows="dynamic",
                                    key=f"tc-ck-ed-{sel_cid_k}-{ed_ck_ver}",
                                    column_config={
                                        "Xoá": st.column_config.CheckboxColumn(width="small"),
                                        "Từ khoá": st.column_config.TextColumn(required=True),
                                        "Kiểu khớp": st.column_config.SelectboxColumn(options=list(tk.KIEU_KHOP.values()), required=True),
                                        "Trang đích": st.column_config.TextColumn(
                                            help="Nhập 1 hoặc nhiều đường dẫn (cách nhau bằng dấu phẩy, vd: /bai-1/, /bai-2/) hoặc dùng khung Thêm ở trên để chọn thêm URL"
                                        ),
                                        "Ghi chú": st.column_config.TextColumn(),
                                    },
                                )
                                b_ck1, b_ck2 = st.columns([1.8, 2.6])
                                if b_ck1.button("Lưu từ khoá của cụm", type="primary", key=f"tc-ck-save-{sel_cid_k}"):
                                    inv_kieu = {v: k for k, v in tk.KIEU_KHOP.items()}
                                    new_items = []
                                    for _, r_k in ed_ck.iterrows():
                                        if r_k.get("Xoá"):
                                            continue
                                        kw_v = "" if pd.isna(r_k.get("Từ khoá")) else str(r_k.get("Từ khoá") or "").strip()
                                        if not kw_v:
                                            continue
                                        kieu_lbl = "" if pd.isna(r_k.get("Kiểu khớp")) else str(r_k.get("Kiểu khớp") or "").strip()
                                        td_v = "" if pd.isna(r_k.get("Trang đích")) else str(r_k.get("Trang đích") or "").strip()
                                        if td_v == KDAT_ED:
                                            td_v = ""
                                        gc_v = "" if pd.isna(r_k.get("Ghi chú")) else str(r_k.get("Ghi chú") or "").strip()
                                        new_items.append({
                                            "tu_khoa": kw_v,
                                            "kieu": inv_kieu.get(kieu_lbl, "chinh_xac"),
                                            "trang_dich": td_v,
                                            "ghi_chu": gc_v,
                                        })
                                    ccd.replace_cluster_keywords(sel_cid_k, new_items)
                                    dat_chon_id("tc-ed-k-cid", sel_cid_k, "tc_ed_k_cid")
                                    st.session_state[f"tc-ck-ver-{sel_cid_k}"] = ed_ck_ver + 1
                                    cached_phan_tich_cum.clear()
                                    st.toast(f"Đã lưu {len(new_items)} từ khoá cho cụm \"{cur_c_k['ten']}\"")
                                    rerun_tai_cho()
                                if b_ck2.button("Cập nhật bảng báo cáo cụm bên dưới", key=f"tc-ck-sync-main-{sel_cid_k}"):
                                    dat_chon_id("tc-ed-k-cid", sel_cid_k, "tc_ed_k_cid")
                                    st.rerun()

                    _khung_quan_ly_tu_khoa_cum()

            with tc3:
                if not clusters_all:
                    st.caption("Chưa có bộ chủ đề nào.")
                else:
                    @fragment_du_an
                    def _khung_sua_xoa_cum_chu_de():
                        clusters_f = ccd.list_clusters()
                        if not clusters_f:
                            st.caption("Chưa có bộ chủ đề nào.")
                            return
                        sets_tk_f = tk.list_sets()
                        ed_cid = chon_id_co_nho(
                            "Chọn chủ đề cần sửa / xoá", [c["id"] for c in clusters_f], "tc-ed-cid", pref_key="tc_ed_cid",
                            sync_keys=[("tc-ed-u-cid", "tc_ed_u_cid"), ("tc-ed-k-cid", "tc_ed_k_cid")],
                            format_func=lambda i: next(f"{c['ten']} · {tt.ten(c['thi_truong'])}" for c in clusters_f if c["id"] == i)
                        )
                        ec = next(c for c in clusters_f if c["id"] == ed_cid)
                        with st.container(border=True, key=f"card-form-tce-1-{ed_cid}"):
                            st.html(
                                '<div class="hdr-form-head">'
                                '<span class="hdr-form-step">1</span>'
                                f'<span class="hdr-form-title">Thông tin chung & Mục tiêu — {html_escape(ec["ten"])}</span>'
                                '</div>'
                            )
                            e1, e2, e3, e4_cs = st.columns([2.2, 2.0, 1.2, 1.4])
                            e_ten = e1.text_input("Tên chủ đề", value=ec["ten"], key=f"tc-eten-{ed_cid}")
                            e_qg = chon_thi_truong_multi("Thị trường mục tiêu", ec["thi_truong"], f"tc-eqg-{ed_cid}", container=e2)
                            e_mt = e3.selectbox("Mục tiêu", list(tk.MUC_TIEU),
                                                index=list(tk.MUC_TIEU).index(ec["muc_tieu"]) if ec["muc_tieu"] in tk.MUC_TIEU else 1,
                                                format_func=tk.MUC_TIEU.get, key=f"tc-emt-{ed_cid}")
                            cs_cur = ec.get("chi_so_chinh") if ec.get("chi_so_chinh") in chi_so_map else tdu.CHI_SO_MAC_DINH
                            e_cs = e4_cs.selectbox("Chỉ số chính", list(chi_so_map), index=list(chi_so_map).index(cs_cur) if cs_cur in chi_so_map else 0,
                                                   format_func=lambda k: chi_so_map.get(k, k), key=f"tc-ecs-{ed_cid}")
                        with st.container(border=True, key=f"card-form-tce-2-{ed_cid}"):
                            st.html(
                                '<div class="hdr-form-head">'
                                '<span class="hdr-form-step">2</span>'
                                '<span class="hdr-form-title">Bài Pillar, URL Danh mục (Category) & Từ khoá</span>'
                                '</div>'
                            )
                            e4, e5 = st.columns(2)
                            e_pil = e4.text_input("Bài Pillar (URL hoặc đường dẫn, cách nhau dấu phẩy)",
                                                  value=ec.get("pillar_url") or "", key=f"tc-epil-{ed_cid}")
                            e_cat = e5.text_input("URL Danh mục (Category)",
                                                  value=ec.get("category_url") or "", key=f"tc-ecat-{ed_cid}")
                            e6, e7 = st.columns([1.6, 2.8])
                            tk_bo_opts = [0] + [b["id"] for b in sets_tk_f]
                            cur_bid = int(ec.get("bo_tu_khoa_id") or 0)
                            e_botk = e6.selectbox("Bộ từ khoá liên kết", tk_bo_opts,
                                                  index=tk_bo_opts.index(cur_bid) if cur_bid in tk_bo_opts else 0,
                                                  format_func=lambda i: "— không gắn —" if i == 0 else next(
                                                      f"{b['ten']} ({b['n']} từ)" for b in sets_tk_f if b["id"] == i),
                                                  key=f"tc-ebotk-{ed_cid}")
                            e_tkr = e7.text_area(
                                "Từ khoá riêng của chủ đề (cú pháp `từ khoá | /url-dich/` hoặc chỉnh ở tab Từ khoá & Trang đích của cụm)",
                                value=ec.get("tu_khoa_rieng") or "", height=68, key=f"tc-etkr-{ed_cid}"
                            )
                        b_luu, b_sync, b_xoa = st.columns([1.4, 2.0, 2.4])
                        if b_luu.button("Lưu thay đổi chủ đề", type="primary", key=f"tc-esave-{ed_cid}"):
                            ccd.update_cluster(
                                ed_cid, ten=e_ten, pillar_url=e_pil, category_url=e_cat, thi_truong=e_qg,
                                muc_tieu=e_mt, chi_so_chinh=e_cs, bo_tu_khoa_id=e_botk, tu_khoa_rieng=e_tkr
                            )
                            cached_phan_tich_cum.clear()
                            dat_chon_id("tc-ed-cid", ed_cid, "tc_ed_cid")
                            dat_chon_id("tc-ed-u-cid", ed_cid, "tc_ed_u_cid")
                            dat_chon_id("tc-ed-k-cid", ed_cid, "tc_ed_k_cid")
                            dat_chon_id("tc-active-id", ed_cid, "tc_active_id")
                            st.session_state[f"tc-ed-msg-{ed_cid}"] = f"Đã cập nhật chủ đề **{e_ten}**"
                            rerun_tai_cho()
                        if b_sync.button("Cập nhật bảng báo cáo cụm bên dưới", key=f"tc-ed-sync-main-{ed_cid}"):
                            dat_chon_id("tc-ed-cid", ed_cid, "tc_ed_cid")
                            st.rerun()
                        if st.session_state.get(f"tc-ed-msg-{ed_cid}"):
                            st.success(st.session_state.pop(f"tc-ed-msg-{ed_cid}"))
                        sure_del = b_xoa.checkbox(f"Xác nhận xoá chủ đề \"{ec['ten']}\"", key=f"tc-edel-ok-{ed_cid}")
                        if b_xoa.button("Xoá chủ đề", disabled=not sure_del, key=f"tc-edel-btn-{ed_cid}"):
                            ccd.delete_cluster(ed_cid)
                            cached_phan_tich_cum.clear()
                            st.rerun()

                    _khung_sua_xoa_cum_chu_de()

        if not clusters_all:
            st.info("Chưa có Bộ chủ đề (Topic Cluster) nào. Hãy mở khung **Quản lý Cụm chủ đề** phía trên để tạo bộ chủ đề đầu tiên theo chiến lược nội dung của bạn.")
            st.stop()

        cur_tc, prev_tc, unit_tc, nn_tc = ky_card("tc", nn=True)
        full_runs_tc = [r for r in runs if r["mode"] == "full"]
        crawl_tc = cached_run(full_runs_tc[0]["id"]) if full_runs_tc else None
        base_tc = cfg["sites"][site]["base"].rstrip("/")

        # Tính toán tổng hợp cho toàn bộ các chủ đề (hỗ trợ mượt 30+ chủ đề trong 1 bảng Master)
        all_analyses = [ccd.phan_tich_cum(c, cur_tc, prev_tc, crawl_tc) for c in clusters_all]

        tieu_de(f"Bảng Tổng quan các Cụm chủ đề ({len(clusters_all)} chủ đề)", sub=True,
                tom_tat="Bấm chọn một dòng chủ đề trong bảng (hoặc chọn ở ô tìm nhanh bên dưới) để mở hồ sơ chi tiết của chủ đề đó.")
        master_rows = []
        for an_c in all_analyses:
            c_info = an_c["cluster"]
            sm_u = an_c["tom_tat_url"]
            sm_k = an_c["tom_tat_tk"]
            lk_i = an_c["lien_ket"]
            cu_u, pr_u = sm_u["cur"], sm_u["prev"]
            d_clk = (cu_u["clicks"] - pr_u["clicks"]) if prev_tc else None
            master_rows.append({
                "Chủ đề": c_info["ten"],
                "Bài Pillar": ", ".join(c_info["pillars"]) or "— chưa đặt —",
                "URL Danh mục (Category)": ", ".join(c_info["categories"]) or "—",
                "Số bài Cluster": c_info["so_cluster"],
                "Link Cluster → Pillar": f"{lk_i['da_link_pillar']} / {lk_i['so_cluster']}" if lk_i["so_cluster"] else "–",
                "Từ khoá đạt Top": f"{sm_k['cur']['dat']} / {sm_k['n']}" if sm_k["n"] else "–",
                "Lượt nhấp (GSC)": cu_u["clicks"],
                "So kỳ trước": d_clk,
                "Lượt hiển thị": cu_u["impressions"],
                "Vị trí TB": round(cu_u["vi_tri"], 1) if cu_u["vi_tri"] else None,
                "Sự kiện chính (GA4)": cu_u["su_kien"],
                "Thời gian TB": cu_u["thoi_gian_tb"] if cu_u.get("phien") else None,
            })
        master_df = so_hoa(pd.DataFrame(master_rows), ["So kỳ trước", "Vị trí TB", "Sự kiện chính (GA4)", "Thời gian TB"])
        sel_master = show_table(
            master_df, "tc-master-tbl", return_selected=True,
            height=min(50 + 35 * len(master_df), 420),
            column_config={"So kỳ trước": st.column_config.NumberColumn(format="%+d"),
                           "Vị trí TB": st.column_config.NumberColumn(format="%.1f")},
            format_map={"Thời gian TB": lambda v: "–" if v is None or pd.isna(v) else tdu.fmt_thoi_gian(v)},
        )
        if sel_master is not None:
            picked_ten = sel_master.get("Chủ đề")
            hit_c = next((c for c in clusters_all if c["ten"] == picked_ten), None)
            if hit_c and st.session_state.get("tc-active-id") != hit_c["id"]:
                dat_chon_id("tc-active-id", hit_c["id"], "tc_active_id")

        # ---- Khu vực xem chi tiết 1 Bộ chủ đề (Selectbox có tìm kiếm nhanh trong 30+ chủ đề)
        cids_list = [c["id"] for c in clusters_all]
        active_cid = chon_id_co_nho(
            f"Chọn Cụm chủ đề để xem chi tiết ({len(clusters_all)} chủ đề)",
            cids_list, "tc-active-id", pref_key="tc_active_id",
            format_func=lambda i: next(
                f"{c['ten']}  ·  Pillar: {', '.join(c['pillars']) or '–'}  ·  Category: {', '.join(c['categories']) or '–'}"
                for c in clusters_all if c["id"] == i
            ),
        )
        active_an = next(a for a in all_analyses if a["cluster"]["id"] == active_cid)
        ac = active_an["cluster"]
        sm_u = active_an["tom_tat_url"]
        c_u, p_u = sm_u["cur"], sm_u["prev"]
        lk_i = active_an["lien_ket"]

        with st.container(border=True, key=f"card-tc-detail-{active_cid}"):
            hd1, hd2 = st.columns([4.4, 1.4], vertical_alignment="center")
            hd1.html(
                f'<div class="hdr-group"><b>{html_escape(ac["ten"])}</b>'
                f'<span class="hdr-chip">{tt.ten(ac["thi_truong"])}</span>'
                f'<span class="hdr-chip">Mục tiêu: Top {ac["muc_tieu"]}</span>'
                f'<span class="hdr-chip">Tổng: {ac["n"]} URL ({len(ac["pillars"])} Pillar · {len(ac["categories"])} Category · {ac["so_cluster"]} Cluster)</span>'
                f'<span class="hdr-chip">Liên kết về Pillar: {lk_i["da_link_pillar"]}/{lk_i["so_cluster"]} bài Cluster</span>'
                '</div>'
            )
            cs_ac = ac.get("chi_so_chinh") if ac.get("chi_so_chinh") in chi_so_map else tdu.CHI_SO_MAC_DINH
            hien_thi_ac = tdu.get_chi_so_hien_thi(ac)
            all_tc_url_cols = _cot_bang_nhom_url(
                hien_thi_ac, bool(prev_tc), chi_so_map, include_gsc_kw=False,
                prefix_cols=["Vai trò", "URL", "Link → Pillar", "Anchor text về Pillar", "Nhận link từ Pillar/Category"]
            )
            cot_tc_urls_cur = get_saved_table_cols(f"tc-urls-tbl-{active_cid}", all_tc_url_cols)
            cot_tc_kw_cur = get_saved_table_cols(f"tc-kw-tbl-{active_cid}", COT_BANG_TC_KW)
            ver_tc_u = st.session_state.get("_col_ver_tc-urls-tbl", 0)
            ver_tc_k = st.session_state.get("_col_ver_tc-kw-tbl", 0)
            with hd2.popover("Tuỳ chỉnh chỉ số & cột"):
                st.markdown("**1. Chọn các chỉ số hiển thị trên 4 thẻ xem nhanh & bảng:**")
                pick_cs_tc = st.selectbox("Chỉ số chính (đứng đầu)", list(chi_so_map),
                                          index=list(chi_so_map).index(cs_ac) if cs_ac in chi_so_map else 0,
                                          format_func=lambda k: chi_so_map.get(k, k), key=f"tc-pop-cs-{active_cid}")
                other_tc = [k for k in chi_so_map if k != pick_cs_tc]
                def_otc = [k for k in hien_thi_ac if k != pick_cs_tc and k in other_tc]
                if len(def_otc) < 3:
                    for k_ in tdu.mac_dinh_hien_thi(pick_cs_tc):
                        if k_ != pick_cs_tc and k_ not in def_otc and k_ in other_tc:
                            def_otc.append(k_)
                pick_otc = st.multiselect("Các chỉ số theo dõi thêm", other_tc, default=def_otc,
                                          format_func=lambda k: chi_so_map.get(k, k), key=f"tc-pop-ht-{active_cid}")
                st.markdown("**2. Chọn các cột hiển thị trong bảng URL của cụm:**")
                sel_tc_u_opts = [c for c in all_tc_url_cols if c != "URL"]
                def_tc_u_cols = [c for c in cot_tc_urls_cur if c in sel_tc_u_opts]
                pick_tc_u_cols = st.multiselect(
                    "Các cột bảng URL trong cụm (cột URL luôn cố định)",
                    sel_tc_u_opts, default=def_tc_u_cols, key=f"tc-pop-ucols-{active_cid}-{ver_tc_u}"
                )
                st.markdown("**3. Chọn các cột hiển thị trong bảng Từ khoá thuộc cụm:**")
                sel_tc_k_opts = [c for c in COT_BANG_TC_KW if c != "Từ khoá"]
                def_tc_k_cols = [c for c in cot_tc_kw_cur if c in sel_tc_k_opts]
                pick_tc_k_cols = st.multiselect(
                    "Các cột bảng Từ khoá thuộc cụm (cột Từ khoá luôn cố định)",
                    sel_tc_k_opts, default=def_tc_k_cols, key=f"tc-pop-kcols-{active_cid}-{ver_tc_k}"
                )
                tc_b1, tc_b2 = st.columns(2)
                if tc_b1.button("Lưu hiển thị chủ đề này", type="primary", key=f"tc-pop-save-{active_cid}"):
                    ccd.set_chi_so_hien_thi(active_cid, pick_cs_tc, [pick_cs_tc] + pick_otc)
                    keep_tc_u = [c for c in all_tc_url_cols if c == "URL" or c in pick_tc_u_cols]
                    set_saved_table_cols(f"tc-urls-tbl-{active_cid}", keep_tc_u, all_tc_url_cols)
                    set_saved_table_cols(f"tc-kw-tbl-{active_cid}", ["Từ khoá"] + pick_tc_k_cols, COT_BANG_TC_KW)
                    dat_chon_id("tc-active-id", active_cid, "tc_active_id")
                    st.toast(f"Đã lưu cấu hình hiển thị cho chủ đề \"{ac['ten']}\"")
                    st.rerun()
                if tc_b2.button("Khôi phục mặc định", key=f"tc-pop-reset-{active_cid}"):
                    ccd.set_chi_so_hien_thi(active_cid, tdu.CHI_SO_MAC_DINH, [])
                    set_saved_table_cols(f"tc-urls-tbl-{active_cid}", None, all_tc_url_cols)
                    set_saved_table_cols(f"tc-kw-tbl-{active_cid}", None, COT_BANG_TC_KW)
                    dat_chon_id("tc-active-id", active_cid, "tc_active_id")
                    st.toast(f"Đã khôi phục mặc định cho chủ đề \"{ac['ten']}\"")
                    st.rerun()

            # ---- Hiển thị TÁCH RIÊNG: Bài Pillar & URL Danh mục (Category) dẫn thẳng tới danh mục đó
            p_col, cat_col = st.columns(2)
            with p_col.container(border=True, key=f"card-tc-pil-{active_cid}"):
                st.markdown("**Bài Pillar**")
                if not ac["pillars"]:
                    st.caption("Chưa đặt bài Pillar – thêm ở Quản lý Cụm chủ đề › Sửa bộ chủ đề.")
                else:
                    for pl in ac["pillars"]:
                        pl_stat = next((r["cur"] for r in active_an["rows_url"] if r["path"] == pl), {})
                        pl_title = (lk_i["chi_tiet"].get(pl) or {}).get("title") or ""
                        st.markdown(
                            f"- **[`{pl}`]({base_tc}{pl})**  [↗ Mở trang đích]({base_tc}{pl})  \n"
                            + (f"  *{md_escape(pl_title)}*  \n" if pl_title else "")
                            + f"  Nhấp: **{pl_stat.get('clicks', 0):,}** · Hiển thị: **{pl_stat.get('impressions', 0):,}** · "
                            + f"Vị trí TB: **{pl_stat['position']:.1f}**" if pl_stat.get("position") else
                            f"- **[`{pl}`]({base_tc}{pl})**  [↗ Mở trang đích]({base_tc}{pl}) · Nhấp: **{pl_stat.get('clicks', 0)}**"
                        )
            with cat_col.container(border=True, key=f"card-tc-cat-{active_cid}"):
                st.markdown("**URL Danh mục (Category)**")
                if not ac["categories"]:
                    st.caption("Chưa đặt URL Danh mục (Category) – thêm ở Quản lý Cụm chủ đề › Sửa bộ chủ đề.")
                else:
                    for ct_p in ac["categories"]:
                        ct_stat = next((r["cur"] for r in active_an["rows_url"] if r["path"] == ct_p), {})
                        ct_title = (lk_i["chi_tiet"].get(ct_p) or {}).get("title") or ""
                        st.markdown(
                            f"- **[`{ct_p}`]({base_tc}{ct_p})**  [**↗ Mở danh mục Category này**]({base_tc}{ct_p})  \n"
                            + (f"  *{md_escape(ct_title)}*  \n" if ct_title else "")
                            + f"  Nhấp: **{ct_stat.get('clicks', 0):,}** · Hiển thị: **{ct_stat.get('impressions', 0):,}** · "
                            + (f"Vị trí TB: **{ct_stat['position']:.1f}**" if ct_stat.get("position") else "Chưa có vị trí TB")
                        )

            # ---- 4 thẻ chỉ số xem nhanh của toàn Cụm chủ đề
            the_tc = {
                "su_kien": lambda col: col.metric(chi_so_map.get("su_kien", "Sự kiện chính"), c_u["su_kien"], delta=doi(c_u["su_kien"], p_u["su_kien"] if prev_tc else None)),
                "nguoi_bam": lambda col: col.metric("Người bấm sự kiện", c_u["nguoi_bam"], delta=doi(c_u["nguoi_bam"], p_u["nguoi_bam"] if prev_tc else None)),
                "clicks": lambda col: col.metric("Lượt nhấp (Cả cụm)", f"{c_u['clicks']:,}", delta=doi(c_u["clicks"], p_u["clicks"] if prev_tc else None)),
                "impressions": lambda col: col.metric("Lượt hiển thị (Cả cụm)", f"{c_u['impressions']:,}", delta=doi(c_u["impressions"], p_u["impressions"] if prev_tc else None)),
                "ctr": lambda col: col.metric("CTR %", f"{c_u['ctr']:.1f}%", delta=f"{c_u['ctr'] - p_u['ctr']:+.1f} điểm %" if (prev_tc and p_u.get("impressions")) else None),
                "dat": lambda col: col.metric(f"URL đạt top {ac['muc_tieu']}", f"{c_u['dat']} / {sm_u['n']}", delta=doi(c_u["dat"], p_u["dat"] if prev_tc else None)),
                "vi_tri": lambda col: vt_metric(col, "Vị trí TB", f"{c_u['vi_tri']:.1f}" if c_u["vi_tri"] else "–", c_u["vi_tri"], p_u["vi_tri"] if prev_tc else None),
                "thoi_gian_tb": lambda col: col.metric("Thời gian TB trên trang", tdu.fmt_thoi_gian(c_u["thoi_gian_tb"]),
                                                       delta=f"{c_u['thoi_gian_tb'] - p_u['thoi_gian_tb']:+.0f}s" if (prev_tc and p_u.get("phien") and c_u.get("phien")) else None),
                "phien": lambda col: col.metric("Phiên truy cập (GA4)", f"{c_u['phien']:,}", delta=doi(c_u["phien"], p_u["phien"] if (prev_tc and p_u.get("phien")) else None)),
                "ty_le_tuong_tac": lambda col: col.metric("Tỷ lệ tương tác", f"{c_u['ty_le_tuong_tac']:.1f}%" if c_u.get("phien") else "–",
                                                          delta=f"{c_u['ty_le_tuong_tac'] - p_u['ty_le_tuong_tac']:+.1f} điểm %" if (prev_tc and p_u.get("phien") and c_u.get("phien")) else None),
            }
            for k_ev, lbl_ev in chi_so_map.items():
                if k_ev.startswith("ev:"):
                    the_tc[k_ev] = (lambda ek, el: lambda col: col.metric(el, c_u.get(ek, 0), delta=doi(c_u.get(ek, 0), p_u.get(ek) if prev_tc else None)))(k_ev, lbl_ev)
            q4_tc = [k for k in (hien_thi_ac + [k for k in tdu.mac_dinh_hien_thi(cs_ac) if k not in hien_thi_ac]) if k in the_tc][:4]
            m_tc = st.columns(4)
            with m_tc[0].container(key=f"card-cs-tc-{active_cid}"):
                the_tc[q4_tc[0]](st)
            for col_, k_ in zip(m_tc[1:], q4_tc[1:4]):
                the_tc[k_](col_)

            # ---- Biểu đồ theo thời gian của cả Cụm chủ đề
            ser_tc = ccd.cluster_series(ac["tat_ca_url"], *cur_tc, ac["thi_truong"], unit=unit_tc)
            if ser_tc:
                u_lbl = unit_tc.lower()
                ch1, ch2, ch3 = st.columns(3)
                with ch1:
                    st.altair_chart(daily_chart(ser_tc, "clicks", f"Lượt nhấp cụm theo {u_lbl}"), width="stretch")
                with ch2:
                    st.altair_chart(daily_chart(ser_tc, "impressions", f"Hiển thị cụm theo {u_lbl}"), width="stretch")
                with ch3:
                    pos_ch = daily_chart(ser_tc, "position", f"Vị trí TB cụm theo {u_lbl}", reverse=True, fmt=".1f")
                    if pos_ch is not None:
                        st.altair_chart(pos_ch, width="stretch")

            # ---- Bảng chi tiết tất cả URL trong cụm (Pillar, Category, Cluster) + Kiểm tra link nội bộ
            st.markdown(f"**Bảng theo dõi tất cả URL trong cụm ({len(active_an['rows_url'])} URL: Pillar, Category & Cluster)**")
            vt_order = {"pillar": 0, "category": 1, "cluster": 2}
            url_tc_rows = []
            for r in sorted(active_an["rows_url"], key=lambda x: (vt_order.get(x["vai_tro"], 9), -x["cur"]["clicks"])):
                if nn_tc != "Cả hai" and ngon_ngu(r["path"]) != nn_tc.lower():
                    continue
                lk_status = "Trang đích Pillar" if r["vai_tro"] == "pillar" else (
                    "✅ Đã trỏ về Pillar" if r["link_toi_pillar"] else "🔴 Chưa link về Pillar"
                )
                row_d = {
                    "Vai trò": r["vai_tro_nhan"],
                    "URL": r["path"],
                    "Link → Pillar": lk_status,
                    "Anchor text về Pillar": r.get("anchor_pillar") or "–",
                    "Nhận link từ Pillar/Category": "✅ Có" if r.get("nhan_tu_pillar_cat") else "⚪ Chưa",
                }
                for code_m in hien_thi_ac:
                    if code_m == "su_kien":
                        row_d[chi_so_map.get("su_kien", "Sự kiện chính")] = r["cur"]["su_kien"]
                    elif code_m.startswith("ev:"):
                        row_d[chi_so_map.get(code_m, code_m[3:])] = r["cur"].get(code_m, 0)
                    elif code_m == "nguoi_bam":
                        row_d["Người bấm sự kiện"] = r["cur"]["nguoi_bam"]
                    elif code_m == "clicks":
                        row_d["Lượt nhấp"] = r["cur"]["clicks"]
                        if prev_tc:
                            row_d["Nhấp kỳ trước"] = r["prev"]["clicks"]
                    elif code_m == "impressions":
                        row_d["Lượt hiển thị"] = r["cur"]["impressions"]
                    elif code_m == "ctr":
                        row_d["CTR %"] = r["cur"]["ctr"] if r["cur"]["impressions"] else None
                    elif code_m == "vi_tri":
                        row_d["Vị trí"] = round(r["cur"]["position"], 1) if r["cur"]["position"] else None
                        if prev_tc:
                            row_d["Kỳ trước"] = round(r["prev"]["position"], 1) if r["prev"]["position"] else None
                    elif code_m == "dat":
                        row_d["Đạt"] = "✅" if r["cur"]["position"] and r["cur"]["position"] <= ac["muc_tieu"] else ""
                    elif code_m == "thoi_gian_tb":
                        row_d["Thời gian TB"] = r["cur"]["thoi_gian_tb"] if r["cur"]["phien"] else None
                    elif code_m == "phien":
                        row_d["Phiên (GA4)"] = r["cur"]["phien"]
                    elif code_m == "ty_le_tuong_tac":
                        row_d["Tương tác %"] = r["cur"]["ty_le_tuong_tac"] if r["cur"]["phien"] else None
                url_tc_rows.append(row_d)
            show_table(so_hoa(pd.DataFrame(url_tc_rows), ["Vị trí", "Kỳ trước", "Nhấp kỳ trước", "CTR %", "Tương tác %", "Thời gian TB"]),
                       f"tc-urls-tbl-{active_cid}",
                       column_config={"Vị trí": st.column_config.NumberColumn(format="%.1f"),
                                      "Kỳ trước": st.column_config.NumberColumn(format="%.1f"),
                                      "CTR %": st.column_config.NumberColumn(format="%.1f"),
                                      "Tương tác %": st.column_config.NumberColumn(format="%.1f"),
                                      "Nhấp kỳ trước": st.column_config.NumberColumn(format="%d")},
                       format_map={"Thời gian TB": lambda v: "–" if v is None or pd.isna(v) else tdu.fmt_thoi_gian(v)})

            # ---- Bảng theo dõi Từ khoá của Cụm chủ đề
            st.markdown(f"**Từ khoá thuộc Cụm chủ đề ({len(active_an['rows_tk'])} từ khoá)**")
            if not active_an["rows_tk"]:
                st.caption("Chưa gắn Bộ từ khoá hoặc nhập Từ khoá riêng cho chủ đề này – vào Quản lý Cụm chủ đề › Từ khoá & Trang đích của cụm để thêm.")
            else:
                kw_tc_rows = []
                for k in active_an["rows_tk"]:
                    kw_tc_rows.append({
                        "Từ khoá": k["tu_khoa"],
                        "Vị trí": round(k["cur"]["position"], 1) if k["cur"]["position"] else None,
                        "Kỳ trước": round(k["prev"]["position"], 1) if k["prev"].get("position") else None,
                        "Đạt": "✅" if k["cur"]["position"] and k["cur"]["position"] <= ac["muc_tieu"] else "",
                        "Lượt nhấp": k["cur"]["clicks"],
                        "Lượt hiển thị": k["cur"]["impressions"],
                        "Trang đang xếp hạng (GSC)": k["cur"]["top_page"] or "–",
                        "Trang đích": k.get("trang_dich") or "",
                    })
                show_table(so_hoa(pd.DataFrame(kw_tc_rows), ["Vị trí", "Kỳ trước"]), f"tc-kw-tbl-{active_cid}",
                           column_config={"Vị trí": st.column_config.NumberColumn(format="%.1f"),
                                          "Kỳ trước": st.column_config.NumberColumn(format="%.1f")})
                kws_inline = ccd.list_cluster_keywords(active_cid)
                if kws_inline:
                    with st.expander(f"Chỉnh sửa nhanh từ khoá & Trang đích của chủ đề \"{ac['ten']}\" ({len(kws_inline)} từ khoá)",
                                     key=f"exp-tc-inl-{active_cid}"):
                        KDAT_INL = "— không đặt —"
                        inl_ver = st.session_state.get(f"tc-inl-ver-{active_cid}", 0)
                        inl_df = pd.DataFrame([
                            {
                                "Xoá": False,
                                "Từ khoá": k_it["tu_khoa"],
                                "Kiểu khớp": tk.KIEU_KHOP.get(k_it.get("kieu") or "chinh_xac", "Đúng từ khoá"),
                                "Trang đích": k_it.get("trang_dich") or KDAT_INL,
                                "Ghi chú": k_it.get("ghi_chu") or "",
                            }
                            for k_it in kws_inline
                        ])
                        ed_inl = st.data_editor(
                            inl_df, hide_index=True, width="stretch", num_rows="dynamic",
                            key=f"tc-inl-ed-{active_cid}-{inl_ver}",
                            column_config={
                                "Xoá": st.column_config.CheckboxColumn(width="small"),
                                "Từ khoá": st.column_config.TextColumn(required=True),
                                "Kiểu khớp": st.column_config.SelectboxColumn(options=list(tk.KIEU_KHOP.values()), required=True),
                                "Trang đích": st.column_config.TextColumn(
                                    help="Nhập 1 hoặc nhiều đường dẫn đích (cách nhau dấu phẩy, vd: /bai-1/, /bai-2/)"
                                ),
                                "Ghi chú": st.column_config.TextColumn(),
                            },
                        )
                        ib1, ib2 = st.columns([1.8, 2.6])
                        if ib1.button("Lưu thay đổi từ khoá & Trang đích", type="primary", key=f"tc-inl-save-{active_cid}"):
                            inv_k = {v: k for k, v in tk.KIEU_KHOP.items()}
                            items_inl = []
                            for _, r_i in ed_inl.iterrows():
                                if r_i.get("Xoá"):
                                    continue
                                kw_i = "" if pd.isna(r_i.get("Từ khoá")) else str(r_i.get("Từ khoá") or "").strip()
                                if not kw_i:
                                    continue
                                kieu_i = "" if pd.isna(r_i.get("Kiểu khớp")) else str(r_i.get("Kiểu khớp") or "").strip()
                                td_i = "" if pd.isna(r_i.get("Trang đích")) else str(r_i.get("Trang đích") or "").strip()
                                if td_i == KDAT_INL:
                                    td_i = ""
                                gc_i = "" if pd.isna(r_i.get("Ghi chú")) else str(r_i.get("Ghi chú") or "").strip()
                                items_inl.append({"tu_khoa": kw_i, "kieu": inv_k.get(kieu_i, "chinh_xac"), "trang_dich": td_i, "ghi_chu": gc_i})
                            ccd.replace_cluster_keywords(active_cid, items_inl)
                            dat_chon_id("tc-active-id", active_cid, "tc_active_id")
                            st.session_state[f"tc-inl-ver-{active_cid}"] = inl_ver + 1
                            cached_phan_tich_cum.clear()
                            st.toast(f"Đã cập nhật {len(items_inl)} từ khoá cho \"{ac['ten']}\"")
                            st.rerun()
                        if ib2.button("Tự động khớp lại Trang đích theo tên bài trong cụm", key=f"tc-inl-auto-{active_cid}"):
                            n_ch = ccd.auto_assign_cluster_keyword_targets(active_cid)
                            dat_chon_id("tc-active-id", active_cid, "tc_active_id")
                            st.session_state[f"tc-inl-ver-{active_cid}"] = inl_ver + 1
                            cached_phan_tich_cum.clear()
                            st.toast(f"Đã cập nhật trang đích cho {n_ch} từ khoá" if n_ch else "Tất cả từ khoá đã khớp đúng bài trong cụm")
                            st.rerun()
        thanh_xuat_nhanh_trang("topic_cluster", "tc-xbc", cur_range=cur_tc, prev_range=prev_tc)
        if site == "live":
            nguon_dong_cuoi("tc")
        st.stop()

    with st.expander("Quản lý nhóm URL" + (f" ({len(groups)} nhóm)" if groups else ""), expanded=not groups, key="exp-ql-urlg"):
        u1, u2, u3, u4 = st.tabs(["Tạo nhanh nhóm gợi ý", "Tạo nhóm", "Thêm / sửa / xoá URL", "Sửa / xoá nhóm"], key="tabs-ql-urlg")
        with u1:
            with st.container(border=True, key="card-form-urlg-goiy"):
                st.html(
                    '<div class="hdr-form-head">'
                    '<span class="hdr-form-step">1</span>'
                    '<span class="hdr-form-title">Tạo nhanh các nhóm URL gợi ý</span>'
                    '</div>'
                )
                st.markdown("Tạo sẵn: " + " · ".join(f"**{t}** ({tt.ten(q)})" for t, _, _, q in tdu.GOI_Y)
                            + " – lấy URL theo loại trang từ lần quét gần nhất. Sửa / thêm / bỏ URL sau được.")
                if st.button("Tạo các nhóm gợi ý", type="primary", disabled=not idx_paths, key="url-goi-y"):
                    n_ = tdu.tao_goi_y(idx_paths)
                    st.toast(f"Đã tạo {n_} nhóm" if n_ else "Các nhóm gợi ý đã có sẵn")
                    st.rerun()
        with u2:
            with st.container(border=True, key="card-form-urlg-new"):
                st.html(
                    '<div class="hdr-form-head">'
                    '<span class="hdr-form-step">1</span>'
                    '<span class="hdr-form-title">Tạo nhóm URL mới</span>'
                    '<span class="hdr-form-sub">Đặt tên nhóm, chọn thị trường, mục tiêu, chỉ số chính và danh sách URL</span>'
                    '</div>'
                )
                c1, c2, c3, c4_cs = st.columns([2.2, 2.0, 1.2, 1.4])
                ng_ten = c1.text_input("Tên nhóm", key="urlg-ten", placeholder="vd. Nhóm trang Sản phẩm – Việt Nam")
                ng_qg = chon_thi_truong_multi("Thị trường (1 hoặc nhiều quốc gia)", "", "urlg-qg", container=c2)
                ng_mt = c3.selectbox("Mục tiêu", list(tk.MUC_TIEU), index=1, format_func=tk.MUC_TIEU.get, key="urlg-mt")
                ng_cs = c4_cs.selectbox("Chỉ số chính", list(chi_so_map), index=list(chi_so_map).index(tdu.CHI_SO_MAC_DINH) if tdu.CHI_SO_MAC_DINH in chi_so_map else 0,
                                        format_func=chi_so_map.get, key="urlg-cs", help=CS_HELP)
                ul1, ul2 = st.columns([1.6, 2.4])
                ng_loai = ul1.multiselect("Lọc URL theo loại trang", LOAI, key="urlg-loai", placeholder="Tất cả loại trang")
                opts_ng = [p for p in idx_paths if not ng_loai or loai_trang(p) in ng_loai]
                ng_urls = ul2.multiselect("URL trong nhóm", opts_ng, key="urlg-urls",
                                          format_func=lambda p: f"{p} · {loai_trang(p)}",
                                          placeholder="Chọn URL (gõ để tìm)")
                ng_paste = st.text_input("Hoặc dán nhanh URL đầy đủ (cách nhau dấu phẩy / khoảng trắng)", key="urlg-paste",
                                         placeholder=f"{ACTIVE_BASE}/bang-gia/, {ACTIVE_BASE}/san-pham/")
                ng_pasted_paths = [tdu.chuan_path(x) for x in (ng_paste or "").replace(",", " ").split() if tdu.chuan_path(x)]
                if st.button("Tạo nhóm", type="primary", disabled=not ng_ten.strip(), key="urlg-tao"):
                    gid = tdu.add_group(ng_ten, ng_qg, ng_mt)
                    tdu.set_chi_so(gid, ng_cs)
                    tdu.add_urls(gid, list(dict.fromkeys(list(ng_urls) + ng_pasted_paths)))
                    dat_chon_id("urlg-chon", gid, "urlg_chon")
                    dat_chon_id("urlg-sua", gid, "urlg_sua")
                    st.toast(f"Đã tạo nhóm \"{ng_ten}\"")
                    st.rerun()
        with u3:
            if not groups:
                st.caption("Tạo nhóm trước.")
            else:
                @fragment_du_an
                def _khung_quan_ly_url_nhom():
                    groups_f = tdu.list_groups()
                    if not groups_f:
                        st.caption("Tạo nhóm trước.")
                        return
                    gid = chon_id_co_nho(
                        "Nhóm đang làm việc", [g["id"] for g in groups_f], "urlg-chon", pref_key="urlg_chon",
                        sync_keys=[("urlg-sua", "urlg_sua")],
                        format_func=lambda i: next(f"{g['ten']} · {tt.ten(g['thi_truong'])}" for g in groups_f if g["id"] == i)
                    )
                    grp_cur = next(g for g in groups_f if g["id"] == gid)
                    have = tdu.list_urls(gid)
                    u_in_ver = st.session_state.get(f"urlg-in-ver-{gid}", 0)
                    with st.container(border=True, key=f"card-form-urlg-add-{gid}"):
                        st.html(
                            '<div class="hdr-form-head">'
                            '<span class="hdr-form-step">1</span>'
                            f'<span class="hdr-form-title">Thêm URL vào nhóm — {html_escape(grp_cur["ten"])} ({len(have)} URL)</span>'
                            '<span class="hdr-form-sub">Chọn từ danh sách URL đã quét hoặc dán nhanh URL đầy đủ</span>'
                            '</div>'
                        )
                        al1, al2 = st.columns([1.5, 2.5])
                        add_loai = al1.multiselect("Lọc theo loại trang", LOAI, key=f"urlg-add-loai-{gid}-{u_in_ver}",
                                                   placeholder="Tất cả loại trang")
                        avail_u = [p for p in idx_paths if p not in have and (not add_loai or loai_trang(p) in add_loai)]
                        add_u = al2.multiselect("Chọn URL có sẵn để thêm", avail_u, key=f"urlg-add-{gid}-{u_in_ver}",
                                                format_func=lambda p: f"{p} · {loai_trang(p)}",
                                                placeholder="Chọn URL (gõ để tìm)")
                        _base_now = (config.load_config().get("sites", {}).get("live", {}).get("base") or ACTIVE_BASE).rstrip("/")
                        paste_u = st.text_input("Hoặc dán URL đầy đủ / đường dẫn (tự động gợi ý khớp dữ liệu đã có)",
                                                key=f"urlg-paste-{gid}-{u_in_ver}",
                                                placeholder=f"{_base_now}/bang-gia/  hoặc  nhiều URL cách nhau dấu phẩy")
                        pasted_list = [tdu.chuan_path(x) for x in (paste_u or "").replace(",", " ").split() if tdu.chuan_path(x)]
                        if pasted_list:
                            in_crawl = [p for p in pasted_list if p in idx_paths]
                            already = [p for p in pasted_list if p in have]
                            st.caption("Chuẩn hoá đường dẫn: " + ", ".join(f"`{p}`" for p in pasted_list)
                                       + (f" · khớp {len(in_crawl)} URL đã quét" if in_crawl else "")
                                       + (f" · {len(already)} URL đã có trong nhóm" if already else ""))
                        all_to_add = [p for p in dict.fromkeys(list(add_u) + pasted_list) if p not in have]
                        if st.button(f"Thêm {len(all_to_add)} URL" if all_to_add else "Thêm URL",
                                     type="primary", disabled=not all_to_add, key=f"urlg-add-btn-{gid}"):
                            tdu.add_urls(gid, all_to_add)
                            dat_chon_id("urlg-chon", gid, "urlg_chon")
                            st.session_state[f"urlg-in-ver-{gid}"] = u_in_ver + 1
                            st.session_state[f"urlg-ed-ver-{gid}"] = st.session_state.get(f"urlg-ed-ver-{gid}", 0) + 1
                            st.session_state[f"urlg-msg-{gid}"] = f"Đã thêm {len(all_to_add)} URL vào **{grp_cur['ten']}**"
                            rerun_tai_cho()
                        if st.session_state.get(f"urlg-msg-{gid}"):
                            st.success(st.session_state.pop(f"urlg-msg-{gid}"))
                    have = tdu.list_urls(gid)
                    if have:
                        with st.container(border=True, key=f"card-form-urlg-ed-{gid}"):
                            st.html(
                                f'<div class="hdr-form-head">'
                                f'<span class="hdr-form-step">2</span>'
                                f'<span class="hdr-form-title">URL trong nhóm ({len(have)})</span>'
                                f'<span class="hdr-form-sub">Sửa đường dẫn thẳng trong bảng (dán URL đầy đủ cũng được), tích ô Xoá để bỏ</span>'
                                f'</div>'
                            )
                            uver = st.session_state.get(f"urlg-ed-ver-{gid}", 0)
                            ued = st.data_editor(
                                pd.DataFrame([{"Xoá": False, "URL": p} for p in have]), key=f"urlg-ed-{gid}-{uver}",
                                hide_index=True, width="stretch", num_rows="fixed",
                                column_config={"Xoá": st.column_config.CheckboxColumn(width="small"),
                                               "URL": st.column_config.TextColumn(required=True)})
                            recs = ued.to_dict("records")
                            u_del = [o for o, n in zip(have, recs) if n["Xoá"]]
                            u_chg = [(o, "" if pd.isna(n["URL"]) else str(n["URL"] or "").strip()) for o, n in zip(have, recs)
                                     if not n["Xoá"] and ("" if pd.isna(n["URL"]) else str(n["URL"] or "").strip()) != o]
                            ulabel = " · ".join(x for x in (f"sửa {len(u_chg)}" if u_chg else "",
                                                            f"xoá {len(u_del)}" if u_del else "") if x)
                            bu_ed1, bu_ed2 = st.columns([1.8, 2.6])
                            if bu_ed1.button(f"Lưu thay đổi ({ulabel})" if ulabel else "Lưu thay đổi", type="primary",
                                             disabled=not ulabel, key=f"urlg-ed-save-{gid}"):
                                tdu.remove_urls(gid, u_del)
                                errs = [f"{o}: {e}" for o, e in ((o, tdu.rename_url(gid, o, n)) for o, n in u_chg) if e]
                                dat_chon_id("urlg-chon", gid, "urlg_chon")
                                st.session_state[f"urlg-ed-ver-{gid}"] = uver + 1
                                if errs:
                                    st.session_state["urlg-ed-loi"] = errs
                                else:
                                    st.toast(f"Đã lưu ({ulabel})")
                                rerun_tai_cho()
                            if bu_ed2.button("Cập nhật bảng báo cáo nhóm bên dưới", key=f"urlg-ed-sync-main-{gid}"):
                                dat_chon_id("urlg-chon", gid, "urlg_chon")
                                st.rerun()
                            for e in st.session_state.pop("urlg-ed-loi", []):
                                st.error(f"Chưa lưu được: {e}")

                _khung_quan_ly_url_nhom()
        with u4:
            if not groups:
                st.caption("Chưa có nhóm nào.")
            else:
                @fragment_du_an
                def _khung_sua_xoa_nhom_url():
                    groups_f = tdu.list_groups()
                    if not groups_f:
                        st.caption("Chưa có nhóm nào.")
                        return
                    eid = chon_id_co_nho(
                        "Nhóm", [g["id"] for g in groups_f], "urlg-sua", pref_key="urlg_sua",
                        sync_keys=[("urlg-chon", "urlg_chon")],
                        format_func=lambda i: next(f"{g['ten']} · {tt.ten(g['thi_truong'])}" for g in groups_f if g["id"] == i)
                    )
                    eg = next(g for g in groups_f if g["id"] == eid)
                    with st.container(border=True, key=f"card-form-urlg-edit-{eid}"):
                        st.html(
                            '<div class="hdr-form-head">'
                            '<span class="hdr-form-step">1</span>'
                            f'<span class="hdr-form-title">Sửa thông tin hoặc xoá nhóm URL — {html_escape(eg["ten"])} ({eg["n"]} URL)</span>'
                            '</div>'
                        )
                        e1, e2, e3, e4_cs = st.columns([2.2, 2.0, 1.2, 1.4])
                        e_ten = e1.text_input("Tên nhóm", value=eg["ten"], key=f"urlg-eten-{eid}")
                        e_qg = chon_thi_truong_multi("Thị trường (1 hoặc nhiều quốc gia)", eg["thi_truong"],
                                                     f"urlg-eqg-{eid}", container=e2)
                        e_mt = e3.selectbox("Mục tiêu", list(tk.MUC_TIEU), index=list(tk.MUC_TIEU).index(eg["muc_tieu"])
                                            if eg["muc_tieu"] in tk.MUC_TIEU else 1, format_func=tk.MUC_TIEU.get,
                                            key=f"urlg-emt-{eid}")
                        _cfg_now = config.load_config()
                        cs_ = eg.get("chi_so_chinh") if tdu.hop_le_chi_so(eg.get("chi_so_chinh"), _cfg_now) else tdu.CHI_SO_MAC_DINH
                        cs_opts = list(chi_so_map)
                        if cs_ not in cs_opts:
                            cs_opts.append(cs_)
                        e_cs = e4_cs.selectbox("Chỉ số chính", cs_opts, index=cs_opts.index(cs_),
                                               format_func=lambda k: chi_so_map.get(k, k), key=f"urlg-ecs-{eid}", help=CS_HELP)
                        s1, s_sync, s2 = st.columns([1.2, 2.0, 2.6])
                        if s1.button("Lưu", type="primary", key=f"urlg-luu-{eid}"):
                            tdu.update_group(eid, e_ten, e_qg, e_mt)
                            tdu.set_chi_so(eid, e_cs)
                            dat_chon_id("urlg-sua", eid, "urlg_sua")
                            dat_chon_id("urlg-chon", eid, "urlg_chon")
                            st.session_state[f"urlg-sua-msg-{eid}"] = f"Đã cập nhật nhóm **{e_ten}**"
                            rerun_tai_cho()
                        if s_sync.button("Cập nhật bảng báo cáo nhóm bên dưới", key=f"urlg-sync-main-{eid}"):
                            dat_chon_id("urlg-sua", eid, "urlg_sua")
                            st.rerun()
                        if st.session_state.get(f"urlg-sua-msg-{eid}"):
                            st.success(st.session_state.pop(f"urlg-sua-msg-{eid}"))
                        sure = s2.checkbox(f"Xoá nhóm \"{eg['ten']}\"", key=f"urlg-xoa-ok-{eid}")
                        if s2.button("Xoá nhóm", disabled=not sure, key=f"urlg-xoa-{eid}"):
                            tdu.delete_group(eid)
                            st.rerun()

                _khung_sua_xoa_nhom_url()
    if not groups:
        st.info("Chưa có nhóm URL nào – bấm **Tạo các nhóm gợi ý** ở khung trên để bắt đầu nhanh.")
        st.stop()

    cur, prev, unit, nn_url = ky_card("url", nn=True)
    groups_hien_thi = chon_bo_hien_thi(
        groups, "urlg", "urlg_nhom_hien_thi", "nhóm URL",
        active_id_key="urlg-chon",
        format_item=lambda g: f"{g['ten']} · {tt.ten(g['thi_truong'])} ({g['n']} URL)",
    )
    if any(g["thi_truong"] for g in groups_hien_thi):
        huong_dan(QG_NOTE)
    for grp in groups_hien_thi:
        paths_all_g = tdu.list_urls(grp["id"])
        paths_g = loc_ngon_ngu(paths_all_g, nn_url)
        cs = grp.get("chi_so_chinh") if tdu.hop_le_chi_so(grp.get("chi_so_chinh"), cfg) else tdu.CHI_SO_MAC_DINH
        hien_thi = tdu.get_chi_so_hien_thi(grp)
        rows_u = tdu.stats(paths_g, cur, prev, grp["thi_truong"])
        sm = tdu.tom_tat(rows_u, grp["muc_tieu"])
        al = tdu.alerts(rows_u)
        c_, p_ = sm["cur"], sm["prev"]
        with st.container(border=True, key=f"card-urlg-{grp['id']}"):
            hd1, hd2 = st.columns([4.4, 1.4], vertical_alignment="center")
            hd1.html(f'<div class="hdr-group"><b>{html_escape(grp["ten"])}</b>'
                     f'<span class="hdr-chip">{tt.ten(grp["thi_truong"])}</span>'
                     f'<span class="hdr-chip">Mục tiêu: {tk.MUC_TIEU.get(grp["muc_tieu"], grp["muc_tieu"])}</span>'
                     f'<span class="hdr-chip">Chỉ số chính: {html_escape(chi_so_map.get(cs, cs))}</span>'
                     + (f'<span class="hdr-chip">{c_["co_so"]} / {sm["n"]} URL có số (GSC)</span>' if paths_g else "")
                     + (f'<span class="hdr-chip">{nn_url}: {len(paths_g)} / {len(paths_all_g)} URL</span>'
                        if nn_url != "Cả hai" else "")
                     + (f'<span class="hdr-chip">🟡 {len(al)} cảnh báo</span>' if al else "") + "</div>")
            all_url_cols_g = _cot_bang_nhom_url(hien_thi, bool(prev), chi_so_map, include_gsc_kw=True)
            cot_url_cur_g = get_saved_table_cols(f"url-tbl-{grp['id']}", all_url_cols_g)
            cot_url_kw_ct = get_saved_table_cols("url-multi-kw", COT_BANG_URL_KW_CT)
            ver_url_pop = st.session_state.get(f"_col_ver_url-tbl-{grp['id']}", 0)
            ver_url_ct = st.session_state.get("_col_ver_url-multi-kw", 0)
            with hd2.popover("Tuỳ chỉnh chỉ số & cột"):
                st.markdown("**1. Chọn các chỉ số hiển thị** (4 chỉ số đầu tiên hiện trên thẻ xem nhanh, toàn bộ hiện trong bảng chi tiết giống GA4):")
                cs_opts_pop = list(chi_so_map)
                if cs not in cs_opts_pop:
                    cs_opts_pop.append(cs)
                pick_cs_main = st.selectbox("Chỉ số chính (đứng đầu)", cs_opts_pop,
                                            index=cs_opts_pop.index(cs),
                                            format_func=lambda k: chi_so_map.get(k, k), key=f"urlg-pop-cs-{grp['id']}")
                other_opts = [k for k in cs_opts_pop if k != pick_cs_main]
                default_others = [k for k in hien_thi if k != pick_cs_main and k in other_opts]
                if len(default_others) < 3:
                    for k_ in tdu.mac_dinh_hien_thi(pick_cs_main):
                        if k_ != pick_cs_main and k_ not in default_others and k_ in other_opts:
                            default_others.append(k_)
                pick_others = st.multiselect("Các chỉ số theo dõi thêm (chọn ít nhất 3 để đủ 4 thẻ xem nhanh)",
                                             other_opts, default=default_others,
                                             format_func=lambda k: chi_so_map.get(k, k), key=f"urlg-pop-ht-{grp['id']}")
                st.markdown("**2. Chọn các cột hiển thị cố định trong bảng URL:**")
                sel_url_col_opts = [c for c in all_url_cols_g if c != "URL"]
                def_url_cols_g = [c for c in cot_url_cur_g if c in sel_url_col_opts]
                pick_url_cols_g = st.multiselect(
                    "Các cột hiển thị bảng URL (cột URL luôn cố định ở đầu)",
                    sel_url_col_opts, default=def_url_cols_g, key=f"urlg-pop-cols-{grp['id']}-{ver_url_pop}"
                )
                st.markdown("**3. Chọn các cột bảng Chi tiết từ khoá truy vấn dẫn tới URL (GSC):**")
                sel_ukw_ct_opts = [c for c in COT_BANG_URL_KW_CT if c != "URL"]
                def_ukw_ct_cols = [c for c in cot_url_kw_ct if c in sel_ukw_ct_opts]
                pick_ukw_ct_cols = st.multiselect(
                    "Các cột bảng chi tiết từ khoá (cột URL luôn cố định ở đầu)",
                    sel_ukw_ct_opts, default=def_ukw_ct_cols, key=f"urlg-pop-ct-cols-{grp['id']}-{ver_url_ct}"
                )
                ub1, ub2 = st.columns(2)
                if ub1.button("Lưu hiển thị nhóm này", type="primary", key=f"urlg-pop-save-{grp['id']}"):
                    tdu.set_chi_so(grp["id"], pick_cs_main)
                    tdu.set_chi_so_hien_thi(grp["id"], [pick_cs_main] + pick_others)
                    set_saved_table_cols(f"url-tbl-{grp['id']}", ["URL"] + pick_url_cols_g, all_url_cols_g)
                    set_saved_table_cols("url-multi-kw", ["URL"] + pick_ukw_ct_cols, COT_BANG_URL_KW_CT)
                    st.toast(f"Đã lưu cấu hình hiển thị cho nhóm \"{grp['ten']}\"")
                    st.rerun()
                if ub2.button("Khôi phục mặc định", key=f"urlg-pop-reset-{grp['id']}"):
                    tdu.set_chi_so(grp["id"], tdu.CHI_SO_MAC_DINH)
                    tdu.set_chi_so_hien_thi(grp["id"], [])
                    set_saved_table_cols(f"url-tbl-{grp['id']}", None, all_url_cols_g)
                    set_saved_table_cols("url-multi-kw", None, COT_BANG_URL_KW_CT)
                    st.toast(f"Đã khôi phục mặc định cho nhóm \"{grp['ten']}\"")
                    st.rerun()
            if not paths_all_g:
                st.caption("Nhóm chưa có URL – thêm ở Quản lý nhóm URL › Thêm / sửa / xoá URL.")
                continue
            if not paths_g:
                st.caption(f"Nhóm không có URL {nn_url} – đổi công tắc Ngôn ngữ trang ở khung kỳ phía trên.")
                continue
            # 4 thẻ xem nhanh: chỉ số chính đứng đầu (khung nổi bật), tiếp theo là 3 chỉ số do người dùng chọn
            the = {
                "su_kien": lambda col: col.metric(
                    chi_so_map.get("su_kien", "Sự kiện chính"), c_["su_kien"],
                    delta=doi(c_["su_kien"], p_["su_kien"] if prev else None),
                    help=f"Nguồn: GA4. Số lần khách bấm {gcfg(cfg)['su_kien_chinh']} trên các trang của nhóm. Có dữ liệu từ "
                         + (f"{tdu.cta_tu()[8:]}/{tdu.cta_tu()[5:7]}/{tdu.cta_tu()[:4]}" if tdu.cta_tu() else "lần đồng bộ tới")
                         + " – kỳ so sánh trước ngày đó thì không so."),
                "nguoi_bam": lambda col: col.metric(
                    "Người bấm sự kiện", c_["nguoi_bam"],
                    delta=doi(c_["nguoi_bam"], p_["nguoi_bam"] if prev else None),
                    help="Nguồn: GA4. Số người dùng bấm sự kiện chính trên các trang của nhóm."),
                "clicks": lambda col: col.metric("Lượt nhấp", f"{c_['clicks']:,}", help="Nguồn: Search Console.",
                                                 delta=doi(c_["clicks"], p_["clicks"] if prev else None)),
                "impressions": lambda col: col.metric("Lượt hiển thị", f"{c_['impressions']:,}", help="Nguồn: Search Console.",
                                                      delta=doi(c_["impressions"], p_["impressions"] if prev else None)),
                "ctr": lambda col: col.metric(
                    "CTR %", f"{c_['ctr']:.1f}%", help="Nguồn: Search Console. Tỷ lệ nhấp = Lượt nhấp / Lượt hiển thị.",
                    delta=f"{c_['ctr'] - p_['ctr']:+.1f} điểm %" if (prev and p_.get("impressions")) else None),
                "dat": lambda col: col.metric(f"Đạt top {grp['muc_tieu']}", f"{c_['dat']} / {sm['n']}",
                                              help=f"Nguồn: Search Console. Số URL có vị trí TB ≤ {grp['muc_tieu']}.",
                                              delta=doi(c_["dat"], p_["dat"] if prev else None)),
                "vi_tri": lambda col: vt_metric(col, "Vị trí TB", f"{c_['vi_tri']:.1f}" if c_["vi_tri"] else "–",
                                                c_["vi_tri"], p_["vi_tri"] if prev else None,
                                                help="Nguồn: Search Console. " + VT_HELP),
                "thoi_gian_tb": lambda col: col.metric(
                    "Thời gian TB trên trang", tdu.fmt_thoi_gian(c_["thoi_gian_tb"]),
                    delta=f"{c_['thoi_gian_tb'] - p_['thoi_gian_tb']:+.0f}s" if (prev and p_.get("phien") and c_.get("phien")) else None,
                    help="Nguồn: GA4. Thời gian tương tác trung bình mỗi phiên trên trang (userEngagementDuration / sessions)."),
                "phien": lambda col: col.metric(
                    "Phiên truy cập", f"{c_['phien']:,}",
                    delta=doi(c_["phien"], p_["phien"] if (prev and p_.get("phien")) else None),
                    help="Nguồn: GA4. Tổng số phiên truy cập vào các trang trong nhóm."),
                "ty_le_tuong_tac": lambda col: col.metric(
                    "Tỷ lệ tương tác", f"{c_['ty_le_tuong_tac']:.1f}%" if c_.get("phien") else "–",
                    delta=f"{c_['ty_le_tuong_tac'] - p_['ty_le_tuong_tac']:+.1f} điểm %" if (prev and p_.get("phien") and c_.get("phien")) else None,
                    help="Nguồn: GA4. Tỷ lệ phiên tương tác (engagedSessions / sessions)."),
            }
            for ev_k in [k for k in chi_so_map if k.startswith("ev:")]:
                the[ev_k] = (lambda ek: lambda col: col.metric(
                    chi_so_map.get(ek, ek[3:]), c_.get(ek) or 0,
                    delta=doi(c_.get(ek) or 0, p_.get(ek) if (prev and p_.get("su_kien") is not None) else None),
                    help=f"Nguồn: GA4. Số lần sự kiện `{ek[3:]}` được kích hoạt trên các trang của nhóm."))(ev_k)
            quick_4 = [k for k in (hien_thi + [k for k in tdu.mac_dinh_hien_thi(cs) if k not in hien_thi]) if k in the][:4]
            m = st.columns(4)
            with m[0].container(key=f"card-cs-{grp['id']}"):     # chỉ số chính – viền màu nhấn (CSS st-key-card-cs-)
                the[quick_4[0]](st)
            for col, k_ in zip(m[1:], quick_4[1:4]):
                the[k_](col)
            if cs.startswith("ev:"):
                khoa_sx = lambda r: (-(r["cur"].get(cs) or 0), -r["cur"]["clicks"])
            else:
                khoa_sx = {
                    "su_kien": lambda r: (-(r["cur"]["su_kien"] or 0), -r["cur"]["clicks"]),
                    "nguoi_bam": lambda r: (-(r["cur"]["nguoi_bam"] or 0), -r["cur"]["clicks"]),
                    "clicks": lambda r: (-r["cur"]["clicks"], -r["cur"]["impressions"]),
                    "impressions": lambda r: (-r["cur"]["impressions"], -r["cur"]["clicks"]),
                    "ctr": lambda r: (-r["cur"]["ctr"], -r["cur"]["impressions"]),
                    "dat": lambda r: (r["cur"]["position"] or 999,),
                    "vi_tri": lambda r: (r["cur"]["position"] or 999,),
                    "thoi_gian_tb": lambda r: (-r["cur"]["thoi_gian_tb"], -r["cur"]["phien"]),
                    "phien": lambda r: (-r["cur"]["phien"], -r["cur"]["clicks"]),
                    "ty_le_tuong_tac": lambda r: (-r["cur"]["ty_le_tuong_tac"], -r["cur"]["phien"]),
                }.get(cs, lambda r: (-r["cur"]["clicks"],))
            with st.expander(f"Xem {sm['n']} URL" + (f" · {len(al)} cảnh báo" if al else ""), key=f"exp-urlg-tbl-{grp['id']}"):
                def _fmt_queries_gsc(r_):
                    qds = r_["cur"].get("queries_detail") or []
                    if not qds:
                        return ""
                    if len(qds) == 1:
                        q0 = qds[0]
                        return f"{q0['query']} (vt {q0['position']:.1f}, {q0['impressions']} HT)" if q0.get("position") else q0["query"]
                    return " · ".join(f"{q['query']} (vt {q['position']:.1f}, {q['impressions']} HT)" for q in qds[:5])

                sorted_rows_u = sorted(rows_u, key=khoa_sx)
                tbl_rows = []
                for r in sorted_rows_u:
                    row_d = {"URL": r["path"], "Loại trang": loai_trang(r["path"])}
                    for code_m in hien_thi:
                        if code_m == "su_kien":
                            row_d[chi_so_map.get("su_kien", "Sự kiện chính")] = r["cur"]["su_kien"]
                            if prev:
                                row_d["Sự kiện kỳ trước"] = r["prev"]["su_kien"]
                        elif code_m.startswith("ev:"):
                            row_d[chi_so_map.get(code_m, code_m[3:])] = r["cur"].get(code_m, 0)
                        elif code_m == "nguoi_bam":
                            row_d["Người bấm sự kiện"] = r["cur"]["nguoi_bam"]
                        elif code_m == "clicks":
                            row_d["Lượt nhấp"] = r["cur"]["clicks"]
                            if prev:
                                row_d["Nhấp kỳ trước"] = r["prev"]["clicks"]
                        elif code_m == "impressions":
                            row_d["Lượt hiển thị"] = r["cur"]["impressions"]
                        elif code_m == "ctr":
                            row_d["CTR %"] = r["cur"]["ctr"] if r["cur"]["impressions"] else None
                        elif code_m == "vi_tri":
                            row_d["Vị trí"] = round(r["cur"]["position"], 1) if r["cur"]["position"] else None
                            if prev:
                                row_d["Kỳ trước"] = round(r["prev"]["position"], 1) if r["prev"]["position"] else None
                        elif code_m == "dat":
                            row_d["Đạt"] = "✅" if r["cur"]["position"] and r["cur"]["position"] <= grp["muc_tieu"] else ""
                        elif code_m == "thoi_gian_tb":
                            row_d["Thời gian TB"] = r["cur"]["thoi_gian_tb"] if r["cur"]["phien"] else None
                        elif code_m == "phien":
                            row_d["Phiên (GA4)"] = r["cur"]["phien"]
                        elif code_m == "ty_le_tuong_tac":
                            row_d["Tương tác %"] = r["cur"]["ty_le_tuong_tac"] if r["cur"]["phien"] else None
                    row_d["Số từ khoá (GSC)"] = int(r["cur"].get("so_tu_khoa") or 0)
                    row_d["Từ khoá chính (GSC)"] = r["cur"].get("top_query") or ""
                    row_d["Các từ khoá truy vấn (GSC)"] = _fmt_queries_gsc(r)
                    tbl_rows.append(row_d)
                num_cols = ["Sự kiện kỳ trước", "Vị trí", "Kỳ trước", "Nhấp kỳ trước", "CTR %", "Tương tác %", "Thời gian TB"]
                sel_u_row = show_table(
                    so_hoa(pd.DataFrame(tbl_rows), num_cols), f"url-tbl-{grp['id']}",
                    column_config={"Vị trí": st.column_config.NumberColumn(format="%.1f"),
                                   "Kỳ trước": st.column_config.NumberColumn(format="%.1f"),
                                   "CTR %": st.column_config.NumberColumn(format="%.1f"),
                                   "Tương tác %": st.column_config.NumberColumn(format="%.1f"),
                                   "Nhấp kỳ trước": st.column_config.NumberColumn(format="%d"),
                                   "Sự kiện kỳ trước": st.column_config.NumberColumn(format="%d"),
                                   "Số từ khoá (GSC)": st.column_config.NumberColumn(format="%d"),
                                   "Sự kiện chính": st.column_config.NumberColumn(help="GA4 – số lần bấm trên trang"),
                                   "Các từ khoá truy vấn (GSC)": st.column_config.TextColumn(width="large")},
                    format_map={"Thời gian TB": lambda v: "–" if v is None or pd.isna(v) else tdu.fmt_thoi_gian(v)})
                sel_u_path = str(sel_u_row.get("URL") or "").strip() if sel_u_row is not None else ""
                if sel_u_path:
                    target_urls_kw = [r for r in sorted_rows_u if r["path"] == sel_u_path]
                else:
                    target_urls_kw = [r for r in sorted_rows_u if (r["cur"].get("so_tu_khoa") or 0) > 0]
                if target_urls_kw:
                    multi_kw_rows = []
                    for r_u in target_urls_kw:
                        qds_u = r_u["cur"].get("queries_detail") or []
                        sum_q_imp = sum(q["impressions"] for q in qds_u)
                        tot_imp_u = max(r_u["cur"].get("impressions") or 0, sum_q_imp, 1)
                        for idx_q, qd_ in enumerate(qds_u, 1):
                            multi_kw_rows.append({
                                "URL": r_u["path"],
                                "Thứ tự từ khoá": f"#{idx_q}" + (" (Chính)" if idx_q == 1 else ""),
                                "Từ khoá truy vấn (GSC)": qd_["query"],
                                "Vị trí TB": round(qd_["position"], 1) if qd_.get("position") else None,
                                "Lượt nhấp": qd_["clicks"],
                                "Lượt hiển thị": qd_["impressions"],
                                "Tỷ trọng hiển thị %": round(qd_["impressions"] / tot_imp_u * 100, 1),
                            })
                    if sel_u_path:
                        st.markdown(f"**Chi tiết từ khoá truy vấn dẫn tới URL `{sel_u_path}` trong GSC ({len(multi_kw_rows)} từ khoá)**")
                        if multi_kw_rows:
                            show_table(pd.DataFrame(multi_kw_rows), f"url-multi-kw-{grp['id']}", hint=False)
                        else:
                            st.caption(f"URL `{sel_u_path}` chưa có từ khoá truy vấn nào hiển thị tên trong GSC ở kỳ này (chưa có lượt hiển thị hoặc truy vấn quá ít nên Google ẩn danh).")
                    elif multi_kw_rows:
                        st.markdown(f"**Chi tiết từ khoá truy vấn dẫn tới URL trong GSC ({len(target_urls_kw)} URL · {len(multi_kw_rows)} từ khoá)**")
                        show_table(pd.DataFrame(multi_kw_rows), f"url-multi-kw-{grp['id']}", hint=False)
                if al:
                    show_issues(al, f"url-al-{grp['id']}", default_levels=("loi", "canh_bao", "thong_tin"))

    tieu_de("Biểu đồ một URL", sub=True)
    g1, g2 = st.columns([1.8, 3.2])
    gsel = chon_id_co_nho(
        "Nhóm", [g["id"] for g in groups_hien_thi if g["n"]] or [g["id"] for g in groups if g["n"]] or [groups[0]["id"]], "url-chart-g",
        pref_key="url_chart_g", container=g1,
        format_func=lambda i: next(f"{g['ten']} · {tt.ten(g['thi_truong'])}" for g in groups if g["id"] == i)
    )
    gg = next(g for g in groups if g["id"] == gsel)
    pths = tdu.list_urls(gsel)
    if pths:
        with g2:
            up = chon_url_co_loc("URL", pths, f"url-chart-{gsel}", allow_empty=False)
        ser = tdu.series(up, *cur, gg["thi_truong"])
        if not ser:
            st.caption("URL chưa có lượt hiển thị nào trong kỳ (trên thị trường này).")
        else:
            vi_tri_chart(ser, unit, up)
    thanh_xuat_nhanh_trang("nhom_url", "url-xbc", cur_range=cur, prev_range=prev)
    if site == "live":
        nguon_dong_cuoi("url")
