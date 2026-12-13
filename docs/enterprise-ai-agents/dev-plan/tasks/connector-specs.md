# LEO BOT — Enterprise Data Connectors & Knowledge Ingestion

## 1. Objective

Implement an enterprise-grade Data Connector module that connects LEO BOT to external business systems, extracts engineer-selected records or files, transforms them into structured knowledge, generates embeddings, and persists them through the existing Knowledge ingestion pipeline.

### Supported connectors

1. PostgreSQL
2. MySQL
3. Microsoft SQL Server
4. ArangoDB
5. MongoDB
6. Webhook API / REST API
7. AWS S3-compatible object storage, including MinIO
8. Google Cloud Storage (GCS)

### Core principles

- Engineers explicitly define the extraction method for each resource: a query, API request, or file-selection rule.
- Schema discovery assists query authoring but must never replace it.
- Database connectors execute only approved read-only queries; object-storage connectors only list and read configured objects.
- Each resource has its own extraction definition, parameters or selection rules, pagination and result mapping.
- Support initial and incremental synchronization.
- Validate the extraction definition and preview returned records or selected files before activation.
- Preserve source lineage, record identity and version history.
- Reuse the existing Knowledge ingestion, embedding and RAG architecture.
- Store source information in `knowledge_sources`.
- Store normalized text, chunks and embeddings in `knowledge_chunks`.
- Embedding dimensions must match `VECTOR(768)`.

**A connector resource must not be marked Ready until its extraction definition has been configured, validated, previewed and approved by an authorized engineer.**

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
 PostgreSQL · MySQL · SQL Server · ArangoDB · MongoDB
 Webhook / REST · AWS S3 / MinIO · Google Cloud Storage
                           │
                           ▼
                 CONNECTOR MANAGEMENT
           Connection / Schema Discovery / Secrets
                           │
                           ▼
               EXTRACTION DEFINITION
       SQL / AQL / Mongo Query / API / File Selection
                           │
                           ▼
                 DEFINITION VALIDATION
           Syntax / Parameters / URLs / Permissions
                           │
                           ▼
                 EXTRACTION PREVIEW
         Sample Rows / File Listing / Result Schema
                           │
                           ▼
              APPROVED EXTRACTION CONFIGURATION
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

### 3.1 Operating model

Separate connector management, orchestration and extraction responsibilities:

| Plane | Responsibility | Recommended component |
|---|---|---|
| Control plane | Connector/resource configuration, credentials references, approvals and schedules | Existing admin API and PostgreSQL metadata |
| Orchestration plane | Due-run discovery, dispatch, retry and run monitoring | Dagster sensors and jobs |
| Data plane | Source-specific extraction, bounded batches and normalization | Python connector adapters |
| Knowledge processing | Parsing, chunking, embeddings and persistence | Existing Knowledge ingestion pipeline |

Store connector metadata in an application-owned PostgreSQL schema (for example, `connector_metadata`). Keep Dagster's run/event/schedule storage logically separate; the stores may share a PostgreSQL server, but should use separate databases or schemas. Prefer database-driven Dagster scheduling over creating a hard-coded schedule for every connector, so connector schedules can be managed without code deployments.

The normal processing path is the existing Knowledge ingestion pipeline. If extraction workers must be separated from that service, an authenticated gRPC boundary may carry bounded batches; in that deployment, persist a batch ledger and advance a checkpoint only after the receiving service acknowledges durable processing. Do not introduce a second Knowledge, chunking or embedding pipeline.

---

## 4. Engineer-defined Query Configuration

This is a mandatory functional requirement for query-based connectors. File connectors use an equivalent engineer-defined selection configuration.

### 4.1 Query authoring responsibility

The engineer is responsible for defining exactly how data is retrieved from each external system.

The system must not automatically generate and activate a query based only on discovered tables or column names.

For file connectors, the engineer must define the bucket, prefix or URL, file-selection rules, supported formats and any required metadata mapping. Listing a bucket must never imply that every object should be ingested.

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

### 4.4 Extraction-definition lifecycle

Every extraction definition must follow this lifecycle:

```text
Draft
  ↓
Definition Validation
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

For queries, definition validation includes syntax and parameter checks. For object storage, it includes URL/endpoint validation, read access, path/prefix checks and a bounded file-list preview. Changes to a query or file-selection definition must create a new configuration revision and preserve an audit trail.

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

## 6. Connector-specific extraction support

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

### 6.7 AWS S3 and MinIO

Treat AWS S3 and MinIO as one S3-compatible object-storage connector. Support a bucket URI such as `s3://bucket-name/path/prefix/`; for MinIO, configure the S3-compatible endpoint separately. Recognize HTTPS bucket URLs only when their host and addressing style match the configured AWS region or MinIO endpoint. Do not fetch arbitrary user-supplied URLs.

The engineer configures:

- Bucket and optional prefix or exact object URL.
- Optional include/exclude patterns and supported file types.
- AWS region or MinIO endpoint, when applicable.
- A secret reference or workload identity with least-privilege list/read access.
- Initial and incremental listing behavior.

Use the existing file extraction and Knowledge ingestion path for supported file formats. Preserve bucket, object key and version ID (when available) as source identity and lineage. Paginate listings and process files in bounded batches. Use object versioning or a reliable modification cursor where available; otherwise perform a bounded full listing with content checksums. Do not assume an ETag is always an MD5 checksum, and do not advance a listing checkpoint until the corresponding files have been durably processed.

### 6.8 Google Cloud Storage

For this specification, “Google Cloud” means Google Cloud Storage buckets and objects; BigQuery is a separate connector and is not included here. Support `gs://bucket-name/path/prefix/` and recognized Google Cloud Storage HTTPS object URLs. Resolve credentials through Application Default Credentials or a secure service-account reference; never store raw service-account keys in connector configuration.

The engineer configures the bucket, optional prefix or exact object URL, include/exclude patterns, supported file types and read-only identity. List and download only the configured objects, using bounded pagination and the existing file extraction/Knowledge ingestion path. Preserve bucket, object name and generation number as source identity and lineage. Use generation/version metadata or a reliable modification cursor for incremental sync; otherwise use a bounded full listing with content checksums. Advance checkpoints only after durable processing succeeds.

---

## 7. Extraction result mapping and canonical records

Every connector's extracted output must be mapped into a canonical record model before entering the Knowledge pipeline. Database and API rows map directly; file objects pass through the existing file extraction path before their content and metadata are mapped.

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

The engineer explicitly maps query output columns or extracted file metadata into:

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

1. Load approved extraction configuration.
2. Validate source connection and read-only permissions.
3. Execute the approved initial query or file-selection definition.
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
2. Execute the approved incremental query with bound checkpoint parameters, or list objects from the saved file-source checkpoint.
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

For file sources, include the provider, bucket, object key, version/generation and configured prefix instead of database/schema fields. Store object URLs only after removing query-string credentials such as signed URL parameters.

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

### 9.6 Production-scale Knowledge storage

Design for at least **1,000,000 documents**, but size the database for chunks rather than documents. A realistic document may create tens or hundreds of `knowledge_chunks`, so a 1M-document corpus can be a 20–100M-row vector table.

At that scale, PostgreSQL remains the system of record for metadata, lineage, governance and vectors. Do not introduce a second searchable copy unless a measured PostgreSQL/pgvector capacity or latency limit requires it. If a dedicated vector service is introduced later, PostgreSQL remains authoritative and the vector service must be rebuildable from the same immutable version and chunk records.

#### Versioned write model

Treat a source version as immutable after activation:

1. Resolve the logical source identity from `(tenant_id, source_record_id)` or a source-specific stable identity.
2. Insert a new `knowledge_sources` version with a pending/processing status and incremented `content_version`.
3. Generate and validate chunks and embeddings outside any long database transaction.
4. Insert the new version's chunks in bounded batches.
5. In one short transaction, mark the new version active/current and archive the previous version.
6. Leave the previous version traceable until its retention period expires.

Use an explicit `logical_source_id` plus `supersedes_source_id`/`is_current` contract on `knowledge_sources`. Add a partial unique index on `(tenant_id, logical_source_id) WHERE is_current`. Backfill legacy direct uploads with a deterministic logical identity; connector sources should derive it from the connector/resource and stable external record identity. Do not implement a new version by holding a row lock while deleting and reinserting all chunks for the same source, because a large document can create long locks, WAL spikes and reader contention.

