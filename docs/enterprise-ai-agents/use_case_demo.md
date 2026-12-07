# ENTERPRISE AI – Bộ use case


Bản đồ năng lực • Use case • Tình huống demo • Ngân sách và KPI \| ENTERPRISE AI

*ĐỊNH HƯỚNG*: Đồng hành cùng ENTERPRISE nâng năng lực kinh doanh, kiểm soát rủi ro và mở rộng quy mô – không chỉ cung cấp phần mềm hay tài khoản AI.

## Mục lục

* A. Cách hiểu chương trình và nguyên tắc thiết kế
* B. Bản đồ năng lực theo 3 chuỗi giá trị
* C. Các nhóm trợ lý AI theo phòng ban
* D. Danh mục use case ưu tiên và cách vận hành
* E. Tình huống demo cho Chủ tịch và Ban điều hành
* F. Kiến trúc dữ liệu, phân quyền và an toàn
* G. Lộ trình bán hàng, triển khai và mở rộng
* H. Ngân sách, mô hình chi phí và cách nghiệm thu
* I. Bộ KPI và phương pháp chứng minh hiệu quả
* J. Dữ liệu ENTERPRISE cần cung cấp ở Giai đoạn 0
* K. Kết luận
# A. Cách hiểu chương trình và nguyên tắc thiết kế

Tài liệu này mô tả một chương trình nâng năng lực vận hành của ENTERPRISE bằng AI. AI không thay thế hệ thống kế toán, quản lý dự án,  CRM/CDP hay con người có thẩm quyền. AI là lớp trợ lý giúp nhân sự truy cập thông tin đúng quyền, xử lý tác vụ lặp lại, tổng hợp dữ liệu và chuẩn bị phương án để người phụ trách quyết định.

| Nguyên tắc | Ý nghĩa thực tế |
| ----- | ----- |
| Bắt đầu từ nghiệp vụ | Mỗi use case phải gắn với một vấn đề thật, một chủ quy trình và một chỉ số đo; không triển khai chỉ vì công nghệ mới. |
| Dữ liệu có chủ sở hữu | Mỗi bảng dữ liệu/tài liệu phải có đơn vị chịu trách nhiệm, ngày cập nhật, phiên bản và trạng thái hiệu lực. |
| AI có giới hạn | AI có thể gợi ý và soạn thảo; không tự duyệt đầu tư, giá bán, hợp đồng, thanh toán, pháp lý hay quyết định nhân sự. |
| Phân quyền theo pháp nhân và vai trò | Nhân viên chỉ thấy dữ liệu thuộc quyền; đại lý chỉ thấy dữ liệu bán hàng được phép; khách hàng chỉ thấy tài liệu công khai đã duyệt. |
| Có thể kiểm tra lại | Câu trả lời quan trọng phải dẫn nguồn, ghi thời điểm dữ liệu và lưu nhật ký để truy vết. |
| Đo hiệu quả trước khi mở rộng | Có baseline, KPI, chi phí thực tế và tiêu chí dừng; không mặc định mở rộng sau pilot. |

# B. Bản đồ năng lực theo 3 chuỗi giá trị

## B1. Chuỗi 1 – Từ đất đến quyết định đầu tư

| Tìm cơ hội quỹ đất/M\&A | Sàng lọc vị trí & giá | Thẩm định pháp lý/tài chính/kỹ thuật | Trình duyệt phương án đầu tư | Chuẩn bị đủ điều kiện triển khai |
| :---: | :---: | :---: | :---: | :---: |

| Điểm công việc | AI làm gì | Con người chịu trách nhiệm |
| ----- | ----- | ----- |
| Tìm kiếm cơ hội | Thu thập nguồn công khai/được cấp phép; chuẩn hóa địa chỉ, diện tích, giá, nguồn tin; loại trùng | Đầu tư xác minh người bán, quyền sử dụng đất và độ tin cậy nguồn |
| Phân tích vị trí và thị trường | Tổng hợp quy hoạch, hạ tầng, tiện ích, ngập, giao thông, nhu cầu và dữ liệu so sánh | Chuyên gia quy hoạch/kỹ thuật xác nhận; pháp chế xác nhận tình trạng pháp lý |
| Đọc hồ sơ thẩm định | Tóm tắt hồ sơ, đối chiếu checklist, phát hiện thiếu tài liệu/mâu thuẫn | Luật sư, tài chính, kỹ thuật đưa kết luận chuyên môn |
| So sánh giá và phương án | Lập bảng so sánh, mô phỏng chi phí vốn, doanh thu, kịch bản và mức giá trần | Ban đầu tư/TGĐ/HĐQT quyết định giá và mức rủi ro chấp nhận |
| Chuẩn bị tờ trình | Soạn bản nháp tờ trình có nguồn, giả định, điểm chưa rõ và phương án | Người lập và người duyệt kiểm tra trước khi trình |

