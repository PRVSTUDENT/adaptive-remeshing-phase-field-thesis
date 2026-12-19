#!/usr/bin/env python3
"""Build HND-C22R-ADAPTINC-C3OVL-20261219-031 (Case 3 three-way overlay & cross-case
Method C severance summary table, 0 HPC) INDEPENDENT_STRUCTURED_REVIEW_V1 request."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
HID = "HND-C22R-ADAPTINC-C3OVL-20261219-031"
OUT = ROOT / f"project_coordination/bridge_thesis_review/{HID}.request-draft.txt"
COMMIT = "2d530cbed13da59220389f2ee87260a9a70e7904"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def sha256_of(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().upper()


def main() -> int:
    rels = {
        "fig_c3_threeway_png": "results/validation/adaptive_increment_controller_v1/figures/fig_c3_threeway_rf2_u2_overlay.png",
        "fig_c3_threeway_pdf": "results/validation/adaptive_increment_controller_v1/figures/fig_c3_threeway_rf2_u2_overlay.pdf",
        "c3_threeway_audit": "results/validation/adaptive_increment_controller_v1/C3_THREEWAY_OVERLAY_AUDIT_20261219.json",
        "c3_threeway_csv": "results/validation/adaptive_increment_controller_v1/C3_THREEWAY_OVERLAY_DATA.csv",
        "plot_c3_threeway_py": "results/validation/adaptive_increment_controller_v1/plot_c3_threeway_overlay.py",
        "cross_case_md": "results/validation/adaptive_increment_controller_v1/METHOD_C_CROSS_CASE_SEVERANCE_TABLE_20261219.md",
        "cross_case_csv": "results/validation/adaptive_increment_controller_v1/METHOD_C_CROSS_CASE_SEVERANCE_TABLE_20261219.csv",
        "cross_case_json": "results/validation/adaptive_increment_controller_v1/METHOD_C_CROSS_CASE_SEVERANCE_TABLE_20261219.json",
        "cross_case_py": "results/validation/adaptive_increment_controller_v1/build_cross_case_severance_table.py",
        "session_report": "project_coordination/sessions/2026-12-19_0818_gemini-antigravity_case3_threeway_overlay_and_table.md",
        "hnd030_relayed": "project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-C3SEV-20261219-030.user-pasted-response.json",
    }
    donor_rel = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_c06l_exp5_r2_long_u300000_entryq/solve/PK_C3_C06L_EXP5R2_LONG_U300000.inp"
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": "CASE3_THREEWAY_OVERLAY_AND_SUMMARY_TABLE_20261219",
        "title": "Case 3 three-way RF2-u2 overlay & cross-case Method C severance table (Cases 1-4, 0 HPC)",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "commit_sha": COMMIT,
        "model_used": "Gemini Helium (High)",
        "prior_review_reconciled": "HND-C22R-ADAPTINC-C3SEV-20261219-030 (APPROVE / CONTINUE)",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": (
                "Case 3 Method C C06L exact peak in C3_R125_NOLS_FULL_HISTORY.csv is 5.3685537 kN at u2=0.0869221 mm "
                "(+26.86% vs Normal partial peak 4.231911 kN from 1429990 and live 1430156; HND-030 prose rounded this "
                "to 5.363 kN / +26.7% at u2=0.0853 mm — both reconciled explicitly, do NOT claim peak accuracy). "
                "Normal baseline 1430156 (220,566 el, cosine ramp + Riks) is still RUNNING at 20:55:45/36:00:00 "
                "(S2 Inc 396 live snap-back end 2.436744 kN @ u2=0.053774 mm), and Method A 1430217 (45,009 el) hit "
                "walltime Exit 247 (11:55:12, superseded by queued 168h longq 1430273); formal error metrics vs Normal "
                "remain NOT COMPUTABLE. Mixed UEL disclosed (Normal/Method A EXP_V5_R3 capacity-only parity PASS; Method C EXP_V5_R2). "
                "Case 2 carries pre-protocol C06 hold RF2 jump -12.14% (>5% gate) with 1 frame min_dd=-2.98e-8 (<1e-7 tol). "
                "All PBS walltimes exclude local Python/Gmsh remeshing/transfer/offline check time; Cases 1/2 also exclude "
                "unindexed donor DC walltimes (~20-30 s each)."
            ),
            "expected_numerical_result": (
                "0 new HPC submissions. Published two-panel Case 3 three-way RF2-u2 overlay from (0,0) with peak/end "
                "annotations and prominent +26.86% (+26.7% rounded) overshoot caveat, exact CSV/JSON audit verifying "
                "1430217 .dat SHA-256 (864FAF67...3AC379) bitwise against exp/normal-baselines-20261217, and verified "
                "cross-case Method C severance table covering Cases 1-4 (peak, terminal RF2, hold jump range, healing, "
                "holes, mesh, rejected attempts, and qstat-verified PBS walltimes)."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "VERIFIED",
            "causal_evidence": {
                "donor_sha256": sha256_of(donor_rel),
                "donor_step": "C06L terminal Step-2 Inc-300 (u2=0.300000 mm, 1430240.mmaster02) -> C07D receiver (1430277.mmaster02)",
                "indicator_frame_range": "C00 Inc 589 -> C06L Inc 300 (u2=0.300 mm)",
                "held_out_later_solution": "C07D Step-2 Inc 1..150 (u2 0.300->0.450 mm) evaluated after mesh fixed; 0 new solves in this post-processing task.",
                "uses_future_frames": False,
                "remesh_time": 1.0,
                "maximum_indicator_time": 1.0,
            },
        },
        "governance_status": {
            "new_hpc_submissions": 0,
            "active_cluster_jobs_own": 0,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "r3_uel_sha256": "0F8649330769C1BE515F52684CDD27E36EA668CB244DAB68810298C7ABB24E4A",
            "master_goal_status": "OPEN",
        },
        "image_manifest": [
            {
                "case_id": "Case 3 three-way RF2-u2 overlay (full range + peak/Riks snap-back zoom)",
                "state_or_load": "u2 0.0->0.450 mm; Normal 1430156 live S2 Inc396, Method A 1430217 partial Exit 247, Method C C00-C07D severed",
                "path": rels["fig_c3_threeway_png"],
                "url": url(rels["fig_c3_threeway_png"]),
                "commit": COMMIT,
                "source_mesh_revision": COMMIT,
                "sha256": sha256_of(rels["fig_c3_threeway_png"]),
            },
        ],
        "evidence_urls": {k: url(v) for k, v in rels.items()},
        "case3_threeway_summary": {
            "normal_r3_1430156": "RUNNING 20:55:45/36:00:00 (mediumq), 220,566 el, Riks S2 Inc 396: 419 pts incl (0,0), peak 4.231911 kN @ 0.054705 mm (matches 1429990), max_u2 0.055795 mm, live snap-back end 2.436744 kN @ 0.053774 mm",
            "method_a_r3_1430217": "F/Exit 247 (11:55:12, superseded by queued 168h longq 1430273), 45,009 el, exact .dat SHA-256 864FAF67...3AC379: 2,033 pts incl (0,0), peak 4.723666 kN @ 0.067481 mm (+11.62% vs live Normal), end 0.876910 kN @ 0.215052 mm",
            "method_c_r2_c00_c07d": "SEVERED (C07D 1430277 Exit 0, hold -1.4485%, 0/0 healing, 3/3 holes untouched), 4,671->20,833 el: 1,450 pts incl (0,0), peak 5.368554 kN @ 0.086922 mm (+26.86% vs bench partial; HND-030 rounded 5.363/+26.7% reconciled), end 0.138635 kN @ 0.450000 mm (3.28% bench / 2.58% own)",
        },
        "cross_case_method_c_summary": {
            "Case 1": "0 holes, l0=0.0075, 8 cyc, 0 rej, 6,897 el, peak 1.032959 kN (+30.22% vs complete Normal 1430160), end 0.012030 kN (1.16%), hold -4.08%..-0.04%, heal 0/0, spine 48.65 min, grand PBS 51.65 min, ALL 8 PASS",
            "Case 2": "1 hole, l0=0.0075, 8 cyc, 2 rej (C05/C05B), 3,310 el, peak 0.639831 kN, end 0.023199 kN (3.63% C03 pk / 4.74% C07), hold -12.14%..-0.05% (C06* breach pre-protocol), heal 1/0 (min_dd=-2.98e-8<1e-7), spine 62.07 min, grand PBS 70.40 min",
            "Case 3": "3 holes w/ pins, l0=0.285, 7 spine + C05 off-spine, 7 rej/fail, 20,833 el, peak 5.368554 kN (+26.86% vs partial bench), end 0.138635 kN (3.28% bench / 2.58% own), hold -1.45%..-0.05%, heal 0/0, 3/3 holes untouched, spine 207.17 min, grand PBS 288.12 min, ALL ACCEPTED PASS",
            "Case 4": "7 holes, l0=0.0080, 6 cyc, 1 rej (C04-A1), 8,201 el, causal peak 0.748281 kN (C01 terminal 0.763440 kN), end 0.001904 kN (0.25%), hold -2.71%..-0.20%, heal 0/0, 7/7 holes untouched, spine 98.37 min, grand PBS 104.30 min, ALL 6 PASS",
        },
        "requested_review": {
            "decision_type_A_permission": "0 new HPC executed or requested.",
            "decision_type_B_scientific_acceptance": "Review the Case 3 three-way RF2-u2 overlay PNG/audit (incl. +26.86% / +26.7% rounded peak caveat reconciliation and live 1430156 snap-back), and the cross-case Method C severance table (Cases 1-4).",
            "decision_type_C_overall_goal": "Master goal remains OPEN pending benchmark 1430156/1430228/1430043 & Method A 1430273 completions and next owner directive.",
            "question": "Please inspect fig_c3_threeway_rf2_u2_overlay.png (commit 2d530cbed) and METHOD_C_CROSS_CASE_SEVERANCE_TABLE_20261219.md. Confirm acceptance of the overlay, peak-caveat reconciliation (5.3686 kN / +26.86% exact CSV vs 5.363 kN / +26.7% rounded in HND-030), and cross-case summary table, and advise next zero-HPC or monitoring priority while Normal/Method A runs finish. Master OPEN; no GOAL_COMPLETE.",
            "model_used": "Gemini Helium (High)",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
