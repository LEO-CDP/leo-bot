# Implementation TODO — Tenant Knowledge Management

**Product:** LEO Chat Platform — Real Estate AI Workspace  
**Primary audience:** CEO, executive team, legal/entity administrators, project/investment operations, knowledge reviewers  
**UI baseline:** Existing LEO light interface, Bootstrap 5, Bootstrap Icons (`bi bi-*`) only  
**Schema baseline reviewed:** `leo360_schema(2).sql`  
**Reference UI:** CEO-oriented Tenant Knowledge Management dashboard approved in this conversation  
**Status:** Backlog proposal; tasks are not marked complete unless implementation evidence exists

---

## 1. Product outcome

Deliver one tenant-wide workspace where an authorized real-estate group can manage:

1. Its legal-entity hierarchy.
2. Project master data and unit/inventory records.
3. Investment opportunities and their analysis artifacts.
4. KPI definitions and source-driven metric snapshots.
5. Knowledge sources, document versions, ingestion, review, visibility and retrieval.
6. Access grants and audit history across the above.

**Tenant is the hard isolation boundary.** Legal entities, projects and opportunities are scopes/classifications inside a tenant; they do not create separate knowledge silos.

The product has two distinct data planes:

- **Structured domain data:** legal entities, projects, units, opportunities, metric definitions/values, investment scenarios and reports.
- **Unstructured knowledge:** `knowledge_sources` and derived `knowledge_chunks` used as evidence for retrieval and citation.

AI may explain and synthesize authorized evidence. It must not become the source of truth for inventory, KPI values, accounting figures, legal conclusions or financial calculations.

## 2. UI structure — keep this as the implementation contract

### 2.1 Sidebar hierarchy

Use the same labels and ordering across every page.

```text
CEO WORKSPACE
  Dashboard
  Executive Brief
  Investment Pipeline
  Project Performance

DATA & KNOWLEDGE
  Tenant Knowledge
    Overview
    Legal Entities
    Projects & Units
    Investment Opportunities
    KPI Catalog
    Knowledge Sources

PLATFORM
  AI Agents
  Workflows

ADMINISTRATION
  Users & Access
  Audit Log
  Settings
```

Navigation distinctions:

- **Investment Pipeline** is the CEO/executive view of opportunity progression, analysis and decision artifacts.
- **Investment Opportunities** is the tenant master-data register used to create, edit, assign and classify opportunities.
- **Project Performance** and **Executive Brief** are executive workspaces; they are linked from this shell but are not rebuilt as part of the Tenant Knowledge Overview epic.
- `Tenant Knowledge` is a navigation group, not a second destination that duplicates `Overview`.

### 2.2 Tenant Knowledge page tabs

```text
Overview | Legal Entities | Projects & Units | Investment Opportunities | KPI Catalog | Knowledge Sources
```

The active tab must agree with the active sidebar child. Do not create duplicate routes with subtly different names.

### 2.3 Overview layout

The overview has five consistent horizontal/vertical regions:

1. **Tenant context + hero:** tenant name, tenant-isolation indicator, page title and short description.
2. **Executive count cards:** legal entities, projects, active/eligible units, investment opportunities and knowledge sources. Counts must be live aggregates; never hardcode demo values.
3. **Core Data Management panel:** one shared panel shell, containing four equal module cards in a responsive 2-column grid:
   - Legal Entities
   - Projects & Units
   - Investment Opportunities
   - KPI Catalog
4. **Knowledge Governance panel:** same panel header, border, padding, title hierarchy and responsive behavior as Core Data Management. It contains source/chunk summary counts, then consistent rows for:
   - Visibility: Internal / Partner / Public
   - Content approval: Draft / Pending review / Approved / Rejected / Expired / Withdrawn
   - Ingestion: Pending / Processing / Active / Failed / Archived
   - Quality & compliance: Versioning / Effective dates / Citations / Audit trail
5. **Recent Activity + AI Workspace entry point:** recent authorized audit activity; shortcuts into existing Chat/AI Agent experiences. Do not create a new agent runtime as part of this backlog.

Consistency rules:

- Core Data Management and Knowledge Governance must use the same Bootstrap card shell, header alignment, body spacing and responsive grid behavior.
- Module cards use the same icon slot, title, concise description, count/metadata and right-aligned navigation action.
- Governance rows use the same label column, status chips and drill-down affordance.
- Every count/chip links to the corresponding filtered list or queue.
- Ingestion, approval and visibility are three independent dimensions. Never visually combine them into one status.
- Display `as_of`/last-updated information where the data can become stale.

### 2.4 Bootstrap 5 and Bootstrap Icons constraints

- Reuse the existing LEO shell, typography, light palette, primary blue, cards, borders, spacing and responsive behavior.
- Use Bootstrap 5 grid, utilities, cards, navs, tables, forms, dropdowns, badges, alerts, buttons and offcanvas/modal patterns.
- Use only official Bootstrap Icons classes (`bi bi-*`) for interface icons. No Lucide, Font Awesome, emoji icons or new icon library.
- Do not introduce a second CSS framework, a separate design system or a bespoke visual language. Keep custom CSS limited to layout gaps not covered by current LEO styles/Bootstrap utilities.
- Keep accessibility labels for icon-only buttons, keyboard focus and visible active states.

---

## 3. SQL schema audit — facts that the implementation must respect

### 3.1 Existing tables to reuse

