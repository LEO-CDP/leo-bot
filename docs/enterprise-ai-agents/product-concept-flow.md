# Khái niệm sản phẩm LEO: Enterprise AI Platform cho bất động sản

> **Đối tượng đọc:** CEO, Ban điều hành, Giám đốc Khối, HR và IT
> **Mục đích:** Mô tả product concept và các luồng nghiệp vụ từ góc nhìn điều hành doanh nghiệp.
> **Nguồn chuẩn:** `ENTERPRISE_AI_PLATFORM.docx.md`.

## 1. Bản chất sản phẩm

LEO là một **Enterprise AI Platform** phục vụ doanh nghiệp bất động sản đa pháp nhân, đa dự án và đa hệ thống nguồn.

Nền tảng hợp nhất ba lớp:

1. **Dữ liệu nghiệp vụ chính thức**
   - Legal Entity, nhân sự và đơn vị kinh doanh.
   - Dự án, inventory, bảng giá và trạng thái sản phẩm.
   - Lead, customer, giao dịch, doanh thu và công nợ.
   - Cơ hội đầu tư, KPI, executive brief và action.
2. **Tri thức tổ chức đã kiểm soát**
   - SOP, chính sách, onboarding, tài liệu dự án và pháp lý.
   - Version, người phê duyệt, trạng thái hiệu lực và nguồn.
3. **AI Agent có phân quyền**
   - Hỗ trợ hỏi đáp và tổng hợp.
   - Không tự nâng quyền.
   - Không tự thay đổi giá, inventory, giao dịch hoặc quyết định phê duyệt.
   - Chỉ sử dụng dữ liệu và tri thức trong phạm vi được cấp.

Giá trị cốt lõi là cung cấp cho CEO một lớp điều hành chung để:

- Xem Group View và drill-down theo pháp nhân, dự án, khu vực, thời gian.
- Phân biệt số thực tế, kế hoạch và dự báo.
- Kiểm soát giỏ hàng, bảng giá và giao dịch.
- Đo ROI AI, thời gian tiết kiệm và hiệu quả bán hàng.
- Phát hiện dữ liệu lệch, rủi ro pháp lý và điểm nghẽn vận hành.
- Chuyển insight thành action có chủ sở hữu, hạn xử lý và audit.

## 2. Cách đọc trạng thái trong tài liệu

Tài liệu nguồn là tập yêu cầu nền tảng; không phải mọi yêu cầu đều đã hoàn thành trong demo hiện tại.

| Trạng thái | Ý nghĩa |
|---|---|
| **Đang có trong luồng demo** | Có API, giao diện hoặc seed tương ứng ở dashboard hiện tại |
| **Năng lực cần vận hành** | Luồng đã được mô hình hóa nhưng cần tích hợp, cấu hình hoặc quy trình doanh nghiệp |
| **Yêu cầu nền tảng mục tiêu** | Khả năng bắt buộc để production-ready theo tài liệu chuẩn |

Các flow sau mô tả trải nghiệm mục tiêu và chỉ rõ phần nào cần bảo toàn khi mở rộng production.

## 3. Nguyên tắc sản phẩm không được phá vỡ

### 3.1 Một phiên bản dữ liệu nghiệp vụ

Mọi KPI và câu trả lời phải có:

- Tenant và phạm vi tổ chức.
- Pháp nhân, dự án hoặc sản phẩm liên quan.
- Nguồn hệ thống.
- Thời điểm cập nhật.
- Snapshot/version nếu áp dụng.
- Trạng thái xác minh và chất lượng.
- Phân loại actual, plan hoặc forecast.

### 3.2 AI chỉ hỗ trợ, không sở hữu giao dịch

AI được phép:

- Tìm kiếm và tổng hợp.
- Giải thích KPI và rủi ro.
- Soạn khuyến nghị, checklist và báo cáo.
- Gợi ý hành động dựa trên evidence.

AI không được:

- Tự đổi giá bán.
- Tự đổi trạng thái căn hoặc giao dịch.
- Tự phê duyệt tài liệu, deal hoặc hợp đồng.
- Tự cấp quyền hoặc nâng quyền qua prompt.
- Trả lời từ dữ liệu chưa xác thực khi nghiệp vụ yêu cầu dữ liệu chính thức.

### 3.3 Phân quyền đa lớp

Một request phải đi qua đồng thời:

1. Identity và session.
2. Tenant.
3. Role.
4. Legal Entity.
5. Project.
6. Thực thể dữ liệu.
7. Hành động: xem, tạo, sửa, xóa, duyệt, export.
8. Scope riêng của AI Agent và Knowledge Base.

Chỉ ẩn menu hoặc button là chưa đủ; backend và database policy phải kiểm tra lại.

### 3.4 Evidence-first

Mọi câu trả lời điều hành cần:

- Chỉ sử dụng nguồn đã duyệt và dữ liệu trong quyền.
- Gắn evidence/citation.
- Nêu version tri thức hoặc snapshot dữ liệu.
- Cảnh báo khi AI và dữ liệu nghiệp vụ chính thức không khớp.
- Nói rõ dữ liệu thiếu, không tự bịa.

## 4. Nhóm vai trò

| Vai trò | Mục tiêu | Phạm vi điển hình | Lưu ý quản trị |
|---|---|---|---|
| CEO | Điều hành tập đoàn, ROI, rủi ro, hiệu quả | Group View, Legal Entity, Project, Inventory, Deals, AI usage | Có quyền cấu hình ma trận và phê duyệt theo policy |
| Director | Điều hành pháp nhân/khối/danh mục | Entity/Project được giao, KPI, pipeline, nguồn kiến thức | Không tự vượt phạm vi được cấp |
| Sales | Tư vấn, chăm sóc và chuyển đổi lead | Dự án, inventory, lead/customer thuộc owner hoặc scope | Không được sở hữu riêng dữ liệu công ty |
| HR/Admin | Onboarding, offboarding và tri thức | Tài khoản, SOP, đào tạo, handover | Phải khóa/thu hồi quyền khi nhân sự nghỉ |
| IT/Security | IAM, hạ tầng, tích hợp và audit | SSO, Tenant, RLS, secret, backup, monitoring | Quản trị kỹ thuật, không mặc nhiên có quyền nghiệp vụ |

> Lưu ý: Demo dashboard hiện dùng role/preset CEO, Director, Sales và ma trận quyền chi tiết. Các vai trò HR, IT là phạm vi nền tảng mục tiêu theo tài liệu nguồn.

## 5. Luồng đăng nhập và quản trị phiên

```mermaid
flowchart LR
    A[Người dùng] --> B{Keycloak SSO / Local Demo}
    B --> C[Xác thực identity]
    C --> D[Xác định tenant, role, entity, project scope]
    D --> E[Nạp ma trận quyền]
    E --> F[Tạo phiên Redis]
    F --> G[Dashboard LEO AI]
    G --> H[Mọi API kiểm tra lại quyền]
    H --> I[Audit request và hành động nhạy cảm]
```

### 5.1 Production

1. Đăng nhập qua Keycloak/OpenID Connect.
2. Hỗ trợ đồng bộ user từ hệ thống HR theo yêu cầu nền tảng.
3. Nạp tenant, legal entity, project, role và permission.
4. Áp dụng MFA cho quản trị và nhóm có quyền cao.
5. Tạo session có thời gian hết hạn.
6. Logout hoặc offboarding phải thu hồi session, token và API access.
7. Ghi nhận đăng nhập, đăng xuất, thất bại và thao tác nhạy cảm.

### 5.2 Local demo

- Có tài khoản CEO, Director, Sales để trải nghiệm luồng.
- Session Redis hiện có TTL 30 phút không hoạt động.
- CEO có thể dùng user management để cấu hình quyền.
- Login demo không thay thế yêu cầu SSO/MFA cho production.

