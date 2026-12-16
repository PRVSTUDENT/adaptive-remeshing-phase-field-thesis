#!/bin/bash
set -euo pipefail
if ! type module >/dev/null 2>&1; then source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true; fi
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp}"
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023

cd /scratchtemp/pr21vyci/runs/mode1_fortran_check
mkdir -p exp5_check
cp -f test_bounds.f f42_mixed_uel_committed_obstacle_exp_v5.for exp5_check/
cd exp5_check
rm -f libstandardU.so f42_mixed_uel_committed_obstacle_exp_v5.o
ifort -fPIC -O2 -check bounds -warn all -traceback -I.. -o test_exp5_bounds test_bounds.f f42_mixed_uel_committed_obstacle_exp_v5.for
/cluster/application/abaqus/2023/Commands/abaqus make library=f42_mixed_uel_committed_obstacle_exp_v5.for
sha256sum f42_mixed_uel_committed_obstacle_exp_v5.for
rm -rf bounds_dir
mkdir -p bounds_dir
bdir="/scratchtemp/pr21vyci/runs/mode1_fortran_check/bounds_dir"
blen=${#bdir}
printf 'absent\n' > probe_case.txt
printf '%d\n%s\n' "$blen" "$bdir" > probe_bounds.txt
./test_exp5_bounds
touch "${bdir}/cb_hold_receipt_v3.manifest"
printf 'present\n' > probe_case.txt
printf '%d\n%s\n' "$blen" "$bdir" > probe_bounds.txt
./test_exp5_bounds
printf 'neg_len\n' > probe_case.txt
printf '%d\n%s\n' "-5" "$bdir" > probe_bounds.txt
./test_exp5_bounds
printf 'oversize_550\n' > probe_case.txt
printf '%d\n%s\n' "550" "${bdir}/" > probe_bounds.txt
./test_exp5_bounds
echo "EXP5_IFORT_AND_ABAQUS_MAKE_OK"
