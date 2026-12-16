# 🔍 Công cụ Theo dõi Hiệu quả SEO Nội bộ (Multi-Website Edition)

Bộ công cụ theo dõi sức khoẻ kỹ thuật (Technical SEO), On-page, Liên kết nội bộ (PageRank), tốc độ Core Web Vitals (PageSpeed / Lighthouse) và hiệu quả tăng trưởng thực tế từ **Google Search Console + Google Analytics 4 (GA4)**.

Phiên bản mã nguồn chuẩn (**Template Edition**) chưa gắn sẵn bất kỳ website nào — cho phép bạn **tải về, thiết lập cho dự án mới trong 30 giây** và **theo dõi song song nhiều website khác nhau** trên cùng một giao diện.

---

## ✨ Điểm nổi bật

1. **An toàn tuyệt đối cho Website (Read-Only 100%)**:
   - Chỉ đọc trang như người dùng / Googlebot (`GET` / `HEAD`), có độ trễ nghỉ giữa 2 lần tải trang (`0.5s`) để giữ nhẹ tải cho server.
   - Không đăng nhập quản trị, không gửi form, không can thiệp mã nguồn hay cơ sở dữ liệu của website.
2. **Hỗ trợ Đa dự án / Nhiều Website (`seo/du_an.py`)**:
   - Thiết lập website đầu tiên ngay trên màn hình chào mừng khi mở công cụ lần đầu.
   - Thêm không giới hạn các dự án website khác bằng nút **➕** ở góc trên thanh bên trái hoặc trong mục **⚙️ Cài đặt › Dự án & Website**.
   - Mỗi website có kho dữ liệu SQLite (`du-lieu/du-an/<mã>/seo.db`), file cấu hình (`cau-hinh.yaml`), bộ từ khoá, nhóm URL và thư mục xuất báo cáo Excel (`bao-cao/<mã>/`) **tách biệt hoàn toàn**.
3. **Đồng bộ Google Search Console & GA4 thông minh – Tự động ghi đè số liệu trễ**:
   - Lưu dữ liệu theo từng ngày vào SQLite trên máy, cho phép tra cứu và so sánh **kỳ tuỳ chỉnh bất kỳ** mà không cần gọi lại API.
   - Do Google trả số liệu trễ 2–3 ngày, các báo cáo **Ngày / Tuần / Tháng** khi mới tạo sẽ mang trạng thái `🟡 Đang cập nhật`. Vào các phiên chạy định kỳ hôm sau (hoặc khi bấm **🔄 Đồng bộ Google & Cập nhật** vào chiều/tối), công cụ tự động lấy lại 7 ngày gần nhất, **ghi đè tại chỗ** bản báo cáo đó và chuyển sang `🟢 Đã chốt` khi đủ dữ liệu — **không bao giờ tạo ra bản báo cáo trùng lặp**.
4. **Theo dõi Từ khoá, Nhóm URL & Ma trận Cụm chủ đề (Topic Cluster – hỗ trợ 30+ chủ đề)**:
   - Chọn **nhiều quốc gia mục tiêu** cho từng bộ từ khoá / nhóm URL; tự động phát hiện và gợi ý quốc gia mới phát sinh lượt tìm kiếm.
   - Nhập **nhiều từ khoá cùng lúc** (chống trùng lặp 2 lớp); theo dõi **1 từ khoá dẫn tới nhiều URL** trên Google.
   - Theo dõi **10 chỉ số cho nhóm URL** (Sự kiện chuyển đổi chính GA4, Lượt nhấp, Lượt hiển thị, CTR, Vị trí TB, Số URL đạt mục tiêu, Thời gian TB trên trang, Phiên truy cập, Tỷ lệ tương tác, Người bấm sự kiện) với **4 thẻ xem nhanh** và tuỳ chỉnh cột hiển thị giống GA4.
   - **Ma trận Cụm chủ đề (`seo/cum_chu_de.py`)**: Thiết kế chuyên biệt cho 30+ bộ chủ đề; tách rõ **📌 Bài Pillar**, **📂 URL Danh mục (Category – để riêng)** và **📝 Các bài Cluster (Vệ tinh)**; kiểm tra liên kết nội bộ 2 chiều trong cụm và theo dõi toàn bộ chỉ số & từ khoá theo thời gian.