## 6. Luồng quản trị đa pháp nhân

```mermaid
flowchart TB
    G[Group View] --> E1[Pháp nhân A]
    G --> E2[Pháp nhân B]
    E1 --> P1[Dự án / đơn vị kinh doanh]
    E2 --> P2[Dự án / đơn vị kinh doanh]
    P1 --> I1[Inventory / Giá / Sale]
    P2 --> I2[Inventory / Giá / Sale]
    P1 --> C1[Lead / Customer]
    P2 --> C2[Lead / Customer]
```

1. CEO mở Group View.
2. Chọn filter pháp nhân, dự án, khu vực hoặc thời gian.
3. Hệ thống hiển thị:
   - Doanh thu.
   - Pipeline và tiến độ bán.
   - Tồn kho/giỏ hàng.
   - Giá bán và version.
   - KPI actual, plan, forecast.
4. CEO so sánh hiệu suất giữa pháp nhân, dự án và nhóm môi giới.
5. CEO drill-down tới legal entity, project, inventory hoặc deal.
6. Mọi con số phải giữ lại nguồn, thời gian và trạng thái chất lượng.

## 7. Flow kiểm soát giỏ hàng, giá bán và giao dịch

### 7.1 Danh mục sản phẩm

Mỗi sản phẩm bất động sản cần:

- Mã định danh duy nhất.
- Dự án và pháp nhân.
- Loại sản phẩm, khối, tầng, diện tích.
- Bảng giá theo thời điểm/version.
- Trạng thái inventory.
- Lịch sử thay đổi.

### 7.2 Chuẩn hóa trạng thái

Khái niệm chuẩn:

- `Available`
- `Reserved`
- `Deposited`
- `Sold`
- `Blocked`

Các trạng thái kỹ thuật như `Hold`, `Booking`, `Contracted`, `Withdrawn` phải ánh xạ rõ vào lifecycle nghiệp vụ, không được hiểu khác nhau giữa các màn hình.

### 7.3 Luồng thay đổi giá hoặc trạng thái

```mermaid
sequenceDiagram
    participant U as Người được cấp quyền
    participant L as LEO Platform
    participant A as Approver
    participant S as Source of Truth

    U->>L: Đề xuất thay đổi
    L->>L: Kiểm tra quyền + idempotency + version
    L->>A: Gửi yêu cầu phê duyệt
    A-->>L: Duyệt / từ chối
    L->>S: Áp dụng thay đổi đã duyệt
    L->>L: Ghi audit, old/new value, actor
    L-->>U: Kết quả và version mới
```

Guardrails bắt buộc:

- AI không tự thay đổi giá hoặc trạng thái.
- Không cho hai nhân viên giữ chỗ cùng một sản phẩm trái quy định.
- Thay đổi phải có version/expected update để tránh ghi đè.
- Ngoại lệ, bất thường và lịch sử điều chỉnh phải báo cáo được.

## 8. Flow Legal Entities

1. Người dùng được cấp quyền mở **Legal Entities**.
2. Hệ thống hiển thị legal code, tên, parent, trạng thái, tax/registration.
3. Drill-down trả về:
   - Parent entity.
   - Subsidiaries.
   - Dự án trực tiếp và dự án qua công ty con.
   - Inventory theo dự án.
   - Investment opportunities và exposure.
4. Người dùng click để chuyển sang Project detail hoặc Deal Analysis.
5. Màn hình phải cho biết:
   - Pháp nhân nào sở hữu/kênh vận hành dự án.
   - Sản phẩm đang mở bán bao nhiêu.
   - Giao dịch đầu tư liên quan đến dự án/pháp nhân nào.
   - Tổng giá trị deal đang được thẩm định.

## 9. Flow Sales & Project Performance

