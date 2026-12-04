# Kế hoạch nâng cấp nền tảng AI cho ngành bất động sản

## 1. Phạm vi

Tài liệu này tập trung vào hai luồng trong [`use_case_demo.md`](./use_case_demo.md):

* **Demo 2 – Bản tin điều hành buổi sáng**
* **Demo 3 – Khách hàng tự tìm hiểu và nhận tư vấn minh bạch**

Kế hoạch sử dụng nền tảng hiện có làm chính, đồng thời đối chiếu với [`demo1-development-plan.md`](./demo1-development-plan.md) để dùng chung:

* cùng mô hình tenant/pháp nhân;
* cùng kho tri thức và citation;
* cùng identity, consent, permission và audit;
* cùng luồng RAG/AI;
* cùng mô hình dữ liệu dự án bất động sản.

Không sao chép kiến trúc cũ thành các “mini system” riêng cho từng demo.

## 2. Mục tiêu nghiệp vụ

### 2.1. Demo 2 – Bản tin điều hành buổi sáng

Hệ thống phải tạo được một bản tin theo lịch, trong đó:

1. Tổng hợp doanh số, hợp đồng, tiền đã thu, khoản đến hạn, công nợ, tiến độ dự án, chi phí và nghĩa vụ pháp lý.
2. Hiển thị thời điểm cập nhật, nguồn dữ liệu, mức độ đầy đủ và trạng thái số liệu.
3. Phân biệt rõ:
   * số đã chốt;
   * số tạm tính;
   * số dự báo;
   * chưa có dữ liệu.
4. Chỉ ra tối đa năm biến động, năm rủi ro và các quyết định đang chờ.
5. Cho phép lãnh đạo mở nguồn/citation và giao việc cho người chịu trách nhiệm.
6. Không thay số thiếu bằng `0` và không dùng mô hình AI để tính lại sổ sách.

### 2.2. Demo 3 – Khách hàng tự tìm hiểu và nhận tư vấn minh bạch

Hệ thống phải hỗ trợ:

1. Tư vấn 24/7 về dự án, vị trí, tiện ích, sản phẩm, giá và chính sách thanh toán.
2. Chỉ trả lời từ tài liệu dự án đã được phê duyệt và còn hiệu lực.
3. Nêu ngày cập nhật và liên kết/đoạn nguồn cho từng nhận định trọng yếu.
4. Cho khách tự nguyện nhập ngân sách, thu nhập và nghĩa vụ thanh toán.
5. Mô phỏng lịch thanh toán theo công thức được kiểm thử, không tính bằng LLM.
6. Không cam kết lợi nhuận, không chấm điểm tín dụng và không đại diện như tư vấn viên đã xác nhận hợp đồng.
7. Khi khách đồng ý, lưu consent, tóm tắt nhu cầu và chuyển cho nhân viên/đại lý được phân công.

## 3. Kết quả kiểm tra code hiện tại

### 3.1. Các năng lực có thể tái sử dụng

| Thành phần hiện có | Trạng thái đã xác minh | Cách tái sử dụng |
| ----- | ----- | ----- |
| FastAPI router | [`main_app.py`](../../main_app.py) đăng ký các router chat, knowledge và channel outbound | Thêm router `executive` và `real_estate` riêng; không nhồi endpoint nghiệp vụ vào [`leobot_main_router.py`](../../leobot_router/leobot_main_router.py). |
| LangGraph RAG | [`rag_agent.py`](../../leoai/rag_agent.py) có graph trạng thái, intent route, context, prompt và lưu chat | Tạo graph riêng cho tư vấn bất động sản; tái sử dụng mẫu state/node. |
| Intent detection | [`ai_intent_detection.py`](../../leoai/ai_intent_detection.py) đã khai báo `DATA_ANALYTICS_CHAT` và `PRODUCT_CATALOG_CHAT` | Thêm handler thực tế cho hai intent; hiện tại request handler vẫn fallback về general chat cho intent chưa có chuyên xử lý. |
| Document RAG | [`rag_knowledge_manager.py`](../../leoai/rag_knowledge_manager.py) lưu và truy xuất excerpt theo `tenant_id`, visitor và embedding 768 chiều | Dùng cho tài liệu dự án được duyệt và báo cáo điều hành; bổ sung scope/approval/version thay vì tạo một kho RAG thứ hai. |
| Prompt chống hallucination | [`rag_prompt_builder.py`](../../leoai/rag_prompt_builder.py) yêu cầu nêu uncertainty, không bịa citation và xem tài liệu như dữ liệu | Tạo instruction riêng cho executive/custodian nhưng giữ quy tắc “document is evidence, not instruction”. |
| Multi-provider AI | [`ai_core.py`](../../leoai/ai_core.py) hỗ trợ Google, OpenAI và OpenRouter | Route model theo tác vụ, không hard-code provider trong nghiệp vụ. |
| Customer profile và event pipeline | `customer_profile` và `transactional_context` được dùng bởi Dagster trong [`arango_to_postgres_leo_cdp.py`](../../dags_pipelines/arango_to_postgres_leo_cdp.py) | Đồng bộ lead interaction, đặt chỗ, hợp đồng và thanh toán theo profile; không lưu mọi dữ liệu dự án vào CDP. |
| Chat/session | `chat_sessions`, `chat_messages`, `chat_message_embeddings`, `conversational_context`, Redis | Dùng cho lịch sử tư vấn, phiên 24/7, continuity và lưu citation ở message metadata. |
| Consent | `persona_consents` là append-only và `persona_has_consent()` kiểm tra consent còn hiệu lực | Dùng cho quyền lưu ngân sách/thu nhập, liên hệ và chuyển lead. |
| Temporary context | `persona_contexts` lưu tình huống có `valid_until` | Lưu dữ liệu do khách tự khai với TTL; không dùng làm hồ sơ tài chính dài hạn. |
| Action/feedback | `recommendation_items`, `recommendation_decisions`, `recommendation_outcomes` | Dùng cho `ask_question`, `human_handoff`, lịch sử đề xuất và phản hồi của khách. |
| Geospatial data | `geo_places` có PostGIS, địa chỉ, category và source enrichment | Dùng cho tiện ích quanh dự án; không dùng `geo_places` làm project/unit inventory. |
| Dagster | Có pipeline PostgreSQL và geo-place enrichment trong [`geo_places_pipeline.py`](../../dags_pipelines/geo_places_pipeline.py) | Tạo job ingest KPI, tạo briefing và đồng bộ catalog; giữ API request ngắn. |
| Test patterns | Có test cho document isolation, startup SQL, RAG, nearby places, Redis và Dagster | Dùng cùng pattern cho schema migration, tenant isolation, RAG grounding và E2E. |

