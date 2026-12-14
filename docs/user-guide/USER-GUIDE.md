# Hướng dẫn sử dụng LEO Bot cho bất động sản

Tài liệu này hướng dẫn người dùng doanh nghiệp sử dụng LEO Bot để quản lý dữ liệu dự án,
khách hàng, cơ hội đầu tư, KPI, tài liệu công khai và các hành động điều hành.

Tài liệu dùng cho dashboard nội bộ và trang tri thức công khai. Nội dung, menu và nút
thao tác có thể thay đổi theo vai trò và quyền truy cập của từng người dùng.

## 1. Vai trò và phạm vi truy cập

LEO Bot phân quyền theo vai trò, pháp nhân, phòng ban và dữ liệu được cấp quyền.
Một vai trò có thể:

- xem thông tin;
- xử lý dữ liệu;
- tạo hoặc cập nhật hồ sơ;
- phê duyệt tài liệu;
- quản lý người dùng;
- hoặc chỉ truy cập một phần của Dashboard.

Các vai trò doanh nghiệp phổ biến gồm:

| Vai trò | Phạm vi sử dụng chính |
|---|---|
| Super Admin | Quản trị nền tảng, người dùng, vai trò và nhật ký hệ thống |
| CEO / Executive | Dashboard điều hành, báo cáo, KPI, cơ hội đầu tư và hành động quản lý |
| Business Director | Dự án, đơn vị căn hộ, KPI, pipeline bán hàng và hiệu suất đội ngũ |
| Sales | Khách hàng, lead, dự án, tồn kho căn và cơ hội bán hàng |
| Marketing / PR / Branding | Tài liệu, khảo sát, công bố thông tin và nội dung công khai |
| Finance / Accounting | KPI tài chính, công nợ, ngân sách, kế toán và báo cáo |
| Legal / Compliance | Pháp nhân, nghĩa vụ pháp lý, tài liệu và kiểm tra tuân thủ |
| HR / Office / IT / Security | Nhân sự, vận hành văn phòng, công nghệ và kiểm soát truy cập |

Người dùng chỉ thấy menu hoặc nút phù hợp với quyền của mình. Không có quyền
không tự động tạo quyền truy cập dữ liệu nhạy cảm.

## 2. Đăng nhập và đổi vai trò

1. Mở trang Dashboard hoặc màn hình đăng nhập do tổ chức cung cấp.
2. Nhập tên đăng nhập và mật khẩu; hoặc đăng nhập SSO nếu hệ thống được cấu hình.
3. Sau đăng nhập, hệ thống hiển thị trang mặc định theo quyền.
4. Nếu tài khoản được gán nhiều vai trò, chọn vai trò trong menu tài khoản.
5. Thay đổi vai trò có thể làm thay đổi menu, dữ liệu và nút thao tác.

Nếu tài khoản không truy cập được một nhóm dữ liệu:

- không gửi mật khẩu hoặc quyền cho người khác;
- liên hệ Super Admin, IT hoặc người phụ trách phân quyền;
- kiểm tra vai trò hiện tại trước khi báo sự cố.

## 3. Cấu trúc thanh menu

Thanh menu được bố trí theo quy trình làm việc của doanh nghiệp bất động sản:

### 3.1. PLATFORM

**LEO AI Chatbot**

Đặt câu hỏi bằng ngôn ngữ tự nhiên dựa trên dữ liệu được tổ chức cho phép.
Có thể hỏi về dự án, quỹ căn, giao dịch, công nợ, khách hàng, KPI hoặc tài liệu.

Trả lời cần được kiểm tra bằng trích dẫn bằng chứng nội bộ. Nếu thiếu dữ liệu,
LEO Bot phải nêu rõ giới hạn thay vì tự suy đoán.

### 3.2. EXECUTIVE WORKSPACE

Nhóm dành cho tổng quan điều hành và quyết định kinh doanh:

- **Bảng điều khiển:** tổng quan trạng thái hệ thống, tổ chức, dự án, KPI và hoạt động.
- **Tổng quan điều hành:** bản tin mới nhất, thay đổi, rủi ro, quyết định và hành động.
- **Danh sách cơ hội đầu tư:** theo dõi cơ hội đất/dự án theo giai đoạn và xác minh.
- **Hiệu suất dự án & bán hàng:** theo dõi kết quả dự án, tồn kho và KPI bán hàng.