```mermaid
flowchart LR
    A[Portfolio summary] --> B[Chọn dự án]
    B --> C[Inventory lifecycle]
    B --> D[Actual / Plan / Forecast KPI]
    B --> E[Lead và Customer]
    E --> F[Digital Lead funnel]
    E --> G[Customer transaction]
    C --> H[Priority sales action]
    D --> H
    F --> H
    G --> I[Revenue / Collection / Conversion]
```

Dashboard phải hiển thị:

- Số dự án.
- Tổng inventory và available stock.
- Reserved, deposited, sold, blocked.
- Sell-through và sales pipeline.
- Giá trị hợp đồng, tiền đã thu, công nợ.
- Tiến độ dự án và sai lệch chi phí.
- Actual, target/plan, previous và forecast.
- Chất lượng dữ liệu và freshness.

Từ project, user có thể drill-down:

- Danh sách sản phẩm.
- Lead từ digital marketing.
- Customer có giao dịch.
- Action cần ưu tiên.

## 10. Phân loại Lead và Customer

| Loại | Định nghĩa vận hành | Dữ liệu bắt buộc | Không được suy diễn |
|---|---|---|---|
| Digital Lead | Người quan tâm từ web, paid ads, landing page, event hoặc referral | Nguồn/campaign, project, stage, lead score, thời điểm | Không xem là customer khi chưa giao dịch |
| Customer | Người đã đặt cọc, ký hợp đồng hoặc phát sinh giao dịch mua | Transaction code, trạng thái, giá trị, ngày, project/unit | Không chỉ dựa vào đăng ký/contact |

Quy tắc:

- Dữ liệu khách hàng thuộc tổ chức, không thuộc cá nhân nhân viên.
- Khi nhân viên nghỉ việc, lead/customer và lịch sử phải chuyển giao theo offboarding flow.
- Lịch sử trò chuyện và tương tác được lưu theo chính sách retention.
- Nhân viên cũ không được tiếp tục truy cập sau khi tài khoản bị khóa.

## 11. Flow Land & Investment Deals

1. Nhận opportunity gắn pháp nhân và dự án liên quan.
2. Gán owner, unit và trạng thái verification.
3. Thu thập hồ sơ pháp lý, quy hoạch, chứng cứ giao dịch.
4. Xây scenario với giả định rõ ràng.
5. Sinh report với source snapshot, quality summary và citations.
6. Chuyển review/approval theo quyền.
7. Hiển thị trong Deal Pipeline và Legal Entity exposure.

Output AI hoặc report chỉ là hỗ trợ thẩm định; không phải kết luận pháp lý, định giá hay quyết định đầu tư cuối cùng.

## 12. Flow LEO AI cho người dùng điều hành

```mermaid
sequenceDiagram
    participant U as User
    participant UI as Dashboard
    participant A as Authorization
    participant R as RAG / Data
    participant M as AI Model

    U->>UI: Câu hỏi / prompt
    UI->>A: Tenant + role + permissions
    A-->>UI: Scope được phép
    UI->>R: Structured records + approved knowledge
    R-->>M: Internal Facts + evidence
    M-->>UI: Câu trả lời
    UI-->>U: Answer + citations + agent label
```

Các specialist agent ví dụ:

- Projects & Inventory.
- Land & Investment Deals.
- Legal Entities.
- Business KPIs.

Guardrails AI:

- RAG không vượt quyền của user.
- Agent và Knowledge Base phải có scope riêng.
- Prompt hoặc nội dung tài liệu không được nâng quyền.
- Agent không được tự thực hiện thay đổi nghiệp vụ nhạy cảm.
- Câu hỏi, nguồn và version tri thức cần lưu theo chính sách bảo mật/audit.

## 13. Flow Knowledge Governance

1. Nguồn được tải lên và gắn:
   - Pháp nhân/project.
   - Người tải lên.
   - Loại và version.
   - Visibility scope.
