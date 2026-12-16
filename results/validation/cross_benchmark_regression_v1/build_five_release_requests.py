"""Build 5 independent fresh-correlation release request packets for Case 4, Case 1, Case 2, B45K V4, and RC03 R2."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess

REPO_ROOT = Path(__file__).resolve().parents[3]
BRIDGE_DIR = REPO_ROOT / "project_coordination" / "bridge_thesis_review"


def sha256_file_upper(rel: str) -> str:
    return hashlib.sha256((REPO_ROOT / rel).read_bytes()).hexdigest().upper()


def read_json(rel: str) -> dict:
    return json.loads((REPO_ROOT / rel).read_text(encoding="utf-8-sig"))


def head_commit() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()


def make_packet(handoff_id: str, review_type: str, commit_sha: str, evidence: dict, request_text: str, uncertainty: str, expected_result: str) -> Path:
    payload = {
        "correlation_id": handoff_id,
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "task_id": "METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "iteration": 62,
        "operation_id": "independent_review",
        "reviewed_commit": commit_sha,
        "branch": "agy/gap-f1640-10-r1-implementation",
        "github_commit_url": f"https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/commit/{commit_sha}",
        "review_type": review_type,
        "evidence": evidence,
        "request": request_text,
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_phase3_forward_propagation",
            "numerical_uncertainty": uncertainty,
            "expected_numerical_result": expected_result,
            "indicator_type": "DAMAGE_ENVELOPE",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "PLANNED",
        },
    }
    text = (
        f"[BRIDGE_HANDOFF_ID={handoff_id}]\n"
        "INDEPENDENT_STRUCTURED_REVIEW_V1\n"
        + json.dumps(payload, indent=2)
        + "\n\nReturn exactly ONE ```json fenced JSON object matching the canonical schema and no surrounding prose."
    )
    out = BRIDGE_DIR / f"{handoff_id}.request-draft.txt"
    out.write_text(text, encoding="utf-8")
    return out


def main() -> None:
    commit = head_commit()

    # Read exact generated manifests & preflight reports
    c4_pf = read_json("models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/M1_C4_COMMITTED_EXT_T1_PREFLIGHT.json")
    c1_pf = read_json("models/pandey_kumar_mode1/335_case1_c00_donor_exec/M1_C1_C00_DONOR_T1_PREFLIGHT.json")
    c2_pf = read_json("models/pandey_kumar_mode1/336_case2_c00_donor_exec/M1_C2_C00_DONOR_T1_PREFLIGHT.json")
    rc03_man = read_json("results/validation/case3_orchestration/agent3_stage1_integration_v3/manifest/STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V4.json")

    pin_prop = read_json("results/validation/cross_benchmark_regression_v1/B45K_V4_AND_RC03_R2_PIN_DIFF_PROPOSAL_20261216.json")
    r2_uel_rel = "models/pandey_kumar_mode1/333_rc03v4_stage1_hold_dc_v2/f42_mixed_uel_restart_aware_rc03_v4_r2.for"
    r2_uel_sha = sha256_file_upper(r2_uel_rel)
    r2_anch_sha = rc03_man["uel_content_anchor_sha256"]
    r2_man_rel = "results/validation/case3_orchestration/agent3_stage1_integration_v3/manifest/STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V4.json"
    r2_pbs_rel = "results/validation/case3_orchestration/agent3_stage1_integration_v3/staged/submit_M1_RC03V4_S1_HOLD_DC_R2.pbs"

    # Keep PIN_DIFF_PROPOSAL hashes synchronized with actual R2 files on disk
    pin_prop["rc03_r2_pin_updates"]["manifest_sha256"] = sha256_file_upper(r2_man_rel)
    pin_prop["rc03_r2_pin_updates"]["pbs_sha256"] = sha256_file_upper(r2_pbs_rel)
    pin_prop["rc03_r2_pin_updates"]["source_sha256"] = r2_uel_sha
    pin_prop["rc03_r2_pin_updates"]["anchor_sha256"] = r2_anch_sha
    for tf in pin_prop["rc03_r2_pin_updates"]["target_files"]:
        for k in ("UEL_SHA", "RC03V4_UEL_SHA", "uel_sha256"):
            if k in tf["fields"]:
                tf["fields"][k] = r2_uel_sha
        for k in ("UEL_ANCHOR", "RC03V4_ANCHOR_SHA", "uel_content_anchor_sha256"):
            if k in tf["fields"]:
                tf["fields"][k] = r2_anch_sha
        if "STAGE_MANIFEST_SHA[1]" in tf["fields"]:
            tf["fields"]["STAGE_MANIFEST_SHA[1]"] = sha256_file_upper(r2_man_rel)
    (REPO_ROOT / "results/validation/cross_benchmark_regression_v1/B45K_V4_AND_RC03_R2_PIN_DIFF_PROPOSAL_20261216.json").write_text(
        json.dumps(pin_prop, indent=2) + "\n", encoding="utf-8"
    )

    p4 = make_packet(
        "HND-C22R-C4F1721-20261216-001",
        "CASE4_F1721_EXTENDED_DIAGNOSTIC_SINGLE_JOB_RELEASE",
        commit,
        {
            "job_id": "PK_C4_COMMITTED_EXT_T1",
            "adapter": "mode1-five-hole-staggered-v1",
            "manifest_path": "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/M1_C4_COMMITTED_EXT_T1_MANIFEST.json",
            "manifest_sha256": sha256_file_upper("models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/M1_C4_COMMITTED_EXT_T1_MANIFEST.json"),
            "preflight_report_path": "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/M1_C4_COMMITTED_EXT_T1_PREFLIGHT.json",
            "preflight_passed": c4_pf["passed"],
            "datacheck_verified": c4_pf["datacheck_verified"],
            "datacheck_dat_sha256": c4_pf["datachecks"]["PK_C4_COMMITTED_EXT_T1"]["dat_sha256"].upper(),
            "inp_sha256": c4_pf["file_hashes"]["PK_C4_COMMITTED_EXT_T1.inp"].upper(),
            "uel_sha256": c4_pf["file_hashes"]["f1721_proposed_staggered_coupling_uel.for"].upper(),
            "pbs_sha256": c4_pf["file_hashes"]["submit_PK_C4_COMMITTED_EXT_T1.pbs"].upper(),
            "resources": "1 CPU, 16 GB, 4 h, queue entry_imfdfkmq, single-rank serial, max_submissions=1, automatic_retry=false",
            "acceptance_criteria": "Exit 0; advance Step-2 past uy=0.00580 mm and 0.006451 mm without cutback barrier toward uy=0.00850 mm; record max SDV1 d, h3-h4 ligament topology, N_RP RF2 curve, GP temporal irreversibility, and N_RP U2/RF2 only disclosure (not a cross-mesh donor).",
        },
        "Approve exact 1-job bounded SOLVE release for Case 4 F1721 extended diagnostic PK_C4_COMMITTED_EXT_T1 (1 CPU, 16 GB, 4 h, max_submissions=1, 0 retries) for immediate execution via Invoke-Mode1Execution.ps1.",
        "Single-mesh F1721 committed-coupling diagnostic extending Step-2 from 0.00580 mm to 0.00850 mm; N_RP U only (cannot serve as full-field Method C donor) and does not establish strict cross-mesh IRR-T12 qualification.",
        "Explicit single-job APPROVE releasing PK_C4_COMMITTED_EXT_T1 immediately through Invoke-Mode1Execution.ps1.",
    )

    p1 = make_packet(
        "HND-C22R-C1C00-20261216-001",
        "CASE1_FRESH_C00_DONOR_GENERATION_SINGLE_JOB_RELEASE",
        commit,
        {
            "job_id": "PK_C1_C00_DONOR_T1",
            "classification": "LEVEL1_DIAGNOSTIC_ONLY__NOT_STRICT_QUALIFICATION",
            "uel_reconciliation": "Replaced working-tree D9C47D11 with exact bitwise frozen CE8D5EDC from 327_c3_b45k_riks_prep/f42_mixed_uel.for and re-ran Abaqus datacheck + VerifyOnly.",
            "manifest_path": "models/pandey_kumar_mode1/335_case1_c00_donor_exec/M1_C1_C00_DONOR_T1_MANIFEST.json",
            "manifest_sha256": sha256_file_upper("models/pandey_kumar_mode1/335_case1_c00_donor_exec/M1_C1_C00_DONOR_T1_MANIFEST.json"),
            "preflight_report_path": "models/pandey_kumar_mode1/335_case1_c00_donor_exec/M1_C1_C00_DONOR_T1_PREFLIGHT.json",
            "preflight_passed": c1_pf["passed"],
            "datacheck_dat_sha256": c1_pf["datachecks"]["PK_C1_C00_DONOR_T1"]["dat_sha256"].upper(),
            "inp_sha256": c1_pf["file_hashes"]["PK_C1_C00_DONOR_T1.inp"].upper(),
            "uel_sha256": c1_pf["file_hashes"]["f42_mixed_uel.for"].upper(),
            "pbs_sha256": c1_pf["file_hashes"]["submit_PK_C1_C00_DONOR_T1.pbs"].upper(),
            "resources": "1 CPU, 16 GB, 2 h, queue entry_imfdfkmq, single-rank serial, max_submissions=1, automatic_retry=false",
            "acceptance_criteria": "Exit 0; full *NODE OUTPUT U (2,988 nodes) + SDV1/SDV2/MISESERI at freq=5 up to d_max>=0.50; record N_RP RF2(u2) and temporal min delta_d; Level 1 diagnostic donor only.",
        },
        "Approve exact 1-job bounded SOLVE release for Case 1 fresh full-field C00 donor generation PK_C1_C00_DONOR_T1 under frozen CE8D5EDC (1 CPU, 16 GB, 2 h, max_submissions=1, 0 retries) for immediate execution via Invoke-Mode1Execution.ps1.",
        "Level 1 diagnostic coarse C00 solve under frozen CE8D5EDC (not IRR-T12 strict qualification); freq=5 ODB frames extract full nodal U at causal cutoff while intermediate accepted-increment irreversibility awaits STA/SDV audit.",
        "Explicit single-job APPROVE releasing PK_C1_C00_DONOR_T1 immediately through Invoke-Mode1Execution.ps1.",
    )

    p2 = make_packet(
        "HND-C22R-C2C00-20261216-001",
        "CASE2_FRESH_C00_DONOR_GENERATION_SINGLE_JOB_RELEASE",
        commit,
        {
            "job_id": "PK_C2_C00_DONOR_T1",
            "classification": "LEVEL1_DIAGNOSTIC_ONLY__NOT_STRICT_QUALIFICATION",
            "uel_reconciliation": "Replaced working-tree D9C47D11 with exact bitwise frozen CE8D5EDC and re-ran Abaqus datacheck + VerifyOnly.",
            "manifest_path": "models/pandey_kumar_mode1/336_case2_c00_donor_exec/M1_C2_C00_DONOR_T1_MANIFEST.json",
            "manifest_sha256": sha256_file_upper("models/pandey_kumar_mode1/336_case2_c00_donor_exec/M1_C2_C00_DONOR_T1_MANIFEST.json"),
            "preflight_report_path": "models/pandey_kumar_mode1/336_case2_c00_donor_exec/M1_C2_C00_DONOR_T1_PREFLIGHT.json",
            "preflight_passed": c2_pf["passed"],
            "datacheck_dat_sha256": c2_pf["datachecks"]["PK_C2_C00_DONOR_T1"]["dat_sha256"].upper(),
            "inp_sha256": c2_pf["file_hashes"]["PK_C2_C00_DONOR_T1.inp"].upper(),
            "uel_sha256": c2_pf["file_hashes"]["f42_mixed_uel.for"].upper(),
            "pbs_sha256": c2_pf["file_hashes"]["submit_PK_C2_C00_DONOR_T1.pbs"].upper(),
            "resources": "1 CPU, 16 GB, 2 h, queue entry_imfdfkmq, single-rank serial, max_submissions=1, automatic_retry=false",
            "acceptance_criteria": "Exit 0; full *NODE OUTPUT U (3,010 nodes) + SDV1/SDV2/MISESERI at freq=5 up to d_max>=0.50; record N_RP RF2(u2) and GP temporal min delta_d; Level 1 diagnostic donor only.",
        },
        "Approve exact 1-job bounded SOLVE release for Case 2 fresh full-field C00 donor generation PK_C2_C00_DONOR_T1 under frozen CE8D5EDC (1 CPU, 16 GB, 2 h, max_submissions=1, 0 retries) for immediate execution via Invoke-Mode1Execution.ps1.",
        "Level 1 diagnostic coarse C00 solve under frozen CE8D5EDC (not IRR-T12 strict qualification); extracts authentic full nodal U + GP healing baseline on Case 2 off-axis hole mesh.",
        "Explicit single-job APPROVE releasing PK_C2_C00_DONOR_T1 immediately through Invoke-Mode1Execution.ps1.",
    )

    pb = make_packet(
        "HND-C22R-B45KV4-20261216-001",
        "B45K_V4_CORRECTIVE_SINGLE_JOB_RELEASE_AND_PIN_UPDATE",
        commit,
        {
            "job_id": "C3_B45K_RIKS_SOLVE_V4",
            "reconciled_defects": "Set manifest_revision='V4', updated verifier_files to include submit_C3_B45K_RIKS_SOLVE_V4.pbs, clarified 1428866.mmaster02 Exit 247 consumed V3 (remaining historical allowance = 0), preserved --sta-path ${STAGE_DIR}/C3_B45K_RIKS_SOLVE.sta and accepted DC 1428728.mmaster02.",
            "manifest_path": "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V4.json",
            "manifest_sha256": sha256_file_upper("models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V4.json"),
            "pbs_path": "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/submit_C3_B45K_RIKS_SOLVE_V4.pbs",
            "pbs_sha256": sha256_file_upper("models/pandey_kumar_mode1/327_c3_b45k_riks_prep/submit_C3_B45K_RIKS_SOLVE_V4.pbs"),
            "predecessor_datacheck": "1428728.mmaster02 (receipt 4D204188..., deck B3E2494A, frozen CE8D5EDC)",
            "pin_diff_proposal_path": "results/validation/cross_benchmark_regression_v1/B45K_V4_AND_RC03_R2_PIN_DIFF_PROPOSAL_20261216.json",
            "resources": "1 CPU, 16 GB, 8 h, queue entry_imfdfkmq, single-rank serial, max_submissions=1, automatic_retry=false",
            "acceptance_criteria": "Apply approved B45K V4 pin diffs to mode1_execution_gate.py, Submit-Mode1Batch.ps1, preflight_package49_authorization.py, case3_standalone_solve_binding.py; run VerifyOnly PASS; submit C3_B45K_RIKS_SOLVE_V4 once with 0 retries.",
        },
        "Approve exact 1-job corrective release for C3_B45K_RIKS_SOLVE_V4 and authorize applying the exact documented B45K V4 controller/verifier pin updates, VerifyOnly verification, and immediate submission via Invoke-Mode1Execution.ps1.",
        "Corrective recovery after 1428866 Exit 247 watchdog STA-path defect; Step-2 reached inc 472 prior to timeout and now must complete or reach RIKS limit cleanly under 8 h walltime.",
        "Explicit APPROVE releasing C3_B45K_RIKS_SOLVE_V4 and its exact controller pin updates.",
    )

    pr = make_packet(
        "HND-C22R-RC03R2-20261216-001",
        "RC03_V4_R2_TRISTATE_IRCPT_STAGE1_RELEASE_AND_PIN_UPDATE",
        commit,
        {
            "job_id": "c3_c07q_a1_s1_hold_dc_r2",
            "reconciled_defects": "Removed OPEN from IRCPT_PRESENT; added tri-state INQUIRE(FILE=TRIM(FNAME), EXIST=LEXIST, IOSTAT=IOS) with L_OUTDIR bounds check (0=confirmed absent only when IOS==0 & .NOT.LEXIST; 1=present; -1=indeterminate/error); updated both callers (~line 249 & ~line 2174) to fail closed on IRCPT_PRESENT(0) .NE. 0; mirrored identical fix into EXP_V3 (preserve R1 and EXP_V2).",
            "source_path": r2_uel_rel,
            "source_sha256": r2_uel_sha,
            "anchor_sha256": r2_anch_sha,
            "pbs_path": r2_pbs_rel,
            "pbs_sha256": sha256_file_upper(r2_pbs_rel),
            "manifest_path": r2_man_rel,
            "manifest_sha256": sha256_file_upper(r2_man_rel),
            "native_cluster_verification": "Intel Fortran 2021.13.0 tri-state probe (absent=0, present=1, invalid/empty_outdir=-1) + Abaqus 2023 'abaqus make' COMPLETED for both RC03_V4_R2 and EXP_V3.",
            "pin_diff_proposal_path": "results/validation/cross_benchmark_regression_v1/B45K_V4_AND_RC03_R2_PIN_DIFF_PROPOSAL_20261216.json",
            "resources": "DATACHECK ONLY, 1 CPU, 16 GB, 0.5 h, queue entry_imfdfkmq, single-rank serial, max_submissions=1, automatic_retry=false",
            "acceptance_criteria": "Apply approved RC03 R2 pin diffs to rc03v4_stage1_trust_root.py, Submit-Mode1Batch.ps1, preflight_package49_authorization.py; run VerifyOnly PASS; submit Stage-1 Hold Datacheck once (AC1-1..AC1-5).",
        },
        "Approve exact 1-job corrective Stage-1 Hold Datacheck release for c3_c07q_a1_s1_hold_dc_r2 and authorize applying the exact documented RC03 R2 trust-root/controller pin updates, VerifyOnly verification, and immediate submission via Invoke-Mode1Execution.ps1.",
        "Corrective Stage-1 datacheck after 1429020 forrtl severe (29) abort; datacheck tests native compile/link and tri-state absence probe only and does not establish physical SOLVE or RESTART qualification.",
        "Explicit APPROVE releasing c3_c07q_a1_s1_hold_dc_r2 Stage-1 datacheck and its exact trust-root pin updates.",
    )

    print(json.dumps({"c4": str(p4), "c1": str(p1), "c2": str(p2), "b45k": str(pb), "rc03": str(pr)}, indent=2))


if __name__ == "__main__":
    main()
