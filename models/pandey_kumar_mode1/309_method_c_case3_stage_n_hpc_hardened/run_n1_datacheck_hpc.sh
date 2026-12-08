#!/bin/bash
set -euo pipefail
PKG_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ATTEMPT_ID="${1:-n1_dc_$(date -u +%Y%m%dT%H%M%SZ)}"
RUN_ROOT="/scratch9/pr21vyci/runs/mode1_309_case3_stage_n_hpc_hardened"
ATTEMPT_DIR="${RUN_ROOT}/attempts/${ATTEMPT_ID}"
LEDGER_PATH="${RUN_ROOT}/hpc_stage_n_once_only_ledger.json"

DC_NAME="PK_C3_STAGE_N1_C0_CONSTR_DC"
INP_NAME="PK_C3_STAGE_N1_C0_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"
EXPECTED_UEL_SHA="DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"

# 1. P308-HPC-PROVENANCE-01: Verify immutable Package 309 manifest & UEL before doing anything
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \
    --verify-provenance --pkg-dir "${PKG_DIR}" --inp-path "${PKG_DIR}/${INP_NAME}" --expected-uel-sha256 "${EXPECTED_UEL_SHA}"

# 2. P308-HPC-FRESHNESS-01 & ISOLATION-01: Allocate fresh immutable attempt dir (ZERO rm -f!)
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \
    --prepare-attempt --attempt-dir "${ATTEMPT_DIR}" --ledger-path "${LEDGER_PATH}" \
    --attempt-id "${ATTEMPT_ID}" --step-key "N1_DC" --inp-path "${PKG_DIR}/${INP_NAME}"

cp -p "${PKG_DIR}/${INP_NAME}" "${ATTEMPT_DIR}/${INP_NAME}"
cp -p "${PKG_DIR}/${USER_SUB}" "${ATTEMPT_DIR}/${USER_SUB}"
cd "${ATTEMPT_DIR}"

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort

LAUNCH_EPOCH="$(python3 -c 'import time; print(time.time())')"
set +e
abaqus job="${DC_NAME}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="8 gb" datacheck interactive > "${ATTEMPT_DIR}/${DC_NAME}_wrapper_stdout.txt" 2>&1
DC_RC=$?
set -e

# 3. P308-HPC-DATACHECK-01 & 02: Fail-closed calibrated receipt bound to attempt & hashes
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \
    --verify-datacheck \
    --pkg-dir "${PKG_DIR}" \
    --attempt-id "${ATTEMPT_ID}" \
    --dc-job "${DC_NAME}" \
    --dc-rc "${DC_RC}" \
    --dc-dat "${ATTEMPT_DIR}/${DC_NAME}.dat" \
    --dc-msg "${ATTEMPT_DIR}/${DC_NAME}.msg" \
    --dc-stdout "${ATTEMPT_DIR}/${DC_NAME}_wrapper_stdout.txt" \
    --inp-path "${ATTEMPT_DIR}/${INP_NAME}" \
    --launch-epoch "${LAUNCH_EPOCH}" \
    --expected-uel-sha256 "${EXPECTED_UEL_SHA}" \
    --receipt-out "${RUN_ROOT}/N1_DATACHECK_RECEIPT.json"

echo "${DC_NAME}: PKG309_IMMUTABLE_DATACHECK_RECEIPT_PASS (attempt=${ATTEMPT_ID})"