| UI / capability | Existing SQL objects | Implementation meaning |
|---|---|---|
| Tenant legal structure | `legal_entities` | Tenant-scoped parent/subsidiary hierarchy, registration/tax identifiers, currency, timezone and status |
| Project master | `real_estate_projects` | Project identity, owning legal entity, location, lifecycle, sales approval and source lineage |
| Unit inventory | `real_estate_units` | Unit/block/floor/type, areas, price/version, inventory status, public flag and source timestamps |
| Land/investment register | `investment_opportunities` | Opportunity identity, legal-entity owner, land area, asking price, owner, verification and optional linked project |
| Investment analysis | `investment_scenarios`, `investment_reports`, `ai_work_runs` | Versioned assumptions/results and reviewable report artifacts; executive pipeline surface, not a new master-data table |
| KPI catalog | `business_metric_definitions` | Versioned metric definitions, aggregation rule, owner, source systems and freshness SLA |
| KPI snapshots | `business_metric_values` | Source-driven, period/grain-aware values with status, quality, lineage and snapshot version |
| Knowledge repository | `knowledge_sources`, `knowledge_chunks` | One tenant knowledge repository; chunks/embeddings are derived retrieval records |
| Access | `access_grants`, `system_users` | Principal/resource grants plus existing user identity records; do not rely on legacy integer role as the sole authorization model |
| Job state | `ai_work_runs` | Background ingestion and domain job status/provenance |
| Audit | `domain_audit_events` | Generic entity/action audit stream; append-only behavior still needs enforcement |
| CEO activity/action | `executive_briefs`, `management_actions` | Existing executive artifacts and accountable follow-up actions |
| Lead handoff | `sales_leads`, `persona_consents`, chat tables | Customer-advisor workflow; not a tenant knowledge master-data entity |
| Nearby amenities | `geo_places` | Location/amenity enrichment only; never use as project or unit inventory |

Do not introduce duplicate tables for these domains without an ADR showing a distinct owner, key, lifecycle and query pattern.

### 3.2 Exact status dimensions

| Domain | Column | Values in current SQL |
|---|---|---|
| Knowledge ingestion | `knowledge_sources.status` (`processing_status`) | `pending`, `processing`, `active`, `failed`, `archived` |
| Knowledge visibility | `knowledge_sources.visibility_scope` | `internal`, `partner`, `public` |
| Knowledge approval | `knowledge_sources.approval_status` | `draft`, `pending_review`, `approved`, `rejected`, `expired`, `withdrawn` |
| Project lifecycle | `real_estate_projects.status` | `draft`, `planning`, `selling`, `under_review`, `completed`, `archived` |
| Project sales approval | `real_estate_projects.sales_approval_status` | `draft`, `pending_review`, `approved`, `suspended`, `withdrawn` |
| Unit inventory | `real_estate_units.inventory_status` | `draft`, `available`, `hold`, `reserved`, `booking`, `contracted`, `sold`, `blocked`, `withdrawn` |
| Opportunity lifecycle | `investment_opportunities.status` | `new`, `screening`, `needs_input`, `ready_for_review`, `rejected`, `approved`, `converted`, `archived` |
| Opportunity verification | `investment_opportunities.verification_status` | `unverified`, `partially_verified`, `verified`, `conflicting`, `stale` |
| Metric data state | `business_metric_values.data_status` | `final`, `provisional`, `forecast`, `missing`, `restated` |
| Metric quality | `business_metric_values.quality_status` | `fresh`, `stale`, `partial`, `conflict`, `failed` |
| Executive brief | `executive_briefs.status` | `generating`, `ready`, `published`, `failed`, `superseded` |
| Investment report | `investment_reports.status` | `draft`, `ready_for_review`, `approved`, `rejected`, `superseded` |
| Work run | `ai_work_runs.status` | `queued`, `running`, `needs_input`, `ready_for_review`, `failed`, `cancelled`, `completed`, `superseded` |

Do not invent additional enum values in the frontend. If the business needs a new lifecycle value, change the schema, API contract and UI together.

### 3.3 Important field-level constraints

- `legal_entities` has unique `(tenant_id, legal_entity_code)` and a same-tenant `parent_legal_entity_code` reference. SQL prevents direct self-parenting but does not prevent longer parent cycles; the service must detect cycles.
- `real_estate_projects` has unique `(tenant_id, project_code)`, optional `legal_entity_code`, geographic fields and independent project `status` / `sales_approval_status` fields.
- `real_estate_units` has unique `(tenant_id, project_id, unit_code)`. `status_as_of` is `NOT NULL`; create/update API must supply a valid timestamp. `version` and `price_version` exist, but no historical price table exists.
- `investment_opportunities` has required `legal_entity_code`, `owner_subject`, `owner_unit`, name and address; `project_id` is nullable. `status` and `verification_status` must be shown separately.
- `business_metric_definitions` are versioned by `(tenant_id, metric_code, version)`. `business_metric_values` have period, legal entity/project grain, unit/currency, `as_of`, source lineage and snapshot version. `value` may be NULL; NULL must never render as zero.
- `business_metric_values.source_record_id` and `source_updated_at` are `NOT NULL`, including rows whose `data_status` is `missing`. The import contract must supply source lineage for such records.
- `knowledge_sources.user_id` is `NOT NULL` and must be populated according to a documented uploader/creator convention. It is not an authorization key. Enterprise authorization comes from tenant context and access grants.
- `knowledge_sources` supports `source_type`, ingestion `status`, `visibility_scope`, `approval_status`, `owner_unit`, `content_version`, effective dates, approver, source record ID, legal entity, project, opportunity and checksum. Its legal-entity/project/opportunity FKs are added later in the SQL script.
- `knowledge_chunks` has a composite FK to its source and requires `embedding VECTOR(768) NOT NULL`. The ingestion pipeline must not insert an incomplete chunk before its embedding exists unless the schema is deliberately changed.
- `investment_scenarios.input_evidence_ids`, `investment_reports.citation_ids`, `access_grants.resource_id` and `domain_audit_events.entity_id` are polymorphic/array references without direct FKs to the target record. Services must validate tenant, resource type and scope before accepting or rendering them.
- `access_grants.role` and `resource_type` are free text in SQL. Define and validate the supported role/resource-type/permission registry in the application.
- `domain_audit_events` is structurally generic; SQL currently does not itself block UPDATE/DELETE. The application/database role must make the audit stream append-only.
- `customer_metrics` is an RFM/CLV profile snapshot, not the real-estate executive KPI store. Use `business_metric_definitions` and `business_metric_values` for real-estate KPIs.
- `transactional_context` is profile/user event data, not an aggregate fact table for group-level revenue, cash collection, debt or project cost.
- No dedicated project-phase, building, parcel, unit-price-history or generalized real-estate reference-data table exists in this schema. Do not show CRUD modules for them until their data contract and schema are approved. `block_code` is a unit attribute; `geo_places` is for surrounding places/amenities.

