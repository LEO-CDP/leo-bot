# AI Platform | Đề xuất ngân sách triển khai và vận hành

| Thông tin | Nội dung |
|---|---|
| Ngày lập và đối chiếu giá tham khảo | 18/12/2026 |
| Phương án ưu tiên | GreenNode / VNG Cloud tại Việt Nam |
| Thời hạn tính ngân sách | 12 tháng vận hành |
| Đơn vị | Việt Nam đồng (VND) |
| Trạng thái | **Dự thảo ngân sách**, chưa phải báo giá hoặc cam kết hợp đồng |

> **Đề xuất quyết định:** dành ngân sách tối đa **570 triệu VND trước VAT** cho
> năm đầu: tối đa 300 triệu VND vận hành, 150 triệu VND bảo trì và 120 triệu
> VND tùy chỉnh cơ sở. Mục tiêu dưới 600 triệu VND chỉ áp dụng cho các khoản
> này **trước VAT**; không phải cam kết tổng chi phí thực tế đã bao gồm thuế.
> Cần xác nhận báo giá, phạm vi và thuế trước khi phát hành hợp đồng.

## 1. Tóm tắt thương mại

AI Platform được đề xuất là nền tảng AI doanh nghiệp hỗ trợ hỏi đáp theo tài liệu,
khai thác tri thức có phân quyền và triển khai một quy trình hoặc kết nối nghiệp
vụ ưu tiên. Mô hình cơ sở sử dụng hạ tầng GreenNode / VNG Cloud tại Việt Nam;
triển khai tại trung tâm dữ liệu của khách hàng cần lập dự toán riêng.

### 1.1. Ngân sách mục tiêu cho năm đầu

| Hạng mục | Cơ sở tính | Ngân sách trước VAT |
|---|---|---:|
| Hạ tầng và sử dụng AI | Hạn mức mục tiêu 25 triệu/tháng × 12 tháng | 300.000.000 |
| Bảo trì AI Platform | Một gói trong 12 tháng | 150.000.000 |
| Tùy chỉnh cơ sở | Một gói triển khai một lần | 120.000.000 |
| **Tổng ngân sách mục tiêu** |  | **570.000.000** |
| **Dư địa so với 600 triệu** | 600.000.000 − 570.000.000 | **30.000.000** |

- Chi phí hạ tầng và AI do nhà cung cấp tính theo mức sử dụng thực tế; con số
  25 triệu/tháng là **hạn mức đề xuất**, không phải giá cố định hay bảo đảm
  hóa đơn sẽ không vượt.
- Phí bảo trì và tùy chỉnh là mức giá **đề xuất để lập ngân sách**, chưa có
  báo giá hay hợp đồng được phê duyệt.
- Tổng trên không bao gồm VAT, phát sinh ngoài phạm vi, giấy phép bên thứ ba
  hoặc chi phí nhân sự của khách hàng. Ví dụ minh họa, nếu toàn bộ 570 triệu
  chịu VAT 10%, tổng là **627 triệu VND**; thuế suất thực tế tùy từng hạng mục
  và cần kế toán xác nhận.
- Không có cơ sở khẳng định toàn bộ dự án dưới 600 triệu **bao gồm VAT**. Nếu
  trần của khách hàng bao gồm thuế hoặc các chi phí loại trừ, phải lập lại
  ngân sách trước khi phê duyệt.

### 1.2. Giá trị và giới hạn

Phạm vi hướng tới khả năng quản trị tài liệu, phân quyền và trả lời dựa trên
nguồn dữ liệu được cho phép. Các chỉ tiêu về đồng thời, khối lượng dữ liệu,
an toàn và độ sẵn sàng chỉ trở thành cam kết sau khi hoàn thành kiểm thử và
thỏa thuận nghiệm thu. Các chức năng còn đang phát triển không được xem là đã
sẵn sàng cho môi trường production.

## 2. Chi phí vận hành hàng tháng

### 2.1. Quy mô tham chiếu

| Chỉ số lập dự toán | Giả định |
|---|---|
| Người dùng | 20–50 người dùng; mục tiêu kiểm thử 30–50 người đồng thời |
| Truy vấn AI | 50.000 yêu cầu/tháng; hệ số retry/fallback 1,10 |
| Mỗi yêu cầu AI | Trung bình 2.500 token đầu vào; 800 token đầu ra, bao gồm reasoning |
| Bộ nhớ đệm AI | Giả định 60% tổng token đầu vào được hưởng giá cached input |
| Embedding | 20 triệu token/tháng |
| Object storage | Bình quân 2.000 GB; không đồng nghĩa 2.000 GB lưu trữ database |
| Cân bằng tải | Một vLB khu vực, phân phối yêu cầu đến hai máy chủ API; xác nhận gói và vùng |
| OCR và tạo ảnh | Không nằm trong dự toán cơ sở |

