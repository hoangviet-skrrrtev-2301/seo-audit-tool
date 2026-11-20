# Trạng thái phát triển & Ghi chú bàn giao – Công cụ Quản trị SEO

Cập nhật gần nhất: **20/11/2026**

---

## 1. Trạng thái hiện tại

- **Kiến trúc Đa dự án / Multi-Website (`seo/du_an.py`)**: hoạt động ổn định, tự động hiển thị màn hình chào mừng `Thiết lập Website đầu tiên` khi cài đặt trên máy mới, đồng thời cung cấp giao diện quản lý dạng thẻ trực quan tại `⚙️ Cài đặt › Dự án & Website` (thao tác trực tiếp `Mở dự án` · `Sửa` · `Gỡ` độc lập cho từng website).
- **Mã nguồn chuẩn trung lập 100% (Template Edition)**:
  - Toàn bộ giao diện (`app.py`), các mô-đun xử lý (`seo/*.py`), file cấu hình mẫu (`cau-hinh.yaml`, `.env.example`), tài liệu hướng dẫn (`README.md`, `HUONG-DAN.md`, `HUONG-DAN-SU-DUNG-CONG-CU-SEO.pdf`) và 13 bộ kiểm thử (`tests/*.py`) không chứa bất kỳ tên miền riêng, mã tài sản GA4/GSC, đường dẫn máy cá nhân hay gợi ý từ khoá đặc thù nào.
  - Mọi ví dụ, hướng dẫn kết nối Google Cloud / Search Console / GA4 và gợi ý từ khoá tự động thích ứng theo tên miền đang chọn của từng dự án (`ACTIVE_BASE`, `ACTIVE_HOST`).
- **Bộ kiểm thử tự động**: 13/13 bộ kiểm thử thành phần trong `tests/kiem_thu.py` chạy độc lập trên dữ liệu giả lập trung lập (`example.com`), đạt **100% (`TẤT CẢ ĐẠT`)**.

---

## 2. Các nâng cấp đã hoàn thiện gần đây

1. **Tuỳ biến linh hoạt Lịch quét tự động & Tạo/Gửi Báo cáo định kỳ riêng cho từng Dự án Website (`20/11/2026`)**:
   - **Cấu hình `lich_tu_dong:` riêng cho từng dự án trong `cau-hinh.yaml` (`seo/tu_dong.py`, `seo/bao_cao.py`, `seo/du_an.py`, `seo.py`)**:
     + **`mac_dinh` (*Đầy đủ hằng ngày*)**: Quét toàn site, đồng bộ GSC/GA4 & kiểm tra URL mới mỗi sáng; đầu tuần phân tích GSC 28 ngày, kiểm tra Index & đo tốc độ CWV; tự động tạo Báo cáo Ngày / Tuần (chốt Thứ Tư) / Tháng (ngày 3) và gửi thông báo Email/Telegram.
     + **`tuy_chinh` (*Tuỳ chỉnh chi tiết từng việc & tần suất*)**: Chọn tần suất quét (*Hằng ngày*, *Hằng tuần vào thứ chỉ định*, *Các thứ chỉ định trong tuần*, *Hằng tháng theo ngày 1–28*, hoặc *Tắt tự động quét*), chọn phạm vi mỗi lần quét tự động (*Đầy đủ*, *Nhanh cấu trúc bỏ Ảnh & Link ngoài*, hoặc *Chỉ trang chính*), bật/tắt độc lập từng hạng mục (*Đồng bộ GSC/GA4*, *Kiểm tra Index*, *Đo CWV tuần/tháng*) và tuỳ chọn thứ tạo Báo cáo Tuần + ngày tạo Báo cáo Tháng.
     + **`tat` (*Thủ công 100% – chỉ chạy khi bấm tay*)**: Bỏ qua hoàn toàn khi lịch sáng Windows chạy (`due_jobs` trả `[]`, không tự quét và không tự sinh báo cáo định kỳ) — phù hợp cho các dự án chỉ cần Audit ban đầu hoặc kiểm tra theo đợt.
   - **Giao diện cấu hình trực quan (`app.py`)**: Thiết kế mới tab `⚙️ Cài đặt › Lịch & lưu trữ` tách rõ *Giờ chạy tự động chung trên Windows* và *Lịch quét & Báo cáo định kỳ riêng của Website đang mở*; bổ sung ô chọn nhanh chế độ lịch ngay trong hộp thoại Thêm/Sửa Website và hiển thị huy hiệu trạng thái lịch trên thẻ dự án (`Dự án & Website`, `Quét & lịch sử`).
