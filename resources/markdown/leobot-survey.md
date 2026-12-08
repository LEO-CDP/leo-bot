# LEO BOT — AI Platform Cost Assessment

**Mục tiêu:** Khảo sát nhu cầu sử dụng và quy mô triển khai LEO Bot nhằm ước tính chi phí hạ tầng, AI Model, lưu trữ dữ liệu và tích hợp hệ thống.

---

## A. Quy mô dữ liệu và AI Knowledge Index

### A1. Tổng dung lượng dữ liệu hiện có cần đưa vào AI Knowledge Base?
- type: radio
- required: true
- options:
  - Dưới 10 GB
  - 10–50 GB
  - 50–100 GB
  - 100–500 GB
  - 500 GB–1 TB
  - 1–5 TB
  - Trên 5 TB
  - Chưa xác định

### A2. Các loại dữ liệu cần đưa vào AI Knowledge Base?
- type: checkbox
- required: true
- options:
  - PDF / Word / Excel / PowerPoint
  - Hình ảnh và tài liệu scan
  - Email và nội dung trao đổi
  - Website và nội dung trực tuyến
  - Database (PostgreSQL, MySQL, SQL Server...)
  - CRM / ERP
  - Hồ sơ pháp lý và hợp đồng
  - Dữ liệu dự án bất động sản
  - Bản đồ, bản vẽ và tài liệu kỹ thuật
  - Khác

### A3. Dữ liệu có cần cập nhật thường xuyên không?
- type: radio
- required: true
- options:
  - Một lần khi triển khai
  - Hằng ngày
  - Hằng tuần
  - Hằng tháng
  - Theo thời gian thực (Real-time)
  - Chưa xác định

### A4. Tần suất cập nhật dữ liệu ước tính?
- type: radio
- required: false
- options:
  - Dưới 100 tài liệu/ngày
  - 100–1.000 tài liệu/ngày
  - 1.000–10.000 tài liệu/ngày
  - Trên 10.000 tài liệu/ngày
  - Không áp dụng

### A5. Có cần phân quyền truy cập dữ liệu theo phòng ban, dự án hoặc pháp nhân không?
- type: radio
- required: true
- options:
  - Không, tất cả người dùng truy cập chung
  - Có, theo phòng ban
  - Có, theo dự án
  - Có, theo pháp nhân (Legal Entity)
  - Có, kết hợp nhiều cấp phân quyền
  - Chưa xác định

### A6. Có cần lưu trữ lịch sử hội thoại và dữ liệu tương tác của người dùng không?
- type: radio
- required: true
- options:
  - Không cần
  - 30 ngày
  - 90 ngày
  - 180 ngày
  - 1 năm
  - Trên 1 năm

---

## B. Người dùng và mức độ sử dụng

### B1. Tổng số người dùng dự kiến?
- type: radio
- required: true
- options:
  - Dưới 20 người
  - 20–50 người
  - 50–100 người
  - 100–300 người
  - 300–500 người
  - Trên 500 người

### B2. Số lượng người dùng sử dụng đồng thời cao nhất?
- type: radio
- required: true
- options:
  - Dưới 5 người
  - 5–10 người
  - 10–30 người
  - 30–50 người
  - 50–100 người
  - Trên 100 người
  - Chưa xác định

### B3. Tần suất sử dụng LEO Bot?
- type: radio
- required: true
- options:
  - Thỉnh thoảng (vài lần/tháng)
  - 1–5 lần/ngày
  - 5–20 lần/ngày
  - 20–50 lần/ngày
  - Trên 50 lần/ngày
  - Chưa xác định

### B4. Những phòng ban nào sẽ sử dụng LEO Bot?
- type: checkbox
- required: true
- options:
  - Ban Tổng Giám đốc (CEO / Board)
  - Kinh doanh / Sales
  - Marketing
  - Đầu tư và Phát triển dự án
  - Pháp chế
  - Định giá / Thẩm định bất động sản
  - Quản lý dự án
  - Tài chính / Kế toán
  - Nhân sự (HR)
  - Công nghệ thông tin (IT)
  - Chăm sóc khách hàng
  - Khác