## B2. Chuỗi 2 – Từ thiết kế đến bàn giao

| Pháp lý & thiết kế | Đấu thầu & mua sắm | Thi công & giám sát | Nghiệm thu & thanh toán | Bàn giao & bảo hành |
| :---: | :---: | :---: | :---: | :---: |

| Điểm công việc | AI làm gì | Giá trị cần đo |
| ----- | ----- | ----- |
| Hồ sơ pháp lý/thiết kế | Lập danh mục hồ sơ, theo dõi phiên bản, cảnh báo thiếu hoặc hết hiệu lực | Giảm thời gian tìm hồ sơ; giảm dùng nhầm phiên bản |
| Đấu thầu và mua sắm | So sánh hồ sơ nhà thầu, khối lượng, báo giá và điều kiện thương mại theo tiêu chí đã duyệt | Rút ngắn tổng hợp; tăng khả năng phát hiện chênh lệch |
| Giám sát thi công | Tóm tắt nhật ký, biên bản, ảnh hiện trường; so sánh kế hoạch với thực tế; cảnh báo mốc trễ | Phát hiện vấn đề sớm; giảm báo cáo thủ công |
| Nghiệm thu và thanh toán | Đối chiếu khối lượng, hợp đồng, biên bản, hóa đơn và hồ sơ thanh toán | Giảm hồ sơ trả lại; rút ngắn chu kỳ thanh toán |
| Bàn giao và bảo hành | Tổng hợp checklist căn/lô, tồn tại, lịch bảo hành và phản ánh khách hàng | Giảm thiếu sót khi bàn giao; nâng chất lượng hậu mãi |

## B3. Chuỗi 3 – Từ khách hàng đến thu tiền

| Marketing & lead | Tư vấn & phân loại | Giữ chỗ/đặt cọc/hợp đồng | Theo dõi thanh toán | Bàn giao & hậu mãi |
| :---: | :---: | :---: | :---: | :---: |

| Điểm công việc | AI làm gì | Giá trị cần đo |
| ----- | ----- | ----- |
| Marketing và tiếp nhận lead | Phân loại nhu cầu, nguồn, ngân sách tự khai, mức độ quan tâm; gợi ý nội dung phù hợp | Giảm thời gian xử lý; tăng chất lượng lead |
| Tư vấn dự án | Trả lời câu hỏi 24/7 từ bộ tài liệu đã duyệt; dẫn nguồn; chuyển người thật khi cần | Rút ngắn phản hồi; tăng tỷ lệ liên hệ thành công |
| Quản lý bảng hàng | Tra cứu trạng thái căn/lô, cảnh báo trùng lead, trùng giữ chỗ hoặc dữ liệu không đồng bộ | Giảm xung đột giữa các đại lý; tránh tư vấn sai |
| Hợp đồng và chính sách | Tóm tắt điều khoản, nhắc mốc, kiểm tra checklist; không tự sửa/duyệt hợp đồng | Giảm bỏ sót và thời gian rà soát |
| Thu tiền và công nợ | Nhắc hạn, đối chiếu khoản phải thu, dự báo dòng tiền, phân loại khoản quá hạn | Tăng tỷ lệ thu đúng hạn; giảm số ngày quá hạn |

# C. Các nhóm trợ lý AI Agent theo phòng ban

| Nhóm trợ lý | Nhiệm vụ điển hình | Đầu ra cho nhân sự |
| ----- | ----- | ----- |
| Trợ lý Đầu tư | Radar cơ hội; so sánh lô đất; tóm tắt quy hoạch; checklist thẩm định; dự thảo tờ trình | Bản so sánh cơ hội, danh sách rủi ro, hồ sơ trình duyệt |
| Trợ lý Pháp chế | Tra cứu văn bản; theo dõi nghĩa vụ và thời hạn; rà soát hợp đồng; đối chiếu điều khoản | Bản tóm tắt có trích dẫn, danh sách điểm cần luật sư xem |
| Trợ lý Dự án/Xây dựng | Theo dõi tiến độ, nhật ký, hồ sơ nhà thầu, khối lượng và phát sinh | Bản tin tiến độ, cảnh báo, bảng đối chiếu |
| Trợ lý Mua sắm/Quản lý chi phí | So sánh báo giá, hồ sơ mời thầu, dự toán, hợp đồng và chi phí thực tế | Bảng chênh lệch, cảnh báo vượt ngân sách |
| Trợ lý Kinh doanh/Marketing | Tư vấn dự án, đào tạo đại lý, chuẩn hóa nội dung, phân loại lead và chiến dịch | Câu trả lời nhất quán, bản tóm tắt lead, gợi ý hành động |
| Trợ lý Tài chính/Kế toán | Đối chiếu ngân hàng, hóa đơn, công nợ, lịch thu/chi, dự báo dòng tiền | Danh sách sai lệch, hồ sơ cần bổ sung, dự báo có giả định |
| Trợ lý Nhân sự/Hành chính | Hỗ trợ quy chế, tuyển dụng, onboarding, chấm công, tài sản và yêu cầu nội bộ | Trả lời chính sách, checklist và luồng xử lý |
| Trợ lý Điều hành | Tổng hợp báo cáo, lịch họp, việc cần duyệt, quyết định tồn đọng và rủi ro | Bản tin sáng, dashboard, danh sách quyết định |

