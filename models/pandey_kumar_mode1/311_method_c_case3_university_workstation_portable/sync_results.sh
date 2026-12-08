#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRATCH_ROOT="${SCRATCH_ROOT:-/scratch/${USER}/method_c_case3_stage_n}"
REMOTE_BASE="${RCLONE_REMOTE_TARGET:-gdrive:Master_thesis/Method_C_Case3_Stage_N}"
INTERVAL="${RCLONE_INTERVAL_S:-300}"
PID_FILE="$SCRIPT_DIR/workstation_state/rclone_sync.pid"
LOG_FILE="$SCRIPT_DIR/results/rclone_sync.log"

RCLONE_BIN="${RCLONE_EXE:-$HOME/.local/bin/rclone}"
if [ ! -x "$RCLONE_BIN" ]; then
  RCLONE_BIN="$(command -v rclone || true)"
fi

do_sync() {
  local mode="${1:-monitor}"
  if [ -z "$RCLONE_BIN" ] || [ ! -x "$RCLONE_BIN" ]; then
    echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] rclone executable not found; skipping sync." >> "$LOG_FILE"
    return 0
  fi
  mkdir -p "$SCRIPT_DIR/results" "$SCRIPT_DIR/workstation_state"
  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] Starting Stage N1 rclone sync ($mode) -> $REMOTE_BASE" >> "$LOG_FILE"

  for sub in results workstation_state manifests configuration; do
    if [ -d "$SCRIPT_DIR/$sub" ]; then
      "$RCLONE_BIN" copy "$SCRIPT_DIR/$sub" "$REMOTE_BASE/package/$sub" \
        --exclude "*.odb" --exclude "*.fil" --exclude "*.res" --exclude "*.abq" \
        --exclude "*.pac" --exclude "*.sel" --exclude "*.stt" --exclude "*.mdl" \
        --exclude "*.prt" --exclude "*.lck" --exclude "*.com" --exclude "*.sim" \
        --exclude "__pycache__/**" \
        >> "$LOG_FILE" 2>&1 || true
    fi
  done

  if [ -d "$SCRATCH_ROOT/attempts" ]; then
    "$RCLONE_BIN" copy "$SCRATCH_ROOT/attempts" "$REMOTE_BASE/attempts_lightweight" \
      --include "*.sta" --include "*.dat" --include "*.msg" --include "*.log" \
      --include "*.json" --include "*.csv" --include "*.inp" --include "*.for" \
      --exclude "*" \
      >> "$LOG_FILE" 2>&1 || true
  fi
  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] Completed Stage N1 rclone sync ($mode)." >> "$LOG_FILE"
}

MODE="${1:---once}"
case "$MODE" in
  --once)
    do_sync "once"
    ;;
  --final)
    do_sync "final"
    ;;
  --loop)
    mkdir -p "$SCRIPT_DIR/workstation_state" "$SCRIPT_DIR/results"
    echo "$$" > "$PID_FILE"
    trap 'rm -f "$PID_FILE"; exit 0' INT TERM EXIT
    while true; do
      do_sync "periodic"
      sleep "$INTERVAL"
    done
    ;;
  --stop)
    if [ -f "$PID_FILE" ]; then
      TPID="$(cat "$PID_FILE" 2>/dev/null || true)"
      if [ -n "$TPID" ] && kill -0 "$TPID" 2>/dev/null; then
        kill "$TPID" 2>/dev/null || true
      fi
      rm -f "$PID_FILE"
    fi
    ;;
  *)
    echo "Usage: sync_results.sh [--once|--loop|--stop|--final]" >&2
    exit 2
    ;;
esac