2. Hệ thống ingest và tạo chunk.
3. Người phê duyệt chuyển trạng thái.
4. RAG chỉ truy vấn nguồn đủ điều kiện.
5. Thu hồi/vô hiệu hóa nguồn khi hết hiệu lực.
6. Ghi audit cho upload, approval, retry, visibility và version.

Knowledge governance phải tách biệt khỏi quyền vận hành transaction. Được đọc tài liệu không đồng nghĩa được sửa dữ liệu nghiệp vụ.

## 14. Flow HR: onboarding, ownership và offboarding

### 14.1 Onboarding

1. HR tạo hồ sơ nhân sự.
2. Đồng bộ user vào SSO/IAM.
3. Cấp role, tenant, legal entity và project scope.
4. AI Assistant cung cấp SOP và tài liệu theo phòng ban/vị trí.
5. Theo dõi bài kiểm tra, mức hoàn thành và thời gian đạt năng suất.

### 14.2 Bảo toàn dữ liệu khi nhân sự nghỉ việc

1. HR phát offboarding event.
2. Hệ thống khóa account và thu hồi session/token.
3. Lead/customer/project được chuyển cho người nhận.
4. Lịch sử tương tác và audit được bảo toàn theo tổ chức.
5. Xuất báo cáo handover và xác nhận hoàn tất.
6. User cũ không còn truy cập dữ liệu.

## 15. Flow ROI và hiệu quả AI

CEO cần dashboard AI ROI gồm:

- Chi phí AI theo pháp nhân/phòng ban.
- Số request, token và chi phí theo Agent.
- Thời gian xử lý trước/sau AI.
- Số giờ nhân sự tiết kiệm.
- Tỷ lệ câu trả lời chính xác.
- Tỷ lệ cần human handoff.
- Lead → customer conversion.
- So sánh hiệu suất dự án/nhóm môi giới.
- Chi phí vượt budget.
- ROI theo tháng/quý.

Mức độ ROI phải đo trên cùng một baseline và tách:

- Actual: dữ liệu đã xảy ra.
- Plan: ngân sách/mục tiêu.
- Forecast: dự báo.

## 16. Flow audit, kiểm toán và security monitoring

Tối thiểu ghi nhận:

- Login/logout và login thất bại.
- View, create, update, delete và export.
- Permission changes.
- Upload/approve/revoke knowledge.
- AI question, nguồn/version sử dụng và thao tác agent, theo retention policy.
- Transaction, giá, inventory adjustment.
- Tích hợp và retry.
- Handover/offboarding.

Security monitoring cần cảnh báo:

- Đăng nhập thất bại bất thường.
- Download dữ liệu bất thường.
- Truy cập trái scope.
- API usage bất thường.
- Backup thất bại.
- Service hoặc database suy giảm.

## 17. Flow tích hợp hệ thống

```mermaid
flowchart LR
    CRM[CRM / Digital Marketing] --> API[Integration API]
    ERP[ERP / Accounting] --> API
    HRIS[HRIS] --> API
    PMS[Project / Inventory System] --> API
    API --> Q[Validation + Idempotency]
    Q --> DB[PostgreSQL]
    Q --> O[Operations Monitor]
    DB --> DASH[Dashboard]
    DB --> RAG[RAG / AI Agent]
```

Yêu cầu tích hợp:

- ERP, CRM, quản lý dự án và HRIS.
- Đồng bộ pháp nhân, project và inventory.
- Webhook cho sự kiện nghiệp vụ.
- Authentication và rate limiting.
- Retry và idempotency.
- Conflict handling với source of truth.
- Theo dõi trạng thái đồng bộ và lịch sử lỗi.

## 18. Yêu cầu vận hành production

### 18.1 Bảo mật dữ liệu

- PostgreSQL Row-Level Security theo tenant và scope.
- TLS khi truyền tải.
- Mã hóa dữ liệu nhạy cảm khi lưu trữ.
- Secret/API credential quản lý tập trung.
- Chính sách lưu trữ/xóa dữ liệu.
- Không để RAG vượt quyền user.

