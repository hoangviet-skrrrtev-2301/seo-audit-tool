# Công cụ SEO nội bộ hdrmerge.com – hướng dẫn cho agent



Công cụ SEO riêng của người dùng cho **https://hdrmerge.com/**. Người dùng là **chuyên gia SEO, không phải lập trình viên**:

luôn trả lời **tiếng Việt**, giải thích dễ hiểu, kết quả trình bày theo hướng "việc cần làm".



Dự án website (sửa theme, nội dung, server) nằm ở `C:\Users\01633\hdrmerge-local-seo` với quy trình 7 bước bắt buộc

(`AGENTS.md`, `TIEP_TUC_PHIEN_SAU.md`, `BACKLOG.md` trong đó). **Công cụ này không sửa site** nên không cần quy trình đó –

nhưng mọi quyết định SEO (noindex, URL, thương hiệu) lấy từ dự án website.



**Bắt đầu phiên: đọc `TIEP-TUC-PHIEN-SAU.md`** (trạng thái, việc còn treo, kế hoạch đợt tiếp theo), rồi file này (`AGENTS.md`, được liên kết bởi `CLAUDE.md` và `GEMINI.md`).

**Nguyên tắc ghi chú dùng chung cho mọi model AI (BẮT BUỘC):** Mọi quyết định của người dùng, quy tắc mới, tiến độ và lịch sử thay đổi phải ghi trực tiếp vào `TIEP-TUC-PHIEN-SAU.md` và `AGENTS.md` trong thư mục dự án (không chỉ lưu trong bộ nhớ riêng như `~/.claude/.../memory/`) để bất kỳ model AI nào cũng đọc được đầy đủ.



---



## Nguyên tắc bắt buộc



1. **Chỉ đọc website**: chỉ GET/HEAD, không đăng nhập, không gửi form, không gọi wp-admin/wp-json, không SSH vào server.

2. **Nhẹ cho server** (dùng chung với `soft3ds.com` – không bao giờ quét soft3ds): giữ `nghi_giua_2_lan_tai_giay` ≥ 0.5,

   một luồng tải trang. Đo CWV qua PageSpeed / Lighthouse cũng tuần tự hoặc tối đa vài luồng.

3. **Không ghi khoá / mật khẩu** vào mã, tài liệu, memory. Khoá chỉ nằm trong `.env` (đã chặn trong `.gitignore`).

4. **Không báo nhầm**: khi thêm kiểm tra mới, chạy trên site thật, xem từng kết quả, lọc các trường hợp đúng-ý-đồ

   (ví dụ trang cố ý noindex, icon SVG alt trống, pixel trong `<noscript>`, link `/cdn-cgi/`).

5. **Tôn trọng quyết định của người dùng** (lấy từ memory / dự án website):

   - Title SEO **giữ nguyên** → title dài chỉ là 🔵 ghi nhận, không bao giờ đề xuất đổi.

   - Không tự đề xuất đổi URL.

   - Trang chưa index chờ xác nhận: landing, Cập nhật tính năng VI/EN, Affiliate, Tài nguyên VI/EN → `trang_co_y_noindex`.

   - 3 Mode (1 Color Mode, 2 HDR Merge Pro, 3 Sky Replacement); "1 triệu tỷ" chỉ ở giao diện, không ở schema/meta/llms.txt,

     blog dùng "hàng tỷ thao tác"; công ty = **HDR Merge**, công cụ = **HDR Merge Tools**.

   Khi site đổi các quyết định này → sửa `cau-hinh.yaml` cho khớp.

6. Commit / đẩy GitHub chỉ khi người dùng yêu cầu (chưa có repo – giai đoạn 4).

7. **Giao diện gọn** (người dùng yêu cầu 07/11): giải thích cách dùng để trong nút "ⓘ Hướng dẫn" (`huong_dan()` /

   `tieu_de(title, guide, sub)`), KHÔNG viết st.caption giải thích dài trên trang; chữ trạng thái (kỳ, số dòng, chưa có

   dữ liệu) vẫn hiện. Không thêm icon trang trí ở tab / nút / tiêu đề – chỉ giữ icon menu trái và icon trạng thái

   (🔴🟡🔵 ✅ ▲▼). Ô là đường dẫn / URL của site phải bấm mở được trang đích (`trang_url`, khung chi tiết dòng).

8. **Số liệu Google trong báo cáo / so sánh kỳ**: chỉ tính ngày ĐÃ ĐỦ số liệu (trễ ≥ 2 ngày so với ngày gần nhất có dữ

   liệu – 1–2 ngày cuối Google có số nhưng còn thiếu) và so với ĐÚNG số ngày đó của kỳ trước; kỳ chưa đủ ghi "Đang cập

   nhật", tự ghi đè tới khi đủ. Báo cáo ngày: GA4 hôm qua + GSC ngày gần nhất đã đủ, ghi rõ ngày. Báo cáo ngày giữ 90 ngày,

   tuần / tháng giữ mãi. GA4 sự kiện chính = `cta_click` (có từ 03/11/2026).

8b. **Luôn ghi rõ NGUỒN + NGÀY + TRẠNG THÁI** (người dùng 07/11 – "dễ hiểu, dễ phân biệt cho mọi người"): mỗi số liệu phải cho biết nó từ Quét website, Search Console, GA4, PageSpeed hay Index, của ngày nào, đủ hay đang cập nhật. Tổng quan + Quét & lịch sử có dải thẻ "Tình trạng dữ liệu" (`nguon_panel()`), Báo cáo có bảng "Nguồn dữ liệu" + dòng "Nguồn: …" dưới mỗi phần (`nguon_dong()`), Search Console và GA4 tách riêng, cột ghi (GSC) / (GA4). Chỉ dùng 4 trạng thái của `nguon_du_lieu.TRANG_THAI`.

9. **Bản EN tạm gác** (người dùng 07/11): vẫn theo dõi số liệu EN riêng nhưng KHÔNG đưa trang EN vào "Việc nên làm" /

   việc cần xử lý từ Google, cho tới khi người dùng báo có kế hoạch EN.

10. **Thử giao diện**: server riêng cổng 8502 với bản sao dữ liệu (`SEO_DATA_DIR`) và bản sao file cài đặt (`SEO_CONFIG`)

    – nút Lưu ở ⚙️ Cài đặt ghi thật. Tham số `default` / `index` của widget không được đổi theo lựa chọn của chính nó

    (Streamlit dựng lại widget → nuốt lần bấm sau).



---



## Cấu trúc