2. **Công tắc bật/tắt `"Tạm gác bản EN"`, Cô lập Cài đặt từng Website, Khởi tạo sạch Website mới & Xử lý 5 lỗi tiềm ẩn đa dự án (`19/11/2026`)**:
   - **Công tắc hai chiều `"Tạm gác bản tiếng Anh (/en/)"` theo từng dự án (`seo/phan_loai.py`, `seo/du_an.py`, `seo/bao_cao.py`, `seo/suy_giam.py`, `seo/geo.py`, `app.py`)**: Bổ sung hàm `tam_gac_en(cfg, run)` và công tắc trực tiếp tại `⚙️ Cài đặt › Dự án & Website` + `Ngưỡng & Google` (cho phép tạm ẩn hoặc đưa đầy đủ các trang `/en/` vào `Search Console › Việc cần làm`, `Suy giảm Content Decay`, `GEO tháng`, `Báo cáo Tuần/Tháng` và `Trình ghép Báo cáo đa trang` bất kỳ lúc nào).
   - **Khởi tạo sạch 100% file `cau-hinh.yaml` khi thêm Website mới (`seo/du_an.py`)**: Khi bấm `+ Thêm Website mới` (`tao_moi` / `_ghi_cau_hinh_du_an(..., khoi_tao_moi=True)`), công cụ tự động làm sạch các trường đặc thù của dự án gốc (`trang_co_y_noindex = []`, `chuyen_huong_bat_buoc = []`, `quy_tac_noi_dung = []`, `cap_vi_en = {}`, `phan_loai_trang = []`, `schema.ten_mong_doi = {"Organization": "", "SoftwareApplication": ""}`, `google.tu_khoa_thuong_hieu = ""` nếu chưa điền) để Website mới luôn bắt đầu với bộ cài đặt trung lập, độc lập hoàn toàn.
   - **Cô lập khoá widget theo từng dự án trên toàn bộ các tab Cài đặt (`app.py`)**: Gắn mã dự án đang mở vào khoá phiên bản widget `cd_ver = f"{_cd_ma}-{cd_ver_num}"` cho tất cả các bảng và ô nhập trong `⚙️ Cài đặt` (*Trang theo dõi*, *Quy tắc nội dung*, *Ngưỡng & Google*, *Quét & tốc độ*, *Lịch & lưu trữ*, *Thông báo Email / Telegram*, *Sao lưu*) và hiển thị rõ dòng trạng thái `"Đang chỉnh cài đặt riêng của: <Tên dự án> (<Domain>)"` ngay đầu trang.
   - **Xử lý triệt để 5 lỗi tiềm ẩn đa dự án / đa ngôn ngữ (`seo/google_api.py`, `seo/du_an.py`, `seo/bao_cao.py`, `seo/theo_doi_url.py`, `seo/google_data.py`, `seo/chuyen_sau.py`, `seo/core.py`, `seo/store.py`, `seo/excel.py`, `app.py`)**:
     + Chặn rò rỉ `GA4_PROPERTY_ID` & `GSC_SITE_URL` từ `.env` sang các Website phụ (`_allow_env_property_fallback()` chỉ dùng `.env` làm dự phòng cho dự án gốc `dung_goc=True`, đồng thời hiển thị rõ mã GA4 `.env` trên thẻ dự án gốc).
     + Sửa bộ lọc JS `shouldStripInput` trong `app.py` để không cắt nhầm tên miền khi người dùng nhập `https://.../` vào ô `Thuộc tính Search Console (GSC_SITE_URL)` hoặc ô `Tìm trong mã nguồn`.
     + Kiểm tra cú pháp Regex cho `Từ khoá thương hiệu` ngay khi tạo/sửa dự án (`_kiem_tra_regex_thuong_hieu`) và bọc an toàn `re.error` trong phân tích GSC.
     + Giữ đầy đủ *Việc nên làm* trong Báo cáo Tuần / Tháng (`_viec_nen_lam`) và nhóm gợi ý (`tao_goi_y`) cho dự án thuần Tiếng Anh (`en`), đồng thời giữ nguyên quy tắc tạm gác bản EN cho dự án song ngữ (`vi_en`).
     + Bọc toàn bộ `@st.fragment` qua `@fragment_du_an` (`kich_hoat(..., ghi_file=False)`) để an toàn khi mở song song nhiều tab trình duyệt, thêm `parents=True` cho mọi lệnh `.mkdir()` và đồng bộ chế độ màu Sáng/Tối xuyên suốt các dự án.