# D. Danh mục use case ưu tiên

Danh mục dưới đây là danh mục đề xuất để ENTERPRISE lựa chọn sau khảo sát. Không nên triển khai tất cả cùng lúc. Trong 90 ngày đầu, tập trung ba luồng có tính cấp thiết, có dữ liệu đầu vào và có thể đo kết quả.

| Mã | Use case | Đối tượng dùng | Kết quả nghiệm thu gợi ý |
| ----- | ----- | ----- | ----- |
| UC-01 | Trợ lý tư vấn dự án 24/7 có dẫn nguồn | Khách hàng/đội sales | Trả lời đúng bộ câu hỏi kiểm thử; dẫn đúng tài liệu; từ chối khi thiếu nguồn; chuyển người thật |
| UC-02 | Kho tri thức dự án và bảng hàng được kiểm soát phiên bản | Sales, đại lý, dự án | Một nguồn dữ liệu chuẩn; phân quyền đúng; cảnh báo dữ liệu cũ; nhật ký cập nhật |
| UC-03 | Phân loại lead và phát hiện trùng lặp | Sales/Marketing | Tỷ lệ trùng được phát hiện; thời gian phân lead; không tự gán khách ngoài quy tắc ENTERPRISE |
| UC-04 | Bản tin điều hành mỗi sáng | TGĐ/HĐQT/Trưởng bộ phận | Số liệu có nguồn và thời điểm; chỉ ra chênh lệch; phân biệt dữ liệu thiếu và dữ liệu bằng 0 |
| UC-05 | Sao lưu và diễn tập khôi phục dữ liệu kế toán | Tài chính/IT | Bản sao độc lập; biên bản restore test; đo thời gian khôi phục và độ đầy đủ |
| UC-06 | Đối chiếu ngân hàng và công nợ | Kế toán | Danh sách giao dịch khớp/không khớp; đề xuất nguyên nhân; kế toán duyệt |
| UC-07 | Dự báo dòng tiền 13 tuần | Tài chính/Ban điều hành | Dự báo theo giả định; đối chiếu dự báo với thực tế; cập nhật hàng tuần |
| UC-08 | Theo dõi mốc pháp lý và nghĩa vụ công bố | Pháp chế/Thư ký công ty | Lịch hạn; cảnh báo; tài liệu nguồn; người chịu trách nhiệm |
| UC-09 | Đọc và rà soát hợp đồng | Pháp chế/Kinh doanh/Mua sắm | Điểm bất thường, điều khoản thiếu, bản so sánh; luật sư/người có quyền duyệt |
| UC-10 | Theo dõi tiến độ và cảnh báo dự án | Ban QLDA | So sánh kế hoạch-thực tế; cảnh báo mốc trễ; nguồn nhật ký/biên bản |
| UC-11 | So sánh hồ sơ nhà thầu và báo giá | Mua sắm/Quản lý chi phí | Bảng so sánh cùng tiêu chí; ghi rõ điểm chưa tương đương |
| UC-12 | Radar cơ hội quỹ đất/đấu giá | Đầu tư | Danh sách cơ hội đã loại trùng; nguồn và ngày; checklist hồ sơ; không tự kết luận quyền sở hữu |
| UC-13 | Phân tích thanh khoản và giá chào | Đầu tư/Kinh doanh | So sánh tin chào và giao dịch xác minh được; ghi rõ độ tin cậy dữ liệu |
| UC-14 | Cố vấn khả năng chi trả cho người mua | Sales/Khách hàng | Khách tự nguyện nhập dữ liệu; mô phỏng lịch trả; nêu giả định; không chấm điểm tín dụng |
| UC-15 | Trợ lý hậu mãi và bàn giao | CSKH/Dự án | Theo dõi yêu cầu, thời hạn, trách nhiệm và trạng thái xử lý |

## D1. Ba luồng chạy thử trong 90 ngày