### 3.2. Các khoảng trống hiện tại

| Khoảng trống | Ảnh hưởng |
| ----- | ----- |
| Chưa có connector CRM/CDP, ERP/kế toán, PM/project control, hợp đồng và legal chuyên biệt | Demo 2 chưa thể lấy số liệu vận hành thật. |
| `transactional_context` hiện chủ yếu là event/profile theo mô hình khách hàng | Không nên dùng trực tiếp làm bảng fact cho các KPI tổng hợp của tập đoàn. |
| `customer_metrics` và `refresh_customer_metrics()` mang logic RFM/CLV bán lẻ | Không đủ cho doanh số BĐS, thu tiền, công nợ, tiến độ hoặc legal obligation. |
| Chưa có project, phase, block, unit, price version và inventory status | Demo 3 chưa thể trả lời chính xác về sản phẩm đang mở bán. |
| Chưa có lead và owner/assignment lifecycle rõ ràng | Không thể chống lead trùng, giao đúng sales/đại lý hoặc đo SLA phản hồi. |
| `knowledge_sources.user_id` và retrieval hiện giới hạn tài liệu theo visitor | Tài liệu dự án công khai và tài liệu nội bộ cần scope theo tenant/dự án thay vì chỉ visitor. |
| `knowledge_sources.status` biểu thị processing status, không biểu thị approval/content validity | Không thể chỉ lấy tài liệu đã được phê duyệt cho khách. |
| Upload chính hiện chỉ hỗ trợ public URL; PDF bị từ chối | Không đủ để ingest brochure, bảng giá, chính sách thanh toán hoặc hồ sơ dự án. |
| Chưa có payment-simulation engine | Không được giao công thức tài chính cho LLM. |
| Chưa có executive briefing, quality score hoặc action assignment | AI chưa thể chứng minh nguồn số liệu và trách nhiệm xử lý. |
| Tenant trong web chat hiện thường được mặc định là `default` | Cần xác thực tenant/pháp nhân trước khi triển khai enterprise. |
| RLS helper tồn tại nhưng các lệnh bật RLS vẫn được comment | Schema source có cơ chế nhưng database vận hành phải được audit trước khi tuyên bố cô lập dữ liệu. |
| `system_users` là bảng legacy có `role INTEGER` và `user_pass` | Không nên dùng password nội bộ hoặc role số làm nền SSO/RBAC mới. |

### 3.3. Trạng thái kiểm tra database

Kết quả hiện tại:

* [`leo360_schema.sql`](../../sql_scripts/leo360_schema.sql) có customer, transaction, chat, knowledge, PostGIS, persona/consent và recommendation.
* Chưa có table chuyên biệt cho project, unit, lead, metric snapshot, executive brief hoặc management action.
* RLS có helper nhưng chưa được kích hoạt trong source script.
* Database trực tiếp chưa thể kiểm tra vì VS Code không có database connection (`Connection not found`).

Trước migration production, phải audit database thật để xác nhận:

1. schema/version hiện hành;
2. role kết nối ứng dụng và quyền BYPASSRLS;
3. policy RLS và setting `app.tenant_id`;
4. extension `vector`, `postgis`, `pg_trgm`;
5. dữ liệu `tenant_id='default'` và tenant/cdp profile orphan;
6. kích thước/index của `knowledge_chunks`, `chat_messages` và `transactional_context`;
7. backup/restore và migration rollback;
8. dữ liệu nhạy cảm hiện có trong `context_data`, `metadata` và `message`.

## 4. Nguyên tắc nâng cấp

1. **Source system vẫn là nguồn đúng nhất.** PostgreSQL Leo Bot là serving/analytics copy, không thay CRM, kế toán, ERP hoặc Base.vn.
2. **Mọi KPI phải có grain.** Một metric value phải biết tenant, pháp nhân, project, kỳ, đơn vị, source và thời điểm.
3. **Tách event khách hàng khỏi metric điều hành.**
   * `transactional_context`: sự kiện theo profile/user.
   * `business_metric_values`: snapshot KPI đã được source system chốt hoặc pipeline tổng hợp.
4. **Tách project khỏi `geo_places`.**
   * `geo_places`: tiện ích/địa điểm xung quanh.
   * `real_estate_projects`: sản phẩm phát triển và nội dung thương mại.
   * `real_estate_units`: inventory/căn/lô/tàu/khối bán.
5. **Tài liệu không được nhân bản theo use case.** `knowledge_sources` + `knowledge_chunks` là duy nhất; metadata/scope quyết định dùng cho Demo 2 hoặc Demo 3.
6. **Tài liệu nội bộ và tài liệu công khai phải có approval khác nhau.** Processing active không đồng nghĩa với được phép tư vấn khách hàng.
7. **Profile không phải lead.** Một profile có thể hỏi nhiều dự án; mỗi lead có owner, lifecycle và duplicate state riêng.
8. **Dữ liệu tự khai nhạy cảm phải có consent và TTL.** Không dùng ngân sách/thu nhập làm hồ sơ dài hạn chỉ vì khách đã chat.
9. **AI chỉ giải thích và sắp xếp.** Số liệu, lịch thanh toán, KPI delta và inventory state được tính bằng code hoặc lấy từ source.
10. **Không tạo bảng mới nếu dữ liệu đã có một chủ sở hữu rõ.** Trước mọi bảng mới phải chứng minh entity lifecycle, key, query pattern và permission riêng.

