"""Build narrow 1-line preflight amendment review HND-C22R-B45KV6PF-20261216-001 AND updated HND-C22R-RC03R3-20261216-001."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess

REPO_ROOT = Path(__file__).resolve().parents[3]
BRIDGE_DIR = REPO_ROOT / "project_coordination" / "bridge_thesis_review"
BRANCH = "agy/gap-f1640-10-r1-implementation"
REPO_URL = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def head_commit() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()


def blob_url(commit: str, rel: str) -> str:
    return f"{REPO_URL}/blob/{commit}/{rel}"


def make_packet(handoff_id: str, review_type: str, commit: str, evidence: dict, request_text: str, uncertainty: str, expected_result: str) -> Path:
    payload = {
        "correlation_id": handoff_id,
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "task_id": "METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "iteration": 65,
        "operation_id": "independent_review",
        "reviewed_commit": commit,
        "branch": BRANCH,
        "github_commit_url": f"{REPO_URL}/commit/{commit}",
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
    closure = json.loads(
        (REPO_ROOT / "results/validation/cross_benchmark_regression_v1/controller_closure_candidate/COORDINATED_BINDING_CLOSURE_SUMMARY.json").read_text(encoding="utf-8")
    )
    b6 = closure["b45k_v6"]
    rc = closure["rc03_v4_r3"]
    ctrl = closure["controller_files"]
    pf = ctrl["preflight_package49_authorization.py"]

    # 1. Narrow 1-line preflight amendment HND-C22R-B45KV6PF-20261216-001
    p_pf = make_packet(
        "HND-C22R-B45KV6PF-20261216-001",
        "B45K_V6_ONE_LINE_PREFLIGHT_CORRELATION_AMENDMENT_AND_DEPLOYMENT_APPROVAL",
        commit,
        {
            "prior_approved_release": {
                "handoff_id": "HND-C22R-B45KV6-20261216-001",
                "decision": "APPROVE",
                "status": "PRESERVED_UNCONSUMED (0 PBS submitted; VerifyOnly stopped fail-closed on preflight line 841, scripts/hpc/ restored to pre-deploy baseline).",
            },
            "unchanged_approved_b45k_v6_identities": {
                "manifest_path": b6["manifest_path"],
                "manifest_sha256": b6["manifest_sha256"],
                "pbs_path": b6["pbs_path"],
                "pbs_sha256": b6["pbs_sha256"],
                "verifier_path": b6["verifier_path"],
                "verifier_sha256": b6["verifier_sha256"],
                "mode1_execution_gate_after_sha256": ctrl["mode1_execution_gate.py"]["after_sha256"],
                "rc03v4_stage1_trust_root_after_sha256": ctrl["rc03v4_stage1_trust_root.py"]["after_sha256"],
                "submit_mode1batch_after_sha256": ctrl["Submit-Mode1Batch.ps1"]["after_sha256"],
            },
            "single_file_amendment": {
                "file": "preflight_package49_authorization.py",
                "live_before_sha256": pf["before_sha256"],
                "live_before_bytes": pf["before_bytes"],
                "previous_reviewed_sha256": "6CF2C3E6710D20371C1B5A444C76671D40487A1E0C85A8D5290E9C2BC56FAB1A",
                "amended_after_sha256": pf["after_sha256"],
                "amended_after_bytes": pf["after_bytes"],
                "candidate_url": blob_url(commit, pf["candidate_path"]),
                "patch_url": blob_url(commit, pf["patch_path"]),
                "exact_1line_fix_at_line_841": (
                    "Line 841 of preflight_package49_authorization.py previously still checked "
                    "verification['correlation'] == standalone_pin['authorization_correlation_id'] (causing VerifyOnly to fail closed "
                    "on DC_ATTEMPT_LOCAL_VERIFICATION.json HND-C22R-B45KOUT-20261215-001); amended line 841 to match gate line 1302: "
                    "== standalone_pin.get('predecessor_verification_correlation_id', standalone_pin['authorization_correlation_id'])."
                ),
            },
            "test_verification": "Ran 16 tests in 6.030s OK across test_b45k_v4_binding_closure.py (including new test_t11_preflight_line841_accepts_historical_predecessor_correlation) and test_rc03_r3_binding_closure.py; PS1_PARSE_ERRORS=0.",
        },
        (
            f"Verify exact 1-line line-841 amendment to preflight_package49_authorization.py ({pf['after_sha256']}) at commit {commit} "
            "and APPROVE coordinated deployment of all 4 updated scripts/hpc/ files (with unchanged B45K_V6 manifest 0BAB3D87, "
            "V6 PBS DE6D305A, and v5 verifier 9C246FB9) plus execution of 1 B45K SOLVE job under preserved HND-C22R-B45KV6-20261216-001 "
            "once-only allowance (0 retries, 1 CPU, 16 GB, 8 h). Zero RC03 R3 execution authorized by this amendment."
        ),
        "Single-line controller preflight correlation fix on line 841 so VerifyOnly accepts 1428728.mmaster02 predecessor verification HND-C22R-B45KOUT-20261215-001 while checking B45K V6 authorization.",
        "Explicit APPROVE confirming amended 4-file controller deployment (preflight after_sha256 E69817B4...) and preserving B45K_V6 single-job execution release.",
    )

    # 2. Updated RC03 R3 request referencing exact HEAD commit & current 4-file controller hashes
    p_rc = make_packet(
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
                "cluster via Intel Fortran 2021 -check bounds -warn all -traceback (CHECK_BOUNDS_SUITE_OK) and Abaqus 2023 "
                "'abaqus make' COMPLETED, with dual-profile Stage-1 controller binding (preserving V4 R1 and A6Q-V4-AUTHORIZATION-0001 untouched)."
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
            "cluster_and_unit_tests": "run_fortran_check.sh (TRISTATE_AND_ABAQUS_MAKE_OK) + run_fortran_bounds_check.sh (CHECK_BOUNDS_SUITE_OK) + test_rc03_r3_binding_closure.py + test_b45k_v4_binding_closure.py: 16/16 PASS.",
            "resources": "DATACHECK ONLY, 1 CPU, 16 GB, 0.5 h, queue entry_imfdfkmq, single-rank serial, max_submissions=1, automatic_retry=false",
            "acceptance_criteria": "Exit 0; Abaqus Stage-1 datacheck compilation/link + tri-state IRCPT absence check (AC1-1..AC1-5); datacheck only (does not certify SOLVE/RESTART).",
        },
        (
            f"Approve exact Stage-1 Hold Datacheck release for c3_c07q_a1_s1_hold_dc_r3 at commit {commit} "
            "(using coordinated 4-file controller closure in scripts/hpc/, STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V5.json "
            "5AF6E91C..., submit_M1_RC03V4_S1_HOLD_DC_R3.pbs 89D42716..., UEL 83AB2F60..., 1 CPU, 16 GB, 0.5 h, DATACHECK ONLY, "
            "max_submissions=1, automatic_retries=0) via scripts/hpc/Invoke-Mode1Execution.ps1."
        ),
        "Corrective Stage-1 datacheck after 1429020 forrtl severe (29) abort with cluster-verified -check bounds tri-state guard; datacheck tests native compile/link and absence probe only, not physical SOLVE or RESTART qualification.",
        "Explicit APPROVE authorizing 1-job Stage-1 datacheck execution of c3_c07q_a1_s1_hold_dc_r3 under verified controller closure.",
    )

    print(json.dumps({"commit": commit, "b45k_pf": str(p_pf), "rc03_r3": str(p_rc)}, indent=2))


if __name__ == "__main__":
    main()
