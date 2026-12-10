#!/usr/bin/env bash
# Checks LeoBot PostgreSQL health and manages verified custom-format backups.
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
umask 077

ENV_FILE="${LEO_ENV_FILE:-$SCRIPT_DIR/.env}"
SCHEMA_FILE="$SCRIPT_DIR/sql_scripts/leo360_schema.sql"
INDEX_FILE="$SCRIPT_DIR/sql_scripts/geo_places_search_indexes.sql"
BACKUP_DIR_OVERRIDE=""
BACKUP_RETENTION_OVERRIDE=""
DB_TRANSPORT_OVERRIDE=""
PG_CONTAINER_NAME="${PG_CONTAINER_NAME:-pgsql18_vector}"
TEMP_BACKUP_FILE=""
DOCKER_ARCHIVE_PATH=""

cleanup() {
  if [[ -n "$TEMP_BACKUP_FILE" ]]; then
    rm -f -- "$TEMP_BACKUP_FILE"
  fi
  if [[ -n "$DOCKER_ARCHIVE_PATH" ]]; then
    docker exec -u root "$PG_CONTAINER_NAME" \
      rm -f -- "$DOCKER_ARCHIVE_PATH" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

usage() {
  cat <<'USAGE'
Usage:
  ./database_ops.sh --check
  ./database_ops.sh --backup [--output-dir <directory>] [--keep <count>]
  ./database_ops.sh --restore <backup.dump> --confirm <database-name>

Options:
  --check                       Check connectivity, server version, schema,
                                extensions, active connections, and data size.
  --backup                      Create and verify a compressed custom-format
                                pg_dump backup with a SHA-256 sidecar.
  --restore <backup.dump>       Atomically restore a verified backup. This
                                replaces database objects after exact
                                confirmation and requires no app connections.
  --output-dir <directory>      Override LEOBOT_BACKUP_DIR for one run.
  --keep <count>                 Keep the newest N dump/checksum pairs.
  --confirm <database-name>      Required for restore; must exactly match the
                                connected database name.
  -h, --help                    Show this help.

Connection settings are loaded from PGSQL_DB_URL in .env. Set LEO_ENV_FILE to
use another file. LEOBOT_DB_TRANSPORT can be auto (default), host, or docker.
Restore creates a verified safety backup before replacing database objects.
USAGE
}

fail() {
  echo "ERROR: $*" >&2
  exit 1
}

warn() {
  echo "WARNING: $*" >&2
}

require_command() {
  command -v "$1" >/dev/null 2>&1 || fail "Required command not found: $1"
}

MODE=""
RESTORE_FILE=""
RESTORE_CONFIRMATION=""

while (($#)); do
  case "$1" in
    --check|--backup)
      [[ -z "$MODE" ]] || fail "Choose only one operation."
      MODE="${1#--}"
      shift
      ;;
    --restore)
      [[ -z "$MODE" ]] || fail "Choose only one operation."
      [[ -n "${2:-}" ]] || fail "--restore requires a backup file."
      MODE="restore"
      RESTORE_FILE="$2"
      shift 2
      ;;
    --confirm)
      [[ -n "${2:-}" ]] || fail "--confirm requires a database name."
      RESTORE_CONFIRMATION="$2"
      shift 2
      ;;
    --output-dir)
      [[ -n "${2:-}" ]] || fail "--output-dir requires a directory."
      BACKUP_DIR_OVERRIDE="$2"
      shift 2
      ;;
    --keep)
      [[ -n "${2:-}" ]] || fail "--keep requires a positive integer."
      BACKUP_RETENTION_OVERRIDE="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      fail "Unknown option: $1"
      ;;
  esac
done

[[ -n "$MODE" ]] || {
  usage >&2
  exit 2
}
if [[ "$MODE" == "restore" ]]; then
  [[ -n "$RESTORE_CONFIRMATION" ]] \
    || fail "Restore requires --confirm <database-name>."
else
  [[ -z "$RESTORE_CONFIRMATION" ]] \
    || fail "--confirm is valid only with --restore."
fi

[[ -f "$ENV_FILE" ]] || fail "Environment file not found: $ENV_FILE"
set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

