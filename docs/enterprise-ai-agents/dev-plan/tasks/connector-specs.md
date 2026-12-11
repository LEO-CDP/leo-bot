# LEO BOT — Enterprise Data Connectors & Knowledge Ingestion

## 1. Objective

Implement an enterprise-grade Data Connector module that allows LEO BOT to connect to external business systems, execute engineer-defined read-only queries, synchronize selected records, transform them into structured knowledge, generate embeddings, and persist them in the existing PostgreSQL Knowledge Base.

### Supported connectors

1. PostgreSQL
2. MySQL
3. Microsoft SQL Server
4. ArangoDB
5. MongoDB
6. Webhook API / REST API

### Core principles

- Engineers explicitly define the extraction query for each resource.
- Schema discovery assists query authoring but must never replace it.
- Database connectors execute only approved read-only queries.
- Each resource has its own query, parameters, pagination and result mapping.
- Support initial and incremental synchronization.
- Validate query syntax and preview actual returned records before activation.
- Preserve source lineage, record identity and version history.
- Reuse the existing Knowledge ingestion, embedding and RAG architecture.
- Store source information in `knowledge_sources`.
- Store normalized text, chunks and embeddings in `knowledge_chunks`.
- Embedding dimensions must match `VECTOR(768)`.

**A connector resource must not be marked Ready until its query has been authored, validated, previewed and approved by an authorized engineer.**

---

## 2. Repository inspection — mandatory before implementation

Inspect the existing repository before writing code.

Review:

- Database connection management.
- PostgreSQL repository and transaction utilities.
- `leoai/tenant_knowledge_service.py`.
- `leoai/tenant_knowledge_repository.py`.
- `leoai/knowledge_document_utils.py`.
- `dags_pipelines/knowledge_ingestion_pipeline.py`.
- Existing Dagster jobs/assets/schedules/sensors.
- AI provider and embedding implementation.
- Tenant context and RLS handling.
- Existing admin API and UI conventions.
- Database migrations and initialization.
- Existing tests and fixtures.

Identify reusable components before adding new services.

Expected inspection report:

| Component | Investigation |
|---|---|
| Existing Knowledge ingestion | Identify service and repository entry points |
| Embedding | Identify provider, model and dimension handling |
| Database access | Identify pool, transaction and tenant context |
| Background workers | Identify Dagster orchestration and retry mechanism |
| Admin UI | Identify connector and configuration UI conventions |
| Migrations | Identify migration/bootstrap mechanism |
| Query execution | Identify reusable database libraries and safe execution patterns |

Do not create a parallel Knowledge pipeline, embedding service or tenant manager.

---

## 3. Target architecture

```text
                  EXTERNAL DATA SOURCES
 ┌──────────┬───────┬────────────┬──────────┬─────────┐
 │PostgreSQL│ MySQL │ SQL Server │ ArangoDB │ MongoDB │
 └──────────┴───────┴────────────┴──────────┴─────────┘
                           │
                           ▼
                 CONNECTOR MANAGEMENT
           Connection / Schema Discovery / Secrets
                           │
                           ▼
                  QUERY AUTHORING LAYER
            Engineer-defined SQL / AQL / Mongo Query
                   / REST API extraction
                           │
                           ▼
                   QUERY VALIDATION
             Syntax / Parameters / Permissions
                           │
                           ▼
                   QUERY PREVIEW
              Sample Rows / Result Schema / Explain
                           │
                           ▼
                 APPROVED QUERY CONFIGURATION
                           │
                           ▼
                  SYNC ORCHESTRATOR
          Initial Sync / Incremental Sync / Retry
                           │
                           ▼
                 DATA NORMALIZATION
            Field Mapping / Validation / Checksum
                           │
                           ▼
                 KNOWLEDGE PIPELINE
                Text Generation / Chunking
                           │
                           ▼
                  EMBEDDING SERVICE
                     VECTOR(768)
                           │
                           ▼
                  KNOWLEDGE PERSISTENCE
              ┌─────────────────────────┐
              │     knowledge_sources  │
              │                         │
              │ Source information      │
              │ Connector lineage       │
              │ Version / Checksum      │
              │ Tenant / Access scope   │
              └────────────┬────────────┘
                           │
                           ▼
              ┌─────────────────────────┐
              │     knowledge_chunks   │
              │                         │
              │ Normalized text         │
              │ Chunk metadata          │
              │ Embedding VECTOR(768)   │
              └────────────┬────────────┘
                           │
                           ▼
                    EXISTING LEO BOT RAG
```

