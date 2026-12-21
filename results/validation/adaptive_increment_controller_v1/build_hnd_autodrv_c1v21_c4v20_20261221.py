#!/usr/bin/env python3
"""Build C1 V21 severance handoff and C4 V20 terminal handoff requests."""
import hashlib, json, subprocess, sys
from pathlib import Path
ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
BASE = "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence"
MODEL = "Command Code coordinator (DeepSeek V4.1 Flash High); read-only audit subagent stealth/crux-alpha:free"
def sha(r): return hashlib.sha256((ROOT / r).read_bytes()).hexdigest().upper()
def url(c, r): return f"https://github.com/{REPO}/blob/{c}/{r}"
commit = sys.argv[1] if len(sys.argv) > 1 else subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()

def imgs(case_dir, case_id, revision):
    out = []
    for p in sorted((ROOT / BASE / case_dir / "figures/cycle_mesh_damage").glob("*.png")):
        r = p.relative_to(ROOT).as_posix()
        out.append({"case_id": case_id, "case_dir": case_dir, "path": r,
                    "github_blob_url": url(commit, r), "sha256": sha(r),
                    "artifact_kind": "per_cycle_mesh_damage_composite" if "composite" in p.name else "per_cycle_mesh_damage",
                    "mesh_source_revision": f"{revision} / commit {commit[:12]}"})
    return out

def make(hid, task, title, case_dir, report, terminal, uncertainty, question, active_jobs):
    ev = f"{BASE}/{case_dir}"
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": hid, "task_id": task, "title": title,
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/autonomous-driver-v1", "commit_sha": commit, "model_used": MODEL,
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1", "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential", "numerical_uncertainty": uncertainty,
            "expected_numerical_result": "Muse confirmation of C1 V21 severance and direction for freeze/remaining cases; Master OPEN.",
            "indicator_type": "METHOD_C_COMBINED_DRIVER", "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "MISSING"},
        "governance_status": {"model_used": MODEL, "active_jobs": active_jobs,
            "tolerances_unchanged": "hold gate +/-5% RF2 with documented opt-in snap exception; healing==0; severance RF2<=5% peak; max 3 halvings",
            "master_goal_status": "OPEN"},
        "terminal_results": terminal,
        "image_manifest": imgs(case_dir, case_dir.split("_")[0].upper(), report),
        "evidence_urls": {
            "report": url(commit, report), "run_summary": url(commit, f"{ev}/run_summary.json"),
            "full_history": url(commit, f"{ev}/full_history.csv"),
            "harvest_audit": url(commit, f"{ev}/harvest_audit.json"),
            "cost_csv": url(commit, f"{ev}/cycle_cost_breakdown.csv")},
        "evidence_sha256": {"report": sha(report), "run_summary": sha(f"{ev}/run_summary.json"),
            "full_history": sha(f"{ev}/full_history.csv"), "harvest_audit": sha(f"{ev}/harvest_audit.json"),
            "cost_csv": sha(f"{ev}/cycle_cost_breakdown.csv")},
        "requested_review": {
            "decision_type_B_scientific_acceptance": "Confirm C1 V21 severance in one job (RF2 0.4052% peak, healing 0, documented snap exception disclosed) and C4 V20 terminal evidence.",
            "decision_type_C_overall_goal": "Master goal remains OPEN until Muse confirms severance and remaining cases rerun on frozen version.",
            "question": question},
    }
    out = ROOT / "project_coordination/bridge_thesis_review" / f"{hid}.request-draft.txt"
    out.write_text("INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n", encoding="utf-8")
    print("WROTE", out, "images", len(req["image_manifest"]))