### 3.4 SQL hardening items identified in the reviewed file

These are concrete follow-up tasks, not assumptions that the current database already enforces the intended behavior:

1. The SQL header describes RLS as optional, but the script calls `enable_tenant_rls()` for tenant tables and for shared/global tables. Update comments and bootstrap documentation to match actual behavior.
2. `public_project_knowledge` currently filters the source to active + public + approved + effective, but it does not join/require an approved public project. It should only expose knowledge linked to a project returned by the approved public-project policy; opportunity-only or unpublished-project sources must not leak through this view.
3. `public_real_estate_projects` and `public_real_estate_units` expose raw JSONB `attributes`; `public_project_knowledge` exposes `embedding`. Review and replace these with an explicit public-field allowlist. Do not return raw internal metadata or embeddings to public clients.
4. `public_real_estate_projects` currently checks sales approval and project status but does not require a non-null `published_at`. Confirm the publication rule with the business owner and enforce it consistently.
5. `public_real_estate_units` filters public projects and `available`/`hold` inventory but does not enforce a staleness threshold for `status_as_of` / `source_updated_at`. Define freshness SLA in service/config and block stale availability/price answers.
6. Knowledge version fields and metric/report version columns do not alone enforce immutability. Define and test write rules for approved source versions, approved investment reports, metric snapshots and audit events.
7. `knowledge_sources.updated_at` exists but is not included in the timestamp-trigger list. Add a trigger or explicitly update it in the service and test the chosen contract.
8. Knowledge RLS permits reads of `tenant_id = 'global'` for `knowledge_sources` and `knowledge_chunks`. Confirm that global knowledge is intentional, safe and still subject to the correct visibility/approval/effective-date rules. Missing tenant context must not accidentally expose tenant data.
9. Evidence arrays and polymorphic references cannot be made safe by checking UUID existence alone. Validate tenant and resource scope in the repository/service before persistence and before citation rendering.

---

# 4. Prioritized implementation backlog

Priority legend: **P0** = security/data-integrity release gate; **P1** = first usable tenant-management release; **P2** = operational improvement or optional extension.

## EPIC A — Schema contract, identity and authorization

### TKM-001 — Add SQL schema contract checks [P0]

- [ ] Build an automated schema check against the canonical SQL for the tables, columns, enums, constraints, indexes, views and RLS policies used by the UI/API.
- [ ] Verify PostgreSQL 18+ and extensions `vector`, `postgis`, `pg_trgm` in CI/dev bootstrap.
- [ ] Verify fresh-install and repeatable bootstrap in a disposable database; do not run destructive reset against a shared database.
- [ ] Verify seed data remains test/demo-only and UI counts never depend on fixed seed values.

**Acceptance criteria**
- A CI test fails when a required table/column/status/view is missing or its contract changes unexpectedly.
- The checked contract reflects `leo360_schema(2).sql`, not the earlier upgrade-document proposal.

### TKM-002 — Resolve authenticated tenant and principal [P0]

- [ ] Add a shared identity dependency that resolves tenant, principal subject, authentication provider and effective role/grants from the authenticated session/SSO context.
- [ ] Never trust `tenant_id`, principal subject, role or access scope supplied by the browser as authority.
- [ ] Preserve `system_users` as the existing identity record while avoiding reliance on legacy numeric `role` as the complete RBAC model.

**Acceptance criteria**
- Every tenant-management endpoint receives a trusted tenant/principal context.
- Missing, invalid or ambiguous tenant identity fails closed.
- Switching tenants is available only to principals explicitly authorized for multiple tenants.

### TKM-003 — Prove RLS with a non-superuser application role [P0]

- [ ] Create/use an application DB role that is neither superuser nor `BYPASSRLS`.
- [ ] Set `SET LOCAL app.tenant_id` inside the same transaction as each repository operation.
- [ ] Verify transaction pooling cannot leak tenant context between requests.
- [ ] Test all management tables plus `knowledge_sources` and `knowledge_chunks`; explicitly test the `global` read exception.

**Acceptance criteria**
- Cross-tenant reads/writes fail when IDs are known.
- Tests run as the application role, not as `postgres`.
- Missing tenant context exposes no tenant-owned records and cannot write tenant-owned data.
- Shared/global knowledge behavior is documented and cannot bypass visibility/approval policy.

### TKM-004 — Implement scoped authorization from `access_grants` [P0]

