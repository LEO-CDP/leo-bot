# Khái niệm sản phẩm LEO: Trung tâm điều hành bất động sản

> **Đối tượng đọc:** CEO, Ban điều hành, Giám đốc Khối Kinh doanh, Giám đốc Dự án  
> **Mục tiêu:** Mô tả sản phẩm, luồng sử dụng và giá trị kinh doanh từ góc nhìn quản trị.

## 1. Tầm nhìn sản phẩm

LEO là trung tâm điều hành bất động sản, hợp nhất ba lớp thông tin:

1. **Dữ liệu giao dịch và danh mục**: pháp nhân, dự án, tồn kho căn, cơ hội đầu tư, KPI.
2. **Dữ liệu khách hàng và bán hàng**: lead marketing, khách hàng đã giao dịch, ngân sách, nhu cầu sản phẩm.
3. **Tri thức nội bộ và trí tuệ nhân tạo**: nguồn tài liệu đã duyệt, câu hỏi điều hành, báo cáo và khuyến nghị có bằng chứng.

Mục tiêu của LEO không phải thay thế con người ra quyết định, mà giúp CEO và các khối vận hành nhìn thấy:

- Điều gì đang xảy ra.
- Dự án hoặc pháp nhân nào chịu tác động.
- Rủi ro và cơ hội nằm ở đâu.
- Hành động nào cần được giao, cho ai, trong thời hạn nào.
- Bằng chứng nào đang hỗ trợ kết luận.

## 2. Nguyên tắc sản phẩm dành cho CEO

### 2.1 Một phiên bản sự thật

Một số liệu chỉ được đưa vào khung quyết định khi có:

- Nguồn dữ liệu.
- Thời điểm cập nhật.
- Phạm vi tenant/tổ chức.
- Liên kết tới pháp nhân, dự án hoặc giao dịch liên quan.
- Trạng thái chất lượng dữ liệu.

### 2.2 Evidence-first

Mọi câu trả lời điều hành của LEO phải:

- Dựa trên dữ liệu nội bộ đã duyệt.
- Gắn tham chiếu bằng chứng.
- Không tự suy diễn thành cam kết pháp lý, định giá hay dự báo tài chính.
- Cho biết dữ liệu còn thiếu thay vì tạo câu trả lời giả định.

### 2.3 Phân quyền tối thiểu cần thiết

Người dùng chỉ nhìn thấy:

- Menu phù hợp với quyền.
- Dữ liệu thuộc tenant của mình.
- Thực thể được cấp quyền xem.
- Thao tác quản lý khi được cấp quyền `manage`.

Phía backend luôn kiểm tra lại quyền; giao diện chỉ ẩn menu là không đủ.

## 3. Vai trò sử dụng

| Vai trò | Mục tiêu chính | Phạm vi mặc định | Quyền quản trị |
|---|---|---|---|
| CEO | Điều hành toàn tập đoàn | Pháp nhân, dự án, tồn kho, đầu tư, KPI, AI, audit | Quản lý người dùng và ma trận quyền |
| Director | Điều hành khối/danh mục | Dự án, tồn kho, đầu tư, KPI, nguồn đã duyệt, audit | Quản lý nguồn khi được cấp quyền |
| Sales | Bán hàng và chăm sóc khách hàng | Dự án, tồn kho, KPI, nguồn kiến thức, LEO AI | Chỉ đọc nguồn; không truy cập pháp nhân, đầu tư hoặc audit theo preset |

Quyền thực tế có thể được CEO cấu hình chi tiết cho từng tài khoản. Preset vai trò chỉ là điểm khởi tạo.

## 4. Tổng quan luồng sản phẩm

```mermaid
flowchart LR
    A[Đăng nhập] --> B[Xác thực tenant và vai trò]
    B --> C[Nạp quyền theo tài khoản]
    C --> D[Dashboard LEO AI]
    D --> E[Chọn chủ đề điều hành]
    E --> F[Truy vấn dữ liệu cấu trúc]
    E --> G[Truy vấn tri thức nội bộ]
    F --> H[Xây dựng bằng chứng]
    G --> H
    H --> I[Câu trả lời / biểu đồ / danh sách]
    I --> J[Drill-down tới dự án, pháp nhân, hồ sơ hoặc giao dịch]
    J --> K[Giao hành động cho chủ sở hữu]
    K --> L[Audit và cập nhật trạng thái]
```

## 5. Flow đăng nhập và xác lập phiên

### 5.1 Luồng local demo