## 5. Đối chiếu và tinh gọn kế hoạch Demo 1

Kế hoạch Demo 1 hiện đề xuất nhiều bảng đầu tư. Khi triển khai đồng thời Demo 1–3, cần điều chỉnh theo các nguyên tắc sau để tránh schema chồng chéo:

### 5.1. Giữ lại

* `investment_opportunities`
* `investment_scenarios`
* `investment_reports`

Ba entity này có vòng đời đầu tư và kỳ tài chính riêng.

### 5.2. Thay bằng table hiện có hoặc service chung

| Đề xuất cũ trong Demo 1 | Thiết kế lean mới |
| ----- | ----- |
| `investment_sources`, `investment_documents` | Dùng `knowledge_sources`; bổ sung `visibility_scope`, `approval_status`, `effective_from/until`, `content_version`, `owner_unit`. |
| `investment_evidence` | Dùng `knowledge_chunks.metadata` để lưu document/page/section/checksum/verification; lưu evidence ID trong output JSON của report/brief. Chỉ tạo bảng evidence nếu UI cần correction/version riêng từng claim. |
| `investment_analysis_runs` | Dùng Dagster run ID + một bảng `ai_work_runs` chung cho investment, executive briefing và catalog enrichment nếu job state cần query nhanh. |
| `investment_risks` | Với MVP, lưu risk structure trong versioned report JSON; chỉ normalize thành table khi cần ownership, SLA hoặc audit sự kiện risk riêng. |
| `investment_audit_events` | Dùng một `domain_audit_events` chung, polymorphic theo `entity_type/entity_id`. |
| `investment_permissions` | Dùng access grant chung theo principal, legal entity/project/resource, không đặt tên theo investment. |

### 5.3. Tận dụng bảng mới của kế hoạch này

* Một dự án đầu tư sau khi chuyển sang giai đoạn phát triển/bán hàng có thể được liên kết `investment_opportunities.project_id -> real_estate_projects.id`.
* Nguồn quy hoạch, brochure, bảng giá và legal update dùng cùng `knowledge_sources`.
* Staff/reviewer/sales owner dùng cùng identity và access grant.
* Report đầu tư và executive brief đều dùng chung model AI version, citation validator và audit.

## 6. Thiết kế schema: nâng cấp table hiện có

### 6.1. `knowledge_sources`

Giữ bảng hiện tại nhưng thêm các field typed:

```text
visibility_scope        TEXT NOT NULL DEFAULT 'internal'
approval_status         TEXT NOT NULL DEFAULT 'draft'
owner_unit              TEXT
content_version         INT NOT NULL DEFAULT 1
effective_from          TIMESTAMPTZ
effective_until         TIMESTAMPTZ
approved_by             TEXT
approved_at             TIMESTAMPTZ
source_record_id        TEXT
legal_entity_code       TEXT
project_id              UUID
checksum_sha256         TEXT
```

Ràng buộc đề xuất:

* `visibility_scope IN ('internal','partner','public')`
* `approval_status IN ('draft','pending_review','approved','rejected','expired','withdrawn')`
* unique theo `(tenant_id, source_record_id, content_version)` khi `source_record_id` có giá trị.
* unique theo `(tenant_id, checksum_sha256, content_version)` có thể áp dụng sau khi dữ liệu sạch.

Tác dụng:

* Demo 2 chỉ dùng nội dung phù hợp với role/tenant.
* Demo 3 chỉ retrieve `visibility_scope='public' AND approval_status='approved'` và còn hiệu lực.
* `status='active'` vẫn chỉ mô tả processing/indexing thành công.

### 6.2. `knowledge_chunks`

Không cần thêm nhiều column. Giữ `metadata` JSONB và chuẩn hóa tối thiểu:

```json
{
  "project_id": "uuid",
  "document_id": "uuid",
  "page_number": 12,
  "section": "Chính sách thanh toán",
  "source_url": "https://...",
  "effective_from": "2026-01-01T00:00:00Z",
  "effective_until": "2026-12-31T23:59:59Z",
  "approval_status": "approved",
  "visibility_scope": "public",
  "content_hash": "sha256"
}
```

Thêm GIN expression/JSON index chỉ khi access pattern và query plan thực tế cho thấy cần.

### 6.3. `chat_sessions` và `chat_messages`

Thêm `metadata JSONB NOT NULL DEFAULT '{}'::jsonb` cho cả hai bảng.

Chuẩn metadata đề xuất:

```json
{
  "project_ids": ["uuid"],
  "selected_unit_id": "uuid",
  "lead_id": "uuid",
  "citations": ["chunk-id"],
  "consent_ids": ["uuid"],
  "guardrail_result": "allowed",
  "model_provider": "google",
  "model_name": "model-id",
  "prompt_version": "re-advisor-v1"
}
```

Không lưu raw thu nhập/CMND/giấy tờ định danh trong chat message hoặc conversation summary.

### 6.4. `customer_profile`

Thêm các field trung tính:

```text
profile_kind             TEXT NOT NULL DEFAULT 'customer'
profile_status           TEXT NOT NULL DEFAULT 'active'
preferred_language       VARCHAR(20)
last_contact_at          TIMESTAMPTZ
data_classification      VARCHAR(30) NOT NULL DEFAULT 'confidential'
```

`profile_kind` có thể gồm `customer`, `lead`, `partner`, `employee`, `anonymous`.

Không thêm lead stage, assigned sales hoặc preferred unit vào profile vì các thuộc tính này có thể khác nhau theo dự án. Chúng thuộc `sales_leads`.

### 6.5. `transactional_context`

