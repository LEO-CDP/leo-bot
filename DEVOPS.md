# LEO Bot DevOps Runbook

**Audience:** DevOps engineers, platform administrators, and production
operators  
**Last audited:** 2026-12-10  
**Scope:** All repository shell scripts, Docker launchers, `.env`, PostgreSQL,
Dagster, Redis, Keycloak, health checks, backups, and recovery.

This document describes the repository as implemented. It intentionally does
not include live secret values.

---

## 1. System Summary

LEO Bot is a Python 3.12 FastAPI application with PostgreSQL/PostGIS/pgvector,
Redis-backed state and caching, and Dagster background jobs.

| Component | Default location | Purpose | Managed by repository scripts |
| --- | --- | --- | --- |
| FastAPI / Uvicorn | `0.0.0.0:8888` | Chat, admin, knowledge, and webhook APIs | Yes |
| Dagster webserver | `0.0.0.0:3000` | Pipeline UI and GraphQL endpoint | Yes |
| Dagster daemon | Host process | Schedules and executes pipeline runs | Yes |
| PostgreSQL 18 | Container `pgsql18_vector`, host `:5433` | `leo360` application DB and `keycloak` DB | Yes |
| pgvector/PostGIS/pg_trgm | PostgreSQL extensions | Embeddings, geospatial data, text search | Yes |
| Redis | Host `:6379` by default | Visitor sessions, rate limits, caches, events | **No; external prerequisite** |
| Keycloak | Container `keycloak`, host `:8080` | Optional SSO/admin authentication | Optional scripts |
| Reverse proxy | External | TLS termination and public routing | No |

The production application module is
`leobot_apps.main_app:leobot`.

---

## 2. Audit Snapshot

The repository-wide shell syntax check passed for all 14 `.sh` files.

Observed on 2026-12-10:

- PostgreSQL container `pgsql18_vector` is running.
- PostgreSQL is version 18.7 with `vector`, `postgis`, and `pg_trgm`.
- Database `leo360` is approximately 62 MB.
- All 42 canonical tables and 3 canonical search indexes are present.
- FastAPI, Dagster, Redis on host port 6379, and Keycloak are not running.
- The stale Dagster PID file points to a process that is not running.
- `keycloak.env` is tracked by Git, populated, and mode `0664`.
- The live `.env` is ignored by Git but mode `0664`.

Runtime state is volatile; rerun the checks in this document before every
deployment or incident action.

---

## 3. Host Prerequisites

Required:

- Linux host with Bash.
- Docker Engine and access to the Docker daemon.
- Python 3.12 and `python3.12-venv`.
- `curl`, `nc`, `ps`, `pgrep`, `readlink`, `sha256sum`, `find`, and `sed`.
- Git when using `dev_start.sh`; it performs `git pull`.
- PostgreSQL host clients for host transport and data import:
  `psql`, `pg_dump`, `pg_restore`; PostgreSQL 18 clients are recommended.
- A reachable Redis service.

Required for selected workflows:

- Node.js for JavaScript tests.
- `sudo` and a service account for `restart_app.sh` and health-check restarts.
- A configured reverse proxy for public HTTPS traffic.

Verify tools:

```bash
command -v docker curl git nc node python3.12
command -v psql pg_dump pg_restore sha256sum sudo
docker version
python3.12 --version
```

Use a dedicated non-login service account in production. The current
`restart_app.sh` default is `leocdp`.

---

## 4. Environment Configuration

### 4.1 Configuration files

| File | Status | Purpose |
| --- | --- | --- |
| [`.env.example.txt`](.env.example.txt) | Tracked template | Canonical application configuration example |
| `.env` | Ignored; local only | Active application and worker configuration |
| [`dockers/keycloak/keycloak.env`](dockers/keycloak/keycloak.env) | **Tracked** | Keycloak and its PostgreSQL connection |

Create the active environment from the template:

```bash
cp .env.example.txt .env
chmod 600 .env
```

Never commit `.env`, database URLs with credentials, provider API keys, channel
tokens, or bootstrap passwords. Use a deployment secret manager where available.

