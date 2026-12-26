"""Giao diện mục Cài đặt (Dự án, Trang theo dõi, Quy tắc nội dung, Google, Lịch, Thông báo, Sao lưu)."""
from ui import bind_ctx, fragment_du_an

def render_cai_dat(ctx):
    bind_ctx(globals(), ctx)
    from seo import cai_dat as cd

    _cur_cd_proj = du_an.dang_chon() or {}
    _cd_ma = _cur_cd_proj.get("ma") or "root"
    _cd_ten = _cur_cd_proj.get("ten") or ACTIVE_HOST
    cd_ver_num = int(st.session_state.get("cd-ver", 0) or 0)
    cd_ver = f"{_cd_ma}-{cd_ver_num}"       # gắn mã dự án + số phiên bản → chuyển website là mọi tab cài đặt nạp đúng website đó

    tieu_de("Cài đặt", "Sửa cài đặt ngay tại đây – mỗi tab một nút **Lưu** (chỉ áp dụng riêng cho website đang mở). "
                       "Trước mỗi lần lưu, công cụ tự **sao lưu** file cài đặt (xem / khôi phục ở tab *Sao lưu*) và chỉ ghi "
                       f"đúng mục đã đổi, giữ nguyên ghi chú trong file.\n\nFile cài đặt của dự án đang mở: `{CONFIG_PATH}` "
                       "– vẫn mở bằng Notepad được (tab *Sao lưu*).",
            tom_tat=f"Đang chỉnh cài đặt riêng của: {_cd_ten} ({ACTIVE_HOST}) · mỗi tab một nút Lưu · tự sao lưu trước khi ghi")

    def cd_luu(thay_doi, errs, ten):
        """Lưu các mục đã đổi; báo lỗi nếu có. thay_doi: {keys: (cũ, mới)}."""
        if errs:
            for e in errs:
                st.error(e)
            return
        doi = {k: moi for k, (cu, moi) in thay_doi.items() if cd._thuan(cu) != cd._thuan(moi)}
        if not doi:
            st.info("Chưa có gì thay đổi.")
            return
        bk, err = cd.luu(doi, ly_do=ten)
        if err:
            st.error(err)
            return
        if ten == "lich-luu-tru":
            from seo import bao_cao as _bc_cd
            _bc_cd.cap_nhat(log=None, cfg=load_config())
        st.cache_data.clear()
        st.session_state["cd-ver"] = cd_ver_num + 1
        st.session_state["cd-msg"] = f"Đã lưu {len(doi)} mục ({ten}) cho {_cd_ten} · bản cũ sao lưu: {bk.name}"
        st.rerun()

    if st.session_state.get("cd-msg"):
        st.success(st.session_state.pop("cd-msg"))

    def cd_ds(label, items, key, help_=None):
        """Bảng sửa một danh sách đường dẫn (thêm dòng ở cuối bảng, chọn dòng + Delete để xoá)."""
        ed = st.data_editor(pd.DataFrame({label: list(items or [])}, dtype="object"), num_rows="dynamic", hide_index=True,
                            width="stretch", key=f"{key}-{cd_ver}",
                            column_config={label: st.column_config.TextColumn(label, width="large", help=help_)})
        return [str(x).strip() for x in ed[label].tolist() if x is not None and str(x).strip()]

    tab = tab_bar(["Dự án & Website", "Trang theo dõi", "Quy tắc nội dung", "Ngưỡng & Google", "Quét & tốc độ", "Lịch & lưu trữ",
                   "Thông báo Email / Telegram", "Kết nối Google", "Sao lưu"], "cd-tab", "cd_tab")
    cwv_cfg = cfg.get("cwv") or {}

    if tab == "Dự án & Website":
        huong_dan("Quản lý toàn bộ các **Dự án / Website** đang theo dõi trên công cụ này:\n\n"
                  "- **Thêm mới**: Bấm nút **Thêm Website mới** ở góc phải trên.\n"
                  "- **Chuyển đổi nhanh**: Bấm **Mở dự án** ngay trên thẻ của website muốn làm việc (hoặc chọn ở góc trên thanh bên trái).\n"
                  "- **Sửa / Gỡ bỏ**: Mỗi website đều có nút **Sửa thông tin** và **Gỡ dự án** trực tiếp ngay trên thẻ dự án, thao tác độc lập cho từng website.\n"
                  "- Mỗi dự án lưu riêng kho dữ liệu (`seo.db`), file cấu hình (`cau-hinh.yaml`), bộ từ khoá, nhóm URL và báo cáo Excel.")
        all_projs = du_an.danh_sach()
        cur_p = du_an.dang_chon() or {}
        cur_ma_open = cur_p.get("ma")

        hd_c1, hd_c2 = st.columns([3.2, 1.3], vertical_alignment="center")
        hd_c1.markdown(f"#### Danh sách Website đang quản lý ({len(all_projs)} dự án)")
        if hd_c2.button("Thêm Website mới", type="primary", width="stretch", key="cd-da-add-top"):
            them_du_an_dialog()

        if not all_projs:
            st.info("Chưa có dự án website nào được thiết lập. Bấm **Thêm Website mới** ở trên để bắt đầu.")
        else:
            for p_item in all_projs:
                p_ma = p_item["ma"]
                is_active = (p_ma == cur_ma_open)
                tk_p = du_an.thong_ke_nhanh(p_ma)
                p_cfg_i = cfg if is_active else (du_an.doc_cau_hinh_du_an(p_ma) or {})
                g_pi = p_cfg_i.get("google") or {}
                gsc_val = g_pi.get("gsc_site_url") or p_item.get("gsc_site_url") or "–"
                ga4_raw_p = str(g_pi.get("ga4_property_id") or p_item.get("ga4_property_id") or "").strip()
                if not ga4_raw_p and p_item.get("dung_goc"):
                    from seo.config import load_env as _load_env_cd
                    _env_ga4 = str(_load_env_cd().get("GA4_PROPERTY_ID") or "").replace("properties/", "").strip()
                    ga4_val = f"{_env_ga4} (.env)" if _env_ga4 else "Chưa điền"
                else:
                    ga4_val = ga4_raw_p or "Chưa điền"
                sk_val = g_pi.get("su_kien_chinh_ga4") or g_pi.get("su_kien_chinh") or p_item.get("su_kien_chinh_ga4") or "cta_click"
                loc_val = ((p_cfg_i.get("sites") or {}).get("local") or {}).get("base") or p_item.get("local_base") or ""
                tgen_val = tam_gac_en(p_cfg_i) if p_cfg_i else bool(p_item.get("tam_gac_en", bool(p_item.get("dung_goc"))))
                lich_lbl_p = tu_dong.nhan_lich_ngan(p_cfg_i) if p_cfg_i else tu_dong.CHE_DO_LICH_NGAN.get(p_item.get("che_do_lich", "mac_dinh"), "🟢 Tự động hằng ngày")
                scan_summary = (
                    f"{tk_p['so_ban_quet']} bản quét · lần cuối {ngay_than_thien(tk_p['lan_quet_cuoi'])} ({tk_p['so_url']} URL) · {tk_p['db_mb']:.1f} MB"
                    if tk_p["so_ban_quet"] else "Chưa quét lần nào"
                )
                card_key = f"card-proj-active-{p_ma}" if is_active else f"card-proj-item-{p_ma}"
                with st.container(border=True, key=card_key):
                    r_info, r_actions = st.columns([3.3, 1.9], vertical_alignment="center")
                    badge_html = (
                        '<span class="hdr-proj-badge is-active">🟢 Đang làm việc</span>'
                        if is_active else '<span class="hdr-proj-badge">⚪ Sẵn sàng</span>'
                    )
                    r_info.html(
                        f'<div class="hdr-proj-head">'
                        f'<span class="hdr-proj-title">{html_escape(p_item.get("ten") or p_ma)}</span>'
                        f'{badge_html}'
                        f'<a class="hdr-proj-domain" href="{html_escape(p_item.get("base") or "#")}" target="_blank" rel="noopener">'
                        f'{html_escape(p_item.get("base") or "–")} ↗</a>'
                        f'</div>'
                        f'<div class="hdr-proj-meta">'
                        f'<span><b>Lịch:</b> {html_escape(lich_lbl_p)}</span>'
                        f'<span><b>GSC:</b> {html_escape(gsc_val)}</span>'
                        f'<span><b>GA4:</b> {html_escape(ga4_val)}</span>'
                        f'<span><b>Sự kiện:</b> {html_escape(sk_val)}</span>'
                        + ('<span><b>EN:</b> Đang tạm gác</span>' if tgen_val else '')
                        + (f'<span><b>Local:</b> {html_escape(loc_val)}</span>' if loc_val else '')
                        + f'<span><b>Dữ liệu:</b> {html_escape(scan_summary)}</span>'
                        f'</div>'
                    )
                    with r_actions:
                        ac1, ac2, ac3 = st.columns([1.25, 1.15, 0.95])
                        if is_active:
                            ac1.button("Đang mở", disabled=True, width="stretch", key=f"cd-p-open-{p_ma}")
                        else:
                            if ac1.button("Mở dự án", type="primary", width="stretch", key=f"cd-p-open-{p_ma}"):
                                dat_chuyen_du_an(p_ma, msg=f"Đã chuyển sang dự án \"{p_item.get('ten') or p_ma}\".")
                                st.rerun()
                        if ac2.button("Sửa", width="stretch", key=f"cd-p-edit-{p_ma}", help="Chỉnh sửa tên, URL, Search Console, GA4, từ khoá thương hiệu"):
                            sua_du_an_dialog(p_ma)
                        if ac3.button("Gỡ", width="stretch", key=f"cd-p-del-{p_ma}", help="Gỡ website này khỏi danh sách quản lý"):
                            xoa_du_an_dialog(p_ma)

                    if is_active:
                        _valid_env = [k for k, v in cfg["sites"].items() if (v.get("base") or "").strip()] or ["live"]
                        if len(_valid_env) > 1:
                            if st.session_state.get("cd-da-env-radio") not in _valid_env:
                                st.session_state["cd-da-env-radio"] = st.session_state.get("site") if st.session_state.get("site") in _valid_env else "live"
                            sel_env = st.radio(
                                "Môi trường đang xem dữ liệu (mặc định luôn là Website chính – chỉ đổi khi cần kiểm tra bản Local)",
                                _valid_env,
                                format_func=lambda k: f"{cfg['sites'][k]['ten']} ({cfg['sites'][k].get('base')})",
                                horizontal=True, key="cd-da-env-radio",
                            )
                            if sel_env != st.session_state.get("site", "live"):
                                st.session_state["site"] = sel_env
                                st.rerun()

            with st.expander(f"Chỉnh sửa nhanh Website đang mở ({cur_p.get('ten') or ACTIVE_HOST})", expanded=(len(all_projs) == 1)):
                g_cfg = cfg.get("google") or {}
                _da_sfx = cd_ver
                d1, d2 = st.columns(2)
                e_ten = d1.text_input("Tên dự án / Thương hiệu", value=cur_p.get("ten") or ACTIVE_HOST, key=f"cd-da-ten-{_da_sfx}")
                e_base = d2.text_input("URL trang chủ (Domain chính)", value=site_base(cfg, "live"), key=f"cd-da-base-{_da_sfx}")
                d3, d4 = st.columns(2)
                e_gsc = d3.text_input("Thuộc tính Search Console (GSC_SITE_URL)",
                                      value=g_cfg.get("gsc_site_url") or cur_p.get("gsc_site_url") or f"{ACTIVE_BASE}/",
                                      help="Kiểu Tiền tố URL: https://ten-mien.com/ · Kiểu Miền: sc-domain:ten-mien.com", key=f"cd-da-gsc-{_da_sfx}")
                e_ga4 = d4.text_input("Mã thuộc tính GA4 (GA4_PROPERTY_ID)",
                                      value=str(g_cfg.get("ga4_property_id") or cur_p.get("ga4_property_id") or ""),
                                      help="Dãy số trong GA4 › Quản trị › Chi tiết thuộc tính", key=f"cd-da-ga4-{_da_sfx}")
                d5, d6 = st.columns(2)
                e_sk = d5.text_input("Sự kiện chuyển đổi chính GA4 (nhiều sự kiện cách nhau dấu phẩy)",
                                     value=g_cfg.get("su_kien_chinh_ga4") or g_cfg.get("su_kien_chinh") or cur_p.get("su_kien_chinh_ga4") or "cta_click",
                                     placeholder="VD: cta_click, sign_up, purchase",
                                     key=f"cd-da-sk-{_da_sfx}")
                e_brand = d6.text_input("Từ khoá thương hiệu (Regex)",
                                        value=g_cfg.get("tu_khoa_thuong_hieu") or cur_p.get("tu_khoa_thuong_hieu") or "",
                                        placeholder="VD: tencongty|ten\\s*cong\\s*ty",
                                        key=f"cd-da-brand-{_da_sfx}")
                e_sk_phu = st.text_input(
                    "Hành vi quan tâm mua hàng GA4 (tuỳ chọn · tách riêng, không cộng vào Sự kiện chính)",
                    value=g_cfg.get("su_kien_phu_ga4") or g_cfg.get("su_kien_phu") or cur_p.get("su_kien_phu_ga4") or "",
                    placeholder="VD: pricing_group_select, plan_details_open, before_after_use, faq_open...",
                    key=f"cd-da-sk-phu-{_da_sfx}",
                )
                _cur_local_base = ((cfg.get("sites") or {}).get("local") or {}).get("base") or ""
                _cur_nn_open = str(cfg.get("ngon_ngu_site") or cur_p.get("ngon_ngu_site") or "tu_dong").strip().lower()
                if _cur_nn_open not in CHE_DO_NGON_NGU_TEN:
                    _cur_nn_open = "tu_dong"
                d7, d8 = st.columns([1.4, 1.8])
                e_nn_open = d7.selectbox(
                    "Ngôn ngữ website",
                    list(CHE_DO_NGON_NGU_TEN),
                    index=list(CHE_DO_NGON_NGU_TEN).index(_cur_nn_open),
                    format_func=CHE_DO_NGON_NGU_TEN.get,
                    key=f"cd-da-nn-{_da_sfx}",
                )
                e_local = d8.text_input("URL bản thử nghiệm (Local / Staging – để trống nếu không dùng)",
                                        value=_cur_local_base, key=f"cd-da-local-{_da_sfx}")
                _cur_cd_lich_open = tu_dong.get_lich_config(cfg)["che_do"]
                e_cd_lich_open = st.selectbox(
                    "Lịch quét & Báo cáo định kỳ tự động (tuỳ chỉnh chi tiết từng việc tại tab 'Lịch & lưu trữ')",
                    list(tu_dong.CHE_DO_LICH),
                    index=list(tu_dong.CHE_DO_LICH).index(_cur_cd_lich_open) if _cur_cd_lich_open in tu_dong.CHE_DO_LICH else 0,
                    format_func=tu_dong.CHE_DO_LICH.get,
                    key=f"cd-da-lich-{_da_sfx}",
                )
                _cur_tgen_open = tam_gac_en(cfg)
                e_tgen_open = st.toggle(
                    "Tạm gác bản tiếng Anh (/en/) khỏi \"Việc cần làm\" (tắt nút này khi bắt đầu triển khai SEO bản EN)",
                    value=_cur_tgen_open,
                    disabled=(e_nn_open in ("vi", "en")),
                    key=f"cd-da-tgen-{_da_sfx}",
                    help="Khi BẬT: công cụ vẫn theo dõi đầy đủ số liệu Search Console, GA4 & quét kỹ thuật của /en/, nhưng KHÔNG đưa cảnh báo Google / Suy giảm / GEO của /en/ vào Việc cần làm & Báo cáo. Khi bạn bắt đầu làm bản EN, chỉ cần TẮT nút này rồi bấm Lưu.",
                )
                if st.button("Lưu thông tin Website đang mở", type="primary", key=f"cd-da-save-{_da_sfx}"):
                    old_sk = g_cfg.get("su_kien_chinh_ga4") or g_cfg.get("su_kien_chinh") or cur_p.get("su_kien_chinh_ga4") or "cta_click"
                    old_sk_phu = g_cfg.get("su_kien_phu_ga4") or g_cfg.get("su_kien_phu") or cur_p.get("su_kien_phu_ga4") or ""
                    eff_tgen_open = False if e_nn_open in ("vi", "en") else bool(e_tgen_open)
                    proj_saved = None
                    if cur_p.get("ma"):
                        proj_saved, err = du_an.cap_nhat(
                            cur_p["ma"], ten=e_ten, base=e_base, local_base=e_local,
                            gsc_site_url=e_gsc, ga4_property_id=e_ga4,
                            su_kien_chinh_ga4=e_sk, su_kien_phu_ga4=e_sk_phu, tu_khoa_thuong_hieu=e_brand, ngon_ngu_site=e_nn_open,
                            tam_gac_en=eff_tgen_open, che_do_lich=e_cd_lich_open,
                        )
                    else:
                        proj_saved, err = du_an.tao_moi(
                            ten=e_ten, base=e_base, local_base=e_local,
                            gsc_site_url=e_gsc, ga4_property_id=e_ga4,
                            su_kien_chinh_ga4=e_sk, su_kien_phu_ga4=e_sk_phu, tu_khoa_thuong_hieu=e_brand, ngon_ngu_site=e_nn_open,
                            tam_gac_en=eff_tgen_open, che_do_lich=e_cd_lich_open,
                        )
                    if err:
                        st.error(err)
                    else:
                        st.cache_data.clear()
                        msg_ok = "Đã cập nhật thông tin dự án Website."
                        if (e_sk or "").strip() != (old_sk or "").strip() or (e_sk_phu or "").strip() != (old_sk_phu or "").strip():
                            try:
                                with st.spinner("Đang tự động cập nhật dữ liệu sự kiện GA4 mới từ Google…"):
                                    google_sync(load_config())
                                msg_ok = f"Đã cập nhật thông tin dự án và tự động đồng bộ sự kiện GA4 ({e_sk})."
                            except GoogleError as ge:
                                msg_ok = f"Đã lưu cấu hình sự kiện ({e_sk}) – chưa đồng bộ ngay được: {ge}"
                        st.session_state["cd-ver"] = cd_ver_num + 1
                        if not cur_p.get("ma") and proj_saved:
                            dat_chuyen_du_an(proj_saved["ma"], msg=msg_ok)
                        else:
                            st.session_state["cd-msg"] = msg_ok
                        st.rerun()

        with st.expander("Tuỳ biến Biểu tượng công cụ (Logo thanh bên & Favicon theo mùa)", expanded=False):
            from seo import bieu_tuong as _bt
            cur_bt = _bt.lay_hien_tai()
            st.caption(f"Đang dùng: **{cur_bt['ten']}** (áp dụng đồng bộ cho cả Logo góc trái trên và icon tab trình duyệt).")
            mau_items = list(_bt.MAU_BIEU_TUONG.items())
            cols_bt = st.columns(len(mau_items))
            for col_b, (ma_b, info_b) in zip(cols_bt, mau_items):
                uri_b = _bt.svg_data_uri(info_b["svg"])
                is_cur_b = (cur_bt["kieu"] == "mau" and cur_bt["ma"] == ma_b)
                bdr = "2px solid var(--hdr-accent)" if is_cur_b else "1px solid var(--hdr-line)"
                col_b.html(
                    f'<div style="display:flex;flex-direction:column;align-items:center;gap:6px;padding:8px 4px;'
                    f'border-radius:10px;border:{bdr};background:var(--hdr-card)">'
                    f'<img src="{uri_b}" style="width:44px;height:44px;border-radius:11px;display:block">'
                    f'<div style="font-size:11.5px;text-align:center;line-height:1.25;min-height:28px;color:var(--hdr-text)">'
                    f'{html_escape(info_b["ten"])}</div></div>'
                )
                if col_b.button("Đang dùng" if is_cur_b else "Chọn", disabled=is_cur_b, width="stretch", key=f"cd-bt-{ma_b}"):
                    _bt.chon_mau(ma_b)
                    st.toast(f"Đã đổi biểu tượng sang {info_b['ten']}")
                    st.rerun()
            st.markdown("**Hoặc tải ảnh riêng của bạn (.png, .jpg, .webp, .svg · tối đa 2 MB)**")
            u_bt1, u_bt2 = st.columns([3.0, 1.3], vertical_alignment="bottom")
            up_logo = u_bt1.file_uploader("Chọn ảnh biểu tượng", type=["png", "jpg", "jpeg", "webp", "svg"],
                                          label_visibility="collapsed", key="cd-bt-upload")
            if u_bt2.button("Áp dụng ảnh riêng", type="primary", disabled=up_logo is None, width="stretch", key="cd-bt-apply"):
                ok_l, msg_l = _bt.luu_anh_rieng(up_logo.getvalue(), up_logo.name)
                if ok_l:
                    st.toast(msg_l)
                    st.rerun()
                else:
                    st.error(msg_l)
    elif tab == "Kết nối Google":
        _gs = gsettings()
        if _gs["email"]:
            st.success(f"Đã kết nối bằng tài khoản dịch vụ **{_gs['email']}** (quyền chỉ xem).  \n"
                       f"Search Console: `{_gs.get('gsc_site') or '–'}` · GA4: `{_gs.get('ga4_property') or 'chưa điền'}`")
        else:
            st.info("Chưa kết nối Google – làm theo hướng dẫn bên dưới.")
        ket_noi_google_ui(mo=not _gs["email"])
    elif tab == "Trang theo dõi":
        huong_dan(f"Dán đường dẫn (`/bang-gia/`) hoặc URL đầy đủ của `{ACTIVE_HOST}` – công cụ tự đổi thành đường dẫn, bỏ dòng "
                  "trùng. **Thêm**: gõ vào dòng trống cuối bảng. **Xoá**: tick ô đầu dòng rồi bấm phím Delete (hoặc biểu "
                  "tượng thùng rác trên bảng).\n\n- **Trang chính**: dùng cho *Kiểm tra nhanh* sau upload và cảnh báo mạnh "
                  "hơn khi trang chính có vấn đề.\n- **Đo tốc độ hằng tuần**: lịch tự động đo các trang này mỗi tuần "
                  "(toàn bộ trang được đo hằng tháng).\n- **Cố ý noindex**: không báo lỗi noindex; nếu trang bỗng được "
                  "index / lọt vào sitemap thì báo lỗi.\n- **Chuyển hướng 301 bắt buộc**: URL cũ phải 301 đúng đích.\n"
                  "- **Cặp VI ↔ EN**: chỉ cần cho trang không có hreflang.\n"
                  "- **Phân loại trang riêng (tuỳ chọn)**: Công cụ đã tự động phân loại bằng cả đường dẫn URL, Schema JSON-LD "
                  "và Sitemap con (hỗ trợ cả web URL phẳng `/%postname%/`). Bạn chỉ cần thêm quy tắc ở bảng này nếu muốn ép "
                  "một nhánh đường dẫn đặc thù (vd. `/du-an/` → `Sản phẩm / Dịch vụ`) về đúng nhóm mong muốn.")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Trang chính**")
            tc = cd_ds("Đường dẫn", cfg["trang_chinh"], "cd-tc")
            st.markdown("**Trang cố ý noindex**")
            ni = cd_ds("Đường dẫn", cfg["trang_co_y_noindex"], "cd-ni")
        with c2:
            st.markdown("**Trang đo tốc độ hằng tuần**")
            ct = cd_ds("Đường dẫn", cwv_cfg.get("trang") or [], "cd-cwv")
            st.markdown("**Chuyển hướng 301 bắt buộc**")
            ch_ed = st.data_editor(pd.DataFrame([{"URL cũ": r.get("tu"), "Phải về": r.get("den")}
                                                 for r in cfg["chuyen_huong_bat_buoc"]] or [{"URL cũ": None, "Phải về": None}][:0],
                                                columns=["URL cũ", "Phải về"], dtype="object"),
                                   num_rows="dynamic", hide_index=True, width="stretch", key=f"cd-ch-{cd_ver}")
            st.markdown("**Cặp VI ↔ EN thêm**")
            cp_ed = st.data_editor(pd.DataFrame([{"Trang VI": k, "Trang EN": v} for k, v in (cfg.get("cap_vi_en") or {}).items()],
                                                columns=["Trang VI", "Trang EN"], dtype="object"),
                                   num_rows="dynamic", hide_index=True, width="stretch", key=f"cd-cp-{cd_ver}")
            st.markdown("**Quy tắc phân loại trang riêng (tuỳ chọn cho cấu trúc URL đặc thù)**")
            pl_ed = st.data_editor(
                pd.DataFrame([{"Đường dẫn / Mẫu URL": r.get("mau"), "Loại trang": r.get("loai")}
                              for r in (cfg.get("phan_loai_trang") or []) if isinstance(r, dict)],
                             columns=["Đường dẫn / Mẫu URL", "Loại trang"], dtype="object"),
                num_rows="dynamic", hide_index=True, width="stretch", key=f"cd-pl-{cd_ver}",
                column_config={
                    "Đường dẫn / Mẫu URL": st.column_config.TextColumn(
                        help="Nhập đầu đường dẫn (vd: /du-an/ hoặc /linh-vuc/) hoặc biểu thức Regex (vd: ^/khoa-hoc-)",
                    ),
                    "Loại trang": st.column_config.SelectboxColumn(options=LOAI, required=True),
                },
            )
        if st.button("Lưu trang theo dõi", type="primary", key="cd-save-1"):
            errs = []
            tc2, e = cd.kiem_danh_sach_path(tc, "Trang chính"); errs += e
            ni2, e = cd.kiem_danh_sach_path(ni, "Trang cố ý noindex"); errs += e
            ct2, e = cd.kiem_danh_sach_path(ct, "Trang đo tốc độ"); errs += e
            ch2, e = cd.chuyen_huong_tu_bang([{"tu": r["URL cũ"], "den": r["Phải về"]} for r in ch_ed.to_dict("records")]); errs += e
            cp2, e = cd.cap_vi_en_tu_bang([{"vi": r["Trang VI"], "en": r["Trang EN"]} for r in cp_ed.to_dict("records")]); errs += e
            pl2, e = cd.phan_loai_tu_bang([{"mau": r["Đường dẫn / Mẫu URL"], "loai": r["Loại trang"]} for r in pl_ed.to_dict("records")]); errs += e
            thay_doi_t1 = {
                ("trang_chinh",): (cfg["trang_chinh"], tc2),
                ("trang_co_y_noindex",): (cfg["trang_co_y_noindex"], ni2),
                ("cwv", "trang"): (cwv_cfg.get("trang") or [], ct2),
                ("chuyen_huong_bat_buoc",): (cfg["chuyen_huong_bat_buoc"], ch2),
                ("cap_vi_en",): (cfg.get("cap_vi_en") or {}, dict(cp2)),
            }
            if pl2 or cfg.get("phan_loai_trang"):
                thay_doi_t1[("phan_loai_trang",)] = (cfg.get("phan_loai_trang") or [], pl2)
            cd_luu(thay_doi_t1, errs, "trang-theo-doi")

    elif tab == "Quy tắc nội dung":
        huong_dan("Mỗi lần quét, công cụ tìm các cụm từ này trên mọi trang và báo thành vấn đề nhóm **Quy tắc riêng** – "
                  "dùng cho những thứ phải canh mãi (tên sản phẩm cũ, giá cũ, câu chữ đã bỏ).\n\n"
                  "- **Cụm từ cần tìm**: không phân biệt hoa thường. Viết dạng biểu thức (regex): `|` = hoặc, `\\s+` = "
                  "khoảng trắng, `\\b` = ranh giới từ, `\\.` = dấu chấm thật.\n- **Tìm trong**: Nội dung (chữ khách "
                  "thấy), Title, Meta (description + og), Schema (JSON-LD), llms.txt.\n- **Chỉ URL / Trừ URL**: chỉ áp "
                  "dụng / bỏ qua đường dẫn khớp mẫu, vd. `/blog/.+`.\n\nQuy tắc mới có hiệu lực từ **lần quét sau**.")
        mrev = {v: k for k, v in MUC_DO_TEN.items()}
        rows = [{"Tên quy tắc": r.get("ten"), "Cụm từ cần tìm": r.get("cum_tu"),
                 **{nhan: p in (r.get("pham_vi") or ["noi_dung"]) for p, nhan in cd.PHAM_VI.items()},
                 "Chỉ URL": r.get("chi_url") or "", "Trừ URL": r.get("tru_url") or "",
                 "Mức độ": MUC_DO_TEN.get(r.get("muc_do", "canh_bao"))} for r in cfg["quy_tac_noi_dung"]]
        cols = ["Tên quy tắc", "Cụm từ cần tìm", "Mức độ", *cd.PHAM_VI.values(), "Chỉ URL", "Trừ URL"]
        qt_ed = st.data_editor(
            pd.DataFrame(rows, columns=cols), num_rows="dynamic", hide_index=True, width="stretch", key=f"cd-qt-{cd_ver}",
            column_config={"Tên quy tắc": st.column_config.TextColumn(width="medium", required=True),
                           "Cụm từ cần tìm": st.column_config.TextColumn(width="medium", required=True),
                           **{n: st.column_config.CheckboxColumn(n, default=(n == "Nội dung"), width="small")
                              for n in cd.PHAM_VI.values()},
                           "Mức độ": st.column_config.SelectboxColumn(options=list(MUC_DO_TEN.values()), required=True,
                                                                      default=MUC_DO_TEN["canh_bao"])})
        if st.button("Lưu quy tắc", type="primary", key="cd-save-2"):
            new_rows = [{"ten": r["Tên quy tắc"], "cum_tu": r["Cụm từ cần tìm"],
                         "pham_vi": [p for p, n in cd.PHAM_VI.items() if r.get(n) is True],
                         "chi_url": r.get("Chỉ URL"), "tru_url": r.get("Trừ URL"),
                         "muc_do": mrev.get(r.get("Mức độ"), "canh_bao")} for r in qt_ed.to_dict("records")]
            rules, errs = cd.quy_tac_tu_bang(new_rows)
            cd_luu({("quy_tac_noi_dung",): (cfg["quy_tac_noi_dung"], rules)}, errs, "quy-tac")

    elif tab == "Ngưỡng & Google":
        huong_dan("**Ngưỡng** quyết định khi nào công cụ ghi nhận / cảnh báo. Title dài chỉ được **ghi nhận**, công cụ không "
                  "bao giờ đề xuất đổi title.\n\n**Mẫu từ khoá thương hiệu** (regex): từ khoá khớp mẫu không tính vào "
                  "\"tranh từ khoá\" và \"CTR thấp\", và tách riêng ở tab Chuyên sâu (ví dụ: `tencongty|ten\\s*cong\\s*ty`).")
        ng, gg = cfg["nguong"], cfg.get("google") or {}
        sc = ((cfg.get("schema") or {}).get("ten_mong_doi") or {})
        NG = [("title_ngan_toi_thieu", "Title ngắn hơn (ký tự)", 10, 100), ("title_dai_toi_da", "Title dài hơn (ký tự)", 30, 120),
              ("meta_ngan_toi_thieu", "Meta ngắn hơn (ký tự)", 30, 200), ("meta_dai_toi_da", "Meta dài hơn (ký tự)", 80, 320),
              ("so_tu_it", "Bài blog ít hơn (từ) = nội dung mỏng", 50, 3000),
              ("do_sau_toi_da", "Trang cách trang chủ quá (lần nhấp)", 1, 10),
              ("gan_trung", "Nội dung gần trùng từ (0–1)", 0.3, 1.0),
              ("en_ngan_toi_thieu", "Bản EN ngắn dưới (so với VI, 0–1)", 0.1, 1.0),
              ("css_nang_kb", "File CSS nặng hơn (KB)", 20, 2000), ("js_nang_kb", "File JS nặng hơn (KB)", 20, 3000)]
        st.markdown("**Ngưỡng kiểm tra**")
        moi_ng = {}
        cols = st.columns(4)
        for i, (k, nhan, lo, hi) in enumerate(NG):
            v = ng.get(k, lo)
            fl = isinstance(lo, float) or isinstance(v, float)
            moi_ng[k] = cols[i % 4].number_input(nhan, min_value=float(lo) if fl else int(lo),
                                                 max_value=float(hi) if fl else int(hi), value=float(v) if fl else int(v),
                                                 step=0.05 if fl else 1, key=f"cd-ng-{k}-{cd_ver}")
        st.markdown("**Search Console & GA4**")
        g1, g2, g3 = st.columns(3)
        so_ngay = g1.number_input("Kỳ mặc định (ngày)", 7, 90, int(gg.get("so_ngay", 28)), key=f"cd-g-ngay-{cd_ver}")
        luot = g2.number_input("Bỏ qua từ khoá / trang ít hơn (lượt hiển thị)", 0, 1000,
                               int(gg.get("luot_hien_thi_toi_thieu", 20)), key=f"cd-g-luot-{cd_ver}")
        KI = {"sitemap": "Mọi URL trong sitemap", "trang_chinh": "Chỉ trang chính + trang noindex"}
        kiem = g3.selectbox("Kiểm tra index hằng tuần", list(KI), format_func=KI.get,
                            index=list(KI).index(gg.get("kiem_index", "sitemap")) if gg.get("kiem_index") in KI else 0,
                            key=f"cd-g-ki-{cd_ver}")
        th = st.text_input("Mẫu từ khoá thương hiệu (regex)", gg.get("tu_khoa_thuong_hieu", ""), key=f"cd-g-th-{cd_ver}")
        ai = st.text_input("Nguồn tính là công cụ AI trong GA4 (regex)", gg.get("nguon_ai", ""), key=f"cd-g-ai-{cd_ver}")
        bq = st.text_input("Trang không báo \"chưa có lượt hiển thị\" (regex đường dẫn)", gg.get("bo_qua_chua_hien_thi", ""),
                           key=f"cd-g-bq-{cd_ver}")
        tgen_ng = st.toggle(
            "Tạm gác bản tiếng Anh (/en/) khỏi \"Việc cần làm\" (chỉ áp dụng khi website song ngữ VI + EN)",
            value=tam_gac_en(cfg),
            disabled=(not DA_NGON_NGU),
            key=f"cd-g-tgen-{cd_ver}",
            help="Khi BẬT: vẫn thu thập đầy đủ số liệu Search Console, GA4 & quét lỗi cho /en/, nhưng tạm ẩn cảnh báo Google / Suy giảm / GEO của /en/ khỏi Việc cần làm & Báo cáo. Khi bắt đầu triển khai SEO bản EN, bạn chỉ cần TẮT công tắc này.",
        )
        tl_ng = st.toggle(
            "Tách 2 luồng thị trường độc lập VN (/) và Global (/en/)",
            value=bool(cfg.get("tach_luong_vi_en", False)),
            disabled=(not DA_NGON_NGU),
            key=f"cd-g-tl-{cd_ver}",
            help="Dành cho website tách riêng 2 luồng (ẩn nút chuyển ngôn ngữ VI/EN ở Header/Mobile, giữ hreflang & Sitemap riêng). Khi BẬT: độ sâu nhấp chuột (click depth) và kiểm tra 'Không đi tới được từ trang chủ' chạy độc lập từ / và /en/, đồng thời cảnh báo link nội bộ rò chéo giữa 2 luồng.",
        )
        st.markdown("**Tên thương hiệu trong schema**")
        s1, s2 = st.columns(2)
        org = s1.text_input("Organization", sc.get("Organization", ""), key=f"cd-s-org-{cd_ver}")
        app_ = s2.text_input("SoftwareApplication", sc.get("SoftwareApplication", ""), key=f"cd-s-app-{cd_ver}")
        st.markdown("**Gemini AI – Chấm tinh Search Intent (tuỳ chọn, dùng chung cho mọi dự án)**")
        from seo import search_intent as _si_cd
        from seo.config import save_env_vars as _save_env_cd
        _cur_gkey = _si_cd.lay_gemini_key()
        _cur_gmod = _si_cd.lay_gemini_model(cfg)
        gm1, gm2, gm3 = st.columns([2.2, 1.8, 1.2], vertical_alignment="bottom")
        gkey_in = gm1.text_input(
            "GEMINI_API_KEY (lưu vào .env · " + ("🟢 đã cấu hình" if _cur_gkey else "⚪ chưa có") + ")",
            value="",
            type="password",
            placeholder="Dán key mới từ Google AI Studio (để trống = giữ nguyên key cũ)",
            key=f"cd-g-gemkey-{cd_ver}",
        )
        gmod_in = gm2.text_input(
            "Model Gemini (mặc định: gemini-3.5-flash-lite)",
            value=_cur_gmod,
            key=f"cd-g-gemmod-{cd_ver}",
            help="Hỗ trợ Free Tier: gemini-3.5-flash-lite, gemini-2.5-flash-lite, gemini-2.5-flash.",
        )
        if gm3.button("Kiểm tra Gemini", key=f"cd-g-gemtest-{cd_ver}"):
            _res_gt = _si_cd.kiem_tra_gemini(api_key=gkey_in.strip() or _cur_gkey, model=gmod_in.strip() or _cur_gmod, cfg=cfg)
            if _res_gt["ok"]:
                st.success(f"Kết nối Gemini thành công (model `{_res_gt['model']}`)."
                           + (" (tự chuyển sang model khả dụng)" if _res_gt.get("fallback") else ""))
            else:
                st.error(_res_gt["loi"])
        if st.button("Lưu ngưỡng & Google", type="primary", key="cd-save-3"):
            errs = [e for e in (cd.kiem_regex(th, "Mẫu thương hiệu"), cd.kiem_regex(ai, "Nguồn AI"),
                                cd.kiem_regex(bq, "Trang bỏ qua")) if e]
            if moi_ng["title_ngan_toi_thieu"] >= moi_ng["title_dai_toi_da"] or \
                    moi_ng["meta_ngan_toi_thieu"] >= moi_ng["meta_dai_toi_da"]:
                errs.append("Ngưỡng \"ngắn hơn\" phải nhỏ hơn ngưỡng \"dài hơn\".")
            ch = {("nguong", k): (ng.get(k), v) for k, v in moi_ng.items()}
            ch.update({("google", "so_ngay"): (gg.get("so_ngay"), int(so_ngay)),
                       ("google", "luot_hien_thi_toi_thieu"): (gg.get("luot_hien_thi_toi_thieu"), int(luot)),
                       ("google", "kiem_index"): (gg.get("kiem_index"), kiem),
                       ("google", "tu_khoa_thuong_hieu"): (gg.get("tu_khoa_thuong_hieu"), th.strip()),
                       ("google", "nguon_ai"): (gg.get("nguon_ai"), ai.strip()),
                       ("google", "bo_qua_chua_hien_thi"): (gg.get("bo_qua_chua_hien_thi"), bq.strip()),
                       ("google", "gemini_model"): (gg.get("gemini_model"), gmod_in.strip() or _si_cd.DEFAULT_GEMINI_MODEL),
                       ("schema", "ten_mong_doi", "Organization"): (sc.get("Organization"), org.strip()),
                       ("schema", "ten_mong_doi", "SoftwareApplication"): (sc.get("SoftwareApplication"), app_.strip())})
            if not errs and gkey_in.strip():
                _save_env_cd({"GEMINI_API_KEY": gkey_in.strip()})
                st.toast("Đã lưu GEMINI_API_KEY vào file .env.")
            if DA_NGON_NGU:
                ch[("tam_gac_en",)] = (tam_gac_en(cfg), bool(tgen_ng))
                ch[("tach_luong_vi_en",)] = (bool(cfg.get("tach_luong_vi_en", False)), bool(tl_ng))
                if not errs and tam_gac_en(cfg) != bool(tgen_ng):
                    _reg_ng = du_an._read_registry()
                    if _reg_ng.get("danh_sach") and (cur_p_ng := du_an.dang_chon()):
                        for _it in _reg_ng["danh_sach"]:
                            if _it.get("ma") == cur_p_ng["ma"]:
                                _it["tam_gac_en"] = bool(tgen_ng)
                        du_an._write_registry(_reg_ng)
            cd_luu(ch, errs, "nguong-google")

    elif tab == "Quét & tốc độ":
        huong_dan("Cách công cụ tải trang khi quét – giữ nhẹ cho server (mặc định nghỉ 0,5 giây giữa 2 lần tải ≈ tối đa "
                  "2 trang/giây). Công cụ chỉ **đọc** website.\n\n**Nguồn đo tốc độ**: *Tự động* = có khoá PageSpeed trong "
                  ".env thì dùng PageSpeed của Google (có thêm dữ liệu người dùng thật), không có thì đo bằng Lighthouse "
                  "trên máy này.")
        q = cfg.get("quet") or {}
        st.markdown("**Quét website**")
        q1, q2, q3, q4 = st.columns(4)
        nghi = q1.number_input("Nghỉ giữa 2 lần tải (giây)", 0.0, 5.0, float(q.get("nghi_giua_2_lan_tai_giay", 0.5)), 0.1,
                               key=f"cd-q-nghi-{cd_ver}")
        cho = q2.number_input("Chờ tối đa mỗi trang (giây)", 5, 120, int(q.get("thoi_gian_cho_toi_da_giay", 20)),
                              key=f"cd-q-cho-{cd_ver}")
        toida = q3.number_input("Số trang tối đa", 10, 5000, int(q.get("so_trang_toi_da", 400)), key=f"cd-q-max-{cd_ver}")
        anh_kb = q4.number_input("Ảnh nặng hơn (KB) → cảnh báo", 50, 5000, int(q.get("anh_qua_nang_kb", 300)),
                                 key=f"cd-q-anh-{cd_ver}")
        t1, t2, t3, t4 = st.columns(4)
        TG = [("tim_them_theo_link_noi_bo", "Tìm thêm trang theo link nội bộ", t1), ("kiem_tra_anh", "Kiểm tra ảnh", t2),
              ("kiem_tra_tai_nguyen", "Kiểm tra file CSS / JS", t3), ("kiem_tra_link_ngoai", "Kiểm tra link ra ngoài", t4)]
        bat = {k: col.toggle(nhan, bool(q.get(k, True)), key=f"cd-q-{k}-{cd_ver}") for k, nhan, col in TG}
        from seo import js_renderer as _jsr
        _js_ok, _js_msg = _jsr.kiem_tra_san_sang(cfg)
        j1, j2 = st.columns([2.8, 1.4], vertical_alignment="bottom")
        doc_js = j1.toggle(
            "Chế độ đọc JS bằng Chrome (cho web React / Vue / Angular SPA)",
            value=bool(q.get("doc_js_chrome", False)),
            key=f"cd-q-doc-js-{cd_ver}",
            help="Mặc định TẮT cho web thường (WordPress, Haravan, Shopify, Next.js SSR). Chỉ BẬT cho website dựng nội dung bằng JavaScript phía trình duyệt (SPA) để Chrome chạy JS trước khi đọc H1, chữ, link và Schema.",
        )
        js_cho_ms = j2.number_input(
            "Chờ JS dựng trang (ms)", 0, 10000, int(q.get("js_cho_them_ms", 1500)), 500,
            disabled=not doc_js,
            key=f"cd-q-js-ms-{cd_ver}",
        )
        if doc_js:
            (st.caption if _js_ok else st.warning)(f"Trạng thái Chrome đọc JS: {_js_msg}")
        st.markdown("**Không quét các đường dẫn bắt đầu bằng**")
        bo_qua = cd_ds("Đầu đường dẫn", q.get("bo_qua_duong_dan") or [], "cd-q-bq")
        st.markdown("**Đo tốc độ**")
        NGUON = {"tu_dong": "Tự động", "pagespeed": "PageSpeed của Google", "lighthouse": "Lighthouse trên máy này"}
        TB = {"mobile": "Điện thoại", "desktop": "Máy tính"}
        w1, w2, w3 = st.columns(3)
        nguon = w1.selectbox("Nguồn đo", list(NGUON), format_func=NGUON.get,
                             index=list(NGUON).index(cwv_cfg.get("nguon", "tu_dong")) if cwv_cfg.get("nguon") in NGUON else 0,
                             key=f"cd-w-nguon-{cd_ver}")
        tb_cwv = w2.multiselect("Thiết bị", list(TB), [x for x in cwv_cfg.get("thiet_bi", ["mobile", "desktop"]) if x in TB],
                                format_func=TB.get, key=f"cd-w-tb-{cd_ver}")
        toan_bo = w3.toggle("Đo toàn bộ trang mỗi tháng", bool(cwv_cfg.get("do_toan_bo_hang_thang", True)),
                            key=f"cd-w-all-{cd_ver}")
        if st.button("Lưu cách quét & đo", type="primary", key="cd-save-4"):
            errs = [] if tb_cwv else ["Chọn ít nhất một thiết bị để đo tốc độ."]
            bq2 = [x if x.startswith("/") else "/" + x for x in bo_qua]
            ch = {("quet", "nghi_giua_2_lan_tai_giay"): (q.get("nghi_giua_2_lan_tai_giay"), round(float(nghi), 2)),
                  ("quet", "thoi_gian_cho_toi_da_giay"): (q.get("thoi_gian_cho_toi_da_giay"), int(cho)),
                  ("quet", "so_trang_toi_da"): (q.get("so_trang_toi_da"), int(toida)),
                  ("quet", "anh_qua_nang_kb"): (q.get("anh_qua_nang_kb"), int(anh_kb)),
                  ("quet", "doc_js_chrome"): (bool(q.get("doc_js_chrome", False)), bool(doc_js)),
                  ("quet", "js_cho_them_ms"): (int(q.get("js_cho_them_ms", 1500)), int(js_cho_ms)),
                  ("quet", "bo_qua_duong_dan"): (q.get("bo_qua_duong_dan") or [], bq2),
                  ("cwv", "nguon"): (cwv_cfg.get("nguon"), nguon), ("cwv", "thiet_bi"): (cwv_cfg.get("thiet_bi"), tb_cwv),
                  ("cwv", "do_toan_bo_hang_thang"): (cwv_cfg.get("do_toan_bo_hang_thang"), bool(toan_bo))}
            ch.update({("quet", k): (q.get(k), bool(v)) for k, v in bat.items()})
            cd_luu(ch, errs, "quet-toc-do")

    elif tab == "Lịch & lưu trữ":
        info = task_info()
        gio_cu = (info or {}).get("lan_sau", "")[11:16] or "08:30"
        huong_dan(
            f"Tách rõ **Giờ chạy chung trên máy tính (Windows Task Scheduler)** và **Lịch quét & Báo cáo định kỳ riêng của từng Website**:\n\n"
            f"- **Giờ chạy trên Windows (mặc định {gio_cu})**: Mỗi sáng đúng giờ này, Windows gọi công cụ kiểm tra qua danh sách các dự án. "
            "Nếu máy đang tắt lúc đó, Windows sẽ **tự chạy bù ngay khi bật máy**.\n"
            "- **Chế độ chạy riêng cho từng Dự án Website**:\n"
            "  1. **Đầy đủ hằng ngày**: Quét toàn site, đồng bộ GSC/GA4 mỗi sáng; đầu tuần phân tích GSC 28 ngày, kiểm tra Index, đo CWV; tự động tạo Báo cáo Ngày / Tuần (chốt Thứ Tư) / Tháng (ngày 3).\n"
            "  2. **Tuỳ chỉnh chi tiết**: Dành cho dự án duy trì nhẹ / vệ tinh — tự chọn tần suất quét (hằng ngày / hằng tuần theo thứ / các thứ chỉ định / hằng tháng / tắt quét), chọn kiểu quét (đầy đủ / nhanh cấu trúc bỏ ảnh & link ngoài / trang chính), bật/tắt từng việc và chọn thứ/ngày tạo báo cáo.\n"
            "  3. **Thủ công 100%**: Dành cho dự án chỉ cần Audit ban đầu — hoàn toàn không tự quét hay sinh báo cáo vào buổi sáng, chỉ chạy khi bạn chủ động bấm tay.\n\n"
            "- **Lưu trữ bản quét**: Trong N ngày gần nhất giữ mọi bản; cũ hơn giữ 1 bản mỗi tuần (hoặc mỗi tháng). Luôn giữ bản có ghi chú, bản gắn với báo cáo tuần/tháng và 2 bản mới nhất."
        )

        with st.container(border=True, key="card-cd-win-task"):
            st.markdown("#### 1. Giờ chạy tự động chung trên máy tính (Windows Task Scheduler)")
            if info:
                st.success(f"Đã cài lịch Windows · trạng thái **{info.get('trang_thai')}** · lần chạy trước: **{fmt_time(info.get('lan_truoc')) or '–'}** · "
                           f"lần tiếp theo: **{fmt_time(info.get('lan_sau')) or '–'}**")
            else:
                st.info("Chưa cài lịch tự động trên Windows (bấm nút **Cài lịch tự động** bên dưới để công cụ tự động kiểm tra các dự án mỗi sáng).")
            from datetime import time as dtime
            l0, l1, l2, l3 = st.columns([1.1, 1.2, 1.1, 1.1], vertical_alignment="bottom")
            hh, mm = (int(x) for x in gio_cu.split(":"))
            gio = l0.time_input("Giờ chạy mỗi ngày", dtime(hh, mm), step=900, key="cd-gio")
            ps1 = str(Path(__file__).resolve().parent.parent / "lich-tu-dong.ps1")
            if l1.button("Cài lịch tự động" if not info else "Cài lại lịch (đổi giờ)", type="primary" if not info else "secondary",
                         width="stretch"):
                out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1, "cai",
                                      gio.strftime("%H:%M")],
                                     capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                task_info.clear()
                (st.success if out.returncode == 0 else st.error)((out.stdout + out.stderr).strip()[-600:])
            if info and l2.button("Gỡ lịch Windows", width="stretch"):
                out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1, "go"],
                                     capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                task_info.clear()
                st.info(out.stdout.strip())
            if l3.button("Mở nhật ký chạy", width="stretch"):
                d = tu_dong.DATA_DIR / "nhat-ky"
                d.mkdir(parents=True, exist_ok=True)
                os.startfile(d)

        lich_cfg = tu_dong.get_lich_config(cfg)
        raw_lich_old = cfg.get("lich_tu_dong") or {}
        with st.container(border=True, key="card-cd-lich-proj"):
            st.markdown(f"#### 2. Lịch quét & Báo cáo định kỳ riêng của: {_cd_ten} (`{ACTIVE_HOST}`)")
            che_do_keys = list(tu_dong.CHE_DO_LICH)
            cur_cd_idx = che_do_keys.index(lich_cfg["che_do"]) if lich_cfg["che_do"] in che_do_keys else 0
            sel_che_do = st.radio(
                "Chế độ vận hành tự động của dự án này",
                che_do_keys,
                index=cur_cd_idx,
                format_func=tu_dong.CHE_DO_LICH.get,
                key=f"cd-lich-chedo-{cd_ver}",
            )

            new_lich_dict = dict(lich_cfg)
            new_lich_dict["che_do"] = sel_che_do

            if sel_che_do == "tat":
                st.info(
                    f"Dự án **{_cd_ten}** sẽ ở chế độ **Thủ công 100%**: Khi lịch Windows chạy mỗi sáng, công cụ sẽ bỏ qua dự án này "
                    "(không tự quét trang, không tự tạo báo cáo định kỳ). Bạn vẫn có thể bấm quét website, đồng bộ Google và xuất báo cáo bất kỳ lúc nào."
                )
            elif sel_che_do == "mac_dinh":
                st.caption(
                    "**Lịch mặc định đang áp dụng:** Quét toàn site + Đồng bộ Search Console & GA4 + Kiểm tra URL mới mỗi sáng · "
                    "Đầu tuần thêm Phân tích GSC 28 ngày, Kiểm tra Index toàn site & Đo tốc độ trang chính · "
                    "Tự động tạo Báo cáo Ngày, Báo cáo Tuần (chốt sáng Thứ Tư khi đủ số GSC), Báo cáo Tháng & Kiểm toán GEO (từ ngày 3 hằng tháng)."
                )
                new_lich_dict["tao_bu_bao_cao_ngay"] = st.toggle(
                    "Tự động tạo bù Báo cáo Ngày cho những ngày tắt máy (tổng hợp đủ số liệu GA4 & Search Console của ngày đó)",
                    value=bool(lich_cfg.get("tao_bu_bao_cao_ngay", True)),
                    key=f"cd-lich-taobungay-md-{cd_ver}",
                    help="Khi BẬT: nếu có ngày máy tắt không quét website (vd. Chủ nhật), lần mở máy tiếp theo công cụ tự động tạo bù Báo cáo Ngày cho ngày đó. Khi TẮT: chỉ tạo Báo cáo Ngày cho những ngày có chạy quét website.",
                )
            else:
                st.markdown("**A. Tần suất & Phạm vi Quét Website tự động**")
                q_c1, q_c2, q_c3 = st.columns([1.6, 1.8, 2.0])
                ts_keys = list(tu_dong.TAN_SUAT_QUET)
                cur_ts = lich_cfg["tan_suat_quet"] if lich_cfg["tan_suat_quet"] in ts_keys else "hang_ngay"
                sel_ts = q_c1.selectbox(
                    "Tần suất quét website",
                    ts_keys,
                    index=ts_keys.index(cur_ts),
                    format_func=tu_dong.TAN_SUAT_QUET.get,
                    key=f"cd-lich-ts-{cd_ver}",
                )
                new_lich_dict["tan_suat_quet"] = sel_ts

                if sel_ts == "hang_tuan":
                    cur_w0 = lich_cfg["thu_quet"][0] if lich_cfg["thu_quet"] else 0
                    sel_w0 = q_c2.selectbox(
                        "Thứ quét trong tuần",
                        list(tu_dong.THU_TRONG_TUAN),
                        index=list(tu_dong.THU_TRONG_TUAN).index(cur_w0) if cur_w0 in tu_dong.THU_TRONG_TUAN else 0,
                        format_func=tu_dong.THU_TRONG_TUAN.get,
                        key=f"cd-lich-thu1-{cd_ver}",
                    )
                    new_lich_dict["thu_quet"] = [int(sel_w0)]
                elif sel_ts == "cac_thu":
                    sel_w_multi = q_c2.multiselect(
                        "Chọn các thứ quét trong tuần",
                        list(tu_dong.THU_TRONG_TUAN),
                        default=[x for x in lich_cfg["thu_quet"] if x in tu_dong.THU_TRONG_TUAN] or [0],
                        format_func=tu_dong.THU_TRONG_TUAN.get,
                        key=f"cd-lich-thun-{cd_ver}",
                    )
                    new_lich_dict["thu_quet"] = sorted(int(x) for x in (sel_w_multi or [0]))
                elif sel_ts == "hang_thang":
                    sel_dom_q = q_c2.number_input(
                        "Ngày quét trong tháng (1–28)",
                        min_value=1, max_value=28, value=int(lich_cfg["ngay_quet_thang"]),
                        key=f"cd-lich-ngayq-{cd_ver}",
                    )
                    new_lich_dict["ngay_quet_thang"] = int(sel_dom_q)
                else:
                    q_c2.caption("Quét đều đặn mỗi sáng." if sel_ts == "hang_ngay" else "Đã tắt tự động quét HTML (vẫn có thể đồng bộ GSC/GA4 bên dưới).")

                pv_keys = list(tu_dong.PHAM_VI_QUET_TU_DONG)
                cur_pv = lich_cfg["pham_vi_quet"] if lich_cfg["pham_vi_quet"] in pv_keys else "day_du"
                sel_pv = q_c3.selectbox(
                    "Phạm vi mỗi lần quét tự động",
                    pv_keys,
                    index=pv_keys.index(cur_pv),
                    format_func=tu_dong.PHAM_VI_QUET_TU_DONG.get,
                    disabled=(sel_ts == "tat"),
                    key=f"cd-lich-pv-{cd_ver}",
                )
                new_lich_dict["pham_vi_quet"] = sel_pv

                st.markdown("**B. Các hạng mục Đồng bộ Google, Kiểm tra Index & Đo tốc độ (CWV)**")
                hm1, hm2, hm3 = st.columns(3)
                new_lich_dict["dong_bo_google"] = hm1.toggle(
                    "Đồng bộ Search Console + GA4 hằng ngày",
                    value=bool(lich_cfg["dong_bo_google"]),
                    key=f"cd-lich-dbgg-{cd_ver}",
                )
                new_lich_dict["kiem_index_url_moi"] = hm1.toggle(
                    "Kiểm tra Index URL mới trong Sitemap",
                    value=bool(lich_cfg["kiem_index_url_moi"]),
                    key=f"cd-lich-urlmoi-{cd_ver}",
                )
                new_lich_dict["phan_tich_google_tuan"] = hm2.toggle(
                    "Phân tích GSC + GA4 (28 ngày) & xuất Excel mỗi tuần",
                    value=bool(lich_cfg["phan_tich_google_tuan"]),
                    key=f"cd-lich-ggtuan-{cd_ver}",
                )
                new_lich_dict["kiem_index_tuan"] = hm2.toggle(
                    "Kiểm tra Index toàn bộ URL mỗi tuần",
                    value=bool(lich_cfg["kiem_index_tuan"]),
                    key=f"cd-lich-idxtuan-{cd_ver}",
                )
                new_lich_dict["do_cwv_tuan"] = hm3.toggle(
                    "Đo tốc độ (CWV) trang chính mỗi tuần (+ trang mới)",
                    value=bool(lich_cfg["do_cwv_tuan"]),
                    key=f"cd-lich-cwvtuan-{cd_ver}",
                )
                new_lich_dict["do_cwv_thang"] = hm3.toggle(
                    "Đo tốc độ (CWV) toàn bộ trang mỗi tháng",
                    value=bool(lich_cfg["do_cwv_thang"]),
                    key=f"cd-lich-cwvthang-{cd_ver}",
                )

                st.markdown("**C. Tạo Báo cáo định kỳ & Gửi thông báo tự động**")
                bc1, bc2, bc3 = st.columns(3)
                with bc1:
                    new_lich_dict["bao_cao_ngay"] = st.toggle(
                        "Tự động tạo Báo cáo Ngày",
                        value=bool(lich_cfg["bao_cao_ngay"]),
                        key=f"cd-lich-bcngay-{cd_ver}",
                        help="Tạo báo cáo ngày sau mỗi ngày có bản quét toàn site (giữ 90 ngày).",
                    )
                    new_lich_dict["tao_bu_bao_cao_ngay"] = st.toggle(
                        "Tự động tạo bù Báo cáo Ngày cho ngày tắt máy",
                        value=bool(lich_cfg.get("tao_bu_bao_cao_ngay", True)),
                        disabled=not new_lich_dict["bao_cao_ngay"],
                        key=f"cd-lich-taobungay-tc-{cd_ver}",
                        help="Khi BẬT: tự động tạo bù Báo cáo Ngày cho những ngày tắt máy không quét website (lấy đủ số liệu GA4 & Search Console của ngày đó).",
                    )
                    new_lich_dict["gui_thong_bao"] = st.toggle(
                        "Gửi Email / Telegram sau khi chạy xong",
                        value=bool(lich_cfg["gui_thong_bao"]),
                        key=f"cd-lich-guitb-{cd_ver}",
                        help="Áp dụng khi đã bật Email hoặc Telegram ở tab 'Thông báo Email / Telegram'.",
                    )
                with bc2:
                    new_lich_dict["bao_cao_tuan"] = st.toggle(
                        "Tự động tạo & chốt Báo cáo Tuần",
                        value=bool(lich_cfg["bao_cao_tuan"]),
                        key=f"cd-lich-bctuan-{cd_ver}",
                    )
                    cur_thu_bct = int(lich_cfg.get("thu_bao_cao_tuan", 2))
                    new_lich_dict["thu_bao_cao_tuan"] = int(st.selectbox(
                        "Thứ tạo / chốt Báo cáo Tuần",
                        list(tu_dong.THU_TRONG_TUAN),
                        index=list(tu_dong.THU_TRONG_TUAN).index(cur_thu_bct) if cur_thu_bct in tu_dong.THU_TRONG_TUAN else 2,
                        format_func=lambda k: f"{tu_dong.THU_TRONG_TUAN[k]}" + (" (Khuyên dùng – đủ số GSC cả tuần)" if k == 2 else ""),
                        disabled=not new_lich_dict["bao_cao_tuan"],
                        key=f"cd-lich-thubct-{cd_ver}",
                    ))
                with bc3:
                    new_lich_dict["bao_cao_thang"] = st.toggle(
                        "Tự động tạo Báo cáo Tháng & GEO",
                        value=bool(lich_cfg["bao_cao_thang"]),
                        key=f"cd-lich-bcthang-{cd_ver}",
                    )
                    new_lich_dict["ngay_bao_cao_thang"] = int(st.number_input(
                        "Ngày tạo Báo cáo Tháng (1–28)",
                        min_value=1, max_value=28, value=int(lich_cfg.get("ngay_bao_cao_thang", 3)),
                        disabled=not new_lich_dict["bao_cao_thang"],
                        key=f"cd-lich-ngaybcth-{cd_ver}",
                        help="Mặc định ngày 3 hằng tháng (khi Search Console đã trả đủ số liệu tới ngày cuối cùng của tháng trước).",
                    ))

            preview_cfg = dict(cfg)
            preview_cfg["lich_tu_dong"] = new_lich_dict
            due_preview = [tu_dong.TEN.get(j, j) for j in tu_dong.due_jobs(cfg=preview_cfg)]
            st.caption(
                f"**Tóm tắt lịch của {_cd_ten}:** {tu_dong.mo_ta_lich(preview_cfg)}  \n"
                + ("**Việc đến hạn ở lần chạy tới:** " + ", ".join(due_preview) if due_preview else "**Việc đến hạn ở lần chạy tới:** Không có việc tự động (hoặc đã xong trong kỳ).")
            )

        with st.container(border=True, key="card-cd-luu-tru"):
            st.markdown("#### 3. Lưu trữ bản quét cũ & Tự động thu gọn dung lượng cơ sở dữ liệu")
            lt = cfg.get("luu_tru") or {}
            SAU = {"tuan": "Mỗi tuần giữ 1 bản", "thang": "Mỗi tháng giữ 1 bản", "tat_ca": "Không xoá bản nào"}
            r1, r2, r3 = st.columns([1.2, 1.5, 1.5])
            giu = r1.number_input("Giữ mọi bản trong (ngày)", 7, 365, int(lt.get("giu_moi_ban_ngay", 30)), key=f"cd-lt-n-{cd_ver}")
            sau = r2.selectbox("Cũ hơn thì", list(SAU), format_func=SAU.get,
                               index=list(SAU).index(lt.get("sau_do", "tuan")) if lt.get("sau_do") in SAU else 0,
                               key=f"cd-lt-s-{cd_ver}")
            giu_src = r3.number_input(
                "Giữ mã HTML & văn bản thô (ngày)",
                3, 180, int(lt.get("giu_ma_nguon_ngay", 10) or 10),
                key=f"cd-lt-src-{cd_ver}",
                help="Mã HTML & văn bản thô (page_sources) chiếm ~80% dung lượng DB. Giữ trong 10 ngày gần nhất (+ bản có ghi chú & 2 bản mới nhất) là dư dả cho Tìm mã nguồn & Cơ hội chèn link, trong khi lịch sử vấn đề / chỉ số / báo cáo vẫn giữ nguyên vĩnh viễn.",
            )
            pol_preview = {"giu_moi_ban_ngay": int(giu), "sau_do": sau, "giu_ma_nguon_ngay": int(giu_src)}
            n_xoa = len(store.prune_plan(pol_preview))
            db_st_cd = store.db_storage_stats(pol_preview)
            lt_c1, lt_c2 = st.columns([3.0, 1.4], vertical_alignment="center")
            lt_c1.caption(
                f"Dung lượng `seo.db` hiện tại: **{db_st_cd['total_mb']:.1f} MB** (mã nguồn thô: {db_st_cd['src_mb']:.1f} MB / {db_st_cd['src_runs']} bản) · "
                f"Lần dọn tới sẽ xoá **{n_xoa}** bản cũ, dọn HTML thô của **{db_st_cd['cleanable_src_runs']}** bản (> {int(giu_src)} ngày) "
                f"và giải phóng **~{db_st_cd['estimated_save_mb']:.1f} MB**."
            )
            if lt_c2.button(
                f"Thu gọn dung lượng DB ngay (~{db_st_cd['estimated_save_mb']:.1f} MB)",
                width="stretch",
                disabled=(n_xoa == 0 and db_st_cd["estimated_save_mb"] < 0.3),
                key=f"cd-btn-compact-db-{cd_ver}",
            ):
                res_cp_cd = store.compact_db(pol_preview, delete_old_runs=True, run_vacuum=True)
                cached_run.clear()
                run_counts.clear()
                st.toast(
                    f"Đã thu gọn DB: {res_cp_cd['before_mb']:.1f} MB → {res_cp_cd['after_mb']:.1f} MB "
                    f"(giảm {res_cp_cd['saved_mb']:.1f} MB)"
                )
                st.rerun()

        b_l1, b_l2 = st.columns([1.8, 1.6])
        if b_l1.button("Lưu lịch chạy & quy tắc lưu trữ", type="primary", width="stretch", key="cd-save-5"):
            if sel_che_do == "tat":
                lich_to_save = {"che_do": "tat"}
            elif sel_che_do == "mac_dinh":
                lich_to_save = {
                    "che_do": "mac_dinh",
                    "tao_bu_bao_cao_ngay": bool(new_lich_dict.get("tao_bu_bao_cao_ngay", True)),
                }
            else:
                lich_to_save = {
                    "che_do": "tuy_chinh",
                    "tan_suat_quet": new_lich_dict["tan_suat_quet"],
                    "thu_quet": list(new_lich_dict["thu_quet"]),
                    "ngay_quet_thang": int(new_lich_dict["ngay_quet_thang"]),
                    "pham_vi_quet": new_lich_dict["pham_vi_quet"],
                    "dong_bo_google": bool(new_lich_dict["dong_bo_google"]),
                    "kiem_index_url_moi": bool(new_lich_dict["kiem_index_url_moi"]),
                    "phan_tich_google_tuan": bool(new_lich_dict["phan_tich_google_tuan"]),
                    "kiem_index_tuan": bool(new_lich_dict["kiem_index_tuan"]),
                    "do_cwv_tuan": bool(new_lich_dict["do_cwv_tuan"]),
                    "do_cwv_thang": bool(new_lich_dict["do_cwv_thang"]),
                    "bao_cao_ngay": bool(new_lich_dict["bao_cao_ngay"]),
                    "tao_bu_bao_cao_ngay": bool(new_lich_dict.get("tao_bu_bao_cao_ngay", True)),
                    "bao_cao_tuan": bool(new_lich_dict["bao_cao_tuan"]),
                    "thu_bao_cao_tuan": int(new_lich_dict["thu_bao_cao_tuan"]),
                    "bao_cao_thang": bool(new_lich_dict["bao_cao_thang"]),
                    "ngay_bao_cao_thang": int(new_lich_dict["ngay_bao_cao_thang"]),
                    "gui_thong_bao": bool(new_lich_dict["gui_thong_bao"]),
                }
            ch_lt = {
                ("luu_tru", "giu_moi_ban_ngay"): (lt.get("giu_moi_ban_ngay"), int(giu)),
                ("luu_tru", "sau_do"): (lt.get("sau_do"), sau),
                ("luu_tru", "giu_ma_nguon_ngay"): (lt.get("giu_ma_nguon_ngay", 10), int(giu_src)),
                ("lich_tu_dong",): (raw_lich_old, lich_to_save),
            }
            if sel_che_do == "tuy_chinh":
                ch_lt[("cwv", "do_toan_bo_hang_thang")] = (cwv_cfg.get("do_toan_bo_hang_thang", True), bool(new_lich_dict["do_cwv_thang"]))
            _reg_l = du_an._read_registry()
            if _reg_l.get("danh_sach") and (cur_p_l := du_an.dang_chon()):
                for _it in _reg_l["danh_sach"]:
                    if _it.get("ma") == cur_p_l["ma"]:
                        _it["che_do_lich"] = sel_che_do
                du_an._write_registry(_reg_l)
            cd_luu(ch_lt, [], "lich-luu-tru")
        if b_l2.button("Mở thư mục báo cáo Excel", width="stretch"):
            REPORT_DIR.mkdir(parents=True, exist_ok=True)
            os.startfile(REPORT_DIR)

    elif tab == "Thông báo Email / Telegram":
        huong_dan(
            "**Tự động gửi thông báo kết quả quét & báo cáo SEO qua Email / Telegram** – hoàn toàn chủ động, an toàn bảo mật:\n\n"
            "1. **Về bảo mật (Security)**:\n"
            "   - Công cụ gửi trực tiếp từ máy tính của bạn tới máy chủ Gmail (`smtp.gmail.com:587`) qua kết nối mã hoá **TLS**, không đi qua bất kỳ bên thứ ba nào.\n"
            "   - Bạn dùng **Mật khẩu ứng dụng Google (App Password 16 ký tự)** thay vì mật khẩu Gmail chính.\n"
            "   - Mật khẩu ứng dụng và Token Telegram **chỉ lưu trong file `.env` trên máy bạn** (đã chặn tuyệt đối trong `.gitignore`, không bao giờ lọt vào `cau-hinh.yaml` hay GitHub).\n\n"
            "2. **Cách lấy Mật khẩu ứng dụng Gmail (1 phút)**:\n"
            "   - Mở [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords) (cần bật Xác minh 2 bước trên Gmail).\n"
            "   - Đặt tên ứng dụng `SEO Audit Tool` → bấm **Tạo** → copy 16 ký tự dán vào ô **Mật khẩu ứng dụng** bên dưới.\n\n"
            "3. **Hỗ trợ nhiều Email người nhận**:\n"
            "   - Thêm không giới hạn email nhận (của bạn, Sếp, đồng nghiệp), có nút **Đang nhận** để bật / tắt từng người nhận bất kỳ lúc nào."
        )
        tb_cfg = tb.get_config(cfg)
        with st.container(border=True, key="card-cd-email"):
            st.markdown("#### Cấu hình gửi thông báo & báo cáo qua Email")
            e1, e2, e3 = st.columns([1.4, 2.2, 1.8])
            bat_em = e1.toggle("Bật gửi thông báo qua Email", value=tb_cfg["bat_email"], key=f"cd-tb-bat-em-{cd_ver}")
            che_do_em = e2.selectbox(
                "Khi nào tự động gửi (sau khi lịch sáng chạy xong)",
                list(tb.CHE_DO_GUI),
                index=list(tb.CHE_DO_GUI).index(tb_cfg["che_do"]) if tb_cfg["che_do"] in tb.CHE_DO_GUI else 0,
                format_func=tb.CHE_DO_GUI.get,
                key=f"cd-tb-chedo-{cd_ver}",
            )
            ten_gui = e3.text_input("Tên hiển thị người gửi", value=tb_cfg["ten_nguoi_gui"], key=f"cd-tb-tengui-{cd_ver}")

            s1, s2, s3, s4 = st.columns([2.2, 2.2, 1.4, 1.0])
            em_gui = s1.text_input("Email dùng để gửi đi (Gmail)", value=tb_cfg["email_gui"],
                                   placeholder="ten-ban@gmail.com", key=f"cd-tb-emgui-{cd_ver}")
            pw_hint = "Đã lưu trong .env – để trống nếu giữ nguyên" if tb_cfg["co_mat_khau_email"] else "Nhập 16 ký tự App Password của Google"
            em_pass = s2.text_input("Mật khẩu ứng dụng Google (chỉ lưu vào .env)", type="password",
                                    placeholder=pw_hint, key=f"cd-tb-empass-{cd_ver}",
                                    help="Chỉ lưu riêng trong file .env trên máy, không ghi vào cau-hinh.yaml.")
            smtp_h = s3.text_input("Máy chủ SMTP", value=tb_cfg["smtp_host"], key=f"cd-tb-host-{cd_ver}")
            smtp_p = s4.number_input("Cổng", 1, 65535, int(tb_cfg["smtp_port"] or 587), key=f"cd-tb-port-{cd_ver}")

            st.markdown("**Danh sách Email người nhận** *(thêm nhiều email ở dòng cuối bảng · tích/bỏ tích cột **Đang nhận** để bật/tắt từng người)*")
            rec_rows = [{
                "Đang nhận": bool(r.get("bat", True)),
                "Email người nhận": r.get("email") or "",
                "Tên / Vai trò (tuỳ chọn)": r.get("ten") or "",
            } for r in tb_cfg["danh_sach_nhan"]]
            rec_ed = st.data_editor(
                pd.DataFrame(rec_rows, columns=["Đang nhận", "Email người nhận", "Tên / Vai trò (tuỳ chọn)"]),
                num_rows="dynamic", hide_index=True, width="stretch", key=f"cd-tb-rec-{cd_ver}",
                column_config={
                    "Đang nhận": st.column_config.CheckboxColumn("Đang nhận", default=True, width="small"),
                    "Email người nhận": st.column_config.TextColumn("Email người nhận", width="large", required=True,
                                                                    help="VD: sep@congty.com hoặc ban@gmail.com"),
                    "Tên / Vai trò (tuỳ chọn)": st.column_config.TextColumn("Tên / Vai trò (tuỳ chọn)", width="medium",
                                                                            help="VD: Sếp Tổng, Trưởng nhóm SEO..."),
                },
            )
            add_fast = st.text_input("Hoặc dán nhanh nhiều Email cách nhau dấu phẩy / chấm phẩy",
                                     placeholder="sep@congty.com, dongnghiep@congty.com", key=f"cd-tb-fast-{cd_ver}")

        with st.container(border=True, key="card-cd-tele"):
            st.markdown("#### Thông báo qua Telegram Bot (tuỳ chọn)")
            t1, t2, t3 = st.columns([1.4, 2.3, 1.8])
            bat_tg = t1.toggle("Bật gửi Telegram", value=tb_cfg["bat_telegram"], key=f"cd-tb-bat-tg-{cd_ver}")
            tg_hint = "Đã lưu trong .env – để trống nếu giữ nguyên" if tb_cfg["co_token_telegram"] else "Dán Bot Token từ @BotFather"
            tg_tok = t2.text_input("Telegram Bot Token (chỉ lưu vào .env)", type="password",
                                   placeholder=tg_hint, key=f"cd-tb-tgtok-{cd_ver}")
            tg_chat = t3.text_input("Telegram Chat ID", value=tb_cfg["telegram_chat_id"],
                                    placeholder="VD: -100123456789 hoặc 987654321", key=f"cd-tb-tgchat-{cd_ver}")

        def _collect_rec_items():
            def _s(v):
                return "" if (v is None or (isinstance(v, float) and pd.isna(v))) else str(v).strip()
            items = [{
                "bat": bool(r.get("Đang nhận", True)) if not pd.isna(r.get("Đang nhận", True)) else True,
                "email": _s(r.get("Email người nhận")),
                "ten": _s(r.get("Tên / Vai trò (tuỳ chọn)")),
            } for r in rec_ed.to_dict("records") if _s(r.get("Email người nhận"))]
            if add_fast.strip():
                for part in add_fast.replace(";", ",").split(","):
                    part = part.strip()
                    if part:
                        items.append({"email": part, "ten": "", "bat": True})
            return tb.parse_recipients(items)

        b_sv, b_test_em, b_test_tg = st.columns([1.8, 1.6, 1.6])
        if b_sv.button("Lưu cài đặt Thông báo", type="primary", width="stretch", key="cd-tb-save"):
            clean_recs, errs_r = _collect_rec_items()
            if bat_em and not em_gui.strip():
                errs_r.append("Vui lòng nhập Email dùng để gửi đi (Gmail).")
            if errs_r:
                for er in errs_r:
                    st.error(er)
            else:
                if em_pass.strip() or tg_tok.strip():
                    tb.luu_mat_khau_env(smtp_app_password=em_pass.strip() or None, telegram_bot_token=tg_tok.strip() or None)
                old_tb = cfg.get("thong_bao") or {}
                new_tb = {
                    "bat_email": bool(bat_em),
                    "che_do": che_do_em,
                    "smtp_host": smtp_h.strip() or "smtp.gmail.com",
                    "smtp_port": int(smtp_p or 587),
                    "email_gui": em_gui.strip(),
                    "ten_nguoi_gui": ten_gui.strip() or "Công cụ SEO",
                    "danh_sach_nhan": clean_recs,
                    "bat_telegram": bool(bat_tg),
                    "telegram_chat_id": tg_chat.strip(),
                }
                if cd._thuan(old_tb) != cd._thuan(new_tb):
                    cd_luu({("thong_bao",): (old_tb, new_tb)}, [], "thong-bao")
                else:
                    st.session_state["cd-ver"] = cd_ver_num + 1
                    st.session_state["cd-msg"] = "Đã cập nhật mật khẩu / token thông báo vào file .env."
                    st.rerun()

        if b_test_em.button("Gửi thử Email", width="stretch", key="cd-tb-test-em"):
            if em_pass.strip():
                tb.luu_mat_khau_env(smtp_app_password=em_pass.strip())
            clean_recs, _ = _collect_rec_items()
            active_to = [r["email"] for r in clean_recs if r.get("bat", True)]
            tmp_cfg = dict(cfg)
            tmp_cfg["thong_bao"] = {
                "bat_email": True,
                "smtp_host": smtp_h.strip() or "smtp.gmail.com",
                "smtp_port": int(smtp_p or 587),
                "email_gui": em_gui.strip(),
                "ten_nguoi_gui": ten_gui.strip() or "Công cụ SEO",
                "danh_sach_nhan": clean_recs,
            }
            hist_td = tu_dong.history(limit=1)
            sample_entry = hist_td[0] if hist_td else {"bat_dau": datetime.now().isoformat(timespec="seconds"), "ket_thuc": datetime.now().isoformat(timespec="seconds"), "viec": [{"ten": "Kiểm tra gửi Email", "ket_qua": "ok", "tom_tat": "Kết nối SMTP hoạt động tốt"}]}
            _, subj, html_b, txt_b = tb.tao_noi_dung_tu_dong(sample_entry, cfg=tmp_cfg)
            atts_t = tb.dinh_kem_bao_cao_ngay(tmp_cfg)
            with st.spinner("Đang kết nối SMTP và gửi thử Email…"):
                ok_t, msg_t = tb.gui_email(f"[Gửi thử] {subj}", html_b, text_body=txt_b, recipients=active_to, attachments=atts_t, cfg=tmp_cfg)
            if ok_t:
                st.success(msg_t)
            else:
                st.error(msg_t)

        if b_test_tg.button("Gửi thử Telegram", width="stretch", key="cd-tb-test-tg"):
            if tg_tok.strip():
                tb.luu_mat_khau_env(telegram_bot_token=tg_tok.strip())
            tmp_cfg = dict(cfg)
            tmp_cfg["thong_bao"] = {"bat_telegram": True, "telegram_chat_id": tg_chat.strip()}
            hist_td = tu_dong.history(limit=1)
            sample_entry = hist_td[0] if hist_td else {"bat_dau": datetime.now().isoformat(timespec="seconds"), "ket_thuc": datetime.now().isoformat(timespec="seconds"), "viec": [{"ten": "Kiểm tra Telegram", "ket_qua": "ok", "tom_tat": "Kết nối Telegram hoạt động tốt"}]}
            _, _, _, txt_b = tb.tao_noi_dung_tu_dong(sample_entry, cfg=tmp_cfg)
            with st.spinner("Đang gửi thử tin nhắn Telegram…"):
                ok_tg, msg_tg = tb.gui_telegram(f"<b>[Gửi thử]</b>\n{txt_b}", cfg=tmp_cfg)
            if ok_tg:
                st.success(msg_tg)
            else:
                st.error(msg_tg)

    else:
        huong_dan("- **Tự tạo bản sao lưu ngay**: Bấm bất kỳ lúc nào bạn muốn chủ động cất giữ một mốc cài đặt (có thể ghi chú tên mốc để dễ nhận biết sau này).\n"
                  "- **Tự động sao lưu**: Mỗi lần bấm **Lưu** ở các tab, công cụ tự động chép file cài đặt cũ vào đây trước (giữ 50 bản gần nhất).\n"
                  "- **Khôi phục** một bản: file đang dùng cũng được sao lưu trước, nên luôn quay lại được.\n\n"
                  "Người quen sửa file có thể mở thẳng `cau-hinh.yaml` bằng Notepad: sửa xong lưu file rồi bấm **Tải lại**.")
        with st.container(border=True, key="card-cd-bk-manual"):
            m1, m2 = st.columns([3.2, 1.4], vertical_alignment="bottom")
            bk_note_raw = m1.text_input(
                "Tự tạo bản sao lưu cài đặt hiện tại (ghi chú tuỳ chọn)",
                placeholder="VD: Bản chuẩn trước khi chỉnh quy tắc tháng 12 (để trống cũng được)",
                key=f"cd-bk-note-{cd_ver}",
            )
            if m2.button("Tự tạo bản sao lưu ngay", type="primary", width="stretch", key=f"cd-bk-create-{cd_ver}"):
                clean_note = re.sub(r'[\\/:*?"<>|\r\n]+', "", (bk_note_raw or "").strip()).strip().replace(" ", "_")[:40]
                ly_do_tc = f"thu-cong-{clean_note}" if clean_note else "thu-cong"
                bk_new = cd.sao_luu(CONFIG_PATH, ly_do=ly_do_tc)
                st.session_state["cd-ver"] = cd_ver_num + 1
                st.session_state["cd-msg"] = (
                    f"Đã tạo bản sao lưu mới: `{bk_new.name}`"
                    + (f" ({bk_note_raw.strip()})" if bk_note_raw.strip() else "")
                )
                st.rerun()
        b1, b2, b3, _ = st.columns([1.1, 1.1, 1.2, 1.8])
        if b1.button("Mở file cài đặt", width="stretch"):
            os.startfile(CONFIG_PATH)
        if b2.button("Tải lại", width="stretch"):
            st.cache_data.clear()
            st.rerun()
        if b3.button("Mở thư mục sao lưu", width="stretch"):
            cd.backup_dir().mkdir(parents=True, exist_ok=True)
            os.startfile(cd.backup_dir())
        ds = cd.danh_sach_sao_luu()
        if not ds:
            st.caption("Chưa có bản sao lưu nào – bấm **Tự tạo bản sao lưu ngay** ở trên hoặc bấm Lưu ở một tab cài đặt.")
        else:
            LD = {"trang-theo-doi": "Trang theo dõi", "quy-tac": "Quy tắc nội dung", "nguong-google": "Ngưỡng & Google",
                  "quet-toc-do": "Quét & tốc độ", "luu-tru": "Lưu trữ", "lich-luu-tru": "Lịch & lưu trữ",
                  "thong-bao": "Thông báo Email / Telegram",
                  "them-quy-tac-nhanh": "Thêm quy tắc nhanh", "truoc-khoi-phuc": "Trước khi khôi phục",
                  "thu-cong": "Sao lưu thủ công"}
            opts = {p.name: p for p in ds}

            def nhan(n):
                t, ld = cd.thoi_diem_sao_luu(n)
                if not ld:
                    suffix = ""
                elif ld == "truoc-khoi-phuc":
                    suffix = " · trước khi khôi phục"
                elif ld == "thu-cong":
                    suffix = " · sao lưu thủ công"
                elif ld.startswith("thu-cong-"):
                    ghi_chu_tc = ld[len("thu-cong-"):].replace("_", " ")
                    suffix = f" · sao lưu thủ công ({ghi_chu_tc})"
                elif ld in LD:
                    suffix = f" · trước khi lưu {LD[ld]}"
                else:
                    suffix = f" · {ld}"
                return (t.strftime("%d/%m/%Y %H:%M:%S") if t else n) + suffix
            k1, k2, k3 = st.columns([3, 1.2, 1.2], vertical_alignment="bottom")
            chon = k1.selectbox(f"Bản sao lưu ({len(ds)})", list(opts), format_func=nhan, key=f"cd-bk-{cd_ver}")
            sure = k2.checkbox("Chắc chắn khôi phục", key=f"cd-bk-sure-{cd_ver}")
            if k3.button("Khôi phục bản này", type="primary", disabled=not sure, width="stretch"):
                e = cd.khoi_phuc(chon)
                if e:
                    st.error(e)
                else:
                    st.cache_data.clear()
                    st.session_state["cd-ver"] = cd_ver_num + 1
                    st.session_state.pop(f"cd-bk-sure-{cd_ver}", None)
                    st.session_state["cd-msg"] = f"Đã khôi phục bản {nhan(chon)} (bản đang dùng đã được sao lưu trước)."
                    st.rerun()
            import difflib
            hien_tai = CONFIG_PATH.read_text(encoding="utf-8").splitlines()
            cu = opts[chon].read_text(encoding="utf-8").splitlines()
            diff = [l for l in difflib.unified_diff(cu, hien_tai, "bản sao lưu", "đang dùng", n=0, lineterm="")
                    if not l.startswith(("---", "+++", "@@"))]
            with st.expander(f"Khác với cài đặt đang dùng ({len(diff)} dòng)"):
                st.code("\n".join(diff) or "Giống hệt cài đặt đang dùng.", language="diff")
