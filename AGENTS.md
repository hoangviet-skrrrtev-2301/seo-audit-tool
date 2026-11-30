# Công cụ Quản trị & Theo dõi Hiệu quả SEO – Hướng dẫn kỹ thuật cho Agent

Bộ công cụ theo dõi sức khoẻ kỹ thuật (Technical SEO), On-page, Liên kết nội bộ, tốc độ Core Web Vitals và tăng trưởng Google Search Console / GA4 dành cho **nhiều dự án website độc lập** (**Multi-Website Template Edition**).

Người dùng chính là **chuyên gia SEO**: luôn trả lời bằng **tiếng Việt**, giải thích dễ hiểu, trực quan và trình bày theo hướng **"việc cần làm"**.

**Khi bắt đầu phiên làm việc:** đọc `TIEP-TUC-PHIEN-SAU.md` (trạng thái hiện tại, lịch sử nâng cấp, kiểm thử), sau đó đọc file này (`AGENTS.md`). Mọi thay đổi kiến trúc hoặc quy tắc mới phải cập nhật đồng bộ vào `AGENTS.md` và `TIEP-TUC-PHIEN-SAU.md`.

---

## Nguyên tắc bắt buộc

1. **Chỉ đọc website (Read-Only 100%)**: chỉ gửi `GET` / `HEAD` như trình duyệt hoặc Googlebot; không đăng nhập quản trị, không gửi form, không gọi `wp-admin` / `wp-json`, không can thiệp server của website.
2. **Nhẹ cho server**: giữ `nghi_giua_2_lan_tai_giay` ≥ `0.5`, tải tuần tự 1 luồng; đo CWV qua PageSpeed API / Lighthouse tuần tự.
3. **Bảo mật khoá & dữ liệu riêng tư**:
   - Không bao giờ ghi API key, mật khẩu ứng dụng SMTP, token Telegram hoặc nội dung `service-account*.json` vào mã nguồn hay tài liệu. Mọi thông tin nhạy cảm chỉ nằm trong `.env` (đã chặn bởi `.gitignore`).
   - Mã nguồn chuẩn giữ **trung lập 100%** (không gán cứng tên miền, mã tài sản GA4/GSC, tên thương hiệu hay gợi ý từ khoá của dự án riêng). Mọi cấu hình đặc thù đọc động từ `cau-hinh.yaml` và cơ sở dữ liệu của từng dự án (`du-lieu/`).
4. **Không báo nhầm (Zero False Positives)**: lọc bỏ các trường hợp đúng chủ đích kỹ thuật (trang khai báo trong `trang_co_y_noindex`, icon `.svg` alt trống, pixel theo dõi trong `<noscript>`, đường dẫn `/cdn-cgi/l/email-protection`, phân trang `/blog/page/2/`).
5. **Tôn trọng chiến lược SEO của dự án**:
   - Title dài chỉ ghi nhận (`🔵 Ghi nhận`), không tự ý đề xuất viết lại Title khi gợi ý tối ưu CTR (chỉ gợi ý tối ưu Meta Description).
   - Không tự ý đề xuất đổi cấu trúc URL đang có thứ hạng.
6. **Giao diện gọn, thống nhất tiếng Việt**:
   - Giải thích chi tiết đặt gọn trong nút **"ⓘ Hướng dẫn"** (`huong_dan()` / `tieu_de()`).
   - Trạng thái lập chỉ mục (URL Inspection `coverageState`) luôn chuẩn hoá sang tiếng Việt (`viet_hoa_coverage()`).
   - Mọi bảng dữ liệu hiển thị qua `show_table(df, key, ...)` để hỗ trợ: bấm chọn dòng/ô xem nội dung đầy đủ, bấm mở nhanh URL đích, sắp xếp chuẩn theo kiểu số (`Numeric`) và **lưu cố định tuỳ chọn ẩn/hiện cột** (`tuy_chon_bang.json`) cho từng bảng.
