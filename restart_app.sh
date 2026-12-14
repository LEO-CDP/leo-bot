#!/usr/bin/env bash
# Logs and restarts the LeoBot chatbot and Dagster services under the service account.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_USER="${LEOBOT_SERVICE_USER:-leocdp}"
START_SCRIPT="$SCRIPT_DIR/start_app.sh"
CRON_LOG_DIR="$SCRIPT_DIR/cron-jobs"
CRON_LOG_FILE="$CRON_LOG_DIR/restart.log"
LOCK_FILE="$CRON_LOG_DIR/restart.lock"

command -v flock >/dev/null 2>&1 || {
  echo "flock is required to prevent concurrent restarts." >&2
  exit 1
}
mkdir -p "$CRON_LOG_DIR"
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  echo "Another LeoBot restart is already in progress." >&2
  exit 75
fi

log() {
  printf '[%s] [%s] %s\n' "$(date '+%Y-%m-%dT%H:%M:%S%z')" "$1" "$2"
}

trap 'status=$?; log ERROR "Restart failed unexpectedly (exit=$status)."; exit "$status"' ERR

{
  log INFO "------------------------------------------------------------"
  log INFO "Restart triggered as ${USER:-unknown}; service account: $APP_USER."

  if [[ ! -f "$START_SCRIPT" ]]; then
    log ERROR "Application start script is missing: $START_SCRIPT."
    exit 1
  fi
  if ! id "$APP_USER" >/dev/null 2>&1; then
    log ERROR "Service account '$APP_USER' does not exist."
    exit 1
  fi
  if ! command -v sudo >/dev/null 2>&1; then
    log ERROR "sudo is required to restart services as '$APP_USER'."
    exit 1
  fi
  log INFO "Starting chatbot and Dagster cluster."
  log INFO "start_app.sh performs the ordered stop and multi-worker start."
  if ! sudo -u "$APP_USER" bash "$START_SCRIPT" "$@"; then
    log ERROR "Start phase failed."
    exit 1
  fi

  log INFO "Restart completed successfully."
} 2>&1 | tee -a "$CRON_LOG_FILE"
