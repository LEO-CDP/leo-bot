#!/usr/bin/env bash
# Starts the development environment, including PostgreSQL, optional Keycloak,
# seeded geo-place data, a Python virtual environment, and the FastAPI app.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ------------------------------------------------------------------------------
# LEO BOT — Improved Parallel Development Startup Script
# ------------------------------------------------------------------------------

# Colors for readable logs
GREEN="\033[1;32m"
YELLOW="\033[1;33m"
RED="\033[1;31m"
BLUE="\033[1;34m"
NC="\033[0m"

echo -e "${GREEN}🚀 Starting LEO BOT dev environment...${NC}"

SEED_DATA=false
RESET_DB=false
for arg in "$@"; do
  case "$arg" in
    --seed-data)
      SEED_DATA=true
      ;;
    --reset-db)
      RESET_DB=true
      ;;
    *)
      echo -e "${RED}❌ Unknown option: $arg${NC}"
      exit 1
      ;;
  esac
done

# ------------------------------------------------------------------------------
# STEP 0: Load .env configuration
# ------------------------------------------------------------------------------
if [ -f .env ]; then
  echo -e "${BLUE}📄 Loading configuration from .env...${NC}"
  # 'set -a' automatically exports variables defined in the source file
  set -a
  source .env
  set +a
else
  echo -e "${RED}⚠️  Warning: .env file not found. Using script defaults.${NC}"
fi

# ------------------------------------------------------------------------------
# Configuration (Defaults can be overridden by .env)
# ------------------------------------------------------------------------------
PGSQL_DB_PORT="${PGSQL_DB_PORT:-5433}"
PG_WAIT_MAX=30

# Keycloak Config
KEYCLOAK_ENABLED="${KEYCLOAK_ENABLED:-false}" # Default to false if missing
KEYCLOAK_REALM="${KEYCLOAK_REALM:-master}"
KEYCLOAK_URL="${KEYCLOAK_URL:-https://leoid.example.com}"
KEYCLOAK_HEALTHCHECK="${KEYCLOAK_URL}/realms/${KEYCLOAK_REALM}/.well-known/openid-configuration"

# App Config
VENV_PATH="env/bin/activate"
FASTAPI_APP="main_app:leobot"
FASTAPI_PORT="${FASTAPI_PORT:-8888}"
LOG_LEVEL="${LOG_LEVEL:-INFO}"
DAGSTER_WEB_PORT="${DAGSTER_WEB_PORT:-3000}"
DAGSTER_STARTUP_TIMEOUT="${DAGSTER_STARTUP_TIMEOUT:-60}"
if [[ ! "$DAGSTER_STARTUP_TIMEOUT" =~ ^[1-9][0-9]*$ ]]; then
  echo -e "${RED}❌ DAGSTER_STARTUP_TIMEOUT must be a positive integer.${NC}"
  exit 1
fi

# ------------------------------------------------------------------------------
# Function: wait for PostgreSQL
# ------------------------------------------------------------------------------
wait_for_postgres() {
  echo -e "${YELLOW}🔍 Checking PostgreSQL on port ${PGSQL_DB_PORT}...${NC}"

  if nc -z localhost "$PGSQL_DB_PORT" 2>/dev/null; then
    echo -e "${GREEN}✅ PostgreSQL already running.${NC}"
    PGSQL_ARGS=()
    if [[ "$RESET_DB" == true ]]; then
      PGSQL_ARGS+=(--reset-db)
    fi
    bash ./dockers/pgsql/start_pgsql_pgvector.sh "${PGSQL_ARGS[@]}"
    return 0
  fi

  echo -e "${YELLOW}⚙️  Starting PostgreSQL docker (pgvector)...${NC}"
  PGSQL_ARGS=()
  if [[ "$RESET_DB" == true ]]; then
    PGSQL_ARGS+=(--reset-db)
  fi
  bash ./dockers/pgsql/start_pgsql_pgvector.sh "${PGSQL_ARGS[@]}"

  for ((i=1; i<=PG_WAIT_MAX; i++)); do
    if nc -z localhost "$PGSQL_DB_PORT" 2>/dev/null; then
      echo -e "${GREEN}✅ PostgreSQL is now up (after ${i}s).${NC}"
      return 0
    fi
    sleep 1
  done

  echo -e "${RED}❌ PostgreSQL did not start after ${PG_WAIT_MAX} seconds.${NC}"
  exit 1
}

# ------------------------------------------------------------------------------
# Function: wait for Keycloak
# ------------------------------------------------------------------------------
wait_for_keycloak() {
  echo -e "${YELLOW}🔍 Checking Keycloak health at: ${KEYCLOAK_HEALTHCHECK}${NC}"

  # Quick check if already up
  HTTP_STATUS=$(curl -sk --connect-timeout 3 --max-time 5 -o /dev/null -w "%{http_code}" "$KEYCLOAK_HEALTHCHECK" || true)

  if [[ "$HTTP_STATUS" == "200" ]]; then
    echo -e "${GREEN}✅ Keycloak is healthy.${NC}"
    return 0
  fi

  echo -e "${YELLOW}⚙️  Starting Keycloak Docker...${NC}"
  bash ./dockers/keycloak/start_keycloak.sh

  # Wait loop
  for i in {1..40}; do
    HTTP_STATUS=$(curl -sk --connect-timeout 3 --max-time 5 -o /dev/null -w "%{http_code}" "$KEYCLOAK_HEALTHCHECK" || true)
    if [[ "$HTTP_STATUS" == "200" ]]; then
      echo -e "${GREEN}✅ Keycloak is now healthy (after ${i}s).${NC}"
      return 0
    fi
    sleep 1
  done

  echo -e "${RED}❌ Keycloak failed to respond after startup. Check docker logs.${NC}"
  exit 1
}

