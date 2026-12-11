# Enterprise AI delivery checklist

> **How to use this checklist**
>
> This checklist summarizes [current-kanban-plan.md](./current-kanban-plan.md),
> which is the source of truth for scope, status, dependencies, and acceptance
> criteria. Use each card ID to find its full details.
>
> **Board snapshot:** 15 implemented capabilities · 39 active delivery and
> verification cards · 9 blocked decision cards.
>
> Mark a delivery item complete only when its kanban card is `Done`. Mark a
> decision complete only after recording it as required by its kanban card.

## Completed capabilities

These `CUR-*` items are marked Done in the kanban because implementation
evidence and focused tests exist. This does not mean the platform is
production-ready; the limitations and remaining hardening work are in the
kanban, and the release/verification cards below remain open.

- [x] `CUR-01` — Web chatbot with FastAPI, session/chat, and optional Google sign-in.
- [x] `CUR-02` — Document RAG with pgvector, citations/evidence, and chat history.
- [x] `CUR-03` — Configurable Google, OpenAI, and OpenRouter providers.
- [x] `CUR-04` — Place search, PostGIS, and geospatial enrichment.
- [x] `CUR-05` — Website, Facebook, Zalo OA, email, and shared webhook processing.
- [x] `CUR-06` — Document extraction, chunking, embedding, and Dagster ingestion.
- [x] `CUR-07` — Knowledge-source status, visibility, approval, version, and audit.
- [x] `CUR-08` — Enterprise dashboard for entities, projects, opportunities, KPIs,
  knowledge sources, and customer profiles.
- [x] `CUR-09` — Executive workspace for briefs, investment pipeline, and project
  performance.
- [x] `CUR-10` — Tenant-scoped enterprise chat with entity resolution and evidence.
- [x] `CUR-11` — Twelve product roles, permission matrix, SSO/demo auth, and Redis
  sessions.
- [x] `CUR-12` — Transaction-local tenant context and RLS/FORCE RLS schema.
- [x] `CUR-13` — Survey/assessment management, publication, submissions, and analytics.
- [x] `CUR-14` — Redis caching, chat/survey rate limits, and tenant-aware invalidation.
- [x] `CUR-15` — Focused tests for RAG, tenant knowledge, surveys, auth, ingestion,
  webhooks, geospatial behavior, and providers.

## Open work

### Decisions / external blockers

These are decisions, not implementation tasks; all are `Blocked` on the kanban.

- [ ] `BLK-01` — Confirm enterprise source systems and connector scope.
- [ ] `BLK-02` — Approve data ownership, classification, and scope matrix.
- [ ] `BLK-03` — Approve chat-history retention policy.
- [ ] `BLK-04` — Approve SSO claims, role mapping, and MFA policy.
- [ ] `BLK-05` — Approve SLO, capacity, and recovery targets.
- [ ] `BLK-06` — Approve AI providers, data residency, and model policy.
- [ ] `BLK-07` — Confirm ChatGPT integration mode and audience.
- [ ] `BLK-08` — Confirm on-prem platform topology and resources.
- [ ] `BLK-09` — Select pilot use cases and measurable KPI baseline.

### Verification

- [ ] `VER-01` — Prove tenant isolation with the production app role.
- [ ] `VER-02` — Verify department, legal-entity, and project authorization.
- [ ] `VER-03` — Verify production SSO and session security.
- [ ] `VER-04` — Verify chat-history retention policy.
- [ ] `VER-05` — Verify governed knowledge end-to-end.
- [ ] `VER-06` — Verify operational readiness and recovery.

### P0 — Release gates

- [ ] `SEC-01` — Harden production secrets, CORS and configuration.
- [ ] `SEC-02` — Build production tenant and RLS test suite.
- [ ] `SEC-03` — Implement scoped access grants.
- [ ] `SEC-04` — Complete production SSO and MFA.
- [ ] `DATA-01` — Enforce data residency and outbound AI boundary.
- [ ] `DATA-02` — Harden public-safe retrieval policy.
- [ ] `OPS-01` — Package reproducible on-prem deployment.
- [ ] `OPS-02` — Add migration, backup and restore gate.
- [ ] `OPS-03` — Add production observability and audit.
- [ ] `QA-01` — Create enterprise E2E and UAT pack.

### P1 — Production capabilities

- [ ] `ING-01` — Implement database source connectors.
- [ ] `ING-02` — Integrate CRM/ERP systems.
- [ ] `ING-03` — Deliver near-real-time document ingestion.
- [ ] `ING-04` — Add OCR for scanned documents.
- [ ] `ING-05` — Ingest technical drawings, maps, and images.
- [ ] `GPT-01` — Publish authorized ChatGPT/GPT integration.
- [ ] `GPT-02` — Enforce minimum-data retrieval contract.
- [ ] `COST-01` — Add AI quota and cost attribution.
- [ ] `SCALE-01` — Prove 1–5 TB scale and concurrency.
- [ ] `KPI-01` — Implement source-driven executive KPI pipeline.
- [ ] `RET-01` — Implement conversation and upload retention controls.
- [ ] `RUN-01` — Add production resilience controls.

### P2 — Product expansion

- [ ] `IMG-01` — Add governed AI image generation.
- [ ] `LAW-01` — Build legal and contract review copilot.
- [ ] `INV-01` — Build the real-estate valuation support workflow.
- [ ] `SALES-01` — Implement the sales/lead AI workflow.
- [ ] `EXEC-01` — Schedule source-driven executive briefing.
- [ ] `HR-01` — Build the HR policy and employee copilot.
- [ ] `MKT-01` — Add the marketing content agent.
- [ ] `DOC-01` — Add report/document drafting and export.
- [ ] `WORK-01` — Build the bounded AI workflow agent.
- [ ] `UX-01` — Standardize product loading/error/stale states.
- [ ] `TEST-01` — Add browser and failure-injection regression suite.
