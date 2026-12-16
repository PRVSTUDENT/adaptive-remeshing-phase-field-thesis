#!/usr/bin/env python3
"""Forensic classification of native PBS job 1429286.mmaster02 (PK_C1_C00_EXP5R1_DONOR_V2_DC)
and build of corrected P0 Case 1 C00 Admissible Donor V3 package (zero physics/UEL/mesh changes).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import shared_deck_and_pkg_builder_v2 as bld  # noqa: E402
import build_p0_case1_exp5_r1_package as p0v1  # noqa: E402
import build_p0_case1_exp5_r1_v2_package as p0v2  # noqa: E402

EV_1429286 = HERE / "native_p0_c1_1429286_dc_failure_evidence"
V2_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v2"
V3_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3"


def sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def write_1429286_forensics() -> Path:
    qstat_txt = (EV_1429286 / "qstat_xf_1429286.txt").read_text(encoding="utf-8")
    pbs_log = (EV_1429286 / "submit_PK_C1_C00_EXP5R1_DONOR_V2_DC.log").read_text(encoding="utf-8")
    dat_txt = (EV_1429286 / "PK_C1_C00_EXP5R1_DONOR_V2_DC.dat").read_text(encoding="utf-8")
    msg_txt = (EV_1429286 / "PK_C1_C00_EXP5R1_DONOR_V2_DC.msg").read_text(encoding="utf-8")
    ex = json.loads((EV_1429286 / "PK_C1_C00_EXP5R1_DONOR_V2_DC_exec_record.json").read_text(encoding="utf-8"))
    harv = json.loads((EV_1429286 / "SOURCE_HARVEST_MANIFEST.json").read_text(encoding="utf-8"))

    assert "Exit_status = 2" in qstat_txt
    assert ex["returncode"] == 0
    assert "ANALYSIS DATACHECK COMPLETE" in dat_txt
    assert "A6-EXP_V1: obstacle authenticated, nnode=    2988 nelem=    2906" in msg_txt
    assert "UR3" not in dat_txt and "N_RP" not in "".join(
        ln for ln in dat_txt.splitlines() if "WARNING" in ln
    )
    assert "n2_execution_guard.py verify-datacheck: error: the following arguments are required:" in pbs_log

    forensics = {
        "schema": "P0_C1_1429286_DC_FAILURE_FORENSICS_V1",
        "pbs_job_id": "1429286.mmaster02",
        "job_name": "PK_C1_C00_EXP5R1_DONOR_V2_DC",
        "consumed_reservation_id": "RES-M1P0-C1-C00-EXP5R1-V2-DC-0001",
        "controller_reservation_id": "RES-M1C3-N2-84CFF4E506A1-PK_C1_C00_EXP5R1_DONOR_V2_DC",
        "scheduler_exit_status": 2,
        "scheduler_walltime": "00:00:18",
        "scheduler_cput": "00:00:11",
        "abaqus_datacheck_returncode": ex["returncode"],
        "abaqus_datacheck_wall_s": ex["wall_s"],
        "abaqus_datacheck_complete_banner_present": True,
        "obstacle_authenticated_in_msg": True,
        "obstacle_nnode": 2988,
        "obstacle_nelem": 2906,
        "forrtl_errors_count": 0,
        "ur3_warnings_count": 0,
        "nrp_dof1_warnings_count": 0,
        "dat_warning_count": 8,
        "dat_warning_explanation": "All 8 warnings are identical '*WARNING: THE *ELEMENT OUTPUT OPTION IS NOT SUPPORTED FOR USER ELEMENTS' (4 user element types U1..U4 across Step 1 and Step 2).",
        "large_obstacle_upload_fallback_succeeded": True,
        "failure_classification": "PBS_WRAPPER_VERIFY_DATACHECK_STALE_CLI_ARGPARSE_EXIT_2",
        "root_cause": (
            "V2 DC PBS script (submit_PK_C1_C00_EXP5R1_DONOR_V2_DC.pbs) invoked n2_execution_guard.py verify-datacheck "
            "using legacy V1 helper arguments (--binding / --work-dir / --solve-job / --inp / --dc-rc / --out-json) "
            "instead of the required PKG312_R2_N2_DATACHECK_RECEIPT_V1 flags (--attempt-id / --reservation-id / --attempt-dir / "
            "--dc-dat / --dc-msg / --dc-stdout / --attempt-inp / --attempt-uel / --manifest-sha256 / --pbs-job-id / "
            "--binding-json / --receipt-out), causing argparse exit code 2 AFTER Abaqus 2023 datacheck already finished cleanly."
        ),
        "corrective_fix": (
            "Preserve P0_case1_c00_exp5_r1_donor_v2 and consumed reservation RES-M1P0-C1-C00-EXP5R1-V2-DC-0001 untouched. "
            "Create distinct P0_case1_c00_exp5_r1_donor_v3 (PK_C1_C00_EXP5R1_DONOR_V3_DC / PK_C1_C00_EXP5R1_DONOR_V3) keeping "
            "EXP_V5_R1 (40D3803C) and all physical mesh/BC/amplitude parameters identical, while replacing submit_*_V3_DC.pbs "
            "verify-datacheck block with the proven G0 R1 1429275 invocation + direct PBS-parsed offline CLI execution test."
        ),
        "harvest_manifest": harv,
    }
    out_j = EV_1429286 / "P0_C1_1429286_FAILURE_FORENSICS.json"
    out_j.write_text(json.dumps(forensics, indent=2) + "\n", encoding="utf-8")

    out_m = EV_1429286 / "P0_C1_1429286_FAILURE_FORENSICS.md"
    out_m.write_text(
        f"""# Native `1429286.mmaster02` (`PK_C1_C00_EXP5R1_DONOR_V2_DC`) Failure Forensics