**Important:** Connector adapters must not insert records directly into Knowledge tables. They execute approved extraction definitions and pass results to the shared ingestion pipeline.

---

## 4. Engineer-defined Query Configuration

This is a mandatory functional requirement.

### 4.1 Query authoring responsibility

The engineer is responsible for defining exactly how data is retrieved from each external system.

The system must not automatically generate and activate a query based only on discovered tables or column names.

The engineer must define:

1. Resource or table/collection.
2. Initial synchronization query.
3. Incremental synchronization query.
4. Query parameters.
5. Pagination strategy.
6. Watermark or change-detection strategy.
7. Primary-key mapping.
8. Result-field mapping.
9. Content fields used to construct knowledge text.
10. Metadata fields persisted as source metadata or chunk metadata.
11. Excluded or masked fields.
12. Optional deletion detection.

Schema discovery is an assistance feature.

The actual extraction query is the source of truth.

### 4.2 One query configuration per resource

A connector may contain multiple resources.

For example:

```text
ERP PostgreSQL
│
├── projects
│   ├── Initial query
│   ├── Incremental query
│   └── Field mapping
│
├── customers
│   ├── Initial query
│   ├── Incremental query
│   └── Field mapping
│
├── investment_opportunities
│   ├── Initial query
│   ├── Incremental query
│   └── Field mapping
│
└── contracts
    ├── Initial query
    ├── Incremental query
    └── Field mapping
```

Each resource must be independently configurable and synchronizable.

Do not assume one generic query can correctly represent every business entity.

### 4.3 Query configuration model

Create a typed configuration model following existing project conventions.

Conceptual structure:

```yaml
connector:
  connector_id: "erp-postgres"
  name: "ERP PostgreSQL"
  type: "postgresql"
  enabled: true

resources:
  - resource_id: "projects"
    name: "Projects"
    enabled: true

    identity:
      primary_key:
        - "project_id"

    query:
      dialect: "postgresql"

      initial_sync: |
        SELECT
            p.project_id,
            p.project_code,
            p.project_name,
            p.description,
            p.status,
            p.updated_at
        FROM public.projects p
        WHERE p.is_deleted = false
        ORDER BY p.updated_at, p.project_id
        LIMIT :batch_size

      incremental_sync: |
        SELECT
            p.project_id,
            p.project_code,
            p.project_name,
            p.description,
            p.status,
            p.updated_at
        FROM public.projects p
        WHERE
            p.is_deleted = false
            AND (
                p.updated_at > :last_updated_at
                OR (
                    p.updated_at = :last_updated_at
                    AND p.project_id > :last_primary_key
                )
            )
        ORDER BY p.updated_at, p.project_id
        LIMIT :batch_size

      parameters:
        - name: "batch_size"
          type: "integer"
          value: 500

      pagination:
        strategy: "keyset"
        watermark_field: "updated_at"

    mapping:
      record_id: "project_id"
      title: "project_name"

      content:
        - "project_name"
        - "project_code"
        - "description"
        - "status"

      metadata:
        - "project_code"
        - "status"
        - "updated_at"

      excluded_fields:
        - "internal_secret"
        - "password"

    synchronization:
      mode: "incremental"
      schedule_minutes: 15
      enabled: false
```

The example illustrates the required configuration contract. It must be adapted to the actual database driver and source schema.

Do not execute the example as a default query against an unknown external database.

### 4.4 Query lifecycle

Every query definition must follow this lifecycle:

```text
Draft
  ↓
Syntax Validation
  ↓
Parameter Validation
  ↓
Connection & Permission Validation
  ↓
Query Preview
  ↓
Result Schema Validation
  ↓
Field Mapping Validation
  ↓
Engineer Approval
  ↓
Ready for Synchronization
  ↓
Initial Sync / Incremental Sync
```

A failed validation must prevent activation.

