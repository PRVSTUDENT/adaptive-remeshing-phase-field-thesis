#!/usr/bin/env python3
"""Build HND-C22R-ADAPTINC-SEQ2-20261217-022 INDEPENDENT_STRUCTURED_REVIEW_V1 request (second shift)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
OUT = ROOT / "project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-SEQ2-20261217-022.request-draft.txt"
HID = "HND-C22R-ADAPTINC-SEQ2-20261217-022"
COMMIT = "69e3434291db7d98423b553af86daaad6fb76f66"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def main() -> int:
    rels = {
        "overnight_jobs_record": "project_coordination/OVERNIGHT_JOBS_20261217.md",
        "case1_blocker": "results/validation/adaptive_increment_controller_v1/CASE1_LOOP_BLOCKER_20261217.json",
        "case1_builder_offline": "results/validation/adaptive_increment_controller_v1/build_c1_c01_r125_nols_package.py",
        "c08_dc_receipt": "project_coordination/p1_c2_c08_r125_nols_stage1_terminal_receipt.json",
        "v7c_dc_receipt": "project_coordination/p2_c4_v7c_cosine_stage1_terminal_receipt.json",
        "c2_metrics": "results/validation/adaptive_increment_controller_v1/C2_R125_NOLS_CYCLE_METRICS.json",
        "continuation_report": "results/validation/adaptive_increment_controller_v1/C2_R125_NOLS_AND_C4V6_CONTINUATION_REPORT_20261217.md",
    }
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": "METHOD_C_CASE1_LOOP_AND_OVERNIGHT_JOBS_20261217",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "commit_sha": COMMIT,
        "model_used": "deepseek/deepseek-v4.1-flash (command-code coordinator, sole writer)",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": "Case 2 post-hole continuation C08 (1429959) and Case 4 V7C donor (1429962) are submitted and unharvested; Case 1 loop blocked on duplicated slit-flank interpolation defect; normal-baseline job 3b not submitted.",
            "expected_numerical_result": "Review of second-shift actions (HND-021 APPROVE executed): C08/V7C overnight jobs, preserved V7 DC failure, Case 1 blocker evidence, and proposed bounded flank-aware interpolation fix before Case 1 C01.",
            "indicator_type": "DAMAGE_ENVELOPE",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "PLANNED",
        },
        "governance_status": {
            "active_cluster_jobs": 2,
            "active_job_list": ["1429959.mmaster02 (Case 2 C08 SOLVE)", "1429962.mmaster02 (Case 4 V7C SOLVE)"],
            "duplicate_submissions": 0,
            "retries": 0,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "prior_review_reconciled": "HND-C22R-ADAPTINC-SEQ-20261217-021 (APPROVE / CONTINUE, commit e6d3e284 verified)",
            "session_released": True,
        },
        "evidence_urls": {k: url(v) for k, v in rels.items()},
        "hnd021_actions": {
            "a_while_pc_on_case1_loop": "BLOCKED (no HPC submitted): Case 1 donor mesh 1429623 has 25 duplicated slit-flank coordinates at y=0.50 x<=0.48; pilot._interpolate_nodal_state_nonmatching maps receiver node 85 at (0,0.5) to the upper-flank donor u (node 2988) instead of its own; element 12 at notch mouth mixes flanks -> POS_M max 31.76, consistent-H sum 2010.5 vs 81.05 for validated FIX-13 receiver; single-pass re-equilibration snaps max_d to 1.0 (+812..+2006% E_fr) at inc 288/330/380/430/470/500. FIX-13 receiver gives SP rf2 -1.22%, E_fr +3.3% but has 36 hanging ties (rejected by 0-tie conforming builder).",
            "b_overnight_job_1_case2_posthole": "C08: 1429958 DC Exit 0 (25 s) -> 1429959 SOLVE submitted (u2 0.0073->0.0120, 1000 inc dt 0.001, NOLS-hold, same 1.25^3 conforming 3310-el mesh, 8 h, entryq->shortq).",
            "b_overnight_job_2_case4_v7": "V7C cosine donor: 1429961 DC Exit 0 (26 s) -> 1429962 SOLVE submitted (u2_hold 0.00650, dt 0.0005 -> 2000 inc, 4 h). Preserved failure: V7 1429960 DC Exit 1 (cloned cb_exec_mode_v3.txt stale auth_sha256 -> UEL 'A6-MODE: attempt authorisation digest mismatch'); fixed in V7C (auth_sha256 recomputed, verified). V7B never submitted (SSH allowlist path mismatch).",
            "b_overnight_job_3_normal_baselines": "NOT SUBMITTED (honest gap): available normal area-refined decks are 13.2 MB / 69.7 MB single-file decks (PK_COST_CASE1_NORMAL.inp, PK_COST_CASE5_NORMAL.inp, older UEL) requiring dedicated cosine-ramp re-authoring and qualification; not completed in the window.",
        },
        "requested_review": {
            "decision_type_A_permission": "Request approval for a bounded shared-engine fix: make pilot._interpolate_nodal_state_nonmatching flank-aware for duplicated-coordinate slit nodes (node identity/side ownership) with declared regression scope = Case 1/Case 2 transfer + the existing 69-test adaptive_increment_controller_v1 suite; no physics/tolerance change.",
            "decision_type_B_scientific_acceptance": "Review the second-shift evidence and the Case 1 blocker diagnosis (offline only; no Case 1 HPC submitted).",
            "decision_type_C_overall_goal": "Master goal OPEN; no GOAL_COMPLETE.",
            "question": "HND-021 second shift executed: C08 (1429959) and Case 4 V7C (1429962) overnight SOLVEs submitted, V7 DC failure 1429960 preserved and corrected; normal-baseline job 3b not submitted (documented); Case 1 loop BLOCKED on duplicated slit-flank interpolation defect (POS_M outliers 31.76, H 2010 vs 81, SP max_d snap to 1.0) with validated FIX-13 receiver having 36 hanging ties. Approve bounded flank-aware interpolation fix (declared regression scope) to resume Case 1? Master OPEN.",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