Đây là đầu vào tính giá, **không phải kết quả benchmark**. Đặc biệt, chưa có
bằng chứng cấu hình trong bảng đáp ứng 30–50 người dùng đồng thời, kho dữ liệu
1–5 TB hoặc tốc độ nạp tài liệu theo kế hoạch. Dung lượng vector, chỉ mục,
database và số bản sao cần được đo và báo giá riêng nếu vượt cấu hình dự kiến.

### 2.2. Bảng chi phí tham chiếu GreenNode

Bảng minh họa **một kỳ 30 ngày**, trước VAT, kết hợp các đơn giá công khai
đối chiếu ngày 18/12/2026 với chi phí theo tháng. Giá vLB do khách hàng cung
cấp được tính một lần cho kỳ này. Đây là mô hình dự toán, không phải báo giá
của GreenNode; các mức chưa được nhà cung cấp xác nhận được ghi rõ bên dưới.

| Hạng mục | Cấu hình hoặc cơ sở tính | VND / kỳ tham chiếu | Cơ sở giá |
|---|---|---:|---|
| Máy chủ API và giao diện | 2 × General 4×8 AMD × 953.568 | 1.907.136 | Giá CPU công khai |
| Máy chủ xử lý dữ liệu Dagster | 1 × General 4×8 AMD | 953.568 | Giá CPU công khai |
| PostgreSQL | 1 × `db.v1.large16×32.b100` (16 vCPU, 32 GB RAM) | 6.720.000 | Giá database công khai |
| Redis tự quản lý | 1 × CPU Instance General 4×8 AMD (4 vCPU, 8 GB RAM) | 953.568 | Giá CPU công khai; cài đặt Redis trên máy chủ |
| Object storage | 2.000 GB × 1.400 VND/GB, Gold PAYG | 2.800.000 | Giá object storage công khai |
| vLB — Regional Load Balancer | 1 vLB cho hai máy chủ API | 900.000 | Giá tham chiếu do khách hàng cung cấp, VND/tháng |
| Mạng khác, backup, giám sát, hỗ trợ và phần chưa báo giá | Khoản phân bổ lập ngân sách; không gồm phí vLB ở dòng trên | 4.500.000 | **Giả định**; cần báo giá chi tiết |
| AI API và embedding | Theo sản lượng tại mục 2.3 | 914.478 | Đơn giá serverless API công khai |
| **Tạm tính** | Trước dự phòng | **19.648.750** |  |
| Dự phòng | 20% × 19.648.750 | 3.929.750 | **Giả định** |
| **Dự báo cho kỳ tham chiếu** |  | **23.578.500** | **Chưa gồm VAT** |

Chi phí cho ổ đĩa của máy chủ, dung lượng database thực tế, lưu lượng mạng,
backup ngoài hạn mức và hỗ trợ chưa được xác nhận đầy đủ. Khoản 4,5 triệu và
dự phòng 20% **không chứng minh** các chi phí này chắc chắn đủ; phải đối chiếu
từng cấu phần bằng calculator/báo giá, không tính trùng. Trang giá công khai
ghi giá trước VAT; tài liệu calculator của GreenNode ghi kết quả calculator
đã gồm VAT, vì vậy phải chuẩn hóa cùng cơ sở thuế khi so sánh.

**vLB:** mức 900.000 VND/tháng do khách hàng cung cấp, chưa được đối chiếu
với báo giá GreenNode. Tài liệu nhà cung cấp cho biết chi phí phụ thuộc gói
vLB đã chọn. Cần xác nhận mức giá trước VAT và nhận báo giá cho vùng, gói,
loại application/network, lưu lượng, số kết
nối, IP công cộng và các phí phát sinh trước khi phê duyệt; không tính lại
phí vLB trong khoản mạng 4,5 triệu. Vùng triển khai và khả năng dự phòng của
vLB cũng phải được xác nhận, không mặc định có HA liên vùng.

Redis trong phương án này là dịch vụ **tự quản lý trên một CPU Instance**,
không phải Redis managed. Chi phí ổ đĩa, cấu hình bảo mật, cập nhật, giám sát,
backup và khôi phục phải được xác nhận trong báo giá và phạm vi vận hành; một
instance chưa cung cấp khả năng chịu lỗi hoặc tự động chuyển đổi dự phòng.