### 3.3. PORTFOLIO & SALES

Nhóm dành cho danh mục bất động sản và quan hệ khách hàng:

- **Dự án & tồn kho:** quản lý dự án, trạng thái và thông tin bán hàng.
- **Tồn kho căn:** quản lý từng căn hộ, diện tích, giá, trạng thái và lịch sử.
- **Cơ hội đầu tư:** quản lý quỹ đất, giá chào, pháp nhân và responsible team.
- **Hồ sơ khách hàng:** quản lý khách hàng, lead, đối tác, nhân viên và khách ẩn danh.
- **Khảo sát:** tạo, xem và phân tích khảo sát nhu cầu, phản hồi hoặc dịch vụ.

Thứ tự menu được tối ưu theo luồng:

```text
Xem dự án → Xem tồn kho căn → Tạo hoặc theo dõi cơ hội
→ Quản lý khách hàng/lead → Thu thập thêm bằng khảo sát
```

### 3.4. INSIGHTS & OPERATIONS

Nhóm dành cho phân tích, pháp lý và vận hành:

- **Business KPIs:** xem và quản lý định nghĩa, giá trị và trạng thái dữ liệu.
- **Legal Entities:** quản lý pháp nhân, quan hệ sở hữu và vai trò trách nhiệm.
- **Knowledge Sources:** quản lý tài liệu, nguồn công khai/nội bộ, phê duyệt và lập chỉ mục.
- **Processing & Indexing Jobs:** theo dõi tác vụ nạp, xử lý và lập chỉ mục dữ liệu.

### 3.5. ADMINISTRATION

Nhóm dành cho quản trị:

- **Activity & Audit:** xem lịch sử hành động và dấu vết thay đổi.
- **Role Permissions:** kiểm tra và cấu hình quyền theo vai trò.
- **User Management:** quản lý người dùng, vai trò và trạng thái tài khoản.

Menu được tự động ẩn những nhóm không phù hợp với quyền hiện tại.

## 4. LEO AI Chatbot

### 4.1. Cách đặt câu hỏi

Nên đặt câu hỏi rõ ràng theo ngữ cảnh:

- tên dự án;
- thời gian;
- khu vực;
- chỉ tiêu;
- loại nguồn dữ liệu;
- dạng kết quả mong muốn.

Ví dụ:

- “Tổng hợp tình hình tồn kho dự án ENTERPRISE River Park.”
- “Dự án nào có công nợ quá hạn vượt ngưỡng?”
- “Căn hộ nào có 2 phòng ngủ trong ngân sách 3–4 tỷ?”
- “Liệt kê hành động pháp lý cần xử lý trong 14 ngày.”

### 4.2. Cách đọc câu trả lời

Câu trả lời tốt cần có:

- câu kết luận ngắn;
- số liệu hoặc dữ liệu hỗ trợ;
- nguồn hoặc trích dẫn;
- hạn chế và điều kiện;
- bước làm tiếp theo.

Không sử dụng câu trả lời AI làm căn cứ pháp lý, định giá hoặc quyết định đầu tư cuối
cùng nếu hệ thống chưa được xác nhận bởi người có thẩm quyền.

## 5. Bảng điều khiển

Bảng điều khiển cho thấy tình trạng tổng thể của danh mục và tổ chức.

Người dùng nên kiểm tra:

- số dự án đang hoạt động;
- quỹ căn đang mở bán;
- cơ hội đầu tư;
- hồ sơ khách hàng;
- KPI mới hoặc chưa xác minh;
- rủi ro, công nợ và vấn đề pháp lý;
- tác vụ xử lý dữ liệu gần đây.

Nếu số liệu bất thường, chọn bộ lọc hoặc mở module liên quan để kiểm tra bản ghi gốc.

## 6. Tổng quan điều hành

### 6.1. Nội dung bản tin

**Bản tin điều hành** gồm:

- **Key changes:** biến động đáng chú ý.
- **Key risks:** rủi ro chính, mức độ và người phụ trách.
- **Decisions needed:** quyết định cần lãnh đạo phê duyệt.
- **Actions to take:** việc cần làm, owner, priority và due date.

