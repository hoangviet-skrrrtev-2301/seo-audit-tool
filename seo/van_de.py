"""Phân nhóm vấn đề (Technical / On-page / Liên kết / Đa ngôn ngữ / Quy tắc riêng), giải thích từng loại,
so sánh với lần quét trước, và đánh dấu "chấp nhận / bỏ qua" (lưu trong du-lieu/seo.db).

Một "loại vấn đề" = mã `ma` của vấn đề (riêng quy-tac: mỗi quy tắc một loại). Mỗi loại có nhiều URL.
"""
from collections import Counter, defaultdict
from datetime import datetime

from . import store

THU_TU_MUC = {"loi": 0, "canh_bao": 1, "thong_tin": 2}

# Vấn đề KHÔNG hiện trong Tổng quan / Vấn đề – theo dõi riêng ở mục VI ↔ EN ("Kế hoạch bản EN")
KHONG_TINH = {"vien-thieu-en", "vien-thieu-vi"}

NHOM_LON = ["Technical", "On-page", "Liên kết", "Đa ngôn ngữ", "Quy tắc riêng"]
NHOM_ICON = {"Technical": "", "On-page": "", "Liên kết": "", "Đa ngôn ngữ": "", "Quy tắc riêng": ""}
NHOM_MO_TA = {
    "Technical": "Google có tải, hiểu và index được trang không: mã phản hồi, chuyển hướng, robots, canonical, sitemap, "
                 "tốc độ, file CSS/JS.",
    "On-page": "Nội dung trên từng trang: title, meta description, heading, nội dung, ảnh, schema.",
    "Liên kết": "Link nội bộ và link ra ngoài: link hỏng, link qua chuyển hướng, độ sâu, trang khó tìm tới.",
    "Đa ngôn ngữ": "Hreflang và sự tương ứng giữa bản tiếng Việt và tiếng Anh (chi tiết ở mục VI ↔ EN).",
    "Quy tắc riêng": "Quy tắc nội dung riêng của dự án (tên sản phẩm cũ, con số, cụm từ đã bỏ) – sửa trong "
                     "cau-hinh.yaml.",
}

