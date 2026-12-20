#!/usr/bin/env python3
"""Build C1 V18 terminal bridge handoff request."""
import hashlib, json, subprocess, sys
from pathlib import Path
ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
HID = "HND-AUTODRV-C1V18-TERM-20261220-001"
TASK = "AUTODRV_C1_V18_TERMINAL_20261220"
EV = "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v18"
REPORT = "docs/validation/AUTONOMOUS_DRIVER_V1_C1_V18_TERMINAL_20261220.md"
MODEL = "Command Code coordinator/supervisor session (reported coordinator model: DeepSeek V4.1 Flash High; Agent 4 lane-2 takeover writer); read-only audit subagent stealth/crux-alpha:free"
def sha(r): return hashlib.sha256((ROOT / r).read_bytes()).hexdigest().upper()
def url(c, r): return f"https://github.com/{REPO}/blob/{c}/{r}"
commit = sys.argv[1] if len(sys.argv) > 1 else subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
imgs = []
for p in sorted((ROOT / EV / "figures/cycle_mesh_damage").glob("*.png")):
    r = p.relative_to(ROOT).as_posix()
    imgs.append({"case_id": "CASE1", "case_dir": "case1_real_v18", "path": r,
                 "github_blob_url": url(commit, r), "sha256": sha(r),
                 "artifact_kind": "per_cycle_mesh_damage_composite" if "composite" in p.name else "per_cycle_mesh_damage",
                 "mesh_source_revision": f"case1_v10.json v2.0.0 / commit {commit[:12]}"})