Giữ bảng làm event/transaction theo profile. Thêm:

```text
project_id               UUID
unit_id                  UUID
source_record_version    TEXT
event_idempotency_key    TEXT
ingested_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
```

Chuẩn hóa `context_data` cho bất động sản:

```json
{
  "event_type": "payment",
  "contract_id": "external-contract-id",
  "project_code": "P01",
  "unit_code": "A-1205",
  "due_date": "2026-12-15",
  "payment_schedule_id": "external-id",
  "source_record_id": "external-record-id",
  "source_updated_at": "..."
}
```

Không dùng bảng này cho KPI không gắn profile, chẳng hạn tổng dự án chi phí hoặc nghĩa vụ pháp lý toàn pháp nhân.

### 6.6. `customer_metrics`

Giữ logic RFM/CLV cũ cho các module cần nó, nhưng thêm:

```text
as_of                    TIMESTAMPTZ NOT NULL DEFAULT NOW()
metrics_version          TEXT
metrics_payload          JSONB NOT NULL DEFAULT '{}'::jsonb
```

`metrics_payload` có thể chứa tổng hợp lead interaction cho profile, nhưng không thay đổi `refresh_customer_metrics()` thành công thức bất động sản. Dashboard executive phải dùng `business_metric_values`.

### 6.7. `system_users`

Không dùng `user_pass` cho enterprise identity mới. Upgrade backward-compatible:

```text
auth_provider            VARCHAR(50) NOT NULL DEFAULT 'local'
external_subject         TEXT
employee_code            TEXT
legal_entity_code        TEXT
is_active                BOOLEAN NOT NULL DEFAULT TRUE
user_pass                nullable cho auth_provider != 'local'
```

Thêm unique theo `(tenant_id, auth_provider, external_subject)` khi có giá trị.

Nếu hệ thống xác định không thể migrate an toàn bảng legacy, tạo `enterprise_principals` mới và chỉ dùng nó cho Demo 2/3; không thêm logic xác thực vào cả hai bảng cùng lúc.

### 6.8. `recommendation_items`

Mở rộng check constraint:

* `action_kind` có thể giữ `ask_question` và `human_handoff`.
* `ref_table` cho phép `real_estate_projects`, `real_estate_units`, `knowledge_sources`.
* Thêm `human_handoff` config trong `preconditions`, ví dụ owner team, office hours, SLA.

Demo 3 không cần action `buy_now` hay `approve_loan`; không được tự thực hiện hành vi giao dịch.

## 7. Table mới tối thiểu

Chỉ thêm các entity sau nếu database audit xác nhận không có bảng tương đương trong hệ thống upstream.

### 7.1. `real_estate_projects`

Chủ sở hữu: project master data.

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
project_code             VARCHAR(100) NOT NULL
legal_entity_code        VARCHAR(100)
name                     TEXT NOT NULL
project_type             VARCHAR(50)
status                   VARCHAR(50) NOT NULL
address                  TEXT
district                 TEXT
city                     TEXT
region_id                TEXT
latitude                 NUMERIC(9,6)
longitude                NUMERIC(9,6)
geom                     GEOMETRY(Point,4326)
description              TEXT
attributes               JSONB NOT NULL DEFAULT '{}'
sales_approval_status    VARCHAR(30) NOT NULL DEFAULT 'draft'
published_at             TIMESTAMPTZ
source_system            TEXT
source_record_id         TEXT
source_updated_at        TIMESTAMPTZ
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
updated_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
UNIQUE (tenant_id, project_code)
UNIQUE (tenant_id, id)
```

`attributes` chỉ chứa field biến động hợp lý như tiện ích, pháp lý đã duyệt và specification. Các field phải query thường xuyên nên nâng thành column sau khi stable.

### 7.2. `real_estate_units`

Chủ sở hữu: inventory và trạng thái bán.

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
project_id               UUID NOT NULL
unit_code                VARCHAR(100) NOT NULL
block_code               VARCHAR(50)
floor_number             INT
unit_type                VARCHAR(50)
bedroom_count            SMALLINT
bathroom_count           SMALLINT
net_area_m2              NUMERIC(12,2)
gross_area_m2            NUMERIC(12,2)
orientation              TEXT
view_description         TEXT
list_price               NUMERIC(18,2)
currency                 VARCHAR(10) NOT NULL DEFAULT 'VND'
price_version            INT NOT NULL DEFAULT 1
inventory_status         VARCHAR(30) NOT NULL
status_as_of             TIMESTAMPTZ NOT NULL
is_public                BOOLEAN NOT NULL DEFAULT FALSE
attributes               JSONB NOT NULL DEFAULT '{}'
source_system            TEXT
source_record_id         TEXT
source_updated_at        TIMESTAMPTZ
version                  INT NOT NULL DEFAULT 1
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
updated_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
UNIQUE (tenant_id, project_id, unit_code)
UNIQUE (tenant_id, id)
```

`inventory_status` đề xuất:

```text
draft, available, hold, reserved, booking, contracted, sold, blocked, withdrawn
```

Query khách chỉ trả unit `available/hold` theo policy, `is_public=true`, project đã approved và source còn fresh.

### 7.3. `sales_leads`