# (nhóm lớn, nhóm con, tên loại, là gì / vì sao quan trọng, cách sửa)
_KB = {
    # ---------- Technical › Mã phản hồi & chuyển hướng
    "ket-noi": ("Technical", "Mã phản hồi & chuyển hướng", "Không tải được trang",
                "Công cụ không kết nối được tới URL (hết thời gian, lỗi SSL, máy chủ từ chối). Google gặp lỗi tương tự sẽ "
                "không thu thập được trang.",
                "Mở thử URL trên trình duyệt. Nếu lỗi thật: kiểm tra máy chủ / Nginx / Cloudflare. Nếu chỉ lỗi một lần: "
                "quét lại để chắc chắn."),
    "http": ("Technical", "Mã phản hồi & chuyển hướng", "Trang trả mã lỗi (4xx / 5xx)",
             "URL trả mã lỗi: 404 = không tồn tại, 410 = đã xoá, 5xx = lỗi máy chủ. Trang lỗi không được index và làm "
             "lãng phí lượt thu thập của Google.",
             "404 do link sai → sửa link trỏ tới. Trang đã xoá có trang thay thế → cân nhắc 301 (theo quy trình đổi URL, "
             "phải được duyệt). 5xx → xem log PHP / máy chủ."),
    "301-sai-ma": ("Technical", "Mã phản hồi & chuyển hướng", "URL cũ không trả 301",
                   "URL cũ trong danh sách cần chuyển hướng lại trả mã khác (200, 302, 404…). Google không chuyển sức mạnh "
                   "của URL cũ sang URL mới.",
                   "Sửa quy tắc chuyển hướng (Rank Math / Nginx) cho đúng 301 – thay đổi trên website theo quy trình 7 bước."),
    "301-sai-dich": ("Technical", "Mã phản hồi & chuyển hướng", "URL cũ chuyển hướng sai đích",
                     "URL cũ có chuyển hướng nhưng tới trang khác với trang mong đợi trong cau-hinh.yaml.",
                     "Sửa đích chuyển hướng cho đúng; nếu đích mới là cố ý thì cập nhật mục `chuyen_huong` trong cau-hinh.yaml."),
    "301-dich-loi": ("Technical", "Mã phản hồi & chuyển hướng", "Đích của chuyển hướng bị lỗi",
                     "URL cũ chuyển hướng tới một trang trả mã lỗi – người dùng và Google đều gặp trang lỗi.",
                     "Sửa trang đích hoặc đổi đích chuyển hướng sang trang đang hoạt động."),
    "301-nhieu-buoc": ("Technical", "Mã phản hồi & chuyển hướng", "URL cũ chuyển hướng qua nhiều bước",
                       "URL cũ đi qua 2+ lần chuyển hướng mới tới đích. Mỗi bước làm chậm và có thể mất một phần tín hiệu.",
                       "Cho URL cũ chuyển thẳng tới đích cuối (1 bước)."),
    "chuoi-chuyen-huong": ("Technical", "Mã phản hồi & chuyển hướng", "Chuỗi chuyển hướng nhiều bước",
                           "Trang đi qua nhiều lần chuyển hướng (vd. http → https → có / không dấu /).",
                           "Rút về 1 bước: link và chuyển hướng trỏ thẳng URL cuối."),
    # ---------- Technical › Index & crawl
    "robots-thieu": ("Technical", "Index & crawl", "Không tải được robots.txt",
                     "Google cần robots.txt để biết được thu thập những gì. Lỗi 5xx ở robots.txt có thể làm Google tạm "
                     "ngừng thu thập cả site.",
                     "Kiểm tra /robots.txt trên trình duyệt; xem Rank Math › robots.txt hoặc file trên máy chủ."),
    "robots-chan": ("Technical", "Index & crawl", "Trang chính bị robots.txt chặn",
                    "robots.txt có dòng Disallow trúng trang chính – Google không thu thập được trang này.",
                    "Sửa dòng Disallow trong robots.txt (thay đổi trên website theo quy trình 7 bước)."),
    "robots-chan-sitemap": ("Technical", "Index & crawl", "robots.txt chặn URL có trong sitemap",
                            "Sitemap nói \"hãy index trang này\" nhưng robots.txt lại cấm thu thập – tín hiệu mâu thuẫn, "
                            "Search Console sẽ báo lỗi.",
                            "Bỏ URL khỏi sitemap hoặc sửa robots.txt cho khớp."),
    "robots-chan-tai-nguyen": ("Technical", "Index & crawl", "robots.txt chặn file CSS / JS",
                               "Google cần tải CSS/JS để hiển thị trang như người dùng thấy. Bị chặn → Google có thể "
                               "hiểu sai bố cục (vd. đánh giá thân thiện di động).",
                               "Thêm dòng Allow cho thư mục bị chặn (vd. Allow: /wp-content/plugins/contact-form-7/)."),
    "robots-khong-sitemap": ("Technical", "Index & crawl", "robots.txt không khai báo Sitemap",
                             "Dòng Sitemap: trong robots.txt giúp mọi công cụ tìm kiếm tìm thấy sitemap.",
                             "Thêm dòng Sitemap: https://ten-mien-cua-ban.com/sitemap_index.xml vào robots.txt."),
    "mo-index-ngoai-y-muon": ("Technical", "Index & crawl", "Trang cố ý noindex lại cho index",
                              "Trang trong danh sách \"cố ý noindex\" (chưa công bố) nay lại cho Google index.",
                              "Bật lại noindex trong Rank Math cho trang đó – hoặc nếu đã quyết định mở index thì bỏ trang "
                              "khỏi `trang_co_y_noindex` trong cau-hinh.yaml."),
    "trang-chinh-noindex": ("Technical", "Index & crawl", "Trang chính bị noindex",
                            "Trang quan trọng đang có thẻ noindex – Google sẽ gỡ trang khỏi kết quả tìm kiếm.",
                            "Tắt noindex trong Rank Math (Nâng cao › Robots) rồi yêu cầu lập chỉ mục trong Search Console."),
    "noindex": ("Technical", "Index & crawl", "Trang noindex ngoài danh sách cố ý",
                "Trang đang noindex nhưng không nằm trong danh sách cố ý noindex – có thể quên tắt.",
                "Nếu cố ý: thêm vào `trang_co_y_noindex` trong cau-hinh.yaml. Nếu không: tắt noindex."),
    "khong-quet-duoc": ("Technical", "Index & crawl", "Trang cố ý noindex chưa được quét",
                        "Trang trong danh sách cố ý noindex không có trong lần quét này (không có link tới / đã xoá).",
                        "Không cần làm gì nếu trang đã bỏ; nếu không thì kiểm tra URL còn hoạt động."),
    "thieu-canonical": ("Technical", "Index & crawl", "Thiếu canonical",
                        "Thẻ canonical cho Google biết URL chuẩn của trang, tránh trùng lặp do tham số / phiên bản URL.",
                        "Rank Math tự thêm canonical – kiểm tra trang có bị tắt canonical hay template thiếu wp_head."),
    "canonical-loi": ("Technical", "Index & crawl", "Canonical trỏ tới trang lỗi",
                      "Canonical trỏ tới URL lỗi / chuyển hướng – Google có thể bỏ qua canonical hoặc bỏ index trang.",
                      "Sửa canonical trỏ về chính URL đang hoạt động của trang."),
    "canonical-khac": ("Technical", "Index & crawl", "Canonical trỏ sang trang khác",
                       "Trang khai báo canonical là một URL khác → Google sẽ index URL kia thay vì trang này.",
                       "Nếu không cố ý gộp trang: sửa canonical về chính trang (Rank Math › Nâng cao › Canonical)."),
    # ---------- Technical › Sitemap
    "sitemap-loi": ("Technical", "Sitemap", "Sitemap không đọc được",
                    "Không đọc được sitemap_index.xml hoặc sitemap con – Google khó phát hiện trang mới.",
                    "Mở /sitemap_index.xml; xoá cache sitemap Rank Math; kiểm tra lỗi PHP."),
    "thieu-trong-sitemap": ("Technical", "Sitemap", "Trang index được nhưng không có trong sitemap",
                            "Trang cho index nhưng không nằm trong sitemap – Google vẫn tìm được qua link nhưng chậm hơn.",
                            "Kiểm tra trang có bị loại khỏi sitemap trong Rank Math (Sitemap › loại trừ) không."),
    "sitemap-chuyen-huong": ("Technical", "Sitemap", "URL trong sitemap bị chuyển hướng",
                             "Sitemap chỉ nên chứa URL cuối trả 200. URL chuyển hướng trong sitemap gây cảnh báo trong "
                             "Search Console.",
                             "Cập nhật sitemap (xoá cache sitemap Rank Math) để dùng URL đích."),
    "noindex-trong-sitemap": ("Technical", "Sitemap", "Trang noindex nằm trong sitemap",
                              "Sitemap bảo Google index trang nhưng trang lại noindex – tín hiệu mâu thuẫn.",
                              "Loại trang khỏi sitemap (Rank Math tự loại trang noindex – thử xoá cache sitemap)."),
    # ---------- Technical › Tài nguyên & bảo mật
    "tai-nguyen-loi": ("Technical", "Tài nguyên & bảo mật", "File CSS / JS không tải được",
                       "File giao diện / script trả lỗi – trang có thể vỡ bố cục hoặc mất chức năng.",
                       "Kiểm tra file còn tồn tại trên máy chủ, đường dẫn trong theme / plugin."),
    "tai-nguyen-nang": ("Technical", "Tài nguyên & bảo mật", "File CSS / JS nặng",
                        "File lớn làm trang tải chậm hơn, nhất là trên điện thoại.",
                        "Chỉ ghi nhận – cân nhắc tách / rút gọn CSS khi tối ưu tốc độ."),
    "noi-dung-http": ("Technical", "Tài nguyên & bảo mật", "Tài nguyên còn tải qua http://",
                      "Trang https tải file qua http:// (mixed content) – trình duyệt có thể chặn file và báo không an toàn.",
                      "Đổi đường dẫn file sang https://."),
    "llms-thieu": ("Technical", "Tài nguyên & bảo mật", "Không tải được llms.txt",
                   "llms.txt giúp các mô hình AI (ChatGPT, Claude, Perplexity…) hiểu nhanh cấu trúc và thực thể website (phục vụ GEO).",
                   "Kiểm tra /llms.txt trên trình duyệt hoặc dùng mẫu tự động ở mục Search Console & GA4 › GEO tháng để tạo file /llms.txt."),
    "robots-chan-ai-bot": ("Technical", "Index & crawl", "robots.txt chặn trình thu thập của công cụ AI",
                           "robots.txt đang có quy tắc Disallow chặn các bot tìm kiếm AI (như OAI-SearchBot, GPTBot, PerplexityBot, ClaudeBot, Google-Extended), khiến website khó được trích dẫn trong câu trả lời của AI.",
                           "Xem chi tiết bot nào đang bị chặn tại mục Search Console & GA4 › GEO tháng và gỡ dòng Disallow tương ứng trong /robots.txt nếu muốn mở cho AI trích dẫn."),
    # ---------- Technical › Tốc độ
    "tai-cham": ("Technical", "Tốc độ", "Máy chủ phản hồi chậm",
                 "Thời gian máy chủ trả trang > 3 giây khi quét – ảnh hưởng LCP và trải nghiệm.",
                 "Kiểm tra cache Nginx / Cloudflare cho trang này; quét lại để loại trừ chậm tạm thời."),
    "cwv": ("Technical", "Tốc độ", "Core Web Vitals chưa tốt",
            "Chỉ số tốc độ (điểm, LCP, CLS, TBT) ở mức Cần cải thiện / Kém trong lần đo gần nhất.",
            "Xem gợi ý cụ thể ở cột Chi tiết và mục Tốc độ; sửa xong đo lại trang đó."),
    # ---------- On-page
    "thieu-title": ("On-page", "Title", "Thiếu title",
                    "Title là dòng tiêu đề xanh trên Google – thiếu title Google tự chọn chữ, thường không tốt.",
                    "Đặt SEO title trong Rank Math cho trang."),
    "title-dai": ("On-page", "Title", "Title dài",
                  "Title dài có thể bị Google cắt bớt. Theo quy tắc của dự án: GIỮ NGUYÊN title, chỉ ghi nhận.",
                  "Không cần sửa (quy tắc giữ nguyên title SEO)."),
    "title-ngan": ("On-page", "Title", "Title ngắn",
                   "Title quá ngắn bỏ phí chỗ để đưa từ khoá / lợi ích.",
                   "Chỉ ghi nhận – cân nhắc khi viết lại trang."),
    "title-trung": ("On-page", "Title", "Title trùng giữa các trang",
                    "Nhiều trang cùng title → Google khó phân biệt, các trang có thể tranh nhau cùng từ khoá.",
                    "Cho mỗi trang một title riêng nói đúng nội dung trang đó."),
    "thieu-meta": ("On-page", "Meta description", "Thiếu meta description",
                   "Meta description là đoạn mô tả dưới title trên Google – thiếu thì Google tự trích, CTR thường thấp hơn.",
                   "Viết meta description 120–160 ký tự trong Rank Math."),
    "meta-dai": ("On-page", "Meta description", "Meta description dài",
                 "Đoạn mô tả dài bị Google cắt (thường > ~160 ký tự).",
                 "Rút gọn, đưa ý chính lên đầu."),
    "meta-ngan": ("On-page", "Meta description", "Meta description ngắn",
                  "Mô tả ngắn bỏ phí chỗ thuyết phục người tìm bấm vào.",
                  "Bổ sung lợi ích / lời kêu gọi, khoảng 120–160 ký tự."),
    "meta-trung": ("On-page", "Meta description", "Meta description trùng giữa các trang",
                   "Nhiều trang cùng mô tả → kém hấp dẫn và khó phân biệt trên Google.",
                   "Viết mô tả riêng cho từng trang."),
    "thieu-h1": ("On-page", "Heading", "Thiếu H1",
                 "H1 là tiêu đề chính trên trang, giúp Google và người đọc hiểu chủ đề.",
                 "Thêm một H1 rõ chủ đề trang."),
    "nhieu-h1": ("On-page", "Heading", "Nhiều thẻ H1",
                 "Nhiều H1 làm chủ đề chính kém rõ (không phải lỗi nặng).",
                 "Giữ 1 H1, các tiêu đề khác dùng H2/H3."),
    "h1-rong": ("On-page", "Heading", "H1 trống",
                "Có thẻ H1 nhưng không có chữ.",
                "Điền nội dung cho H1 hoặc bỏ thẻ trống trong template."),
    "h1-trung": ("On-page", "Heading", "H1 trùng giữa các trang",
                 "Nhiều trang cùng H1 → dễ tranh từ khoá với nhau.",
                 "Đặt H1 riêng cho từng trang."),
    "noi-dung-mong": ("On-page", "Nội dung", "Bài viết mỏng",
                      "Bài viết ít chữ thường khó xếp hạng cho truy vấn cần giải thích.",
                      "Bổ sung nội dung hữu ích (ví dụ, hướng dẫn, ảnh trước/sau) nếu bài nhắm từ khoá cạnh tranh."),
    "noi-dung-gan-trung": ("On-page", "Nội dung", "Nội dung gần trùng trang khác",
                           "Hai trang có phần lớn nội dung giống nhau → Google có thể chỉ index một trang.",
                           "Viết lại cho khác góc nhìn, hoặc gộp nội dung (gộp / 301 phải được duyệt riêng)."),
    "anh-thieu-alt": ("On-page", "Ảnh", "Ảnh thiếu alt",
                      "Alt mô tả ảnh cho Google Images và người dùng trình đọc màn hình.",
                      "Thêm alt mô tả nội dung ảnh trong Thư viện Media."),
    "anh-alt-rong": ("On-page", "Ảnh", "Ảnh có alt trống",
                     "Alt trống là đúng với ảnh trang trí, nhưng ảnh nội dung nên có mô tả.",
                     "Kiểm tra ảnh nội dung có cần alt không."),
    "anh-loi": ("On-page", "Ảnh", "Ảnh không tải được",
                "Ảnh trả lỗi → khung ảnh trống trên trang.",
                "Tải lại ảnh (theo quy tắc: tải thành URL mới, không ghi đè) và sửa đường dẫn."),
    "anh-nang": ("On-page", "Ảnh", "Ảnh nặng",
                 "Ảnh dung lượng lớn làm trang chậm (ảnh hưởng LCP).",
                 "Nén / chuyển WebP, tải thành file mới."),
    "anh-lcp-lazy": ("On-page", "Ảnh", "Ảnh đầu trang gắn loading=\"lazy\"",
                     "Ảnh nội dung đầu tiên (thường nằm trong khung nhìn đầu tiên – phần tử LCP) nếu gắn loading=\"lazy\" sẽ bị trình duyệt trì hoãn tải, làm điểm tốc độ LCP chậm đi.",
                     "Bỏ thuộc tính loading=\"lazy\" ở ảnh đầu bài / ảnh hero (hoặc thêm fetchpriority=\"high\")."),
    "anh-thieu-kich-thuoc": ("On-page", "Ảnh", "Ảnh nội dung thiếu width / height",
                             "Khi thẻ <img> không có thuộc tính width và height (hoặc aspect-ratio), trình duyệt không biết trước chiều cao khung ảnh lúc đang tải → dễ gây nhảy bố cục (CLS).",
                             "Thêm thuộc tính width và height đúng tỉ lệ gốc cho thẻ <img> (WordPress tự thêm nếu chèn qua trình soạn thảo chuẩn)."),
    "anh-dinh-dang-cu": ("On-page", "Ảnh", "Ảnh JPG / PNG chưa chuyển sang WebP / AVIF",
                         "Ảnh định dạng cũ (JPEG, PNG) có dung lượng trên 100 KB thường giảm được 30–60% dung lượng khi đổi sang WebP hoặc AVIF mà không giảm độ nét.",
                         "Chuyển ảnh sang WebP / AVIF và tải lên bằng tên file mới (theo quy tắc không ghi đè file ảnh cũ)."),
    "thieu-og-image": ("On-page", "Mạng xã hội", "Thiếu ảnh chia sẻ (og:image)",
                       "Khi chia sẻ link lên Facebook / Zalo sẽ không có ảnh đại diện.",
                       "Đặt ảnh chia sẻ trong Rank Math › Social."),
    "thieu-schema": ("On-page", "Schema", "Trang không có schema",
                     "Schema giúp Google hiểu loại trang (bài viết, sản phẩm…) và có thể hiện kết quả nhiều thông tin.",
                     "Bật schema phù hợp trong Rank Math cho trang."),
    "schema": ("On-page", "Schema", "Schema chưa chuẩn",
               "Dữ liệu cấu trúc JSON-LD sai cú pháp / thiếu trường / sai định dạng → Google bỏ qua phần schema đó.",
               "Xem cột Chi tiết; kiểm tra lại bằng Rich Results Test sau khi sửa."),
    # ---------- Liên kết
    "link-gay": ("Liên kết", "Link hỏng", "Link nội bộ hỏng",
                 "Link trong site trỏ tới trang lỗi – người đọc gặp 404, Google phí lượt thu thập.",
                 "Sửa link trên các trang có link hỏng (cột Chi tiết ghi trang lỗi)."),
    "link-ngoai-gay": ("Liên kết", "Link hỏng", "Link ra ngoài hỏng",
                       "Link tới site khác trả 404/410 hoặc tên miền không tồn tại.",
                       "Đổi sang link còn hoạt động hoặc bỏ link."),
    "link-qua-chuyen-huong": ("Liên kết", "Link qua chuyển hướng", "Link nội bộ trỏ tới URL chuyển hướng",
                              "Link đi qua 301 mới tới trang đích – chậm hơn và lãng phí lượt thu thập.",
                              "Sửa link trỏ thẳng URL đích."),
    "mo-coi": ("Liên kết", "Cấu trúc & độ sâu", "Trang mồ côi (không trang nào link tới)",
               "Không trang nào trên site link tới trang này – chỉ tìm được qua sitemap.",
               "Thêm link từ bài / trang liên quan (xem mục Liên kết nội bộ)."),
    "trang-qua-sau": ("Liên kết", "Cấu trúc & độ sâu", "Trang nằm quá sâu",
                      "Trang cách trang chủ nhiều lần nhấp → Google thu thập ít hơn, người đọc khó tìm.",
                      "Thêm link tới trang từ trang cấp cao hơn (trang chủ, danh mục, bài nổi bật)."),
    "khong-toi-tu-trang-chu": ("Liên kết", "Cấu trúc & độ sâu", "Không đi tới được từ trang chủ",
                               "Không có chuỗi link nào từ trang chủ dẫn tới trang (chỉ tìm thấy qua sitemap).",
                               "Thêm link từ một trang đang được link tới."),
    "link-ro-cheo-luong": ("Liên kết", "Cấu trúc & độ sâu", "Link nội bộ rò chéo giữa 2 luồng VN ↔ EN",
                           "Trang thuộc luồng VN (/) chứa link nội bộ sang /en/ hoặc ngược lại khi website đang tách 2 luồng thị trường độc lập.",
                           "Gỡ link rò chéo hoặc đổi sang URL đúng ngôn ngữ của luồng đó (chỉ giữ hreflang và Sitemap riêng)."),
    # ---------- Đa ngôn ngữ
    "lang-sai": ("Đa ngôn ngữ", "Ngôn ngữ trang", "Khai báo lang sai",
                 "Trang /en/ nhưng thẻ html lang không phải tiếng Anh (hoặc ngược lại).",
                 "Sửa thuộc tính lang của bản ngôn ngữ đó (Polylang / theme)."),
    "hreflang-thieu-tu-tro": ("Đa ngôn ngữ", "Hreflang", "Hreflang thiếu dòng tự trỏ",
                              "Hreflang của trang phải có cả dòng trỏ về chính nó.",
                              "Kiểm tra cấu hình hreflang (Polylang / Rank Math)."),
    "hreflang-loi": ("Đa ngôn ngữ", "Hreflang", "Hreflang trỏ tới URL lỗi",
                     "Hreflang trỏ tới trang lỗi / chuyển hướng → Google bỏ qua cặp ngôn ngữ.",
                     "Sửa hreflang trỏ đúng URL bản dịch đang hoạt động."),
    "hreflang-mot-chieu": ("Đa ngôn ngữ", "Hreflang", "Hreflang một chiều",
                           "Trang A trỏ sang B nhưng B không trỏ ngược lại A → Google bỏ qua cặp này.",
                           "Liên kết hai bản dịch với nhau ở cả hai phía."),
    "vien-en-ngan": ("Đa ngôn ngữ", "Bản VI ↔ EN", "Bản EN ngắn hơn nhiều bản VI",
                     "Bản tiếng Anh thiếu nhiều nội dung so với bản tiếng Việt.",
                     "Bổ sung nội dung bản EN khi có thời gian."),
    "vien-noindex-lech": ("Đa ngôn ngữ", "Bản VI ↔ EN", "Một bản index, bản kia noindex",
                          "Hai bản ngôn ngữ của cùng trang có trạng thái index khác nhau.",
                          "Kiểm tra có cố ý không (vd. bản EN chưa công bố)."),
    "vien-schema-lech": ("Đa ngôn ngữ", "Bản VI ↔ EN", "Schema hai bản khác nhau",
                         "Hai bản ngôn ngữ dùng loại schema khác nhau.",
                         "Chỉ ghi nhận – thống nhất khi chỉnh schema."),
    # ---------- Quy tắc riêng
    "quy-tac": ("Quy tắc riêng", "Quy tắc nội dung", "Vi phạm quy tắc nội dung",
                "Trang có cụm từ / con số đã bỏ theo quy tắc nội dung của dự án trong cau-hinh.yaml.",
                "Sửa câu chữ trên trang (cột Chi tiết ghi đoạn tìm thấy)."),
}


