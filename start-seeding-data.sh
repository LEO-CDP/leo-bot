#!/usr/bin/env bash
# Applies the canonical database schema and seeds geo-place data, with optional
# destructive database clearing or recreation when explicitly confirmed.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$SCRIPT_DIR"
cd "$PROJECT_ROOT"

VENV_ACTIVATE="$PROJECT_ROOT/env/bin/activate"
if [[ ! -f "$VENV_ACTIVATE" || ! -x "$PROJECT_ROOT/env/bin/python" ]]; then
  echo "❌ Python virtual environment not found at $PROJECT_ROOT/env." >&2
  echo "Create it with ./start_app.sh before running this script." >&2
  exit 1
fi
# shellcheck disable=SC1090
source "$VENV_ACTIVATE"

ENV_FILE="$PROJECT_ROOT/.env"
SCHEMA_FILE="$PROJECT_ROOT/sql_scripts/leo360_schema.sql"
CLEAR_DATA_FILE="$PROJECT_ROOT/sql_scripts/clear_all_data.sql"
SEED_FILE="$PROJECT_ROOT/sql_scripts/sample_places.sql"
REAL_ESTATE_SEED_FILE="$PROJECT_ROOT/data_seeding/real_estate_seed_all_tables.sql"
APP_ROLE_SQL_FILE="$PROJECT_ROOT/sql_scripts/leo360_app_role.sql"
PG_CONTAINER_NAME="${PG_CONTAINER_NAME:-pgsql18_vector}"

usage() {
  cat <<'USAGE'
Usage:
  ./start-seeding-data.sh
  ./start-seeding-data.sh --clear-all yes
  ./start-seeding-data.sh --drop-db-and-start-new yes
  ./start-seeding-data.sh --demo-real-estate
  ./start-seeding-data.sh --drop-db-and-start-new yes --demo-real-estate

The destructive options are mutually exclusive and require the literal "yes".
--demo-real-estate additionally seeds data_seeding/real_estate_seed_all_tables.sql.
USAGE
}

CLEAR_ALL=false
DROP_DB_AND_START_NEW=false
DEMO_REAL_ESTATE=false
while (($#)); do
  case "$1" in
    --clear-all)
      if [[ "${2:-}" != "yes" ]]; then
        echo "❌ --clear-all requires the explicit confirmation: yes" >&2
        usage >&2
        exit 2
      fi
      CLEAR_ALL=true
      shift 2
      ;;
    --drop-db-and-start-new)
      if [[ "${2:-}" != "yes" ]]; then
        echo "❌ --drop-db-and-start-new requires the explicit confirmation: yes" >&2
        usage >&2
        exit 2
      fi
      DROP_DB_AND_START_NEW=true
      shift 2
      ;;
    --demo-real-estate)
      DEMO_REAL_ESTATE=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "❌ Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ "$CLEAR_ALL" == true && "$DROP_DB_AND_START_NEW" == true ]]; then
  echo "❌ Choose either --clear-all or --drop-db-and-start-new, not both." >&2
  exit 2
fi

if [[ ! -f "$ENV_FILE" ]]; then
  echo "❌ Environment file not found: $ENV_FILE" >&2
  exit 1
fi
set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

DATABASE_NAME="${PGSQL_DB_NAME:-leo360}"
DATABASE_URL="${PGSQL_DB_URL:-}"
if [[ -z "$DATABASE_URL" ]]; then
  echo "❌ PGSQL_DB_URL must be configured in $ENV_FILE" >&2
  exit 1
fi
if [[ "$DROP_DB_AND_START_NEW" == true && "$DATABASE_NAME" != "leo360" ]]; then
  echo "❌ --drop-db-and-start-new only operates on the leo360 database." >&2
  exit 2
fi
for sql_file in "$SCHEMA_FILE" "$SEED_FILE"; do
  if [[ ! -f "$sql_file" ]]; then
    echo "❌ Required SQL file not found: $sql_file" >&2
    exit 1
  fi
done
if [[ "$DEMO_REAL_ESTATE" == true && ! -f "$REAL_ESTATE_SEED_FILE" ]]; then
  echo "❌ Real-estate demo seed file not found: $REAL_ESTATE_SEED_FILE" >&2
  echo "Generate it with: env/bin/python data_seeding/gen_real_estate.py" >&2
  exit 1