**Quy đổi năm:** giá tài nguyên theo 30 ngày không tự động bằng giá một tháng
dương lịch. Giả sử các dòng máy chủ, database và lưu trữ chạy liên tục, một
năm 365 ngày được tính theo hệ số 365/360; vLB ở mức 900.000 VND/tháng,
AI và khoản phân bổ khác giữ nguyên theo 12 tháng để minh họa. Chu kỳ tính
phí vLB thực tế phải xác nhận với nhà cung cấp:

```text
Nhóm tài nguyên tính theo ngày = 13.334.272 VND / 30 ngày
Trung bình nhóm tài nguyên/tháng = 13.334.272 × 365 / 360 ≈ 13.519.470 VND
Tạm tính/tháng = 13.519.470 + 900.000 + 4.500.000 + 914.478 ≈ 19.833.948 VND
Dự báo/tháng ≈ 23.800.738 VND trước VAT, bao gồm 20% dự phòng
```

Đây chỉ là phép quy đổi đều để lập ngân sách năm; hóa đơn từng tháng có thể
khác do số ngày, chu kỳ thanh toán, giá và mức sử dụng. Với mức dự báo này,
ngân sách mục tiêu còn khoảng **1,20 triệu VND/tháng**, không phải bảo đảm
đủ cho mọi tình huống. Giá chính thức phải xác nhận trước khi ký.

### 2.3. Cách tính sử dụng AI

Giá tham chiếu dưới đây theo **1 triệu token**, trước VAT. Qwen 3.8 Flash được
GreenNode liệt kê là model **third-party**; BGE-M3 được liệt kê là **self-host**
trên trang giá. Các nhãn này không tự chứng minh nơi xử lý hay phạm vi lưu
trữ dữ liệu của từng yêu cầu.

| Thành phần | Sản lượng ước tính | Đơn giá / 1 triệu token | VND / tháng |
|---|---:|---:|---:|
| Qwen 3.8 Flash — input không cache | 55 triệu token | 4.253 | 233.915 |
| Qwen 3.8 Flash — cached input | 82,5 triệu token | 454 | 37.455 |
| Qwen 3.8 Flash — output và reasoning | 44 triệu token | 13.327 | 586.388 |
| BGE-M3 — embedding | 20 triệu token | 2.836 | 56.720 |
| **Tổng** |  |  | **914.478** |

Sản lượng: `50.000 × 1,10 × 2.500 = 137,5 triệu input token`, trong đó
60% cache là 82,5 triệu và 40% không cache là 55 triệu;
`50.000 × 1,10 × 800 = 44 triệu output token`. Phí công cụ, lưu cache, các
loại token hoặc request khác nếu nhà cung cấp tính thêm phải bổ sung khi báo
giá. Nếu tỷ lệ cache thực tế thấp hơn, chi phí tăng.

**Điều kiện kỹ thuật và dữ liệu:**

- Xác nhận API GreenNode, model ID, đơn giá, chính sách cache, quota và điều
  khoản xử lý dữ liệu; không mặc định model third-party chạy tại Việt Nam.
- AI Platform hiện có các provider Google, OpenAI và OpenRouter; tích hợp GreenNode
  và khả năng tương thích API cần được kiểm thử, không mặc định đã hỗ trợ.
- Schema hiện dùng vector 768 chiều. Chuyển embedding sang BGE-M3 cần xác nhận
  kích thước vector, khả năng tương thích, chi phí tích hợp và tạo lại index/
  embedding; không giả định chuyển model là miễn phí.
- Chi phí cho các điều kiện trên chưa được báo giá riêng; chỉ đưa vào gói
  120 triệu sau khi xác nhận khả thi và phạm vi bằng văn bản.

### 2.4. Hạng mục đã tính và chưa tính

| Trong mô hình cơ sở | Chưa tính hoặc cần báo giá riêng |
|---|---|
| Compute API và Dagster; PostgreSQL; Redis tự quản lý; object storage và vLB theo bảng | HA database/Redis, thêm môi trường staging/DR, lưu trữ và băng thông vượt giả định |
| Sử dụng AI theo bảng token | OCR, tạo ảnh, model khác, agent nhiều bước hoặc phí công cụ chưa xác nhận |
| Khoản phân bổ mạng, backup, giám sát và hỗ trợ nhà cung cấp | Đào tạo chuyên sâu, kiểm toán độc lập, 24/7, giấy phép bên thứ ba |
| Dự phòng 20% trên tạm tính | VAT, thay đổi giá và phát sinh vượt hạn mức đã duyệt |