def kb_key(ma):
    if ma.startswith("http-"):
        return "http"
    if ma.startswith("cwv-"):
        return "cwv"
    if ma.startswith("schema-") and ma not in _KB:
        return "schema"
    return ma if ma in _KB else None


def loai(issue):
    """Khoá loại vấn đề (dùng để đếm / so sánh / chấp nhận)."""
    ma = issue["ma"]
    if ma == "quy-tac":
        return "quy-tac:" + issue["mo_ta"].split(" [")[0]
    return ma


def thong_tin(issue_or_key):
    """→ dict(nhom, nhom_con, ten, vi_sao, cach_sua) cho một vấn đề / khoá loại."""
    key = issue_or_key if isinstance(issue_or_key, str) else loai(issue_or_key)
    ma = key.split(":")[0]
    k = kb_key(ma)
    if k:
        nhom, con, ten, vi_sao, sua = _KB[k]
    else:
        nhom, con, ten, vi_sao, sua = ("Technical", "Khác", ma, "", "")
    if ma.startswith("http-"):
        ten = f"Trang trả mã {ma[5:]}"
    elif ma == "quy-tac" and ":" in key:
        ten = key.split(":", 1)[1]
    elif ma.startswith("cwv-"):
        ten = {"cwv-score": "Điểm tốc độ thấp", "cwv-lcp": "LCP chậm (tải phần chính)", "cwv-cls": "CLS cao (bố cục nhảy)",
               "cwv-tbt": "TBT cao (trang bị đơ)", "cwv-that-lcp": "LCP người dùng thật chậm",
               "cwv-that-inp": "INP người dùng thật chậm", "cwv-that-cls": "CLS người dùng thật cao",
               "cwv-tut-diem": "Điểm tốc độ tụt", "cwv-tut-lcp": "LCP chậm đi",
               "cwv-khong-do-duoc": "Không đo được tốc độ"}.get(ma, ten)
    elif k == "schema" and ma != "schema":
        ten = {"schema-loi": "Schema lỗi cú pháp", "schema-thieu-bat-buoc": "Schema thiếu trường bắt buộc",
               "schema-thieu-nen-co": "Schema nên có thêm trường", "schema-breadcrumb": "Breadcrumb schema lỗi",
               "schema-ngay-sai": "Schema sai định dạng ngày", "schema-url-tuong-doi": "Schema dùng URL tương đối",
               "schema-ngon-ngu": "Schema sai ngôn ngữ", "schema-ten-thuong-hieu": "Schema sai tên thương hiệu",
               "schema-ky-tu-html": "Schema còn ký tự HTML mã hoá", "schema-id-treo": "Schema có @id treo"}.get(ma, ten)
    return {"nhom": nhom, "nhom_con": con, "ten": ten, "vi_sao": vi_sao, "cach_sua": sua}


