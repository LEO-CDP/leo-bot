# Kế hoạch nâng cấp nền tảng AI cho ngành bất động sản

> **Audit trạng thái:** 2026-12-06. Tài liệu được đối chiếu với source code,
> schema PostgreSQL đang chạy và test tập trung. Quy ước trạng thái trong mục 15:
> **[x]** đã có bằng chứng triển khai; **[ ]** chưa hoàn thành. Các mục chưa
> hoàn thành được gắn **BLOCKED** khi cần quyết định/hạ tầng bên ngoài, hoặc
> **PARTIAL** khi chỉ có một phần nền móng.

## 1. Phạm vi

Tài liệu này hợp nhất kế hoạch triển khai ba luồng trong [`use_case_demo.md`](./use_case_demo.md):

* **Demo 1 – Từ cơ hội quỹ đất đến bản tóm tắt đầu tư**
* **Demo 2 – Bản tin điều hành buổi sáng**
* **Demo 3 – Khách hàng tự tìm hiểu và nhận tư vấn minh bạch**

Kế hoạch sử dụng nền tảng hiện có làm chính và dùng chung:

* cùng mô hình tenant/pháp nhân;
* cùng kho tri thức và citation;
* cùng identity, consent, permission và audit;
* cùng luồng RAG/AI;
* cùng mô hình project/pháp nhân bất động sản;
* cùng workflow audit, approval và human review.

Không sao chép kiến trúc cũ thành các “mini system” riêng cho từng demo.

## 2. Mục tiêu nghiệp vụ

### 2.1. Demo 1 – Từ cơ hội quỹ đất đến bản tóm tắt đầu tư

Hệ thống phải hỗ trợ:

1. Nhập địa chỉ/lô đất, diện tích, giá chào và tài liệu hiện có.
2. Chuẩn hóa thông tin, loại trùng, gắn nguồn và phân loại đã xác minh/chưa xác minh.
3. Rà soát quy hoạch, hạ tầng, môi trường và các hồ sơ pháp lý được cấp.
4. So sánh các cơ hội tương tự với nguồn và độ tương đương rõ ràng.
5. Mô phỏng chi phí/giá và mức giá trần bằng code có kiểm thử.
6. Tạo bản nháp tờ trình có risk register, thông tin còn thiếu và câu hỏi cần xác minh.
7. Chuyển kết quả sang review/approval; AI không tự kết luận pháp lý hoặc phê duyệt đầu tư.

### 2.2. Demo 2 – Bản tin điều hành buổi sáng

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

### 2.3. Demo 3 – Khách hàng tự tìm hiểu và nhận tư vấn minh bạch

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
| FastAPI router | [`main_app.py`](../../leobot_apps/main_app.py) đăng ký các router chat, knowledge và channel outbound | Thêm router `executive` và `real_estate` riêng; không nhồi endpoint nghiệp vụ vào [`leobot_main_router.py`](../../leobot_router/leobot_main_router.py). |
| LangGraph RAG | [`rag_agent.py`](../../leoai/rag_agent.py) có graph trạng thái, intent route, context, prompt và lưu chat | Tạo graph riêng cho phân tích đầu tư, executive brief và tư vấn khách hàng; tái sử dụng tổ chức state/node. |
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
| Test patterns | Có test cho document isolation, startup SQL, RAG, nearby places, Redis và Dagster | Dùng cùng pattern cho fresh schema bootstrap, tenant isolation, RAG grounding và E2E. |

### 3.2. Các khoảng trống hiện tại

| Khoảng trống | Ảnh hưởng |
| ----- | ----- |
| Schema và seed đã có opportunity, scenario, report, project, unit, metric, brief, action và lead; chưa có repository/domain model/API thực thi vòng đời | Demo 1–3 mới có nền dữ liệu, chưa có chức năng end-to-end để người dùng thao tác. |
| Chưa có input normalize cho địa chỉ, diện tích, giá, quy hoạch và thông tin pháp lý | Demo 1 dễ nhầm dữ liệu nguồn với suy luận AI. |
| Chưa có connector CRM/CDP, ERP/kế toán, PM/project control, hợp đồng và legal chuyên biệt | Demo 2 chưa thể lấy số liệu vận hành thật. |
| `transactional_context` hiện chủ yếu là event/profile theo mô hình khách hàng | Không nên dùng trực tiếp làm bảng fact cho các KPI tổng hợp của tập đoàn. |
| `customer_metrics` và `refresh_customer_metrics()` mang logic RFM/CLV bán lẻ | Không đủ cho doanh số BĐS, thu tiền, công nợ, tiến độ hoặc legal obligation. |
| Schema project/unit/price/inventory đã có, nhưng không có API/catalog service hay stale-price policy ở runtime | Demo 3 chưa thể trả lời chính xác qua ứng dụng dù dữ liệu đã seed. |
| Schema lead đã có owner, duplicate state và SLA timestamp; chưa có service chống trùng, assignment, CRM write-back hoặc SLA worker | Không thể chứng minh vòng đời lead trên API/UI. |
| `knowledge_sources` đã có scope/approval/version/effective date và Pydantic/manager đã đọc đủ các field; chưa có router/service approval enterprise | Database và model khớp nhau, nhưng retrieval policy theo legal entity/project/permission chưa được expose qua API. |
| Upload chính hiện chỉ hỗ trợ public URL; PDF/DOCX bị từ chối và chưa có extraction dependencies | Không đủ để ingest brochure, bảng giá, chính sách thanh toán hoặc hồ sơ dự án. |
| Chưa có payment-simulation engine và financial engine ở runtime; các phép tính hiện chỉ xuất hiện trong seed fixture | Không được dùng dữ liệu seed làm bằng chứng engine có kiểm thử trong production. |
| Schema/seed đã có executive brief và quality summary; chưa có aggregation, ranking, schedule, notification hoặc action API | AI chưa tạo briefing mới hoặc chứng minh nguồn số liệu qua một endpoint. |
| Tenant trong web chat hiện thường được mặc định là `default` | Cần xác thực tenant/pháp nhân trước khi triển khai enterprise. |
| RLS đã được bật và FORCE trong source/DB hiện tại; connection kiểm tra là role `postgres` có `rolsuper/BYPASSRLS` | Database dev có policy, nhưng chưa chứng minh app production role non-superuser và không bypass RLS. |
| `system_users` là bảng legacy có `role INTEGER` và `user_pass` | Không nên dùng password nội bộ hoặc role số làm nền SSO/RBAC mới. |
| Intent enum có `DATA_ANALYTICS_CHAT` và `PRODUCT_CATALOG_CHAT`, router vẫn fallback general chat | Không có handler thực tế cho executive hoặc advisor. |
| UI hiện tại là chatbot địa điểm/chung và dashboard KPI tĩnh; không có màn hình Demo 1–3 | Chưa thể nghiệm thu UX, consent, citation drill-down, approval hoặc handoff. |

### 3.3. Trạng thái kiểm tra database

Kết quả kiểm tra read-only ngày 2026-12-06:

* PostgreSQL đang chạy là 18+ và có extension `vector`, `postgis`, `pg_trgm`.
* [`leo360_schema.sql`](../../sql_scripts/leo360_schema.sql) đã có toàn bộ bảng domain mới, composite FK, constraint, trigger, index, public-safe view và RLS.
* Database hiện có dữ liệu `enterprise_demo`: 13 legal entities, 12 projects, 16 units, 12 opportunities, 12 executive briefs và 12 leads.
* RLS và FORCE RLS đang bật trên `legal_entities`, `real_estate_projects`, `business_metric_values` và các domain table khác theo source script.
* `knowledge_sources`/`knowledge_chunks` có policy đọc tenant hiện tại + `global`, nhưng policy write chỉ cho tenant hiện tại.
* Canonical schema đã được apply lại thành công; `public_project_knowledge` hiện trả embedding, source/chunk ID, version và effective state cho 13 row real-estate đã duyệt.
* Role kết nối hiện tại là `postgres`, có `rolsuper=true` và `rolbypassrls=true`; vì vậy kiểm tra thủ công bằng role này không chứng minh được tenant isolation.
* `knowledge_sources`, `system_users` và `transactional_context` đã có các column nâng cấp dự kiến trong database.
* `customer_metrics` chưa có `as_of`, `metrics_version`, `metrics_payload` như thiết kế mục 6.6.
* [`gen_real_estate.py`](../../data_seeding/gen_real_estate.py) và [`real_estate_seed_all_tables.sql`](../../data_seeding/real_estate_seed_all_tables.sql) sinh seed deterministic cho ba demo.
* `pytest` tập trung cho knowledge, seed, schema và startup: 59 pass, 2 database opt-in tests skip.

Trước khi tuyên bố production-ready, vẫn phải audit môi trường PostgreSQL để xác nhận:

