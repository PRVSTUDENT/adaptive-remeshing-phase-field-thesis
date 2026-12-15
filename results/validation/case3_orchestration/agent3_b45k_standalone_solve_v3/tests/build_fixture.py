#!/usr/bin/env python3
"""Build the deterministic offline qualification fixture for the B45K standalone
SOLVE external-predecessor contract (Agent 3, B45K_STANDALONE_SOLVE_PIN_AND_
DEPLOYMENT_CLOSURE_V3, ORCH45 Q45-01..13).

Physical inputs (deck, frozen UEL, guard, notifications, canonical predecessor
evidence records) are byte copies of the real repository artifacts. The
scientific review JSON is an explicitly labelled synthetic controller
qualification fixture. The PBS is the qualification launch copy derived from
the canonical B45K PBS with the mandatory fail-closed verifier invocation
block required by ORCH45-A3-08 (Agent 4 must adopt the same launch contract in
the final B45K PBS; see B45K_PIN_CONTRACT_FOR_AGENT4.json).
"""
import hashlib
import json
import pathlib
import shutil

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
QDIR = REPO / "results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3"
FIX = QDIR / "fixtures"
MODELS = REPO / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"
AGENT4 = REPO / "results/validation/case3_orchestration/agent4_b45k"
B45KPREP = REPO / "results/validation/case3_reference_qualification/b45k_prep"

DECK_SHA = "B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9"
UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
GUARD_SHA = "E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21"
NOTIF_SHA = "41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11"
CLOSURE_SHA = "4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E"
OUTCOME_SHA = "27F3999575E618B0754D67EBD881835437B8A82C71F7E43CCAAEB8F799AF802C"
VERIF_SHA = "1AF7C7F879DE983FA684C8FB389AA4A859BEA743B18FDD0896CDBBDAE850D338"
SUBMISSION_SHA = "A2BD7553AC337C1FA5EBFB20731CEBE265B4DD773895A91AEBC953792E576997"
DAT_SHA = "F45E42BB8B8C2CF6F5942E135C1DDF3F42080ED072E3B898C590DE7DAA286B3B"
MSG_SHA = "D4EE1B7DE2C543CDEBCF11777F30FB7B46DA0E828E7C075F18E1362929FABB0F"
STDOUT_SHA = "8EC02E44B6A8FE3B69DF900FE079AC92162AFEFABF21BFDD4BC882F33EE8B349"
EXECREC_SHA = "3E10653666100876FC955BE0407EDA39BE2F282C025F4C58D8E5B98C694A06D3"
ENERGY_SHA = "378271BB8AB1CB377980B1642752C1E04833B85E86471066B022F7A23ADE7AD5"
EXECUTED_MANIFEST_SHA = "7FC4768112A3E2B900DF96770D475225D26B5888422024848523AAF3B022B016"
CONTROLLER_RES = "RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC"
COMPUTE_RES = "RES-C3B45K-RIKS-DC-B3E249"
PBS_GUARD_RES = "RES-C3B45K-RIKS-SOLVE-B3E249"
PRED_PBS = "1428728.mmaster02"
CORRELATION = "HND-C22R-B45KOUT-20261215-001"
CONTINUATION = "HND-C22R-C07B45K-20261215-001"
REVIEW_SHA = "A03C67306FFE0614568B9CA1F5F6119CADDC623787FD9FED036AD1BE558017FB"
CONT_REVIEW_SHA = "75F913236CA25BC9354A4EBA6B75524117A657CB7BD02E2F25C6528F633921EC"
ALLOWANCE_ID = "B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001"
CLASSIFICATION = ("TECHNICAL_DATACHECK_PASS_ATTEMPT_LOCAL_IDENTITY_CONSISTENT_"
                  "ARTIFACT_HASH_CLOSURE_COMPLETE_BOUND_V2")
RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1"
ATTEMPT_DIR = RUN_DIR + "/attempts/c3b45k_riks_dc_1428728.mmaster02"
JOB_ID = "C3_B45K_RIKS_SOLVE"
MANIFEST_NAME = "C3_B45K_RIKS_SOLVE_STANDALONE_V3_AUTHORIZATION.json"
REVIEW_NAME = "C3_B45K_RIKS_SOLVE_SCIENTIFIC_REVIEW.json"
REVIEW_REPO_PATH = "project_coordination/standalone_solve_fixtures/" + REVIEW_NAME

PBS_TEMPLATE = """#!/bin/bash
# C3-B45K-FIXED-RIKS-FORWARD-SOLVE-V1 — QUALIFICATION LAUNCH COPY derived from
# the canonical B45K solve PBS (655FEC8E). Adds the mandatory fail-closed
# standalone SOLVE binding verifier invocation BEFORE the guarded Abaqus launch
# (ORCH45-A3-08). The final production PBS must implement the same launch
# contract (see B45K_PIN_CONTRACT_FOR_AGENT4.json).
# Authorization: HND-C22R-B45KOUT-20261215-001 GRANT (CONDITIONAL_SINGLE_EXECUTION),
# continued by HND-C22R-C07B45K-20261215-001 (RECOGNITION_AND_CONTINUATION), preserved
# UNCONSUMED by HND-C22R-C07RECON-20261215-001 and HND-C22R-ORCH45-20261215-001.
# 1 submission, 0 retries, 1 CPU/16GB/8h. Immutable deck B3E2494A, frozen UEL CE8D5EDC.
# Predecessor datacheck 1428728.mmaster02 (compute reservation RES-C3B45K-RIKS-DC-B3E249,
# controller reservation RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC). No datacheck repetition.
# PBS guard reservation: RES-C3B45K-RIKS-SOLVE-B3E249
#PBS -N C3_B45K_RIKS_SOLVE
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime=08:00:00
#PBS -q entry_imfdfkmq
#PBS -j oe
#PBS -r n
#PBS -o /scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/submit_C3_B45K_RIKS_SOLVE.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de
set -euo pipefail
RUN_DIR="/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1"
JOB_NAME="C3_B45K_RIKS_SOLVE"
INP_NAME="PK_C3_B45K_RIKS.inp"
UEL_NAME="f42_mixed_uel.for"
MANIFEST_NAME="C3_B45K_RIKS_SOLVE_STANDALONE_V3_AUTHORIZATION.json"
BINDING_NAME="M1_MC_C3_SOLVE_BINDING.json"
REVIEW_NAME="C3_STANDALONE_SOLVE_REVIEW.json"
RECEIPT_NAME="B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json"
OUTCOME_NAME="DC_OUTCOME.json"
VERIFICATION_NAME="DC_ATTEMPT_LOCAL_VERIFICATION.json"
SUBMISSION_NAME="DC_SUBMISSION_RECEIPT.json"
mkdir -p "${RUN_DIR}/attempts"
cd "${RUN_DIR}"
if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi
export JOB_NAME
export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"
source "${RUN_DIR}/job_notifications.sh"
notification_load_config
notification_install_terminal_trap
notify_start
if ! type module >/dev/null 2>&1; then source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true; fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
module load python/gcc/11.4.0/3.11.7
command -v ifort
# mandatory runtime identity checks (fail-closed before verifier/Abaqus)
ACTUAL_UEL=$(sha256sum "${RUN_DIR}/f42_mixed_uel.for" | awk '{print $1}')
ACTUAL_INP=$(sha256sum "${RUN_DIR}/PK_C3_B45K_RIKS.inp" | awk '{print $1}')
if [ "${ACTUAL_UEL,,}" != "ce8d5edcd2911dcb018bb15275271f874e7ea62b8fb48cf4a8297469a83acdd6" ]; then echo "ERROR UEL mismatch act=${ACTUAL_UEL}"; exit 1; fi
if [ "${ACTUAL_INP,,}" != "b3e2494ad4953ac9f0c2a9dfbdb09cd77bab1cb80f123b0dab74de215ee632c9" ]; then echo "ERROR INP mismatch act=${ACTUAL_INP}"; exit 1; fi
echo "Identity OK UEL=${ACTUAL_UEL} INP=${ACTUAL_INP}"
ATTEMPT_ID="c3b45k_riks_solve_${PBS_JOBID:-manual}"
ATTEMPT_DIR="${RUN_DIR}/attempts/${ATTEMPT_ID}"
mkdir -p "${ATTEMPT_DIR}"
STAGE_DIR="${ATTEMPT_DIR}/stage"
if [[ -e "${STAGE_DIR}" ]] && [[ -n "$(ls -A "${STAGE_DIR}" 2>/dev/null || true)" ]]; then
    echo "STAGING_NOT_EXCLUSIVE: ${STAGE_DIR} already populated" >&2
    exit 89
fi
mkdir -p "${STAGE_DIR}"
for name in "${INP_NAME}" "${UEL_NAME}" "n2_execution_guard.py" "job_notifications.sh" \\
            "case3_standalone_solve_binding.py" "${BINDING_NAME}" "${REVIEW_NAME}" "${MANIFEST_NAME}" \\
            "${RECEIPT_NAME}" "${OUTCOME_NAME}" "${VERIFICATION_NAME}" "${SUBMISSION_NAME}"; do
    cp -p "${RUN_DIR}/${name}" "${STAGE_DIR}/${name}"
done
# ---- Fail-closed pre-launch standalone SOLVE binding verification (exit 89 aborts before Abaqus) ----
cd "${STAGE_DIR}"
python3 "${STAGE_DIR}/case3_standalone_solve_binding.py" \\
    --attempt-dir "${STAGE_DIR}" \\
    --manifest "${STAGE_DIR}/${MANIFEST_NAME}" \\
    --binding "${STAGE_DIR}/${BINDING_NAME}" \\
    --inp "${STAGE_DIR}/${INP_NAME}" \\
    --uel "${STAGE_DIR}/${UEL_NAME}" \\
    --review "${STAGE_DIR}/${REVIEW_NAME}" \\
    --receipt "${STAGE_DIR}/${RECEIPT_NAME}" \\
    --outcome "${STAGE_DIR}/${OUTCOME_NAME}" \\
    --verification "${STAGE_DIR}/${VERIFICATION_NAME}" \\
    --submission-receipt "${STAGE_DIR}/${SUBMISSION_NAME}" \\
    --identity-out "${ATTEMPT_DIR}/C3_B45K_SOLVE_LAUNCH_IDENTITY.json"
RES_ID="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["reservation_id"])' "${ATTEMPT_DIR}/C3_B45K_SOLVE_LAUNCH_IDENTITY.json")"
if [[ -z "${RES_ID}" ]]; then echo "EMPTY_RESERVATION" >&2; exit 89; fi
echo "C3_STANDALONE_SOLVE_LAUNCH_BINDING_OK reservation=${RES_ID}"
# ---- Launch (guarded, exactly once; frozen PBS guard reservation identity) ----
python3 "${STAGE_DIR}/n2_execution_guard.py" run-watchdog \\
    --work-dir "${STAGE_DIR}" \\
    --stdout-log "${ATTEMPT_DIR}/C3_B45K_RIKS_SOLVE_stdout.log" \\
    --sta-path "${ATTEMPT_DIR}/C3_B45K_RIKS_SOLVE.sta" \\
    --inactivity-s 7200 --wall-s 28500 \\
    --exec-record "${ATTEMPT_DIR}/C3_B45K_RIKS_SOLVE_exec_record.json" \\
    --attempt-id "${ATTEMPT_ID}" \\
    --reservation-id "RES-C3B45K-RIKS-SOLVE-B3E249" \\
    -- abaqus job=C3_B45K_RIKS_SOLVE input="${INP_NAME}" user="${UEL_NAME}" cpus=1 memory="16 gb" interactive
echo "C3_B45K_RIKS_SOLVE_FINISHED"
"""


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def canonical(command):
    return " ".join(command.strip().split())