| Luồng chạy thử | Phạm vi tối thiểu | Không bao gồm nếu chưa duyệt |
| ----- | ----- | ----- |
| 1\. Bán hàng/dự án thí điểm | Một dự án được ENTERPRISE chọn; bộ tri thức công khai; trợ lý hỏi đáp; bảng hàng theo dữ liệu ENTERPRISE cấp; luồng chuyển tiếp lead; kiểm tra câu trả lời và phân quyền | Không tự nhận cọc/tiền; không tự ký hợp đồng; không tự xác nhận pháp lý; không đồng bộ  CRM/CDP phức tạp nếu chưa có API/đặc tả |
| 2\. An toàn dữ liệu kế toán | Kiểm kê nguồn dữ liệu; chính sách backup; bản sao độc lập; diễn tập khôi phục; biên bản kết quả và khuyến nghị | Không mặc định đã khắc phục toàn bộ hạ tầng; không đưa dữ liệu kế toán thật vào mô hình AI công cộng |
| 3\. Bản tin điều hành | Một bản tin theo lịch; chọn KPI có chủ sở hữu; liên kết nguồn dữ liệu; phân biệt số đã chốt và số tạm tính | Không tạo dashboard toàn tập đoàn nếu chưa thống nhất mã dự án, pháp nhân, tài khoản và dữ liệu nguồn |

# E. Tình huống demo cho Chủ tịch và Ban điều hành

## Demo 1 – Từ cơ hội quỹ đất đến bản tóm tắt đầu tư

Mục tiêu: cho thấy AI không chỉ tìm thông tin mà còn tổ chức thông tin thành một bộ hồ sơ ra quyết định.

1. Người dùng nhập địa chỉ/lô đất, diện tích, giá chào và tài liệu đang có.  
2. AI chuẩn hóa thông tin, loại tin trùng, ghi nguồn và ngày cập nhật; phân loại thông tin đã xác minh/chưa xác minh.  
3. AI tóm tắt quy hoạch, hạ tầng, yếu tố môi trường và các hồ sơ pháp lý được cung cấp; liệt kê phần còn thiếu.  
4. AI lập bảng so sánh với các cơ hội tương tự và mô phỏng các kịch bản chi phí/giá bán theo giả định.  
5. AI tạo bản nháp tờ trình với các rủi ro, câu hỏi cần xác minh và mức giá trần đề xuất để người có thẩm quyền xem xét.

Thông điệp cần thể hiện: AI giúp rút ngắn thời gian chuẩn bị và giảm bỏ sót, nhưng không tự kết luận pháp lý hoặc thay thế quyết định đầu tư.

## Demo 2 – Bản tin điều hành buổi sáng

6. Hệ thống tổng hợp doanh số, hợp đồng, tiền đã thu, khoản đến hạn, công nợ, tiến độ dự án, chi phí và nghĩa vụ pháp lý từ nguồn được kết nối.  
7. AI hiển thị số liệu, thời điểm cập nhật, nguồn và mức độ đầy đủ; nếu thiếu dữ liệu thì ghi rõ 'chưa có dữ liệu', không tự điền.  
8. AI nêu 5 biến động đáng chú ý, 5 rủi ro và các quyết định đang chờ lãnh đạo.  
9. Lãnh đạo mở từng cảnh báo để xem tài liệu nguồn và giao việc cho người phụ trách.

Thông điệp cần thể hiện: lãnh đạo không cần chờ báo cáo thủ công mới biết vấn đề; mỗi cảnh báo đều có nguồn và người chịu trách nhiệm.

## Demo 3 – Khách hàng tự tìm hiểu và nhận tư vấn minh bạch

10. Khách hỏi về vị trí, tiện ích, sản phẩm, giá và chính sách thanh toán của dự án.  
11. AI trả lời dựa trên tài liệu công khai được ENTERPRISE phê duyệt, nêu ngày cập nhật và liên kết tài liệu.  
12. Khách tự nhập ngân sách, thu nhập và nghĩa vụ thanh toán nếu muốn; AI mô phỏng kịch bản trả tiền và gợi ý câu hỏi cần hỏi chuyên viên.  
13. Khi khách đồng ý, AI tóm tắt nhu cầu và chuyển cho nhân viên/đại lý được phân công.

Thông điệp cần thể hiện: trải nghiệm 24/7, tư vấn đồng nhất và minh bạch; không cam kết lợi nhuận, không tự chấm điểm tín dụng và không thay thế tư vấn chuyên môn.

## Demo 4 – An toàn dữ liệu kế toán

14. Chọn một tập dữ liệu kiểm thử và xác định mục tiêu thời gian khôi phục.  
15. Thực hiện sao lưu theo chính sách, tách bản sao khỏi môi trường vận hành.  
16. Khôi phục vào môi trường kiểm thử; đối chiếu số lượng tệp, tính toàn vẹn và khả năng mở.  
17. Lập biên bản: thời điểm, phạm vi, lỗi, thời gian khôi phục và hành động khắc phục.

Thông điệp cần thể hiện: không chỉ nói 'đã backup'; phải chứng minh có thể khôi phục.

# F. Kiến trúc dữ liệu, phân quyền và an toàn

## F1. Ba vùng dữ liệu tách biệt