`dockers/keycloak/keycloak.env` must be treated as sensitive even though it is
currently tracked. Prefer an ignored deployment-specific file or injected
container secrets. If populated credentials have existed in shared Git
history, rotate them and rewrite or retire the affected history according to
the organization's incident policy.

### 4.2 Required runtime groups

Application:

- `LEOBOT_DEV_MODE`
- `HOSTNAME`
- `LOG_LEVEL`
- `LEO_DEFAULT_TENANT_ID`
- `LEO_DATA_ENRICHMENT_KEY`

Database:

- `PGSQL_DB_URL`
- `PGSQL_DB_NAME`
- `PGSQL_DB_HOST`
- `PGSQL_DB_PORT`

Redis:

- `REDIS_USER_SESSION_HOST`
- `REDIS_USER_SESSION_PORT`
- `REDIS_USER_SESSION_DB`

Dagster:

- `DAGSTER_HOST`
- `DAGSTER_WEB_PORT`
- `DAGSTER_REPOSITORY_LOCATION`
- `DAGSTER_REPOSITORY`
- `DAGSTER_WEB_HOST`

AI and enrichment:

- `AI_PROVIDER`, `AI_CHAT_MODEL`, `AI_REASONING_MODEL`
- `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`
- `BRAVE_API_KEY`
- Provider credential for the selected chat and embedding providers

Knowledge ingestion:

- `KNOWLEDGE_UPLOAD_DIR`
- `KNOWLEDGE_EMBEDDING_CONCURRENCY`

Optional channels and integrations:

- SMTP variables
- Facebook and Zalo tokens
- `LEOCDP_HOST`, `LEOCDP_TOKEN_KEY`, `LEOCDP_TOKEN_VALUE`
- Google Identity settings
- Keycloak settings

### 4.3 Operations-only variables

These are consumed by shell scripts and may be set in `.env` or the service
environment:

| Variable | Default | Effect |
| --- | --- | --- |
| `LEO_ENV_FILE` | `.env` | Selects the environment file |
| `LEOBOT_HOST` | `0.0.0.0` | Production Uvicorn bind address |
| `LEOBOT_PORT` | `8888` | Production Uvicorn port |
| `FASTAPI_PORT` | `8888` | Development Uvicorn port |
| `UVICORN_WORKERS` | `auto` | Worker count or `auto` for CPU-based scaling |
| `UVICORN_MAX_WORKERS` | `8` | Maximum workers selected by `auto` |
| `UVICORN_GRACEFUL_SHUTDOWN_TIMEOUT` | `10` | Worker drain timeout in seconds |
| `LEOBOT_SERVICE_USER` | `leocdp` | Restart/health-check service account |
| `LEOBOT_LOG_DIR` | `logs/` | Lifecycle and application logs |
| `LEOBOT_LOG_RETENTION_DAYS` | `14` | Selected dated-log retention |
| `LEOBOT_PID_DIR` | `data_dagster/pids/` | Chatbot PID directory override |
| `LEOBOT_STARTUP_TIMEOUT` | `60` | FastAPI startup timeout |
| `DAGSTER_HOME` | `data_dagster/` | Persistent state shared by dev and cluster mode |
| `DAGSTER_LOG_DIR` | `logs/` | Dagster logs |
| `DAGSTER_PID_DIR` | `data_dagster/pids/` | Dagster supervisor/child PIDs |
| `DAGSTER_STARTUP_TIMEOUT` | `60` | Dagster cluster readiness timeout |
| `LEOBOT_DB_TRANSPORT` | `auto` | `auto`, `host`, or `docker` |
| `LEOBOT_BACKUP_DIR` | `backups/postgresql/` | Database dump destination |
| `LEOBOT_BACKUP_RETENTION` | `14` | Newest dump pairs retained |
| `PG_CONTAINER_NAME` | `pgsql18_vector` | PostgreSQL container override |

### 4.4 Environment audit notes

The active `.env` contains these legacy keys which are not referenced by the
current source tree:

- `PG_DSN`
- `CHUNK_SIZE`
- `CHUNK_OVERLAP`
- `TOP_K`
- `MAX_OUTPUT_TOKENS`

Do not remove them during an incident without confirming external consumers.
Remove them in a planned cleanup after usage is verified.

Template variables absent from the active `.env` normally use application
defaults. Review every absent variable before production rollout rather than
assuming a default is acceptable.

---

## 5. Shell Script Inventory

| Script | Function | Destructive behavior |
| --- | --- | --- |
| `dev_start.sh` | Updates Git, starts PostgreSQL, optionally Keycloak/seeding/Dagster, runs development Uvicorn with reload | `--reset-db`, optional seed |
| `start_app.sh` | Stops old processes, initializes PostgreSQL, starts Dagster cluster and production Uvicorn | `--reset-db`, optional seed |
| `stop_app.sh` | Stops tracked and legacy FastAPI/Dagster processes; leaves PostgreSQL running | Terminates processes |
| `restart_app.sh` | Runs stop/start as the configured service account | Restart |
| `start_dagster.sh` | Runs Dagster dev mode or managed webserver/daemon cluster | May replace child processes |
| `database_ops.sh` | Database health, verified backup, guarded transactional restore | Restore cleans target objects |
| `start-seeding-data.sh` | Applies schema and seed datasets | `--clear-all yes`, `--drop-db-and-start-new yes` |
| `geo_places.sh` | Imports/exports only `public.geo_places` data | Import writes to target |
| `run_unit_tests.sh` | Runs pytest and Node tests | Read-only to source; tests may use fixtures |
| `system_check_leobot.sh` | Probes `/ping` and restarts the stack on failure | Automatic restart |
| `remove_logs.sh` | Legacy dated-log deletion helper | Deletes matching files |
| `dockers/pgsql/start_pgsql_pgvector.sh` | Starts PostgreSQL 18 and applies canonical schema/index SQL | `--reset-db`; legacy-volume deletion |
| `dockers/keycloak/start_keycloak.sh` | Starts/restarts Keycloak | `--reset` deletes container and volume |
| `dockers/keycloak/stop_keycloak.sh` | Stops Keycloak | Stops SSO |

All scripts resolve their own repository path except `remove_logs.sh`, whose
working directory determines what it scans.

---

## 6. Standard Deployment Procedure

### 6.1 First deployment

1. Clone the repository to a stable absolute path.
2. Create the service account and grant Docker access only as required by the
   host security policy.
3. Create `.env` from `.env.example.txt`; inject secrets securely; set mode 600.
4. Replace the tracked Keycloak configuration with deployment-specific secret
   injection before enabling Keycloak.
5. Start and verify Redis:

   ```bash
   redis-cli -h <redis-host> -p <redis-port> ping
   ```

