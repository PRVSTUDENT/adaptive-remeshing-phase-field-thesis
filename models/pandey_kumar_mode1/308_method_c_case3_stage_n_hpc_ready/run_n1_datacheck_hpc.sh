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
ifort --version | head -n 2

DC_NAME="PK_C3_STAGE_N1_C0_CONSTR_DC"
INP_NAME="PK_C3_STAGE_N1_C0_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"

# 1. Verify unchanged Package 304 UEL hash before touching Abaqus
ACTUAL_UEL_SHA="$(sha256sum "${USER_SUB}" | awk '{print toupper($1)}')"
EXPECTED_UEL_SHA="DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"
if [ "${ACTUAL_UEL_SHA}" != "${EXPECTED_UEL_SHA}" ]; then
    echo "FATAL: UEL SHA-256 mismatch (${ACTUAL_UEL_SHA} != ${EXPECTED_UEL_SHA})"
    exit 61
fi

# 2. Fresh-directory guard (no stale DC outputs)
rm -f "${DC_NAME}.dat" "${DC_NAME}.msg" "${DC_NAME}.sta" "${DC_NAME}.log" "${DC_NAME}.lck"

echo "=== Running Stage N1 Constrained C0 HPC Datacheck (${DC_NAME}) ==="
abaqus job="${DC_NAME}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="8 gb" datacheck interactive > "${DC_NAME}_wrapper_stdout.txt" 2>&1

# 3. Fail-closed N0-DATACHECK-01 & N0-LICENSE-01 verification via cross-platform Python gate
python3 "${RUN_DIR}/stage_n_hpc_audit_and_transfer.py" \
    --verify-datacheck \
    --dc-job "${DC_NAME}" \
    --dc-dat "${RUN_DIR}/${DC_NAME}.dat" \
    --dc-msg "${RUN_DIR}/${DC_NAME}.msg" \
    --dc-stdout "${RUN_DIR}/${DC_NAME}_wrapper_stdout.txt" \
    --out-json "${RUN_DIR}/N1_DATACHECK_VERIFIED.json"

echo "${DC_NAME}: AUTHENTIC_HPC_DATACHECK_AND_LICENSE_PASS"
