#!/usr/bin/env python3
"""Build the deterministic offline qualification fixture for the Case 3
standalone SOLVE external-predecessor contract (Agent 3, iter42 ORCH42-03).

Everything written under ../fixtures is a SYNTHETIC CONTROLLER-QUALIFICATION
FIXTURE. The physical inputs (deck, UEL, guard, notifications, accepted
predecessor receipt, Decision A review record) are byte copies of the real
repository artifacts; the scientific review JSON is a synthetic fixture that
exists only to exercise the controller gate and is never production evidence.
"""
import hashlib
import json
import pathlib
import shutil

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
QDIR = REPO / "results/validation/case3_orchestration/agent3_standalone_solve_v1"
FIX = QDIR / "fixtures"
PREP = REPO / "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep"

DECK_SHA = "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366"
UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
GUARD_SHA = "E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21"
NOTIF_SHA = "41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11"
RECEIPT_SHA = "3E5B6BF8D2C50909592920A3DEA697C28CBB2D96922CE1F9E729D7FF8AC59724"
DECISION_REVIEW_SHA = "75F913236CA25BC9354A4EBA6B75524117A657CB7BD02E2F25C6528F633921EC"
DAT_SHA = "45F1D8ACBC6538EE4990F76242497BF7C024AAC47DE0B467AF388640761D6052"
MSG_SHA = "E6CBBBACEE2ADC486A9001D80AD638A3A71EBD40D07D5D3666CDE3FE477A9C15"
CORRELATION = "HND-C22R-C07B45K-20261215-001"
RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_325_prosp/c07_standalone_solve"
JOB_ID = "C3_PROSP_C07_SOLVE"
ALLOWANCE_ID = "C07_FORWARD_SOLVE_CONDITIONAL_HND-C22R-C07B45K-20261215-001"

PBS_TEMPLATE = """#!/bin/bash
#PBS -N C3_PROSP_C07_SOLVE
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime=02:00:00
#PBS -q entry_imfdfkmq
#PBS -j oe
#PBS -r n
#PBS -o /scratchtemp/pr21vyci/runs/mode1_325_prosp/c07_standalone_solve/submit_C3_PROSP_C07_SOLVE.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de

# C07 standalone forward SOLVE with accepted external predecessor (iter42
# ORCH42-03 qualification template). The accepted predecessor identity is NOT
# hardcoded here: it is verified against the engine-deployed
# M1_MC_C3_SOLVE_BINDING.json produced pre-qsub by Submit-Mode1Batch.ps1, and
# the fail-closed verifier aborts (exit 89) before any solver launch on
# missing, stale, unrelated or modified evidence.
set -euo pipefail
RUN_DIR="/scratchtemp/pr21vyci/runs/mode1_325_prosp/c07_standalone_solve"
JOB_NAME="C3_PROSP_C07_SOLVE"
INP_NAME="PK_METHOD_C_CASE3_CYCLE7.inp"
UEL_NAME="f42_mixed_uel.for"
MANIFEST_NAME="C3_PROSP_C07_STANDALONE_SOLVE_AUTHORIZATION.json"
BINDING_NAME="M1_MC_C3_SOLVE_BINDING.json"
REVIEW_NAME="C3_STANDALONE_SOLVE_REVIEW.json"
RECEIPT_NAME="C3_PROSP_C07_DC_RECEIPT.json"
mkdir -p "${RUN_DIR}/attempts"
cd "${RUN_DIR}"
if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi
export JOB_NAME
export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"
source "${RUN_DIR}/job_notifications.sh"
notification_load_config
notification_install_terminal_trap
notify_start
if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort
ATTEMPT_ID="c3prosp_c07_solve_${PBS_JOBID:-manual}"
ATTEMPT_DIR="${RUN_DIR}/attempts/${ATTEMPT_ID}"
STAGE_DIR="${ATTEMPT_DIR}/stage"
mkdir -p "${ATTEMPT_DIR}"
if [[ -e "${STAGE_DIR}" ]] && [[ -n "$(ls -A "${STAGE_DIR}" 2>/dev/null || true)" ]]; then
    echo "STAGING_NOT_EXCLUSIVE: ${STAGE_DIR} already populated" >&2
    exit 89
fi
mkdir -p "${STAGE_DIR}"
for name in "${INP_NAME}" "${UEL_NAME}" "n2_execution_guard.py" "job_notifications.sh" "case3_standalone_solve_binding.py" "${BINDING_NAME}" "${REVIEW_NAME}" "${RECEIPT_NAME}" "${MANIFEST_NAME}"; do
    cp -p "${RUN_DIR}/${name}" "${STAGE_DIR}/${name}"
done
# ---- Fail-closed pre-launch binding verification (exit 89 aborts before Abaqus) ----
cd "${STAGE_DIR}"
python3 "${STAGE_DIR}/case3_standalone_solve_binding.py" \
    --attempt-dir "${STAGE_DIR}" \
    --manifest "${STAGE_DIR}/${MANIFEST_NAME}" \
    --binding "${STAGE_DIR}/${BINDING_NAME}" \
    --inp "${STAGE_DIR}/${INP_NAME}" \
    --uel "${STAGE_DIR}/${UEL_NAME}" \
    --review "${STAGE_DIR}/${REVIEW_NAME}" \
    --receipt "${STAGE_DIR}/${RECEIPT_NAME}" \
    --identity-out "${ATTEMPT_DIR}/C3_SOLVE_LAUNCH_IDENTITY.json"
RES_ID="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["solve_reservation_id"])' "${STAGE_DIR}/${BINDING_NAME}")"
if [[ -z "${RES_ID}" ]]; then echo "EMPTY_RESERVATION" >&2; exit 89; fi
# ---- Launch (guarded, exactly once) ----
python3 "${STAGE_DIR}/n2_execution_guard.py" run-watchdog \
    --work-dir "${STAGE_DIR}" \
    --stdout-log "${ATTEMPT_DIR}/C3_PROSP_C07_SOLVE_stdout.log" \
    --sta-path "${ATTEMPT_DIR}/C3_PROSP_C07_SOLVE.sta" \
    --inactivity-s 7200 --wall-s 6900 \
    --exec-record "${ATTEMPT_DIR}/C3_PROSP_C07_SOLVE_exec_record.json" \
    --attempt-id "${ATTEMPT_ID}" \
    --reservation-id "${RES_ID}" \
    -- abaqus job=C3_PROSP_C07_SOLVE input="${INP_NAME}" user="${UEL_NAME}" cpus=1 memory="16 gb" interactive
echo "C3PROSP_C07_SOLVE_FINISHED reservation=${RES_ID}"
"""


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def canonical(command):
    return " ".join(command.strip().split())