cost = [
 {"cycle": 0, "attempt": "coarse_donor", "elems": 2906, "solve_sec": 396.08, "total_sec": 412.15},
 {"cycle": 1, "accepted": True, "elems": 3778, "rf2_hold_jump_pct": -1.6602, "solve_sec": 161.81, "total_sec": 187.83},
 {"cycle": 2, "accepted": True, "elems": 4147, "rf2_hold_jump_pct": -0.9246, "solve_sec": 154.79, "total_sec": 181.03},
 {"cycle": 3, "accepted": True, "elems": 4394, "rf2_hold_jump_pct": -0.6136, "solve_sec": 148.32, "total_sec": 174.83},
 {"cycle": 4, "accepted": True, "elems": 4859, "rf2_hold_jump_pct": -0.5839, "solve_sec": 154.95, "total_sec": 182.69},
 {"cycle": 5, "accepted": True, "elems": 5427, "rf2_hold_jump_pct": -0.5861, "solve_sec": 187.81, "total_sec": 216.86},
 {"cycle": 6, "accepted": True, "elems": 6134, "rf2_hold_jump_pct": -0.6221, "solve_sec": 201.56, "total_sec": 232.71},
 {"cycle": 7, "accepted": True, "elems": 6758, "rf2_hold_jump_pct": -0.7255, "solve_sec": 210.72, "total_sec": 242.04},
 {"cycle": 8, "accepted": True, "elems": 7716, "rf2_hold_jump_pct": -1.2901, "solve_sec": 423.93, "total_sec": 454.66},
 {"cycle": 9, "accepted": True, "elems": 9885, "rf2_hold_jump_pct": -4.182, "solve_sec": 534.61, "total_sec": 574.09},
 {"cycle": 10, "accepted": False, "elems": 13193, "rf2_hold_jump_pct": -6.0175, "solve_sec": 564.91, "total_sec": 617.19},
]
req = {
 "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
 "correlation_id": HID, "task_id": TASK,
 "title": "C1 V18 1430710 terminal (9 accepted, peak 0.8370 kN, c9 0.5960 kN 71.20% peak; c10 h0 hold -6.0175% rejected)",
 "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
 "branch": "exp/autonomous-driver-v1", "commit_sha": commit, "model_used": MODEL,
 "research_contract": {
  "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1", "method": "METHOD_C",
  "operation": "method_c_complex_models_sequential",
  "numerical_uncertainty": "C1 V18 1430710 F/Exit0 00:58:01 mem 8.36GB: 9 accepted cycles, peak 0.83702933 kN, c9 0.59599419 kN = 71.2035% peak, 0 healing, path guard passed; c10 h0 solved 13193 elems, RF2 0.46653417 kN (55.7369% peak), hold jump -6.0175%, e_fr +24.8176%, rejected RF2_HOLD_JUMP_-6.0175PCT_OUTSIDE_PM5PCT, early stop; severance not reached (threshold 0.041851467 kN). C4 V18 1430705 terminal (0 accepted, c1 h0 -6.3724%, E_FR +114.44% from max-preserving H element-max floor); C3 V8 MQ64 1430711 queued.",
  "expected_numerical_result": "Review C1 V18 terminal (V18 v2.0.0), cost table, per-cycle images, and healing finding; direct next fix; Master OPEN.",
  "indicator_type": "METHOD_C_COMBINED_DRIVER", "indicator_role": "METHOD_C_DRIVER",
  "causal_evidence_status": "MISSING"},
 "governance_status": {"model_used": MODEL,
  "active_jobs": ["1430711.mmaster02 (C3 V8 MQ64, Q mediumq 64GB/36h)"],
  "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak", "master_goal_status": "OPEN"},
 "terminal_results": {"1430710": {
  "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V18", "case": "case1", "queue": "shortq", "exit_status": 0,
  "walltime": "00:58:01", "cput": "00:54:57", "mem_kb": 8364572, "eligible_time": "02:28:37",
  "ctime": "2026-12-20 15:52:13", "stime": "2026-12-20 18:20:48", "mtime": "2026-12-20 19:18:57",
  "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 9, "rejected_attempts": 1,
  "peak_rf2_kN": 0.83702933, "last_accepted_rf2_kN": 0.59599419, "last_accepted_pct_peak": 71.2035,
  "severance_threshold_kN": 0.041851467, "severance_reached": False,
  "cycle10_rf2_kN": 0.46653417, "cycle10_pct_peak": 55.7369, "cycle10_hold_jump_pct": -6.0175,
  "cycle10_e_fr_jump_pct": 24.8176, "cycle10_elems": 13193, "max_elems_accepted": 9885,
  "d_healing_accepted": 0, "h_healing_accepted": 0, "hanging_ties_max": 0,
  "holes_detected": 0, "driver_version": "2.0.0", "config": "case1_v10.json",
  "prepare_meta": {"transfer_max_preserving": True, "d_lb_floor": {"enabled": True, "raised_nodes": 0},
                   "damage_pin": {"enabled": True, "node_count": 219}, "donor_h_guard_passed": True},
  "termination_reason": "STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE"}},
 "per_cycle_cost_table_c1_v18": cost,
 "image_manifest": imgs,
 "evidence_urls": {
  "report": url(commit, REPORT), "run_summary": url(commit, f"{EV}/run_summary.json"),
  "full_history": url(commit, f"{EV}/full_history.csv"), "harvest_audit": url(commit, f"{EV}/harvest_audit.json"),
  "cost_csv": url(commit, f"{EV}/cycle_cost_breakdown.csv"),
  "prepare_meta": url(commit, f"{EV}/attempts/cycle10_att01_h0/prepare_meta.json")},
 "evidence_sha256": {"report": sha(REPORT), "run_summary": sha(f"{EV}/run_summary.json"),
  "full_history": sha(f"{EV}/full_history.csv"), "harvest_audit": sha(f"{EV}/harvest_audit.json"),
  "cost_csv": sha(f"{EV}/cycle_cost_breakdown.csv"),
  "prepare_meta": sha(f"{EV}/attempts/cycle10_att01_h0/prepare_meta.json")},
 "requested_review": {
  "decision_type_B_scientific_acceptance": "Accept C1 V18 terminal evidence, cost table, images, and healing finding.",
  "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
  "question": "C1 V18 1430710: 9 accepted cycles on v2.0.0 (peak 0.83702933 kN; c9 0.59599419 kN = 71.2035% peak; hold jumps -0.5839% to -4.182%; 0 healing; path guard passed); c10 h0 13193 elems solved RF2 0.46653417 kN (55.7369% peak), hold -6.0175%, E_FR +24.8176%, rejected RF2_HOLD_JUMP; early stop; severance not reached. C4 V18 1430705 was STOPPED_PHYSICAL_SNAP_EVENT 0 accepted (c1 h0 hold -6.3724%, E_FR +114.44% from max-preserving H element-max floor); C3 V8 MQ64 1430711 queued. Please review and direct next fix; Master OPEN."}
}
out = ROOT / "project_coordination/bridge_thesis_review" / f"{HID}.request-draft.txt"
out.write_text("INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=2) + "\n", encoding="utf-8")
print("WROTE", out, "images", len(imgs))
