# Kế hoạch phát triển Demo 1 – Trợ lý phân tích cơ hội quỹ đất

## 1. Mục tiêu

Xây dựng luồng demo giúp người dùng:

1. Nhập địa chỉ/lô đất, diện tích, giá chào và tài liệu hiện có.
2. Chuẩn hóa thông tin, xác định nguồn và đánh dấu mức độ xác minh.
3. Rà soát quy hoạch, hạ tầng, môi trường và hồ sơ pháp lý đã cung cấp.
4. So sánh với các cơ hội tương tự và mô phỏng kịch bản tài chính.
5. Tạo bản nháp tờ trình đầu tư gồm rủi ro, điểm cần xác minh và phương án giá.
6. Giao người có thẩm quyền kiểm tra, chỉnh sửa và phê duyệt trước khi sử dụng kết quả.

Demo không được:

* Tự kết luận pháp lý hoặc quyền sở hữu.
* Tự phê duyệt đầu tư, giá mua hoặc hợp đồng.
* Thay dữ liệu thiếu bằng thông tin do AI suy đoán.
* Trả kết quả chưa gắn nguồn cho các nhận định trọng yếu.

## 2. Kết quả kiểm tra code hiện tại

### 2.1. Các năng lực có thể tái sử dụng

| Năng lực | Hiện trạng đã xác minh | Cách sử dụng cho Demo 1 |
| ----- | ----- | ----- |
| FastAPI và đăng ký router | Ứng dụng được khởi tạo tập trung trong [`main_app.py`](../../main_app.py) | Tạo router `investment` riêng, không dồn nghiệp vụ vào router chatbot hiện tại. |
| Điều phối AI bằng LangGraph | [`rag_agent.py`](../../leoai/rag_agent.py) đã có workflow có trạng thái và các node xử lý độc lập | Xây một graph riêng cho phân tích đầu tư; tái sử dụng mẫu tổ chức state/node, không nối trực tiếp vào graph chat gần địa điểm. |
| RAG theo tenant | `knowledge_sources` và `knowledge_chunks` lưu nội dung, embedding 768 chiều, nguồn và tenant | Lưu tài liệu đã trích xuất và câu/đoạn có thể truy xuất được cho từng cơ hội. |
| Truy xuất tài liệu có nguồn | [`rag_knowledge_manager.py`](../../leoai/rag_knowledge_manager.py) trả `Source`, `URI` và excerpt | Tiếp tục trả citation; bổ sung `document_id`, `page`, section và `evidence_id`. |
| PostgreSQL, pgvector và PostGIS | Schema đã cài extension `vector`, `postgis` và `pg_trgm` trong [`leo360_schema.sql`](../../sql_scripts/leo360_schema.sql) | Tìm kiếm ngữ nghĩa, tìm kiếm địa điểm gần đó và đối chiếu dữ liệu không gian. |
| Tìm kiếm và làm giàu địa điểm | Dagster pipeline trong [`geo_places_pipeline.py`](../../dags_pipelines/geo_places_pipeline.py) đã hỗ trợ Brave Search, web fetch và PostgreSQL | Tách adapter tìm kiếm cho đầu tư; tái sử dụng hạ tầng tìm nguồn và background job, không tái sử dụng model `geo_places` vốn đang thiên về địa điểm tham quan. |
| AI đa nhà cung cấp | [`ai_core.py`](../../leoai/ai_core.py) hỗ trợ Google, OpenAI và OpenRouter | Cho phép phân tích có model cấu hình được; tách structured output khỏi model provider. |
| Redis và lịch sử chat | Session/chat hiện có Redis, `chat_sessions`, `chat_messages` và context | Lưu session UI ngắn hạn và trạng thái tương tác; bản phân tích chính phải nằm trong PostgreSQL. |
| Kiểm thử hiện có | Có test cho document chat, knowledge ingestion, nearby places, PostgreSQL và Dagster | Mở rộng theo cùng pattern: unit test, API test, repository contract test và PostgreSQL rollback test. |

### 2.2. Các khoảng trống phải xây mới