| Vùng dữ liệu | Ai được truy cập | Ví dụ |
| ----- | ----- | ----- |
| Nội bộ ENTERPRISE | Nhân sự theo vai trò, pháp nhân, dự án và quyền được duyệt | Giá vốn, hồ sơ đấu giá, tài chính, hợp đồng nội bộ, dữ liệu khách hàng được phép xử lý |
| Đối tác/đại lý | Tài khoản đối tác và phạm vi dự án được cấp | Bảng hàng và chính sách bán hàng được phép chia sẻ; không thấy giá vốn hay hồ sơ đàm phán |
| Công khai cho khách hàng | Khách truy cập website | Thông tin dự án, pháp lý, sản phẩm và chính sách đã được ENTERPRISE phê duyệt công bố |

## F2. Luồng kiểm soát câu trả lời

| Câu hỏi / yêu cầu | Kiểm tra người dùng & quyền | Tìm nguồn được phép | AI tạo bản trả lời có trích dẫn | Người có thẩm quyền duyệt nếu trọng yếu |
| :---: | :---: | :---: | :---: | :---: |

* Nếu không tìm thấy nguồn hoặc tài liệu mâu thuẫn, AI phải nói rõ chưa đủ căn cứ và chuyển người phụ trách.  
* Tài liệu phải có mã, phiên bản, ngày hiệu lực, người sở hữu và trạng thái công khai/nội bộ.  
* Giới hạn mức tiêu thụ theo người dùng, phòng ban, website và mô hình; cảnh báo khi đạt 75%, 90%, 100% ngân sách.  
* Có nhật ký truy cập, câu hỏi, nguồn đã dùng, phiên bản mô hình và hành động của người duyệt theo chính sách lưu trữ.  
* Có quy trình xử lý sự cố, thu hồi quyền, xóa/ẩn danh dữ liệu và công tắc tạm dừng.

# G. Lộ trình bán hàng, triển khai và mở rộng

Lộ trình thương mại nên đi theo mức độ chứng minh giá trị. Không bán một gói công nghệ lớn ngay từ đầu. Đơn vị đồng hành cần bán được bài toán kinh doanh, thống nhất kết quả, triển khai thử, đo hiệu quả rồi mới mở rộng.

| 1\. Khảo sát Hiểu nghiệp vụ Đo baseline | 2\. Pilot Giải quyết 3 việc Có nghiệm thu | 3\. Business case Đo ROI/TCO Trình quyết định | 4\. Roll-out Theo khối/pháp nhân Theo dự án | 5\. Đồng hành Tối ưu KPI Mở use case mới |
| :---: | :---: | :---: | :---: | :---: |

| Bước | Hoạt động của đối tác | Đầu ra thương mại/điều hành |
| ----- | ----- | ----- |
| Khảo sát và chẩn đoán | Phỏng vấn lãnh đạo và chủ quy trình; đi theo công việc thực tế; đo thời gian, lỗi, điểm nghẽn và chi phí | Báo cáo hiện trạng; bản đồ quy trình; danh sách use case; baseline; đề xuất phạm vi và giá |
| Chạy thử có kiểm soát | Thiết kế và triển khai use case ưu tiên; đào tạo; theo dõi mức sử dụng; xử lý phản hồi | Sản phẩm chạy được; biên bản kiểm thử; dashboard chi phí; báo cáo kết quả trước/sau |
| Đánh giá đầu tư | Đối chiếu KPI; tính lợi ích; phân tích rủi ro và tổng chi phí sở hữu | Business case; phương án mở rộng/điều chỉnh/dừng; ngân sách theo giai đoạn |
| Mở rộng theo danh mục | Triển khai theo khối, công ty con, dự án; chuẩn hóa dữ liệu và quy trình dùng chung | Danh mục trợ lý; SLA; KPI; chi phí đơn vị; mô hình hỗ trợ |
| Đồng hành liên tục | Rà soát hàng tháng; cập nhật tri thức; tối ưu chất lượng; đào tạo lại; loại bỏ use case kém hiệu quả | Báo cáo giá trị hàng quý; backlog cải tiến; kế hoạch ngân sách năm |

## G1. Cấu trúc thương mại khuyến nghị

* Phí khảo sát/chẩn đoán: cố định theo phạm vi và deliverables.  
* Phí triển khai: chia theo mốc thiết kế, chạy thử, nghiệm thu; giữ lại phần thanh toán cuối đến khi đạt tiêu chí.  
* Phí vận hành: mức cơ sở \+ phần sử dụng vượt ngưỡng có phê duyệt; công khai chi phí API, cloud và dịch vụ bên thứ ba.  
* Phí mở rộng: báo giá theo từng use case/dự án; chỉ triển khai khi có chủ sở hữu nghiệp vụ và business case.  
* Có thể xem xét cơ chế thưởng theo kết quả đo được, nhưng phải có baseline, cách quy đổi và loại trừ yếu tố ngoài tầm kiểm soát; không tính thưởng trên doanh thu/tiết kiệm chưa được xác nhận.