Metering, cảnh báo 75/90/100% và cơ chế giới hạn chi phí là **yêu cầu phải
triển khai và nghiệm thu**, không phải năng lực đã hoàn tất. Cảnh báo không
phải cơ chế chặn chi tiêu tức thời; phí đã phát sinh và độ trễ tính cước vẫn
có thể làm vượt ngân sách.

## 3. Bảo trì và hỗ trợ

### 3.1. Gói bảo trì cơ sở — 150.000.000 VND / năm

| Dịch vụ đề xuất | Phạm vi |
|---|---|
| Sửa lỗi, cập nhật bảo mật | Sản phẩm và cấu hình đã được nghiệm thu |
| Nâng cấp nhỏ | Cập nhật tương thích, hướng dẫn cấu hình; không bao gồm thiết kế lại lớn |
| Rà soát chi phí | Đối soát sử dụng hàng tháng và họp đánh giá hàng quý |
| Hỗ trợ vận hành | Rà soát runbook backup/restore và phân tích sự cố trong giờ hành chính |
| Quản trị AI | Tư vấn cấu hình quota, model và ngưỡng cảnh báo đã được duyệt |

Phạm vi, giờ hỗ trợ, kênh liên hệ, mức độ ưu tiên và thời gian phản hồi sẽ
được chốt trong SLA. Phí này không bao gồm hóa đơn hạ tầng/AI, trực 24/7,
connector mới, agent mới hoặc thay đổi hệ thống nguồn của khách hàng.

### 3.2. Trách nhiệm các bên

- **Khách hàng:** chỉ định chủ sở hữu nghiệp vụ và dữ liệu, cấp quyền hệ thống
  nguồn, phê duyệt ngân sách, dữ liệu được phép xử lý và kết quả UAT.
- **Đơn vị triển khai AI Platform:** thực hiện phạm vi được ký, bàn giao cấu hình,
  tài liệu, kết quả kiểm thử và báo cáo đối soát theo SLA.
- **Nhà cung cấp hạ tầng/AI:** cung cấp dịch vụ và chứng từ theo hợp đồng riêng;
  SLA và vị trí xử lý dữ liệu phải xác nhận trực tiếp.

## 4. Tùy chỉnh cơ sở — 120.000.000 VND

Khách hàng lựa chọn **một**, không đồng thời cả hai phương án:

| Lựa chọn | Phạm vi dự kiến |
|---|---|
| Một connector cơ bản | Một nguồn PostgreSQL, MySQL, SQL Server hoặc API có tài liệu; đọc dữ liệu, mapping cơ bản và nguồn gốc dữ liệu |
| Một quy trình / AI Agent cơ bản | Một use case, nguồn được duyệt, KPI, bước phê duyệt của con người và audit cơ bản |

Gói dự kiến bao gồm khảo sát ngắn, cấu hình triển khai, kiểm thử, tài liệu bàn
giao và một vòng UAT. Tích hợp GreenNode, chuyển model embedding hoặc đáp ứng
các điều kiện bảo mật chỉ được xem là nằm trong giá nếu kết quả khảo sát xác
nhận đủ phạm vi và được ghi trong hợp đồng. Không giả định 120 triệu bao gồm
toàn bộ production hardening còn tồn đọng.

**Ngoài gói cơ sở:** thêm connector/agent; CRM/ERP phức tạp; SSO/MFA và phân
quyền mở rộng; OCR, bản vẽ và tạo ảnh; gateway ChatGPT; migration lớn;
on-premise, HA hoặc diễn tập khôi phục đặc biệt.

Mọi thay đổi cần nêu rõ phạm vi, tiêu chí nghiệm thu và tác động tới cả phí
một lần lẫn chi phí tháng. Nếu phải giữ trần dưới 600 triệu trước VAT, các
thay đổi phải được bù trừ trong ngân sách hoặc chuyển sang giai đoạn sau.

## 5. Phương án hạ tầng GreenNode / VNG Cloud

| Thành phần | Phương án đề xuất | Điều kiện cần xác nhận |
|---|---|---|
| Vùng triển khai | Hạ tầng tại Việt Nam | Vùng của từng dịch vụ và vị trí xử lý model bên thứ ba |
| Cân bằng tải | Một vLB cho hai máy chủ API | Gói, chi phí, lưu lượng, health check, TLS và tính sẵn sàng |
| Dữ liệu | Một PostgreSQL, một máy chủ Redis tự quản lý và object storage | Backup/restore, dung lượng, extension và phương án phục hồi |
| Ngân sách | Dự báo khoảng 23,80 triệu VND/tháng trước VAT | Mức vLB do khách hàng cung cấp và các khoản phân bổ khác chưa có báo giá chính thức |

