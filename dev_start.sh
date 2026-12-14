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

LOG_DIR="${LEOBOT_LOG_DIR:-$SCRIPT_DIR/logs}"
LOG_RETENTION_DAYS="${LEOBOT_LOG_RETENTION_DAYS:-14}"
mkdir -p "$LOG_DIR"
umask 027

RUN_ID="$(date '+%Y-%m-%d_%H-%M-%S')"
DEV_LOG_FILE="$LOG_DIR/dev-start-$RUN_ID.log"
DEV_APP_LOG_FILE="$LOG_DIR/dev-leobot-$RUN_ID.log"
exec > >(tee -a "$DEV_LOG_FILE") 2>&1

ln -sfn "$DEV_LOG_FILE" "$LOG_DIR/dev-start.log"
ln -sfn "$DEV_APP_LOG_FILE" "$LOG_DIR/dev-leobot.log"

log() {
  local level="$1"
  shift
  printf '[%s] [%s] %s\n' "$(date '+%Y-%m-%dT%H:%M:%S%z')" "$level" "$*"
}

trap 'status=$?; log ERROR "Development startup failed unexpectedly (exit=$status)."; exit "$status"' ERR

log INFO "Starting LeoBot development environment run $RUN_ID."
log INFO "Lifecycle log: $DEV_LOG_FILE"
log INFO "Application log: $DEV_APP_LOG_FILE"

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
      log ERROR "Unknown option: $arg"
      exit 1
      ;;
  esac
done

# ------------------------------------------------------------------------------
# STEP 0: Load .env configuration
# ------------------------------------------------------------------------------
if [ -f .env ]; then
  log INFO "Loading configuration from $SCRIPT_DIR/.env."
  # 'set -a' automatically exports variables defined in the source file
  set -a
  source .env
  set +a
