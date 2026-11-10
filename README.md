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
4. **Theo dõi Từ khoá & Nhóm URL chuyên sâu (chuẩn GA4 & GSC)**:
   - Chọn **nhiều quốc gia mục tiêu** cho từng bộ từ khoá / nhóm URL; tự động phát hiện và gợi ý quốc gia mới phát sinh lượt tìm kiếm.
   - Nhập **nhiều từ khoá cùng lúc** (chống trùng lặp 2 lớp); theo dõi **1 từ khoá dẫn tới nhiều URL** trên Google.
   - Theo dõi **10 chỉ số cho nhóm URL** (Sự kiện chuyển đổi chính GA4, Lượt nhấp, Lượt hiển thị, CTR, Vị trí TB, Số URL đạt mục tiêu, Thời gian TB trên trang, Phiên truy cập, Tỷ lệ tương tác, Người bấm sự kiện) với **4 thẻ xem nhanh** và tuỳ chỉnh cột hiển thị giống GA4.
5. **Giao diện Sáng / Tối (Light / Dark Mode) & Trải nghiệm trực quan**:
   - Chuyển đổi **🌙 Tối / ☀️ Sáng** tức thì ngay trên thanh bên.
   - Ô tìm kiếm / chọn URL ở mọi trang đều hỗ trợ **dán URL đầy đủ**, **lọc theo Loại trang** và tự gợi ý khớp dữ liệu đã có.
   - Thẻ **🔴 Lỗi / 🟡 Cảnh báo / 🔵 Ghi nhận** trên trang Báo cáo hỗ trợ bấm mở **Popup xem nhanh** và nhảy thẳng sang trang báo cáo chi tiết đã lọc sẵn.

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

---

## 📁 Cấu trúc thư mục

```text
├── MO-CONG-CU-SEO.bat        # Bấm đúp để mở giao diện web (http://localhost:8501)
├── CAI-DAT.bat               # Cài đặt môi trường .venv + thư viện (chạy 1 lần đầu)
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
│   └── theo_doi_url.py       # Theo dõi nhóm URL với 10 chỉ số chuyên sâu kiểu GA4
└── tests/                    # 14 bộ kiểm thử tự động (chạy: .venv\Scripts\python tests\kiem_thu.py)
```

---

## 🔒 Bảo mật khi đẩy lên GitHub
File `.gitignore` đã chặn tự động:
- File `.env` và mọi file khoá `service-account*.json`, `*.json.key`
- Toàn bộ thư mục dữ liệu `du-lieu/` (chứa `du-an.json` và cơ sở dữ liệu của các website)
- Toàn bộ thư mục báo cáo `bao-cao/`
- Thư mục môi trường `.venv/` và `node_modules/`
