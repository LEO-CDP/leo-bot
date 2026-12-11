# LeoBot Production Readiness TODO

> Repository-wide engineering backlog based on the `main` tree at audit commit
> `54a0d361a510d571a35d333d20bc6011c80bcd8f`.
>
> The repository tree contains 301 tracked files across the FastAPI application,
> LeoAI/RAG, tenant knowledge, CDP integration, routers, Dagster pipelines,
> SQL, frontend assets, deployment scripts, tests, and documentation.
>
> **Audit status:** this is a structured static review and production-readiness
> backlog, not a claim that all 301 files have been line-by-line reviewed or that
> runtime defects have been reproduced. Items marked `[AUDIT]` require deeper
> validation before being called bugs. Check items off only after implementation
> and evidence (tests, migration, CI run, or deployment verification) exist.

## Severity and execution rules

- **P0 — Critical:** security boundary, tenant isolation, credential exposure, data loss, or production outage risk. Resolve before production exposure.
- **P1 — High:** correctness, resilience, operational visibility, or scaling gap likely to affect real users. Resolve before broad rollout.
- **P2 — Medium:** maintainability, performance, developer workflow, or quality improvements.
- **P3 — Low:** cleanup, consistency, documentation, and non-blocking enhancements.

Recommended order: P0 security and data integrity → P1 correctness/reliability → P1 operations/scaling → P2 architecture/maintainability → P3 cleanup.

---

# 1. Frontend

**Scope:** `resources/js/**`, `resources/css/**`, `resources/templates/**`, browser-facing chat, admin dashboard, surveys, embedded clients.

- [ ] **P1 [AUDIT]** Define a single API client contract for admin, chatbot, survey, and embedded experiences: base URL, auth/session propagation, timeout, cancellation, retry policy, and normalized errors.
- [ ] **P1 [AUDIT]** Review every privileged UI action against server-side authorization; hiding a button or menu must never be treated as access control.
- [ ] **P1 [AUDIT]** Add safe rendering rules for user-, model-, and document-supplied content. Prefer text nodes; sanitize any intentionally supported Markdown/HTML and test XSS payloads.
- [ ] **P1 [AUDIT]** Review token/session handling in browser storage, query strings, redirects, logs, and referrers. Remove bearer/session secrets from URLs where possible; use secure, HttpOnly, SameSite cookies where the flow supports them.
- [ ] **P1 [AUDIT]** Verify CSP compatibility and remove unsafe inline script/style requirements rather than weakening the policy.
- [ ] **P1 [AUDIT]** Add deterministic loading, empty, error, retry, timeout, and stale-data states to chat, knowledge sources, surveys, and dashboard screens.
- [ ] **P1 [AUDIT]** Ensure chat streaming or long-running actions handle cancellation, duplicate submits, reconnects, and out-of-order responses.
- [ ] **P2 [AUDIT]** Split large frontend entry points into feature modules with explicit dependencies and shared utilities. In particular review `resources/js/admin/dashboard/app.js` (~206 KB), `leocdp.chatbot.js`, and `leocdp.agents.js`.
- [ ] **P2 [AUDIT]** Remove duplicate DOM, formatting, validation, and request logic across admin/dashboard/chat/survey scripts; keep one shared implementation per concern.
- [ ] **P2 [AUDIT]** Add consistent input validation and accessible form semantics: labels, keyboard navigation, focus management, status announcements, and mobile layouts.
- [ ] **P2 [AUDIT]** Add frontend dependency inventory, lockfile strategy, vulnerability scanning, and reproducible asset build steps.
- [ ] **P2** Extend browser tests for mobile chat, observer, agent, dashboard, knowledge source, and survey workflows; include accessibility smoke tests.
- [ ] **P3** Establish a frontend lint/format convention and remove dead code, unused styles, and obsolete UI paths after confirming no runtime references.

# 2. APIs & Backend Logic

**Scope:** `leobot_apps/main_app.py`, `leobot_router/**`, `leoai/**`, `leocdp/**`, `gcloud_functions/**`.

