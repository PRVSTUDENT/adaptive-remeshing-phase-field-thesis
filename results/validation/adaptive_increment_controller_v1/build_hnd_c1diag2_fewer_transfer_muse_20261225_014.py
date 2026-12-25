#!/usr/bin/env python3
"""Build HND-AUTODRV-C1DIAG2-FEWER-TRANSFER-MUSE-20261225-014 handoff draft."""
import hashlib
import json
import subprocess
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

R = Path(r"D:\Master thesis\autonomous-driver-v1")
HND = "HND-AUTODRV-C1DIAG2-FEWER-TRANSFER-MUSE-20261225-014"
TASK = "AUTODRV_C1DIAG2_FEWER_TRANSFER_MUSE_20261225_014"
FULL_COMMIT = subprocess.check_output(["git", "-C", str(R), "rev-parse", "HEAD"], text=True).strip()
CFG_COMMIT = "1636bd84ed116f1aab84c7e2a295dd3ef459d047"
BASE = f"https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/{FULL_COMMIT}/"
CFG_BASE = f"https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/{CFG_COMMIT}/"
CMP_REL = "results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_DIAG2_COMPARISON_20261225.json"
CMP = json.loads((R / CMP_REL).read_text(encoding="utf-8"))


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def art(case: str, rel: str, kind: str, mime: str = "image/png"):
    p = R / rel
    return {
        "case_id": case, "path": rel, "repository_path": rel,
        "github_blob_url": BASE + rel, "sha256": sha(p),
        "artifact_kind": kind, "mime_type": mime,
        "mesh_source_revision": f"V21DISC4L0 disc donor R=4*l0, no radius change; commit {FULL_COMMIT}",
    }


a = CMP["artifacts"]
images = [
    art("C1", a["overlay_png"], "C1_DIAG2_RF_u_overlay_4way_from_origin"),
    art("C1", a["final_mesh_only_png"], "C1_DIAG2_final_c21_mesh_only"),
    art("C1", a["final_damage_only_png"], "C1_DIAG2_final_c21_damage_only_inferno_d0_1_label_Phase-field_damage_d"),
]
report_rels = [
    "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v19.json",
    a["rf_u_csv"], a["transfer_events_csv"], CMP_REL,
    "results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_DIAG2_COMPARISON_20261225.md",
    a["overlay_png"], a["final_mesh_only_png"], a["final_damage_only_png"],
    "results/validation/adaptive_increment_controller_v1/harvest_and_compare_c1_diag2_20261225.py",
]


def url_for(rel: str) -> str:
    if rel.endswith("autonomous_driver_configs/case1_v19.json"):
        return CFG_BASE + rel
    return BASE + rel


def check(url):
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        return urllib.request.urlopen(req, timeout=30).status
    except Exception as ex:
        return str(ex)


urls = [im["github_blob_url"] for im in images] + [url_for(r) for r in report_rels]
with ThreadPoolExecutor(max_workers=4) as ex:
    st = list(ex.map(check, urls))
bad = [(u, s) for u, s in zip(urls, st) if s != 200]
if bad:
    print("BAD_URLS", bad)
    raise SystemExit(1)
print(f"verified {len(urls)} URLs HTTP 200 at {FULL_COMMIT} (config at {CFG_COMMIT})")

