#!/usr/bin/env python3
"""Build HND-C22R-ADAPTINC-C4SEV-20261218-028 Case 4 C06 full-severance INDEPENDENT_STRUCTURED_REVIEW_V1 request."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
OUT = ROOT / "project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-C4SEV-20261218-028.request-draft.txt"
HID = "HND-C22R-ADAPTINC-C4SEV-20261218-028"
COMMIT = "a594d796377d324882a8ac47a7724387f5eb840e"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def sha256_of(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().upper()


def main() -> int:
    rels = {
        "c4_summary_metrics": "results/validation/adaptive_increment_controller_v1/C4_R125_NOLS_CYCLE_METRICS.json",
        "c4_report": "results/validation/adaptive_increment_controller_v1/C4_R125_NOLS_SEVERANCE_REPORT_20261218.md",
        "c4_c05_metrics": "results/validation/adaptive_increment_controller_v1/C4_C05_CYCLE_METRICS.json",
        "c4_c06_metrics": "results/validation/adaptive_increment_controller_v1/C4_C06_CYCLE_METRICS.json",
        "c4_full_history": "results/validation/adaptive_increment_controller_v1/C4_R125_NOLS_FULL_HISTORY.csv",
        "c4_cost_accounting": "results/validation/adaptive_increment_controller_v1/C4_R125_NOLS_COST_ACCOUNTING.json",
        "c4_c04_rejected": "results/validation/adaptive_increment_controller_v1/C4_C04_ATTEMPT1_1430016_REJECTED.json",
        "c4_c06_pkg_summary": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_c06_exp5_r2_conf_u00920_entryq/PACKAGE_BUILD_SUMMARY.json",
        "c4_c06_dc_receipt": "project_coordination/p2_c4_c06_conf_u00920_stage1_terminal_receipt.json",
        "fig_c4_sequence": "results/validation/adaptive_increment_controller_v1/figures/fig_c4_r125_nols_sequence.png",
        "fig_c4_crack_meshes": "results/validation/adaptive_increment_controller_v1/figures/fig_c4_r125_nols_crack_meshes.png",
        "fig_c4_load_disp": "results/validation/adaptive_increment_controller_v1/figures/fig_c4_r125_nols_load_disp.png",
        "session_report": "project_coordination/sessions/2026-12-18_commandcode_case4_c06_severance.md",
    }
    donor_rel = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_c05_exp5_r2_conf_u00770_entryq/solve/PK_C4_C05_EXP5R2_CONF_U00770.inp"
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": "METHOD_C_CASE4_C06_SEVERANCE_20261218",
        "title": "Case 4 C06 same-mesh final severance RF2 0.25% peak gate PASS",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "commit_sha": COMMIT,
        "model_used": "DeepSeek V4.1 Flash (latest)",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": (
                "Case 4 C06 is a same-mesh 8201-element conforming Q4+T3 continuation from C05 terminal Step-2 Inc-300 "
                "(u2 0.009200 mm, RF2 0.075423 kN). Offline single-pass jump -0.069%, 10-stag -0.201%, 80-stag -0.207%; "
                "further 8595-element RG was rejected at -8.53% / -16.70%. No remesh is performed in C06; physical "
                "uncertainty is limited to the 8201-element discretization and l0=0.0080 mm length scale, with all "
                "metrics measured directly from Abaqus ODB/DAT."
            ),
            "expected_numerical_result": (
                "Case 4 C06 final severance candidate: DC 1430161 Exit 0, SOLVE 1430162 Exit 0, hold RF2 jump "
                "-0.1974% (gate +-5%), healing 0/0, 7/7 holes untouched, 0 hanging ties, terminal RF2 0.001904 kN "
                "= 0.2494% of peak (below 5% threshold 0.038172 kN) = full severance."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "VERIFIED",
            "causal_evidence": {
                "donor_sha256": sha256_of(donor_rel),
                "donor_step": "C05 terminal Step-2 Inc-300 (u2=0.009200 mm, 1430158.mmaster02) -> C06 same-mesh continuation (1430162.mmaster02)",
                "indicator_frame_range": "V7C Inc 733 -> C01 Inc 20 -> C02 Inc 50 -> C03 Inc 140 -> C04B Inc 180 -> C05 Inc 300 -> C06 Inc 330 (u2 0.012500 mm)",
                "held_out_later_solution": "C06 Step-2 Inc 1..330 (1430162.mmaster02) evaluated only after donor C05 Inc-300 state was fixed; no future frames used for remeshing (C06 is same-mesh).",
                "uses_future_frames": False,
                "remesh_time": 1.0,
                "maximum_indicator_time": 1.0,
            },
        },
        "governance_status": {
            "owner_decision_20261218": "No HPC job-count limit; only resource availability. 4-job count limit removed from preflight/gate (commit 90a420188), once-only accounting/integrity/datacheck gates preserved.",
            "active_cluster_jobs_own": 0,
            "active_cluster_jobs_total_user": 4,
            "retries": 0,
            "duplicate_submissions": 0,
            "rollback_cycles": 1,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "prior_review_reconciled": "HND-C22R-ADAPTINC-C4SEV-20261218-027 (APPROVE / CONTINUE)",
            "protocol_active": "ROLLBACK-ON-GATE-BREACH (owner-approved 2026-12-17 21:57 CET)",
            "master_goal_status": "OPEN",
        },
        "image_manifest": [
            {
                "case_id": "Case 4 C02-C06 terminal damage contours & 7 holes",
                "state_or_load": "terminal C03/C04B/C05/C06 states (u2 0.0071/0.0079/0.0092/0.0125 mm)",
                "path": rels["fig_c4_crack_meshes"],
                "url": url(rels["fig_c4_crack_meshes"]),
                "commit": COMMIT,
                "source_mesh_revision": COMMIT,
                "sha256": sha256_of(rels["fig_c4_crack_meshes"]),
            },
            {
                "case_id": "Case 4 C01-C06 sequence metrics & hold gate",
                "state_or_load": "V7C->C06 sequence terminal states",
                "path": rels["fig_c4_sequence"],
                "url": url(rels["fig_c4_sequence"]),
                "commit": COMMIT,
                "source_mesh_revision": COMMIT,
                "sha256": sha256_of(rels["fig_c4_sequence"]),
            },
            {
                "case_id": "Case 4 causal stitched load-displacement V7C->C06",
                "state_or_load": "V7C donor -> C06 u2=0.0125 mm",
                "path": rels["fig_c4_load_disp"],
                "url": url(rels["fig_c4_load_disp"]),
                "commit": COMMIT,
                "source_mesh_revision": COMMIT,
                "sha256": sha256_of(rels["fig_c4_load_disp"]),
            },
        ],
        "evidence_urls": {k: url(v) for k, v in rels.items()},
        "case4_c06_summary": {
            "DC_1430161": "PK_C4_C06_EXP5R2_CONF_U00920_EQ_DC Exit 0 (00:00:19), datacheck passed=true, G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3 sealed F55B4CAC...",
            "SOLVE_1430162": "PK_C4_C06_EXP5R2_CONF_U00920_EQ Exit 0, walltime 00:13:16, cput 00:12:29, mem 3492 MB, STA completed successfully.",
            "metrics": "8201 el (4549 Q4 + 3652 T3, 0 ties, 7/7 holes untouched); u2 0.009200 -> 0.012500; hold RF2 -0.1974% (e_el -0.1638%, e_fr +0.0330%); healing 0/0; max_d_end 1.0; terminal RF2 0.0019040848 kN = 0.2494% peak (threshold 0.038172 kN); tip (1.0,0.5); 503 nodes d>=0.5.",
            "physical": "FULL SEVERANCE achieved on same-mesh 8201-element continuation; all six accepted Case 4 cycles C01-C06 PASS; C04 Attempt 1 (1430016, Exit 1) preserved and rollback verified via C04B 1430152.",
            "cost": "C4 grand total walltime 104.30 min (6258 s) including donor V7C, five remesh cycles, C06, and rejected C04 Attempt 1.",
        },
        "requested_review": {
            "decision_type_A_permission": "No new execution requested; after severance, Case 3 strategy and single-job autonomous driver are owner decisions. Do not start them.",
            "decision_type_B_scientific_acceptance": "Review Case 4 C06 same-mesh final severance (RF2 0.25% peak, gate PASS, healing 0, 7/7 holes untouched), updated C4 metrics/full-history/cost/figures, and 4-job limit removal commit 90a420188.",
            "decision_type_C_overall_goal": "Master goal remains OPEN (Case 4 complete/severed; Case 3 strategy and autonomous driver await owner decision).",
            "question": "Case 4 C06 completed at 1430162 Exit 0: hold RF2 -0.1974%, heal 0/0, 7/7 holes untouched, terminal RF2 0.001904 kN = 0.25% of peak <5% threshold (full severance). All Case 4 C01-C06 accepted with preserved C04 rollback. Please review C06 evidence/figures; master OPEN. After this, stop for owner decision on Case 3 strategy and single-job autonomous driver.",
            "model_used": "DeepSeek V4.1 Flash (latest)",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