- [ ] **P0** Replace the wildcard CORS policy in `leobot_apps/main_app.py` with an explicit environment-configured origin allowlist. Do not combine wildcard origins with credentialed requests.
- [ ] **P0** Remove the hard-coded `admin/password` credential fallback in `leobot_apps/main_config.py:get_current_user`; if the dependency is unused, delete it after confirming no route imports it. Authentication must fail closed when secrets are absent.
- [ ] **P0** Remove the hard-coded database credential from `leoai/infrastructure/database.py:DEFAULT_DATABASE_URL`; require a secret-managed DSN outside local development and fail fast on missing production configuration.
- [ ] **P0 [AUDIT]** Trace tenant identity from authenticated principal → router → service → repository → database connection for every tenant-scoped endpoint. Never accept an authoritative tenant ID from an untrusted request body/header.
- [ ] **P0 [AUDIT]** Verify every admin, tenant-knowledge, survey-management, import/export, and enterprise-chat route has the correct authentication, role, permission, and tenant checks.
- [ ] **P0 [AUDIT]** Verify webhook signature/token validation for Facebook and Zalo, replay protection where supported, payload size limits, and safe handling of malformed or duplicate events.
- [ ] **P1** Extract shared request validation, error mapping, pagination, authentication dependencies, and response serialization into common components. Keep channel-specific parsing and transport adapters separate.
- [ ] **P1 [AUDIT]** Standardize async behavior: no blocking network, filesystem, database, or AI SDK calls on FastAPI's event loop. Use async clients or bounded worker threads.
- [ ] **P1 [AUDIT]** Add request correlation IDs and propagate them through API → RAG → provider → database → queue/Dagster logs.
- [ ] **P1 [AUDIT]** Define stable API error contracts (error code, safe message, request ID); do not leak SQL, provider responses, stack traces, tokens, or internal paths to clients.
- [ ] **P1 [AUDIT]** Add request body, upload, prompt, response, and concurrency limits at API boundaries. Validate all numeric settings and reject invalid configuration at startup.
- [ ] **P1 [AUDIT]** Review idempotency for chat submissions, survey responses, imports, webhook events, and ingestion requests.
- [ ] **P1 [AUDIT]** Review timeout and retry budgets for every external integration; retries must be bounded and safe for non-idempotent operations.
- [ ] **P1 [AUDIT]** Review SSRF controls in URL ingestion and web-page fetching: allowed schemes, DNS/IP validation, private/link-local/metadata address blocking, redirect re-validation, response-size limits, content types, and timeouts.
- [ ] **P1 [AUDIT]** Review file upload handling for path traversal, MIME spoofing, archive/XML bombs, malformed PDF/DOCX/XLSX, decompression limits, temporary-file cleanup, and tenant ownership.
- [ ] **P1 [AUDIT]** Ensure user messages, prompts, email addresses, phone numbers, tokens, and uploaded document contents are not logged in plaintext unless explicitly justified and protected.
- [ ] **P2** Use dependency injection/app lifespan for clients, repositories, queues, and services instead of module-level mutable singletons where lifecycle or test isolation matters.
- [ ] **P2** Define service interfaces and data-transfer models at module boundaries; keep HTTP concerns out of domain/service classes and SQL concerns out of routers.
- [ ] **P2** Review oversized modules and split by bounded responsibility, not arbitrary line count. Prioritize `rag_agent.py`, `tenant_knowledge_service.py`, `tenant_knowledge_repository.py`, and admin routers.
- [ ] **P2** Consolidate duplicated validation, tenant checks, serialization, cache invalidation, and audit-event creation into shared domain services.
- [ ] **P2** Add contract tests for public APIs and backward-compatibility tests for existing chat, webhook, CDP, and admin clients.
- [ ] **P3** Remove stale comments, dead code, unused imports, and obsolete compatibility branches after usage is verified.

# 3. Database & Storage

**Scope:** `leoai/infrastructure/database.py`, `leoai/chat/storage.py`, tenant repository/models, `leocdp/**`, `sql_scripts/**`, PostgreSQL and Redis configuration.

- [ ] **P0 [AUDIT]** Confirm production PostgreSQL uses a dedicated non-superuser, non-`BYPASSRLS` application role. The schema comments explicitly note that RLS does not protect superusers or bypass roles.
- [ ] **P0 [AUDIT]** Verify RLS is enabled and forced on every tenant-owned table, including newly added tables and background-worker write paths. Add a schema test that compares tenant tables to RLS policies.
- [ ] **P0 [AUDIT]** Verify `app.tenant_id` is set transaction-locally on every connection/transaction and cannot leak between tenants. Standardize connection helpers and test pooled connections.
- [ ] **P0 [AUDIT]** Test cross-tenant read, insert, update, delete, foreign-key, vector-search, cache, and background-job isolation with two tenants and a global/shared tenant.
- [ ] **P1 [AUDIT]** Review all SQL for tenant predicates, correct composite joins, safe parameter binding, and indexes matching actual query patterns.
- [ ] **P1 [AUDIT]** Add explicit transaction boundaries for multi-step writes; verify rollback behavior for partial failures in knowledge replacement, survey publication/submission, imports, and profile sync.
- [ ] **P1 [AUDIT]** Review destructive SQL scripts and schema bootstrap behavior. Separate immutable migrations from repeatable seed scripts; require explicit confirmation/backups for destructive operations.
- [ ] **P1 [AUDIT]** Add migration versioning, upgrade/downgrade policy, schema drift checks, and a tested restore procedure.
- [ ] **P1 [AUDIT]** Validate vector dimensions, embedding model/version metadata, normalization, and index/operator compatibility across all ingestion and retrieval paths.
- [ ] **P1 [AUDIT]** Review uniqueness constraints and race conditions for upserts, chunk replacement, chat session creation, idempotency keys, and survey version publication.
- [ ] **P1 [AUDIT]** Add Redis key namespace conventions including tenant and environment; verify TTLs, eviction policy, persistence expectations, authentication, TLS, and network isolation.
- [ ] **P1 [AUDIT]** Verify cache keys include every authorization-relevant dimension (tenant, user/role where needed, agent, source/version, language, model/prompt version); prove no cross-tenant cache leakage.
- [ ] **P2** Consolidate database connection lifecycle and pooling. Current `db_utils.py` opens a new asyncpg connection per context; benchmark and choose bounded pooling for API and worker processes.
- [ ] **P2** Add query plans and performance baselines for vector retrieval, PostGIS nearby search, dashboard aggregations, and tenant knowledge listing.
- [ ] **P2** Add retention, archival, and deletion policies for chat history, uploaded files, embeddings, sessions, audit events, and profile data.
- [ ] **P2** Document backup frequency, point-in-time recovery, RPO/RTO, encryption at rest, and periodic restore drills.
- [ ] **P3** Standardize schema naming, timestamp conventions, JSONB metadata contracts, and database comments.