```

MO-CONG-CU-SEO.bat     mở giao diện Streamlit (http://localhost:8501)   – file .bat: ASCII, CRLF

CAI-DAT.bat            tạo .venv + cài requirements.txt

CAI-LICH-TU-DONG.bat   cài lịch Windows "HDRMerge SEO - tu dong" (gọi lich-tu-dong.ps1 cai) · GO-LICH-TU-DONG.bat gỡ

lich-tu-dong.ps1       Register-ScheduledTask: pythonw seo.py tu-dong, hằng ngày 08:30, StartWhenAvailable, chỉ khi đăng nhập

cau-hinh.yaml          cài đặt người dùng tự sửa: site, trang chính, trang cố ý noindex, URL 301, quy tắc chữ, ngưỡng

app.py                 giao diện (Streamlit, chỉ trình bày – logic nằm trong seo/)

seo/lien_ket.py        mô hình liên kết nội bộ: đồ thị, PageRank, mồ côi / cụt, HTML bản đồ

giao-dien.css          CSS giao diện (thẻ số liệu, khung "card-…", menu trái key="nav"); màu sáng/tối ở .streamlit/config.toml

seo.py                 dòng lệnh: quet [--nhanh] [--site local] · kiem-url · lich-su · so-sanh

seo/config.py          đọc cấu hình, đường dẫn du-lieu/, bao-cao/

seo/crawler.py         đọc sitemap, tải trang (tự theo redirect, ghi chuỗi), phân tích HTML, kiểm tra ảnh/link

seo/checks.py          dữ liệu quét → vấn đề {url, muc_do: loi|canh_bao|thong_tin, nhom, ma, mo_ta, chi_tiet}

seo/diff.py            so 2 lần quét → thay đổi (nghiem_trong|can_xem|thong_tin) + vấn đề mới/đã hết

seo/store.py           SQLite du-lieu/seo.db: runs, pages (JSON), issues, images, page_sources (nén zlib toàn văn + HTML thô)

seo/du_an.py           quản lý đa dự án / nhiều website (du-lieu/du-an.json, tự nhận diện cau-hinh.yaml gốc)

seo/tim_ma_nguon.py    tìm kiếm toàn văn / regex trong mã nguồn & nội dung + lưu nhanh thành quy tắc nội dung (cau-hinh.yaml)

seo/nhat_ky_seo.py     nhật ký tối ưu SEO (tự động từ lịch sử quét + thủ công lưu bảng nhat_ky_seo) + đánh giá hiệu quả Trước/Sau

seo/cum_chu_de.py      ma trận cụm chủ đề (Topic Cluster, hỗ trợ 30+ cụm): tách Bài Pillar, URL Category, bài Cluster + kiểm tra link 2 chiều

seo/suy_giam.py        phát hiện sớm suy giảm nội dung (Content Decay) qua 3 chu kỳ liên tiếp (7 / 14 / 28 ngày)

seo/thong_bao.py       gửi thông báo tự động qua Email (SMTP STARTTLS, nhiều người nhận) & Telegram (mật khẩu chỉ lưu ở .env)

seo/xuat_bao_cao.py    xuất báo cáo ra HTML xem nhanh / PDF (Chrome/Edge headless) / Excel + Trình ghép Báo cáo đa trang (CAC_PHAN_GHEP)

seo/excel.py           xuất bao-cao/quet-<site>-<mode>-<giờ>.xlsx, cwv-<site>-<giờ>.xlsx

seo/core.py            ghép: scan() = crawl → checks → lưu · measure_cwv() = đo → vấn đề → lưu

seo/schema_check.py    kiểm tra JSON-LD theo loại (RULES), @id treo, ngày ISO, URL tuyệt đối, inLanguage, tên thương hiệu, &amp;

seo/cwv.py             đo CWV: PageSpeed API (có key) hoặc Lighthouse trong node_modules; ngưỡng, gợi ý theo chỉ số, phần tử LCP/CLS

seo/tu_dong.py         due_jobs(): quét hằng ngày; việc tuần (google, index, cwv) = lần chạy đầu của tuần ISO chưa xong;

                       báo cáo tháng từ ngày 3 nếu chưa có tháng trước. Trạng thái du-lieu/tu-dong.json, kết quả

                       du-lieu/tu-dong.jsonl (Tổng quan đọc), nhật ký du-lieu/nhat-ky/tu-dong-YYYY-MM.log. BusyError → chờ 2 phút × 15

seo/google_sync.py     GSC/GA4 LƯU THEO NGÀY (bảng gsc_ngay: tong/trang/tk; ga4_ngay: kenh/organic/ai; dong_bo): sync() lấy phần

                       thiếu (lần đầu 16 tháng, luôn lấy lại 4 ngày cuối, dataState=all), build_data() ghép kỳ bất kỳ thành cấu

                       trúc cho analyze(); preset_range/compare_range (trọn tháng → so trọn tháng trước); series() ngày/tuần/tháng

seo/phan_loai.py       loại trang (Trang chủ, Sản phẩm / Mode, Bảng giá, Bài blog, Blog – danh mục, Giới thiệu…, Chính sách,

                       Landing, Trang khác) + ngôn ngữ – dùng cho bộ lọc

seo/cau_truc.py        cấu trúc site (thuần dữ liệu): click_depth (BFS từ /), near_duplicates (cụm 5 từ, bỏ cụm lặp ≥5 trang & ≥30%),

                       structure_checks: CSS/JS lỗi / nặng, nội dung http://, link ngoài (chỉ 404/410/DNS), độ sâu > 3,

                       H1 trùng, gần trùng, robots chặn CSS/JS (🟡) / URL sitemap (🔴); tree_rows cho tab Cấu trúc

seo/vi_en.py           ghép cặp VI ↔ EN (hreflang → bảng CAP_MAC_DINH + cau-hinh cap_vi_en), compare_rows, vi_en_checks

                       (EN ngắn < 60% trừ trang danh mục blog, noindex lệch, schema lệch, thiếu EN: blog 🔵 / trang khác 🟡)

seo/theo_trang.py      dòng thời gian thay đổi 1 trang (dùng diff.compare trên từng cặp bản quét) + bucket ngày/tuần/tháng

seo/nguon_du_lieu.py   tình trạng 5 NGUỒN (Quét website · Search Console · GA4 · PageSpeed · Index): có số tới ngày nào +

                       TRANG_THAI dùng chung (🟢 Đủ · 🟡 Đang cập nhật · 🔴 Cũ · ⚪ Chưa có) – Tổng quan / Quét / Báo cáo

seo/cai_dat.py         ⚙️ Cài đặt: ghi cau-hinh.yaml bằng ruamel.yaml (giữ ghi chú), sao lưu du-lieu/sao-luu-cai-dat/, khôi phục

seo/bao_cao.py         📑 Báo cáo NGÀY / TUẦN / THÁNG (bảng bao_cao, du_lieu JSON = ảnh chụp cố định): tao_ngay / tao_ky /

                       cap_nhat() (gọi cuối tu_dong.run + nút "Cập nhật báo cáo"); số liệu Google chỉ tính ngày đã đủ

                       (ngay_du = ngày GSC gần nhất − NGAY_CHUA_DU), so đúng số ngày đó của kỳ trước; chưa đủ = tam_tinh

                       ("Đang cập nhật", ghi đè mỗi sáng) → da_chot; ngày giữ 90 ngày; run_can_giu() → store.prune_plan

                       không xoá bản quét của báo cáo tuần/tháng

seo/chuyen_sau.py      🔬 Xem chuyên sâu (tab cuối mục Search Console, TUỲ CHỌN): thi_truong / thiet_bi (bảng gsc_tb, đồng bộ

                       trong google_sync.sync, kieu tb + tb_trang) / ngon_ngu / thuong_hieu (+ từ khoá ẩn) / trang_khach (GSC × GA4)

seo/onpage.py          chấm on-page theo từ khoá đích (Đợt ③): 6 mục tính điểm (H1 · meta · 100 chữ đầu `mo_bai` · anchor

                       `anchor_noi_bo` của trang khác · alt · không trang tranh) + title / URL chỉ ghi nhận; dat / gan (đủ

                       chữ không liền cụm) / chua / khong_ro (bản quét cũ thiếu trường) – cham() · cham_bo() (chưa đặt trang

                       đích → trang Google xếp cao nhất). Giao diện: cột On-page + phần cuối 🎯 Từ khoá (tab VI / EN),

                       tab "Từ khoá đích" trong Hồ sơ trang

seo/tu_khoa.py         từ khoá mục tiêu (bảng tu_khoa): vị trí theo TRANG ĐỨNG CAO NHẤT mỗi (ngày, cách tìm) như Google tính

                       cho cả site; alerts tụt > 3 / mất / sai trang đích / chưa có số; GOI_Y_CHIEN_LUOC chỉ là gợi ý

seo/geo.py             số liệu GEO tháng → du-lieu/geo/YYYY-MM.json + merge_plan (chỉ điền ô trống, khác thì hỏi)

seo/charts.py          biểu đồ lịch sử CWV + Search Console theo ngày (Altair: một chuỗi / một trục, tooltip)

seo/google_api.py      gọi Google chỉ đọc (tài khoản dịch vụ, google-auth): Search Analytics (tự lật trang, lọc ^base/),

                       URL Inspection, GA4 runReport; lỗi 401/403/429 → câu tiếng Việt chỉ đúng chỗ cấp quyền

seo/google_data.py     periods() kỳ 28 ngày / tháng · fetch() · inspect_pages() · analyze() / index_issues() (thuần

                       dữ liệu, kiểm thử được): trang giảm, URL cũ còn hiện, cơ hội vị trí 8–20, CTR thấp, tranh từ khoá,

                       từ khoá tụt, trang chưa hiển thị, GA4 tương tác thấp + khách từ AI, index thật

package.json           Lighthouse 12 (npm install – CAI-DAT.bat làm nếu có Node)

tests/kiem_thu.py      kiểm thử bằng dữ liệu giả lập có lỗi cố ý (phải "TẤT CẢ ĐẠT") – tự chạy cả kiem_thu_google.py

tests/kiem_thu_google.py  Search Console/GA4 giả lập + phiên HTTP giả (không gọi Google)

tests/chup_giao_dien.js chụp 6 mục giao diện + bắt lỗi JS (puppeteer-core)

tests/soat_giao_dien.js soát giao diện: mọi mục × mọi tab, chụp TRỌN trang, tự tìm chữ bị cắt / tràn ngang / tab khuất /

                       lỗi Python + JS (`node tests/soat_giao_dien.js <thư mục> http://localhost:8502 1440`, chạy thêm 1280)