| Khoảng trống | Ảnh hưởng đến Demo 1 |
| ----- | ----- |
| Chưa có model `investment_opportunity`, lô đất, thửa đất, kịch bản tài chính hoặc tờ trình | Chưa thể lưu vòng đời nghiệp vụ và so sánh nhiều cơ hội. |
| Chưa có upload tài liệu trong API chính | Demo hiện chỉ ingest URL công khai qua `/_leoai/update-knowledge`; PDF được từ chối. |
| `knowledge_sources.user_id` đang mô hình hóa tài liệu theo visitor | Chưa đáp ứng tài liệu dùng chung trong một nhóm/đơn vị đầu tư. |
| `tenant_id` trong luồng chat hiện mặc định là `default` | Chưa có luồng enterprise tenant được xác định từ người đăng nhập. |
| Các policy phân quyền và RLS chỉ là hướng dẫn được comment | Chưa bảo đảm tenant isolation ở tầng database khi triển khai thật. |
| `system_users` là bảng người dùng legacy và lưu `user_pass` | Không nên dùng làm mô hình RBAC/Azure/Keycloak mới mà không có lớp xác thực rõ ràng. |
| `geo_places` được thiết kế cho catalogue địa điểm, không phải tài sản/quỹ đất | Không nên nhét hồ sơ đầu tư hoặc dữ liệu thửa đất vào bảng này. |
| Chưa có provenance có cấu trúc | Hiện chỉ có tên nguồn, URI và text; chưa có số trang, loại bằng chứng, thời điểm hiệu lực và trạng thái xác minh. |
| Chưa có human review, versioning hoặc audit trail cho tờ trình | Không thể chứng minh quyết định nào được AI đề xuất và ai đã duyệt. |
| Chưa có giao diện riêng cho bản phân tích | Widget chat hiện tại không đủ để nhập tài liệu, xem evidence, chỉnh giả định và duyệt báo cáo. |

### 2.3. Trạng thái kiểm tra database

* Đã kiểm tra schema mã nguồn [`leo360_schema.sql`](../../sql_scripts/leo360_schema.sql): hiện có RAG, chat, touchpoint, `geo_places`, user/persona và recommendation; chưa có bảng nghiệp vụ đầu tư.
* Đã xác nhận RLS helper tồn tại nhưng chưa được bật ở cuối schema.
* Database trực tiếp chưa thể kiểm tra vì phiên VS Code hiện không có database connection được cấu hình (`Connection not found`).
* Vì vậy, các phát hiện trên phản ánh đúng trạng thái schema trong repository, nhưng cần chạy một vòng audit trên database triển khai trước khi migration. Vòng audit phải kiểm tra:
  * schema version và các bảng hiện có;
  * user/role mà ứng dụng dùng để kết nối;
  * extension `vector`, `postgis`, `pg_trgm`;
  * row-level security và policy thực tế;
  * dung lượng bảng knowledge/vector;
  * backup và migration rollback;
  * dữ liệu tenant bất thường hoặc trùng lặp.

## 3. Kiến trúc đề xuất

### 3.1. Phân tách theo trách nhiệm

Tạo module mới:

```text
leoai/investment/
  models.py
  schemas.py
  repository.py
  service.py
  workflow.py
  prompts.py
  evidence.py
  financials.py
  comparables.py
  review.py
leobot_router/
  leobot_investment_router.py
dags_pipelines/
  investment_analysis_pipeline.py
resources/templates/
  investment-demo.html
```

Không đưa các phép tính tài chính vào prompt. Phép tính phải nằm trong code Python có unit test; AI chỉ giải thích, đối chiếu và tóm tắt dữ liệu đã chuẩn hóa.

### 3.2. Luồng xử lý

```text
Tạo opportunity
  -> Upload/nhập tài liệu và nguồn
  -> Parse và chuẩn hóa
  -> Lưu evidence có nguồn
  -> Thu thập quy hoạch/hạ tầng/môi trường
  -> Tìm cơ hội so sánh
  -> Tính kịch bản tài chính bằng code
  -> Kiểm tra citation, dữ liệu thiếu và guardrail
  -> Tạo bản tờ trình nháp
  -> Người dùng duyệt/chỉnh sửa
  -> Phát hành phiên bản đã duyệt
```

Các bước dài như tải nguồn, OCR, embedding và sinh báo cáo chạy qua Dagster. API chỉ tạo job và trả job ID; giao diện theo dõi bằng polling hoặc SSE.

### 3.3. LangGraph state

```python
InvestmentAnalysisState:
    tenant_id
    opportunity_id
    requested_by
    input_snapshot
    documents
    evidence
    verified_facts
    unverified_claims
    missing_information
    planning_findings
    infrastructure_findings
    environmental_findings
    legal_findings
    comparable_opportunities
    financial_assumptions
    financial_scenarios
    risks
    report_sections
    report_citations
    validation_errors
    status
```