# 4. Authentication & Permissions

**Scope:** Keycloak, local dashboard login, Redis sessions, executive permissions, tenant roles, public endpoints.

- [ ] **P0 [AUDIT]** Verify Keycloak JWT signature, issuer, audience, expiry, nonce/state, callback URL, and tenant claim validation; do not trust decoded userinfo alone as proof of token validity.
- [ ] **P0 [AUDIT]** Verify secure session cookie attributes, CSRF protections for cookie-authenticated mutations, session rotation at login/privilege change, logout invalidation, and absolute session expiry.
- [ ] **P0 [AUDIT]** Remove or strictly isolate development login paths from production. Production must not enable `LEOBOT_DEV_MODE` or accept development principals.
- [ ] **P0 [AUDIT]** Review all permission matrices for least privilege, default-deny behavior, role changes, and authorization checks on every data operation.
- [ ] **P1 [AUDIT]** Ensure public survey/chat routes expose only intended public data and enforce abuse controls independently of admin authentication.
- [ ] **P1 [AUDIT]** Audit OAuth redirect and return URLs against open redirect and host-header manipulation.
- [ ] **P1 [AUDIT]** Stop logging access-token prefixes and raw Keycloak userinfo responses in `leobot_admin_router.py`; log only safe identifiers and status codes.
- [ ] **P1 [AUDIT]** Ensure session IDs and bearer tokens are never emitted in URLs, analytics, logs, error reports, or browser referrers.
- [ ] **P2** Add automated role/permission matrix tests for CEO, Director, Sales, tenant admin, regular user, anonymous visitor, and cross-tenant identities.
- [ ] **P2** Add periodic session cleanup and operational tooling for forced logout/revocation.

# 5. Hosting & Deployment

**Scope:** `start_app.sh`, `stop_app.sh`, `restart_app.sh`, `dev_start.sh`, `start_dagster.sh`, Docker startup scripts, environment configuration.

- [ ] **P0 [AUDIT]** Define separate development, staging, and production configuration profiles. Fail startup on unsafe production flags, placeholder secrets, weak passwords, or missing required settings.
- [ ] **P1 [AUDIT]** Replace ad-hoc process/PID management with a production process supervisor or container orchestrator; define restart policy, graceful shutdown, and signal propagation.
- [ ] **P1 [AUDIT]** Verify Uvicorn worker count, Dagster webserver/daemon topology, and shared state behavior under multiple processes. Do not assume in-process caches are shared.
- [ ] **P1 [AUDIT]** Add readiness/liveness endpoints that check required dependencies separately and do not expose internal diagnostics publicly.
- [ ] **P1 [AUDIT]** Ensure deployment scripts never delete all logs or reset databases as a side effect of a normal restart. Make destructive operations separate, guarded commands.
- [ ] **P1 [AUDIT]** Pin and validate runtime versions; create reproducible dependency lock and deployment artifact.
- [ ] **P1 [AUDIT]** Add staging deployment, smoke tests, rollback procedure, and release/version metadata.
- [ ] **P2** Containerize API, worker, Dagster webserver/daemon, PostgreSQL, and Redis with health checks, non-root users, read-only filesystems where practical, and resource limits.
- [ ] **P2** Move secrets to a managed secret store; restrict filesystem permissions on environment files and staged uploads.
- [ ] **P2** Add deployment runbooks for database migration, Keycloak setup, worker startup, backup/restore, and incident recovery.

# 6. Cloud & Compute

**Scope:** AI provider clients, embeddings, Google Cloud Functions, external AI, geolocation, email, CDP, Dagster.