```



Trường bắt đầu bằng `_` trong bản ghi trang (`_text`, `_schema_raw`, `_meta_text`) chỉ dùng lúc kiểm tra, **không lưu** vào DB.

Từ 09/11 bản ghi trang LƯU thêm `mo_bai` (≤ 150 chữ đầu của các `<p>`/`<li>` trong main, bỏ nav/aside/header/footer) và

`anchor_noi_bo` ({url đích: ≤ 5 chữ neo}, chỉ link nội dung / khung phụ, link ảnh lấy alt) – bản quét trước #9 không có.



## Lệnh thường dùng (Git Bash)



```bash

cd /c/Users/01633/hdrmerge-seo-tools

export MSYS_NO_PATHCONV=1 PYTHONUTF8=1      # BẮT BUỘC – xem "Bẫy"

.venv/Scripts/python seo.py quet             # toàn site live (~4 phút) + so lần trước + Excel; exit 1 nếu có lỗi đỏ

.venv/Scripts/python seo.py quet --nhanh     # 17 trang chính (bước 6 sau upload của dự án website)

.venv/Scripts/python seo.py quet --site local

.venv/Scripts/python seo.py kiem-url /bang-gia/

.venv/Scripts/python seo.py cwv              # 8 trang × 2 thiết bị (~5 phút Lighthouse), danh sách ở mục cwv

.venv/Scripts/python seo.py ket-noi-google   # kiểm tra khoá + quyền Search Console / GA4

.venv/Scripts/python seo.py google           # 28 ngày gần nhất so 28 ngày trước + việc cần làm + Excel (--thang 2026-10)

.venv/Scripts/python seo.py kiem-index       # index thật (URL Inspection) trang chính + trang cố ý noindex

.venv/Scripts/python seo.py tu-dong --xem    # việc đến hạn + trạng thái lịch (không chạy)

.venv/Scripts/python seo.py tu-dong --viec quet   # ép chạy một việc theo đường tự động

.venv/Scripts/python tests/kiem_thu.py       # sau MỌI thay đổi seo/checks.py, seo/diff.py, seo/google_data.py

```



Kiểm tra giao diện không cần trình duyệt: `streamlit.testing.v1.AppTest.from_file('app.py')`, chọn từng mục bằng

`at.sidebar.radio[1].set_value('<mục>')`, xem `at.exception`. Chụp ảnh: chạy streamlit nền rồi

`NODE_PATH=$(cygpath -w $TEMP/lh/node_modules) node tests/chup_giao_dien.js <thư mục ra>`, **tắt server sau khi chụp**

(người dùng mở bằng `.bat` cũng dùng cổng 8501).

Muốn thử giao diện với dữ liệu giả, không đụng DB / `.env` thật: đặt `SEO_DATA_DIR=<thư mục tạm>` và

`SEO_ENV_FILE=<file .env tạm>` (file khoá JSON giả chỉ cần `client_email`), nạp `gdata`/`irun` từ

`tests/kiem_thu_google.py` bằng `store.save_google_run`, chạy streamlit cổng 8502.



## Bẫy đã gặp



- **Git Bash đổi `/lp-color-mode/` thành `C:/Program Files/Git/lp-color-mode/`** → luôn `MSYS_NO_PATHCONV=1`.

- **Console Windows cp1258** → in tiếng Việt / emoji lỗi `UnicodeEncodeError` → `PYTHONUTF8=1` (seo.py đã `reconfigure`).

- **Cloudflare không trả Content-Length cho HEAD** của một số ảnh → crawler tải GET để đo (đừng bỏ).

- Link `/cdn-cgi/l/email-protection` (Cloudflare mã hoá email) trả 404 với bot nhưng chạy trong trình duyệt → bỏ qua.

- `<img>` trong `<noscript>` là pixel Facebook/GTM → bỏ qua.

- Icon `.svg` alt trống là đúng chuẩn → không ghi nhận.

- `/blog/page/2/` trùng title/meta với `/blog/` là bình thường → bỏ khỏi kiểm tra trùng.

- Gọi PageSpeed API **không có key → 429** ngay lập tức. Cần `PAGESPEED_API_KEY` trong `.env`; chưa có key thì

  `nguon: tu_dong` dùng Lighthouse trên máy (chỉ số thử nghiệm, không có dữ liệu người dùng thật). Bản local luôn Lighthouse.

- Lighthouse trong `%TEMP%\lh` của dự án website bị thiếu file → công cụ dùng bản riêng `node_modules/lighthouse/cli/index.js`

  (gọi `node` trực tiếp, `CHROME_PATH` = `cwv.chrome`). Windows đôi khi báo lỗi dọn thư mục tạm dù đã ghi JSON → đọc file trước khi coi là lỗi.

- Gợi ý Lighthouse phải lọc theo chỉ số (`tips_for`, dùng `metricSavings`) – không thì lỗi CLS hiện gợi ý "giảm JavaScript".

- **Không báo thiếu FAQPage / aggregateRating**: GEO-ANALYSIS (29–30/10) đã chốt không cần FAQ schema (Google chỉ hiện

  cho trang chính phủ/y tế) và không thêm điểm đánh giá khi chưa có đánh giá thật.

- Schema Rank Math: `ListItem.position` là chuỗi ("2") và `name` nằm trong `item` – hợp lệ, đừng báo.

- **Người dùng có thể đang mở giao diện và bấm quét/đo cùng lúc với agent** (05/11: 2 lượt Lighthouse chồng nhau → số đo

  lệch, LCP /bang-gia/ 5 s). Từ đó có khoá `du-lieu/dang-chay.lock` (`core.busy_lock`, kiểm PID còn sống, tự gỡ khoá treo):

  lượt thứ 2 nhận `BusyError` (dòng lệnh thoát mã 2). Trước khi xoá dữ liệu trong DB hoặc đo CWV, kiểm tra

  `Get-CimInstance Win32_Process` xem có `streamlit run app.py` của người dùng đang chạy không; **không tắt** tiến trình đó –

  muốn chụp giao diện bản mới thì chạy server riêng cổng khác (`--server.port 8502`).

- Streamlit 1.66: dùng `width="stretch"` (không dùng `use_container_width`). Sửa `.streamlit/config.toml` phải khởi động lại.

- Giao diện: LUÔN SÁNG – màu nằm thẳng trong `[theme]` (+ `[theme.sidebar]`). KHÔNG dùng `[theme.light]` + `[theme.dark]`: có cả

  2 thì Streamlit theo chế độ của Windows dù đặt `base = "light"` (Windows tối → công cụ tối; người dùng đã phàn nàn). CSS thêm ở `giao-dien.css`, dùng biến `--hdr-*`

  đổi theo `html[data-hdr-theme]` (đoạn JS trong app.py đo màu nền). Khung viền muốn có kiểu thẻ: `st.container(border=True,

  key="card-…")`. Màu biểu đồ (seo/charts.py) chọn loại đọc được trên cả 2 nền, không đặt màu chữ tiêu đề.

  Phông Be Vietnam Pro tải từ Google Fonts (mất mạng thì tự về sans-serif).

- Sitemap bản local có thể ghi tên miền khác → crawler đổi về `base` đang quét.

- **Search Console kiểu Miền gồm cả colormode.hdrmerge.com (app)** → mọi truy vấn lọc `page` theo regex `^https://hdrmerge\.com/`

  (tổng số vì vậy tính theo trang, có thể lệch nhẹ với giao diện GSC). Từ khoá thương hiệu (`tu_khoa_thuong_hieu`) bỏ khỏi

  CTR thấp + tranh từ khoá: người tìm "hdr merge" hay bấm sang trang đăng nhập tool. Cặp trang VI ↔ EN không tính tranh.