BACKUP_DIR="${BACKUP_DIR_OVERRIDE:-${LEOBOT_BACKUP_DIR:-$SCRIPT_DIR/backups/postgresql}}"
BACKUP_RETENTION="${BACKUP_RETENTION_OVERRIDE:-${LEOBOT_BACKUP_RETENTION:-14}}"
DB_TRANSPORT="${DB_TRANSPORT_OVERRIDE:-${LEOBOT_DB_TRANSPORT:-auto}}"
[[ "$BACKUP_RETENTION" =~ ^[1-9][0-9]*$ ]] \
  || fail "Backup retention must be a positive integer."
[[ "$DB_TRANSPORT" =~ ^(auto|host|docker)$ ]] \
  || fail "LEOBOT_DB_TRANSPORT must be auto, host, or docker."

DATABASE_URL="${PGSQL_DB_URL:-}"
[[ -n "$DATABASE_URL" ]] || fail "PGSQL_DB_URL is not configured in $ENV_FILE"
case "$DATABASE_URL" in
  postgres://*|postgresql://*) ;;
  *) fail "PGSQL_DB_URL must be a PostgreSQL connection URL." ;;
esac

DATABASE_NAME="${PGSQL_DB_NAME:-leo360}"
DATABASE_HOST="${PGSQL_DB_HOST:-}"
USE_DOCKER=false

if [[ "$DB_TRANSPORT" == "docker" ]]; then
  USE_DOCKER=true
