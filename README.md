# 🤖 LeoBot — Public AI Assistant + Enterprise Knowledge Hub

**LeoBot** is a FastAPI-based AI platform with two distinct chatbot
experiences:

1. **Public visitor chatbot** — for customers and website visitors. It supports
   QR touchpoints, browser geolocation, nearby-place discovery, document chat,
   Messenger, and Zalo.

![Public visitor chatbot](screenshot/leobot.png)

---

2. **Enterprise chatbot** — for authenticated organization users. It is
   grounded in the tenant's approved Knowledge Hub documents, structured
   business records, and executive permissions.

![Enterprise chatbot](screenshot/leo-enterprise-chat.png)

Both experiences use configurable hosted AI providers and RAG, while keeping
public visitor data separate from tenant-isolated organization knowledge.

---

## 🌐 Live Public Chatbot Demo

Try the chatbot in action:
👉 [https://leobot.leocdp.com](https://leobot.leocdp.com)

This link demonstrates the public visitor experience. The enterprise Knowledge
Hub chatbot runs inside the authenticated organization dashboard.

Quick navigation:

* [Choose a chatbot experience](#-two-chatbot-experiences)
* [Understand the architecture](#-architecture-overview)
* [Install and run LeoBot](#-setup-and-installation)
* [Explore the API](#-api-endpoints)
* [Run tests](#-testing)
* [User guide — English](docs/user-guide/USER-GUIDE-english.md)
* [Hướng dẫn người dùng — Tiếng Việt](docs/user-guide/USER-GUIDE-vietnamese.md)

---

## 💬 Two Chatbot Experiences

| | Public Visitor Chatbot | Enterprise Knowledge Hub Chatbot |
| --- | --- | --- |
| **Audience** | Anonymous or signed-in visitors, customers, and QR users | Employees, executives, and administrators in an organization |
| **Entry points** | Website widget, QR touchpoint, Facebook Messenger, Zalo OA | Authenticated `/admin` enterprise chat workspace and tenant APIs |
| **Context** | Browser location, QR/web touchpoint, visitor profile, selected place, conversation history | Tenant identity, executive role, selected approved sources, structured business records |
| **Knowledge boundary** | Visitor-scoped pages and public place/document knowledge | Approved internal documents and tenant-owned operational/executive data |
| **Typical questions** | “What is nearby?”, “Which places match?”, “Answer from this page” | “Which projects are still available?”, “Summarize KPI risk”, “Compare investment scenarios” |
| **Answer grounding** | Retrieved visitor/public evidence plus place and context data | Evidence references from approved knowledge chunks and current tenant records |
| **Authentication** | Optional Google profile; visitor ID and rate limiting | Keycloak in deployment or the repository's development admin identity |

### Public visitor chatbot

Visitors can start in the normal website experience, scan a QR touchpoint, or
allow browser geolocation. QR context tells LeoBot which page, place, or
campaign the visitor came from. Geolocation enables radius-aware PostGIS
nearby-place search with separate exact-name matches and vector similarity
recommendations. A document-chat mode can answer from visitor-scoped ingested
web pages.

The public workflow includes durable visitor chat sessions, selected-place
follow-ups, response caching, Redis rate limiting, optional Google sign-in,
and asynchronous Dagster enrichment when nearby data is incomplete.

### Enterprise Knowledge Hub chatbot

The enterprise experience runs inside the authenticated admin workspace and is
backed by `EnterpriseChatService`. An organization can upload and govern
internal knowledge sources, process them into searchable chunks, select which
approved documents a question may use, and query tenant-scoped records such as
projects, units, investment opportunities, customer profiles, legal entities,
and KPIs.

Enterprise answers are role-aware and evidence-oriented. The API enforces
tenant, role, and view permissions; source and record evidence is returned with
the answer. Users can choose curated executive questions and maintain pinned
or expanded question preferences.

---

## 🚀 Platform Features

* **Two isolated chatbot products:** public visitor/location workflows and
  authenticated enterprise knowledge workflows.
* **Multi-channel public delivery:** Website chat, Facebook Messenger, and
  Zalo OA.
* **Provider-configurable AI:** Google Gemini, OpenAI, or OpenRouter for chat,
  reasoning, and embeddings.
* **RAG on two knowledge scopes:** visitor/document knowledge and tenant-owned
  approved Knowledge Hub sources.
* **QR and geolocation context:** QR web touchpoints, browser coordinates,
  nearby-place selection, and durable visitor sessions.
* **Enterprise governance:** Keycloak/development authentication, tenant and
  role permissions, approved knowledge sources, upload/ingestion status, and
  evidence references.
* **PostgreSQL/PostGIS:** Structured tenant data, chat history, embeddings,
  touchpoints, and nearby-place search.
* **Redis resilience:** Visitor state, rate limiting, cached chat responses,
  enterprise chat caching, and readiness events.
* **Background processing:** Dagster jobs for place discovery/enrichment and
  knowledge ingestion.
* **Reusable email utility:** Handlebars templates, Pydantic contexts, SMTP,
  plain-text fallback, and attachments.

---

## 🧠 Architecture Overview

The FastAPI routers expose the public chat, webhook, knowledge-ingestion,
survey, and authenticated tenant APIs.
[`leoai/chat/agent.py`](leoai/chat/agent.py) coordinates document chat,
nearby-place search, place selection, and standard conversation workflows;
[`leoai/ai/client.py`](leoai/ai/client.py) selects the configured AI and embedding
providers. PostgreSQL/PostGIS stores touchpoints, places, and visitor knowledge,
while Redis stores visitor state and enforces message rate limits.

The organization workflow is separate. Admin authentication creates a
`TenantIdentity`; tenant routers enforce role and view permissions before
`TenantKnowledgeService` or `EnterpriseChatService` accesses organization
records and approved knowledge. `EnterpriseChatService` combines structured
analytics, vector retrieval, specialist-agent routing, selected sources, and
evidence references without crossing tenant boundaries.

Public chat exchanges are keyed by tenant, visitor, and `chat_session_id`.
PostgreSQL stores public chat-session metadata in `chat_sessions`, messages in
`chat_messages`, and rolling context in `conversational_context`. This prevents
two browser chats, or two users, from sharing selected-place or conversation
history state. The public response-cache fingerprint also includes
`chat_session_id`, so identical messages in different chats do not reuse one
another's cached responses. Enterprise chat uses tenant-scoped response and
question-preference caching; it does not use the public `chat_sessions` table.

Nearby searches first query local place data. When the requested list is
incomplete, the agent can submit the existing Dagster geo-places pipeline to
discover and enrich more places without blocking the chat response. Exact
full-text name matches are returned in `places`; vector recommendations are
returned in `similar_places` and shown as a separate labelled UI message.
After PostgreSQL commits discovered places, the pipeline publishes a
run-scoped Redis `PLACES_READY` event. The browser refreshes the latest
question through the existing SSE endpoint before slower enrichment finishes.
The web UI is split between [`leocdp.chatbot.js`](resources/js/leocdp.chatbot.js)
for chat transport and [`leocdp.agents.js`](resources/js/leocdp.agents.js) for
localized page behavior and location-aware recommendations.

## 🗂️ `leoai` Package Map

`leoai` is organized by responsibility. New application code should import from
these canonical packages rather than adding modules to the package root.

| Package | Responsibility | Main entry points |
| --- | --- | --- |
| [`leoai/ai/`](leoai/ai) | AI provider adapters, intent classification, embeddings, and structured-output schemas | `AIClient`, `IntentDetector`, `create_provider_adapter` |
| [`leoai/chat/`](leoai/chat) | RAG orchestration, prompt assembly, conversation context, chat models, and persistence | `RAGAgent`, `ContextManager`, `ChatDBManager` |
| [`leoai/knowledge/`](leoai/knowledge) | Knowledge models, ingestion, document extraction, public-page fetching, and retrieval | `KnowledgeCreator`, `KnowledgeRetriever` |
| [`leoai/places/`](leoai/places) | Nearby-place helpers, events, personalization, and external scrapers | `classify_nearby_place_intent`, `_build_recommended_actions` |
| [`leoai/enterprise/`](leoai/enterprise) | Tenant models, repositories, access control, analytics, executive chat, and curated data | `TenantKnowledgeService`, `EnterpriseChatService` |
| [`leoai/surveys/`](leoai/surveys) | Survey contracts, Markdown parsing, repository, and application service | `SurveyService`, `SurveyRepository` |
| [`leoai/infrastructure/`](leoai/infrastructure) | Shared PostgreSQL and Redis/cache adapters | `get_async_pg_conn`, `ChatResponseCache` |
| [`leoai/email/`](leoai/email) | Handlebars email rendering and asynchronous SMTP delivery | `EmailSender` |
| [`leoai/domain/`](leoai/domain) | Weather and reporting domain helpers | `build_weather_prompt`, `generate_pie_chart` |

The intended dependency direction is routers and pipelines → application
services/orchestrators → models and repositories → infrastructure adapters.
Package `__init__.py` files stay lightweight; callers import concrete modules so
monkeypatch targets and initialization behavior remain explicit.

---

## 🧩 Key Components

### Public chat — `RAGAgent`

Routes document chat, nearby-place lookup and enrichment, place selection, and
standard conversation generation.

### Enterprise chat — `EnterpriseChatService`

Validates the authenticated tenant and executive role, routes to specialist
domain agents, resolves relevant records, retrieves approved document evidence,
and returns citations with the answer. It supports constrained `source_ids`,
role-prioritized questions, and Redis-backed tenant caches.

### Knowledge Hub — `TenantKnowledgeService`

Owns organization knowledge-source upload, approval, ingestion, record
management, governance, executive workspaces, and dashboard aggregation.

### Webhooks

* `/fb-webhook` — Facebook Messenger
* `/zalo-webhook` — Zalo Official Account

### Redis Rate Limiting

Uses a sorted-set time window to prevent excessive messaging per user.

### Request Response Cache

`/_leoai/ask` and `/ask` use a visitor-scoped Redis cache with a 300-second
TTL. Validation and rate limiting still run on every request. A matching
request returns the complete JSON response without repeating intent detection,
database search, AI generation, history writes, or Dagster submission.

The cache fingerprint includes the request payload, normalized visitor,
`chat_session_id`, profile, and active touchpoint. A changed question, location,
context, session, count, language, format, profile, or touchpoint misses the
cache. Only successful responses are cached. Place discovery, knowledge
ingestion, geolocation updates, and visitor-context changes invalidate affected
cached responses.

---

## 🛠️ Setup and Installation

### 1. Clone the Repository

```bash
git clone https://github.com/trieu/leo-bot
cd leo-bot
```

### 2. Start PostgreSQL + pgvector (via Docker)

Make sure **Docker CLI** is installed:

```bash
docker --version
```

Then start the database:

```bash
./dockers/pgsql/start_pgsql_pgvector.sh
```

This script:

* Launches a PostgreSQL 18 container (`pgsql18_vector`)
* Mounts a persistent volume (`pgdata_vector18`)
* Enables **pgvector** and **postgis** extensions
* Creates the `leo360` database and schema
* Handles collation version fixes automatically

The schema uses PostgreSQL 18's native `uuidv7()` default for generated
knowledge source, chunk, `geo_places`, and `weather_data` IDs. `geo_places.id`
and `weather_data.id` are UUIDs in a fresh database (not the previous
`BIGSERIAL` type), so the development database must be recreated to use the
new definitions. Python-generated model, touchpoint, and chat-session IDs are also UUIDv7.
Fresh database installs use a dedicated `chat_sessions` table with composite
tenant/visitor/session keys. Messages and context cannot cross session boundaries.

To **reset the database**, run:

```bash
./dockers/pgsql/start_pgsql_pgvector.sh --reset-db
```

The PostgreSQL 16 to 18 upgrade is a fresh initialization: `--reset-db` removes
the old `pgsql16_vector` container and `pgdata_vector` volume before creating
the PostgreSQL 18 database. This permanently deletes the old database data.

You can connect manually:

```bash
psql -h localhost -p 5433 -U postgres -d leo360
```

### 3. Configure Environment

Copy the repository's environment template, then edit `.env`:

```bash
cp .env.example.txt .env
```

The [`.env.example.txt`](.env.example.txt) file is the canonical full
configuration. The grouped settings below cover the most important runtime
options; keep the template open for Dagster, database, channel, and other
integration-specific settings.

#### General application settings

```bash
LEOBOT_DEV_MODE=true
CDP_TRACKING=false
HOSTNAME=leobot.example.com
LOG_LEVEL=INFO
LEO_DATA_ENRICHMENT_KEY=
```

`LEO_DATA_ENRICHMENT_KEY` protects the authenticated knowledge-ingestion
endpoint. Generate a long random value and keep it out of source control.

`LEOBOT_DEV_MODE=true` is the development profile and is the only development
profile switch. Set it to `false` for staging or production. At application
startup, non-development mode requires exact comma-separated
`CORS_ALLOWED_ORIGINS`, configured Keycloak SSO, a non-superuser
`LEOBOT_DB_APP_ROLE`, and a `PGSQL_DB_URL` that uses that role and password.
The PostgreSQL Docker bootstrap password is read from `PGSQL_DB_URL`; do not
store a second `POSTGRES_PASSWORD`.

Configure secrets through the deployment secret manager or protected process
environment. Rotation requires updating the secret reference, rotating the
PostgreSQL role password or Keycloak client secret, and restarting the
application processes. Never commit `.env` or put resolved secrets in
logs, command arguments, SQL seed files, or this repository.

```bash
CORS_ALLOWED_ORIGINS=https://admin.example.com
PGSQL_DB_URL=postgresql://<app-role>:<app-password>@<host>:<port>/<database>
LEOBOT_DB_APP_ROLE=<app-role>
LEOBOT_DB_APP_PASSWORD=<app-password>
LEOBOT_BASIC_AUTH_USERNAME=<email-admin>
LEOBOT_BASIC_AUTH_PASSWORD=<long-random-secret>
```

#### Google Login (Web One Tap)

```bash
GOOGLE_CLIENT_ID=
GOOGLE_REDIRECT_URI=https://leobot.example.com/_leoai/auth/google/callback
```

Google Login is optional. To enable the Google Identity Services One Tap
prompt, create an OAuth 2.0 **Web application** client ID in the
[Google Cloud Console](https://console.cloud.google.com/apis/credentials),
add every served hostname to **Authorized JavaScript origins**, and set
`GOOGLE_CLIENT_ID` in `.env`. Add
the exact `GOOGLE_REDIRECT_URI` value to **Authorized redirect URIs** for the
popup flow. The value must use the public HTTPS origin and match exactly,
including path and trailing slash behavior. LeoBot uses this value verbatim
instead of inferring the callback from the incoming request.

The Bootstrap-styled button opens Google's hosted account chooser in a popup.
After Google redirects back, LeoBot verifies the ID token and nonce, stores the
profile, redirects the parent page to `/`, and closes the popup. FedCM-capable
Chrome also remains enabled for the non-blocking One Tap flow.

The prompt is disabled when `GOOGLE_CLIENT_ID` is empty. The browser sends the
Google credential to the backend, which verifies it against this client ID
before storing the visitor profile and recording the login event. The client
ID is public browser configuration; never put a client secret in the frontend
or commit secrets to the repository.

#### AI providers

```bash
AI_PROVIDER=google
AI_CHAT_MODEL=gemini-3.5-flash-lite
AI_CHAT_TEMPERATURE=0.7
AI_REASONING_MODEL=gemini-3.8-flash
GEMINI_TEXT_MODEL_ID=gemini-3.5-flash-lite
GEMINI_API_KEY=
OPENAI_API_KEY=
OPENROUTER_API_KEY=
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1

```

##### AI provider details

| `AI_PROVIDER` | Default chat model | Default reasoning model | API key |
| --- | --- | --- | --- |
| `google` | `gemini-3.5-flash-lite` | `gemini-3.8-flash` | `GEMINI_API_KEY` |
| `openai` | `gpt-4.1-mini` | `gpt-5.6-luna` | `OPENAI_API_KEY` |
| `openrouter` | `openai/gpt-4.1-mini` | `openai/gpt-5.6-luna` | `OPENROUTER_API_KEY` |

The model defaults above apply when `AI_CHAT_MODEL` and `AI_REASONING_MODEL`
are empty. The checked-in template explicitly sets Google model IDs, so changing
only `AI_PROVIDER` and its API key is not enough: update both model IDs to
models supported by the selected provider, or clear them to use that provider's
defaults. `GEMINI_TEXT_MODEL_ID` is a Google-only fallback and can override both
Google model defaults if the general `AI_*_MODEL` values are empty.

#### Embedding providers

```bash
EMBEDDING_PROVIDER=google
EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_API_KEY=
EMBEDDING_DIMENSIONS=768
TOUCHPOINT_EMBEDDING_PROVIDER=google
TOUCHPOINT_EMBEDDING_MODEL=gemini-embedding-001
TOUCHPOINT_EMBEDDING_DIMENSIONS=768
```

Embeddings are configured separately from chat. The template explicitly sets
both `EMBEDDING_PROVIDER` and `TOUCHPOINT_EMBEDDING_PROVIDER` to `google`. When
moving all AI traffic to OpenAI or OpenRouter, change both settings and their
model IDs too; otherwise the embedding paths still need `GEMINI_API_KEY`.
`EMBEDDING_API_KEY`, when set, overrides the selected provider key for
embeddings. Keep both embedding dimensions at `768` to match the current
PostgreSQL vector columns.

| Embedding provider | Default model |
| --- | --- |
| `google` | `gemini-embedding-001` |
| `openai` | `text-embedding-3-small` |
| `openrouter` | `openai/text-embedding-3-small` |

For example, to switch the template to OpenAI, set `AI_PROVIDER=openai`,
`AI_CHAT_MODEL=gpt-4.1-mini`, `AI_REASONING_MODEL=gpt-5.6-luna`,
`EMBEDDING_PROVIDER=openai`, `EMBEDDING_MODEL=text-embedding-3-small`,
`TOUCHPOINT_EMBEDDING_PROVIDER=openai`, and
`TOUCHPOINT_EMBEDDING_MODEL=text-embedding-3-small`; provide `OPENAI_API_KEY`.

Get `GEMINI_API_KEY` at [Google AI Studio](https://aistudio.google.com/app/library).
`GOOGLE_APPLICATION_CREDENTIALS` is only for Google Cloud services such as
translation; it is not the Gemini API key. Google Cloud translation requires
service-account credentials from the
[Google Cloud Console](https://console.cloud.google.com/apis/api/translate.googleapis.com/credentials).

#### Email / SMTP

```bash
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
USE_TLS=true
```

Keep SMTP credentials in the deployment environment, not in source control.
Use the SMTP settings required by the selected mail provider.

#### Keycloak SSO

Keycloak is disabled by default. Enable it only after configuring the
Keycloak realm, client, callback URL, and client secret:

```bash
KEYCLOAK_ENABLED=false
KEYCLOAK_URL=https://leoid.example.com
KEYCLOAK_REALM=master
KEYCLOAK_CLIENT_ID=leobot
KEYCLOAK_CLIENT_SECRET=
KEYCLOAK_CALLBACK_URL=https://leobot.example.com/_leoai/sso/callback
KEYCLOAK_REQUIRED_ACR=mfa
KEYCLOAK_VERIFY_SSL=true
```

When `KEYCLOAK_ENABLED=true`, `KEYCLOAK_CLIENT_SECRET` is required. Use
`KEYCLOAK_VERIFY_SSL=false` only for a local development Keycloak instance
where certificate verification is intentionally unavailable. Production
sessions use PKCE/state/nonce, validated issuer/audience/signature/expiry/MFA
claims, HttpOnly cookies, CSRF tokens, absolute expiry and token revocation.

#### Database, Redis, and channel integrations

The primary database and visitor-session settings are:

```bash
PGSQL_DB_URL=postgresql://<user>:<password>@<host>:<port>/<database>
REDIS_USER_SESSION_HOST=127.0.0.1
REDIS_USER_SESSION_PORT=6379
REDIS_USER_SESSION_DB=0
RATE_LIMIT_MAX_MESSAGES=30
RATE_LIMIT_WINDOW_SECONDS=60
SURVEY_RATE_LIMIT_MAX_REQUESTS=50
SURVEY_RATE_LIMIT_WINDOW_SECONDS=60
CHAT_HISTORY_RETENTION_DAYS=30
CHAT_HISTORY_CLEANUP_INTERVAL_HOURS=24
CHAT_HISTORY_RETENTION_TENANT_ID=default
```

Chat messages, embeddings, conversation context, and expired sessions are
purged after 30 days by default. Reads apply the same cutoff, and linked sales
leads retain their CRM record after the chat reference is removed.

Facebook Messenger and Zalo OA webhooks use:

```bash
FB_VERIFY_TOKEN=
FB_PAGE_ACCESS_TOKEN=
ZALO_OA_ACCESS_TOKEN=
```

Dagster, Brave Search, Google Cloud translation, and other optional
integrations are documented in the corresponding sections of
[`.env.example.txt`](.env.example.txt).

---

### 4. Python Environment (Ubuntu Example)

```bash
sudo apt install python-is-python3 python3.12-venv
python3.12 -m venv env
source env/bin/activate
pip install --upgrade pip
pip install -r requirements-dev.txt
```

This project uses Python **3.12** for both development and production. The
startup scripts reject environments running another Python minor version.

After installation, refresh your shell.

---

### Redis prerequisite

Redis is required for visitor state, rate limits, response caching, and
geo-place readiness events. Start a local Redis server or provide a reachable
Redis instance:

```bash
redis-server
```

Configure the host, port, and database with `REDIS_USER_SESSION_HOST`,
`REDIS_USER_SESSION_PORT`, and `REDIS_USER_SESSION_DB`. Redis is not started
automatically by the PostgreSQL or application startup scripts.

---

### 5. Run LeoBot

Production mode:

```bash
./start_app.sh
# Optional fixed worker count. By default, UVICORN_WORKERS=auto is CPU-aware
# and capped by UVICORN_MAX_WORKERS (8).
./start_app.sh --workers 4
```

This starts PostgreSQL, the Dagster **cluster** (webserver and daemon), and the
FastAPI chatbot. It waits for Dagster and the chatbot health endpoint before
reporting success. Dagster webserver and daemon logs are written under `logs/`;
Dagster state and managed PID files are kept in the ignored `data_dagster/`
directory (`data_dagster/pids/` for PID files).

After startup:

* Public visitor chatbot: `http://127.0.0.1:8888/`
* Public page/document chat: `http://127.0.0.1:8888/chat-with-docs`
* Enterprise Knowledge Hub workspace: `http://127.0.0.1:8888/admin`

The public chatbot works with browser location or a scanned QR touchpoint.
The enterprise workspace requires a development dashboard login or configured
Keycloak SSO and an executive role permitted to access the requested view.

Both `start_app.sh` and `dev_start.sh` call the shared PostgreSQL initializer.
On every startup it applies [`leo360_schema.sql`](sql_scripts/leo360_schema.sql)
first, then [`geo_places_search_indexes.sql`](sql_scripts/geo_places_search_indexes.sql),
before launching the application. Each file runs in a separate `psql` session
with `ON_ERROR_STOP=1`; concurrent index creation is not wrapped in a transaction.
Missing SQL files or SQL errors stop startup. Development mode updates the
repository before applying SQL so the database uses the current code's schema.
The name-only full-text and knowledge-source lookup indexes are applied by
[`geo_places_search_indexes.sql`](sql_scripts/geo_places_search_indexes.sql).

Stop or restart both the chatbot and Dagster cluster with:

```bash
./stop_app.sh
./restart_app.sh
```

Stopping the application leaves PostgreSQL running. `restart_app.sh` prevents
overlapping restarts with a file lock and runs the lifecycle command as the
`leocdp` service account; set
`LEOBOT_SERVICE_USER` to override it when needed. The scripts use the repository
directory they are installed in and can be invoked from any working directory.

To initialize or refresh the Ho Chi Minh City sample-place catalog:

```bash
./start_app.sh --seed-data
```

For development-only resets, the seeding helper also supports:

```bash
./start-seeding-data.sh --clear-all yes
./start-seeding-data.sh --drop-db-and-start-new yes
./start-seeding-data.sh --demo-real-estate
./start-seeding-data.sh --drop-db-and-start-new yes --demo-real-estate
```

The real-estate seed creates twelve local dashboard login accounts:

| Role | Username | Password |
| --- | --- | --- |
| Super Admin | `superadmin` | `Leo@2026` |
| CEO / Executive | `ceo` | `Leo@2026` |
| Business Director | `director` | `Leo@2026` |
| Sales | `sales` | `Leo@2026` |
| PR, Branding & Marketing | `marketing` | `Leo@2026` |
| HR | `hr` | `Leo@2026` |
| IT & Security | `security` | `Leo@2026` |
| Finance | `finance` | `Leo@2026` |
| Accounting | `accounting` | `Leo@2026` |
| Legal & Compliance | `legal` | `Leo@2026` |
| Office Administration | `office` | `Leo@2026` |
| Business Partner | `partner` | `Leo@2026` |

In development mode, open `/admin` and sign in with one of these accounts.
Super Admin is the root dashboard role and can view and manage every supported
dashboard entity/action. CEO / Executive, HR, and IT & Security can open **User
management** only within their role-assignment policy.

`--clear-all yes` truncates every non-system table and restarts owned sequences
before seeding. `--drop-db-and-start-new yes` drops and recreates `leo360`,
applies `sql_scripts/leo360_schema.sql`, then seeds. `--demo-real-estate`
additionally applies `data_seeding/real_estate_seed_all_tables.sql` and
replaces its deterministic placeholder vectors with provider embeddings before
validating the Demo 1–3 records for tenant `enterprise_demo`. To backfill only
the pending or legacy synthetic chunks without replaying the SQL seed, run
`env/bin/python -m data_seeding.embed_real_estate_seed --tenant enterprise_demo`.
The synthetic
portfolio includes at least 11 records in each core seeded table, with
linked projects, investment cases, executive briefs and sales handoffs.
It also creates 1,000 project-linked customer profiles distributed across the
seeded real-estate projects, with validated project metadata, buyer budgets,
bedroom preferences and acquisition channels. Its
snapshot and consent dates are fixed for the demo, not current market data.
Regenerate the checked-in SQL after editing the generator with
`env/bin/python data_seeding/gen_real_estate.py`. Use
`env/bin/python data_seeding/gen_real_estate.py --ai-knowledge` to enrich the
curated knowledge documents with `AIClient.generate_content`; the generator
constrains the model to supplied synthetic facts and falls back to curated
content if the response fails validation. Existing rows are not refreshed by
reapplying the seed; use a fresh development database to see changes to
previously seeded records. The destructive
options are mutually exclusive; both require the literal `yes` confirmation and
destroy existing data.

To replace the old PostgreSQL 16 data with a fresh PostgreSQL 18 database:

```bash
./start_app.sh --reset-db
```

The reset option is destructive and must be passed explicitly.

Development mode:

```bash
./dev_start.sh
```

`dev_start.sh` starts PostgreSQL, the Dagster cluster, and the chatbot. It also
supports optional Keycloak and seed-data flags. Use `./start_dagster.sh` by
itself only when working on Dagster jobs without starting the FastAPI
development server; add `--cluster` for separate webserver and daemon
processes. Both Dagster modes use the same persistent `DAGSTER_HOME`, which
defaults to `data_dagster/`; stopping the stack does not delete its run history.

Development mode with sample place data:

```bash
./dev_start.sh --seed-data
```

### Database health, backup, and restore

Use [`database_ops.sh`](database_ops.sh) for full-database administration.
It reads `PGSQL_DB_URL` from `.env` (or `LEO_ENV_FILE`) and prefers the local
PostgreSQL 18 container so dump-tool and server major versions remain aligned.

```bash
# Verify PostgreSQL 18+, required extensions/schema, and current data size.
./database_ops.sh --check

# Create a compressed custom-format dump and SHA-256 checksum.
./database_ops.sh --backup

# Restore to the explicitly named database. Stop app and Dagster connections first.
./database_ops.sh --restore backups/postgresql/leobot-leo360-20261210T120000Z.dump \
  --confirm leo360
```

Backup retention defaults to 14 dump/checksum pairs and can be changed with
`LEOBOT_BACKUP_RETENTION` or `--keep`. `LEOBOT_BACKUP_DIR` and `--output-dir`
change the destination. Backups are ignored by Git and created with owner-only
permissions. Restore validates the checksum and archive, creates an additional
safety backup, refuses active database connections, and applies the dump in a
single transaction. A failed restore therefore rolls back as one unit. These
database dumps contain database-level objects and data, not cluster-wide roles
or tablespaces; manage cluster globals separately for full-server recovery.

### Export and import geo-place data

Use [`geo_places.sh`](geo_places.sh) to transfer the `public.geo_places` table
between environments. The script reads `PGSQL_DB_URL` from `.env`; set
`LEO_ENV_FILE` when using a different environment file. Make sure the target
database has already been initialized with the canonical schema.

```bash
# Export the current database to data/geo_places/geo_places.sql
./geo_places.sh --export data/geo_places

# Import SQL/dump files from data/geo_places/
./geo_places.sh --import data/geo_places
```

Export creates the destination folder and writes a data-only
`data/geo_places/geo_places.sql` dump. Import applies every `.sql` file in
lexical order, then restores PostgreSQL `.dump`, `.backup`, `.tar`, or `.dir`
files found directly in the folder. SQL and restore errors stop the command.
The script does not print database credentials.

The import folder may contain a dump created by this script:

```bash
./geo_places.sh --export /tmp/leo-geo-places
# Copy /tmp/leo-geo-places to the target environment, then:
./geo_places.sh --import /tmp/leo-geo-places
```

LeoBot will run at `0.0.0.0:8888`.
Open your browser and visit your configured `HOSTNAME` to test.

---

## 🌐 API Endpoints

The application also exposes FastAPI's generated `/docs`, `/redoc`, and
`/openapi.json` documentation.

| Endpoint | Method | Description | Authentication |
| --- | --- | --- | --- |
| `/_leoai/ask`, `/ask` | POST | Generate a chat response, run intent handling, and optionally perform nearby-place search | Visitor state/rate limit; optional Google profile |
| `/_leoai/ping`, `/ping` | GET | Basic health check; returns `PONG` | None |
| `/_leoai/is-ready` | GET/POST | Report whether hosted AI credentials are ready | None |
| `/_leoai/visitor-info`, `/visitor-info` | GET | Read or update Redis visitor, profile, and touchpoint state | None |
| `/_leoai/touchpoint/geolocation`, `/touchpoint/geolocation` | POST | Create/update a geolocation touchpoint and return nearby places | None |
| `/_leoai/touchpoint/web-qr`, `/touchpoint/web-qr` | POST | Fetch a URL and save visitor-owned web QR context | None |
| `/_leoai/update-knowledge`, `/update-knowledge` | POST | Atomically replace visitor knowledge from a public web page | `Authorization: Bearer <LEO_DATA_ENRICHMENT_KEY>` |
| `/_leoai/geo-places/enrichment/{run_id}/events` | GET | SSE discovery-ready and Dagster status stream | None |
| `/_leoai/auth/google`, `/auth/google`, `/_leoai/auth/google/one-tap`, `/auth/google/one-tap` | POST | Verify Google credentials and save the visitor profile | Google ID token |
| `/_leoai/auth/google/signout`, `/auth/google/signout` | POST | Remove the visitor's local Google profile | None |
| `/_leoai/auth/google/popup` | GET | Store short-lived Redis state and redirect to Google | Google OAuth configuration |
| `/_leoai/auth/google/callback` | GET/POST | Render the popup bridge or consume/verify sign-in state | Redis state and Google nonce |
| `/_leoai/fb-webhook` | GET | Verify a Facebook Messenger webhook subscription | `hub.verify_token` |
| `/_leoai/fb-webhook` | POST | Receive Messenger events and send RAG replies | Facebook event payload |
| `/_leoai/zalo-webhook` | POST | Receive Zalo OA events and send RAG replies | Zalo OA event payload |
| `/_leoai/email-agent` | POST | Render and send an email through SMTP | HTTP Basic user |
| `/_leoai/is-admin-ready` | GET | Report Keycloak initialization readiness | None |
| `/api/v1/tenant-knowledge/overview` | GET | Read the tenant executive/Knowledge Hub overview | Authenticated organization role |
| `/api/v1/tenant-knowledge/knowledge-sources/upload` | POST | Upload a tenant knowledge source for background ingestion | Permissioned organization role |
| `/api/v1/tenant-knowledge/knowledge-sources/{source_id}/ingestion-status` | GET | Read knowledge ingestion state and work-run details | Permissioned organization role |
| `/api/v1/tenant-knowledge/enterprise-chat` | POST | Ask a role-aware question over approved internal knowledge and tenant records | Authenticated organization role with `enterprise-chat` access |
| `/api/v1/tenant-knowledge/enterprise-chat/questions` | GET | List role-prioritized executive question prompts | Authenticated organization role |
| `/api/v1/tenant-knowledge/enterprise-chat/questions/preferences` | PUT | Save pinned or expanded enterprise question preferences | Authenticated organization role |
| `/_leoai/sso/error` | GET | Return or render a structured SSO error | None |
| `/_leoai/sso/login` | GET | Start Keycloak login | None |
| `/_leoai/sso/callback` | GET | Exchange the Keycloak code and create a Redis session | Keycloak callback parameters |
| `/_leoai/sso/me` | GET | Return the Keycloak-backed session | `sid` or bearer session |
| `/_leoai/sso/logout` | GET | Clear the local session and redirect to Keycloak logout | Optional session |
| `/admin` | GET | Render the admin dashboard or configuration error | Development admin session or Keycloak session |
| `/`, `/_leoai` | GET | Render the main chatbot demo | None |
| `/chat-with-docs`, `/_leoai/chat-with-docs` | GET | Render the document-chat demo | None |
| `/_leoai/demo-chatbot-ishop` | GET | Render the iShop chatbot demo | None |
| `/resources/*` | GET | Serve mounted frontend resources | None |
| `/favicon.ico`, `/apple-touch-icon.png`, `/favicon-32x32.png`, `/favicon-16x16.png`, `/site.webmanifest` | GET | Serve PWA and browser assets | None |

Keycloak SSO routes are registered only when `KEYCLOAK_ENABLED=true`. With
Keycloak disabled, `/admin` remains usable in development when
`LEOBOT_DEV_MODE=true` by signing in at `/admin/login`; outside development it
returns a configuration error. `/_leoai/sso/login` is unavailable without
Keycloak.

Tenant Knowledge APIs use the same admin identity but add organization,
executive-role, and view/action authorization. The knowledge upload and chat
endpoints are not interchangeable with the public visitor ingestion endpoint:
`/_leoai/update-knowledge` is visitor-scoped, while
`/api/v1/tenant-knowledge/*` is authenticated and tenant-scoped.

### Chat request and response

Send `POST /ask` or `POST /_leoai/ask` with a JSON body. `visitor_id` is used
for rate limiting and Redis state and must contain 1 to 255 characters.

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `visitor_id` | string | `""` | Visitor/session identifier |
| `question` | string | `""` | User message |
| `answer_in_language` | string or null | `"en"` | Target language, such as `en` or `vi` |
| `answer_in_format` | string | `"html"` | Answer format: `html` or `text` |
| `context` | string | `"chatbot"` | Conversation context |
| `persona_id` | string | `"web_user"` | Persona/channel behavior selector |
| `touchpoint_id` | string or null | `null` | Existing visitor touchpoint; normally resolved from Redis |
| `latitude` | number or null | `null` | -90 through 90; must accompany `longitude` |
| `longitude` | number or null | `null` | -180 through 180; must accompany `latitude` |
| `touchpoint_name` | string | `"Web visitor"` | Name for a newly created geolocation touchpoint |
| `touchpoint_description` | string | `""` | Optional touchpoint description |
| `touchpoint_type` | string | `"web"` | Touchpoint type, maximum 50 characters |
| `touchpoint_full_url` | string | `""` | Optional touchpoint URL metadata |
| `touchpoint_keywords` | string array | `[]` | Optional touchpoint keywords |
| `temperature_score` | number | `0.68` | Generation temperature |
| `result_limit` | positive integer or null | `null` | Strict nearby-place count override |

```json
{
  "visitor_id": "visitor-123",
  "question": "Find 3 coffee shops near me within 1 km",
  "answer_in_language": "en",
  "answer_in_format": "html",
  "context": "chatbot",
  "persona_id": "web_user",
  "latitude": 10.775,
  "longitude": 106.705,
  "result_limit": 3
}
```

A successful response includes `question`, `answer`, `visitor_id`,
`touchpoint_id`, and `error_code`. Nearby and enrichment requests can additionally
include `places`, `similar_places`, `similar_places_notice`,
`similar_places_answer`, `enrichment_run_id`, and `enrichment_status_url`.

```json
{
  "question": "Find 3 coffee shops near me",
  "answer": "<p>Nearby places:</p>",
  "visitor_id": "visitor-123",
  "touchpoint_id": "touchpoint-id",
  "error_code": 0,
  "places": [],
  "similar_places": [],
  "enrichment_run_id": "dagster-run-id",
  "enrichment_status_url": "/_leoai/geo-places/enrichment/dagster-run-id/events"
}
```

Invalid location parameters, malformed coordinates, or invalid `result_limit`
values produce HTTP 400 or 422 validation responses. Filter/rate-limit
rejections and AI/pipeline failures return structured JSON under the existing
chat response contract.

### Visitor, geolocation, and QR touchpoints

`GET /visitor-info` or `GET /_leoai/visitor-info` requires `visitor_id` and
optionally accepts `name`, `touchpoint_id`, `touchpoint_name`,
`touchpoint_description`, `touchpoint_type`, and `touchpoint_full_url`.
The response contains Redis-backed profile fields plus an optional `touchpoint`
object.

Create or update a geolocation touchpoint:

```bash
curl -X POST http://localhost:8888/touchpoint/geolocation \
  -H "Content-Type: application/json" \
  -d '{
    "visitor_id": "visitor-123",
    "touchpoint_id": "optional-touchpoint-id",
    "latitude": 10.775,
    "longitude": 106.705,
    "name": "Web visitor",
    "description": "",
    "type": "web",
    "keywords": ["coffee", "central"]
  }'
```

Create a web QR touchpoint:

```bash
curl -X POST http://localhost:8888/touchpoint/web-qr \
  -H "Content-Type: application/json" \
  -d '{
    "visitor_id": "visitor-123",
    "touchpoint_id": "optional-touchpoint-id",
    "full_url": "https://example.com/visitor-guide"
  }'
```

The QR request accepts `full_url` or its `url` alias. The response contains
the saved touchpoint metadata, type `web_qr`, and no nearby places.

### Google sign-in API

Post a Google ID token and visitor ID to `/_leoai/auth/google` or
`/_leoai/auth/google/one-tap`:

```json
{
  "credential": "Google-ID-token",
  "visitor_id": "visitor-123"
}
```

The popup flow uses `GET /_leoai/auth/google/popup?visitor_id=visitor-123`,
`GET /_leoai/auth/google/callback`, and
`POST /_leoai/auth/google/callback` with:

```json
{
  "credential": "Google-ID-token",
  "state": "a-long-persistent-state-value"
}
```

The POST verifies the token, nonce, and short-lived Redis state before
persisting the profile. To clear the profile, POST the visitor ID to
`/_leoai/auth/google/signout` or `/auth/google/signout`.

The geolocation response includes `recommended_actions`, a JSON array of
bilingual quick actions based on nearby place categories. The browser renders
these actions from the API response; when nearby category data is unavailable,
the API provides general discovery suggestions.

### Health and enrichment events

`GET /ping` and `GET /_leoai/ping` return plain text `PONG`. `GET` or `POST`
`/_leoai/is-ready` returns:

```json
{
  "ok": true
}
```

`/_leoai/geo-places/enrichment/{run_id}/events` is an SSE stream. It begins with
a retry hint and emits JSON `data` events for Dagster status changes or
discovery readiness:

```text
retry: 5000

data: {"run_id":"dagster-run-id","status":"STARTED"}

data: {"run_id":"dagster-run-id","status":"PLACES_READY","saved_places":4}
```

The stream emits `event: status_error` and closes if the Dagster status API
fails. It closes after a discovery-ready event or a terminal Dagster status
and invalidates the place cache after terminal statuses.

### Webhooks, email, and admin APIs

The Facebook webhook uses `GET /_leoai/fb-webhook` for Meta verification with
`hub.mode=subscribe`, `hub.verify_token`, and `hub.challenge`. `POST` expects
the standard Messenger `entry[].messaging[].message.text` event shape and
returns `{"ok": true}` after accepted or ignored events.

The Zalo webhook accepts `POST /_leoai/zalo-webhook` events with
`event_name: "user_send_text"`, `sender.id`, and `message.text`. Unrecognized
events and messages without text are acknowledged with `{"ok": true}`.

The email agent requires HTTP Basic authentication from `get_current_user`.
The default development credentials are `admin` / `password`; replace them for
deployment. `POST /_leoai/email-agent` expects:

```json
{
  "to_email": "recipient@example.com",
  "subject": "Custom Subject",
  "template_name": "welcome_email.hbs",
  "context": {}
}
```

The response is `{"ok": true, "message": "Email sent successfully"}` on success.
Missing recipients, SMTP failures, and unexpected processing errors are
returned as JSON HTTP errors.

The reusable Python API is `EmailSender` in [`leoai/email/`](leoai/email). It
renders Handlebars templates with `pydantic-handlebars`, supports optional
Pydantic context validation, and sends asynchronous MIME email through
`aiosmtplib`. Default templates are packaged in
[`leoai/email/templates/`](leoai/email/templates). Applications can render and
send independently or attach local files:

```python
from leoai.email import EmailSender

sender = EmailSender()
html = sender.render(
    "welcome_email.hbs",
    {
        "user_profile": {"first_name": "Alex"},
        "user_context": {"datetime": "2026-12-11 18:00"},
    },
)
await sender.send_message(
    "alex@example.com",
    "Welcome",
    html,
    attachments=["report.pdf"],
)
```

For custom deployment templates, pass `template_dir=` to `EmailSender`.

Keycloak readiness is available at `GET /_leoai/is-admin-ready`.
When Keycloak is enabled, `/_leoai/sso/me` accepts `sid` or a bearer session,
`/_leoai/sso/logout` clears that Redis session, and `/admin` renders the
dashboard for a valid session. Callback, login, and logout routes use redirects
for browser navigation. With Keycloak disabled, development mode uses `/admin/login` and Redis-backed
development sessions; outside development mode, `/admin` and SSO login/logout
return explicit configuration responses.

### Enterprise Knowledge Hub chat

Open `/admin` and choose the **LEO Enterprise Assistant** view. The workspace
loads role-prioritized executive questions and approved Knowledge Hub sources.
Users can ask across the organization data available to their role or select
specific source IDs to constrain the answer to chosen documents.

```json
POST /api/v1/tenant-knowledge/enterprise-chat

{
  "question": "Which available units and investment risks should I review?",
  "language": "en",
  "agent_type": "auto",
  "source_ids": ["00000000-0000-0000-0000-000000000000"]
}
```

The response includes the selected specialist agent, answer, and evidence
references:

```json
{
  "tenant_id": "enterprise_demo",
  "question": "Which available units and investment risks should I review?",
  "agent_type": "projects_inventory",
  "answer": "Grounded answer...",
  "evidence": [
    {
      "reference": "K1",
      "kind": "knowledge",
      "title": "Approved project document",
      "snippet": "Relevant approved excerpt..."
    }
  ],
  "generated_at": "2026-12-11T18:00:00+07:00"
}
```

`agent_type` supports automatic routing or an explicit supported enterprise
agent. Leave `source_ids` empty to use the approved evidence available to that
tenant workflow; provide IDs to scope a document-focused question. The server
still applies tenant and role permissions after source selection.

### Nearby search response contract

For a nearby-place request, the API response can include:

```json
{
  "places": [
    {
      "id": "place-id",
      "name": "Miến ngon",
      "distance_meters": 420
    }
  ],
  "similar_places": [
    {
      "id": "similar-id",
      "name": "Phở example",
      "distance_meters": 600
    }
  ],
  "similar_places_notice": "Similar suggestions, not name matches for your search."
}
```

`places` contains full-text matches against place names within the requested
radius. `similar_places` contains optional vector recommendations and is never
mixed into `places` or counted as an exact match. The frontend renders vector
recommendations separately so users can distinguish “matches” from “similar
suggestions”.

For example, a request for `5 quán miến ngon` can return exact name matches
such as `Miến ngon`, `Miến trộn Đậu Đậu`, and `Miến xào Phúc Cua` in `places`.
A phở or bún bò result can appear only in `similar_places`, with a separate
recommendation notice; it must not be presented as a miến name match.

When discovery is needed, the response may include `enrichment_run_id` and
`enrichment_status_url`. The browser listens for `PLACES_READY` over SSE and
automatically repeats the latest question after places are committed. `SUCCESS`
remains a fallback for a completed Dagster run.

### Import a web page into document chat

Configure `LEO_DATA_ENRICHMENT_KEY` in the server's `.env` with a long,
random secret (for example, generate one with `openssl rand -hex 32`). Store
the same value in the external agent's secret manager; do not commit it.
`/_leoai/update-knowledge` requires this value in the
`Authorization: Bearer <token>` header. If the key is unset on the server, the
endpoint fails closed with `503`; a missing or incorrect token receives `401`.

Send an authenticated **POST**, not a GET, to the query-parameter endpoint:

```bash
curl \
  --header "Authorization: Bearer $LEO_DATA_ENRICHMENT_KEY" \
  --request POST --get \
  --data-urlencode 'source_type=web_page' \
  --data-urlencode 'visitor_id=7e7c56b6b2a74869a1b79659711f44d5' \
  --data-urlencode 'url=https://www.bigdatavietnam.org/2026/04/rag-vs-cag-giai-quyet-iem-mu-cua-ai-voi.html' \
  'https://leobot.leocdp.com/_leoai/update-knowledge'
```

Required: `url` and `visitor_id`. `source_type` defaults to `web_page` (the only
URL ingestion type currently supported); `name` optionally overrides the page
title. Both `/_leoai/update-knowledge` and `/update-knowledge` use this query
parameter contract. A successful response contains:

```json
{
  "source_id": "source-uuid",
  "visitor_id": "visitor-123",
  "tenant_id": "default",
  "source_type": "web_page",
  "url": "https://example.com/guide",
  "name": "Visitor Guide",
  "status": "active",
  "chunk_count": 12,
  "embedding_dimensions": 768
}
```

`KnowledgeCreator` extracts readable HTML/plain text, splits it with the existing
chunker, and generates embeddings using `EMBEDDING_*`. The same URL, source type,
and visitor reuse a stable source ID. A successful update atomically replaces
the source's previous chunks; fetch, embedding, or database failures do not
replace existing knowledge. Sources belong to the supplied visitor in the
`default` tenant and can be retrieved with `context="agent"` and
`persona_id="personal_assistant"` using that same `visitor_id`.

Downloads are restricted to public HTTP(S) addresses, including redirects.
PDFs/binary sources are not supported by this endpoint. The download limit is
2 MB; extracted text over 100,000 characters is rejected rather than truncated.
No database migration or additional Python dependencies are needed.

```bash
env/bin/python -m pytest -q tests/knowledge/test_knowledge_creator.py
RUN_KNOWLEDGE_DB_TESTS=1 env/bin/python -m pytest -q tests/knowledge/test_knowledge_creator.py
```

### Nearby-place questions

`/_leoai/ask` recognizes requests such as “what are churches near me?”,
“top 3 churches is near me”, and “top 20 churches nearby”. The count in the
question is passed as a SQL parameter, not fixed in the query. If no count is
specified, `NEARBY_PLACES_LIMIT` supplies the default.

Requests with **both** `context="agent"` and `persona_id="personal_assistant"`
use document chat instead. This mode has a separate `document_agent` conversation
key, ignores cached geolocation and place selections, and does not offer nearby
place menus. Non-greeting questions retrieve active knowledge excerpts belonging
to the visitor in the default tenant; greetings invite questions or document
content. If no excerpts are available, the prompt asks for the relevant document
rather than assuming location context. Other context/persona combinations keep
the existing location-aware behavior. `temperature_score` is passed to generation.

```json
{
  "visitor_id": "visitor-id",
  "question": "top 10 churches near me",
  "latitude": 10.747904,
  "longitude": 106.6467328,
  "answer_in_language": "en",
  "answer_in_format": "html"
}
```

An optional positive integer `result_limit` overrides the count in the question.
The search uses supplied coordinates or the visitor's saved touchpoint,
PostgreSQL full-text matching against **place names**, and PostGIS
radius/distance filtering. Results are nearest-first; there may be fewer than
requested within `NEARBY_PLACES_RADIUS_METERS`. Missing location prompts the
visitor to share it. Descriptions, categories, and tags do not turn a place
into an exact name match.
HTML answers contain an escaped ordered list (`<ol>` / `<li>`); `text` answers
remain numbered plain text. Each bold place name in an HTML answer links to a
Google Search for its name and address. Nearby searches query PostgreSQL
directly without AI generation, summarization, or embedding requests.

If the local name search returns fewer places than requested, the RAG agent
submits the existing Dagster `geo_places_pipeline` to discover more. The run
requests the missing count, capped at five places, and asks the provider for an
extra candidate pool to account for duplicates and filtering. Any exact places
already found remain in `places`; vector recommendations remain independent.
The API returns immediately. After `process_places` commits, Redis publishes
`PLACES_READY`, invalidates the relevant response-cache revision, and the
browser automatically repeats the latest question through SSE. Dagster
submission failures are surfaced instead of returning a success-shaped queued
notice. Start Dagster with `./start_dagster.sh` and configure its worker
environment as described in
[`dags_pipelines/README.md`](dags_pipelines/README.md).

When a greeting presents the five-place picker, the backend saves the exact
numbered choices. Choosing `4` saves that place as `selected_place` for the
visitor/touchpoint conversation. Short follow-ups such as “history”, “lịch sử”,
or “opening hours” use the selected place as their subject, even after summary
refreshes or nearby-result reordering. Numeric replies can explicitly change the
selection. The prompt distinguishes stored place facts from uncertain background
information; selection alone does not provide verified historical dates/hours.

Offline tests:

```bash
env/bin/python -m pytest -q \
  tests/places/test_nearby_places.py \
  tests/places/test_place_selection.py \
  tests/places/test_geo_places_enrichment.py
env/bin/python -m pytest -q tests/ai/test_conversation_context.py tests/ai/test_ai_core.py
env/bin/python -m pytest -q tests/ai/test_document_chat.py
node --test tests/browser/leocdp.chatbot.test.cjs
```

Response-cache, hybrid-search, readiness-event, and startup SQL checks:

```bash
env/bin/python -m pytest -q \
  tests/chat/test_chat_response_cache.py \
  tests/places/test_hybrid_places.py \
  tests/places/test_geo_place_events.py \
  tests/infrastructure/test_startup_sql.py
node --test tests/browser/leocdp.chatbot.test.cjs
```

Real governed-knowledge UAT uses the running API, Dagster, PostgreSQL, and AI
embedding provider. It generates one synthetic PDF and one XLSX, proves
pre-approval denial, waits for ingestion, approves with a separate user,
verifies exact cited values plus source/chunk/version lineage, checks a denied
role, and confirms the governance audit event:

```bash
./scripts/verify_governed_knowledge_e2e.py
```

Opt-in integration checks use rollback-only schemas and isolated Redis keys:

```bash
RUN_NEARBY_DB_TESTS=1 RUN_REDIS_EVENT_TESTS=1 \
  env/bin/python -m pytest -q \
  tests/chat/test_chat_response_cache.py \
  tests/places/test_hybrid_places.py \
  tests/places/test_geo_place_events.py
```

Optional PostGIS validation uses a temporary schema that is rolled back:

```bash
RUN_NEARBY_DB_TESTS=1 env/bin/python -m pytest -q tests/places/test_nearby_places.py
```

Selection persistence can also be tested against PostgreSQL with fake embeddings
in a rollback-only schema:

```bash
RUN_CONVERSATION_DB_TESTS=1 env/bin/python -m pytest -q tests/ai/test_conversation_context.py
```

Document retrieval has a separate rollback-only database check:

```bash
RUN_DOCUMENT_DB_TESTS=1 env/bin/python -m pytest -q tests/ai/test_document_chat.py
```

---

## 🧰 Developer Notes

* Built on **FastAPI** with full async I/O.
* Message context stored in **Redis**.
* Hosted embeddings via Google GenAI, OpenAI, or OpenRouter.
* Touchpoint metadata embeddings use a separate 768-dimensional configuration;
  existing chat/context embeddings remain 768-dimensional.
* Vector retrieval is implemented for PostgreSQL with **pgvector**; the current
  SQL and migrations are PostgreSQL/PostGIS-specific.
* Geo-place embeddings are generated in the background after fast place data
  commits; pending knowledge chunks are not used for vector retrieval.
* The browser chatbot can request HTML5 geolocation permission. Coordinates are
  stored as PostGIS touchpoints, and nearby rows from `geo_places` are included in
  the conversation context. If permission is denied, normal chat continues
  without location context.

Extension points:

* Add webhook routes for new channels (Telegram, LINE, etc.)
* Extend workflow nodes in [`leoai/chat/agent.py`](leoai/chat/agent.py)
* Add provider adapters in [`leoai/ai/providers.py`](leoai/ai/providers.py)
* Add feature-specific services and repositories under the matching `leoai`
  subpackage instead of creating new root modules

---

## 🧪 Testing

Run the Python and JavaScript suites with the project script:

```bash
./run_unit_tests.sh
```

The script runs pytest under `env/bin/python` when available, otherwise the
system `python3`, and runs discovered Node `*.test.cjs`, `*.test.js`, and
`*.test.mjs` files. Extra arguments are forwarded to pytest.

For a focused manual request, use the default application port:

```bash
curl -X POST http://localhost:8888/ask \
  -H "Content-Type: application/json" \
  -d '{"visitor_id": "demo", "question": "Hello!", "persona_id": "test"}'
```

---

## 🧭 Author & Resources

**Author:** [Trieu Nguyen](https://github.com/trieu)
**YouTube:** [@bigdatavn](https://www.youtube.com/@bigdatavn)
**Demo:** [https://leobot.leocdp.com](https://leobot.leocdp.com)

---

## Shell scripts

| Script | Purpose |
| --- | --- |
| [`dev_start.sh`](dev_start.sh) | Starts PostgreSQL, Dagster, optional Keycloak/seed data, and the development FastAPI server. |
| [`start_app.sh`](start_app.sh) | Starts PostgreSQL, Dagster, and LeoBot as managed background services. |
| [`stop_app.sh`](stop_app.sh) | Stops managed and legacy LeoBot and Dagster processes. |
| [`restart_app.sh`](restart_app.sh) | Stops and restarts LeoBot and Dagster under the configured service account. |
| [`start_dagster.sh`](start_dagster.sh) | Starts PostgreSQL and Dagster in development or cluster mode. |
| [`start-seeding-data.sh`](start-seeding-data.sh) | Applies the canonical schema and seeds or clears geo-place data. |
| [`geo_places.sh`](geo_places.sh) | Imports or exports PostgreSQL geo-place data. |
| [`run_unit_tests.sh`](run_unit_tests.sh) | Runs the Python pytest and JavaScript Node test suites. |
| [`system_check_leobot.sh`](system_check_leobot.sh) | Checks application health and restarts it when it is unhealthy. |
| [`remove_logs.sh`](remove_logs.sh) | Deletes dated LeoBot log files from the current log directory. |
| [`dockers/pgsql/start_pgsql_pgvector.sh`](dockers/pgsql/start_pgsql_pgvector.sh) | Starts PostgreSQL/PostGIS/pgvector and initializes LeoBot databases and schemas. |
| [`dockers/keycloak/start_keycloak.sh`](dockers/keycloak/start_keycloak.sh) | Starts or restarts the Keycloak Docker container. |
| [`dockers/keycloak/stop_keycloak.sh`](dockers/keycloak/stop_keycloak.sh) | Stops the Keycloak Docker container. |

---

## 💡 Vision

LeoBot embodies the union of **Dataism** and **AI pragmatism** — an assistant that connects people and data through natural conversation.
It’s not just automation; it’s augmentation — amplifying human understanding through intelligent dialogue.

---

## 🌱 Roadmap

### Production hardening

- [ ] Add tenant-aware distributed quotas and cost controls for hosted AI.
- [ ] Expand end-to-end deployment checks for PostgreSQL RLS, Keycloak claims,
  Redis failure modes, and multi-worker operation.
- [ ] Define retention, export, and deletion policies for enterprise and public
  chat data.

### Public visitor experience

- [x] QR and geolocation touchpoints, visitor sessions, and selected-place
  follow-ups.
- [x] Redis/SSE notifications for geo-place discovery readiness.
- [ ] Add Telegram, LINE, and WhatsApp channels.
- [ ] Improve multilingual evaluation and citation coverage for document chat.

### Enterprise Knowledge Hub

- [x] Tenant-scoped, role-aware enterprise chat over approved knowledge and
  structured records.
- [x] Source governance, upload/ingestion status, evidence references, and
  executive question preferences.
- [ ] Add more specialist agents and cross-domain analysis.
- [ ] Add an external connector SDK with governed refresh and lineage.

### Platform

- [ ] Add optional knowledge-graph retrieval alongside PostgreSQL + pgvector.
- [ ] Publish a plugin SDK for external tools and channel integrations.
- [ ] Add model policy/routing and observability for quality, latency, and cost.

---

## 📜 License

This repository does not currently include a standalone `LICENSE` file. Contact
the repository owner before redistributing, sublicensing, or using the project
outside its current agreement.