Query changes must create a new configuration revision and preserve an audit trail.

The engineer must be able to compare the current and previous query definitions.

---

## 5. Query execution and safety

### 5.1 Read-only execution

Database connectors must operate using least-privilege read-only accounts.

Additionally, enforce read-only behavior in the application.

For SQL connectors:

- Allow approved `SELECT` queries.
- Support read-only `WITH ... SELECT` queries when the database dialect permits them.
- Reject `INSERT`, `UPDATE`, `DELETE`, `MERGE`, `DROP`, `ALTER`, `CREATE`, `TRUNCATE`, `CALL`, `EXEC` and other write-capable operations.
- Reject multiple SQL statements.
- Reject `SELECT INTO` and equivalent write-producing constructs.
- Do not expose arbitrary query execution to ordinary users.
- Use database-level read-only transactions or equivalent safeguards where supported.
- Do not rely on regex alone for SQL safety. Use a dialect-aware parser or validator where feasible, backed by source database permissions.

The database account's permissions remain the primary security boundary.

### 5.2 Parameter binding

All runtime values must use bound parameters.

Examples:

```sql
WHERE updated_at > :last_updated_at
LIMIT :batch_size
```

Do not interpolate values into SQL using Python string formatting, f-strings or concatenation.

Database identifiers such as schema, table and column names must be validated against discovered metadata and safely quoted using the appropriate driver/dialect.

The query author may write the extraction query, but runtime values must still be parameterized.

### 5.3 Query preview

Before enabling synchronization, provide a preview operation.

The preview should return:

- Query validation status.
- Execution duration.
- Number of returned rows.
- Result column names and types.
- Sample records.
- Missing required fields.
- Null and invalid value statistics.
- Query execution errors.
- Optional execution plan or query cost information where supported.

Preview must be bounded by a configurable row limit and timeout.

It must not retrieve an entire production table into memory.

Sensitive values should be masked in preview output.

### 5.4 Query validation

Validate:

- Database dialect and syntax.
- Parameter names and types.
- Required primary-key fields.
- Watermark fields for incremental synchronization.
- Stable ordering.
- Pagination support.
- Result column availability.
- Mapping consistency.
- Query timeout and maximum result limits.
- Read-only execution permissions.

Do not automatically activate a query after schema discovery.

---

## 6. Database-specific query support

### 6.1 PostgreSQL

Allow engineers to write native PostgreSQL SQL.

Support:

- SELECT and supported WITH/CTE queries.
- Joins and subqueries.
- Views.
- Explicit projections.
- Parameterized filters.
- Keyset pagination.
- Composite primary keys.
- Timestamp-based incremental queries.
- Optional CDC integration in a later implementation.

Example incremental query:

```sql
SELECT
    p.project_id,
    p.project_code,
    p.project_name,
    p.description,
    p.status,
    p.updated_at
FROM public.projects p
WHERE
    p.updated_at > :last_updated_at
    OR (
        p.updated_at = :last_updated_at
        AND p.project_id > :last_primary_key
    )
ORDER BY
    p.updated_at,
    p.project_id
LIMIT :batch_size;
```

The engineer must verify that the selected watermark and primary key are indexed appropriately for production workloads.

### 6.2 MySQL

Allow engineers to write native MySQL SQL.

Support:

- SELECT and supported CTE queries.
- Joins and subqueries.
- Views.
- Bound parameters.
- Configurable LIMIT and keyset pagination.
- Primary-key discovery.
- Timestamp and composite-key watermarks.
- Optional binlog CDC as an advanced capability.

Example:

```sql
SELECT
    c.customer_id,
    c.customer_code,
    c.full_name,
    c.email,
    c.customer_status,
    c.updated_at
FROM customers c
WHERE
    c.updated_at > :last_updated_at
    OR (
        c.updated_at = :last_updated_at
        AND c.customer_id > :last_primary_key
    )
ORDER BY
    c.updated_at,
    c.customer_id
LIMIT :batch_size;
```

### 6.3 Microsoft SQL Server

Allow engineers to write native SQL Server queries.

Support:

- SELECT and supported CTE queries.
- Joins, subqueries and views.
- Bound parameters.
- TOP or OFFSET/FETCH pagination.
- Timestamp-based synchronization.
- Composite primary keys.
- Optional Change Tracking or CDC when enabled.

Example:

```sql
SELECT TOP (@batch_size)
    p.project_id,
    p.project_code,
    p.project_name,
    p.description,
    p.status,
    p.updated_at
FROM dbo.projects p
WHERE
    p.updated_at > @last_updated_at
    OR (
        p.updated_at = @last_updated_at
        AND p.project_id > @last_primary_key
    )
ORDER BY
    p.updated_at,
    p.project_id;
```

The SQL Server adapter must translate the connector's logical checkpoint parameters into the driver's supported binding format.

### 6.4 ArangoDB

Allow engineers to write native AQL.

Support:

- FOR / FILTER / SORT / LIMIT / RETURN.
- Collection selection.
- Document key mapping.
- Projection and field transformation.
- Parameterized AQL bind variables.
- Initial and incremental queries.

Example:

```aql
FOR p IN projects
    FILTER p.isDeleted != true
    FILTER p.updatedAt > @last_updated_at
    SORT p.updatedAt ASC, p._key ASC
    LIMIT @batch_size
    RETURN {
        project_id: p._key,
        project_code: p.projectCode,
        project_name: p.projectName,
        description: p.description,
        status: p.status,
        updated_at: p.updatedAt
    }
```

Use `@bindVariables`; do not construct AQL through unsafe string interpolation.

Do not treat `_rev` as a globally sortable change cursor.

If no reliable change timestamp or change-feed mechanism exists, use full-scan plus checksum comparison.

### 6.5 MongoDB

Allow engineers to define native MongoDB query filters, projections and aggregation pipelines.

Support:

- Collection selection.
- Filter document.
- Projection.
- Sort.
- Limit and batch size.
- Aggregation pipeline with an approved read-only stage allowlist.
- `_id` or configured primary-key mapping.
- Timestamp-based incremental synchronization.
- Change Streams as an optional supported strategy.

Example configuration:

```json
{
  "collection": "projects",
  "filter": {
    "isDeleted": false,
    "$or": [
      {
        "updatedAt": {
          "$gt": "{{last_updated_at}}"
        }
      },
      {
        "updatedAt": "{{last_updated_at}}",
        "_id": {
          "$gt": "{{last_primary_key}}"
        }
      }
    ]
  },
  "projection": {
    "_id": 1,
    "projectCode": 1,
    "projectName": 1,
    "description": 1,
    "status": 1,
    "updatedAt": 1
  },
  "sort": {
    "updatedAt": 1,
    "_id": 1
  }
}
```

The `{{...}}` notation is illustrative only. Implement actual parameter binding through the MongoDB driver rather than textual replacement.

For aggregation pipelines, reject write stages such as `$out` and `$merge`.

Do not silently fall back from Change Streams to an unreliable cursor.

### 6.6 Webhook API and REST API

Treat inbound webhooks and outbound API polling as different ingestion modes.

**Inbound webhook**

The engineer configures:

- HTTP method and endpoint.
- Authentication.
- HMAC signature validation where supported.
- Event types.
- Payload schema.
- JSONPath or equivalent field extraction.
- External record ID.
- Event ID for idempotency.
- Mapping into canonical knowledge records.

Webhook delivery is event-driven; it does not require the connector to issue a SELECT query.

**Outbound REST API polling**

When the upstream provider exposes an API that must be queried, the engineer defines:

- HTTP method, normally GET.
- Endpoint/path.
- Query parameters.
- Headers or secret references.
- Pagination strategy.
- Incremental filters or timestamp parameters.
- Response extraction path.
- Result mapping.
- Rate-limit handling.

Do not allow arbitrary API calls or unrestricted methods through the connector.

---

## 7. Query result mapping and canonical records

The query output must be mapped into a canonical record model before entering the Knowledge pipeline.

Suggested canonical structure:

```python
class CanonicalKnowledgeRecord:
    external_record_id: str
    title: str
    content_fields: dict
    metadata: dict
    source_updated_at: datetime | None
    source_deleted: bool
    checksum_sha256: str
```

The engineer explicitly maps query output columns into:

| Mapping | Meaning |
|---|---|
| `record_id` | Stable external record identifier |
| `title` | Human-readable source title |
| `content` | Fields used to create embedding text |
| `metadata` | Fields retained as source metadata |
| `updated_at` | Incremental synchronization watermark |
| `is_deleted` | Optional deletion marker |
| `excluded_fields` | Fields that must not enter Knowledge |

A missing required `record_id` or invalid content mapping must fail validation.

Do not embed all returned fields automatically.

---

## 8. Incremental synchronization

Support initial and incremental modes.

### Initial sync

1. Load approved query configuration.
2. Validate source connection and read-only permissions.
3. Execute the approved initial query.
4. Read records in bounded batches.
5. Normalize and validate results.
6. Calculate checksums.
7. Generate knowledge text.
8. Create chunks and embeddings.
9. Persist source metadata and chunks.
10. Record successful progress and checkpoint.
11. Mark the run complete.

### Incremental sync

1. Load the previous checkpoint.
2. Execute the approved incremental query with bound checkpoint parameters.
3. Normalize returned records.
4. Compare checksums with the latest indexed source version.
5. Skip unchanged records.
6. Create a new version for changed records.
7. Apply the configured deletion policy.
8. Persist the updated checkpoint only after successful processing.
9. Record run metrics and errors.

### Cursor strategy

Prefer a composite cursor:

```text
(updated_at, primary_key)
```

This avoids losing records with identical timestamps.

Requirements:

- Stable ordering.
- Unique tiebreaker.
- Bound parameters.
- Checkpoint persistence.
- Safe resume after failure.
- No `OFFSET` pagination for large datasets when keyset pagination is available.

If the source lacks a reliable watermark, use full-scan and checksum comparison or an explicitly supported change-feed mechanism.

Do not invent an `updated_at` field when the source does not have one.

### Query changes

When an engineer changes a query:

- Create a new query revision.
- Store the previous revision.
- Revalidate the result schema.
- Revalidate all field mappings.
- Re-run preview.
- Require approval before synchronization.
- Determine whether the change requires a full re-sync or incremental continuation.

Do not automatically reuse an old checkpoint when the query's identity, ordering or watermark semantics have changed.

---

## 9. Knowledge persistence using the uploaded SQL schema

The existing SQL schema separates source records from their searchable chunks.

### 9.1 `knowledge_sources`

Create one logical source record per external record version.

Map the available columns:

| Column | Connector purpose |
|---|---|
| `id` | Generated UUID |
| `tenant_id` | Tenant ownership |
| `user_id` | Authenticated user or designated service principal |
| `source_type` | Use the valid `dataset` enum value when appropriate |
| `name` | Human-readable source title |
| `code_name` | Optional business code |
| `uri` | Sanitized source locator |
| `status` | Existing processing status |
| `visibility_scope` | Existing visibility scope |
| `approval_status` | Follow existing approval workflow |
| `owner_unit` | Optional department |
| `content_version` | External record content version |
| `source_record_id` | Stable external record identity |
| `checksum_sha256` | Normalized content checksum |
| `metadata` | Connector lineage and synchronization information |
| `created_at` / `updated_at` | Audit timestamps |

Use `source_record_id` to preserve the identity of an upstream record across synchronization runs.

Do not create a new knowledge source for every repeated delivery of the same unchanged external record.

### 9.2 Source lineage in `metadata`

Recommended metadata:

```json
{
  "origin": "data_connector",
  "connector": {
    "connector_id": "connector-uuid",
    "connector_name": "ERP PostgreSQL",
    "connector_type": "postgresql"
  },
  "query": {
    "resource_id": "projects",
    "query_revision": 3,
    "query_hash": "sha256-hash",
    "mapping_version": 2
  },
  "source": {
    "database": "enterprise",
    "schema": "public",
    "resource": "projects",
    "primary_key": {
      "project_id": "project-1001"
    },
    "external_record_id": "project-1001",
    "source_updated_at": "2026-12-11T08:00:00Z"
  },
  "synchronization": {
    "sync_run_id": "sync-run-uuid",
    "sync_mode": "incremental",
    "ingested_at": "2026-12-11T08:05:00Z"
  }
}
```