7. **Số liệu Google chuẩn xác & minh bạch nguồn**:
   - Chỉ tính ngày **đã đủ số liệu chốt** (trễ ≥ 2 ngày so với ngày GSC gần nhất) khi so sánh kỳ; báo cáo kỳ chưa chốt hết số liệu gắn nhãn `🟡 Đang cập nhật` và tự động ghi đè tại chỗ sang `🟢 Đã chốt` ở các lần đồng bộ tiếp theo.
   - Luôn hiển thị rõ **Nguồn + Ngày dữ liệu + Trạng thái** (`nguon_panel()`, `nguon_dong()`), tách bạch chỉ số `(GSC)` và `(GA4)`.
8. **Kiểm thử an toàn**: khi thử giao diện hoặc chạy kiểm thử tự động, luôn tách biệt bằng biến môi trường `SEO_DATA_DIR` và `SEO_CONFIG` trên thư mục tạm (cổng Streamlit riêng như `8502`) để không chạm vào dữ liệu thật của người dùng.

---

## Kiến trúc thư mục & Mô-đun

```text
MO-CONG-CU-SEO.bat     Mở giao diện Streamlit (http://localhost:8501) – ASCII, CRLF
CAI-DAT.bat            Tạo môi trường .venv + cài requirements.txt + Lighthouse
CAI-LICH-TU-DONG.bat   Đăng ký lịch Windows Task Scheduler (gọi lich-tu-dong.ps1 cai)
GO-LICH-TU-DONG.bat    Gỡ lịch chạy tự động
lich-tu-dong.ps1       Tác vụ chạy ngầm hằng sáng (pythonw seo.py tu-dong, mặc định 08:30)
cau-hinh.yaml          Mẫu cấu hình trung tính cho dự án mới
app.py                 Giao diện Streamlit (11 phân mục, Light/Dark mode, chỉ trình bày)
giao-dien.css          CSS giao diện (biến màu --hdr-*, thẻ số liệu, bố cục bảng & tab)
seo.py                 Giao diện dòng lệnh (CLI): quet · kiem-url · cwv · google · kiem-index · tu-dong
seo/config.py          Đọc cấu hình theo dự án đang chọn, quản lý đường dẫn du-lieu/ & bao-cao/
seo/du_an.py           Quản lý đa dự án / nhiều website độc lập (du-lieu/du-an.json)
seo/crawler.py         Đọc sitemap, thu thập HTML, đo dung lượng ảnh/CSS/JS, kiểm tra chuỗi redirect
seo/checks.py          Kiểm tra Technical SEO, On-page, Hreflang, Quy tắc nội dung riêng
seo/schema_check.py    Kiểm tra JSON-LD Schema, @id, định dạng ngày ISO, URL tuyệt đối
seo/cau_truc.py        Độ sâu nhấp chuột (BFS), nội dung gần trùng (5-gram), kiểm tra robots.txt
seo/lien_ket.py        Đồ thị liên kết nội bộ, PageRank nội bộ, phát hiện trang mồ côi & trang cụt
seo/vi_en.py           Đối chiếu cặp trang đa ngôn ngữ VI ↔ EN hoặc bảng hreflang đa vùng (en-us ↔ en-au)
seo/phan_loai.py       Phân loại nhóm trang & tự nhận diện chế độ ngôn ngữ site (vi_en | vi | en)
seo/store.py           Lưu trữ SQLite (seo.db): runs, pages, issues, images, page_sources (nén zlib)
seo/tim_ma_nguon.py    Tìm kiếm toàn văn / Regex trong mã nguồn HTML & lưu thành quy tắc kiểm tra
seo/cwv.py             Đo Core Web Vitals qua PageSpeed Insights API hoặc Lighthouse cục bộ
seo/google_api.py      Kết nối chỉ đọc tới Search Console API, URL Inspection API, GA4 Data API
seo/google_sync.py     Đồng bộ & lưu trữ số liệu GSC/GA4 theo từng ngày (hỗ trợ nhiều sự kiện GA4 & bảng mở rộng ga4_mo_rong)
seo/ai_tao_sinh.py     Theo dõi AI tạo sinh (ChatGPT, Gemini, Perplexity, Claude…) & danh sách URL được AI trích dẫn
seo/google_data.py     Phân tích cơ hội vị trí 8–20, CTR thấp, tranh từ khoá, chuẩn hoá tiếng Việt Index
seo/suy_giam.py        Phát hiện sớm suy giảm nội dung (Content Decay) qua 3 chu kỳ liên tiếp
seo/nhat_ky_seo.py     Nhật ký tối ưu SEO (tự động từ lịch sử quét + thủ công) & so sánh Trước/Sau
seo/tu_khoa.py         Quản lý bộ từ khoá mục tiêu đa quốc gia, theo dõi 1 từ khoá → nhiều URL
seo/onpage.py          Chấm điểm On-page 6 tiêu chí theo từ khoá đích
seo/theo_doi_url.py    Theo dõi nhóm URL với 10+ chỉ số GSC/GA4 & chi tiết từ khoá GSC dẫn tới từng URL
seo/cum_chu_de.py      Ma trận Cụm chủ đề (Topic Cluster: Bài Pillar, URL Category, Bài Cluster)
seo/bao_cao.py         Báo cáo cố định Ngày / Tuần / Tháng (tự ghi đè Đang cập nhật → Đã chốt)
seo/xuat_bao_cao.py    Xuất báo cáo HTML xem nhanh, PDF chuẩn A4, Excel & Trình ghép báo cáo đa trang
seo/thong_bao.py       Gửi thông báo & báo cáo qua Email (SMTP STARTTLS) và Telegram
seo/tu_dong.py         Điều phối lịch chạy tự động hằng ngày / tuần / tháng cho toàn bộ dự án
tests/kiem_thu.py      Bộ kiểm thử tự động tổng hợp (chạy 13 bộ kiểm thử thành phần trên dữ liệu giả lập)
```