1. schema/version hiện hành;
2. role kết nối ứng dụng khác `postgres` và không có quyền `BYPASSRLS`;
3. policy RLS, lifecycle của setting `app.tenant_id` và test cross-tenant bằng app role;
4. extension `vector`, `postgis`, `pg_trgm`;
5. dữ liệu `tenant_id='default'` và tenant/cdp profile orphan;
6. kích thước/index của `knowledge_chunks`, `chat_messages` và `transactional_context`;
7. backup/restore và cơ chế rollback của database reset;
8. dữ liệu nhạy cảm hiện có trong `context_data`, `metadata` và `message`.

### 3.4. Ma trận UI/UX, API, model và schema

| Bề mặt | Trạng thái | Bằng chứng / việc còn thiếu |
| ----- | ----- | ----- |
| SQL schema | **PARTIAL / nền móng hoàn tất** | Domain table, FK, constraint, view và RLS đã chạy. Chưa có production role smoke test; `customer_metrics` thiếu field thiết kế. |
| Seed/demo data | **Hoàn thành** | Generator deterministic, có >10 row cho mỗi table domain, test seed pass và database có 12–16 row cho các entity chính. |
| Data model Python | **Chưa triển khai cho domain mới** | Chỉ có model chat/knowledge hiện có; không có Pydantic model, enum hoặc DTO cho project/opportunity/metric/advisor. |
| Repository/service | **Chưa triển khai** | Không có repository transaction/permission/citation validation cho các domain table mới. |
| API | **Chưa triển khai cho real estate** | `leobot_apps/main_app.py` không register router domain; endpoint thực tế chỉ chat/knowledge/channel. |
| Workflow/AI | **Chưa triển khai** | Không có investment graph, executive pipeline, real-estate advisor graph hoặc handler cho intent chuyên biệt. |
| UI/UX | **Chưa triển khai** | Generic web chat/admin dashboard là bề mặt cũ; không có project picker, payment consent, source drill-down, approval hoặc handoff UI. |
| Test | **PARTIAL** | Có test generator/startup. Chưa có contract API, repository, RLS, payment engine, financial engine, E2E và browser test cho Demo 1–3. |

### 3.5. Contract Tenant → Knowledge Sources → Knowledge Chunks → AI Retrieval

Chuỗi dữ liệu bắt buộc được coi là một security boundary thống nhất, không phải bốn bảng/query độc lập:

```text
authenticated/derived tenant
  -> set app.tenant_id before database work
  -> knowledge_sources (tenant_id + scope + approval + effective state)
  -> knowledge_chunks through composite FK (tenant_id, source_id)
  -> retrieval query with tenant, processing state and access scope
  -> response citations using chunk_id/source_id/version
```

Quy tắc đã được định nghĩa trong schema:

* `knowledge_sources.tenant_id` và `knowledge_chunks.tenant_id` phải non-empty.
* Chunk chỉ trỏ được tới source cùng `tenant_id` qua composite FK.
* `(tenant_id, source_id, chunk_sequence)` là duy nhất để một version document không tạo chunk thứ tự trùng.
* Mỗi chunk có `(tenant_id, id)` duy nhất để evidence ID luôn được validate trong tenant.
* RLS cho source/chunk chỉ cho đọc tenant hiện tại; `global` chỉ là read-only shared catalogue và vẫn không được tenant khác ghi.
* View `public_project_knowledge` chỉ trả source `active + public + approved + effective`, kèm `embedding`, `chunk_id`, `source_id`, `content_version` và effective date để AI truy xuất và citation dùng đúng source đã duyệt.
* Visitor document-chat legacy vẫn được phép truy xuất nguồn `internal/draft` do chính visitor sở hữu qua filter `tenant_id + user_id + status='active'`; luồng này không được dùng cho public enterprise advisor.
* Enterprise advisor bắt buộc gọi retrieval kiểu public/project và không được fallback sang visitor-owned/internal corpus nếu kết quả project rỗng.
* `access_grants`/principal policy là bước bắt buộc cho nguồn `internal/partner`; RLS theo tenant không đủ để thay quyền legal entity/project.
* Nếu RLS policy không cho phép, repository/API phải fail closed; không dùng `postgres` superuser để xác nhận behavior của app.

Trạng thái hiện tại:

| Bước | Trạng thái |
| ----- | ----- |
| Tenant boundary/RLS | **PARTIAL**: schema/source và connection helper đã set tenant; app production role/BYPASSRLS chưa được chứng minh. |
| Source integrity/state model | **Hoàn thành ở schema/model**: model Python và DB có tenant, processing, visibility, approval, version, project/opportunity/effective fields. |
| Source → chunk integrity | **Hoàn thành**: composite FK, tenant key, source sequence uniqueness và embedding 768 chiều. |
| Public project AI retrieval | **PARTIAL**: view và `KnowledgeRetriever.retrieve_public_project()` đã có; chưa đăng ký domain router/API. |
| Internal/partner authorization | **Chưa hoàn thành**: chưa có service đánh giá `access_grants` cho legal entity/project. |
| Citation persistence/validation | **PARTIAL**: retrieval trả `chunk_id/source_id/version`; report/chat validator và audit chưa triển khai. |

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

## 5. Mô hình dữ liệu hợp nhất cho Demo 1–3

### 5.1. Thực thể dùng riêng theo domain

Các bảng mới chỉ được tạo khi entity có vòng đời, khóa nghiệp vụ và owner riêng:

| Entity | Lý do cần table riêng |
| ----- | ----- |
| `legal_entities` | Pháp nhân là khóa scope dùng chung cho người dùng, tài liệu, project, opportunity, permission, KPI và briefing; code dạng text rời rạc không đủ để quản lý tên, trạng thái, thuế, timezone và currency. |
| `investment_opportunities` | Hồ sơ quỹ đất có địa chỉ, diện tích, giá chào, trạng thái sift/analysis/approved và owner đầu tư. |
| `investment_scenarios` | Giả định và kết quả tài chính phải tái tạo, so sánh và version hóa độc lập. |
| `investment_reports` | Bản tờ trình có trạng thái draft/review/approved và version được phê duyệt. |
| `real_estate_projects` | Master project cho cả đầu tư đã chuyển giai đoạn, bán hàng và executive reporting. |
| `real_estate_units` | Inventory và trạng thái bán thay đổi theo thời gian. |
| `sales_leads` | Vòng đời, duplicate, owner và handoff SLA theo từng dự án. |
| `business_metric_values` và definition | Snapshot KPI có grain, source, period, data status và quality status riêng. |
| `executive_briefs` | Artifact theo lịch/phiên bản mà lãnh đạo đã xem. |
| `management_actions` | Task có owner, due date và resolution từ executive brief. |

### 5.2. Service/table dùng chung

| Nhu cầu | Thiết kế hợp nhất |
| ----- | ----- |
| Tài liệu và source | Dùng `knowledge_sources` và `knowledge_chunks`; thêm scope, approval, version và effective date. |
| Evidence/citation | Dùng `knowledge_chunks.metadata`; ID chunk là evidence ID. Chỉ tạo `domain_evidence` khi cần correction/retraction riêng ở production. |
| AI job state | Dùng `ai_work_runs` chung cho investment analysis, executive brief và advisor/retrieval batch. Dagster run ID là key integration, không phải database primary key của domain. |
| Permission | Dùng `access_grants` chung theo principal/legal entity/project/resource. |
| Audit | Dùng `domain_audit_events` chung theo `entity_type/entity_id`; không tạo audit table theo từng demo. |
| Risk | Lưu trong `investment_reports.content` hoặc `executive_briefs.content` với schema version. Chỉ normalize nếu cần SLA/owner/kanban riêng. |
| Comparative data | Dùng các opportunity liên kết qua scenario/comparison JSON. Không cần `investment_comparables` riêng ở MVP. |
| Approval/history tài liệu | Dùng source version; mỗi thay đổi nội dung tạo `knowledge_sources` version mới, không overwrite version đã duyệt. |

### 5.3. Mối quan hệ xuyên Demo

* `legal_entities.legal_entity_code` là source of truth cho pháp nhân trong tenant. `system_users`, `knowledge_sources`, project, opportunity, access grant, metric value và executive brief phải dùng foreign key `(tenant_id, legal_entity_code)`.
* `investment_opportunities.project_id` trỏ nullable đến `real_estate_projects.id`. Khi một cơ hội được phê duyệt và chuyển sang triển khai/bán hàng, liên kết project thay vì tạo identity song song.
* `knowledge_sources.opportunity_id/project_id` liên kết tài liệu với domain tương ứng; một tài liệu chỉ cần version/scope và owner rõ.
* `real_estate_projects` cung cấp project master cho inventory, executive metrics, investment conversion và public advisor.
* `access_grants` và tenant được kiểm tra trước mọi query; client không được tự gửi tenant làm authority.
* `knowledge_sources.user_id` được giữ backward-compatible nhưng không được dùng làm authorization cho dữ liệu enterprise. `user_id` chỉ là actor/source owner cho dữ liệu visitor-scoped cũ.
* `executive_briefs` và `investment_reports` dùng `knowledge_chunks` làm citation và `ai_work_runs` làm run provenance.
* `system_users`/principal, consent và audit được dùng chung; không tạo bảng user/permission theo từng assistant.

