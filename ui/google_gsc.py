"""Giao diện mục Search Console & GA4 (bao gồm Chuyên sâu, AI tạo sinh & GEO)."""
import streamlit as st
from ui import bind_ctx, fragment_du_an

def _cs_bang_nhom(rows, so, extra=None):
    """Bảng một cách xem chuyên sâu (nhóm → nhấp, hiển thị, CTR, vị trí, tỉ trọng, ± kỳ trước)."""
    out = []
    for r in rows:
        d = {"Nhóm": r["nhom"], "Lượt nhấp": r["clicks"]}
        if so:
            d["± nhấp"] = r["chenh_nhap"]
        d["Lượt hiển thị"] = r["impressions"]
        if so:
            d["± hiển thị"] = r["chenh_hien_thi"]
        d["CTR"] = round(r["ctr"] * 100, 1)
        d["Vị trí TB"] = round(r["position"], 1) if r["position"] else None
        d["Tỉ trọng hiển thị"] = round(r["ti_trong_hien_thi"] * 100, 1)
        d["Tỉ trọng nhấp"] = round(r["ti_trong_nhap"] * 100, 1)
        for col, k in (extra or {}).items():
            d[col] = r.get(k)
        out.append(d)
    return so_hoa(pd.DataFrame(out), ["± nhấp", "± hiển thị", "CTR", "Vị trí TB"])


CS_COLS = {"± nhấp": st.column_config.NumberColumn(format="%+d"),
           "± hiển thị": st.column_config.NumberColumn(format="%+d"),
           "CTR": st.column_config.NumberColumn(format="%.1f%%"),
           "Vị trí TB": st.column_config.NumberColumn(format="%.1f"),
           "Tỉ trọng hiển thị": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100),
           "Tỉ trọng nhấp": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100)}


def _cs_nhan_xet(lines):
    if lines:
        with st.container(border=True, key="card-cs-nx"):
            st.markdown("**Điều đáng chú ý**  \n" + "  \n".join(f"- {s}" for s in lines))


@fragment_du_an
def render_so_trich_dan_ai_fragment(known_urls):
    """Sổ theo dõi các URL được AI trích dẫn nguồn (bao gồm cả trích dẫn không nhấp từ Google AI Overviews / ChatGPT / Perplexity)."""
    cits = ats.list_citations()
    with st.expander(
        f"Sổ ghi nhận URL được AI trích dẫn ({len(cits)} mục – bao gồm Google AI Overviews / trích dẫn không nhấp)",
        expanded=False,
        key="exp-ai-cit-log",
    ):
        huong_dan(
            "Dữ liệu tự động ở bảng trên lấy từ **GA4** (ghi nhận khi người dùng bấm vào link trích dẫn từ câu trả lời AI).\n\n"
            "Với những trường hợp **Google AI Overviews, ChatGPT, Gemini, Perplexity trích dẫn URL của website** nhưng người dùng đọc trực tiếp "
            "mà không bấm vào link (Zero-click Citation), bạn có thể lưu lại tại đây để theo dõi độ phủ trích dẫn theo thời gian."
        )
        ver_c = st.session_state.get("ai-cit-ver", 0)
        with st.container(border=True, key="card-form-ai-cit"):
            c1, c2, c3 = st.columns([2.4, 1.6, 2.0])
            url_inp = c1.text_input(
                "URL được trích dẫn",
                placeholder="/bang-gia/ hoặc dán URL đầy đủ",
                key=f"ai-cit-url-{ver_c}",
            )
            plat_inp = c2.selectbox(
                "Nền tảng AI trích dẫn",
                ats.NEN_TANG_AI_GOI_Y,
                key=f"ai-cit-plat-{ver_c}",
            )
            q_inp = c3.text_input(
                "Câu hỏi / Từ khoá kiểm tra",
                placeholder="VD: phần mềm quản lý nào tốt nhất...",
                key=f"ai-cit-q-{ver_c}",
            )
            c4, c5, c6, c7 = st.columns([1.4, 1.5, 2.1, 1.2], vertical_alignment="bottom")
            d_inp = c4.date_input("Ngày ghi nhận", value=datetime.now().date(), format="DD/MM/YYYY", key=f"ai-cit-date-{ver_c}")
            pos_inp = c5.text_input("Vị trí / Kiểu trích dẫn", placeholder="Nguồn #1, Link cuối câu...", key=f"ai-cit-pos-{ver_c}")
            note_inp = c6.text_input("Ghi chú", placeholder="Tuỳ chọn", key=f"ai-cit-note-{ver_c}")
            if c7.button("Lưu ghi nhận", type="primary", width="stretch", key=f"ai-cit-save-{ver_c}"):
                u_norm = ats.chuan_url_ai(url_inp, known_paths=set(known_urls or ()), base=ACTIVE_BASE) if (url_inp or "").strip() else ""
                cid, err_c = ats.add_citation(
                    url=u_norm,
                    nen_tang=plat_inp,
                    truy_van=q_inp,
                    ngay=str(d_inp),
                    vi_tri=pos_inp,
                    ghi_chu=note_inp,
                    base=ACTIVE_BASE,
                )
                if err_c:
                    st.error(err_c)
                else:
                    st.session_state["ai-cit-ver"] = ver_c + 1
                    st.toast("Đã lưu URL được AI trích dẫn")
                    rerun_tai_cho()

        if cits:
            df_cit = pd.DataFrame([{
                "Mã": r["id"],
                "Ngày": f"{r['ngay'][8:10]}/{r['ngay'][5:7]}/{r['ngay'][:4]}" if len(r["ngay"]) >= 10 else r["ngay"],
                "URL": r["url"],
                "Nền tảng AI": r["nen_tang"],
                "Câu hỏi / Từ khoá": r["truy_van"] or "–",
                "Vị trí trích dẫn": r["vi_tri"] or "–",
                "Ghi chú": r["ghi_chu"] or "",
            } for r in cits])
            show_table(df_cit, "g-ai-cit-manual", hint=False)
            del_col1, del_col2 = st.columns([3.5, 1.3], vertical_alignment="bottom")
            del_ids = del_col1.multiselect(
                "Chọn mục cần xoá",
                [r["id"] for r in cits],
                format_func=lambda i: next(f"#{r['id']} · {r['ngay']} · {r['nen_tang']} → {r['url']}" for r in cits if r["id"] == i),
                placeholder="Chọn một hoặc nhiều mục để xoá...",
                key=f"ai-cit-del-ms-{ver_c}",
            )
            if del_col2.button("Xoá mục đã chọn", disabled=not del_ids, width="stretch", key=f"ai-cit-del-btn-{ver_c}"):
                ats.delete_citations(del_ids)
                st.session_state["ai-cit-ver"] = ver_c + 1
                st.toast(f"Đã xoá {len(del_ids)} mục ghi nhận")
                rerun_tai_cho()
        else:
            st.caption("Chưa có mục ghi nhận thủ công nào.")