---

## Lệnh kiểm thử & Vận hành chuẩn

```powershell
$env:PYTHONUTF8=1

# Chạy toàn bộ 13 bộ kiểm thử tự động (bắt buộc "TẤT CẢ ĐẠT" sau mọi thay đổi logic)
.\.venv\Scripts\python.exe tests\kiem_thu.py

# Các lệnh CLI thường dùng
.\.venv\Scripts\python.exe seo.py quet
.\.venv\Scripts\python.exe seo.py quet --nhanh
.\.venv\Scripts\python.exe seo.py cwv
.\.venv\Scripts\python.exe seo.py ket-noi-google
.\.venv\Scripts\python.exe seo.py google
.\.venv\Scripts\python.exe seo.py kiem-index
.\.venv\Scripts\python.exe seo.py tu-dong --xem
```

---

## Lưu ý kỹ thuật quan trọng

- **Windows Console UTF-8**: luôn đặt `PYTHONUTF8=1` khi chạy Python trên Windows để hiển thị chuẩn tiếng Việt và biểu tượng trạng thái.
- **Chạy ngầm không cửa sổ (`pythonw`)**: mọi tiến trình con (`subprocess`) phải truyền `creationflags=CREATE_NO_WINDOW` trên Windows để không bật cửa sổ đen khi chạy theo lịch tự động.
- **Khoá chống chạy chồng (`core.busy_lock`)**: kiểm tra PID đang hoạt động qua `dang-chay.lock` để tránh 2 lượt quét / đo Lighthouse chạy đè lên nhau.
- **Streamlit Widget State**: không thay đổi động tham số `default` / `index` của widget dựa trên giá trị trả về của chính nó để tránh hiện tượng Streamlit dựng lại widget và nuốt thao tác bấm đầu tiên.
- **Cột số trong bảng Streamlit**: giữ nguyên kiểu số (`int` / `float` / `None`) trong `DataFrame` và định dạng hiển thị qua `NumberColumn(format=...)` để bấm tiêu đề cột luôn sắp xếp đúng thứ tự lớn–nhỏ.