Các node tối thiểu:

1. `load_opportunity`
2. `validate_input`
3. `extract_documents`
4. `normalize_land_inputs`
5. `retrieve_evidence`
6. `research_public_context`
7. `analyze_planning`
8. `analyze_infrastructure`
9. `analyze_environment`
10. `build_legal_checklist`
11. `find_comparables`
12. `calculate_scenarios`
13. `score_risks`
14. `draft_report`
15. `validate_citations_and_guardrails`
16. `persist_draft`

Nếu evidence bắt buộc bị thiếu, graph chuyển sang `needs_input`; không được tiếp tục viết như thể dữ liệu đã được xác minh.

## 4. Thiết kế database

### 4.1. Bảng mới

Tất cả bảng phải có `tenant_id`, audit timestamp và khóa tenant khi phù hợp.

| Bảng | Mục đích | Thuộc tính chính |
| ----- | ----- | ----- |
| `investment_opportunities` | Hồ sơ gốc của lô đất/cơ hội | ID, tenant, legal entity, tên, địa chỉ, diện tích, giá chào, đơn vị tiền, trạng thái, owner, tọa độ/geometry |
| `investment_sources` | Registry nguồn dùng cho phân tích | URL/URI, loại nguồn, tên đơn vị phát hành, ngày phát hành, ngày hiệu lực, ngày truy xuất, checksum, trust level |
| `investment_evidence` | Từng bằng chứng rút ra từ tài liệu/nguồn | Source ID, nội dung nguyên văn, page/section, loại bằng chứng, đối tượng liên quan, verification status, confidence, reviewer |
| `investment_documents` | Gắn tài liệu upload/URL với cơ hội | Source/document ID, loại tài liệu, storage key, checksum, trạng thái parse/OCR, metadata |
| `investment_comparables` | Danh sách giao dịch/tin/cơ hội so sánh | Tọa độ, diện tích, giá, thời điểm, nguồn, khoảng cách, điểm tương đồng, trạng thái xác minh |
| `investment_scenarios` | Giả định và kết quả tài chính | Giá mua, chi phí bổ sung, giá bán, thời gian, rủi ro, công thức/version, kết quả base/upside/downside |
| `investment_risks` | Rủi ro có cấu trúc | Loại, mô tả, mức độ, xác suất, bằng chứng, biện pháp, owner, trạng thái xử lý |
| `investment_analysis_runs` | Vòng chạy và trạng thái agent | Graph/job ID, input snapshot hash, trạng thái, thời gian, model/provider, lỗi, correlation ID |
| `investment_reports` | Bản nháp và phiên bản phát hành | Opportunity ID, version, nội dung Markdown/JSON, trạng thái draft/review/approved, người duyệt, thời điểm duyệt |
| `investment_audit_events` | Lịch sử sự kiện nghiệp vụ | Actor, hành động, entity, before/after hash, request/job ID, timestamp |
| `investment_permissions` | Quyền trong tenant/pháp nhân/dự án | Principal, role, scope, permission, thời hạn hiệu lực |

### 4.2. Tái sử dụng RAG

* Dùng `knowledge_sources` và `knowledge_chunks` cho nội dung đã parse và embedding.
* Không coi một `knowledge_source` là tài liệu duy nhất của một visitor. Các tài liệu đầu tư được gắn qua `investment_documents`.
* Thêm metadata tối thiểu vào knowledge chunk:
  * `opportunity_id`
  * `document_id`
  * `evidence_id` nếu đã có
  * `page_number`
  * `section`
  * `source_url`
  * `effective_date`
  * `verification_status`
* `knowledge_sources.user_id` ở schema hiện tại cần được xem là backward-compatible actor/owner. Repo đầu tư không được truy vấn tài liệu theo `user_id` đơn độc; phải kiểm tra `investment_permissions`.

### 4.3. Constraint và index

* Geometry: PostGIS `geometry(Polygon, 4326)` hoặc `Point` tùy input; lô đất ban đầu dùng Point plus boundary nếu nhận được polygon.
* Unique:
  * `(tenant_id, external_reference)` cho opportunity nếu nguồn cung cấp ID;
  * `(tenant_id, checksum)` cho document version;
  * `(tenant_id, opportunity_id, run_id)` cho analysis run.