# ------------------------------------------------------------------------------
# Function: ensure Dagster
# ------------------------------------------------------------------------------
ensure_dagster() {
  echo -e "${YELLOW}🔍 Checking Dagster on port ${DAGSTER_WEB_PORT}...${NC}"

  HTTP_STATUS="$(
    curl --silent --output /dev/null --write-out '%{http_code}' \
      --connect-timeout 2 --max-time 3 \
      "http://127.0.0.1:${DAGSTER_WEB_PORT}/" || true
  )"
  if [[ "$HTTP_STATUS" =~ ^[1-5][0-9][0-9]$ ]]; then
    echo -e "${GREEN}✅ Dagster is already running.${NC}"
    return 0
  fi

  echo -e "${YELLOW}⚙️  Starting Dagster cluster...${NC}"
  local pid_dir="${DAGSTER_PID_DIR:-$SCRIPT_DIR/.dagster-pids}"
  local log_dir="${DAGSTER_LOG_DIR:-$SCRIPT_DIR/logs}"
  local manager_log="$log_dir/dagster-cluster-manager.log"
  local manager_pid_file="$pid_dir/dagster-cluster.pid"

  mkdir -p "$pid_dir" "$log_dir"
  nohup bash "$SCRIPT_DIR/start_dagster.sh" --cluster \
    </dev/null >>"$manager_log" 2>&1 &
  local manager_pid=$!
  printf '%s\n' "$manager_pid" >"$manager_pid_file"

  for ((i=1; i<=DAGSTER_STARTUP_TIMEOUT; i++)); do
    HTTP_STATUS="$(
      curl --silent --output /dev/null --write-out '%{http_code}' \
        --connect-timeout 1 --max-time 2 \
        "http://127.0.0.1:${DAGSTER_WEB_PORT}/" || true
    )"
    if [[ "$HTTP_STATUS" =~ ^[1-5][0-9][0-9]$ ]] \
        && kill -0 "$manager_pid" 2>/dev/null; then
      echo -e "${GREEN}✅ Dagster is now running at http://127.0.0.1:${DAGSTER_WEB_PORT}/.${NC}"
      return 0
    fi
    if ! kill -0 "$manager_pid" 2>/dev/null; then
      break
    fi
    sleep 1
  done

  echo -e "${RED}❌ Dagster failed to start within ${DAGSTER_STARTUP_TIMEOUT} seconds.${NC}"
  tail -n 40 "$manager_log" >&2 || true
  exit 1
}

# ------------------------------------------------------------------------------
# EXECUTION FLOW
# ------------------------------------------------------------------------------

# Update before applying SQL so startup uses the updated schema and indexes.
echo -e "${YELLOW}📦 Updating Git repository...${NC}"
git pull --quiet
echo -e "${GREEN}✅ Repository updated.${NC}"

# 1. Start Postgres (applies canonical schema and geo-place search indexes)
wait_for_postgres

if [[ "$SEED_DATA" == true ]]; then
  echo -e "${BLUE}🌱 --seed-data enabled. Loading sample places...${NC}"
  bash ./start-seeding-data.sh
fi

# 2. Start Keycloak (Only if enabled in .env)
if [[ "$KEYCLOAK_ENABLED" == "true" ]]; then
  echo -e "${BLUE}ℹ️  KEYCLOAK_ENABLED is true. Initializing Keycloak...${NC}"
  wait_for_keycloak
else
  echo -e "${BLUE}ℹ️  KEYCLOAK_ENABLED is '$KEYCLOAK_ENABLED'. Skipping Keycloak startup.${NC}"
fi

# 4. Activate Venv
if [[ ! -x "env/bin/python" ]]; then
  echo -e "${YELLOW}🐍 Virtual environment not found. Creating Python 3.12 environment...${NC}"
  if ! command -v python3.12 >/dev/null 2>&1; then
    echo -e "${RED}❌ Python 3.12 is required but python3.12 was not found.${NC}"
    exit 1
  fi
  python3.12 -m venv env
  env/bin/python -m pip install --upgrade pip
  env/bin/python -m pip install -r requirements.txt
elif [[ ! -f "$VENV_PATH" ]]; then
  echo -e "${RED}❌ Virtual environment is incomplete at env.${NC}"
  exit 1
fi

echo -e "${YELLOW}🐍 Activating Python virtual environment...${NC}"
source "$VENV_PATH"

PYTHON_MINOR="$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
if [[ "$PYTHON_MINOR" != "3.12" ]]; then
  echo -e "${RED}❌ Python 3.12 is required, but the active environment uses Python ${PYTHON_MINOR}.${NC}"
  exit 1
fi
echo -e "${GREEN}✅ Using Python ${PYTHON_MINOR}.${NC}"

# 5. Start Dagster (cluster mode, in the background)
ensure_dagster

# 6. Run FastAPI
echo -e "${YELLOW}⚡ Launching FastAPI (port ${FASTAPI_PORT})...${NC}"
echo -e "${BLUE}🪵 Application log level: ${LOG_LEVEL}${NC}"
UVICORN_ARGS=(
  "$FASTAPI_APP"
  --reload
  --host 0.0.0.0
  --port "$FASTAPI_PORT"
  --log-level "${LOG_LEVEL,,}"
)
if [[ -f .env ]]; then
  UVICORN_ARGS+=(--env-file .env)
fi
uvicorn "${UVICORN_ARGS[@]}"