- [ ] Define a finite registry for `resource_type`, `role` and allowed `permissions` values.
- [ ] Resolve grants by principal, tenant, validity window and revocation state.
- [ ] Apply legal-entity/project/resource grants to reads, writes, exports, source review and approval actions.
- [ ] Validate polymorphic `resource_id` against `resource_type` and tenant before using a grant.
- [ ] Add admin UI/API for grants only to principals holding the relevant administration permission.

**Acceptance criteria**
- `user_id` in `knowledge_sources` is never used as the authorization decision.
- A principal with tenant access but no legal-entity/project grant sees only the resources permitted by the adopted default policy.
- Expired/revoked grants cannot authorize a request.

### TKM-005 — Harden public-safe SQL views [P0]

- [ ] Change `public_project_knowledge` to require a matching project approved for public presentation; reject sources with no eligible linked project from this project view.
- [ ] Define a public-field allowlist for every public projection, including project/unit JSON attributes and source metadata; do not expose raw internal JSONB or internal source fields by default.
- [ ] Remove `embedding` from public-facing result contracts/views. Embeddings remain server-side retrieval data.
- [ ] Decide and enforce the `published_at` requirement and whether project status `under_review` is eligible for public projects.
- [ ] Define stale project/unit price and availability rules using `status_as_of` and `source_updated_at`.
- [ ] Update the SQL header/comments so RLS documentation matches the actual invocation of `enable_tenant_rls()`.

**Acceptance criteria**
- A source attached to a draft, suspended, withdrawn or otherwise non-public project cannot appear in public project retrieval.
- Public API responses contain only approved public fields.
- Stale unit price/availability is flagged or withheld according to a documented SLA.
- PostgreSQL contract tests cover all public views and RLS behavior.

### TKM-006 — Enforce versioning, append-only records and audit integrity [P0]

- [ ] Define immutable states and transition rules for approved knowledge versions, approved investment reports, metric snapshots and audit events.
- [ ] Enforce append-only metric snapshots; corrections/restatements create a new snapshot/version rather than overwrite the referenced row.
- [ ] Enforce approved investment report immutability; edits create a new report version.
- [ ] Make `domain_audit_events` append-only through DB privileges and/or triggers, not only UI convention.
- [ ] Add/update the `knowledge_sources.updated_at` behavior consistently.

**Acceptance criteria**
- API and direct application-role writes cannot mutate approved artifacts or delete audit history.
- Every governance/state transition creates an audit event in the same transaction.
- Repeated/retried requests do not create duplicate versions or audit transitions.

### TKM-007 — Implement typed domain contracts [P1]

- [ ] Create Pydantic request/response models and enums for legal entities, projects, units, opportunities, metric definitions/values, knowledge sources and governance transitions.
- [ ] Mirror SQL checks exactly, including statuses, required fields, currencies, numeric constraints and timestamp requirements.
- [ ] Add service-level validation for legal-entity hierarchy cycles, project/opportunity consistency, evidence arrays and polymorphic references.
- [ ] Model source uploader/creator for required `knowledge_sources.user_id`; document it separately from owner/access grants.

**Acceptance criteria**
- Invalid state values and cross-tenant references fail validation with useful errors.
- `real_estate_units.status_as_of` is always provided on create and updated according to the status-transition contract.
- The same validation rules are reused by API, import and background jobs.

## EPIC B — Backend repositories and APIs

### TKM-008 — Implement tenant-aware repository and service layer [P1]

- [ ] Add repositories/services for legal entities, projects, units, opportunities, KPI definitions/values, knowledge sources and audit activity.
- [ ] Keep SQL and transaction management out of FastAPI routers.
- [ ] Use composite tenant joins and repository-level authorization for every access path.
- [ ] Add pagination, deterministic sorting, filtering and bounded result sizes.
- [ ] Keep CRM/ERP/accounting/project-control systems authoritative; this platform stores a serving/analytics copy.

**Acceptance criteria**
- All business reads/writes execute inside tenant context and explicit resource authorization.
- Service mutations and their audit events commit atomically.
- Query plans use existing tenant-leading indexes for the expected list/detail access patterns.

### TKM-009 — Register versioned tenant-management APIs [P1]

- [ ] Register routers for overview, legal entities, projects, units, opportunities, KPI definitions/values, knowledge sources, governance actions and audit activity.
- [ ] Standardize list/detail/create/update/archive response shapes, pagination, filters, sorting, validation errors and permission errors.
- [ ] Provide count/summary endpoints for dashboard cards and governance counters.
- [ ] Provide knowledge-ingestion run status via `ai_work_runs`.

**Acceptance criteria**
- Routers are registered in application startup and visible in OpenAPI.
- All list filters execute server-side; dashboard totals are computed from tenant-authorized rows.
- Mutations support idempotency where retries can otherwise duplicate records or jobs.

## EPIC C — CEO shell and Tenant Knowledge overview

### TKM-010 — Implement CEO-oriented sidebar/navigation [P1]

- [ ] Implement the exact navigation hierarchy in section 2.1.
- [ ] Make Dashboard, Executive Brief, Investment Pipeline and Project Performance executive-level destinations.
- [ ] Make Tenant Knowledge the parent group for Overview, Legal Entities, Projects & Units, Investment Opportunities, KPI Catalog and Knowledge Sources.
- [ ] Keep Platform and Administration groups below the business workspaces.
- [ ] Preserve active, expanded, collapsed, permission-hidden and responsive mobile states.

**Acceptance criteria**
- No duplicate Tenant Knowledge/Knowledge Overview route.
- `Investment Pipeline` (executive pipeline) is clearly distinct from `Investment Opportunities` (master-data register).
- Sidebar and top page tabs use the same labels and active route state.