- [ ] **P1 [AUDIT]** Set explicit connect/read/total timeouts and bounded concurrency for every provider and external service.
- [ ] **P1 [AUDIT]** Add provider-specific retry/backoff only for retryable failures; avoid retry storms and duplicate writes.
- [ ] **P1 [AUDIT]** Add circuit breakers or equivalent degradation controls for unavailable AI providers, Redis, PostgreSQL, Keycloak, and CDP endpoints.
- [ ] **P1 [AUDIT]** Add token, request, image, embedding-batch, and document-size budgets; enforce tenant-level quotas and cost attribution.
- [ ] **P1 [AUDIT]** Verify CPU-bound parsing/embedding and synchronous SDK calls do not starve async workers.
- [ ] **P1 [AUDIT]** Review model/provider configuration at startup, including invalid provider names, missing API keys, incompatible model capabilities, and embedding dimension mismatches.
- [ ] **P2** Separate AI provider adapters, embedding adapters, model registry, prompt construction, and business orchestration behind small interfaces and dependency injection.
- [ ] **P2** Add provider contract tests for text, JSON/schema, image, timeout, rate-limit, malformed response, empty response, and fallback behavior.
- [ ] **P2** Benchmark cloud-function cold starts, Dagster worker concurrency, embedding throughput, and database connection pressure.
- [ ] **P2** Document cloud resource ownership, IAM least privilege, network boundaries, quotas, cost alerts, and regional resilience.

# 7. CI/CD & Version Control

**Scope:** `.github/**`, `pyproject.toml`, `requirements.txt`, scripts, Git workflow.

- [ ] **P0** Add CI gates for unit tests, static typing/linting, dependency vulnerability scan, secret scan, and SQL migration validation. Block merges on failures.
- [ ] **P1** Create a deterministic dependency lock (including transitive versions and hashes) and update it through reviewed automation.
- [ ] **P1** Add Python formatting/linting (for example Ruff), type checking, import checks, and a documented policy for suppressions.
- [ ] **P1** Add CI jobs for PostgreSQL + pgvector + PostGIS and Redis integration tests; run tenant RLS tests against a non-superuser app role.
- [ ] **P1** Run Python and JavaScript tests in CI. Ensure the test script reports skipped suites as skipped, not as a full pass.
- [ ] **P1** Add build artifact and deployment provenance, commit SHA/version metadata, and rollback tags.
- [ ] **P2** Add code ownership and review requirements for auth, tenant isolation, SQL migrations, deployment scripts, and AI safety boundaries.
- [ ] **P2** Add PR templates for risk, migration, security, performance, and test evidence.
- [ ] **P3** Remove stale branches and consolidate developer instructions after confirming active workflows.

# 8. Security & RLS

**Scope:** whole repository; API, database, browser, ingestion, files, integrations, secrets.

- [ ] **P0** Remove hard-coded credentials/default secrets and scan all tracked history for leaked secrets; rotate any credential that may have been committed.
- [ ] **P0 [AUDIT]** Complete a threat model covering tenant boundary bypass, prompt injection, data exfiltration, SSRF, stored/reflected XSS, CSRF, webhook spoofing, IDOR, and supply-chain compromise.
- [ ] **P0 [AUDIT]** Test database RLS under the actual production database role and all worker/maintenance roles.
- [ ] **P0 [AUDIT]** Verify tenant ownership for every object lookup and mutation (knowledge source, document, work run, survey, response, profile, touchpoint, chat session, export).
- [ ] **P1 [AUDIT]** Treat retrieved documents, user messages, web pages, and tool outputs as untrusted data; enforce prompt-injection-resistant system boundaries and tool authorization.
- [ ] **P1 [AUDIT]** Prevent secrets, private knowledge, internal real-estate records, and unauthorized tenant data from entering public chat context, model prompts, citations, or caches.
- [ ] **P1 [AUDIT]** Add upload malware/content scanning where risk requires it and store staged files outside the web root with opaque names and strict ownership.
- [ ] **P1 [AUDIT]** Enforce TLS for external services and database/cache connections in production; validate certificates by default.
- [ ] **P1 [AUDIT]** Add dependency and container image vulnerability management with patch SLAs.
- [ ] **P1 [AUDIT]** Add security event audit trails for login failures, privilege changes, source publication, data exports, destructive operations, and cross-tenant denial events.
- [ ] **P2** Add automated security tests (SAST, DAST, dependency audit, secret scan) and periodic penetration testing.
- [ ] **P2** Define data classification, retention, deletion, consent, and incident response procedures.

# 9. Rate Limiting & Abuse Prevention

**Scope:** chat, public surveys, webhooks, login, knowledge ingestion, AI calls, file uploads.