### B5. Các tác vụ AI cụ thể theo phòng ban?
- type: checkbox
- required: true
- options:
  - Tra cứu và hỏi đáp tài liệu nội bộ
  - Tóm tắt hợp đồng, hồ sơ pháp lý
  - Tra cứu thông tin dự án và quỹ đất
  - Phân tích quy hoạch và pháp lý bất động sản
  - Hỗ trợ định giá đất và bất động sản
  - Phân tích thị trường và đối thủ
  - Soạn thảo báo cáo, đề xuất và văn bản
  - Phân tích dữ liệu kinh doanh và doanh thu
  - Hỗ trợ quy trình bán hàng và chăm sóc khách hàng
  - Tra cứu quy trình và chính sách nhân sự
  - Hỗ trợ IT và lập trình
  - Tạo nội dung marketing
  - Tạo hình ảnh phục vụ marketing
  - Khác

### B6. Mô tả thêm các tác vụ AI quan trọng theo phòng ban.
- type: textarea
- required: false
- placeholder: Ví dụ: Phòng Pháp chế cần kiểm tra điều khoản hợp đồng; Phòng Đầu tư cần phân tích pháp lý và định giá quỹ đất...

---

## C. Nhu cầu sử dụng AI Model

### C1. Mục đích sử dụng AI chính?
- type: checkbox
- required: true
- options:
  - Hỏi đáp kiến thức nội bộ (RAG)
  - Phân tích và lập luận chuyên sâu
  - Tóm tắt và xử lý tài liệu
  - Phân tích dữ liệu và tạo báo cáo
  - Viết nội dung và hỗ trợ công việc
  - Tạo hình ảnh
  - Chatbot phục vụ khách hàng bên ngoài
  - Tự động hóa quy trình (AI Agent)
  - Khác

### C2. Mức độ sử dụng AI dự kiến?
- type: radio
- required: true
- options:
  - Cơ bản: hỏi đáp, tra cứu thông tin
  - Trung bình: hỏi đáp và xử lý tài liệu thường xuyên
  - Chuyên sâu: phân tích nhiều bước, lập luận và xử lý dữ liệu
  - Kết hợp nhiều mức độ theo từng phòng ban
  - Chưa xác định

### C3. Có yêu cầu sử dụng AI Model chuyên biệt hoặc triển khai riêng không?
- type: radio
- required: true
- options:
  - Không, sử dụng AI Model qua API
  - Có, cần AI Model triển khai trên hạ tầng riêng
  - Có, cần kết hợp cả API và mô hình nội bộ
  - Chưa xác định

---

## D. Nhu cầu tạo hình ảnh (AI Image Generation)

### D1. Doanh nghiệp có nhu cầu tạo hình ảnh bằng AI không?
- type: radio
- required: true
- options:
  - Không có nhu cầu
  - Có, sử dụng thỉnh thoảng
  - Có, sử dụng thường xuyên
  - Chưa xác định

### D2. Mục đích tạo hình ảnh?
- type: checkbox
- required: false
- options:
  - Hình ảnh marketing và quảng cáo
  - Hình ảnh dự án bất động sản
  - Phối cảnh và ý tưởng thiết kế
  - Hình ảnh đăng mạng xã hội
  - Infographic và báo cáo
  - Hình ảnh minh họa cho nội dung
  - Khác

### D3. Số lượng hình ảnh dự kiến tạo mỗi tháng?
- type: radio
- required: false
- options:
  - Dưới 100 hình
  - 100–500 hình
  - 500–1.000 hình
  - 1.000–5.000 hình
  - Trên 5.000 hình
  - Chưa xác định

---

## E. Tích hợp Zalo OA

### E1. Doanh nghiệp có nhu cầu kết nối Zalo Official Account (Zalo OA) với LEO Bot không?
- type: radio
- required: true
- options:
  - Không có nhu cầu
  - Có, dùng để tư vấn và trả lời khách hàng
  - Có, dùng để tra cứu thông tin dự án
  - Có, dùng để chăm sóc khách hàng và tự động hóa hội thoại
  - Có, cần kết hợp nhiều mục đích
  - Chưa xác định

### E2. Số lượng Zalo OA cần kết nối?
- type: radio
- required: false
- options:
  - 1 OA
  - 2–5 OA
  - 6–10 OA
  - Trên 10 OA
  - Chưa xác định

### E3. Số lượng hội thoại Zalo dự kiến mỗi tháng?
- type: radio
- required: false
- options:
  - Dưới 1.000
  - 1.000–5.000
  - 5.000–10.000
  - 10.000–50.000
  - Trên 50.000
  - Chưa xác định

### E4. Các chức năng mong muốn trên Zalo OA?
- type: checkbox
- required: false
- options:
  - Tự động trả lời bằng AI
  - Tra cứu thông tin dự án
  - Tư vấn sản phẩm bất động sản
  - Chuyển tiếp hội thoại cho nhân viên
  - Thu thập thông tin khách hàng (Lead)
  - Đồng bộ lịch sử hội thoại về CRM
  - Gửi thông báo tự động
  - Khác