# H. Ngân sách, mô hình chi phí và cách nghiệm thu

Phần này đưa ra khung ngân sách để ENTERPRISE so sánh hai phương án trong cùng một phạm vi: **100 người dùng trong 24 tháng**. Đây là dự toán phục vụ việc lập business case, không phải báo giá cuối cùng. Chi phí thực tế cần được chốt sau khi khảo sát dữ liệu, số lượng người dùng, mức sử dụng và yêu cầu tích hợp.

## H1. Giả định chung và phạm vi tính toán

| Tham số | Giả định sử dụng trong tài liệu |
| ----- | ----- |
| Quy mô so sánh | 100 người dùng |
| Thời gian tính TCO | 24 tháng |
| Tỷ giá kế hoạch | 26.000 VND/USD |
| Claude Enterprise | 40 USD/seat/tháng |
| Giá trị một giờ làm việc quy đổi | 100.000 đồng/giờ |
| Mức chiết khấu khi tính NPV | 10%/năm |

## H2. Cấu trúc ngân sách của hai phương án

### Phương án 1 – Đầu tư ENTERPRISE AI Platform

| Khoản mục | Mức dự toán | Nội dung và điều kiện áp dụng |
| ----- | ----- | ----- |
| **CAPEX ban đầu** | **600,0 triệu đồng, thanh toán một lần** | Chia thành 4 mốc nghiệm thu trong Quý 1: Khảo sát & Thiết kế (120,0 triệu); AI Gateway & Kho tri thức (180,0 triệu); 3 Trợ lý & 1 Chatbot Website (180,0 triệu); Nghiệm thu, Đào tạo & Bàn giao (120,0 triệu). |
| **OPEX vận hành** | **47,8 triệu đồng/tháng**<br>(573,6 triệu đồng/năm) | API LLM & Embedding: 15,0 triệu/tháng; Cloud, CSDL vector & sao lưu: 24,0 triệu/tháng; Bảo trì, giám sát & hỗ trợ: 8,8 triệu/tháng. |

### Phương án 2 – Mua Claude Enterprise

| Khoản mục | Mức dự toán | Nội dung và điều kiện áp dụng |
| ----- | ----- | ----- |
| **Thuê bao 100 seats** | **4.000 USD/tháng**<br>(104,0 triệu đồng/tháng) | Tính theo 40 USD/seat/tháng × 100 seats, với tỷ giá kế hoạch 26.000 VND/USD; tương đương 1,248 tỷ đồng/năm. Đây là mức chi phí đối chứng 100%. |
| **Phạm vi đi kèm** | Tài khoản SaaS cho từng cá nhân | Chưa bao gồm kho tri thức tập trung, phân quyền dữ liệu theo pháp nhân, tích hợp hệ thống nội bộ, chatbot website 24/7 và dashboard điều hành tập trung. |

## H3. So sánh TCO trong 24 tháng

| Phương án | Năm 1 (T1–T12) | Năm 2 (T13–T24) | TCO 24 tháng | So với phương án đối chứng |
| ----- | -----: | -----: | -----: | -----: |
| **ENTERPRISE AI Platform** | **1,1736 tỷ đồng** | **573,6 triệu đồng** | **1,7472 tỷ đồng** | **70,0%**; tiết kiệm **748,8 triệu đồng (30,0%)** |
| Claude Enterprise (100 seats) | 1,248 tỷ đồng | 1,248 tỷ đồng | 2,496 tỷ đồng | 100,0% |

**Cách tính:** TCO của ENTERPRISE AI Platform = 600,0 triệu đồng CAPEX + 24 × 47,8 triệu đồng OPEX. TCO của Claude Enterprise = 24 × 104,0 triệu đồng thuê bao. Hai phép tính chưa bao gồm các chi phí phát sinh ngoài phạm vi giả định.

### Điểm hòa vốn và kiểm soát chi phí

* Chênh lệch chi phí vận hành giữa hai phương án là **56,2 triệu đồng/tháng**, bắt đầu từ tháng thứ 4 sau khi hoàn tất CAPEX.
* Theo phân tích độ nhạy, điểm hòa vốn chi phí nằm ở khoảng **70 người dùng**. Từ quy mô này trở lên, TCO 24 tháng của ENTERPRISE AI Platform thấp hơn phương án mua seat.
* Khi mở rộng lên 120–150 người dùng, TCO của ENTERPRISE AI Platform dự kiến chỉ bằng **58,3%–46,7%** phương án mua seat, do không phát sinh phí bản quyền theo đầu người.
* OPEX được kiểm soát theo hạn mức token/API và lưu lượng thực tế. Hệ thống cần cảnh báo tự động khi sử dụng đạt **75%, 90% và 100%** ngân sách.

## H4. Hiệu quả tài chính và giá trị năng suất

### Hiệu quả tài chính của ENTERPRISE AI Platform

