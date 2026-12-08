#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRATCH_ROOT="${SCRATCH_ROOT:-/scratch/${USER}/method_c_case3_stage_n}"

echo "=== Package 311 Stage N1 Workstation Status (Host: $(hostname), User: ${USER}) ==="
echo "Package dir : $SCRIPT_DIR"
echo "Scratch root: $SCRATCH_ROOT"

if [ -f "$SCRIPT_DIR/results/P311_WORKSTATION_PREFLIGHT.json" ]; then
  echo "--- Latest Preflight Summary ---"
  /usr/bin/python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print('overall_status:', d.get('overall_status')); print('tech_pass:', d.get('technical_workstation_preflight_pass')); print('authorized:', d.get('bounded_authorization',{}).get('authorized'))" "$SCRIPT_DIR/results/P311_WORKSTATION_PREFLIGHT.json" || true
fi

if [ -f "$SCRIPT_DIR/workstation_state/stage_n1_once_only_ledger.json" ]; then
  echo "--- Reservation Ledger ---"
  cat "$SCRIPT_DIR/workstation_state/stage_n1_once_only_ledger.json"
fi

echo "--- Matching Stage N1 Processes (PK_C3_STAGE_N1 only) ---"
pgrep -af "PK_C3_STAGE_N1" || echo "No active PK_C3_STAGE_N1 process."

if [ -d "$SCRATCH_ROOT/attempts" ]; then
  echo "--- Scratch Disk Usage ---"
  df -h "$SCRATCH_ROOT"
  LATEST_STA="$(find "$SCRATCH_ROOT/attempts" -maxdepth 2 -name "PK_C3_STAGE_N1_C0_CONSTR.sta" | sort | tail -n 1 || true)"
  if [ -n "$LATEST_STA" ] && [ -f "$LATEST_STA" ]; then
    echo "--- Tail of $LATEST_STA ---"
    tail -n 15 "$LATEST_STA"
  fi
fi

if [ -f "$SCRIPT_DIR/results/PK_C3_STAGE_N1_C0_CONSTR_scientific_audit.json" ]; then
  echo "--- Audit Summary ---"
  /usr/bin/python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(json.dumps(d.get('n1_donor_eligibility_N1_ENDPOINT_01_RAW_BOUNDS_01'), indent=2))" "$SCRIPT_DIR/results/PK_C3_STAGE_N1_C0_CONSTR_scientific_audit.json" || true
fi
