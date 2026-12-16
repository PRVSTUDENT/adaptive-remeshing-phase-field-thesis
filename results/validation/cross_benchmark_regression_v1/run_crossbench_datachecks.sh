#!/bin/bash
set -euo pipefail
if ! type module >/dev/null 2>&1; then source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true; fi
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp}"
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023

run_dc() {
  local run_dir="$1"
  local dc_job="$2"
  local inp="$3"
  local uel="$4"
  echo "=== DATACHECK ${dc_job} in ${run_dir} ==="
  cd "${run_dir}"
  rm -f "${dc_job}".*
  /cluster/application/abaqus/2023/Commands/abaqus job="${dc_job}" input="${inp}" user="${uel}" cpus=1 memory="16 gb" datacheck interactive
  grep -n "ANALYSIS DATACHECK COMPLETE" "${dc_job}.dat"
}

run_dc /scratchtemp/pr21vyci/runs/mode1_case1_c00_donor PK_C1_C00_DONOR_T1_DC PK_C1_C00_DONOR_T1.inp f42_mixed_uel.for
run_dc /scratchtemp/pr21vyci/runs/mode1_case2_c00_donor PK_C2_C00_DONOR_T1_DC PK_C2_C00_DONOR_T1.inp f42_mixed_uel.for
echo "C1_C2_CE8D5EDC_DATACHECKS_PASSED"