def main():
    FIX.mkdir(parents=True, exist_ok=True)
    # Byte copies of real physical artifacts.
    copies = {
        "PK_METHOD_C_CASE3_CYCLE7.inp": PREP / "PK_METHOD_C_CASE3_CYCLE7.inp",
        "f42_mixed_uel.for": PREP / "f42_mixed_uel.for",
        "n2_execution_guard.py": PREP / "n2_execution_guard.py",
        "job_notifications.sh": PREP / "job_notifications.sh",
        "C3_PROSP_C07_DC_RECEIPT.json": PREP / "C3_PROSP_C07_DC_RECEIPT.json",
    }
    for name, src in copies.items():
        shutil.copyfile(src, FIX / name)
    shutil.copyfile(QDIR / "deployable/case3_standalone_solve_binding.py",
                    FIX / "case3_standalone_solve_binding.py")
    (FIX / "submit_C3_PROSP_C07_SOLVE.pbs").write_bytes(
        PBS_TEMPLATE.replace("\r\n", "\n").encode("utf-8"))

    assert sha(FIX / "PK_METHOD_C_CASE3_CYCLE7.inp") == DECK_SHA.lower()
    assert sha(FIX / "f42_mixed_uel.for") == UEL_SHA.lower()
    assert sha(FIX / "n2_execution_guard.py") == GUARD_SHA.lower()
    assert sha(FIX / "job_notifications.sh") == NOTIF_SHA.lower()
    assert sha(FIX / "C3_PROSP_C07_DC_RECEIPT.json") == RECEIPT_SHA.lower()

    files = {
        "PK_METHOD_C_CASE3_CYCLE7.inp": DECK_SHA.lower(),
        "f42_mixed_uel.for": UEL_SHA.lower(),
        "n2_execution_guard.py": GUARD_SHA.lower(),
        "job_notifications.sh": NOTIF_SHA.lower(),
        "C3_PROSP_C07_DC_RECEIPT.json": RECEIPT_SHA.lower(),
        "case3_standalone_solve_binding.py": sha(FIX / "case3_standalone_solve_binding.py"),
        "submit_C3_PROSP_C07_SOLVE.pbs": sha(FIX / "submit_C3_PROSP_C07_SOLVE.pbs"),
    }
    command = ('powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
               '-RemoteCommand "qsub -q entry_imfdfkmq ' + RUN_DIR + '/submit_C3_PROSP_C07_SOLVE.pbs"')
    job = {
        "id": JOB_ID,
        "job_kind": "SOLVE",
        "purpose": ("Standalone C07 forward RIKS solve on the accepted fresh-receiver C07 datacheck "
                    "(job 1428732.mmaster02, reservation RES-C3PROSP-C07-DC-325) under the existing "
                    "conditional Decision A allowance; 1 CPU, 16 GB, 2 h; detector OBSERVATION-ONLY; "
                    "no automatic retries; single launch."),
        "input": "PK_METHOD_C_CASE3_CYCLE7.inp",
        "user_subroutine": "f42_mixed_uel.for",
        "pbs": "submit_C3_PROSP_C07_SOLVE.pbs",
        "cpus": 1,
        "memory_gb": 16,
        "walltime_hours": 2,
        "queue": "entry_imfdfkmq",
        "execution": "single-rank serial",
        "max_submissions": 1,
        "depends_on": [],
        "command": command,
        "command_sha256": hashlib.sha256(canonical(command).encode()).hexdigest(),
        "reservation_source": "M1_MC_C3_SOLVE_BINDING.json",
    }
    manifest = {
        "batch_name": "M1_C3_PROSP_C07_STANDALONE_SOLVE_BATCH",
        "campaign_id": "CASE3_PROSPECTIVE_VALIDATION",
        "adapter": "mode1-qualified-batch-v2",
        "execution_entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
        "scientific_scope": "MODE1",
        "technical_stage": "CASE3_METHOD_C_N2",
        "execution_boundary_classification": "STANDALONE_CASE3_SOLVE_EXTERNAL_PREDECESSOR",
        "automatic_retry": False,
        "max_submissions": 1,
        "remote_run_dir": RUN_DIR,
        "standalone_solve_contract": "CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1",
        "standalone_solve_contract_key": "C07",
        "external_predecessor_required": True,
        "external_predecessor_pbs_job_id": "1428732.mmaster02",
        "external_predecessor_reservation": "RES-C3PROSP-C07-DC-325",
        "external_predecessor_executed_manifest": "C0AAB3F7",
        "external_predecessor_compliance_classification": "TECHNICAL_PASS_WITH_DISCLOSED_PRE_R2_NONCOMPLIANCE",
        "external_predecessor_receipt_file": "C3_PROSP_C07_DC_RECEIPT.json",
        "external_predecessor_receipt_sha256": RECEIPT_SHA,
        "input_sha256": DECK_SHA,
        "uel_sha256": UEL_SHA,
        "authorization_correlation_id": CORRELATION,
        "authorization_review_sha256": DECISION_REVIEW_SHA,
        "allowance_id": ALLOWANCE_ID,
        "allowance_max_submissions": 1,
        "files": files,
        "jobs": [job],
        "hypothesis": ("C07 forward RIKS continuation from the accepted fresh-receiver C07 datacheck "
                       "state proceeds with accepted increments."),
        "acceptance": ("Accepted forward increments with terminal RF2/U2/LPF recorded; no severance or "
                       "causal claim from this single cell; detector observation-only."),
        "review_correlation_id": CORRELATION,
        "dependency_review_path": "project_coordination/standalone_solve_fixtures/C3_PROSP_C07_SOLVE_SCIENTIFIC_REVIEW.json",
        "dependency_thresholds": {"datacheck_error_count": 0},
        "required_state_checks": ["deck_uel_identity_preserved"],
        "submission_authorized": False,
        "solve_authorized": False,
        "activation": ("QUALIFICATION_FIXTURE_ONLY (Agent 3 offline controller qualification, iter42 "
                       "ORCH42-03). NOT a production submission manifest; production activation "
                       "requires coordinator acceptance of the deployed controller + exact manifest."),
        "qualification_fixture": True,
    }
    mbytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    manifest_path = FIX / "C3_PROSP_C07_STANDALONE_SOLVE_AUTHORIZATION.json"
    manifest_path.write_bytes(mbytes)
    key = hashlib.sha256(mbytes).hexdigest()

    review = {
        "qualification_fixture": "SYNTHETIC_CONTROLLER_QUALIFICATION_FIXTURE_NOT_PRODUCTION_SCIENTIFIC_EVIDENCE",
        "scientific_review": "PASS",
        "batch_manifest_sha256": key,
        "terminal_exit_status": 0,
        "reviewed_by": "AGENT3_OFFLINE_QUALIFICATION_FIXTURE",
        "evidence_report": "results/validation/case3_orchestration/agent1_c07/C07_DEFECT_CLOSURE_RECORD_V2.json",
        "authorization_correlation_id": CORRELATION,
        "predecessor_pbs_job_id": "1428732.mmaster02",
        "predecessor_reservation_id": "RES-C3PROSP-C07-DC-325",
        "datacheck_receipt_sha256": RECEIPT_SHA,
        "external_predecessor_executed_manifest": "C0AAB3F7",
        "metrics": {"datacheck_error_count": 0},
        "state_checks": {"deck_uel_identity_preserved": True},
        "evidence_hashes": {
            "inp": DECK_SHA,
            "uel": UEL_SHA,
            "dat": DAT_SHA,
            "receipt": RECEIPT_SHA,
        },
        "local_evidence_paths": {
            "receipt": "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/C3_PROSP_C07_DC_RECEIPT.json",
        },
    }
    review_path = FIX / "C3_PROSP_C07_SOLVE_SCIENTIFIC_REVIEW.json"
    review_path.write_bytes((json.dumps(review, indent=2) + "\n").encode("utf-8"))

    identities = {
        "note": "Built by build_fixture.py; deterministic fixture identities.",
        "manifest_file": manifest_path.name,
        "manifest_sha256": key,
        "review_file": review_path.name,
        "review_sha256": sha(review_path),
        "files": files,
        "command_sha256": job["command_sha256"],
        "remote_run_dir": RUN_DIR,
        "job_id": JOB_ID,
    }
    (FIX / "FIXTURE_IDENTITIES.json").write_text(json.dumps(identities, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(identities, indent=2))


if __name__ == "__main__":
    main()