elif [[ "$DB_TRANSPORT" == "auto" ]] \
    && [[ "$DATABASE_URL" == postgresql://postgres:* \
       || "$DATABASE_URL" == postgres://postgres:* ]] \
    && [[ "$DATABASE_HOST" == "" || "$DATABASE_HOST" == "localhost" \
       || "$DATABASE_HOST" == "127.0.0.1" ]] \
    && command -v docker >/dev/null 2>&1 \
    && docker ps --format '{{.Names}}' 2>/dev/null \
      | grep -qx "$PG_CONTAINER_NAME"; then
  USE_DOCKER=true
fi

require_command sha256sum
if [[ "$USE_DOCKER" == true ]]; then
  require_command docker
  docker ps --format '{{.Names}}' | grep -qx "$PG_CONTAINER_NAME" \
    || fail "PostgreSQL container is not running: $PG_CONTAINER_NAME"
  PSQL=(
    docker exec -u postgres "$PG_CONTAINER_NAME"
    psql -X -v ON_ERROR_STOP=1 -d "$DATABASE_NAME"
  )
else
  require_command psql
  PSQL=(psql -X -v ON_ERROR_STOP=1 --dbname="$DATABASE_URL")
fi

query() {
  "${PSQL[@]}" "$@"
}

scalar_query() {
  query -At -c "$1" | tail -n 1 | tr -d '[:space:]'
}

actual_database() {
  scalar_query "SELECT current_database();"
}

verify_client_major() {
  local server_major="$1"
  local client_version client_major

  [[ "$USE_DOCKER" == true ]] && return 0
  client_version="$(pg_dump --version | awk 'NR == 1 { print $3 }')"
  client_major="${client_version%%.*}"
  (( client_major >= server_major )) || fail \
    "pg_dump ${client_version} cannot safely back up PostgreSQL ${server_major}. Install matching client tools or set LEOBOT_DB_TRANSPORT=docker."
}

database_size() {
  query -At -c \
    "SELECT pg_size_pretty(pg_database_size(current_database()))::text;"
}

required_tables() {
  [[ -f "$SCHEMA_FILE" ]] || fail "Canonical schema not found: $SCHEMA_FILE"
  sed -nE 's/^CREATE TABLE IF NOT EXISTS ([a-z_][a-z0-9_]*).*/\1/p' \
    "$SCHEMA_FILE" | sort -u
}

required_indexes() {
  [[ -f "$INDEX_FILE" ]] \
    || fail "Canonical index definitions not found: $INDEX_FILE"
  sed -nE \
    's/^CREATE INDEX CONCURRENTLY IF NOT EXISTS ([a-z_][a-z0-9_]*).*/\1/p' \
    "$INDEX_FILE" | sort -u
}

required_values_sql() {
  local table first=true
  while IFS= read -r table; do
    [[ "$table" =~ ^[a-z_][a-z0-9_]*$ ]] \
      || fail "Unsafe table name in schema extraction: $table"
    if [[ "$first" == true ]]; then
      printf "('%s')" "$table"
      first=false
    else
      printf ",('%s')" "$table"
    fi
  done
}

schema_gaps() {
  local values_sql="$1"
  query -At -c "
    WITH required(table_name) AS (VALUES ${values_sql})
    SELECT r.table_name
    FROM required AS r
    LEFT JOIN information_schema.tables AS t
      ON t.table_schema = 'public'
     AND t.table_name = r.table_name
    WHERE t.table_name IS NULL
    ORDER BY r.table_name;
  "
}

extension_gaps() {
  query -At -c "
    WITH required(extname) AS (VALUES ('vector'), ('postgis'), ('pg_trgm'))
    SELECT r.extname
    FROM required AS r
    LEFT JOIN pg_extension AS e ON e.extname = r.extname
    WHERE e.extname IS NULL
    ORDER BY r.extname;
  "
}

index_gaps() {
  local values_sql="$1"
  query -At -c "
    WITH required(index_name) AS (VALUES ${values_sql})
    SELECT r.index_name
    FROM required AS r
    LEFT JOIN pg_indexes AS i
      ON i.schemaname = 'public'
     AND i.indexname = r.index_name
    WHERE i.indexname IS NULL
    ORDER BY r.index_name;
  "
}

check_database() {
  local connected_db server_version server_major table_values missing_extensions
  local index_values missing_tables missing_indexes active_connections

  mapfile -t TABLES < <(required_tables)
  mapfile -t INDEXES < <(required_indexes)
  (( ${#TABLES[@]} > 0 )) || fail "No application tables found in $SCHEMA_FILE"
  (( ${#INDEXES[@]} > 0 )) || fail "No application indexes found in $INDEX_FILE"
  table_values="$(printf '%s\n' "${TABLES[@]}" | required_values_sql)"
  index_values="$(printf '%s\n' "${INDEXES[@]}" | required_values_sql)"

  query -At -c "SELECT 1;" >/dev/null
  connected_db="$(actual_database)"
  server_version="$(scalar_query "SHOW server_version;")"
  server_major="${server_version%%.*}"
  [[ "$server_major" =~ ^[0-9]+$ ]] \
    || fail "Could not determine PostgreSQL server version."
  (( server_major >= 18 )) \
    || fail "PostgreSQL 18 or newer is required; server is ${server_version}."

  if [[ -n "${PGSQL_DB_NAME:-}" && "$connected_db" != "$PGSQL_DB_NAME" ]]; then
    fail "Connected to '$connected_db', but PGSQL_DB_NAME is '$PGSQL_DB_NAME'."
  fi

  missing_tables="$(schema_gaps "$table_values")"
  missing_extensions="$(extension_gaps)"
  missing_indexes="$(index_gaps "$index_values")"
  [[ -z "$missing_tables" ]] \
    || fail "Schema is incomplete; missing tables: $(paste -sd, - <<<"$missing_tables")"
  [[ -z "$missing_extensions" ]] \
    || fail "Required extensions are missing: $(paste -sd, - <<<"$missing_extensions")"
  [[ -z "$missing_indexes" ]] \
    || fail "Canonical indexes are missing: $(paste -sd, - <<<"$missing_indexes")"

  active_connections="$(
    scalar_query "
      SELECT count(*)
      FROM pg_stat_activity
      WHERE datname = current_database()
        AND pid <> pg_backend_pid();
    "
  )"

  echo "Database health: OK"
  echo "  Database: $connected_db"
  echo "  PostgreSQL: $server_version"
  echo "  Transport: $([[ "$USE_DOCKER" == true ]] && echo docker || echo host)"
  echo "  Schema: ${#TABLES[@]} required tables present"
  echo "  Search indexes: ${#INDEXES[@]} required indexes present"
  echo "  Extensions: vector, postgis, pg_trgm"
  echo "  Database size: $(database_size)"
  echo "  Active connections: $active_connections"
  echo
  echo "Largest public relations (estimated rows, total bytes):"
  query -P pager=off -F $'\t' -At -c "
    SELECT
      c.relname,
      GREATEST(c.reltuples, 0)::bigint,
      pg_size_pretty(pg_total_relation_size(c.oid))
    FROM pg_class AS c
    JOIN pg_namespace AS n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public'
      AND c.relkind IN ('r', 'm', 'p')
    ORDER BY pg_total_relation_size(c.oid) DESC
    LIMIT 10;
  "
}

copy_archive_to_docker() {
  local archive="$1"
  local archive_name

  archive_name="$(basename -- "$archive")"
  archive_name="${archive_name//[^A-Za-z0-9_.-]/_}"
  DOCKER_ARCHIVE_PATH="/tmp/leobot-database-ops-$$-${RANDOM}-${archive_name}"
  docker cp "$archive" "$PG_CONTAINER_NAME:$DOCKER_ARCHIVE_PATH"
  docker exec -u root "$PG_CONTAINER_NAME" \
    chown postgres:postgres "$DOCKER_ARCHIVE_PATH"
  docker exec -u root "$PG_CONTAINER_NAME" \
    chmod 600 "$DOCKER_ARCHIVE_PATH"
}

remove_docker_archive() {
  [[ -n "$DOCKER_ARCHIVE_PATH" ]] || return 0
  docker exec -u root "$PG_CONTAINER_NAME" \
    rm -f -- "$DOCKER_ARCHIVE_PATH" >/dev/null
  DOCKER_ARCHIVE_PATH=""
}

archive_list() {
  local archive="$1"
  if [[ "$USE_DOCKER" == true ]]; then
    copy_archive_to_docker "$archive"
    if ! docker exec -u postgres "$PG_CONTAINER_NAME" \
        pg_restore --list "$DOCKER_ARCHIVE_PATH" >/dev/null; then
      remove_docker_archive
      return 1
    fi
    remove_docker_archive
  else
    require_command pg_restore
    pg_restore --list "$archive" >/dev/null
  fi
}

prune_backups() {
  local keep="$1"
  local directory="$2"
  local prefix="$3"
  local dump index=0

  mapfile -t dumps < <(
    find "$directory" -maxdepth 1 -type f -name "${prefix}-*.dump" \
      -printf '%T@ %p\n' | sort -rn | cut -d' ' -f2-
  )
  for dump in "${dumps[@]}"; do
    index=$((index + 1))
    if (( index > keep )); then
      rm -f -- "$dump" "$dump.sha256"
    fi
  done
}

create_backup() {
  local directory="$1"
  local prefix="$2"
  local connected_db server_major timestamp safe_db backup_name

  mkdir -p "$directory"
  chmod 700 "$directory"
  [[ -d "$directory" ]] || fail "Cannot create backup directory: $directory"

  connected_db="$(actual_database)"
  server_major="$(scalar_query "SHOW server_version_num;")"
  [[ "$server_major" =~ ^[0-9]+$ ]] \
    || fail "Could not determine PostgreSQL server version number."
  server_major=$((server_major / 10000))
  if [[ "$USE_DOCKER" != true ]]; then
    require_command pg_dump
  fi
  verify_client_major "$server_major"

  safe_db="${connected_db//[^A-Za-z0-9_.-]/_}"
  timestamp="$(date -u '+%Y%m%dT%H%M%SZ')"
  backup_name="${prefix}-${safe_db}-${timestamp}.dump"
  LAST_BACKUP_FILE="$directory/$backup_name"
  TEMP_BACKUP_FILE="${LAST_BACKUP_FILE}.tmp.$$"

  echo "Creating backup: $LAST_BACKUP_FILE"
  if [[ "$USE_DOCKER" == true ]]; then
    docker exec -u postgres "$PG_CONTAINER_NAME" pg_dump \
      --format=custom --compress=6 --no-owner --no-privileges \
      --dbname="$connected_db" >"$TEMP_BACKUP_FILE"
  else
    pg_dump --format=custom --compress=6 --no-owner --no-privileges \
      --file="$TEMP_BACKUP_FILE" --dbname="$DATABASE_URL"
  fi

  [[ -s "$TEMP_BACKUP_FILE" ]] || fail "Backup command produced an empty file."
  archive_list "$TEMP_BACKUP_FILE" \
    || fail "Generated backup failed pg_restore validation."
  mv -- "$TEMP_BACKUP_FILE" "$LAST_BACKUP_FILE"
  TEMP_BACKUP_FILE=""
  chmod 600 "$LAST_BACKUP_FILE"
  (
    cd "$directory"
    sha256sum "$backup_name" >"$backup_name.sha256"
  )
  chmod 600 "$LAST_BACKUP_FILE.sha256"
  echo "Backup verified: $LAST_BACKUP_FILE"
  echo "Checksum: $LAST_BACKUP_FILE.sha256"
}

verify_checksum() {
  local archive="$1"
  local checksum_file="${archive}.sha256"
  local archive_dir archive_name

  if [[ ! -f "$checksum_file" ]]; then
    warn "No SHA-256 sidecar found for $archive; archive contents will still be validated."
    return 0
  fi

  archive_dir="$(cd -- "$(dirname -- "$archive")" && pwd -P)"
  archive_name="$(basename -- "$archive")"
  (
    cd "$archive_dir"
    sha256sum -c "$(basename -- "$checksum_file")"
  ) || fail "Backup checksum verification failed."
}

restore_backup() {
  local archive="$1"
  local connected_db active_connections safety_dir

  [[ -f "$archive" ]] || fail "Backup file not found: $archive"
  [[ -r "$archive" ]] || fail "Backup file is not readable: $archive"

  connected_db="$(actual_database)"
  [[ "$RESTORE_CONFIRMATION" == "$connected_db" ]] \
    || fail "Restore confirmation '$RESTORE_CONFIRMATION' does not match connected database '$connected_db'."
  case "$connected_db" in
    postgres|template0|template1) fail "Refusing to restore a PostgreSQL system database." ;;
  esac

  verify_checksum "$archive"
  archive_list "$archive" || fail "Backup archive is not a valid PostgreSQL custom dump."

  active_connections="$(
    scalar_query "
      SELECT count(*)
      FROM pg_stat_activity
      WHERE datname = current_database()
        AND pid <> pg_backend_pid();
    "
  )"
  (( active_connections == 0 )) || fail \
    "Restore refused: $active_connections other database connection(s) are active. Stop LeoBot and Dagster, then retry."

  safety_dir="${BACKUP_DIR%/}/pre-restore"
  create_backup "$safety_dir" "pre-restore"
  prune_backups "$BACKUP_RETENTION" "$safety_dir" "pre-restore"

  active_connections="$(
    scalar_query "
      SELECT count(*)
      FROM pg_stat_activity
      WHERE datname = current_database()
        AND pid <> pg_backend_pid();
    "
  )"
  (( active_connections == 0 )) || fail \
    "Restore refused: $active_connections other database connection(s) are active. Stop LeoBot and Dagster, then retry."

  echo "Restoring $archive into $connected_db."
  if [[ "$USE_DOCKER" == true ]]; then
    copy_archive_to_docker "$archive"
    if ! docker exec -u postgres "$PG_CONTAINER_NAME" pg_restore \
        --exit-on-error --clean --if-exists --single-transaction \
        --no-owner --no-privileges \
        --dbname="$connected_db" "$DOCKER_ARCHIVE_PATH"; then
      remove_docker_archive
      return 1
    fi
    remove_docker_archive
  else
    require_command pg_restore
    pg_restore --exit-on-error --clean --if-exists --single-transaction \
      --no-owner --no-privileges --dbname="$DATABASE_URL" "$archive"
  fi

  echo "Restore completed. Running post-restore schema and data-size checks."
  check_database
}

case "$MODE" in
  check)
    check_database
    ;;
  backup)
    check_database
    create_backup "$BACKUP_DIR" "leobot"
    prune_backups "$BACKUP_RETENTION" "$BACKUP_DIR" "leobot"
    ;;
  restore)
    restore_backup "$RESTORE_FILE"
    ;;
esac
