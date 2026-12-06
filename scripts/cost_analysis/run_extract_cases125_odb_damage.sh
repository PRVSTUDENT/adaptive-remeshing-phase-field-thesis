#!/bin/bash
set -euo pipefail
CASE_ARG="${1:-all}"
if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
export PYTHONUNBUFFERED=1
abaqus python -u /scratch/pr21vyci/runs/damage_odb_regen/extract_cases125_odb_damage_frames.py --case "${CASE_ARG}"
