#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRATCH_ROOT="${SCRATCH_ROOT:-/scratch/${USER}/method_c_case3_stage_n}"
STATE_DIR="${MC3_WORKSTATION_STATE_DIR:-$HOME/.local/state/method_c_case3_stage_n1}"
REMOTE_BASE="${RCLONE_REMOTE_TARGET:-gdrive:Master_thesis/Method_C_Case3_Stage_N}"
INTERVAL="${RCLONE_INTERVAL_S:-600}"
LOCK_FILE="/tmp/method_c_p311_r1_sync_${USER}.lock"
PID_FILE="$STATE_DIR/rclone_sync.pid"
LOG_FILE="$SCRIPT_DIR/results/rclone_sync.log"
STATUS_FILE="$SCRIPT_DIR/results/rclone_sync_status.json"

RCLONE_BIN="${RCLONE_EXE:-$HOME/.local/bin/rclone}"
if [ ! -x "$RCLONE_BIN" ]; then
  RCLONE_BIN="$(command -v rclone || true)"
fi

record_status() {
  local mode="$1" status="$2" rc="$3" msg="$4"
  /usr/bin/python3 -B -c "import json,sys; json.dump({'mode':sys.argv[1],'status':sys.argv[2],'returncode':int(sys.argv[3]),'detail':sys.argv[4]}, open(sys.argv[5],'w'), indent=2)" \
    "$mode" "$status" "$rc" "$msg" "$STATUS_FILE" 2>/dev/null || true
}

do_sync() {
  local mode="${1:-monitor}"
  mkdir -p "$SCRIPT_DIR/results" "$STATE_DIR"
  if [ -z "$RCLONE_BIN" ] || [ ! -x "$RCLONE_BIN" ]; then
    echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] SYNC_STATUS=SKIPPED_NO_RCLONE mode=$mode" >> "$LOG_FILE"
    record_status "$mode" "SKIPPED_NO_RCLONE" 0 "rclone executable not found"
    return 0
  fi

  local rc_total=0
  (
    flock -n 200 || { echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] SYNC_STATUS=SKIPPED_FLOCK_BUSY mode=$mode" >> "$LOG_FILE"; exit 0; }
    echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] SYNC_START mode=$mode remote=$REMOTE_BASE" >> "$LOG_FILE"

    local r1=0 r2=0
    if [ -d "$SCRIPT_DIR/results" ]; then
      set +e
      "$RCLONE_BIN" copy "$SCRIPT_DIR/results" "$REMOTE_BASE/package_results" \
        --transfers 2 --checkers 4 --bwlimit 5M --min-age 1m \
        --include "*.json" --include "*.csv" --include "*.png" --include "*.md" --include "*.tar.gz" \
        --exclude "*" >> "$LOG_FILE" 2>&1
      r1=$?
      set -e
    fi
    if [ -d "$SCRATCH_ROOT/attempts" ]; then
      set +e
      "$RCLONE_BIN" copy "$SCRATCH_ROOT/attempts" "$REMOTE_BASE/attempts_monitoring_logs" \
        --transfers 2 --checkers 4 --bwlimit 5M --min-age 1m \
        --include "*.sta" --include "*.msg" --include "*.dat" --include "*_stdout.log" --include "*_exec_record.json" \
        --exclude "*" >> "$LOG_FILE" 2>&1
      r2=$?
      set -e
    fi
    if [ "$r1" -ne 0 ] || [ "$r2" -ne 0 ]; then
      rc_total=$((r1 != 0 ? r1 : r2))
      echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] SYNC_STATUS=FAILED_RC=$rc_total mode=$mode r1=$r1 r2=$r2" >> "$LOG_FILE"
      record_status "$mode" "FAILED" "$rc_total" "rclone exited non-zero (r1=$r1, r2=$r2); solver unaffected"
      exit "$rc_total"
    else
      echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] SYNC_STATUS=OK mode=$mode" >> "$LOG_FILE"
      record_status "$mode" "OK" 0 "Allowlist monitoring sync succeeded"
    fi
  ) 200>"$LOCK_FILE"
}

MODE="${1:---once}"
case "$MODE" in
  --once)
    do_sync "once" || echo "Warning: sync_results --once failed (status logged)" >&2
    ;;
  --final)
    do_sync "final" || echo "Warning: sync_results --final failed (status logged)" >&2
    ;;
  --loop)
    mkdir -p "$STATE_DIR" "$SCRIPT_DIR/results"
    echo "$$" > "$PID_FILE"
    trap 'rm -f "$PID_FILE"; exit 0' INT TERM EXIT
    while true; do
      do_sync "periodic" || true
      sleep "$INTERVAL"
    done
    ;;
  --stop)
    if [ -f "$PID_FILE" ]; then
      TPID="$(cat "$PID_FILE" 2>/dev/null || true)"
      if [ -n "$TPID" ] && kill -0 "$TPID" 2>/dev/null; then
        ARGS="$(ps -p "$TPID" -o args= 2>/dev/null || true)"
        if printf "%s" "$ARGS" | grep -q "sync_results.sh"; then
          kill "$TPID" 2>/dev/null || true
        fi
      fi
      rm -f "$PID_FILE"
    fi
    ;;
  *)
    echo "Usage: sync_results.sh [--once|--loop|--stop|--final]" >&2
    exit 2
    ;;
esac