1. Người dùng mở `/admin`.
2. Hệ thống chuyển đến trang đăng nhập.
3. Người dùng nhập tenant, username và password.
4. Backend xác thực tài khoản trong `system_users`.
5. Hệ thống nạp role và `dashboard_permissions`.
6. Redis tạo phiên có thời gian hết hạn **30 phút không hoạt động**.
7. Mỗi request hợp lệ làm mới TTL của phiên.
8. Dashboard mở LEO AI làm màn hình mặc định.

### 5.2 Luồng SSO production

1. Người dùng đăng nhập qua Keycloak.
2. Callback lấy thông tin user, roles và tenant.
3. Redis lưu phiên nội bộ.
4. Dashboard áp dụng role/permission lên UI và API.
5. Logout xóa phiên local và chuyển người dùng tới flow logout của Keycloak.

### 5.3 Bảo vệ phiên

- Không gửi mật khẩu qua giao diện sau khi đăng nhập.
- Backend từ chối phiên thiếu tenant, subject, role hoặc quyền.
- Đổi quyền trong quản trị có hiệu lực khi người dùng đăng nhập lại hoặc phiên được cấp lại.
- Session hết hạn hiển thị luồng đăng nhập lại, không trả dữ liệu từ cache cũ.

## 6. Flow phân quyền chi tiết

CEO mở **Quản lý người dùng** và:

1. Tạo hoặc chỉnh sửa tài khoản.
2. Chọn role CEO, Director hoặc Sales.
3. Chọn quyền theo từng thực thể dữ liệu.
4. Phân biệt quyền:
   - **View**: được nhìn thấy và truy vấn.
   - **Manage**: được duyệt, thay đổi trạng thái hoặc quản trị.
5. Lưu password và ma trận quyền.
6. Ma trận được lưu trong `system_users.custom_data.dashboard_permissions`.
7. Khi đăng nhập, ma trận được đưa vào phiên và gửi kèm mỗi API request.
8. UI ẩn phần không được phép.
9. Backend kiểm tra lại từng endpoint và trả `403` khi bị gọi trực tiếp trái quyền.

### Ma trận quyền mặc định

| Thực thể | CEO | Director | Sales |
|---|---:|---:|---:|
| LEO AI | View | View | View |
| Tổng quan điều hành | View | View | View |
| Deal Pipeline | View | View | Theo cấu hình |
| Pháp nhân | View | Theo cấu hình | Theo cấu hình |
| Dự án và tồn kho | View/Manage theo policy | View | View |
| Đất & giao dịch đầu tư | View | View | Theo cấu hình |
| KPI kinh doanh | View | View | View |
| Nguồn đã duyệt | View/Manage | View/Manage | View |
| Audit | View | View | Không |
| Quản lý người dùng | View/Manage | Không | Không |

## 7. Mô hình dữ liệu cốt lõi

### 7.1 Quan hệ pháp nhân

```mermaid
flowchart TB
    P[Công ty mẹ] --> E1[Pháp nhân phát triển dự án]
    P --> E2[Pháp nhân đầu tư]
    E1 --> PR1[Dự án A]
    E1 --> PR2[Dự án B]
    PR1 --> U1[Đơn vị / căn hộ]
    PR1 --> C1[Khách hàng và lead]
    PR1 --> O1[Cơ hội đất / giao dịch đầu tư]
    PR2 --> U2[Đơn vị / căn hộ]
```

### 7.2 Chuỗi liên kết nghiệp vụ

- `legal_entities.legal_entity_code`
- `real_estate_projects.legal_entity_code`
- `investment_opportunities.legal_entity_code`
- `investment_opportunities.project_id`
- `real_estate_units.project_id`
- `customer_profile.metadata.project_id`

Luồng quan hệ này cho phép CEO đi từ:

**Pháp nhân → danh mục dự án → tồn kho → khách hàng/lead → giao dịch đầu tư và KPI**

hoặc ngược lại từ một dự án để nhìn legal entity sở hữu và mức độ phơi nhiễm đầu tư.

## 8. Flow màn hình Legal Entities

1. CEO mở **Legal Entities**.
2. Hệ thống liệt kê pháp nhân, code, trạng thái, tiền tệ và parent.
3. Người dùng mở một pháp nhân.
4. Backend trả:
   - Thông tin pháp nhân.
   - Công ty mẹ.
   - Công ty con.
   - Danh sách dự án trực tiếp và qua công ty con.
   - Số tổng căn, căn đang mở bán, đã bán.
   - Danh sách giao dịch đầu tư liên quan.
   - Tổng giá trị phơi nhiễm đầu tư.