6. Build the Python environment ahead of startup:

   ```bash
   python3.12 -m venv env
   source env/bin/activate
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

7. Run the tests:

   ```bash
   ./run_unit_tests.sh
   ```

8. Start the managed stack:

   ```bash
   ./start_app.sh
   ./start_app.sh --workers 4
   ```

9. Verify:

   ```bash
   curl -fsS http://127.0.0.1:8888/_leoai/ping
   curl -fsS -o /dev/null http://127.0.0.1:3000/
   ./database_ops.sh --check
   ```

10. Create an initial backup and copy it off the host:

    ```bash
    ./database_ops.sh --backup
    ```

### 6.2 Routine start, stop, and restart

```bash
./start_app.sh
./stop_app.sh
./restart_app.sh
```

`start_app.sh` automatically calls `stop_app.sh`, initializes PostgreSQL and
the canonical schema/index files, then starts Dagster and FastAPI. Production
Uvicorn defaults to `UVICORN_WORKERS=auto`, which selects one process per
available CPU up to `UVICORN_MAX_WORKERS` (8 by default). Set a fixed positive
count with `UVICORN_WORKERS=4` or `--workers 4`. Startup waits until all worker
processes exist before reporting success. PostgreSQL is intentionally left
running by `stop_app.sh`.

Size the worker count against PostgreSQL connection capacity, Redis client
limits, hosted AI-provider concurrency, and available memory. More processes
increase request concurrency but do not increase the capacity of downstream
dependencies.

`restart_app.sh` requires `sudo` when changing to the service account and uses
an exclusive `flock` to prevent overlapping restarts. It performs one ordered
`start_app.sh` invocation; that script stops the old stack only after its
preflight checks pass, then launches the configured multi-worker FastAPI
process. Run it non-interactively from a trusted scheduler or deployment agent
with a narrowly scoped sudo policy.

### 6.3 Development

```bash
./dev_start.sh
./dev_start.sh --seed-data
```

Development startup performs `git pull` and runs Uvicorn with `--reload`.
Do not use this script as the production supervisor.

Keycloak is optional. Because the Keycloak launcher tails container logs after
creating a new container, run Keycloak separately or fix the launcher to detach
without following logs before enabling `KEYCLOAK_ENABLED=true` in
`dev_start.sh`.

---

## 7. PostgreSQL Operations

### 7.1 Container and persistence

- Image: `postgis/postgis:18-3.6`
- Container: `pgsql18_vector`
- Network: `leo-vlan`
- Host port: `5433`; container port: `5432`
- Volume: `pgdata_vector18`
- Databases: `leo360`, `keycloak`
- Restart policy: `unless-stopped`

The startup script:

1. Creates the Docker network and container if absent.
2. Ensures pgvector is installed.
3. Refreshes collation metadata for `postgres` and `template1`.
4. Creates `leo360` and `keycloak` if needed.
5. Applies `sql_scripts/leo360_schema.sql`.
6. Applies `sql_scripts/geo_places_search_indexes.sql`.
7. Verifies a subset of required application tables.

The schema files are applied on each application startup. There is currently
no migration version ledger or downgrade policy.

### 7.2 Database health

```bash
./database_ops.sh --check
```

This validates:

- PostgreSQL 18 or newer.
- Connectivity and connected database name.
- Required `vector`, `postgis`, and `pg_trgm` extensions.
- All 42 table definitions discovered from the canonical schema.
- All 3 search indexes discovered from the canonical index file.
- Database size, active connection count, and largest public relations.

### 7.3 Backup

```bash
./database_ops.sh --backup
./database_ops.sh --backup --output-dir /secure/leo-backups
./database_ops.sh --backup --keep 30
```

Backup files:

- Use PostgreSQL custom format with compression.
- Contain the current `PGSQL_DB_URL` database only.
- Exclude object owners and privileges for portable restore.
- Have a SHA-256 sidecar.
- Are validated with `pg_restore --list`.
- Are created with mode 600; the directory uses mode 700.
- Are pruned by retention after a successful backup.

Copy backups off-host to encrypted storage. A local backup does not protect
against host or Docker-volume loss.

`database_ops.sh` does not back up:

- Cluster roles and global objects.
- Tablespaces.
- The separate `keycloak` database.
- Redis.
- Uploaded files or `KNOWLEDGE_UPLOAD_DIR`.

For complete recovery, back up cluster globals, Keycloak, Redis as required by
its persistence policy, and application upload/object storage separately.

### 7.4 Restore

Stop FastAPI and Dagster first:

```bash
./stop_app.sh
./database_ops.sh --restore /secure/leo-backups/<backup>.dump \
  --confirm leo360
```

Restore behavior:

1. Verifies the exact target database name.
2. Refuses system databases.
3. Verifies the SHA-256 sidecar when present.
4. Validates the custom archive.
5. Refuses if another database connection is active.
6. Creates a pre-restore safety backup.
7. Uses `--clean --if-exists --single-transaction`.
8. Runs the database health/schema check after restore.

Rehearse restoration regularly in an isolated staging database. Measure and
record recovery time (RTO), data-loss window (RPO), and post-restore checks.

An automated isolated restore drill is available:

```bash
LEOBOT_RECOVERY_ADMIN_URL=postgresql://<admin>:<secret>@<host>:5432/postgres \
  ./scripts/verify_database_restore.sh /secure/leo-backups/<backup>.dump
