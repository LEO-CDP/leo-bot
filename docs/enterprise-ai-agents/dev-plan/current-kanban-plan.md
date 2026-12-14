# LEO BOT — Kanban Plan triển khai Enterprise AI

**Cập nhật:** 2026-12-12
**Phương pháp:** Kanban  
**Nguồn:** yêu cầu khách hàng trong khảo sát trước đây, tài liệu
`docs/enterprise-ai-agents/*`, source code và test hiện có trong repository.  
**Quy ước:** `Done` nghĩa là đã có implementation evidence và test liên quan;
không đồng nghĩa đã production-ready nếu card hardening còn mở.
**Audit evidence:** source review ngày 2026-12-12; full automated suite:
**626 passed, 9 skipped**. Ngoài full suite, live PostgreSQL RLS test chạy với
role ứng dụng và đạt **5 passed**. Đây
không phải full production test hoặc security certification.

## 0. Board navigation và tổng quan

### 0.1 Table of Contents

1. [Goal và phạm vi nghiệm thu](#1-goal-và-phạm-vi-nghiệm-thu)
2. [Chính sách Kanban](#2-chính-sách-kanban)
3. [Kanban snapshot — năng lực hiện có](#3-kanban-snapshot--năng-lực-hiện-có)
4. [P0 backlog — release gate](#4-p0-backlog--release-gate)
5. [P1 backlog — năng lực sản xuất](#5-p1-backlog--năng-lực-sản-xuất)
6. [P2 backlog — tăng giá trị nghiệp vụ](#6-p2-backlog--tăng-giá-trị-nghiệp-vụ)
7. [GitHub Project issue catalogue](#7-github-project-issue-catalogue)
8. [Backlog chờ quyết định / blocked](#8-backlog-chờ-quyết-định--blocked)
9. [Delivery waves đề xuất](#9-delivery-waves-đề-xuất)
10. [Recommended pull order](#10-recommended-pull-order)
11. [AWS operating-cost estimation model](#11-aws-operating-cost-estimation-model)
12. [Báo cáo trạng thái cho stakeholder](#12-báo-cáo-trạng-thái-cho-stakeholder)

### 0.2 Kanban treemap

Số trong treemap là số card, không phải story point. Board hiện có 15 năng lực
và 3 security release gates đã có implementation evidence, 36 active issue
cards và 9 decision cards.

```mermaid
treemap-beta
  "Implemented / evidence available"
    "Current capabilities": 15
    "Security release gates": 3
  "Active delivery"
    "Blocked": 26
    "Ready": 0
    "Backlog / gated": 10
  "Decision required"
    "Client / architecture decisions": 9
```

Diễn giải nhanh:

- **Blocked 26:** card bị khóa trực tiếp bởi client/architecture/infrastructure
  decision hoặc dependency mang external blocker.
- **Ready 0:** các security cards SEC-01 đến SEC-03 đã hoàn thành; card tiếp
  theo phụ thuộc decision hoặc infrastructure gate.
- **Backlog / gated 10:** card đã đủ scope cơ bản nhưng dependency nội bộ chưa
  hoàn thành, gồm `OPS-03`, `VER-05`, `DATA-02`, `QA-01`, `ING-03`, `GPT-02`,
  `RUN-01`, `WORK-01`, `UX-01`, `TEST-01`.
- **Current capabilities 15:** chỉ chứng minh module/test hiện có; production
  hardening vẫn có thể được theo dõi bởi các active card khác.

## 1. Goal và phạm vi nghiệm thu

Trong 3–6 tháng, LEO BOT phải trở thành nền tảng AI nội bộ có thể triển khai
on-premise cho 20–50 người dùng, hỗ trợ 30–50 người dùng đồng thời và đáp ứng
các yêu cầu sau:

- Kho tri thức 1–5 TB, cập nhật gần thời gian thực, mục tiêu 100–1.000
  tài liệu/ngày.
- Nguồn PDF, Word, Excel, PowerPoint, hình ảnh/scan, database, CRM/ERP, hợp đồng,
  hồ sơ pháp lý, dự án, bản đồ và tài liệu kỹ thuật.
- Phân quyền theo phòng ban, pháp nhân, dự án và resource; chỉ dữ liệu được cấp
  quyền mới được gửi vào ngữ cảnh AI.
- Hỏi đáp nội bộ, tóm tắt tài liệu/hợp đồng, phân tích dữ liệu, soạn báo cáo,
  AI Agent cho quy trình, tạo hình ảnh và hỗ trợ các phòng ban.
- Data gốc nằm trong hạ tầng doanh nghiệp; truy vấn qua API Gateway khi tích hợp
  ChatGPT.
- Có audit, citation, version, kiểm soát chi phí trong ngân sách 30–50 triệu
  VNĐ/tháng.
- ChatGPT chỉ được truy cập bởi người được cấp quyền; không gửi tài liệu gốc hoặc
  dữ liệu nhạy cảm ngoài phạm vi cần thiết.
- Zalo OA không nằm trong phạm vi hiện tại.

### 1.1 Client requirement coverage

| Client requirement | Current evidence | Delivery card(s) |
|---|---|---|
| 20–50 users / 30–50 concurrent | Chat, Redis session/rate limit hiện có; chưa load-test | SCALE-01, RUN-01, QA-01 |
| 1–5 TB và 100–1.000 docs/day | Có chunk/embed/Dagster; chưa benchmark target | ING-03, SCALE-01, COST-01 |
| PDF/DOCX/XLSX/PPTX/TXT/MD | Đã ingest text-extractable files | CUR-06, VER-05 |
| Scan/image/technical drawing/OCR | Chưa có OCR model | ING-04, ING-05 |
| PostgreSQL/MySQL/SQL Server, CRM/ERP | Chưa có connector enterprise | ING-01, ING-02 |
| Department/legal-entity/project RBAC | Có role matrix và scoped `access_grants` policy; cần verification production | VER-02 |
| Internal RAG, summary, report drafting | Có RAG/enterprise chat; report copilot chưa hoàn chỉnh | VER-05, DOC-01 |
| Sales, marketing, customer service | Có profile/survey/dashboard nền tảng | SALES-01, MKT-01, GPT-01 |
| Investment, legal and valuation | Có opportunity schema/workspace; workflow/engine chưa production | INV-01, LAW-01, KPI-01 |
| Project, finance and accounting KPI | Có KPI/project workspace; thiếu source-system pipeline | KPI-01, ING-01, ING-02 |
| HR policy and onboarding | Có role/permission; chưa có HR agent | HR-01 |
| Image generation 100–500 images/month | Chưa có generation workflow | IMG-01, COST-01 |
| ChatGPT restricted gateway | Chưa có GPT Action/Search integration | GPT-01, GPT-02, DATA-01 |
| No chat-history requirement | Chưa có retention mode theo tenant | RET-01, VER-04 |
| On-premise, secure API and AI boundary | Có app/schema nền tảng; chưa production-hardened | SEC-01–04, DATA-01, OPS-01–03 |
| 30–50M VND/month cost control | Có reference formula/estimate; chưa metering thật | COST-01, OPS-03, section 11 |

## 2. Chính sách Kanban

### 2.1 Luồng công việc

```text
Backlog → Ready → In Progress → Review / Verify → Done
                         │
                         └→ Blocked / Decision Required
```

### 2.2 WIP và thứ tự ưu tiên

| Lane | WIP khuyến nghị | Mục đích |
|---|---:|---|
| P0 — Security / data integrity | 3 | Tenant isolation, secret, RLS, access control |
| P1 — Production capability | 4 | Connector, scale, observability, ChatGPT, cost |
| P2 — Feature expansion | 3 | Image, OCR, workflow agent, UX nâng cao |

Pull policy: chỉ kéo card khi card phía trước trong cùng epic đã `Done` hoặc có
quyết định rõ ràng để thực hiện song song. Không bắt đầu bằng UI nếu contract,
permission và data policy chưa sẵn sàng.

Status policy:

- **Ready:** đủ Definition of Ready, không có blocker hoặc dependency chưa
  `Done`, có thể pull theo WIP.
- **Backlog / gated:** đã có scope nhưng phải chờ dependency nội bộ hoàn thành.
- **Blocked:** cần quyết định khách hàng, kiến trúc, hạ tầng hoặc approval bên
  ngoài.
- **In Progress:** đang được thực hiện và tính vào WIP.
- **Done:** đạt Definition of Done và có evidence.

### 2.3 Definition of Done

Một card chỉ được chuyển `Done` khi có đủ:

1. Requirement và acceptance criteria được chốt.
2. Backend, UI/worker và migration cần thiết đều hoàn thành.
3. Kiểm tra permission/tenant fail-closed.
4. Test unit và integration phù hợp pass; test production-specific có bằng chứng.
5. Audit, error, timeout, retry và logging an toàn được kiểm tra.
6. Có tài liệu cấu hình/runbook.
7. Có demo hoặc UAT result cho Product Owner.

---

## 3. Kanban snapshot — năng lực hiện có

### 3.1 DONE — đã có source code và tập test

| ID | Năng lực hiện tại | Bằng chứng | Giới hạn cần nhớ |
|---|---|---|---|
| CUR-01 | Web chatbot qua FastAPI, giữ session/chat, Google sign-in tuỳ chọn | `leobot_router/leobot_main_router.py`, `leoai/chat/agent.py` | Cần production auth/session hardening |
| CUR-02 | RAG theo tài liệu, vector 768 chiều, pgvector, citation/evidence và lịch sử hội thoại | `leoai/knowledge/retrieval.py`, `leoai/chat/prompts.py` | Client không yêu cầu giữ lịch sử mặc định; cần retention/config |
| CUR-03 | AI provider có thể cấu hình: Google, OpenAI, OpenRouter | `leoai/ai/providers.py`, `leoai/ai/client.py` | Chưa có routing/cost policy theo agent hoặc tenant |
| CUR-04 | Hỗ trợ tìm kiếm địa điểm/hybrid search, PostGIS và geospatial enrichment | `leoai/chat/storage.py`, `dags_pipelines/geo_places_pipeline.py` | Là năng lực bổ sung, không thay cho domain data bất động sản |
| CUR-05 | Website, Facebook Messenger, Zalo OA, email endpoint và webhook processor dùng chung | `leobot_router/`, `leobot_router/common/webhook_processor.py` | Chưa được audit đầy đủ cho webhook production |
| CUR-06 | Ingest PDF, DOCX, XLSX, PPTX, MD, TXT; tách text/chunk/embed; background job qua Dagster; retry và SSE trạng thái | `leoai/knowledge/documents.py`, `leoai/enterprise/service.py`, `dags_pipelines/knowledge_ingestion_pipeline.py` | Chưa OCR scan/ảnh và chưa chứng minh throughput yêu cầu |
| CUR-07 | Quản trị tài liệu: pending/processing/active/failed, visibility, approval, version/effective date, checksum, review/audit | `leobot_router/leobot_tenant_knowledge_router.py`, `leoai/enterprise/service.py` | Resource-grant sâu chưa được triển khai |
| CUR-08 | Enterprise dashboard quản lý legal entity, project, unit, investment opportunity, KPI, knowledge source và customer profile | `resources/templates/admin/`, `leoai/enterprise/repository.py` | Cần UAT dữ liệu thật và quy trình nghiệp vụ |
| CUR-09 | Executive workspace: overview, investment pipeline, project performance, executive brief và opportunity detail | `leoai/enterprise/service.py`, `resources/templates/admin/views/executive.html` | Số liệu demo/seed không phải integration chứng minh |
| CUR-10 | Enterprise Chat với tenant scope, specialist-agent classification, entity resolution, question catalog, structured analytics và evidence | `leoai/enterprise/data/`, `leoai/enterprise/resolver.py`, `EnterpriseChatService` | Không thay cho kết nối source system thật |
| CUR-11 | 12 product roles và permission matrix `view/manage`; Keycloak SSO hoặc local demo auth; Redis session | `leoai/enterprise/auth.py`, `leobot_router/leobot_admin_router.py`, `leoai/enterprise/models.py` | MFA, HR sync, access grant theo project/entity vẫn thiếu |
| CUR-12 | Tenant transaction đặt `SET LOCAL app.tenant_id`; schema có RLS/FORCE RLS và tenant key ở domain table | `leoai/enterprise/repository.py`, `sql_scripts/leo360_schema.sql` | Phải test bằng app role non-superuser; chưa chứng minh production isolation |
| CUR-13 | Survey/assessment management: Markdown parser, draft/publish/archive/version, public session/submission, responses, analytics, raw Markdown | `leoai/surveys/parser.py`, `leoai/surveys/service.py`, `leoai/surveys/repository.py`, `resources/js/admin/survey/management.js` | Cần abuse/retention/consent review khi dùng public production |
| CUR-14 | Redis cache và rate limiting cho chat/survey; tenant-aware cache invalidation | `leoai/infrastructure/cache/chat.py`, `leoai/enterprise/cache.py`, `leobot_router/leobot_survey_router.py` | Distributed limit và quota chi phí chưa hoàn chỉnh |
| CUR-15 | Test tập trung cho RAG, tenant knowledge, survey, auth, geospatial, knowledge ingestion, webhook và provider | `tests/` | Tập test chưa bao phủ toàn bộ production NFR/E2E/browser |

### 3.2 REVIEW / VERIFY — có nền móng, chưa đạt production acceptance

| ID | Card | Tiêu chí để qua `Done` |
|---|---|---|
| VER-01 | **Done:** RLS/tenant isolation by production app role | Live two-tenant/global/vector test + CI non-superuser role + Dagster tenant context |
| VER-02 | **Done:** department/legal-entity/project scope | Grant role/department/entity/project checks plus mutation and export scope authorization |
| VER-03 | Automated controls complete; staging IdP evidence pending | OIDC/JWT issuer/audience/signature, MFA, secure cookie, CSRF, logout/revocation |
| VER-04 | **Done:** 30-day chat-history retention | Read cutoff + startup/daily purge + dependency-safe cascade cleanup, tested |
| VER-05 | **Done:** live PDF/XLSX governed-knowledge UAT | Real upload, ingestion, approval, retrieval, exact citation lineage, denial and audit passed |
| VER-06 | Local readiness/recovery complete; clean-host drill pending | Dependency readiness, matching-version isolated restore, RPO/RTO and runbook evidence |

---

## 4. P0 Backlog — release gate

Các card P0 phải hoàn thành trước pilot sử dụng dữ liệu doanh nghiệp thật.

| Priority / ID | Epic / card | Acceptance criteria |
|---|---|---|
| P0 / SEC-01 | Harden secret, CORS và production configuration | Không wildcard CORS + credentials; không default credential/DB secret; startup fail với config sản xuất không an toàn |
| P0 / SEC-02 | Production tenant/RLS test suite | App role riêng, transaction-local tenant, hai-tenant adversarial tests, global knowledge policy, worker và cache không rò dữ liệu |
| P0 / SEC-03 | Access grant theo phòng ban/pháp nhân/project | Registry role/resource/permission; grant có owner, validity, revoke; fail closed cho export, source review, chat và CRUD |
| P0 / SEC-04 | Production SSO + MFA | Keycloak/OIDC chuẩn, 12 role map từ claim/group, MFA cho privileged role, session rotation/revocation, user lifecycle |
| P0 / DATA-01 | Data residency và AI boundary | LEO giữ original/source trong on-prem; outbound contract chỉ gửi minimum question/excerpt; logging/masking/denylist được kiểm tra |
| P0 / DATA-02 | Public-safe data policy | Public/internal/partner scope nhất quán; approved/effective/versioned source; không trả embedding, raw JSONB hoặc tài liệu nội bộ qua public flow |
| P0 / OPS-01 | On-prem deployment package | Reproducible package cho API, worker/Dagster, PostgreSQL/pgvector/PostGIS, Redis; health check, version, rollback, backup/restore |
| P0 / OPS-02 | Database migration và restore gate | Migration versioned, fresh-install/repeatable bootstrap, restore drill có biên bản và measured RPO/RTO |
| P0 / OPS-03 | Observability và audit tối thiểu | Correlation ID, safe logs, request/provider/ingestion metrics, audit login/permission/export/approve/failure; alert policy |
| P0 / QA-01 | Enterprise E2E/UAT pack | Bộ test nghiệp vụ dùng data synthetic/approved data; role matrix, citation, stale/missing-data, approval và handoff được nghiệm thu |

## 5. P1 Backlog — năng lực sản xuất

| Priority / ID | Epic / card | Acceptance criteria |
|---|---|---|
| P1 / ING-01 | Connector PostgreSQL/MySQL/SQL Server | Read-only/configurable connector, schema mapping, watermark/incremental sync, validation, error/retry, source lineage |
| P1 / ING-02 | Connector CRM/ERP | Adapter contract, identity/project mapping, owner, sync schedule/webhook, idempotency, write-back boundary rõ |
| P1 / ING-03 | Real-time/near-real-time ingestion | Queue/scheduler/CDC policy, 100–1.000 tài liệu/ngày, dedupe/checksum/version, status và replay |
| P1 / ING-04 | OCR cho scan và PDF ảnh | OCR pipeline, language Vietnamese, layout/table confidence, human review, source/page citation; không ingest text confidence thấp như fact |
| P1 / ING-05 | Technical drawings/map/image ingestion | Preview, metadata, OCR/Vision extraction, redaction policy, nguồn/version và quyền truy cập |
| P1 / GPT-01 | Authorized ChatGPT/GPT integration | API Gateway/OpenAPI action, OAuth per user, allowlist scope, rate limit, query audit, no direct DB/model access |
| P1 / GPT-02 | Minimum-data retrieval contract | Chỉ trả excerpts đã authorize; không trả document full-body/embedding; response có source/version/as-of và redaction |
| P1 / COST-01 | AI quota và cost attribution | Metering theo tenant/user/department/model; budget 30–50 triệu VNĐ; cảnh báo 75/90/100%; block/throttle policy và monthly report |
| P1 / SCALE-01 | Capacity test 1–5 TB | Index/vector benchmark, ingestion throughput, 30–50 concurrent chat, p95 latency, queue saturation, storage growth model |
| P1 / KPI-01 | Source-driven business KPI pipeline | Import KPI từ source thật, actual/plan/forecast, missing != 0, lineage/as-of/quality, stale warning và report drill-down |
| P1 / RET-01 | Conversation/privacy retention controls | Mode off/default retention/TTL/deletion; export/anonymize; không log prompt/document nhạy cảm ngoài policy |
| P1 / RUN-01 | Availability and resilience | Graceful shutdown, worker restart, circuit breaker/timeout, Redis/DB/provider degraded behavior, liveness/readiness |

## 6. P2 Backlog — tăng giá trị nghiệp vụ

| Priority / ID | Epic / card | Acceptance criteria |
|---|---|---|
| P2 / IMG-01 | AI image generation workspace | Text-to-image và project context, 100–500 ảnh/tháng, preview/download/version, prompt/content policy, cost quota |
| P2 / LAW-01 | Legal/contract copilot | Tóm tắt theo section, clause/citation, risk/checklist, obligation date; rõ ràng AI không kết luận hoặc ký |
| P2 / INV-01 | Real-estate valuation support | So sánh source/comparable, scenario assumption, deterministic calculation, confidence/stale status, human review |
| P2 / SALES-01 | Sales/lead AI workflow | Lead classify/dedupe/assignment/handoff/CRM write-back, consent và SLA; không tự cam kết giao dịch |
| P2 / EXEC-01 | Scheduled executive briefing | Chạy theo lịch, source freshness, max 5 thay đổi/rủi ro, decision/action owner, notification và approval |
| P2 / HR-01 | HR policy and employee agent | Chỉ policy/employee scope được cấp, onboarding checklist, no payroll/PII outside role, audit và handoff |
| P2 / MKT-01 | Marketing content agent | Brand/project-approved source, campaign brief/copy, review before publish, reuse image workspace |
| P2 / DOC-01 | Drafting and export | Template cho đề xuất/báo cáo/văn bản, citation preservation, review state, export PDF/DOCX có version |
| P2 / WORK-01 | Agent workflow builder | Bounded steps, approvals, idempotency, tool permissions, dry-run, timeout, cancellation và full run audit |
| P2 / UX-01 | Empty/error/stale/accessibility states | Loading/empty/error/retry/stale nhất quán, keyboard/mobile/accessibility, không hiển thị mock data production |
| P2 / TEST-01 | Browser and failure-injection testing | Desktop/mobile critical flows, accessibility smoke, provider/Redis/DB/Dagster failure, cross-tenant negative tests |

## 7. GitHub Project issue catalogue

### 7.1 Import convention

Mỗi card dưới đây đã được chuẩn hóa để copy thành GitHub Issue. Khi import vào
GitHub Project, dùng:

- **Title:** tiêu đề sau ID.
- **Status:** `Ready`, `Backlog / gated`, `Blocked`, `In Progress` hoặc `Done`.
- **Priority:** nhãn `P0`, `P1` hoặc `P2`.
- **Type:** `Epic`, `Feature`, `Security`, `Verification`, `Decision`.
- **Labels:** lấy từ trường `Labels`.
- **Dependencies:** chỉ kéo sang `Ready` sau khi dependency đã `Done`.
- **Estimate:** dùng `Size` làm estimate ban đầu; Product Owner điều chỉnh theo
  spike/implementation evidence.

Các card `CUR-*` ở mục 3 không cần import lại như feature mới. Nếu muốn giữ lịch
sử trên GitHub Project, import chúng ở trạng thái `Done`.

### 7.2 Review / verify cards

#### `[Verification] VER-01 — Prove tenant isolation with production app role`

- **Epic:** Security & tenant isolation
- **Status:** Complete (automated CI + live local drill) | **Priority:** P0 | **Size:** M
- **Labels:** `security`, `database`, `rls`, `integration-test`
- **Dependencies:** OPS-01, SEC-02
- **Tech notes:** reuse `TenantKnowledgeRepository.transaction()` and the
  transaction-local `SET LOCAL app.tenant_id`. Test with a non-superuser role
  that has neither `rolsuper` nor `rolbypassrls`; superuser tests are not
  evidence. Cover `knowledge_sources`, `knowledge_chunks`, survey tables and
  real-estate domain tables in `sql_scripts/leo360_schema.sql`.
- **Tasks:**
  - [x] Create isolated tenant `A`, tenant `B` and `global` test fixtures.
  - [x] Add an app role and explicitly inspect role flags.
  - [x] Test list/read/update/delete by known and guessed IDs.
  - [x] Test vector retrieval and governed global-source filtering.
  - [x] Test pooled connection reuse with missing tenant context.
  - [x] Set transaction-local tenant context in Dagster CDP loads/refreshes.
  - [x] Add automated denial coverage for protected service paths.
- **Acceptance:** no cross-tenant row or cache result is exposed in the full
  adversarial test set; missing tenant context returns no tenant-owned data.

#### `[Verification] VER-02 — Verify department/legal-entity/project authorization`

- **Epic:** Authorization
- **Status:** Complete (automated policy/service verification) | **Priority:** P0 | **Size:** L
- **Labels:** `security`, `authorization`, `backend`, `api`
- **Dependencies:** SEC-03, SEC-04
- **Tech notes:** `access_grants` exists in SQL but no application policy
  evaluator was found. Do not use `identity.roles[0]` or UI menu visibility as
  the only scope boundary. The policy must be applied in repository, service,
  retrieval and export paths.
- **Tasks:**
  - [x] Define policy matrix for read/manage/approve/export per resource.
  - [x] Implement tenant, department, legal-entity and project grants.
  - [x] Add negative tests for expired, revoked, role and scope mismatches.
  - [x] Apply policy to enterprise chat and governed knowledge retrieval.
  - [x] Re-authorize proposed update scope for mutations/imports.
  - [x] Enforce `export` on survey report paths and audit governance decisions.
- **Acceptance:** every privileged path is default-deny and no grant is trusted
  solely because it is present in a browser request.

#### `[Verification] VER-03 — Verify production SSO and session security`

- **Epic:** Identity & session
- **Status:** Automated implementation complete; staging IdP evidence pending
- **Labels:** `security`, `auth`, `keycloak`, `backend`
- **Dependencies:** SEC-04
- **Tech notes:** current `leobot_admin_router.py` stores principal/session data
  in Redis and supports Keycloak. Verify JWT signature/issuer/audience/expiry and
  do not rely on decoded userinfo as proof. Production must not enable the
  local-demo principal path.
- **Tasks:**
  - [x] Add JWT issuer/audience/signature/expiry/MFA checks.
  - [x] Validate state, nonce, PKCE, redirect and callback TLS rules.
  - [x] Set secure, HttpOnly, SameSite session cookies.
  - [x] Add CSRF protection to authenticated mutations.
  - [x] Enforce an absolute session lifetime and database reauthorization.
  - [x] Revoke refresh tokens and clear local state on logout.
  - [x] Remove token prefixes and raw identity response logging.
  - [ ] Execute the IdP/MFA/offboarding checklist in the production-like realm.
- **Acceptance:** SSO security checklist passes in staging; demo auth cannot be
  enabled under the production configuration profile.

#### `[Verification] VER-04 — Verify chat-history retention policy`

- **Epic:** Privacy & retention
- **Status:** Complete | **Priority:** P1 | **Size:** S
- **Labels:** `privacy`, `data-retention`, `chat`
- **Policy:** 30-day TTL for persisted chat history. Messages, embeddings,
  conversation context, and expired session rows are permanently removed.
  Sales-lead CRM records remain, with only the chat-session reference cleared.
- **Tasks:**
  - [x] Record the approved tenant-scoped 30-day mode in `.env`.
  - [x] Enforce the retention cutoff in history and context reads.
  - [x] Add startup and daily cleanup with concurrent-run locking.
  - [x] Cascade deletion through messages, embeddings, contexts, and sessions.
  - [x] Preserve sales-lead records while unlinking expired chat references.
  - [x] Test excluded conversations are not returned by later retrieval.
- **Acceptance:** a test user can chat under the agreed mode without unexpected
  PostgreSQL, Redis or log retention.

#### `[Verification] VER-05 — Verify governed knowledge end-to-end`

- **Epic:** Knowledge governance
- **Status:** Complete — live PDF/XLSX UAT passed
- **Labels:** `rag`, `knowledge`, `e2e`, `uat`
- **Dependencies:** VER-01, VER-02
- **Tech notes:** exercise upload staging, Dagster extraction, embedding, chunk
  replacement, approval, retrieval, citation and audit as one flow. Use the
  existing `knowledge-sources` routes and `EnterpriseChatService`; do not test
  only repository methods.
- **Tasks:**
  - [x] Upload real synthetic PDF/XLSX fixtures through the running API.
  - [x] Observe pending, processing, active and terminal event states.
  - [x] Approve only ingested sources and reject self-approval.
  - [x] Query as allowed and denied roles through the service flow.
  - [x] Include source ID, chunk ID, sequence, version and effective dates.
  - [x] Reject stale, withdrawn and conflicting sources.
  - [x] Verify governance audit and staged-upload cleanup.
- **Evidence:** `./scripts/verify_governed_knowledge_e2e.py` completed on
  2026-12-12 for both formats with pre-approval denial, separate approver,
  exact cited values, complete lineage, role denial, and audit verification.
- **Acceptance:** UAT demonstrates correct retrieval and denial for every tested
  visibility/approval state.

#### `[Verification] VER-06 — Verify operational readiness and recovery`

- **Epic:** Production operations
- **Status:** Local automated readiness/restore complete; external recovery evidence pending
- **Labels:** `devops`, `on-prem`, `operations`, `runbook`
- **Dependencies:** OPS-01, OPS-02, OPS-03
- **Tech notes:** use the on-prem deployment package, not local shell scripts, as
  the runbook source. Validate PostgreSQL, Redis, FastAPI and Dagster separately;
  restore into an isolated target and never destructive-reset production.
- **Tasks:**
  - [ ] Run deployment from a clean host and record the exact package/version.
  - [x] Verify API, worker, webserver, DB, Redis and AI readiness.
  - [x] Test dependency readiness failure responses.
  - [x] Restore PostgreSQL backup into an isolated environment and report RTO.
  - [ ] Perform and record an application artifact rollback.
  - [ ] Copy the verified backup off-host and restore from that copy.
  - [x] Document the 24-hour default RPO and measured restore evidence.
- **Acceptance:** the operating team completes deployment, failure response and
  restore using the runbook without undocumented steps.

### 7.3 P0 card details

#### `[Security] SEC-01 — Harden production secrets, CORS and configuration`

- **Epic:** Production security
- **Status:** Done | **Priority:** P0 | **Size:** M
- **Labels:** `security`, `configuration`, `backend`
- **Dependencies:** None
- **Tech notes:** change `leobot_apps/main_app.py` CORS, `main_config.py` auth
  defaults and `leoai/infrastructure/database.py` DSN fallback. Use explicit environment profiles
  and secret references; do not introduce a second configuration mechanism.
- **Tasks:**
  - [x] Use `LEOBOT_DEV_MODE=true` for development and false for production/staging.
  - [x] Replace wildcard CORS with configured allowed origins.
  - [x] Remove hard-coded auth and DB credential fallbacks.
  - [x] Validate URLs, ports, numeric limits and model config at startup.
  - [x] Fail production startup on demo mode or placeholder secrets.
  - [x] Add config and CORS negative tests.
  - [x] Document secret injection and rotation.
- **Acceptance:** production starts only with complete, safe configuration;
  unsafe values are rejected with non-sensitive messages.

#### `[Security] SEC-02 — Build production tenant and RLS test suite`

- **Epic:** Security & tenant isolation
- **Status:** Done | **Priority:** P0 | **Size:** L
- **Labels:** `security`, `database`, `rls`, `ci`
- **Dependencies:** SEC-01, OPS-01
- **Tech notes:** add a CI PostgreSQL job with pgvector/PostGIS, execute canonical
  schema as migration, and run as a dedicated app role. Set tenant inside the
  same transaction for API and worker paths.
- **Tasks:**
  - [x] Add the app DB role to infrastructure setup.
  - [x] Verify RLS/FORCE RLS on every tenant table.
  - [x] Add two-tenant CRUD/vector/cache test cases.
  - [x] Check `global` knowledge cannot bypass visibility/approval.
  - [x] Test pooled connection and background-job isolation.
  - [x] Add schema-policy drift check and PostgreSQL CI job.
- **Acceptance:** CI fails on any cross-tenant result or tenant table missing the
  expected RLS policy.

#### `[Security] SEC-03 — Implement scoped access grants`

- **Epic:** Authorization
- **Status:** Done | **Priority:** P0 | **Size:** L
- **Labels:** `security`, `authorization`, `database`, `api`
- **Dependencies:** SEC-02
- **Tech notes:** extend the 12-role matrix with resource scopes from
  `access_grants`; validate polymorphic resource IDs against the tenant and
  resource type. Prefer a shared policy service invoked by API/service/retrieval,
  not repeated role checks.
- **Tasks:**
  - [x] Define supported resource types, roles and permissions.
  - [x] Implement effective-grant resolution and cache invalidation.
  - [x] Enforce grant expiry, revocation, owner and partner scope.
  - [x] Apply policy to read/write/export/approve actions.
  - [x] Apply policy to chunks, structured records and surveys.
  - [x] Add grant-management API/UI for authorized administrators.
  - [x] Add audit and adversarial policy tests.
- **Acceptance:** tenant-wide access never implies legal-entity/project access
  unless the approved default policy explicitly grants it.

#### `[Security] SEC-04 — Complete production SSO and MFA`

- **Epic:** Identity & session
- **Status:** Blocked by BLK-04 | **Priority:** P0 | **Size:** L
- **Labels:** `auth`, `keycloak`, `security`, `hr`
- **Dependencies:** BLK-04
- **Tech notes:** build on `require_authenticated_admin`, Redis sessions and
  `dashboard_auth.py`. Map IdP groups/claims to tenant, role and scope; do not
  expand legacy `system_users.role INTEGER` as the primary RBAC model.
- **Tasks:**
  - [ ] Finalize Keycloak realm, client and role/group mapping.
  - [ ] Validate JWT claims and required tenant context.
  - [ ] Add MFA requirement for privileged roles.
  - [ ] Add user lifecycle and HR sync contract.
  - [ ] Revoke Redis session and tokens at logout/offboarding.
  - [ ] Add break-glass procedure and full audit.
  - [ ] Disable development login in production.
- **Acceptance:** every production principal resolves to one unambiguous tenant,
  role and scope with a revocable session.

#### `[Security] DATA-01 — Enforce data residency and outbound AI boundary`

- **Epic:** Data governance
- **Status:** Blocked by BLK-06 | **Priority:** P0 | **Size:** L
- **Labels:** `privacy`, `ai`, `security`, `on-prem`
- **Dependencies:** SEC-03, BLK-02, BLK-06
- **Tech notes:** place the data-boundary policy before provider adapters in
  `leoai/ai/providers.py`. Original uploads and database facts stay on-premise;
  provider requests must carry the minimum authorized question/evidence and a
  data classification decision.
- **Tasks:**
  - [ ] Create data classification and redaction registry.
  - [ ] Define per-agent/model outbound allowlist.
  - [ ] Block denied fields, full documents and secrets.
  - [ ] Audit provider request hash, data class and scope without raw content.
  - [ ] Add provider contract tests and sensitive-fixture tests.
  - [ ] Document provider retention and regional constraints.
- **Acceptance:** tests prove denied PII/secrets/source records never enter
  provider payloads, logs or shared caches.

#### `[Security] DATA-02 — Harden public-safe retrieval policy`

- **Epic:** Public knowledge safety
- **Status:** Backlog / gated by VER-01, VER-02 | **Priority:** P0 | **Size:** M
- **Labels:** `rag`, `security`, `database`, `api`
- **Dependencies:** VER-01, VER-02
- **Tech notes:** review `public_project_knowledge`,
  `public_real_estate_projects` and `public_real_estate_units`; expose an
  explicit allowlist, not raw JSONB or embeddings. Enterprise public retrieval
  must not fall back to visitor-owned/internal corpus.
- **Tasks:**
  - [ ] Define public field allowlist per entity.
  - [ ] Require eligible approved/published project relationship.
  - [ ] Remove embeddings and internal metadata from API contracts.
  - [ ] Enforce effective-date and stale-inventory rules.
  - [ ] Add public view and API contract tests.
  - [ ] Test draft/suspended/withdrawn and opportunity-only sources.
- **Acceptance:** every public response contains only approved current fields
  and never exposes internal knowledge.

#### `[DevOps] OPS-01 — Package reproducible on-prem deployment`

- **Epic:** On-prem platform
- **Status:** Blocked by BLK-08 | **Priority:** P0 | **Size:** L
- **Labels:** `devops`, `docker`, `on-prem`, `infrastructure`
- **Dependencies:** BLK-08
- **Tech notes:** package FastAPI, Dagster daemon/webserver, PostgreSQL with
  pgvector/PostGIS, Redis and migration runner. Use existing scripts as behavior
  references, but provide health checks, non-root users, limits and persistent
  volumes.
- **Tasks:**
  - [ ] Publish supported topology and resource requirements.
  - [ ] Build pinned API/worker/container artifacts.
  - [ ] Add DB/Redis/Dagster health and dependency probes.
  - [ ] Add secret-store and TLS injection.
  - [ ] Add migration/init and rollback commands.
  - [ ] Add backup volume and restore tooling.
  - [ ] Verify clean installation and upgrade.
- **Acceptance:** an operator installs and upgrades the supported package using
  only the documented commands and artifacts.

#### `[Database] OPS-02 — Add migration, backup and restore gate`

- **Epic:** Database operations
- **Status:** Blocked by BLK-05, OPS-01 | **Priority:** P0 | **Size:** M
- **Labels:** `database`, `migration`, `backup`, `devops`
- **Dependencies:** OPS-01, BLK-05
- **Tech notes:** move from monolithic bootstrap toward versioned immutable
  migrations while retaining canonical schema contract checks. Separate seed
  scripts and destructive reset commands.
- **Tasks:**
  - [ ] Select and configure migration versioning.
  - [ ] Pin the supported on-prem PostgreSQL version; for the AWS reference
        path, pin Aurora PostgreSQL 18.4 and verify pgvector/PostGIS compatibility.
  - [ ] Add upgrade, repeat-upgrade and rollback tests.
  - [ ] Add schema drift detection for table/column/enum/view/RLS.
  - [ ] Configure encrypted backups and retention.
  - [ ] Execute isolated restore drill.
  - [ ] Record RPO/RTO and remediation.
- **Acceptance:** a fresh install, upgrade and restore all complete with
  recorded versions and no destructive production side effect.

#### `[Observability] OPS-03 — Add production observability and audit`

- **Epic:** Operations & compliance
- **Status:** Backlog / gated by SEC-01 | **Priority:** P0 | **Size:** L
- **Labels:** `observability`, `audit`, `backend`, `devops`
- **Dependencies:** SEC-01
- **Tech notes:** propagate correlation/request ID through FastAPI, repository,
  provider, Dagster and Redis calls. Keep logs safe; persist security/business
  audit in structured DB events, not raw application logs.
- **Tasks:**
  - [ ] Add structured safe logging and correlation IDs.
  - [ ] Add latency/error/saturation metrics per critical path.
  - [ ] Add AI token/image/embed/queue metrics.
  - [ ] Add login, permission, export, approval and failure audit.
  - [ ] Add dashboards and alert thresholds.
  - [ ] Define log/metric retention and access.
- **Acceptance:** an operator can trace a request and its audit trail from API
  ingress to final provider/database outcome without sensitive data leakage.

#### `[QA] QA-01 — Create enterprise E2E and UAT pack`

- **Epic:** Quality engineering
- **Status:** Backlog / gated by VER-01, VER-02, VER-05 | **Priority:** P0 | **Size:** L
- **Labels:** `test`, `e2e`, `uat`, `security`
- **Dependencies:** VER-01, VER-02, VER-05
- **Tech notes:** build on existing pytest suites but add full API/browser and
  opt-in integration layers. Keep synthetic data; use approved anonymized data
  only when the data owner authorizes it.
- **Tasks:**
  - [ ] Define critical journeys for the chosen pilot.
  - [ ] Add role/tenant matrix for every journey.
  - [ ] Add upload, approve, retrieve, citation and audit flow.
  - [ ] Add stale/missing/conflicting-data scenarios.
  - [ ] Add provider/Redis/DB/Dagster failure scenarios.
  - [ ] Capture UAT evidence and sign-off fields.
- **Acceptance:** all pilot journeys have automated evidence or an approved
  manual UAT record and identified owner.

### 7.4 P1 card details

#### `[Ingestion] ING-01 — Implement database source connectors`

- **Epic:** Enterprise connectors
- **Status:** Blocked by BLK-01 | **Priority:** P1 | **Size:** L
- **Labels:** `connector`, `database`, `ingestion`, `backend`
- **Dependencies:** DATA-01, BLK-01
- **Tech notes:** use a connector interface and existing Dagster job pattern.
  Prefer read-only credentials and server-side pagination/watermarks. Do not
  directly connect user chat prompts to production databases.
- **Tasks:**
  - [ ] Add connection and secret validation for PostgreSQL/MySQL/SQL Server.
  - [ ] Add schema/query allowlist and safe parameter mapping.
  - [ ] Add full and incremental/watermark sync.
  - [ ] Add source lineage, snapshot time and record identity.
  - [ ] Add idempotent upsert and dead-letter state.
  - [ ] Add throttling, retry, timeout and cancellation.
- **Acceptance:** supported source systems sync an approved dataset repeatedly
  without duplicate facts or unauthorized query access.

#### `[Ingestion] ING-02 — Integrate CRM/ERP systems`

- **Epic:** Enterprise connectors
- **Status:** Blocked by BLK-01 | **Priority:** P1 | **Size:** XL
- **Labels:** `connector`, `crm`, `erp`, `integration`
- **Dependencies:** ING-01, BLK-01
- **Tech notes:** model adapters per vendor, with normalized legal entity,
  project, customer, order and KPI mapping. Keep AI read-only unless a separate
  approved write-back action explicitly exists.
- **Tasks:**
  - [ ] Inventory API/webhook capabilities and rate limits.
  - [ ] Define identity and project-code mapping.
  - [ ] Add OAuth/API-key secret flow.
  - [ ] Add sync scheduler/webhook receiver and idempotency keys.
  - [ ] Add stale/conflict/error reporting.
  - [ ] Add optional approved CRM lead write-back.
- **Acceptance:** data and owner lineage are visible for each imported record;
  synchronization is repeatable and write-back is policy-gated.

#### `[Ingestion] ING-03 — Deliver near-real-time document ingestion`

- **Epic:** Knowledge ingestion
- **Status:** Backlog / gated by OPS-03 | **Priority:** P1 | **Size:** L
- **Labels:** `ingestion`, `dagster`, `queue`, `performance`
- **Dependencies:** OPS-03
- **Tech notes:** extend Dagster/Redis ingestion events rather than handling jobs
  inside FastAPI requests. Dedupe by tenant + normalized source + checksum, with
  version and retry semantics.
- **Tasks:**
  - [ ] Define supported file watchers/API feeds.
  - [ ] Add bounded queue and concurrency controls.
  - [ ] Add checksum, dedupe and replay behavior.
  - [ ] Add priority and per-tenant fair scheduling.
  - [ ] Add retry/dead-letter and stale-job recovery.
  - [ ] Benchmark 100–1.000 documents/day.
- **Acceptance:** sustained target volume processes within the agreed SLA
  without duplicate chunks or unbounded queue growth.

#### `[Ingestion] ING-04 — Add OCR for scanned documents`

- **Epic:** Knowledge ingestion
- **Status:** Blocked by BLK-06 | **Priority:** P1 | **Size:** L
- **Labels:** `ocr`, `documents`, `ai`, `ingestion`
- **Dependencies:** ING-03, BLK-06
- **Tech notes:** add an OCR adapter before text normalization. Preserve page,
  bounding box/table confidence and language metadata so low-confidence output
  can be reviewed rather than silently treated as authoritative.
- **Tasks:**
  - [ ] Select on-prem or approved OCR engine.
  - [ ] Detect scanned/image-only PDF pages.
  - [ ] Add Vietnamese OCR and page layout/table extraction.
  - [ ] Store confidence and source coordinates.
  - [ ] Route low-confidence pages to human review.
  - [ ] Add retrieval citation page/region metadata.
- **Acceptance:** scanned fixtures meet the agreed accuracy threshold and all
  extracted facts carry source-page confidence.

#### `[Ingestion] ING-05 — Ingest technical drawings, maps and images`

- **Epic:** Multimodal knowledge
- **Status:** Blocked by BLK-02, BLK-06 | **Priority:** P1 | **Size:** XL
- **Labels:** `multimodal`, `ocr`, `knowledge`, `security`
- **Dependencies:** ING-04, DATA-01
- **Tech notes:** store the original file on-prem, with a preview derivative and
  extracted metadata. Image vision prompts must be governed by the same data
  residency and access policy as document RAG.
- **Tasks:**
  - [ ] Add supported formats, malware/size and metadata validation.
  - [ ] Generate safe previews and thumbnails.
  - [ ] Extract drawing/map labels, dimensions and version.
  - [ ] Add vision/OCR confidence and human review.
  - [ ] Add tenant/project authorization and citations.
  - [ ] Test no original binary leaks in public responses.
- **Acceptance:** approved images can be searched and cited with preview/version,
  while denied originals and sensitive metadata remain inaccessible.

#### `[Integration] GPT-01 — Publish authorized ChatGPT/GPT integration`

- **Epic:** External AI gateway
- **Status:** Blocked by BLK-07 | **Priority:** P1 | **Size:** L
- **Labels:** `chatgpt`, `api-gateway`, `oauth`, `integration`
- **Dependencies:** SEC-03, DATA-01, GPT-02
- **Tech notes:** expose a limited OpenAPI action/GPT integration through an
  internal or authenticated API Gateway. Do not expose database connection
  details, full-document endpoints or the management API.
- **Tasks:**
  - [ ] Confirm GPT Action/Search integration mechanism.
  - [ ] Add per-user OAuth and audience/issuer validation.
  - [ ] Restrict routes, payload shape and allowed filters.
  - [ ] Add IP/user/tenant rate limits and abuse control.
  - [ ] Add request, excerpt and source audit.
  - [ ] Add gateway configuration and revocation runbook.
- **Acceptance:** only an authorized user can query allowed excerpts through the
  gateway; denied scope produces no evidence or metadata leak.

#### `[Integration] GPT-02 — Enforce minimum-data retrieval contract`

- **Epic:** External AI gateway
- **Status:** Backlog / gated by DATA-01, DATA-02 | **Priority:** P1 | **Size:** M
- **Labels:** `chatgpt`, `rag`, `security`, `api`
- **Dependencies:** DATA-01, DATA-02
- **Tech notes:** define DTOs separate from internal repository rows. Return a
  bounded excerpt count, sanitized text, citation, version and freshness; never
  embeddings, raw JSONB, file paths or full source binaries.
- **Tasks:**
  - [ ] Define allowlisted request and response schema.
  - [ ] Add excerpt/token/byte limits.
  - [ ] Add redaction and content classification.
  - [ ] Add citation/version/as-of fields.
  - [ ] Add schema compatibility and leakage tests.
  - [ ] Document downstream provider data handling.
- **Acceptance:** contract tests demonstrate a stable minimum-data response for
  allowed searches and no extra internal fields.

#### `[Operations] COST-01 — Add AI quota and cost attribution`

- **Epic:** FinOps
- **Status:** Blocked by BLK-06 | **Priority:** P1 | **Size:** L
- **Labels:** `cost`, `quota`, `ai`, `observability`
- **Dependencies:** OPS-03, BLK-06
- **Tech notes:** meter input/output tokens, embeddings, images and provider
  requests at tenant/user/department/model dimensions. Budgets are control
  decisions, not just dashboard numbers. Maintain the full AWS/Aurora/
  Gemini/embedding/OCR/image cost inputs and formulas in section 11 as a
  versioned configuration used by the dashboard and monthly forecast.
- **Tasks:**
  - [ ] Add usage event schema and provider/model unit-price mapping.
  - [ ] Attribute FastAPI, Dagster and OCR/Image workloads.
  - [ ] Implement EC2, Aurora PostgreSQL, Redis, Dagster, ALB, NAT, CloudWatch, backup and S3 estimates.
  - [ ] Add AWS Support, OCR and image-generation line items.
  - [ ] Add the Gemini input/output/reasoning/cache cost calculation from section 11.
  - [ ] Enforce tenant/user/operation quota.
  - [ ] Add 75/90/100% alerts for 30–50M VND budget.
  - [ ] Add block, throttle or degrade policy.
  - [ ] Add monthly cost/export report.
  - [ ] Reconcile estimated cost with AWS Cost Explorer and Gemini billing.
- **Acceptance:** a load test can predict and enforce the configured budget with
  reconciled usage by tenant and model; estimated and actual monthly costs differ
  by no more than the approved variance threshold.

#### `[Performance] SCALE-01 — Prove 1–5 TB scale and concurrency`

- **Epic:** Performance & capacity
- **Status:** Blocked by BLK-05 | **Priority:** P1 | **Size:** XL
- **Labels:** `performance`, `database`, `rag`, `load-test`
- **Dependencies:** ING-03, OPS-01, BLK-05
- **Tech notes:** benchmark pgvector index/operator choices, PostGIS and dashboard
  aggregates with representative data. Capacity results must include storage,
  CPU/memory, connection pool, queue and provider concurrency.
- **Tasks:**
  - [ ] Define representative 1 TB/5 TB document and row distributions.
  - [ ] Measure index build/storage growth and query plans.
  - [ ] Test 30–50 concurrent enterprise chat users.
  - [ ] Measure ingestion and embedding throughput.
  - [ ] Test saturation, backpressure and recovery.
  - [ ] Publish p50/p95/p99 and resource baseline.
- **Acceptance:** agreed SLOs pass at target concurrency and data scale with
  documented hardware and cost envelope.

#### `[Data] KPI-01 — Implement source-driven executive KPI pipeline`

- **Epic:** Executive analytics
- **Status:** Blocked by BLK-01 | **Priority:** P1 | **Size:** L
- **Labels:** `analytics`, `kpi`, `data`, `dagster`
- **Dependencies:** ING-01, ING-02
- **Tech notes:** reuse `business_metric_definitions` and
  `business_metric_values`. Do not use `customer_metrics` or
  `transactional_context` as group finance facts. Missing values must remain
  null/missing, never silently become zero.
- **Tasks:**
  - [ ] Confirm metric definitions, grain, owner and source systems.
  - [ ] Add scheduled extraction and snapshot versioning.
  - [ ] Calculate actual/plan/forecast/delta by deterministic code.
  - [ ] Add freshness and quality status.
  - [ ] Expose source/as-of/drill-down in executive UI.
  - [ ] Add reconciliation and missing-data tests.
- **Acceptance:** every displayed KPI can be traced to source record, period,
  owner, snapshot and quality state.

#### `[Privacy] RET-01 — Implement conversation and upload retention controls`

- **Epic:** Privacy & retention
- **Status:** Blocked by BLK-03 | **Priority:** P1 | **Size:** M
- **Labels:** `privacy`, `retention`, `database`, `redis`
- **Dependencies:** BLK-03
- **Tech notes:** cover chat, upload staging, survey responses, audit and
  embeddings as separate policies. Cache invalidation and DB deletion must be
  coordinated by job; audit retention may differ from interaction retention.
- **Tasks:**
  - [ ] Approve retention matrix by data class and channel.
  - [ ] Implement TTL/archive/delete/anonymize policy.
  - [ ] Add Redis and staged-file cleanup.
  - [ ] Add user/admin deletion workflows.
  - [ ] Test backups/replicas and cache invalidation behavior.
  - [ ] Document legal hold exception process.
- **Acceptance:** scheduled jobs prove each data class is retained or removed as
  documented and excluded data cannot be retrieved.

#### `[Reliability] RUN-01 — Add production resilience controls`

- **Epic:** Reliability
- **Status:** Backlog / gated by OPS-03 | **Priority:** P1 | **Size:** M
- **Labels:** `reliability`, `backend`, `devops`
- **Dependencies:** OPS-03
- **Tech notes:** centralize external-call timeout, concurrency and retry policy
  around provider, PostgreSQL, Redis, Keycloak and Dagster integrations. Retries
  must be bounded and disabled for unsafe non-idempotent operations.
- **Tasks:**
  - [ ] Define timeout/retry budgets by dependency.
  - [ ] Add bounded concurrency and connection pools.
  - [ ] Add circuit breaker or explicit degraded states.
  - [ ] Add liveness/readiness dependency checks.
  - [ ] Test cancellation and graceful shutdown.
  - [ ] Test stale cache and provider/queue failure handling.
- **Acceptance:** dependency outages fail safely within SLO and recover without
  duplicate writes or success-shaped errors.

### 7.5 P2 card details

#### `[Feature] IMG-01 — Add governed AI image generation`

- **Epic:** Marketing AI
- **Status:** Blocked by BLK-06 | **Priority:** P2 | **Size:** L
- **Labels:** `image-generation`, `marketing`, `ai`
- **Dependencies:** COST-01, DATA-01
- **Tech notes:** add a provider capability/adapter rather than overloading the
  text provider interface. Store original prompt, model, tenant, consent/review
  and asset version on-prem; apply model/content policy and quotas.
- **Tasks:**
  - [ ] Select approved image provider/model and data terms.
  - [ ] Add async generation and status API.
  - [ ] Add prompt safety, size and content controls.
  - [ ] Add preview/download/version/review UI.
  - [ ] Add watermark/metadata and asset retention.
  - [ ] Add image quota for 100–500 images/month.
- **Acceptance:** authorized users generate, review and retain policy-compliant
  assets within quota without exposing private project context.

#### `[Feature] LAW-01 — Build legal and contract review copilot`

- **Epic:** Legal AI
- **Status:** Blocked by BLK-09 | **Priority:** P2 | **Size:** L
- **Labels:** `legal`, `rag`, `workflow`
- **Dependencies:** VER-05, SEC-03
- **Tech notes:** retrieval is limited to approved legal/project sources. Use
  clause IDs/pages, checklist comparison and obligation extraction; AI output is
  draft/risk input and must never approve or sign.
- **Tasks:**
  - [ ] Define legal citation and version contract.
  - [ ] Add contract summary/compare prompts and schema.
  - [ ] Add obligation and expiry extraction.
  - [ ] Add human review/approve workflow.
  - [ ] Add conflict and missing-clause warning.
  - [ ] Add no-advice/no-signature guardrails.
- **Acceptance:** UAT by Legal verifies citations and confirms no unsupported
  legal conclusion or unreviewed action is issued.

#### `[Feature] INV-01 — Build real-estate valuation support workflow`

- **Epic:** Investment AI
- **Status:** Blocked by BLK-09 | **Priority:** P2 | **Size:** XL
- **Labels:** `real-estate`, `investment`, `analytics`
- **Dependencies:** ING-02, KPI-01, VER-05
- **Tech notes:** LLM handles evidence synthesis; deterministic Python/domain
  service calculates price, cost and payment scenarios. Keep assumptions,
  comparable sources, confidence and human approval versioned.
- **Tasks:**
  - [ ] Define opportunity/comparable normalization.
  - [ ] Build tested financial calculation engine.
  - [ ] Add source completeness/confidence and stale-data checks.
  - [ ] Add scenario and risk report generation.
  - [ ] Add approval and audit workflow.
  - [ ] Prevent AI-generated numbers without calculations.
- **Acceptance:** numeric results reproduce from versioned assumptions and
  source records; reviewer approval is explicit.

#### `[Feature] SALES-01 — Implement sales/lead AI workflow`

- **Epic:** Sales AI
- **Status:** Blocked by BLK-01, BLK-09 | **Priority:** P2 | **Size:** L
- **Labels:** `sales`, `crm`, `workflow`, `privacy`
- **Dependencies:** ING-02, RET-01
- **Tech notes:** keep `sales_leads`, customer profile and consent separate.
  Classification, dedupe and assignment must be deterministic/rule-assisted and
  auditable; CRM write-back requires idempotency and approval.
- **Tasks:**
  - [ ] Define lead classification and owner rules.
  - [ ] Add duplicate detection and confidence.
  - [ ] Add consent and handoff record.
  - [ ] Add SLA and assignment/reassignment queue.
  - [ ] Add CRM write-back and reconciliation.
  - [ ] Add no-price/legal/transaction-commitment guardrails.
- **Acceptance:** lead lifecycle is auditable end-to-end and no duplicate or
  unconsented handoff is silently accepted.

#### `[Feature] EXEC-01 — Schedule source-driven executive briefing`

- **Epic:** Executive AI
- **Status:** Blocked by KPI-01, BLK-09 | **Priority:** P2 | **Size:** L
- **Labels:** `executive`, `dagster`, `reporting`, `analytics`
- **Dependencies:** KPI-01, OPS-03
- **Tech notes:** generate from authoritative KPI snapshots and approved
  knowledge; rank at most five changes/risks. Persist report version and action
  owner in existing `executive_briefs`/`management_actions` structures.
- **Tasks:**
  - [ ] Define schedule, audience and metric subset.
  - [ ] Add fresh/source-quality gating.
  - [ ] Generate and persist versioned brief.
  - [ ] Add source drill-down and missing-data disclosure.
  - [ ] Add notification, action owner and approval.
  - [ ] Add superseded/failed retry handling.
- **Acceptance:** scheduled report contains traceable values, explicit missing
  data, max five ranked items and no AI-recalculated accounting figures.

#### `[Feature] HR-01 — Build HR policy and employee copilot`

- **Epic:** HR AI
- **Status:** Blocked by BLK-02, BLK-09 | **Priority:** P2 | **Size:** M
- **Labels:** `hr`, `rag`, `privacy`, `workflow`
- **Dependencies:** SEC-03, VER-05
- **Tech notes:** isolate HR knowledge and employee data from broad office
  administration access. Use approved policy sources, effective dates and
  onboarding checklists; do not expose payroll or PII without specific grant.
- **Tasks:**
  - [ ] Define HR data/source classification.
  - [ ] Add policy retrieval and effective-date filter.
  - [ ] Add onboarding/offboarding checklist.
  - [ ] Add employee self-service scope and human handoff.
  - [ ] Add PII redaction and audit.
  - [ ] Add HR role UAT.
- **Acceptance:** HR users receive scoped answers and tested denials for payroll,
  employee and cross-department requests.

#### `[Feature] MKT-01 — Add marketing content agent`

- **Epic:** Marketing AI
- **Status:** Blocked by IMG-01, BLK-09 | **Priority:** P2 | **Size:** M
- **Labels:** `marketing`, `content`, `ai`, `workflow`
- **Dependencies:** IMG-01, VER-05
- **Tech notes:** ground generation in approved project/brand knowledge and
  current inventory/pricing policies. Treat generated copy as draft until
  reviewed; preserve project version and source references.
- **Tasks:**
  - [ ] Define brand/project content templates.
  - [ ] Add approved-context retrieval and stale warning.
  - [ ] Add copy generation and image handoff.
  - [ ] Add review, comments and publish status.
  - [ ] Add prohibited claims and channel checks.
  - [ ] Add content/version export.
- **Acceptance:** marketing drafts cite current approved context and cannot
  publish without required review.

#### `[Feature] DOC-01 — Add report/document drafting and export`

- **Epic:** Knowledge work
- **Status:** Blocked by BLK-09 | **Priority:** P2 | **Size:** M
- **Labels:** `documents`, `reporting`, `export`, `rag`
- **Dependencies:** VER-05
- **Tech notes:** create a citation-preserving intermediate representation
  before rendering DOCX/PDF. Store draft, reviewer, source versions and export
  version; use escaping/sanitization for model content.
- **Tasks:**
  - [ ] Add approved templates for report/proposal/official draft.
  - [ ] Build citation-preserving structured draft model.
  - [ ] Add DOCX/PDF export and safe rendering.
  - [ ] Add review comments and version history.
  - [ ] Add permission and export audit.
  - [ ] Test unsupported/missing-source states.
- **Acceptance:** exported document reproduces approved content and citations
  with an immutable version record.

#### `[Feature] WORK-01 — Build bounded AI workflow agent`

- **Epic:** Agent automation
- **Status:** Backlog / gated by SEC-03, OPS-03, RUN-01 | **Priority:** P2 | **Size:** XL
- **Labels:** `agent`, `workflow`, `security`, `dagster`
- **Dependencies:** SEC-03, OPS-03, RUN-01
- **Tech notes:** use LangGraph/RAG patterns plus Dagster for durable or long
  runs. Every tool gets an explicit permission, input/output schema, timeout,
  idempotency and approval boundary; no arbitrary tool invocation.
- **Tasks:**
  - [ ] Define workflow manifest and finite tool registry.
  - [ ] Add planner/executor separation and human approval gates.
  - [ ] Add dry-run and bounded step/cost limits.
  - [ ] Add idempotency, retry, cancellation and replay.
  - [ ] Persist run state, evidence and audit.
  - [ ] Add permission tests for every tool.
- **Acceptance:** a workflow cannot exceed authorized tools/steps/cost and every
  consequential action has a durable evidence and approval record.

#### `[UX] UX-01 — Standardize product loading/error/stale states`

- **Epic:** Enterprise UX
- **Status:** Backlog / gated by OPS-03 | **Priority:** P2 | **Size:** M
- **Labels:** `frontend`, `ux`, `accessibility`
- **Dependencies:** OPS-03
- **Tech notes:** centralize API error normalization, empty/retry/stale states and
  safe rendering in shared dashboard JavaScript. Avoid mock values and never use
  raw HTML for untrusted/model/document content.
- **Tasks:**
  - [ ] Define shared loading, empty, error, timeout and stale components.
  - [ ] Normalize API errors and request IDs.
  - [ ] Add safe text/Markdown rendering rules.
  - [ ] Add keyboard, focus and mobile behavior.
  - [ ] Add duplicate-submit/cancellation handling.
  - [ ] Add component/browser regression tests.
- **Acceptance:** critical screens have deterministic states, accessible
  navigation and no unsafe model/document rendering.

#### `[QA] TEST-01 — Add browser and failure-injection regression suite`

- **Epic:** Quality engineering
- **Status:** Backlog / gated by QA-01, UX-01 | **Priority:** P2 | **Size:** M
- **Labels:** `test`, `playwright`, `reliability`, `accessibility`
- **Dependencies:** QA-01, UX-01
- **Tech notes:** add browser tests around real routes and test-only fixtures.
  Failure-injection tests should cover network/provider/Redis/DB/Dagster while
  preserving deterministic cleanup and parallel test isolation.
- **Tasks:**
  - [ ] Add desktop and mobile smoke suites.
  - [ ] Add chat, dashboard, knowledge and survey workflows.
  - [ ] Add accessibility smoke checks.
  - [ ] Add provider/DB/Redis/Dagster fault cases.
  - [ ] Add cache and duplicate-submit race tests.
  - [ ] Publish artifacts/screenshots only for failures.
- **Acceptance:** CI reports stable browser and fault-test results without
  exposing sensitive fixtures or test data.

### 7.6 Decision cards

Decision cards may be imported as GitHub issues with label `decision`, assignee
Product Owner/Architecture and status `Blocked`. Close each only when the
decision is recorded in the linked ADR or requirement.

| Decision ID | GitHub-ready title | Tasks / evidence required |
|---|---|---|
| BLK-01 | `[Decision] Confirm enterprise source systems and connector scope` | [ ] list DB/CRM/ERP/file sources; [ ] provide schema/API sample; [ ] assign owner; [ ] state refresh SLA and read/write boundary |
| BLK-02 | `[Decision] Approve data ownership, classification and scope matrix` | [ ] tenant/legal-entity/project IDs; [ ] owner per source; [ ] public/internal/partner rules; [ ] retention/deletion/classification |
| BLK-03 | `[Decision] Approve chat history retention policy` | [ ] off/TTL/audit-only/consent mode; [ ] channels and data types; [ ] legal owner; [ ] user deletion expectations |
| BLK-04 | `[Decision] Approve SSO claims, role mapping and MFA policy` | [ ] 12-role IdP mapping; [ ] tenant/entity/project claims; [ ] MFA roles; [ ] offboarding and break-glass flow |
| BLK-05 | `[Decision] Approve SLO, capacity and recovery targets` | [ ] concurrency; [ ] p95 latency; [ ] uptime; [ ] RPO/RTO; [ ] backup window; [ ] budget/hardware assumptions |
| BLK-06 | `[Decision] Approve AI providers, data residency and model policy` | [ ] allowed providers/models/regions; [ ] data processing terms; [ ] denied data classes; [ ] prompt/image retention; [ ] budget |
| BLK-07 | `[Decision] Confirm ChatGPT integration mode and audience` | [ ] GPT Action/Search choice; [ ] authorized users/tenants; [ ] gateway host; [ ] OAuth issuer; [ ] security sign-off |
| BLK-08 | `[Decision] Confirm on-prem platform topology and resources` | [ ] VM/Kubernetes; [ ] CPU/RAM/GPU/storage; [ ] network/TLS/DNS; [ ] secret store; [ ] backup target; [ ] operations owner |
| BLK-09 | `[Decision] Select pilot use cases and measurable KPI baseline` | [ ] select 1–3 use cases; [ ] business owner; [ ] baseline; [ ] UAT users/data; [ ] acceptance KPI and stop/go criteria |

---

## 8. Backlog chờ quyết định / blocked

| ID | Decision cần từ khách hàng / phụ trách | Chặn card |
|---|---|---|
| BLK-01 | Danh sách database, CRM, ERP, file share và API của từng phòng ban | ING-01, ING-02 |
| BLK-02 | Data owner, mã pháp nhân/dự án, retention, deletion và classification matrix | SEC-03, DATA-01, RET-01 |
| BLK-03 | Chính sách lưu lịch sử hội thoại: tắt, TTL, consent hay audit-only | VER-04, RET-01 |
| BLK-04 | Identity claim/group mapping cho 12 role; quy trình MFA/offboarding | SEC-04 |
| BLK-05 | Mức concurrency, p95 latency, RPO/RTO, uptime và cửa sổ backup mong muốn | SCALE-01, OPS-02, RUN-01 |
| BLK-06 | Provider AI được phép, data processing terms, region và danh mục dữ liệu không được gửi ra ngoài | DATA-01, COST-01, IMG-01 |
| BLK-07 | ChatGPT GPT Action hay Search Plugin giao thức cụ thể; danh sách người được dùng | GPT-01 |
| BLK-08 | Tài nguyên on-prem: VM/Kubernetes, CPU/GPU, storage, network, secret store và reverse proxy | OPS-01 |
| BLK-09 | 1–3 use case pilot và baseline KPI; tránh triển khai đồng loạt 11 phòng ban | EXEC-01, SALES-01, LAW-01, HR-01 |

## 9. Delivery waves đề xuất

### Wave 0 — 2 tuần: xác nhận kiến trúc và UAT

- Chốt BLK-01 đến BLK-09.
- Chọn 1 tenant/pilot và 2–3 use case.
- Chốt threat model, data map, role/scope và nguồn dữ liệu.
- Freeze schema/API contract cho pilot.

### Wave 1 — 4–6 tuần: Security & knowledge foundation

- SEC-01 → SEC-04
- VER-01 → VER-05
- OPS-01, OPS-03, QA-01
- Hoàn thiện document ingestion + OCR tối thiểu + citation/audit

### Wave 2 — 4–6 tuần: Data integration & executive value

- ING-01, ING-02, ING-03
- KPI-01, SCALE-01, RET-01
- GPT-01/02 nếu access và legal approval đã có
- UAT pilot theo phòng ban

### Wave 3 — 4–8 tuần: AI Agents & image/content

- IMG-01
- LAW-01 / INV-01 / SALES-01 / EXEC-01 theo use case được chọn
- DOC-01, WORK-01, UX-01
- Performance test và production cutover rehearsal

## 10. Recommended pull order

1. Mở `OPS-03`; chạy các decision `BLK-01` đến `BLK-09`
   song song với implementation không bị block.
2. Khi `BLK-08` chốt, thực hiện `OPS-01`; sau đó mở `VER-01`.
   Khi `BLK-05` chốt, thực hiện `OPS-02`.
3. Khi `BLK-04` chốt, thực hiện `SEC-04`; sau đó mở `VER-02`.
4. Sau policy/tenant gates, mở `DATA-01`, `DATA-02`, `VER-05`, `VER-06` và
   `QA-01`; không kéo UAT trước khi RLS và scoped authorization đạt evidence.
5. Khi source-system decisions xong, triển khai `ING-01`, `ING-02`, `ING-03`,
   `ING-04`, `RET-01`, `RUN-01` và `KPI-01`.
6. Sau khi metering/data pipeline ổn định, thực hiện `SCALE-01`, `COST-01`,
   `GPT-01`, `GPT-02`.
7. Chỉ kéo P2 theo 1–3 use case pilot đã có business owner, baseline KPI và
   approval.

## 11. AWS operating-cost estimation model

### 11.1 Scope and assumptions

Baseline cost trong mô hình này bao gồm toàn bộ production planning BOM:

1. EC2 Auto Scaling group chạy FastAPI backend và static frontend.
2. Dagster compute để ingest và background workflow.
3. Amazon Aurora PostgreSQL 18, Redis/ElastiCache và backup storage.
4. Amazon S3 lưu file gốc, upload và tài sản sinh ra.
5. Application Load Balancer, NAT Gateway, CloudWatch và AWS Support.
6. Gemini 3.8 cho chat/RAG/reasoning; Textract cho OCR; image generation model
   riêng cho tạo ảnh.

PostgreSQL và Redis có thể tự host trên EC2 để tiết kiệm chi phí, nhưng khi đó
phải cộng backup, patch, HA, recovery engineering và on-call; bảng estimate cuối
section dùng managed services để giảm operational risk. Dự án vẫn phải duy trì
kiến trúc có thể triển khai on-premise theo yêu cầu khách hàng; các con số dưới
đây chỉ là kịch bản tham khảo nếu vận hành trên AWS.

**Evidence boundary:** source hiện có PostgreSQL/pgvector, Redis, FastAPI,
Dagster và local `data/knowledge-uploads`; `boto3` dependency hiện có nhưng chưa
có application path lưu knowledge/upload lên S3. Aurora, ElastiCache,
CloudWatch, Textract, ALB/NAT, AWS Backup và AWS Support là **AWS target
architecture/cost assumptions**, không phải capability đã được deploy. Gemini
3.8 reasoning và `gemini-embedding-001` đã được cấu hình trong code; image
generation chưa được implement.

> **Pricing rule:** chỉ nhập `P_*` từ AWS Pricing Calculator, AWS billing
> estimate hoặc Gemini contract phù hợp với Region, tier và ngày quote. Không
> hard-code một giá đã tra cứu vào code. Đặc biệt, phải xác nhận model ID
> `gemini-3.8-flash` và tier Standard/Batch/Priority thực tế trước khi báo giá;
> nếu model được đổi tên hoặc retire, hệ thống phải fail cost estimation thay vì
> dùng nhầm bảng giá.

Tài liệu giá chính thức để refresh:

- [AWS EC2 On-Demand pricing](https://aws.amazon.com/ec2/pricing/on-demand/)
- [Amazon S3 pricing](https://aws.amazon.com/s3/pricing/)
- [Gemini Developer API pricing](https://ai.google.dev/gemini-api/docs/pricing)
- [Amazon Aurora pricing](https://aws.amazon.com/rds/aurora/pricing/)
- [Aurora PostgreSQL 18 availability](https://aws.amazon.com/about-aws/whats-new/2026/08/amazon-aurora-postgresql-18-4-17-10-16-14-15-18-14-23/)
- [Amazon ElastiCache pricing](https://aws.amazon.com/elasticache/pricing/)
- [Amazon VPC NAT Gateway pricing](https://aws.amazon.com/vpc/pricing/)
- [Elastic Load Balancing pricing](https://aws.amazon.com/elasticloadbalancing/pricing/)
- [Amazon CloudWatch pricing](https://aws.amazon.com/cloudwatch/pricing/)
- [AWS Backup pricing](https://aws.amazon.com/backup/pricing/)
- [Amazon Textract pricing](https://aws.amazon.com/textract/pricing/)
- [AWS Support pricing](https://aws.amazon.com/premiumsupport/pricing/)

### 11.2 Input variables

| Symbol | Input | Unit |
|---|---|---|
| `H` | Số giờ vận hành trong tháng, thường `730` | hour/month |
| `N_ec2` | Số EC2; production estimate dùng `2`, non-HA sample dùng `1` | instance |
| `P_ec2` | EC2 On-Demand hourly price theo instance type/Region | USD/hour |
| `S_ebs` | Dung lượng EBS root/data | GB-month |
| `P_ebs` | Giá EBS gp3 theo Region | USD/GB-month |
| `P_iops`, `P_throughput` | Phụ phí EBS IOPS/throughput vượt baseline | USD/month |
| `S0` | Dữ liệu S3 có trước đầu tháng | GB |
| `G` | Dữ liệu mới được lưu trong tháng | GB/month |
| `P_s3` | Giá S3 storage class áp dụng | USD/GB-month |
| `PUT`, `GET`, `LIST` | Số request S3 theo loại trong tháng | requests/month |
| `P_put`, `P_get`, `P_list` | Giá S3 request tương ứng | USD/1,000 requests |
| `X` | Data transfer internet egress chargeable sau free tier | GB/month |
| `P_x` | Giá data transfer out | USD/GB |
| `Q` | Số request Gemini của user/job trong tháng | requests/month |
| `F` | Hệ số retry/fallback/parallel calls; ví dụ `1.10` cho 10% | ratio |
| `T_prompt` | User/system prompt token trung bình/request | token/request |
| `T_context` | RAG/evidence/history token trung bình/request | token/request |
| `T_cached` | Input token được cache/giảm giá trung bình/request | token/request |
| `T_reason` | Thinking/reasoning token trong output | token/request |
| `T_output` | Text/function/structured output token ngoài reasoning | token/request |
| `T_embed` | Input token gửi tới embedding model trong tháng | token/month |
| `P_in`, `P_cache`, `P_out` | Giá Gemini input/cache/output | USD/1M tokens |
| `P_embed` | Giá embedding input, riêng khỏi Gemini 3.8 chat/reasoning | USD/1M tokens |
| `P_call` | Phí khác tính theo request/tool/grounding, nếu có | USD/call |
| `FX` | Tỷ giá để quy đổi sang VNĐ | VND/USD |
| `C` | Hệ số contingency, dùng `0.20` cho ước tính pilot | ratio |
| `B_VND` | Ngân sách vận hành hàng tháng đã duyệt | VND/month |
| `Active_users` | Số người dùng thực tế phát sinh request trong tháng | users/month |
| `Other_service_USD` | Chi phí phụ trợ ngoài các line item đã mô hình hóa | USD/month |
| `N_aurora`, `P_aurora` | Writer/reader Aurora DB instance và hourly price | instance, USD/hour |
| `S_aurora`, `P_aurora_storage` | Aurora cluster storage và storage rate | GB, USD/GB-month |
| `Aurora_io_million`, `P_aurora_io` | Aurora Standard I/O requests và rate | million I/O, USD/million |
| `N_redis`, `P_redis` | Số Redis node và hourly price | node, USD/hour |
| `N_dagster`, `P_dagster` | Số worker EC2 và hourly price | instance, USD/hour |
| `S_dagster_ebs` | EBS của Dagster worker | GB-month |
| `P_alb_h`, `LCU`, `P_lcu` | ALB hourly rate, LCU-hours và LCU rate | USD/hour, LCU-hour, USD/LCU-hour |
| `N_nat`, `P_nat_h`, `D_nat`, `P_nat_gb` | NAT count, fixed/data-processing rate | gateway, USD/hour, GB, USD/GB |
| `N_ipv4`, `P_ipv4_h` | Số public IPv4 và hourly surcharge | address, USD/hour |
| `P_cloudwatch` | CloudWatch logs/metrics/dashboard budget | USD/month |
| `S_backup`, `P_backup` | Backup/snapshot billable size và rate | GB-month, USD/GB-month |
| `P_support` | AWS Support plan fee hoặc percentage result | USD/month |
| `Pages_ocr`, `P_ocr` | OCR pages và feature-specific page rate | pages/month, USD/page |
| `N_image`, `P_image` | Số ảnh sinh và đơn giá/resolution/model | images/month, USD/image |

### 11.3 Formula chi phí EC2

```text
EC2_compute_USD = N_ec2 × H × P_ec2
EBS_USD         = S_ebs × P_ebs + P_iops + P_throughput
EC2_total_USD   = EC2_compute_USD + EBS_USD
```

Ví dụ một instance chạy liên tục:

```text
EC2_compute_USD = 1 × 730 × P_ec2
```

Baseline frontend tĩnh cùng API chỉ yêu cầu một instance. Production HA cần tối
thiểu hai instance và Load Balancer nên phải thay `N_ec2 >= 2` và thêm
`ALB_total_USD`, không được ẩn chi phí này trong chi phí API.

### 11.4 Formula chi phí S3

Ước tính average storage trong tháng khi dữ liệu tăng đều:

```text
Average_storage_GB = S0 + 0.5 × G
S3_storage_USD      = Average_storage_GB × P_s3
S3_request_USD      = (PUT / 1,000 × P_put)
                    + (GET / 1,000 × P_get)
                    + (LIST / 1,000 × P_list)
Transfer_USD         = X × P_x
S3_total_USD         = S3_storage_USD + S3_request_USD + Transfer_USD
```

Nếu có versioning, replication hoặc retention:

```text
Billable_storage_GB = Source_original_GB
                    + Old_versions_GB
                    + Replication_copy_GB
                    + Lifecycle_transition_GB
```

Không dùng số `1–5 TB` làm đầu vào trực tiếp mà không xác định lớp S3,
versioning, backup copy, retention và số request. Một file có thể tạo nhiều
PUT/GET/list operation trong quá trình upload, processing, retry và download.

### 11.5 Formula chi phí managed services và network

```text
Dagster_total_USD =
  N_dagster × H × P_dagster
  + S_dagster_ebs × P_ebs

Aurora_total_USD =
  N_aurora × H × P_aurora
  + S_aurora × P_aurora_storage
  + Aurora_io_million × P_aurora_io

Redis_total_USD =
  N_redis × H × P_redis

ALB_total_USD =
  H × P_alb_h + LCU × P_lcu

NAT_total_USD =
  N_nat × H × P_nat_h + D_nat × P_nat_gb

IPv4_total_USD =
  N_ipv4 × H × P_ipv4_h

Backup_total_USD =
  S_backup × P_backup

OCR_total_USD =
  Pages_ocr × P_ocr

Image_total_USD =
  N_image × P_image

Platform_services_USD =
  Dagster_total_USD
  + Aurora_total_USD
  + Redis_total_USD
  + ALB_total_USD
  + NAT_total_USD
  + IPv4_total_USD
  + P_cloudwatch
  + Backup_total_USD
  + P_support
```

Technical notes:

- Aurora backup không miễn phí nếu vượt cluster storage backup allowance; lưu
  cả Aurora automated backup, EBS/S3 snapshot và cross-region/Aurora copy trong
  `Backup_total_USD`.
- Aurora Standard bill storage và I/O riêng; Aurora I/O-Optimized có storage
  premium nhưng không tính per-I/O charge. Chọn mode sau khi đo `Aurora_io_million`.
- PostgreSQL 18 đã được AWS hỗ trợ cho Aurora, nhưng phải kiểm tra compatibility
  và version của `pgvector`, `postgis`, extensions/custom settings trước upgrade.
- Redis nên có tối thiểu hai node cho production nếu session loss không được chấp
  nhận. Một node chỉ phù hợp development hoặc pilot có degradation policy.
- NAT Gateway pricing gồm cả hourly fee và data-processing fee. Data transfer
  internet vẫn được tính ở `Transfer_USD`, không được double-count hoặc bỏ quên.
- CloudWatch cần budget riêng cho log ingestion, storage, metric, alarm và Logs
  Insights scan; việc bật debug log lâu dài có thể vượt estimate.
- AWS Support phải được tính theo plan/actual monthly charges; estimate dùng
  minimum fee và cần re-check khi AWS usage đủ lớn để áp dụng percentage.
- OCR forms/tables có thể đắt hơn plain text. `P_ocr` phải khớp feature API thực
  tế: DetectText, Forms, Tables, Queries, Expense hoặc ID.
- Image cost phải tách theo 1K/2K/4K resolution và model; không dùng text token
  pricing để ước lượng ảnh.

### 11.6 Formula chi phí Gemini 3.8

Token input hàng tháng:

```text
Chat_input_Mtokens =
  Q × F × (T_prompt + T_context) / 1,000,000

Cached_input_Mtokens =
  Q × F × min(T_cached, T_prompt + T_context) / 1,000,000

Uncached_input_Mtokens =
  max(0, Chat_input_Mtokens - Cached_input_Mtokens)

Output_Mtokens =
  Q × F × (T_output + T_reason) / 1,000,000

Gemini_token_USD =
  Uncached_input_Mtokens × P_in
  + Cached_input_Mtokens × P_cache
  + Output_Mtokens × P_out

Embedding_USD =
  T_embed / 1,000,000 × P_embed

Gemini_other_USD =
  Q × F × P_call

Gemini_total_USD =
  Gemini_token_USD + Gemini_other_USD
```

Lưu ý kế toán token:

- `T_context` phải đo từ RAG chunks thực tế, không chỉ câu hỏi người dùng.
- `T_reason` phải được cộng nếu Gemini bill reasoning/thinking tokens như output.
- Cache chỉ giảm phần input đủ điều kiện; không được trừ output.
- Retry/fallback phải xuất hiện trong `F`; không dùng `Q` thành công duy nhất.
- Grounding/tool calls có thể tính theo request riêng, vì vậy `P_call` không được
  gộp vào token price nếu bảng giá quy định khác.
- Embedding ingestion phải dùng bảng giá embedding model thực tế nếu không dùng
  Gemini 3.8; source hiện dùng `gemini-embedding-001`, nên tính riêng bằng
  `T_embed × P_embed`, không dùng giá chat `P_in`.

### 11.7 Formula tổng chi phí vận hành

```text
Operating_services_USD =
  EC2_total_USD
  + S3_total_USD
  + Platform_services_USD
  + Gemini_total_USD
  + Embedding_USD
  + OCR_total_USD
  + Image_total_USD
  + Other_service_USD

Forecast_USD =
  Operating_services_USD × (1 + C)

Forecast_VND =
  Forecast_USD × FX
```

Chi phí bình quân:

```text
Cost_per_request_USD = Forecast_USD / (Q × F)
Cost_per_user_USD    = Forecast_USD / Active_users
```

Nếu ngân sách hàng tháng là `B_VND`:

```text
Available_AI_USD =
  max(
    0,
    (B_VND / FX) / (1 + C)
    - EC2_total_USD
    - S3_total_USD
    - Platform_services_USD
    - OCR_total_USD
    - Image_total_USD
    - Other_service_USD
    - (T_embed / 1,000,000 × P_embed)
  )

T_cache =
  min(T_cached, T_prompt + T_context)

Average_Gemini_cost_per_request_USD =
  ((T_prompt + T_context - T_cache) / 1,000,000 × P_in)
  + (T_cache / 1,000,000 × P_cache)
  + ((T_output + T_reason) / 1,000,000 × P_out)
  + P_call

Max_requests =
  floor(Available_AI_USD / (
    F × Average_Gemini_cost_per_request_USD
  ))
```

Nếu `Average_Gemini_cost_per_request_USD = 0`, quota không thể suy ra từ token
cost; bắt buộc cấu hình request-rate limit riêng.

### 11.8 Planning worksheet example

Ví dụ sau chỉ minh họa công thức; thay toàn bộ `P_*` và `FX` bằng price/quote
được phê duyệt ngày triển khai.

| Input mẫu | Giá trị |
|---|---:|
| EC2 | `1`, `730` giờ/tháng |
| `P_ec2` | quote EC2 Region/instance |
| EBS | `200 GB` |
| S3 đầu tháng | `1,000 GB` |
| Dữ liệu mới S3 | `100 GB/tháng` |
| Gemini requests | `30,000/tháng` |
| Prompt/context input | `2,500 token/request` |
| Output/reasoning | `800 token/request` |
| Retry/fallback `F` | `1.10` |
| Contingency | `20%` |

```text
Monthly_EC2 =
  1 × 730 × P_ec2 + 200 × P_ebs + P_iops + P_throughput

Monthly_S3_storage =
  (1,000 + 0.5 × 100) × P_s3

Monthly_Gemini_input  = 30,000 × 1.10 × 2,500 / 1,000,000
                      = 82.5M input tokens before cache

Monthly_Gemini_output = 30,000 × 1.10 × 800 / 1,000,000
                      = 26.4M output tokens

Monthly_Gemini =
  Uncached_input_Mtokens × P_in
  + Cached_input_Mtokens × P_cache
  + 26.4 × P_out
  + 30,000 × 1.10 × P_call

Monthly_Embedding =
  T_embed / 1,000,000 × P_embed

Final_monthly_VND =
  (Monthly_EC2 + Monthly_S3_storage + S3_requests
   + Data_transfer + Platform_services_USD
   + Monthly_Gemini + Monthly_Embedding
   + OCR_total_USD + Image_total_USD
   + Other_service_USD)
  × 1.20 × FX
```

### 11.9 Actual planning estimate for 30–50M VND/month

**Pricing snapshot:** 2026-12-11, Region `ap-south-1` Mumbai, on-demand,
730 giờ/tháng, `FX = 26,000 VND/USD`, contingency `20%`, chưa gồm VAT.
Các rate dưới đây là planning rates làm tròn từ AWS public price list/AWS
pricing pages: EC2 `t3.medium` khoảng `$0.0448/hour`, EBS gp3
`$0.0912/GB-month`, ElastiCache `cache.t3.small` khoảng `$0.043/hour`, ALB
`$0.0239/hour + $0.008/LCU-hour`, NAT `$0.056/hour + $0.056/GB`, S3 Standard
khoảng `$0.025/GB-month`. Aurora PostgreSQL-compatible `db.t3.medium` planning
rate khoảng `$0.118/hour` mỗi writer/reader instance; Aurora Standard planning
proxy dùng `$0.10/GB-month` cluster storage và `$0.20/million I/O`. Finance phải
refresh các rate này theo Aurora pricing của `ap-south-1` trong AWS Pricing
Calculator trước PO hoặc go-live. Đây là cost estimate cho AWS reference
deployment, không thay đổi yêu cầu triển khai on-premise của khách hàng.

**Workload được giả định cho estimate:**

- 20–50 người dùng; 50,000 request/tháng.
- Trung bình 2,500 input tokens và 800 output/reasoning tokens/request.
- Estimate quy đổi toàn bộ 50,000 request theo Gemini 3.8 reasoning để thận
  trọng; implementation hiện có thể dùng chat model nhẹ hơn cho một số request,
  nên metering thật phải phân tách theo model/tier.
- 60% eligible input sử dụng cache.
- 20 triệu embedding tokens cho indexing/tháng; retry/fallback `1.10`.
- Embedding được tính riêng bằng `gemini-embedding-001` Standard rate
  `$0.15/1M input tokens`, không dùng Gemini 3.8 chat rate.
- 2 TB S3 average, 150 GB NAT throughput, 20,000 OCR pages.
- 300 ảnh 1K/tháng.
- Aurora PostgreSQL 18 writer + reader, Redis hai node, API hai EC2 và hai NAT
  Gateway; pin Aurora engine `18.4`.
- Aurora cluster storage dự tính 200 GB và 20 triệu I/O/tháng ở Aurora Standard.
- Kiểm tra service availability `ap-south-1` cho Textract feature thực sự dùng
  trước go-live; nếu feature chưa có trong Region, chuyển OCR endpoint/region
  hoặc dùng on-EC2 OCR và tính lại data-transfer/compliance.

| Cost item | Planning assumption | USD/month | VND/month |
|---|---|---:|---:|
| EC2 API + frontend | 2 × `t3.medium`, 100 GB gp3 mỗi node | 84 | 2,184,000 |
| Dagster compute | 1 × `t3.medium`, 100 GB gp3 | 42 | 1,092,000 |
| Aurora PostgreSQL 18 | 2 × `db.t3.medium` (~$172 compute), 200 GB Standard storage + 20M I/O | 196 | 5,096,000 |
| ElastiCache Redis | 2 × `cache.t3.small`, session/cache workload | 65 | 1,690,000 |
| S3 | Khoảng 2 TB Standard + requests/egress allowance | 60 | 1,560,000 |
| Application Load Balancer | Fixed hours + low-traffic LCU estimate | 24 | 624,000 |
| NAT Gateway | 2 gateways, 150 GB processing + public IPv4 allowance | 97 | 2,522,000 |
| CloudWatch | Log ingestion, retention, metrics, alarms và query scan | 35 | 910,000 |
| Backup storage/testing | Aurora/EBS/S3 incremental copy và restore test allowance | 23 | 598,000 |
| AWS Support | Business Support+ minimum planning line | 29 | 754,000 |
| Gemini 3.8 text/reasoning | 50k requests; $0.75 input, $0.075 cache, $3.75 output per 1M | 212.44 | 5,523,440 |
| Gemini Embedding 001 | 20M ingestion tokens at $0.15 per 1M | 3.00 | 78,000 |
| OCR / Textract | 20,000 plain-text pages at $0.0015/page planning proxy; verify Mumbai/API feature rate | 30 | 780,000 |
| AI image generation | 300 1K images at $0.0336/image planning proxy for selected model | 10 | 260,000 |
| **Subtotal** | Production planning BOM | **910.44** | **23,671,440** |
| Contingency 20% | Price/usage variance, retry, logging and S3 request growth | 182.09 | 4,734,340 |
| **Estimated monthly total** | **Under 30M VND; recommended operating budget 30M VND** | **1,092.53** | **28,405,780** |

Budget interpretation:

- **30M VND plan:** estimate còn khoảng **1.594M VND/tháng** headroom; chỉ phù hợp
  khi kiểm soát chặt token context, log retention và image/OCR volume.
- **40M VND plan:** còn khoảng **11.594M VND/tháng** cho tăng traffic, Aurora size,
  1–5 TB S3 growth, backup retention hoặc Gemini output dài hơn.
- **50M VND plan:** còn khoảng **21.594M VND/tháng**, đủ điều hành kỳ pilot nhưng
  vẫn không đồng nghĩa 5 TB storage, OCR forms/tables nặng hoặc AI image 4K sẽ
  không tự vượt ngân sách.

Gemini pricing guardrail: estimate trên dùng rate promotion Standard tier
`$0.75/$3.75` per 1M input/output tokens và cache `$0.075`, hiện tài liệu giá
ghi đến 2026-12-31. Nếu rate đổi thành `$1.50/$7.50` input/output vào
2027-01-01 và cache đọc đổi từ `$0.075` lên `$0.15/1M`, phần Gemini 3.8 chat
trong bảng tăng khoảng **$212.44/tháng**
(khoảng **5.52M VND**, trước contingency/FX impact). Embedding 001 giữ nguyên
`$0.15/1M` trong kịch bản này cho đến khi quote được refresh; tổng estimate có
thể lên khoảng **35.03M VND/tháng** sau contingency. Quota và budget alert phải
cập nhật trước ngày hết hiệu lực, không chờ invoice tháng sau.

Gemini sensitivity:

```text
Current Gemini estimate =
  55M uncached input × $0.75
  + 82.5M cached input × $0.075
  + 44M output × $3.75
  = $212.44/month

Embedding estimate =
  20M embedding input × $0.15
  = $3.00/month
```

Input variables nhạy cảm nhất là `T_context`, `T_output`, `T_reason`, cache hit
ratio và retry rate. Mỗi `+10,000,000` output tokens tại $3.75/1M làm tăng khoảng
$37.50/tháng, tức khoảng **975,000 VND** trước contingency và FX. Vì vậy quota
phải giới hạn response size và number of agent steps trước khi scale user.

| Scenario | Expected monthly range | Decision |
|---|---:|---|
| Pilot / one AZ | 20–30M VND | Chỉ pilot/UAT, downtime and restore risk accepted |
| Recommended estimate | 28.4–35.1M VND | Phù hợp workload và BOM; 30M là ceiling sát |
| High usage / 5 TB / longer output | 40–50M VND | Giới hạn request, S3 retention, OCR feature và context |
| Above 50M VND | >50M VND | Yêu cầu approval: decrease scope, lower-cost model/tier, or increase budget |

### 11.10 Cost controls required before pilot

- Ghi nhận token/model/operation usage ngay tại provider adapter và background
  worker; không suy đoán token từ nội dung sau khi response.
- Tag AWS resources theo tenant/project/environment để đối soát Cost Explorer.
- Có dashboard chi phí dự kiến, thực tế, variance và cost/request.
- Alert tại 75%, 90% và 100% budget; chặn, throttle hoặc chuyển sang model rẻ
  phải là policy được duyệt.
- Reconcile tối thiểu hàng tháng; pricing/FX snapshot phải kèm vào báo cáo.
- Thực hiện load test để tìm `T_context`, `T_output`, `F`, S3 request amplification
  và egress thực tế trước khi chốt quote.
- Chạy một kịch bản 30–50M VNĐ/tháng để ra `Max_requests`; không chỉ ước lượng
  tổng chi phí.
- Nghiệm thu cần đối chiếu bill thực tế của từng line item trong bảng 11.9;
  `Other_service_USD`, tax, committed discount và credit không được làm tối đi.

## 12. Báo cáo trạng thái cho stakeholder

### Có thể demo ngay

- Enterprise dashboard và tenant knowledge CRUD.
- Upload và RAG tài liệu PDF/DOCX/XLSX/PPTX/TXT/Markdown.
- Approval/visibility/version cho knowledge source.
- Enterprise chat có analytics, entity resolution và citation.
- Executive brief, investment pipeline, project performance.
- Customer profile và survey có version/response/analytics.
- AI provider Google/OpenAI/OpenRouter và các channel hiện có.

### Chưa nên cam kết production

- OCR scan/image và technical drawing.
- Connector real-time CRM/ERP/database doanh nghiệp.
- Resource-level access grant hoàn chỉnh.
- Scale 1–5 TB hoặc 100–1.000 tài liệu/ngày.
- ChatGPT authorized Search/GPT integration qua API Gateway.
- Tạo hình ảnh.
- Cost quota 30–50 triệu VNĐ/tháng.
- Backup/restore, HA, monitoring và UAT production.

### Ngoài phạm vi hiện tại

- Tích hợp hoặc nâng cấp Zalo OA: hệ thống có connector nhưng khách hàng không
  có nhu cầu trong khảo sát này.
- AI tự ký hợp đồng, tự duyệt đầu tư, tự đổi giá/inventory hoặc tự quyết định
  pháp lý: không đưa vào scope.