5. CEO click dự án để mở Project detail.
6. CEO click giao dịch để mở Investment Analysis.
7. CEO click công ty mẹ/con để chuyển ngữ cảnh pháp nhân.

### Câu hỏi mà màn hình phải trả lời

- Pháp nhân nào đang sở hữu dự án?
- Pháp nhân nào có nhiều dự án hoặc đơn vị nhất?
- Bao nhiêu căn đang mở bán?
- Giao dịch đầu tư nào liên kết với pháp nhân hoặc dự án?
- Tổng giá trị giao dịch đang được thẩm định là bao nhiêu?

## 9. Flow Sales & Project Performance

1. CEO hoặc Sales mở **Sales & Project Performance**.
2. Dashboard tổng hợp:
   - Số dự án.
   - Tổng đơn vị.
   - Tồn kho mở bán.
   - Pipeline bán hàng.
   - Tỷ lệ sell-through.
3. Người dùng chọn dự án.
4. Màn hình hiển thị:
   - Cơ cấu inventory theo available, reserved, contracted, sold, hold.
   - KPI actual, target, variance.
   - Trạng thái chất lượng và nguồn dữ liệu.
   - Hành động bán hàng ưu tiên.
5. CEO click **Xem khách hàng**.
6. Modal hồ sơ khách hàng hỗ trợ:
   - Tất cả.
   - Digital leads.
   - Real customers.
   - Tìm theo tên, email, số điện thoại.
   - Phân trang.
7. Lead hiển thị nguồn marketing, campaign, lead score và stage.
8. Customer hiển thị transaction code, giá trị giao dịch, đơn vị, ngày giao dịch.

## 10. Phân loại khách hàng

| Loại | Định nghĩa | Bằng chứng bắt buộc |
|---|---|---|
| Digital Lead | Người quan tâm được tạo từ website, quảng cáo, landing page, event hoặc kênh đối tác | Campaign/source, stage và lead score |
| Customer | Người đã phát sinh booking, hợp đồng hoặc giao dịch mua | Transaction code, trạng thái, giá trị và thời điểm |

Quy tắc kiểm soát:

- Lead không được gắn transaction xác nhận.
- Customer bắt buộc có transaction.
- Anonymous visitor không được đánh đồng với customer.
- Một profile phải liên kết với một project hợp lệ qua `metadata.project_id`.

## 11. Flow Land & Investment Deals

1. Đầu tư tiếp nhận cơ hội quỹ đất.
2. Cơ hội phải gắn:
   - Pháp nhân sở hữu/khai thác.
   - Dự án liên quan nếu có.
   - Chủ sở hữu và trạng thái xác minh.
3. Hệ thống lưu scenario:
   - Giá mua.
   - Chi phí phát triển.
   - Thời gian nắm giữ.
   - Giá trị đầu ra.
4. Hệ thống tạo investment report với:
   - Source snapshot.
   - Quality summary.
   - Citation/evidence IDs.
5. CEO mở Deal Pipeline để:
   - So sánh trạng thái.
   - Xem verification risk.
   - Mở analysis và scenario.
6. Hệ thống không coi output là định giá pháp lý hoặc quyết định đầu tư cuối cùng.

## 12. Flow LEO AI cho CEO

1. Người dùng chọn LEO AI.
2. Dashboard chỉ hiển thị specialist agents được phép:
   - Projects & Inventory.
   - Investment Deals.
   - Legal Entities.
   - Business KPIs.
3. Người dùng nhập câu hỏi hoặc chọn prompt sẵn.
4. Backend:
   - Xác thực tenant.
   - Xác thực role đang active.
   - Kiểm tra permission thực thể.
   - Phân loại specialist agent.
   - Lấy dữ liệu cấu trúc.
   - Tìm vector knowledge liên quan.
   - Xây dựng evidence.
5. Model trả lời từ Internal Facts.
6. Giao diện hiển thị:
   - Câu trả lời.
   - Agent được sử dụng.
   - Danh sách evidence.
7. Cache được scope theo tenant, role và permission để tránh lẫn dữ liệu giữa vai trò.

### Ví dụ câu hỏi

- Dự án nào có tồn kho mở bán nhưng tỷ lệ bán chậm?
- Pháp nhân nào đang sở hữu nhiều giao dịch đầu tư nhất?
- Lead marketing nào đã có tín hiệu sẵn sàng đến site?
- Giao dịch nào thiếu hồ sơ pháp lý trước khi trình committee?
- KPI nào lệch mục tiêu và cần hành động trong ngày?

## 13. Flow dữ liệu nền

