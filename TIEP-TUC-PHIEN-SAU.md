# Tiếp tục phiên sau – công cụ SEO hdrmerge.com



Cập nhật: **11/11/2026**. Đọc file này trước, rồi `AGENTS.md` (cấu trúc, lệnh, bẫy, lịch sử) và

`HUONG-DAN.md` (hướng dẫn cho người dùng).



## ▶ Kế hoạch nâng cấp 9 hạng mục (Ghi chú ngày 11/11/2026)



Người dùng đã xem qua đề xuất cải tiến và bổ sung thêm yêu cầu thực tế về thanh tìm kiếm trong bảng + thu gọn bộ xem có sẵn ở tab `Danh sách URL`. Tổng cộng **9 hạng mục** (chia làm 3 Đợt, **giữ nguyên bố cục 11 mục menu trái**):



- **✅ ĐỢT 1 – ĐÃ HOÀN THÀNH & KIỂM THỬ (11/11/2026)**:

  1. **⚡ Tự cắt bỏ phần domain mặc định khi paste link đầy đủ vào thanh tìm kiếm dạng bảng (`Type to search` của `st.dataframe`)**:

     - Gắn listener `paste` / `input` (capture phase) trong đoạn `<script>` đầu `app.py` (cả bản chính và `D:\HDRM SEO\Tool source code\app.py`), tự động bóc đường dẫn `/...` khi dán link đầy đủ (`https://hdrmerge.com/...`) và cập nhật qua native `HTMLInputElement.prototype.value` setter + `_valueTracker` của React 18 để bảng lọc khớp ngay tức thì với cột `URL`.

  2. **📉 Thu gọn khu vực "Bộ xem có sẵn" trong `🧩 Website › 📄 Danh sách URL`**:

     - Đưa `Bản quét`, `Bộ xem có sẵn` (selectbox hiển thị số lượng) và `Tìm nhanh URL / Title / Meta / H1` lên cùng **1 hàng ngang** gọn gàng.

     - Bên dưới chỉ hiện nút bấm nhanh (`pills`) cho những bộ xem **thực sự có URL (`> 0`)**, ẩn toàn bộ 11 nút `(0)` khỏi mặt trang để không còn chiếm 3 dòng như trước.

  3. **🔍 Tìm kiếm toàn văn trong mã nguồn & nội dung (`seo/tim_ma_nguon.py`, `seo/store.py`, `app.py`)**:

     - Lưu thêm nội dung toàn trang & HTML thô nén `zlib` vào bảng `page_sources` trong `seo.db` (tự động xoá khi dọn bản quét cũ; với các bản quét cũ trước #11 vẫn tìm mượt trên Title, Meta, H1, 150 chữ mở bài, chữ neo, alt ảnh, Schema JSON-LD và danh sách link/ảnh).

     - Khung thu gọn `Tìm trong mã nguồn & nội dung` ngay đầu tab `📄 Danh sách URL`: tìm chữ thường hoặc Regex trên từng phạm vi, lọc trực tiếp bảng URL bên dưới, kèm nút popover **"Lưu thành Quy tắc nội dung tự động"** ghi thẳng vào `cau-hinh.yaml` (có sao lưu tự động).

  4. **🖼️ Kiểm toán SEO Hình ảnh chuyên sâu (`seo/crawler.py`, `seo/checks.py`, `seo/van_de.py`, `seo/excel.py`, `app.py`)**:

     - Ghi nhận thêm `co_kich_thuoc` (`width`/`height` hoặc `aspect-ratio`), `loading`, `fetchpriority`, `trong_main`, `vi_tri_anh` cho từng thẻ `<img>` (bỏ qua `<noscript>` và `.svg`).

     - Thêm 3 mã kiểm tra mới: `anh-lcp-lazy` (🟡 Cảnh báo: ảnh nội dung đầu trang gắn `loading="lazy"` làm chậm LCP), `anh-thieu-kich-thuoc` (🔵 Ghi nhận: ảnh nội dung thiếu `width`/`height` dễ gây nhảy bố cục CLS), `anh-dinh-dang-cu` (🔵 Ghi nhận: ảnh JPG/PNG > 100 KB chưa chuyển sang WebP/AVIF).

     - Trong tab `🧩 Website › Chi tiết kỹ thuật › Ảnh`: thêm cột **`Số trang`** và **`Trang chứa ảnh`** ngay trên bảng ảnh; khi bấm chọn một dòng ảnh bất kỳ, hiển thị khung **Xem trước hình ảnh thật** bên trái kèm **danh sách tất cả các trang chứa ảnh đó** bên phải (có thể bấm mở trực tiếp từng trang).

  5. **🌐 Đồng bộ thanh chọn Đa Website (`seo/du_an.py`) + Chuyển tuỳ chọn Môi trường Local vào `⚙️ Cài đặt`**:

     - Đưa `seo/du_an.py`, khối chọn nhanh `Dự án Website` + nút `➕` ở thanh bên trái và tab `Dự án & Website` trong `⚙️ Cài đặt` về bản chính, giữ nguyên dữ liệu `hdrmerge.com` ở thư mục gốc làm dự án mặc định (`dung_goc: True`).

     - Bỏ nút radio `Môi trường (site thật / Bản local)` khỏi thanh bên trái (`st.sidebar`) và đặt mặc định `sites.local.base = ""` trong `cau-hinh.yaml`; chuyển phần cấu hình & chọn môi trường Local vào trong `⚙️ Cài đặt › Dự án & Website` (chỉ hiện lựa chọn môi trường khi website đó có cấu hình URL bản thử nghiệm Local).



- **✅ ĐỢT 2 – ĐÃ HOÀN THÀNH & KIỂM THỬ (11/11/2026)**:

  6. **📝 Nhật ký tối ưu SEO (SEO Annotations – Tự động + Thủ công & Đánh giá Trước/Sau) (`seo/nhat_ky_seo.py`, `seo/charts.py`, `app.py`)**:

     - Kết hợp **Tự động phát hiện** từ lịch sử các bản quét website (đổi Title, Meta, H1, số từ nội dung, Schema, Canonical) và **Ghi chú thủ công** (lưu bảng `nhat_ky_seo` trong `seo.db`).

     - Đặt trong khung thu gọn `st.expander(..., expanded=False)` (mặc định đóng gọn, chỉ mở khi cần) ở `📈 Search Console & GA4` và `🔎 Hồ sơ trang` (tab `Google` & `Lịch sử thay đổi`).

     - Tự động tính **So sánh hiệu quả Trước vs Sau mốc tối ưu** (7 / 14 / 28 ngày trước vs sau: Lượt nhấp, Hiển thị, Vị trí TB, Sự kiện chính GA4) và vẽ vạch đánh dấu mốc tối ưu trên biểu đồ thời gian.

  7. **🎯 Ma trận Cụm chủ đề – Topic Cluster (`seo/cum_chu_de.py`, `app.py`)**:

     - Thêm tab chính **`Ma trận Cụm chủ đề – Topic Cluster`** trong mục `🔗 Theo dõi URL` để xây dựng các bộ chủ đề theo chiến lược nội dung riêng.

     - Hỗ trợ mượt **30+ bộ chủ đề** bằng **Bảng Tổng quan (Master Table)** + ô chọn tìm nhanh (`Selectbox`) không làm dài trang.

     - Mỗi bộ chủ đề tách rõ 3 thành phần: **📌 Bài Pillar (Trụ cột)**, **📂 URL Danh mục (Category – để riêng, bấm mở thẳng tới danh mục đó)** và **📝 Danh sách bài Cluster (Vệ tinh)** + gắn Bộ từ khoá / Từ khoá riêng.

     - Theo dõi toàn bộ URL, từ khoá, 10 chỉ số GSC + GA4 theo thời gian & biểu đồ xu hướng, đồng thời kiểm tra **Liên kết nội bộ 2 chiều trong cụm** (bài Cluster đã trỏ link về Pillar chưa, anchor text là gì, Pillar/Category có link tới bài Cluster không).

  8. **📉 Phát hiện sớm suy giảm nội dung – Content Decay (`seo/suy_giam.py`, `seo/bao_cao.py`, `app.py`)**:

     - Quét lịch sử Search Console qua **3 chu kỳ liên tiếp** (7 / 14 / 28 ngày mỗi chu kỳ) để phát hiện sớm các trang và từ khoá có xu hướng giảm liên tiếp về lượt nhấp, lượt hiển thị hoặc tụt hạng dần qua 3 kỳ (loại trừ trang cố ý noindex và bài mới đăng < 28 ngày).

     - Hiển thị tại tab riêng **`Suy giảm (Content Decay)`** trong `📈 Search Console & GA4`, đồng thời tự động đẩy cảnh báo vào **`Việc cần làm`**, hiển thị thẻ cảnh báo trên **`🏠 Tổng quan`** và đưa vào mục *Việc nên làm* của **`📑 Báo cáo` (Tuần / Tháng)**.



- **✅ ĐỢT 3 – ĐÃ HOÀN THÀNH & KIỂM THỬ (11/11/2026)**:

  9. **🔔 Tự động gửi thông báo qua Email (SMTP TLS) & Telegram (`seo/thong_bao.py`, `seo/config.py`, `seo/tu_dong.py`, `app.py`)**:

     - **Bảo mật tuyệt đối**: Kết nối trực tiếp từ máy tính người dùng tới `smtp.gmail.com:587` qua chuẩn mã hoá `STARTTLS` bằng **Mật khẩu ứng dụng Google (App Password 16 ký tự)**. Mật khẩu ứng dụng (`SMTP_APP_PASSWORD`) và `TELEGRAM_BOT_TOKEN` chỉ được ghi vào file `.env` trên máy (đã chặn trong `.gitignore`), tuyệt đối không ghi vào `cau-hinh.yaml` hay GitHub.

     - **Tự thiết lập đầy đủ trong `⚙️ Cài đặt › Thông báo Email / Telegram`**:

       + Bật / tắt tự động gửi Email và Telegram độc lập.

       + Chọn chế độ gửi sau khi lịch chạy sáng hoàn tất (`moi_sang`: gửi báo cáo tóm tắt mỗi sáng; `chi_khi_loi`: chỉ gửi khi phát hiện 🔴 Lỗi đỏ mới / thay đổi nghiêm trọng).

       + Quản lý **danh sách nhiều Email người nhận** (bảng thêm/xoá linh hoạt + ô dán nhanh nhiều email cách nhau dấu phẩy, có cột tích **Đang nhận** để bật/tắt từng người nhận và ghi chú Tên/Vai trò như Sếp, Trưởng nhóm SEO).

       + Có nút **`📨 Gửi thử Email ngay`** và **`📲 Gửi thử Telegram ngay`** để kiểm tra kết nối tức thì.

  10. **📄 Xuất Báo cáo ra HTML (xem nhanh) · PDF · Excel & Trình ghép Báo cáo đa trang (`seo/xuat_bao_cao.py`, `app.py`)**:

      - **Xuất nhanh 1-click cho từng Báo cáo Ngày / Tuần / Tháng** ngay trên đầu trang `📑 Báo cáo`: **`🌐 Xuất HTML`** (file `.html` độc lập có sẵn nút `🖨️ In / Lưu PDF` để Sếp mở xem nhanh trên mọi trình duyệt / điện thoại), **`📄 Tạo & Tải PDF`** (in chuẩn A4 qua Chrome/Edge headless), **`📥 Xuất Excel`** và **`📨 Gửi Email`** trực tiếp tới danh sách người nhận.

      - **Trình ghép Báo cáo đa trang (`🧩 Trình ghép Báo cáo đa trang`)**:

        + Ở tất cả các trang chính (`🏠 Tổng quan`, `📈 Search Console & GA4`, `📉 Suy giảm Content Decay`, `🎯 Ma trận Cụm chủ đề – Topic Cluster`, `🔑 Từ khoá`, `🔗 Theo dõi URL`, `🧩 Website`, `⚡ Tốc độ CWV`) đều có nút popover **`📤 Xuất nhanh HTML / PDF · Ghép báo cáo`** để xuất lẻ trang đó hoặc tích đưa vào giỏ ghép báo cáo.

        + Tại đầu trang `📑 Báo cáo`, người dùng có thể chọn bất kỳ tổ hợp nào trong 9 chuyên mục (`CAC_PHAN_GHEP`), chọn kỳ phân tích, đặt tiêu đề riêng & ghi chú *Tóm tắt điều hành (Executive Summary)* để xuất thành **1 bản báo cáo HTML tổng hợp duy nhất**, **1 file PDF chuẩn A4**, **1 file Excel đa sheet**, hoặc bấm **Gửi thẳng qua Email** (đính kèm cả HTML & PDF).



---



## ▶ Tiến độ nâng cấp 10 hạng mục & Đẩy GitHub (10–11/11/2026)



- **✅ ĐỢT 4 – TINH CHỈNH GIAO DIỆN & TỐI ƯU HIỆU NĂNG THEO YÊU CẦU (11/11/2026)**:

  1. **Loại bỏ toàn bộ hệ thống icon cũ (trang trí) – Chuyển sang phong cách tối giản, chuyên nghiệp**:

     - Bỏ các emoji trang trí ở menu trái: `Tổng quan`, `Báo cáo`, `Website`, `Liên kết nội bộ`, `Tốc độ (CWV)`, `Search Console & GA4`, `Từ khoá`, `Theo dõi URL`, `Hồ sơ trang`, `Quét & lịch sử`, `Cài đặt` (chỉ giữ icon trạng thái cần thiết như 🔴🟡🔵, ✅, ▲▼).

     - Bỏ emoji trang trí ở các tab, nhóm vấn đề (`Technical`, `On-page`, `Liên kết`...), tiêu đề báo cáo, thẻ thiết bị (`Điện thoại`, `Máy tính`) và các nút bấm.

     - Thay logo emoji bằng biểu tượng chữ `SEO` phẳng hiện đại, chuyển công tắc Sáng/Tối và chọn dự án sang giao diện phẳng, thanh thoát.

  2. **Đồng nhất vị trí Xuất báo cáo xuống cuối trang**:

     - Bỏ thanh xuất báo cáo đặt lưng chừng dưới tiêu đề trang `Website`.

     - Chuyển `thanh_xuat_nhanh_trang("website", "web-xbc")` xuống chân trang của tất cả các tab `Website`, đồng nhất quy chuẩn hiển thị trên toàn bộ 11 trang: Tiêu đề & Bộ lọc → Nội dung dữ liệu → Nút Xuất báo cáo & Dải trạng thái nguồn dữ liệu ở cuối cùng.

  3. **Tối ưu triệt để hiện tượng giật lag khi chuyển tab (Performance Caching)**:

     - Thêm bộ nhớ đệm `@st.cache_data(show_spinner=False)` cho 4 tác vụ phân tích: `cached_decay` (Content Decay), `cached_phan_tich_cum` (Topic Cluster), `cached_mocs` & `cached_danh_gia_truoc_sau` (Nhật ký SEO).

     - Tốc độ tải lại khi chuyển tab hoặc đổi kỳ lọc giảm từ 200–500ms xuống <1ms, chuyển tab mượt mà ngay tức thì.

  4. **Tạo điểm nhấn thị giác tinh tế (Single-Accent SaaS UI) & Chuẩn hoá bố cục 5 tầng trên toàn bộ các trang**:

     - Giữ nguyên bảng màu đơn sắc trung tính (Slate) kết hợp **1 màu nhấn thương hiệu duy nhất** (`--hdr-accent`: `#2563eb` trên nền sáng / `#60a5fa` trên nền tối), không dùng nhiều màu sặc sỡ.

     - **Thẻ tổng kết (`stMetric`)**: thêm viền đỉnh mảnh `2.5px` (`--hdr-accent-line`) tạo điểm nhấn chuyên nghiệp và hiệu ứng nổi nhẹ khi di chuột; thẻ chỉ số chính (`st-key-card-cs-`) có viền nhấn `3.5px` rõ ràng.

     - **Đồng bộ 100% thanh Tab (`st.tabs` & `segmented_control`)**: chuyển toàn bộ các tab con sang dạng **Segmented Pill Bar** (khung nền xám dịu, nút tab đang chọn nổi khối có bóng đổ nhẹ, ẩn gạch chân đỏ mặc định của Streamlit).

     - **Tiêu đề phân khu & Nhóm (`h2`, `h3`, `.hdr-group b`)**: thêm thanh dọc màu nhấn `3px` bên trái giúp phân tách rõ các phần trên trang.

     - **Khung bộ lọc (`st-key-loc-`, `st-key-card-ky-`) & Khung chi tiết dòng chọn (`st-key-card-row-`)**: đóng khung nền dịu đồng bộ, khung chi tiết dòng bảng có viền trái `3.5px` màu nhấn.

     - **Khôi phục thanh công cụ Phóng to toàn màn hình (`⛶`) cho mọi bảng + Bổ sung phóng to dòng cho bảng `Thay đổi trên trang`**: bỏ thuộc tính `overflow: hidden` trên `[data-testid="stDataFrame"]` để thanh toolbar góc phải trên của mọi bảng (`st.dataframe` và `st.data_editor`) luôn hiện nút Phóng to (`⛶`), Tìm kiếm (`🔍`), Tải CSV (`📥`); đồng thời thêm ô chọn dòng ngay dưới bảng `Thay đổi trên trang` (`So sánh 2 lần quét`) để xem đầy đủ nội dung `Trước / Sau`.

     - **Chuẩn hoá bố cục 5 tầng & chân trang**: căn nút **Xuất báo cáo** khi đứng một mình về sát góc trái gọn gàng, bổ sung dải trạng thái nguồn dữ liệu (`nguon_dong_cuoi`) ở cuối tất cả các trang (`Tổng quan`, `Website`, `Liên kết nội bộ`, `Tốc độ CWV`, `Search Console & GA4`, `Từ khoá`, `Theo dõi URL`, `Hồ sơ trang`, `Quét & lịch sử`).

     - **Hỗ trợ theo dõi nhiều sự kiện chuyển đổi chính GA4 (cách nhau dấu phẩy) & tự động cập nhật chỉ số**:

       + Khi nhập nhiều sự kiện trong `Cài đặt › Dự án & Website` (VD: `cta_click, contact_click, generate_lead`) và bấm **Lưu thông tin Website này**, công cụ tự động đồng bộ lại toàn bộ lịch sử sự kiện từ GA4 (lưu cả tổng gộp `kieu = 'cta'` và chi tiết từng sự kiện `kieu = 'cta_ev'`).

       + Thanh **`Tuỳ chỉnh chỉ số`** trong **`Theo dõi URL`** (cả `Nhóm URL` và `Ma trận Cụm chủ đề – Topic Cluster`) tự động cập nhật: cho phép chọn **`Tổng sự kiện chính (...)`** hoặc từng sự kiện riêng lẻ (**`Sự kiện: cta_click`**, **`Sự kiện: contact_click`**, **`Sự kiện: generate_lead`**) làm chỉ số chính, thẻ xem nhanh 4 ô và cột trong bảng chi tiết.

     - **Phân bổ & chỉnh sửa linh hoạt Từ khoá ↔ Trang đích riêng cho từng bài trong Cụm chủ đề (`seo/cum_chu_de.py`, `app.py`)**:

       + Thay vì gán cứng mọi từ khoá riêng của cụm về Bài Pillar đầu tiên, thêm bảng `cum_tu_khoa` và thuật toán `goi_y_trang_dich_cho_tu_khoa` tự động khớp thông minh từng từ khoá với đúng URL bài Pillar hoặc bài Cluster tương ứng (tự động chuyển đổi cả 4 cụm chủ đề đã tạo trước đó).

       + Ở tab **`Tạo bộ chủ đề mới`**: ngay khi nhập danh sách từ khoá, hiển thị **Bảng phân bổ Trang đích** cho phép xem trước và chọn đổi URL đích (Pillar / Cluster) cho từng từ khoá trước khi tạo.

       + Bổ sung tab **`Từ khoá & Trang đích của cụm`** trong `Quản lý Cụm chủ đề` và khung **`Chỉnh sửa nhanh từ khoá & Trang đích`** ngay dưới bảng từ khoá của cụm: hỗ trợ thêm từ khoá mới, chọn đổi URL đích từng từ bằng menu thả xuống, đổi kiểu khớp, xoá từ khoá hoặc bấm nút **`Tự động khớp lại Trang đích theo tên bài trong cụm`**.

     - **Lưu cố định cột hiển thị bảng Từ khoá · Đóng khung phân nhóm Form · Thêm từ khoá mượt không tải lại trang · 1 từ khoá dẫn tới nhiều Trang đích (`seo/tu_khoa.py`, `seo/cum_chu_de.py`, `seo/onpage.py`, `app.py`, `giao-dien.css`)**:

       + Thêm cột `cot_hien_thi` vào bảng `bo_tu_khoa` và nút popover **`Tuỳ chỉnh cột`** trên từng thẻ bộ từ khoá để lưu vĩnh viễn các cột người dùng muốn hiện/ẩn vào cơ sở dữ liệu (không bị reset khi đổi kỳ hay tải lại trang như nút mắt `👁️` tạm thời của bảng).
       + Thêm thanh **`Tuỳ chỉnh hiển thị (X / Tổng số)`** (`chon_bo_hien_thi`, lưu vào `du-lieu/giao-dien.json`) ngay dưới khung kỳ của trang **`Từ khoá`** và tab **`Theo dõi URL › Nhóm URL`** để chọn lọc hiển thị X / tổng số bộ từ khoá hoặc nhóm URL (có nút `Lưu hiển thị`, `Hiện tất cả`, `Chỉ mục đang sửa`; tự động bật bộ/nhóm mới tạo; giữ nguyên giao diện xem từng bộ của `Ma trận Cụm chủ đề`).
       + Bọc cả các tab `Sửa / xoá bộ`, `Sửa / xoá nhóm`, `Sửa / xoá bộ chủ đề` bằng `@st.fragment` (`rerun_tai_cho()`), bỏ số đếm biến động khỏi `format_func` của các `st.selectbox` quản lý và đồng bộ chéo (`sync_keys` + `on_change`) trong `chon_id_co_nho` để đang làm việc ở bộ/nhóm/chủ đề nào (vd. nhóm `"Version VN"`) thì bấm Lưu hay chuyển tab quản lý đều giữ nguyên đúng mục đó.

       + Đóng khung phân nhóm theo bước (`1`, `2`, `3` với `.hdr-form-head` và `card-form-...`) cho toàn bộ khung **`Quản lý bộ từ khoá`**, **`Quản lý nhóm URL`** và **`Quản lý Cụm chủ đề`**.

       + Bọc khu vực thêm/sửa/xoá từ khoá, nhóm URL và cụm chủ đề bằng `@st.fragment` (`rerun_tai_cho()`) giúp thêm lần lượt từng từ khoá / URL hoặc sửa/lưu ngay tức thì mà không làm tải lại (reload) toàn bộ trang.
       + **Giữ nguyên tuyệt đối Bộ từ khoá / Nhóm URL / Cụm chủ đề / Trang đang làm việc sau khi bấm Thêm hoặc Lưu (`chon_id_co_nho`, `dat_chon_id`, `key=` trên `st.expander` & `st.tabs`)**: Khắc phục triệt để lỗi `st.selectbox` của Streamlit tự nhảy về bộ/nhóm đầu tiên khi nhãn hiển thị trong `format_func` thay đổi số đếm (vd. từ `1 từ` sang `2 từ`, hoặc `2 URL` sang `3 URL`) bằng cách khoá ID đang chọn vào `f"{key}__saved"` / `f"{key}__chuyen"` và đồng bộ `set_value=True` xuống trình duyệt trước mỗi lần vẽ widget.

       + Hỗ trợ chọn cùng lúc nhiều URL đích (`chon_url_multi_co_loc`) và gộp nối thêm trang đích (`merge_trang_dich` trong `seo/tu_khoa.py`, `gop_trang_dich=True` trong `add_keywords_bulk` / `add_cluster_keywords_bulk`): 1 từ khoá có thể dẫn tới nhiều trang đích, thêm lần sau tự động nối thêm URL mới (không bao giờ ghi đè mất URL cũ và chống trùng lặp 100%), đồng thời `cham_bo` (`seo/onpage.py`) chấm điểm On-page riêng cho từng cặp `(từ khoá ↔ từng trang đích)` (tự động importlib.reload module seo/* khi đổi mã nguồn để tránh TypeError trên tiến trình Streamlit đang chạy; không báo nhầm tranh chấp nội bộ giữa các trang đích của cùng 1 từ khoá).

       + **Tuỳ chỉnh chỉ số nhóm cho Bộ từ khoá + Đồng bộ CSS 4 ô chỉ số với Theo dõi URL + Loại bỏ triệt để icon trang trí cũ (`seo/tu_khoa.py`, `app.py`, `giao-dien.css`, `seo/*.py`) (12/11/2026)**:
         * Bổ sung 10 chỉ số nhóm cho mỗi bộ từ khoá (`CHI_SO_BO`: `dat`, `vi_tri`, `clicks`, `impressions`, `ctr`, `top3`, `top10`, `co_so`, `dung_trang`, `onpage_dat`) + lưu cố định `chi_so_chinh` và `chi_so_hien_thi` vào bảng `bo_tu_khoa` (chọn **1 Chỉ số chính** đứng đầu có viền xanh nhấn `card-cs-tk-{id}` + **3 chỉ số xem nhanh** = 4 ô cân đối, đồng thời tự sắp xếp bảng từ khoá theo chỉ số chính và thêm cột `"CTR %"` vào `COT_BANG_TU_KHOA`).
         * Đồng bộ hoàn toàn CSS của 4 ô chỉ số trong `card-bo-`, `card-urlg-` và `card-tc-detail-` (`giao-dien.css`): bo góc `10px`, nền `--hdr-filter`, viền trên nhấn màu `--hdr-accent-line`, chiều cao đồng nhất `min-height: 104px`, kèm huy hiệu `Chỉ số chính: ...` và `X / N từ khoá có số (GSC)` trên thanh tiêu đề bộ.
         * Rà soát và loại bỏ toàn bộ icon trang trí cũ còn sót lại (`🧩`, `👀`, `🛠`, `🔎`, `⚡`, `🎯`, `📈`, `🌍`, `🎉`, `💡`, `📌`, `🏝`, `🧱`, `✨`, `ℹ️`, `⏳`, `⚙️`...) trong `app.py`, `seo/*.py` và dữ liệu lưu đệm `bao_cao` / `ghi_chu_thay_doi.json` (đổi `"👀 Đang theo dõi"` → `"🔵 Đang theo dõi"`, `"🛠 Đã xử lý"` → `"✅ Đã xử lý"`), chỉ giữ lại các icon trạng thái/chức năng (`🔴`, `🟡`, `🔵`, `🟢`, `⚪`, `✅`, `⚠️`, `✗`, `✓`, `▲`, `▼`, `↑`, `↓`, `➕`, `ⓘ`, `⛶`, `↗`) và cờ quốc gia trong `seo/thi_truong.py`.
         * **Tự động đo CWV các trang mới phát hiện ngay sau khi quét buổi sáng (`seo/core.py`, `seo/tu_dong.py`)**: Thêm `cwv_missing_pages("live")` và việc tự động `cwv_moi` ("Đo tốc độ trang mới phát hiện") trong `tu_dong.run()` — ngay sau khi `quet` toàn site xong mỗi sáng, nếu phát hiện có trang index được mới chưa có số đo CWV (hoặc thiếu thiết bị), công cụ tự động đo bổ sung riêng các trang mới đó và gộp thẳng vào bảng CWV (không cần chờ lịch đầu tháng sau hay phải đo lại toàn bộ trang).
         * **Chuẩn hoá sắp xếp tăng/giảm theo giá trị số thực trên bảng Tốc độ (CWV) và toàn bộ các bảng (`app.py`, `seo/excel.py`, `seo/cau_truc.py`) (12/11/2026)**: Nâng cấp `show_table(..., format_map=...)` dùng `pandas.Styler.format` kết hợp kiểu số thực (`int64` / `float64`) cho các cột `Đo lúc` (epoch timestamp), `Điểm hiệu suất`, `LCP`, `CLS`, `TBT`, `FCP`, `TTFB`, `Thời gian TB` (giây), `± nhấp`, `± hiển thị`, `CTR`, `Vị trí TB` và đổi giá trị rỗng từ `""` sang `None` cho `Số H2`, `Số từ`, `Link trỏ tới (vào)`, `Dung lượng (KB)` để khi bấm tiêu đề cột (`↑` / `↓`), bảng luôn sắp xếp chính xác 100% theo giá trị số / thời gian thật (vd. `270 ms > 175 ms > 115 ms > 97 ms > 92 ms > ... > 9 ms > 2 ms` và `1.50 s > 474 ms`) mà vẫn giữ nguyên hiển thị thân thiện (`"97 ms  🟢 Tốt"`, `"1.50 s  🟢 Tốt"`, `"1p 20s"`).
         * **Kiểm tra danh sách Từ khoá truy vấn dẫn tới từng Trang đích trong `Theo dõi URL › Nhóm URL` (`seo/theo_doi_url.py`, `app.py`) (13/11/2026)**: Bổ sung `_agg_queries` và `_tk_rows_for_urls` trong `seo/theo_doi_url.py` để lấy đầy đủ `queries_detail`, `so_tu_khoa`, `top_query` từ GSC (theo đúng kỳ và thị trường của nhóm URL); thêm 3 cột `Số từ khoá (GSC)`, `Từ khoá chính (GSC)`, `Các từ khoá truy vấn (GSC)` vào bảng URL và bảng **Chi tiết từ khoá truy vấn dẫn tới URL trong GSC** bên dưới (tự động lọc riêng từ khoá của URL đang chọn khi bấm vào một dòng URL ở bảng trên, đồng bộ giao diện với tab `Từ khoá`).
         * **Lưu cố định tuỳ chọn hiển thị cột cho mọi bảng trên toàn bộ các tab (`app.py`, `seo/theo_doi_url.py`) (13/11/2026)**: Tích hợp nút popover **`Tuỳ chỉnh cột`** ngay dưới mọi bảng dữ liệu (`show_table`) trên tất cả 11 trang & các tab con (lưu vào `du-lieu/giao-dien.json` khoá `cot_bang` kèm danh sách `known` để khi bật thêm chỉ số mới cột mới tự động hiện mà không mất cấu hình ẩn cột cũ; khi bấm chọn dòng vẫn trả về đầy đủ toàn bộ trường của `full_raw_df`). Đồng thời nâng cấp nút **`Tuỳ chỉnh chỉ số & cột`** trên thẻ nhóm của `Theo dõi URL › Nhóm URL`, `Ma trận Cụm chủ đề` và `Từ khoá` (đồng bộ 2 chiều với bảng SQLite `nhom_url.cot_hien_thi` & `bo_tu_khoa.cot_hien_thi`, cho phép tuỳ chỉnh cả cột bảng chính lẫn bảng chi tiết GSC bên dưới).
         * **Đồng bộ 100% tiếng Việt cho cột `Google ghi` trong báo cáo tình trạng Index (`seo/google_data.py`, `seo/excel.py`, `seo/url_moi.py`) (13/11/2026)**: Bỏ truyền `lang="en"` khi gọi URL Inspection API cho trang `/en/...` (luôn dùng `lang="vi"` vì `languageCode` là ngôn ngữ thông báo giao diện của GSC chứ không phải ngôn ngữ trang đích) và bổ sung từ điển chuẩn hoá `COVERAGE_VI` (`viet_hoa_coverage`) để cả dữ liệu kiểm tra mới lẫn dữ liệu lưu cũ đều hiển thị đồng nhất bằng tiếng Việt.

  5. **Kiểm thử & Đồng bộ kho GitHub**:

     - Toàn bộ 14 bộ kiểm thử tự động đạt 100% (`TẤT CẢ ĐẠT`).

     - Script kiểm tra giao diện (`AppTest`) quét toàn bộ 11 trang navigation + 5 tab con `Website` ở cả **Chế độ Sáng (`LIGHT`)** và **Chế độ Tối (`DARK`)** đạt `0 exceptions`.

     - Đã đồng bộ mã nguồn sạch sang `D:\HDRM SEO\Tool source code` và đẩy lên GitHub (`origin/main`).



- **Kiểm tra phiên chạy tự động sáng Thứ Tư 11/11/2026 (08:48) – ✅ ĐẠT CHUẨN**:

  - Phiên `Quét #11` (64 URL, 0 lỗi, 1 cảnh báo) + đồng bộ Google (`GSC`, `GSC_QG`, `GSC_TB`, `GA4`, `GA4_CTA`, `GA4_TRANG`) chạy thành công (`ma_ket_qua = 0`).

  - Báo cáo **Tuần `02/11 – 08/11`** đã tự động ghi đè và chuyển từ `🟡 Đang cập nhật` sang **`🟢 Đã chốt`** (`58 nhấp (+27) · 287 hiển thị · vị trí 6.8 · 83 sự kiện chính · 1 việc nên làm`).

  - Báo cáo **Ngày `09/11`** cũng đã tự động chuyển sang **`🟢 Đã chốt`**.

- **Đã sao lưu DB trước khi nâng cấp**: `du-lieu/sao-luu-db/seo-truoc-buoc-1-20261110.db`.

- **Bước 1 – Tầng Dữ liệu & Đồng bộ (Mục 3, 6, 8, 9) – ✅ HOÀN THÀNH**:

  - **Mục 3 (`seo/google_sync.py`, `seo/bao_cao.py`)**: Lấy lại 7 ngày gần nhất mỗi lần đồng bộ + ghi nhận ngày đã chốt (`dataState="final"` vào `dong_bo` mã `gsc_chot`). Báo cáo Ngày thống kê đúng ngày hôm qua, Tuần thống kê tuần trước, Tháng thống kê trọn tháng trước (28/30/31 ngày); khi dữ liệu trả chậm giữ trạng thái `tam_tinh` ("Đang cập nhật"), phiên sau hoặc khi bấm đồng bộ thủ công buổi chiều/tối kiểm tra lại đủ số liệu sẽ **ghi đè tại chỗ (`UNIQUE(loai, ky_tu)`)** và chuyển sang `da_chot` ("Đã chốt"), không tạo bản trùng.

  - **Mục 6 (`seo/thi_truong.py`, `seo/tu_khoa.py`)**: Hỗ trợ chọn nhiều quốc gia mục tiêu (`parse_codes`, `join_codes`), tự động phát hiện quốc gia mới có lượt truy vấn từ khoá (`quoc_gia_tu_khoa`, `goi_y_quoc_gia_bo`), gộp chính xác không cộng trùng.

  - **Mục 8 (`seo/tu_khoa.py`)**: Hỗ trợ nhập hàng loạt từ khoá (`parse_keywords_input`, `add_keywords_bulk`) chống trùng lặp 2 lớp; mỗi từ khoá ghi nhận danh sách đầy đủ các URL xếp hạng từ GSC (`pages_detail`, `so_url`) và hỗ trợ nhiều trang đích.

  - **Mục 9 (`seo/google_sync.py`, `seo/theo_doi_url.py`)**: Đồng bộ thêm hành vi theo trang từ GA4 (`kieu = 'trang'`: `sessions`, `engagedSessions`, `userEngagementDuration`); mở rộng 10 chỉ số (`su_kien`, `clicks`, `impressions`, `ctr`, `vi_tri`, `dat`, `thoi_gian_tb`, `phien`, `ty_le_tuong_tac`, `nguoi_bam`), mặc định 4 thẻ xem nhanh + lưu cấu hình tuỳ chỉnh hiển thị giống GA4 (`chi_so_hien_thi`).

- **Bước 2 – Bộ điều khiển Kỳ thời gian, Tìm kiếm URL & Giao diện Từ khoá / URL (Mục 1, 2, 5, 6, 8, 9) – ✅ HOÀN THÀNH**:

  - **Mục 1 (`app.py`, `seo/core.py`)**: Tất cả khung chọn kỳ (`📈 Search Console & GA4`, `🎯 Từ khoá`, `🔗 Theo dõi URL`, `🔎 Hồ sơ trang`) đều hỗ trợ `"Tuỳ chỉnh"` cho cả **Kỳ lấy dữ liệu** và **Kỳ so sánh** (`custom_prev`).

  - **Mục 2 & 5 (`app.py`)**: Thêm `chuan_url_tim` và `chon_url_co_loc` cho phép dán URL đầy đủ (`https://hdrmerge.com/...`), tự chuẩn hoá về đường dẫn, lọc theo **Loại trang (`LOAI`)** và tự gợi ý khớp dữ liệu đã có trên toàn bộ các ô tìm/chọn URL.

  - **Mục 6, 8, 9 trên giao diện (`app.py`)**: Đa quốc gia (`chon_thi_truong_multi`) kèm gợi ý tự động quốc gia mới; ô nhập nhiều từ khoá 1 lúc + bảng chi tiết từ khoá lên nhiều URL trong GSC; 4 thẻ xem nhanh + nút `⚙️ Tuỳ chỉnh chỉ số` cho từng nhóm URL; nút **Đồng bộ Google & Cập nhật** trong `📑 Báo cáo`.

- **Bước 3 – Giao diện Dark/Light mode, Chiều cao đồng nhất, Thu gọn On-page & Popup nhanh Báo cáo (Mục 4, 7, 10) – ✅ HOÀN THÀNH**:

  - **Mục 4 (`app.py`)**: Khối `"Chấm điểm on-page theo từ khoá đích"` ở cuối trang `🎯 Từ khoá` được thu gọn mặc định trong `st.expander(..., expanded=False)`, chỉ mở ra khi cần xem chi tiết.

  - **Mục 7 (`app.py`, `giao-dien.css`)**: Thêm nút công tắc **🌙 Tối / ☀️ Sáng** ngay đầu thanh bên (`sidebar`), lưu trạng thái vào `du-lieu/giao-dien.json` (`che_do_mau`) và đồng bộ `st._config.set_option` (`THEME_LIGHT` / `THEME_DARK`) để bảng `<canvas>` (`st.dataframe`), `:gray-badge` và toàn trang đổi chế độ màu ngay lập tức; đồng thời căn chỉnh các thẻ chỉ số (`stMetric`) và khung thẻ (`.st-key-card-`) trên cùng một hàng có chiều cao bằng nhau (`min-height: 126px`, `height: 100%`, `align-items: stretch`).

  - **Mục 10 (`app.py`, `giao-dien.css`)**: Các thẻ **🔴 Lỗi**, **🟡 Cảnh báo**, **🔵 Ghi nhận** trong trang `📑 Báo cáo` (cả Báo cáo Ngày, Tuần và Tháng) đều bấm được để mở popup xem nhanh (`bc_issues_dialog`) danh sách vấn đề của bản quét kèm bảng chi tiết URL, và có nút chuyển thẳng sang trang báo cáo chi tiết (`🧩 Website › Vấn đề`) đã lọc sẵn đúng bản quét và mức độ (`_goto_pending`).

- **Bản mã nguồn sạch đa dự án (`D:\HDRM SEO\Tool source code`) + Tài liệu PDF + Đẩy GitHub – ✅ HOÀN THÀNH**:

  - Tạo phiên bản độc lập tại `D:\HDRM SEO\Tool source code` và đã đẩy lên kho **Private GitHub**: `https://github.com/hoangviet-skrrrtev-2301/seo-audit-tool` (nhánh `main`, không chứa `.env`, `service-account.json`, `du-lieu/`, `bao-cao/`).

  - Bổ sung module quản lý đa website `seo/du_an.py`: khi mới tải về sẽ hiện **Trình thiết lập nhanh 30 giây** trên màn hình chính; hỗ trợ thêm & chuyển đổi nhiều website ngay trên thanh bên (`🌐 Dự án`) hoặc tab `🌐 Dự án & Website` trong `⚙️ Cài đặt` (mỗi website có cấu hình `cau-hinh.yaml`, cơ sở dữ liệu `seo.db` và thư mục `bao-cao/<ma>/` độc lập).

  - Xuất tài liệu hướng dẫn đầy đủ dạng Markdown (`README.md`, `HUONG-DAN.md`) và bản PDF trình bày chuẩn A4 (`HUONG-DAN-SU-DUNG-CONG-CU-SEO.pdf` tại cả hai thư mục).



## ▶ Bắt đầu phiên sau (nhắc người dùng ngay đầu phiên)



1. **Hỏi nhận xét** phần làm 09/11 (người dùng chưa xem): 5 thẻ "Tình trạng dữ liệu" bấm được; thẻ Vị trí TB

   "↑ lên X bậc" xanh / "↓ tụt X bậc" đỏ; **chấm điểm on-page** (cột On-page + phần "Chấm điểm on-page" cuối 🎯 Từ khoá,

   tab Trang tiếng Việt / Trang EN; tab "Từ khoá đích" ở 🔎 Hồ sơ trang, có ô chấm thử); **Đợt ④** (chỉ số chính

   nhóm URL – mỗi nhóm chọn riêng, sự kiện chính cta_click theo trang khách bấm; công tắc Ngôn ngữ trang ở 🎯 Từ khoá +

   🔗 Theo dõi URL). Hỏi người dùng có muốn bật / tắt mục chấm on-page hay đổi mốc 100 chữ trong ⚙️ Cài đặt không

   (đã đề nghị 09/11, chưa trả lời).

2. **Sáng thứ Tư 11/11**: báo cáo "Tuần 02/11 – 08/11" phải chuyển 🟢 Đã chốt (09/11 đã kiểm: 🟡 Đang cập nhật, 5/7

   ngày, 41 nhấp · 191 hiển thị · vị trí 6.3 · 47 sự kiện chính – đúng). Nếu chưa: xem `du-lieu/tu-dong.jsonl`.

3. **Checklist GEO tháng 10**: ĐÃ ghi 4 ô 09/11. Còn hỏi người dùng ô `robots`: checklist "done", công cụ "part"

   (robots.txt chặn CSS/JS Contact Form 7) – đổi hay giữ?

4. Từ khoá + URL theo dõi hiện là **demo** – người dùng sẽ thay bộ chính thức **khi công cụ hoàn thành** (đã giải thích:

   số hiển thị đổi theo bộ mới, dữ liệu gốc không mất – từ khoá mới hiện ngay lịch sử từ 06/10; báo cáo đã tạo giữ bộ cũ).

5. **Lộ trình 07/11 đã xong hết (②③④)**. **Đang làm: làm lại giao diện 3 đợt** (người dùng duyệt 09/11: "rõ ràng, đỡ

   phức tạp, dễ thao tác cho từng mục; hiện rõ phần quan trọng; phân biệt rõ thành phần; chú thích gọn, xuống dòng;

   đặt lại tên phiên bản so sánh"). Đã chọn: menu gộp ~11 mục · tên bản quét "Hôm nay 09:55 · Bấm tay · Toàn site (#9)"

   · Tổng quan = số kinh doanh + sức khoẻ · 3 đợt duyệt từng đợt.

   - **Đợt A + B + C – XONG 09/11** (người dùng bảo làm tiếp B, C ngay sau A, chưa góp ý chi tiết): menu 11 mục,

     Tổng quan mới, tên bản quét; Quét & lịch sử, 5 tab Website, Tốc độ, Hồ sơ trang, Liên kết; Search Console (7 tab,

     kết nối Google → Cài đặt), Từ khoá, Theo dõi URL, Báo cáo, Cài đặt. **Hỏi nhận xét từng trang**, sửa theo góp ý.

   Sau đó: "Tìm trong mã nguồn", email cảnh báo… Tính năng mới: trình bày kế hoạch + câu hỏi trước.

   **Kế hoạch GitHub (người dùng 09/11, CHƯA làm – chờ vận hành ổn định)**: đưa mã nguồn lên GitHub với hướng dẫn

   đầy đủ cho người mới, **setup theo dõi website mới bất kỳ dễ dàng** → gỡ phần viết cứng cho hdrmerge (phân loại

   trang, cặp VI ↔ EN, thương hiệu schema, nhóm gợi ý, tên lịch Windows, cổng) thành cài đặt; mẫu cấu hình trung tính;

   README từng bước; kiểm `.gitignore` (không đưa `.env`, `service-account.json`, `du-lieu/`, `bao-cao/`).

6. **Để sau (Đợt ③ phần 2)**: "Tìm trong mã nguồn" – người dùng 09/11: tìm ở MỌI NƠI (nội dung, title, meta, schema, cả

   HTML thô) nhưng **chưa cần sớm**. Khi làm: nút trên 📄 Danh sách URL, kết quả lọc danh sách, "Lưu thành quy tắc" →

   ⚙️ Cài đặt › Quy tắc nội dung; crawler phải lưu HTML (nén, vài MB / lần quét, dọn theo bản quét).



## Đợt ③ phần chấm on-page – XONG 09/11



- Lần quét #9 (09/11 09:55, bấm tay qua dòng lệnh) là bản đầu có `mo_bai` + `anchor_noi_bo` (64/64 trang).

- Kết quả thật (bộ demo "Chung"): sky replacement 6/6 · real estate photo editing 3/6 · thay trời ảnh bất động sản 1/6

  (H1 / meta / mở bài / anchor 🟡 – đủ chữ nhưng không liền cụm) · chỉnh màu ảnh nội thất 0/6 (tranh với

  /blog/chinh-mau-anh-noi-that/) · ghép ảnh hdr bất động sản 0/6 (3 bài blog có nguyên cụm trong H1 + title).

  Từ khoá chưa đặt trang đích → chấm trên trang Google đang xếp (11 từ thương hiệu / EN rơi vào /en/, /en/blog/).

- Người dùng mở công cụ từ trước 09/11 → nên tắt cửa sổ đen rồi mở lại `MO-CONG-CU-SEO.bat` để nạp mã mới.



## Trạng thái hiện tại



- Công cụ chạy ổn trên dữ liệu thật: lần quét toàn bộ mới nhất **#9** (09/11 09:55) – 64 URL, 0 lỗi,

  1 cảnh báo (robots.txt chặn CSS/JS của Contact Form 7). 13 bộ kiểm thử đạt (thêm `kiem_thu_onpage.py`,

  `kiem_thu_chi_so_nhom.py`). GA4 `cta_click` theo trang đã lấy về DB thật 09/11 (từ 03/11); 2 nhóm "Trang bán hàng"

  demo đặt chỉ số chính = Sự kiện chính.

- 07/11: thêm ⚙️ Cài đặt có ô nhập, 📑 Báo cáo ngày / tuần / tháng (đã tạo trên dữ liệu thật: ngày 05–07/11, tuần 19/10 +

  26/10, tháng 10), dải Tình trạng dữ liệu 5 nguồn. 11 bộ kiểm thử đạt.

- Kết nối Google đủ: Search Console + GA4 (tài khoản dịch vụ, chỉ xem) và **khoá PageSpeed** trong `.env` (giới hạn chỉ

  PageSpeed API). Search Console có dữ liệu từ 06/10/2026 → so sánh kỳ 28 ngày được từ khoảng 03/12/2026.

- Lịch tự động "HDRMerge SEO - tu dong" đã cài: 8:30 hằng ngày (quét, index URL mới, đồng bộ Google), đầu tuần (GSC 28

  ngày, index mọi URL sitemap, tốc độ 8 trang chính), đầu tháng (tốc độ toàn bộ trang), ngày 3 (báo cáo tháng + số liệu GEO).

- Giao diện luôn Sáng (màu trong `[theme]` của `.streamlit/config.toml`).



## Kế hoạch tái cấu trúc 4 đợt (người dùng duyệt 06/11/2026)



| Đợt | Nội dung | Trạng thái |

|---|---|---|

| 1 | Menu chia nhóm; Tổng quan (▲▼, vấn đề theo Technical / On-page / Liên kết / Đa ngôn ngữ / Quy tắc riêng, popup báo cáo nhanh); Quét & lịch sử; Vấn đề; VI ↔ EN (hreflang + Kế hoạch bản EN – thiếu EN không còn là vấn đề); chấp nhận / bỏ qua vấn đề; luôn Sáng | ✅ |

| 2 | Danh sách URL (15 bộ xem có sẵn); Hồ sơ trang (gộp Kiểm tra URL, dán URL, nhớ trang + tab, Kiểm tra lại ngay); quét danh sách ≤ 50 URL; Liên kết nội bộ 5 tab + gợi ý link; So sánh 2 lần quét có trạng thái + ghi chú | ✅ |

| 3 | Tốc độ: lần đo mới nhất từng trang, đo toàn bộ, đo lại 1 trang, lọc, lịch tháng; GSC theo quốc gia (`gsc_qg`); Từ khoá theo **bộ** (thị trường + mục tiêu); Theo dõi URL theo **nhóm** | ✅ |

| 4 | **Search Console & GA4 xem chuyên sâu – chỉ là TUỲ CHỌN, không hiện mặc định**: tách theo thị trường / thiết bị / VI–EN; từ khoá thương hiệu vs không thương hiệu; trang mang khách thật (GA4 phiên, sự kiện chính) vs trang chỉ có lượt hiển thị. **Cài đặt** có ô nhập (trang chính, trang cố ý noindex, quy tắc, lưu trữ…) thay vì sửa `cau-hinh.yaml` | ✅ 07/11: A tab 🔬 Chuyên sâu · B ⚙️ Cài đặt 6 tab (ruamel.yaml, sao lưu + khôi phục) – chờ người dùng xem B |



## Lộ trình tiếp theo (người dùng duyệt 07/11/2026 – mỗi đợt xong báo xem rồi mới làm đợt sau)



| # | Nội dung | Trạng thái |

|---|---|---|

| ② | **Mục 📑 Báo cáo** (menu ngay dưới 🏠 Tổng quan): bộ lọc Ngày · Tuần · Tháng. **Số liệu Google chỉ tính ngày đã đủ số liệu, so đúng những ngày đó của kỳ trước** (sáng thứ Hai: T2–T6 so T2–T6, "Đang cập nhật" → ghi đè mỗi sáng → "Đã chốt" sáng thứ Tư; tháng chốt ngay ngày 3). Ngày = GA4 hôm qua + GSC ngày gần nhất đã đủ. Ngày = gọn (mới / hỏng so với hôm qua). Tuần (lần chạy đầu tuần) = nhấp / hiển thị / vị trí so tuần trước, từ khoá & URL lên / tụt, vấn đề mới / hết, URL chưa index, tốc độ, "Việc nên làm tuần này". Tháng (ngày 3) = như tuần + GEO + Excel. Lưu thành **ảnh chụp cố định**. Giữ: **ngày 90 ngày (chốt)**, tuần / tháng mãi mãi + giữ bản quét gắn với chúng | ✅ 07/11 – chờ người dùng xem |

| ③ | **Chấm điểm on-page theo từ khoá đích** (cột "On-page" trong 🎯 Từ khoá + tab "Từ khoá đích" trong Hồ sơ trang; H1, meta, 100 chữ đầu, alt, anchor link nội bộ, trang tranh; title CHỈ ghi nhận) + **Tìm trong mã nguồn** (nút trong 📄 Danh sách URL, kết quả lọc danh sách, nút "Lưu thành quy tắc" → Cài đặt; cần lưu văn bản trang khi quét) | ✅ on-page 09/11 (EN tách tab riêng) · ⏸ tìm mã nguồn để sau (người dùng: chưa cần sớm) |

| ④ | **Chỉ số chính cho nhóm URL** (tuỳ chọn: sự kiện chính GA4 / nhấp / top 10 / vị trí) + **công tắc VI / EN / Cả hai** ở thẻ kỳ. EN tạm gác: chỉ ghi nhận, không vào "Việc cần làm" tới khi người dùng báo có kế hoạch EN | ✅ 09/11 – mỗi nhóm chọn riêng; cta_click theo trang khách bấm; công tắc chỉ ở Từ khoá + Theo dõi URL, mặc định Cả hai |



GA4 của người dùng: sự kiện chính **`cta_click`**. Thư viện báo cáo GA4 "Hành Vi Người Dùng": Chuyển đổi (Dùng thử – theo

vị trí nút · Lead – theo form và nguồn · Liên hệ – theo kênh) · Tương tác (Bảng giá – gói được quan tâm · Nội dung – khách

xem gì). API không đọc được Khám phá → công cụ chỉ dựng 3–5 chỉ số chính, GA4 giữ phần đào sâu.



## Việc còn treo (nhắc người dùng khi phù hợp)



0. **Trang mồ côi / cụt** (07/11: 7 mồ côi + 2 cụt, đều trang danh mục / giới thiệu / chính sách / liên hệ): đã gợi ý

   cách sửa – sửa website theo quy trình 7 bước, chờ người dùng yêu cầu.

0. **Dữ liệu theo thiết bị (bảng `gsc_tb`)** chưa có trong DB thật lúc cuối phiên 07/11 – tự có sau lần đồng bộ kế

   tiếp (lịch 8:30 hoặc nút 🔄 Cập nhật từ Google). Đã thử đồng bộ thật trên bản sao: chạy tốt.

1. **Checklist GEO tháng 10** (artifact claude.ai): ĐÃ ghi 4 ô 09/11 (gscClicks 38, aiVisits 0, ga4 + gsc → xong, bản 2).

   Còn ô `robots` khác (checklist done – công cụ part) → hỏi người dùng.

2. **robots.txt** chặn CSS/JS Contact Form 7 → thêm `Allow: /wp-content/plugins/contact-form-7/`. Là thay đổi website →

   phải theo quy trình 7 bước của dự án website (`C:\Users\01633\hdrmerge-local-seo`). Chưa làm.

3. `/blog/ghep-anh-hdr-bat-dong-san/` vẫn "Đã phát hiện – chưa lập chỉ mục" (gần trùng chủ đề với

   `/blog/cach-ghep-anh-hdr-bat-dong-san/`). Không tự gộp / 301 – chỉ gợi ý.

4. Thị trường mục tiêu: người dùng chưa nêu → mỗi bộ từ khoá / nhóm URL tự chọn quốc gia. 18 từ khoá cũ đã nằm ở bộ "Chung".

5. Email cảnh báo (khi làm: gửi MỌI lần chạy, Gmail + mật khẩu ứng dụng qua `.env`) và GitHub (cần `gh`) – người dùng "để sau".

6. Khoá "API key" cũ (chưa giới hạn) trong Google Cloud project `hdrmerge-seo`: đã nhắc người dùng xoá – chưa xác nhận.



## Cách kiểm tra nhanh khi bắt đầu phiên



```

cd C:\Users\01633\hdrmerge-seo-tools

.venv\Scripts\python tests\kiem_thu.py            # 11 bộ kiểm thử – mỗi bộ in "TẤT CẢ ĐẠT"

.venv\Scripts\python seo.py tu-dong --xem          # lịch tự động + lần chạy gần nhất

```

Thử giao diện: chạy server riêng cổng 8502 (không tắt server 8501 của người dùng), dùng bản sao dữ liệu

(`SEO_DATA_DIR`) khi thử thao tác tạo / xoá, và bản sao file cài đặt (`SEO_CONFIG`) khi thử trang Cài đặt, rồi `node tests/soat_giao_dien.js <thư mục> http://localhost:8502 1280`

(và 1440). Soát xong đặt lại các lựa chọn giao diện đã bị lưu (`du-lieu/giao-dien.json`).