Prefer `ON CONFLICT` on a stable tenant/source/version key for idempotent connector retries. A checksum is a deduplication aid, not a globally unique document identity: two different external records may legitimately contain identical text. Avoid a uniqueness constraint such as `(tenant_id, checksum_sha256, content_version)` unless the product explicitly requires cross-source content deduplication.

For a one-document failure, roll back only the short publication transaction; retain failed staging/run metadata for diagnosis. Never expose a partially populated source version.

#### CRUD and pagination rules

Use tenant-scoped, indexable access patterns for all CRUD:

- Fetch a source by `(tenant_id, id)` and update it by the same key.
- Resolve the latest version by `(tenant_id, source_record_id, content_version DESC)`.
- List sources with deterministic keyset pagination on `(updated_at, id)`, not large `OFFSET` values.
- List chunks by `(tenant_id, source_id, chunk_sequence, id)`; cap the page size.
- Use `SELECT` projections appropriate to the endpoint. Do not return `embedding`, raw `metadata::text` or full chunk content from list screens unless explicitly requested.
- Use `INSERT ... ON CONFLICT` or batched `COPY`/multi-row insertion for ingestion. Never issue one unbounded transaction for a large corpus.
- Perform source/chunk replacement by publishing a new version. For operational cleanup, soft-delete/archive first and delete old data in bounded batches later.
- Replace live exact `COUNT(*)` dashboard queries with materialized/cached counters or approximate statistics. Exact counts may be computed asynchronously and labelled with freshness.
- Set a server-enforced maximum page size and query timeout for each API/workload.

For bulk maintenance, process batches of a measured size (for example, 500–2,000 chunks initially), commit between batches, and store progress/checkpoints. Avoid a single unbounded `DELETE ... RETURNING` over millions of rows.

#### Schema changes required for the scale model

| Table/column | Purpose |
|---|---|
| `knowledge_sources.logical_source_id` | Stable identity shared by all versions of one logical document |
| `knowledge_sources.supersedes_source_id` | Previous version traceability |
| `knowledge_sources.is_current` | Partial-unique current-version selection |
| `knowledge_chunks.retrievable` | Indexed eligibility for ANN search; false for pending, rejected, expired or archived versions |
| Optional chunk scope columns | Relational tenant/project/legal-entity filters proven necessary by hot-query plans |

Keep the existing `source_record_id`, `content_version` and checksum for lineage and deduplication diagnostics. Review and, where appropriate, replace the existing checksum/version uniqueness with `(tenant, logical_source_id, content_version)` or another logical-version key. The retrieval-eligibility flag must be updated through the same publication/archive transaction as `knowledge_sources.status`, or by a transactional outbox consumer with a strict convergence SLO.

#### Required B-tree and JSON indexes

Validate indexes with production `EXPLAIN (ANALYZE, BUFFERS)`, then remove redundant indexes that are not selected by real queries. At minimum, evaluate:

```sql
CREATE INDEX knowledge_sources_owner_recent_ix
ON knowledge_sources (tenant_id, user_id, updated_at DESC, id DESC);

CREATE INDEX knowledge_sources_scope_recent_ix
ON knowledge_sources (
    tenant_id, approval_status, visibility_scope, status,
    updated_at DESC, id DESC
)
WHERE status = 'active';

CREATE INDEX knowledge_sources_record_latest_ix
ON knowledge_sources (
    tenant_id, source_record_id, content_version DESC, id DESC
)
WHERE source_record_id IS NOT NULL;

CREATE INDEX knowledge_chunks_source_sequence_ix
ON knowledge_chunks (tenant_id, source_id, chunk_sequence, id);
```

Index only JSON fields that appear in frequent equality/range filters, using generated columns or expression indexes where possible. Do not index entire `metadata` JSONB by default at this scale; a broad GIN index increases write, storage and vacuum cost and is not a substitute for known relational filter columns. Use the existing FTS indexes only for workflows that execute full-text search, and replace broad `ILIKE` scans with a proper tsvector/trigram path.