fi
if [[ "$CLEAR_ALL" == true && ! -f "$CLEAR_DATA_FILE" ]]; then
  echo "❌ Clear-data SQL file not found: $CLEAR_DATA_FILE" >&2
  exit 1
fi

database_name_from_url() {
  python - "$DATABASE_URL" <<'PY'
from urllib.parse import parse_qs, unquote, urlsplit
import sys

url = urlsplit(sys.argv[1])
if url.scheme not in {"postgres", "postgresql"}:
    raise SystemExit("PGSQL_DB_URL must be a PostgreSQL URI.")

database_name = unquote(url.path.lstrip("/"))
if not database_name:
    database_name = parse_qs(url.query).get("dbname", [""])[0]
print(database_name)
PY
}

URL_DATABASE_NAME=""
if ! URL_DATABASE_NAME="$(database_name_from_url)"; then
  echo "❌ Could not determine the database name from PGSQL_DB_URL." >&2
  exit 1
fi
if [[ -n "$URL_DATABASE_NAME" && "$URL_DATABASE_NAME" != "$DATABASE_NAME" ]]; then
  echo "❌ PGSQL_DB_NAME='$DATABASE_NAME' does not match the database in PGSQL_DB_URL ('$URL_DATABASE_NAME')." >&2
  exit 1
fi

APP_ROLE_ENABLED=false
if [[ "${LEOBOT_DEV_MODE:-false}" != "true" \
      || -n "${LEOBOT_DB_APP_ROLE:-}" || -n "${LEOBOT_DB_APP_PASSWORD:-}" ]]; then
  APP_ROLE_ENABLED=true
  if [[ -z "${LEOBOT_DB_APP_ROLE:-}" || -z "${LEOBOT_DB_APP_PASSWORD:-}" ]]; then
    echo "❌ LEOBOT_DB_APP_ROLE and LEOBOT_DB_APP_PASSWORD must both be configured." >&2
    exit 1
  fi
  if [[ ! -f "$APP_ROLE_SQL_FILE" ]]; then
    echo "❌ Application-role SQL file not found: $APP_ROLE_SQL_FILE" >&2
    exit 1
  fi
fi

admin_database_url() {
  python - "$DATABASE_URL" <<'PY'
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import sys

url = urlsplit(sys.argv[1])
if url.scheme not in {"postgres", "postgresql"}:
    raise SystemExit("PGSQL_DB_URL must be a PostgreSQL URI to drop the database.")

query = [(key, value) for key, value in parse_qsl(url.query) if key.lower() != "dbname"]
print(urlunsplit(url._replace(path="/postgres", query=urlencode(query))))
PY
}

USE_HOST_PSQL=false
ADMIN_DATABASE_URL=""
DOCKER_AVAILABLE=false
if command -v docker >/dev/null 2>&1 \
  && docker ps --format '{{.Names}}' | grep -qx "$PG_CONTAINER_NAME"; then
  DOCKER_AVAILABLE=true
fi

if [[ "$DROP_DB_AND_START_NEW" == true ]]; then
  if command -v psql >/dev/null 2>&1 \
    && command -v dropdb >/dev/null 2>&1 \
    && command -v createdb >/dev/null 2>&1; then
    if ADMIN_DATABASE_URL="$(admin_database_url)" \
      && psql "$ADMIN_DATABASE_URL" -v ON_ERROR_STOP=1 -Atc "SELECT 1" >/dev/null 2>&1; then
      USE_HOST_PSQL=true
    elif [[ "$DOCKER_AVAILABLE" != true ]]; then
      echo "❌ Cannot connect to the PostgreSQL maintenance database; refusing to reset another server." >&2
      exit 1
    fi
  elif [[ "$DOCKER_AVAILABLE" != true ]]; then
    echo "❌ dropdb and createdb, or a running PostgreSQL Docker container, are required for the reset." >&2
    exit 1
  fi