2. **Duyệt mượt Thanh chọn Trang/URL trên mọi khối, Hỗ trợ Website 1 ngôn ngữ & Đa thị trường (US+AU), Tái sử dụng Quét nhanh cấu trúc, Quản lý Đa Website & Thẻ Google Báo cáo Ngày (`18/11/2026`)**:
   - **Duyệt mượt toàn bộ Thanh chọn Trang / URL (`app.py`, `giao-dien.css`)**: Khoá cố định URL đang chọn và các ô lọc đi kèm khi chuyển tab/trang (`chon_id_co_nho(..., nav_step=True)`, `chon_url_co_loc()`, `nho_widget()`/`luu_widget()`); tự động cuộn và đặt con trỏ sáng (highlight cursor) đúng dòng URL đang chọn khi mở menu thả xuống BaseWeb để thao tác `Enter + Down` liên hoàn không bao giờ bị nhảy về dòng đầu; tích hợp bộ đếm vị trí `X / N`, hai nút điều hướng `◀ / ▶` và phím tắt `Alt + ↑ / ↓` trên mọi khối làm việc (`Hồ sơ trang`, `Tốc độ CWV`, `Search Console › Trang & từ khoá`, `Theo dõi URL`, `Website › Schema`, `So sánh 2 lần quét`, `Từ khoá`).
   - **Hỗ trợ trọn vẹn Website 1 ngôn ngữ (Thuần Anh / Thuần Việt) & Đa vùng cùng ngôn ngữ như Mỹ + Úc (`seo/phan_loai.py`, `seo/checks.py`, `seo/schema_check.py`, `seo/vi_en.py`, `seo/google_data.py`, `seo/suy_giam.py`, `seo/geo.py`, `seo/du_an.py`, `app.py`)**: Bổ sung `che_do_ngon_ngu()` tự động nhận diện `vi_en` / `vi` / `en` (hoặc chọn `ngon_ngu_site` khi thiết lập dự án); loại bỏ hoàn toàn cảnh báo giả `lang-sai`, `schema-ngon-ngu` và `vien-thieu-en` trên website thuần Tiếng Anh (`en-US`/`en-AU`) hoặc thuần Tiếng Việt; loại trừ các cặp trang đối ứng `hreflang` đa vùng (`en-us` ↔ `en-au`) khỏi cảnh báo nhầm `Tranh từ khoá`; tự động đưa 100% trang tiếng Anh vào `GEO tháng` & `Content Decay` và tự ẩn các nút lọc `VI / EN` thừa khi website chỉ có 1 ngôn ngữ.
   - **Chế độ `"Quét nhanh cấu trúc & nội dung (bỏ Ảnh & Link ngoài)"` tái sử dụng mọi lúc (`app.py`)**: Cập nhật nhãn và mô tả rõ ràng để người dùng sử dụng linh hoạt cả cho lần quét đầu tiên trên site lớn lẫn mọi đợt rà soát nhanh HTML, On-page, Schema, Link nội bộ & lỗi 404 sau khi đăng bài/sửa cấu trúc (vẫn có nút `Quét bổ sung` bất kỳ lúc nào).
   - **Quản lý Đa Website dễ thao tác (`seo/du_an.py`, `app.py`, `giao-dien.css`)**: Thiết kế lại tab `⚙️ Cài đặt › Dự án & Website` thành danh sách thẻ dự án trực quan (kèm số bản quét, ngày quét gần nhất, dung lượng DB) và 3 nút thao tác trực tiếp ngay trên mỗi thẻ (`Mở dự án` · `Sửa` · `Gỡ` qua hộp thoại độc lập); tự động mở màn hình chào mừng thiết lập 30 giây khi cài trên máy mới chưa có dự án nào.
   - **Tuỳ chọn phạm vi khi Quét & Quét bổ sung sau (`seo/crawler.py`, `seo/store.py`, `seo/core.py`, `seo.py`, `app.py`)**: Hỗ trợ chọn nhanh chế độ **`Nhanh cho lần đầu (bỏ Ảnh & Link ngoài)`** (mặc định chọn sẵn cho lần quét đầu tiên) hoặc tuỳ chỉnh từng phần (`Ảnh`, `CSS/JS`, `Link ngoài`), lưu cờ `da_quet` và cho phép bấm **`Quét bổ sung ngay`** bất kỳ lúc nào trực tiếp vào đúng bản quét đã lưu mà không cần tải lại các trang HTML (bảo toàn 100% dữ liệu và cảnh báo quy tắc nội dung từ `page_sources`).
   - **Thẻ Số liệu Google trong Báo cáo Ngày (`app.py`, `seo/xuat_bao_cao.py`, `giao-dien.css`)**: Hiển thị thành 2 thẻ song song hiện đại (`GA4` & `Search Console`) kèm huy hiệu trạng thái nguồn, 2 ô chỉ số lớn mỗi thẻ và huy hiệu biến động `▲ / ▼` màu ngữ nghĩa so với cùng thứ tuần trước.
   - **Khắc phục triệt để lỗi chuyển dự án (`StreamlitWidgetAlreadyInstantiatedError`) & nạp lại module khi F5 (`ImportError`) (`app.py`, `seo/du_an.py`, `tests/kiem_thu.py`)**: Chuyển xử lý chọn dự án ở thanh bên sang `on_change` callback và xử lý chuyển/thêm/xoá dự án qua `_pending_du_an` ngay đầu phiên trước khi tạo widget (kèm đồng bộ lại `CONFIG_PATH`, `REPORT_DIR`); đồng thời đưa khối tự động reload các module `seo.*` trong `sys.modules` lên trước mọi câu lệnh `from seo... import ...` để khi người dùng `git pull` lúc đang mở công cụ, bấm F5 nhận ngay bản mới mà không lỗi.
