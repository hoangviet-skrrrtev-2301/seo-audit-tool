# 📘 Cẩm nang Toàn diện: Setup, Cài đặt API, Vận hành & Tính năng Công cụ SEO

Tài liệu này tóm tắt đầy đủ quy trình cài đặt cho dự án mới, cách kết nối Google API, cơ chế vận hành định kỳ và hướng dẫn khai thác toàn bộ 11 phân mục của công cụ.

---

## PHẦN 1. HƯỚNG DẪN SETUP DỰ ÁN MỚI & CHUYỂN ĐỔI NHIỀU WEBSITE

### 1.1. Cài đặt lần đầu khi mới tải từ GitHub về máy
1. Cài đặt **Python 3.11+** từ [python.org](https://www.python.org/downloads/) (nhớ đánh dấu ô **"Add python.exe to PATH"** ở màn hình đầu tiên).
2. *(Khuyên dùng)* Cài đặt **Google Chrome** và **Node.js LTS** từ [nodejs.org](https://nodejs.org/) để công cụ có thể đo tốc độ bằng Lighthouse ngay trên máy khi chưa có PageSpeed API Key.
3. Trong thư mục công cụ, bấm đúp **`CAI-DAT.bat`** (chờ 1–3 phút để công cụ tự tạo `.venv` và tải thư viện).
4. Bấm đúp **`MO-CONG-CU-SEO.bat`** → trình duyệt tự mở tại địa chỉ `http://localhost:8501`.

### 1.2. Thiết lập Website đầu tiên (30 giây trên giao diện)
Khi mới tải về, công cụ chưa gắn với bất kỳ website nào và sẽ hiện màn hình **🚀 Thiết lập Website đầu tiên**:
- **Tên dự án / Thương hiệu**: Tên ngắn gọn dễ nhớ (VD: `Website Công ty`, `Cửa hàng Trực tuyến`).
- **URL trang chủ (Domain chính)**: Điền URL đầy đủ (VD: `https://ten-mien-cua-ban.com`).
- **Thuộc tính Search Console (`GSC_SITE_URL`)**:
  - Nếu trong Google Search Console bạn xác minh theo **Tiền tố URL (URL Prefix)** → để trống (công cụ tự điền `https://ten-mien-cua-ban.com/`) hoặc dán đúng URL có dấu `/` ở cuối.
  - Nếu xác minh theo **Miền (Domain Property)** → điền dạng `sc-domain:ten-mien-cua-ban.com`.
- **Mã thuộc tính GA4 (`GA4_PROPERTY_ID`)**: Dãy số lấy tại **GA4 › Quản trị › Chi tiết thuộc tính** (ví dụ `412345678`, không phải mã đo lường `G-XXXXXXXX`).
- **Sự kiện chuyển đổi chính GA4**: Mặc định là `cta_click` (bạn có thể đổi thành `purchase`, `generate_lead`, `sign_up`... tuỳ theo sự kiện chính của dự án).
- **Từ khoá thương hiệu (Regex)**: Điền các biến thể tên thương hiệu ngăn cách bằng dấu `|` (VD: `tencongty|ten\s*cong\s*ty`) để công cụ tách riêng lưu lượng thương hiệu vs không thương hiệu, và không báo nhầm "CTR thấp" hay "Tranh từ khoá" cho từ khoá thương hiệu.
- **Các trang quan trọng cần ưu tiên theo dõi**: Mỗi dòng 1 đường dẫn (VD: `/`, `/san-pham/`, `/bang-gia/`, `/lien-he/`).

### 1.3. Thêm và chuyển đổi giữa nhiều Website trên cùng công cụ
Bạn có thể dùng **1 bộ công cụ duy nhất** để theo dõi nhiều website độc lập:
- **Thêm website mới**: Bấm nút **`➕`** ngay cạnh ô **Dự án Website** ở góc trên thanh bên trái (hoặc vào **⚙️ Cài đặt › tab Dự án & Website › ➕ Thêm Website / Dự án mới**).
- **Chuyển đổi giữa các website**: Chọn website trong ô **Dự án Website** ở góc trên thanh bên trái.
- **Dữ liệu tách biệt 100%**: Mỗi dự án `<mã>` có thư mục riêng tại `du-lieu/du-an/<mã>/`:
  - `cau-hinh.yaml`: Cấu hình trang chính, trang cố ý noindex, chuyển hướng 301, quy tắc nội dung riêng.
  - `seo.db`: Cơ sở dữ liệu SQLite riêng (lịch sử quét, số liệu GSC/GA4 theo ngày, bộ từ khoá, nhóm URL, báo cáo Ngày/Tuần/Tháng).
  - `bao-cao/<mã>/`: Thư mục xuất file Excel riêng.

---

## PHẦN 2. HƯỚNG DẪN CÀI ĐẶT API GOOGLE (SEARCH CONSOLE, GA4, PAGESPEED)

Công cụ kết nối với Google ở chế độ **Chỉ đọc (Read-only)** thông qua **Tài khoản dịch vụ (Service Account)**. Bạn chỉ cần tạo **1 file `service-account.json` duy nhất trên máy** và cấp quyền xem cho email của tài khoản dịch vụ đó trên các website bạn quản lý.

### Bước A: Tạo Dự án (Project) & Bật 3 API trên Google Cloud (Miễn phí)
1. Truy cập [Google Cloud Console](https://console.cloud.google.com/) → tạo một Project mới (ví dụ: `seo-monitor-tool`).
2. Vào **APIs & Services → Library**, tìm và bấm **Enable (Bật)** cho 3 API sau:
   - **Google Search Console API** (lấy từ khoá, lượt nhấp, hiển thị, vị trí & kiểm tra Index thật).
   - **Google Analytics Data API** (lấy phiên truy cập, thời gian tương tác, sự kiện chuyển đổi chính, lưu lượng từ AI).
   - **PageSpeed Insights API** (đo tốc độ Core Web Vitals kèm dữ liệu người dùng thật CrUX).

### Bước B: Tạo Khoá Tài khoản dịch vụ (`service-account.json`)
1. Trong Google Cloud Console, vào **IAM & Admin → Service Accounts → + Create service account**.
2. Đặt tên `seo-reader` → bấm **Create and Continue** → bấm **Done**.
3. Bấm vào dòng tài khoản vừa tạo (có dạng `seo-reader@...iam.gserviceaccount.com`) → chuyển sang tab **Keys**.
4. Bấm **Add key → Create new key → chọn JSON → Create**. Máy sẽ tải về 1 file `.json`.
5. Đổi tên file vừa tải về thành **`service-account.json`** và chép vào thư mục gốc của công cụ (cùng chỗ với `app.py`).
   *(Lưu ý: Windows thường ẩn đuôi `.json`, nên khi đổi tên chỉ gõ `service-account` nếu máy đã ẩn đuôi để tránh thành `service-account.json.json`).*

### Bước C: Tạo PageSpeed API Key (Tuỳ chọn nhưng khuyên dùng)
1. Trong Google Cloud Console, vào **APIs & Services → Credentials → + Create credentials → API key**.
2. Sao chép mã khoá vừa tạo (dạng `AIzaSy...`).
3. *(Khuyên dùng để bảo mật)* Bấm vào API key đó → mục **API restrictions** chọn **Restrict key** → chỉ tích chọn **PageSpeed Insights API** → **Save**.

### Bước D: Khai báo file `.env`
1. Sao chép file `.env.example` thành `.env` (hoặc mở `.env` bằng Notepad) và điền:
   ```env
   PAGESPEED_API_KEY=AIzaSy...
   GOOGLE_SERVICE_ACCOUNT_FILE=service-account.json
   ```
2. Riêng `GSC_SITE_URL` và `GA4_PROPERTY_ID`, bạn có thể điền trực tiếp cho từng Website ngay trên giao diện ở mục **⚙️ Cài đặt › Dự án & Website** (hoặc điền giá trị mặc định vào `.env`).

### Bước E: Cấp quyền "Chỉ xem" cho email Service Account trên từng Website
Lấy địa chỉ email `seo-reader@...iam.gserviceaccount.com` và cấp quyền trên mỗi dự án website:
1. **Trên Google Search Console**:
   - Chọn thuộc tính website → **Cài đặt (Settings) → Người dùng và quyền (Users and permissions) → Thêm người dùng (Add user)**.
   - Dán email Service Account, chọn quyền **Bị hạn chế (Restricted)** (hoặc Đầy đủ).
2. **Trên Google Analytics 4 (GA4)**:
   - Vào **Quản trị (Admin) → Quản lý quyền truy cập vào thuộc tính (Property access management) → bấm dấu `+` → Thêm người dùng**.
   - Dán email Service Account, chọn vai trò **Người xem (Viewer)** → **Thêm**.
3. Mở công cụ → vào **⚙️ Cài đặt › Kết nối Google** → bấm **Kiểm tra kết nối**. Nếu cả Search Console và GA4 đều hiện dấu tích xanh `✓` là hoàn tất!

---

## PHẦN 3. HƯỚNG DẪN VẬN HÀNH ĐỊNH KỲ & CƠ CHẾ ĐỒNG BỘ SỐ LIỆU

### 3.1. Cài đặt Lịch chạy tự động mỗi sáng (`08:30`)
- Bấm đúp **`CAI-LICH-TU-DONG.bat`** (muốn gỡ lịch thì chạy `GO-LICH-TU-DONG.bat`).
- Công cụ sẽ đăng ký tác vụ `SEO Tool - tu dong` trong Windows Task Scheduler, chạy ngầm (`pythonw`, không bật cửa sổ đen) mỗi sáng lúc `08:30` (nếu `08:30` máy đang tắt thì Windows tự chạy bù ngay khi bạn bật máy):
  - **Mỗi ngày**: Quét toàn bộ website + kiểm tra Index các URL mới đăng + đồng bộ số liệu Search Console & GA4 mới nhất + cập nhật Báo cáo Ngày / Tuần / Tháng.
  - **Đầu mỗi tuần (Thứ Hai)**: Kiểm tra Index toàn bộ URL trong sitemap + đo tốc độ CWV các trang chính.
  - **Đầu mỗi tháng**: Đo tốc độ CWV toàn bộ các trang index được trên site; từ ngày 03 hằng tháng tự động tổng hợp Báo cáo Tháng trước & số liệu GEO.
- Nếu bạn theo dõi **nhiều website**, lịch tự động sẽ lần lượt chạy cho tất cả các website đã thiết lập trong công cụ.

### 3.2. Cơ chế xử lý dữ liệu Google trả chậm (`Đang cập nhật` → `Đã chốt`)
Google Search Console thường trả dữ liệu chậm **2–3 ngày** (1–2 ngày gần nhất có thể đã có số sơ bộ nhưng chưa đủ). Để đảm bảo báo cáo luôn chính xác tuyệt đối:
1. **Quy tắc tính kỳ báo cáo**:
   - **Báo cáo Ngày**: Thống kê dữ liệu của **ngày hôm qua** (`ngày báo cáo − 1`).
   - **Báo cáo Tuần**: Thống kê trọn **tuần liền trước** (Thứ Hai → Chủ nhật).
   - **Báo cáo Tháng**: Thống kê trọn **tháng liền trước** (28/30/31 ngày).
   - Chỉ cộng những ngày **đã đủ số liệu chốt** từ Google, và khi so sánh với kỳ trước (`▲/▼`) cũng chỉ so với **đúng số ngày tương ứng** của kỳ trước.
2. **Tự động ghi đè tại chỗ – không tạo phiên bản trùng**:
   - Khi kỳ báo cáo còn ngày chưa chốt hết số liệu từ GSC/GA4, báo cáo được gắn nhãn **`🟡 Đang cập nhật`**.
   - Mỗi lần đồng bộ sau đó (lịch tự động sáng hôm sau, hôm sau nữa, hoặc khi bạn bấm tay nút **🔄 Đồng bộ Google & Cập nhật** vào chiều/tối cùng ngày), công cụ tự động tải lại **7 ngày gần nhất** từ Google, kiểm tra lại các báo cáo đang ở trạng thái `🟡 Đang cập nhật`, **ghi đè số liệu mới trực tiếp vào đúng bản báo cáo đó** (`UNIQUE(loai, ky_tu)`) và tự động chuyển trạng thái sang **`🟢 Đã chốt`** ngay khi Google trả đủ dữ liệu chốt (`dataState = final`).

---

## PHẦN 4. TỔNG HỢP 11 PHÂN MỤC TÍNH NĂNG TRÊN GIAO DIỆN

| Mục trên menu trái | Chức năng chính & Cách sử dụng |
|---|---|
| **🏠 Tổng quan** | Bảng điều khiển nhanh: 5 chỉ số sức khoẻ & kinh doanh cốt lõi (Lượt nhấp Google, Vị trí TB, Sự kiện chính GA4, Lỗi website, Trang tốc độ Kém), danh sách **Việc cần xử lý** gom theo nhóm, cảnh báo sớm **Suy giảm nội dung (Content Decay)** và dải **Nguồn dữ liệu** ở cuối trang. |
| **📑 Báo cáo** | Lưu trữ báo cáo **Ngày · Tuần · Tháng** cố định + khung **Ghép báo cáo nhiều trang** (tích chọn các mục cần đưa vào 1 bản báo cáo tổng hợp duy nhất để xuất ra **HTML**, **PDF chuẩn A4**, **Excel đa sheet** hoặc **gửi thẳng qua Email**). |
| **🧩 Website** | Gồm 5 tab chuyên sâu từ dữ liệu quét thực tế:<br>• **Vấn đề**: Lọc theo bản quét, mức độ, nhóm Technical / On-page / Liên kết / Quy tắc riêng; cho phép "Chấp nhận / bỏ qua" các trường hợp cố ý.<br>• **Danh sách URL**: Bộ lọc nhanh thông minh + **Tìm trong mã nguồn & nội dung** (tìm chữ/regex toàn site & lưu nhanh thành Quy tắc nội dung).<br>• **Chi tiết kỹ thuật**: **Kiểm toán SEO Hình ảnh** (xem ảnh trực tiếp + danh sách trang chứa ảnh, kiểm tra alt, kích thước width/height, WebP/AVIF, LCP lazy-load), Schema JSON-LD, Chuyển hướng 301, Cấu trúc thư mục & Nội dung gần trùng.<br>• **So sánh 2 lần quét**: Phát hiện trang mới, trang đổi title/canonical/robots/H1 hoặc tụt số từ.<br>• **VI ↔ EN**: Đối chiếu cặp trang đa ngôn ngữ theo hreflang, phát hiện lệch index/schema hoặc bản dịch quá ngắn. |
| **🕸 Liên kết nội bộ** | Tính điểm sức mạnh nội bộ (**PageRank**), độ sâu nhấp chuột từ trang chủ, phát hiện **Trang mồ côi** (không có link nội dung trỏ tới) & **Trang cụt**, kèm gợi ý trang cùng chủ đề để chèn link và bản đồ mạng lưới trực quan. |
| **⚡ Tốc độ (CWV)** | Đo điểm Performance, LCP, CLS, INP, FCP, TTFB trên cả **Điện thoại (Mobile)** và **Máy tính (Desktop)**. Chỉ rõ phần tử HTML gây chậm LCP hoặc nhảy bố cục CLS và gợi ý tối ưu đúng theo chỉ số bị kém. |
| **📈 Search Console & GA4** | Thanh xem nhanh 10 chỉ số (GSC + GA4 + AI tạo sinh) + **Nhật ký tối ưu SEO** (tự động ghi nhận mốc thay đổi + ghi chú thủ công, đánh giá Trước vs Sau 7/14/28 ngày). Gồm các tab: Việc cần làm, **Suy giảm (Content Decay 3 chu kỳ)**, Cơ hội (vị trí 8–20, CTR thấp, Tranh từ khoá), Trang & Từ khoá, **GA4 chuyên sâu** (Thu nạp người dùng, Thu nạp lưu lượng, Sự kiện quan trọng & Tổng sự kiện, Trang đích & Tỷ lệ thoát), Index thật (URL Inspection), **AI tạo sinh** (theo dõi danh sách URL được AI trích dẫn, hiệu quả từng nền tảng AI, truy vấn hội thoại & sổ ghi nhận trích dẫn), GEO tháng và **Chuyên sâu**. |
| **🎯 Từ khoá** | Quản lý từ khoá mục tiêu theo từng **Bộ chiến dịch**:<br>• Hỗ trợ chọn **nhiều quốc gia mục tiêu** (tự động phát hiện quốc gia mới có lượt tìm từ khoá).<br>• Hỗ trợ **nhập nhiều từ khoá cùng lúc** (chống trùng lặp).<br>• Hiển thị **1 từ khoá dẫn tới nhiều URL** trên Google.<br>• Khối **Chấm điểm On-page theo từ khoá đích** (6 tiêu chí: H1, Meta, 100 chữ mở bài, Anchor link nội bộ, Alt ảnh, Không tranh từ khoá). |
| **🔗 Theo dõi URL** | Gồm 2 chế độ:<br>• **Nhóm URL**: Quản lý nhóm trang (Trang bán hàng, Blog, Landing...) với 4 thẻ chỉ số xem nhanh và tuỳ chỉnh 10 chỉ số GSC + GA4.<br>• **Ma trận Cụm chủ đề – Topic Cluster**: Hỗ trợ xây dựng và theo dõi mượt **30+ bộ chủ đề**, tách rõ **Bài Pillar**, **URL Danh mục (Category)** và **Bài Cluster**, theo dõi toàn bộ URL/từ khoá/chỉ số theo thời gian và kiểm tra liên kết nội bộ 2 chiều trong cụm.<br>• **Lưu ý chọn Thị trường:** Với bài blog mới hoặc nhóm trang 1 ngôn ngữ có traffic còn nhỏ, nên để **Tất cả thị trường (trống)** để tránh Google Search Console API ẩn bớt dữ liệu theo ngưỡng bảo mật (*Privacy Threshold*) khi lọc thêm theo Quốc gia. |
| **🔎 Hồ sơ trang** | Tra cứu "tất cả trong một" của 1 URL cụ thể (hỗ trợ dán URL đầy đủ + lọc theo Loại trang): vấn đề hiện tại, biểu đồ nhấp/hiển thị/phiên GA4 theo thời gian (kèm Nhật ký tối ưu SEO của riêng trang đó), từ khoá đang lên top, điểm On-page, cấu trúc Heading/Schema/Ảnh, liên kết ra/vào và dòng thời gian lịch sử thay đổi qua các lần quét. Có nút **Kiểm tra lại ngay** sau khi vừa sửa bài trên web. |
| **🔍 Quét & lịch sử** | Chạy **Quét toàn bộ site**, **Kiểm tra nhanh (trang chính)** hoặc **Quét danh sách ≤ 50 URL vừa sửa**. Quản lý lịch sử các bản quét, gắn ghi chú 📌 để giữ lại các mốc quan trọng và xuất báo cáo Excel. |
| **⚙️ Cài đặt** | 9 tab cấu hình trực tiếp trên giao diện (tự động sao lưu trước mỗi lần lưu): **Dự án & Website** (thêm/sửa/chuyển đổi nhiều website + cài đặt URL bản Local), **Trang theo dõi**, **Quy tắc nội dung**, **Ngưỡng & Google**, **Quét & tốc độ**, **Lịch & lưu trữ**, **Thông báo Email / Telegram** (SMTP App Password lưu riêng trong `.env`, hỗ trợ nhiều email người nhận, bật/tắt từng người), **Kết nối Google**, **Sao lưu & Khôi phục**. |

---

## PHẦN 5. CÁC LỆNH DÒNG LỆNH (CLI) THƯỜNG DÙNG

Ngoài giao diện web (`MO-CONG-CU-SEO.bat`), bạn có thể chạy trực tiếp bằng dòng lệnh (PowerShell / CMD):

```powershell
# Kích hoạt UTF-8 trên Windows
$env:PYTHONUTF8=1

# 1. Quét toàn bộ website đang chọn (hoặc thêm --du-an <ma-du-an>)
.\.venv\Scripts\python.exe seo.py quet

# 2. Quét nhanh các trang chính sau khi vừa cập nhật website
.\.venv\Scripts\python.exe seo.py quet --nhanh

# 3. Kiểm tra tức thì 1 hoặc vài URL
.\.venv\Scripts\python.exe seo.py kiem-url /bang-gia/

# 4. Đo tốc độ Core Web Vitals các trang chính
.\.venv\Scripts\python.exe seo.py cwv

# 5. Kiểm tra kết nối Google API (Search Console & GA4)
.\.venv\Scripts\python.exe seo.py ket-noi-google

# 6. Đồng bộ dữ liệu Google & xuất báo cáo Excel
.\.venv\Scripts\python.exe seo.py google

# 7. Kiểm tra trạng thái Index thật trên Google (URL Inspection API)
.\.venv\Scripts\python.exe seo.py kiem-index

# 8. Xem trạng thái lịch tự động hoặc ép chạy việc tự động cho mọi dự án
.\.venv\Scripts\python.exe seo.py tu-dong --xem
.\.venv\Scripts\python.exe seo.py tu-dong

# 9. Chạy bộ kiểm thử tự động (14 bộ kiểm thử)
.\.venv\Scripts\python.exe tests\kiem_thu.py
```
