"""Giao diện mục Báo cáo (Ngày / Tuần / Tháng & Trình ghép Báo cáo đa trang)."""
from ui import bind_ctx, fragment_du_an

def render_bao_cao(ctx):
    bind_ctx(globals(), ctx)
    from datetime import date
    from seo import bao_cao as bc

    tieu_de("Báo cáo", "Ảnh chụp cố định theo **ngày / tuần / tháng** – xem lại sau nhiều tháng vẫn đúng số lúc đó.\n\n"
                       "- **Ngày**: sau lần quét mỗi sáng – vấn đề mới / đã hết so với hôm trước, thay đổi nghiêm trọng, "
                       "URL mới, lịch tự động có lỗi không. Giữ **90 ngày**.\n"
                       "- **Tuần** (thứ Hai → Chủ nhật, tạo ở lần chạy đầu tuần) và **Tháng** (tạo từ ngày 3): Search "
                       "Console + GA4 so kỳ trước (tách VI / EN), trang tăng / giảm, bộ từ khoá, nhóm URL, vấn đề website "
                       "trong kỳ, index, tốc độ và **Việc nên làm**. Giữ **mãi mãi**.\n\n"
                       "**Số liệu Google**: Google trả số cho 1–2 ngày gần nhất nhưng còn thiếu, nên báo cáo **chỉ tính "
                       "những ngày đã đủ số liệu** và so với **đúng những ngày đó** của kỳ trước (vd. sáng thứ Hai: T2–T6 "
                       "tuần này so T2–T6 tuần trước) – không báo giảm giả vì thiếu ngày. Kỳ chưa đủ ngày ghi **Đang cập "
                       "nhật** và được tính lại mỗi sáng (ghi đè), đủ ngày thì chuyển **Đã chốt** và không đổi nữa: "
                       "tuần đủ từ sáng thứ Tư, tháng đủ ngay sáng ngày 3.\n\n"
                       "**Báo cáo ngày**: GA4 của **hôm qua** + Search Console của ngày gần nhất **đã đủ số liệu** "
                       "(thường 3 ngày trước) – mỗi số ghi rõ ngày, so cùng thứ tuần trước."
                       + ("\n\nTrang EN đang tạm gác: vẫn có số liệu riêng nhưng không đưa vào Việc nên làm (bật/tắt trong *Cài đặt › Dự án & Website*)." if TAM_GAC_EN else ""),
            tom_tat="Chọn một dòng trong danh sách để xem báo cáo · tuần chốt sáng thứ Tư, tháng chốt ngày 3")
    LOAI_MAU = {"ngay": "gray", "tuan": "blue", "thang": "violet"}
    THU = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]

    def ky_nhan(r):
        a, b = date.fromisoformat(r["ky_tu"]), date.fromisoformat(r["ky_den"])
        if r["loai"] == "ngay":
            return f"{a:%d/%m/%Y} ({THU[a.weekday()]})"
        if r["loai"] == "tuan":
            return f"Tuần {a:%d/%m} – {b:%d/%m/%Y}"
        return f"Tháng {a:%m/%Y}"

    with st.container(key="loc-bc"):
        f1, f2, f3 = st.columns([3.4, 1.3, 1.7], vertical_alignment="bottom")
        loai = f1.pills("Loại báo cáo", list(bc.LOAI_TEN), selection_mode="multi", default=list(bc.LOAI_TEN),
                        format_func=bc.LOAI_TEN.get, key="bc-loai") or list(bc.LOAI_TEN)
        if f2.button("Cập nhật báo cáo", width="stretch",
                     help="Tạo báo cáo hôm nay (nếu đã quét), tạo bù các ngày tắt máy (nếu bật) và tính lại các báo cáo "
                          "ngày / tuần / tháng còn đang cập nhật từ số liệu đã lưu trên máy"):
            with st.spinner("Đang cập nhật báo cáo…"):
                done = bc.cap_nhat(log=None, cfg=cfg)
            st.toast("Đã cập nhật: " + (", ".join(done) if done else "không có gì mới"))
        if f3.button("Đồng bộ Google & Cập nhật", type="primary", width="stretch",
                     disabled=not gsettings().get("email"),
                     help="Chạy ngầm lấy dữ liệu mới nhất từ Google (GSC + GA4) rồi tự cập nhật các báo cáo Đang cập nhật "
                          "(bạn có thể chuyển sang trang khác làm việc trong lúc chờ)."):
            chay_tac_vu_nen("google_sync", "Đồng bộ Google & Cập nhật Báo cáo", {"force_full": False})
        _cur_taobu_bc = bc.cho_phep_tao_bu_ngay(cfg)
        _bc_proj_ma = (du_an.dang_chon() or {}).get("ma") or "root"
        _new_taobu_bc = st.toggle(
            "Tự động tạo bù Báo cáo Ngày cho những ngày tắt máy (tổng hợp đủ số liệu GA4 & Search Console của ngày đó)",
            value=_cur_taobu_bc,
            key=f"bc-taobu-ngay-{_bc_proj_ma}-{st.session_state.get('cd-ver', 0)}",
            help="Khi BẬT: nếu có ngày tắt máy không quét website (vd. Chủ nhật), lần mở máy tiếp theo công cụ tự động tạo bù Báo cáo Ngày cho ngày đó với đầy đủ số liệu GA4 & Search Console từ Google và giữ trạng thái website từ bản quét gần nhất trước đó. Khi TẮT: chỉ hiển thị báo cáo của những ngày có mở máy chạy quét.",
        )
        if bool(_new_taobu_bc) != bool(_cur_taobu_bc):
            from seo import cai_dat as _cd_bc
            _cd_bc.luu({("lich_tu_dong", "tao_bu_bao_cao_ngay"): bool(_new_taobu_bc)}, ly_do="lich-luu-tru")
            st.cache_data.clear()
            cfg_moi = load_config()
            done_bu = bc.cap_nhat(log=None, cfg=cfg_moi)
            st.session_state["cd-ver"] = int(st.session_state.get("cd-ver", 0) or 0) + 1
            st.toast(
                ("Đã BẬT tự động tạo bù Báo cáo Ngày: " + (", ".join(done_bu) if done_bu else "đã kiểm tra đủ các ngày"))
                if _new_taobu_bc else
                "Đã TẮT tự động tạo bù Báo cáo Ngày (chỉ hiện ngày có bản quét)"
            )
            st.rerun()

    # ---------- Ghép báo cáo nhiều trang (HTML · PDF · Excel · Gửi Email)
    _gio_bc = st.session_state.get("gio_ghep_bc")
    if not isinstance(_gio_bc, list):
        _gio_bc = list(pref("gio_ghep_bc", xbc.MAC_DINH_GHEP) or xbc.MAC_DINH_GHEP)
        st.session_state["gio_ghep_bc"] = _gio_bc
    _mo_ghep = bool(st.session_state.pop("bc-mo-ghep", False))
    with st.expander(f"Ghép báo cáo nhiều trang ({len(_gio_bc)} phần)", expanded=_mo_ghep):
        huong_dan(
            "**Ghép kết quả của nhiều trang thành 1 bản báo cáo hoàn chỉnh duy nhất**:\n"
            "- **File HTML độc lập**: Mở trực tiếp trên mọi trình duyệt máy tính / điện thoại không cần cài phần mềm, có sẵn bảng biểu và nút In PDF.\n"
            "- **File PDF chuẩn A4**: Tạo tự động từ bố cục báo cáo, sẵn sàng đính kèm gửi khách hàng / cấp trên.\n"
            "- **File Excel đa sheet**: Mỗi phần được chọn sẽ nằm ở một sheet riêng biệt trong cùng 1 file `.xlsx`.\n"
            "- **Gửi thẳng qua Email**: Gửi ngay bản báo cáo tổng hợp này (kèm file HTML & PDF) tới danh sách người nhận đã cài trong `Cài đặt › Thông báo Email / Telegram`."
        )
        g_all_keys = list(xbc.CAC_PHAN_GHEP.keys())
        g_sel_default = [k for k in _gio_bc if k in g_all_keys] or list(xbc.MAC_DINH_GHEP)
        g_chon = st.multiselect(
            "Các trang / hạng mục muốn đưa vào Báo cáo tổng hợp (theo đúng thứ tự chọn)",
            g_all_keys,
            default=g_sel_default,
            format_func=lambda k: xbc.CAC_PHAN_GHEP.get(k, k),
            key="bc-ghep-sections",
        )
        if g_chon != _gio_bc:
            st.session_state["gio_ghep_bc"] = g_chon
            set_pref("gio_ghep_bc", g_chon)
        gc1, gc2, gc3 = st.columns([1.6, 1.8, 2.2])
        g_first, g_last = data_bounds()
        g_preset = gc1.selectbox("Kỳ số liệu Google / URL / Từ khoá", PRESETS, index=1 if "28 ngày gần nhất" in PRESETS else 0, key="bc-ghep-ky")
        if g_last:
            if g_preset == "Tuỳ chỉnh":
                g_rng = gc1.date_input("Khoảng ngày", value=(max(g_first, g_last - timedelta(days=27)), g_last),
                                       min_value=g_first, max_value=g_last, format="DD/MM/YYYY", key="bc-ghep-rng")
                g_cur = (min(g_rng[0], g_rng[1]), max(g_rng[0], g_rng[1])) if isinstance(g_rng, (tuple, list)) and len(g_rng) >= 2 else (g_last - timedelta(days=27), g_last)
            else:
                g_cur = preset_range(g_preset, g_last, g_first)
            g_prev = compare_range(g_cur, SO_SANH[0], g_first)
        else:
            g_cur = (date.today() - timedelta(days=27), date.today())
            g_prev = None
        g_title = gc2.text_input("Tiêu đề báo cáo (tuỳ chọn)", placeholder="Báo cáo Tổng hợp SEO & Tăng trưởng", key="bc-ghep-title")
        g_note = gc3.text_input("Ghi chú tóm tắt đầu báo cáo (tuỳ chọn)",
                                placeholder="Điểm nhấn trong kỳ, đề xuất ưu tiên...", key="bc-ghep-note")
        gb1, gb2 = st.columns([2, 2.2])
        if gb1.button(f"Tạo báo cáo ghép ({len(g_chon)} phần)", type="primary",
                      disabled=not g_chon, width="stretch", key="bc-ghep-build-btn"):
            with st.spinner("Đang tổng hợp dữ liệu từ các trang và kết xuất HTML, PDF, Excel…"):
                built = xbc.tao_bao_cao_ghep(
                    g_chon, cur_range=g_cur, prev_range=g_prev, cfg=cfg, site=site,
                    tieu_de_rieng=g_title, ghi_chu_mo_dau=g_note
                )
                pdf_bytes, pdf_err = xbc.html_sang_pdf(built["html"], cfg=cfg)
                slug_g = f"bao-cao-tong-hop-{site}-{datetime.now():%Y%m%d-%H%M}"
                st.session_state["bc-ghep-result"] = {
                    "html_str": built["html"],
                    "html_bytes": built["html"].encode("utf-8"),
                    "pdf_bytes": pdf_bytes,
                    "pdf_err": pdf_err,
                    "excel_bytes": built["excel_bytes"],
                    "slug": slug_g,
                    "tieu_de": built["tieu_de"],
                    "ky_nhan": built["ky_nhan"],
                }
            st.toast("Đã tạo xong Báo cáo ghép đa trang")
        g_res = st.session_state.get("bc-ghep-result")
        if g_res:
            dl1, dl2, dl3, dl4 = st.columns([1.3, 1.3, 1.3, 1.7])
            dl1.download_button("Tải HTML", g_res["html_bytes"],
                                file_name=f"{g_res['slug']}.html", mime="text/html",
                                width="stretch", key="bc-ghep-dl-html")
            if g_res.get("pdf_bytes"):
                dl2.download_button("Tải PDF", g_res["pdf_bytes"],
                                    file_name=f"{g_res['slug']}.pdf", mime="application/pdf",
                                    width="stretch", key="bc-ghep-dl-pdf")
            else:
                dl2.caption(g_res.get("pdf_err") or "Mở file HTML rồi bấm In PDF")
            dl3.download_button("Tải Excel", g_res["excel_bytes"],
                                file_name=f"{g_res['slug']}.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                width="stretch", key="bc-ghep-dl-xlsx")
            if dl4.button("Gửi qua Email", width="stretch", key="bc-ghep-send-mail"):
                atts = [(f"{g_res['slug']}.html", g_res["html_bytes"], "text/html")]
                if g_res.get("pdf_bytes"):
                    atts.append((f"{g_res['slug']}.pdf", g_res["pdf_bytes"], "application/pdf"))
                ok_m, msg_m = tb.gui_email(
                    subject=f"[Báo cáo SEO] {g_res['tieu_de']} ({g_res['ky_nhan']})",
                    html_body=g_res["html_str"],
                    cfg=cfg,
                    attachments=atts,
                )
                if ok_m:
                    st.success(msg_m)
                else:
                    st.error(msg_m)
    ds = bc.danh_sach(loai)
    if not ds:
        st.info("Chưa có báo cáo nào – bấm **Cập nhật báo cáo**, hoặc chờ lần chạy tự động sáng mai.")
        st.stop()
    bdf = pd.DataFrame([{"Loại": bc.LOAI_TEN[r["loai"]], "Kỳ": ky_nhan(r),
                         "Trạng thái": "Đang cập nhật" if r["trang_thai"] == "tam_tinh" else "Đã chốt",
                         "Nguồn dữ liệu": r.get("nguon_ngan") or "", "Tóm tắt": r["tom_tat"]} for r in ds])
    ev = st.dataframe(bdf, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                      key="bc-tbl", height=min(40 + 35 * len(bdf), 290),
                      column_config={"Loại": st.column_config.TextColumn(width="small"),
                                     "Tóm tắt": st.column_config.TextColumn(width="large")})
    st.caption("Cột Nguồn dữ liệu: Quét = quét website · GSC = Search Console · Tốc độ = PageSpeed · Index = Google  \n"
               "🟢 Đủ · 🟡 Đang cập nhật · 🔴 Cũ · ⚪ Chưa có")
    rows_sel = list(getattr(getattr(ev, "selection", None), "rows", None) or [])
    if rows_sel and rows_sel[0] < len(ds):
        st.session_state["bc-id"] = ds[rows_sel[0]]["id"]
    cur_id = st.session_state.get("bc-id")
    meta = next((r for r in ds if r["id"] == cur_id), ds[0])
    rep = bc.lay(meta["id"])
    d = rep["du_lieu"]

    # ---------- đầu báo cáo
    with st.container(border=True, key="card-bc-head"):
        b1, b2 = st.columns([4.2, 2.4], vertical_alignment="center")
        with b1:
            nhan_ = f":{LOAI_MAU[rep['loai']]}-badge[{bc.LOAI_TEN[rep['loai']]}]"
            nhan_ += (" :orange-badge[Đang cập nhật]" if rep["trang_thai"] == "tam_tinh" else " :green-badge[Đã chốt]")
            if rep["loai"] == "ngay" and d.get("tao_bu"):
                nhan_ += " :blue-badge[Tạo bù ngày tắt máy]"
            st.markdown(nhan_)
            ten = {"ngay": "Báo cáo ngày", "tuan": "Tổng kết", "thang": "Tổng kết"}[rep["loai"]]
            st.markdown(f"### {ten} {ky_nhan(meta).lower() if rep['loai'] != 'ngay' else ky_nhan(meta)}")
            if rep["loai"] != "ngay":
                kt = [date.fromisoformat(x) for x in (d.get("so_voi") or d["ky_truoc"])]
                nd = [date.fromisoformat(x) for x in d["ngay_du"]] if d.get("ngay_du") else None
                st.caption((f"Số liệu Google: {nd[0]:%d/%m} – {nd[1]:%d/%m} ({d['so_ngay_du']}/{d['so_ngay']} ngày) · "
                            if nd else "") + f"so với {kt[0]:%d/%m} – {kt[1]:%d/%m/%Y}"
                           + f" · cập nhật {fmt_time(rep['cap_nhat'])}")
            else:
                st.caption(f"Tạo lúc {fmt_time(rep['cap_nhat'])}")
        with b2:
            rep_html_str = xbc.bao_cao_ky_sang_html(rep, cfg=cfg)
            rep_xl_bytes = xbc.bao_cao_ky_sang_excel(rep)
            rep_slug = f"bao-cao-{rep['loai']}-{rep['ky_tu']}"
            x1, x2 = st.columns(2)
            x1.download_button("Xuất HTML", rep_html_str.encode("utf-8"),
                               file_name=f"{rep_slug}.html", mime="text/html",
                               width="stretch", key=f"bc-html-dl-{rep['id']}")
            x2.download_button("Xuất Excel", rep_xl_bytes,
                               file_name=f"{rep_slug}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               width="stretch", key=f"bc-xl-dl-{rep['id']}")
            x3, x4 = st.columns(2)
            pdf_cache_k = f"bc-pdf-cache-{rep['id']}"
            if x3.button("Tạo PDF", width="stretch", key=f"bc-pdf-btn-{rep['id']}"):
                with st.spinner("Đang tạo PDF…"):
                    p_bytes, p_err = xbc.html_sang_pdf(rep_html_str, cfg=cfg)
                    st.session_state[pdf_cache_k] = (p_bytes, p_err)
            if st.session_state.get(pdf_cache_k):
                p_b, p_e = st.session_state[pdf_cache_k]
                if p_b:
                    x3.download_button("Tải PDF", p_b, file_name=f"{rep_slug}.pdf",
                                       mime="application/pdf", width="stretch", key=f"bc-pdf-dl-{rep['id']}")
                else:
                    st.caption(p_e or "Mở file HTML rồi bấm In PDF")
            if x4.button("Gửi Email", width="stretch", key=f"bc-mail-btn-{rep['id']}"):
                ok_e, msg_e = tb.gui_email(
                    subject=f"[Báo cáo SEO] {ten} {ky_nhan(meta)} – {ACTIVE_HOST}",
                    html_body=rep_html_str,
                    cfg=cfg,
                    attachments=[(f"{rep_slug}.html", rep_html_str.encode("utf-8"), "text/html")],
                )
                if ok_e:
                    st.toast(msg_e)
                else:
                    st.error(msg_e)

    nguon = {x["ma"]: x for x in d.get("nguon") or []}
    if nguon:
        if rep["loai"] != "ngay" and rep["trang_thai"] == "tam_tinh":
            st.caption("Số liệu Google chỉ tính những ngày đã đủ, ▲▼ so với đúng những ngày đó của kỳ trước.  \n"
                       "Báo cáo tự cập nhật mỗi sáng tới khi đủ" + (" (sáng thứ Tư)." if rep["loai"] == "tuan" else "."))
        with st.expander("Nguồn dữ liệu của báo cáo · " + " ".join(
                f"{bc.TRANG_THAI_NGUON[x['trang_thai']].split()[0]} {x['nguon'].split(' (')[0]}" for x in nguon.values())):
            show_table(pd.DataFrame([{"Nguồn": x["nguon"], "Dữ liệu ngày": x["ngay"] or "–",
                                      "Trạng thái": bc.TRANG_THAI_NGUON[x["trang_thai"]], "Ghi chú": x["ghi_chu"]}
                                     for x in nguon.values()]), f"bc-nguon-{rep['id']}", hint=False,
                       column_config={"Ghi chú": st.column_config.TextColumn(width="large")})

    def nguon_dong(ma):
        """Dòng nhỏ dưới tiêu đề mỗi phần: nguồn · dữ liệu ngày nào · trạng thái."""
        x = nguon.get(ma)
        if x:
            st.caption(f"Nguồn: **{x['nguon']}** · {x['ngay'] or 'chưa có'} · {bc.TRANG_THAI_NGUON[x['trang_thai']]}")

    def so(x, nd=0):
        return "–" if x is None else (f"{x:,.{nd}f}".replace(",", "."))

    def ds_url(urls, n=8):
        return ", ".join(urls[:n]) + (f" … (+{len(urls) - n})" if len(urls) > n else "")

    @st.dialog("Xem nhanh vấn đề trong báo cáo", width="large")
    def bc_issues_dialog(q_info, lv, ky_txt=""):
        run_id = q_info.get("run_id")
        run_obj = store.get_run(run_id) if run_id else None
        st.markdown(f"### {MUC_DO_TEN[lv]} ({q_info['dem'].get(lv, 0)}) · {ky_txt}")
        st.caption(f"Bản quét: {ngay_than_thien(q_info.get('run_luc'))} (#{run_id})")
        goto_kw = {"vd-lv": [lv]}
        if run_id:
            goto_kw["vd-run"] = run_id
        if st.button(f"Mở trang báo cáo chi tiết (Website › Vấn đề – {MUC_DO_TEN[lv]}) →",
                     type="primary", width="stretch", key=f"bc-dlg-goto-{run_id}-{lv}"):
            st.session_state["_goto_pending"] = ("🧩 Vấn đề", goto_kw)
            st.rerun()
        if run_obj:
            iss_all = [i for i in vd.loc(run_obj["issues"]) if i["muc_do"] == lv]
            if not iss_all:
                st.success(f"Không có vấn đề nào ở mức {MUC_DO_TEN[lv]} trong bản quét #{run_id}.")
            else:
                tys = [t for t in vd.tong_hop(iss_all) if t["so_url"]]
                st.markdown(f"**Tóm tắt theo loại ({len(tys)} loại · {len(iss_all)} mục):**")
                show_table(pd.DataFrame([{
                    "Nhóm": f"{vd.NHOM_ICON.get(t['nhom'], '')} {t['nhom']}",
                    "Vấn đề": t["ten"],
                    "Số URL": t["so_url"],
                    "URL tiêu biểu": ds_url(sorted({i["url"] for i in t["items"]}), 4),
                    "Cách sửa": t.get("cach_sua") or "",
                } for t in tys]), f"bc-dlg-tys-{run_id}-{lv}", hint=False)
                with st.expander(f"Xem danh sách chi tiết từng URL ({len(iss_all)} dòng)", expanded=len(iss_all) <= 15):
                    show_table(issues_table(iss_all), f"bc-dlg-iss-{run_id}-{lv}", hint=False)
        else:
            moi_lv = [t for t in (q_info.get("moi") or []) if t.get("muc_do") == lv]
            if moi_lv:
                st.markdown("**Vấn đề mới ghi nhận trong báo cáo:**")
                for t in moi_lv:
                    st.markdown(f"- {MUC_ICON[lv]} **{md_escape(t['ten'])}** – {md_escape(ds_url(t['urls']))}")
            else:
                st.info("Bản quét gốc đã được dọn theo quy tắc lưu trữ; bấm nút trên để mở trang Vấn đề.")

    def render_bc_quet_metrics(q_info, rep_id, ky_txt, sub_note=""):
        k = st.columns(4)
        with k[0].container(border=True, key=f"card-bc-url-{rep_id}"):
            st.metric("URL đã quét", q_info["so_url"])
        for col, lv in zip(k[1:4], ("loi", "canh_bao", "thong_tin")):
            with col.container(border=True, key=f"card-bc-lv-{rep_id}-{lv}"):
                st.metric(MUC_DO_TEN[lv], q_info["dem"][lv],
                          delta=doi(q_info["dem"][lv], (q_info.get("dem_truoc") or {}).get(lv)) or None,
                          delta_color="inverse",
                          help="Bấm vào thẻ này để mở popup xem nhanh các vấn đề và chuyển tới trang báo cáo chi tiết.")
                if st.button(f"Xem nhanh {MUC_DO_TEN[lv]}", key=f"bclvbtn-{rep_id}-{lv}"):
                    bc_issues_dialog(q_info, lv, ky_txt)
        note_prefix = (f"{sub_note} · " if sub_note else "")
        st.caption(note_prefix + "Bấm vào thẻ **🔴 Lỗi**, **🟡 Cảnh báo** hoặc **🔵 Ghi nhận** ở trên để mở popup xem nhanh vấn đề & chuyển tới trang chi tiết.")

    if rep["loai"] == "ngay":
        q = d.get("quet")
        if not d.get("co_thay_doi") and not d.get("tao_bu"):
            st.success("Không có thay đổi so với hôm trước." if q and q.get("run_truoc") else
                       "Lần quét đầu tiên – chưa có hôm trước để so.")
        if q:
            if d.get("tao_bu"):
                q_sub_note = f"Dùng trạng thái bản quét gần nhất trước đó: {ngay_than_thien(q['run_luc'])} (#{q['run_id']})"
            elif q.get("run_truoc"):
                q_sub_note = f"Bản quét {ngay_than_thien(q['run_luc'])} (#{q['run_id']}) so với {ngay_than_thien(q['run_truoc_luc'])} (#{q['run_truoc']})"
            else:
                q_sub_note = f"Bản quét {ngay_than_thien(q['run_luc'])} (#{q['run_id']})"
            render_bc_quet_metrics(q, rep["id"], ky_nhan(meta), sub_note=q_sub_note)
            if q["moi"]:
                n_u_moi = sum(len(t["urls"]) for t in q["moi"])
                st.markdown(f"**Vấn đề mới ({len(q['moi'])} loại · {n_u_moi} lượt URL)**")
                show_table(
                    pd.DataFrame([{
                        "Mức độ": MUC_DO_TEN.get(t["muc_do"], t["muc_do"]),
                        "Nhóm": t.get("nhom") or "",
                        "Vấn đề mới": t["ten"],
                        "Số URL": len(t["urls"]),
                        "URL bị ảnh hưởng": ", ".join(t["urls"]),
                    } for t in q["moi"]]),
                    f"bc-moi-{rep['id']}",
                    hint=False,
                    column_config={
                        "Mức độ": st.column_config.TextColumn(width="small"),
                        "Nhóm": st.column_config.TextColumn(width="small"),
                        "Vấn đề mới": st.column_config.TextColumn(width="medium"),
                        "Số URL": st.column_config.NumberColumn(format="%d", width="small"),
                        "URL bị ảnh hưởng": st.column_config.TextColumn(width="large"),
                    },
                )
            if q["het"]:
                n_u_het = sum(len(t["urls"]) for t in q["het"])
                st.markdown(f"**Vấn đề đã hết ({len(q['het'])} loại · {n_u_het} lượt URL)**")
                show_table(
                    pd.DataFrame([{
                        "Trạng thái": "✅ Đã hết",
                        "Nhóm": t.get("nhom") or "",
                        "Vấn đề đã xử lý": t["ten"],
                        "Số URL": len(t["urls"]),
                        "URL đã hết lỗi": ", ".join(t["urls"]),
                    } for t in q["het"]]),
                    f"bc-het-{rep['id']}",
                    hint=False,
                    column_config={
                        "Trạng thái": st.column_config.TextColumn(width="small"),
                        "Nhóm": st.column_config.TextColumn(width="small"),
                        "Vấn đề đã xử lý": st.column_config.TextColumn(width="medium"),
                        "Số URL": st.column_config.NumberColumn(format="%d", width="small"),
                        "URL đã hết lỗi": st.column_config.TextColumn(width="large"),
                    },
                )
        if d.get("nghiem_trong"):
            st.markdown("**Thay đổi nghiêm trọng trên trang**")
            show_table(pd.DataFrame([{"URL": c["url"], "Thay đổi": c["loai"], "Trước": c["truoc"], "Sau": c["sau"]}
                                     for c in d["nghiem_trong"]]), f"bc-ng-{rep['id']}", hint=False)
        um = d.get("url_moi") or {}
        if um.get("moi") or um.get("vua_index"):
            st.markdown("**URL mới trong sitemap**")
            if um.get("moi"):
                st.markdown("- Mới: " + md_escape(ds_url(um["moi"])))
            if um.get("vua_index"):
                st.markdown("- ✅ Vừa được Google index: " + md_escape(ds_url(um["vua_index"])))
        if um.get("qua_han"):
            st.warning("Quá 14 ngày chưa index: " + ds_url(um["qua_han"]))
        for e in d.get("loi_chay") or []:
            st.error(f"Lịch tự động lỗi – {e['ten']}: {e['loi']}")
        g = d.get("google") or {}
        if g.get("ga4") or g.get("ngay"):
            st.markdown("#### Số liệu Google")
            def _delta_pill(cur_v, prev_v):
                if cur_v is None or prev_v is None:
                    return ""
                diff = round(cur_v - prev_v)
                if diff > 0:
                    return f'<span class="hdr-gg-delta is-up">▲ +{diff}</span>'
                if diff < 0:
                    return f'<span class="hdr-gg-delta is-down">▼ {diff}</span>'
                return '<span class="hdr-gg-delta is-flat">= 0</span>'

            gg_cols = st.columns(2 if (g.get("ga4") and g.get("ngay")) else 1)
            gg_idx = 0
            if g.get("ga4"):
                hq = date.fromisoformat(g["ga4_ngay"])
                x = g["ga4"]
                x0 = g.get("ga4_tuan_truoc") or {}
                st_ga_row = nguon.get("ga4")
                st_ga_badge = bc.TRANG_THAI_NGUON[st_ga_row["trang_thai"]] if st_ga_row else ""
                p_cur = int(round(x.get("phien") or 0))
                p_org = int(round(x.get("phien_google") or 0))
                p_prev = int(round(x0["phien"])) if x0.get("phien") is not None else None
                sk_cur = int(round(x.get("su_kien") or 0))
                sk_prev = int(round(x0["su_kien"])) if x0.get("su_kien") is not None else None
                with gg_cols[gg_idx].container(border=True, key=f"card-bc-gg-ga4-{rep['id']}"):
                    st.html(
                        f'<div class="hdr-gg-card">'
                        f'  <div class="hdr-gg-head">'
                        f'    <div>'
                        f'      <div class="hdr-gg-title">GA4 · {THU[hq.weekday()]} {hq:%d/%m}</div>'
                        f'      <div class="hdr-gg-sub">Ngày liền trước kỳ báo cáo</div>'
                        f'    </div>'
                        + (f'<span class="hdr-gg-status">{html_escape(st_ga_badge)}</span>' if st_ga_badge else '')
                        + f'  </div>'
                        f'  <div class="hdr-gg-grid">'
                        f'    <div class="hdr-gg-stat">'
                        f'      <div class="hdr-gg-lbl">Phiên truy cập</div>'
                        f'      <div class="hdr-gg-val-row"><span class="hdr-gg-val">{so(p_cur)}</span>{_delta_pill(p_cur, p_prev)}</div>'
                        f'      <div class="hdr-gg-note"><b>{so(p_org)}</b> phiên từ Google'
                        + (f' · cùng thứ tuần trước: <b>{so(p_prev)}</b>' if p_prev is not None else '')
                        + f'</div>'
                        f'    </div>'
                        f'    <div class="hdr-gg-stat">'
                        f'      <div class="hdr-gg-lbl">Sự kiện chính (GA4)</div>'
                        f'      <div class="hdr-gg-val-row"><span class="hdr-gg-val">{so(sk_cur)}</span>{_delta_pill(sk_cur, sk_prev)}</div>'
                        f'      <div class="hdr-gg-note">'
                        + (f'Cùng thứ tuần trước: <b>{so(sk_prev)}</b> sự kiện' if sk_prev is not None else 'Chưa có số cùng thứ tuần trước')
                        + f'</div>'
                        f'    </div>'
                        f'  </div>'
                        f'</div>'
                    )
                gg_idx += 1

            if g.get("ngay"):
                gd = date.fromisoformat(g["ngay"])
                st_gsc_row = nguon.get("gsc")
                st_gsc_badge = bc.TRANG_THAI_NGUON[st_gsc_row["trang_thai"]] if st_gsc_row else ""
                c_cur = int(g.get("clicks") or 0)
                c_prev = int(g["clicks_tuan_truoc"]) if g.get("clicks_tuan_truoc") is not None else None
                i_cur = int(g.get("impressions") or 0)
                i_prev = int(g["impressions_tuan_truoc"]) if g.get("impressions_tuan_truoc") is not None else None
                gsc_sub_lbl = (
                    "Ngày liền trước kỳ báo cáo (đã chốt đủ)"
                    if g.get("du_ngay_truoc") and str(gd) == g.get("ngay_muc_tieu")
                    else "Ngày gần nhất đã đủ số liệu"
                )
                with gg_cols[gg_idx].container(border=True, key=f"card-bc-gg-gsc-{rep['id']}"):
                    st.html(
                        f'<div class="hdr-gg-card">'
                        f'  <div class="hdr-gg-head">'
                        f'    <div>'
                        f'      <div class="hdr-gg-title">Search Console · {THU[gd.weekday()]} {gd:%d/%m}</div>'
                        f'      <div class="hdr-gg-sub">{html_escape(gsc_sub_lbl)}</div>'
                        f'    </div>'
                        + (f'<span class="hdr-gg-status">{html_escape(st_gsc_badge)}</span>' if st_gsc_badge else '')
                        + f'  </div>'
                        f'  <div class="hdr-gg-grid">'
                        f'    <div class="hdr-gg-stat">'
                        f'      <div class="hdr-gg-lbl">Lượt nhấp (GSC)</div>'
                        f'      <div class="hdr-gg-val-row"><span class="hdr-gg-val">{so(c_cur)}</span>{_delta_pill(c_cur, c_prev)}</div>'
                        f'      <div class="hdr-gg-note">'
                        + (f'Cùng thứ tuần trước: <b>{so(c_prev)}</b> nhấp' if c_prev is not None else 'Chưa có số cùng thứ tuần trước')
                        + f'</div>'
                        f'    </div>'
                        f'    <div class="hdr-gg-stat">'
                        f'      <div class="hdr-gg-lbl">Lượt hiển thị (GSC)</div>'
                        f'      <div class="hdr-gg-val-row"><span class="hdr-gg-val">{so(i_cur)}</span>{_delta_pill(i_cur, i_prev)}</div>'
                        f'      <div class="hdr-gg-note">'
                        + (f'Cùng thứ tuần trước: <b>{so(i_prev)}</b> hiển thị' if i_prev is not None else 'Chưa có số cùng thứ tuần trước')
                        + f'</div>'
                        f'    </div>'
                        f'  </div>'
                        f'</div>'
                    )
    else:
        # ---------- Tóm tắt & Nhận xét điều hành (Gemini AI – 1 lượt gọi / báo cáo, lưu vào seo.db)
        from seo import gemini_bao_cao as gbc
        from seo import search_intent as _si_bc
        nx_ai = d.get("nhan_xet_ai")
        has_gm_key = bool(_si_bc.lay_gemini_key())
        with st.container(border=True, key=f"card-bc-ai-{rep['id']}"):
            h_l, h_r1, h_r2 = st.columns([3.2, 1.4, 0.9], vertical_alignment="center")
            h_l.markdown("#### Tóm tắt & Nhận xét điều hành (Gemini AI)")
            btn_lbl = "Tạo lại nhận xét AI" if nx_ai else "Tạo nhận xét AI"
            if h_r1.button(
                btn_lbl,
                type="secondary" if nx_ai else "primary",
                disabled=not has_gm_key,
                width="stretch",
                key=f"bc-ai-gen-{rep['id']}",
                help="Dùng 1 lượt gọi Gemini AI Free Tier để tổng hợp số liệu kỳ này thành nhận xét điều hành và lưu sẵn vào báo cáo (kể cả khi xuất HTML/PDF).",
            ):
                with st.spinner("Đang tổng hợp nhận xét điều hành bằng Gemini AI…"):
                    res_ai = gbc.tao_nhan_xet_bao_cao(rep, cfg=cfg, luu_db=True)
                if res_ai["ok"]:
                    st.toast(f"Đã tạo nhận xét điều hành ({res_ai['model']}).")
                    st.rerun()
                else:
                    st.error(res_ai["loi"])
            if nx_ai and h_r2.button("Xoá", width="stretch", key=f"bc-ai-del-{rep['id']}",
                                     help="Gỡ nhận xét AI khỏi báo cáo này"):
                bc.cap_nhat_nhan_xet_ai(rep["id"], None)
                st.toast("Đã gỡ nhận xét AI khỏi báo cáo.")
                st.rerun()

            if nx_ai:
                if nx_ai.get("ket_luan"):
                    st.markdown(f"**Kết luận:** {md_escape(nx_ai['ket_luan'])}")
                c_ds, c_rr = st.columns(2)
                with c_ds:
                    st.markdown("**Điểm sáng**")
                    if nx_ai.get("diem_sang"):
                        for it_ds in nx_ai["diem_sang"]:
                            st.markdown(f"- {md_escape(it_ds)}")
                    else:
                        st.caption("Không có mục nổi bật.")
                with c_rr:
                    st.markdown("**Rủi ro / Cần lưu ý**")
                    if nx_ai.get("rui_ro"):
                        for it_rr in nx_ai["rui_ro"]:
                            st.markdown(f"- {md_escape(it_rr)}")
                    else:
                        st.caption("Không ghi nhận rủi ro lớn.")
                if nx_ai.get("uu_tien"):
                    st.markdown("**3 việc ưu tiên kỳ tới**")
                    for idx_u, it_u in enumerate(nx_ai["uu_tien"], 1):
                        st.markdown(f"{idx_u}. {md_escape(it_u)}")
                _stale_note = (
                    " · tạo lúc báo cáo còn Đang cập nhật (bấm **Tạo lại** để cập nhật theo số đã chốt)"
                    if (nx_ai.get("trang_thai_ky") == "tam_tinh" and rep.get("trang_thai") == "da_chot")
                    else ""
                )
                st.caption(
                    f"Nguồn: **Gemini AI** (`{nx_ai.get('model') or 'gemini'}`) · tạo lúc "
                    f"{ngay_than_thien(nx_ai.get('tao_luc'))}{_stale_note} · tự động đính kèm khi xuất HTML/PDF."
                )
            elif not has_gm_key:
                st.caption("Chưa cấu hình `GEMINI_API_KEY` — vào **Cài đặt › Ngưỡng & Google** để nhập khoá miễn phí từ Google AI Studio.")
            else:
                st.caption("Bấm **Tạo nhận xét AI** (tốn đúng 1 lượt gọi Free Tier) để tự động tóm tắt điểm sáng, rủi ro và 3 việc ưu tiên cho báo cáo này.")

        # ---------- Việc nên làm
        st.markdown("#### Việc nên làm")
        if d.get("viec"):
            for i, v in enumerate(d["viec"], 1):
                st.markdown(f"{i}. {MUC_ICON[v['muc_do']]} {md_escape(v['viec'])}"
                            + (f"  \n   <span style='color:var(--hdr-muted)'>{md_escape(v['chi_tiet'])}</span>"
                               if v.get("chi_tiet") else ""), unsafe_allow_html=True)
        else:
            st.success("Không có việc gấp trong kỳ này.")

        # ---------- Google
        g = d.get("google")
        st.markdown("#### Search Console")
        nguon_dong("gsc")
        if not g:
            st.info("Chưa có ngày nào đủ số liệu Search Console trong kỳ này.")
        else:
            c, p = g["tong"]["cur"], g["tong"]["prev"]
            cmp_ = g.get("co_ky_truoc")
            m = st.columns(4)
            m[0].metric("Lượt nhấp", so(c["clicks"]), delta=doi(c["clicks"], p["clicks"]) if cmp_ else None)
            m[1].metric("Lượt hiển thị", so(c["impressions"]), delta=doi(c["impressions"], p["impressions"]) if cmp_ else None)
            m[2].metric("CTR", f"{c['ctr'] * 100:.1f}%",
                        delta=f"{(c['ctr'] - p['ctr']) * 100:+.1f} điểm % (từ {p['ctr'] * 100:.1f}%)" if cmp_ else None)
            vt_metric(m[3], "Vị trí TB", _vt(c["position"] if c["impressions"] else None),
                      c["position"] if c["impressions"] else None,
                      p["position"] if cmp_ and p["impressions"] else None)
            st.markdown("#### GA4")
            nguon_dong("ga4")
            m = st.columns(4)
            m[0].metric("Phiên từ Google", so(c.get("phien")), help="Phiên có kênh Organic Search",
                        delta=doi(c.get("phien"), p.get("phien")) if cmp_ else None)
            m[1].metric("Sự kiện chính – mọi nguồn", so(c.get("su_kien_moi_nguon")),
                        delta=doi(c.get("su_kien_moi_nguon"), p.get("su_kien_moi_nguon")) if cmp_ else None,
                        help="Sự kiện chính GA4 (cta_click) từ mọi nguồn truy cập – có từ 03/11/2026")
            m[2].metric("Sự kiện chính – từ Google", so(c.get("su_kien")),
                        delta=doi(c.get("su_kien"), p.get("su_kien")) if cmp_ else None)
            m[3].metric("Phiên từ công cụ AI", so(c.get("ai")), delta=doi(c.get("ai"), p.get("ai")) if cmp_ else None)
            nn = g["ngon_ngu"]
            st.markdown("**Tách VI / EN** (Search Console + GA4, cùng ngày)")
            show_table(pd.DataFrame([{
                "Bản": lang + (" (tạm gác – chỉ ghi nhận)" if (lang == "EN" and TAM_GAC_EN) else ""),
                "Nhấp (GSC)": f"{x['clicks_truoc']} → {x['clicks']}",
                "Hiển thị (GSC)": f"{x['impressions_truoc']} → {x['impressions']}",
                "Vị trí TB (GSC)": _vt(x["position"]), "Phiên từ Google (GA4)": f"{x['phien_truoc']} → {x['phien']}",
                "Sự kiện chính từ Google (GA4)": f"{x['su_kien_truoc']:.0f} → {x['su_kien']:.0f}"}
                for lang, x in nn.items()]), f"bc-nn-{rep['id']}", hint=False)
            st.caption("Số Search Console theo trang (VI / EN) cộng lại có thể lớn hơn tổng ở trên – Google đếm theo từng trang.")
            t1, t2 = st.columns(2)
            with t1:
                st.markdown("**Trang tăng lượt nhấp** (GSC)")
                show_table(pd.DataFrame([{"Trang": x["path"], "Nhấp": f"{x['clicks_truoc']} → {x['clicks']}",
                                          "Vị trí": _vt(x["position"])} for x in g["tang"]]),
                           f"bc-tang-{rep['id']}", empty="Không có trang nào tăng.", hint=False)
            with t2:
                st.markdown("**Trang giảm lượt nhấp** (GSC)")
                show_table(pd.DataFrame([{"Trang": x["path"], "Nhấp": f"{x['clicks_truoc']} → {x['clicks']}",
                                          "Vị trí": _vt(x["position"])} for x in g["giam"]]),
                           f"bc-giam-{rep['id']}", empty="Không có trang nào giảm.", hint=False)
            if g.get("co_hoi") or g.get("ctr_thap"):
                with st.expander(f"Cơ hội top 10 ({len(g.get('co_hoi', []))}) · CTR thấp ({len(g.get('ctr_thap', []))})"):
                    show_table(pd.DataFrame([{"Từ khoá": k["tu_khoa"], "Trang": k["trang"], "Vị trí": _vt(k["position"]),
                                              "Hiển thị": k["impressions"]} for k in g.get("co_hoi", [])]),
                               f"bc-ch-{rep['id']}", empty="Không có từ khoá ở vị trí 8–20.", hint=False)
                    show_table(pd.DataFrame([{"Trang": r["path"], "Nhấp": r["clicks"], "Kỳ vọng": r["ky_vong"],
                                              "Hiển thị": r["impressions"], "Từ khoá": r["tu_khoa"]}
                                             for r in g.get("ctr_thap", [])]),
                               f"bc-ctr-{rep['id']}", empty="Không có trang CTR thấp.", hint=False)
                    st.caption("CTR thấp → chỉ viết lại meta description, giữ nguyên title SEO.")

        # ---------- Từ khoá + nhóm URL
        if d.get("tu_khoa"):
            st.markdown("#### Bộ từ khoá")
            nguon_dong("gsc")
            show_table(pd.DataFrame([{
                "Bộ": b["ten"], "Thị trường": b["thi_truong"], "Từ khoá có số": f"{b['tom_tat']['cur']['co_so']} / {b['tom_tat']['n']}",
                f"Đạt mục tiêu": f"{b['tom_tat']['prev']['dat']} → {b['tom_tat']['cur']['dat']} (top {b['muc_tieu']})",
                "Top 3": f"{b['tom_tat']['prev']['top3']} → {b['tom_tat']['cur']['top3']}",
                "Vị trí TB": f"{_vt(b['tom_tat']['prev']['vi_tri'])} → {_vt(b['tom_tat']['cur']['vi_tri'])}",
                "Nhấp": f"{b['tom_tat']['prev']['clicks']} → {b['tom_tat']['cur']['clicks']}"} for b in d["tu_khoa"]]),
                f"bc-tk-{rep['id']}", hint=False)
            al = [(b["ten"], a) for b in d["tu_khoa"] for a in b["canh_bao"]]
            up = [(b["ten"], x) for b in d["tu_khoa"] for x in b.get("tang", [])]
            if al or up:
                with st.expander(f"Từ khoá lên hạng ({len(up)}) · cảnh báo ({len(al)})"):
                    for ten_, x in up:
                        st.markdown(f"- ▲ **{md_escape(x['tu_khoa'])}** ({md_escape(ten_)}): {_vt(x['truoc'])} → {_vt(x['nay'])}")
                    for ten_, a in al:
                        st.markdown(f"- {MUC_ICON[a['muc_do']]} {md_escape(a['mo_ta'])} ({md_escape(ten_)})")
        if d.get("nhom_url"):
            st.markdown("#### Nhóm URL")
            nguon_dong("gsc")
            if any("su_kien" in x["tom_tat"]["cur"] for x in d["nhom_url"]):
                nguon_dong("ga4")

            def _sk(x):
                c0, p0 = x["tom_tat"]["cur"].get("su_kien"), x["tom_tat"]["prev"].get("su_kien")
                if c0 is None and "su_kien" not in x["tom_tat"]["cur"]:
                    return "–"      # báo cáo tạo trước 09/11 (chưa có chỉ số này)
                return f"{'–' if p0 is None else p0} → {c0}"
            _cs_map_bc = tdu.danh_sach_chi_so(cfg)
            show_table(pd.DataFrame([{
                "Nhóm": x["ten"], "Thị trường": x["thi_truong"],
                "Chỉ số chính": _cs_map_bc.get(x.get("chi_so_chinh"), tdu.CHI_SO.get(x.get("chi_so_chinh"), "–")),
                "Sự kiện chính (GA4)": _sk(x),
                "URL có số": f"{x['tom_tat']['cur']['co_so']} / {x['tom_tat']['n']}",
                "Đạt mục tiêu": f"{x['tom_tat']['prev']['dat']} → {x['tom_tat']['cur']['dat']} (top {x['muc_tieu']})",
                "Vị trí TB": f"{_vt(x['tom_tat']['prev']['vi_tri'])} → {_vt(x['tom_tat']['cur']['vi_tri'])}",
                "Nhấp": f"{x['tom_tat']['prev']['clicks']} → {x['tom_tat']['cur']['clicks']}",
                "Hiển thị": f"{x['tom_tat']['prev']['impressions']} → {x['tom_tat']['cur']['impressions']}"}
                for x in d["nhom_url"]]), f"bc-nhom-{rep['id']}", hint=False)
            al = [(x["ten"], a) for x in d["nhom_url"] for a in x["canh_bao"]]
            if al:
                with st.expander(f"Cảnh báo URL ({len(al)})"):
                    for ten_, a in al:
                        st.markdown(f"- {MUC_ICON[a['muc_do']]} {md_escape(a['url'])}: {md_escape(a['mo_ta'])} "
                                    f"({md_escape(ten_)})")

        # ---------- Website, index, tốc độ
        st.markdown("#### Website")
        nguon_dong("quet")
        q = d.get("quet")
        if not q:
            st.caption("Chưa có bản quét cho kỳ này (công cụ bắt đầu quét từ 05/11/2026).")
        else:
            render_bc_quet_metrics(q, f"{rep['id']}-ky", ky_nhan(meta))
            st.caption(f"Bản quét cuối kỳ: {ngay_than_thien(q['run_luc'])} (#{q['run_id']})"
                       + (f"  \nso với {ngay_than_thien(q['run_truoc_luc'])} (#{q['run_truoc']})" if q.get("run_truoc") else ""))
            if q["moi"] or q["het"]:
                w1, w2 = st.columns(2)
                with w1:
                    st.markdown(f"**Vấn đề mới trong kỳ ({len(q['moi'])})**")
                    for t in q["moi"]:
                        st.markdown(f"- {MUC_ICON[t['muc_do']]} {md_escape(t['ten'])} ({len(t['urls'])} URL)")
                with w2:
                    st.markdown(f"**Đã xử lý xong ({len(q['het'])})**")
                    for t in q["het"]:
                        st.markdown(f"- ✅ {md_escape(t['ten'])} ({len(t['urls'])} URL)")
        i1, i2 = st.columns(2)
        with i1:
            st.markdown("#### Index")
            nguon_dong("index")
            ix = d.get("index") or {}
            if ix.get("chua_index"):
                for x in ix["chua_index"]:
                    st.markdown(f"- {MUC_ICON[x['muc_do']]} {md_escape(x['url'])}: {md_escape(x['mo_ta'])}")
            elif ix.get("kiem_luc"):
                st.markdown("Mọi URL đã kiểm tra đều ổn.")
            else:
                st.caption("Chưa có lần kiểm tra index nào trong kỳ.")
            if ix.get("qua_han"):
                st.warning("Quá 14 ngày chưa index: " + ds_url(ix["qua_han"]))
        with i2:
            st.markdown("#### Tốc độ")
            nguon_dong("psi")
            td = d.get("toc_do")
            if not td:
                st.caption("Chưa có lần đo tốc độ nào trong kỳ.")
            else:
                st.markdown(f"{td['so_luot']} lượt đo (trang × thiết bị) · 🟢 Tốt **{td['tot']}** · "
                            f"🟡 Cần cải thiện **{td['can_cai_thien']}** · 🔴 Kém **{td['kem']}** · điểm thấp nhất "
                            f"**{so(td['diem_thap_nhat'])}**")
                for p_ in td.get("trang_kem") or []:
                    st.markdown(f"- 🔴 {md_escape(p_)}")
        if rep["loai"] == "thang" and d.get("geo"):
            st.markdown("#### Số liệu GEO tháng")
            GT = {"geoScore": "Điểm sẵn sàng GEO (/100)", "gscClicks": "Lượt nhấp Search Console", "aiVisits": "Phiên từ công cụ AI (GA4)"}
            gm = st.columns(max(len(d["geo"]), 1))
            for col, (kk, vv) in zip(gm, d["geo"].items()):
                col.metric(GT.get(kk, kk), vv)
