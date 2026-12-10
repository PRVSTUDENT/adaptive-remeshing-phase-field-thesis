#!/bin/bash
set -euo pipefail
if ! type module >/dev/null 2>&1; then
  source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
export OPENBLAS_NUM_THREADS=1
abaqus python /scratchtemp/pr21vyci/runs/mode1_312_case3_n3_early_r1_adaptive/audit_1427382_gp_history_fil.py