```

The verifier checks the archive checksum, creates a unique temporary database,
restores with the matching PostgreSQL container client, validates tenant-policy
and core tables, reports JSON RTO, and drops only the temporary database. The
development stack drill completed locally in 1 second. This proves database
restore mechanics, not completion of disaster recovery. Staging must still
deploy from a clean host, restore from an off-host copy, perform an
application rollback, and record the approved RPO/RTO against the service tier.
`LEOBOT_BACKUP_RETENTION=14` is a local retention default, not an approved RPO.

### 7.5 Destructive database actions

```bash
./start_app.sh --reset-db
./start_dagster.sh --reset-db
./start-seeding-data.sh --clear-all yes
./start-seeding-data.sh --drop-db-and-start-new yes
```

Take and verify a backup before any of these commands. Production automation
should not expose `--reset-db` to a routine restart command.

---

## 8. Geo-Place Data Operations

Export:

```bash
./geo_places.sh --export data/geo_places
```

Import:

```bash
./geo_places.sh --import data/geo_places
```

Import applies `.sql` files in lexical order, then custom/tar/archive-format
dumps found at the top level. Treat the folder as trusted input; test against a
staging database before production. This command is for `geo_places`, not a
replacement for the full database backup workflow.

---

## 9. Keycloak Operations

Start/restart:

```bash
bash dockers/keycloak/start_keycloak.sh
```

Stop:

```bash
bash dockers/keycloak/stop_keycloak.sh
```

Reset Keycloak container-local data:

```bash
bash dockers/keycloak/start_keycloak.sh --reset
```

`--reset` removes the `keycloak_data` volume and has no confirmation phrase.
It does **not** drop the `keycloak` database in PostgreSQL, so realm data may
still be present after the container is recreated. Back up the `keycloak`
database and realm configuration before using it, and explicitly reset that
database only through an approved, audited procedure when a complete identity
reset is intended.

Keycloak attaches to `leo-vlan` and connects to the `keycloak` database in the
PostgreSQL container. Its container restart policy is `unless-stopped`.

The checked-in `dockers/keycloak/README.md` contains stale filenames such as
`run-keycloak.sh` and should not be used as the operational source of truth.

---

## 10. Process, PID, and Health Management

### 10.1 PID files

Managed PID files are under `data_dagster/pids/` unless overridden:

- `chatbot.pid`
- `dagster-cluster.pid`
- `dev.pid`
- `webserver.pid`
- `daemon.pid`

`stop_app.sh` verifies command fragments before signaling a PID. If a PID file
is stale, remove it only after confirming the process is not running:

```bash
ps -fp <numeric-pid>
rm -f data_dagster/pids/<specific-file>.pid
```

### 10.2 Health endpoints

FastAPI supports both:

- `http://127.0.0.1:8888/ping`
- `http://127.0.0.1:8888/_leoai/ping`

Dagster:

- `http://127.0.0.1:3000/`

The application endpoints are liveness checks. They do not replace explicit
PostgreSQL, Redis, provider, and background-job dependency checks.

### 10.3 Current health commands

```bash
curl -fsS http://127.0.0.1:8888/_leoai/ping
curl -fsS -o /dev/null http://127.0.0.1:3000/
./database_ops.sh --check
redis-cli -h <redis-host> -p <redis-port> ping
docker ps --filter name=pgsql18_vector
docker ps --filter name=keycloak
```

### 10.4 Scheduled health checker

[`system_check_leobot.sh`](system_check_leobot.sh) is deployment-specific:

- Application directory is hard-coded to `/build/leo-bot`.
- Service account is hard-coded to `leocdp`.
- Port is hard-coded to `8888`.
- It calls `restart_app.sh` when `/ping` is not HTTP 200.