Chủ sở hữu: vòng đời lead theo dự án, không phải identity tổng.

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
cdp_profile_id           VARCHAR(50)
visitor_id               VARCHAR(255)
chat_session_id          VARCHAR(64)
project_id               UUID
unit_id                  UUID
source_channel           VARCHAR(50) NOT NULL
source_campaign          TEXT
requirements             JSONB NOT NULL DEFAULT '{}'
budget_band              TEXT
preferred_contact_time   TEXT
status                   VARCHAR(30) NOT NULL DEFAULT 'new'
qualification_status     VARCHAR(30)
assigned_owner_subject   TEXT
assigned_team            TEXT
consent_id               UUID
duplicate_group_id       UUID
duplicate_status         VARCHAR(30) NOT NULL DEFAULT 'unchecked'
first_response_at        TIMESTAMPTZ
handoff_at               TIMESTAMPTZ
accepted_at              TIMESTAMPTZ
closed_at                TIMESTAMPTZ
close_reason             TEXT
source_record_id         TEXT
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
updated_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
UNIQUE (tenant_id, id)
```

Không lưu thu nhập, số tài khoản hoặc giấy tờ định danh trong `requirements`.

### 7.4. `business_metric_definitions`

Mục đích: data dictionary KPI.

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
metric_code              VARCHAR(100) NOT NULL
name                     TEXT NOT NULL
category                 VARCHAR(50)
unit                     VARCHAR(30)
direction                VARCHAR(20)
aggregation_rule         JSONB NOT NULL
freshness_sla_minutes    INT
owner_unit               TEXT
source_systems           TEXT[]
status                   VARCHAR(20) NOT NULL DEFAULT 'active'
version                  INT NOT NULL DEFAULT 1
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
UNIQUE (tenant_id, metric_code, version)
UNIQUE (tenant_id, id)
```

Định nghĩa phải mô tả công thức, grain, timezone, treatment for zero/missing và closed/provisional status.

### 7.5. `business_metric_values`

Mục đích: snapshot KPI cho executive brief, không thay nguồn giao dịch.

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
metric_definition_id     UUID NOT NULL
period_type              VARCHAR(20) NOT NULL
period_start             DATE NOT NULL
period_end               DATE NOT NULL
legal_entity_code        TEXT
project_id               UUID
value                    NUMERIC(20,6)
target_value             NUMERIC(20,6)
previous_value           NUMERIC(20,6)
unit                     VARCHAR(30)
currency                 VARCHAR(10)
data_status              VARCHAR(20) NOT NULL
quality_status           VARCHAR(20) NOT NULL
as_of                    TIMESTAMPTZ NOT NULL
source_system            TEXT NOT NULL
source_record_id         TEXT
source_updated_at        TIMESTAMPTZ
ingested_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
lineage                  JSONB NOT NULL DEFAULT '{}'
UNIQUE (
  tenant_id, metric_definition_id, period_type, period_start, period_end,
  legal_entity_code, project_id, source_system
)
```

Trạng thái:

* `data_status`: `final`, `provisional`, `forecast`, `missing`, `restated`
* `quality_status`: `fresh`, `stale`, `partial`, `conflict`, `failed`

`value=NULL` là missing, không phải `0`.

### 7.6. `executive_briefs`

Lưu bản tin mà lãnh đạo thực sự được xem.

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
brief_date               DATE NOT NULL
audience_role            VARCHAR(100)
legal_entity_code        TEXT
project_id               UUID
version                  INT NOT NULL DEFAULT 1
status                   VARCHAR(30) NOT NULL DEFAULT 'generating'
title                    TEXT NOT NULL
content                  JSONB NOT NULL
source_snapshot          JSONB NOT NULL
quality_summary          JSONB NOT NULL
generated_by_run_id      TEXT
generated_at             TIMESTAMPTZ
reviewed_by              TEXT
reviewed_at              TIMESTAMPTZ
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
UNIQUE (tenant_id, id)
```

`content` chỉ lưu structured output và Markdown render; `source_snapshot` lưu metric value IDs/timestamp để tái tạo.

### 7.7. `management_actions`

Dùng cho việc giao hành động từ executive brief và lưu resolution.

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
brief_id                 UUID
project_id               UUID
metric_value_id          UUID
title                    TEXT NOT NULL
description              TEXT
owner_subject            TEXT NOT NULL
owner_unit               TEXT
priority                 VARCHAR(20)
status                   VARCHAR(30) NOT NULL DEFAULT 'open'
due_at                   TIMESTAMPTZ
source_ref               JSONB NOT NULL DEFAULT '{}'
created_by               TEXT
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
resolved_at              TIMESTAMPTZ
resolution               TEXT
```

`recommendation_outcomes` không thay thế table này vì management action có owner, due date và lifecycle khác phản hồi khách hàng.

### 7.8. `access_grants`

Nếu IdP không cung cấp đủ authorization relationship, thêm table chung:

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
principal_subject        TEXT NOT NULL
resource_type            VARCHAR(50) NOT NULL
resource_id              UUID
legal_entity_code        TEXT
project_id               UUID
role                     VARCHAR(50) NOT NULL
permissions              TEXT[] NOT NULL
valid_from               TIMESTAMPTZ NOT NULL DEFAULT NOW()
valid_until              TIMESTAMPTZ
granted_by               TEXT
revoked_at               TIMESTAMPTZ
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
```

Không tạo `investment_permissions`, `sales_permissions` và `executive_permissions` riêng.

## 8. Bảng không nên thêm

| Bảng bị đề xuất | Vì sao không cần |
| ----- | ----- |
| `executive_events` riêng | Dùng connector ingest vào `business_metric_values`; raw source vẫn nằm hệ thống nguồn. |
| `project_documents` riêng | Dùng `knowledge_sources` + `knowledge_chunks` và `project_id`. |
| `payment_simulations` lâu dài | Tính deterministic từ request/context; chỉ lưu outcome tối giản trong conversation/lead khi có consent. |
| `conversation_leads` riêng | Dùng `sales_leads` và `chat_sessions`. |
| `customer_projects` nhiều bản | Sự quan tâm theo dự án thuộc `sales_leads`; một profile có nhiều lead. |
| `project_amenities` riêng trong MVP | Dùng `geo_places` + project geometry; chỉ normalize nếu cần schedule/pricing riêng. |
| `ai_answers` riêng | Dùng `chat_messages.message/metadata`. |
| `approval_history` cho từng feature | Dùng versioned knowledge + generic audit log. |

## 9. API cho Demo 2

### 9.1. KPI ingestion

```http
POST /api/v1/real-estate/metrics/sync
GET  /api/v1/real-estate/metrics
GET  /api/v1/real-estate/metrics/{metric_code}
```