5. **Phát hiện sớm Suy giảm nội dung (Content Decay) & Nhật ký tối ưu SEO Trước/Sau**:
   - **Content Decay (`seo/suy_giam.py`)**: Quét qua 3 chu kỳ liên tiếp (7 / 14 / 28 ngày) để cảnh báo sớm các trang và từ khoá đang giảm liên tiếp trước khi mất top nặng.
   - **Nhật ký tối ưu SEO (`seo/nhat_ky_seo.py`)**: Kết hợp tự động phát hiện thay đổi trên trang qua các bản quét + ghi chú tối ưu thủ công; tự động đo lường hiệu quả Trước vs Sau tối ưu và đánh dấu vạch mốc trên biểu đồ thời gian.
6. **Xuất Báo cáo Đa trang (HTML xem nhanh · PDF · Excel) & Tự động gửi Email / Telegram**:
   - **Xuất HTML (Sếp mở xem nhanh trên mọi trình duyệt/điện thoại)**, **PDF chuẩn A4** và **Excel đa sheet** ở từng trang hoặc dùng **Trình ghép Báo cáo đa trang (`seo/xuat_bao_cao.py`)** để gộp kết quả của nhiều trang vào 1 bản báo cáo duy nhất.
   - **Tự gửi thông báo qua Email (SMTP STARTTLS) & Telegram (`seo/thong_bao.py`)**: Quản lý danh sách nhiều Email người nhận (bật/tắt từng người), mật khẩu ứng dụng Gmail chỉ lưu trong `.env` bảo mật tuyệt đối.
7. **Giao diện Sáng / Tối (Light / Dark Mode) & Trải nghiệm trực quan**:
   - Chuyển đổi **🌙 Tối / ☀️ Sáng** tức thì ngay trên thanh bên.
   - Tự cắt bỏ phần tên miền khi dán link đầy đủ vào ô tìm kiếm bảng (`Type to search`); tìm kiếm toàn văn / Regex trong mã nguồn HTML (`seo/tim_ma_nguon.py`); kiểm toán SEO hình ảnh chuyên sâu kèm xem trước ảnh thật và danh sách trang chứa ảnh.

---

## 🚀 Cài đặt nhanh trong 3 bước (Cho máy mới / Dự án mới)

### Yêu cầu hệ thống
- Hệ điều hành: **Windows 10 / 11**
- **Python 3.11+** (khi cài nhớ tick *"Add python.exe to PATH"*)
- **Google Chrome** và **Node.js LTS** *(tuỳ chọn – dùng để đo tốc độ Lighthouse trực tiếp trên máy khi chưa có PageSpeed API Key)*

### Bước 1: Cài đặt thư viện (chỉ làm 1 lần)
Bấm đúp vào file:
```bat
CAI-DAT.bat
```
Công cụ sẽ tự tạo môi trường ảo `.venv` và cài đặt toàn bộ thư viện Python + Lighthouse.

### Bước 2: Mở giao diện & Thiết lập Website đầu tiên
Bấm đúp vào file:
```bat
MO-CONG-CU-SEO.bat
```
Trình duyệt sẽ tự mở địa chỉ `http://localhost:8501`. Tại màn hình chào mừng **🚀 Thiết lập Website đầu tiên**, bạn điền:
1. **Tên dự án / Thương hiệu** (VD: `Website Công ty`)
2. **URL trang chủ** (VD: `https://ten-mien-cua-ban.com`)
3. *(Tuỳ chọn)* **Thuộc tính Search Console (`GSC_SITE_URL`)**, **Mã tài sản GA4 (`GA4_PROPERTY_ID`)**, **Sự kiện chuyển đổi chính GA4** (mặc định `cta_click`).
4. Bấm **✅ Lưu thiết lập & Bắt đầu theo dõi Website này**.

### Bước 3: Kết nối API Google & Cài lịch tự động (Tuỳ chọn)
- Xem hướng dẫn chi tiết từng bước trong file **[HUONG-DAN.md](HUONG-DAN.md)** hoặc ngay trong mục **⚙️ Cài đặt › Kết nối Google** trên giao diện.
- Bấm đúp `CAI-LICH-TU-DONG.bat` để Windows tự động quét và đồng bộ số liệu mỗi sáng lúc `08:30` cho tất cả các website đang theo dõi.

### 🔄 Cập nhật lên phiên bản mới (không cần xoá đi tải lại)
Mỗi khi có bản cập nhật mới trên GitHub, bạn chỉ cần:
1. Tắt cửa sổ công cụ đang mở (nếu có).
2. Bấm đúp vào file **`CAP-NHAT.bat`**.
3. Chờ vài giây báo hoàn tất rồi mở lại **`MO-CONG-CU-SEO.bat`**.

`CAP-NHAT.bat` hoạt động cho **cả người cài bằng `git clone` lẫn người tải file ZIP**, tự cài thêm thư viện mới (nếu có) và **giữ nguyên 100% dữ liệu riêng** (`.env`, `service-account*.json`, `cau-hinh.yaml`, `du-lieu/`, `bao-cao/`).

