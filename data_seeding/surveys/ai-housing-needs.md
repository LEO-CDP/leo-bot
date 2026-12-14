# KHẢO SÁT NHU CẦU AI TRONG LĨNH VỰC NHÀ Ở

**Mục tiêu:** Khảo sát nhu cầu ứng dụng AI trong tìm kiếm, mua bán, cho thuê và định giá nhà ở tại Việt Nam.

---

## A. Nhu cầu bất động sản

### A1. Loại hình nhà ở quan tâm?
- type: checkbox
- required: true
- options:
  - Căn hộ chung cư
  - Nhà phố / Nhà riêng
  - Biệt thự / Nhà liền kề
  - Đất nền
  - Nhà cho thuê

### A2. Mục đích sử dụng?
- type: radio
- required: true
- options:
  - Mua để ở
  - Mua để đầu tư
  - Thuê nhà
  - Bán / Cho thuê bất động sản
  - Môi giới bất động sản

## B. Nhu cầu ứng dụng AI

### B1. Bạn mong muốn AI hỗ trợ những công việc nào?
- type: checkbox
- required: true
- options:
  - Tìm kiếm nhà theo vị trí và ngân sách
  - Tư vấn mua / thuê nhà
  - Định giá bất động sản
  - So sánh giá nhà trong khu vực
  - Phân tích pháp lý và quy hoạch
  - Phân tích tiềm năng đầu tư
  - Tìm kiếm và kết nối môi giới
  - Khác

### B2. Kênh tương tác mong muốn?
- type: checkbox
- required: true
- options:
  - Website
  - Zalo
  - Facebook Messenger
  - Mobile App
  - ChatGPT

## C. Ngân sách và thông tin liên hệ

### C1. Ngân sách mua hoặc thuê nhà dự kiến?
- type: radio
- required: false
- options:
  - Dưới 1 tỷ VNĐ
  - 1–3 tỷ VNĐ
  - 3–5 tỷ VNĐ
  - 5–10 tỷ VNĐ
  - 10–20 tỷ VNĐ
  - Trên 20 tỷ VNĐ
  - Chưa xác định

### C2. Thông tin liên hệ
- type: text
- required: true
- maps_to: respondent_name
- placeholder: Họ và tên

- type: email
- required: true
- maps_to: respondent_email
- placeholder: Email liên hệ

- type: tel
- required: false
- maps_to: respondent_phone
- placeholder: Số điện thoại
