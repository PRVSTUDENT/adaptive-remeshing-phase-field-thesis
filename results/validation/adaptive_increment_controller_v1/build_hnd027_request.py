#!/usr/bin/env python3
"""Build HND-C22R-ADAPTINC-C4SEV-20261218-027 Priority-2 Case 4 C02-C05 + C06 Queue Block INDEPENDENT_STRUCTURED_REVIEW_V1 request."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
OUT = ROOT / "project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-C4SEV-20261218-027.request-draft.txt"
HID = "HND-C22R-ADAPTINC-C4SEV-20261218-027"
COMMIT = "1e729d7b84eb4632b2bf4f9d59d5d774165ef910"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def sha256_of(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().upper()


def main() -> int:
    rels = {
        "c4_summary_metrics": "results/validation/adaptive_increment_controller_v1/C4_R125_NOLS_CYCLE_METRICS.json",
        "c4_report": "results/validation/adaptive_increment_controller_v1/C4_R125_NOLS_SEVERANCE_REPORT_20261218.md",
        "c4_c02_metrics": "results/validation/adaptive_increment_controller_v1/C4_C02_CYCLE_METRICS.json",
        "c4_c03_metrics": "results/validation/adaptive_increment_controller_v1/C4_C03_CYCLE_METRICS.json",
        "c4_c04_rejected": "results/validation/adaptive_increment_controller_v1/C4_C04_ATTEMPT1_1430016_REJECTED.json",
        "c4_c04b_metrics": "results/validation/adaptive_increment_controller_v1/C4_C04B_CYCLE_METRICS.json",
        "c4_c05_metrics": "results/validation/adaptive_increment_controller_v1/C4_C05_CYCLE_METRICS.json",
        "c4_c06_pkg_summary": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_c06_exp5_r2_conf_u00920_entryq/PACKAGE_BUILD_SUMMARY.json",
        "fig_c4_sequence": "results/validation/adaptive_increment_controller_v1/figures/fig_c4_r125_nols_sequence.png",
        "fig_c4_crack_meshes": "results/validation/adaptive_increment_controller_v1/figures/fig_c4_r125_nols_crack_meshes.png",
        "fig_c4_donor_vs_receiver": "results/validation/adaptive_increment_controller_v1/figures/fig_c4_c01_donor_vs_receiver_mesh.png",
        "overnight_jobs": "project_coordination/OVERNIGHT_JOBS_20261217.md",
    }
    donor_rel = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_c04b_exp5_r2_conf_u00680_entryq/solve/PK_C4_C04B_EXP5R2_CONF_U00680.inp"
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": "METHOD_C_CASE1_SEVERANCE_AND_CASE4_CYCLES_20261218",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "commit_sha": COMMIT,
        "model_used": "Gemini 4 Hydrogen (High)",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": (
                "Case 4 C01-C05 executed strictly under causal prefix cutoffs and ROLLBACK-ON-GATE-BREACH; C05 reached "
                "RF2=0.075423 kN (9.88% of C01 0.763440 kN peak, -90.12% load drop) with a ~0.03 mm final ligament "
                "above Hole 1; remaining <5% severance step (C06, u2 0.0092->0.0125 mm) is built and cluster-staged "
                "but blocked by the external 4-job user limit."
            ),
            "expected_numerical_result": (
                "Priority 2 Case 4 C01-C05 progression + C06 readiness review: 5 accepted cycles (C01-C05) Exit 0 with 0 "
                "ties, 7/7 holes untouched, 0 healing, hold RF2 jump -2.71% -> -1.39% -> -1.53% -> -0.85% -> -0.32% "
                "(all PASS <= 5%), plus preserved C04 Attempt 1 rollback proof (1430016 Exit 1 at Inc-160 collapse cliff "
                "-> rolled back to Inc-140 C04B 1430152 Exit 0). Master goal OPEN; Case 4 C06 ready once cluster slot opens."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "VERIFIED",
            "causal_evidence": {
                "donor_sha256": sha256_of(donor_rel),
                "donor_step": "C04B Step-2 Inc-180 (u2=0.007700 mm, 1430152.mmaster02) -> C05 Inc-300 (u2=0.009200 mm, 1430158.mmaster02)",
                "indicator_frame_range": "V7C Inc 733 -> C01 Inc 20 -> C02 Inc 50 -> C03 Inc 140 -> C04B Inc 180 -> C05 Inc 300",
                "held_out_later_solution": "C05 Step-2 Inc 181..300 (1430158.mmaster02); pending C06 same-mesh continuation u2=0.0092->0.0125 mm",
                "uses_future_frames": False,
                "remesh_time": 0.81818181,
                "maximum_indicator_time": 0.81818181,
            },
        },
        "governance_status": {
            "active_cluster_jobs_own": 0,
            "active_cluster_jobs_total_user": 4,
            "active_user_job_ids": [
                "1429992.mmaster02 (PK_NORM_R*, shortq 12h, 06:08 elapsed)",
                "1430043.mmaster02 (PK_NORM_R*, mediumq 36h, 01:48 elapsed)",
                "1430156.mmaster02 (PK_NORM_R*, mediumq 36h, 01:14 elapsed)",
                "1430160.mmaster02 (PK_NORM_R*, shortq 12h, 00:18 elapsed)",
            ],
            "submission_blocker": "Four-job project resource limit reached in Invoke-Mode1Execution.ps1 (Codex baseline lane occupies all 4 active slots).",
            "duplicate_submissions": 0,
            "retries": 0,
            "rollback_cycles": 1,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "prior_review_reconciled": "HND-C22R-ADAPTINC-C4C01-20261218-026 (APPROVE / CONTINUE)",
            "protocol_active": "ROLLBACK-ON-GATE-BREACH (owner-approved 2026-12-17 21:57 CET)",
            "session_released": False,
        },
        "image_manifest": [
            {
                "case_id": "Case 4 C02-C05 (terminal damage contours & 7 holes)",
                "path": rels["fig_c4_crack_meshes"],
                "url": url(rels["fig_c4_crack_meshes"]),
                "commit": COMMIT,
                "sha256": sha256_of(rels["fig_c4_crack_meshes"]),
            },
            {
                "case_id": "Case 4 (V7C->C05 sequence metrics & hold gate)",
                "path": rels["fig_c4_sequence"],
                "url": url(rels["fig_c4_sequence"]),
                "commit": COMMIT,
                "sha256": sha256_of(rels["fig_c4_sequence"]),
            },
            {
                "case_id": "Case 4 C01 (donor vs conforming receiver)",
                "path": rels["fig_c4_donor_vs_receiver"],
                "url": url(rels["fig_c4_donor_vs_receiver"]),
                "commit": COMMIT,
                "sha256": sha256_of(rels["fig_c4_donor_vs_receiver"]),
            },
        ],
        "evidence_urls": {k: url(v) for k, v in rels.items()},
        "priority2_case4_summary": {
            "C01_1430001": "3686 el (0 ties, 7/7 holes OK), u2 0.00565->0.00605, Exit 0 (02:55), hold -2.7094%, heal 0, RF2_end 0.763440 kN (peak), gate PASS.",
            "C02_1430003": "5622 el (0 ties, 7/7 holes OK), u2 0.00585->0.00620, Exit 0 (06:19), hold -1.3894%, heal 0, bridged Hole 4-6-7, RF2_end 0.512933 kN, gate PASS.",
            "C03_1430008": "6623 el (0 ties, 7/7 holes OK), u2 0.00610->0.00710, Exit 0 (14:42), hold -1.5295%, heal 0, right edge x=1.0 severed & Hole 4->2 & x=0..0.05 broken, RF2_end 0.256905 kN, gate PASS.",
            "C04_1430016_REJECTED": "7510 el from C03 Inc-160 (u2=0.006900): Exit 1 (02:47) Step-1 Hold active-set snap divergence (210 iters, 10 cutbacks, coupled_80 -48.77%). Preserved per protocol.",
            "C04B_1430152": "7526 el from C03 Inc-140 rollback (u2=0.006800->0.007900, coupled_80 -2.17%), Exit 0 (11:04), hold -0.8510%, heal 0, left outer ligament x=0..0.05 severed, RF2_end 0.154768 kN, gate PASS.",
            "C05_1430158": "8201 el from C04B Inc-180 (u2=0.007700->0.009200, coupled_80 -0.34%), Exit 0 (21:01), hold -0.3209%, heal 0, Hole 2->Hole 1 neck (~0.03 mm left), RF2_end 0.075423 kN (9.88% peak, -90.12% drop), gate PASS.",
            "C06_QUEUED_READY": "Same-mesh 8201-el continuation u2=0.0092->0.0125 (330 incs; SP -0.069%, 10-stag -0.201%, 80-stag -0.207%; further RG 8595 el rejected -8.53% / -16.70%) built & staged on cluster, blocked by 4-job user limit.",
        },
        "requested_review": {
            "decision_type_A_permission": "Confirm Case 4 C06 (same-mesh 8201-el continuation u2=0.0092->0.0125) queued-when-slot-opens execution; keep master goal OPEN.",
            "decision_type_B_scientific_acceptance": "Review Case 4 C01-C05 conforming cycles, preserved 1430016 rollback proof & C04B recovery, C05 9.88% peak state, figures, and Case 1 C01-C08 + Case 4 C01-C05 combined achievement.",
            "decision_type_C_overall_goal": "Master goal OPEN (C06 <5% severance pending 1 cluster slot + parallel Codex normal baselines in flight).",
            "question": "Priority 1 (Case 1 C08 1.16% peak severance) COMPLETE; Priority 2 Case 4 achieved C01-C05 all Exit 0 / gate PASS (hold -2.71% -> -0.32%, heal 0, 7/7 holes untouched, 1430016 rollback verified via C04B 1430152, RF2_end=0.0754 kN = 9.88% peak). Same-mesh C06 (<5% final ~0.03 mm neck severance) is built & staged, blocked strictly by the external 4-job user limit (4 Codex PK_NORM_R* jobs running). Please review Case 4 evidence/figures; master OPEN.",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