def xem_chuyen_sau(cur, prev, gc):
    """Tab 🔬 Chuyên sâu của mục Search Console & GA4 – chỉ tính cách xem đang chọn."""
    from seo import chuyen_sau as cs
    remember("cs-xem", "cs_xem", cs.CACH_XEM[0], cs.CACH_XEM)
    c_xem, c_hd = st.columns([5, 1], vertical_alignment="bottom")
    xem = c_xem.pills("Cách xem", cs.CACH_XEM, selection_mode="single", wrap=True, key="cs-xem") or cs.CACH_XEM[0]
    set_pref("cs_xem", xem)
    hd = {
        cs.CACH_XEM[0]: f"Mỗi quốc gia một dòng ({cs.TOP_QG} nước nhiều hiển thị nhất, còn lại gộp \"Các nước khác\"). "
                        "Số theo quốc gia chỉ gồm lượt tìm Google cho xem nên thấp hơn tổng ở đầu trang một chút.",
        cs.CACH_XEM[1]: "Tách Search Console theo điện thoại / máy tính, tổng và từng trang. Máy tính bảng ít lượt nên "
                        "không tách cột riêng (vẫn tính trong bảng tổng).",
        cs.CACH_XEM[2]: "Trang có đường dẫn bắt đầu bằng /en/ là bản tiếng Anh, còn lại là bản tiếng Việt. Cột GA4 = phiên "
                        "từ Google (Organic Search) theo trang đích.\n\nGhép cặp từng trang VI ↔ EN, hreflang và kế hoạch "
                        "bản EN: mục VI ↔ EN.",
        cs.CACH_XEM[3]: f"Từ khoá thương hiệu = khớp mẫu `{gc['tu_khoa_thuong_hieu'] or '(chưa đặt)'}` (sửa ở `tu_khoa_thuong_hieu` trong "
                        "cau-hinh.yaml hoặc mục Cài đặt › Ngưỡng & Google).",
        cs.CACH_XEM[4]: "Ghép Search Console (lượt hiển thị, nhấp) với GA4 (phiên từ Google theo trang đích, sự kiện chính). "
                        f"\"Chỉ có lượt hiển thị\" = ≥ {gc['luot_hien_thi_toi_thieu']} lượt hiển thị, chưa có nhấp nào.",
        cs.CACH_XEM[5]: "Tự động phân nhóm Search Query (GSC) theo **4 Ý định tìm kiếm**: **Giao dịch** (mua/giá/dùng thử), "
                        "**Cân nhắc** (so sánh/review/công cụ tốt nhất), **Thông tin** (hướng dẫn/kiến thức) và **Thương hiệu**.\n\n"
                        "- **Lớp 1 (mặc định, 0 chi phí):** Bộ quy tắc VI/EN + nhận diện thương hiệu/tên miền của dự án + loại trang đích.\n"
                        "- **Lớp 2 (tuỳ chọn, Gemini API Free Tier):** Bấm **Chấm tinh bằng Gemini AI** để AI chấm các từ khoá mới "
                        "và lưu cố định vào `seo.db` riêng của dự án (nhập `GEMINI_API_KEY` trong *Cài đặt › Ngưỡng & Google*).\n"
                        "- **Khoá tay:** Sửa Intent của bất kỳ từ khoá nào bên dưới để khoá cứng, không bị ghi đè.",
        cs.CACH_XEM[6]: "Tách toàn bộ từ khoá GSC giữa **Kỳ này** và **Kỳ so sánh** thành 3 nhóm: **Từ khoá cũ** (ổn định ở cả 2 kỳ), "
                        "**Từ khoá mới** (mới bắt đầu được Google cho hiển thị) và **Từ khoá biến mất**.\n\n"
                        "Giúp giải thích ngay vì sao Vị trí TB và CTR toàn site có thể giảm nhẹ khi website mở rộng thêm nhiều từ khoá mới ở trang 2–4, "
                        "trong khi tổng lượt nhấp và hiệu suất nhóm từ khoá cũ vẫn tăng trưởng.",
    }
    with c_hd:
        huong_dan("Phần **tuỳ chọn** khi cần xem sâu: tách số liệu Search Console / GA4 theo thị trường, thiết bị, "
                  "bản VI / EN, từ khoá thương hiệu, và trang nào thật sự mang khách. Cùng kỳ báo cáo đã chọn ở trên."
                  f"\n\n**{xem}:** " + hd.get(xem, ""))
    so = prev is not None
    can_cap_nhat = "Bấm **Cập nhật từ Google** ở đầu trang một lần để lấy dữ liệu này."

    if xem == cs.CACH_XEM[0]:
        r = cs.thi_truong(cur, prev)
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu theo quốc gia trong kỳ này. " + can_cap_nhat)
            return
        _cs_nhan_xet(r["nhan_xet"])
        show_table(_cs_bang_nhom(r["rows"], so), "cs-qg", column_config=CS_COLS)
    elif xem == cs.CACH_XEM[1]:
        r = cs.thiet_bi(cur, prev)
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu theo thiết bị (mới thêm 07/11/2026). " + can_cap_nhat
                    + " Lần đầu lấy lại tối đa 16 tháng, khoảng 10–20 giây.")
            return
        _cs_nhan_xet(r["nhan_xet"])
        show_table(_cs_bang_nhom(r["rows"], so), "cs-tb", column_config=CS_COLS, hint=False)
        st.markdown("**Từng trang theo thiết bị**")
        rows = []
        for p in cs.thiet_bi_trang(cur):
            d = {"Trang": p["path"]}
            for dev, short in (("MOBILE", "Điện thoại"), ("DESKTOP", "Máy tính")):
                x = p.get(dev) or {"clicks": 0, "impressions": 0, "position": None}
                d[f"{short} nhấp"] = x["clicks"]
                d[f"{short} hiển thị"] = x["impressions"]
                d[f"{short} vị trí"] = round(x["position"], 1) if x["position"] else None
            rows.append(d)
        show_table(so_hoa(pd.DataFrame(rows), ["Điện thoại vị trí", "Máy tính vị trí"]), "cs-tb-trang",
                   column_config={"Điện thoại vị trí": st.column_config.NumberColumn(format="%.1f"),
                                  "Máy tính vị trí": st.column_config.NumberColumn(format="%.1f")},
                   empty="Chưa có trang nào trong kỳ.")
    elif xem == cs.CACH_XEM[2]:
        r = cs.ngon_ngu(cur, prev)
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu trong kỳ này.")
            return
        _cs_nhan_xet(r["nhan_xet"])
        show_table(_cs_bang_nhom(r["rows"], so, {"Phiên từ Google (GA4)": "phien_ga4",
                                                  "Phiên tương tác": "phien_tuong_tac",
                                                  "Sự kiện chính": "su_kien_chinh"}),
                   "cs-ng", column_config=CS_COLS, hint=False)
    elif xem == cs.CACH_XEM[3]:
        r = cs.thuong_hieu(cur, prev, gc["tu_khoa_thuong_hieu"])
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu trong kỳ này.")
            return
        _cs_nhan_xet(r["nhan_xet"])
        show_table(_cs_bang_nhom(r["rows"], so), "cs-th", column_config=CS_COLS, hint=False)
        c1, c2 = st.columns(2)
        for col, k, title in ((c1, "non", "Từ khoá không thương hiệu nhiều hiển thị nhất"),
                              (c2, "brand", "Từ khoá thương hiệu")):
            with col:
                st.markdown(f"**{title}**")
                show_table(so_hoa(pd.DataFrame([{"Từ khoá": q["query"], "Nhấp": q["clicks"], "Hiển thị": q["impressions"],
                                                 "Vị trí TB": round(q["position"], 1) if q["position"] else None}
                                                for q in r["top"][k]]), ["Vị trí TB"]),
                           f"cs-th-{k}", column_config={"Vị trí TB": st.column_config.NumberColumn(format="%.1f")},
                           empty="Không có từ khoá nào.", hint=False)
    elif xem == cs.CACH_XEM[4]:
        r = cs.trang_khach(cur, min_impr=gc["luot_hien_thi_toi_thieu"])
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu trong kỳ này.")
            return
        dem = r["dem"]
        mc = st.columns(4)
        ngan = {"chuyen_doi": "🟢 Có sự kiện chính", "co_khach": "🟢 Mang khách thật", "lech": "🟡 GA4 chưa ghi phiên",
                "chi_hien_thi": "⚪ Chỉ có hiển thị"}
        for col, k in zip(mc, ngan):
            col.metric(ngan[k], dem[k], help=cs.NHOM_TRANG[k])
        _cs_nhan_xet(r["nhan_xet"])
        opts = [cs.NHOM_TRANG[k] for k in cs.THU_TU_NHOM if dem[k]]
        chon = st.pills("Nhóm trang", opts, selection_mode="multi", wrap=True, key="cs-nhom-trang",
                        default=[o for o in opts if o != cs.NHOM_TRANG["it"]])
        rows = [{"Trang": x["path"], "Nhóm": x["ten_nhom"], "Lượt hiển thị": x["impressions"], "Lượt nhấp": x["clicks"],
                 "Vị trí TB": round(x["position"], 1) if x["position"] else None,
                 "Phiên từ Google (GA4)": x["phien_ga4"], "Phiên tương tác": x["phien_tuong_tac"],
                 "Sự kiện chính": x["su_kien_chinh"]}
                for x in r["rows"] if x["ten_nhom"] in (chon or [])]
        show_table(so_hoa(pd.DataFrame(rows), ["Vị trí TB"]), "cs-trang",
                   column_config={"Vị trí TB": st.column_config.NumberColumn(format="%.1f")},
                   empty="Chọn ít nhất một nhóm trang.")
    elif xem == cs.CACH_XEM[5]:
        from seo import search_intent as si
        from seo import excel as ex_mod
        cfg_si = load_config()
        lang_opt = None
        if DA_NGON_NGU:
            l_chon = st.pills("Ngôn ngữ trang đích", ["Tất cả", "Tiếng Việt", "English (/en/)"],
                              selection_mode="single", default="Tất cả", key="cs-si-lang") or "Tất cả"
            lang_opt = "vi" if l_chon == "Tiếng Việt" else ("en" if l_chon.startswith("English") else None)
        min_imp_si = max(5, min(20, int(gc.get("luot_hien_thi_toi_thieu", 10))))
        r = si.phan_tich_intent(cur, prev, cfg=cfg_si, min_imp=min_imp_si, lang_filter=lang_opt)
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu từ khoá Search Console trong kỳ này. " + can_cap_nhat)
            return

        # 4 thẻ KPI theo 4 nhóm Intent
        mc = st.columns(4)
        for col, grp in zip(mc, r["tong_hop"]):
            d_val = (f"{grp['chenh_nhap']:+,} nhấp" if so and "chenh_nhap" in grp else
                     f"{grp['impressions']:,} hiển thị · {grp['so_tu_khoa']} từ khoá")
            col.metric(
                f"{grp['ngan']} (GSC)",
                f"{grp['clicks']:,} nhấp",
                delta=d_val,
                delta_color="normal" if so and "chenh_nhap" in grp else "off",
                help=f"{si.INTENT_MO_TA[grp['ma']]}\n\n"
                     f"Hiển thị: {grp['impressions']:,} ({grp['ti_trong_hien_thi']*100:.1f}%) · "
                     f"Số từ khoá: {grp['so_tu_khoa']:,}",
            )

        _cs_nhan_xet(r["nhan_xet"])

        # Thanh trạng thái Lớp 2 (Gemini AI) + Xuất Excel
        tkn = r["thong_ke_nguon"]
        has_key = bool(si.lay_gemini_key())
        cur_model = si.lay_gemini_model(cfg_si)
        st.caption(
            f"Nguồn phân loại kỳ này: **{tkn['gemini']:,}** Gemini AI · **{tkn['thu_cong']:,}** Khoá thủ công · "
            f"**{tkn['quy_tac']:,}** Quy tắc tự động"
            + (f" · Model: `{cur_model}`" if has_key else " · Chưa cấu hình `GEMINI_API_KEY` (dùng Lớp 1 tự động)")
        )
        b1, b2, b3 = st.columns([2, 1.4, 2.6])
        if b1.button(
            f"Chấm tinh bằng Gemini AI ({tkn['chua_cham_ai']:,} từ mới)",
            type="primary" if has_key and tkn["chua_cham_ai"] > 0 else "secondary",
            disabled=(not has_key or tkn["chua_cham_ai"] == 0),
            key="cs-si-run-ai",
            help="Chỉ gửi các từ khoá chưa có trong cache Gemini (tối đa 300 từ/lần, gộp 60 từ/request để tiết kiệm Free Tier).",
        ):
            st_box = st.status("Đang chấm Search Intent bằng Gemini AI…", expanded=True)
            res_ai = si.cham_bang_gemini(
                r["chi_tiet"], cfg=cfg_si, progress=lambda m: st_box.write(m)
            )
            if res_ai["ok"]:
                msg_ok = f"Đã chấm & lưu cache {res_ai['da_cham']:,} từ khoá (model `{res_ai['model']}`)."
                if res_ai["con_lai"]:
                    msg_ok += f" Còn lại {res_ai['con_lai']:,} từ khoá (bấm lần nữa để chấm tiếp)."
                st_box.update(label=msg_ok, state="complete")
                st.rerun()
            else:
                st_box.update(label="Chưa chấm hoàn tất", state="error")
                st.warning(res_ai["loi"])
        if b2.button("Xuất Excel Intent", key="cs-si-xlsx"):
            p_xlsx = ex_mod.export_search_intent(r, cur, has_prev=so)
            st.success(f"Đã lưu báo cáo Excel: `{p_xlsx.name}`")
        if not has_key:
            b3.info("Muốn chấm tinh bằng AI miễn phí? Nhập `GEMINI_API_KEY` tại **Cài đặt › Ngưỡng & Google**.")

        # Bảng tổng hợp 4 nhóm
        show_table(
            _cs_bang_nhom(r["tong_hop"], so, {"Số từ khoá": "so_tu_khoa"}),
            "cs-si-tong", column_config=CS_COLS, hint=False,
        )

        # Biểu đồ xu hướng Nhóm ra tiền (Transactional + Commercial)
        if len(r["xu_huong"]) >= 2:
            st.markdown("**Xu hướng nhóm từ khoá gần chuyển đổi (Giao dịch + Cân nhắc)**")
            c_ch1, c_ch2 = st.columns(2)
            ch_c = daily_chart(r["xu_huong"], "money_clicks", "Lượt nhấp (Giao dịch + Cân nhắc)")
            ch_i = daily_chart(r["xu_huong"], "money_impressions", "Lượt hiển thị (Giao dịch + Cân nhắc)")
            if ch_c:
                c_ch1.altair_chart(ch_c, width="stretch")
            if ch_i:
                c_ch2.altair_chart(ch_i, width="stretch")

        # Cảnh báo Lệch Intent
        if r["lech_intent"]:
            st.markdown(f"**Cảnh báo Lệch Intent ({len(r['lech_intent'])} từ khoá)**")
            df_lech = pd.DataFrame([{
                "Mức độ": "🟡 Ưu tiên" if x["lech_muc"] == "canh_bao" else "🔵 Ghi nhận",
                "Từ khoá": x["query"],
                "Ý định": x["intent_ngan"],
                "Trang đích": x["page"],
                "Loại trang": x["loai_trang"],
                "Nhấp": x["clicks"],
                "Hiển thị": x["impressions"],
                "Vị trí TB": round(x["position"], 1) if x["position"] is not None else None,
                "Gợi ý tối ưu": x["goi_y_lech"],
            } for x in r["lech_intent"]])
            show_table(
                so_hoa(df_lech, ["Vị trí TB"]), "cs-si-lech",
                column_config={"Vị trí TB": st.column_config.NumberColumn(format="%.1f")},
                hint=False,
            )

        # Chi tiết từ khoá + Khoá tay Intent
        st.markdown("**Chi tiết từ khoá theo Ý định**")
        f1, f2, f3 = st.columns([2.2, 1.5, 1.5])
        loc_intent = f1.pills(
            "Lọc nhóm Intent",
            [si.INTENT_NGAN[k] for k in si.INTENT_ORDER],
            selection_mode="multi",
            default=[si.INTENT_NGAN[k] for k in si.INTENT_ORDER],
            key="cs-si-loc-i",
        ) or []
        loc_nguon = f2.selectbox(
            "Nguồn phân loại", ["Tất cả", "Gemini AI", "Khoá thủ công", "Quy tắc tự động"],
            key="cs-si-loc-n",
        )
        tim_q = f3.text_input("Tìm từ khoá / URL", "", key="cs-si-tim").strip().lower()

        filtered = [
            x for x in r["chi_tiet"]
            if x["intent_ngan"] in loc_intent
            and (loc_nguon == "Tất cả" or x["nguon_nhan"] == loc_nguon)
            and (not tim_q or tim_q in x["query"] or tim_q in x["page"].lower())
        ]
        df_det = pd.DataFrame([{
            "Từ khoá": x["query"],
            "Ý định": x["intent_ngan"],
            "Nguồn": x["nguon_nhan"],
            "Trang đích": x["page"],
            "Loại trang": x["loai_trang"],
            "Nhấp": x["clicks"],
            "Hiển thị": x["impressions"],
            "CTR": round(x["ctr"] * 100, 1),
            "Vị trí TB": round(x["position"], 1) if x["position"] is not None else None,
            "Lệch": "🟡" if x["lech_muc"] == "canh_bao" else ("🔵" if x["lech_muc"] == "thong_tin" else ""),
            "Lý do": x["ly_do"],
        } for x in filtered[:500]])
        show_table(
            so_hoa(df_det, ["CTR", "Vị trí TB"]), "cs-si-det",
            column_config={
                "CTR": st.column_config.NumberColumn(format="%.1f%%"),
                "Vị trí TB": st.column_config.NumberColumn(format="%.1f"),
            },
            empty="Không có từ khoá khớp bộ lọc.",
        )

        # Hộp sửa & khoá cứng Intent cho từng từ khoá
        if filtered:
            with st.expander("Sửa & khoá cứng Intent cho từ khoá (không bị AI / quy tắc ghi đè)"):
                e1, e2, e3, e4 = st.columns([2.6, 1.6, 1.0, 1.0], vertical_alignment="bottom")
                q_opts = [x["query"] for x in filtered[:300]]
                q_sel = e1.selectbox("Chọn từ khoá", q_opts, key="cs-si-edit-q")
                cur_item = next((x for x in filtered if x["query"] == q_sel), None)
                i_sel = e2.selectbox(
                    "Gán Ý định mới",
                    si.INTENT_ORDER,
                    format_func=lambda k: si.INTENT_TEN[k],
                    key="cs-si-edit-i",
                )
                if e3.button("Lưu khoá tay", type="primary", key="cs-si-edit-save"):
                    si.luu_intent_thu_cong(q_sel, i_sel)
                    st.success(f"Đã khoá `{q_sel}` → **{si.INTENT_NGAN[i_sel]}**.")
                    st.rerun()
                if e4.button("Bỏ khoá", disabled=(not cur_item or cur_item["nguon"] == "quy_tac"), key="cs-si-edit-del"):
                    si.bo_khoa_intent(q_sel)
                    st.info(f"Đã đưa `{q_sel}` về phân loại tự động.")
                    st.rerun()
    else:
        r = cs.tu_khoa_cu_moi(cur, prev)
        if r.get("can_so_sanh"):
            st.info("Cần bật **So sánh** (ví dụ: *Kỳ liền trước* hoặc *Cùng kỳ năm trước*) ở thanh chọn kỳ phía trên để tách Từ khoá cũ và Từ khoá mới.")
            return
        if not r["co_du_lieu"]:
            st.info("Chưa có dữ liệu từ khoá trong kỳ này. " + can_cap_nhat)
            return

        sk = r["so_tu_khoa"]
        by_g = {x["ma"]: x for x in r["rows"]}
        cu_g = by_g.get("cu") or {}
        moi_g = by_g.get("moi") or {}
        mat_g = by_g.get("mat") or {}

        mc = st.columns(4)
        mc[0].metric(
            "Từ khoá có hiển thị (GSC)",
            f"{sk['cur']:,}",
            delta=f"{sk['cur'] - sk['prev']:+,} so với kỳ trước ({sk['prev']:,})",
            help="Tổng số từ khoá khác nhau có lượt hiển thị trong kỳ hiện tại so với kỳ trước.",
        )
        mc[1].metric(
            "Từ khoá cũ (ổn định)",
            f"{sk['cu']:,} từ",
            delta=f"{cu_g.get('chenh_nhap', 0):+,} nhấp ({cu_g.get('clicks_truoc', 0):,} → {cu_g.get('clicks', 0):,})",
            help="Các từ khoá xuất hiện ở cả 2 kỳ – phản ánh hiệu suất thật sau khi loại bỏ hiệu ứng loãng từ khoá mới.",
        )
        pos_m = f"vị trí TB {moi_g['position']:.1f}" if moi_g.get("position") else "chưa có vị trí"
        mc[2].metric(
            "Từ khoá mới xuất hiện",
            f"+{sk['moi']:,} từ",
            delta=f"{pos_m} · CTR {moi_g.get('ctr', 0) * 100:.1f}%",
            delta_color="off",
            help="Từ khoá hoàn toàn mới xuất hiện ở kỳ này. Khi mới lên sóng ở trang 2–4, nhóm này thường kéo Vị trí TB & CTR toàn site xuống.",
        )
        mc[3].metric(
            "Từ khoá không còn hiển thị",
            f"{sk['mat']:,} từ",
            delta=f"kỳ trước {mat_g.get('clicks_truoc', 0):,} nhấp · {mat_g.get('impressions_truoc', 0):,} hiển thị",
            delta_color="off",
            help="Từ khoá có hiển thị ở kỳ trước nhưng không xuất hiện trong kỳ này.",
        )

        _cs_nhan_xet(r["nhan_xet"])

        # Bảng tổng hợp 3 nhóm
        df_sum_cm = _cs_bang_nhom(r["rows"], True, {"Số từ khoá": "so_tu_khoa"})
        show_table(df_sum_cm, "cs-cm-tong", column_config=CS_COLS, hint=False)

        # Chi tiết từng nhóm từ khoá
        nhom_opts = ["Từ khoá mới", "Từ khoá cũ (so 2 kỳ)", "Từ khoá biến mất"]
        chon_cm = st.pills("Danh sách chi tiết", nhom_opts, selection_mode="single", default=nhom_opts[0], key="cs-cm-tab") or nhom_opts[0]
        if chon_cm.startswith("Từ khoá mới"):
            df_d = pd.DataFrame([{
                "Từ khoá": x["query"], "Trang đích": x["page"],
                "Nhấp": x["clicks"], "Hiển thị": x["impressions"],
                "CTR": round(x["ctr"] * 100, 1),
                "Vị trí TB": round(x["position"], 1) if x["position"] is not None else None,
            } for x in r["danh_sach"]["moi"]])
            show_table(
                so_hoa(df_d, ["CTR", "Vị trí TB"]), "cs-cm-moi",
                column_config={"CTR": st.column_config.NumberColumn(format="%.1f%%"),
                               "Vị trí TB": st.column_config.NumberColumn(format="%.1f")},
                empty="Không có từ khoá mới trong kỳ này.",
            )
        elif chon_cm.startswith("Từ khoá cũ"):
            df_d = pd.DataFrame([{
                "Từ khoá": x["query"], "Trang đích": x["page"],
                "Nhấp": x["clicks"], "± Nhấp": x["chenh_nhap"],
                "Hiển thị": x["impressions"], "± Hiển thị": x["chenh_hien_thi"],
                "Vị trí TB": round(x["position"], 1) if x["position"] is not None else None,
                "Vị trí kỳ trước": round(x["pos_truoc"], 1) if x["pos_truoc"] is not None else None,
            } for x in r["danh_sach"]["cu"]])
            show_table(
                so_hoa(df_d, ["Vị trí TB", "Vị trí kỳ trước"]), "cs-cm-cu",
                column_config={"Vị trí TB": st.column_config.NumberColumn(format="%.1f"),
                               "Vị trí kỳ trước": st.column_config.NumberColumn(format="%.1f")},
                empty="Không có từ khoá trùng ở cả 2 kỳ.",
            )
        else:
            df_d = pd.DataFrame([{
                "Từ khoá": x["query"], "Trang đích (kỳ trước)": x["page"],
                "Nhấp kỳ trước": x["clicks"], "Hiển thị kỳ trước": x["impressions"],
                "Vị trí TB kỳ trước": round(x["position"], 1) if x["position"] is not None else None,
            } for x in r["danh_sach"]["mat"]])
            show_table(
                so_hoa(df_d, ["Vị trí TB kỳ trước"]), "cs-cm-mat",
                column_config={"Vị trí TB kỳ trước": st.column_config.NumberColumn(format="%.1f")},
                empty="Không có từ khoá nào biến mất.",
            )