---

## 📁 Cấu trúc thư mục

```text
├── MO-CONG-CU-SEO.bat        # Bấm đúp để mở giao diện web (http://localhost:8501)
├── CAI-DAT.bat               # Cài đặt môi trường .venv + thư viện (chạy 1 lần đầu)
├── CAP-NHAT.bat              # Cập nhật lên bản mới nhất từ GitHub (giữ nguyên 100% dữ liệu)
├── CAI-LICH-TU-DONG.bat      # Đăng ký lịch chạy tự động hằng sáng trong Windows Task Scheduler
├── GO-LICH-TU-DONG.bat       # Gỡ lịch chạy tự động
├── cau-hinh.yaml             # Mẫu cấu hình chuẩn (trung tính, dùng khi khởi tạo dự án mới)
├── .env.example              # Mẫu file khai báo khoá API (.env không bao giờ đẩy lên GitHub)
├── HUONG-DAN.md              # Cẩm nang toàn diện: Setup, Cài API, Vận hành, Tính năng
├── app.py                    # Giao diện Streamlit (11 phân mục)
├── giao-dien.css             # Giao diện Light / Dark Mode & bố cục thẻ đồng nhất chiều cao
├── seo.py                    # Công cụ dòng lệnh (CLI) & trình chạy lịch tự động
├── seo/                      # Toàn bộ nhân xử lý (quét web, kiểm tra SEO, GSC/GA4, đa dự án...)
│   ├── du_an.py              # Quản lý đa dự án / chuyển đổi giữa nhiều website
│   ├── crawler.py            # Trình thu thập sitemap, HTML, ảnh, tài nguyên CSS/JS, link
│   ├── checks.py             # Bộ quy tắc kiểm tra Technical SEO, On-page, Hreflang, Quy tắc nội dung
│   ├── schema_check.py       # Kiểm tra JSON-LD Schema
│   ├── cau_truc.py           # Độ sâu nhấp chuột (BFS), nội dung gần trùng, cấu trúc thư mục
│   ├── lien_ket.py           # Đồ thị liên kết nội bộ, PageRank nội bộ, trang mồ côi / trang cụt
│   ├── cwv.py                # Đo tốc độ Core Web Vitals (PageSpeed API / Lighthouse)
│   ├── google_api.py         # Kết nối chỉ đọc tới Search Console API, URL Inspection, GA4 Data API
│   ├── google_sync.py        # Đồng bộ & lưu trữ GSC/GA4 theo ngày (tự lấy lại 7 ngày cuối để chốt số)
│   ├── bao_cao.py            # Báo cáo Ngày / Tuần / Tháng (tự ghi đè từ Đang cập nhật → Đã chốt)
│   ├── tu_khoa.py            # Quản lý bộ từ khoá đa quốc gia, nhập hàng loạt, 1 từ khoá → nhiều URL
│   ├── onpage.py             # Chấm điểm On-page 6 tiêu chí theo từ khoá đích
│   ├── theo_doi_url.py       # Theo dõi nhóm URL với 10 chỉ số chuyên sâu kiểu GA4
│   ├── cum_chu_de.py         # Ma trận Cụm chủ đề (Topic Cluster 30+ chủ đề: Pillar, Category, Cluster)
│   ├── suy_giam.py           # Phát hiện sớm Suy giảm nội dung (Content Decay) qua 3 chu kỳ liên tiếp
│   ├── nhat_ky_seo.py        # Nhật ký tối ưu SEO (Tự động + Thủ công) & đo lường hiệu quả Trước/Sau
│   ├── tim_ma_nguon.py       # Tìm kiếm toàn văn / Regex trong mã nguồn & lưu thành quy tắc tự động
│   ├── thong_bao.py          # Tự gửi thông báo Email (SMTP STARTTLS, nhiều người nhận) & Telegram
│   └── xuat_bao_cao.py       # Xuất báo cáo HTML xem nhanh, PDF chuẩn A4, Excel & Trình ghép đa trang
└── tests/                    # Bộ kiểm thử tự động toàn diện (chạy: .venv\Scripts\python tests\kiem_thu.py)
```

---

## 🔒 Bảo mật khi đẩy lên GitHub
File `.gitignore` đã chặn tự động:
- File `.env` và mọi file khoá `service-account*.json`, `*.json.key`
- Toàn bộ thư mục dữ liệu `du-lieu/` (chứa `du-an.json` và cơ sở dữ liệu của các website)
- Toàn bộ thư mục báo cáo `bao-cao/`
- Thư mục môi trường `.venv/` và `node_modules/`
