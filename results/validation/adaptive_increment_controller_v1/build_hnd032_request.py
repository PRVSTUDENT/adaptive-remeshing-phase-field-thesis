#!/usr/bin/env python3
"""Build HND-C22R-ADAPTINC-PEAKDISC-20261219-032 (Thesis peak-overshoot discussion draft,
measured h/l0 BFM diagnostic figure, and live benchmark monitoring snapshot; 0 HPC)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
HID = "HND-C22R-ADAPTINC-PEAKDISC-20261219-032"
OUT = ROOT / f"project_coordination/bridge_thesis_review/{HID}.request-draft.txt"
COMMIT = "fa45abf9e6de3e30727917eac37919a6e80fac33"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def sha256_of(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().upper()


def main() -> int:
    rels = {
        "thesis_discussion_md": "results/validation/adaptive_increment_controller_v1/THESIS_DISCUSSION_PEAK_OVERSHOOT_20261219.md",
        "fig_hl0_png": "results/validation/adaptive_increment_controller_v1/figures/fig_peak_overshoot_h_l0_mechanism.png",
        "fig_hl0_pdf": "results/validation/adaptive_increment_controller_v1/figures/fig_peak_overshoot_h_l0_mechanism.pdf",
        "hl0_analysis_json": "results/validation/adaptive_increment_controller_v1/PEAK_OVERSHOOT_H_L0_ANALYSIS_20261219.json",
        "hl0_combined_json": "results/validation/adaptive_increment_controller_v1/PEAK_OVERSHOOT_COMBINED_METRICS_20261219.json",
        "analyze_py": "results/validation/adaptive_increment_controller_v1/analyze_peak_overshoot_h_l0.py",
        "plot_py": "results/validation/adaptive_increment_controller_v1/plot_peak_overshoot_h_l0.py",
        "hnd031_reply": "project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-C3OVL-20261219-031.raw-response.txt",
    }
    donor_rel = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_c06l_exp5_r2_long_u300000_entryq/solve/PK_C3_C06L_EXP5R2_LONG_U300000.inp"
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": "PEAK_OVERSHOOT_HL0_DISCUSSION_20261219",
        "title": "Method C peak-overshoot mechanism discussion draft, h/l0 BFM diagnostic figure, and benchmark monitor (0 HPC)",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "commit_sha": COMMIT,
        "model_used": "Gemini Helium (High)",
        "prior_review_reconciled": "HND-C22R-ADAPTINC-C3OVL-20261219-031 (APPROVE / CONTINUE)",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": (
                "Normal baseline 36 h runs for Cases 2 (1430228), 3 (1430156), and 4 (1430043) are still RUNNING, "
                "and Method A 168 h Case 3 (1430273) is QUEUED; peak deviations for Cases 2/3/4 against Normal "
                "are vs partial peaks only. The BFM factor Gc_eff = Gc*(1 + h/(2*l0)) is a first-order analytical "
                "estimate for uniform element spacing near a sharp crack tip, not an exact predictor for graded Q4+T3 "
                "meshes, transferred history fields, or smooth-hole nucleation. Inferred mechanisms are explicitly "
                "separated from verified mesh/force measurements and have not yet been isolated by controlled ablation."
            ),
            "expected_numerical_result": (
                "0 new HPC submissions. Separate thesis-ready discussion draft (frozen MA_AdaptiveRemeshing_Report_2026/ "
                "untouched) presenting directly measured h/l0 ratios across all 4 geometries (local and remote .inp decks), "
                "relative BFM sqrt((1+h_C/2l0)/(1+h_ref/2l0))-1 diagnostics, explicit verified/inferred/planned separation, "
                "publication-quality two-panel figure, and live read-only benchmark monitoring snapshot."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "VERIFIED",
            "causal_evidence": {
                "donor_sha256": sha256_of(donor_rel),
                "donor_step": "C06L terminal Step-2 Inc-300 (u2=0.300000 mm, 1430240.mmaster02) -> C07D receiver (1430277.mmaster02)",
                "indicator_frame_range": "C00 Inc 589 -> C06L Inc 300 (u2=0.300 mm)",
                "held_out_later_solution": "C07D Step-2 Inc 1..150 (u2 0.300->0.450 mm) evaluated after mesh fixed; 0 new solves in this task.",
                "uses_future_frames": False,
                "remesh_time": 1.0,
                "maximum_indicator_time": 1.0,
            },
        },
        "governance_status": {
            "new_hpc_submissions": 0,
            "active_cluster_jobs_own": 0,
            "frozen_thesis_tree_untouched": "MA_AdaptiveRemeshing_Report_2026/ not modified",
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "master_goal_status": "OPEN",
        },
        "image_manifest": [
            {
                "case_id": "Peak-overshoot h/l0 spatial profile (Case 3) & cross-case BFM effective-toughness diagnostic",
                "state_or_load": "Measured directly from local Method C (.inp) and remote Normal/Method A (.inp) decks across Cases 1-4",
                "path": rels["fig_hl0_png"],
                "url": url(rels["fig_hl0_png"]),
                "commit": COMMIT,
                "source_mesh_revision": COMMIT,
                "sha256": sha256_of(rels["fig_hl0_png"]),
            },
        ],
        "evidence_urls": {k: url(v) for k, v in rels.items()},
        "key_verified_findings": {
            "Case_1": "Donor h/l0=2.821 (4 el in r=3*l0; relative BFM +41.73% vs Normal 0.400) already exceeded complete Normal peak 0.7932 kN by +12.77% before C01 started; C05 tip h/l0=0.650 (+5.08% vs Normal), observed +30.22%.",
            "Case_2": "Donor h/l0=2.574 (5 el), C03 peak h/l0=1.125 (relative BFM +12.19% vs complete Method A 0.483), observed +5.18% vs Method A / +17.46% vs partial Normal 1429992.",
            "Case_3_key_insight": "C06L initial notch tip (10,70) is FINER than Normal (h/l0=0.131 vs 0.405; relative BFM -5.86%) and C04 turned over locally at 3.9829 kN @ 0.0515 mm. Along the curved path ahead of the tip, C06L jumped sharply to h/l0=0.736 (x=12.55), 2.089 (x=18, relative BFM +30.34% vs Normal 0.407), and 2.642 (x=25, +38.87%) — closely matching the observed +26.86% peak overshoot during the unremeshed C06L continuation.",
            "Case_4": "No sharp initial slit (smooth circular-hole nucleation): donor h/l0=2.408 (relative BFM +39.97% vs Normal 0.250), yet observed peak diff is only +1.04% vs partial Normal 1429968 / +3.08% vs complete Method A 1430218 — consistent with net-section elastic stress concentration governing initiation rather than singular LEFM sqrt(Gc_eff).",
        },
        "benchmark_monitor_snapshot_0823_CET": {
            "1430156_Normal_C3_36h": "R (mediumq), 20:59:46 / 36:00:00, 7.16 GB, live Riks snap-back S2 Inc 396",
            "1430043_Normal_C4_36h": "R (mediumq), 21:33:32 / 36:00:00, 4.67 GB",
            "1430228_Normal_C2_36h": "R (mediumq), 13:19:14 / 36:00:00, 2.89 GB",
            "1430273_MethodA_C3_168h": "Q (longq), Not Running: Insufficient amount of resource: mem; est. start Sat Dec 19 11:30:01 2026",
        },
        "requested_review": {
            "decision_type_A_permission": "0 new HPC executed or requested.",
            "decision_type_B_scientific_acceptance": "Review the standalone peak-overshoot discussion draft and fig_peak_overshoot_h_l0_mechanism.png (esp. the Case 3 spatial path finding distinguishing notch-tip h/l0=0.131 from unremeshed mid-path h/l0=2.09-2.64, and verified vs inferred vs planned labels).",
            "decision_type_C_overall_goal": "Master goal remains OPEN pending benchmark/Method A completions (1430156, 1430043, 1430228, 1430273) and next directive.",
            "question": "Please review the standalone peak-overshoot discussion draft and h/l0 diagnostic figure at commit fa45abf9e. Confirm scientific rigor of the verified/inferred/planned separation and advise whether to pause cleanly (releasing ACTIVE_SESSION.json) awaiting benchmark terminations (~11:30-23:00 CET) or prepare another zero-HPC synthesis deliverable. Master OPEN; no GOAL_COMPLETE.",
            "model_used": "Gemini Helium (High)",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
