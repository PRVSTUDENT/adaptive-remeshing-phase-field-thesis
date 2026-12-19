#!/usr/bin/env python3
"""Build HND-C22R-ADAPTINC-C3SEV-20261219-030 Case 3 C07D full-severance INDEPENDENT_STRUCTURED_REVIEW_V1 request."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
HID = "HND-C22R-ADAPTINC-C3SEV-20261219-030"
OUT = ROOT / f"project_coordination/bridge_thesis_review/{HID}.request-draft.txt"
COMMIT = "0452bacab08aa3244398b2172f435357427026cb"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def sha256_of(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().upper()


def main() -> int:
    rels = {
        "c3_summary_metrics": "results/validation/adaptive_increment_controller_v1/C3_R125_NOLS_CYCLE_METRICS.json",
        "c3_report": "results/validation/adaptive_increment_controller_v1/C3_R125_NOLS_SEVERANCE_REPORT_20261219.md",
        "c3_c07d_metrics": "results/validation/adaptive_increment_controller_v1/C3_C07D_CYCLE_METRICS.json",
        "c3_c07d_harvest": "results/validation/adaptive_increment_controller_v1/C3_C07D_HARVEST_SUMMARY.json",
        "c3_c07_rejected": "results/validation/adaptive_increment_controller_v1/C3_C07_ATTEMPT1_1430262_REJECTED.json",
        "c3_c07c_tech_fail": "results/validation/adaptive_increment_controller_v1/C3_C07C_1430275_TECH_FAIL_AUTH64.json",
        "c3_c06l_metrics": "results/validation/adaptive_increment_controller_v1/C3_C06L_CYCLE_METRICS.json",
        "c3_full_history": "results/validation/adaptive_increment_controller_v1/C3_R125_NOLS_FULL_HISTORY.csv",
        "c3_cost_accounting": "results/validation/adaptive_increment_controller_v1/C3_R125_NOLS_COST_ACCOUNTING.json",
        "c3_c07d_pkg_summary": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_c07d_exp5_r2_u0450_entryq/PACKAGE_BUILD_SUMMARY.json",
        "c3_c07d_dc_receipt": "project_coordination/p3_c3_c07d_u0450_stage1_terminal_receipt.json",
        "fig_c3_load_disp": "results/validation/adaptive_increment_controller_v1/figures/fig_c3_r125_nols_load_disp.png",
        "fig_c3_sequence": "results/validation/adaptive_increment_controller_v1/figures/fig_c3_r125_nols_sequence.png",
        "fig_c3_crack_meshes": "results/validation/adaptive_increment_controller_v1/figures/fig_c3_r125_nols_crack_meshes.png",
        "session_report": "project_coordination/sessions/2026-12-19_0556_gemini-antigravity_case3_step_by_step_v2.md",
    }
    donor_rel = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_c06l_exp5_r2_long_u300000_entryq/solve/PK_C3_C06L_EXP5R2_LONG_U300000.inp"
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": "CASE3_STEP_BY_STEP_CONTINUATION_V2",
        "title": "Case 3 C07D full severance (RF2 0.1386 kN = 3.28% peak, gate PASS); all 4 cases severed",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "commit_sha": COMMIT,
        "model_used": "Gemini Helium (High)",
        "models_used_summary": {
            "donor_c01_to_c06l_c07a1": "DeepSeek V4.1 Flash (latest)",
            "c07a1_diagnosis_c07c_c07d_severance_closeout": "AGY / Gemini Helium (High)",
        },
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": (
                "Case 3 C07D transfers from C06L terminal Step-2 Inc-300 (1430240.mmaster02, u2=0.300 mm, "
                "RF2=0.871142 kN, max_d=1.0, main crack already breached central hole rim at S2 Inc 160, "
                "right hole rim (46.50,50.69) rising to d=0.3501) onto a 20,833-element conforming Q4+T3 "
                "receiver (0 hanging ties, 3/3 holes untouched, 576 marked elems via causal ZZ top 5% "
                "d_elem<0.45 with coordinate-free 10-ring Dirichlet-BC collar guard; 491 on central-hole right rim). "
                "Note: C06L peak force reached 5.363 kN at u2=0.0853 mm vs reference benchmark peak 4.231911 kN; "
                "both ratios are reported. Residual 4.98 mm far-right bending-hinge tail remains at u2=0.450 mm "
                "(tip x=60.02 mm of 65.0 mm width). Physical uncertainty is bounded by the 20,833-element "
                "discretization and l0=0.285 mm length scale; all metrics measured directly from Abaqus ODB/DAT."
            ),
            "expected_numerical_result": (
                "Case 3 C07D full severance: DC 1430276 Exit 0 (21s), SOLVE 1430277 Exit 0 (00:38:10, 0 cutbacks, "
                "160/160 incs, Inc-1 cleared Attempt 1 in 27 iters after raising Step-1 TIME INCREMENTATION I_0=60/I_R=60), "
                "hold RF2 jump -1.4485% (Inc 1 -0.5283%, E_el -1.3095%, E_fr +0.2245%), 0/0 healing, 3/3 holes untouched, "
                "secondary crack re-nucleated on central-hole right rim at u2=0.330 mm (RF2=0.8911 kN), crossed 5% "
                "benchmark peak threshold (0.2116 kN) at u2=0.410 mm (RF2=0.2070 kN = 4.89%), ended at u2=0.450 mm "
                "with RF2=0.138635 kN = 3.276% benchmark peak (-96.72%) / 2.585% observed C06L peak (-97.42%)."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "VERIFIED",
            "causal_evidence": {
                "donor_sha256": sha256_of(donor_rel),
                "donor_step": "C06L terminal Step-2 Inc-300 (u2=0.300000 mm, 1430240.mmaster02) -> C07D conforming receiver (1430277.mmaster02)",
                "indicator_frame_range": "C00 Inc 589 -> C01..C04 -> C06L Inc 300 (u2=0.300 mm); ZZ error computed strictly from C06L Inc 300 state",
                "held_out_later_solution": "C07D Step-2 Inc 1..150 (u2 0.300->0.450 mm, 1430277.mmaster02) evaluated only after C07D mesh/transfer was fixed; no future frames used.",
                "uses_future_frames": False,
                "remesh_time": 1.0,
                "maximum_indicator_time": 1.0,
            },
        },
        "governance_status": {
            "active_cluster_jobs_own": 0,
            "retries": 0,
            "duplicate_submissions": 0,
            "preserved_failures_c06_c07": "C06A-E (1430226/230/232/236/238), C07-A1 (1430262), C07C tech fail (1430275) all preserved",
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "prior_review_reconciled": "HND-C22R-ADAPTINC-C3DON-20261218-029 (APPROVE / CONTINUE)",
            "protocol_active": "ROLLBACK-ON-GATE-BREACH (owner-approved 2026-12-17 21:57 CET)",
            "master_goal_status": "OPEN",
        },
        "image_manifest": [
            {
                "case_id": "Case 3 C04/C06L/C07D terminal damage contours & right-ligament zoom",
                "state_or_load": "terminal C04 (0.0522 mm), C06L (0.300 mm), C07D (0.450 mm) + central-hole right-edge zoom",
                "path": rels["fig_c3_crack_meshes"],
                "url": url(rels["fig_c3_crack_meshes"]),
                "commit": COMMIT,
                "source_mesh_revision": COMMIT,
                "sha256": sha256_of(rels["fig_c3_crack_meshes"]),
            },
            {
                "case_id": "Case 3 C00-C07D sequence metrics & hold gate",
                "state_or_load": "C00(589) -> C07D accepted cycle summary",
                "path": rels["fig_c3_sequence"],
                "url": url(rels["fig_c3_sequence"]),
                "commit": COMMIT,
                "source_mesh_revision": COMMIT,
                "sha256": sha256_of(rels["fig_c3_sequence"]),
            },
            {
                "case_id": "Case 3 causal stitched load-displacement C00->C07D",
                "state_or_load": "u2 0.0 -> 0.450 mm",
                "path": rels["fig_c3_load_disp"],
                "url": url(rels["fig_c3_load_disp"]),
                "commit": COMMIT,
                "source_mesh_revision": COMMIT,
                "sha256": sha256_of(rels["fig_c3_load_disp"]),
            },
        ],
        "evidence_urls": {k: url(v) for k, v in rels.items()},
        "case3_c07d_summary": {
            "DC_1430276": "PK_C3_C07D_EXP5R2_U0450_EQ_DC Exit 0 (00:00:21), receipt A0E4D885..., dat 9C524419...",
            "SOLVE_1430277": "PK_C3_C07D_EXP5R2_U0450_EQ Exit 0, walltime 00:38:10, cput 00:37:50, mem 6038672 KB, 0 cutbacks, 160/160 incs, Inc-1 cleared Attempt 1 in 27 iters.",
            "root_causes_fixed": [
                "C07-A1 (1430262): default Step-1 TIME INCREMENTATION I_0=20/I_R=20 aborted converging strictly convex EXP_V5_R2 IENFORCE active-set wave at iter 25 (offline exact Newton converged iter 32 on C07, iter 30 on C06D 1430236). Fixed via I_0=60/I_R=60/I_P=70/I_C=80/I_L=75 (same tolerances, unchanged UEL 3DCE168B).",
                "C07B offline BC-collar finding: refining elements touching Dirichlet pin-hole BCs drove -8.84% 10-inc hold drop vs -1.31% same-mesh; coordinate-free 10-ring BC collar guard + causal ZZ top 5% (d<0.45) dropped offline single-pass jump to -0.060% and 10-inc proxy to -1.075%.",
                "C07C (1430275): pre-solver IAUTH_SCAN code=69 IERR=2 from 66-char operation > CHARACTER*64; fixed with <=54-char campaign_id assert.",
            ],
            "metrics": "20,833 el (9,153 Q4 + 11,680 T3, 15,443 nodes, 0 ties, 3/3 holes untouched); u2 0.300 -> 0.450 mm; hold RF2 -1.4485% (Inc 1 -0.5283%, E_el -1.3095%, E_fr +0.2245%); 0/0 healing (min_dd -1.86e-9, min_dh 0); RF2_end 0.138635 kN = 3.276% bench peak (2.585% obs peak 5.363 kN); tip (60.02, 49.53) mm; 1,329 nodes d>=0.5.",
            "cost": "C3 grand total walltime 288.12 min (17,287 s) incl. all 7 rejected/failed attempts; severance-spine SOLVE walltime 207.17 min (12,430 s).",
            "cross_case_status": "Cases 1 (C08 1.16% peak), 2 (C08 4.7% peak), 3 (C07D 3.28% bench peak), and 4 (C06 0.25% peak) ALL severed with 0 healing, 0 hanging ties, and all circular holes untouched.",
        },
        "requested_review": {
            "decision_type_A_permission": "No new HPC execution requested; stop at Case 3 severance handoff as instructed.",
            "decision_type_B_scientific_acceptance": "Review Case 3 C07D full severance (RF2 0.1386 kN = 3.28% bench peak / 2.58% obs peak, hold -1.45%, 0/0 healing, 3/3 holes untouched), C07-A1 / C07C root-cause resolutions, cost/history CSV, and published figures.",
            "decision_type_C_overall_goal": "Master goal remains OPEN pending review confirmation and next owner directive (autonomous driver / thesis integration / synthesis).",
            "question": "Case 3 C07D (1430277 Exit 0) achieved full severance at RF2=0.138635 kN (3.28% of 4.2319 kN benchmark peak, 2.58% of 5.363 kN observed C06L peak; hold RF2 -1.4485%, 0/0 healing, 3/3 holes untouched, 0 cutbacks). Please review the three commit-pinned figures, root-cause diagnostics for C07-A1 (iter-25 abort vs offline iter-32 convergence) and C07C (CHARACTER*64), and cross-case severance status (Cases 1/2/3/4 all severed). Master OPEN; no GOAL_COMPLETE.",
            "model_used": "Gemini Helium (High)",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