def main():
    FIX.mkdir(parents=True, exist_ok=True)
    copies = {
        "PK_C3_B45K_RIKS.inp": MODELS / "PK_C3_B45K_RIKS.inp",
        "f42_mixed_uel.for": MODELS / "f42_mixed_uel.for",
        "n2_execution_guard.py": MODELS / "n2_execution_guard.py",
        "job_notifications.sh": MODELS / "job_notifications.sh",
        "B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json":
            AGENT4 / "B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json",
        "DC_OUTCOME.json": B45KPREP / "DC_OUTCOME.json",
        "DC_ATTEMPT_LOCAL_VERIFICATION.json": B45KPREP / "DC_ATTEMPT_LOCAL_VERIFICATION.json",
        "DC_SUBMISSION_RECEIPT.json": B45KPREP / "DC_SUBMISSION_RECEIPT.json",
    }
    for name, src in copies.items():
        shutil.copyfile(src, FIX / name)
    shutil.copyfile(QDIR / "deployable/case3_standalone_solve_binding.py",
                    FIX / "case3_standalone_solve_binding.py")
    (FIX / "submit_C3_B45K_RIKS_SOLVE.pbs").write_bytes(
        PBS_TEMPLATE.replace("\r\n", "\n").encode("utf-8"))

    assert sha(FIX / "PK_C3_B45K_RIKS.inp") == DECK_SHA.lower()
    assert sha(FIX / "f42_mixed_uel.for") == UEL_SHA.lower()
    assert sha(FIX / "n2_execution_guard.py") == GUARD_SHA.lower()
    assert sha(FIX / "job_notifications.sh") == NOTIF_SHA.lower()
    assert sha(FIX / "B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json") == CLOSURE_SHA.lower()
    assert sha(FIX / "DC_OUTCOME.json") == OUTCOME_SHA.lower()
    assert sha(FIX / "DC_ATTEMPT_LOCAL_VERIFICATION.json") == VERIF_SHA.lower()
    assert sha(FIX / "DC_SUBMISSION_RECEIPT.json") == SUBMISSION_SHA.lower()
    verifier_sha = sha(FIX / "case3_standalone_solve_binding.py").upper()
    assert verifier_sha == sha(QDIR / "deployable/case3_standalone_solve_binding.py").upper()

    files = {
        "PK_C3_B45K_RIKS.inp": DECK_SHA.lower(),
        "f42_mixed_uel.for": UEL_SHA.lower(),
        "job_notifications.sh": NOTIF_SHA.lower(),
        "n2_execution_guard.py": GUARD_SHA.lower(),
        "submit_C3_B45K_RIKS_SOLVE.pbs": sha(FIX / "submit_C3_B45K_RIKS_SOLVE.pbs"),
        "case3_standalone_solve_binding.py": verifier_sha.lower(),
        "B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json": CLOSURE_SHA.lower(),
        "DC_OUTCOME.json": OUTCOME_SHA.lower(),
        "DC_ATTEMPT_LOCAL_VERIFICATION.json": VERIF_SHA.lower(),
        "DC_SUBMISSION_RECEIPT.json": SUBMISSION_SHA.lower(),
    }
    command = ('powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
               '-RemoteCommand "qsub -q entry_imfdfkmq ' + RUN_DIR + '/submit_C3_B45K_RIKS_SOLVE.pbs"')
    job = {
        "id": JOB_ID,
        "job_kind": "SOLVE",
        "purpose": ("QUALIFICATION FIXTURE of the B45K fixed-mesh (45,009 el) forward RIKS solve ONLY using "
                    "immutable deck PK_C3_B45K_RIKS.inp (B3E2494A) and frozen UEL f42_mixed_uel.for (CE8D5EDC); "
                    "1 CPU, 16 GB, 8 h maximum, 0 retries. Predecessor datacheck 1428728.mmaster02 is consumed "
                    "and MUST NOT be repeated."),
        "input": "PK_C3_B45K_RIKS.inp",
        "input_sha256": DECK_SHA.lower(),
        "user_subroutine": "f42_mixed_uel.for",
        "uel_sha256": UEL_SHA.lower(),
        "pbs": "submit_C3_B45K_RIKS_SOLVE.pbs",
        "datacheck": "C3_B45K_RIKS_DC.dat",
        "cpus": 1,
        "memory_gb": 16,
        "walltime_hours": 8,
        "queue": "entry_imfdfkmq",
        "execution": "single-rank serial",
        "max_submissions": 1,
        "retry": False,
        "depends_on": [],
        "pbs_guard_reservation_id": PBS_GUARD_RES,
        "command": command,
        "command_sha256": hashlib.sha256(canonical(command).encode()).hexdigest(),
        "external_predecessor_required": True,
        "external_predecessor_pbs_job_id": PRED_PBS,
        "external_predecessor_reservation": COMPUTE_RES,
        "external_predecessor_controller_reservation": CONTROLLER_RES,
        "external_predecessor_executed_manifest": EXECUTED_MANIFEST_SHA,
        "external_predecessor_compliance_classification": CLASSIFICATION,
        "external_predecessor_receipt_file": "B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json",
        "external_predecessor_receipt_sha256": CLOSURE_SHA,
        "external_predecessor_outcome_file": "DC_OUTCOME.json",
        "external_predecessor_outcome_sha256": OUTCOME_SHA,
        "external_predecessor_attempt_verification_file": "DC_ATTEMPT_LOCAL_VERIFICATION.json",
        "external_predecessor_attempt_verification_sha256": VERIF_SHA,
        "external_predecessor_submission_receipt_file": "DC_SUBMISSION_RECEIPT.json",
        "external_predecessor_submission_receipt_sha256": SUBMISSION_SHA,
    }
    manifest = {
        "batch_name": "M1_C3_B45K_RIKS_SOLVE_STANDALONE_V3_QUALIFICATION_BATCH",
        "campaign_id": "CASE3_FIXED_MESH_RIKS_REFERENCE",
        "operation_id": "B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V1",
        "adapter": "mode1-qualified-batch-v2",
        "execution_entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
        "scientific_scope": "MODE1",
        "technical_stage": "CASE3_METHOD_C_N2",
        "execution_boundary_classification": "STANDALONE_CASE3_SOLVE_EXTERNAL_PREDECESSOR_B45K_V3_QUALIFICATION",
        "automatic_retry": False,
        "max_submissions": 1,
        "job_count": 1,
        "retry": False,
        "remote_run_dir": RUN_DIR,
        "standalone_solve_contract": "CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1",
        "standalone_solve_contract_key": "B45K",
        "external_predecessor_required": True,
        "external_predecessor_pbs_job_id": PRED_PBS,
        "external_predecessor_reservation": COMPUTE_RES,
        "external_predecessor_controller_reservation": CONTROLLER_RES,
        "external_predecessor_executed_manifest": EXECUTED_MANIFEST_SHA,
        "external_predecessor_compliance_classification": CLASSIFICATION,
        "external_predecessor_receipt_file": "B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json",
        "external_predecessor_receipt_sha256": CLOSURE_SHA,
        "external_predecessor_outcome_file": "DC_OUTCOME.json",
        "external_predecessor_outcome_sha256": OUTCOME_SHA,
        "external_predecessor_attempt_verification_file": "DC_ATTEMPT_LOCAL_VERIFICATION.json",
        "external_predecessor_attempt_verification_sha256": VERIF_SHA,
        "external_predecessor_submission_receipt_file": "DC_SUBMISSION_RECEIPT.json",
        "external_predecessor_submission_receipt_sha256": SUBMISSION_SHA,
        "input_sha256": DECK_SHA,
        "uel_sha256": UEL_SHA,
        "authorization_correlation_id": CORRELATION,
        "authorization_review_sha256": REVIEW_SHA,
        "continuation_review_correlation_id": CONTINUATION,
        "continuation_authorization_review_sha256": CONT_REVIEW_SHA,
        "allowance_id": ALLOWANCE_ID,
        "allowance_max_submissions": 1,
        "files": files,
        "jobs": [job],
        "hypothesis": ("QUALIFICATION FIXTURE: a single fixed-mesh forward RIKS solve with the frozen production UEL "
                       "CE8D5EDC and immutable B3E2494A deck acquires the authentic post-peak reference response."),
        "acceptance": ("Exactly one forward-solve PBS consumed once; zero retries; authentic chronological "
                       "STA/DAT/ODB/uel_energy_balance.csv artifacts preserved in the attempt dir."),
        "review_correlation_id": CORRELATION,
        "dependency_review_path": REVIEW_REPO_PATH,
        "dependency_thresholds": {"datacheck_error_count": 0},
        "required_state_checks": ["deck_uel_identity_preserved"],
        "submission_authorized": False,
        "solve_authorized": False,
        "activation": ("QUALIFICATION_FIXTURE_ONLY (Agent 3 offline B45K standalone SOLVE qualification, ORCH45 "
                       "B45K_STANDALONE_SOLVE_PIN_AND_DEPLOYMENT_CLOSURE_V3). NOT a production submission "
                       "manifest; the final V3 B45K manifest must be produced by Agent 4 per "
                       "B45K_PIN_CONTRACT_FOR_AGENT4.json."),
        "qualification_fixture": True,
    }
    mbytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    manifest_path = FIX / MANIFEST_NAME
    manifest_path.write_bytes(mbytes)
    key = hashlib.sha256(mbytes).hexdigest()

    review = {
        "qualification_fixture": "SYNTHETIC_CONTROLLER_QUALIFICATION_FIXTURE_NOT_PRODUCTION_SCIENTIFIC_EVIDENCE",
        "scientific_review": "PASS",
        "batch_manifest_sha256": key,
        "terminal_exit_status": 0,
        "reviewed_by": "AGENT3_OFFLINE_QUALIFICATION_FIXTURE",
        "evidence_report": "results/validation/case3_orchestration/agent4_b45k/B45K_V2_MANIFEST_BINDING_RECORD.json",
        "authorization_correlation_id": CORRELATION,
        "predecessor_pbs_job_id": PRED_PBS,
        "predecessor_reservation_id": COMPUTE_RES,
        "datacheck_receipt_sha256": CLOSURE_SHA,
        "external_predecessor_executed_manifest": "7FC47681",
        "metrics": {"datacheck_error_count": 0},
        "state_checks": {"deck_uel_identity_preserved": True},
        "evidence_hashes": {
            "inp": DECK_SHA,
            "uel": UEL_SHA,
            "dat": DAT_SHA,
            "receipt": CLOSURE_SHA,
        },
        "local_evidence_paths": {
            "receipt": "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json",
        },
    }
    review_path = FIX / REVIEW_NAME
    review_path.write_bytes((json.dumps(review, indent=2) + "\n").encode("utf-8"))

    identities = {
        "note": "Built by build_fixture.py; deterministic B45K qualification fixture identities.",
        "manifest_file": MANIFEST_NAME,
        "manifest_sha256": key,
        "review_file": REVIEW_NAME,
        "review_sha256": sha(review_path),
        "pbs_file": "submit_C3_B45K_RIKS_SOLVE.pbs",
        "pbs_sha256": sha(FIX / "submit_C3_B45K_RIKS_SOLVE.pbs"),
        "files": files,
        "command_sha256": job["command_sha256"],
        "remote_run_dir": RUN_DIR,
        "job_id": JOB_ID,
        "named_job_identity": "CASE3_FIXED_MESH_RIKS_REFERENCE::C3_B45K_RIKS::SOLVE",
        "allowance_id": ALLOWANCE_ID,
        "continuation_authorization_correlation_id": CONTINUATION,
        "verifier_sha256": verifier_sha,
    }
    (FIX / "FIXTURE_IDENTITIES.json").write_text(json.dumps(identities, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(identities, indent=2))


if __name__ == "__main__":
    main()
