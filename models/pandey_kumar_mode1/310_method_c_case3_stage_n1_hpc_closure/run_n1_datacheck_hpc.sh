#!/bin/bash
set -euo pipefail
PKG_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ATTEMPT_ID="${1:-n1_dc_$(date -u +%Y%m%dT%H%M%SZ)}"
RESERVATION_ID="${2:-RES_N1_DC_${ATTEMPT_ID}}"
RUN_ROOT="/scratch9/pr21vyci/runs/mode1_310_case3_stage_n1_hpc_closure"
ATTEMPT_DIR="${RUN_ROOT}/attempts/${ATTEMPT_ID}"
LEDGER_PATH="${RUN_ROOT}/hpc_stage_n1_once_only_ledger.json"

DC_NAME="PK_C3_STAGE_N1_C0_CONSTR_DC"
INP_NAME="PK_C3_STAGE_N1_C0_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"
EXPECTED_UEL_SHA="DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"
EXPECTED_INP_SHA="$(python3 -c "import json; print(json.load(open('${PKG_DIR}/PACKAGE_MANIFEST.json'))['files']['${INP_NAME}'])")"

python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --verify-provenance --pkg-dir "${PKG_DIR}" --expected-uel-sha256 "${EXPECTED_UEL_SHA}"
python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --prepare-attempt --attempt-dir "${ATTEMPT_DIR}" --ledger-path "${LEDGER_PATH}" --attempt-id "${ATTEMPT_ID}" --reservation-id "${RESERVATION_ID}" --step-key "N1_DC" --inp-path "${PKG_DIR}/${INP_NAME}"

cp -p "${PKG_DIR}/${INP_NAME}" "${ATTEMPT_DIR}/${INP_NAME}"
cp -p "${PKG_DIR}/${USER_SUB}" "${ATTEMPT_DIR}/${USER_SUB}"

# P309-HPC-COPY-01: Mandatory byte-hash verification of ACTUAL executed attempt files before Abaqus
python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --verify-attempt-copies --inp-path "${ATTEMPT_DIR}/${INP_NAME}" --uel-path "${ATTEMPT_DIR}/${USER_SUB}" --expected-inp-sha256 "${EXPECTED_INP_SHA}" --expected-uel-sha256 "${EXPECTED_UEL_SHA}"

cd "${ATTEMPT_DIR}"
if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort

python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --update-ledger --ledger-path "${LEDGER_PATH}" --step-key "N1_DC" --attempt-id "${ATTEMPT_ID}" --reservation-id "${RESERVATION_ID}" --status "RUNNING"
set +e
python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --run-monitored-cmd --attempt-dir "${ATTEMPT_DIR}" --stdout-log "${ATTEMPT_DIR}/${DC_NAME}_wrapper_stdout.txt" --exec-record "${ATTEMPT_DIR}/${DC_NAME}_exec_record.json" --attempt-id "${ATTEMPT_ID}" --reservation-id "${RESERVATION_ID}" --inactivity-s 1800 --wall-s 3600 -- abaqus job="${DC_NAME}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="8 gb" datacheck interactive
MON_RC=$?
set -e

python3 "${PKG_DIR}/stage_n1_hpc_closure.py" \
    --verify-datacheck \
    --pkg-dir "${PKG_DIR}" \
    --attempt-dir "${ATTEMPT_DIR}" \
    --attempt-id "${ATTEMPT_ID}" \
    --reservation-id "${RESERVATION_ID}" \
    --dc-job "${DC_NAME}" \
    --dc-dat "${ATTEMPT_DIR}/${DC_NAME}.dat" \
    --dc-msg "${ATTEMPT_DIR}/${DC_NAME}.msg" \
    --dc-stdout "${ATTEMPT_DIR}/${DC_NAME}_wrapper_stdout.txt" \
    --exec-record "${ATTEMPT_DIR}/${DC_NAME}_exec_record.json" \
    --inp-path "${ATTEMPT_DIR}/${INP_NAME}" \
    --uel-path "${ATTEMPT_DIR}/${USER_SUB}" \
    --expected-inp-sha256 "${EXPECTED_INP_SHA}" \
    --expected-uel-sha256 "${EXPECTED_UEL_SHA}" \
    --receipt-out "${RUN_ROOT}/N1_DATACHECK_RECEIPT.json"

python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --update-ledger --ledger-path "${LEDGER_PATH}" --step-key "N1_DC" --attempt-id "${ATTEMPT_ID}" --reservation-id "${RESERVATION_ID}" --status "COMPLETED"
echo "${DC_NAME}: PKG310_N1_DATACHECK_PASS (attempt=${ATTEMPT_ID}, mon_rc=${MON_RC})"
