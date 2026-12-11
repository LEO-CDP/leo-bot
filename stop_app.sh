#!/usr/bin/env bash
# Stops tracked and legacy LeoBot chatbot and Dagster processes without stopping PostgreSQL.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

ENV_FILE="${LEO_ENV_FILE:-$SCRIPT_DIR/.env}"
if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
fi

DAGSTER_HOME="${DAGSTER_HOME:-$SCRIPT_DIR/data_dagster}"
if [[ "$DAGSTER_HOME" != /* ]]; then
  DAGSTER_HOME="$SCRIPT_DIR/$DAGSTER_HOME"
fi
DAGSTER_PID_DIR="${DAGSTER_PID_DIR:-$DAGSTER_HOME/pids}"
PID_DIR="${LEOBOT_PID_DIR:-$DAGSTER_PID_DIR}"
LOG_DIR="${LEOBOT_LOG_DIR:-$SCRIPT_DIR/logs}"
APP_MODULE="leobot_apps.main_app:leobot"
APP_MODULE_MATCH="main_app:leobot"
STOP_FAILED=false

mkdir -p "$LOG_DIR"
umask 027
RUN_ID="$(date '+%Y-%m-%d_%H-%M-%S')"
STOP_LOG_FILE="$LOG_DIR/stop-$RUN_ID.log"

exec > >(tee -a "$STOP_LOG_FILE") 2>&1

log() {
  local level="$1"
  shift
  printf '[%s] [%s] %s\n' "$(date '+%Y-%m-%dT%H:%M:%S%z')" "$level" "$*"
}

trap 'status=$?; log ERROR "LeoBot stop run failed unexpectedly (exit=$status)."; exit "$status"' ERR

log INFO "Starting LeoBot stop run $RUN_ID."
log INFO "Lifecycle log: $STOP_LOG_FILE"
ln -sfn "$STOP_LOG_FILE" "$LOG_DIR/stop.log"

process_matches() {
  local pid="$1"
  local first_fragment="$2"
  local second_fragment="$3"
  local command

  command="$(ps -p "$pid" -o args= 2>/dev/null || true)"
  [[ "$command" == *"$first_fragment"* && "$command" == *"$second_fragment"* ]]
}

stop_pid() {
  local pid="$1"
  local label="$2"
  local first_fragment="$3"
  local second_fragment="$4"

  if [[ ! "$pid" =~ ^[0-9]+$ ]] || ! kill -0 "$pid" 2>/dev/null; then
    return 0
  fi
  if ! process_matches "$pid" "$first_fragment" "$second_fragment"; then
    log ERROR "Refusing to stop unexpected process $pid from $label."
    return 0
  fi

  log INFO "Stopping $label (PID $pid)."
  kill -TERM "$pid" 2>/dev/null || true
  for _ in {1..15}; do
    if ! kill -0 "$pid" 2>/dev/null || ! process_matches "$pid" "$first_fragment" "$second_fragment"; then
      return 0
    fi
    sleep 1
  done

  if process_matches "$pid" "$first_fragment" "$second_fragment"; then
    log WARN "$label did not stop gracefully; sending SIGKILL to PID $pid."
    kill -KILL "$pid" 2>/dev/null || true
    for _ in {1..3}; do
      if ! kill -0 "$pid" 2>/dev/null || ! process_matches "$pid" "$first_fragment" "$second_fragment"; then
        return 0
      fi
      sleep 1
    done
    log ERROR "Unable to stop $label (PID $pid)."
    return 1
  fi
}

stop_pid_file() {
  local pid_file="$1"
  local label="$2"
  local first_fragment="$3"
  local second_fragment="$4"
  local pid

  [[ -f "$pid_file" ]] || return 0
  pid="$(cat "$pid_file")"
  if [[ ! "$pid" =~ ^[0-9]+$ ]]; then
    log WARN "Removing invalid PID file: $pid_file"
    rm -f "$pid_file"
    return 0
  fi

  if stop_pid "$pid" "$label" "$first_fragment" "$second_fragment"; then
    rm -f "$pid_file"
  else
    STOP_FAILED=true
  fi
}

log INFO "Stopping chatbot and Dagster cluster."
stop_pid_file "$PID_DIR/chatbot.pid" "LEO chatbot" "uvicorn" "$APP_MODULE_MATCH"
stop_pid_file \
  "$PID_DIR/dagster-cluster.pid" \
  "Dagster cluster supervisor" \
  "$SCRIPT_DIR/start_dagster.sh" \
  "--cluster"
stop_pid_file \
  "$DAGSTER_PID_DIR/dev.pid" \
  "Dagster development supervisor" \
  "$SCRIPT_DIR/env/bin/dagster" \
  "dev -m dags_pipelines"

# The Dagster supervisor normally stops and removes these child PID files itself.
# Stop any remaining children if the supervisor had to be force-terminated.
stop_pid_file \
  "$DAGSTER_PID_DIR/webserver.pid" \
  "Dagster webserver" \
  "dagster-webserver" \
  "dags_pipelines"
stop_pid_file \
  "$DAGSTER_PID_DIR/daemon.pid" \
  "Dagster daemon" \
  "dagster-daemon" \
  "dags_pipelines"

# Clean up matching legacy processes from before PID-file tracking was added.
legacy_chatbot_pids="$(pgrep -f '[u]vicorn.*main_app:leobot' || true)"
if [[ -n "$legacy_chatbot_pids" ]]; then
  while IFS= read -r pid; do
    stop_pid "$pid" "legacy LEO chatbot" "uvicorn" "$APP_MODULE_MATCH" \
      || STOP_FAILED=true
  done <<< "$legacy_chatbot_pids"
fi

legacy_dagster_pids="$(
  pgrep -f '[d]agster-(webserver|daemon).*dags_pipelines' || true
)"
if [[ -n "$legacy_dagster_pids" ]]; then
  while IFS= read -r pid; do
    process_cwd="$(readlink -f "/proc/$pid/cwd" 2>/dev/null || true)"
    if [[ "$process_cwd" == "$SCRIPT_DIR" ]]; then
      command="$(ps -p "$pid" -o args= 2>/dev/null || true)"
      if [[ "$command" == *"dagster-webserver"* ]]; then
        stop_pid "$pid" "legacy Dagster webserver" "dagster-webserver" "dags_pipelines" || STOP_FAILED=true
      elif [[ "$command" == *"dagster-daemon"* ]]; then
        stop_pid "$pid" "legacy Dagster daemon" "dagster-daemon" "dags_pipelines" || STOP_FAILED=true
      fi
    fi
  done <<< "$legacy_dagster_pids"
fi

legacy_dagster_dev_pids="$(
  pgrep -f '[d]agster dev.*-m dags_pipelines' || true
)"
if [[ -n "$legacy_dagster_dev_pids" ]]; then
  while IFS= read -r pid; do
    process_cwd="$(readlink -f "/proc/$pid/cwd" 2>/dev/null || true)"
    if [[ "$process_cwd" == "$SCRIPT_DIR" ]]; then
      stop_pid \
        "$pid" \
        "legacy Dagster development supervisor" \
        "$SCRIPT_DIR/env/bin/dagster" \
        "dev -m dags_pipelines" \
        || STOP_FAILED=true
    fi
  done <<< "$legacy_dagster_dev_pids"
fi

# `dagster dev` may orphan its module-based webserver, daemon, and code server
# after the supervisor exits. Match the repository and Dagster home before
# signaling each remaining process.
legacy_dagster_dev_child_pids="$(
  pgrep -f '[d]agster_webserver|[d]agster\._daemon|[d]agster (code-server|api grpc)' \
    || true
)"
if [[ -n "$legacy_dagster_dev_child_pids" ]]; then
  while IFS= read -r pid; do
    process_cwd="$(readlink -f "/proc/$pid/cwd" 2>/dev/null || true)"
    command="$(ps -p "$pid" -o args= 2>/dev/null || true)"
    if [[ "$process_cwd" == "$SCRIPT_DIR" \
          && "$command" == *"$DAGSTER_HOME"* ]]; then
      stop_pid \
        "$pid" \
        "legacy Dagster development child" \
        "$SCRIPT_DIR/env/bin/python" \
        "$DAGSTER_HOME" \
        || STOP_FAILED=true
    fi
  done <<< "$legacy_dagster_dev_child_pids"
fi

if [[ "$STOP_FAILED" == true ]]; then
  log ERROR "One or more managed services could not be stopped."
  exit 1
fi

rm -f \
  "$PID_DIR/chatbot.pid" \
  "$PID_DIR/dagster-cluster.pid" \
  "$DAGSTER_PID_DIR/dev.pid"
log INFO "Chatbot and Dagster cluster stopped. PostgreSQL was left running."