### 6.2. Tạo hành động từ rủi ro hoặc quyết định

Nếu vai trò có quyền quản lý:

1. Mở **Tổng quan điều hành**.
2. Chọn **Create risk review** hoặc **Create decision action**.
3. Modal hành động mở ra.
4. Kiểm tra:
   - tên hành động;
   - mô tả;
   - người phụ trách;
   - đơn vị phụ trách;
   - mức ưu tiên;
   - hạn hoàn tất.
5. Chọn **Create action**.

Hành động sẽ được lưu và liên kết với bản tin điều hành hiện tại.

### 6.3. Thay đổi hành động

Mỗi hành động có thể:

- **Edit:** thay đổi tên, mô tả, owner, đơn vị, priority hoặc due date.
- **Assign:** chuyển từ Open sang Assigned.
- **Start:** chuyển sang In progress.
- **Block:** chuyển từ In progress sang Blocked.
- **Resolve:** hoàn tất hành động và yêu cầu nhập resolution summary.
- **Cancel:** hủy hành động sau xác nhận.

### 6.4. Bộ lọc trạng thái

Bảng Actions to take hỗ trợ lọc:

- All;
- Open;
- In progress;
- Blocked;
- Resolved;
- Cancelled.

Bộ lọc hiển thị số lượng đang xem trên tổng số hành động.

### 6.5. Quy tắc trạng thái

Luồng trạng thái chuẩn:

```text
Open → Assigned → In progress → Resolved
                         ↘
                          Blocked → In progress
                         ↘
                          Cancelled
```

Không thể chuyển trạng thái terminal trở lại bằng nút thông thường.
Resolved và Cancelled yêu cầu hệ thống lưu dữ liệu kết thúc; Resolve bắt buộc nhập
resolution summary.

### 6.6. Hạn chót

Hành động chưa resolved/cancelled và đã quá hạn được đánh dấu màu đỏ.
Hạn chót nên được cập nhật tại modal Edit thay vì tạo hành động trùng lặp.

## 7. Danh sách cơ hội đầu tư

Trang **Investment Pipeline** hiển thị:

- tên cơ hội;
- mã cơ hội;
- pháp nhân;
- trạng thái lifecycle;
- trạng thái xác minh;
- giá chào;
- đội phụ trách;
- số kịch bản;
- số báo cáo.

Người dùng có thể:

1. Nhấn tên cơ hội hoặc nút xem.
2. Mở modal **Opportunity Analysis**.
3. Xem địa chỉ, giá, diện tích, pháp nhân và responsible team.
4. Chuyển tab:
   - Investment scenarios;
   - Investment reports;
   - Map.

### 7.1. Investment scenarios

Các kịch bản được phân biệt bằng màu:

- **Base:** xanh dương, kịch bản tham chiếu.
- **Downside:** đỏ, kịch bản rủi ro hoặc kịch bản bi quan.
- **Upside:** xanh lá, kịch bản tăng trưởng hoặc lạc quan.

Mỗi kịch bản hiển thị:

- assumptions;
- results;
- calculation version;
- currency;
- calculated at;
- trạng thái.

Kết quả tài chính chỉ mang tính mô phỏng trong demo. Giá trần và margin không thay
thế định giá chuyên nghiệp, thẩm định pháp lý hoặc quyết định hội đồng đầu tư.

### 7.2. Investment reports

Report có thể chứa:

- quality summary;
- source snapshot;
- citations;
- người tạo và người duyệt;
- trạng thái và phiên bản.

Người dùng nên kiểm tra source snapshot và citation trước khi dùng kết quả.

## 8. Hiệu suất dự án và bán hàng

Trang này hỗ trợ theo dõi:

- project inventory;
- available/hold/sold units;
- sales funnel;
- profile khách hàng theo dự án;
- transaction hoặc lead stage;
- KPI theo thời gian;
- trạng thái freshness và quality của dữ liệu.

Khi kiểm tra một dự án:

1. Chọn dự án trong bộ lọc.
2. Xem bảng KPI và cảnh báo.
3. Mở hồ sơ khách hàng theo dự án nếu được cấp quyền.
4. Đối chiếu dữ liệu nguồn trước khi chuyển thành quyết định hoặc báo cáo.

## 9. Dự án và tồn kho căn

### 9.1. Dự án

Hồ sơ dự án có thể gồm:

- mã dự án;
- tên và địa điểm;
- pháp nhân;
- trạng thái dự án;
- sales approval status;
- thông tin bàn giao;
- nguồn và thời điểm dữ liệu.

### 9.2. Căn hộ

Hồ sơ căn có thể gồm:

- mã căn;
- loại căn;
- diện tích;
- số phòng;
- giá niêm yết;
- inventory status;
- dự án liên quan;
- quyền xem và chỉnh sửa.

Nên sử dụng tên và trạng thái nhất quán. Không nhập trạng thái Sell/VN hoặc dữ liệu
không thống nhất giữa unit, project và sales lead.

## 10. Hồ sơ khách hàng

Hồ sơ có thể thuộc loại:

- customer;
- lead;
- partner;
- employee;
- anonymous.

Khi xem hồ sơ, người dùng có thể kiểm tra:

- thông tin liên hệ;
- nguồn khách hàng;
- sở thích căn hộ;
- ngân sách;
- dự án quan tâm;
- lead stage;
- giao dịch;
- hoạt động gần nhất.

Không chia sẻ PII ngoài phạm vi được cấp. Anonymous profile có thể được sử dụng cho
nhóm hành vi mà không cần định danh.

## 11. Khảo sát

Khảo sát hỗ trợ thu thập:

- nhu cầu nhà ở;
- ngân sách;
- thời gian mua;
- loại căn;
- mức quan tâm;
- phản hồi sau tham quan;
- đánh giá đối tác hoặc nhân viên.

Quy trình sử dụng:

1. Chọn khảo sát.
2. Kiểm tra Markdown/schema và phiên bản.
3. Gửi khảo sát công khai hoặc QR nếu được phép.
4. Theo dõi response status.
5. Đối chiếu câu trả lời với profile hoặc lead liên quan.

Không chỉnh sửa câu trả lời đã gửi; tạo phiên bản mới hoặc hủy bỏ theo quy trình kiểm toán.

## 12. Business KPIs

KPI cần được đọc cùng ngữ cảnh:

- actual;
- target;
- variance;
- unit;
- currency;
- as-of date;
- snapshot version;
- quality status;
- data status.

Khi KPI có màu xanh lá hoặc đỏ:

- xanh lá không tự động nghĩa là “đạt mục tiêu”, chỉ là theo quy tắc hiển thị;
- đỏ cần kiểm tra dữ liệu gốc;
- stale hoặc conflict phải được xác minh trước khi dùng để ra quyết định.

## 13. Knowledge Sources

Knowledge Sources là dữ liệu nền cho LEO AI và public knowledge.

Tài liệu nên có:

- tên và mã tài liệu;
- version;
- effective date;
- approved by;
- owner unit;
- visibility scope;
- public_slug nếu công khai;
- nguồn gốc;
- trạng thái duyệt.

Quy trình khuyến nghị:

1. Tải hoặc tạo knowledge source.
2. Kiểm tra nội dung và quyền công khai.
3. Submit for review nếu được yêu cầu.
4. Người có thẩm quyền approve.
5. Chờ ingestion/indexing hoàn tất.
6. Kiểm tra bằng câu hỏi thực tế.

Không công khai tài liệu có PII, bí mật thương mại hoặc chưa được phê duyệt.

## 14. Trang tri thức công khai

Trang tri thức công khai là giao diện chat không cần tài khoản.

### 14.1. Cách sử dụng

- Mở URL dạng `/knowledge/{public_slug}?tenant={tenant}`.
- Trang tải thông tin tài liệu công khai.
- Nhập câu hỏi trong ô ở cuối trang.
- Nhấn nút gửi hoặc Enter.
- Xem câu trả lời và evidence sources.
- Chọn câu hỏi 5W1H để hỏi nhanh.

### 14.2. Nhóm câu hỏi 5W1H