### TKM-011 — Standardize Bootstrap 5 + Bootstrap Icons implementation [P1]

- [ ] Reuse existing LEO header, tenant card, sidebar, light theme, typography and button language.
- [ ] Use Bootstrap 5 components/utilities for the grid, cards, navs, forms, tables, filters, badges, alerts, dropdowns and modals/offcanvas.
- [ ] Use official Bootstrap Icons classes (`bi bi-*`) only on all newly implemented management pages.
- [ ] Remove any new Lucide, Font Awesome, emoji or custom SVG icon dependency from this feature.
- [ ] Limit custom CSS to gaps not covered by existing LEO styles/Bootstrap utilities.

**Acceptance criteria**
- The screens look native to the existing LEO Chat Platform.
- No missing icon glyphs; accessible labels exist for icon-only actions.
- Layout works at desktop, tablet and mobile breakpoints.

### TKM-012 — Build shared management-page components [P1]

- [ ] Create reusable page header/breadcrumb/primary-action pattern.
- [ ] Create reusable search/filter toolbar, status filter, visibility filter and date filter controls.
- [ ] Create reusable paginated table, empty state, loading state, error state, permission-denied state and optimistic-conflict state.
- [ ] Create consistent detail header, metadata panel, tabs and audit-history section.
- [ ] Keep spacing, card header height, label sizes and action alignment consistent.

**Acceptance criteria**
- Legal Entities, Projects & Units, Investment Opportunities, KPI Catalog and Knowledge Sources share the same page grammar.
- No bespoke filter/table pattern is created for each module without a documented need.

### TKM-013 — Build tenant overview summary API [P1]

- [ ] Return authorized counts for legal entities, projects, units, investment opportunities and knowledge sources.
- [ ] Return active/eligible unit count separately from total unit count; document the predicate.
- [ ] Return knowledge source count, chunk count and approval/ingestion counts as separate dimensions.
- [ ] Return `as_of`/freshness context for aggregates where source data can be stale.
- [ ] Do not substitute `customer_metrics` for real-estate KPI data.

**Acceptance criteria**
- All counts are derived from current database rows and tenant/resource permissions.
- Zero means a real zero count; NULL metric values remain missing.
- Demo/seed numbers are never displayed as if they were production counts.

### TKM-014 — Implement Overview hero and executive count cards [P1]

- [ ] Show current tenant name and tenant-isolation state from authenticated context.
- [ ] Build the hero title/subtitle for Tenant Knowledge Management.
- [ ] Build consistent count cards for Legal Entities, Projects, Units, Investment Opportunities and Knowledge Sources.
- [ ] Make each card navigate to the corresponding filtered workspace.
- [ ] Show last-updated information where meaningful.

**Acceptance criteria**
- Count cards use the overview API; no hardcoded figures or decorative fake trends.
- Each card links to the correct module and preserves tenant scope.

### TKM-015 — Implement Core Data Management panel [P1]

- [ ] Use one shared Bootstrap card shell with header icon, title, description and “Manage master data” action.
- [ ] Render a responsive 2-column grid of four equal module cards: Legal Entities, Projects & Units, Investment Opportunities and KPI Catalog.
- [ ] Each card uses a consistent icon slot, title, concise description, live record/count metadata and aligned “Manage” action.
- [ ] Route Investment Analysis/scenarios/reports through Investment Pipeline; do not add a duplicate Core Data Management card.
- [ ] Do not add a generic Reference Data CRUD card; the reviewed schema has no separate owned real-estate reference-data domain.

**Acceptance criteria**
- Cards have equal height/alignment at desktop and stack cleanly on narrow screens.
- Every card maps to an existing SQL entity and a delivered workspace.
- `geo_places` is not displayed as project or unit master data.

### TKM-016 — Implement Knowledge Governance panel [P1]

- [ ] Use the same panel shell, title hierarchy, card spacing and border treatment as Core Data Management.
- [ ] Build source summary counters: Sources, Chunks, Approved, Pending Review and Rejected (plus other states in drill-down lists).
- [ ] Build a Visibility row: Internal / Partner / Public.
- [ ] Build a Content Approval row: Draft / Pending Review / Approved / Rejected / Expired / Withdrawn.
- [ ] Build an Ingestion row: Pending / Processing / Active / Failed / Archived.
- [ ] Build a Quality & Compliance row for Versioning, Effective Dates, Citations and Audit Trail.
- [ ] Make every counter and status chip navigate to its exact server-filtered source list/queue.

**Acceptance criteria**
- Source status, approval status and visibility are independent in both API and UI.
- `status = active` never implies `approval_status = approved` or public eligibility.
- The panel has the same visual structure and responsive rules as Core Data Management.

### TKM-017 — Add Recent Activity and AI Workspace entry points [P1]

- [ ] Show recent authorized `domain_audit_events` for legal entities, projects, inventory, opportunities and knowledge governance.
- [ ] Link events to the affected record only when the current principal can access it.
- [ ] Provide “Ask AI” and existing agent/workflow links as navigation actions, not as a new orchestration implementation.

**Acceptance criteria**
- No fabricated events, timestamps or actor names.
- Recent activity is tenant- and resource-authorized.
- AI shortcuts open the existing LEO chat/agent capability.

## EPIC D — Real-estate domain workspaces

### TKM-018 — Legal Entities workspace [P1]

- [ ] Build list/search/detail/create/edit/archive screens using the actual `legal_entities` columns.
- [ ] Display legal name, trading name, legal-entity code, registration number, tax code, country, timezone, default currency, parent entity and status.
- [ ] Render parent/subsidiary hierarchy; validate parent belongs to the same tenant and prevent cycles.
- [ ] Show linked projects, knowledge sources and access grants where authorized.
- [ ] Handle active, inactive, merged and archived states without orphaning dependent records.