This ensures that each vectorized record can be traced to:

- Connector.
- Source database.
- Resource/table/collection.
- Query revision.
- Field mapping revision.
- External record.
- Synchronization run.

Never store passwords, tokens or other credentials in the metadata.

### 9.3 `knowledge_chunks`

The existing schema stores the searchable content and vector:

```sql
content      TEXT NOT NULL,
embedding    VECTOR(768) NOT NULL,
chunk_sequence INT,
metadata     JSONB
```

Generate normalized text from explicitly mapped content fields.

Example:

```text
Project Name: The Grand Riverside
Project Code: GR-001
Project Status: Under Construction
Developer: Example Development Group
Location: Thu Duc City, Ho Chi Minh City
Description: Residential development with commercial facilities.
Last Updated: 2026-12-11
```

Generate embeddings and store them in `knowledge_chunks`.

Do not add embedding vectors to `knowledge_sources`.

### 9.4 Embedding requirements

- Reuse the existing embedding service.
- Validate exactly 768 dimensions.
- Do not silently truncate or pad embeddings.
- Fail the affected record if dimensions do not match.
- Use batch embedding where supported.
- Do not keep long database transactions open while waiting for the embedding provider.

### 9.5 Source activation

Use a safe persistence flow:

```text
Execute approved query
        ↓
Normalize and validate record
        ↓
Calculate checksum
        ↓
Compare latest source version
        ↓
Generate knowledge text
        ↓
Generate chunks and embeddings
        ↓
Persist source version and chunks
        ↓
Verify persistence
        ↓
Apply approval policy
        ↓
Activate according to existing workflow
        ↓
Archive previous active version
```

A processing failure must never make an incomplete record retrievable.

Do not automatically approve synchronized data or expose it as public.

---

## 10. Connector configuration and synchronization metadata

Inspect for existing models and tables first.

If missing, create versioned migrations for:

### `data_connectors`

Stores connector configuration, type, secret references and tenant ownership.

### `connector_resources`

Stores per-resource definitions:

- Resource name.
- Query dialect.
- Initial query.
- Incremental query.
- Query revision.
- Query hash.
- Parameter definitions.
- Pagination configuration.
- Primary-key definition.
- Watermark definition.
- Result mapping.
- Enabled state.
- Approval state.

### `connector_sync_runs`

Stores synchronization execution history and metrics.

### `connector_sync_checkpoints`

Stores progress per connector resource.

Suggested checkpoint:

```json
{
  "watermark": "2026-12-11T08:00:00Z",
  "primary_key": "project-1001",
  "query_revision": 3,
  "query_hash": "sha256-hash"
}
```

All new tables must follow existing tenant architecture:

- `tenant_id VARCHAR(50) NOT NULL`.
- Tenant-scoped indexes and uniqueness.
- Composite foreign keys where appropriate.
- RLS and `FORCE ROW LEVEL SECURITY`.
- Transaction-local `app.tenant_id`.
- Non-superuser application role.

Secrets must remain in the existing secure secret mechanism, not ordinary configuration JSON.

---

## 11. Security and multi-tenancy

- Use read-only database accounts.
- Enforce read-only transactions where supported.
- Use parameterized queries.
- Restrict query authoring and approval to authorized engineers.
- Audit query creation, update, approval and execution.
- Redact source credentials from logs and API responses.
- Derive tenant ownership from trusted server-side context.
- Never trust `tenant_id` in external query results or webhook payloads.
- Use tenant-aware checkpoint and synchronization records.
- Validate linked `legal_entity_code`, `project_id` and `opportunity_id` against the same tenant.
- Preserve existing RLS and FORCE RLS.
- Use TLS and certificate validation where supported.

A connector must never read or write knowledge belonging to another tenant.

---

## 12. Retry, validation and schema drift

### Retry

Retry transient failures only:

- Network timeout.
- Temporary connection failure.
- Rate limiting.
- Temporary service unavailability.
- Temporary embedding provider failure.

Use exponential backoff with jitter and a configurable retry limit.

Do not endlessly retry invalid query syntax, permission errors or invalid mappings.

### Schema drift

Detect:

- New columns.
- Removed columns.
- Changed types.
- Renamed fields.
- Missing primary key.
- Missing watermark.
- Query result schema changes.

Do not automatically include new fields in the embedding content.

If query output changes, require mapping review and a new approved configuration revision.

### Deletion handling

Support an explicit policy:

- Archive source.
- Remove current retrieval eligibility.
- Retain historical versions.
- Audit deletion events.

Do not hard-delete knowledge by default.

Do not interpret a partial or failed sync as proof that upstream records were deleted.

---

## 13. Performance and operational requirements

Support:

- Configurable batch sizes.
- Keyset pagination.
- Connection pooling.
- Bounded concurrency.
- Embedding batching.
- Rate limiting and backpressure.
- Independent resource synchronization.
- Graceful worker shutdown.
- Checkpoint-based recovery.
- Configurable query timeout.
- Query execution metrics.

Never load a complete enterprise table into memory.

Monitor:

- Query execution time.
- Rows returned.
- Records created, updated, skipped and archived.
- Failed records.
- Embedding usage and failures.
- Checkpoint position.
- Last successful synchronization.
- Queue backlog.
- Query revision.
- Sync duration.

---

## 14. Admin and API integration

Extend the existing admin architecture.

Required functionality:

1. Create and configure connector.
2. Test connection.
3. Discover databases, schemas, tables and collections.
4. Select resource.
5. Write or edit extraction query.
6. Configure initial and incremental queries.
7. Configure query parameters.
8. Validate query.
9. Preview sample results.
10. Inspect output columns and types.
11. Configure field mapping.
12. Save query revision.
13. Approve query.
14. Run initial synchronization.
15. Run incremental synchronization.
16. Pause/resume synchronization.
17. Review sync history.
18. Inspect failed records.
19. Retry failed records.
20. Inspect resulting Knowledge sources.

### Query Editor UX

The admin interface should provide:

- Connector selector.
- Resource selector.
- Query language/dialect indicator.
- SQL/AQL/query editor.
- Initial Sync / Incremental Sync tabs.
- Parameter configuration.
- Validate Query action.
- Preview Results action.
- Result schema panel.
- Sample rows panel.
- Mapping panel.
- Query revision history.
- Approval status.
- Last execution information.

For SQL connectors, use syntax highlighting for the corresponding SQL dialect.

The editor should provide schema autocomplete where feasible.

Schema autocomplete is assistance only. It must not silently rewrite or execute an unapproved query.

Never expose saved credentials or arbitrary SQL execution to ordinary users.

---

## 15. Testing requirements

### Query tests

For each connector, test:

- Valid query.
- Invalid syntax.
- Missing parameters.
- Incorrect parameter types.
- Multiple statements.
- Write-operation rejection.
- Query timeout.
- Read-only permission.
- Empty results.
- Missing required result fields.
- Stable ordering.
- Pagination boundaries.
- Watermark continuation.
- Query revision changes.
- Query preview limits.

### Synchronization tests

Test:

- Initial sync.
- Incremental sync.
- New record.
- Updated record.
- Unchanged record.
- Duplicate delivery.
- Same timestamp across multiple records.
- Worker restart.
- Failed batch recovery.
- Checkpoint persistence.
- Source deletion.
- Schema drift.

### Knowledge tests

Verify:

- Correct tenant in `knowledge_sources`.
- Correct `source_record_id`.
- Correct `content_version`.
- Correct checksum.
- Correct query revision and lineage.
- Correct text normalization.
- Correct chunk metadata.
- Exactly 768 embedding dimensions.
- Correct source-to-chunk relationship.
- No incomplete active sources.
- No duplicate active versions for unchanged data.
- Previous versions remain traceable.

### Security tests

Test two separate tenants.

Verify:

- Tenant A cannot read Tenant B's connector configuration.
- Tenant A cannot read Tenant B's query definitions or checkpoints.
- Tenant A cannot read Tenant B's sync history.
- Tenant A cannot retrieve Tenant B's sources or chunks.
- Query authoring and approval require the correct role.
- Webhook payload cannot override tenant ownership.
- Source queries cannot perform write operations.
- Background workers preserve tenant context.

---

## 16. Implementation phases

### Phase 1 — Repository assessment