#### Vector retrieval strategy

The current IVFFlat index must not be assumed to scale with a corpus simply because it exists. Start with HNSW for the primary cosine retrieval path and benchmark it before committing to a production configuration. Example starting parameters are `m = 16` and `ef_construction = 64`, then tune construction effort, `ef_search` and connection/memory limits against recall and p95 latency. These values are baselines, not production guarantees.

Always apply the following retrieval rules:

1. Filter by `tenant_id` in both the ANN search and the final source join.
2. Search only retrieval-eligible versions. Use an indexed `retrievable` flag on `knowledge_chunks` and update it atomically when a source version is published or archived.
3. Over-fetch ANN candidates before applying source governance filters when HNSW cannot pre-filter all predicates; rerank the exact final distance and recheck tenant, status, approval, visibility and effective dates.
4. Use cosine distance consistently with normalized embeddings. Do not mix `<->` with a cosine index or mix L2, inner-product and cosine metrics across write/search paths.
5. Maintain per-query HNSW `ef_search`/iterative-search settings and a recall SLO. Increase search effort for a larger candidate request rather than silently returning lower recall.
6. Keep chunk embeddings and content out of list/count/admin queries. Return only candidate IDs and distances first when the source details are not needed.

For the common case, create a partitioned or partial HNSW index on retrieval-eligible chunks. A plain join from `knowledge_chunks` to `knowledge_sources` does not protect ANN recall: many nearest inactive chunks can consume the requested top-K before the source predicates run. The retrieval-eligible flag must be staged and switched as part of publication.

If a strict predicate (tenant, owner, project, legal entity) is known before ANN search, apply it through indexed denormalized scope columns on chunks or a measured candidate-ID set. Do not rely on JSONB extraction for the hot vector-query path.

#### Partitioning and sharding

Use the following staged strategy:

1. **Before scale:** benchmark one normalized, RLS-protected table with HNSW, representative chunk counts, the expected tenant distribution and concurrent retrieval.
2. **At medium multi-tenant scale:** hash-partition `knowledge_chunks` by `tenant_id` when each query's partition set and index behavior benefit from pruning. Partition primary/unique/FK keys must include the partition key.
3. **For one very large tenant:** do not expect tenant hash partitioning to help. Evaluate source-shard partitioning with a parallel coordinator that queries all relevant shards and merges exact distances, or place that tenant on a dedicated PostgreSQL shard/database.
4. **At database-level limits:** shard tenants, not individual random chunks, and keep a tenant-to-shard routing table. Preserve RLS inside every shard and never execute cross-tenant scatter queries for a tenant request.
5. **For old versions:** partition or purge by version-retention date in bounded batches only after audit/retention approval.

Partitioning increases migration, foreign-key and vacuum complexity. Require measured evidence—partition pruning, index size, build/rebuild time, write amplification and query latency—before adopting it.

#### Capacity and maintenance

Plan capacity from:

```text
estimated chunks = documents × average chunks/document
raw vector bytes = estimated chunks × 768 × 4 bytes
total database = raw vector bytes
                 + content and metadata
                 + B-tree/GIN/HNSW indexes
                 + MVCC/WAL/freespace
```

At this scale, indexes and MVCC headroom can exceed the raw vector size substantially. Benchmark with representative text lengths and metadata; do not size from vector bytes alone.

Production requirements:

- Use SSD-backed storage with enough memory for the active HNSW working set; monitor shared-buffer/cache hit ratio and index-page reads.
- Keep WAL, backups and restore storage in the capacity model.
- Schedule `VACUUM (ANALYZE)`, statistics refresh, bloat review and index health checks around ingestion load.
- Create or rebuild large indexes concurrently where possible and test the maintenance plan on a copy of production-size data.
- Use transaction-mode pooling where compatible with per-transaction `app.tenant_id`; never allow pooled sessions to retain another tenant's context.
- Separate read and write pools. Read replicas may serve bounded-staleness search; writes and authoritative version publication use the primary.
- Cap ingestion, embedding and ANN concurrency independently to protect PostgreSQL and the embedding provider.
- Backpressure source extraction when connector batch acknowledgements, WAL generation, replica lag or database saturation exceeds thresholds.