```mermaid
flowchart LR
    A[CRM / Digital Marketing] --> D[Ingestion]
    B[ERP / Accounting] --> D
    C[Project Control / Legal] --> D
    D --> E[PostgreSQL]
    E --> F[pgvector Knowledge Chunks]
    E --> G[Dashboard APIs]
    F --> H[RAG / Enterprise Chat]
    G --> I[Executive Dashboard]
    H --> I
    J[Dagster Jobs] --> D
    J --> K[Place Discovery / Enrichment]
    K --> E
```

### Nguyên tắc cập nhật

- Dữ liệu master cần source record ID và thời điểm nguồn cập nhật.
- Dữ liệu KPI cần as-of, snapshot version, target, data status và quality status.
- Nguồn knowledge cần approval, visibility scope và checksum.
- Job enrichment phải có trạng thái, tiến độ và audit trail.

## 14. Flow quyết định và bàn giao

```mermaid
sequenceDiagram
    participant CEO
    participant LEO as LEO Dashboard
    participant D as Data Platform
    participant O as Owner

    CEO->>LEO: Hỏi hoặc mở dashboard
    LEO->>D: Kiểm tra role, permission, tenant
    D-->>LEO: Dữ liệu + evidence
    LEO-->>CEO: KPI, rủi ro, khuyến nghị
    CEO->>LEO: Chọn bản ghi / drill-down
    CEO->>O: Giao quyết định hoặc hành động
    O->>LEO: Cập nhật trạng thái / kết quả
    LEO->>D: Ghi nhận audit
```

## 15. Chỉ số CEO nên theo dõi

### Danh mục

- Dự án đang bán.
- Tổng căn và tỷ lệ sell-through.
- Căn available, hold, reserved, contracted, sold.
- Tốc độ chuyển lead → site visit → contract.

### Tài chính

- Giá trị hợp đồng.
- Tiền đã thu.
- Công nợ quá hạn.
- Giá trị phơi nhiễm giao dịch đầu tư.
- Sai lệch chi phí dự án.

### Rủi ro và chất lượng

- Tỷ lệ KPI fresh/provisional/stale.
- Hồ sơ pháp lý còn thiếu.
- Dự án hoặc giao dịch có dữ liệu conflict.
- Số action quá hạn.

### Khách hàng

- Digital leads theo project và campaign.
- Lead mới, contacted, qualified, site visit, negotiating.
- Customer có giao dịch.
- Tỷ lệ chuyển đổi lead → customer.
- Giá trị giao dịch theo dự án.

## 16. Guardrails sản phẩm

- Không hiển thị dữ liệu của tenant khác.
- Không dùng giao diện làm lớp bảo mật duy nhất.
- Không gộp lead chưa giao dịch vào doanh số khách hàng.
- Không hiển thị transaction cho role không được cấp permission.
- Không dùng câu trả lời AI thay cho quyết định pháp lý hoặc đầu tư.
- Không thay đổi quyền mà không lưu audit.
- Không bỏ qua evidence chỉ vì dữ liệu trực quan đẹp hơn.

## 17. Lộ trình triển khai cho CEO

### Giai đoạn 1: Điều hành minh bạch

- Dashboard tập đoàn.
- Legal Entities.
- Projects & Inventory.
- Sales Performance.
- Investment Pipeline.

### Giai đoạn 2: Điều hành có hành động

- KPI target/actual.
- Executive brief.
- Management actions.
- Audit theo quyết định.
- Phân quyền chi tiết.

### Giai đoạn 3: AI hỗ trợ quyết định

- Specialist executive agents.
- Evidence-first response.
- Cross-entity reasoning.
- Cảnh báo dữ liệu thiếu hoặc conflict.

### Giai đoạn 4: Tối ưu doanh nghiệp

- Tích hợp CRM/ERP/Project Control production.
- Dự báo bán hàng và cash collection.
- Phát hiện bottleneck theo funnel.
- Cảnh báo pháp lý, công nợ và tồn kho.

## 18. Kết luận dành cho CEO

LEO tạo ra một lớp điều hành thống nhất trên top:

- Pháp nhân và cấu trúc sở hữu.
- Dự án và inventory.
- Lead marketing và customer có giao dịch.
- Giao dịch đầu tư và diligence.
- KPI, evidence và action.

Giá trị chính không nằm ở việc có nhiều dashboard, mà ở khả năng **đi từ một câu hỏi điều hành đến bản ghi nguồn, quan hệ kinh doanh và hành động cụ thể mà không rời khỏi một flow kiểm soát được**.