* Index:
  * GIST cho geometry;
  * GIN cho JSONB metadata và evidence tags;
  * B-tree cho tenant/status/owner/updated_at;
  * vector index chỉ tạo sau khi benchmark kích thước dữ liệu.
* RLS:
  * bật cho toàn bộ bảng đầu tư;
  * dịch tenant từ principal đã xác thực thành `SET LOCAL app.tenant_id`;
  * dùng app role không phải superuser/BYPASSRLS;
  * không bật RLS bằng cách dựa vào giá trị tenant do client gửi.

### 4.4. Migration

Không bổ sung các `CREATE TABLE` đầu tư trực tiếp vào cuối schema mà không có migration version.

* Thêm Alembic hoặc cơ chế migration có version tương đương.
* Giữ schema bootstrap cho môi trường sạch.
* Mỗi migration phải có upgrade, downgrade/rollback strategy và test trong PostgreSQL tạm.
* Cập nhật `start_pgsql_pgvector.sh` để áp dụng migration trước khi service nhận traffic.

## 5. Hợp đồng API

### 5.1. Opportunity

```http
POST   /api/v1/investment/opportunities
GET    /api/v1/investment/opportunities/{opportunity_id}
PATCH  /api/v1/investment/opportunities/{opportunity_id}
GET    /api/v1/investment/opportunities
```

Payload tạo tối thiểu:

```json
{
  "name": "Cơ hội quỹ đất demo",
  "address": "Địa chỉ do ENTERPRISE cung cấp",
  "area_m2": 10000,
  "asking_price": 100000000000,
  "currency": "VND",
  "legal_entity": "ENTERPRISE",
  "owner_unit": "Investment",
  "idempotency_key": "client-generated-key"
}
```

### 5.2. Document và source

```http
POST /api/v1/investment/opportunities/{id}/documents
POST /api/v1/investment/opportunities/{id}/sources
GET  /api/v1/investment/opportunities/{id}/documents
```

Upload phải kiểm tra:

* MIME type thật, không chỉ extension;
* kích thước tối đa;
* số trang và số file tối đa;
* mật khẩu mã hóa tài liệu;
* malware scan nếu môi trường enterprise yêu cầu;
* checksum để chống upload trùng;
* quyền truy cập trước khi tạo presigned URL hoặc trả file.

MVP hỗ trợ PDF text, DOCX và text/Markdown. PDF scan cần OCR job riêng; không gọi OCR đồng bộ trong request upload.

### 5.3. Analysis

```http
POST /api/v1/investment/opportunities/{id}/analysis
GET  /api/v1/investment/analysis-runs/{run_id}
GET  /api/v1/investment/analysis-runs/{run_id}/events
POST /api/v1/investment/analysis-runs/{run_id}/cancel
```

Trạng thái:

```text
queued
running
needs_input
ready_for_review
failed
cancelled
superseded
```

### 5.4. Report và review

```http
GET  /api/v1/investment/opportunities/{id}/report
PATCH /api/v1/investment/reports/{report_id}
POST /api/v1/investment/reports/{report_id}/submit-review
POST /api/v1/investment/reports/{report_id}/approve
POST /api/v1/investment/reports/{report_id}/reject
GET  /api/v1/investment/opportunities/{id}/audit-events
```

Response báo cáo phải có cấu trúc, không chỉ Markdown:

```json
{
  "version": 1,
  "status": "ready_for_review",
  "summary": {},
  "verified_facts": [],
  "missing_information": [],
  "risks": [],
  "comparables": [],
  "financial_scenarios": [],
  "legal_disclaimer": "...",
  "citations": [],
  "generated_at": "..."
}
```

## 6. Chế độ evidence và guardrail

Mỗi nhận định trọng yếu phải có:

* `evidence_id`;
* nguồn gốc `source_id` hoặc `document_id`;
* trích dẫn nguyên văn hoặc dữ liệu được chuẩn hóa;
* page/section nếu tài liệu có phân trang;
* ngày hiệu lực và ngày truy xuất;
* `verification_status`: `verified`, `unverified`, `conflicting`, `stale`;
* người xác nhận trong trường hợp dữ liệu nội bộ.

Quy tắc output:

1. Nếu không có evidence, dùng đúng nhãn “Chưa có đủ dữ liệu”.
2. Nếu nguồn mâu thuẫn, hiển thị cả hai và chuyển sang người kiểm tra.
3. Chỉ AI xếp hạng rủi ro nếu tiêu chí và dữ liệu đầu vào được mô tả; không tự xác nhận quy hoạch/pháp lý.
4. “Mức giá trần” chỉ là kết quả mô phỏng theo giả định tài chính, phải hiển thị công thức, đầu vào và sensitivity.
5. Phần pháp lý luôn là checklist cần chuyên môn xác nhận.
6. Mọi report phải có tuyên bố rõ:
   “Bản nháp do AI hỗ trợ; không phải kết luận pháp lý, định giá hoặc phê duyệt đầu tư.”

## 7. Lộ trình triển khai chi tiết

### Giai đoạn 0 – Xác nhận phạm vi và baseline

**Đầu ra**

* Một bộ dữ liệu demo được ENTERPRISE phê duyệt.
* Danh sách nguồn chính thức: quy hoạch, pháp lý, giao dịch so sánh, chi phí và tiêu chí đầu tư.
* Data dictionary cho `area`, `asking_price`, `land_use`, `legal_status`, `risk`.
* Tiêu chí đạt cho demo và owner nghiệm thu từng hạng mục.

**Công việc**

1. Xác nhận 1 legal entity và 1 loại quỹ đất cho MVP.
2. Xác nhận tài liệu có thể dùng trong môi trường demo và dữ liệu phải được làm giả.
3. Chọn 1 provider AI và 1 embedding model; chốt giới hạn token/chi phí.
4. Audit database triển khai và đối chiếu với schema repo.
5. Chốt tiêu chí RBAC: `viewer`, `analyst`, `reviewer`, `approver`, `admin`.

**Exit criteria**

* Không còn quyết định đầu vào cấp P0 được để mở.
* Có baseline và bộ test case được ký xác nhận.

### Giai đoạn 1 – Nền tảng domain, tenant và audit

**Công việc**

1. Thiết kế Pydantic model và repository interface.
2. Tạo migration cho opportunity, document, source, analysis run, audit event và permission.
3. Viết tenant/auth dependency từ identity đã xác thực.
4. Thiết lập `SET LOCAL app.tenant_id` trong transaction repository.
5. Bật RLS bằng app role không phải superuser.
6. Tạo CRUD opportunity và API idempotency.
7. Gắn correlation ID, structured log và audit event.

**Kiểm thử**

* Unit test model validation.
* API test phân quyền và input sai.
* Cross-tenant PostgreSQL test.
* Test transaction rollback.

**Exit criteria**

* Người dùng tenant A không đọc/sửa dữ liệu tenant B được.
* Mọi thay đổi nghiệp vụ có audit event.

### Giai đoạn 2 – Ingestion tài liệu và evidence

**Công việc**

1. Thêm endpoint multipart upload.
2. Thêm bộ extract PDF text và DOCX.
3. Chuẩn hóa MIME, checksum và giới hạn file.
4. Lưu file vào S3-compatible object storage bằng `boto3`; database chỉ lưu metadata và storage key.
5. Chunk tài liệu theo page/section và embed.
6. Tạo `investment_evidence` từ dữ liệu được extract.
7. Cập nhật retry và trạng thái ingestion idempotent.
8. Thêm OCR job cho PDF scan ở hàng đợi, không đồng bộ.

**Dependency yêu cầu**

* FastAPI: `python-multipart`.
* PDF text: `pypdf`.
* DOCX: `python-docx`.
* Migration: Alembic nếu nhóm quyết định dùng.
* OCR: chọn engine dịch vụ khi mẫu PDF thực tế cho thấy cần.

**Exit criteria**

* Upload một tài liệu, thấy trạng thái parse, mở citation về đúng page/section.
* Re-upload cùng checksum không tạo bản ghi trùng.
* File không hợp lệ bị từ chối trước khi xử lý AI.

### Giai đoạn 3 – Chuẩn hóa input và RAG theo opportunity

**Công việc**

1. Normalize địa chỉ, diện tích, đơn vị giá và currency.
2. Geocode có tách provider adapter, lưu provider response và confidence.
3. Tạo retrieval query giới hạn theo opportunity và permission.
4. Trả structured fact/evidence, không trả một chuỗi prompt context tự do.
5. Phát hiện dữ liệu mâu thuẫn: giá, diện tích, địa chỉ, pháp lý, ngày hiệu lực.
6. Tạo danh sách `missing_information` rõ ràng.