Inspect existing Knowledge ingestion, embeddings, tenant architecture, connectors, migrations and test conventions.

Deliverable: architecture map and file-level implementation plan.

### Phase 2 — Query definition foundation

Implement:

- Connector models.
- Resource models.
- Query configuration models.
- Query revision history.
- Parameter definitions.
- Query validation interface.
- Query preview interface.
- Query approval state.

Deliverable: engineers can define, validate and preview extraction queries without enabling synchronization.

### Phase 3 — Connector adapters

Implement:

1. PostgreSQL.
2. MySQL.
3. SQL Server.
4. ArangoDB.
5. MongoDB.
6. Webhook API and REST polling where required.

Deliverable: all supported connectors can execute their approved extraction definitions.

### Phase 4 — Initial and incremental synchronization

Implement:

- Query execution.
- Pagination.
- Watermarks.
- Checkpoints.
- Retry.
- Idempotency.
- Deletion policy.
- Schema drift handling.

Deliverable: restartable and traceable synchronization.

### Phase 5 — Knowledge integration

Implement:

- Canonical record normalization.
- `knowledge_sources` persistence.
- Chunk generation.
- Embedding generation.
- `knowledge_chunks` persistence.
- Versioning and activation.

Deliverable: external business data is searchable through existing LEO BOT RAG.

### Phase 6 — Admin experience

Implement query editor, schema browser, preview, mapping, approval, synchronization controls and history.

Deliverable: engineers can configure and manage connectors without directly editing database records.

### Phase 7 — Testing and documentation

Run unit, integration, security and retrieval tests.

Deliverable: tested implementation, migrations, operational guide and sample connector configurations.

---

## 17. Definition of Done

- [ ] Engineers can define extraction queries per resource.
- [ ] SQL dialects, AQL and MongoDB query configurations are supported.
- [ ] Webhook event mapping and REST polling are handled appropriately.
- [ ] Initial and incremental queries are independently configurable.
- [ ] Query parameters are bound safely.
- [ ] Query validation and bounded preview work.
- [ ] Query revisions and approval are audited.
- [ ] Query execution is read-only.
- [ ] Result columns are mapped into canonical records.
- [ ] Initial synchronization works.
- [ ] Incremental synchronization works.
- [ ] Checkpoints allow safe recovery.
- [ ] Duplicate records and unchanged content are handled correctly.
- [ ] Source lineage is persisted.
- [ ] `knowledge_sources` stores source metadata and version information.
- [ ] `knowledge_chunks` stores content and `VECTOR(768)` embeddings.
- [ ] Existing Knowledge/RAG retrieval can retrieve synchronized data.
- [ ] Tenant isolation is verified.
- [ ] Existing functionality is not broken.
- [ ] Migrations, tests and documentation are complete.

---

## 18. VS Code Agent execution instructions

Work directly in the existing repository.

1. Inspect the entire relevant implementation before changing code.
2. Produce a file-level implementation plan.
3. Implement query authoring and validation before connector synchronization.
4. Ensure engineers can write and test queries for each resource.
5. Never assume discovered schema is sufficient to define extraction behavior.
6. Keep every database connector read-only.
7. Use parameter binding and dialect-aware query validation.
8. Reuse existing Knowledge, chunking and embedding services.
9. Do not duplicate the existing RAG pipeline.
10. Follow the uploaded SQL schema and existing tenant security model.
11. Add migration only when necessary.
12. Add tests alongside each feature.
13. Run relevant tests and fix regressions.
14. Report incomplete connector capabilities honestly.

At completion, report:

- Architecture and data flow.
- Files created and modified.
- Connector capabilities.
- Sample approved queries for each supported connector.
- Query validation and preview test results.
- Initial/incremental synchronization strategy.
- Checkpoint and retry behavior.
- Knowledge persistence and embedding results.
- Tenant isolation and read-only test results.
- Actual test pass/fail counts.
- Known limitations.

**Final expected outcome:** an engineer-controlled, multi-tenant, read-only data integration platform. Engineers explicitly define how external business data is extracted; LEO BOT validates and executes those queries, synchronizes records safely, and converts the results into versioned, traceable and searchable Knowledge records.