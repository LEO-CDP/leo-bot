#!/usr/bin/env bash
# Logs and restarts the LeoBot chatbot and Dagster services under the service account.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_USER="${LEOBOT_SERVICE_USER:-leocdp}"
STOP_SCRIPT="$SCRIPT_DIR/stop_app.sh"
START_SCRIPT="$SCRIPT_DIR/start_app.sh"
CRON_LOG_DIR="$SCRIPT_DIR/cron-jobs"
CRON_LOG_FILE="$CRON_LOG_DIR/restart.log"

mkdir -p "$CRON_LOG_DIR"

log() {
  printf '[%s] [%s] %s\n' "$(date '+%Y-%m-%dT%H:%M:%S%z')" "$1" "$2"
}

trap 'status=$?; log ERROR "Restart failed unexpectedly (exit=$status)."; exit "$status"' ERR

{
  log INFO "------------------------------------------------------------"
  log INFO "Restart triggered as $USER; service account: $APP_USER."

  if [[ ! -f "$STOP_SCRIPT" || ! -f "$START_SCRIPT" ]]; then
    log ERROR "Service lifecycle scripts are missing from $SCRIPT_DIR."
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

  log INFO "Stopping chatbot and Dagster cluster."
  if ! sudo -u "$APP_USER" bash "$STOP_SCRIPT"; then
    log ERROR "Stop phase failed."
    exit 1
  fi

  log INFO "Starting chatbot and Dagster cluster."
  if ! sudo -u "$APP_USER" bash "$START_SCRIPT" "$@"; then
    log ERROR "Start phase failed."
    exit 1
  fi

  log INFO "Restart completed successfully."
} >>"$CRON_LOG_FILE" 2>&1
