#!/bin/bash
set -euo pipefail
if ! type module >/dev/null 2>&1; then source /etc/profile.d/lmod.sh; fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
abaqus python /scratchtemp/pr21vyci/runs/case3_normal_narrow_band_odb/verify_case3_sdv1_odb.py "$1" "$2"