---

## F. Search Plugin for ChatGPT

### F1. Doanh nghiệp có nhu cầu tích hợp LEO Bot với ChatGPT thông qua Search Plugin / GPT Search Integration không?
- type: radio
- required: true
- options:
  - Không có nhu cầu
  - Có, người dùng muốn hỏi đáp dữ liệu nội bộ trực tiếp trên ChatGPT
  - Có, muốn kết nối ChatGPT với một số Knowledge Base được cấp quyền
  - Chưa xác định, cần tư vấn thêm

### F2. Phương thức truy cập mong muốn?
- type: radio
- required: false
- options:
  - Người dùng truy cập qua ChatGPT và xác thực với hệ thống doanh nghiệp
  - Chỉ người dùng được cấp quyền mới truy cập được dữ liệu
  - Kết nối thông qua tài khoản ChatGPT của doanh nghiệp
  - Chưa xác định

### F3. Yêu cầu bảo mật dữ liệu?
- type: checkbox
- required: false
- options:
  - Dữ liệu gốc luôn lưu trên server nội bộ
  - ChatGPT chỉ được phép truy vấn thông qua API Gateway
  - Phân quyền dữ liệu theo từng người dùng
  - Ghi log và kiểm soát lịch sử truy vấn
  - Không cho phép truy cập dữ liệu ngoài phạm vi được cấp quyền
  - Không gửi tài liệu gốc hoặc dữ liệu nhạy cảm ra bên ngoài
  - Chưa xác định, cần tư vấn kiến trúc

### F4. Doanh nghiệp có chấp nhận việc nội dung câu hỏi và phần dữ liệu liên quan được gửi tới nhà cung cấp AI bên ngoài để xử lý không?
- type: radio
- required: true
- options:
  - Không, yêu cầu xử lý hoàn toàn trong hạ tầng nội bộ
  - Có, nếu đáp ứng các điều kiện bảo mật và hợp đồng dữ liệu
  - Có, với dữ liệu đã được ẩn danh hoặc loại bỏ thông tin nhạy cảm
  - Chưa xác định, cần tư vấn thêm

---

## G. Yêu cầu hạ tầng và bảo mật

### G1. Mô hình triển khai mong muốn?
- type: radio
- required: true
- options:
  - Cloud (AWS / Azure / Google Cloud)
  - On-premise tại trung tâm dữ liệu doanh nghiệp
  - Hybrid Cloud và On-premise
  - Chưa xác định

### G2. Yêu cầu về xác thực và phân quyền?
- type: checkbox
- required: false
- options:
  - Đăng nhập bằng tài khoản riêng
  - SSO (Microsoft Entra ID / Google Workspace)
  - Phân quyền theo phòng ban
  - Phân quyền theo dự án và pháp nhân
  - Audit Log và theo dõi hoạt động
  - Khác

### G3. Có yêu cầu giới hạn ngân sách hàng tháng không?
- type: radio
- required: false
- options:
  - Dưới 5 triệu VNĐ/tháng
  - 5–10 triệu VNĐ/tháng
  - 10–30 triệu VNĐ/tháng
  - 30–50 triệu VNĐ/tháng
  - 50–100 triệu VNĐ/tháng
  - Trên 100 triệu VNĐ/tháng
  - Chưa xác định

### G4. Thời gian dự kiến triển khai?
- type: radio
- required: true
- options:
  - Trong 1 tháng
  - 1–3 tháng
  - 3–6 tháng
  - Trên 6 tháng
  - Chưa xác định

---

## H. Thông tin liên hệ

### H1. Tên doanh nghiệp
- type: text
- required: true
- maps_to: company_name
- placeholder: Nhập tên doanh nghiệp

### H2. Người phụ trách khảo sát
- type: text
- required: true
- maps_to: respondent_name
- placeholder: Họ và tên

### H3. Chức vụ / Phòng ban
- type: text
- required: false
- placeholder: Ví dụ: IT Manager, CEO, HR Manager

### H4. Email liên hệ
- type: email
- required: true
- maps_to: respondent_email
- placeholder: name@company.com

### H5. Số điện thoại
- type: tel
- required: false
- maps_to: respondent_phone
- placeholder: Nhập số điện thoại

### H6. Ghi chú hoặc yêu cầu bổ sung
- type: textarea
- required: false
- placeholder: Các yêu cầu khác liên quan đến triển khai LEO Bot...