| Chỉ số | Giá trị dự toán |
| ----- | -----: |
| TCO trong 24 tháng | **1,7472 tỷ đồng** |
| TCO so với Claude Enterprise | **70,0%** |
| Tiết kiệm chi phí trực tiếp trong 24 tháng | **748,8 triệu đồng (30,0%)** |
| Thời gian hoàn vốn dự kiến | **Tháng thứ 11** |
| ROI từ tiết kiệm chi phí trực tiếp | **42,9%** |
| NPV, chiết khấu 10%/năm | **+629,2 triệu đồng** |

### Giá trị năng suất nội bộ

Với giả định giải phóng **866 giờ làm việc/tháng** và đơn giá quy đổi **100.000 đồng/giờ**, nền tảng tạo ra khoảng **1,5848 tỷ đồng giá trị năng suất nội bộ trong 24 tháng**. Đây là giá trị quy đổi để tham khảo, không phải doanh thu hoặc khoản tiết kiệm tiền mặt đã được xác nhận.

Mức hấp thụ năng suất được giả định thận trọng:

| Giai đoạn | Mức hấp thụ giả định |
| ----- | -----: |
| Quý 1 | 0% |
| Quý 2 | 50% |
| Nửa cuối Năm 1 | 80% |
| Năm 2 | 100% |

## H5. Nguyên tắc nghiệm thu

Nghiệm thu không chỉ dựa trên việc hệ thống đã được cài đặt. Mỗi mốc cần được kiểm tra bằng dữ liệu hoặc kịch bản đã thống nhất trước, có người phụ trách xác nhận và có biên bản lưu lại.

1. **Chốt tiêu chí trước khi triển khai:** xác định phạm vi, dữ liệu đầu vào, người dùng kiểm thử, KPI baseline và điều kiện đạt.
2. **Kiểm thử theo kịch bản nghiệp vụ:** dùng test case đại diện cho từng trợ lý; kiểm tra chất lượng câu trả lời, dẫn nguồn, phân quyền và khả năng từ chối khi thiếu căn cứ.
3. **Ghi nhận sai lệch và khắc phục:** lập danh sách lỗi, mức độ ảnh hưởng, người xử lý và thời hạn hoàn thành; không coi hạng mục chưa đạt là đã nghiệm thu.
4. **Xác nhận và bàn giao:** chủ quy trình ký biên bản khi bằng chứng đạt yêu cầu; bàn giao tài liệu, tài khoản, hướng dẫn vận hành và kế hoạch hỗ trợ.

## H6. Mốc nghiệm thu và phân bổ thanh toán CAPEX

| Giai đoạn và mốc thanh toán | Bằng chứng nghiệm thu tối thiểu |
| ----- | ----- |
| **Giai đoạn 1 – Tháng 1**<br>**120,0 triệu đồng (20%)**<br>Khảo sát nghiệp vụ & thiết kế kiến trúc | Biên bản khảo sát quy trình; sơ đồ kiến trúc dữ liệu 3 vùng; ma trận phân quyền theo pháp nhân/vai trò; danh sách use case ưu tiên; baseline KPI được chủ quy trình xác nhận. |
| **Giai đoạn 2 – Tháng 2**<br>**180,0 triệu đồng (30%)**<br>AI Gateway, kho tri thức & bản chạy thử | AI Portal/Gateway vận hành trong môi trường ENTERPRISE; kho tri thức phân quyền 3 vùng (Nội bộ – Đại lý – Công khai); kết nối nguồn dữ liệu đã thống nhất; kết quả kiểm thử phân quyền và giới hạn token. |
| **Giai đoạn 3 – Tháng 3**<br>**180,0 triệu đồng (30%)**<br>3 trợ lý nghiệp vụ & 1 chatbot website | 3 trợ lý theo vai trò và 1 chatbot tư vấn 24/7 có dẫn nguồn; bộ test case và kết quả kiểm thử chất lượng; kiểm thử an toàn, không rò rỉ dữ liệu chéo vùng; danh sách lỗi còn lại nếu có. |
| **Giai đoạn 4 – Cuối Quý 1**<br>**120,0 triệu đồng (20%)**<br>Nghiệm thu nghiệp vụ, đào tạo & bàn giao | Biên bản diễn tập sao lưu/khôi phục (restore test); xác nhận đo lường trước/sau của chủ quy trình; tài liệu quản trị và hướng dẫn sử dụng; biên bản đào tạo; cam kết SLA và hồ sơ bàn giao. |

Tổng thanh toán CAPEX là **600,0 triệu đồng (100%)**. Phần thanh toán của mỗi giai đoạn chỉ thực hiện sau khi ENTERPRISE nhận đủ deliverables và ký biên bản nghiệm thu tương ứng.

# I. Bộ KPI và phương pháp chứng minh hiệu quả