elif [[ "$CLEAR_ALL" == true ]]; then
  if command -v psql >/dev/null 2>&1; then
    if ! psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -Atc "SELECT 1" >/dev/null 2>&1; then
      echo "❌ Cannot connect through PGSQL_DB_URL; refusing to clear a different Docker database." >&2
      exit 1
    fi
    USE_HOST_PSQL=true
  elif [[ "$DOCKER_AVAILABLE" != true ]]; then
    echo "❌ No host PostgreSQL client or running Docker container found for clearing data." >&2
    exit 1
  fi
elif [[ "$DROP_DB_AND_START_NEW" != true ]] && command -v psql >/dev/null 2>&1 \
  && psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -Atc "SELECT 1" >/dev/null 2>&1; then
  USE_HOST_PSQL=true
fi

if [[ "$USE_HOST_PSQL" != true && "$DOCKER_AVAILABLE" != true ]]; then
  echo "❌ Neither a usable psql connection nor a running PostgreSQL Docker container was found." >&2
  exit 1
fi

run_query() {
  if [[ "$USE_HOST_PSQL" == true ]]; then
    psql "$DATABASE_URL" -v ON_ERROR_STOP=1 "$@"
  else
    docker exec -i -u postgres "$PG_CONTAINER_NAME" \
      psql -v ON_ERROR_STOP=1 -d "$DATABASE_NAME" "$@"
  fi
}

apply_sql_file() {
  local sql_file=$1
  if [[ "$USE_HOST_PSQL" == true ]]; then
    psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$sql_file"
  else
    docker exec -i -u postgres "$PG_CONTAINER_NAME" \
      psql -v ON_ERROR_STOP=1 -d "$DATABASE_NAME" < "$sql_file"
  fi
}

if [[ "$DROP_DB_AND_START_NEW" == true ]]; then
  echo "⚠️ Dropping and recreating database '$DATABASE_NAME'..."
  if [[ "$USE_HOST_PSQL" == true ]]; then
    dropdb --if-exists --force --maintenance-db="$ADMIN_DATABASE_URL" "$DATABASE_NAME"
    createdb --maintenance-db="$ADMIN_DATABASE_URL" "$DATABASE_NAME"
  else
    docker exec -u postgres "$PG_CONTAINER_NAME" \
      dropdb --if-exists --force "$DATABASE_NAME"
    docker exec -u postgres "$PG_CONTAINER_NAME" createdb "$DATABASE_NAME"
  fi
fi

ACTUAL_DATABASE="$(run_query -Atc "SELECT current_database();")"
if [[ "$ACTUAL_DATABASE" != "$DATABASE_NAME" ]]; then
  echo "❌ Connected to database '$ACTUAL_DATABASE'; expected '$DATABASE_NAME'." >&2
  exit 1
fi
echo "✅ Connected to database '$DATABASE_NAME'."

echo "🔧 Applying canonical schema from $SCHEMA_FILE..."
apply_sql_file "$SCHEMA_FILE"

if [[ "$(run_query -Atc "SELECT to_regclass('public.geo_places');")" != "geo_places" ]]; then
  echo "❌ Canonical schema did not create public.geo_places." >&2
  exit 1
fi
if [[ "$(run_query -Atc "SELECT to_regclass('public.legal_entities');")" != "legal_entities" ]]; then
  echo "❌ Canonical schema did not create public.legal_entities." >&2
  exit 1
fi

if [[ "$APP_ROLE_ENABLED" == true ]]; then
  echo "🔐 Configuring application database role..."
  if [[ "$USE_HOST_PSQL" == true ]]; then
    psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -v DBNAME="$DATABASE_NAME" -f "$APP_ROLE_SQL_FILE"
  else
    docker exec -i \
      -e LEOBOT_DB_APP_ROLE \
      -e LEOBOT_DB_APP_PASSWORD \
      -u postgres "$PG_CONTAINER_NAME" \
      psql -X -v ON_ERROR_STOP=1 -v DBNAME="$DATABASE_NAME" -d "$DATABASE_NAME" < "$APP_ROLE_SQL_FILE"
  fi
fi

if [[ "$CLEAR_ALL" == true ]]; then
  echo "⚠️ Clearing all table data and restarting owned sequences..."
  apply_sql_file "$CLEAR_DATA_FILE"