- [ ] **P1 [AUDIT]** Verify limits are enforced server-side and distributed across workers/instances; in-memory counters are insufficient for horizontally scaled deployments.
- [ ] **P1 [AUDIT]** Add separate limits for IP, visitor/session, authenticated user, tenant, route, provider, and expensive operation.
- [ ] **P1 [AUDIT]** Add stricter throttles and lockout/backoff for login, password reset, OTP, and webhook verification flows.
- [ ] **P1 [AUDIT]** Bound concurrent chat/RAG requests and per-tenant queued work; return explicit retry guidance when saturated.
- [ ] **P1 [AUDIT]** Add maximum request body, multipart upload, extracted text, chunk count, embedding batch, and response-token limits.
- [ ] **P2** Add abuse telemetry and configurable quota overrides with an auditable administrative trail.

# 10. Caching & CDN

**Scope:** Redis, chat/enterprise caches, dashboard caches, static resources, CDN/proxy configuration.

- [ ] **P1 [AUDIT]** Review cache key isolation and invalidation after knowledge-source updates, permissions changes, user changes, survey publication, and tenant data mutations.
- [ ] **P1 [AUDIT]** Set explicit TTLs, maximum payload sizes, serialization versions, and cache stampede protection.
- [ ] **P1 [AUDIT]** Ensure cached AI responses are invalidated when source versions, prompt versions, model versions, or access scopes change.
- [ ] **P2** Add CDN strategy for immutable static assets with content hashes and safe cache headers; never cache authenticated/private responses publicly.
- [ ] **P2** Measure hit rate, latency, memory, eviction, and cache failure behavior; define graceful fallback when Redis is unavailable.

# 11. Load Balancing & Scaling

**Scope:** FastAPI, Uvicorn, Redis, PostgreSQL, AI providers, profile workers, Dagster.

- [ ] **P1 [AUDIT]** Load-test chat and retrieval at expected concurrency with realistic tenant distribution, context sizes, and provider latency.
- [ ] **P1 [AUDIT]** Establish capacity limits for API workers, DB pool, Redis connections, AI provider concurrency, Dagster runs, and profile queue consumers.
- [ ] **P1 [AUDIT]** Verify queue backpressure, bounded retries, dead-letter handling, poison-message isolation, and idempotent job processing.
- [ ] **P1 [AUDIT]** Add graceful overload behavior: queue limits, 429/503 responses, timeouts, and tenant fairness.
- [ ] **P2** Separate latency-sensitive API traffic from ingestion, scraping, embedding, and batch analytics workers.
- [ ] **P2** Add horizontal scaling guidance and verify no component relies on local process memory or local disk for shared state.
- [ ] **P2** Add load tests for database connection exhaustion, Redis saturation, slow provider responses, and worker restarts.

# 12. Error Tracking & Logs

**Scope:** Python logging/structlog, API middleware, workers, Dagster, browser telemetry, external integrations.

- [ ] **P0** Remove logging of access-token prefixes and raw identity-provider responses in `leobot_router/leobot_admin_router.py`; never log credentials or full sensitive payloads.
- [ ] **P1** Standardize structured logs with timestamp, level, service, environment, request ID, tenant-safe identifier, operation, duration, and outcome.
- [ ] **P1 [AUDIT]** Redact secrets, session IDs, PII, prompts, document contents, and provider payloads before logs leave the process.
- [ ] **P1 [AUDIT]** Ensure exceptions preserve stack traces internally while client responses expose only safe error codes/messages.
- [ ] **P1** Add centralized error tracking for API, browser, worker, Dagster, and background jobs with release and correlation metadata.
- [ ] **P1** Define actionable alerts for error rate, latency, provider failures, queue age/depth, DB saturation, Redis failures, and ingestion failure rate.
- [ ] **P2** Add distributed tracing across API → RAG → AI provider → database/Redis → queue/Dagster.
- [ ] **P2** Add dashboards and SLOs for request latency, availability, answer generation, retrieval quality, ingestion throughput, and cost.
- [ ] **P3** Standardize log message naming and remove unstructured print/debug statements.

# 13. Availability & Recovery

**Scope:** application, PostgreSQL, Redis, object/staging storage, Keycloak, AI providers, Dagster, CDP.

- [ ] **P1 [AUDIT]** Define availability SLOs, RPO, RTO, dependency criticality, and degraded-mode behavior for each user-facing feature.
- [ ] **P1** Automate PostgreSQL backups and point-in-time recovery; test restoration on a schedule.
- [ ] **P1 [AUDIT]** Define Redis persistence/rebuild strategy for sessions, caches, and queues. Do not assume all Redis data is disposable.
- [ ] **P1 [AUDIT]** Ensure queue jobs survive process restart and can be retried without duplicate side effects.
- [ ] **P1 [AUDIT]** Add graceful degradation when AI providers, geolocation services, email, CDP, or Dagster are unavailable.
- [ ] **P1** Add health checks and alerts for API, worker, Dagster daemon/webserver, PostgreSQL, Redis, and external dependencies.
- [ ] **P2** Document and rehearse incident response, failover, credential rotation, data restoration, and recovery verification.
- [ ] **P2** Test backup restore, worker crash recovery, provider outage, Redis restart, and database failover in staging.

