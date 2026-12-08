#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${PYTHON_EXE:-/usr/bin/python3}"
if [ ! -x "$PY" ]; then
  PY="$(command -v python3)"
fi
STATE_DIR="${MC3_WORKSTATION_STATE_DIR:-$HOME/.local/state/method_c_case3_stage_n1}"
mkdir -p "$STATE_DIR/logs"

DETACHED=0
PREFLIGHT_ONLY=0
SKIP_SYNC=0
FOREGROUND=0
AUTH_ARGS=()
REVIEW_ARGS=()
SCRATCH_ARGS=()

while [ "$#" -gt 0 ]; do
  case "$1" in
    --detached) DETACHED=1; shift ;;
    --preflight-only) PREFLIGHT_ONLY=1; shift ;;
    --skip-sync) SKIP_SYNC=1; shift ;;
    --foreground) FOREGROUND=1; shift ;;
    --auth-file) AUTH_ARGS=(--auth-file "$2"); shift 2 ;;
    --review-file) REVIEW_ARGS=(--review-file "$2"); shift 2 ;;
    --scratch-root) SCRATCH_ARGS=(--scratch-root "$2"); export SCRATCH_ROOT="$2"; shift 2 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

exec 9>"$STATE_DIR/campaign.lock"
if ! flock -n 9; then
  echo "REFUSED_DUPLICATE_CAMPAIGN: Another Stage N1 workstation controller instance is active ($STATE_DIR/campaign.lock)." >&2
  exit 11
fi

if [ "$DETACHED" -eq 1 ] && [ "$FOREGROUND" -eq 0 ]; then
  TS="$(date -u +%Y%m%dT%H%M%SZ)"
  LOG_OUT="$STATE_DIR/logs/run_stage_n1_${TS}_$$.log"
  EXTRA_FLAGS=()
  [ "$PREFLIGHT_ONLY" -eq 1 ] && EXTRA_FLAGS+=(--preflight-only)
  [ "$SKIP_SYNC" -eq 1 ] && EXTRA_FLAGS+=(--skip-sync)
  flock -u 9
  exec 9>&-
  nohup bash "$0" --foreground "${EXTRA_FLAGS[@]}" "${AUTH_ARGS[@]}" "${REVIEW_ARGS[@]}" "${SCRATCH_ARGS[@]}" > "$LOG_OUT" 2>&1 < /dev/null &
  BG_PID=$!
  echo "Started Stage N1 orchestrator in background (PID=$BG_PID)."
  echo "Guarded non-overwriting log: $LOG_OUT"
  echo "Monitor with: bash \"$SCRIPT_DIR/monitor_status.sh\""
  exit 0
fi

echo "=== [Stage N1 Workstation P311-R1] Step 1: Standalone Offline Smoke Tests ==="
"$PY" -B -m unittest discover -s "$SCRIPT_DIR/tests/offline_smoke_tests" -v

echo "=== [Stage N1 Workstation P311-R1] Step 2: Workstation Preflight ==="
set +e
bash "$SCRIPT_DIR/preflight.sh" "${AUTH_ARGS[@]}" "${REVIEW_ARGS[@]}" "${SCRATCH_ARGS[@]}"
PRE_RC=$?
set -e

if [ "$PREFLIGHT_ONLY" -eq 1 ]; then
  echo "=== [Stage N1 Workstation P311-R1] Preflight-only requested (rc=$PRE_RC); 0 Abaqus launches ==="
  exit "$PRE_RC"
fi

echo "=== [Stage N1 Workstation P311-R1] Step 3: Fail-Closed Bound Authorization Gate ==="
if ! "$PY" -B "$SCRIPT_DIR/src/execution_controller.py" --pkg-dir "$SCRIPT_DIR" --check-authorization "${AUTH_ARGS[@]}" "${REVIEW_ARGS[@]}"; then
  echo "STATUS: PREFLIGHT_ONLY_AWAITING_BOUNDED_AUTHORIZATION (0 Abaqus launches performed)."
  echo "Requires BOTH approved configuration/approved_muse_review.json and configuration/authorized_execution.json."
  exit 0
fi

if [ "$PRE_RC" -ne 0 ]; then
  echo "Workstation preflight failed (rc=$PRE_RC); refusing live launch." >&2
  exit "$PRE_RC"
fi

cleanup() {
  bash "$SCRIPT_DIR/sync_results.sh" --stop >/dev/null 2>&1 || true
}
trap cleanup EXIT

if [ "$SKIP_SYNC" -eq 0 ]; then
  bash "$SCRIPT_DIR/sync_results.sh" --loop >/dev/null 2>&1 &
fi

run_failure_preservation() {
  local fail_stage="$1" fail_rc="$2"
  echo "=== [Stage N1 Failure Preservation] Capturing partial evidence after $fail_stage failed (rc=$fail_rc) ===" >&2
  set +e
  bash "$SCRIPT_DIR/collect_results.sh" --allow-partial
  "$PY" -B "$SCRIPT_DIR/src/scientific_audit.py" --pkg-dir "$SCRIPT_DIR" --diagnostic-partial
  "$PY" -B "$SCRIPT_DIR/src/state_extraction.py" --pkg-dir "$SCRIPT_DIR" --permanent-backup
  "$PY" -B "$SCRIPT_DIR/src/state_extraction.py" --pkg-dir "$SCRIPT_DIR" --build-review-archive
  bash "$SCRIPT_DIR/sync_results.sh" --stop >/dev/null 2>&1 || true
  [ "$SKIP_SYNC" -eq 0 ] && bash "$SCRIPT_DIR/sync_results.sh" --final
  set -e
  exit "$fail_rc"
}

echo "=== [Stage N1 Workstation P311-R1] Step 4: Bounded Datacheck (PK_C3_STAGE_N1_C0_CONSTR_DC) ==="
set +e
bash "$SCRIPT_DIR/run_datacheck.sh" "${AUTH_ARGS[@]}" "${REVIEW_ARGS[@]}" "${SCRATCH_ARGS[@]}"
DC_RC=$?
set -e
[ "$DC_RC" -ne 0 ] && run_failure_preservation "DATACHECK" "$DC_RC"

echo "=== [Stage N1 Workstation P311-R1] Step 5: Bounded 1-CPU Solve (PK_C3_STAGE_N1_C0_CONSTR) ==="
set +e
bash "$SCRIPT_DIR/run_solver.sh" "${AUTH_ARGS[@]}" "${REVIEW_ARGS[@]}" "${SCRATCH_ARGS[@]}"
SOLVE_RC=$?
set -e
[ "$SOLVE_RC" -ne 0 ] && run_failure_preservation "SOLVE" "$SOLVE_RC"

echo "=== [Stage N1 Workstation P311-R1] Step 6: Collect Raw Outputs & Permanent Raw Backup ==="
bash "$SCRIPT_DIR/collect_results.sh"

echo "=== [Stage N1 Workstation P311-R1] Step 7: ODB Extraction + Frozen Scientific Audit + Permanent Donor Backup + Review Bundle ==="
bash "$SCRIPT_DIR/postprocess.sh"

bash "$SCRIPT_DIR/sync_results.sh" --stop >/dev/null 2>&1 || true
if [ "$SKIP_SYNC" -eq 0 ]; then
  echo "=== [Stage N1 Workstation P311-R1] Step 8: Final Allowlist Sync ==="
  bash "$SCRIPT_DIR/sync_results.sh" --final
fi

echo "=== [Stage N1 Workstation P311-R1] COMPLETE: STOPPED BEFORE N2 AWAITING INDEPENDENT MUSE REVIEW ==="
