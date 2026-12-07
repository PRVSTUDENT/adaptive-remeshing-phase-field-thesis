#!/bin/bash
set -euo pipefail
RUN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${RUN_DIR}"

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort

for dc_name in F1642_MECHANICAL_DC F1642_PHASE_DC F1642_ITER1_MECH F1642_ITER1_PHASE; do
    echo "=== Running Datacheck (${dc_name}) ==="
    abaqus job="${dc_name}" user=f42_mixed_uel.for input="${dc_name}.inp" cpus=1 memory="8 gb" datacheck interactive > "${dc_name}.stdout.txt" 2>&1
    test -f "${dc_name}.dat"
    grep -q 'THE ANALYSIS HAS COMPLETED SUCCESSFULLY' "${dc_name}.dat" || grep -q 'ANALYSIS DATACHECK COMPLETE' "${dc_name}.dat"
    if grep -q '\*\*\*ERROR' "${dc_name}.dat"; then
        echo "${dc_name}: DATACHECK_ERROR"
        exit 66
    fi
    echo "${dc_name}: AUTHENTIC_DATACHECK_PASS"
done