else
  log WARN ".env file not found at $SCRIPT_DIR/.env; using exported environment and script defaults."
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
FASTAPI_APP="leobot_apps.main_app:leobot"
FASTAPI_PORT="${FASTAPI_PORT:-8888}"
LOG_LEVEL="${LOG_LEVEL:-INFO}"
DAGSTER_WEB_PORT="${DAGSTER_WEB_PORT:-3000}"
DAGSTER_STARTUP_TIMEOUT="${DAGSTER_STARTUP_TIMEOUT:-60}"
export DAGSTER_HOME="${DAGSTER_HOME:-$SCRIPT_DIR/data_dagster}"
if [[ "$DAGSTER_HOME" != /* ]]; then
  DAGSTER_HOME="$SCRIPT_DIR/$DAGSTER_HOME"
  export DAGSTER_HOME
fi
DAGSTER_PID_DIR="${DAGSTER_PID_DIR:-$DAGSTER_HOME/pids}"
if [[ ! "$LOG_RETENTION_DAYS" =~ ^[1-9][0-9]*$ ]]; then
  log ERROR "LEOBOT_LOG_RETENTION_DAYS must be a positive integer."
  exit 1
fi
if [[ ! "$DAGSTER_STARTUP_TIMEOUT" =~ ^[1-9][0-9]*$ ]]; then
  log ERROR "DAGSTER_STARTUP_TIMEOUT must be a positive integer."
  exit 1
fi

# ------------------------------------------------------------------------------
# Function: wait for PostgreSQL
# ------------------------------------------------------------------------------
wait_for_postgres() {
  log INFO "Checking PostgreSQL on port ${PGSQL_DB_PORT}."

  if nc -z localhost "$PGSQL_DB_PORT" 2>/dev/null; then
    log INFO "PostgreSQL is already running."
    PGSQL_ARGS=()
    if [[ "$RESET_DB" == true ]]; then
      PGSQL_ARGS+=(--reset-db)
    fi
    bash ./dockers/pgsql/start_pgsql_pgvector.sh "${PGSQL_ARGS[@]}"
    return 0
  fi

  log INFO "Starting PostgreSQL with pgvector."
  PGSQL_ARGS=()
  if [[ "$RESET_DB" == true ]]; then
    PGSQL_ARGS+=(--reset-db)
  fi
  bash ./dockers/pgsql/start_pgsql_pgvector.sh "${PGSQL_ARGS[@]}"

  for ((i=1; i<=PG_WAIT_MAX; i++)); do
    if nc -z localhost "$PGSQL_DB_PORT" 2>/dev/null; then
      log INFO "PostgreSQL is ready (startup wait: ${i}s)."
      return 0
    fi
    sleep 1
  done

  log ERROR "PostgreSQL did not start within ${PG_WAIT_MAX}s."
  exit 1
}

# ------------------------------------------------------------------------------
# Function: wait for Keycloak
# ------------------------------------------------------------------------------
wait_for_keycloak() {
  log INFO "Checking Keycloak health at ${KEYCLOAK_HEALTHCHECK}."

  # Quick check if already up
  HTTP_STATUS=$(curl -sk --connect-timeout 3 --max-time 5 -o /dev/null -w "%{http_code}" "$KEYCLOAK_HEALTHCHECK" || true)

  if [[ "$HTTP_STATUS" == "200" ]]; then
    log INFO "Keycloak is healthy."
    return 0
  fi

  log INFO "Starting Keycloak container."
  bash ./dockers/keycloak/start_keycloak.sh

  # Wait loop
  for i in {1..40}; do
    HTTP_STATUS=$(curl -sk --connect-timeout 3 --max-time 5 -o /dev/null -w "%{http_code}" "$KEYCLOAK_HEALTHCHECK" || true)
    if [[ "$HTTP_STATUS" == "200" ]]; then
      log INFO "Keycloak is ready (startup wait: ${i}s)."
      return 0
    fi
    sleep 1
  done

  log ERROR "Keycloak did not become healthy. Check the Keycloak container logs."
  exit 1
}

# ------------------------------------------------------------------------------
# Function: ensure Dagster
# ------------------------------------------------------------------------------
ensure_dagster() {
  log INFO "Checking Dagster on port ${DAGSTER_WEB_PORT}."

  HTTP_STATUS="$(
    curl --silent --output /dev/null --write-out '%{http_code}' \
      --connect-timeout 2 --max-time 3 \
      "http://127.0.0.1:${DAGSTER_WEB_PORT}/" || true
  )"
  if [[ "$HTTP_STATUS" =~ ^[1-5][0-9][0-9]$ ]]; then
    log INFO "Dagster is already running."
    return 0
  fi

  log INFO "Starting Dagster cluster."
  local pid_dir="$DAGSTER_PID_DIR"
  local log_dir="${DAGSTER_LOG_DIR:-$SCRIPT_DIR/logs}"
  local manager_log="$log_dir/dagster-cluster-manager-$RUN_ID.log"
  local manager_pid_file="$pid_dir/dagster-cluster.pid"

  mkdir -p "$pid_dir" "$log_dir"
  ln -sfn "$manager_log" "$log_dir/dagster-cluster-manager.log"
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
      log INFO "Dagster is ready at http://127.0.0.1:${DAGSTER_WEB_PORT}/ (PID: $manager_pid)."
      return 0
    fi
    if ! kill -0 "$manager_pid" 2>/dev/null; then
      break
    fi
    sleep 1
  done

  log ERROR "Dagster did not become ready within ${DAGSTER_STARTUP_TIMEOUT}s."
  tail -n 40 "$manager_log" >&2 || true
  exit 1
}

# ------------------------------------------------------------------------------
# EXECUTION FLOW
# ------------------------------------------------------------------------------

# Update before applying SQL so startup uses the updated schema and indexes.
log INFO "Updating Git repository."
if ! git pull --quiet; then
  log ERROR "Git pull failed."
  exit 1
fi
log INFO "Repository updated."
find "$LOG_DIR" -type f -mtime "+$LOG_RETENTION_DAYS" \
  \( -name 'dev-start-*.log' -o -name 'dev-leobot-*.log' -o \
     -name 'dagster-cluster-manager-*.log' \) \
  -delete 2>/dev/null || true

# 1. Start Postgres (applies canonical schema and geo-place search indexes)
wait_for_postgres

if [[ "$SEED_DATA" == true ]]; then
  log INFO "--seed-data enabled. Loading sample places."
  bash ./start-seeding-data.sh
fi

# 2. Start Keycloak (Only if enabled in .env)
if [[ "$KEYCLOAK_ENABLED" == "true" ]]; then
  log INFO "KEYCLOAK_ENABLED is true. Initializing Keycloak."
  wait_for_keycloak
else
  log INFO "KEYCLOAK_ENABLED is '$KEYCLOAK_ENABLED'; skipping Keycloak startup."
fi

# 4. Activate Venv
if [[ ! -x "env/bin/python" ]]; then
  log INFO "Python virtual environment not found. Creating Python 3.12 environment."
  if ! command -v python3.12 >/dev/null 2>&1; then
    log ERROR "Python 3.12 is required but python3.12 was not found."
    exit 1
  fi
  python3.12 -m venv env
  env/bin/python -m pip install --upgrade pip
  env/bin/python -m pip install -r "$SCRIPT_DIR/requirements-dev.txt"
elif [[ ! -f "$VENV_PATH" ]]; then
  log ERROR "Virtual environment is incomplete at $SCRIPT_DIR/env."
  exit 1
fi

log INFO "Activating Python virtual environment."
source "$VENV_PATH"

PYTHON_MINOR="$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
if [[ "$PYTHON_MINOR" != "3.12" ]]; then
  log ERROR "Python 3.12 is required, but the active environment uses Python ${PYTHON_MINOR}."
  exit 1
fi
log INFO "Using Python ${PYTHON_MINOR}."

# 5. Precompile admin Handlebars templates before starting web processes.
log INFO "Precompiling admin dashboard templates."
if ! python "$SCRIPT_DIR/scripts/precompile_admin_templates.py"; then
  log ERROR "Failed to precompile admin dashboard templates."
  exit 1
fi

# 5. Start Dagster (cluster mode, in the background)
ensure_dagster

# 6. Run FastAPI
log INFO "Launching FastAPI on port ${FASTAPI_PORT}."
log INFO "Application log level: ${LOG_LEVEL}"
log INFO "Application output: $DEV_APP_LOG_FILE"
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
uvicorn "${UVICORN_ARGS[@]}" 2>&1 | tee -a "$DEV_APP_LOG_FILE"