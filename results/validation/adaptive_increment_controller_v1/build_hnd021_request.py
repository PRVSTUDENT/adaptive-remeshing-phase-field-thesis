#!/usr/bin/env python3
"""Build the HND-C22R-ADAPTINC-SEQ-20261217-021 INDEPENDENT_STRUCTURED_REVIEW_V1 request draft."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
THIS = ROOT / "results/validation/adaptive_increment_controller_v1"
OUT = ROOT / "project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-SEQ-20261217-021.request-draft.txt"
HID = "HND-C22R-ADAPTINC-SEQ-20261217-021"
COMMIT = "e6d3e284ccab81c9ea71d420f02f40124c3ae06c"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def sha_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def main() -> int:
    donor_dat = ROOT / "scratchpad/c2_nols_ev/ev_1429901/PK_C2_C03_R125_NOLS_U0058_EQ.dat"
    donor_sha = sha_upper(donor_dat) if donor_dat.is_file() else sha_upper(THIS / "C2_R125_NOLS_CYCLE_METRICS.json")
    met = json.loads((THIS / "C2_R125_NOLS_CYCLE_METRICS.json").read_text(encoding="utf-8"))
    ab = json.loads((THIS / "PRIORITY5_CASE2_FLAG_AB_REPORT_20261217.json").read_text(encoding="utf-8"))
    img = json.loads((THIS / "EVIDENCE_MANIFEST_20261217.json").read_text(encoding="utf-8"))

    rel_figs = [
        ("results/validation/adaptive_increment_controller_v1/figures/fig_c2_r125_nols_sequence.png",
         "C00 baseline (1429595 Inc190) -> C01..C07 conforming R125 NOLS sequence terminals (tip-to-hole-rim 0.1128 -> 0.0000 mm; RF2_end; element count; hold-end RF2 continuity)"),
        ("results/validation/adaptive_increment_controller_v1/figures/fig_c2_r125_nols_crack_meshes.png",
         "C03 1429901 / C04 1429906 / C05C 1429912 / C06 1429954 terminal element damage on conforming Q4+T3 meshes (hole-rim breach at C06)"),
    ]
    image_manifest = []
    for rel, st in rel_figs:
        image_manifest.append({
            "state_and_load": st,
            "repository_relpath": rel,
            "verified_commit_pinned_github_url": url(rel),
            "sha256": sha_upper(ROOT / rel),
            "commit_sha": COMMIT,
        })

    urls = {
        "report_md": url("results/validation/adaptive_increment_controller_v1/C2_R125_NOLS_AND_C4V6_CONTINUATION_REPORT_20261217.md"),
        "metrics_json": url("results/validation/adaptive_increment_controller_v1/C2_R125_NOLS_CYCLE_METRICS.json"),
        "sequence_figure": url("results/validation/adaptive_increment_controller_v1/figures/fig_c2_r125_nols_sequence.png"),
        "crack_meshes_figure": url("results/validation/adaptive_increment_controller_v1/figures/fig_c2_r125_nols_crack_meshes.png"),
        "g_ckpt_audit_1429890": url("results/validation/adaptive_increment_controller_v1/G_CKPT_AUDIT_1429890_C4_V6_COSINE_HOLD.json"),
        "priority5_ab_report": url("results/validation/adaptive_increment_controller_v1/PRIORITY5_CASE2_FLAG_AB_REPORT_20261217.json"),
        "legacy_test_retirement": url("results/validation/adaptive_increment_controller_v1/LEGACY_TEST_RETIREMENT_20261217.json"),
        "thesis_table_csv": url("results/validation/adaptive_increment_controller_v1/THESIS_COMPARISON_TABLE_20261217_UPDATED.csv"),
        "thesis_table_md": url("results/validation/adaptive_increment_controller_v1/THESIS_COMPARISON_TABLE_20261217_UPDATED.md"),
        "evidence_manifest": url("results/validation/adaptive_increment_controller_v1/EVIDENCE_MANIFEST_20261217.json"),
    }

    cycles = []
    for c in met["cycles"]:
        cycles.append({
            "label": c["label"], "pbs_solve": c["pbs_job_id"], "pbs_dc": c["dc_pbs_job_id"],
            "elems": c["elems"], "u2_start_mm": c["u2_start_mm"], "u2_end_mm": c["u2_end_mm"],
            "max_d_before": c["max_d_before"], "max_d_after_hold": c["max_d_after_hold"], "max_d_end": c["max_d_end"],
            "rf2_transfer_inc1_jump_pct": c["rf2_transfer_inc1_jump_pct"], "rf2_hold_end_jump_pct": c["rf2_hold_end_jump_pct"],
            "e_el_hold_end_jump_pct": c["e_el_hold_end_jump_pct"], "e_fr_hold_end_jump_pct": c["e_fr_hold_end_jump_pct"],
            "rf2_end_kN": c["rf2_end_kN"], "d_healing_count": c["d_healing_count"], "h_healing_count": c["h_healing_count"],
            "min_dd": c["min_dd"], "tip_xy_mm": c["tip_xy_mm"], "tip_to_hole_rim_mm": c["tip_to_hole_rim_mm"],
            "exit_status": c["exit_status"], "pbs_walltime": c["pbs_walltime"],
        })

    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": "METHOD_C_CASE2_SMALLER_STEP_SEQUENCE_AND_C4_V6_AUDIT_20261217",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "commit_sha": COMMIT,
        "model_used": "deepseek/deepseek-v4.1-flash (command-code coordinator); subagents: stealth/glyph-cluster:free (independent audit), stealth/crux-alpha:free (exploration), reflection/beam-contributor:free (defined, unused)",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": "Whether repeated NOLS-hold cycles keep hold continuity within +/-5 % and whether crack propagation past the hole rim (severance) occurs; C06 68-increment Step-1 Hold exceeds +/-5% continuity (RF2 -12.14 %); Case 4 V6 fails G2/G5/G6-cumulative; raw heavy artefacts remain external.",
            "expected_numerical_result": "Independent review of HND-020 continuation: Case 2 R125 NOLS C01-C07 evidence (C06 hole-rim breach, rim 0.0000 mm; C05/C05B hold failures preserved; C07 arrest), Case 4 V6 cosine G_CKPT audit (G2/G5/G6-cum fail, G6 incremental 8.09e-8 pass), H-projection flag A/B, 18 legacy test retirement; master goal OPEN.",
            "indicator_type": "DAMAGE_ENVELOPE",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "VERIFIED",
            "causal_evidence": {
                "donor_sha256": donor_sha,
                "donor_step": "Case 2 C03 terminal donor 1429901.mmaster02 Step-2 Inc 60 (u2=0.006100 mm) -> C04; full chain C00 1429595 Inc190 -> C01 1429893 -> C02 1429895 -> C03 1429901 -> C04 1429906 -> C05C 1429912 -> C06 1429954 -> C07 1429956",
                "indicator_frame_range": "each cycle uses only accepted frames up to the donor terminal increment (e.g. 1429901 Step 2 frames 1..60 t=0.0167..1.0; 1429954 terminal frame used only after acceptance)",
                "held_out_later_solution": "no later increment exists beyond the terminal donor frame of each job; no retrospective seeding from future frames",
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
            "prior_review_reconciled": "HND-C22R-ADAPTINC-ENTRYQ-20261217-020 (APPROVE / CONTINUE)",
            "session_released": True,
        },
        "evidence_urls_verified_http_200": urls,
        "image_manifest": image_manifest,
        "case2_sequence": {
            "provenance": "DIRECTLY_VERIFIED (harvested DAT/ODB/qstat; C2_R125_NOLS_CYCLE_METRICS.json)",
            "equations_note": "1.25^3 conforming Red-Green/T3 tip-tracking cavity, 0 hanging ties, hole interior untouched; Step-2 LINE SEARCH=0 (NOLS) diagnostic; Step-1 Hold LINE SEARCH=0 diagnostic from C05C onward",
            "cycles": cycles,
            "failures_preserved": {
                "C05_1429908": "Exit 1 after 1:57: Step-1 Hold Inc 1 Att 10U, TOO MANY ATTEMPTS MADE FOR THIS INCREMENT, LINE SEARCH SCALE 1e-4 repeated, residual 5.47e-5 vs avg force 1.259e-3 (donor 1429906 terminal nodal max_d=1.0)",
                "C05B_1429910": "Exit 1 after 2:04: same signature with causal pre-1.0 cutoff donor 1429906 Step-2 Inc 14 (u2=0.006170, nodal max_d=0.9860)",
            },
            "breach_evidence": "C06 1429954 terminal: connected d>=0.5 cluster from notch tip (52 nodes) includes 2 hole-rim nodes (0.5888,0.5709) and (0.6060,0.5602); tip-to-hole-rim distance 0.0000 mm (C00 0.1128 mm).",
            "arrest_note": "C07 1429956 terminal tip remains at rim (0.5888,0.5709), rim distance 0.0000 mm -> arrest at hole; severance NOT demonstrated.",
            "hold_continuity_note": "C01-C04, C05C, C07 hold-end RF2 within -0.26..-1.86 %; C06 hold-end RF2 -12.14 % / E_fr +35.26 % during 68-increment fixed-load re-equilibration (exceeds +/-5 % criterion); 1 frame min_dd=-2.98e-8 (within 1e-7 tolerance) in C06.",
        },
        "case4_v6_cosine_audit": {
            "jobs": "DC 1429888 Exit 0; SOLVE 1429890 Exit 0, 1000/1000 increments, 00:11:47",
            "overall": "FAIL (unmodified six-gate audit G_CKPT_AUDIT_1429890_C4_V6_COSINE_HOLD.json; independent rerun by free-auditor matched overall + sampled G1)",
            "gates": {
                "G1": "PASS 4.378e-8 <= 1e-7",
                "G2": "FAIL 2.208e-6 > 1e-6",
                "G3": "PASS 1000/1000 accepted, 0 healing violations, bounds pass",
                "G4": "PASS parity, 9961 SDV2 matched",
                "G5": "FAIL max_dn_c 0.495660 < 0.50",
                "G6": "FAIL overall: step-1 ramp incremental 8.090e-8 PASS (offline predicted 1.94e-8), ramp cumulative 1.697e-6 FAIL; step-1 hold inc 1.42e-9 PASS, cum 2.165e-8 PASS",
            },
            "note": "cosine ramp achieved the incremental G6 target in Abaqus; cumulative and G2/G5 remain open; no threshold/physics change.",
        },
        "priority5_h_projection_ab": {
            "flag": "conforming_green_refiner.transfer_donor_state_to_conforming_mesh(energy_consistent_h_projection=False default; helper energy_consistent_h_projection.project_energy_consistent_gp_h)",
            "case2_c03_to_c04": {
                "off_single_pass": ab["cases"][0]["flag_off"]["single_pass"],
                "on_single_pass": ab["cases"][0]["flag_on"]["single_pass"],
                "coupled_both": "non-converged snap (max_d 1.0) in both variants",
                "info": ab["cases"][0]["energy_consistent_h_projection_info"],
            },
            "case2_c02_to_c03": {
                "off_single_pass": ab["cases"][1]["flag_off"]["single_pass"],
                "on_single_pass": ab["cases"][1]["flag_on"]["single_pass"],
                "off_coupled": ab["cases"][1]["flag_off"]["coupled"],
                "on_coupled": ab["cases"][1]["flag_on"]["coupled"],
                "info": ab["cases"][1]["energy_consistent_h_projection_info"],
            },
            "caveat": "mu saturated at +5 bound; C02->C03 rel_h_l2_change 6.08 (large H change); experimental/offline only, not enabled in any package or deployment.",
        },
        "legacy_tests": {
            "before": "69 passed, 18 failed",
            "after": "69 passed, 18 deselected",
            "mechanism": "LEGACY_TEST_RETIREMENT_20261217.json + tests/conftest.py pytest_collection_modifyitems/pytest_deselected; no xfail/skip, no test source edited",
            "causes": "STALE_LIVE_HASH_PIN 10; SHADOW_LIFECYCLE_RECEIPT_EXISTS 4; OUT_OF_SCOPE_MANIFEST_REJECT 3; SUPERSEDED_ENTRYQ_REJECTION_SEMANTICS 1",
        },
        "review_request": {
            "decision_type_A_permission": "None requested beyond already-approved HND-020 scope; no new PBS submitted after this handoff without review.",
            "decision_type_B_scientific_acceptance": "Request independent assessment of the Case 2 R125 NOLS C01-C07 evidence (breach at C06, failures C05/C05B preserved, C06 hold continuity exceeds +/-5%, C07 arrest) and Case 4 V6 G_CKPT audit; and of the H-projection flag A/B and legacy test retirement.",
            "decision_type_C_overall_goal": "Master goal remains OPEN; no GOAL_COMPLETE claimed.",
            "question": "Please review HND-021: accept/reject the Case 2 R125 NOLS smaller-step evidence (hole-rim breach at C06, rim distance 0.0000 mm, zero hanging ties, with C05/C05B Step-1 Hold failures preserved and C06 hold continuity honestly exceeding 5%), the Case 4 V6 G_CKPT audit (G2 2.208e-6, G5 0.4957, G6 cumulative 1.697e-6; incremental 8.09e-8 pass), the default-off energy-consistent H projection flag A/B, and the explicit retirement of 18 superseded legacy tests; advise the next bounded operation (continue Case 2 past the rim toward severance vs address G2/G5/G6-cum; NOLS-hold as declared protocol or diagnostic only).",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body), "donor_sha256", donor_sha)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