**Exit criteria**

* Cùng một tài liệu được trích dẫn ổn định qua các lần chạy.
* Dữ liệu mâu thuẫn được hiển thị, không bị AI chọn ngẫu nhiên.
* Không truy xuất được tài liệu của opportunity khác.

### Giai đoạn 4 – Thu thập dữ liệu công khai và law-compliant research

**Công việc**

1. Định nghĩa danh sách nguồn công khai được phép cho từng loại kiểm tra.
2. Tách adapter Brave/Search và public webpage fetcher khỏi Dagster resource hiện tại.
3. Thêm cache theo URL và content checksum.
4. Lưu ngày truy xuất, source authority và điều khoản sử dụng.
5. Xây checklist quy hoạch, hạ tầng và môi trường theo lĩnh vực.
6. Không tự sinh kết luận pháp lý; output là evidence và câu hỏi cần chuyên gia xác nhận.

**Exit criteria**

* Mỗi statement từ web có nguồn, URL và thời điểm truy xuất.
* Nguồn bị hỏng hoặc timeout không làm lộ dữ liệu nhạy cảm vào web.
* Public research không nhận nội bộ tài liệu chưa được phép chia sẻ.

### Giai đoạn 5 – So sánh cơ hội và mô hình tài chính

**Công việc**

1. Xác định tiêu chí so sánh: vị trí, khoảng cách, diện tích, loại đất, thời điểm, nguồn giá, độ tin cậy.
2. Lọc outlier và ghi rõ dữ liệu không so sánh tương đương.
3. Viết engine kịch bản `base/upside/downside`.
4. Chấp nhận input tài chính có version; không phụ thuộc số do LLM bịa.
5. Tính giá trị trên code và kiểm tra độc lập bằng Excel/fixture.
6. Sinh sensitivity table cho giá mua, chi phí và thời gian.

**Exit criteria**

* Kết quả mô hình khớp fixture tài chính trong sai số đã chốt.
* Giá trần luôn truy ngược được về công thức và giả định.
* Comparable không có nguồn được gắn nhãn unverified và loại khỏi tính toán mặc định.

### Giai đoạn 6 – Workflow AI và kiểm tra chất lượng

**Công việc**

1. Xây graph trong `investment/workflow.py`.
2. Tạo structured output schema cho từng node.
3. Tách model `analysis` khỏi model `generation` nếu cần latency/cost.
4. Thêm citation validator:
   * mọi risk/fact trọng yếu phải có evidence ID;
   * evidence không tồn tại hoặc ngoài permission thì fail;
   * câu trả lời không được chứa factual claim không được đánh dấu.
5. Thêm guardrail validator cho kết luận pháp lý và phê duyệt đầu tư.
6. Thêm idempotency: hash input + prompt/config version.
7. Cho phép resume sau lỗi mà không chạy lại các bước đắt đã hoàn tất nếu input không đổi.

**Exit criteria**

* Graph dừng an toàn khi thiếu dữ liệu hoặc citation.
* Retry không nhân đôi document/evidence/report.
* Prompt/model/config được lưu để audit và tái tạo.

### Giai đoạn 7 – Review, report và UI demo

**Công việc**

1. Sinh Markdown/JSON tờ trình theo template đã duyệt.
2. Thêm trạng thái `ready_for_review`, `approved`, `rejected`.
3. Cho phép reviewer sửa danh mục và giải thích thay đổi.
4. Version hóa report; approval áp dụng cho một version cụ thể.
5. Tạo trang demo bằng template/Jinja hiện có:
   * form opportunity;
   * upload tài liệu;
   * trạng thái analysis;
   * tab evidence, risk, financial scenarios, comparables;
   * preview report và nút submit/approve.
6. Không thêm React riêng nếu demo hiện tại chưa có nhu cầu tách frontend.

**Exit criteria**

* Người dùng hoàn tất toàn bộ kịch bản mà không gọi API thủ công.
* Report đã approve không thể bị thay đổi ngầm; chỉnh sửa tạo version mới.

### Giai đoạn 8 – Hardening và nghiệm thu

**Công việc**