Parameterize these values before using it on a different host. A health check
should be paired with restart cooldown/backoff and alerting to avoid a
restart loop during database, Redis, or provider outages.

---

## 11. Logging and Diagnostics

Primary logs:

| Log | Producer |
| --- | --- |
| `logs/start-<timestamp>.log` | Production startup |
| `logs/leobot-<timestamp>.log` | FastAPI |
| `logs/stop-<timestamp>.log` | Shutdown |
| `logs/dagster-cluster-manager-<timestamp>.log` | Dagster supervisor |
| `logs/dagster-webserver.log` | Dagster web UI |
| `logs/dagster-daemon.log` | Dagster daemon |
| `logs/dev-start-<timestamp>.log` | Development startup |
| `logs/dev-leobot-<timestamp>.log` | Development FastAPI |
| `cron-jobs/restart.log` | Service-account restart |
| `cron-jobs/healthcheck.log` | Health-check loop |

Useful live inspection:

```bash
tail -n 100 logs/leobot.log
tail -n 100 logs/dagster-webserver.log
tail -n 100 logs/dagster-daemon.log
docker logs --tail 200 pgsql18_vector
docker logs --tail 200 keycloak
```

Limitations to plan for:

- `remove_logs.sh` searches for `leobot-YYYY-MM-DD.log`, which does not match
  the current `leobot-YYYY-MM-DD_HH-MM-SS.log` naming scheme.
- Fixed Dagster webserver/daemon logs are not included in timestamp retention.
- Docker daemon log rotation is not configured by these scripts.
- Prefer `logrotate`, systemd journal retention, or Docker log-driver limits.

---

## 12. Security Baseline

Minimum production controls:

- `.env` mode 600; never source untrusted environment files.
- Move Keycloak credentials and database passwords out of tracked files.
- Replace the hard-coded PostgreSQL password in the Docker initializer.
- Replace default Keycloak bootstrap credentials and rotate them after setup.
- Restrict host publication:
  - PostgreSQL `5433` should bind to localhost or a trusted interface.
  - Keycloak `8080` should be fronted by an authenticated TLS proxy.
  - Dagster `3000` must not be exposed publicly without access control.
- Restrict Docker daemon access; Docker group membership is effectively
  administrative access.
- Use TLS for PostgreSQL and provider traffic where the deployment spans hosts.
- Store backups encrypted, access-controlled, and off-host.
- Do not run production dependencies from mutable `pip install` operations at
  every startup; build and verify the environment during deployment.
- Review the application's wildcard CORS configuration and hard-coded Basic
  Auth fallback before internet exposure.

The shell scripts correctly use `ON_ERROR_STOP=1` for canonical schema
application, `--single-transaction` for full restore, explicit PID validation
before shutdown, and exact database-name confirmation for restore. Preserve
those safeguards in future automation.

---

## 13. Known Operational Gaps and Priorities

### Priority 0

1. **Secret management**
   - `dockers/keycloak/keycloak.env` is tracked and populated.
   - `.env` and `keycloak.env` are mode `0664`.
   - Rotate affected credentials and migrate to a secret manager or ignored
     deployment file.

2. **PostgreSQL password**
   - The PostgreSQL initializer contains a fixed password.
   - Parameterize it securely and ensure the database URL, container, and
     Keycloak database user all use the intended credential.

### Priority 1

3. **Redis lifecycle and readiness**
   - Redis is required but none of the startup scripts verifies or starts it.
   - Add a readiness gate to startup and monitor Redis latency/evictions.

4. **Production supervision**
   - `nohup`, PID files, and a health cron are not a full process supervisor.
   - Prefer systemd or a container orchestrator with restart policy, limits,
     dependency ordering, and resource metrics.

5. **Backup policy**
   - The backup tool exists, but this repository contains no scheduler,
     off-site copy, retention policy enforcement outside the local host, or
     routine restore drill.

6. **Schema migration**
   - Startup reapplies a large canonical schema rather than tracked, ordered,
     versioned migrations.
   - Add a migration ledger, checksum, rollback policy, and staging verification.

### Priority 2