# ---------------------------------------------------------------- chấp nhận / bỏ qua
SCHEMA = """CREATE TABLE IF NOT EXISTS van_de_chap_nhan (
    loai TEXT, url TEXT, ly_do TEXT, ngay TEXT, PRIMARY KEY (loai, url));"""


def _con():
    con = store.connect()
    con.executescript(SCHEMA)
    return con


def chap_nhan_list():
    with _con() as con:
        return [dict(r) for r in con.execute("SELECT * FROM van_de_chap_nhan ORDER BY ngay DESC")]


def chap_nhan(loai_key, urls, ly_do=""):
    """urls = ["*"] → chấp nhận cả loại (mọi URL, kể cả URL xuất hiện sau này)."""
    now = datetime.now().isoformat(timespec="seconds")
    with _con() as con:
        con.executemany("INSERT OR REPLACE INTO van_de_chap_nhan (loai, url, ly_do, ngay) VALUES (?,?,?,?)",
                        [(loai_key, u, (ly_do or "").strip(), now) for u in urls])


def bo_chap_nhan(loai_key, url):
    with _con() as con:
        con.execute("DELETE FROM van_de_chap_nhan WHERE loai = ? AND url = ?", (loai_key, url))


def da_chap_nhan(issue, acks=None):
    acks = acks if acks is not None else _ack_set()
    k = loai(issue)
    return (k, "*") in acks or (k, issue["url"]) in acks