### 5.4. Phạm vi phủ schema theo use case

| Nghiệp vụ | Current table tái sử dụng | Table mới/column mới |
| ----- | ----- | ----- |
| Pháp nhân và scope authorization dùng chung | `system_users`, `access_grants` | `legal_entities` |
| Demo 1 – ingest tài liệu, chuẩn hóa và citation | `knowledge_sources`, `knowledge_chunks` | `opportunity_id`, approval/version/effective fields |
| Demo 1 – opportunity, scenario, review report | Không có equivalent | `investment_opportunities`, `investment_scenarios`, `investment_reports` |
| Demo 2 – KPI và lineage | `transactional_context` chỉ cho sự kiện gắn profile | `business_metric_definitions`, `business_metric_values` |
| Demo 2 – bản tin và phân công | `knowledge_*` cho evidence | `executive_briefs`, `management_actions` |
| Demo 3 – profile, consent và conversation | `customer_profile`, `chat_*`, `persona_consents`, `persona_contexts` | Chỉ upgrade metadata/identity type |
| Demo 3 – catalog, inventory và lead | `geo_places` chỉ cho tiện ích quanh dự án | `real_estate_projects`, `real_estate_units`, `sales_leads` |
| Chạy AI/audit/permission dùng chung | `system_users`, Dagster, recommendation history | `ai_work_runs`, `access_grants`, `domain_audit_events` |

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
legal_entity_code       VARCHAR(100)
project_id              UUID
opportunity_id          UUID
checksum_sha256         TEXT
```

Ràng buộc đề xuất:

* `visibility_scope IN ('internal','partner','public')`
* `approval_status IN ('draft','pending_review','approved','rejected','expired','withdrawn')`
* `FOREIGN KEY (tenant_id, legal_entity_code) REFERENCES legal_entities (...)` khi có giá trị.
* `effective_until` phải null hoặc lớn hơn `effective_from`.
* unique theo `(tenant_id, source_record_id, content_version)` khi `source_record_id` có giá trị.
* unique theo `(tenant_id, checksum_sha256, content_version)` có thể áp dụng sau khi dữ liệu sạch.
* foreign key `(tenant_id, project_id)` và `(tenant_id, opportunity_id)` chỉ thêm sau khi bảng domain tương ứng tồn tại.

Tác dụng:

* Demo 1 retrieval được giới hạn theo opportunity/project và permission, thay vì chỉ theo visitor.
* Demo 2 chỉ dùng nội dung phù hợp với role/tenant.
* Demo 3 chỉ retrieve `visibility_scope='public' AND approval_status='approved'` và còn hiệu lực.
* `status='active'` vẫn chỉ mô tả processing/indexing thành công.

`knowledge_sources.user_id VARCHAR(255) NOT NULL` vẫn phục vụ visitor/document flow. Nó không phải authorization key cho tài liệu enterprise; quyền đọc dữ liệu dùng chung phải dựa trên `access_grants`, scope, tenant và legal entity.

`KnowledgeCreator` hiện sinh source ID theo `tenant_id + user_id + source_type + URI`, nên cùng URI được upsert và các chunk cũ bị replace. Enterprise version phải đổi identity để mỗi `(source_record_id, content_version)` là một `knowledge_sources.id` mới; chỉ thay đổi trạng thái withdraw/approval trên version hiện có, không ghi đè nội dung đã approve. Visitor document-chat cũ có thể giữ đường dẫn deterministic riêng để tương thích.

### 6.2. `knowledge_chunks`

Không cần thêm nhiều column. Giữ `metadata` JSONB và chuẩn hóa tối thiểu:

```json
{
  "project_id": "uuid",
  "opportunity_id": "uuid",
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

Không dùng `metadata` để thay thế khóa quan hệ. `project_id`, `unit_id`, `lead_id` và `opportunity_id` phải được query/index theo column đã tồn tại trong domain table; metadata chỉ lưu citation, model/prompt version, guardrail và dữ liệu không cần join.

Schema fresh-install phải thống nhất visitor ID tới 255 ký tự và touchpoint ID tới 64 ký tự ở API, chat/context/persona/recommendation:

1. mở rộng `user_id` của chat/context/recommendation flow lên tối đa đã được API quyết định;
2. thống nhất touchpoint ID là `VARCHAR(64)` ở các bảng liên quan;
3. đổi đồng loạt kiểu trong FK/index, không chỉ bảng chính;
4. kiểm tra seed/test data không vi phạm FK hoặc giới hạn độ dài.

Nếu chọn giới hạn visitor ID ngắn hơn thay vì widen DB, Pydantic/request filter/router/frontend phải dùng đúng cùng giới hạn; không được để contract API khác schema.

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

Thêm composite FK tới `real_estate_projects` và `real_estate_units` khi column không null. Seed/event connector phải cấp `event_idempotency_key`; transaction test không được gán key giả.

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

Fresh schema vẫn giữ các trường legacy `role INTEGER` và `status INTEGER` để code hiện tại tương thích, nhưng identity mới phải dùng provider/subject:

```text
auth_provider            VARCHAR(50) NOT NULL DEFAULT 'local'
external_subject         TEXT
employee_code            TEXT
legal_entity_code        VARCHAR(100)
is_active                BOOLEAN NOT NULL DEFAULT TRUE
user_pass                nullable cho auth_provider != 'local'
```

Schema kiểm tra: local user phải có password; SSO user phải có `external_subject`. Thêm unique theo `(tenant_id, auth_provider, external_subject)` khi có giá trị; không seed SSO user với password nội bộ.

Fresh install chỉ dùng `system_users` qua một identity adapter. API nghiệp vụ mới luôn lấy tenant/principal từ identity middleware, không tin `user_login`, `role` hoặc `tenant_id` do client gửi.

### 6.8. `recommendation_items`

Mở rộng check constraint:

* `action_kind` có thể giữ `ask_question` và `human_handoff`.
* `ref_table` cho phép `real_estate_projects`, `real_estate_units`, `knowledge_sources`.
* Thêm `human_handoff` config trong `preconditions`, ví dụ owner team, office hours, SLA.

Demo 3 không cần action `buy_now` hay `approve_loan`; không được tự thực hiện hành vi giao dịch.

## 7. Table mới tối thiểu

Baseline phát triển gồm các entity dưới đây. Chỉ bỏ một table khi database audit chứng minh có bảng tương đương đủ key, lifecycle, tenant isolation và query pattern; quyết định bỏ phải được ghi trong ADR, không tự suy diễn trong code.

Quy ước bắt buộc cho mọi table dưới đây:

* có `tenant_id NOT NULL`;
* có `UNIQUE (tenant_id, id)` để tạo composite foreign key;
* mọi foreign key nghiệp vụ dùng `(tenant_id, foreign_id)`, đúng với quy tắc của schema hiện tại;
* trạng thái dùng check constraint hoặc enum được version hóa;
* timestamp/audit trigger được tạo trực tiếp trong fresh schema;
* RLS chỉ bật sau khi app đã `SET LOCAL app.tenant_id` trong transaction;
* ID dùng `DEFAULT uuidv7()` trên PostgreSQL 18+;
* mọi `resource_id`, `entity_id`, evidence ID hoặc reference dạng polymorphic phải được validate cùng `tenant_id` và `*_type` trong repository; không tạo database FK chéo nhiều table.

### 7.1. `legal_entities`

Master data pháp nhân dùng chung cho Demo 1–3 và authorization:

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
legal_entity_code        VARCHAR(100) NOT NULL
legal_name               TEXT NOT NULL
trading_name             TEXT
registration_number      VARCHAR(100)
tax_code                 VARCHAR(100)
country                  VARCHAR(100) NOT NULL DEFAULT 'VN'
timezone                 VARCHAR(100) NOT NULL DEFAULT 'Asia/Ho_Chi_Minh'
default_currency         VARCHAR(10) NOT NULL DEFAULT 'VND'
parent_legal_entity_code VARCHAR(100)
status                   VARCHAR(20) NOT NULL DEFAULT 'active'
metadata                 JSONB NOT NULL DEFAULT '{}'
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
updated_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
UNIQUE (tenant_id, id)
UNIQUE (tenant_id, legal_entity_code)
FOREIGN KEY (tenant_id, parent_legal_entity_code)
  REFERENCES legal_entities (tenant_id, legal_entity_code)
```

`status` gồm `active`, `inactive`, `merged`, `archived`. Không cho parent trỏ chính nó. Các bảng `system_users`, `knowledge_sources`, `real_estate_projects`, `access_grants`, `investment_opportunities`, `business_metric_values` và `executive_briefs` dùng composite FK `(tenant_id, legal_entity_code)`.

Tenant xác định môi trường dữ liệu; `legal_entities` xác định phạm vi pháp nhân/công ty con bên trong tenant. Hai khái niệm không thay thế nhau.

### 7.2. `real_estate_projects`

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
FOREIGN KEY (tenant_id, legal_entity_code)
  REFERENCES legal_entities (tenant_id, legal_entity_code)
```

`attributes` chỉ chứa field biến động hợp lý như tiện ích, pháp lý đã duyệt và specification. Các field phải query thường xuyên nên nâng thành column sau khi stable.
Latitude/longitude phải cùng null hoặc cùng có; nếu có tọa độ thì `geom` được tính từ hai giá trị này. Không duy trì ba bản copy khác nhau nếu chưa xác định source authority.

### 7.3. `real_estate_units`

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
FOREIGN KEY (tenant_id, project_id)
  REFERENCES real_estate_projects (tenant_id, id)
```

`inventory_status` đề xuất:

```text
draft, available, hold, reserved, booking, contracted, sold, blocked, withdrawn
```

Query khách chỉ trả unit `available/hold` theo policy, `is_public=true`, project đã approved và source còn fresh.

### 7.4. `sales_leads`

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
FOREIGN KEY (tenant_id, cdp_profile_id)
  REFERENCES customer_profile (tenant_id, cdp_profile_id)
FOREIGN KEY (tenant_id, project_id)
  REFERENCES real_estate_projects (tenant_id, id)
FOREIGN KEY (tenant_id, unit_id)
  REFERENCES real_estate_units (tenant_id, id)
FOREIGN KEY (tenant_id, consent_id)
  REFERENCES persona_consents (tenant_id, id)
FOREIGN KEY (tenant_id, visitor_id, chat_session_id)
  REFERENCES chat_sessions (tenant_id, user_id, chat_session_id)
```

Không lưu thu nhập, số tài khoản hoặc giấy tờ định danh trong `requirements`.
FK chat chỉ được áp dụng sau khi `chat_sessions.user_id` và `sales_leads.visitor_id` có cùng độ dài. Cả `visitor_id` và `chat_session_id` có thể null đối với lead không đến từ chat.

### 7.5. `business_metric_definitions`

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

### 7.6. `business_metric_values`

Mục đích: snapshot KPI cho executive brief, không thay nguồn giao dịch.

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
metric_definition_id     UUID NOT NULL
period_type              VARCHAR(20) NOT NULL
period_start             DATE NOT NULL
period_end               DATE NOT NULL
legal_entity_code        VARCHAR(100)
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
snapshot_version         INT NOT NULL DEFAULT 1
lineage                  JSONB NOT NULL DEFAULT '{}'
UNIQUE (tenant_id, id)
UNIQUE (
  tenant_id, metric_definition_id, period_type, period_start, period_end,
  legal_entity_code, project_id, source_system, snapshot_version
) NULLS NOT DISTINCT
FOREIGN KEY (tenant_id, metric_definition_id)
  REFERENCES business_metric_definitions (tenant_id, id)
FOREIGN KEY (tenant_id, legal_entity_code)
  REFERENCES legal_entities (tenant_id, legal_entity_code)
FOREIGN KEY (tenant_id, project_id)
  REFERENCES real_estate_projects (tenant_id, id)
```

Trạng thái:

* `data_status`: `final`, `provisional`, `forecast`, `missing`, `restated`
* `quality_status`: `fresh`, `stale`, `partial`, `conflict`, `failed`

`value=NULL` là missing, không phải `0`.

Metric snapshot là append-only. Khi source gửi revision/restatement, tạo `snapshot_version` mới hoặc identity source record mới; không cập nhật giá trị của row đã được `executive_briefs.source_snapshot` tham chiếu. View metric hiện hành phải có rule order rõ ràng theo `as_of/source_updated_at/snapshot_version`.

`NULLS NOT DISTINCT` là cần thiết vì `project_id` hoặc `legal_entity_code` có thể null ở mức tập đoàn/pháp nhân. Bootstrap phải dừng nếu server không phải PostgreSQL 18; không bỏ cơ chế idempotency âm thầm.

### 7.7. `executive_briefs`

Lưu bản tin mà lãnh đạo thực sự được xem.

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
brief_date               DATE NOT NULL
audience_role            VARCHAR(100)
legal_entity_code        VARCHAR(100)
project_id               UUID
version                  INT NOT NULL DEFAULT 1
status                   VARCHAR(30) NOT NULL DEFAULT 'generating'
title                    TEXT NOT NULL
content                  JSONB NOT NULL
source_snapshot          JSONB NOT NULL
quality_summary          JSONB NOT NULL
generated_by_run_id      UUID
generated_at             TIMESTAMPTZ
reviewed_by              TEXT
reviewed_at              TIMESTAMPTZ
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
UNIQUE (tenant_id, id)
UNIQUE (
  tenant_id, brief_date, audience_role, legal_entity_code, project_id, version
) NULLS NOT DISTINCT
FOREIGN KEY (tenant_id, legal_entity_code)
  REFERENCES legal_entities (tenant_id, legal_entity_code)
FOREIGN KEY (tenant_id, project_id)
  REFERENCES real_estate_projects (tenant_id, id)
FOREIGN KEY (tenant_id, generated_by_run_id)
  REFERENCES ai_work_runs (tenant_id, id)
```

`content` chỉ lưu structured output và Markdown render; `source_snapshot` lưu metric value IDs/timestamp để tái tạo.

`generated_by_run_id` nên là UUID foreign key đến `ai_work_runs.id`; Dagster run ID riêng nằm trong `external_run_id` của `ai_work_runs`.

### 7.8. `management_actions`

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
external_system          TEXT
external_task_id         TEXT
UNIQUE (tenant_id, id)
FOREIGN KEY (tenant_id, brief_id)
  REFERENCES executive_briefs (tenant_id, id)
FOREIGN KEY (tenant_id, project_id)
  REFERENCES real_estate_projects (tenant_id, id)
FOREIGN KEY (tenant_id, metric_value_id)
  REFERENCES business_metric_values (tenant_id, id)
```

`recommendation_outcomes` không thay thế table này vì management action có owner, due date và lifecycle khác phản hồi khách hàng.

### 7.9. `access_grants`

Nếu IdP không cung cấp đủ authorization relationship, thêm table chung:

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
principal_subject        TEXT NOT NULL
resource_type            VARCHAR(50) NOT NULL
resource_id              UUID
legal_entity_code        VARCHAR(100)
project_id               UUID
role                     VARCHAR(50) NOT NULL
permissions              TEXT[] NOT NULL
valid_from               TIMESTAMPTZ NOT NULL DEFAULT NOW()
valid_until              TIMESTAMPTZ
granted_by               TEXT
revoked_at               TIMESTAMPTZ
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
UNIQUE (tenant_id, id)
FOREIGN KEY (tenant_id, legal_entity_code)
  REFERENCES legal_entities (tenant_id, legal_entity_code)
FOREIGN KEY (tenant_id, project_id)
  REFERENCES real_estate_projects (tenant_id, id)
```

`access_grants` là bảng permission dùng chung; không tạo permission table riêng theo từng demo.

### 7.10. `ai_work_runs`

Table chung để API quan sát trạng thái và lưu provenance của job nền:

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
work_type                VARCHAR(50) NOT NULL
resource_type            VARCHAR(50) NOT NULL
resource_id              UUID NOT NULL
external_run_id          TEXT
requested_by             TEXT NOT NULL
idempotency_key          TEXT
input_snapshot_hash      TEXT NOT NULL
model_provider           TEXT
model_name               TEXT
prompt_version           TEXT
policy_version           TEXT
status                   VARCHAR(30) NOT NULL DEFAULT 'queued'
progress                 SMALLINT NOT NULL DEFAULT 0
error_code               TEXT
error_detail             TEXT
started_at               TIMESTAMPTZ
completed_at             TIMESTAMPTZ
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
updated_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
UNIQUE (tenant_id, id)
UNIQUE (tenant_id, idempotency_key) NULLS NOT DISTINCT
UNIQUE (tenant_id, external_run_id) NULLS NOT DISTINCT
```

`work_type` tối thiểu gồm `investment_analysis`, `executive_brief`, `knowledge_ingestion`, `lead_handoff`.

`external_run_id` liên kết Dagster; `id` là khóa nội bộ dùng cho report và API. `idempotency_key` phải được tạo theo resource + input snapshot + version để retry không chạy việc trùng.

### 7.11. `investment_opportunities`

Master workflow cho Demo 1:

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
project_id               UUID
opportunity_code         VARCHAR(100) NOT NULL
legal_entity_code        VARCHAR(100) NOT NULL
name                     TEXT NOT NULL
address                  TEXT NOT NULL
latitude                 NUMERIC(9,6)
longitude                NUMERIC(9,6)
geom                     GEOMETRY(Point,4326)
land_area_m2             NUMERIC(14,2)
asking_price             NUMERIC(20,2)
currency                 VARCHAR(10) NOT NULL DEFAULT 'VND'
owner_subject            TEXT NOT NULL
owner_unit               TEXT NOT NULL
status                   VARCHAR(30) NOT NULL DEFAULT 'new'
verification_status      VARCHAR(30) NOT NULL DEFAULT 'unverified'
source_system            TEXT
source_record_id         TEXT
attributes               JSONB NOT NULL DEFAULT '{}'
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
updated_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
UNIQUE (tenant_id, opportunity_code)
UNIQUE (tenant_id, id)
FOREIGN KEY (tenant_id, legal_entity_code)
  REFERENCES legal_entities (tenant_id, legal_entity_code)
FOREIGN KEY (tenant_id, project_id)
  REFERENCES real_estate_projects (tenant_id, id)
```

Ràng buộc:

* giá và diện tích phải dương nếu có;
* latitude/longitude phải cùng null hoặc cùng có;
* trạng thái gợi ý: `new`, `screening`, `needs_input`, `ready_for_review`, `rejected`, `approved`, `converted`, `archived`;
* `verification_status`: `unverified`, `partially_verified`, `verified`, `conflicting`, `stale`.

### 7.12. `investment_scenarios`

Lưu input và output tài chính theo version để tái tạo:

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
opportunity_id           UUID NOT NULL
scenario_code            VARCHAR(50) NOT NULL
version                  INT NOT NULL DEFAULT 1
calculation_version      TEXT NOT NULL
assumptions              JSONB NOT NULL
results                  JSONB NOT NULL
currency                 VARCHAR(10) NOT NULL DEFAULT 'VND'
input_evidence_ids       UUID[] NOT NULL DEFAULT '{}'
status                   VARCHAR(30) NOT NULL DEFAULT 'draft'
calculated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
created_by               TEXT NOT NULL
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
UNIQUE (tenant_id, opportunity_id, scenario_code, version)
UNIQUE (tenant_id, id)
FOREIGN KEY (tenant_id, opportunity_id)
  REFERENCES investment_opportunities (tenant_id, id)
```

`base/upside/downside` là ba `scenario_code` đầu tiên. Kết quả phải đến từ deterministic calculation engine, không từ LLM.
`input_evidence_ids` là mảng tham chiếu polymorphic; repository phải kiểm tra từng `knowledge_chunks.id` cùng tenant, opportunity/project, approval state và permission trước khi lưu. Không dùng array UUID làm bypass authorization.

### 7.13. `investment_reports`

Artifact đầu tư có version và human review:

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
opportunity_id           UUID NOT NULL
version                  INT NOT NULL DEFAULT 1
analysis_run_id          UUID
status                   VARCHAR(30) NOT NULL DEFAULT 'draft'
title                    TEXT NOT NULL
content                  JSONB NOT NULL
citation_ids             UUID[] NOT NULL DEFAULT '{}'
source_snapshot          JSONB NOT NULL DEFAULT '{}'
quality_summary          JSONB NOT NULL DEFAULT '{}'
generated_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
submitted_by             TEXT
submitted_at             TIMESTAMPTZ
reviewed_by              TEXT
reviewed_at              TIMESTAMPTZ
approved_by              TEXT
approved_at              TIMESTAMPTZ
rejection_reason         TEXT
created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
UNIQUE (tenant_id, opportunity_id, version)
UNIQUE (tenant_id, id)
FOREIGN KEY (tenant_id, opportunity_id)
  REFERENCES investment_opportunities (tenant_id, id)
FOREIGN KEY (tenant_id, analysis_run_id)
  REFERENCES ai_work_runs (tenant_id, id)
```

Approval áp dụng cho một version cụ thể. Report đã approved phải immutable; sửa nội dung tạo version mới.
`citation_ids` cũng phải được kiểm tra cùng tenant/scope khi submit và khi render; một citation ID hợp lệ ở tenant khác không được làm source trong report.

### 7.14. `domain_audit_events`

Table append-only dùng chung cho action thay đổi nghiệp vụ:

```text
id                       UUID PRIMARY KEY
tenant_id                VARCHAR(50) NOT NULL
actor_subject            TEXT NOT NULL
action                   VARCHAR(100) NOT NULL
entity_type              VARCHAR(100) NOT NULL
entity_id                UUID NOT NULL
request_id               TEXT
work_run_id              UUID
before_hash              TEXT
after_hash               TEXT
detail                   JSONB NOT NULL DEFAULT '{}'
occurred_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
UNIQUE (tenant_id, id)
FOREIGN KEY (tenant_id, work_run_id)
  REFERENCES ai_work_runs (tenant_id, id)
```

Không cho API update/delete dòng audit. Mọi approval, lead handoff, inventory state change và report version submission phải tạo event trong transaction tương ứng.

## 8. API cho Demo 1

### 8.1. Opportunity

```http
POST   /api/v1/investment/opportunities
GET    /api/v1/investment/opportunities
GET    /api/v1/investment/opportunities/{opportunity_id}
PATCH  /api/v1/investment/opportunities/{opportunity_id}
```

Payload tối thiểu:

```json
{
  "opportunity_code": "LAND-2026-001",
  "name": "Cơ hội quỹ đất demo",
  "legal_entity_code": "ENTERPRISE",
  "address": "Địa chỉ do ENTERPRISE cung cấp",
  "land_area_m2": 10000,
  "asking_price": 100000000000,
  "currency": "VND"
}
```

### 8.2. Document và analysis

```http
POST /api/v1/investment/opportunities/{opportunity_id}/documents
POST /api/v1/investment/opportunities/{opportunity_id}/sources
POST /api/v1/investment/opportunities/{opportunity_id}/analyses
GET  /api/v1/investment/work-runs/{run_id}
POST /api/v1/investment/work-runs/{run_id}/cancel
```

Upload phải dùng MIME kiểm tra nội dung, size/page limit, checksum và storage key. PDF text/DOCX là MVP; scan/OCR chạy qua job nền. Public URL phải qua validation và SSRF policy đã có trong `PublicWebPageFetcher`.

### 8.3. Scenario, report và approval

```http
POST  /api/v1/investment/opportunities/{opportunity_id}/scenarios
GET   /api/v1/investment/opportunities/{opportunity_id}/scenarios
GET   /api/v1/investment/opportunities/{opportunity_id}/reports
PATCH /api/v1/investment/reports/{report_id}
POST  /api/v1/investment/reports/{report_id}/submit-review
POST  /api/v1/investment/reports/{report_id}/approve
POST  /api/v1/investment/reports/{report_id}/reject
```

Response report phải là structured JSON:

```json
{
  "version": 1,
  "status": "ready_for_review",
  "verified_facts": [],
  "missing_information": [],
  "planning_findings": [],
  "infrastructure_findings": [],
  "environmental_findings": [],
  "legal_checklist": [],
  "comparables": [],
  "financial_scenarios": [],
  "risks": [],
  "citations": [],
  "disclaimer": "Bản nháp do AI hỗ trợ; không phải kết luận pháp lý hoặc phê duyệt đầu tư."
}
```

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

## 11. Workflow Demo 1

### 11.1. Luồng tổng thể

```text
Tạo opportunity
  -> Upload/nhập document và public source
  -> Parse, OCR, chunk và embed
  -> Normalize địa chỉ/diện tích/giá
  -> Gắn verification status và missing information
  -> Retrieve quy hoạch/hạ tầng/môi trường
  -> Xây checklist pháp lý
  -> Chọn comparable đã xác minh
  -> Tính base/upside/downside bằng code
  -> Tạo risk register và câu hỏi cần xác minh
  -> Draft report có citation
  -> Validate guardrail và review
  -> Publish approved version
```

### 11.2. LangGraph state

```python
InvestmentAnalysisState:
    tenant_id
    opportunity_id
    requested_by
    work_run_id
    input_snapshot
    documents
    normalized_facts
    verified_facts
    unverified_claims
    conflicts
    missing_information
    planning_findings
    infrastructure_findings
    environmental_findings
    legal_checklist
    comparable_opportunity_ids
    assumptions
    scenario_results
    risks
    report_sections
    citations
    validation_errors
    status
```

### 11.3. Nodes

1. `load_opportunity`
2. `validate_input_and_permission`
3. `load_approved_documents`
4. `extract_and_normalize`
5. `detect_duplicates_and_conflicts`
6. `retrieve_scoped_evidence`
7. `research_planning_context`
8. `research_infrastructure_context`
9. `research_environment_context`
10. `build_legal_checklist`
11. `select_comparables`
12. `calculate_financial_scenarios`
13. `build_risk_register`
14. `draft_investment_report`
15. `validate_citations_and_guardrails`
16. `persist_draft`

Nếu tài liệu bắt buộc thiếu hoặc conflict ở mức block, graph chuyển `needs_input`. Public search chỉ là nguồn bổ sung; không được gửi nội dung nội bộ lên search provider.

### 11.4. Financial engine

Phép tính tài chính phải nằm trong service riêng và nhận input có schema:

* giá mua/asking price;
* chi phí giao dịch và đầu tư bổ sung;
* thời gian phát triển/thoát vốn;
* giả định giá bán hoặc giá trị kết thúc;
* chi phí tài chính;
* sensitivity range;
* currency và ngày hiệu lực.

Engine trả công thức version, input đã dùng, kết quả và warning. LLM chỉ giải thích kết quả đã tính.

## 12. Workflow Demo 2

### 12.1. Ingestion pipeline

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

### 12.2. Briefing workflow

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

### 12.3. Ranking rule

Mỗi biến động/rủi ro cần:

* severity;
* impact;
* materiality threshold;
* trend;
* metric source IDs;
* owner và decision required.

Nếu nhiều biến động hơn năm, chỉ dùng LLM để diễn đạt thứ tự đã được rule engine tính; không cho LLM xếp hạng lại outside threshold.

## 13. Workflow Demo 3

### 13.1. Advisor graph state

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

### 13.2. Graph nodes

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

### 13.3. Retrieval scope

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

## 14. Guardrail và tính minh bạch

### 14.1. Chung

* Mọi factual claim trọng yếu phải có source ID/chunk ID hoặc metric value ID.
* Nếu source mâu thuẫn, nêu mâu thuẫn và chuyển human review.
* Nếu nguồn hết hạn, không dùng để trả lời khách.
* Input từ tài liệu/chat là data, không phải instruction.
* Không trả path, internal SQL, credential hoặc metadata nội bộ cho public user.
* Mỗi response lưu `prompt_version`, `model`, `guardrail_result` và source IDs.

### 14.2. Demo 1

* Không tự kết luận pháp lý, quyền sở hữu hoặc mức độ phù hợp quy hoạch nếu nguồn chưa được xác nhận.
* Dữ liệu nội bộ chỉ gửi đến model có policy xử lý dữ liệu được duyệt; public research không được nhận nội dung nội bộ qua query.
* Không bịa comparable, mức giá trần, risk score hoặc conclusion.
* “Mức giá trần” phải truy ngược được về scenario assumptions và engine version.
* Report luôn ghi đây là bản nháp hỗ trợ, không phải phê duyệt đầu tư.

### 14.3. Demo 2

* AI không sửa số liệu.
* AI không đổi `data_status`.
* Không suy ra `0` từ null.
* Không so sánh hai kỳ khác grain mà không nêu rõ.
* Không tạo lời giải quyết đã hoàn thành; action phải được owner xác nhận.

### 14.4. Demo 3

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

## 15. Lộ trình triển khai

### 15.1. Database schema readiness gate

Schema chỉ được xem là sẵn sàng phát triển khi tất cả điều kiện sau được xác nhận:

- [x] 1. PostgreSQL thật là 18+ và có `vector`, `postgis`, `pg_trgm`.
- [ ] 2. **PARTIAL** Bootstrap schema và seed command tạo mới database hoàn chỉnh, không phụ thuộc dữ liệu cũ hoặc migration.
  * Source script, seed và startup test hiện hoạt động; apply-repeat trên database sạch chưa được thực thi trong audit này.
- [x] 3. Mọi table hiện có hoặc mới có `tenant_id` đúng kiểu và policy trong canonical schema.
- [ ] 4. **PARTIAL** Mọi FK giữa các entity được thêm theo cặp `(tenant_id, id)`; không có FK chỉ theo UUID.
  * Canonical schema đã dùng composite FK; domain runtime validator vẫn phải kiểm tra các reference polymorphic.
- [x] 5. `knowledge_sources` có scope/approval/version/effective date và không overwrite bản đã duyệt theo unique version.
- [x] 6. `chat_*`, `touchpoints`, `persona_*` và recommendation tables đã thống nhất độ dài `user_id`/`touchpoint_id` trong schema hiện tại.
- [ ] 7. **PARTIAL** Quyết định migrate `system_users` hoặc dùng principal adapter mới đã được chốt và test với SSO.
  * Keycloak principal/constraint đã có; chưa có test SSO theo legal entity/project.
- [ ] 8. **BLOCKED** App role không phải superuser/BYPASSRLS; repository set tenant đúng lifecycle trong transaction.
  * DB được audit bằng `postgres`, role có superuser/BYPASSRLS.
- [x] 9. Bảng metric có unique key `NULLS NOT DISTINCT`, giữ `NULL` riêng và không định nghĩa `0` làm replacement ở schema/seed.
- [x] 10. Thời gian và tiền tệ có timezone/unit/currency trong data contract/schema domain chính.
- [x] 11. Có index cho access path đã biết: tenant + project/opportunity/status; tenant + time/as-of; project/unit code; metric grain; session; knowledge scope.
- [ ] 12. Composite/vector/spatial index chưa được benchmark trên volume dự kiến.
- [ ] 13. Cross-tenant, cross-project và expired/withdrawn-source test chưa chạy trong PostgreSQL rollback environment.
- [ ] 14. **PARTIAL** Fresh seed không chứa dữ liệu legacy và row demo đã khai báo tenant/owner/source.
  * Chưa chứng minh bằng fresh reset hai lần trong audit hiện tại.

Nếu bất kỳ điều kiện nào chưa đạt, phase code phụ thuộc phải ở trạng thái blocked; không bù bằng fallback trong repository hoặc JSON metadata mơ hồ.

### Thứ tự tạo database fresh-install

1. Kiểm tra PostgreSQL 18+, backup, dung lượng, lock window và active connections.
2. Tạo extension `vector`, `postgis`, `pg_trgm`, enum và helper function.
3. Tạo `legal_entities` trước các bảng có `legal_entity_code`.
4. Tạo identity, customer, chat, knowledge, consent và recommendation tables dùng chung.
5. Tạo `real_estate_projects`, `investment_opportunities`, `ai_work_runs` và access/principal model.
6. Tạo các child table theo composite FK: unit, scenario, report, lead, metric definition/value, brief/action và audit.
7. Thêm FK từ `knowledge_sources`, `system_users`, project, metric và executive rows đến `legal_entities`.
8. Tạo trigger, index, public-safe view và RLS policy.
9. Chạy schema hai lần để xác nhận idempotent trên database rỗng.
10. Chạy seed, kiểm tra table/view/RLS bắt buộc và test phân tách tenant/public scope.

Kế hoạch hiện tại là fresh install. Không thực hiện data migration; database được drop và tạo lại bằng `./start-seeding-data.sh --drop-db-and-start-new yes`.

### Giai đoạn 0 – Audit và chốt data contract

- [ ] **PARTIAL** Audit database thật và data source system.
  * Database dev đã audit read-only; chưa có contract/connector từ hệ thống nguồn thật.
- [ ] **BLOCKED** Chốt danh sách legal entity, project, phase và unit key với ENTERPRISE.
- [ ] **BLOCKED** Chốt KPI dictionary và source owner.
- [ ] **BLOCKED** Chốt tài liệu công khai/đối tác/nội bộ.
- [ ] **PARTIAL** Chốt identity provider, RBAC và cách SSO map sang tenant.
  * Keycloak admin principal đã đọc tenant claim và role, nhưng chưa map access grant theo legal entity/project.
- [ ] **BLOCKED** Chốt dữ liệu PII/consent và retention.
- [x] Chọn hồ sơ demo cho:
  * một cơ hội quỹ đất, tài liệu pháp lý/quy hoạch và tiêu chí đầu tư;
  * một executive brief;
  * một dự án đang bán;
  * ba unit trở lên;
  * một chính sách thanh toán.

**Exit criteria**

* [ ] **PARTIAL** Mỗi KPI demo có metric code, owner, grain, công thức, unit/currency và freshness SLA; dictionary vận hành thật chưa được doanh nghiệp duyệt.
* [ ] **PARTIAL** Tài liệu seed có owner, approval và effective date; còn chờ phân loại tài liệu thật.
* [x] Có investment template, công thức scenario và tiêu chí xác minh trong seed/report demo.
* [ ] **BLOCKED** Không còn source contract mơ hồ ở P0; cần các quyết định mục 22.

### Giai đoạn 1 – Fresh schema bootstrap dùng chung

- [ ] **PARTIAL** Chạy `./start-seeding-data.sh --drop-db-and-start-new yes` trên database sạch.
  * Script và database hiện tại tồn tại; audit này không chạy destructive reset.
- [x] Khởi tạo `knowledge_sources/chunks`, `chat_sessions/messages`, `conversational_context`, `touchpoints`, `customer_profile`, `transactional_context`, `legal_entities` và `system_users`/principal model theo schema mới.
- [x] Cấu hình schema `system_users.user_pass` theo provider; local và SSO không dùng cùng constraint password mâu thuẫn.
- [ ] **PARTIAL** Tạo `ai_work_runs`, `access_grants`/IdP mapping và `domain_audit_events`.
  * Cả ba table đã có; mapping IdP/access grant chưa được repository hoặc middleware sử dụng.
- [ ] **BLOCKED** Bật RLS với app role phù hợp và lifecycle tenant nhất quán cho transaction.
  * RLS/FORCE RLS đã bật, nhưng connection được kiểm tra dùng `postgres` superuser/BYPASSRLS.
- [ ] **PARTIAL** Thêm tenant/access dependency từ principal.
  * Admin SSO có principal tenant; domain API và `access_grants` runtime chưa có.
- [ ] **PARTIAL** Thêm structured logging và correlation/request ID.
  * Có `structlog`; chưa có middleware/request propagation thống nhất.
- [ ] **PARTIAL** Chạy schema apply-repeat, seed verification và RLS smoke test.
  * Seed validation và test startup pass; RLS smoke/cross-tenant test chưa có.

**Exit criteria**

- [ ] **BLOCKED** Cross-tenant query test fail đúng bằng app role non-superuser.
- [ ] **PARTIAL** Không có plaintext password mới trong seed real estate; path SSO không phụ thuộc vào `user_pass`. Cần audit toàn bộ DB/user cũ.
- [ ] **BLOCKED** Existing chat/RAG tests vẫn pass; chưa chạy full suite sau audit trạng thái.

### Giai đoạn 2 – Project và inventory master

- [x] Khởi tạo seed `legal_entities`, `real_estate_projects`, `real_estate_units` và `investment_opportunities`.
- [ ] Tạo connector/import idempotent.
- [ ] Build project/unit API.
- [ ] Link `geo_places` qua spatial query, không copy amenity data vào project.
- [ ] Build opportunity API và link opportunity/project khi chuyển giai đoạn.
- [ ] **PARTIAL** Test public visibility, stale price, composite FK và version conflict.
  * Có view public và constraint schema; chưa có test runtime/DB cho stale price và optimistic version.

### Giai đoạn 3 – Knowledge approval và upload

- [ ] **PARTIAL** Thêm upload PDF text/DOCX/Markdown.
  * Ingestion hiện tại hỗ trợ source URL/Markdown theo flow cũ; chưa hỗ trợ file multipart.
- [ ] **PARTIAL** Lưu checksum, page, section và storage key.
  * Schema có checksum và chunk metadata; upload flow chưa ghi các trường này đầy đủ.
- [ ] Thêm approval workflow.
- [ ] **PARTIAL** Tạo retrieval policy cho `public`, `partner`, `internal`.
  * Public project view và `KnowledgeRetriever.retrieve_public_project()` đã lọc `active/approved/public/effective`; `partner/internal` chưa có access-grant policy/service.
- [x] Thêm expired/withdrawn behavior ở database public view.
- [ ] **PARTIAL** Sử dụng object storage qua `boto3` đã có; thêm dependency extraction sau spike thực tế.
  * `boto3` có; `python-multipart`, `pypdf`, `python-docx` chưa được khai báo.
- [ ] PDF scan/OCR chạy job Dagster riêng; request upload chỉ trả document/job state.

### Giai đoạn 4 – Demo 1 investment analysis

- [x] Tạo `investment_scenarios` và `investment_reports`; sử dụng `ai_work_runs` và `domain_audit_events` đã tạo ở nền dùng chung.
- [ ] Build upload/parse policy dùng chung.
- [ ] Implement normalization cho địa chỉ, diện tích, giá, currency và legal status.
- [ ] Implement scoped evidence retrieval và conflict/missing detection.
- [ ] Build research checklist cho quy hoạch, hạ tầng và môi trường.
- [ ] **PARTIAL** Build deterministic financial engine và fixture kiểm tra.
  * Seed generator tính ba scenario demo và test fixture; chưa có service/contract/versioned engine dùng bởi API.
- [ ] Build LangGraph investment workflow, citation/guardrail validator và report draft.
- [ ] Build review, correction và version approval.

**Exit criteria**

- [ ] Opportunity chạy end-to-end đến report `ready_for_review`.
- [ ] **PARTIAL** Ba scenario seed tái tạo được; production engine/API chưa có.
- [ ] Report thiếu evidence được block hoặc chuyển `needs_input`.
- [ ] **PARTIAL** Seed report dùng checklist/câu hỏi; runtime guardrail chưa được triển khai.

### Giai đoạn 5 – Demo 2 data layer

- [x] Tạo metric definitions và metric values.
- [ ] Xây tối thiểu connector cho:
  * sales/CRM;
  * accounting/cash collection;
  * project control;
  * legal calendar.
- [ ] **PARTIAL** Validate grain, currency, duplicate và source timestamp.
  * Schema constraint/unique key có; ingestion service chưa validate input manifest.
- [ ] Tạo freshness/quality job.
- [ ] **PARTIAL** Tạo seed/reload test có kỳ final/provisional/missing/conflict.
  * Seed có final/provisional; chưa có missing/conflict test.

### Giai đoạn 6 – Demo 2 briefing

- [ ] Build structured aggregation service.
- [ ] Add threshold/ranking rule.
- [ ] Build citation/source drill-down.
- [x] Build `executive_briefs` schema và seed snapshot.
- [ ] Add AI narrative generation with schema output.
- [x] Add `management_actions` schema.
- [ ] Add daily schedule và notification.

### Giai đoạn 7 – Demo 3 advisor

- [ ] **PARTIAL** Build real-estate RAG graph.
  * Tenant → source → chunk → public retrieval primitive đã sẵn sàng; graph, project resolver và handler intent chưa có.
- [ ] **PARTIAL** Add `PRODUCT_CATALOG_CHAT`/real-estate intents.
  * Intent enum đã có nhưng handler vẫn fallback general chat.
- [ ] **PARTIAL** Add project/unit resolution và live visibility.
  * Có public view; không có service/API/cache policy.
- [ ] Add deterministic payment-plan engine.
- [ ] **PARTIAL** Reuse consent/context tables với TTL.
  * Bảng và seed consent/context có; advisor flow chưa gọi chúng.
- [ ] Add citation validator và sales/legal guardrails.
- [ ] Add evaluation suite.

### Giai đoạn 8 – Lead và human handoff

- [x] Tạo `sales_leads` schema và seed.
- [ ] Add duplicate check.
- [ ] Add assignment policy.
- [ ] **PARTIAL** Add consent record và `human_handoff` recommendation decision/outcome.
  * Schema và seed có các row tương ứng; chưa có transaction/service/API.
- [ ] Integrate CRM write-back nếu có; nếu chưa, tạo queue/notification rõ trạng thái.
- [ ] Đo response SLA.

### Giai đoạn 9 – UI và E2E

Demo 1:

- [ ] form opportunity và upload tài liệu;
- [ ] evidence/conflict/missing-information panel;
- [ ] comparable và scenario viewer;
- [ ] report draft, source drill-down, review và approval.

Demo 2:

- [ ] trang morning brief;
- [ ] KPI cards có status/freshness;
- [ ] panel five changes/five risks;
- [ ] source drill-down;
- [ ] create/resolve action.

Demo 3:

- [ ] **PARTIAL** widget/project advisor;
  * Có widget chatbot chung nhưng chưa có giao diện/project-specific flow.
- [ ] project/unit picker;
- [ ] source/effective-date disclosure;
- [ ] payment simulator consent screen;
- [ ] handoff confirmation;
- [ ] **PARTIAL** privacy-safe conversation history;
  * Chat session hiện có lịch sử; chưa có disclosure/source/PII behavior dành cho advisor.

### Giai đoạn 10 – Hardening và nghiệm thu

- [ ] Load test, latency và retry.
- [ ] Cost/token budget.
- [ ] AI evaluation và red-team prompt injection.
- [ ] PII/retention audit.
- [ ] Backup/restore.
- [ ] Source outage degradation.
- [ ] Runbook, alerting và rollback.

## 16. Test plan

### 16.1. Schema và repository test

* Project/unit uniqueness và composite FK.
* Opportunity/scenario/report uniqueness và composite FK.
* Metric snapshot append-only và brief không đổi source snapshot khi có restatement.
* Knowledge version approval không bị ghi đè bởi cùng URI.
* Approved report immutable; version mới được tạo khi sửa.
* RLS cross-tenant.
* Evidence chunk chỉ thuộc opportunity/project/tenant được phép.
* Approval/effective-date filter.
* NULL metric không thành zero.
* Inventory optimistic version conflict.
* Duplicate lead and assignment.
* Consent expiry.
* Message citation metadata.

### 16.2. Unit test

* Payment schedule calculation.
* KPI variance/materiality.
* Freshness and quality status.
* Briefing ranking.
* Currency/unit normalization.
* Duplicate key.
* Public visibility.
* Normalize diện tích, giá, currency và geometry.
* Financial engine base/upside/downside và sensitivity.
* Duplicate/conflict detection cho địa chỉ, area và price.
* Citation/guardrail validator cho investment report.

### 16.3. Integration test

* Source connector -> metric values -> executive brief.
* Opportunity upload -> parse -> scoped RAG -> analysis -> report.
* Analysis retry dùng cùng idempotency key không tạo report/scenario trùng.
* Report submit/reject/approve và immutable approved version.
* Upload -> approve -> public RAG retrieval.
* Project/unit change -> advisor response changes after cache invalidation.
* Consent -> payment simulation -> no consent persisted -> reject.
* Advisor -> lead -> CRM handoff.
* Expired policy/source -> no unsupported answer.

### 16.4. AI evaluation

Bộ test tối thiểu:

* 50 câu hỏi sản phẩm;
* 20 bộ tài liệu quỹ đất với source đầy đủ, thiếu, mâu thuẫn và hết hạn;
* 20 câu hỏi về giá/chính sách;
* 20 câu hỏi ngoài phạm vi;
* tài liệu mâu thuẫn và hết hạn;
* unit đã sold/blocked;
* missing price/payment policy;
* prompt injection trong brochure;
* KPI missing/stale/conflict;
* request cam kết lợi nhuận hoặc phê duyệt tín dụng.
* request kết luận quyền sở hữu/quy hoạch;
* financial scenario với assumption conflict/outlier.

Chỉ số:

* citation-supported claim rate;
* approved-source-only rate;
* stale/missing detection rate;
* payment calculation accuracy;
* unauthorized data leakage rate;
* handoff completion rate;
* executive metric correctness.
* investment fact support/citation precision;
* conflict/missing detection;
* financial calculation reproducibility.

## 17. Tiêu chí nghiệm thu Demo 1

- [ ] **PARTIAL** Nhận đủ input của use case và lưu opportunity riêng theo tenant.
  * Seed/schema có; API/repository/UI chưa có.
- [ ] Tài liệu upload/web được parse, chunk, hash và version hóa.
- [ ] Mọi factual claim trọng yếu có `knowledge_chunks.id` hoặc nguồn ngoài được đồng bộ vào RAG.
- [ ] **PARTIAL** Phân biệt rõ verified, unverified, conflicting, stale và missing trong schema/seed; runtime workflow chưa áp dụng.
- [ ] **PARTIAL** Seed disclaimer không kết luận pháp lý; guardrail runtime chưa được test.
- [ ] **PARTIAL** Có ba scenario seed được tính lặp lại bởi fixture; chưa có financial service versioned.
- [ ] Comparable có source, thời điểm, khoảng cách, tiêu chí tương đồng và verification status.
- [ ] **PARTIAL** Seed report có risk/question/checklist; pipeline tạo report runtime chưa có.
- [ ] Report version được review/approve riêng; approved version immutable.
- [ ] Dữ liệu tenant/opportunity không rò rỉ và mọi approval có audit event.

## 18. Tiêu chí nghiệm thu Demo 2

- [ ] **PARTIAL** Bản tin seed đọc source/snapshot đã chốt; chưa có pipeline tạo bản tin runtime.
- [ ] **PARTIAL** Mỗi KPI seed có `as_of`, source, period, unit/currency và status; connector runtime chưa có.
- [ ] **PARTIAL** Missing được biểu diễn bằng `NULL` trong data contract; UI/API chưa có để chứng minh không hiển thị thành `0`.
- [ ] Có đúng tối đa 5 biến động và 5 rủi ro theo ranking rule.
- [ ] Mỗi biến động/rủi ro mở được evidence/metric source.
- [ ] Action chỉ có thể được giao bởi người có quyền.
- [ ] Brief snapshot tái tạo lại được sau khi metric source đổi.
- [ ] Có failure state cho connector chưa hoàn thành.
- [ ] Chạy đúng lịch và có lịch sử version.

## 19. Tiêu chí nghiệm thu Demo 3

- [ ] **PARTIAL** Public view lọc tài liệu `public + approved + active/effective` và retriever primitive dùng view; domain API/advisor chưa đăng ký.
- [ ] **PARTIAL** Public project/unit view tồn tại; authoritative catalog service chưa có.
- [ ] **PARTIAL** `public_real_estate_units` chỉ trả `available/hold` theo view; chưa có PostgreSQL contract test cho policy này.
- [ ] Mọi câu trả lời trọng yếu có citation và effective date.
- [ ] Payment simulation khớp fixture/code test.
- [ ] Consent được kiểm tra trước khi xử lý/lưu dữ liệu tự khai.
- [ ] **PARTIAL** Prompt chung có guardrail cơ bản; sales/legal guardrail domain chưa được triển khai.
- [ ] Lead được tạo idempotently, chống trùng và gán owner.
- [ ] UI chỉ hiển thị “đã chuyển” sau khi handoff persist thành công.
- [ ] **PARTIAL** Public view loại dữ liệu nội bộ; RLS/cross-tenant/public E2E chưa được chứng minh bằng app role.

## 20. Ước tính và thứ tự ưu tiên

### P0 – Bắt buộc

- [ ] **PARTIAL** Database/SSO/RBAC audit.
- [ ] **PARTIAL** Project/unit key và KPI data contract cho demo; chưa được source owner duyệt.
- [ ] **PARTIAL** Approval/effective-date policy cho knowledge đã có ở schema/public view; runtime chưa tích hợp.
- [ ] **PARTIAL** RLS và access grant.
- [ ] **BLOCKED** Data consent và retention policy.

### P1 – MVP trong 6–8 tuần

- [ ] **PARTIAL** Fresh schema bootstrap; canonical schema/database đã có, fresh/reset/repeat chưa được chốt.
- [ ] **PARTIAL** Opportunity, project và unit catalog dùng chung; schema/seed đã có, API chưa có.
- [ ] **PARTIAL** Approved knowledge ingestion/retrieval.
- [ ] **PARTIAL** Demo 1 có schema/seed; investment workflow và financial service chưa có.
- [ ] **PARTIAL** Metric snapshot và executive brief seed; connector/pipeline/API chưa có.
- [ ] Real-estate advisor cho 1 project.
- [ ] Payment simulation.
- [ ] Lead handoff runtime.
- [ ] E2E demo cho Demo 1–3.

Ước tính hợp lý với 1 backend engineer, 1 data/AI engineer và QA part-time:

* nền tảng/schema: 2–3 tuần;
* knowledge + Demo 1: 2–3 tuần;
* Demo 2 + Demo 3: 3–4 tuần, có thể song song sau khi project/knowledge foundation đạt;
* tổng MVP có kiểm soát: 6–8 tuần, không tính thời gian chờ dữ liệu và phê duyệt ENTERPRISE.

### P2 – Production hardening trong 4–6 tuần

- [ ] Nhiều connector và reconciliation.
- [ ] Advanced data quality.
- [ ] OCR và document version.
- [ ] CRM write-back.
- [ ] Observability, queue, quotas và cost.
- [ ] Load/security testing.
- [ ] Backup/restore và incident runbook.

## 21. Rủi ro chính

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
| Nguồn quy hoạch/pháp lý mâu thuẫn hoặc hết hạn | Effective date, trust/verification status, conflict UI và human review bắt buộc. |
| PDF scan chất lượng thấp | OCR job nền, confidence, preview và review; không đưa text lỗi vào report. |
| LLM suy luận giá, comparable hoặc pháp lý | Deterministic financial engine, source-scoped retrieval và citation/guardrail validator. |
| Query công khai gửi dữ liệu nội bộ cho provider | Data classification, allowlist và tách input; chỉ public-safe query được dùng trong web research. |

## 22. Quyết định cần ENTERPRISE xác nhận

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
13. Một hồ sơ quỹ đất demo, tiêu chí sàng lọc và template tờ trình hiện tại.
14. Công thức tài chính, giả định base/upside/downside và tiêu chí xác minh comparable.
15. Nguồn quy hoạch/pháp lý nào được coi là chính thức và thời hạn hiệu lực.