7. **Keycloak development startup**
   - New Keycloak startup tails logs indefinitely, so `dev_start.sh` can block.
   - Separate log following from container creation.

8. **Destructive action controls**
   - Keycloak `--reset` has no explicit confirmation phrase.
   - `start_app.sh --reset-db` is accepted without a literal confirmation.
   - Restrict these flags to break-glass tooling.

9. **Health semantics**
   - `/ping` is liveness only.
   - Add a separate readiness endpoint checking PostgreSQL, Redis, and required
     configuration without exposing credentials or sensitive details.

10. **Log retention**
    - `remove_logs.sh` does not match current filenames.
    - Fixed Dagster logs and Docker logs require bounded rotation.

11. **Immutable deployment**
    - Production startup may install Python packages when selected imports are
      missing.
    - Build the virtual environment during deployment/CI, not during service
      startup.

12. **Development automation**
    - `dev_start.sh` performs `git pull` as part of runtime startup.
    - Keep source synchronization in deployment CI rather than service startup.

13. **Stale documentation**
    - `dockers/keycloak/README.md` refers to `run-keycloak.sh` and `.env`,
      while implementation uses `start_keycloak.sh` and `keycloak.env`.

---

## 14. Incident Playbooks

### FastAPI does not start

```bash
tail -n 100 logs/leobot.log
cat data_dagster/pids/chatbot.pid
curl -v http://127.0.0.1:8888/_leoai/ping
./database_ops.sh --check
redis-cli -h <redis-host> -p <redis-port> ping
```

Check Python 3.12, required environment variables, port conflicts, and
dependency installation. If a stale PID exists, verify with `ps` before
removal.

### Dagster is unhealthy

```bash
tail -n 100 logs/dagster-cluster-manager.log
tail -n 100 logs/dagster-webserver.log
tail -n 100 logs/dagster-daemon.log
curl -v http://127.0.0.1:3000/
ps -fp <webserver-pid>
ps -fp <daemon-pid>
```

Restart via `stop_app.sh` and `start_app.sh`. Confirm that Dagster and the
application use the same `PGSQL_DB_URL` and repository path.

### PostgreSQL is unavailable

```bash
docker ps -a --filter name=pgsql18_vector
docker logs --tail 200 pgsql18_vector
docker volume inspect pgdata_vector18
nc -vz 127.0.0.1 5433
./database_ops.sh --check
```

Do not recreate or remove `pgdata_vector18` during initial diagnosis.

### Backup fails

```bash
./database_ops.sh --check
docker exec pgsql18_vector pg_dump --version
df -h
df -i
```

Check free disk, Docker availability, and PostgreSQL client/server major
compatibility. Docker transport is preferred when the local host
`pg_dump` client is older than PostgreSQL 18.

### Restore is refused

Common causes:

- Confirmation does not exactly match the connected database.
- Another FastAPI/Dagster/database client connection remains active.
- Checksum or custom archive validation failed.
- Target is a PostgreSQL system database.

Stop application traffic, resolve the cause, verify the backup independently,
and retry. Do not bypass checksum or transaction guards.

---

## 15. Release Checklist

- [ ] `.env` generated from the current template; secrets stored outside Git.
- [ ] `.env` and secret files are mode 600 or managed by the secret store.
- [ ] PostgreSQL, Redis, and Keycloak dependency requirements confirmed.
- [ ] Python 3.12 environment built and requirements installed.
- [ ] Unit and integration tests passed.
- [ ] `database_ops.sh --check` passed.
- [ ] Current database backup created, checksum-verified, and copied off-host.
- [ ] Keycloak and PostgreSQL credentials rotated where required.
- [ ] Public ports reviewed; database and Dagster not exposed unintentionally.
- [ ] Log rotation and disk-capacity alarms configured.
- [ ] Service account and sudo/cron policy reviewed.
- [ ] App and Dagster health endpoints return expected status.
- [ ] Rollback backup and restore owner identified.
- [ ] Post-deployment database, Redis, application, and pipeline checks recorded.