Hai máy chủ API không tự chứng minh hệ thống có tính sẵn sàng cao: PostgreSQL,
Redis và các thành phần liên quan vẫn có thể là điểm lỗi đơn. Các lựa chọn
HA, phục hồi và yêu cầu on-premise cần khảo sát và định giá riêng.

## 6. Điều kiện phê duyệt và nghiệm thu

Trước khi chốt báo giá và triển khai, các bên cần:

1. Xác nhận yêu cầu lưu trữ dữ liệu, phạm vi dữ liệu gửi tới AI và điều khoản
   xử lý của từng bên, đặc biệt với model third-party.
2. Nhận báo giá GreenNode gồm compute, ổ đĩa, database, vLB, mạng, backup,
   giám sát, hỗ trợ, token và VAT; xác nhận chu kỳ tính cước.
3. Kiểm tra version PostgreSQL, `pgvector`, PostGIS, kích thước embedding,
   khả năng tích hợp object storage và API provider với AI Platform.
4. Thống nhất SLA, RPO/RTO, quyền truy cập, dữ liệu mẫu, phạm vi tùy chỉnh và
   phương án xử lý khi dự báo vượt ngân sách.
5. Hoàn tất kiểm thử phân quyền/tenant, hiệu năng, citation, backup/restore,
   giới hạn chi phí và UAT trước khi bàn giao production.

Nếu dự báo hoặc báo giá vượt hạn mức, các bên phải quyết định giảm sản lượng,
chuyển giai đoạn, đổi cấu hình hoặc phê duyệt ngân sách mới. Không giả định
có thể dừng mọi chi phí nhà cung cấp ngay lập tức.

## 7. Phụ lục: công thức và nguồn tham khảo

### 7.1. Công thức kiểm soát chi phí

```text
Tạm tính vận hành =
  compute + database + lưu trữ + vLB + mạng khác/backup/giám sát/hỗ trợ + AI

Dự báo vận hành = tạm tính vận hành × (1 + tỷ lệ dự phòng)

Tổng ngân sách năm đầu trước VAT =
  hạn mức vận hành tháng × 12 + bảo trì năm + tùy chỉnh một lần
  = 25.000.000 × 12 + 150.000.000 + 120.000.000
  = 570.000.000 VND
```

```text
Input_M = Q × F × (T_prompt + T_context) / 1.000.000
Cached_M = Q × F × min(T_cached, T_prompt + T_context) / 1.000.000
Output_M = Q × F × (T_output + T_reason) / 1.000.000

Chi phí AI =
  (Input_M − Cached_M) × giá input / 1 triệu token
  + Cached_M × giá cache / 1 triệu token
  + Output_M × giá output / 1 triệu token
  + token embedding / 1 triệu × giá embedding
  + các phí tool/cache khác, nếu có
```

Trong đó `Q` là số yêu cầu/tháng, `F` là hệ số retry/fallback; các biến `T`
là token trung bình cho một lần gọi. Token phải được đo tại provider hoặc
worker; không suy đoán từ độ dài văn bản. Không tính trùng cùng một lần gọi
giữa các nhà cung cấp.

### 7.2. Tài liệu tham khảo

- [GreenNode — bảng giá compute, database, storage và AI API](https://greennode.ai/vi/pricing).
- [GreenNode — hướng dẫn pricing calculator](https://docs.greennode.ai/vserver/compute/pricing.md).
- [GreenNode — cấu hình và quản lý vLB](https://docs.greennode.ai/load-balancer/application-load-balancer/manage-load-balancer).
- [GreenNode — PostgreSQL: các extension được hỗ trợ](https://docs.greennode.ai/vn/vdb/relational-database-service-rds/postgresql-standalone/cac-extension-duoc-ho-tro-cho-standalone).
- [Google — giá Gemini Developer API](https://ai.google.dev/gemini-api/docs/pricing),
  để tham khảo nếu chọn lại nhà cung cấp AI.
- [Kế hoạch Kanban và các điều kiện production](./current-kanban-plan.md),
  gồm các công việc `COST-01`, `SCALE-01`, `DATA-01` và các cổng nghiệm thu.

Giá công khai có thể thay đổi. Lưu lại báo giá theo vùng, cấu hình, kỳ tính
cước, thuế và ngày xác nhận; không dùng tài liệu này thay cho hợp đồng.