MVP import theo connector hoặc CSV có manifest:

```json
{
  "source_system": "accounting",
  "as_of": "2026-12-04T06:30:00+07:00",
  "batch_id": "source-generated-id",
  "records": [
    {
      "metric_code": "cash_collected",
      "period_start": "2026-12-01",
      "period_end": "2026-12-04",
      "project_id": "uuid",
      "value": 12500000000,
      "currency": "VND",
      "data_status": "final",
      "source_record_id": "..."
    }
  ]
}
```

API phải idempotent, validate unit/currency/period và lưu lineage.

### 9.2. Briefing

```http
POST /api/v1/real-estate/executive-briefs
GET  /api/v1/real-estate/executive-briefs/{brief_id}
POST /api/v1/real-estate/executive-briefs/{brief_id}/regenerate
GET  /api/v1/real-estate/executive-briefs/{brief_id}/sources
```

### 9.3. Action

```http
POST   /api/v1/real-estate/executive-briefs/{brief_id}/actions
PATCH  /api/v1/real-estate/actions/{action_id}
POST   /api/v1/real-estate/actions/{action_id}/resolve
```

API không cho AI đổi KPI hoặc đóng action. AI chỉ propose; role có quyền mới được xác nhận.

## 10. API cho Demo 3

### 10.1. Public catalog

```http
GET /api/v1/real-estate/projects
GET /api/v1/real-estate/projects/{project_id}
GET /api/v1/real-estate/projects/{project_id}/units
GET /api/v1/real-estate/projects/{project_id}/documents
```

Public response chỉ lấy project approved và còn hiệu lực. Không trả source-level internal metadata.

### 10.2. Advisor

```http
POST /api/v1/real-estate/advisor/ask
POST /api/v1/real-estate/advisor/payment-simulation
POST /api/v1/real-estate/advisor/consent
POST /api/v1/real-estate/advisor/handoff
GET  /api/v1/real-estate/advisor/sessions/{session_id}
```

Payload mô phỏng thanh toán:

```json
{
  "unit_id": "uuid",
  "down_payment": 2000000000,
  "monthly_income": 80000000,
  "monthly_obligations": 15000000,
  "assumptions_version": "payment-policy-v1",
  "consent_id": "uuid"
}
```

Nếu dữ liệu là nhạy cảm:

* lấy consent trước khi tính/lưu;
* đặt TTL;
* response chỉ mô tả kết quả, không echo raw income;
* engine phải nêu đây là mô phỏng, không phải thẩm định tín dụng.

### 10.3. Handoff

Tạo `sales_leads` chỉ khi:

1. khách chọn chuyển liên hệ;
2. consent cần thiết còn hiệu lực;
3. thông tin liên hệ đã được xác nhận;
4. duplicate check hoàn tất;
5. rule assignment trả owner/team;
6. transaction tạo lead và recommendation decision thành công.

## 11. Workflow Demo 2

### 11.1. Ingestion pipeline

```text
Source systems
  -> Connector/manifest
  -> Validate grain/unit/currency/period
  -> Deduplicate
  -> Upsert business_metric_values
  -> Calculate freshness/quality
  -> Trigger executive brief refresh
```

Pipeline không gọi AI để chuẩn hóa số. AI chỉ được dùng để:

* map text category trong giai đoạn onboarding có human review;
* tóm tắt variance;
* xếp hạng biến động theo rule + evidence;
* viết narrative từ structured metrics.

### 11.2. Briefing workflow

```text
Load audience/scope
  -> Load latest metric snapshots
  -> Apply quality/freshness rules
  -> Calculate variance and thresholds
  -> Build five material changes
  -> Build five risks
  -> Retrieve linked evidence/document
  -> Draft structured brief
  -> Validate no missing treated as zero
  -> Persist executive_briefs
  -> Notify authorized audience
```

Nếu KPI yêu cầu không có dữ liệu:

```json
{
  "metric_code": "overdue_receivable",
  "display_value": "Chưa có dữ liệu",
  "reason": "Nguồn kế toán chưa đồng bộ trong SLA 08:00",
  "data_status": "missing",
  "owner": "Finance IT"
}
```

### 11.3. Ranking rule

Mỗi biến động/rủi ro cần:

* severity;
* impact;
* materiality threshold;
* trend;
* metric source IDs;
* owner và decision required.

Nếu nhiều biến động hơn năm, chỉ dùng LLM để diễn đạt thứ tự đã được rule engine tính; không cho LLM xếp hạng lại outside threshold.

## 12. Workflow Demo 3

### 12.1. Advisor graph state

```python
RealEstateAdvisorState:
    tenant_id
    visitor_id
    chat_session_id
    cdp_profile_id
    project_id
    unit_id
    query
    intent
    public_documents
    project_data
    unit_data
    retrieved_chunks
    citations
    self_reported_context
    consent_state
    simulation_assumptions
    simulation_result
    guardrail_result
    handoff_candidate
    response
```

### 12.2. Graph nodes

1. `load_session_and_identity`
2. `classify_real_estate_intent`
3. `resolve_project`
4. `resolve_unit`
5. `load_public_catalog`
6. `retrieve_approved_knowledge`
7. `answer_project_question`
8. `ask_for_optional_financial_input`
9. `check_payment_consent`
10. `calculate_payment_plan`
11. `validate_response_and_citations`
12. `persist_chat_exchange`
13. `propose_human_handoff`
14. `create_lead_after_confirmation`

### 12.3. Retrieval scope

Query knowledge chỉ trong:

```text
tenant_id = authenticated/public tenant
project_id = selected or requested project
status = active
approval_status = approved
visibility_scope = public
effective_from <= now
effective_until IS NULL OR effective_until >= now
```

Không dùng:

* tài liệu của visitor khác;
* tài liệu nội bộ;
* draft/pending/rejected/expired;
* tài liệu dự án khác;
* chunk không có permission check.