sr = CMP["steps_and_resources"]
settings = CMP["settings"]
peak = CMP["peak"]
term = CMP["terminal"]
area = CMP["curve_area_work"]
energy = CMP["energy_balance_residual"]
guard = CMP["guard_audit"]
e_block = energy["diagnostic_1431535"]
assessment = {
    "fewer_transfers_improved_peak_and_early_post_peak_matching": True,
    "fewer_transfers_completed_fracture": False,
    "clean_full_case1_run_justified": False,
    "summary": (
        "Fewer transfers clearly improved peak and early post-peak matching vs original incremental and "
        "half-advance diagnostic 1: solver-increment peak 0.77496236 kN at u2 0.00606908 (-2.303% vs fixed; "
        "+2.905% vs original; +2.875% vs half-advance), 75% crossing u2 0.006975 vs original 0.006115 and "
        "half-advance 0.005967, common-u2 area ratio diag/fixed 0.9980 vs original 0.9813 and half 0.9613. "
        "However the run did NOT complete fracture: it stopped at accepted cycle 21, u2 0.007275, RF2 "
        "0.45831187 kN (59.14% solver peak / 59.85% gate peak), after all four cycle-22 attempts were rejected "
        "by an identical -5.0682% Step-1 hold jump outside the +/-5% gate while above the 40% snap-exception "
        "eligibility. Terminal energy residual is 11.68% W. Snapshot guard audit found damage outside refined "
        "elements at cycles 15,17-21 and tip-to-nearest-coarse-element-centroid distance 0.81 l0 (c20) and "
        "1.04 l0 (c21); no guard-triggered early remesh was performed. Therefore a clean full Case 1 run is "
        "NOT yet justified until the cycle-22 hold-gate stop and late-stage refined-coverage/guard behavior "
        "are resolved without weakening any gate. Thesis Case 1 result is not replaced."
    ),
}
payload = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": HND,
    "task_id": TASK,
    "title": (
        "25 Dec 2026 C1 DIAG2 fewer-transfer 1431535 (Exit0, 3990 s): peak 0.774962 kN (-2.30% vs fixed), "
        "75% crossing u2 0.006975, common-u2 area 0.998x fixed -> improved peak/early post-peak; "
        "stopped c22 at 59.85% peak (not severed), guard deviation disclosed; clean full run NOT justified"
    ),
    "branch": "exp/autonomous-driver-v1",
    "commit_sha": FULL_COMMIT,
    "model_used": "Command Code coordinator (DeepSeek-authored session); local Abaqus Python 2023 for fixed-ODB energy extraction; guarded SSH and bridge publisher.",
    "case": "C1 V21DISC4L0 DIAG2 FEWER-TRANSFER diagnostic (job 1431535.mmaster02; same disc donor R=4*l0, no radius change)",
    "resume": CMP["resume"],
    "verification": {
        "resume_from_accepted_cycle_11": True,
        "resume_values": {
            "u2_mm": CMP["resume"]["u2_mm"], "rf2_kN": CMP["resume"]["rf2_kN"],
            "max_d": CMP["resume"]["max_d"], "donor_attempt_id": CMP["resume"]["donor_attempt_id"],
            "resume_epoch": 3,
        },
        "remesh_state_transfer_interval_mm": settings["u2_advance_mm"],
        "accepted_cycle_advances_mm": settings["accepted_advances_mm"],
        "early_intervention_enabled": settings["early_intervention_enabled"],
        "late_stage_enabled": settings["late_stage_enabled"],
        "step2_max_prescribed_increment_mm_requested": settings["step2_max_u2_increment_mm"],
        "step2_num_increments_base": settings["step2_num_increments_base"],
        "effective_step2_num_increments_first_cycle": settings["effective_step2_num_increments_first_cycle"],
        "step2_max_increment_bound_from_amplitude_table_mm": settings["bound_first_cycle"],
        "accepted_step2_increment_counts": settings["accepted_step2_increment_counts"],
        "actual_max_step2_increment_mm_all_14_new_attempts": settings["actual_step2_max_u2_increment_mm_all_new_attempts"],
        "step2_max_increment_bound_ok": bool(settings["actual_step2_max_u2_increment_mm_all_new_attempts"] <= settings["step2_max_u2_increment_mm"] + 1e-15),
        "disc_radius_mult_l0": settings["disc_radius_mult_l0"],
        "donor_deck_sha256": settings["donor_deck_sha256"],
        "config_snapshot_content_identical_to_case1_v19": True,
        "unchanged_geometry_bc_material_uel_refinement_gates": True,
        "gates": {
            "hold_gate_pct": settings["hold_gate_pct"],
            "max_halvings": settings["max_halvings"],
            "severance_rf2_fraction_of_peak": settings["severance_rf2_fraction_of_peak"],
            "healing_required_zero": True,
            "snap_exception_restored_original_case1_policy": settings["snap_exception"],
            "no_gate_weakening": True,
        },
        "config_url": CFG_BASE + "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v19.json",
        "config_commit_sha": CFG_COMMIT,
    },
    "steps_snaps_healing_elements_time": {
        "accepted_new_count": sr["accepted_new_count"], "rejected_new_count": sr["rejected_new_count"],
        "remesh_state_transfer_events_from_c11": sr["remesh_state_transfer_events_from_c11"],
        "accepted_new_cycles": sr["accepted_new_cycles"],
        "rejected_new_attempts": sr["rejected_new_attempts"],
        "snap_exception_count": sr["snap_exception_count"], "snap_exception_rows": sr["snap_exception_rows"],
        "d_healing_total": sr["d_healing_total"], "h_healing_total": sr["h_healing_total"],
        "final_attempt_id": sr["final_attempt_id"], "final_element_count": sr["final_element_count"],
        "final_mesh": sr["final_mesh"],
        "solver_wall_sec_new_total": sr["solver_wall_sec_new_total"],
        "solver_wall_sec_new_accepted": sr["solver_wall_sec_new_accepted"],
        "solver_wall_sec_new_rejected": sr["solver_wall_sec_new_rejected"],
        "driver_wall_sec_new_total": sr["driver_wall_sec_new_total"],
        "procedure_walltime_qstat": sr["procedure_walltime_qstat"],
        "procedure_walltime_sec": sr["procedure_walltime_sec"],
        "status": sr["status"], "termination_reason": sr["termination_reason"],
        "severance_achieved": sr["severance_achieved"],
        "qstat": CMP["qstat"],
    },
    "peak": peak,
    "terminal": term,
    "force_fraction_crossings": CMP["crossings_displacement_at_pct_peak"],
    "curve_area_work": area,
    "largest_snap_drops": CMP["largest_snap_drops"],
    "step1_hold_jumps_and_cumulative_transfer_force": CMP["step1_hold_jumps_and_cumulative_transfer_force"],
    "guard_audit": {
        "guard_triggered_early_remesh_events": guard["guard_triggered_early_remesh_events"],
        "guard_triggered_early_remesh_performed_count": guard["guard_triggered_early_remesh_performed_count"],
        "guard_policy_deviation": guard["guard_policy_deviation"],
        "path_ahead_guard_rejection_count": guard["path_ahead_guard_rejection_count"],
        "donor_h_guard_extra_refinement_cycles": guard["donor_h_guard_extra_refinement_cycles"],
        "multi_hotspot_enabled_any": guard["multi_hotspot_enabled_any"],
        "snapshot_guard_flags": guard["snapshot_guard_flags"],
        "snapshot_guard_audit": guard["snapshot_guard_audit"],
    },
    "energy_balance_residual": {
        "definition": energy["definition"],
        "diagnostic_1431535": {
            "peak_gate_endpoint": e_block.get("peak_gate_endpoint"),
            "cycle13_endpoint_containing_solver_peak": e_block.get("cycle13_endpoint_containing_solver_peak"),
            "terminal": e_block.get("terminal"),
        },
        "original_1431138": {
            "peak_c12_pct_W": (energy["original_1431138"].get("peak") or {}).get("energy_residual_pct_W"),
            "terminal_c21_pct_W": (energy["original_1431138"].get("terminal") or {}).get("energy_residual_pct_W"),
        },
        "half_advance_1431513": {
            "peak_c12_pct_W": (energy["half_advance_1431513"].get("peak") or {}).get("energy_residual_pct_W"),
            "terminal_c22_pct_W": (energy["half_advance_1431513"].get("terminal") or {}).get("energy_residual_pct_W"),
        },
        "fixed_1430160_receiver_formula_pct_W": {k: v.get("energy_residual_pct_W") for k, v in energy["fixed_1430160_receiver_formula"].items()},
    },
    "assessment": assessment,
    "governance_status": {
        "master_goal_status": "OPEN",
        "no_new_pbs_job_submitted": True,
        "thesis_case1_result_replaced": False,
        "tolerances_unchanged": "hold gate +/-5%, canonical severance 5% peak, healing==0, max_halvings 3 unchanged; original snap-exception restored; step2 max increment option only decouples solver increment from remesh frequency; no gate weakening.",
        "guard_policy_deviation_disclosed": True,
        "note": "Job 1431535 completed Exit 0; no further PBS job was submitted.",
    },
    "image_manifest": images,
    "report_artifacts": {
        "base_url": BASE,
        "config_url": CFG_BASE + "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v19.json",
        "config_commit_sha": CFG_COMMIT,
        "rf_u_csv_url": BASE + a["rf_u_csv"],
        "transfer_events_csv_url": BASE + a["transfer_events_csv"],
        "comparison_json_url": BASE + CMP_REL,
        "comparison_md_url": BASE + "results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_DIAG2_COMPARISON_20261225.md",
        "overlay_png_url": BASE + a["overlay_png"],
        "final_mesh_only_png_url": BASE + a["final_mesh_only_png"],
        "final_damage_only_png_url": BASE + a["final_damage_only_png"],
        "evidence_dir": a["evidence_dir"],
    },
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "normal_baseline_diagnosis_and_rerun",
        "numerical_uncertainty": "Diagnostic RF-u uses every parsed DAT solver increment for new attempts c12-c22; comparison area/work and energy residual use the same accepted-endpoint + exact donor Step-1 definition as diagnostic 1. Step-2 prescribed increment bound from actual cosine amplitude table is 1.86466e-5 mm and actual max from per-increment CSV is 1.85908e-5 mm. Terminal energy residual 11.68% W; fixed receiver-formula residual 0.118% peak / 5.607% terminal. Snapshot guard audit uses conservative node-in-refined-element and nearest coarse element centroid definitions; wake/refined band geometry caveat disclosed.",
        "expected_numerical_result": "Independent review of C1 DIAG2 fewer-transfer job 1431535 (Exit 0): verify c11 resume, fixed 1.50e-4 mm remesh interval, generic Step-2 max increment bound, unchanged disc/geometry/BC/material/UEL/gates; confirm peak 0.774962 kN (-2.303% vs fixed), 75% crossing 0.006975, common-u2 area 0.998x fixed, terminal c21 0.458312 kN (59.14% solver peak / 59.85% gate peak, not severed), c22 hold-gate stop, guard-policy deviation disclosure, and whether fewer transfers improve post-peak matching and justify a clean full Case 1 run (assessment: improved peak/early post-peak, but clean run NOT justified until c22 halt and guard coverage resolved without gate weakening).",
        "indicator_type": "METHOD_C_COMBINED_DRIVER",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "MISSING",
    },
    "requested_review": {
        "decision_type_B_scientific_acceptance": "Review harvested C1 DIAG2 fewer-transfer job 1431535: verification of actual settings, 10 accepted/4 rejected cycles, crossings, peak/terminal, every Step-1 hold jump and cumulative transfer change, area/work and energy residuals, four-way overlay from (0,0), final mesh-only and inferno damage-only images, and the disclosed guard deviation; assess whether fewer transfers improved post-peak matching.",
        "decision_type_C_overall_goal": "Master OPEN; review whether evidence justifies one clean full Case 1 run without changing disc radius or weakening gates (assessment: NOT yet justified until cycle-22 hold-gate stop and late-stage coarse/refined guard coverage are resolved). No new PBS job submitted; thesis Case 1 result not replaced.",
    },
}
out = R / "project_coordination/bridge_thesis_review" / f"{HND}.request-draft.txt"
out.write_text(f"[BRIDGE_HANDOFF_ID={HND}]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
print(out, out.stat().st_size, "images", len(images), "sha", sha(out))
