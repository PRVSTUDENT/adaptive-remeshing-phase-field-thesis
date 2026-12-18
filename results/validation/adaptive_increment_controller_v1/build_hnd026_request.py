#!/usr/bin/env python3
"""Build HND-C22R-ADAPTINC-C4C01-20261218-026 Priority-2 Case 4 C01 INDEPENDENT_STRUCTURED_REVIEW_V1 request."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
OUT = ROOT / "project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-C4C01-20261218-026.request-draft.txt"
HID = "HND-C22R-ADAPTINC-C4C01-20261218-026"
COMMIT = "af52ddbbde0b0fdfc3153b3ebfa9400240ba4b7f"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def main() -> int:
    rels = {
        "c4_c01_sp_report": "results/validation/adaptive_increment_controller_v1/C4_C01_RECEIVER_TRANSFER_SP_REPORT_20261218.json",
        "c4_c01_metrics": "results/validation/adaptive_increment_controller_v1/C4_C01_CYCLE_METRICS.json",
        "c4_v7c_audit": "results/validation/adaptive_increment_controller_v1/G_CKPT_AUDIT_1429962_C4_V7C_COSINE_HOLD.json",
        "c4_prep_assessment": "results/validation/adaptive_increment_controller_v1/C4_FIRST_REMESH_PREPARATION_V7C_DONOR_20261217.md",
        "fig_c4_donor_vs_receiver": "results/validation/adaptive_increment_controller_v1/figures/fig_c4_c01_donor_vs_receiver_mesh.png",
        "fig_c4_sequence": "results/validation/adaptive_increment_controller_v1/figures/fig_c4_r125_nols_sequence.png",
        "fig_c4_crack_meshes": "results/validation/adaptive_increment_controller_v1/figures/fig_c4_r125_nols_crack_meshes.png",
        "overnight_jobs": "project_coordination/OVERNIGHT_JOBS_20261217.md",
    }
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
            "numerical_uncertainty": "Case 4 C01 executed from causal V7C inc 733 (max_d=0.3001 < 0.50); V7C terminal G2/G6 caveats documented as non-blocking; Case 4 propagation past C01 (u2 > 0.006050) pending C02+ cycles.",
            "expected_numerical_result": "Priority 2 Case 4 C01 review: conforming 0-tie receiver (3686 el, 7/7 holes untouched, l0=0.0080 mm), flank-aware transfer (slit_y=-1, SP -1.83%, 10-stag -2.76%, coupled 13-iter -2.76%), 1430000 DC Ex0 -> 1430001 SOLVE Ex0 (2:55, hold RF2 -2.7094%, heal 0, max_d 0.3001->0.4880, RF2_end 0.7634 kN, gate PASS); proceed to Case 4 C02+ toward severance; master goal OPEN.",
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "VERIFIED",
            "causal_evidence": {
                "donor_sha256": "DDB2924B814341A17163B67D6B74036E778ABEDF4DB789781CB9E20B6C841224",
                "donor_step": "Step-1 inc 733 (u2=0.005650 mm, 1429962.mmaster02)",
                "indicator_frame_range": "Step-1 inc 1..733 (t=0.0005..0.3665)",
                "held_out_later_solution": "C01 Step-1 Hold + Step-2 Advance (1430001.mmaster02, u2=0.005650->0.006050 mm); V7C inc 734..2010",
                "uses_future_frames": False,
                "remesh_time": 0.3665,
                "maximum_indicator_time": 0.3665,
            },
        },
        "governance_status": {
            "active_cluster_jobs": 0,
            "duplicate_submissions": 0,
            "retries": 0,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "prior_review_reconciled": "HND-C22R-ADAPTINC-C1SEV-20261218-025 (APPROVE / CONTINUE)",
            "protocol_active": "ROLLBACK-ON-GATE-BREACH (owner-approved 2026-12-17 21:57 CET)",
            "session_released": False,
        },
        "image_manifest": [
            {
                "case_id": "Case 4 C01 (donor vs conforming receiver)",
                "path": "results/validation/adaptive_increment_controller_v1/figures/fig_c4_c01_donor_vs_receiver_mesh.png",
                "url": url("results/validation/adaptive_increment_controller_v1/figures/fig_c4_c01_donor_vs_receiver_mesh.png"),
                "commit": COMMIT,
                "sha256": "B8DA674AB9DD400D3A8328DBBE80F4B1F45C719E4276C8BEFDD6DF943A5594DE",
            },
            {
                "case_id": "Case 4 (C01 sequence metrics)",
                "path": "results/validation/adaptive_increment_controller_v1/figures/fig_c4_r125_nols_sequence.png",
                "url": url("results/validation/adaptive_increment_controller_v1/figures/fig_c4_r125_nols_sequence.png"),
                "commit": COMMIT,
                "sha256": "62741B381D57160B83EB0C00565373041389A885CE1596AD7EDF9CF8B53469F1",
            },
            {
                "case_id": "Case 4 C01 (terminal damage & 7 holes)",
                "path": "results/validation/adaptive_increment_controller_v1/figures/fig_c4_r125_nols_crack_meshes.png",
                "url": url("results/validation/adaptive_increment_controller_v1/figures/fig_c4_r125_nols_crack_meshes.png"),
                "commit": COMMIT,
                "sha256": "9CEB0F5723AFCFEC73840F71585DDBE64186BD7555E997BB631AD7BFD7199DDC",
            },
        ],
        "evidence_urls": {k: url(v) for k, v in rels.items()},
        "priority2_case4_c01_results": {
            "donor_caveats": "V7C terminal (inc 2010, u2=0.006500, max_d=1.0) had G2 FAIL (5.958e-6) and G6 ramp FAIL (3.784e-5 / -2.516e-4) post-snap, documented as non-blocking quality caveats; selected causal pre-peak cutoff inc 733 (u2=0.005650, max_d=0.3001 at Hole-6 rim (0.65,0.60)).",
            "receiver_and_sp": "3686 el (3208 Q4 + 478 T3, 0 ties, 7/7 holes untouched, l0=0.0080 mm); flank-aware transfer (slit_y=-1, slit_a0=-1); SP RF2 -1.8325%, 10-stag -2.7593%, coupled 13-iter -2.7613% (heal 0).",
            "c01_abaqus": "1430000 DC Ex0 (17s) -> 1430001 SOLVE Ex0 (2:55, 0 cutbacks); hold RF2 -2.7094%, E_el -2.7067%, heal 0, 7/7 holes untouched; max_d 0.3001 -> 0.4880 at Hole-6 right rim (0.7462, 0.5809); RF2_end 0.763440 kN; gate PASS.",
        },
        "requested_review": {
            "decision_type_A_permission": "Continue Case 4 cycles C02+ toward severance under ROLLBACK-ON-GATE-BREACH.",
            "decision_type_B_scientific_acceptance": "Review Priority 2 Case 4 C01 receiver, SP/coupled continuity, 1430001 SOLVE Exit 0 gate PASS, and figures.",
            "decision_type_C_overall_goal": "Master goal OPEN; no GOAL_COMPLETE.",
            "question": "Priority 2 Case 4 C01 COMPLETE: 3686-el 0-tie conforming receiver (7/7 holes untouched, l0=0.0080 mm), SP -1.83%, 1430001 SOLVE Ex0 (hold RF2 -2.7094%, heal 0, max_d 0.4880, RF2_end 0.7634 kN, gate PASS). Proceeding to Case 4 C02+ toward severance under ROLLBACK-ON-GATE-BREACH. Please review Case 4 C01 evidence and figures; master OPEN.",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