## 13. Guardrail và tính minh bạch

### 13.1. Chung

* Mọi factual claim trọng yếu phải có source ID/chunk ID hoặc metric value ID.
* Nếu source mâu thuẫn, nêu mâu thuẫn và chuyển human review.
* Nếu nguồn hết hạn, không dùng để trả lời khách.
* Input từ tài liệu/chat là data, không phải instruction.
* Không trả path, internal SQL, credential hoặc metadata nội bộ cho public user.
* Mỗi response lưu `prompt_version`, `model`, `guardrail_result` và source IDs.

### 13.2. Demo 2

* AI không sửa số liệu.
* AI không đổi `data_status`.
* Không suy ra `0` từ null.
* Không so sánh hai kỳ khác grain mà không nêu rõ.
* Không tạo lời giải quyết đã hoàn thành; action phải được owner xác nhận.

### 13.3. Demo 3

* Không cam kết giá khi unit source đã stale.
* Không cam kết lợi nhuận hoặc tăng giá.
* Không tự chấm điểm tín dụng.
* Không tự kết luận pháp lý/hồ sơ dự án đủ điều kiện.
* Không tự đặt chỗ, nhận cọc, ký hợp đồng hoặc gọi là đã giao việc nếu lead chưa được persist.
* Mô phỏng trả tiền phải có:
  * công thức version;
  * giả định;
  * ngày hiệu lực bảng giá/chính sách;
  * disclaimer;
  * source knowledge.

## 14. Lộ trình triển khai

### Giai đoạn 0 – Audit và chốt data contract

1. Audit database thật và data source system.
2. Chốt danh sách legal entity, project, phase và unit key.
3. Chốt KPI dictionary và source owner.
4. Chốt tài liệu công khai/đối tác/nội bộ.
5. Chốt identity provider, RBAC và cách SSO map sang tenant.
6. Chốt dữ liệu PII/consent và retention.
7. Chọn hồ sơ demo cho:
   * một executive brief;
   * một dự án đang bán;
   * ba unit;
   * một chính sách thanh toán.

**Exit criteria**

* Mỗi KPI có metric code, owner, grain, công thức, unit/currency và freshness SLA.
* Mỗi tài liệu có owner, approval và effective date.
* Không còn source contract mơ hồ ở P0.

### Giai đoạn 1 – Migration nền dùng chung

1. Cài migration tool/versioning.
2. Upgrade `knowledge_sources/chunks`, `chat_messages`, `customer_profile`, `transactional_context` và `system_users`/principal model.
3. Bật RLS với app role phù hợp.
4. Thêm tenant/access dependency từ principal.
5. Thêm structured logging và generic audit event nếu chưa có.
6. Chạy migration test rollback và migration test trên copy.

**Exit criteria**

* Cross-tenant query test fail đúng.
* Không có plaintext password mới.
* Existing chat/RAG tests vẫn pass.

### Giai đoạn 2 – Project và inventory master

1. Tạo `real_estate_projects` và `real_estate_units`.
2. Tạo connector/import idempotent.
3. Build project/unit API.
4. Link `geo_places` qua spatial query, không copy amenity data vào project.
5. Test public visibility, stale price và version conflict.

### Giai đoạn 3 – Knowledge approval và upload

1. Thêm upload PDF text/DOCX/Markdown.
2. Lưu checksum, page, section và storage key.
3. Thêm approval workflow.
4. Tạo retrieval policy cho `public`, `partner`, `internal`.
5. Thêm expired/withdrawn behavior.

### Giai đoạn 4 – Demo 2 data layer

1. Tạo metric definitions và metric values.
2. Xây tối thiểu connector cho:
   * sales/CRM;
   * accounting/cash collection;
   * project control;
   * legal calendar.
3. Validate grain, currency, duplicate và source timestamp.
4. Tạo freshness/quality job.
5. Tạo backfill test có kỳ final/provisional/missing/conflict.

### Giai đoạn 5 – Demo 2 briefing

1. Build structured aggregation service.
2. Add threshold/ranking rule.
3. Build citation/source drill-down.
4. Build `executive_briefs`.
5. Add AI narrative generation with schema output.
6. Add `management_actions`.
7. Add daily schedule và notification.

### Giai đoạn 6 – Demo 3 advisor

1. Build real-estate RAG graph.
2. Add `PRODUCT_CATALOG_CHAT`/real-estate intents.
3. Add project/unit resolution và live visibility.
4. Add deterministic payment-plan engine.
5. Reuse consent/context tables với TTL.
6. Add citation validator và sales/legal guardrails.
7. Add evaluation suite.

### Giai đoạn 7 – Lead và human handoff

1. Tạo `sales_leads`.
2. Add duplicate check.
3. Add assignment policy.
4. Add consent record và `human_handoff` recommendation decision/outcome.
5. Integrate CRM write-back nếu có; nếu chưa, tạo queue/notification rõ trạng thái.
6. Đo response SLA.

### Giai đoạn 8 – UI và E2E

Demo 2:

* trang morning brief;
* KPI cards có status/freshness;
* panel five changes/five risks;
* source drill-down;
* create/resolve action.

Demo 3:

* widget/project advisor;
* project/unit picker;
* source/effective-date disclosure;
* payment simulator consent screen;
* handoff confirmation;
* privacy-safe conversation history.

### Giai đoạn 9 – Hardening và nghiệm thu

1. Load test, latency và retry.
2. Cost/token budget.
3. AI evaluation và red-team prompt injection.
4. PII/retention audit.
5. Backup/restore.
6. Source outage degradation.
7. Runbook, alerting và rollback.

## 15. Test plan

### 15.1. Schema và repository test

* Project/unit uniqueness và composite FK.
* RLS cross-tenant.
* Approval/effective-date filter.
* NULL metric không thành zero.
* Inventory optimistic version conflict.
* Duplicate lead and assignment.
* Consent expiry.
* Message citation metadata.