- **PBS Job**: `1429286.mmaster02` (`job_state=F`, `Exit_status=2`, `walltime=00:00:18`, `cput=00:00:11`)
- **Consumed Reservation**: `RES-M1P0-C1-C00-EXP5R1-V2-DC-0001` (preserved permanently)
- **Abaqus 2023 Datacheck**: **`returncode=0` (`ANALYSIS DATACHECK COMPLETE`)**, obstacle authenticated (`2988` nodes, `2906` elements, `21930AC3...`), `0` `forrtl` errors, `0` `UR3` warnings, `0` `N_RP` warnings, `104,996`-byte `cb_obstacle_v1.txt` uploaded cleanly via V10R2 `Submit-Mode1Batch.ps1` `-UploadFile`.
- **Exact Exit-2 Defect**: `submit_PK_C1_C00_EXP5R1_DONOR_V2_DC.pbs:44` passed stale argparse flags (`--binding --work-dir --solve-job --inp --dc-rc --out-json`) to `n2_execution_guard.py verify-datacheck`, failing in `argparse` after Abaqus had already completed cleanly.
- **Remediation**: Distinct corrective package **`P0_case1_c00_exp5_r1_donor_v3`** (`EXP_V5_R1` `40D3803C` unchanged) matching proven G0 R1 `1429275` `verify-datacheck` invocation + offline test executing the exact bash line parsed from `.pbs`.
""",
        encoding="utf-8",
    )
    return out_j


def update_checkpoint_contract_v2(out_path: Path) -> str:
    """Incorporate HND-005 P0-NATIVE-MEASUREMENT-01..03 clarifications explicitly."""
    c = json.loads(out_path.read_text(encoding="utf-8"))
    c["schema"] = "P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT_V2"
    c["closes"] = ["P0-R02", "P0-R03", "P0-NATIVE-MEASUREMENT-01", "P0-NATIVE-MEASUREMENT-02", "P0-NATIVE-MEASUREMENT-03"]
    c["target_job"] = "PK_C1_C00_EXP5R1_DONOR_V3"
    c["selected_donor_checkpoint"]["no_sdv2_substitution_rule"] = (
        "Rounded float32 overlay SDV2 is NEVER substituted for authenticated 64-bit committed GP history. "
        "Authenticate the complete serialized 11,624-slot snapshot history array (4*2,906) and digest, while "
        "explicitly distinguishing the 11,360 active physical material history points (2,818 Q4 x 4 GPs = 11,272 "
        "+ 88 T3 x 1 GP = 88) from the 264 additional T3 storage slots (88 T3 x slots 2..4). Compare ODB SDV2 "
        "only at the 11,360 active supported integration points, audit the 264 T3 storage slots per the UEL ABI, "
        "and reconstruct Q4 bilinear vs T3 linear integration-point damage without inventing nonexistent T3 GPs."
    )
    g1 = c["mandatory_transfer_admission_gates"]["G_CKPT_01_newly_committed_mechanical_equilibrium"]
    g1["displacement_provenance_requirement"] = (
        "P0-NATIVE-MEASUREMENT-02: Bind mechanical U1/U2, nodal U3, committed history, reactions, step/inc/time, "
        "and mesh identity to the exact same Step-1 terminal state using full available precision; if rounded DAT/ODB "
        "cannot certify <= 1e-7 kN, classify explicitly as UNVERIFIED or FAIL rather than relaxing tolerance."
    )
    g4 = c["mandatory_transfer_admission_gates"]["G_CKPT_04_authenticated_64bit_snapshot_provenance"]
    g4["active_physical_history_points"] = 11360
    g4["allocated_snapshot_history_slots"] = 11624
    g4["additional_t3_storage_slots"] = 264
    g4["requirements"] = [
        "cb_committed_state_v3.bin and cb_hold_receipt_v3.manifest exist at Step-1 terminal increment",
        "Independent Python Fortran-IMIX8 recomputation matches IH, IH2 (obstacle), and IH3 (connectivity) bit-for-bit across all 11,624 history slots and 2,988 nodes",
        "Snapshot step/inc/u2 match selected donor checkpoint identically",
        "All 11,360 active physical SV_H_COMMITTED points (11,272 Q4 + 88 T3) match FREQ=1 ODB SDV2 within float32 precision; remaining 264 T3 storage slots audited separately per UEL ABI",
        "All 2,988 64-bit DN_C values match DAT nodal U3 within 1PE14.7 8-digit print precision (<= 1e-7)",
    ]
    g6 = c["mandatory_transfer_admission_gates"]["G_CKPT_06_explicit_incremental_energy_accounting"]
    g6["requirements"] = [
        "Report fixed-stiffness elastic identity |E_el - 0.5*RF2*u2| separately as diagnostic only (NOT work-energy balance)",
        "Compute incremental and cumulative trapezoidal external work dW_ext = 0.5*(RF2_{k-1}+RF2_k)*(u2_k - u2_{k-1}) vs dE_el + dE_frac separately for Step-1 ramp, Step-1 constant-u2 hold, and Step-2 continuation",
        "Preserve raw errors > 1e-7 kN*mm; assess reaction, damage increment, history increment, committed mechanical residual, phase stationarity, and energy stabilization together during hold without conflating fixed hold increment count with equilibrium convergence (P0-NATIVE-MEASUREMENT-03)",
    ]
    out_path.write_text(json.dumps(c, indent=2) + "\n", encoding="utf-8")
    return sha256_upper(out_path)


def build_v3_dc_pbs(
    pbs_path: Path,
    *,
    job_base: str,
    run_dir: str,
    inp_name: str,
    uel_name: str,
    reservation_id: str,
    expected_inp_sha256: str,
    expected_uel_sha256: str,
) -> str:
    """Exact G0 R1 1429275-proven DC PBS wrapper invoking n2_execution_guard verify-datacheck correctly."""
    job_id = f"{job_base}_DC"
    lines = [
        "#!/bin/bash",
        f"#PBS -N {job_id}",
        "#PBS -l select=1:ncpus=1:mem=16gb",
        "#PBS -l walltime=01:00:00",
        "#PBS -q entry_imfdfkmq",
        "#PBS -j oe",
        "#PBS -r n",
        f"#PBS -o {run_dir}/submit_{job_id}.log",
        "#PBS -m abe",
        "#PBS -M pr21vyci@mailserver.tu-freiberg.de",
        "",
        "set -euo pipefail",
        f'RUN_DIR="{run_dir}"',
        'mkdir -p "${RUN_DIR}/attempts"',
        'cd "${RUN_DIR}"',
        'if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi',
        f'export JOB_NAME="{job_id}"',
        'export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"',
        'source "${RUN_DIR}/job_notifications.sh"',
        "notification_load_config",
        "notification_install_terminal_trap",
        "notify_start",
        "if ! type module >/dev/null 2>&1; then",
        "    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true",
        "fi",
        "module purge",
        "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023",
        "module load python/gcc/11.4.0/3.11.7",
        "command -v ifort",
        f'ATTEMPT_ID="{job_id.lower()}_${{PBS_JOBID:-manual}}"',
        'ATTEMPT_DIR="${RUN_DIR}/attempts/${ATTEMPT_ID}"',
        'mkdir -p "${ATTEMPT_DIR}"',
        f'cp -p "${{RUN_DIR}}/{inp_name}" "${{ATTEMPT_DIR}}/{inp_name}"',
        f'cp -p "${{RUN_DIR}}/{uel_name}" "${{ATTEMPT_DIR}}/{uel_name}"',
        "for CF in cb_exec_mode_v3.txt cb_exec_mode_v3.sha256 cb_attempt_auth_v1.txt cb_attempt_auth_v1.sha256 cb_obstacle_v1.txt cb_obstacle_v1.sha256; do",
        '    cp -p "${RUN_DIR}/${CF}" "${ATTEMPT_DIR}/${CF}"',
        "done",
        'cd "${ATTEMPT_DIR}"',
        "WD_RC=0",
        f'python3 "${{RUN_DIR}}/n2_execution_guard.py" run-watchdog --work-dir "${{ATTEMPT_DIR}}" --stdout-log "${{ATTEMPT_DIR}}/{job_id}_stdout.log" --sta-path "${{ATTEMPT_DIR}}/{job_id}.sta" --inactivity-s 1800 --wall-s 3300 --no-sta-watchdog --exec-record "${{ATTEMPT_DIR}}/{job_id}_exec_record.json" --attempt-id "${{ATTEMPT_ID}}" --reservation-id "{reservation_id}" -- abaqus job={job_id} input="{inp_name}" user="{uel_name}" cpus=1 memory="16 gb" datacheck interactive || WD_RC=$?',
        f'if [[ -f "${{ATTEMPT_DIR}}/{job_id}_exec_record.json" ]]; then cp -p "${{ATTEMPT_DIR}}/{job_id}_exec_record.json" "${{RUN_DIR}}/{job_id}_exec_record.json"; fi',
        f'if [[ -f "${{ATTEMPT_DIR}}/{job_id}.dat" ]]; then cp -p "${{ATTEMPT_DIR}}/{job_id}.dat" "${{RUN_DIR}}/{job_id}.dat"; fi',
        'if [[ ! -f "${RUN_DIR}/M1_G0_DC_BINDING.json" ]]; then echo "MISSING_M1_G0_DC_BINDING" >&2; exit 89; fi',
        'cp -p "${RUN_DIR}/M1_G0_DC_BINDING.json" "${ATTEMPT_DIR}/M1_G0_DC_BINDING.json"',
        'G0_MAN_SHA="$(python3 -c \'import json,sys; print(str(json.load(open(sys.argv[1],encoding="utf-8"))["manifest_sha256"]).upper())\' "${ATTEMPT_DIR}/M1_G0_DC_BINDING.json")"',
        "VD_RC=0",
        f'python3 "${{RUN_DIR}}/n2_execution_guard.py" verify-datacheck --attempt-id "${{ATTEMPT_ID}}" --reservation-id "{reservation_id}" --attempt-dir "${{ATTEMPT_DIR}}" --dc-job "{job_id}" --dc-dat "${{ATTEMPT_DIR}}/{job_id}.dat" --dc-msg "${{ATTEMPT_DIR}}/{job_id}.msg" --dc-stdout "${{ATTEMPT_DIR}}/{job_id}_stdout.log" --attempt-inp "${{ATTEMPT_DIR}}/{inp_name}" --attempt-uel "${{ATTEMPT_DIR}}/{uel_name}" --manifest-sha256 "${{G0_MAN_SHA}}" --exec-record "${{ATTEMPT_DIR}}/{job_id}_exec_record.json" --expected-inp-sha256 "{expected_inp_sha256}" --expected-uel-sha256 "{expected_uel_sha256}" --pbs-job-id "${{PBS_JOBID:-manual}}" --binding-json "${{ATTEMPT_DIR}}/M1_G0_DC_BINDING.json" --receipt-out "${{ATTEMPT_DIR}}/G0_EXP5_DATACHECK_RECEIPT.json" || VD_RC=$?',
        'if [[ -f "${ATTEMPT_DIR}/G0_EXP5_DATACHECK_RECEIPT.json" ]]; then cp -p "${ATTEMPT_DIR}/G0_EXP5_DATACHECK_RECEIPT.json" "${RUN_DIR}/G0_EXP5_DATACHECK_RECEIPT.json"; fi',
        'if [[ "${WD_RC}" -ne 0 ]]; then exit "${WD_RC}"; fi',
        'if [[ "${VD_RC}" -ne 0 ]]; then exit "${VD_RC}"; fi',
        f'echo "{job_id}_FINISHED"',
    ]
    pbs_path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return sha256_upper(pbs_path)


def main() -> int:
    write_1429286_forensics()

    uel_src = REPO_ROOT / p0v1.EXP_V5_R1_REL
    assert sha256_upper(uel_src) == p0v1.EXP_V5_R1_SHA256
    bounds, elems = p0v1.parse_p0_mesh_and_bounds()

    dc_dir = V3_DIR / "dc"
    sv_dir = V3_DIR / "solve"
    dc_dir.mkdir(parents=True, exist_ok=True)
    sv_dir.mkdir(parents=True, exist_ok=True)

    ckpt_contract_path = HERE / "P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT.json"
    ckpt_contract_sha = update_checkpoint_contract_v2(ckpt_contract_path)

    v2_inp = V2_DIR / "dc/PK_C1_C00_EXP5R1_DONOR_V2.inp"
    v3_inp_txt = v2_inp.read_text(encoding="utf-8")
    v3_inp_txt = v3_inp_txt.replace("EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V2", "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3", 1)
    v3_inp_txt = v3_inp_txt.replace("** Job Label: PK_C1_C00_EXP5R1_DONOR_V2", "** Job Label: PK_C1_C00_EXP5R1_DONOR_V3", 1)
    inp_name = "PK_C1_C00_EXP5R1_DONOR_V3.inp"
    (dc_dir / inp_name).write_bytes(v3_inp_txt.encode("utf-8"))
    (sv_dir / inp_name).write_bytes(v3_inp_txt.encode("utf-8"))
    inp_sha_upper = sha256_upper(dc_dir / inp_name)
    assert inp_sha_upper == sha256_upper(sv_dir / inp_name)

    for d in (dc_dir, sv_dir):
        shutil.copy2(uel_src, d / uel_src.name)
        shutil.copy2(REPO_ROOT / bld.NOTIF_SH_REL, d / "job_notifications.sh")
        shutil.copy2(REPO_ROOT / bld.GUARD_PY_REL, d / "n2_execution_guard.py")

    dc_run_dir = "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc"
    sv_run_dir = "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve"

    dc_contract = p0v1.write_p0_contracts(
        dc_dir,
        job_name="PK_C1_C00_EXP5R1_DONOR_V3_DC",
        inp_sha256_upper=inp_sha_upper,
        campaign_id="CROSSBENCH_EXP_V5_R1_P0_CASE1_V3",
        operation_id="P0_C1_C00_EXP5R1_DONOR_V3_DC",
        attempt_id="P0-C1-C00-EXP5R1-V3-DC-0001",
        auth_id="P0-C1-C00-EXP5R1-V3-DC-AUTH-0001",
        bounds=bounds,
        elems=elems,
    )
    sv_contract = p0v1.write_p0_contracts(
        sv_dir,
        job_name="PK_C1_C00_EXP5R1_DONOR_V3",
        inp_sha256_upper=inp_sha_upper,
        campaign_id="CROSSBENCH_EXP_V5_R1_P0_CASE1_V3",
        operation_id="P0_C1_C00_EXP5R1_DONOR_V3_SOLVE",
        attempt_id="P0-C1-C00-EXP5R1-V3-SOLVE-0001",
        auth_id="P0-C1-C00-EXP5R1-V3-SOLVE-AUTH-0001",
        bounds=bounds,
        elems=elems,
    )

    dc_pbs = dc_dir / "submit_PK_C1_C00_EXP5R1_DONOR_V3_DC.pbs"
    sv_pbs = sv_dir / "submit_PK_C1_C00_EXP5R1_DONOR_V3.pbs"
    dc_pbs_sha = build_v3_dc_pbs(
        dc_pbs,
        job_base="PK_C1_C00_EXP5R1_DONOR_V3",
        run_dir=dc_run_dir,
        inp_name=inp_name,
        uel_name=uel_src.name,
        reservation_id="RES-M1P0-C1-C00-EXP5R1-V3-DC-0001",
        expected_inp_sha256=inp_sha_upper,
        expected_uel_sha256=p0v1.EXP_V5_R1_SHA256,
    )
    sv_pbs_sha = p0v1.write_p0_pbs(
        sv_pbs,
        job_base="PK_C1_C00_EXP5R1_DONOR_V3",
        run_dir=sv_run_dir,
        inp_name=inp_name,
        uel_name=uel_src.name,
        walltime_hours=2,
        reservation_id="RES-M1P0-C1-C00-EXP5R1-V3-SOLVE-0001",
        datacheck=False,
    ).upper()

    canon_c1_sha = sha256_upper(p0v2.CANON_C1_INP)

    def _build_manifest(stage: int):
        is_dc = stage == 1
        d = dc_dir if is_dc else sv_dir
        job_id = "PK_C1_C00_EXP5R1_DONOR_V3_DC" if is_dc else "PK_C1_C00_EXP5R1_DONOR_V3"
        run_dir = dc_run_dir if is_dc else sv_run_dir
        pbs_p = dc_pbs if is_dc else sv_pbs
        pbs_sha = dc_pbs_sha if is_dc else sv_pbs_sha
        csum = dc_contract if is_dc else sv_contract
        wall_h = 1 if is_dc else 2
        cmd = (
            f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
            f'-RemoteCommand "qsub -q entry_imfdfkmq {run_dir}/{pbs_p.name}"'
        )
        cmd_sha = hashlib.sha256(" ".join(cmd.strip().split()).encode("utf-8")).hexdigest().lower()
        files = {
            inp_name: inp_sha_upper.lower(),
            uel_src.name: p0v1.EXP_V5_R1_SHA256.lower(),
            "job_notifications.sh": sha256_upper(d / "job_notifications.sh").lower(),
            "n2_execution_guard.py": sha256_upper(d / "n2_execution_guard.py").lower(),
            pbs_p.name: pbs_sha.lower(),
        }
        files.update(csum["contract_files"])
        man = {
            "adapter": "mode1-exp-v5-g0-patch-v1",
            "batch_name": "M1_P0_C1_C00_EXP5R1_DONOR_V3_DC" if is_dc else "M1_P0_C1_C00_EXP5R1_DONOR_V3",
            "scientific_scope": "MODE1",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V3",
            "operation_id": "P0_C1_C00_EXP5R1_DONOR_V3_DC" if is_dc else "P0_C1_C00_EXP5R1_DONOR_V3_SOLVE",
            "g0_qualification_contract": (
                "EXP_V5_R1_P0_C1_C00_V3_DC_EXACT_BINDING_V1" if is_dc else "EXP_V5_R1_P0_C1_C00_V3_SOLVE_EXACT_BINDING_V1"
            ),
            "execution_authorization_status": "NON_EXECUTABLE_CORRECTIVE_CANDIDATE_PENDING_INDEPENDENT_REVIEW",
            "supersedes_failed_dc_job": "1429286.mmaster02 (RES-M1P0-C1-C00-EXP5R1-V2-DC-0001; Abaqus datacheck rc=0; verify-datacheck argparse exit 2)",
            "donor_checkpoint_acceptance_contract": {
                "path": "results/validation/cross_benchmark_resolution_v2/P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT.json",
                "sha256": ckpt_contract_sha.lower(),
                "selected_checkpoint_step": 1,
                "selected_checkpoint_u2_mm": p0v2.U2_DONOR_MM,
                "equilibration_hold_increments": 50,
            },
            "stage": stage,
            "stage_kind": "HOLD_DATACHECK" if is_dc else "DONOR_SOLVE",
            "stage_job_name": job_id,
            "remote_run_dir": run_dir,
            "max_submissions": 1,
            "automatic_retry": False,
            "geometry_and_physics_provenance": {
                "canonical_source_deck": "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_JOB1.inp",
                "canonical_source_sha256": canon_c1_sha,
                "specimen": "Canonical Case 1 straight edge-notched 1.0 x 1.0 mm plate, 0.5 mm open slit at y = 0.5 mm, NO hole",
                "mesh": "2,988 nodes, 2,818 Q4 + 88 T3 = 2,906 physical elements (0 hanging equations, 11,360 active material history points)",
                "material": "E = 210.0 GPa, nu = 0.30, Gc = 0.0027 kN/mm, l0 = 0.0075 mm, k = 1e-7",
                "loading": "Step-1 RAMP_HOLD_C1_DONOR (0->0.0050->0.008850 mm + 50-inc hold at 0.008850 mm); Step-2 0.008850->0.010000 mm",
            },
            "purpose": f"P0 Case 1 C00 Admissible Donor V3 [{'DC' if is_dc else 'SOLVE'}]: fixes 1429286 verify-datacheck CLI while keeping EXP_V5_R1 40D3803C & mesh/BC/loading unchanged",
            "acceptance_criteria": [
                "AC-P0C1V3-DC-1: Exit_status=0, ANALYSIS DATACHECK COMPLETE, A6-EXP_V1 authenticated (2988/2906), zero UR3/N_RP/forrtl errors, PKG312_R2_N2_DATACHECK_RECEIPT_V1 passed=true"
            ] if is_dc else [
                "AC-P0C1V3-SOLVE-1: Exit_status=0, zero forrtl errors, 6-gate donor checkpoint audit G_CKPT_01..06 with Q4(4-pt)/T3(1-pt) 11,360 active vs 264 storage history accounting"
            ],
            "acceptance": "Stage-1 DC Exit 0 + G0_EXP5_DATACHECK_RECEIPT passed=true" if is_dc else "Stage-2 SOLVE Exit 0 + 6-gate Q4/T3 donor checkpoint audit",
            "uel_source": p0v1.EXP_V5_R1_REL,
            "uel_sha256": p0v1.EXP_V5_R1_SHA256,
            "uel_content_anchor_sha256": p0v1.EXP_V5_R1_ANCHOR,
            "launched_deck_sha256": inp_sha_upper,
            "canonical_mesh_sha256": csum["mesh_sha256"],
            "nphys": 2906,
            "nnode": 2988,
            "schema": "A6CBSTATE_v3",
            "marker_bytes": 4,
            "attempt_id": "P0-C1-C00-EXP5R1-V3-DC-0001" if is_dc else "P0-C1-C00-EXP5R1-V3-SOLVE-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V3-DC-AUTH-0001" if is_dc else "P0-C1-C00-EXP5R1-V3-SOLVE-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V3-DC-0001" if is_dc else "RES-M1P0-C1-C00-EXP5R1-V3-SOLVE-0001",
            "contract_summary": csum,
            "files": files,
            "jobs": [
                {
                    "id": job_id,
                    "job_kind": "DATACHECK" if is_dc else "SOLVE",
                    "execution_mode": "DATACHECK" if is_dc else "SOLVE",
                    "datacheck": "PK_C1_C00_EXP5R1_DONOR_V3_DC.dat",
                    "input": inp_name,
                    "user_subroutine": uel_src.name,
                    "pbs": pbs_p.name,
                    "command": cmd,
                    "command_sha256": cmd_sha,
                    "cpus": 1,
                    "memory_gb": 16,
                    "walltime_hours": wall_h,
                    "queue": "entry_imfdfkmq",
                    "execution": "single-rank serial",
                    "mpi": False,
                    "smp": False,
                    "depends_on": [],
                    "max_submissions": 1,
                    "purpose": f"P0 Case 1 C00 Donor V3 [{'DC' if is_dc else 'SOLVE'}]: {job_id}",
                }
            ],
        }
        return d, man

    dc_d, dc_man = _build_manifest(1)
    dc_mpath = dc_d / "M1_P0_C1_C00_EXP5R1_DONOR_V3_DC_MANIFEST.json"
    dc_mpath.write_text(json.dumps(dc_man, indent=2) + "\n", encoding="utf-8")
    dc_man_sha = sha256_upper(dc_mpath)

    sv_d, sv_man = _build_manifest(2)
    sv_man["predecessor_dc_job_id"] = "PK_C1_C00_EXP5R1_DONOR_V3_DC"
    sv_man["predecessor_dc_manifest_sha256"] = dc_man_sha.lower()
    sv_mpath = sv_d / "M1_P0_C1_C00_EXP5R1_DONOR_V3_MANIFEST.json"
    sv_mpath.write_text(json.dumps(sv_man, indent=2) + "\n", encoding="utf-8")
    sv_man_sha = sha256_upper(sv_mpath)

    summary = {
        "schema": "P0_CASE1_C00_EXP5R1_V3_PACKAGE_SUMMARY_V1",
        "execution_status": "NON_EXECUTABLE_CORRECTIVE_DRAFT_PENDING_INDEPENDENT_REVIEW",
        "supersedes_failed_1429286_v2_dc": True,
        "donor_checkpoint_contract_path": "results/validation/cross_benchmark_resolution_v2/P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT.json",
        "donor_checkpoint_contract_sha256": ckpt_contract_sha,
        "selected_checkpoint_step": 1,
        "selected_checkpoint_u2_mm": p0v2.U2_DONOR_MM,
        "uel_source": p0v1.EXP_V5_R1_REL,
        "uel_sha256": p0v1.EXP_V5_R1_SHA256,
        "uel_anchor_sha256": p0v1.EXP_V5_R1_ANCHOR,
        "deck_sha256": inp_sha_upper,
        "canonical_mesh_sha256": dc_contract["mesh_sha256"],
        "obst_txt_sha256": dc_contract["contract_files"]["cb_obstacle_v1.txt"].upper(),
        "obst_txt_bytes": (dc_d / "cb_obstacle_v1.txt").stat().st_size,
        "dc_manifest_path": str(dc_mpath.relative_to(REPO_ROOT)).replace("\\", "/"),
        "dc_manifest_sha256": dc_man_sha,
        "dc_pbs_path": str(dc_pbs.relative_to(REPO_ROOT)).replace("\\", "/"),
        "dc_pbs_sha256": dc_pbs_sha,
        "dc_reservation_id": "RES-M1P0-C1-C00-EXP5R1-V3-DC-0001",
        "dc_command": dc_man["jobs"][0]["command"],
        "dc_command_sha256": dc_man["jobs"][0]["command_sha256"].upper(),
        "dc_cb_exec_mode_sha256": dc_contract["contract_files"]["cb_exec_mode_v3.txt"].upper(),
        "dc_cb_attempt_auth_sha256": dc_contract["contract_files"]["cb_attempt_auth_v1.txt"].upper(),
        "solve_manifest_path": str(sv_mpath.relative_to(REPO_ROOT)).replace("\\", "/"),
        "solve_manifest_sha256": sv_man_sha,
        "solve_pbs_path": str(sv_pbs.relative_to(REPO_ROOT)).replace("\\", "/"),
        "solve_pbs_sha256": sv_pbs_sha,
        "solve_reservation_id": "RES-M1P0-C1-C00-EXP5R1-V3-SOLVE-0001",
        "solve_command": sv_man["jobs"][0]["command"],
        "solve_command_sha256": sv_man["jobs"][0]["command_sha256"].upper(),
        "solve_cb_exec_mode_sha256": sv_contract["contract_files"]["cb_exec_mode_v3.txt"].upper(),
        "solve_cb_attempt_auth_sha256": sv_contract["contract_files"]["cb_attempt_auth_v1.txt"].upper(),
    }
    sum_p = V3_DIR / "P0_CASE1_C00_EXP5R1_V3_SUMMARY.json"
    sum_p.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"V3_SUMMARY_SHA256={sha256_upper(sum_p)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
