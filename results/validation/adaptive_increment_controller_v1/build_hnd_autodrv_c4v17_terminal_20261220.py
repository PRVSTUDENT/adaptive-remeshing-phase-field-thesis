#!/usr/bin/env python3
"""Build C4 V17 terminal bridge handoff request."""
import hashlib, json, subprocess, sys
from pathlib import Path
ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
HID = "HND-AUTODRV-C4V17-TERM-20261220-001"
TASK = "AUTODRV_C4_V17_TERMINAL_20261220"
EV = "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case4_real_v17"
MODEL = "Command Code coordinator (DeepSeek V4.1 Flash High); read-only audit subagent stealth/crux-alpha:free"
def sha(r): return hashlib.sha256((ROOT / r).read_bytes()).hexdigest().upper()
def url(c, r): return f"https://github.com/{REPO}/blob/{c}/{r}"
commit = sys.argv[1] if len(sys.argv) > 1 else subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
imgs = []
for p in sorted((ROOT / EV / "figures/cycle_mesh_damage").glob("*.png")):
    r = p.relative_to(ROOT).as_posix()
    imgs.append({"case_id": "CASE4", "case_dir": "case4_real_v17", "path": r,
                 "github_blob_url": url(commit, r), "sha256": sha(r),
                 "artifact_kind": "per_cycle_mesh_damage_composite" if "composite" in p.name else "per_cycle_mesh_damage",
                 "mesh_source_revision": f"case4_v9.json v1.9.0 / commit {commit[:12]}"})
req = {
 "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
 "correlation_id": HID, "task_id": TASK,
 "title": "C4 V17 1430652 terminal (6 accepted, c6 35.21% peak, c7 invariant DAMAGE_HEALING_COUNT_1 after h0-h3)",
 "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
 "branch": "exp/autonomous-driver-v1", "commit_sha": commit, "model_used": MODEL,
 "research_contract": {
  "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1", "method": "METHOD_C",
  "operation": "method_c_complex_models_sequential",
  "numerical_uncertainty": "C4 V17 1430652 F/Exit0 02:21:35 mem 15.92GB: 6 accepted cycles, peak RF2 0.74828066 kN, c6 0.26345229 kN = 35.2077% peak (severance <=5% not reached), 0 healing accepted, 7/7 holes untouched; c7 h0-h3 all solved on identical 13715-el mesh, hold jump -0.0412%, all rejected DAMAGE_HEALING_COUNT_1. Active C1 V17 1430701 (9 accepted, c10 h3) and C3 V7 MQ64 1430653 (3 accepted, c4 h2).",
  "expected_numerical_result": "Review C4 V17 terminal/cost/images and direct next C4 V18 fix for invariant damage-healing gate; Master OPEN.",
  "indicator_type": "METHOD_C_COMBINED_DRIVER", "indicator_role": "METHOD_C_DRIVER", "causal_evidence_status": "MISSING"},
 "governance_status": {"model_used": MODEL,
  "active_jobs": ["1430701.mmaster02 (C1 V17, R shortq, 9 accepted, c10)", "1430653.mmaster02 (C3 V7 MQ64, R mediumq, 64GB/36h, 3 accepted, c4)"],
  "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak", "master_goal_status": "OPEN"},
 "terminal_results": {"1430652": {
  "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V17", "case": "case4", "queue": "shortq", "exit_status": 0,
  "walltime": "02:21:35", "cput": "02:15:41", "mem_kb": 15921304,
  "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 6, "rejected_attempts": 4,
  "peak_rf2_kN": 0.74828066, "last_accepted_rf2_kN": 0.26345229, "last_accepted_pct_peak": 35.2077,
  "cycle7_rf2_kN": 0.2638655, "cycle7_pct_peak": 35.2629, "severance_threshold_kN": 0.037414033,
  "max_elems_accepted": 13107, "cycle7_elems": 13715, "d_healing_accepted": 0,
  "all_holes_untouched_accepted": True, "driver_version": "1.9.0", "config": "case4_v9.json",
  "cycle7": "h0-h3 identical mesh/hold jump -0.0412%, all DAMAGE_HEALING_COUNT_1; final RF2 0.2638655 kN; terminal after 4 attempts",
  "termination_reason": "GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW"}},
 "per_cycle_cost_table_c4_v17": [
  {"cycle": 0, "attempt": "coarse_donor", "elems": 2566, "solve_sec": 1859.63, "total_sec": 1928.31},
  {"cycle": 1, "elems": 4764, "rf2_pct": 98.5621, "solve_sec": 389.88, "total_sec": 426.72},
  {"cycle": 2, "elems": 6938, "rf2_pct": 67.6725, "solve_sec": 680.38, "total_sec": 722.81},
  {"cycle": 3, "elems": 9749, "rf2_pct": 49.8067, "solve_sec": 641.06, "total_sec": 695.71},
  {"cycle": 4, "elems": 11553, "rf2_pct": 50.153, "solve_sec": 617.24, "total_sec": 679.73},
  {"cycle": 5, "elems": 12583, "rf2_pct": 50.5674, "solve_sec": 633.27, "total_sec": 702.48},
  {"cycle": 6, "elems": 13107, "rf2_pct": 35.2077, "solve_sec": 743.79, "total_sec": 813.03},
  {"cycle": 7, "accepted": False, "elems": 13715, "note": "h0-h3 rejected DAMAGE_HEALING_COUNT_1; solve 623.15/555.91/573.57/482.31 s"}],
 "image_manifest": imgs,
 "evidence_urls": {
  "report": url(commit, "docs/validation/AUTONOMOUS_DRIVER_V1_C4_V17_TERMINAL_20261220.md"),
  "run_summary": url(commit, f"{EV}/run_summary.json"), "full_history": url(commit, f"{EV}/full_history.csv"),
  "harvest_audit": url(commit, f"{EV}/harvest_audit.json"), "cost_csv": url(commit, f"{EV}/cycle_cost_breakdown.csv")},
 "evidence_sha256": {"report": sha("docs/validation/AUTONOMOUS_DRIVER_V1_C4_V17_TERMINAL_20261220.md"),
  "run_summary": sha(f"{EV}/run_summary.json"), "full_history": sha(f"{EV}/full_history.csv"),
  "harvest_audit": sha(f"{EV}/harvest_audit.json"), "cost_csv": sha(f"{EV}/cycle_cost_breakdown.csv")},
 "requested_review": {
  "decision_type_B_scientific_acceptance": "Accept C4 V17 terminal evidence, cost table, images, and invariant healing finding.",
  "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
  "question": "Please review C4 V17 1430652 terminal: 6 accepted cycles, c6 35.21% peak, c7 h0-h3 identical -0.0412% hold jump but DAMAGE_HEALING_COUNT_1, terminal after 4 attempts. Direct next C4 V18 fix; Master OPEN."}}
out = ROOT / "project_coordination/bridge_thesis_review" / f"{HID}.request-draft.txt"
out.write_text("INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n", encoding="utf-8")
print("WROTE", out, "images", len(imgs))