2. **Tự động cập nhật bù GA4 cho Báo cáo Ngày, chuẩn hoá số nguyên bảng & biểu đồ Cụm chủ đề theo Quốc gia (`17/11/2026`)**:
   - **Tự động bù GA4 & ghi rõ ngày dữ liệu (`seo/bao_cao.py`, `app.py`)**: Khi dữ liệu GA4 của ngày liền trước về trễ sau thời điểm GSC đã chốt, công cụ tự động phát hiện dữ liệu mới trong `ga4_ngay` và ghi đè bổ sung tại chỗ (chuyển `⚪ Chưa có` → `🟢 Đủ`); đổi câu ghi chú cứng `"hôm qua"` sang ghi rõ ngày dữ liệu thực tế (`ngày DD/MM`).
   - **Chuẩn hoá số nguyên cột đếm từ khoá GSC & các bảng có `format_map` (`app.py`)**: Cột `"Số từ khoá (GSC)"` và `"Số URL (GSC)"` hiển thị số nguyên chuẩn (`0, 1, 2...`), đồng thời `show_table` tự động định dạng các cột `float` chưa khai báo trong `format_map` để `pandas.Styler` không sinh chuỗi thập phân `.000000`.
   - **Biểu đồ xu hướng Cụm chủ đề khi lọc Quốc gia (`seo/cum_chu_de.py`)**: Truy vấn đúng `kieu = 'trang_qg'` trong bảng `gsc_qg` (gộp cả URL có `#fragment`).
   - **Nhãn lịch sử sao lưu & bảng Link yếu (`app.py`)**: Bổ sung ánh xạ tiếng Việt cho `"thong-bao"` (`Thông báo Email / Telegram`), `"them-quy-tac-nhanh"` (`Thêm quy tắc nhanh`), chuẩn hoá nhãn `"trước khi khôi phục"`, và loại trừ các URL phân trang (`/page/2/`, `/page/3/`...) khỏi bảng `"Trang chỉ có 1–2 link trong nội dung trỏ tới"` ở trang `Liên kết nội bộ`.
   - **Hệ thống Kiểm toán & Tối ưu GEO độc lập 100% (`seo/geo.py`, `seo/store.py`, `app.py`)**: Tự động chấm Điểm sẵn sàng GEO (`0–100`) cấp website (8 hạng mục: `/llms.txt`, 8 AI Bots trong `/robots.txt`, Entity Schema, E-E-A-T bài viết, mở bài trả lời trực tiếp, cấu trúc `H1`/`H2`, độ phủ Index, ngữ cảnh liên kết nội bộ) và chấm điểm từng trang kèm gợi ý tối ưu GEO cụ thể; hỗ trợ kiểm tra trực tiếp `/robots.txt` & `/llms.txt` và tự động sinh bản mẫu `/llms.txt` chuẩn Markdown cho mọi dự án website.
   - **Phân loại Loại trang thông minh 2 lớp cho mọi cấu trúc Website (`seo/phan_loai.py`, `seo/crawler.py`, `seo/cai_dat.py`, `app.py`)**: Nhận diện tự động qua cả đường dẫn URL mở rộng, tín hiệu Schema JSON-LD (`BlogPosting`, `CollectionPage`, `Product`/`SoftwareApplication`...) và nguồn Sitemap con (`post-sitemap.xml`, `product-sitemap.xml`, `category-sitemap.xml`) — hoạt động chính xác ngay cả trên các website dùng URL phẳng `/%postname%/`; kèm bảng tuỳ chọn `Quy tắc phân loại trang riêng` trong `⚙️ Cài đặt › Trang theo dõi`.
   - **Chuẩn hoá phân vùng vị trí link nội bộ & cô lập bộ nhớ đệm Đa dự án (`seo/crawler.py`, `seo/geo.py`, `seo/phan_loai.py`, `seo/xuat_bao_cao.py`, `app.py`)**: Xếp các link nằm ngoài `<main>`/`<article>`/`[role="main"]` (như nút liên hệ nổi FAB, popup toàn trang, thanh nổi đặt trực tiếp dưới `<body>`) vào vùng `"menu"` thay vì `"noi_dung"` (vẫn tự động fallback `"noi_dung"` cho các website không dùng thẻ `<main>`/`<article>`), đồng thời nhận diện chuẩn các khối phụ (`related`, `post-nav`, `toc`, `author-box`, `share`, `pagination`) vào vùng `"phu"`; bọc `_cache_theo_du_an` giữ nguyên `.clear()` và tách biệt bộ nhớ đệm `@st.cache_data` theo từng dự án; loại trừ trang Chính sách/Liên hệ khỏi cảnh báo Trang cụt trong Kiểm toán GEO.