**Acceptance criteria**
- Legal-entity code is unique within the tenant.
- Parent-child changes are validated transactionally.
- Deactivation/merge/archive warns about dependent projects, grants and sources; no silent cascade.
- Every mutation is audited.

### TKM-019 — Projects master workspace [P1]

- [ ] Build project list/detail/create/edit screens using `real_estate_projects`.
- [ ] Display project code/name/type, legal entity, lifecycle status, address, district, city, region, coordinates, description, attributes, sales approval state, publication timestamp and source lineage.
- [ ] Add filters for legal entity, lifecycle status, sales approval status, city/region and source system.
- [ ] Show related units, investment opportunities, knowledge sources and KPI snapshots.
- [ ] Keep surrounding amenities in separate `geo_places` enrichment; do not copy them into project inventory.

**Acceptance criteria**
- Project code is unique per tenant.
- Linked legal entity is tenant-valid.
- Project lifecycle and sales approval are shown as separate status fields.
- Public project responses follow the hardened public view/policy.

### TKM-020 — Units & Inventory workspace [P1]

- [ ] Build project-scoped unit list/detail/create/edit screens using `real_estate_units`.
- [ ] Display unit code, block, floor, type, bedrooms/bathrooms, net/gross area, orientation, view, list price, currency, price version, inventory status, public flag, status timestamp and source timestamp.
- [ ] Add filters for project, block, type, inventory status and public eligibility.
- [ ] Implement optimistic concurrency using `version`; increment it on successful mutation.
- [ ] Define freshness thresholds for price and inventory using `status_as_of` / `source_updated_at`.
- [ ] Use audit events for price/status changes; do not promise a separate price-history table unless one is approved.

**Acceptance criteria**
- Unit code is unique within tenant + project.
- Stale version updates return a conflict rather than overwrite newer data.
- Public catalog only exposes public units in eligible statuses under a publicly approved project.
- Missing price displays as unavailable, never as zero.

### TKM-021 — Investment Opportunities register [P1]

- [ ] Build list/detail/create/edit screens using `investment_opportunities`.
- [ ] Display opportunity code/name, legal entity, optional linked project, address/location, land area, asking price/currency, owner subject/unit, lifecycle status, verification status and source lineage.
- [ ] Add filters for legal entity, owner, lifecycle, verification and linked project.
- [ ] Show linked knowledge sources/evidence, missing data, stale facts and conflicts.
- [ ] Support auditable conversion to an existing project when approved; do not create a duplicate project identity.

**Acceptance criteria**
- Opportunity code is unique per tenant.
- Required fields and legal-entity ownership match SQL.
- Opportunity lifecycle and verification state remain distinct.
- Linked project and evidence references are validated within the same tenant.

### TKM-022 — Investment Pipeline and analysis views [P1/P2]

- [ ] Build the executive Investment Pipeline view over `investment_opportunities` with stage/status, owner, legal entity, verification and linked project.
- [ ] Provide opportunity detail tabs for scenarios and reports using `investment_scenarios` and `investment_reports`.
- [ ] Show scenario code/version, calculation version, assumptions, results, currency and calculated time.
- [ ] Show report version/status, quality summary, source snapshot, citations and reviewer/approval metadata.
- [ ] Add submit-review/approve/reject actions according to grants.
- [ ] Keep financial computation in a deterministic service; UI and LLM only display/explain persisted results.

**Acceptance criteria**
- The executive pipeline and CRUD register use the same underlying opportunity records but offer distinct executive vs administrative views.
- Approved report versions cannot be edited in place.
- Evidence/citation IDs are validated against tenant and opportunity/project scope.
- Every decision is auditable.

### TKM-023 — KPI Catalog and metric snapshots [P1]

- [ ] Build KPI definition list/detail/create/edit screens using `business_metric_definitions`.
- [ ] Display metric code/name/category, unit, direction, aggregation rule, freshness SLA, owner unit, source systems, status and version.
- [ ] Build read-only metric snapshot views using `business_metric_values`, filterable by KPI, period, legal entity, project, data status and quality status.
- [ ] Display `as_of`, source system, source record, source update time, unit/currency, snapshot version and lineage.
- [ ] Keep snapshots source-driven/imported; expose corrections as new source/version records rather than manual value editing.

**Acceptance criteria**
- Metric definition code/version is unique per tenant.
- UI distinguishes Final / Provisional / Forecast / Missing / Restated and Fresh / Stale / Partial / Conflict / Failed.
- NULL value is rendered as Missing, not 0.
- Every value is shown with period, grain, source and timestamp.
- `customer_metrics` RFM/CLV is not used for real-estate executive KPI cards.

## EPIC E — Knowledge repository and governance

### TKM-024 — Knowledge Sources list and detail [P1]

- [ ] Build tenant-wide source list and detail using `knowledge_sources`.
- [ ] Filter by source type, ingestion status, visibility, approval state, legal entity, project, opportunity, owner unit and effective dates.
- [ ] Display source name/type, version, linked entity/project/opportunity, uploader/creator, owner unit, visibility, approval, ingestion, effective dates and timestamps.
- [ ] Show extraction/job history, chunk count, checksum, metadata, citation preview and audit events.
- [ ] Treat `knowledge_chunks` as derived retrieval records; do not expose arbitrary chunk CRUD as normal document management.

**Acceptance criteria**
- List/detail are tenant- and resource-authorized.
- `knowledge_sources.user_id` is treated as uploader/creator attribution, not access control.
- All optional entity/project/opportunity associations are validated against the same tenant.

