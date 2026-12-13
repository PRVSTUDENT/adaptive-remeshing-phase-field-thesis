#!/bin/bash
set -u
RUN=/scratchtemp/pr21vyci/runs/mode1_324_c22_factorial_v3
if ! type module >/dev/null 2>&1; then source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true; fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
module load python/gcc/11.4.0/3.11.7
cd "$RUN"
timeout 600 abaqus python extract_v3_forensics.py "S01=$RUN/attempts/v3fact_s01_solve_1428436.mmaster02/PK_C22V3_S01.odb" "P20=$RUN/attempts/v3fact_p20_solve_1428434.mmaster02/PK_C22V3_P20.odb" > extract_probeout.txt 2>&1
echo "probe_exit=$?"
tail -n 5 extract_probeout.txt