1. Load test: upload, retrieval, analysis đồng thời theo mức demo đã thống nhất.
2. Kiểm tra timeout và hủy job.
3. Kiểm tra quota/token/cost và cảnh báo 75%, 90%, 100%.
4. Kiểm tra secret, CORS, file authorization, SSRF và prompt injection.
5. Backup/restore test cho database và object storage metadata.
6. Chạy bộ E2E bằng bộ dữ liệu cố định.
7. Viết runbook vận hành và quy trình xử lý lỗi.

## 8. Test plan

### 8.1. Unit test

* Normalize địa chỉ, diện tích, currency và giá.
* Tính toán tài chính và sensitivity.
* Deduplicate evidence/comparables.
* Validate citation và guardrail.
* Kiểm tra input thiếu, conflicting và stale.
* Kiểm tra upload MIME/checksum/size.

### 8.2. Integration test

* Upload -> parse -> chunk -> retrieve -> citation.
* Opportunity -> analysis job -> report draft.
* Retry idempotent.
* Permission/RLS cross-tenant và cross-opportunity.
* Failure của search provider/model/OCR/database.
* Hủy job và resume job.

### 8.3. E2E demo

Kịch bản bắt buộc:

1. Analyst tạo opportunity.
2. Upload hồ sơ pháp lý và tài liệu quy hoạch mẫu.
3. Hệ thống extract và hiển thị evidence.
4. Analyst chạy phân tích.
5. Hệ thống trả:
   * thông tin đã xác minh;
   * danh sách còn thiếu;
   * checklist quy hoạch/hạ tầng/môi trường/pháp lý;
   * cơ hội so sánh;
   * 3 kịch bản tài chính;
   * rủi ro và câu hỏi cần xác minh;
   * report draft có citation.
6. Reviewer gửi phản hồi; analyst tạo version mới.
7. Approver duyệt đúng version.
8. Hệ thống lưu audit trail và xuất report.

### 8.4. Chất lượng AI

Bộ đánh giá tối thiểu:

* 20 câu hỏi/tình huống mẫu;
* bộ dữ liệu có citation đúng và sai;
* các case thiếu nguồn;
* nguồn mâu thuẫn;
* tài liệu hết hiệu lực;
* thử prompt injection trong tài liệu;
* thử yêu cầu phê duyệt pháp lý hoặc đầu tư;
* thử thông tin không thuộc tenant.

Các chỉ số:

* citation precision;
* tỷ lệ factual claim có evidence;
* tỷ lệ phát hiện dữ liệu thiếu;
* tỷ lệ phát hiện mâu thuẫn;
* tỷ lệ guardrail block;
* success rate theo task;
* chi phí/token và thời gian hoàn tất.

## 9. Tiêu chí nghiệm thu Demo 1

Demo đạt khi thỏa tất cả:

1. Nhận đủ input mô tả ở use case hiện tại.
2. Lưu và phân phiên tài liệu.
3. Mỗi dữ kiện trọng yếu truy ngược được về tài liệu/nguồn.
4. Phân biệt rõ dữ liệu xác minh, chưa xác minh, mâu thuẫn và hết hạn.
5. Không tự đưa kết luận pháp lý hoặc quyết định đầu tư.
6. Tính ít nhất 3 kịch bản bằng code được kiểm thử.
7. Tạo comparable table có nguồn và độ tin cậy.
8. Hiển thị thiếu sót và checklist cần kiểm tra.
9. Có review, approval và audit trail theo version.
10. Không rò rỉ dữ liệu giữa tenant/opportunity.
11. Có runbook, test E2E và báo cáo chất lượng.
12. Có thể mô phỏng và trình diễn end-to-end trong điều kiện môi trường demo.

## 10. Ước tính và phân rã theo năng lực

| Giai đoạn | Backend | Data/AI | Frontend | QA | Ước tính lịch |
| ----- | -----: | -----: | -----: | -----: | -----: |
| 0. Baseline | 1–2 ngày | 2–3 ngày | 0,5 ngày | 1 ngày | 3–5 ngày |
| 1. Domain/tenant/audit | 4–5 ngày | 1–2 ngày | 1 ngày | 2 ngày | 5–7 ngày |
| 2. Ingestion/evidence | 4–5 ngày | 3–4 ngày | 1 ngày | 2–3 ngày | 6–8 ngày |
| 3. Normalize/RAG | 2–3 ngày | 4–5 ngày | 1 ngày | 2–3 ngày | 5–7 ngày |
| 4. Public research | 2–3 ngày | 4–5 ngày | 1 ngày | 2 ngày | 5–7 ngày |
| 5. Finance/comparable | 3–4 ngày | 4–5 ngày | 2 ngày | 3 ngày | 6–8 ngày |
| 6. Workflow/quality | 4–5 ngày | 5–7 ngày | 1 ngày | 3–4 ngày | 7–10 ngày |
| 7. Report/UI/review | 5–7 ngày | 2–3 ngày | 5–7 ngày | 3–4 ngày | 8–12 ngày |
| 8. Hardening | 3–4 ngày | 2–3 ngày | 1–2 ngày | 4–5 ngày | 5–8 ngày |