### TKM-025 — Document and URL ingestion [P1]

- [ ] Implement supported document upload (PDF text, DOCX and Markdown) plus validated URL ingestion.
- [ ] Store binary files in approved object storage; persist the source URI/storage key and metadata through the existing source model or an approved schema extension.
- [ ] Calculate checksum, validate MIME/content, file size and page limits.
- [ ] Extract text, capture page/section metadata, chunk and generate 768-dimensional embeddings.
- [ ] Insert chunks only after embeddings exist because `knowledge_chunks.embedding` is NOT NULL.
- [ ] Create/track ingestion jobs in `ai_work_runs`; keep long extraction/OCR outside the request lifecycle.
- [ ] Add scan-PDF OCR as a background extension after text-PDF/DOCX ingestion is stable.

**Acceptance criteria**
- Invalid MIME, oversized or unsafe files/URLs are rejected.
- Retry is idempotent and does not duplicate source versions/chunks.
- Failed jobs expose a safe error and retry action.
- Every chunk is tied to its source and tenant through the composite FK.

### TKM-026 — Source versioning and duplicate policy [P1]

- [ ] Implement source identity using `source_record_id` + `content_version` where available; use checksum to detect identical content.
- [ ] Define the behavior when the same checksum is uploaded against multiple legal entities/projects/opportunities, because the current checksum/version unique index is tenant-wide.
- [ ] Create a new source row for changed content rather than overwrite an approved version.
- [ ] Preserve prior versions and approval/effective history; support withdraw/expire/supersede behavior.

**Acceptance criteria**
- Approved source content is immutable.
- The same external source can be re-ingested without accidentally overwriting an approved version.
- Duplicate checksum behavior is explicit and tested for cross-project reuse within one tenant.

### TKM-027 — Source classification and governance metadata [P1]

- [ ] Set visibility (`internal`, `partner`, `public`) independently from approval and ingestion.
- [ ] Set approval state and effective-from/until dates.
- [ ] Support optional legal entity, project and opportunity links.
- [ ] Capture owner unit, source record ID, checksum and content version.
- [ ] Set conservative defaults: internal + draft until a reviewer approves wider access.
- [ ] Validate consistency when both opportunity and project are linked; linked records must belong to the same tenant and relationship must be valid.

**Acceptance criteria**
- Uploading/indexing never grants public visibility or approval.
- Effective end must be later than effective start when both are present.
- Public retrieval requires active ingestion, approved content, public visibility and current effective dates.

### TKM-028 — Approval workflow and review queue [P1]

- [ ] Implement Draft → Pending Review → Approved / Rejected transitions.
- [ ] Support Expired and Withdrawn terminal/non-retrievable states according to policy.
- [ ] Record `approved_by` and `approved_at` for approval; record rejection/withdrawal actor and reason in audit detail.
- [ ] Define whether self-approval is permitted; default to separation of duties for public-facing material.
- [ ] Add a reviewer queue and source detail review panel.

**Acceptance criteria**
- Every transition is validated against role/grant and current state.
- Approval requires `approved_by` and `approved_at`.
- Every transition creates an audit event atomically.
- Approved versions remain immutable; corrections create a new version.

### TKM-029 — Enforce permission-aware RAG retrieval [P0]

- [ ] Filter tenant before vector similarity ranking; include global knowledge only according to the approved global-data policy.
- [ ] Apply principal, legal-entity, project and opportunity access before exposing chunks.
- [ ] Apply visibility, approval, ingestion and effective-date checks at query time, not only at upload time.
- [ ] Public advisor retrieval uses approved public project/source data only and validates the project's public approval.
- [ ] Validate every citation/chunk ID against tenant and scope before returning it or embedding it into an AI response.
- [ ] Invalidate caches after source version, approval, visibility, effective date, withdrawal or project-publication changes.

**Acceptance criteria**
- An active but unapproved source is never returned to public retrieval.
- Expired/withdrawn or superseded sources are excluded even if embeddings remain stored.
- Cross-tenant and cross-project retrieval tests demonstrate no leakage.
- Responses carry source identity/version and effective-date information for citation rendering.

### TKM-030 — Governance counters, drill-downs and remediation queues [P1]

- [ ] Implement live counts for source/chunk totals and each approval/ingestion state.
- [ ] Add filtered queues for pending review, failed ingestion, expired and withdrawn sources.
- [ ] Add reviewer/retry/replace actions based on permission.
- [ ] Link each Governance chip to the exact server-side filter.

**Acceptance criteria**
- Counts reconcile with the Knowledge Sources list for the same tenant and filter scope.
- No count is hardcoded or derived from sample UI data.
- UI reports completion only after API persistence succeeds.

## EPIC F — Integration, testing and release

### TKM-031 — Import/connectors for authoritative master data and KPIs [P2]

- [ ] Start with an agreed CSV/manifest import contract if source-system connectors are not yet available.
- [ ] Define source ownership for legal entities, projects, units/inventory and each KPI.
- [ ] Use source-system + source-record ID + source version/update time for idempotency.
- [ ] Validate tenant/entity/project keys, period, grain, unit/currency, source timestamp and duplicate conflicts.
- [ ] Show import run state, row counts, rejected rows and reconciliation summary.

**Acceptance criteria**
- Replaying the same batch does not duplicate master records or KPI snapshots.
- Conflicting source updates are surfaced rather than silently overwritten.
- Source systems remain authoritative; LEO is the serving/analytics copy.

### TKM-032 — PostgreSQL integration and security tests [P0]

