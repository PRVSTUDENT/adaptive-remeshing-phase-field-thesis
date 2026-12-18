#!/usr/bin/env python3
"""Build HND-C22R-ADAPTINC-C1SEV-20261218-025 Priority-1 Case 1 severance INDEPENDENT_STRUCTURED_REVIEW_V1 request."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
OUT = ROOT / "project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-C1SEV-20261218-025.request-draft.txt"
HID = "HND-C22R-ADAPTINC-C1SEV-20261218-025"
COMMIT = "be991e283746f624ef7046c797bbbc25c4c63d75"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def main() -> int:
    rels = {
        "c1_severance_report": "results/validation/adaptive_increment_controller_v1/C1_R125_NOLS_SEVERANCE_REPORT_20261218.md",
        "c1_aggregate_metrics": "results/validation/adaptive_increment_controller_v1/C1_R125_NOLS_CYCLE_METRICS.json",
        "c1_c06_metrics": "results/validation/adaptive_increment_controller_v1/C1_C06_CYCLE_METRICS.json",
        "c1_c07_metrics": "results/validation/adaptive_increment_controller_v1/C1_C07_CYCLE_METRICS.json",
        "c1_c08_metrics": "results/validation/adaptive_increment_controller_v1/C1_C08_CYCLE_METRICS.json",
        "fig_c1_sequence": "results/validation/adaptive_increment_controller_v1/figures/fig_c1_r125_nols_sequence.png",
        "fig_c1_crack_meshes": "results/validation/adaptive_increment_controller_v1/figures/fig_c1_r125_nols_crack_meshes.png",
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
            "numerical_uncertainty": "Case 1 C01-C08 single-path observations under ROLLBACK-ON-GATE-BREACH; Case 4 first cycles pending Priority 2 execution.",
            "expected_numerical_result": "Priority 1 Case 1 severance review: C06 (1429995), C07 (1429997), and C08 (1429999) Exit 0 gate PASS reaching RF2=0.012030 kN (1.16% of C05 peak, tip x=1.0000 mm); proceed to Priority 2 Case 4 first cycles; master goal OPEN.",
            "indicator_type": "DAMAGE_ENVELOPE",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "VERIFIED",
            "causal_evidence": {
                "donor_sha256": "B34BC53A297541246C57F1D33EC9A2C413A669922D5606AB8A19E24EE0335C82",
                "donor_step": "Step-2 inc 80 (u2=0.009134 mm, 1429997.mmaster02)",
                "indicator_frame_range": "Step-2 inc 1..80 (t=0.0125..1.0000)",
                "held_out_later_solution": "C08 Step-1 Hold + Step-2 Advance (1429999.mmaster02, u2=0.009134->0.009734 mm)",
                "uses_future_frames": False,
                "remesh_time": 1.0,
                "maximum_indicator_time": 1.0,
            },
        },
        "governance_status": {
            "active_cluster_jobs": 0,
            "duplicate_submissions": 0,
            "retries": 0,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "prior_review_reconciled": "HND-C22R-ADAPTINC-SEQ4-20261217-024 (APPROVE / CONTINUE)",
            "protocol_active": "ROLLBACK-ON-GATE-BREACH (owner-approved 2026-12-17 21:57 CET)",
            "session_released": False,
        },
        "image_manifest": [
            {
                "case_id": "Case 1 (C00-C08 sequence)",
                "path": "results/validation/adaptive_increment_controller_v1/figures/fig_c1_r125_nols_sequence.png",
                "url": url("results/validation/adaptive_increment_controller_v1/figures/fig_c1_r125_nols_sequence.png"),
                "commit": COMMIT,
                "sha256": "9622813764F32FFA2FA550644B15B4368BBBB60ED24E81F938EE4E55DB328B76",
            },
            {
                "case_id": "Case 1 (C01/C03/C06/C08 mesh & damage)",
                "path": "results/validation/adaptive_increment_controller_v1/figures/fig_c1_r125_nols_crack_meshes.png",
                "url": url("results/validation/adaptive_increment_controller_v1/figures/fig_c1_r125_nols_crack_meshes.png"),
                "commit": COMMIT,
                "sha256": "82040B2D60A4E072B10F5B185C9E17806592D0D37D398213F1109C7B23DBEE3C",
            },
        ],
        "evidence_urls": {k: url(v) for k, v in rels.items()},
        "priority1_case1_severance_results": {
            "c06": "1429994 DC Ex0 -> 1429995 SOLVE Ex0 5:55; 6735 el (box 0.535-0.555/0.485-0.515, 0 ties); u2 0.008434->0.008734; hold RF2 -0.4562%, heal 0, RF2_end 0.8710 kN, tip (0.6086,0.5019), gate PASS",
            "c07": "1429996 DC Ex0 -> 1429997 SOLVE Ex0 7:46; 6780 el (box 0.62-0.70/0.46-0.54, 0 ties); u2 0.008734->0.009134; hold RF2 -1.3927%, heal 0, RF2_end 0.6553 kN, tip (0.7340,0.4989), gate PASS",
            "c08": "1429998 DC Ex0 -> 1429999 SOLVE Ex0 9:28; 6897 el (box 0.76-0.94/0.46-0.54, 0 ties); u2 0.009134->0.009734; hold RF2 -4.0777%, heal 0, RF2_end 0.012030 kN (1.16% of C05 peak 1.0330 kN), tip (1.0000,0.5000) full severance, gate PASS",
            "all_cycles_c01_c08": "8/8 Exit 0, 0 ties, 0 healing, hold RF2 -0.232/-0.206/-0.050/-0.041/-0.062/-0.456/-1.393/-4.078 % (all within +-5%)",
            "case4_offline_prep": "Offline V7C receiver + transfer checks with slit_y=-1.0, slit_a0=-1.0, l0=0.0080 mm: conf=True, 7/7 holes untouched; early-trigger inc=733 (max_d=0.3001) SP_rf2=-1.83%, 10stag_rf2=-2.76%, heal=0; terminal inc=2010 (max_d=1.0) SP_rf2=-2.74%, 10stag_rf2=-22.25%",
        },
        "requested_review": {
            "decision_type_A_permission": "Proceed to Priority 2 (Case 4 first cycles from V7C donor under ROLLBACK-ON-GATE-BREACH).",
            "decision_type_B_scientific_acceptance": "Review Priority 1 Case 1 C06-C08 severance evidence, metrics, and figures.",
            "decision_type_C_overall_goal": "Master goal OPEN; no GOAL_COMPLETE.",
            "question": "Priority 1 COMPLETE: Case 1 C01-C08 all Exit 0 gate PASS under ROLLBACK-ON-GATE-BREACH, reaching full severance at C08 (1429999, RF2=0.012030 kN = 1.16% of C05 peak, tip x=1.0000 mm, 0 healing). Proceeding to Priority 2 (Case 4 receiver + first cycles from V7C donor). Please review Priority 1 evidence and figures; master OPEN.",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