- Search Console trễ 2–3 ngày → kỳ kết thúc ở hôm nay − 3, `dataState: final`. GA4 dùng metric `keyEvents` (tên mới của conversions),

  lọc `hostName` = hdrmerge.com (bản local / app không lẫn vào).

- Gợi ý CTR thấp chỉ nói **meta description** – không bao giờ đề xuất đổi title. Tranh từ khoá: không đề xuất gộp / đổi URL.

- **Search Console của site là kiểu Tiền tố URL** (`GSC_SITE_URL=https://hdrmerge.com/`), không phải sc-domain → không lọc

  `page` (lọc làm số tổng tính theo trang, lệch giao diện GSC: 541 thay vì 331 hiển thị). GA4 property `557948192`.

- **"hdr merge" là thuật ngữ nhiếp ảnh chung**, không phải thương hiệu; thương hiệu = `hdrmerge`, `hdr merge tools`, `colormode`.

  Cơ hội top 10 tính theo vị trí của trang nhận nhiều hiển thị nhất (vị trí TB gộp bị trang phụ xếp 60–90 kéo xuống).

- "Chưa có lượt hiển thị" bỏ qua: bài đăng trong 14 ngày cuối kỳ (datePublished trong schema), URL mới thay URL cũ,

  `bo_qua_chua_hien_thi` (chính sách / liên hệ / chuyên mục). Lần đầu chạy thật không lọc: 24 mục, phần lớn báo nhầm.

- Windows ẩn đuôi file → người dùng đổi tên thành `service-account.json.json`; kiểm tra bằng `Get-ChildItem`.

- **Lịch chạy bằng pythonw (không cửa sổ)** → `sys.stdout` là None: seo.py tự thay bằng StringIO, nhật ký ghi file.

  Mọi `subprocess` mới phải có `creationflags=CREATE_NO_WINDOW` (không thì cửa sổ đen node/powershell bật lên).

  Đổi giờ: `lich-tu-dong.ps1 cai 07:45`. Kiểm tra: `Get-ScheduledTaskInfo` (LastTaskResult 0 = xong, 1 = có lỗi đỏ/việc lỗi).

- **Bảng trong giao diện: luôn dùng `show_table(df, key, …)`** (không gọi `st.dataframe` trực tiếp). Streamlit không cho ô

  tự xuống dòng → chữ dài bị rút gọn; `show_table` bật chọn dòng + chọn ô, bấm ô bất kỳ → khung "Nội dung đầy đủ" bên dưới;

  bảng rỗng → câu ✓ thay chữ "empty". Lọc mức độ dùng `st.pills` (multiselect làm khuất lựa chọn thứ 3). Đừng đặt

  `TextColumn(width="small")` cho cột chữ (cắt "Ghi nhận"). Bảng canvas: script soát không đo được chữ trong ô → phải XEM ảnh.

- Tab của Streamlit 1.66: `[data-testid="stTab"]`, phải bấm bằng chuột thật (puppeteer `el.click()`), `x.click()` trong DOM không đổi tab.

- **GSC/GA4 không còn lấy theo kỳ** – `google_search(cur=…, compare=…)` = sync + tính trên dữ liệu đã lưu (google_runs kind

  "search" cũ không dùng nữa; kind "index" vẫn dùng). GA4 "người dùng" cộng theo ngày → lớn hơn người dùng duy nhất. Site có dữ liệu

  GSC từ 06/10/2026. Lịch tự động: việc `dong_bo` chạy MỖI NGÀY (vài giây).

- **Bản quét**: cột `nguon` (tu_dong | thu_cong) + `ghi_chu` (📌, không bị dọn); `prune_plan(cau-hinh luu_tru)` – trong 30 ngày giữ hết,

  cũ hơn mỗi tuần giữ bản cuối, luôn giữ 2 bản mới nhất mỗi website × kiểu. Lịch tự động dọn sau mỗi lần chạy. Tổng quan so bản

  mới nhất với bản ngay trước (bất kể nguồn).

- **Ghi nhớ lựa chọn giao diện**: du-lieu/giao-dien.json qua `pref/set_pref`; ô chọn nạp bằng `remember()` vào session_state –

  KHÔNG truyền index/default lấy từ pref (widget đổi danh tính → chọn trễ một nhịp). `st.pills` luôn `wrap=True` (1280px bị cắt).

- **CSS/JS: KHÔNG lọc bằng `bo_qua_duong_dan`** (có /wp-content → mất hết file theme/plugin – lỗi 06/11, chỉ còn 4/20 file).

  Chỉ bỏ `/cdn-cgi/` (email-decode.min.js của Cloudflare trả 404 cho bot). Lần quét đầu có tài nguyên: 19 file, 1 cảnh báo thật

  (robots.txt `Disallow: /wp-content/plugin` chặn CSS/JS Contact Form 7 – sửa ở website theo 7 bước, chưa làm).

- **Checklist GEO** (artifact AVmgksATJaaDmGugPTCMg3, collection `months`, doc `YYYY-MM`): công cụ KHÔNG ghi được; Claude đọc

  `du-lieu/geo/YYYY-MM.json` (hoặc chạy `geo.month_metrics`) → `ArtifactData get` → `merge_plan` → chỉ ghi phần `fill`

  (update kèm if_version), phần `ask` hỏi người dùng. Mục Theo trang / Từ khoá lưu lựa chọn trong giao-dien.json.

- YAML: regex trong `cau-hinh.yaml` để trong **nháy đơn** (`'hdr\s*merge'`); nháy kép làm `\s` lỗi cú pháp.



## Trạng thái & lộ trình



**Trạng thái chi tiết + việc còn treo + kế hoạch Đợt 4: xem `TIEP-TUC-PHIEN-SAU.md`.**



- [x] Giai đoạn 1 (05/11) – quét site, kiểm URL, theo dõi thay đổi, quy tắc riêng, Excel, giao diện.

- [x] Giai đoạn 2 (05/11) – CWV + lịch sử, kiểm tra schema theo loại. Khoá PageSpeed có từ 06/11 (đo bằng PSI).

- [x] Giai đoạn 3 (06/11) – Search Console + GA4 (tài khoản dịch vụ `seo-tool@hdrmerge-seo.iam.gserviceaccount.com`,

      dự án `hdrmerge-seo`, quyền xem), báo cáo tháng, index thật, khách từ công cụ AI.

- [~] Giai đoạn 4 – ✅ lịch tự động · ⏸ email (khi làm: gửi MỌI lần chạy) · ⏸ GitHub (`git init`, kiểm .gitignore trước).

- [x] Tái cấu trúc Đợt 1–3 (06/11) – xem mục Lịch sử bên dưới.

- [x] Tái cấu trúc Đợt 4 (07/11) – ✅ A: 🔬 Chuyên sâu · ✅ B: ⚙️ Cài đặt có ô nhập (`seo/cai_dat.py`, ruamel.yaml).

- [ ] Lộ trình duyệt 07/11 (mỗi đợt xong báo người dùng xem): ② mục 📑 Báo cáo ngày / tuần / tháng (báo cáo ngày giữ

      **90 ngày**, tuần / tháng giữ mãi) → ③ chấm điểm on-page theo từ khoá đích + tìm trong mã nguồn → ④ chỉ số chính

      cho nhóm URL + công tắc VI / EN (EN chỉ ghi nhận). ② XONG 07/11 (mục 📑 Báo cáo). ③ phần chấm on-page XONG 09/11;

      "Tìm trong mã nguồn" để sau (người dùng: chưa cần sớm). ④ XONG 09/11 (chỉ số chính nhóm URL + công tắc VI / EN). GA4: sự kiện chính `cta_click`. Chi tiết: `TIEP-TUC-PHIEN-SAU.md`.