def _ack_set():
    return {(a["loai"], a["url"]) for a in chap_nhan_list()}


def loc(issues, an_chap_nhan=True, acks=None):
    """Bỏ vấn đề theo dõi riêng (thiếu bản EN/VI) và vấn đề đã chấp nhận."""
    acks = acks if acks is not None else _ack_set()
    return [i for i in issues if i["ma"] not in KHONG_TINH and not (an_chap_nhan and da_chap_nhan(i, acks))]


# ---------------------------------------------------------------- tổng hợp theo loại
def tong_hop(cur, prev=None, acks=None):
    """cur / prev = danh sách vấn đề (đã lọc). → list loại vấn đề:
    {loai, nhom, nhom_con, ten, muc_do (nặng nhất), so_url, truoc, chenh, moi: [url], het: [url], items: [...]}"""
    acks = acks if acks is not None else _ack_set()
    by = defaultdict(list)
    for i in cur:
        by[loai(i)].append(i)
    pby = defaultdict(set)
    for i in prev or []:
        pby[loai(i)].add(i["url"])
    keys = set(by) | (set(pby) if prev is not None else set())
    out = []
    for k in keys:
        items = by.get(k, [])
        urls = {i["url"] for i in items}
        info = thong_tin(items[0] if items else k)
        muc = min((i["muc_do"] for i in items), key=THU_TU_MUC.get, default="thong_tin")
        out.append({"loai": k, **info, "muc_do": muc, "so_url": len(urls), "so_muc": len(items),
                    "truoc": len(pby.get(k, set())) if prev is not None else None,
                    "chenh": (len(urls) - len(pby.get(k, set()))) if prev is not None else None,
                    "moi": sorted(urls - pby.get(k, set())) if prev is not None else [],
                    "het": sorted(pby.get(k, set()) - urls) if prev is not None else [],
                    "items": items, "chap_nhan_ca_loai": (k, "*") in acks})
    out.sort(key=lambda t: (NHOM_LON.index(t["nhom"]) if t["nhom"] in NHOM_LON else 99, t["nhom_con"],
                            0 if t["so_url"] else 1, THU_TU_MUC[t["muc_do"]], -t["so_url"]))
    return out


def dem_muc(issues):
    c = Counter(i["muc_do"] for i in issues)
    return {k: c.get(k, 0) for k in THU_TU_MUC}