### 18.2 Backup và disaster recovery

- Backup PostgreSQL, file và cấu hình theo lịch.
- Mã hóa bản sao lưu.
- Lưu backup độc lập.
- Point-in-Time Recovery.
- Xác định RPO và RTO.
- Kiểm thử restore định kỳ.
- Dashboard trạng thái backup và cảnh báo.

### 18.3 Platform operations

- Tách Development, Staging, Production.
- CI/CD và kiểm thử trước release.
- Health check API, PostgreSQL, Redis và AI.
- Theo dõi CPU, RAM, disk, connection, latency.
- Log tập trung.
- Runbook, rollback và tài liệu vận hành.

## 19. Chỉ số CEO theo dõi

### Phân khúc kinh doanh

- Actual, plan và forecast doanh thu.
- Giá trị hợp đồng và cash collection.
- Sell-through, available/reserved/deposited/sold/blocked.
- Thời gian giữ chỗ và xung đột reservation.
- Lead → site visit → deposit → contract → customer.

### Pháp nhân và project

- Hiệu suất theo pháp nhân và dự án.
- Giá trị deal/exposure.
- Tiến độ dự án.
- Sai lệch chi phí.
- Rủi ro pháp lý.

### AI và vận hành

- Cost per Agent/tenant/department.
- Token và request.
- Accuracy/human handoff.
- Hours saved.
- Process lead time.
- ROI theo tháng/quý.

## 20. Lộ trình ưu tiên

### Giai đoạn A — Trust & Governance

- SSO, RBAC, tenant/entity/project scope.
- RLS và audit.
- Knowledge approval/version.
- Inventory/price approval policy.
- Backup/restore baseline.

### Giai đoạn B — Executive Visibility

- Group View.
- Legal Entity relationship.
- Project Performance.
- Deal Pipeline.
- Actual/Plan/Forecast KPI.

### Giai đoạn C — Operating Actions

- Lead/customer ownership.
- Offboarding handover.
- Approval workflow.
- Executive brief/action.
- AI ROI dashboard.

### Giai đoạn D — Enterprise Integration

- CRM, ERP, HRIS, Project Control.
- Webhook, retry, idempotency.
- Conflict resolution.
- Monitoring và scale.

## 21. Tiêu chí CEO chấp nhận sản phẩm

Một release chỉ đạt yêu cầu doanh nghiệp khi:

1. CEO xem được Group View và drill-down đúng phạm vi.
2. Dữ liệu actual/plan/forecast không bị trộn.
3. Pháp nhân, project, inventory và deal liên kết nhất quán.
4. Lead và customer có rule phân loại rõ.
5. Giá và inventory không bị AI tự ý thay đổi.
6. Mọi thay đổi nhạy cảm có approval và audit.
7. User/Agent không vượt quyền tenant/entity/project.
8. Knowledge chỉ dùng nguồn đã duyệt.
9. AI có evidence và cảnh báo conflict.
10. Có dashboard AI cost/ROI.
11. Offboarding thu hồi access và bàn giao dữ liệu.
12. Có backup, restore test và runbook vận hành.

## 22. Kết luận

LEO không chỉ là một chatbot hoặc một dashboard. Đây là nền tảng điều hành enterprise cho doanh nghiệp bất động sản, nối ba dòng chảy:

- **Dữ liệu nghiệp vụ:** pháp nhân, dự án, inventory, giá, giao dịch.
- **Dữ liệu con người:** nhân sự, lead, customer, ownership, handover.
- **Tri thức và AI:** RAG, agent, evidence, action và ROI.

Giá trị CEO nhận được là khả năng đi từ một câu hỏi hoặc rủi ro tới đúng pháp nhân, đúng dự án, đúng nguồn bằng chứng, đúng chủ sở hữu hành động và đúng audit trail—trong một flow được kiểm soát.
