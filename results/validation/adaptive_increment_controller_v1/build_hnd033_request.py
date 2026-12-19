#!/usr/bin/env python3
"""Build HND-C22R-ADAPTINC-DONPREP-20261219-033 (DONOR_REFINEMENT_VERIFICATION_PREP_V1, 0 HPC)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
HID = "HND-C22R-ADAPTINC-DONPREP-20261219-033"
OUT = ROOT / f"project_coordination/bridge_thesis_review/{HID}.request-draft.txt"
COMMIT = "e69509dd8ba41c14a82078270e013c8d53a40af6"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def sha256_of(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().upper()


def main() -> int:
    rels = {
        "prep_doc": "results/validation/adaptive_increment_controller_v1/DONOR_REFINEMENT_VERIFICATION_PREP_V1.md",
        "trigger_py": "results/validation/adaptive_increment_controller_v1/path_ahead_refinement_trigger.py",
        "c1_builder": "results/validation/adaptive_increment_controller_v1/build_c1_donor_v8_h05_offline.py",
        "c3_builder": "results/validation/adaptive_increment_controller_v1/build_c3_pathahead_h05_offline.py",
        "prep_tests": "results/validation/adaptive_increment_controller_v1/tests/test_donor_refinement_prep_v1.py",
        "c1_summary": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r2_donor_v8_h05_entryq/PACKAGE_BUILD_SUMMARY.json",
        "c3_summary": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_c04_exp5_r2_pathahead_h05_entryq/PACKAGE_BUILD_SUMMARY.json",
    }
    donor_rel = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_c04_exp5_r2_conf_u052235_entryq/solve/PK_C3_C04_EXP5R2_CONF_U052235.inp"
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": "DONOR_REFINEMENT_VERIFICATION_PREP_V1",
        "title": "Offline prep: Case 1 refined donor V8 (h<=l0/2) and Case 3 path-ahead variant (h/l0<=0.5), 0 HPC",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "commit_sha": COMMIT,
        "model_used": "Gemini Helium (High)",
        "prior_review_reconciled": "HND-C22R-ADAPTINC-PEAKDISC-20261219-032 (APPROVE / WAIT)",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": (
                "Both packages are OFFLINE_PREP_ONLY_DO_NOT_SUBMIT (0 HPC, max_submissions=0). "
                "Whether Case 1 V8 (h_med=0.002612 mm, h/l0=0.3482 ahead of tip, early trigger max_d~0.30) "
                "reduces peak overshoot from +30.22% to within +-5% of Normal 0.793233 kN remains unverified "
                "until an authorized solver run executes after framework validation and owner go. "
                "In Case 3 path-ahead V1 (13,524->15,320 el), 3 transition triangles entered d>=0.20 lookahead "
                "after real flank-aware transfer shifted the boundary slightly (137->3 remaining coarse elements, "
                "97.8% cleared); offline 10-inc staggered proxy gave RF2=-1.4125% (single-pass -0.1476%, 0/0 healing), "
                "but full Abaqus hold+advance convergence and peak reduction remain untested."
            ),
            "expected_numerical_result": (
                "0 new HPC submissions, 0 cluster uploads, 0 live trust-root edits. Two sealed conforming Q4+T3 "
                "EXP_V5_R2 (3DCE168B...) offline DC+SOLVE verification packages with 0 hanging ties, 0 T-junctions, "
                "exact hole/slit preservation, operation_id<=64 chars, OFFLINE_PREP_ONLY_DO_NOT_SUBMIT manifests, "
                "reusable causal path_ahead_refinement_trigger.py, 6/6 new integrity tests + 74 regression tests passing."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "VERIFIED",
            "causal_evidence": {
                "donor_sha256": sha256_of(donor_rel),
                "donor_step": "Case 3 C04 terminal S2 Inc-120 (u2=0.052235 mm, 1430221.mmaster02) -> offline path-ahead receiver; Case 1 V8 uses symmetric initial notch geometry only (no future frames).",
                "indicator_frame_range": "Case 3 C00 Inc589 -> C04 Inc120; Case 1 geometry-only notch tip (0.50, 0.50).",
                "held_out_later_solution": "None executed (0 HPC offline prep only; future runs gated on framework validation + owner go).",
                "uses_future_frames": False,
                "remesh_time": 1.0,
                "maximum_indicator_time": 1.0,
            },
        },
        "governance_status": {
            "new_hpc_submissions": 0,
            "active_cluster_jobs_own": 0,
            "submission_gate": "OFFLINE_PREP_ONLY_DO_NOT_SUBMIT (requires framework validation + owner go)",
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "master_goal_status": "OPEN",
        },
        "packages_summary": {
            "case1_v8_h05": {
                "dir": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r2_donor_v8_h05_entryq",
                "elems": "3,367 (3,051 Q4 + 316 T3, 3,335 nodes, 0 ties, 0 T-junc, 50 slit flank nodes)",
                "ahead_roi_3l0": "124 el (was 4), h_med=0.002612 mm (h/l0=0.3482, BFM 1.1741), h_max=0.003053 mm <= 0.00375 mm (l0/2)",
                "trigger_and_criterion": "early trigger max_d~0.30; success peak within +-5% of Normal 0.793233 kN ([0.753571, 0.832894] kN)",
                "note": "Wake-side slit elements (x<0.50) intentionally kept unsplit to avoid zero-thickness slit T-junctions.",
            },
            "case3_pathahead_h05": {
                "dir": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_c04_exp5_r2_pathahead_h05_entryq",
                "elems": "15,320 (8,442 Q4 + 6,878 T3, 12,293 nodes, 0 ties, 0 T-junc, 3/3 holes untouched)",
                "trigger_before_after": "lookahead_l0=4.0, h/l0<=0.50, d_front=0.20, d_max_intact=0.45, bc_rings=10: 137 coarse (max 1.5265) -> 3 remaining transition triangles (97.8% cleared) post-transfer",
                "offline_reeq": "single-pass converged 2 iters RF2=-0.1476%, E_el=-0.0945%, heal 0/0; 10-inc staggered RF2=-1.4125%, heal 0/0",
                "advance_and_controls": "delta_u2=+0.010 mm (0.052235->0.062235 mm, 100 incs), Step-1 controls=60,60,70,80,75,4,100,10",
            },
        },
        "tests": {
            "new_prep_suite": "results/validation/adaptive_increment_controller_v1/tests/test_donor_refinement_prep_v1.py: 6 passed in 0.56s",
            "full_controller_suite": "results/validation/adaptive_increment_controller_v1/tests: 74 passed, 1 skipped (pre-finalization), 18 deselected in 51.15s",
        },
        "evidence_urls": {k: url(v) for k, v in rels.items()},
        "requested_review": {
            "decision_type_A_permission": "NO HPC permission requested; both packages strictly OFFLINE_PREP_ONLY_DO_NOT_SUBMIT.",
            "decision_type_B_scientific_acceptance": "Review design soundness of Case 1 V8 (h<=l0/2 ahead of tip, max_d~0.30, +-5% peak criterion) and Case 3 path-ahead trigger/package (lookahead 4*l0, 137->3 coarse, SP -0.15%, 10-inc -1.41%, short +0.010 mm advance).",
            "decision_type_C_overall_goal": "Master goal remains OPEN pending benchmark completions and owner go.",
            "question": "Please review both offline verification packages at commit e69509dd8 (0 HPC, DO NOT SUBMIT). Confirm whether the Case 1 wake-side unsplit slit design and the Case 3 137->3 post-transfer transition triangles are acceptable for the eventual owner-authorized verification run, and whether to release ACTIVE_SESSION.json cleanly again. Master OPEN; no GOAL_COMPLETE.",
            "model_used": "Gemini Helium (High)",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