fi

echo "🌱 Seeding places from $SEED_FILE..."
apply_sql_file "$SEED_FILE"
echo "✅ Seed data applied successfully."

if [[ "$DEMO_REAL_ESTATE" == true ]]; then
  REAL_ESTATE_TENANT_ID="${LEO_DEFAULT_TENANT_ID:-enterprise_demo}"
  if [[ ! "$REAL_ESTATE_TENANT_ID" =~ ^[A-Za-z0-9_-]{1,50}$ ]]; then
    echo "❌ Invalid LEO_DEFAULT_TENANT_ID for real-estate seed: $REAL_ESTATE_TENANT_ID" >&2
    exit 1
  fi
  GENERATED_TENANT_ID="$(sed -n 's/^-- Tenant: //p' "$REAL_ESTATE_SEED_FILE" | head -n 1)"
  if [[ "$GENERATED_TENANT_ID" != "$REAL_ESTATE_TENANT_ID" ]]; then
    echo "❌ Real-estate seed file tenant '$GENERATED_TENANT_ID' does not match LEO_DEFAULT_TENANT_ID '$REAL_ESTATE_TENANT_ID'." >&2
    echo "Regenerate with: LEO_DEFAULT_TENANT_ID=$REAL_ESTATE_TENANT_ID env/bin/python data_seeding/gen_real_estate.py" >&2
    exit 1
  fi
  echo "🏙️  Seeding real-estate Demo 1–3 data from $REAL_ESTATE_SEED_FILE..."
  apply_sql_file "$REAL_ESTATE_SEED_FILE"
  EMBEDDING_SEED_SCRIPT="$PROJECT_ROOT/data_seeding/embed_real_estate_seed.py"
  if [[ -f "$EMBEDDING_SEED_SCRIPT" ]]; then
    echo "🧠 Generating semantic embeddings for seeded knowledge..."
    python -m data_seeding.embed_real_estate_seed \
      --tenant "$REAL_ESTATE_TENANT_ID"
  fi

  REAL_ESTATE_READY="$(run_query -Atc "
    SET app.tenant_id = '$REAL_ESTATE_TENANT_ID';
    SELECT
      (SELECT count(*) FROM legal_entities WHERE tenant_id = '$REAL_ESTATE_TENANT_ID') >= 1
      AND (SELECT count(*) FROM investment_opportunities WHERE tenant_id = '$REAL_ESTATE_TENANT_ID') >= 1
      AND (SELECT count(*) FROM executive_briefs WHERE tenant_id = '$REAL_ESTATE_TENANT_ID') >= 1
      AND (SELECT count(*) FROM public_real_estate_projects WHERE tenant_id = '$REAL_ESTATE_TENANT_ID') >= 1
      AND (SELECT count(*) FROM sales_leads WHERE tenant_id = '$REAL_ESTATE_TENANT_ID') >= 1;
  " | tail -n 1)"
  if [[ "$REAL_ESTATE_READY" != "t" ]]; then
    echo "❌ Real-estate seed validation failed for tenant '$REAL_ESTATE_TENANT_ID'." >&2
    exit 1
  fi
  DEMO_LOGIN_USERS_READY="$(run_query -Atc "
    SELECT (count(*) = 12)::int
    FROM system_users
    WHERE tenant_id = '$REAL_ESTATE_TENANT_ID'
      AND auth_provider = 'local'
      AND is_active = TRUE
      AND user_login IN (
        'superadmin', 'ceo', 'director', 'sales', 'marketing', 'hr',
        'security', 'finance', 'accounting', 'legal', 'office', 'partner'
      );
  " | tail -n 1)"
  if [[ "$DEMO_LOGIN_USERS_READY" != "1" ]]; then
    echo "❌ Demo dashboard login validation failed for tenant '$REAL_ESTATE_TENANT_ID'." >&2
    exit 1
  fi
  echo "✅ Real-estate demo seed applied and validated."
  echo "🔐 Demo logins: superadmin / ceo / director / sales / marketing / hr /"
  echo "   security / finance / accounting / legal / office / partner"
  echo "   Shared demo password: Leo@2026"
fi
