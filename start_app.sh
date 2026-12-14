#!/usr/bin/env bash
# Starts PostgreSQL, Dagster, and the LeoBot FastAPI application as managed
# background services, with optional database reset or data seeding.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

APP_NAME="leobot"
APP_MODULE="leobot_apps.main_app:leobot"
VENV_PATH="$SCRIPT_DIR/env"
HOST="${LEOBOT_HOST:-0.0.0.0}"
PORT="${LEOBOT_PORT:-8888}"
SEED_DATA=false
RESET_DB=false
REQUESTED_WORKERS=""

usage() {
  cat <<'USAGE'
Usage:
  ./start_app.sh [--seed-data] [--reset-db] [--workers <count|auto>]

Options:
  --seed-data              Seed place data after PostgreSQL initialization.
  --reset-db               Destructively reset the PostgreSQL application DB.
  --workers <count|auto>   Uvicorn worker count. Defaults to
                           UVICORN_WORKERS, or "auto" when unset.
USAGE
}

while (($#)); do
  case "$1" in
    --seed-data)
      SEED_DATA=true
      shift
      ;;
    --reset-db)
      RESET_DB=true
      shift
      ;;
    --workers)
      [[ -n "${2:-}" ]] || {
        echo "--workers requires a positive integer or 'auto'." >&2
        exit 2
      }
      REQUESTED_WORKERS="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

ENV_FILE="${LEO_ENV_FILE:-$SCRIPT_DIR/.env}"
if [[ -f "$ENV_FILE" ]]; then
  echo "Loading configuration from $ENV_FILE."
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
else
  echo "Environment file not found at $ENV_FILE; using exported environment variables."
fi

