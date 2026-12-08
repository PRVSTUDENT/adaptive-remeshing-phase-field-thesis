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

DC_NAME="PK_C3_STAGE_N2_C1_CONSTR_DC"
INP_NAME="PK_C3_STAGE_N2_C1_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"

# Fail-closed: require accepted N1 exact-[0,1] donor & verified N2 transfer manifest before DC
test -f "${RUN_DIR}/N1_AUDIT_SUMMARY.json"
test -f "${RUN_DIR}/N2_TRANSFER_MANIFEST_VERIFIED.json"
test -f "${RUN_DIR}/${INP_NAME}"

python3 "${RUN_DIR}/stage_n_hpc_audit_and_transfer.py" \
    --check-n2-donor-gate "${RUN_DIR}/N1_AUDIT_SUMMARY.json"

rm -f "${DC_NAME}.dat" "${DC_NAME}.msg" "${DC_NAME}.sta" "${DC_NAME}.log" "${DC_NAME}.lck"

echo "=== Running Stage N2 Conditional Causal Transfer HPC Datacheck (${DC_NAME}) ==="
abaqus job="${DC_NAME}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="8 gb" datacheck interactive > "${DC_NAME}_wrapper_stdout.txt" 2>&1

python3 "${RUN_DIR}/stage_n_hpc_audit_and_transfer.py" \
    --verify-datacheck \
    --dc-job "${DC_NAME}" \
    --dc-dat "${RUN_DIR}/${DC_NAME}.dat" \
    --dc-msg "${RUN_DIR}/${DC_NAME}.msg" \
    --dc-stdout "${RUN_DIR}/${DC_NAME}_wrapper_stdout.txt" \
    --out-json "${RUN_DIR}/N2_DATACHECK_VERIFIED.json"

echo "${DC_NAME}: AUTHENTIC_HPC_N2_DATACHECK_PASS"