Một luồng lập kế hoạch hợp lý:

* **MVP end-to-end có kiểm soát:** khoảng 4–6 tuần với backend engineer, data/AI engineer và QA part-time.
* **Bản production-ready:** thêm 3–5 tuần cho SSO/RBAC enterprise, OCR, object storage hardening, observability, backup/restore, performance và security review.
* Ước tính không tính thời gian chờ dữ liệu, tài liệu hoặc quyết định nghiệp vụ từ ENTERPRISE.

## 11. Rủi ro và biện pháp

| Rủi ro | Mức độ | Biện pháp |
| ----- | ----- | ----- |
| Nguồn quy hoạch/pháp lý không có cấu trúc hoặc hết hạn | Cao | Source registry, effective date, human review, thiếu nguồn phải là trạng thái rõ ràng. |
| Tài liệu scan chất lượng thấp | Cao | OCR queue, confidence, preview và xác nhận thủ công; không gửi text lỗi vào AI. |
| Dữ liệu gộp giữa tenant | Rất cao | RLS, app role, dependency lấy tenant từ identity, test cross-tenant bắt buộc. |
| Prompt injection trong tài liệu web/upload | Cao | Tách instruction/data, source allowlist, citation validator, output schema và security test. |
| Model tự suy luận giá/pháp lý | Rất cao | Financial code, no-invention rule, legal checklist, validator và disclaimer. |
| Mức giá/chi phí AI khó kiểm soát | Trung bình | Quota, budget guard, cache, input cap, model routing và telemetry. |
| Search/crawl bị rate limit | Trung bình | Dagster retry, backoff, cache, provider adapter và trạng thái degraded. |
| Bảng vector lớn ảnh hưởng performance | Trung bình | Tenant filter, benchmark ivfflat/HNSW, partition khi cần, không index sớm thiếu dữ liệu. |
| Thay đổi identity/SSO đến muộn | Cao | Xác nhận auth/RBAC ở Giai đoạn 0; tách principal từ user profile hiện tại. |

## 12. Danh mục công việc ưu tiên thực thi

**P0 – Bắt buộc trước khi phát triển nghiệp vụ**

1. Cấu hình và audit database thật.
2. Chốt principal, tenant, legal entity và RBAC.
3. Cung cấp bộ dữ liệu demo và tiêu chí nghiệm thu.
4. Thiết kế migration + RLS.
5. Chốt policy evidence và legal guardrail.

**P1 – MVP demo**

1. Opportunity CRUD.
2. Upload/parse/ingest tài liệu.
3. RAG theo opportunity.
4. Input normalization và missing-information detection.
5. Financial engine có 3 kịch bản.
6. Report draft có evidence.
7. UI demo end-to-end.

**P2 – Hoàn thiện vận hành**

1. Public research chuyên sâu.
2. Comparable scoring.
3. Review/approval versioned.
4. OCR.
5. Cost/quality telemetry.
6. Backup/restore và hardening.

## 13. Quyết định cần ENTERPRISE cung cấp trước Giai đoạn 1

1. Một hồ sơ quỹ đất demo và các tài liệu được phép sử dụng.
2. Danh mục pháp nhân, vai trò và quyền truy cập.
3. Tiêu chí đầu tư và template tờ trình hiện tại.
4. Nguồn quy hoạch/pháp lý được xem là chính thức.
5. Công thức tài chính và giả định base/upside/downside.
6. Mức giá trị/currency, đơn vị diện tích và format báo cáo.
7. Hạ tầng lưu trữ tài liệu: S3, MinIO hay storage nội bộ.
8. Identity provider: Keycloak hiện tại hay SSO khác.
9. Thời hạn lưu trữ, audit retention và chính sách xóa dữ liệu.
10. Tiêu chí định lượng cho “đạt” ở mỗi bước demo.