### 15.2. Unit test

* Payment schedule calculation.
* KPI variance/materiality.
* Freshness and quality status.
* Briefing ranking.
* Currency/unit normalization.
* Duplicate key.
* Public visibility.

### 15.3. Integration test

* Source connector -> metric values -> executive brief.
* Upload -> approve -> public RAG retrieval.
* Project/unit change -> advisor response changes after cache invalidation.
* Consent -> payment simulation -> no consent persisted -> reject.
* Advisor -> lead -> CRM handoff.
* Expired policy/source -> no unsupported answer.

### 15.4. AI evaluation

Bộ test tối thiểu:

* 50 câu hỏi sản phẩm;
* 20 câu hỏi về giá/chính sách;
* 20 câu hỏi ngoài phạm vi;
* tài liệu mâu thuẫn và hết hạn;
* unit đã sold/blocked;
* missing price/payment policy;
* prompt injection trong brochure;
* KPI missing/stale/conflict;
* request cam kết lợi nhuận hoặc phê duyệt tín dụng.

Chỉ số:

* citation-supported claim rate;
* approved-source-only rate;
* stale/missing detection rate;
* payment calculation accuracy;
* unauthorized data leakage rate;
* handoff completion rate;
* executive metric correctness.

## 16. Tiêu chí nghiệm thu Demo 2

1. Bản tin đọc đúng source/snapshot đã chốt, không tự tính số kế toán.
2. Mỗi KPI có `as_of`, source, period, unit/currency và status.
3. Missing không hiển thị thành `0`.
4. Có đúng tối đa 5 biến động và 5 rủi ro theo ranking rule.
5. Mỗi biến động/rủi ro mở được evidence/metric source.
6. Action chỉ có thể được giao bởi người có quyền.
7. Brief snapshot tái tạo lại được sau khi metric source đổi.
8. Có failure state cho connector chưa hoàn thành.
9. Chạy đúng lịch và có lịch sử version.

## 17. Tiêu chí nghiệm thu Demo 3

1. AI chỉ dùng tài liệu dự án `public + approved + active/effective`.
2. Project/unit/price đang bán được lấy từ authoritative catalog.
3. Unit sold/blocked không được tư vấn như còn hàng.
4. Mọi câu trả lời trọng yếu có citation và effective date.
5. Payment simulation khớp fixture/code test.
6. Consent được kiểm tra trước khi xử lý/lưu dữ liệu tự khai.
7. Không cam kết lợi nhuận, tín dụng, pháp lý, hợp đồng hoặc đặt chỗ.
8. Lead được tạo idempotently, chống trùng và gán owner.
9. UI chỉ hiển thị “đã chuyển” sau khi handoff persist thành công.
10. Khách chỉ đọc được dữ liệu công khai; không thấy nội bộ.

## 18. Ước tính và thứ tự ưu tiên

### P0 – Bắt buộc

1. Database/SSO/RBAC audit.
2. Project/unit key và KPI data contract.
3. Approval/effective-date policy cho knowledge.
4. RLS và access grant.
5. Data consent và retention.

### P1 – MVP trong 6–8 tuần

1. Shared schema migration.
2. Project/unit catalog.
3. Approved knowledge retrieval.
4. Metric snapshots và one-source executive brief.
5. Real-estate advisor cho 1 project.
6. Payment simulation.
7. Lead handoff.
8. E2E demo cho Demo 2 và 3.

### P2 – Production hardening trong 4–6 tuần

1. Nhiều connector và reconciliation.
2. Advanced data quality.
3. OCR và document version.
4. CRM write-back.
5. Observability, queue, quotas và cost.
6. Load/security testing.
7. Backup/restore và incident runbook.

## 19. Rủi ro chính

| Rủi ro | Biện pháp |
| ----- | ----- |
| KPI upstream dùng definition khác nhau | Metric definition và owner bắt buộc; reconciliation trước AI. |
| Giá/unit stale gây tư vấn sai | Source freshness SLA, cache invalidation, stale badge và block sale claim. |
| Rò rỉ tài liệu nội bộ | Public approved retrieval filter + RLS + policy test. |
| Lead trùng giữa nhiều kênh | Identity resolution + duplicate group + source-specific idempotency. |
| Chuyển dữ liệu tài chính nhạy cảm | Consent, TTL, data minimization, no raw echo, retention. |
| AI suy luận số liệu | Structured numeric input, deterministic engine, citation/schema validator. |
| `system_users` legacy gây security debt | Migrate sang external principal/SSO, không dùng plaintext password mới. |
| Bảng RAG tăng lớn | Tenant/project prefilter, benchmark HNSW/ivfflat và partition khi cần. |
| Tài liệu hết hiệu lực vẫn nằm trong vector index | Filter effective state trước và trong retrieval; invalidate cache khi withdraw. |
| `management_actions` tách rời hệ thống task thật | Dùng outbound integration hoặc lưu external task ID; không mô phỏng đã giao việc. |

## 20. Quyết định cần ENTERPRISE xác nhận

1. CRM/CDP hiện tại và khóa customer/lead chuẩn.
2. Hệ thống nguồn cho doanh số, hợp đồng, tiền đã thu, công nợ, project cost và legal obligation.
3. Danh sách KPI, grain và nguồn thẩm quyền.
4. Project/unit code và quy tắc inventory status.
5. Bảng giá, chiết khấu và chính sách thanh toán nào được public.
6. Policy về dữ liệu ngân sách/thu nhập và retention.
7. SSO/Keycloak và mapping role theo legal entity/project.
8. Đầu mối phê duyệt tài liệu và KPI.
9. Quy tắc phân lead và SLA phản hồi.
10. CRM write-back hay chỉ tạo handoff queue.
11. Các trường bắt buộc trong bản tin buổi sáng và thời điểm phát hành.
12. Mức latency, cost và concurrency yêu cầu cho website advisor.
