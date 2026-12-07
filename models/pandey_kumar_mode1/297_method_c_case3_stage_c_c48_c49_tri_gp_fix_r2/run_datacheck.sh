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

DC_NAME="M1_MC_C3_STAGEC_C49_R2_DC"
INP_NAME="PK_METHOD_C_CASE3_STAGE_C_C49_R2_PATCHED.inp"
echo "=== Running Stage C C48->C49 R2 Datacheck (${DC_NAME}) ==="
abaqus job="${DC_NAME}" user=f42_mixed_uel.for input="${INP_NAME}" cpus=1 memory="8 gb" datacheck interactive > "${DC_NAME}.stdout.txt" 2>&1
test -f "${DC_NAME}.dat"
grep -q 'THE ANALYSIS HAS COMPLETED SUCCESSFULLY' "${DC_NAME}.dat" || grep -q 'ANALYSIS DATACHECK COMPLETE' "${DC_NAME}.dat"
if grep -q '\*\*\*ERROR' "${DC_NAME}.dat"; then
    echo "${DC_NAME}: DATACHECK_ERROR"
    exit 66
fi
echo "${DC_NAME}: AUTHENTIC_DATACHECK_PASS"
