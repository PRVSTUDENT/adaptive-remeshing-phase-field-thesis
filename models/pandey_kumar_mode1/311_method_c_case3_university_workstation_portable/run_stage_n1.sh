#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${PYTHON_EXE:-/usr/bin/python3}"
if [ ! -x "$PY" ]; then
  PY="$(command -v python3)"
fi

DETACHED=0
PREFLIGHT_ONLY=0
SKIP_SYNC=0
FOREGROUND=0
AUTH_ARGS=()
SCRATCH_ARGS=()

while [ "$#" -gt 0 ]; do
  case "$1" in
    --detached) DETACHED=1; shift ;;
    --preflight-only) PREFLIGHT_ONLY=1; shift ;;
    --skip-sync) SKIP_SYNC=1; shift ;;
    --foreground) FOREGROUND=1; shift ;;
    --auth-file) AUTH_ARGS=(--auth-file "$2"); shift 2 ;;
    --scratch-root) SCRATCH_ARGS=(--scratch-root "$2"); export SCRATCH_ROOT="$2"; shift 2 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [ "$DETACHED" -eq 1 ] && [ "$FOREGROUND" -eq 0 ]; then
  mkdir -p "$SCRIPT_DIR/results"
  LOG_OUT="$SCRIPT_DIR/results/run_stage_n1_nohup.log"
  EXTRA_FLAGS=()
  [ "$PREFLIGHT_ONLY" -eq 1 ] && EXTRA_FLAGS+=(--preflight-only)
  [ "$SKIP_SYNC" -eq 1 ] && EXTRA_FLAGS+=(--skip-sync)
  nohup bash "$0" --foreground "${EXTRA_FLAGS[@]}" "${AUTH_ARGS[@]}" "${SCRATCH_ARGS[@]}" > "$LOG_OUT" 2>&1 < /dev/null &
  BG_PID=$!
  echo "Started Stage N1 orchestrator in background (PID=$BG_PID)."
  echo "Log: $LOG_OUT"
  echo "Monitor with: bash \"$SCRIPT_DIR/monitor_status.sh\""
  exit 0
fi

echo "=== [Stage N1 Workstation] Step 1: Preflight Verification ==="
bash "$SCRIPT_DIR/preflight.sh" "${AUTH_ARGS[@]}" "${SCRATCH_ARGS[@]}"

if [ "$PREFLIGHT_ONLY" -eq 1 ]; then
  echo "=== [Stage N1 Workstation] Preflight-only requested; stopping with 0 Abaqus launches ==="
  exit 0
fi

echo "=== [Stage N1 Workstation] Step 2: Fail-Closed Bounded Authorization Check ==="
if ! "$PY" -B "$SCRIPT_DIR/src/execution_controller.py" --pkg-dir "$SCRIPT_DIR" --check-authorization "${AUTH_ARGS[@]}"; then
  echo "STATUS: PREFLIGHT_ONLY_AWAITING_BOUNDED_AUTHORIZATION (0 Abaqus launches performed)."
  echo "Place approved configuration/authorized_execution.json (or pass --auth-file <path>) after Muse + user signoff."
  exit 0
fi

cleanup() {
  bash "$SCRIPT_DIR/sync_results.sh" --stop >/dev/null 2>&1 || true
}
trap cleanup EXIT

if [ "$SKIP_SYNC" -eq 0 ]; then
  bash "$SCRIPT_DIR/sync_results.sh" --loop >/dev/null 2>&1 &
fi

echo "=== [Stage N1 Workstation] Step 3: Bounded Datacheck (PK_C3_STAGE_N1_C0_CONSTR_DC) ==="
bash "$SCRIPT_DIR/run_datacheck.sh" "${AUTH_ARGS[@]}" "${SCRATCH_ARGS[@]}"

echo "=== [Stage N1 Workstation] Step 4: Bounded 1-CPU Solve (PK_C3_STAGE_N1_C0_CONSTR) ==="
bash "$SCRIPT_DIR/run_solver.sh" "${AUTH_ARGS[@]}" "${SCRATCH_ARGS[@]}"

echo "=== [Stage N1 Workstation] Step 5: Collect Raw Outputs (P310-PREFLIGHT-07) ==="
bash "$SCRIPT_DIR/collect_results.sh"

echo "=== [Stage N1 Workstation] Step 6: ODB Extraction + Frozen Scientific Audit + Review Bundle ==="
bash "$SCRIPT_DIR/postprocess.sh"

bash "$SCRIPT_DIR/sync_results.sh" --stop >/dev/null 2>&1 || true
if [ "$SKIP_SYNC" -eq 0 ]; then
  echo "=== [Stage N1 Workstation] Step 7: Final Google Drive Sync ==="
  bash "$SCRIPT_DIR/sync_results.sh" --final
fi

echo "=== [Stage N1 Workstation] COMPLETE: STOPPED BEFORE N2 AWAITING INDEPENDENT MUSE REVIEW ==="