---

## 10. Connector configuration and synchronization metadata

Inspect for existing models and tables first.

PostgreSQL is the source of truth for connector configuration and synchronization state. If the required structures do not already exist, create versioned migrations for the following application-owned tables, preferably under a dedicated `connector_metadata` schema:

### `data_connectors`

Stores connector identity, type, status, tenant ownership and references to secure credentials. Store secret references, never passwords, tokens or private keys.

### `connector_resources`

Stores one independently configurable extraction resource per connector: a table/query, API resource or bucket/prefix/file selection. Use normalized columns for tenant, identity, status and revision, with JSONB for connector-specific configuration. Include:

- Resource name.
- Query dialect and initial/incremental queries, when query-based.
- Parameters, pagination, primary key and watermark, when applicable.
- Bucket/object selection, file formats and object cursor, when file-based.
- Query or extraction revision and hash.
- Result mapping and approval state.
- Enabled state.

### `connector_schedules`

Stores resource-level manual, interval or cron schedules, timezone, batch size, concurrency limit and next-run time. Keep schedule state in the application metadata store rather than generating a hard-coded Dagster schedule per resource.

### `connector_resource_revisions`

Stores immutable extraction-definition snapshots, hashes, mappings and approval history so engineers can compare and audit prior query/file-selection revisions without mutating the current resource row.

### `connector_sync_runs`

Stores synchronization execution history and metrics, including the Dagster run ID where applicable.

### `connector_sync_batches`

Stores durable batch status and downstream acknowledgement details when processing is asynchronous or crosses a service boundary. It supports safe retries and resume without losing track of already accepted batches.

### `connector_sync_checkpoints`

Stores progress per connector resource, including the extraction revision and query hash or object cursor needed to safely resume.

Suggested checkpoint:

```json
{
  "watermark": "2026-12-11T08:00:00Z",
  "primary_key": "project-1001",
  "query_revision": 3,
  "query_hash": "sha256-hash"
}
```

For object storage, checkpoint the listing cursor together with the last durably processed object identity and its version/generation when available. Do not persist a provider continuation token as the only recovery state if it can expire.

All new tables must follow existing tenant architecture:

- `tenant_id VARCHAR(50) NOT NULL`.
- Tenant-scoped indexes and uniqueness.
- Composite foreign keys where appropriate.
- RLS and `FORCE ROW LEVEL SECURITY`.
- Transaction-local `app.tenant_id`.
- Non-superuser application role.

Secrets must remain in the existing secure secret mechanism, not ordinary configuration JSON.

### Dagster scheduling and execution

Use a database-driven Dagster sensor to find enabled resources whose schedules are due. Atomically claim each due resource before dispatch, use a deterministic run key to prevent duplicate launches, and pass resource IDs (not credentials or full secret-bearing configuration) to the run. The worker reloads configuration under the trusted tenant context. If run submission fails, release or expire the claim so the resource can be retried.

Commit each resource checkpoint only after its extracted records/files have been successfully and durably accepted by the Knowledge ingestion path. For large or asynchronous runs, use `connector_sync_batches` to track acknowledgement and resume safely; never mark an incomplete run successful.

---

## 11. Security and multi-tenancy

- Use read-only database accounts.
- Give object-storage identities only the list/read permissions required for configured buckets or prefixes.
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
- Accept only supported `s3://`, `gs://` and validated provider HTTPS URL forms; never turn a connector URL into an unrestricted URL-fetch facility.
- Do not persist signed URLs or credentials embedded in URL query strings.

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
- Objects listed/downloaded and bytes processed for file sources.
- Rows returned.
- Records created, updated, skipped and archived.
- Failed records.
- Embedding usage and failures.
- Checkpoint position.
- Last successful synchronization.
- Queue backlog.
- Query revision.
- Sync duration.

### 13.1 Production database workload contract

Define separate service classes of database workload:

| Workload | Database target | Contract |
|---|---|---|
| Ingestion writes | Primary | Bounded batches, idempotent versions, short publication transaction |
| Admin CRUD | Primary or low-lag read replica | Keyset pagination, narrow projections, bounded page/count behavior |
| RAG/vector retrieval | Primary initially; replica when staleness is acceptable | Tenant-scoped HNSW/ANN search, recall and p95 SLO |
| Analytics/counts | Read replica or asynchronous aggregate tables | Never run unbounded scans on the request path |
| Maintenance | Controlled primary window | Rate-limited vacuum/index maintenance and backpressure |

Define and monitor SLOs before launch:

- Vector retrieval p50/p95/p99 latency and recall at the target chunk count.
- Exact and ANN query plans at 100K, 1M, 10M and production-target chunk volumes.
- Ingestion records/chunks per second and time to publish one large document.
- PostgreSQL CPU, memory, buffer hit ratio, read/write IOPS, active connections, lock waits and transaction age.
- HNSW index size/build time, `ef_search`, candidate count, cache behavior and recall.
- Dead tuples, table/index bloat, WAL bytes, checkpoint pressure, autovacuum lag and replica lag.

Set statement timeouts and pool limits separately for interactive CRUD, RAG and ingestion. A slow admin or analytical query must not consume all connections needed by chat retrieval. Use cancellation and backpressure rather than increasing every query timeout.

Use an outbox or durable ingestion-run record when connector processing crosses service boundaries. The outbox item is acknowledged only after the Knowledge source version is durably published. Repeated delivery must be idempotent at `(tenant, connector resource, source identity, extraction revision, checksum)`.

---

## 14. Admin and API integration

Extend the existing admin architecture.

Required functionality:

1. Create and configure connector.
2. Test connection.
3. Discover databases, schemas, tables and collections.
4. Select resource.
5. Select an object-storage bucket, prefix or exact object URL.
6. Preview the matching file list and sample supported files.
7. Write or edit an extraction query or file-selection rules.
8. Configure initial and incremental extraction.
9. Configure query parameters or object filters.
10. Validate the extraction definition.
11. Preview sample rows or files.
12. Inspect output columns and types where applicable.
13. Configure field mapping.
14. Save an extraction revision.
15. Approve the extraction definition.
16. Run initial synchronization.
17. Run incremental synchronization.
18. Pause/resume synchronization.
19. Review sync history.
20. Inspect failed records.
21. Retry failed records.
22. Inspect resulting Knowledge sources.

### Query Editor UX

The admin interface should provide:

- Connector selector.
- Resource selector.
- Query language/dialect indicator.
- SQL/AQL/query editor or object-storage location and file-selection controls.
- Initial Sync / Incremental Sync tabs.
- Parameter or object-filter configuration.
- Validate Extraction action.
- Preview Results / Preview Files action.
- Result schema panel.
- Sample rows panel.
- Mapping panel.
- Query revision history.
- Approval status.
- Last execution information.

For SQL connectors, use syntax highlighting for the corresponding SQL dialect.

The editor should provide schema autocomplete where feasible.

Schema autocomplete is assistance only. It must not silently rewrite or execute an unapproved query.

Object previews must be bounded and must not download every object in a bucket.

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

### Scale and query-plan tests

Validate with a production-shaped dataset, not only unit fixtures:

- A 1M-document ingestion rehearsal with representative chunks per document, metadata and tenant distribution.
- Keyset pagination correctness and stable ordering under concurrent inserts/updates.
- Source-version publication under retry, crash and duplicate delivery.
- Bounded chunk insertion and cleanup with restart recovery.
- `EXPLAIN (ANALYZE, BUFFERS)` verifies tenant pruning and vector-index use for retrieval.
- ANN recall is compared with exact top-K over a labelled evaluation set.
- Search latency and error rate are measured under concurrent connector writes.
- No endpoint returns embedding vectors or full content during list/count operations.
- Admin counts remain responsive and declare whether values are exact or approximate.
- Index build/rebuild, vacuum, backup and restore procedures meet the defined operational window.
- A failed or lagging replica does not corrupt tenant routing or publication state.

Scale tests must exercise the actual RLS role, composite foreign keys and transaction-local tenant setting; superuser-only query plans do not validate the production isolation or index behavior.