## Lịch sử



- 11/11/2026 – **Hoàn thiện Đợt 1–4 + Ma trận Topic Cluster linh hoạt + Lưu cố định cột bảng Từ khoá + 1 từ khoá dẫn tới nhiều Trang đích**:

  + **Đa sự kiện chuyển đổi GA4 (`seo/google_sync.py`, `seo/theo_doi_url.py`, `app.py`)**: Hỗ trợ nhập nhiều sự kiện chính cách nhau dấu phẩy (VD: `cta_click, contact_click, generate_lead`), tự động đồng bộ lại toàn bộ lịch sử từ GA4 (`kieu = 'cta'` tổng và `kieu = 'cta_ev'` từng sự kiện) và đưa từng sự kiện (`ev:<tên>`) vào menu `Tuỳ chỉnh chỉ số` của `Theo dõi URL` & `Topic Cluster`.

  + **Ma trận Cụm chủ đề – Topic Cluster (`seo/cum_chu_de.py`, `app.py`)**: Thêm bảng `cum_tu_khoa` và thuật toán `goi_y_trang_dich_cho_tu_khoa` tự động khớp từng từ khoá về đúng bài Pillar hoặc bài Cluster tương ứng; cho phép thêm/sửa/xoá từ khoá & trang đích linh hoạt.

  + **Lưu cố định cột hiển thị bảng Từ khoá & Tuỳ chỉnh hiển thị (X / Tổng số) bộ từ khoá / nhóm URL (`seo/tu_khoa.py`, `app.py`)**: Thêm cột `cot_hien_thi` vào bảng `bo_tu_khoa` (`get_cot_hien_thi`, `set_cot_hien_thi`) và nút popover `Tuỳ chỉnh cột` trên mỗi thẻ bộ từ khoá để lưu cố định các cột hiển thị vào DB; thêm thanh `Tuỳ chỉnh hiển thị (X / Tổng số)` (`chon_bo_hien_thi`, lưu vào `du-lieu/giao-dien.json`) ngay dưới khung kỳ của trang `Từ khoá` và tab `Theo dõi URL › Nhóm URL` (giữ nguyên giao diện xem từng bộ của `Ma trận Cụm chủ đề`); bọc cả các tab `Sửa / xoá` bằng `@st.fragment`, bỏ số đếm biến động khỏi `format_func` của `st.selectbox` quản lý và đồng bộ chéo (`sync_keys` + `on_change`) trong `chon_id_co_nho`.

  + **Đóng khung phân nhóm Form (`1`, `2`, `3`), Thêm từ khoá/URL không tải lại trang (`@st.fragment`) & Giữ nguyên bộ/nhóm đang làm việc (`chon_id_co_nho`, `dat_chon_id`)**: Thiết kế lại toàn bộ khung `Quản lý bộ từ khoá`, `Quản lý nhóm URL` và `Quản lý Cụm chủ đề` theo thẻ nhóm `.hdr-form-head`; bọc phần thêm/sửa từ khoá, URL nhóm và URL cụm bằng `@st.fragment` (`rerun_tai_cho()`); dùng `chon_id_co_nho` + `dat_chon_id` + `key=` trên `st.expander`/`st.tabs` để khi số đếm trong `format_func` (`{n} từ`, `{n} URL`, `{so_cluster} bài Cluster`) thay đổi sau khi bấm Thêm / Lưu / Xoá, giao diện luôn giữ nguyên đúng bộ từ khoá, nhóm URL, cụm chủ đề hoặc trang đang làm việc (không bao giờ nhảy về mục đầu tiên).

  + **1 từ khoá dẫn tới nhiều Trang đích (không ghi đè, không trùng lặp)**: Thêm `merge_trang_dich` (`seo/tu_khoa.py`), bật `gop_trang_dich=True` trong `add_keywords_bulk` và `add_cluster_keywords_bulk`, đổi ô chọn URL đích sang `chon_url_multi_co_loc` và nâng cấp `cham_bo` (`seo/onpage.py`) chấm điểm On-page riêng cho từng cặp `(từ khoá ↔ từng trang đích)` (tự động importlib.reload module seo/* khi đổi mã nguồn để tránh TypeError trên tiến trình Streamlit đang chạy; không báo nhầm tranh chấp nội bộ giữa các trang đích của cùng 1 từ khoá).
  + **Tuỳ chỉnh 10 chỉ số nhóm cho Bộ từ khoá (`CHI_SO_BO`) + Đồng bộ CSS 4 ô chỉ số (`card-bo-`, `card-urlg-`) + Loại bỏ triệt để icon trang trí cũ + Tự động đo CWV trang mới phát hiện sau khi quét buổi sáng + Chuẩn hoá sắp xếp số thực trên bảng CWV & toàn công cụ (12/11/2026)**: Thêm cột `chi_so_chinh`, `chi_so_hien_thi` vào bảng `bo_tu_khoa` (`set_chi_so_bo`, `get_chi_so_hien_thi_bo`, `set_chi_so_hien_thi_bo`, thêm `"CTR %"` vào `COT_BANG_TU_KHOA`); nâng cấp popover `Tuỳ chỉnh chỉ số & cột` trên mỗi bộ từ khoá và đồng bộ CSS 4 hộp chỉ số xem nhanh (`card-cs-tk-{id}`) giống hệt `Theo dõi URL`; dọn sạch toàn bộ icon trang trí cũ (`🧩`, `👀`, `🛠`, `🔎`, `⚡`, `🎯`, `📈`, `🌍`...) trên toàn bộ `app.py` và `seo/*.py`, chỉ giữ icon trạng thái (`🔴🟡🔵🟢⚪ ✅ ⚠️ ▲▼`); thêm `cwv_missing_pages` (`seo/core.py`) và việc `cwv_moi` (`seo/tu_dong.py`) tự động đo bổ sung CWV cho các trang index được mới phát hiện ngay sau khi quét buổi sáng; nâng cấp `show_table(..., format_map=...)` dùng `pandas.Styler.format` trên cột số thực (`float64`/`int64`) cho bảng CWV (`Đo lúc`, `Điểm hiệu suất`, `LCP`, `CLS`, `TBT`, `FCP`, `TTFB`), `Thời gian TB`, `Chuyên sâu` và đổi `""` → `None` ở `seo/excel.py`, `seo/cau_truc.py` để sắp xếp tăng/giảm (`↑`/`↓`) chính xác 100% theo giá trị số thực.
  + **Chi tiết từ khoá truy vấn dẫn tới từng Trang đích trong `Theo dõi URL › Nhóm URL` (`seo/theo_doi_url.py`, `app.py`) (13/11/2026)**: Bổ sung `_agg_queries` và `_tk_rows_for_urls` trong `seo/theo_doi_url.py` trả về `queries_detail`, `so_tu_khoa`, `top_query` cho từng URL theo đúng kỳ và thị trường của nhóm; thêm cột `Số từ khoá (GSC)`, `Từ khoá chính (GSC)`, `Các từ khoá truy vấn (GSC)` vào bảng URL và bảng `Chi tiết từ khoá truy vấn dẫn tới URL trong GSC` ngay bên dưới (khi bấm chọn 1 dòng URL ở bảng trên, bảng dưới tự động lọc riêng các từ khoá truy vấn của URL đó, đồng bộ giao diện với tab `Từ khoá`).
  + **Lưu cố định tuỳ chọn hiển thị cột cho mọi bảng trên toàn bộ các tab (`app.py`, `seo/theo_doi_url.py`) (13/11/2026)**: Tích hợp nút popover `Tuỳ chỉnh cột` ngay dưới mọi bảng dữ liệu (`show_table`) trên tất cả 11 trang & các tab con (lưu vào `du-lieu/giao-dien.json` khoá `cot_bang` kèm danh sách `known` để khi bật thêm chỉ số mới cột mới tự động hiện mà không mất cấu hình ẩn cột cũ; khi bấm chọn dòng vẫn trả về đầy đủ toàn bộ trường của `full_raw_df`). Đồng thời nâng cấp nút `Tuỳ chỉnh chỉ số & cột` trên thẻ nhóm của `Theo dõi URL › Nhóm URL`, `Ma trận Cụm chủ đề` và `Từ khoá` (đồng bộ 2 chiều với bảng SQLite `nhom_url.cot_hien_thi` & `bo_tu_khoa.cot_hien_thi`, cho phép tuỳ chỉnh cả cột bảng chính lẫn bảng chi tiết GSC bên dưới).
  + **Đồng bộ 100% tiếng Việt cho cột `Google ghi` trong báo cáo tình trạng Index (`seo/google_data.py`, `seo/excel.py`, `seo/url_moi.py`) (13/11/2026)**: Sửa `inspect_pages` luôn truyền `lang="vi"` vào URL Inspection API cho mọi URL (kể cả `/en/...`) và thêm hàm `viet_hoa_coverage` chuẩn hoá toàn bộ chuỗi `coverageState` tiếng Anh sang đúng thông báo tiếng Việt của GSC trên cả bảng giao diện, xuất Excel và dữ liệu cũ trong DB.



- 09/11/2026 – **Giao diện đợt B + C** (người dùng: "tiếp tục đợt B và C"). Mọi trang theo khuôn: `tieu_de(…, tom_tat=…)`

  · bộ chọn bản quét / bộ lọc trong thanh `loc-…` · khu `sub=True` · tên bản quét `ten_ban_quet` / `ngay_than_thien`

  (không còn "lần quét #N" trong chữ hiển thị). **Quét & lịch sử**: Quét mới → Lịch sử quét → Lịch tự động → dòng nguồn

  (`nguon_dong_cuoi("scan")`, thay dải thẻ). **Website**: 5 tab dùng thanh lọc (Vấn đề: bản quét + chấp nhận + mức độ +

  nhóm; So sánh: "Bản mới / So với bản cũ" + 3 số tóm tắt). **Tốc độ**: Đo mới → 2 khung thiết bị (Kém · Cần cải thiện

  · Điểm thấp nhất) → Việc cần xử lý (không còn trong expander) → Chỉ số từng trang → Chi tiết 1 trang. **Hồ sơ trang**

  / **Liên kết** (mồ côi, cụt đứng đầu): thanh lọc + tóm tắt. **Search Console**: hướng dẫn kết nối chuyển sang ⚙️ Cài

  đặt › tab **Kết nối Google** (`ket_noi_google_ui()`; trang GSC chỉ hiện khi CHƯA kết nối); nút Cập nhật từ Google

  trong thanh kỳ; 6 số trên 1 hàng; **10 tab → 7** (`gsc_idx` = số thứ tự phần cũ; tab Cơ hội có segmented control

  1/2/3 = Cơ hội top 10 / CTR thấp / Tranh từ khoá, tab "Trang & từ khoá" = Trang / Từ khoá; giá trị cố định, số đếm

  chỉ ở format_func). **Báo cáo**: thanh lọc, bảng nguồn thu vào expander có chấm trạng thái. Kiểm tra 1280px không cắt

  chữ (`scratchpad cat.js` – đo `scrollWidth` nhãn thẻ số / tab / nút). BẪY: lại dính heredoc nuốt `\\` 2 lần – sửa

  file chứa `\n` thì dùng Edit hoặc ghi khúc mã ra file rồi ghép (`splice`).



- 09/11/2026 – **Giao diện đợt A** (người dùng duyệt kế hoạch 3 đợt: A khung chung + Tổng quan + tên bản quét · B Website /

  Quét / Tốc độ / Hồ sơ trang · C Search Console / Từ khoá / Theo dõi URL / Báo cáo / Cài đặt – mỗi đợt duyệt rồi làm

  đợt sau). **Menu 11 mục**: 5 mục cũ (Vấn đề, Danh sách URL, Kết quả chi tiết → "Chi tiết kỹ thuật", So sánh 2 lần

  quét, VI ↔ EN) thành tab của **🧩 Website** (`WEB_TABS`; app đổi `page` sang tên mục cũ của tab → chuỗi elif giữ nguyên;

  `goto("🧩 Vấn đề")` tự mở Website đúng tab; `TRONG_WEBSITE` → `tieu_de` của trang con không vẽ tiêu đề lớn).

  Quét & lịch sử chuyển xuống cuối menu cạnh Cài đặt. **Khuôn trang**: `tieu_de(title, guide, sub, tom_tat)` – khu 1

  đầu trang (`st-key-dau-trang-…`, 1 dòng tóm tắt) · khu trong trang `sub=True` (`st-key-khu-…`, vạch phân cách) ·

  thanh bộ lọc nền `--hdr-filter` (`st-key-card-ky-…`, `st-key-loc-…`) · dòng nguồn cuối trang `nguon_dong_cuoi()`

  (nút tertiary bấm được, `NGUON_NGAN`). `goto` luôn cuộn lên đầu trang (`_cuon_toi = "dau"`). **Tên bản quét**:

  `ten_ban_quet(r, ngan)` = "Hôm nay 09:55 · Bấm tay · Toàn site · 64 URL  (#9)" (`ngay_than_thien`: Hôm nay / Hôm qua

  / Thứ … trong 7 ngày); `run_label` gọi hàm này; bảng Lịch sử quét cột "Bản quét" + "Số" ở cuối. **Tổng quan mới**:

  5 số chính (`seo/tong_quan.py` `so_chinh()`: Lượt nhấp + Vị trí TB 7 ngày tới ngày GSC đã đủ so 7 ngày trước ·

  Sự kiện chính GA4 kênh 7 ngày, không so khi kỳ trước trước ngày có sự kiện đầu tiên · Lỗi website · Trang tốc độ

  Kém trên điện thoại) → Việc cần xử lý → So với lần quét trước + Excel + lịch tự động → dòng nguồn. Bỏ ghi chú

  "Đổi Sáng / Tối" ở thanh bên (công cụ luôn Sáng).



- 09/11/2026 – **Đợt ④** (người dùng chọn qua câu hỏi): (1) chỉ số chính cho nhóm URL, **mỗi nhóm chọn riêng** – cột

  `nhom_url.chi_so_chinh` (ALTER tự thêm, mặc định `clicks`), `tdu.CHI_SO` = su_kien · clicks · dat · vi_tri,

  `tdu.set_chi_so`; nhóm gợi ý "Trang bán hàng" → su_kien. (2) Sự kiện chính tính theo **TRANG KHÁCH BẤM**: google_sync

  lấy thêm GA4 `date × pagePath`, `eventCount` + `totalUsers`, lọc `eventName` = `google.su_kien_chinh` (mặc định

  cta_click) + hostName → `ga4_ngay` kieu `cta` (a = đường dẫn, key_events = số lần bấm, users). Lần đầu lấy từ ngày GA4

  sớm nhất, sau đó cùng `start` với phần GA4 chính (phần đó xoá mọi kiểu từ `start`). Không tách theo quốc gia. Kỳ so

  sánh bắt đầu trước `tdu.cta_tu()` (ngày đầu có sự kiện, 03/11) → không so (None). Cảnh báo `url-giam-su-kien` (giảm

  ≥ 50%, kỳ trước ≥ 3). Báo cáo: `nhom_url[].chi_so_chinh` + `tom_tat.su_kien`. (3) **Công tắc VI / EN / Cả hai** chỉ ở

  🎯 Từ khoá + 🔗 Theo dõi URL (`ky_card(..., nn=True)`, `loc_ngon_ngu`), mặc định Cả hai. Thẻ nhóm: 5 cột, chỉ số chính

  đứng đầu (`st-key-card-cs-` viền màu nhấn), nhãn ngắn + nguồn trong ⓘ (1280px không cắt chữ). Kiểm thử

  `tests/kiem_thu_chi_so_nhom.py`.

- 09/11/2026 – BẪY: lần đồng bộ thử đầy đủ trên bản sao mất ~9 phút (GSC + quốc gia + thiết bị + GA4) dù chỉ lấy 4 ngày –

  do Google trả chậm; lịch tự động không bị ảnh hưởng (chạy nền).



- 09/11/2026 – Đợt ③ phần 1: **chấm điểm on-page theo từ khoá đích** (`seo/onpage.py`, `tests/kiem_thu_onpage.py`

  – 22 mục, chạy trong kiem_thu.py). Người dùng chọn: trang EN có chấm nhưng **tách riêng** (tab Trang EN); "Tìm trong mã

  nguồn" tìm mọi nơi (cả HTML) nhưng **chưa cần sớm** → để sau. Crawler lưu `mo_bai` + `anchor_noi_bo`. Từ khoá dùng

  "Có chứa" vẫn chấm theo nguyên cụm. Trang tranh = trang khác cùng ngôn ngữ, index, có nguyên cụm trong H1 / title

  (bỏ /page/N/) + từ khoá bị gán trang đích khác trong bộ khác.

- 09/11/2026 – Thẻ "Tình trạng dữ liệu" bấm được (`NGUON_DICH`, nút trong suốt `ngbtn-…` phủ thẻ – CSS

  `st-key-ngbtn-`, rê chuột viền xanh + "Xem ›"): Quét → Lịch sử quét (cuộn tới neo bằng `neo()` + `cuon_toi()` cuối app),

  GSC / GA4 / Index → tab tương ứng của 📈 (tab mục này đổi sang `tab_bar` key `gsc-tab`), PageSpeed → ⚡ Tốc độ.

  `tab_bar`: so tên tab theo TÊN GỐC (bỏ " (số)") để tên có số đếm vẫn nhớ tab; chuyển tab từ nơi khác bằng

  `goto(mục, **{"<key>__chuyen": "Tên gốc"})`. Kiểm thử trình duyệt `tests/thu_the_nguon.js`.

- 09/11/2026 – Vị trí TB: `vt_metric()` – vị trí giảm = **↑ lên X bậc (xanh)**, tăng = **↓ tụt X bậc (đỏ)** (người dùng:

  "↓ -2.2" màu xanh khó hiểu). Mọi thẻ vị trí dùng hàm này, không dùng delta_color="inverse" cho vị trí nữa.

- BẪY 09/11: heredoc của Git Bash trong môi trường này nuốt `\\` → viết chuỗi có `\n` / `\2…` qua heredoc Python bị hỏng

  (ra xuống dòng thật / ký tự lạ). Sửa file bằng Edit, hoặc ghi script ra file bằng Write rồi chạy.

- 09/11/2026 – Checklist GEO tháng 10: đã ghi 4 ô trống (gscClicks 38, aiVisits 0, ga4 + gsc → xong). Ô `robots` khác

  (checklist "done" – công cụ "part" do robots.txt chặn CSS/JS Contact Form 7) → hỏi người dùng, chưa ghi.



- 07/11/2026 – Nguồn dữ liệu rõ ràng: `seo/nguon_du_lieu.py` + dải thẻ "Tình trạng dữ liệu" ở 🏠 Tổng quan và 🔍 Quét &

  lịch sử (Quét: tươi ≤ 1 ngày · GSC: "số đủ tới" = ngày cuối − 2, cũ nếu > 1 ngày chưa lấy · GA4: tới hôm qua · PageSpeed

  / Index: cũ nếu > 8 ngày). Báo cáo: `du_lieu.nguon` (bảng nguồn) + `nguon_ngan` (cột "Nguồn dữ liệu" trong danh

  sách, đọc bằng json_extract), Search Console / GA4 tách 2 phần, "Sức khoẻ site" ghi nguồn Quét + PageSpeed. Lịch sử

  quét: cột "Nguồn" → "Ai chạy" (🤖 lịch tự động / 👤 bấm tay) để không lẫn với nguồn dữ liệu. tu_dong.TEN ghi kèm

  nguồn (vd. "Đo tốc độ trang chính (PageSpeed)").

- 07/11/2026 – Báo cáo: số liệu Google CHỈ tính ngày đã đủ số liệu = `ngay_du(last)` = ngày GSC gần nhất − `NGAY_CHUA_DU` (2) (sync dùng dataState=all nên 1–2 ngày cuối có số nhưng thiếu: 06/11 = 13 hiển thị so ~40), kỳ so sánh = ĐÚNG số ngày đó của kỳ trước (`so_voi`) → không báo giảm giả. `trang_thai` tam_tinh khi so_ngay_du < so_ngay (giao diện: "Đang cập nhật" + dòng ngày còn thiếu), ghi đè mỗi sáng; tuần đủ sáng thứ Tư, tháng đủ ngay ngày 3. Báo cáo ngày: GA4 HÔM QUA (bảng ga4_ngay kieu kenh) + GSC ngày đã đủ gần nhất, ghi rõ ngày, so cùng thứ tuần trước. Đã tạo lại báo cáo trên DB thật.

- 07/11/2026 – Lộ trình ②: mục 📑 Báo cáo (menu ngay dưới Tổng quan) – bảng danh sách + lọc Ngày / Tuần / Tháng, đầu

  báo cáo có nhãn loại + Tạm tính / Đã chốt (markdown `:blue-badge[…]`), Việc nên làm (trang EN bị loại – tạm gác),

  GSC + GA4 (sự kiện chính = keyEvents mọi nguồn; tách VI / EN theo trang), trang tăng / giảm, bộ từ khoá, nhóm URL,

  website (bản quét cuối kỳ so bản trước kỳ), index, tốc độ, GEO (tháng), nút tạo Excel. Báo cáo ngày so bản quét cuối

  ngày với bản cuối của NGÀY TRƯỚC. Lần đầu tạo bù: ngày (bản quét ≤ 90 ngày), 8 tuần, các tháng có dữ liệu – bỏ kỳ

  chưa có hiển thị lẫn bản quét. Đã tạo trên DB thật 07/11. Kiểm thử `tests/kiem_thu_bao_cao.py` (11 bộ).

- 07/11/2026 – Đợt 4B: ⚙️ Cài đặt 6 tab (Trang theo dõi · Quy tắc nội dung · Ngưỡng & Google · Quét & tốc độ · Lịch &

  lưu trữ · Sao lưu). `seo/cai_dat.py`: ruamel.yaml round-trip (giữ ghi chú #, kiểu chuỗi, CRLF), chỉ ghi mục ĐÃ ĐỔI,

  đọc lại bằng yaml.safe_load + so giá trị trước khi thay file (ghi file tạm rồi replace), sao lưu vào

  `du-lieu/sao-luu-cai-dat/` (50 bản, tên có micro-giây), khôi phục + xem khác biệt. Lưu ý: dict dạng `{ tu: …, den: … }`

  bị ruamel bỏ khoảng trắng căn cột ở lần ghi đầu (không đổi nghĩa). `SEO_CONFIG` = đường dẫn file cài đặt khác (THỬ

  GIAO DIỆN PHẢI DÙNG BẢN SAO – nút Lưu ghi thật). Đổi giờ lịch: `lich-tu-dong.ps1 cai HH:MM`. Kiểm thử

  `tests/kiem_thu_cai_dat.py` (10 bộ). requirements: `ruamel.yaml==0.19.1`.

- 07/11/2026 – Đợt 4 phần A: tab 🔬 Chuyên sâu (`seo/chuyen_sau.py`, bảng `gsc_tb`, kiểm thử `tests/kiem_thu_chuyen_sau.py`);

  sửa / xoá TỪNG từ khoá trong bộ (`tk.update_keyword`, st.data_editor + ô Xoá, key có số phiên bản để làm mới sau khi lưu)

  và từng URL trong nhóm (`tdu.rename_url`, `chuan_path`). SelectboxColumn hiện "None" cho giá trị trống → dùng nhãn

  "— không đặt —". Thêm tên tiếng Việt cho ~30 quốc gia.

- 07/11/2026 – Bảng có `height` cố định: bấm ⛶ mở rộng Streamlit vẫn giữ chiều cao đó (phải cuộn). Sửa: JS trong app.py

  gắn `data-hdr-fs="1"` lên `stFullScreenFrame` khi position: fixed + CSS cho `stDataFrameResizable` cao `100vh - 60px`.

- 07/11/2026 – Giao diện gọn (người dùng yêu cầu): giải thích cách dùng KHÔNG hiện thành chữ trên trang nữa mà nằm trong

  nút "ⓘ Hướng dẫn" (st.popover) – `huong_dan(text)` / `tieu_de(title, guide, sub)` (nút cạnh tiêu đề trang / tiêu đề phụ

  / đầu tab). Chữ trạng thái (kỳ, số dòng, chưa có dữ liệu) vẫn hiện. Bỏ icon trang trí ở tab, nút, khung mở rộng, tiêu đề;

  GIỮ icon menu trái và icon trạng thái (🔴🟡🔵 ✅ ▲▼). Dòng nhắc dưới bảng rút còn "Bấm vào ô để xem đủ nội dung dòng."

  Khung chi tiết dòng: ô là đường dẫn / URL của site → link mở trang đích (tab mới) + nút "Mở trang ↗" (`trang_url`).

  Viết giao diện mới: theo đúng các quy ước này.

- 07/11/2026 – `tab_bar`: bấm tab lúc được lúc không (cứ 2 lần mất 1) vì `default` của st.tabs lấy từ pref vừa lưu → đổi

  mỗi lần bấm → Streamlit dựng lại widget và nuốt lần bấm sau. Sửa: đọc pref MỘT lần/phiên (`<key>__mac_dinh`), giữ

  default cố định. Quy tắc chung: tham số `default` / `index` của widget không được đổi theo lựa chọn của chính nó.

- 07/11/2026 – diff.compare: khoá so "vấn đề mới/đã hết" bỏ `?ver=…` và "N trang dùng" (`_norm`) – quét tự động #7 báo

  "1 vấn đề mới" chỉ vì hdr-extra.css đổi số phiên bản.

- 06/11/2026 – Đợt 3: ⚡ Tốc độ gộp LẦN ĐO MỚI NHẤT của từng trang × thiết bị (`core.cwv_latest`, `store.cwv_all_results`)

  → đo lại 1 trang không làm mất trang khác; nút đo trang chính / toàn bộ (`core.cwv_all_pages` = trang index được), lọc,

  nút "Đo lại trang này" (cả trong Hồ sơ trang); lịch: việc `cwv_all` lần chạy đầu mỗi tháng (state `cwv_thang`, thay cho

  `cwv` tuần đó; tắt bằng `cwv.do_toan_bo_hang_thang: false`). Search Console theo QUỐC GIA: `seo/thi_truong.py`, bảng

  `gsc_qg` (trang_qg, tk_qg), đồng bộ cùng `google_sync.sync` (dong_bo 'gsc_qg'). Lưu ý: số theo quốc gia chỉ gồm cách tìm

  không ẩn → thấp hơn tổng. 🎯 Từ khoá theo BỘ (`bo_tu_khoa`, `tu_khoa_bo`; danh sách phẳng cũ tự chuyển vào bộ "Chung"),

  mỗi bộ thị trường + mục tiêu, thẻ tóm tắt. 🔗 Theo dõi URL (`seo/theo_doi_url.py`, `nhom_url`, `url_nhom`, nhóm gợi ý).

  Kỳ so sánh rơi vào ngày chưa có dữ liệu GSC → không so (ky_card).

- 06/11/2026 – Đợt 2: 📄 Danh sách URL (15 bộ xem có sẵn theo mã vấn đề / điều kiện, bộ lọc & cột, tải Excel),

  🔎 Hồ sơ trang mới (dán URL / lọc, nhớ trang + tab bằng `tab_bar()` – st.tabs key + on_change="rerun", chỉ vẽ tab đang

  mở; nút "Kiểm tra lại ngay" = quét 1 URL không lưu rồi diff.compare với lần quét), bỏ mục Kiểm tra URL trực tiếp (gộp),

  quét danh sách ≤ 50 URL ở Quét & lịch sử (mode "url", lưu bản), 🕸 Liên kết nội bộ 5 tab + `lien_ket.goi_y()` gợi ý link,

  So sánh 2 lần quét có Trạng thái + Ghi chú (st.data_editor, `seo/ghi_chu_thay_doi.py`, khoá = URL|loại|giá trị sau).

- BẪY: soát giao diện (tests/soat_giao_dien.js) bấm thử pills / tab → lưu vào du-lieu/giao-dien.json (ds_bo_xem, hs_tab,

  lk_tab, trang_dang_xem…). Soát xong đặt lại các khoá này.

- 06/11/2026 – tái cấu trúc Đợt 1 (người dùng duyệt kế hoạch 4 đợt): menu chia nhóm (CSS `nav_css()` – mỗi mục nằm

  trong 1 div con của stRadioGroup), Tổng quan mới (thẻ có ▲▼, Việc cần xử lý theo nhóm, bấm tên → `issue_dialog`),

  🔍 Quét & lịch sử (gộp Lịch sử, xoá nhiều bản), 🧩 Vấn đề, 🌐 VI ↔ EN (hreflang + Kế hoạch bản EN), `seo/van_de.py`

  (phân nhóm + giải thích + chấp nhận/bỏ qua, bảng `van_de_chap_nhan`). Thiếu bản EN/VI không còn là vấn đề

  (`KHONG_TINH`, lọc cả ở checks.run_checks). Đổi tên: Theo trang → Hồ sơ trang, Kiểm tra URL → Kiểm tra URL trực tiếp,

  Thay đổi → So sánh 2 lần quét, Kết quả quét → Kết quả chi tiết. Đợt 2–4 còn chờ (xem kế hoạch trong memory).

- 06/11/2026 – mục 🕸 Liên kết nội bộ (`seo/lien_ket.py`): crawler ghi `link_vi_tri` (noi_dung / phu / menu, hàm

  `_link_zone`), bản đồ vis-network 9.1.9 (jsDelivr, components.html), PageRank có trọng số (nội dung 1 · phụ 0.6 · menu 0.25),

  trang mồ côi / cụt. Bản quét trước #6 không có vị trí link → ước lượng (link trên ≥ 50% trang = menu).

- 06/11/2026 – index hàng loạt (tab Index: dán danh sách URL → `core.google_index_paths`, gộp vào lần index gần nhất, tải

  Excel) + `seo/url_moi.py`: việc hằng ngày `url_moi` của lịch so sitemap với `url_biet`, URL mới kiểm tra ngày 0/3/7/14 tới khi

  index (lần đầu chỉ ghi nhận – đã ghi 56 URL ngày 06/11). Không dùng Indexing API (chỉ cho tin tuyển dụng/livestream, cần quyền

  chủ sở hữu) và không cào google.com.

- 06/11/2026 – kiểm tra index 1 trang (nút trong 🧭 Theo trang → `core.google_index_one`, gộp vào lần index gần nhất, mỗi

  dòng có `kiem_luc`); `google.kiem_index: sitemap` → lịch tuần kiểm tra mọi URL trong sitemap.

- 06/11/2026 – giao diện mới: sáng tối giản + chế độ tối, phông Be Vietnam Pro, thẻ số liệu, menu trái dạng danh sách.

- 05/11/2026 – tạo công cụ, giai đoạn 1. Sửa báo nhầm: `/cdn-cgi/`, pixel noscript, SVG alt trống, trang phân trang.

- 05/11/2026 – giai đoạn 2: schema theo loại, CWV + lịch sử, mục ⚡ Tốc độ, tóm tắt tốc độ ở Tổng quan, Excel CWV.

- 06/11/2026 – 5 tính năng (người dùng duyệt kế hoạch): cấu trúc site (tab Cấu trúc, CSS/JS & link ngoài), VI ↔ EN,

  🧭 Theo trang, 🎯 Từ khoá, 🤖 GEO tháng (tab trong mục Search Console + lịch ngày 3 lưu số liệu).

- 06/11/2026 – soát giao diện (show_table, pills), bộ lọc trang + chọn cột, loại trang/ngôn ngữ, bản quét nguồn/ghi chú/dọn,

  GSC/GA4 lưu theo ngày + kỳ tuỳ ý + so sánh + biểu đồ ngày/tuần/tháng.

- 06/11/2026 – giai đoạn 3 (mã + kiểm thử giả lập, chưa có khoá): google_api.py, google_data.py, mục 📈, lệnh google /

  kiem-index / ket-noi-google, mục `google:` trong cau-hinh.yaml, `SEO_DATA_DIR` / `SEO_ENV_FILE` cho kiểm thử.