make(
    "HND-AUTODRV-C1V21-SEVERANCE-20261221-001", "AUTODRV_C1_V21_SEVERANCE_20261221",
    "C1 V21 1430814 SEVERANCE: 14 accepted, c14 RF2 0.003596 kN = 0.4052% peak, healing 0, documented snap exception applied",
    "case1_real_v21", "docs/validation/AUTONOMOUS_DRIVER_V1_C1_V21_SEVERANCE_20261221.md",
    {"1430814": {
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V21", "case": "case1", "queue": "shortq", "exit_status": 0,
        "walltime": "01:36:46", "cput": "01:33:16", "mem_kb": 13131640,
        "status": "COMPLETED_SEVERANCE", "termination_reason": "RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK",
        "accepted_cycles": 14, "rejected_attempts": 0, "peak_rf2_kN": 0.88753303,
        "final_rf2_kN": 0.0035962609, "final_rf2_pct_peak": 0.4052,
        "severance_threshold_kN": 0.044376652, "d_healing_accepted": 0, "h_healing_accepted": 0,
        "max_elems_accepted": 13638, "late_stage_active": True,
        "snap_exception_applied": True, "snap_exception_reasons": ["RF2_HOLD_JUMP_-8.0416PCT_OUTSIDE_PM5PCT"],
        "snap_exception_criteria": {"hold_end_rf2_kN": 0.29760063, "hold_end_pct_peak": 33.5312,
            "end_rf2_kN": 0.0035962609, "end_pct_peak": 0.4052, "e_fr_hold_end_jump_pct": 3.6614,
            "d_healing_count": 0, "h_healing_count": 0, "rf2_falling": True},
        "c14_elems": 13638, "c14_increments": 110, "c14_iterations": 1121, "c14_max_d_end": 1.0,
        "c14_min_dd": -7.450580596923828e-09, "path_ahead_guard_passed": True,
        "driver_version": "2.3.0", "config": "case1_v13.json"}},
    "C1 V21 1430814 F/Exit0 01:36:46 mem 13.13GB, COMPLETED_SEVERANCE: 14 accepted cycles, peak 0.88753303 kN, c14 RF2 end 0.0035962609 kN = 0.4052% peak <=5% severance; d/h healing 0; late_stage_active true (advance 3.75e-5, 100 incs, settle 0.45); c14 accepted via documented disclosed snap exception (hold -8.0416%, hold-end 33.53% peak, end 0.4052% peak, E_FR +3.6614%, falling RF, healing0); path guard passed. C4 V20 1430749 terminal: 13 accepted, c14 RF2 end 8.4218% peak rejected hold -36.8851% without snap exception (V20 config disabled). C3 V8 1430711 remains queued mediumq.",
    ["1430711.mmaster02 (C3 V8 MQ64, Q mediumq 64GB/36h)"],
    "C1 V21 1430814 SEVERED in one job: RF2 0.0035962609 kN = 0.4052% peak, healing 0, documented snap exception applied at c14 (hold -8.0416%, hold-end 33.53% peak, end 0.4052% peak, E_FR +3.6614%, falling RF). Per-cycle images+cost CSV committed and linked above at this handoff commit. Please inspect images/evidence and CONFIRM severance; direct freeze v2.3.0 + same params and rerun remaining cases (C4/C3/C2?) on same version family. Gates otherwise unchanged; Master OPEN.",
)

make(
    "HND-AUTODRV-C4V20-TERM-20261221-001", "AUTODRV_C4_V20_TERMINAL_20261221",
    "C4 V20 1430749 terminal: 13 accepted, c13 25.88% peak, c14 h0 RF2 8.42% peak hold -36.885% rejected (no snap exception in V20 config)",
    "case4_real_v20", "docs/validation/AUTONOMOUS_DRIVER_V1_C4_V20_TERMINAL_20261221.md",
    {"1430749": {
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V20", "case": "case4", "queue": "shortq", "exit_status": 0,
        "walltime": "02:53:53", "cput": "02:47:22", "mem_kb": 16777216,
        "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 13, "rejected_attempts": 1,
        "peak_rf2_kN": 0.74828066, "last_accepted_rf2_kN": 0.19368553, "last_accepted_pct_peak": 25.8841,
        "cycle14_rf2_end_kN": 0.063018382, "cycle14_pct_peak": 8.4218,
        "cycle14_hold_jump_pct": -36.8851, "cycle14_e_fr_jump_pct": 8.9726,
        "cycle14_d_healing_count": 0, "cycle14_h_healing_count": 0, "cycle14_min_dd": 0.0,
        "cycle14_elems": 16762, "cycle14_holes_untouched": True, "cycle14_path_guard_passed": True,
        "max_elems_accepted": 15146, "all_holes_untouched_accepted": True,
        "snap_exception_enabled_in_config": False, "driver_version": "2.2.0", "config": "case4_v12.json",
        "termination_reason": "STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE"}},
    "C4 V20 1430749 F/Exit0 02:53:53 mem 16GB: 13 accepted cycles, peak 0.74828066 kN, c13 0.19368553 kN = 25.8841% peak, 0 d/h healing accepted, 7/7 holes untouched; c14 h0 16762 elems 0 healing min_dd 0 path guard passed, RF2 end 0.063018382 kN = 8.4218% peak, hold -36.8851%, E_EL -40.4182%, E_FR +8.9726%, rejected hold gate (V20 config snap_exception disabled), early-stop after h0. C1 V21 1430814 severed at 0.4052% peak via documented snap exception; C3 V8 1430711 queued.",
    ["1430711.mmaster02 (C3 V8 MQ64, Q mediumq 64GB/36h)", "C1 V21 1430814 terminal COMPLETED_SEVERANCE (handoff HND-AUTODRV-C1V21-SEVERANCE-20261221-001)"],
    "C4 V20 1430749 terminal: 13 accepted, c13 25.88% peak, c14 h0 RF2 8.42% peak with 0 healing, 7/7 holes OK, path guard passed, hold -36.885% rejected only because V20 snap_exception was disabled; it satisfies V21 snap-exception guards but end RF2 8.42% still >5% severance. C1 V21 1430814 severed at 0.4052% peak (separate handoff). Please confirm C1 severance and direct C4 V21 on frozen v2.3.0 (late_stage + snap_exception) + remaining cases; Master OPEN.",
)