2. **Lưu cố định tuỳ chọn hiển thị cột cho mọi bảng (`13/11/2026`)**:
   - Mọi bảng dữ liệu trên toàn bộ 11 phân mục (`show_table`) có thanh thu gọn **"⚙️ Tuỳ chọn cột hiển thị"** cho phép ẩn/hiện cột và lưu vĩnh viễn theo từng dự án (`du-lieu/.../tuy_chon_bang.json`), không bị mất cấu hình khi tải lại trang hoặc mở phiên làm việc mới.
   - Đồng bộ khung **"⚙️ Tuỳ chỉnh chỉ số & cột"** cho cả `Theo dõi URL`, `Ma trận Cụm chủ đề` và `Từ khoá`.
2. **Chi tiết từ khoá truy vấn GSC dẫn tới từng URL trong Nhóm URL (`13/11/2026`)**:
   - Bổ sung chỉ số từ khoá chính, số từ khoá hiển thị (GSC) và bảng chi tiết các truy vấn tìm kiếm thực tế dẫn khách tới từng URL trong mục `🔗 Theo dõi URL`.
3. **Đồng bộ 100% tiếng Việt cho Báo cáo Tình trạng Index (`13/11/2026`)**:
   - Gọi URL Inspection API với `languageCode: "vi"` và bổ sung bộ từ điển chuẩn hoá `COVERAGE_VI` (`viet_hoa_coverage()`) trong `seo/google_data.py` để cột `Google ghi` luôn hiển thị thống nhất bằng tiếng Việt trên giao diện, báo cáo và file Excel xuất ra.