| Nhóm | KPI đề xuất | Cách đo và nguồn |
| ----- | ----- | ----- |
| Sử dụng | Người dùng hoạt động hàng tuần; số tác vụ hoàn tất; tỷ lệ người dùng quay lại | Log hệ thống; phân theo phòng ban/role |
| Chất lượng AI | Tỷ lệ câu trả lời có nguồn đúng; tỷ lệ trả lời sai nghiêm trọng; tỷ lệ chuyển người thật đúng lúc | Bộ test nghiệp vụ; lấy mẫu kiểm tra bởi chủ quy trình |
| Năng suất | Thời gian xử lý mỗi hồ sơ; số hồ sơ/người; thời gian lập báo cáo | Đo trước/sau theo cùng loại công việc và độ phức tạp |
| Bán hàng | Thời gian phản hồi lead; tỷ lệ liên hệ; tỷ lệ chuyển đổi; tỷ lệ lead trùng |  CRM/CDP/bảng lead; dữ liệu bán hàng |
| Thu tiền | Tỷ lệ thu đúng hạn; số ngày quá hạn; dự báo so với thực tế | Kế toán/công nợ/ngân hàng |
| Dự án | Tỷ lệ mốc đúng hạn; thời gian phát hiện sai lệch; phát sinh chi phí | Ban QLDA; kế hoạch; nhật ký; hợp đồng |
| Rủi ro | Tỷ lệ sao lưu thành công; thời gian khôi phục; lỗi phân quyền; tài liệu hết hiệu lực | IT/security log; biên bản restore test; kiểm tra định kỳ |
| Chi phí | Chi phí AI/người dùng; chi phí/tác vụ; API và cloud theo kênh | Dashboard sử dụng; hóa đơn; phân bổ theo đơn vị |

Mỗi KPI cần có định nghĩa, nguồn dữ liệu, tần suất đo, người chịu trách nhiệm và mục tiêu sau khi đo baseline. Không đặt mục tiêu phần trăm giảm chi phí hoặc tăng doanh số trước khi ENTERPRISE xác nhận số liệu đầu vào.

# J. Dữ liệu ENTERPRISE cần cung cấp ở Giai đoạn 0

| Nhóm dữ liệu | Tài liệu/đầu vào cần có | Mục đích |
| ----- | ----- | ----- |
| Tổ chức và nhân sự | Sơ đồ tổ chức; danh sách pháp nhân/công ty con; vai trò; số người dùng theo bộ phận | Xác định quyền, nhóm dùng và quy mô |
| Hệ thống công nghệ | Base.vn; kế toán;  CRM/CDP; ERP; lưu trữ; website; email; API; hạ tầng và backup hiện tại | Thiết kế tích hợp và tránh thay thế hệ thống đang dùng |
| Đầu tư và pháp lý | Danh mục dự án; hồ sơ pháp lý; quy hoạch; hồ sơ đấu giá; quy trình phê duyệt; mẫu tờ trình | Xây trợ lý đầu tư và pháp chế |
| Xây dựng và mua sắm | Kế hoạch tiến độ; hợp đồng; BOQ; dự toán; nhật ký; biên bản; hồ sơ nhà thầu | Xây trợ lý dự án và kiểm soát chi phí |
| Kinh doanh và khách hàng | Danh mục sản phẩm; bảng hàng; giá/chính sách; lead; quy trình phân lead; mẫu hợp đồng; lịch thanh toán | Xây trợ lý tư vấn và quản lý khách hàng |
| Tài chính/kế toán | Sơ đồ tài khoản; công nợ; ngân hàng; hóa đơn; dòng tiền; quy trình backup/restore | Xây đối chiếu, dự báo và an toàn dữ liệu |
| Quản trị và tuân thủ | Chính sách phân quyền; bảo vệ dữ liệu; lưu trữ; công bố thông tin; phê duyệt nội dung công khai | Thiết kế cơ chế kiểm soát |

# K. Kết luận

ENTERPRISE không cần bắt đầu bằng một khoản đầu tư công nghệ lớn và không cần triển khai hàng trăm use case cùng lúc. Cách tiếp cận hợp lý là chọn đúng những quy trình ảnh hưởng trực tiếp đến doanh thu, dòng tiền, tiến độ dự án và rủi ro; đo hiện trạng; chạy thử có kiểm soát; sau đó chỉ mở rộng khi kết quả chứng minh được giá trị.

Đối tác triển khai cần đứng cùng phía với ENTERPRISE: hiểu nghiệp vụ, minh bạch chi phí, chia sẻ trách nhiệm về KPI, đào tạo đội ngũ nội bộ và ưu tiên lợi ích dài hạn của Tập đoàn. Thành công không phải số lượng chatbot hay tài khoản được cấp, mà là ENTERPRISE ra quyết định tốt hơn, vận hành gọn hơn, thu tiền tốt hơn và quản lý được quy mô lớn hơn.