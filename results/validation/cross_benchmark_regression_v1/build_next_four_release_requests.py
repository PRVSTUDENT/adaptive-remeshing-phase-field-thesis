"""Build exact PAD review packets for C1 L1 C01, C2 L1 C01, B45K V5, and RC03 V4 R3."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess

REPO_ROOT = Path(__file__).resolve().parents[3]
BRIDGE_DIR = REPO_ROOT / "project_coordination" / "bridge_thesis_review"
BRANCH = "agy/gap-f1640-10-r1-implementation"
REPO_URL = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def sha256_upper(rel: str) -> str:
    return hashlib.sha256((REPO_ROOT / rel).read_bytes()).hexdigest().upper()


def read_json(rel: str) -> dict:
    return json.loads((REPO_ROOT / rel).read_text(encoding="utf-8-sig"))


def head_commit() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()


def blob_url(commit: str, rel: str) -> str:
    return f"{REPO_URL}/blob/{commit}/{rel}"


def make_packet(
    handoff_id: str,
    review_type: str,
    commit_sha: str,
    evidence: dict,
    request_text: str,
    uncertainty: str,
    expected_result: str,
    operation: str = "method_c_phase3_forward_propagation",
) -> Path:
    payload = {
        "correlation_id": handoff_id,
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "task_id": "METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "iteration": 63,
        "operation_id": "independent_review",
        "reviewed_commit": commit_sha,
        "branch": BRANCH,
        "github_commit_url": f"{REPO_URL}/commit/{commit_sha}",
        "review_type": review_type,
        "evidence": evidence,
        "request": request_text,
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": operation,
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
    BRIDGE_DIR.mkdir(parents=True, exist_ok=True)
    out = BRIDGE_DIR / f"{handoff_id}.request-draft.txt"
    out.write_text(text, encoding="utf-8")
    return out


def main() -> None:
    commit = head_commit()

    audit_c12 = read_json("results/validation/cross_benchmark_regression_v1/C1_C2_L1_C01_REMESH_PACKAGE_AUDIT_20261216.json")
    c1_pf = read_json("models/pandey_kumar_mode1/337_case1_l1_c01_remesh_exec/M1_C1_L1_C01_REMESH_T1_PREFLIGHT.json")
    c2_pf = read_json("models/pandey_kumar_mode1/338_case2_l1_c01_remesh_exec/M1_C2_L1_C01_REMESH_T1_PREFLIGHT.json")
    c4_sum = read_json("results/validation/cross_benchmark_regression_v1/c4_1429163_f1721_ext_summary.json")
    closure = read_json("results/validation/cross_benchmark_regression_v1/controller_closure_candidate/COORDINATED_BINDING_CLOSURE_SUMMARY.json")

    c4_terminal_report = {
        "pbs_job_id": "1429163.mmaster02",
        "job_id": "PK_C4_COMMITTED_EXT_T1",
        "scheduler_state": "F",
        "exit_status": 1,
        "summary_path": "results/validation/cross_benchmark_regression_v1/c4_1429163_f1721_ext_summary.json",
        "summary_sha256": sha256_upper("results/validation/cross_benchmark_regression_v1/c4_1429163_f1721_ext_summary.json"),
        "summary_url": blob_url(commit, "results/validation/cross_benchmark_regression_v1/c4_1429163_f1721_ext_summary.json"),
        "n_curve_frames": c4_sum.get("n_curve_frames"),
        "peak_rf2": c4_sum.get("peak_rf2"),
        "terminal": c4_sum.get("terminal"),
        "sampled_d_max": c4_sum.get("sampled_d_max"),
        "sampled_min_delta_d": c4_sum.get("sampled_min_delta_d"),
        "sampled_gp_violations_gt_1e7": c4_sum.get("sampled_gp_violations_gt_1e7"),
        "ligament_topology": c4_sum.get("ligament_topology") or c4_sum.get("benchmark_completion"),
    }

    # 1. Case 1 Level-1 C00 -> C01 Adaptive Remesh + RIKS Continuation
    c1 = audit_c12["case1_c01"]
    c1_man = c1["manifest"]
    c1_inp = c1["inp"]
    c1_pbs = "models/pandey_kumar_mode1/337_case1_l1_c01_remesh_exec/submit_PK_C1_L1_C01_REMESH_T1.pbs"
    c1_uel = "models/pandey_kumar_mode1/337_case1_l1_c01_remesh_exec/f42_mixed_uel.for"
    c1_pf_path = "models/pandey_kumar_mode1/337_case1_l1_c01_remesh_exec/M1_C1_L1_C01_REMESH_T1_PREFLIGHT.json"
    p_c1 = make_packet(
        "HND-C22R-C1C01-20261216-001",
        "CASE1_LEVEL1_C01_ADAPTIVE_REMESH_AND_RIKS_SINGLE_JOB_RELEASE",
        commit,
        {
            "job_id": c1["job_name"],
            "classification": "LEVEL1_DIAGNOSTIC_ONLY__NOT_STRICT_QUALIFICATION",
            "donor_predecessor": {
                "pbs_job_id": c1["donor_job_id"],
                "step": "Step-2",
                "frame": 80,
                "u2_mm": c1["donor_u2_mm"],
                "rf2_kN": c1["donor_rf2_kN"],
                "raw_signal_d_max": c1["raw_signal_d_max"],
                "donor_json_url": blob_url(commit, "results/validation/cross_benchmark_regression_v1/c1_1429164_c00_donor.json"),
                "donor_json_sha256": sha256_upper("results/validation/cross_benchmark_regression_v1/c1_1429164_c00_donor.json"),
            },
            "remesh_and_transfer": {
                "driver": c1["selected_driver"],
                "adapter": "level1_c06_workflow_adapter.py (FIX-01..FIX-07 shared Case 3 C01-C06 workflow)",
                "deck_stats": c1["deck_stats"],
                "receiver_d_min": c1["receiver_d_min"],
                "receiver_d_max": c1["receiver_d_max"],
                "h_min": c1["h_min"],
                "steps": "Step-1-Hold fixed-load equilibrium at u2=0.009000 mm -> Step-2-Advance RIKS to u2=0.011000 mm",
            },
            "artifacts": {
                "manifest_path": c1_man,
                "manifest_sha256": sha256_upper(c1_man),
                "manifest_url": blob_url(commit, c1_man),
                "inp_path": c1_inp,
                "inp_sha256": sha256_upper(c1_inp),
                "inp_url": blob_url(commit, c1_inp),
                "pbs_path": c1_pbs,
                "pbs_sha256": sha256_upper(c1_pbs),
                "pbs_url": blob_url(commit, c1_pbs),
                "uel_sha256": sha256_upper(c1_uel),
                "preflight_path": c1_pf_path,
                "preflight_sha256": sha256_upper(c1_pf_path),
                "preflight_passed": c1_pf.get("passed"),
                "datacheck_verified": c1_pf.get("datacheck_verified"),
                "audit_url": blob_url(commit, "results/validation/cross_benchmark_regression_v1/C1_C2_L1_C01_REMESH_PACKAGE_AUDIT_20261216.json"),
            },
            "case4_completed_harvest": c4_terminal_report,
            "resources": "1 CPU, 16 GB, 2 h, queue entry_imfdfkmq, single-rank serial, max_submissions=1, automatic_retry=false",
            "acceptance_criteria": "Exit 0; Step-1-Hold equilibrium continuity (<=5% RF2 delta vs donor); Step-2-Advance RIKS forward crack growth; report bounds 0<=d<=1 and temporal min delta_d; classified LEVEL1_DIAGNOSTIC_ONLY.",
        },
        (
            "Approve exact 1-job bounded SOLVE release for Case 1 Level-1 C00->C01 adaptive remesh and RIKS continuation "
            "PK_C1_L1_C01_REMESH_T1 under frozen UEL CE8D5EDC (1 CPU, 16 GB, 2 h, max_submissions=1, 0 retries) for immediate "
            "execution via scripts/hpc/Invoke-Mode1Execution.ps1 (preflight + Abaqus datacheck already PASS on current controller). "
            "Also record the harvested Case 4 1429163.mmaster02 F1721 extended diagnostic findings (3/4 ligaments broken, 96.1% load drop, 1,198 GP healing violations)."
        ),
        "Level-1 C01 diagnostic remeshing under frozen CE8D5EDC (no operative obstacle / no IRR-T12 strict qualification claim); evaluates FIX-01..FIX-07 fixed-load hold continuity and RIKS forward propagation.",
        "Explicit single-job APPROVE releasing PK_C1_L1_C01_REMESH_T1 immediately through Invoke-Mode1Execution.ps1.",
    )

    # 2. Case 2 Level-1 C00 -> C01 Adaptive Remesh + RIKS Continuation
    c2 = audit_c12["case2_c01"]
    c2_man = c2["manifest"]
    c2_inp = c2["inp"]
    c2_pbs = "models/pandey_kumar_mode1/338_case2_l1_c01_remesh_exec/submit_PK_C2_L1_C01_REMESH_T1.pbs"
    c2_uel = "models/pandey_kumar_mode1/338_case2_l1_c01_remesh_exec/f42_mixed_uel.for"
    c2_pf_path = "models/pandey_kumar_mode1/338_case2_l1_c01_remesh_exec/M1_C2_L1_C01_REMESH_T1_PREFLIGHT.json"
    p_c2 = make_packet(
        "HND-C22R-C2C01-20261216-001",
        "CASE2_LEVEL1_C01_ADAPTIVE_REMESH_AND_RIKS_SINGLE_JOB_RELEASE",
        commit,
        {
            "job_id": c2["job_name"],
            "classification": "LEVEL1_DIAGNOSTIC_ONLY__NOT_STRICT_QUALIFICATION",
            "donor_predecessor": {
                "pbs_job_id": c2["donor_job_id"],
                "step": "Step-2",
                "frame": 47,
                "u2_mm": c2["donor_u2_mm"],
                "rf2_kN": c2["donor_rf2_kN"],
                "raw_signal_d_max": c2["raw_signal_d_max"],
                "donor_json_url": blob_url(commit, "results/validation/cross_benchmark_regression_v1/c2_1429165_c00_donor.json"),
                "donor_json_sha256": sha256_upper("results/validation/cross_benchmark_regression_v1/c2_1429165_c00_donor.json"),
            },
            "remesh_and_transfer": {
                "driver": c2["selected_driver"],
                "adapter": "level1_c06_workflow_adapter.py (FIX-01..FIX-07 shared Case 3 C01-C06 workflow)",
                "deck_stats": c2["deck_stats"],
                "receiver_d_min": c2["receiver_d_min"],
                "receiver_d_max": c2["receiver_d_max"],
                "h_min": c2["h_min"],
                "steps": "Step-1-Hold fixed-load equilibrium at u2=0.007350 mm -> Step-2-Advance RIKS to u2=0.010000 mm",
            },
            "artifacts": {
                "manifest_path": c2_man,
                "manifest_sha256": sha256_upper(c2_man),
                "manifest_url": blob_url(commit, c2_man),
                "inp_path": c2_inp,
                "inp_sha256": sha256_upper(c2_inp),
                "inp_url": blob_url(commit, c2_inp),
                "pbs_path": c2_pbs,
                "pbs_sha256": sha256_upper(c2_pbs),
                "pbs_url": blob_url(commit, c2_pbs),
                "uel_sha256": sha256_upper(c2_uel),
                "preflight_path": c2_pf_path,
                "preflight_sha256": sha256_upper(c2_pf_path),
                "preflight_passed": c2_pf.get("passed"),
                "datacheck_verified": c2_pf.get("datacheck_verified"),
                "audit_url": blob_url(commit, "results/validation/cross_benchmark_regression_v1/C1_C2_L1_C01_REMESH_PACKAGE_AUDIT_20261216.json"),
            },
            "resources": "1 CPU, 16 GB, 4 h, queue entry_imfdfkmq, single-rank serial, max_submissions=1, automatic_retry=false",
            "acceptance_criteria": "Exit 0; Step-1-Hold equilibrium continuity (<=5% RF2 delta vs donor); Step-2-Advance crack deflection/growth toward off-axis hole; measure GP healing vs historical Case 2 baseline; classified LEVEL1_DIAGNOSTIC_ONLY.",
        },
        (
            "Approve exact 1-job bounded SOLVE release for Case 2 Level-1 C00->C01 adaptive remesh and RIKS continuation "
            "PK_C2_L1_C01_REMESH_T1 under frozen UEL CE8D5EDC (1 CPU, 16 GB, 4 h, max_submissions=1, 0 retries) for immediate "
            "execution via scripts/hpc/Invoke-Mode1Execution.ps1 (preflight + Abaqus datacheck already PASS on current controller)."
        ),
        "Level-1 C01 diagnostic remeshing on Case 2 off-axis hole geometry under frozen CE8D5EDC (no operative obstacle / no IRR-T12 strict qualification claim); evaluates FIX-01..FIX-07 continuation and GP healing.",
        "Explicit single-job APPROVE releasing PK_C2_L1_C01_REMESH_T1 immediately through Invoke-Mode1Execution.ps1.",
    )

    # 3. B45K V5 Coordinated Binding Closure & Single-Job SOLVE Release
    b5 = closure["b45k_v5"]
    ctrl = closure["controller_files"]
    p_b45k = make_packet(
        "HND-C22R-B45KV5-20261216-001",
        "B45K_V5_COORDINATED_CONTROLLER_DEPLOYMENT_AND_SOLVE_RELEASE",
        commit,
        {
            "job_id": b5["job_id"],
            "variant_id": b5["variant_id"],
            "operation_id": "B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY",
            "allowance_id": b5["allowance_id"],
            "predecessor_verification_correlation_id": b5["predecessor_verification_correlation_id"],
            "predecessor_datacheck": "1428728.mmaster02 (receipt 4D204188..., deck B3E2494A, frozen CE8D5EDC, preserved untouched)",
            "preserved_historical_files": [
                "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V4.json (38F6F9DD...)",
                "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/submit_C3_B45K_RIKS_SOLVE_V4.pbs (99D426C4...)",
                "results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/deployable/case3_standalone_solve_binding.py (D0F757A8...)",
            ],
            "new_non_circular_v5_artifacts": {
                "manifest_path": b5["manifest_path"],
                "manifest_sha256": b5["manifest_sha256"],
                "manifest_url": blob_url(commit, b5["manifest_path"]),
                "pbs_path": b5["pbs_path"],
                "pbs_sha256": b5["pbs_sha256"],
                "pbs_url": blob_url(commit, b5["pbs_path"]),
                "verifier_path": b5["verifier_path"],
                "verifier_sha256": b5["verifier_sha256"],
                "verifier_url": blob_url(commit, b5["verifier_path"]),
                "scientific_review_path": b5["scientific_review_path"],
                "scientific_review_sha256": b5["scientific_review_sha256"],
                "scientific_review_url": blob_url(commit, b5["scientific_review_path"]),
            },
            "controller_closure_candidate_files": {
                k: {
                    "live_path": v.get("live_path"),
                    "candidate_url": blob_url(commit, v["candidate_path"]),
                    "patch_url": blob_url(commit, v["patch_path"]) if "patch_path" in v else None,
                    "before_sha256": v.get("before_sha256") or v.get("base_sha256"),
                    "after_sha256": v["after_sha256"],
                }
                for k, v in ctrl.items()
            },
            "closure_summary_url": blob_url(commit, "results/validation/cross_benchmark_regression_v1/controller_closure_candidate/COORDINATED_BINDING_CLOSURE_SUMMARY.json"),
            "tests_passed": "test_b45k_v4_binding_closure.py + test_rc03_r3_binding_closure.py: Ran 11 tests OK (B45KV4-T01..T10 & RC03R2-T01..T12), PowerShell AST parse errors = 0.",
            "resources": "1 CPU, 16 GB, 8 h, queue entry_imfdfkmq, single-rank serial, max_submissions=1, automatic_retry=false",
            "required_execution_authorization_fields": {
                "operation_id": "B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY",
                "manifest_sha256": b5["manifest_sha256"],
                "pbs_sha256": b5["pbs_sha256"],
                "verifier_sha256": b5["verifier_sha256"],
                "max_new_pbs_submissions": 1,
                "automatic_retries": 0,
            },
        },
        (
            "Approve exact coordinated controller-closure deployment from results/validation/cross_benchmark_regression_v1/controller_closure_candidate/ "
            "to scripts/hpc/ AND exact 1-job SOLVE release for C3_B45K_RIKS_SOLVE_V4 via C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json / "
            "submit_C3_B45K_RIKS_SOLVE_V5.pbs / case3_standalone_solve_binding_v4.py (1 CPU, 16 GB, 8 h, max_submissions=1, 0 retries). "
            "CRITICAL: In execution_authorization, include exact keys operation_id, manifest_sha256, pbs_sha256, verifier_sha256, "
            "max_new_pbs_submissions=1, and automatic_retries=0 matching required_execution_authorization_fields."
        ),
        "Corrective recovery after 1428866.mmaster02 Exit 247 watchdog STA-path defect; preserves frozen CE8D5EDC and 1428728 datacheck while completing fixed-mesh RIKS reference forward solve under 8 h walltime.",
        "Explicit APPROVE authorizing exact controller deployment and 1-job execution of C3_B45K_RIKS_SOLVE_V4 via Invoke-Mode1Execution.ps1.",
    )

    # 4. RC03 V4 R3 Coordinated Binding Closure & Stage-1 Hold Datacheck Release
    rc = closure["rc03_v4_r3"]
    p_rc03 = make_packet(
        "HND-C22R-RC03R3-20261216-001",
        "RC03_V4_R3_COORDINATED_CONTROLLER_DEPLOYMENT_AND_STAGE1_DC_RELEASE",
        commit,
        {
            "job_id": rc["job_id"],
            "contract_id": rc["contract_id"],
            "attempt_id": rc["attempt_id"],
            "auth_id": rc["auth_id"],
            "allowance_id": rc["allowance_id"],
            "reconciled_defects": (
                "Added bounds guard IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) RETURN before OUTDIR_STR(1:L_OUTDIR) "
                "inside tri-state INQUIRE IRCPT_PRESENT (closing forrtl severe 29 + substring bounds defect), verified on "
                "cluster via Intel Fortran 2021 -check bounds -warn all -traceback (absent=0, present=1, neg=-1, zero=-1, max_480=0, oversize_481=-1, oversize_550=-1) "
                "and Abaqus 2023 'abaqus make' COMPLETED, with dual-profile Stage-1 controller binding (preserving V4 R1 and A6Q-V4-AUTHORIZATION-0001 untouched)."
            ),
            "staged_artifacts": {
                "uel_path": "models/pandey_kumar_mode1/333_rc03v4_stage1_hold_dc_v2/f42_mixed_uel_restart_aware_rc03_v4_r3.for",
                "uel_sha256": rc["uel_sha256"],
                "uel_anchor_sha256": rc["uel_anchor_sha256"],
                "uel_url": blob_url(commit, "models/pandey_kumar_mode1/333_rc03v4_stage1_hold_dc_v2/f42_mixed_uel_restart_aware_rc03_v4_r3.for"),
                "pbs_path": rc["pbs_path"],
                "pbs_sha256": rc["pbs_sha256"],
                "pbs_url": blob_url(commit, rc["pbs_path"]),
                "manifest_path": rc["manifest_path"],
                "manifest_sha256": rc["manifest_sha256"],
                "manifest_url": blob_url(commit, rc["manifest_path"]),
                "deck_sha256": rc["deck_sha256"],
            },
            "controller_closure_candidate_files": {
                k: {
                    "live_path": v.get("live_path"),
                    "candidate_url": blob_url(commit, v["candidate_path"]),
                    "patch_url": blob_url(commit, v["patch_path"]) if "patch_path" in v else None,
                    "before_sha256": v.get("before_sha256") or v.get("base_sha256"),
                    "after_sha256": v["after_sha256"],
                }
                for k, v in ctrl.items()
                if "live_path" in v
            },
            "cluster_compile_and_bounds_check": "run_fortran_check.sh (TRISTATE_AND_ABAQUS_MAKE_OK) + run_fortran_bounds_check.sh (CHECK_BOUNDS_SUITE_OK) + test_rc03_r3_binding_closure.py PASS.",
            "resources": "DATACHECK ONLY, 1 CPU, 16 GB, 0.5 h, queue entry_imfdfkmq, single-rank serial, max_submissions=1, automatic_retry=false",
            "acceptance_criteria": "Exit 0; Abaqus Stage-1 datacheck compilation/link + tri-state IRCPT absence check (AC1-1..AC1-5); datacheck only (does not certify SOLVE/RESTART).",
        },
        (
            "Approve exact coordinated controller-closure deployment to scripts/hpc/ (if not already applied by B45KV5) AND "
            "exact 1-job corrective Stage-1 Hold Datacheck release for c3_c07q_a1_s1_hold_dc_r3 via "
            "STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V5.json and submit_M1_RC03V4_S1_HOLD_DC_R3.pbs "
            "(1 CPU, 16 GB, 0.5 h, DATACHECK ONLY, max_submissions=1, 0 retries) via scripts/hpc/Invoke-Mode1Execution.ps1."
        ),
        "Corrective Stage-1 datacheck after 1429020 forrtl severe (29) abort with cluster-verified -check bounds tri-state guard; datacheck tests native compile/link and absence probe only, not physical SOLVE or RESTART qualification.",
        "Explicit APPROVE authorizing coordinated controller binding deployment and 1-job Stage-1 datacheck execution of c3_c07q_a1_s1_hold_dc_r3.",
    )

    print(json.dumps({
        "commit": commit,
        "c1_c01": str(p_c1),
        "c2_c01": str(p_c2),
        "b45k_v5": str(p_b45k),
        "rc03_r3": str(p_rc03),
    }, indent=2))


if __name__ == "__main__":
    main()