4. **Chuẩn hoá sắp xếp kiểu số (`Numeric Sort`) trên toàn giao diện (`12/11/2026`)**:
   - Toàn bộ cột điểm số, phần trăm, mili-giây/giây (CWV), lượt nhấp, hiển thị, vị trí, CTR và chênh lệch kỳ giữ nguyên kiểu số thực tế kèm `NumberColumn`, đảm bảo bấm tiêu đề cột sắp xếp chính xác tuyệt đối.
5. **Tự động đo tốc độ CWV cho các URL mới phát hiện sau phiên quét sáng (`12/11/2026`)**:
   - Sau mỗi lượt quét tự động buổi sáng, các trang mới có cho phép lập chỉ mục chưa từng có dữ liệu tốc độ sẽ được tự động đo CWV bổ sung ngay.
6. **Báo cáo Đa trang, Phát hiện Suy giảm Nội dung (Content Decay), Nhật ký Tối ưu SEO & Thông báo Email/Telegram**:
   - Xuất báo cáo nhanh ra HTML xem trực tiếp, PDF chuẩn A4, Excel đa sheet hoặc ghép tuỳ chọn nhiều phân mục thành 1 báo cáo tổng hợp duy nhất (`seo/xuat_bao_cao.py`).
   - Theo dõi suy giảm qua 3 chu kỳ liên tiếp (`seo/suy_giam.py`), nhật ký tối ưu Trước/Sau (`seo/nhat_ky_seo.py`) và gửi cảnh báo tự động qua SMTP STARTTLS / Telegram (`seo/thong_bao.py`).

---

## 3. Quy trình kiểm tra trước khi cập nhật GitHub

1. Chạy bộ kiểm thử tự động:
   ```powershell
   $env:PYTHONUTF8=1
   .\.venv\Scripts\python.exe tests\kiem_thu.py
   ```
2. Kiểm tra `git status` đảm bảo không có file khoá (`.env`, `service-account*.json`) hoặc thư mục dữ liệu chạy thử (`du-lieu/`, `bao-cao/`).
3. Đảm bảo mọi hướng dẫn, placeholder và dữ liệu kiểm thử giữ nguyên tính trung lập cho bản mã nguồn chuẩn.
