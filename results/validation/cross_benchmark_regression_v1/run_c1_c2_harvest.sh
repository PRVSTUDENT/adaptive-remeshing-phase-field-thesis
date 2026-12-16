#!/bin/bash
set -euo pipefail
if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
abaqus python /scratchtemp/pr21vyci/runs/mode1_case1_l1_c01_remesh/harvest_c1_c2_l1_c01_remote.py