def render_search_console(ctx):
    bind_ctx(globals(), ctx)
    gs = gsettings()
    gc = gcfg(cfg)
    first, last = data_bounds()
    stt = sync_status()

    def _dmy(x):
        return f"{x[8:10]}/{x[5:7]}" if x else "–"
    tieu_de("Search Console & GA4", "Dữ liệu lấy từ Google bằng quyền **chỉ xem**, lưu theo ngày trên máy này – không "
            "chạm vào server website.\n\n- Lịch tự động cập nhật **mỗi sáng**.\n- 2–3 ngày gần nhất Google còn đang chốt "
            "số (có thể tăng nhẹ ở lần sau).\n- Search Console chỉ giữ 16 tháng; dữ liệu đã lưu trên máy thì giữ mãi.\n\n"
            "Hướng dẫn kết nối Google: Cài đặt › Kết nối Google.",
            tom_tat=(f"Search Console {first:%d/%m/%Y} → {last:%d/%m/%Y}"
                     + (f" · GA4 tới {_dmy(stt['ga4']['den'])}" if "ga4" in stt else "")
                     + f" · cập nhật {ngay_than_thien(stt['gsc']['luc'])}") if last else None)
    if not gs["email"]:
        st.info("Chưa kết nối Google. Làm theo hướng dẫn dưới đây một lần (khoảng 10 phút), rồi bấm **Kiểm tra kết nối**.")
        ket_noi_google_ui(mo=True)
        st.stop()

    # ---- Thanh bộ lọc: kỳ · so sánh · biểu đồ + nút cập nhật
    with st.container(border=True, key="card-ky-google"):
        p1, p2, p3, p4 = st.columns([2.2, 1.8, 1.6, 1.4], vertical_alignment="bottom")
        if p4.button("Cập nhật từ Google", type="primary", width="stretch",
                     help="Lấy phần dữ liệu còn thiếu (vài giây). Không chạm vào server website."):
            bar = st.progress(0.0, text="Đang bắt đầu…")
            try:
                google_sync(cfg, progress=lambda d, t_, m_: bar.progress(min(d / max(t_, 1), 1.0), text=m_))
            except GoogleError as e:
                bar.empty()
                st.error(str(e))
                st.stop()
            bar.empty()
            period_data.clear()
            st.toast("Đã cập nhật dữ liệu từ Google")
            st.rerun()
        if not last:
            st.info("Chưa có dữ liệu trên máy. Bấm **Cập nhật từ Google** (lần đầu lấy tối đa 16 tháng, khoảng 10 giây).")
            st.stop()
        remember("gsc-ky", "gsc_ky", "28 ngày gần nhất", PRESETS)
        preset = p1.selectbox("Kỳ báo cáo", PRESETS, key="gsc-ky")
        set_pref("gsc_ky", preset)
        if preset == "Tuỳ chỉnh":
            from datetime import timedelta as _td
            rng = p1.date_input("Từ ngày → đến ngày", value=(max(first, last - _td(days=27)), last),
                                min_value=first, max_value=last, format="DD/MM/YYYY", key="gsc-cur-rng")
            if not isinstance(rng, (tuple, list)) or len(rng) < 2:
                st.info("Chọn tiếp ngày kết thúc trong lịch.")
                st.stop()
            cur = (min(rng[0], rng[1]), max(rng[0], rng[1]))
        else:
            cur = preset_range(preset, last, first)
        remember("gsc-cmp", "gsc_so_sanh", SO_SANH[0], SO_SANH)
        cmp = p2.selectbox("So sánh với", SO_SANH, key="gsc-cmp")
        set_pref("gsc_so_sanh", cmp)
        custom_prev = None
        if cmp == "Tuỳ chỉnh":
            n_days = max(1, (cur[1] - cur[0]).days + 1)
            p_end = max(first, cur[0] - timedelta(days=1))
            p_start = max(first, p_end - timedelta(days=n_days - 1))
            prng = p2.date_input("Kỳ so sánh (từ → đến)", value=(p_start, p_end),
                                 min_value=first, max_value=last, format="DD/MM/YYYY", key="gsc-prev-rng")
            if isinstance(prng, (tuple, list)) and len(prng) >= 2:
                custom_prev = (min(prng[0], prng[1]), max(prng[0], prng[1]))
            elif isinstance(prng, (tuple, list)) and len(prng) == 1:
                st.info("Chọn tiếp ngày kết thúc cho kỳ so sánh trong lịch.")
                custom_prev = (prng[0], p_end)
            else:
                custom_prev = (p_start, p_end)
        remember("gsc-unit", "gsc_bieu_do", "Ngày", ["Ngày", "Tuần", "Tháng"])
        unit = p3.pills("Biểu đồ theo", ["Ngày", "Tuần", "Tháng"], wrap=True, selection_mode="single", key="gsc-unit") or "Ngày"
        set_pref("gsc_bieu_do", unit)
        prev = compare_range(cur, cmp, custom_prev=custom_prev)
        st.caption(f"Kỳ đang xem: **{cur[0]:%d/%m/%Y} → {cur[1]:%d/%m/%Y}** ({(cur[1] - cur[0]).days + 1} ngày)"
                   + (f" · so với {prev[0]:%d/%m/%Y} → {prev[1]:%d/%m/%Y}" if prev else " · không so sánh")
                   + (f"  \n🟡 dữ liệu chỉ có từ {first:%d/%m/%Y}" if cur[0] < first else ""))

    _sync_sig = "|".join(f"{k}:{v.get('luc', '')}" for k, v in sorted(stt.items())) or stt["gsc"]["luc"]
    data, an = period_data(str(cur[0]), str(cur[1]), cmp, _sync_sig,
                           prev_a=str(prev[0]) if prev else "", prev_b=str(prev[1]) if prev else "")
    d = data
    iruns = store.list_google_runs("index", limit=1)
    irun = store.get_google_run(iruns[0]["id"]) if iruns else None
    idx_iss = index_issues(irun["data"], cfg) if irun else []

    _full_runs_gsc = [r for r in runs if r["mode"] == "full"]
    _c_run_gsc = cached_run(_full_runs_gsc[0]["id"]) if _full_runs_gsc else None
    has_prev_cmp = prev is not None
    ai_res = ats.phan_tich_ai_tao_sinh(d, an, cfg=cfg, crawl_run=_c_run_gsc, has_compare=has_prev_cmp)
    t_ai_top = ai_res["tong"]

    t = an["tong"]
    c, p = t["cur"], t["prev"]
    so = t["co_ky_truoc"] and prev is not None
    if prev is not None and not t["co_ky_truoc"]:
        st.caption(f"Kỳ so sánh chưa có dữ liệu Search Console (có từ {first:%d/%m/%Y}) – chưa hiện ▲▼.")

    # ---- Thanh xem nhanh: Sắp xếp 2 hàng × 5 thẻ (Hàng 1: Tìm kiếm Google & AI tạo sinh · Hàng 2: Người dùng, Sự kiện GA4 & Độ phủ trích dẫn AI)
    has_ga4_top = "organic" in t
    ga_so = bool(has_prev_cmp and t.get("co_ky_truoc_ga4"))
    co_mr_top = bool(t.get("ga4_co_mo_rong"))
    if has_ga4_top:
        m1 = st.columns(5)
        m1[0].metric("Lượt nhấp (GSC)", f"{c['clicks']:,}", delta=doi(c["clicks"], p["clicks"]) if so else None,
                     help="Nguồn: Search Console. Tổng lượt nhấp từ kết quả tìm kiếm Google.")
        m1[1].metric("Hiển thị (GSC)", f"{c['impressions']:,}", delta=doi(c["impressions"], p["impressions"]) if so else None,
                     help="Nguồn: Search Console. Tổng lượt hiển thị trên kết quả tìm kiếm Google.")
        m1[2].metric("CTR (GSC)", f"{c['ctr'] * 100:.1f}%",
                     delta=f"{(c['ctr'] - p['ctr']) * 100:+.1f} điểm % (từ {p['ctr'] * 100:.1f}%)" if so else None,
                     help="Nguồn: Search Console. Tỷ lệ nhấp = Lượt nhấp / Hiển thị.")
        vt_metric(m1[3], "Vị trí TB (GSC)", f"{c['position']:.1f}", c["position"], p["position"] if so else None,
                  help="Nguồn: Search Console. " + VT_HELP)
        m1[4].metric(
            "Phiên AI tạo sinh (GA4)",
            f"{t['ai']:,}",
            delta=doi(t["ai"], t["ai_truoc"]) if ga_so else None,
            help=(f"Nguồn: GA4. Số phiên truy cập từ các nền tảng AI tạo sinh (ChatGPT, Google Gemini, Perplexity, Claude, Copilot…) "
                  f"– chiếm {t_ai_top['ty_trong_phien'] * 100:.1f}% tổng phiên toàn site ({t_ai_top['so_nen_tang']} nền tảng AI)."),
        )

        m2 = st.columns(5)
        u_cur = int(t.get("ga4_users", 0) or 0)
        u_prev = int(t.get("ga4_users_truoc", 0) or 0)
        nu_cur = int(t.get("ga4_new_users", 0) or 0)
        ke_cur = int(round(t.get("ga4_key_events", 0) or 0))
        ke_prev = int(round(t.get("ga4_key_events_truoc", 0) or 0))
        ev_cur = int(t.get("ga4_events", 0) or 0)
        ev_prev = int(t.get("ga4_events_truoc", 0) or 0)
        m2[0].metric(
            "Tổng người dùng (GA4)",
            f"{u_cur:,}",
            delta=doi(u_cur, u_prev) if ga_so else None,
            help=("Nguồn: GA4 (`totalUsers` cộng theo ngày trên tên miền chính"
                  + (f" · trong đó {nu_cur:,} người dùng mới" if co_mr_top else "")
                  + ")."),
        )
        m2[1].metric(
            "Phiên từ Google (GA4)",
            f"{t['organic']:,}",
            delta=doi(t["organic"], t["organic_truoc"]) if ga_so else None,
            help=(f"Nguồn: GA4. Phiên truy cập kênh Organic Search (tổng mọi kênh toàn site: {int(t.get('ga4_sessions', 0)):,} phiên · "
                  f"tỷ lệ thoát toàn site: {t.get('ga4_bounce_rate', 0) * 100:.1f}%)."),
        )
        m2[2].metric(
            "Sự kiện quan trọng (GA4)",
            f"{ke_cur:,}",
            delta=doi(ke_cur, ke_prev) if ga_so else None,
            help=f"Nguồn: GA4 (`keyEvents` mọi kênh). Sự kiện chính theo dõi: {gc['su_kien_chinh']}.",
        )
        m2[3].metric(
            "Tổng số sự kiện (GA4)",
            f"{ev_cur:,}" if (co_mr_top or ev_cur > 0) else "–",
            delta=doi(ev_cur, ev_prev) if (ga_so and co_mr_top) else None,
            help=("Nguồn: GA4 (`eventCount` – tổng mọi sự kiện tương tác diễn ra trên website)."
                  if co_mr_top else "Bấm nút 'Cập nhật từ Google' ở góc trên một lần để đồng bộ chỉ số Tổng số sự kiện từ GA4."),
        )
        m2[4].metric(
            "URL được AI trích dẫn",
            f"{t_ai_top['so_url']:,}",
            delta=doi(t_ai_top["so_url"], t_ai_top["so_url_truoc"]) if (ga_so and t_ai_top["so_url_truoc"] is not None) else None,
            help="Nguồn: GA4. Số lượng URL đích trên website được các công cụ AI tạo sinh trích dẫn và dẫn người dùng truy cập trong kỳ (xem chi tiết ở tab 'AI tạo sinh').",
        )
    else:
        m = st.columns(4)
        m[0].metric("Lượt nhấp (GSC)", f"{c['clicks']:,}", delta=doi(c["clicks"], p["clicks"]) if so else None,
                    help="Nguồn: Search Console.")
        m[1].metric("Hiển thị (GSC)", f"{c['impressions']:,}", delta=doi(c["impressions"], p["impressions"]) if so else None,
                    help="Nguồn: Search Console.")
        m[2].metric("CTR (GSC)", f"{c['ctr'] * 100:.1f}%",
                    delta=f"{(c['ctr'] - p['ctr']) * 100:+.1f} điểm % (từ {p['ctr'] * 100:.1f}%)" if so else None,
                    help="Nguồn: Search Console. Tỷ lệ nhấp = nhấp / hiển thị.")
        vt_metric(m[3], "Vị trí TB (GSC)", f"{c['position']:.1f}", c["position"], p["position"] if so else None,
                  help="Nguồn: Search Console. " + VT_HELP)
        if an.get("ga4_loi"):
            st.warning(f"GA4: {an['ga4_loi']}")

    anns_gsc = render_nhat_ky_seo_expander("gsc", url="", site_code=site, cur_range=cur, last_date=last)
    daily = series(d["gsc"]["cur"].get("ngay", []), unit)
    if daily:
        u = unit.lower()
        g1, g2 = st.columns(2)
        with g1:
            st.altair_chart(daily_chart(daily, "clicks", f"Lượt nhấp theo {u}", annotations=anns_gsc), width="stretch")
        with g2:
            st.altair_chart(daily_chart(daily, "impressions", f"Lượt hiển thị theo {u}", annotations=anns_gsc), width="stretch")
        if unit != "Ngày":
            st.caption(f"Mỗi điểm = tổng một {u} (điểm đầu / cuối có thể là {u} chưa trọn).")

    # ---- Thanh Tab: bổ sung tab "AI tạo sinh" ngay bên cạnh "GEO tháng"
    _skip_en_gsc = tam_gac_en(cfg, _c_run_gsc)
    decay_res = cached_decay(14, str(cur[1]), _c_run_gsc["id"] if _c_run_gsc else 0, not _skip_en_gsc)
    _gsc_an_iss = [
        i for i in an["issues"]
        if not (_skip_en_gsc and ngon_ngu(i.get("url") or "/", cfg=cfg, run=_c_run_gsc) == "en")
    ]
    all_iss = sort_issues(_gsc_an_iss + idx_iss + (decay_res.get("issues") or []))
    _viec_mo_gsc, _, _ = ttv.loc_viec(all_iss, nguon="google", an_da_xu_ly=True)
    n_ch = len(an["co_hoi"]) + len(an["ctr_thap"]) + len(an["tranh"])
    n_dc = len(decay_res.get("trang") or [])
    gsc_tabs = [f"Việc cần làm ({len(_viec_mo_gsc)})", f"Suy giảm ({n_dc})", f"Cơ hội ({n_ch})", "Trang & từ khoá",
                "GA4", "Index", f"AI tạo sinh ({t_ai_top['so_url']})", "GEO tháng", "Chuyên sâu"]
    gsc_tab = tab_bar(gsc_tabs, "gsc-tab", "gsc_tab").split(" (")[0]
    gsc_idx = {
        "Việc cần làm": 0, "Suy giảm": 10, "GA4": 6, "Index": 7,
        "AI tạo sinh": 11, "GEO tháng": 8, "Chuyên sâu": 9,
    }.get(gsc_tab)
    if gsc_tab == "Cơ hội":
        # giá trị cố định (1/2/3), số đếm chỉ ở nhãn – để `default` không đổi theo dữ liệu (tránh nuốt lần bấm)
        ten_ = {1: f"Cơ hội top 10 ({len(an['co_hoi'])})", 2: f"CTR thấp ({len(an['ctr_thap'])})",
                3: f"Tranh từ khoá ({len(an['tranh'])})"}
        gsc_idx = st.segmented_control("Phần", [1, 2, 3], key="gsc-sub-ch", label_visibility="collapsed",
                                       format_func=ten_.get, default=1) or 1
    elif gsc_tab == "Trang & từ khoá":
        sub_ = {"Trang": 4, "Từ khoá": 5}
        pick_ = st.segmented_control("Phần", list(sub_), key="gsc-sub-tk", label_visibility="collapsed",
                                     default="Trang") or "Trang"
        gsc_idx = sub_[pick_]
    if gsc_idx == 0:
        huong_dan("🔴 cần xử lý ngay · 🟡 nên xem · 🔵 cơ hội / ghi nhận. Mở rộng cột Chi tiết để xem từ khoá và việc nên làm.")
        if _skip_en_gsc:
            st.caption("Đang bật **Tạm gác bản tiếng Anh (/en/)**: cảnh báo Google của `/en/` được ẩn khỏi danh sách này (có thể tắt bất kỳ lúc nào trong *Cài đặt › Dự án & Website*).")
        show_issues(all_iss, "google", default_levels=("loi", "canh_bao", "thong_tin"))
    if gsc_idx == 1:
        huong_dan(f"Từ khoá ở vị trí 8–20 (cuối trang 1 – trang 2) có ≥ {gc['luot_hien_thi_toi_thieu']} lượt hiển thị: "
                   "gần lên top nhất, đáng đầu tư nội dung + link nội bộ trước.")
        show_table(gsc_keywords_table(an["co_hoi"]), "g-cohoi", empty="Chưa có từ khoá nào ở vị trí 8–20 đủ lượt hiển thị.")
    if gsc_idx == 2:
        huong_dan("Trang đứng top 10 nhưng lượt nhấp < một nửa mức thường gặp ở vị trí đó → viết lại meta description "
                   "(giữ nguyên title SEO).")
        show_table(ctr_table(an), "g-ctr", empty="Không có trang nào CTR thấp bất thường.")
    if gsc_idx == 3:
        huong_dan("Từ khoá có ≥ 2 trang cùng ngôn ngữ cùng nhận nhiều lượt hiển thị (đã bỏ từ khoá thương hiệu "
                   "và cặp trang VI ↔ EN). Không tự gộp / đổi URL – chọn trang chính rồi chỉnh nội dung + link nội bộ.")
        show_table(tranh_table(an), "g-tranh", empty="Không có từ khoá nào bị nhiều trang tranh nhau.",
                     column_config={"Các trang tranh nhau": st.column_config.TextColumn(width="large")})
    if gsc_idx == 4:
        show_table(gsc_pages_table(an), "g-pages")
        pick = chon_url_co_loc("Từ khoá của một trang", [r["path"] for r in an["pages"]], "gsc-page",
                               allow_empty=True, empty_label="— chọn một trang —")
        if pick:
            rows = [{"Từ khoá": q, "Lượt nhấp": dd["clicks"], "Lượt hiển thị": dd["impressions"],
                     "Vị trí TB": round(dd["position"], 1)}
                    for q, dd in sorted(page_queries(d, pick).items(), key=lambda kv: -kv[1]["impressions"])]
            show_table(pd.DataFrame(rows), "g-page-kw", empty="Trang này chưa có từ khoá trong kỳ.")
    if gsc_idx == 5:
        hide_brand = st.toggle("Ẩn từ khoá thương hiệu", value=False)
        kw = [k for k in an["keywords"] if not (hide_brand and k["thuong_hieu"])]
        show_table(gsc_keywords_table(kw), "g-kw")
    if gsc_idx == 6:
        if not an["ga4"]:
            st.info(an.get("ga4_loi") or "Chưa có GA4 – điền GA4_PROPERTY_ID trong .env (hoặc mục Cài đặt › Dự án & Website) rồi bấm Cập nhật từ Google.")
        else:
            huong_dan(
                f"Số liệu hành vi & chuyển đổi trên `{ACTIVE_HOST}` (đã lọc theo `hostName` chính, lưu theo ngày trên máy):\n\n"
                "- **Thu nạp người dùng (`User Acquisition`)**: Kênh đầu tiên mang người dùng mới biết tới website.\n"
                "- **Thu nạp lưu lượng (`Traffic Acquisition`)**: Kênh dẫn từng phiên truy cập vào website.\n"
                "- **Tỷ lệ thoát (`Bounce Rate`)**: Tỷ lệ phiên không có tương tác (`100% − Tỷ lệ tương tác`). Trang có ≥ 20 phiên mà tỷ lệ thoát > 60% nên rà lại nội dung đầu trang & CTA.\n"
                "- **Sự kiện quan trọng (`Key Events`)**: Các sự kiện được đánh dấu chuyển đổi quan trọng trong GA4 (như bấm nút CTA, gửi form, đăng ký)."
            )
            if not co_mr_top:
                st.info("Bấm nút **Cập nhật từ Google** ở thanh đầu trang một lần để tải đầy đủ lịch sử *Người dùng mới*, *Thu nạp người dùng*, *Tổng số sự kiện* và *Chi tiết từng sự kiện* từ GA4.")

            # 6 thẻ sức khoẻ hành vi & sự kiện GA4 (chia 2 hàng × 3 cột thoáng mắt)
            gk1 = st.columns(3)
            s_tot_g = int(t.get("ga4_sessions", 0) or 0)
            s_prev_g = int(t.get("ga4_sessions_truoc", 0) or 0)
            u_tot_g = int(t.get("ga4_users", 0) or 0)
            u_prev_g = int(t.get("ga4_users_truoc", 0) or 0)
            nu_tot_g = int(t.get("ga4_new_users", 0) or 0)
            nu_prev_g = int(t.get("ga4_new_users_truoc", 0) or 0)
            br_cur = float(t.get("ga4_bounce_rate", 0.0) or 0.0)
            br_prev = float(t.get("ga4_bounce_rate_truoc", 0.0) or 0.0)
            er_cur = float(t.get("ga4_engagement_rate", 0.0) or 0.0)
            sec_cur = float(t.get("ga4_avg_sec", 0.0) or 0.0)
            sec_prev = float(t.get("ga4_avg_sec_truoc", 0.0) or 0.0)
            ke_tot_g = int(round(t.get("ga4_key_events", 0) or 0))
            ke_prev_g = int(round(t.get("ga4_key_events_truoc", 0) or 0))
            ev_tot_g = int(t.get("ga4_events", 0) or 0)
            ev_prev_g = int(t.get("ga4_events_truoc", 0) or 0)

            gk1[0].metric("Tổng phiên (GA4)", f"{s_tot_g:,}", delta=doi(s_tot_g, s_prev_g) if ga_so else None,
                          help="Tổng phiên truy cập từ mọi kênh.")
            gk1[1].metric("Tổng người dùng", f"{u_tot_g:,}", delta=doi(u_tot_g, u_prev_g) if ga_so else None,
                          help="Tổng số người dùng hoạt động theo ngày trong kỳ.")
            gk1[2].metric(
                "Người dùng mới",
                f"{nu_tot_g:,}" if co_mr_top else "–",
                delta=doi(nu_tot_g, nu_prev_g) if (ga_so and co_mr_top) else None,
                help=(f"Người dùng truy cập website lần đầu tiên ({(nu_tot_g / u_tot_g * 100):.1f}% tổng người dùng)."
                      if (co_mr_top and u_tot_g) else "Người dùng truy cập website lần đầu tiên trong kỳ."),
            )
            gk2 = st.columns(3)
            gk2[0].metric(
                "Tỷ lệ thoát",
                f"{br_cur * 100:.1f}%",
                delta=(f"{(br_cur - br_prev) * 100:+.1f} điểm %" if ga_so else None),
                delta_color="inverse",
                help=f"Tỷ lệ phiên không tương tác (= 100% − {er_cur * 100:.1f}% tỷ lệ tương tác). Giảm là tốt (màu xanh).",
            )
            gk2[1].metric(
                "Thời gian tương tác TB",
                ats.fmt_thoi_gian_tb(sec_cur) if sec_cur > 0 else "–",
                delta=(f"{int(round(sec_cur - sec_prev)):+d}s" if (ga_so and sec_cur > 0 and sec_prev > 0) else None),
                help=f"Thời gian tương tác trung bình mỗi phiên · Tỷ lệ tương tác: {er_cur * 100:.1f}%.",
            )
            gk2[2].metric(
                "Sự kiện quan trọng",
                f"{ke_tot_g:,}",
                delta=doi(ke_tot_g, ke_prev_g) if ga_so else None,
                help=(f"Tổng số lượt sự kiện quan trọng (`keyEvents`) · Tổng mọi sự kiện: {ev_tot_g:,} lượt"
                      + (f" ({ev_tot_g - ev_prev_g:+,} so kỳ trước)." if (ga_so and co_mr_top) else ".")),
            )

            ga4_sub_labels = {
                1: "Thu nạp người dùng & lưu lượng",
                2: "Sự kiện quan trọng & Tổng sự kiện",
                3: "Trang đích & Tỷ lệ thoát",
            }
            ga4_sub = st.segmented_control(
                "Mảng phân tích GA4",
                [1, 2, 3],
                format_func=ga4_sub_labels.get,
                default=1,
                label_visibility="collapsed",
                key="ga4-sub-view",
            ) or 1

            if ga4_sub == 1:
                st.markdown(f"**Thu nạp lưu lượng theo Kênh phiên (`Traffic Acquisition` – chỉ `{ACTIVE_HOST}`)**")
                show_table(ga4_channels_table(an), "g-kenh", empty="Chưa có dữ liệu kênh trong kỳ này.")

                ua_df = ga4_user_acquisition_table(an)
                st.markdown("**Thu nạp người dùng mới theo Kênh đầu tiên (`User Acquisition`)**")
                if ua_df.empty:
                    st.caption("Bấm **Cập nhật từ Google** ở đầu trang để tải bảng Thu nạp người dùng mới từ GA4.")
                else:
                    show_table(ua_df, "g-ga4-user-acq")

                sm_df = ga4_source_medium_table(an)
                if not sm_df.empty:
                    st.markdown("**Chi tiết Nguồn / Phương tiện (`Source / Medium`)**")
                    show_table(sm_df, "g-ga4-src-med")

            elif ga4_sub == 2:
                st.markdown(f"**Sự kiện quan trọng (`Key Events` · đang theo dõi chính: `{gc['su_kien_chinh']}`)**")
                ke_df = ga4_events_table(an, chi_quan_trong=True)
                show_table(ke_df, "g-ga4-key-events", empty="Chưa ghi nhận sự kiện quan trọng nào trong kỳ này.")

                st.markdown("**Trang khách thực hiện Sự kiện chính nhiều nhất**")
                ke_pages_df = ga4_key_events_pages_table(an)
                show_table(
                    ke_pages_df,
                    "g-ga4-ke-pages",
                    empty="Chưa có dữ liệu sự kiện chính theo trang trong kỳ này.",
                    column_config={"Chi tiết từng sự kiện": st.column_config.TextColumn(width="medium")},
                )

                all_ev_df = ga4_events_table(an, chi_quan_trong=False)
                sk_phu_list = gc.get("su_kien_phu_list") or []
                if sk_phu_list and not all_ev_df.empty and "Tên sự kiện" in all_ev_df.columns:
                    phu_df = all_ev_df[all_ev_df["Tên sự kiện"].isin(sk_phu_list)].reset_index(drop=True)
                    st.markdown(
                        f"**Hành vi quan tâm mua hàng** *(tách riêng, không cộng vào Sự kiện chính: `{gc['su_kien_phu']}`)*"
                    )
                    show_table(phu_df, "g-ga4-micro-events", empty="Chưa ghi nhận hành vi quan tâm nào trong kỳ này.")

                st.markdown(
                    f"**Toàn bộ Sự kiện trên website (`All Events` – tổng cộng {ev_tot_g:,} lượt sự kiện)**"
                    if co_mr_top else "**Toàn bộ Sự kiện trên website (`All Events`)**"
                )
                if all_ev_df.empty or not co_mr_top:
                    st.caption("Bấm **Cập nhật từ Google** ở đầu trang để đồng bộ danh sách toàn bộ sự kiện (`page_view`, `scroll`, `user_engagement`, `click`…) từ GA4.")
                if not all_ev_df.empty:
                    show_table(all_ev_df, "g-ga4-all-events")

            elif ga4_sub == 3:
                lp_mode = st.pills(
                    "Lọc trang đích",
                    ["Tất cả kênh", "Chỉ khách từ Google (Organic Search)", "Tỷ lệ thoát cao (≥ 60%, ≥ 10 phiên)"],
                    default="Tất cả kênh",
                    selection_mode="single",
                    wrap=True,
                    key="ga4-lp-filter",
                ) or "Tất cả kênh"
                if lp_mode.startswith("Chỉ khách từ Google"):
                    st.markdown("**Trang đích của khách từ Google (`Organic Search`) & Tỷ lệ thoát**")
                    show_table(ga4_organic_table(an), "g-organic", empty="Chưa có phiên nào từ Google trong kỳ này.")
                else:
                    src_lp = an["ga4"].get("trang_dich_all") or an["ga4"].get("organic") or []
                    if lp_mode.startswith("Tỷ lệ thoát cao"):
                        src_lp = [r for r in src_lp if r.get("sessions", 0) >= 10 and r.get("bounce_rate", 0.0) >= 0.6]
                        src_lp = sorted(src_lp, key=lambda r: (-r.get("bounce_rate", 0.0), -r.get("sessions", 0)))
                    st.markdown(f"**Hiệu quả Trang đích & Tỷ lệ thoát ({len(src_lp)} trang)**")
                    show_table(
                        ga4_landing_table(src_lp, has_prev=has_prev_cmp, co_mo_rong=co_mr_top),
                        "g-ga4-lp-all",
                        empty="Không có trang đích nào khớp điều kiện lọc trong kỳ này.",
                    )
    if gsc_idx == 7:
        huong_dan("Trạng thái index THẬT trong Google (URL Inspection) – mọi URL trong sitemap + trang cố ý noindex "
                   "(lịch tự động kiểm tra mỗi tuần). "
                   "Hạn mức Google 2000 URL/ngày; mỗi URL ~1 giây.")
        if st.button("Kiểm tra index ngay"):
            bar = st.progress(0.0, text="Đang bắt đầu…")
            try:
                rid, _, _ = google_index(progress=lambda dn, tt, mm: bar.progress(min(dn / max(tt, 1), 1.0), text=mm))
            except GoogleError as e:
                bar.empty()
                st.error(str(e))
                st.stop()
            bar.empty()
            st.toast(f"Đã kiểm tra index (lần #{rid})")
            st.rerun()
        if irun:
            st.markdown(f"Lần kiểm tra gần nhất: {fmt_time(irun['started'])} · {irun['kieu']} "
                        "(trang kiểm tra lẻ / hàng loạt sau đó được gộp vào đây)")
            show_table(index_table(irun["data"]), "g-index")
        else:
            st.info("Chưa kiểm tra lần nào.")

        st.markdown("##### Kiểm tra danh sách URL")
        huong_dan(f"Dán URL (mỗi dòng một URL, hoặc đường dẫn bắt đầu bằng /). Chỉ nhận URL của `{ACTIVE_HOST}` – "
                   "Search Console chỉ kiểm tra được URL của site mình. Tối đa 300 URL/lần, ~1 giây/URL.")
        bulk_txt = st.text_area("Danh sách URL", key="idx-bulk", height=140, label_visibility="collapsed",
                                placeholder=f"{ACTIVE_BASE}/blog/bai-moi/\n/en/blog/new-post/")
        b_ok, b_bad = parse_url_list(bulk_txt or "", cfg["sites"]["live"]["base"])
        if b_bad:
            st.warning(f"Bỏ qua {len(b_bad)} dòng không thuộc {ACTIVE_HOST}: " + ", ".join(b_bad[:5])
                       + (" …" if len(b_bad) > 5 else ""))
        if st.button(f"Kiểm tra {len(b_ok[:300])} URL", disabled=not b_ok, key="idx-bulk-btn"):
            bar = st.progress(0.0, text="Đang bắt đầu…")
            try:
                st.session_state["idx-bulk-res"] = google_index_paths(
                    b_ok[:300], progress=lambda dn, tt, mm: bar.progress(min(dn / max(tt, 1), 1.0), text=mm))
            except GoogleError as e:
                st.error(str(e))
            bar.empty()
        bres = st.session_state.get("idx-bulk-res")
        if bres:
            bdf = index_table({"base": cfg["sites"]["live"]["base"].rstrip("/"), "results": bres})
            n_ok = sum(1 for r in bres if r.get("verdict") == "PASS")
            st.markdown(f"**Kết quả: {n_ok}/{len(bres)} URL đã index**")
            show_table(bdf, "g-index-bulk")
            buf = io.BytesIO()
            bdf.to_excel(buf, index=False)
            st.download_button("Tải Excel", buf.getvalue(), f"index-{datetime.now():%Y-%m-%d-%H%M}.xlsx",
                               key="idx-bulk-xlsx")

        st.markdown("##### URL mới trong sitemap")
        huong_dan("Lịch tự động mỗi sáng so sitemap với các URL đã biết. URL mới được kiểm tra index ngay, rồi sau 3, 7 và "
                   "14 ngày cho tới khi Google index. Quá 14 ngày chưa index → nên vào Search Console bấm "
                   "\"Yêu cầu lập chỉ mục\".")
        um = url_moi.all_rows()
        if um:
            show_table(pd.DataFrame(url_moi.table_rows()), "g-url-moi")
            late_rows = [r for r in um if r["trang_thai"] in ("qua_han", "dang_theo_doi") and r["lan_kiem"]]
            if late_rows:
                st.markdown("Mở thẳng Search Console để yêu cầu lập chỉ mục: " + " · ".join(
                    f"[{r['path']}](https://search.google.com/search-console/inspect?resource_id="
                    f"{quote(gsettings()['gsc_site'], safe='')}&id={quote(cfg['sites']['live']['base'].rstrip('/') + r['path'], safe='')})"
                    for r in late_rows[:15]))
        else:
            st.info("Chưa có URL mới. Lần chạy tự động đầu tiên chỉ ghi nhận các URL đang có; "
                    "từ lần sau, bài / trang mới thêm vào sitemap sẽ hiện ở đây.")
    if gsc_idx == 8:
        huong_dan(
            "**Kiểm toán & Tối ưu GEO (Generative Engine Optimization)** độc lập ngay trên công cụ:\n\n"
            "- Tự động chấm điểm khả năng website được các công cụ AI (**ChatGPT Search**, **Perplexity**, **Google AI Overviews / Gemini**, **Claude**, **Copilot**…) thu thập, hiểu thực thể và trích dẫn nguồn.\n"
            "- Kiểm tra **8 hạng mục GEO cấp Website** (`/llms.txt`, quyền truy cập AI Bots trong `/robots.txt`, thực thể Schema JSON-LD, tín hiệu E-E-A-T ngày cập nhật/tác giả, mở bài trả lời trực tiếp, cấu trúc H1/H2, độ phủ Index thật, ngữ cảnh liên kết nội bộ).\n"
            "- Chấm **Điểm sẵn sàng GEO (0–100) cho từng trang** kèm danh sách **Việc cần làm để tối ưu GEO** cụ thể.\n"
            "- Hỗ trợ kiểm tra trực tiếp `/llms.txt` & `/robots.txt` và **tự động sinh bản mẫu `/llms.txt`** chuẩn Markdown cho bất kỳ dự án website nào."
        )
        months_g = []
        y_, m_ = last.year, last.month
        for _ in range(6):
            months_g.append(f"{y_}-{m_:02d}")
            y_, m_ = (y_ - 1, 12) if m_ == 1 else (y_, m_ - 1)
        gc1, gc2 = st.columns([2.2, 2.8], vertical_alignment="center")
        mg = gc1.selectbox("Tháng phân tích", months_g, index=0, key="geo-month")
        _def_inc_en_geo = not _skip_en_gsc
        geo_en = gc2.toggle("Bao gồm cả trang tiếng Anh (/en/)", value=_def_inc_en_geo, key=f"geo-inc-en-{int(_def_inc_en_geo)}") if la_da_ngon_ngu(cfg, _c_run_gsc) else True
        gd = geo.phan_tich_geo(cfg, month=mg, crawl_run=_c_run_gsc, bao_gom_en=geo_en)
        if gd["ghi_chu_ky"]:
            st.caption(f"🟡 {gd['ghi_chu_ky']}")
        ct = gd["chi_tiet"]
        gsc_ct = ct.get("gsc") or {}
        gm = st.columns(5)
        geo_sc = gd["metrics"].get("geoScore")
        gm[0].metric(
            "Điểm sẵn sàng GEO",
            f"{geo_sc}/100" if geo_sc is not None else "–",
            delta=f"{ct.get('so_trang_tot', 0)}/{ct.get('tong_trang_geo', 0)} trang đạt Tốt" if ct.get("tong_trang_geo") else None,
            delta_color="off",
            help="Điểm trung bình toàn site (0–100) chấm trên 5 trụ cột: Mở bài trả lời trực tiếp (25đ) · Cấu trúc H1/H2 (20đ) · Thực thể Schema JSON-LD (25đ) · Meta Description (15đ) · Liên kết nội bộ (15đ).",
        )
        gm[1].metric(
            "Phiên từ công cụ AI (GA4)",
            gd["metrics"].get("aiVisits", "–"),
            delta=doi(gd["metrics"].get("aiVisits"), ct.get("ai_visits_truoc")),
            help="Nguồn: GA4. Số phiên truy cập từ ChatGPT, Perplexity, Gemini, Claude, Copilot, DeepSeek, Grok…",
        )
        gm[2].metric(
            "Phiên từ Google (GA4)",
            ct.get("organic", "–"),
            help="Nguồn: GA4. Phiên truy cập kênh Organic Search trong tháng.",
        )
        gm[3].metric(
            "Lượt nhấp Google (GSC)",
            gd["metrics"].get("gscClicks", "–"),
            delta=doi(gsc_ct.get("clicks"), gsc_ct.get("clicks_truoc")) if gsc_ct.get("clicks_truoc") else None,
            help="Nguồn: Search Console.",
        )
        gm[4].metric(
            "Lượt hiển thị (GSC)",
            gsc_ct.get("impressions", "–"),
            delta=doi(gsc_ct.get("impressions"), gsc_ct.get("impressions_truoc")) if gsc_ct.get("impressions_truoc") else None,
            help="Nguồn: Search Console.",
        )

        if ct.get("ai_nguon"):
            st.markdown("**Phân bổ lưu lượng theo công cụ AI (GA4):** " + " · ".join(
                f"**{k}**: {v} phiên" for k, v in sorted(ct["ai_nguon"].items(), key=lambda x: -x[1])
            ))
        if gd.get("ai_trang"):
            st.markdown(f"**Trang đích nhận khách từ công cụ AI ({len(gd['ai_trang'])} trang)**")
            show_table(pd.DataFrame(gd["ai_trang"]), "geo-ai-pages", hint=False)

        # ---- 1. Việc cần làm để tối ưu GEO
        tieu_de(f"Việc cần làm để tối ưu GEO ({len(gd['viec_can_lam'])})", sub=True,
                tom_tat="Các hạng mục kỹ thuật cấp site và các trang cần cải thiện để công cụ AI dễ thu thập & trích dẫn hơn.")
        if not gd["viec_can_lam"]:
            st.success("Website và các trang đang xét đã đạt chuẩn tối ưu GEO trên toàn bộ 8 hạng mục kiểm tra.")
        else:
            show_table(
                pd.DataFrame([{
                    "Mức độ": MUC_DO_TEN.get(v["muc_do"], v["muc_do"]),
                    "Hạng mục": v["hang_muc"],
                    "URL": v["url"],
                    "Hiện trạng / Vấn đề": v["van_de"],
                    "Việc cần làm để tối ưu GEO": v["hanh_dong"],
                } for v in gd["viec_can_lam"]]),
                "geo-todo-tbl",
                column_config={
                    "Hiện trạng / Vấn đề": st.column_config.TextColumn(width="medium"),
                    "Việc cần làm để tối ưu GEO": st.column_config.TextColumn(width="large"),
                },
            )

        # ---- 2. Bảng Kiểm toán & Checklist GEO 8 Hạng mục cấp Website
        tieu_de("Checklist Kiểm toán GEO 8 Hạng mục cấp Website", sub=True,
                tom_tat="Tự động đánh giá từ bản quét toàn site gần nhất, kiểm tra Index và dữ liệu Google.")
        TRANG_THAI_GEO = {"done": "✅ Đạt chuẩn", "part": "🟡 Cần tối ưu", "todo": "⚪ Chưa đạt"}
        if gd["checklist_rows"]:
            show_table(
                pd.DataFrame([{
                    "Hạng mục GEO": r["hang_muc"],
                    "Trạng thái": TRANG_THAI_GEO.get(r["trang_thai"], r["trang_thai"]),
                    "Hiện trạng thực tế": r["hien_trang"],
                    "Hướng dẫn & Gợi ý tối ưu": r["goi_y"],
                } for r in gd["checklist_rows"]]),
                "geo-items",
                hint=False,
                column_config={
                    "Hiện trạng thực tế": st.column_config.TextColumn(width="medium"),
                    "Hướng dẫn & Gợi ý tối ưu": st.column_config.TextColumn(width="large"),
                },
            )
        st.caption(gd["notes_goi_y"])
        if st.button("Lưu báo cáo & số liệu GEO tháng này", key="btn-geo-save-month",
                     help="Lưu kết quả kiểm toán & số liệu GEO tháng này vào du-lieu/geo/ trên máy"):
            p_saved = geo.save(gd)
            st.toast(f"Đã lưu báo cáo GEO tháng: {p_saved.name}")

        # ---- 3. Bảng chấm điểm GEO chi tiết từng trang
        if gd["rows_trang"]:
            tieu_de(f"Chấm điểm sẵn sàng GEO từng Trang ({len(gd['rows_trang'])} trang)", sub=True,
                    tom_tat="Điểm tổng 100 = Mở bài trả lời trực tiếp (25) + Cấu trúc H1/H2 (20) + Thực thể Schema (25) + Meta (15) + Liên kết nội bộ (15).")
            gf1, gf2 = st.columns([2.2, 2.8], vertical_alignment="center")
            geo_filter_lv = gf1.pills(
                "Mức đánh giá",
                ["Tất cả", "Cần tối ưu (< 85đ)", "Đạt chuẩn tốt (≥ 85đ)"],
                default="Tất cả",
                key="geo-page-lv",
            ) or "Tất cả"
            loai_avail_geo = sorted({r["loai_trang"] for r in gd["rows_trang"]}, key=lambda x: LOAI.index(x) if x in LOAI else 99)
            geo_filter_loai = gf2.multiselect("Lọc Loại trang", loai_avail_geo, placeholder="Tất cả loại trang", key="geo-page-loai")
            rows_p_geo = [
                r for r in gd["rows_trang"]
                if (geo_filter_lv == "Tất cả"
                    or (geo_filter_lv.startswith("Cần tối ưu") and r["diem"] < 85)
                    or (geo_filter_lv.startswith("Đạt chuẩn") and r["diem"] >= 85))
                and (not geo_filter_loai or r["loai_trang"] in geo_filter_loai)
            ]
            show_table(
                pd.DataFrame([{
                    "URL": r["path"],
                    "Loại trang": r["loai_trang"],
                    "Điểm GEO": r["diem"],
                    "Xếp loại": r["xep_loai"],
                    "Mở bài (/25)": r["diem_mo_bai"],
                    "Cấu trúc H1-H2 (/20)": r["diem_cau_truc"],
                    "Schema (/25)": r["diem_schema"],
                    "Meta (/15)": r["diem_meta"],
                    "Liên kết (/15)": r["diem_lien_ket"],
                    "Số từ": r["so_tu"],
                    "Số H2": r["so_h2"],
                    "Gợi ý tối ưu GEO": r["goi_y_text"],
                } for r in rows_p_geo]),
                "geo-pages-score",
                column_config={
                    "Điểm GEO": st.column_config.NumberColumn(format="%d"),
                    "Gợi ý tối ưu GEO": st.column_config.TextColumn(width="large"),
                },
                empty="Không có trang nào khớp bộ lọc.",
            )

        # ---- 4. Kiểm tra trực tiếp /llms.txt & /robots.txt (AI Bots) + Trình tạo mẫu /llms.txt tự động
        with st.expander("Kiểm tra trực tiếp /llms.txt & /robots.txt (AI Bots) · Tạo mẫu /llms.txt tự động", expanded=False, key="exp-geo-tools"):
            ai_f = ct.get("ai_files") or {}
            bt1, bt2 = st.columns([2.2, 2.8], vertical_alignment="center")
            if bt1.button("Kiểm tra trực tiếp /llms.txt & /robots.txt ngay", type="primary", width="stretch", key="btn-geo-check-live"):
                with st.spinner("Đang đọc /robots.txt và /llms.txt từ website…"):
                    geo.kiem_tra_truc_tiep_ai_files(cfg, site=site)
                st.toast("Đã cập nhật nội dung /robots.txt & /llms.txt trực tiếp từ website")
                st.rerun()
            bt2.caption(
                f"Nguồn hiện tại: **{ai_f.get('nguon') or 'bản quét gần nhất'}** · "
                f"`/robots.txt`: {'🟢 Có' if ai_f.get('co_robots') else '⚪ Chưa đọc nội dung'} · "
                f"`/llms.txt`: {'🟢 Có' if ai_f.get('co_llms') else '🔴 Chưa có'}"
            )
            if gd.get("ai_bots"):
                st.markdown("**Quyền truy cập của 8 AI Bots chính trong `/robots.txt`:**")
                show_table(
                    pd.DataFrame([{
                        "User-agent (Bot AI)": b["bot"],
                        "Công cụ AI": b["cong_cu"],
                        "Trạng thái": b["trang_thai"],
                        "Quy tắc áp dụng": b["quy_tac"],
                        "Vai trò": b["vai_tro"],
                    } for b in gd["ai_bots"]]),
                    "geo-ai-bots-tbl",
                    hint=False,
                )
            else:
                st.caption("Bấm nút **Kiểm tra trực tiếp /llms.txt & /robots.txt ngay** ở trên để phân tích chi tiết từng dòng User-agent AI Bot.")

            c_llms1, c_llms2 = st.columns(2)
            with c_llms1:
                st.markdown("**Nội dung `/llms.txt` hiện tại trên website**")
                if ai_f.get("llms_text"):
                    st.code(ai_f["llms_text"], language="markdown")
                elif ai_f.get("co_llms"):
                    st.info("Website đã có `/llms.txt` hoạt động (bản quét trước chưa lưu toàn văn nội dung – bấm nút **Kiểm tra trực tiếp** ở trên hoặc từ bản quét sáng mai sẽ hiển thị đầy đủ tại đây).")
                else:
                    st.warning("Website hiện chưa có `/llms.txt` (hoặc chưa kiểm tra). Bạn có thể tải bản mẫu tự động bên phải để đưa lên thư mục gốc của website.")
            with c_llms2:
                st.markdown("**Bản mẫu `/llms.txt` tự động từ dữ liệu quét của dự án**")
                mau_llms = geo.tao_mau_llms_txt(cfg, crawl_run=_c_run_gsc)
                st.code(mau_llms, language="markdown")
                st.download_button(
                    "Tải file llms.txt mẫu",
                    mau_llms.encode("utf-8"),
                    file_name="llms.txt",
                    mime="text/markdown",
                    width="stretch",
                    key="btn-dl-llms-template",
                )
    if gsc_idx == 9:
        xem_chuyen_sau(cur, prev if so else None, gc)
    if gsc_idx == 10:
        huong_dan(
            "**Phát hiện sớm nội dung suy giảm (Content Decay)**: khác với so sánh 1 kỳ thông thường, công cụ quét qua "
            "**3 chu kỳ liên tiếp** để tìm các trang hoặc từ khoá có xu hướng giảm đều đặn về lượt nhấp, lượt hiển thị "
            "hoặc tụt hạng liên tiếp (đã tự động loại trừ trang cố ý noindex và bài mới đăng < 28 ngày).\n\n"
            "**Việc nên làm khi phát hiện trang suy giảm:**\n"
            "- Mở trang trong `Hồ sơ trang` để xem từ khoá nào đang mất hiển thị.\n"
            "- Cập nhật lại nội dung (Content Refresh): bổ sung thông tin mới, ví dụ thực tế, sửa đoạn mở bài và meta description.\n"
            "- Tăng cường link nội bộ từ các bài Cluster liên quan trỏ về trang này, sau đó ghi lại vào **Nhật ký tối ưu SEO** để theo dõi phục hồi."
        )
        dc_col1, dc_col2 = st.columns([2.2, 2.8], vertical_alignment="center")
        dc_days = dc_col1.segmented_control("Độ dài mỗi chu kỳ so sánh", [7, 14, 28],
                                            format_func=lambda k: f"3 chu kỳ × {k} ngày",
                                            default=14, key="gsc-decay-days") or 14
        _def_inc_en_dc = not _skip_en_gsc
        dc_en = dc_col2.toggle("Bao gồm cả trang tiếng Anh (/en/)", value=_def_inc_en_dc, key=f"gsc-decay-en-{int(_def_inc_en_dc)}") if la_da_ngon_ngu(cfg, _c_run_gsc) else True
        dc_data = cached_decay(dc_days, str(cur[1]), _c_run_gsc["id"] if _c_run_gsc else 0, bao_gom_en=dc_en)
        if not dc_data["du_du_lieu"]:
            st.info("Kho dữ liệu Search Console chưa đủ số ngày lịch sử (cần tối thiểu 15 ngày) để phân tích 3 chu kỳ liên tiếp.")
        else:
            k1, k2, k3 = dc_data["ky_1"], dc_data["ky_2"], dc_data["ky_3"]
            st.caption(
                f"Đang phân tích **3 chu kỳ liên tiếp** ({dc_data['so_ngay_ky']} ngày/chu kỳ): "
                f"**Kỳ 1 ({k1[0]:%d/%m}–{k1[1]:%d/%m})** → **Kỳ 2 ({k2[0]:%d/%m}–{k2[1]:%d/%m})** → "
                f"**Kỳ 3 hiện tại ({k3[0]:%d/%m}–{k3[1]:%d/%m})**"
            )
            st.markdown(f"**Trang có xu hướng suy giảm ({len(dc_data['trang'])})**")
            if not dc_data["trang"]:
                st.success("Không phát hiện trang nào bị suy giảm liên tiếp qua 3 chu kỳ.")
            else:
                show_table(pd.DataFrame([{
                    "Mức độ": MUC_DO_TEN.get(r["muc_do"], r["muc_do"]),
                    "Trang": r["path"],
                    "Loại trang": loai_trang(r["path"]),
                    "Nhấp (Kỳ 1 → 2 → 3)": r["xu_huong_nhap"],
                    "Hiển thị (Kỳ 1 → 2 → 3)": r["xu_huong_hien_thi"],
                    "Vị trí TB (Kỳ 1 → 2 → 3)": r["xu_huong_vi_tri"],
                    "Dấu hiệu suy giảm": r["ly_do"],
                    "Việc nên làm": r["goi_y"],
                } for r in dc_data["trang"]]), "g-decay-pages",
                    column_config={"Dấu hiệu suy giảm": st.column_config.TextColumn(width="large"),
                                   "Việc nên làm": st.column_config.TextColumn(width="large")})
            st.markdown(f"**Từ khoá suy giảm qua 3 chu kỳ ({len(dc_data['tu_khoa'])})**")
            show_table(pd.DataFrame([{
                "Từ khoá": r["tu_khoa"],
                "Trang chính": r["trang"],
                "Nhấp (Kỳ 1 → 2 → 3)": r["xu_huong_nhap"],
                "Hiển thị (Kỳ 1 → 2 → 3)": r["xu_huong_hien_thi"],
                "Vị trí TB (Kỳ 1 → 2 → 3)": r["xu_huong_vi_tri"],
                "Dấu hiệu": r["ly_do"],
            } for r in dc_data["tu_khoa"]]), "g-decay-kw", empty="Không có từ khoá nào suy giảm liên tiếp qua 3 chu kỳ.")

    if gsc_idx == 11:
        huong_dan(
            "**Theo dõi AI tạo sinh (Generative AI) & những URL được AI trích dẫn:**\n\n"
            "- **Tự động từ GA4**: Bắt trọn các phiên truy cập từ kênh `AI Assistant` và các nền tảng **ChatGPT**, **Google Gemini**, **Perplexity**, **Claude**, **Microsoft Copilot**, **DeepSeek**, **Grok**, **Meta AI**, **NotebookLM**…; chuẩn hoá đường dẫn để liệt kê chính xác **những URL nào trên site đang được AI trích dẫn** kèm tỷ lệ tương tác, tỷ lệ thoát, thời gian đọc và chuyển đổi.\n"
            "- **Đối chiếu Search Console**: Ghép thứ hạng & lượt nhấp tự nhiên cho từng URL được AI trích dẫn, đồng thời lọc ra các **truy vấn câu hỏi / hội thoại dài** dễ xuất hiện trên **Google AI Overviews**.\n"
            "- **Sổ ghi nhận trích dẫn không nhấp (Zero-click)**: Lưu thêm các lần kiểm tra thực tế trên Google AI Overviews / ChatGPT khi thấy URL được trích dẫn nguồn nhưng khách đọc trực tiếp chưa bấm link.\n"
            "- Để chấm điểm kỹ thuật 8 hạng mục tối ưu cho AI Bots (`/llms.txt`, `/robots.txt`, Schema…), xem tab **GEO tháng** ngay bên cạnh."
        )
        if not an["ga4"]:
            st.info(an.get("ga4_loi") or "Chưa kết nối GA4 – điền GA4_PROPERTY_ID trong mục Cài đặt › Dự án & Website rồi bấm Cập nhật từ Google để tự động theo dõi lưu lượng & URL được AI trích dẫn.")
        else:
            ak = st.columns(5)
            ak[0].metric(
                "Phiên từ AI tạo sinh",
                f"{t_ai_top['sessions']:,}",
                delta=doi(t_ai_top["sessions"], t_ai_top["sessions_truoc"]) if (ga_so and t_ai_top["sessions_truoc"] is not None) else None,
                help=f"Nguồn: GA4. Chiếm {t_ai_top['ty_trong_phien'] * 100:.1f}% tổng phiên toàn site trong kỳ.",
            )
            ak[1].metric(
                "Người dùng từ AI",
                f"{t_ai_top['users']:,}",
                delta=doi(t_ai_top["users"], t_ai_top["users_truoc"]) if (ga_so and t_ai_top["users_truoc"] is not None) else None,
                help="Nguồn: GA4 (`totalUsers` đến từ các nền tảng AI tạo sinh).",
            )
            ak[2].metric(
                "URL được AI trích dẫn",
                f"{t_ai_top['so_url']:,}",
                delta=doi(t_ai_top["so_url"], t_ai_top["so_url_truoc"]) if (ga_so and t_ai_top["so_url_truoc"] is not None) else None,
                help=f"Số trang đích trên `{ACTIVE_HOST}` được các nền tảng AI trích dẫn và dẫn người dùng vào ({t_ai_top['so_nen_tang']} nền tảng AI).",
            )
            ak[3].metric(
                "Tỷ lệ tương tác khách AI",
                f"{t_ai_top['engagement_rate'] * 100:.1f}%" if t_ai_top["sessions"] else "–",
                help=(f"Tỷ lệ thoát khách AI: {t_ai_top['bounce_rate'] * 100:.1f}% · "
                      f"Thời gian tương tác TB: {ats.fmt_thoi_gian_tb(t_ai_top['avg_sec'])}."),
            )
            ak[4].metric(
                "Sự kiện quan trọng từ AI",
                f"{int(round(t_ai_top['key_events'])):,}",
                delta=doi(t_ai_top["key_events"], t_ai_top["key_events_truoc"]) if (ga_so and t_ai_top["key_events_truoc"] is not None) else None,
                help="Số lượt sự kiện quan trọng (`keyEvents`) thực hiện bởi người dùng đến từ các công cụ AI tạo sinh.",
            )

            ai_daily_s = ai_series(ai_res.get("ai_ngay") or [], unit)
            if ai_daily_s and any(r["sessions"] > 0 for r in ai_daily_s):
                u_ai = unit.lower()
                ac1, ac2 = st.columns(2)
                with ac1:
                    ch_ai_s = daily_chart(ai_daily_s, "sessions", f"Phiên từ AI tạo sinh theo {u_ai}", annotations=anns_gsc)
                    if ch_ai_s is not None:
                        st.altair_chart(ch_ai_s, width="stretch")
                with ac2:
                    ch_ai_u = daily_chart(ai_daily_s, "so_url", f"Số URL được AI trích dẫn theo {u_ai}", annotations=anns_gsc)
                    if ch_ai_u is not None:
                        st.altair_chart(ch_ai_u, width="stretch")

            tieu_de(
                f"Danh sách URL được AI tạo sinh trích dẫn ({len(ai_res['url_trich_dan'])} URL)",
                sub=True,
                tom_tat="Các trang trên website được công cụ AI dẫn nguồn và mang người dùng vào trong kỳ (bấm chọn dòng để xem đủ nội dung và mở thẳng trang đích).",
            )
            df_ai_urls = ai_cited_urls_table(ai_res, has_prev=has_prev_cmp, co_mo_rong=co_mr_top)
            show_table(
                df_ai_urls,
                "g-ai-cited-urls",
                empty="Chưa ghi nhận lượt nhấp nào từ các công cụ AI tạo sinh trong kỳ đang chọn.",
                column_config={
                    "Tiêu đề trang": st.column_config.TextColumn(width="medium"),
                    "Nền tảng AI trích dẫn": st.column_config.TextColumn(width="medium"),
                },
            )

            tieu_de(
                f"Hiệu quả theo từng Nền tảng AI tạo sinh ({len(ai_res['nen_tang'])} nền tảng)",
                sub=True,
                tom_tat="Đối chiếu lưu lượng, độ tương tác, tỷ lệ thoát và chuyển đổi giữa ChatGPT, Google Gemini, Perplexity, Claude, Copilot…",
            )
            df_ai_plats = ai_platforms_table(ai_res, has_prev=has_prev_cmp, co_mo_rong=co_mr_top)
            show_table(
                df_ai_plats,
                "g-ai-platforms",
                empty="Chưa có dữ liệu theo nền tảng AI trong kỳ này.",
                column_config={"URL được trích dẫn": st.column_config.TextColumn(width="large")},
            )

        zc_list = ai_res.get("nghi_zero_click") or []
        tieu_de(
            f"Từ khoá Top 1–5 nghi bị AI Overviews / Zero-click hút nhấp ({len(zc_list)})",
            sub=True,
            tom_tat="Các từ khoá phi thương hiệu giữ vững thứ hạng Top 1–5 (hiển thị không giảm) nhưng CTR sụt mạnh ≥ 35% hoặc thấp bất thường – dấu hiệu hộp AI Overviews / Featured Snippet chiếm câu trả lời trực tiếp trên SERP.",
        )
        if zc_list:
            show_table(
                ai_zero_click_table(ai_res, has_prev=has_prev_cmp),
                "g-ai-zero-click",
                column_config={
                    "Dấu hiệu nhận diện": st.column_config.TextColumn(width="medium"),
                    "Việc nên làm": st.column_config.TextColumn(width="large"),
                },
            )
        else:
            st.success("Không phát hiện từ khoá Top 1–5 nào bị sụt giảm CTR bất thường do Zero-click / AI Overviews trong kỳ này.")

        sn_list = ai_res.get("co_hoi_doan_trich") or []
        tieu_de(
            f"Cơ hội tối ưu chiếm Đoạn trích (Featured Snippet & AI Overviews — Top 1–10) ({len(sn_list)})",
            sub=True,
            tom_tat="Đối chiếu trực tiếp các truy vấn câu hỏi / hướng dẫn / so sánh đang ở Top 1–10 với cấu trúc HTML thật của trang đích (Mở bài 40–60 chữ · H2 khớp câu hỏi · Danh sách ul/ol · Bảng table).",
        )
        if sn_list:
            show_table(
                ai_snippet_opps_table(ai_res),
                "g-ai-snippet-opps",
                column_config={
                    "Truy vấn câu hỏi / so sánh": st.column_config.TextColumn(width="medium"),
                    "Hiện trạng HTML trang đích": st.column_config.TextColumn(width="medium"),
                    "Việc cần sửa trên bài để chiếm đoạn trích": st.column_config.TextColumn(width="large"),
                },
            )
        else:
            st.caption("Chưa có truy vấn câu hỏi / so sánh nào ở Top 1–10 đủ lượt hiển thị trong kỳ này.")

        tieu_de(
            f"Toàn bộ truy vấn câu hỏi / hội thoại tiềm năng cho AI Search ({len(ai_res['truy_van_hoi_thoai'])})",
            sub=True,
            tom_tat="Tất cả các truy vấn dạng câu hỏi hoặc cụm dài từ Search Console (kể cả ngoài Top 10) dễ kích hoạt câu trả lời AI tổng hợp.",
        )
        if ai_res["truy_van_hoi_thoai"]:
            df_conv = pd.DataFrame([{
                "Truy vấn câu hỏi / hội thoại (GSC)": r["tu_khoa"],
                "URL đang xếp hạng": r["trang"] or "–",
                "Trích dẫn AI (GA4)": "🟢 Đã có khách từ AI" if r["da_co_ai"] else "⚪ Chưa có nhấp AI",
                "Điểm HTML (/4)": r.get("diem_cau_truc"),
                "Lượt nhấp (GSC)": r["clicks"],
                "Lượt hiển thị (GSC)": r["impressions"],
                "CTR %": round(r["ctr"] * 100, 1),
                "Vị trí TB": round(r["position"], 1) if r.get("position") else None,
                "Gợi ý cấu trúc bài": r.get("goi_y_toi_uu") or "",
            } for r in ai_res["truy_van_hoi_thoai"]])
            show_table(
                df_conv,
                "g-ai-conv-queries",
                column_config={
                    "Truy vấn câu hỏi / hội thoại (GSC)": st.column_config.TextColumn(width="medium"),
                    "Gợi ý cấu trúc bài": st.column_config.TextColumn(width="large"),
                },
            )
        else:
            st.caption("Chưa có truy vấn dạng câu hỏi dài nào trong kỳ đang chọn.")

        known_u_for_cit = [r["path"] for r in (_c_run_gsc["pages"].values() if _c_run_gsc else []) if r.get("path")]
        render_so_trich_dan_ai_fragment(known_u_for_cit)

    xl_name, xl_bytes = google_excel(str(cur[0]), str(cur[1]), cmp, _sync_sig, irun["id"] if irun else None,
                                     prev_a=str(prev[0]) if prev else "", prev_b=str(prev[1]) if prev else "")
    g_dl1, g_dl2 = st.columns([2.4, 2.2])
    g_dl1.download_button("Tải báo cáo Excel của kỳ này (chọn Tháng trước = báo cáo tháng)", xl_bytes, file_name=xl_name,
                          mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    with g_dl2:
        _xbc_sec = "suy_giam" if gsc_idx == 10 else ("ai_tao_sinh" if gsc_idx == 11 else ("geo" if gsc_idx == 8 else "gsc_ga4"))
        thanh_xuat_nhanh_trang(_xbc_sec, "gsc-xbc", cur_range=cur, prev_range=prev)
    if site == "live":
        nguon_dong_cuoi("gsc")