# 14. Testing & Quality Engineering

**Scope:** `tests/**` (feature-domain folders and `tests/load/`), test scripts and CI.

- [ ] **P0** Add regression tests for CORS, hard-coded credential removal, tenant authorization, and RLS isolation.
- [ ] **P1** Separate fast unit tests, service integration tests, database/RLS tests, browser tests, contract tests, and load tests.
- [ ] **P1** Ensure tests do not depend on developer-local `.env`, production credentials, live external APIs, or shared mutable data.
- [ ] **P1** Add deterministic fakes/mocks for AI providers, Redis, CDP, Keycloak, email, and external HTTP services.
- [ ] **P1** Add tests for failure paths: timeout, cancellation, malformed response, retry exhaustion, partial DB failure, duplicate event, and worker restart.
- [ ] **P1** Add end-to-end tenant isolation tests covering chat history, knowledge retrieval, enterprise records, surveys, cache, and background ingestion.
- [ ] **P1** Set minimum coverage gates for critical modules; prioritize security and domain behavior over raw line coverage.
- [ ] **P2** Expand K6 scenarios to include sustained load, spikes, soak, tenant fairness, provider latency, and failure injection.
- [ ] **P2** Make test fixtures own and clean up their DB/Redis resources; ensure parallel test execution is safe.

# 15. Architecture & OOP Refactoring

**Scope:** all Python modules, especially `leoai/**`, `leobot_router/**`, `leocdp/**`, and `dags_pipelines/**`.

- [ ] **P1** Define clear layers: transport/router → application service/use case → domain model/policy → repository/provider adapter.
- [ ] **P1** Use one shared interface/class per genuinely shared responsibility; do not create generic base classes that hide meaningful channel/provider differences.
- [ ] **P1** Apply dependency inversion: inject database, cache, AI, clock, HTTP, and queue dependencies so business logic can be tested without live infrastructure.
- [ ] **P1** Standardize provider strategies for text generation and embeddings while keeping provider-specific request details inside adapters.
- [ ] **P1** Extract common webhook processing while preserving Facebook/Zalo-specific verification, payload parsing, and response transport.
- [ ] **P1** Extract shared tenant authorization and audit policy; repositories should require explicit tenant context for tenant-scoped operations.
- [ ] **P2** Reduce `RAGAgent` orchestration responsibility by extracting explicit use cases/nodes for intent routing, context retrieval, place search, document chat, answer generation, and persistence.
- [ ] **P2** Split tenant knowledge service/repository by bounded contexts (sources/ingestion, projects/units, opportunities, surveys, enterprise chat, audit) while retaining shared transaction and tenant policy.
- [ ] **P2** Consolidate sync/async AI invocation into a single tested execution abstraction; avoid runtime method introspection scattered across business code.
- [ ] **P2** Use typed configuration objects with validation instead of scattered module-level `os.getenv` reads.
- [ ] **P2** Replace broad `Any`/untyped dictionaries at critical boundaries with Pydantic/dataclass domain contracts.
- [ ] **P2** Add architecture dependency rules to prevent routers importing SQL internals or domain services importing FastAPI request objects.
- [ ] **P3** Standardize naming, docstrings, typing, import ordering, and module-level constants.

# 16. Data Pipelines & Integrations

**Scope:** `dags_pipelines/**`, `gcloud_functions/**`, `leocdp/**`, seeding scripts, external integrations.

- [ ] **P1 [AUDIT]** Define data contracts and schema versions for CDP profile events, queue messages, ingestion events, and Dagster job config.
- [ ] **P1 [AUDIT]** Add idempotency keys, deduplication, retry policies, poison-message handling, and dead-letter workflows to profile and knowledge queues.
- [ ] **P1 [AUDIT]** Verify tenant context is applied to every pipeline read/write, including failure/status updates and maintenance jobs.
- [ ] **P1 [AUDIT]** Ensure staged upload references are tenant-owned, checksum-verified, expiry-managed, and deleted after successful/failed ingestion according to retention policy.
- [ ] **P1 [AUDIT]** Make ingestion status transitions explicit and concurrency-safe; test duplicate Dagster launches and worker retries.
- [ ] **P1 [AUDIT]** Bound scraping/enrichment fan-out, external API usage, and batch sizes; checkpoint long-running jobs.
- [ ] **P2** Add pipeline metrics for rows read/written, rejected records, duplicates, latency, retries, and last successful run.
- [ ] **P2** Version source schemas and transformations; validate input data before mutating canonical tables.
- [ ] **P2** Separate production pipeline code from seed/demo generators and one-off migration utilities.
- [ ] **P2** Add integration tests for profile producer/worker, Dagster knowledge ingestion, geo-place enrichment, and CDP sync.

# 17. Documentation & Developer Experience

**Scope:** root README, `docs/**`, scripts, environment examples, Copilot instructions.