- **What? / Là gì?** nội dung chính.
- **Who? / Liên quan ai?** đối tượng hoặc stakeholder.
- **When? / Khi nào?** ngày, mốc hoặc hạn.
- **Where? / Ở đâu?** phạm vi địa lý hoặc áp dụng.
- **Why? / Tại sao?** mục đích, lý do hoặc căn cứ.
- **How? / Bằng cách nào?** quy trình hoặc cách thực hiện.

### 14.3. Thao tác trên mobile

- Chat chỉ cuộn trong vùng tin nhắn.
- Thanh composer nằm cố định dưới.
- Nút làm mới ở góc trên có kích thước lớn để dễ chạm.
- Nhấn logo LEO để reload trang công khai hiện tại.
- Ngôn ngữ có thể đổi bằng menu Tiếng Việt/English.
- Khi bàn phím mở, header có thể thu gọn để tăng vùng chat.

Trang công khai chỉ trả lời trong phạm vi tài liệu đã được duyệt.

## 15. Xử lý bảng, modal và thanh công cụ

### 15.1. Bảng dữ liệu

- Mô tả theo cột: tên, trạng thái, giá trị, responsible team.
- Nhấn tên hoặc nút mở để xem chi tiết.
- Trạng thái có màu:
  - xanh lá: hoàn tất hoặc xác minh;
  - xanh dương: đang xem xét hoặc chuyển tiếp;
  - vàng: chờ xử lý hoặc chưa đầy đủ;
  - đỏ: từ chối, thất bại hoặc rủi ro.
- Trên màn hình nhỏ, bảng có thể cuộn ngang thay vì cắt chữ.

### 15.2. Modal

Modal nên được đóng sau khi hoàn tất hoặc khi người dùng nhấn Close/Esc.
Khối dữ liệu dài nằm trong vùng cuộn; footer hành động luôn được giữ rõ.

Trên PC, Opportunity Analysis dùng modal rộng để so sánh:

- metadata;
- assumptions;
- results;
- reports;
- map.

Trên mobile, modal chuyển sang gần toàn màn hình để bảo toàn khả năng cuộn.

## 16. Quy tắc tốt khi thao tác

1. Luôn kiểm tra tenant, vai trò và ngữ cảnh trước khi xử lý.
2. Không dựa duy nhất vào output AI.
3. Kiểm tra giá trị actual, target, effective date và source.
4. Không chỉnh dữ liệu cũ; tạo bản cập nhật hoặc action theo quy trình.
5. Gắn owner và due date cho hành động.
6. Viết resolution summary khi Resolve.
7. Không hủy hành động khi chưa xác nhận tác động.
8. Không công khai tài liệu PII hoặc chưa duyệt.
9. Dùng filters trước khi bulk action hoặc export.
10. Dùng Audit Log để truy vết thay đổi quan trọng.

## 17. Xử lý sự cố thường gặp

| Tình huống | Cách xử lý |
|---|---|
| Không thấy menu | Kiểm tra vai trò, quyền view/manage và refresh trang |
| Không mở được modal | Đóng modal đang mở, refresh hoặc đăng nhập lại |
| Không tạo được action | Kiểm tra quyền executive-brief/manage và tiêu đề bắt buộc |
| Resolve bị từ chối | Nhập resolution summary không để trống |
| Không chuyển trạng thái | Kiểm tra luồng trạng thái hợp lệ |
| Không tìm thấy tài liệu công khai | Kiểm tra public slug, tenant, trạng thái approved và effective date |
| KPI hoặc báo cáo sai | Kiểm tra source snapshot, quality status và snapshot version |
| Phiên đăng nhập hết hạn | Đăng nhập lại; không chia sẻ session_id |

## 18. Checklist trước quyết định điều hành

Trước khi phê duyệt hoặc gửi quyết định:

- [ ] Kiểm tra người sở hữu dữ liệu.
- [ ] Kiểm tra effective date và last update.
- [ ] Kiểm tra dữ liệu nguồn hoặc citation.
- [ ] Kiểm tra role/permission của người thao tác.
- [ ] Kiểm tra risk và decision cần đưa ra.
- [ ] Gán owner và due date.
- [ ] Ghi resolution hoặc lý do hủy.
- [ ] Kiểm tra Audit Log sau thay đổi quan trọng.