- [ ] Test schema bootstrap, composite foreign keys and RLS with the non-superuser application role.
- [ ] Test entity hierarchy cycle detection, project/unit uniqueness, opportunity-project linkage and optimistic version conflicts.
- [ ] Test public view exposure, published-project predicate, stale-unit policy and public-field allowlists.
- [ ] Test knowledge approval/effective dates/versioning/global-tenant behavior and chunk/source isolation.
- [ ] Test evidence arrays, polymorphic grants and citation validation.
- [ ] Test metric NULL-vs-zero and append-only snapshots; approved report immutability; audit append-only behavior.

**Acceptance criteria**
- Tests run against PostgreSQL with the actual application role, not only mocks.
- All P0 security and data-integrity tests pass in CI.

### TKM-033 — API, UI and responsive E2E tests [P1]

- [ ] Test tenant dashboard counts and filtered drill-down reconciliation.
- [ ] Test legal entity create/edit/hierarchy, project create/edit, unit inventory update/conflict, opportunity assignment/link and KPI definition/value views.
- [ ] Test source upload → processing → review → approval → eligible retrieval → expire/withdraw.
- [ ] Test responsive sidebar, active navigation, Bootstrap Icons, equal card alignment and Governance row drill-downs.
- [ ] Test keyboard navigation, accessible labels, focus state, contrast and loading/empty/error/permission/conflict states.

**Acceptance criteria**
- Primary CEO and administrator flows pass end-to-end.
- Core Data Management and Knowledge Governance remain visually consistent across breakpoints.
- No non-Bootstrap icon family appears in the new screens.

### TKM-034 — Observability, performance and operational readiness [P2]

- [ ] Instrument API latency, overview aggregate latency, ingestion duration/failure, approval queue age, stale data, retrieval latency and authorization denials.
- [ ] Benchmark tenant-filtered list queries and vector retrieval at expected tenant/source volume.
- [ ] Add background-job retry/dead-letter behavior and safe cancellation.
- [ ] Test backup/restore and migration rollback; document operations runbook.

**Acceptance criteria**
- Dashboard and alerts exist for ingestion failures, stale inventory/price, aged approval queues and repeated authorization denials.
- Recovery and rollback procedures are exercised, not only documented.

---

## 5. Recommended delivery order

| Milestone | Tasks | Exit criteria |
|---|---|---|
| **M0 — Data/security gate** | TKM-001 to TKM-006, TKM-032 (P0 scope) | Canonical schema verified; app-role RLS proven; grants and public data surfaces are safe; immutability rules agreed/enforced |
| **M1 — CEO shell + overview** | TKM-007 to TKM-017 | Consistent LEO navigation; live dashboard counts; Core Data and Governance panels aligned and drillable |
| **M2 — Master data workspaces** | TKM-018 to TKM-023 | Legal entities, projects, units, opportunities, investment analysis view and KPI catalog usable with authorization/audit |
| **M3 — Knowledge lifecycle** | TKM-024 to TKM-030 | Ingest, classify, version, review, approve, withdraw and retrieve source content under enforced scope policy |
| **M4 — Release readiness** | TKM-031 to TKM-034 | Imports reconciled; end-to-end tests pass; performance, monitoring and recovery are ready |

Dependency note: backend security and repository/API contracts must be in place before enabling write actions in the UI. UI shell and non-sensitive static layout work can proceed in parallel, but production data must not be exposed before M0 gates pass.

## 6. Global Definition of Done

A task is done only when all applicable conditions are true:

- [ ] Uses the current canonical schema; every schema change has a migration and short ADR.
- [ ] Derives tenant from authenticated identity and enforces legal-entity/project/resource permissions server-side.
- [ ] Executes under a non-superuser, non-`BYPASSRLS` application DB role with tenant context set transaction-locally.
- [ ] Uses Bootstrap 5 and Bootstrap Icons only for the new management UI.
- [ ] Matches the shared CEO navigation and page patterns defined in section 2.
- [ ] Includes loading, empty, validation, permission-denied, stale-data, conflict and failure states where relevant.
- [ ] Uses real database aggregates; no hardcoded demo numbers in production UI.
- [ ] Audits business mutations and governance transitions.
- [ ] Preserves distinction between structured master data and document/chunk evidence; ingestion status, approval state and visibility remain independent.
- [ ] Includes automated tests at the appropriate layer and updates API/UI documentation.

## 7. Explicitly out of scope for this Tenant Knowledge Management release

These are separate product epics that should reuse the same tenant, legal entity, project, knowledge, access, citation and audit foundations:

- Full investment-analysis LangGraph orchestration and deterministic financial engine (the Investment Pipeline UI can show existing scenario/report records first).
- Scheduled Executive Brief generation, materiality/risk ranking and notifications.
- Full Project Performance dashboard and operational BI model.
- Public customer-facing real-estate advisor, payment simulator, consent UX and lead handoff.
- CRM/ERP/accounting/project-control write-back beyond the agreed import MVP.
- New project phase/building/parcel/unit price-history/reference-data entities unless the business confirms ownership, key, lifecycle and schema.

## 8. Source of truth for this backlog

- `leo360_schema(2).sql` — latest reviewed SQL baseline for table/column/status/FK/index/view/RLS contracts.
- CEO-oriented Tenant Knowledge Management UI agreed in this conversation — sidebar hierarchy, overview tabs, executive count cards, four-module Core Data Management grid, Knowledge Governance panel, Recent Activity and AI entry points.
- `upgrade-for-real-estate-industry.md` — architecture principles and implementation status; use it as context, but prefer the latest SQL wherever its proposed schema differs from the actual file.