### Object-storage tests

Test:

- S3/MinIO and GCS URL parsing, configured endpoint validation and rejection of unsupported or untrusted URL forms.
- Object-list preview bounds, read-permission failures, pagination and supported file-type filtering.
- Object identity and version/generation changes, duplicate delivery, unchanged content and checkpoint recovery.
- Checkpoints advance only after file extraction and Knowledge processing are durably acknowledged.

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
- Query and file-selection configuration models.
- Extraction-definition revision history.
- Parameter definitions.
- Query and file-selection validation/preview interfaces.
- Extraction-definition approval state.

Deliverable: engineers can define, validate and preview queries or file selections without enabling synchronization.

### Phase 3 — Connector adapters

Implement:

1. PostgreSQL.
2. MySQL.
3. SQL Server.
4. ArangoDB.
5. MongoDB.
6. Webhook API and REST polling where required.
7. AWS S3 and MinIO object storage.
8. Google Cloud Storage.

Deliverable: all supported connectors can execute their approved extraction definitions or read their approved file selections.

### Phase 4 — Initial and incremental synchronization

Implement:

- Query execution.
- Object listing and bounded file downloads.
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

Implement query editor, schema browser, bucket/prefix and file-selection controls, preview, mapping, approval, synchronization controls and history.

Deliverable: engineers can configure and manage connectors without directly editing database records.

### Phase 7 — Testing and documentation

Run unit, integration, security and retrieval tests.

Include production-shaped load, ANN recall, index-maintenance, backup/restore and failover exercises.

Deliverable: tested implementation, migrations, operational guide, sample connector configurations and a signed capacity/query-plan report for the target corpus.

---

## 17. Definition of Done

- [ ] Engineers can define an extraction query, API request or file selection per resource.
- [ ] SQL dialects, AQL and MongoDB query configurations are supported.
- [ ] Webhook event mapping and REST polling are handled appropriately.
- [ ] AWS S3 and MinIO file sources support configured bucket URLs/endpoints and bounded listing.
- [ ] Google Cloud Storage supports configured bucket URLs and bounded listing.
- [ ] File objects retain bucket, object identity and version/generation lineage.
- [ ] Initial and incremental queries are independently configurable.
- [ ] Query parameters are bound safely.
- [ ] Query validation and bounded preview work.
- [ ] Query revisions and approval are audited.
- [ ] Query execution is read-only.
- [ ] Result columns are mapped into canonical records.
- [ ] A 1M-document capacity model is documented from representative chunk counts.
- [ ] Source CRUD uses keyset pagination and narrow list projections.
- [ ] New source versions are staged and published without long delete/reinsert transactions.
- [ ] A stable tenant/source/version key makes connector retry idempotent.
- [ ] The HNSW/ANN strategy is benchmarked for recall, p95 latency and index-build cost.
- [ ] Production plans use tenant filtering and do not scan inactive/unpublished chunks unnecessarily.
- [ ] Exact dashboard counts are removed from latency-sensitive request paths at scale.
- [ ] Partitioning or sharding decisions are supported by measured query-plan and maintenance evidence.
- [ ] Read/write pools, query timeouts, backpressure and replica-lag policy are configured.
- [ ] A production-shaped load/recall run and backup/restore rehearsal pass for the target corpus.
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
4. Ensure engineers can define and test each resource's query, API extraction or file selection.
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
- Sample approved queries or extraction definitions for each supported connector.
- Query validation and preview test results.
- Initial/incremental synchronization strategy.
- Checkpoint and retry behavior.
- Knowledge persistence and embedding results.
- 1M-document capacity model and measured `knowledge_sources`/`knowledge_chunks` query plans.
- Tenant isolation and read-only test results.
- Actual test pass/fail counts.
- Known limitations.

**Final expected outcome:** an engineer-controlled, multi-tenant data integration platform ready for a production-scale corpus of at least 1M documents. Engineers explicitly define how external business data is queried, requested or selected as files; LEO BOT validates and executes those definitions, synchronizes records safely, and converts the results into versioned, traceable and searchable Knowledge records without relying on unsafe full-table CRUD or unvalidated vector-search plans.