- [ ] **P1** Document the actual production topology, trust boundaries, tenant context flow, data stores, workers, queues, and external dependencies.
- [ ] **P1** Document all required environment variables with type, default, secret classification, and environment-specific requirements. Keep examples placeholder-only.
- [ ] **P1** Document database bootstrap/migrations, RLS role setup, Keycloak realm/client setup, Redis configuration, and worker/Dagster deployment.
- [ ] **P1** Provide one canonical local setup/test command and one staging deployment/verification runbook.
- [ ] **P2** Reconcile README and docs with the actual current code; label deprecated architecture and experimental features.
- [ ] **P2** Document API contracts, webhook setup, rate limits, upload formats/limits, AI provider capabilities, and error codes.
- [ ] **P2** Add troubleshooting guides for common startup, DB, Redis, Keycloak, AI provider, and Dagster failures.
- [ ] **P3** Remove duplicated or obsolete setup instructions and keep `.env.example.txt` synchronized with configuration code.

---

# Initial findings from static inspection

These are concrete observations from the reviewed files; validate exploitability and runtime impact before treating them as confirmed incidents.

| Priority | Observation | Source | Required action |
|---|---|---|---|
| P0 | CORS allows all origins while credentials are enabled. | `leobot_apps/main_app.py` | Replace with explicit trusted origins and test browser behavior. |
| P0 | A Basic Auth helper contains literal `admin` / `password` credentials. | `leobot_apps/main_config.py:get_current_user` | Remove or make secret-backed; verify whether it is referenced. |
| P0 | A fallback PostgreSQL DSN embeds a literal username/password. | `leoai/infrastructure/database.py` | Remove production fallback and fail closed. |
| P0 | RLS schema comments explicitly warn that superuser/BYPASSRLS roles bypass isolation. | `sql_scripts/leo360_schema.sql` | Verify actual production roles and run cross-tenant tests. |
| P1 | Keycloak helper logs an access-token prefix and raw userinfo response at debug level. | `leobot_router/leobot_admin_router.py` | Remove token/payload logging and redact identity data. |
| P1 | Dependency declarations are broad/unpinned in multiple places; no lockfile appears in the repository tree. | `requirements.txt`, `pyproject.toml` | Lock dependencies and add automated update/security checks. |
| P1 | The application lifespan currently logs startup/shutdown but does not visibly manage the Redis/database/provider lifecycle. | `leobot_apps/main_config.py` | Define explicit app resource lifecycle and health checks. |
| P1 | `leobot_apps/main_workers.py` catches a worker exception, logs it, and returns; supervisor/restart semantics are not visible there. | `leobot_apps/main_workers.py` | Define restart/backoff, cancellation, and worker health policy. |
| P2 | `RAGAgent` coordinates intent, location, context, retrieval, prompt, generation, and persistence in one large class. | `leoai/chat/agent.py` | Extract use cases with stable contracts and regression tests. |
| P2 | Async PostgreSQL helper opens/closes a new connection per call. | `leoai/infrastructure/database.py` | Benchmark and introduce bounded pooling where appropriate. |
| P2 | Large frontend and tenant knowledge modules warrant responsibility and testability review. | `resources/js/admin/dashboard/app.js`, `leoai/enterprise/service.py`, `leoai/enterprise/repository.py` | Split by domain after mapping callers and contracts. |
| P2 | Test script expects a local `env/` virtualenv and runs Python and JS tests, but CI enforcement is not established by the reviewed files. | `run_unit_tests.sh`, repository workflow inventory | Make CI reproducible and enforce required checks. |

## Repository coverage map

The backlog is intended to cover the repository's maintained code families:

- Application entry/configuration: `leobot_apps/main_app.py`, `leobot_apps/main_config.py`, `leobot_apps/main_workers.py`.
- AI/RAG and enterprise knowledge: `leoai/**`.
- HTTP/channel integration: `leobot_router/**`.
- CDP clients and queue workers: `leocdp/**`.
- Dagster and data pipelines: `dags_pipelines/**`.
- Cloud functions: `gcloud_functions/**`.
- Frontend: `resources/js/**`, `resources/css/**`, `resources/templates/**`.
- Database: `sql_scripts/**`, `dockers/pgsql/**`.
- Operations: root shell scripts, Keycloak assets/configuration, environment examples.
- Quality: `tests/**`.

Binary assets, generated/demo seed data, screenshots, and course/reference documents are not treated as application logic; they still need ownership, retention, and repository hygiene review where appropriate.

## Definition of production-ready

- [ ] No known P0 security issue remains open.
- [ ] Tenant isolation is demonstrated by automated tests using production-equivalent non-superuser roles.
- [ ] Critical API, RAG, ingestion, survey, and CDP flows have regression and failure-path tests.
- [ ] CI runs lint, type checks, tests, security/dependency scans, and migration checks on every PR.
- [ ] Secrets are managed outside source control and have a rotation process.
- [ ] Metrics, structured redacted logs, traces, alerts, and SLOs are operational.
- [ ] Load, soak, overload, backup/restore, and failure-recovery exercises meet documented targets.
- [ ] Deployment, rollback, incident response, and recovery runbooks are tested.

