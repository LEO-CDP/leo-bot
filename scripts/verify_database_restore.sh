#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"

usage() {
  cat <<'USAGE'
Usage:
  LEOBOT_RECOVERY_ADMIN_URL=<postgresql-admin-url> \
    ./scripts/verify_database_restore.sh <backup.dump> [verification-db-name]

Restores a verified archive into a temporary database, runs schema/data checks,
records elapsed RTO, and drops only that generated verification database.
USAGE
}

BACKUP_FILE="${1:-}"
TARGET_DB="${2:-leobot_restore_verify_$(date +%s)_$$}"

[[ -n "$BACKUP_FILE" ]] || {
  usage >&2
  exit 2
}
[[ -f "$BACKUP_FILE" ]] || {
  echo "Backup file not found: $BACKUP_FILE" >&2
  exit 1
}
[[ "$TARGET_DB" =~ ^[a-z][a-z0-9_]{0,62}$ ]] || {
  echo "Unsafe verification database name: $TARGET_DB" >&2
  exit 2
}
ADMIN_URL="${LEOBOT_RECOVERY_ADMIN_URL:-}"
[[ -n "$ADMIN_URL" ]] || {
  echo "LEOBOT_RECOVERY_ADMIN_URL is required for isolated recovery." >&2
  exit 1
}
for command in python psql createdb dropdb sha256sum; do
  command -v "$command" >/dev/null 2>&1 || {
    echo "Required command not found: $command" >&2
    exit 1
  }
done

CHECKSUM_FILE="$BACKUP_FILE.sha256"
[[ -f "$CHECKSUM_FILE" ]] || {
  echo "Checksum sidecar not found: $CHECKSUM_FILE" >&2
  exit 1
}
(cd "$(dirname -- "$BACKUP_FILE")" && sha256sum -c "$(basename -- "$CHECKSUM_FILE")")
PG_CONTAINER_NAME="${PG_CONTAINER_NAME:-pgsql18_vector}"
CONTAINER_ARCHIVE=""
RESTORE_IN_DOCKER=false
RECOVERY_TRANSPORT="${LEOBOT_RECOVERY_TRANSPORT:-auto}"
if [[ "$RECOVERY_TRANSPORT" == "auto" ]] \
  && command -v docker >/dev/null 2>&1 \
  && docker ps --format '{{.Names}}' | grep -qx "$PG_CONTAINER_NAME"; then
  CONTAINER_ARCHIVE="/tmp/leobot-restore-$(date +%s)-$$.dump"
  docker cp "$BACKUP_FILE" "$PG_CONTAINER_NAME:$CONTAINER_ARCHIVE"
  docker exec -u root "$PG_CONTAINER_NAME" \
    chown postgres:postgres "$CONTAINER_ARCHIVE"
  docker exec -u postgres "$PG_CONTAINER_NAME" \
    pg_restore --list "$CONTAINER_ARCHIVE" >/dev/null
  RESTORE_IN_DOCKER=true
else
  [[ "$RECOVERY_TRANSPORT" != "docker" ]] \
    || {
      echo "Docker recovery transport was requested but no PostgreSQL container is running." >&2
      exit 1
    }
  command -v pg_restore >/dev/null 2>&1 || {
    echo "pg_restore is not available and no PostgreSQL container is running." >&2
    exit 1
  }
  pg_restore --list "$BACKUP_FILE" >/dev/null
fi

readarray -t URLS < <(
  python - "$ADMIN_URL" "$TARGET_DB" <<'PY'
from urllib.parse import urlsplit, urlunsplit
import sys

url = urlsplit(sys.argv[1])
if url.scheme not in {"postgres", "postgresql"} or not url.path.lstrip("/"):
    raise SystemExit("LEOBOT_RECOVERY_ADMIN_URL must be a PostgreSQL URL.")
print(urlunsplit(url._replace(path="/postgres")))
print(urlunsplit(url._replace(path="/" + sys.argv[2])))
PY
)
MAINTENANCE_URL="${URLS[0]}"
TARGET_URL="${URLS[1]}"

cleanup() {
  if [[ "$RESTORE_IN_DOCKER" == true ]]; then
    docker exec -u root "$PG_CONTAINER_NAME" \
      rm -f "$CONTAINER_ARCHIVE" >/dev/null 2>&1 || true
  fi
  dropdb --if-exists --force --maintenance-db="$MAINTENANCE_URL" "$TARGET_DB" \
    >/dev/null 2>&1 || true
}
trap cleanup EXIT

START_SECONDS="$(date +%s)"
createdb --maintenance-db="$MAINTENANCE_URL" "$TARGET_DB"
if [[ "$RESTORE_IN_DOCKER" == true ]]; then
  docker exec -u postgres "$PG_CONTAINER_NAME" pg_restore \
    --exit-on-error \
    --single-transaction \
    --no-owner \
    --no-privileges \
    --dbname="$TARGET_DB" \
    "$CONTAINER_ARCHIVE"
else
  pg_restore \
    --exit-on-error \
    --single-transaction \
    --no-owner \
    --no-privileges \
    --dbname="$TARGET_URL" \
    "$BACKUP_FILE"
fi

psql "$TARGET_URL" -X -v ON_ERROR_STOP=1 -Atc "
  SELECT
    current_database(),
    to_regclass('public.legal_entities') IS NOT NULL,
    to_regclass('public.chat_messages') IS NOT NULL,
    to_regclass('public.knowledge_sources') IS NOT NULL,
    to_regclass('public.knowledge_chunks') IS NOT NULL,
    (
      SELECT count(*)
      FROM pg_policies
      WHERE schemaname = 'public'
        AND policyname = 'tenant_isolation'
    ) >= 1;
" | awk -F'|' '{
  if ($1 == "" || $2 != "t" || $3 != "t" || $4 != "t" ||
      $5 != "t" || $6 != "t") exit 1;
}'

ELAPSED="$(( $(date +%s) - START_SECONDS ))"
echo "Recovery verification completed in ${ELAPSED}s for database '$TARGET_DB'."
printf '{"rto_seconds":%d,"backup":"%s","database":"%s"}\n' \
  "$ELAPSED" "$(basename -- "$BACKUP_FILE")" "$TARGET_DB"
