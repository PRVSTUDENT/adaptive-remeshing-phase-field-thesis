#!/usr/bin/env python3
"""Build HND-C22R-ADAPTINC-SEQ3-20261217-023 INDEPENDENT_STRUCTURED_REVIEW_V1 request (final handoff)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
OUT = ROOT / "project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-SEQ3-20261217-023.request-draft.txt"
HID = "HND-C22R-ADAPTINC-SEQ3-20261217-023"
COMMIT = "51aa6460c399127c380b9dfa4ae1ccb5bfdfc8a4"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def main() -> int:
    rels = {
        "protocol_rollback_on_gate_breach": "project_coordination/PROTOCOL_ROLLBACK_ON_GATE_BREACH_20261217.md",
        "continuation_report": "results/validation/adaptive_increment_controller_v1/C2_R125_NOLS_AND_C4V6_CONTINUATION_REPORT_20261217.md",
        "c2_metrics_c01_c08": "results/validation/adaptive_increment_controller_v1/C2_R125_NOLS_CYCLE_METRICS.json",
        "c1_c01_metrics": "results/validation/adaptive_increment_controller_v1/C1_C01_CYCLE_METRICS.json",
        "c1_c02_metrics": "results/validation/adaptive_increment_controller_v1/C1_C02_CYCLE_METRICS.json",
        "c1_c03_metrics": "results/validation/adaptive_increment_controller_v1/C1_C03_CYCLE_METRICS.json",
        "v7c_audit": "results/validation/adaptive_increment_controller_v1/G_CKPT_AUDIT_1429962_C4_V7C_COSINE_HOLD.json",
        "overnight_jobs": "project_coordination/OVERNIGHT_JOBS_20261217.md",
        "c08_dc_receipt": "project_coordination/p1_c2_c08_r125_nols_stage1_terminal_receipt.json",
        "v7c_dc_receipt": "project_coordination/p2_c4_v7c_cosine_stage1_terminal_receipt.json",
        "c1_c01_dc_receipt": "project_coordination/p0_c1_c01_r125_nols_stage1_terminal_receipt.json",
        "c1_c02_dc_receipt": "project_coordination/p0_c1_c02_r125_nols_stage1_terminal_receipt.json",
        "c1_c03_dc_receipt": "project_coordination/p0_c1_c03_r125_nols_stage1_terminal_receipt.json",
    }
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": "METHOD_C_CASE2_SEVERANCE_C1_LOOP_20261217",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "commit_sha": COMMIT,
        "model_used": "deepseek/deepseek-v4.1-flash (command-code coordinator, sole writer)",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": "Case 2 far-side re-nucleation/severance and Case 1 C01-C03 are single-path observations under the new ROLLBACK-ON-GATE-BREACH protocol; C06 historical -12.14% hold exceedance preserved; V7C G2/G6 ramp still fail.",
            "expected_numerical_result": "Review of HND-022 execution under ROLLBACK-ON-GATE-BREACH: Case 2 C08 severance (RF2 -95.3%), Case 4 V7C G5 PASS, flank-aware fix, Case 1 C01-C03 gate PASS; master goal OPEN.",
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
            "prior_review_reconciled": "HND-C22R-ADAPTINC-SEQ2-20261217-022 (APPROVE / CONTINUE, branch head feb4ce74 verified)",
            "protocol_active": "ROLLBACK-ON-GATE-BREACH (owner-approved 2026-12-17 21:57 CET; motivating event Case 2 C06 1429954 hold RF2 -12.14% > +/-5% gate; noted in continuation report section 7)",
            "session_released": True,
        },
        "evidence_urls": {k: url(v) for k, v in rels.items()},
        "protocol_rollback_on_gate_breach": {
            "reference": "project_coordination/PROTOCOL_ROLLBACK_ON_GATE_BREACH_20261217.md",
            "motivating_event": "Case 2 C06 1429954 Exit 0 but Step-1 Hold RF2 -12.14% vs donor (gate +/-5%); no Abaqus cutback; framework accepted and continued to C07.",
            "rule": "after every re-equilibration hold check RF2 continuity vs donor; |jump|>5% -> REJECT, roll back to previous accepted cycle state, retry with half load advance and remesh at earlier state (max 3 halvings), then preserve all attempts and request review; healing>0 or non-convergence follow same path; record rejected attempts as REJECTED_GATE_BREACH; never delete rejected evidence.",
            "applied": "Case 1 C01/C02/C03 hold RF2 -0.232/-0.206/-0.050 % all PASS; C07 -0.10 % PASS; C08 -0.03 % PASS.",
        },
        "case2_c08_posthole": {
            "pbs_dc": "1429958.mmaster02 Exit 0 (25 s)", "pbs_solve": "1429959.mmaster02 Exit 0 (00:26:36, cput 00:24:51)",
            "u2": "0.0073 -> 0.0120 mm (1000 increments, dt=0.001; NOLS-hold)", "elems": 3310,
            "hold_gate": "Step-1 Hold 10 increments, RF2 0.489487 vs donor 0.489660 (-0.03 %) PASS; max_d 1.0; healing 0",
            "step2": "RF2 peaks 0.540563 at inc 271 then collapses to 0.023199 kN (-95.3 % vs donor)",
            "damage": "d>=0.5 nodes: 89 in 2 disconnected components: 53 nodes (x 0.500-0.606, original crack to hole rim) and 36 nodes (x 0.748-1.000, y 0.614-0.665, from far hole rim (0.75,0.65) to right edge x=1.0, max d 1.0) -> far-side re-nucleation and ligament severance; healing 0",
        },
        "case4_v7c": {
            "pbs_dc": "1429961.mmaster02 Exit 0 (26 s)", "pbs_solve": "1429962.mmaster02 Exit 0 (00:29:05, cput 00:26:16)",
            "deck_change": "V6 C2 cosine amplitude shape unchanged; *BOUNDARY magnitude 0.006350 -> 0.006500 mm; *STATIC dt 0.001 -> 0.0005 (2000 inc, INC=6000); frozen UEL/gates",
            "audit": "overall FAIL: G1 PASS (max free 4.18e-8); G2 FAIL (max_phase_kkt 5.958e-6 > 1e-6); G3 PASS; G4 PASS; G5 PASS (max_dn_c 1.0 >= 0.50; x_tip 0.774); G6 FAIL overall (ramp inc 3.784e-5 / cum -2.516e-4; hold inc 2.90e-10 / cum 1.84e-9 PASS)",
            "preserved_failure": "V7 1429960 DC Exit 1 (27 s): UEL abort 'A6-MODE: attempt authorisation digest mismatch' from cloned stale auth_sha256 in cb_exec_mode_v3.txt; fixed in V7C (auth_sha256 recomputed and verified). V7B never submitted (allowlist path mismatch).",
        },
        "case1_loop": {
            "flank_fix": "pilot._interpolate_nodal_state_nonmatching derives on-slit flank ownership from incident element centroids; cand._locate_host_donor_element gained keyword-only side_override ('U'|'L'); regression: Case 1 Inc288 POS_M max 31.76 -> 0.152, consistent-H sum 2010.5 -> 38.28, SP max_d 0.397 no snap; Case 2 C03->C04 transfer sums bit-identical (33.6129/33.4848/33.5914); adaptive_increment_controller_v1 suite 69 passed, 18 deselected.",
            "donor": "1429623.mmaster02 Step-1 Inc 288 causal early-trigger cutoff (u2=0.006934, nodal max_d 0.37481 in 0.30-0.40)",
            "c01": "1429966 DC Ex0 -> 1429967 SOLVE Ex0 (3:33); 2953 el (2797 Q4 + 156 T3), 0 ties; u2 0.006934->0.007234; max_d 0.3748->0.4107->0.4423; hold RF2 -0.232 %, E_el -0.223 %, E_fr +5.753 %; heal 0; RF2_end 0.9250 kN; gate PASS",
            "c02": "1429972 DC Ex0 -> 1429973 SOLVE Ex0 (3:00); 3085 el, 0 ties; u2 0.007234->0.007534; max_d ->0.4548->0.4921; hold RF2 -0.206 %, E_el -0.204 %, E_fr +3.394 %; heal 0; RF2_end 0.9548 kN; gate PASS",
            "c03": "1429974 DC Ex0 -> 1429975 SOLVE Ex0 (2:00); 3431 el (box 0.51-0.57/0.46-0.54), 0 ties; u2 0.007534->0.007834; max_d ->0.4952->0.5479; hold RF2 -0.050 %, E_el -0.047 %, E_fr +0.836 %; heal 0; RF2_end 0.9845 kN; first d>=0.5 node at (0.5,0.5); gate PASS",
        },
        "requested_review": {
            "decision_type_A_permission": "No new permissions requested; no new PBS queued.",
            "decision_type_B_scientific_acceptance": "Review the third-block evidence under ROLLBACK-ON-GATE-BREACH (C08 severance, V7C G5 PASS, flank fix regression, Case 1 C01-C03 gate PASS).",
            "decision_type_C_overall_goal": "Master goal OPEN; no GOAL_COMPLETE.",
            "question": "HND-022 executed under the new owner ROLLBACK-ON-GATE-BREACH protocol: Case 2 C08 (1429959 Exit 0) shows far-side hole re-nucleation (36 nodes x 0.748-1.0) and RF2 collapse 0.4895->0.0232 kN (-95.3%); Case 4 V7C (1429962 Exit 0) G5 PASS max_d 1.0 (G2 5.958e-6, G6 ramp fail); flank-aware interpolation fix verified (POS_M 31.76->0.152, Case 2 identical, 69 tests pass); Case 1 C01-C03 (1429967/1429973/1429975 Exit 0) hold RF2 -0.232/-0.206/-0.050 % all gate PASS, max_d 0.375->0.548. Please review and advise next bounded operation; master OPEN.",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