HOST="${LEOBOT_HOST:-$HOST}"
PORT="${LEOBOT_PORT:-$PORT}"
WORKERS="${REQUESTED_WORKERS:-${UVICORN_WORKERS:-auto}}"
MAX_AUTO_WORKERS="${UVICORN_MAX_WORKERS:-8}"
GRACEFUL_SHUTDOWN_TIMEOUT="${UVICORN_GRACEFUL_SHUTDOWN_TIMEOUT:-10}"
LOG_DIR="${LEOBOT_LOG_DIR:-$SCRIPT_DIR/logs}"
export DAGSTER_HOME="${DAGSTER_HOME:-$SCRIPT_DIR/data_dagster}"
if [[ "$DAGSTER_HOME" != /* ]]; then
  DAGSTER_HOME="$SCRIPT_DIR/$DAGSTER_HOME"
  export DAGSTER_HOME
fi
DAGSTER_PID_DIR="${DAGSTER_PID_DIR:-$DAGSTER_HOME/pids}"
PID_DIR="${LEOBOT_PID_DIR:-$DAGSTER_PID_DIR}"
DAGSTER_WEB_PORT="${DAGSTER_WEB_PORT:-3000}"
DAGSTER_STARTUP_TIMEOUT="${DAGSTER_STARTUP_TIMEOUT:-60}"
APP_STARTUP_TIMEOUT="${LEOBOT_STARTUP_TIMEOUT:-60}"
LOG_RETENTION_DAYS="${LEOBOT_LOG_RETENTION_DAYS:-14}"
APP_PID_FILE="$PID_DIR/chatbot.pid"
DAGSTER_MANAGER_PID_FILE="$PID_DIR/dagster-cluster.pid"

mkdir -p "$DAGSTER_HOME" "$LOG_DIR" "$PID_DIR" "$DAGSTER_PID_DIR"
umask 027
if [[ "${LEOBOT_CLEAR_LOGS_ON_START:-false}" == "true" ]]; then
  find "$LOG_DIR" -mindepth 1 -maxdepth 1 -type f -delete
fi

RUN_ID="$(date '+%Y-%m-%d_%H-%M-%S')"
START_LOG_FILE="$LOG_DIR/start-$RUN_ID.log"
DAGSTER_MANAGER_LOG="$LOG_DIR/dagster-cluster-manager-$RUN_ID.log"
APP_LOG_FILE="$LOG_DIR/${APP_NAME}-${RUN_ID}.log"

exec > >(tee -a "$START_LOG_FILE") 2>&1

log() {
  local level="$1"
  shift
  printf '[%s] [%s] %s\n' "$(date '+%Y-%m-%dT%H:%M:%S%z')" "$level" "$*"
}

trap 'status=$?; log ERROR "LeoBot start run failed unexpectedly (exit=$status)."; exit "$status"' ERR

log INFO "Starting LeoBot lifecycle run $RUN_ID."
log INFO "Lifecycle log: $START_LOG_FILE"
log INFO "Chatbot log: $APP_LOG_FILE"
log INFO "Dagster manager log: $DAGSTER_MANAGER_LOG"
ln -sfn "$START_LOG_FILE" "$LOG_DIR/start.log"
ln -sfn "$APP_LOG_FILE" "$LOG_DIR/leobot.log"

if [[ ! "$LOG_RETENTION_DAYS" =~ ^[1-9][0-9]*$ ]]; then
  log ERROR "LEOBOT_LOG_RETENTION_DAYS must be a positive integer."
  exit 1
fi

if [[ ! "$DAGSTER_STARTUP_TIMEOUT" =~ ^[1-9][0-9]*$ ]]; then
  log ERROR "DAGSTER_STARTUP_TIMEOUT must be a positive integer."
  exit 1
fi
if [[ ! "$APP_STARTUP_TIMEOUT" =~ ^[1-9][0-9]*$ ]]; then
  log ERROR "LEOBOT_STARTUP_TIMEOUT must be a positive integer."
  exit 1
fi
if [[ ! "$MAX_AUTO_WORKERS" =~ ^[1-9][0-9]*$ ]]; then
  log ERROR "UVICORN_MAX_WORKERS must be a positive integer."
  exit 1
fi
if [[ ! "$GRACEFUL_SHUTDOWN_TIMEOUT" =~ ^[1-9][0-9]*$ ]]; then
  log ERROR "UVICORN_GRACEFUL_SHUTDOWN_TIMEOUT must be a positive integer."
  exit 1
fi

resolve_workers() {
  local requested="$1"
  local cpu_count

  if [[ "$requested" == "auto" ]]; then
    cpu_count="$(getconf _NPROCESSORS_ONLN 2>/dev/null || nproc 2>/dev/null || echo 2)"
    if [[ ! "$cpu_count" =~ ^[1-9][0-9]*$ ]]; then
      cpu_count=2
    fi
    if (( cpu_count > MAX_AUTO_WORKERS )); then
      printf '%s\n' "$MAX_AUTO_WORKERS"
    else
      printf '%s\n' "$cpu_count"
    fi
    return 0
  fi

  [[ "$requested" =~ ^[1-9][0-9]*$ ]] \
    || {
      echo "ERROR: UVICORN_WORKERS/--workers must be a positive integer or 'auto'." >&2
      exit 2
    }
  printf '%s\n' "$requested"
}

WORKERS="$(resolve_workers "$WORKERS")"

if [[ ! -x "$VENV_PATH/bin/python" ]]; then
  log INFO "Python virtual environment not found. Creating Python 3.12 environment at $VENV_PATH."
  if ! command -v python3.12 >/dev/null 2>&1; then
    log ERROR "Python 3.12 is required but python3.12 was not found."
    exit 1
  fi
  python3.12 -m venv "$VENV_PATH"
  "$VENV_PATH/bin/python" -m pip install --upgrade pip
  "$VENV_PATH/bin/python" -m pip install -r "$SCRIPT_DIR/requirements.txt"
elif [[ ! -f "$VENV_PATH/bin/activate" ]]; then
  log ERROR "Python virtual environment is incomplete at $VENV_PATH."
  exit 1
fi

# shellcheck disable=SC1091
source env/bin/activate

PYTHON_MINOR="$("$VENV_PATH/bin/python" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
if [[ "$PYTHON_MINOR" != "3.12" ]]; then
  log ERROR "Python 3.12 is required; $VENV_PATH uses Python $PYTHON_MINOR."
  exit 1
fi
DEPENDENCY_READY="$(
  "$VENV_PATH/bin/python" -c \
    'import asyncpg, greenlet, sqlalchemy; from sqlalchemy.ext.asyncio import create_async_engine' \
    >/dev/null 2>&1 && echo true || echo false
)"
if [[ "$DEPENDENCY_READY" != "true" ]]; then
  log INFO "Installing missing SQLAlchemy asyncio/runtime dependencies..."
  "$VENV_PATH/bin/python" -m pip install -r "$SCRIPT_DIR/requirements.txt"
fi
UVICORN="$VENV_PATH/bin/uvicorn"
if [[ ! -x "$UVICORN" ]]; then
  log ERROR "Uvicorn is not installed in $VENV_PATH."
  exit 1
fi
echo "Using Python $PYTHON_MINOR."
log INFO "Uvicorn concurrency: $WORKERS worker process(es); graceful shutdown: ${GRACEFUL_SHUTDOWN_TIMEOUT}s."

log INFO "Stopping any existing managed chatbot and Dagster cluster."
bash "$SCRIPT_DIR/stop_app.sh"
find "$LOG_DIR" -type f -mtime "+$LOG_RETENTION_DAYS" \
  \( -name 'leobot-*.log' -o -name 'start-*.log' -o -name 'stop-*.log' -o \
     -name 'restart-*.log' -o -name 'dagster-cluster-manager-*.log' \) \
  -delete 2>/dev/null || true

PGSQL_ARGS=()
if [[ "$RESET_DB" == true ]]; then
  log WARN " --reset-db will delete the existing PostgreSQL data."
  PGSQL_ARGS+=(--reset-db)
fi
# Apply the canonical schema and geo-place search indexes before starting services.
bash "$SCRIPT_DIR/dockers/pgsql/start_pgsql_pgvector.sh" "${PGSQL_ARGS[@]}"

if [[ "$SEED_DATA" == true ]]; then
  log INFO "Loading sample place data."
  bash "$SCRIPT_DIR/start-seeding-data.sh"
fi

process_matches() {
  local pid="$1"
  local first_fragment="$2"
  local second_fragment="$3"
  local command

  command="$(ps -p "$pid" -o args= 2>/dev/null || true)"
  [[ "$command" == *"$first_fragment"* && "$command" == *"$second_fragment"* ]]
}

echo "Starting Dagster cluster on port $DAGSTER_WEB_PORT."
nohup bash "$SCRIPT_DIR/start_dagster.sh" --cluster \
  </dev/null >>"$DAGSTER_MANAGER_LOG" 2>&1 &
DAGSTER_MANAGER_PID=$!
printf '%s\n' "$DAGSTER_MANAGER_PID" >"$DAGSTER_MANAGER_PID_FILE"

DAGSTER_READY=false
for ((attempt = 1; attempt <= DAGSTER_STARTUP_TIMEOUT; attempt++)); do
  if ! kill -0 "$DAGSTER_MANAGER_PID" 2>/dev/null; then
    break
  fi
  if ! process_matches "$DAGSTER_MANAGER_PID" "$SCRIPT_DIR/start_dagster.sh" "--cluster"; then
    sleep 1
    continue
  fi

  WEB_PID=""
  DAEMON_PID=""
  [[ ! -f "$DAGSTER_PID_DIR/webserver.pid" ]] \
    || WEB_PID="$(cat "$DAGSTER_PID_DIR/webserver.pid")"
  [[ ! -f "$DAGSTER_PID_DIR/daemon.pid" ]] \
    || DAEMON_PID="$(cat "$DAGSTER_PID_DIR/daemon.pid")"
  HTTP_STATUS="$(
    curl --silent --output /dev/null --write-out '%{http_code}' \
      --connect-timeout 1 --max-time 2 \
      "http://127.0.0.1:${DAGSTER_WEB_PORT}/server_info" || true
  )"

  if [[ "$HTTP_STATUS" == "200" ]] \
      && [[ "$WEB_PID" =~ ^[0-9]+$ ]] \
      && process_matches "$WEB_PID" "dagster-webserver" "dags_pipelines" \
      && [[ "$DAEMON_PID" =~ ^[0-9]+$ ]] \
      && process_matches "$DAEMON_PID" "dagster-daemon" "dags_pipelines"; then
    DAGSTER_READY=true
    break
  fi
  sleep 1
done

if [[ "$DAGSTER_READY" != true ]]; then
  log ERROR "Dagster cluster did not become ready within ${DAGSTER_STARTUP_TIMEOUT}s."
  tail -n 40 "$DAGSTER_MANAGER_LOG" >&2 || true
  bash "$SCRIPT_DIR/stop_app.sh" || true
  exit 1
fi
log INFO "Dagster cluster is ready at http://127.0.0.1:${DAGSTER_WEB_PORT}/."

log INFO "Starting $APP_NAME on ${HOST}:${PORT}."
UVICORN_ARGS=(
  "$APP_MODULE"
  --host "$HOST"
  --port "$PORT"
  --workers "$WORKERS"
  --timeout-graceful-shutdown "$GRACEFUL_SHUTDOWN_TIMEOUT"
)
if [[ -f "$ENV_FILE" ]]; then
  UVICORN_ARGS+=(--env-file "$ENV_FILE")
fi

nohup "$UVICORN" "${UVICORN_ARGS[@]}" \
  </dev/null >>"$APP_LOG_FILE" 2>&1 &
APP_PID=$!
printf '%s\n' "$APP_PID" >"$APP_PID_FILE"

APP_READY=false
for ((attempt = 1; attempt <= APP_STARTUP_TIMEOUT; attempt++)); do
  if ! kill -0 "$APP_PID" 2>/dev/null; then
    break
  fi
  if ! process_matches "$APP_PID" "uvicorn" "$APP_MODULE"; then
    sleep 1
    continue
  fi

  HTTP_STATUS="$(
    curl --silent --output /dev/null --write-out '%{http_code}' \
      --connect-timeout 1 --max-time 2 \
      "http://127.0.0.1:${PORT}/_leoai/ready" || true
  )"
  if [[ "$HTTP_STATUS" == "200" ]]; then
    if (( WORKERS == 1 )); then
      APP_READY=true
      break
    fi
    ACTIVE_WORKERS="$(
      grep -c '^INFO:     Started server process' "$APP_LOG_FILE" \
        2>/dev/null || true
    )"
    if [[ "$ACTIVE_WORKERS" =~ ^[0-9]+$ ]] \
        && (( ACTIVE_WORKERS >= WORKERS )); then
      APP_READY=true
      break
    fi
  fi
  sleep 1
done

if [[ "$APP_READY" != true ]]; then
  log ERROR "$APP_NAME did not become ready within ${APP_STARTUP_TIMEOUT}s."
  tail -n 40 "$APP_LOG_FILE" >&2 || true
  bash "$SCRIPT_DIR/stop_app.sh" || true
  exit 1
fi

log INFO "$APP_NAME is ready at http://127.0.0.1:${PORT}/ with $WORKERS worker(s)."
log INFO "Chatbot PID: $APP_PID (log: $APP_LOG_FILE)"
log INFO "Dagster cluster PID: $DAGSTER_MANAGER_PID (log: $DAGSTER_MANAGER_LOG)"
