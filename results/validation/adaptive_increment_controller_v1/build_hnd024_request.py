#!/usr/bin/env python3
"""Build HND-C22R-ADAPTINC-SEQ4-20261217-024 final compact INDEPENDENT_STRUCTURED_REVIEW_V1 request."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
OUT = ROOT / "project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-SEQ4-20261217-024.request-draft.txt"
HID = "HND-C22R-ADAPTINC-SEQ4-20261217-024"
COMMIT = "2ebaffc35fd4bf6447337c9e1a5e25eaf625ef47"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def main() -> int:
    rels = {
        "final_thesis_table_csv": "results/validation/adaptive_increment_controller_v1/THESIS_COMPARISON_TABLE_20261217_FINAL.csv",
        "final_thesis_table_md": "results/validation/adaptive_increment_controller_v1/THESIS_COMPARISON_TABLE_20261217_FINAL.md",
        "c1_c04_metrics": "results/validation/adaptive_increment_controller_v1/C1_C04_CYCLE_METRICS.json",
        "c1_c05_metrics": "results/validation/adaptive_increment_controller_v1/C1_C05_CYCLE_METRICS.json",
        "c2_metrics_c01_c08": "results/validation/adaptive_increment_controller_v1/C2_R125_NOLS_CYCLE_METRICS.json",
        "protocol_rollback_on_gate_breach": "project_coordination/PROTOCOL_ROLLBACK_ON_GATE_BREACH_20261217.md",
        "case4_prep_assessment": "results/validation/adaptive_increment_controller_v1/C4_FIRST_REMESH_PREPARATION_V7C_DONOR_20261217.md",
        "continuation_report": "results/validation/adaptive_increment_controller_v1/C2_R125_NOLS_AND_C4V6_CONTINUATION_REPORT_20261217.md",
        "overnight_jobs": "project_coordination/OVERNIGHT_JOBS_20261217.md",
        "v7c_audit": "results/validation/adaptive_increment_controller_v1/G_CKPT_AUDIT_1429962_C4_V7C_COSINE_HOLD.json",
    }
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": "METHOD_C_CASE1_C04_C05_FINAL_PUSH_20261217",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "commit_sha": COMMIT,
        "model_used": "deepseek/deepseek-v4.1-flash (command-code coordinator, sole writer)",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": "Case 1 C04-C05 single-path observations under ROLLBACK-ON-GATE-BREACH; Case 1 severance not reached; Case 4 remesh receiver not built.",
            "expected_numerical_result": "Final-shift close review: Case 1 C04 (1429987) and C05 (1429989) Exit 0 gate PASS, Case 1 C01-C05 metrics, final 14-row thesis table, Case 4 remesh preparation assessment; master goal OPEN.",
            "indicator_type": "DAMAGE_ENVELOPE",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "PLANNED",
        },
        "governance_status": {
            "active_cluster_jobs": 0,
            "duplicate_submissions": 0,
            "retries": 0,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "prior_review_reconciled": "HND-C22R-ADAPTINC-SEQ3-20261217-023 (APPROVE / CONTINUE; branch head bbe7de1e verified)",
            "protocol_active": "ROLLBACK-ON-GATE-BREACH (owner-approved 2026-12-17 21:57 CET)",
            "session_released": True,
        },
        "evidence_urls": {k: url(v) for k, v in rels.items()},
        "post_hnd023_results": {
            "case1_c04": "1429986 DC Ex0 -> 1429987 SOLVE Ex0 3:18; 4121 el (box 0.52-0.56/0.47-0.53, 0 ties); u2 0.007834->0.008134; max_d 0.5479->0.5524->0.6253; hold RF2 -0.041%, E_el -0.037%, E_fr +0.676%; heal 0; RF2_end 1.0121 kN; gate PASS",
            "case1_c05": "1429988 DC Ex0 -> 1429989 SOLVE Ex0 5:50; 4929 el (box 0.53-0.55/0.48-0.52, 0 ties); u2 0.008134->0.008434; max_d 0.6253->0.6336->0.7815; hold RF2 -0.062%, E_el -0.057%, E_fr +0.933%; heal 0; RF2_end 1.0330 kN; tip (0.520,0.498), 10 nodes d>=0.5; gate PASS",
            "case1_loop_total": "C01-C05 all Exit 0 gate PASS (hold RF2 -0.232/-0.206/-0.050/-0.041/-0.062 %); max_d 0.3748->0.7815; RF2_end 0.925->1.033 kN; severance not reached",
            "final_thesis_table": "THESIS_COMPARISON_TABLE_20261217_FINAL.{csv,md} 14 rows = base HND-020 rows + Case 2 R125 NOLS C01-C08 (C06 breach, C08 severance) + Case 1 R125 NOLS C01-C05 + Case 4 V7C (G5 PASS)",
            "case4_prep": "C4_FIRST_REMESH_PREPARATION_V7C_DONOR_20261217.md: V7C donor G1/G3/G4/G5 pass; G2 5.958e-6 and G6 ramp 3.784e-5/-2.516e-4 fail are non-blocking caveats; receiver mesh/transfer not built (honest gap)",
        },
        "requested_review": {
            "decision_type_A_permission": "No new permissions requested; no PBS queued.",
            "decision_type_B_scientific_acceptance": "Review Case 1 C04-C05 (gate PASS) and the final 14-row thesis table; confirm C08 severance and Case 4 V7C framing.",
            "decision_type_C_overall_goal": "Master goal OPEN; no GOAL_COMPLETE.",
            "question": "Final shift close: Case 1 C04 (1429987) and C05 (1429989) Exit 0 with hold RF2 -0.041% and -0.062% (gate PASS), max_d 0.7815, tip (0.520,0.498); Case 1 C01-C05 all gate PASS; final thesis table (14 rows) committed at 2ebaffc35; Case 4 remesh preparation assessment written. Please review and state next operation; master OPEN.",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