---

# 18. Business Roles & Permission Alignment

**Source of product requirements:** `docs/enterprise-ai-agents/product-concept-flow.md`.

**Implementation evidence reviewed:** `leoai/enterprise/models.py`, `leoai/enterprise/auth.py`, `leoai/enterprise/users.py`, `leobot_router/leobot_admin_router.py`, `leobot_router/leobot_tenant_knowledge_router.py`, `resources/js/admin/dashboard/config.js`, and role/authentication tests.

## 18.1 Implemented 12-role contract

The dashboard now supports twelve canonical roles:

1. Super Admin
2. CEO / Executive
3. Business Director
4. Sales
5. PR, Branding & Marketing
6. HR
7. IT & Security
8. Finance
9. Accounting
10. Legal & Compliance
11. Office Administration
12. Business Partner

The backend is authoritative:

- Role codes and round-trip aliases: `leoai/enterprise/auth.py`.
- Role type, view defaults and `view/manage` defaults:
  `leoai/enterprise/models.py`.
- Authentication, role switching and user management:
  `leobot_router/leobot_admin_router.py` and `leoai/enterprise/users.py`.
- Dashboard presets are serialized from backend defaults and consumed by
  `resources/js/admin/dashboard/config.js`; JavaScript no longer owns a
  second permission matrix.
- Seeded local accounts and default permissions are generated by
  `data_seeding/gen_real_estate.py`.

Legacy IdP/session values `CEO` and `Director` remain accepted and normalize to
`CEO / Executive` and `Business Director`.

## 18.2 Default permission principles

- Super Admin is the root dashboard principal with full `view/manage`
  permissions. IT & Security remains technical and does not receive business
  content beyond audit, work-run and identity controls.
- CEO / Executive receives the broadest business view and management matrix.
- Business Director receives operational project, opportunity, customer and
  knowledge access without user-management or legal-entity administration.
- Sales receives project/unit/customer operational access without finance,
  legal, audit or user-management authority.
- PR, Branding & Marketing can view approved knowledge and surveys but cannot
  manage or approve tenant-wide sources until row/content ownership exists.
- HR can manage dashboard identities by policy but remains view-only for
  employee/SOP knowledge until employee-data field and scope policies exist.
- Finance, Accounting and Legal & Compliance are separated to support
  segregation of duties. Finance and Accounting default to read-only dashboard
  access; Legal & Compliance can manage legal entities and knowledge workflows.
- Office Administration is limited to operational knowledge, projects, units
  and surveys.
- Business Partner is view-only and must remain constrained by tenant, project,
  source and access-grant scope.

## 18.3 Remaining production work

- [ ] **P0** Map the twelve roles to Keycloak groups and validate token claims,
  tenant claims and session behavior in every environment.
- [ ] **P0** Protect Super Admin with MFA, break-glass workflow, strict session
  expiry, and complete audit coverage; it is a root-level application principal.
- [ ] **P0** Enforce legal entity/project/access-grant scope in repository
  queries for every newly enabled role; role defaults alone do not provide row
  scope.
- [ ] **P1** Add field-level policies for employee, financial, contract and
  customer PII. The dashboard matrix currently controls entities and actions,
  not individual columns.
- [ ] **P1** Define an explicit permission for Finance/Accounting posting or
  approval before enabling ERP/accounting write-back. Current roles are
  read-only for finance data.
- [ ] **P1** Add bilingual role labels and descriptions in the UI.
- [ ] **P1** Add audit events for role assignment, permission changes, scope
  changes, approval, and revocation.
- [ ] **P1** Add offboarding tests proving HR/IT revocation immediately
  invalidates local and SSO sessions.
- [ ] **P2** Add a CI consistency test that compares role codes, Python
  defaults, serialized frontend presets, seed users and documentation.
- [ ] **P2** Add per-tenant overridable role templates without allowing custom
  permissions to exceed the administrator's policy ceiling.

## 18.4 Alignment completed

- [x] Backend role type and normalization support 12 roles.
- [x] Local role codes are unique and preserve existing CEO/Director/Sales
  numeric values.
- [x] User create/update, serialization, user-management access and login
  support the twelve roles.
- [x] The dashboard role selector and permission editor expose all twelve roles.
- [x] Backend defaults are serialized to the frontend; JavaScript mirrors the
  authoritative Python matrix rather than duplicating it.
- [x] Super Admin has full root dashboard permissions. Knowledge approval is
  limited to Super Admin, CEO / Executive, Business Director and Legal &
  Compliance.
- [x] Demo seed generates twelve role-specific users and permission presets.
- [x] Role/permission and route regression tests cover the expanded model.
