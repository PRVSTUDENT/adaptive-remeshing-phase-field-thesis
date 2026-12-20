#!/usr/bin/env python3
"""Build C1 V19R1 terminal bridge handoff request."""
import hashlib, json, subprocess, sys
from pathlib import Path
ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
HID = "HND-AUTODRV-C1V19R1-TERM-20261220-001"
TASK = "AUTODRV_C1_V19R1_TERMINAL_20261220"
EV = "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v19r1"
REPORT = "docs/validation/AUTONOMOUS_DRIVER_V1_C1_V19R1_TERMINAL_20261220.md"
MODEL = "Command Code coordinator (DeepSeek V4.1 Flash High); read-only audit subagent stealth/crux-alpha:free"
def sha(r): return hashlib.sha256((ROOT / r).read_bytes()).hexdigest().upper()
def url(c, r): return f"https://github.com/{REPO}/blob/{c}/{r}"
commit = sys.argv[1] if len(sys.argv) > 1 else subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
imgs = []
for p in sorted((ROOT / EV / "figures/cycle_mesh_damage").glob("*.png")):
    r = p.relative_to(ROOT).as_posix()
    imgs.append({"case_id": "CASE1", "case_dir": "case1_real_v19r1", "path": r,
                 "github_blob_url": url(commit, r), "sha256": sha(r),
                 "artifact_kind": "per_cycle_mesh_damage_composite" if "composite" in p.name else "per_cycle_mesh_damage",
                 "mesh_source_revision": f"case1_v11.json v2.1.0 / commit {commit[:12]}"})
req = {
 "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
 "correlation_id": HID, "task_id": TASK,
 "title": "C1 V19R1 1430737 terminal (10 accepted, c10 73.87% peak, c11 h0 hold -7.3744% E_FR +26.42%, 0 healing)",
 "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
 "branch": "exp/autonomous-driver-v1", "commit_sha": commit, "model_used": MODEL,
 "research_contract": {
  "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1", "method": "METHOD_C",
  "operation": "method_c_complex_models_sequential",
  "numerical_uncertainty": "C1 V19R1 1430737 F/Exit0 00:55:41 mem 10.04GB: 10 accepted cycles, peak 0.84927277 kN; c10 0.6273599 kN = 73.8702% peak; c11 h0 solved 14334 elems, 0 healing, rejected RF2_HOLD_JUMP -7.3744% (E_FR +26.4172%), RF2 end 0.47389828 kN = 55.80% peak; early-stop after h0. Progress from C1 V18 9 accepted c10 hold -6.02%; c11 still hold breach with d max-preserving. C4 V20 1430749 submitted (v2.2.0 plain d); queued shortq. C3 V8 1430711 queued mediumq.",
  "expected_numerical_result": "Review C1 V19R1 terminal and direct C1 V20 on v2.2.0 (plain donor d interpolation + d_lb floor + H cap); Master OPEN.",
  "indicator_type": "METHOD_C_COMBINED_DRIVER", "indicator_role": "METHOD_C_DRIVER",
  "causal_evidence_status": "MISSING"},
 "governance_status": {"model_used": MODEL,
  "active_jobs": ["1430749.mmaster02 (C4 V20, Q shortq)", "1430711.mmaster02 (C3 V8 MQ64, Q mediumq 64GB/36h)"],
  "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak", "master_goal_status": "OPEN"},
 "terminal_results": {"1430737": {
  "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V19R1", "case": "case1", "queue": "shortq", "exit_status": 0,
  "walltime": "00:55:41", "cput": "00:52:51", "mem_kb": 10035824,
  "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 10, "rejected_attempts": 1,
  "peak_rf2_kN": 0.84927277, "last_accepted_rf2_kN": 0.6273599, "last_accepted_pct_peak": 73.8702,
  "cycle11_rf2_kN": 0.47389828, "cycle11_pct_peak": 55.8005, "cycle11_elems": 14334,
  "rf2_hold_end_jump_pct": -7.3744, "e_fr_hold_end_jump_pct": 26.4172, "max_d_end": 1.0,
  "max_elems_accepted": 10748, "d_healing_accepted": 0, "h_healing_accepted": 0,
  "max_abs_rf2_hold_jump_pct_accepted": 3.0082,
  "driver_version": "2.1.0", "config": "case1_v11.json",
  "termination_reason": "STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE"}},
 "per_cycle_cost_table_c1_v19r1": [
  {"cycle": 0, "attempt": "coarse_donor", "elems": 2906, "solve_sec": 328.73, "total_sec": 342.94},
  {"cycle": 1, "elems": 3778, "rf2_pct": 99.6042, "solve_sec": 108.36, "total_sec": 130.64},
  {"cycle": 2, "elems": 4211, "rf2_pct": 99.8986, "solve_sec": 106.15, "total_sec": 128.56},
  {"cycle": 3, "elems": 4441, "rf2_pct": 100.0, "solve_sec": 118.67, "total_sec": 141.40},
  {"cycle": 4, "elems": 4829, "rf2_pct": 100.0, "solve_sec": 131.74, "total_sec": 154.77},
  {"cycle": 5, "elems": 5447, "rf2_pct": 100.0, "solve_sec": 130.84, "total_sec": 155.54},
  {"cycle": 6, "elems": 6097, "rf2_pct": 100.0, "solve_sec": 148.82, "total_sec": 174.53},
  {"cycle": 7, "elems": 6654, "rf2_pct": 100.0, "solve_sec": 158.34, "total_sec": 185.27},
  {"cycle": 8, "elems": 7392, "rf2_pct": 100.0, "solve_sec": 170.71, "total_sec": 198.87},
  {"cycle": 9, "elems": 8378, "rf2_pct": 92.5382, "solve_sec": 332.09, "total_sec": 362.30},
  {"cycle": 10, "elems": 10748, "rf2_pct": 73.8702, "solve_sec": 575.41, "total_sec": 615.25},
  {"cycle": 11, "accepted": False, "elems": 14334, "rf2_hold_jump_pct": -7.3744, "solve_sec": 689.85, "total_sec": 746.27}],
 "image_manifest": imgs,
 "evidence_urls": {
  "report": url(commit, REPORT), "run_summary": url(commit, f"{EV}/run_summary.json"),
  "full_history": url(commit, f"{EV}/full_history.csv"), "harvest_audit": url(commit, f"{EV}/harvest_audit.json"),
  "cost_csv": url(commit, f"{EV}/cycle_cost_breakdown.csv")},
 "evidence_sha256": {"report": sha(REPORT), "run_summary": sha(f"{EV}/run_summary.json"),
  "full_history": sha(f"{EV}/full_history.csv"), "harvest_audit": sha(f"{EV}/harvest_audit.json"),
  "cost_csv": sha(f"{EV}/cycle_cost_breakdown.csv")},
 "requested_review": {
  "decision_type_B_scientific_acceptance": "Accept C1 V19R1 terminal evidence, cost table, images, and hold -7.37% at c11 finding.",
  "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
  "question": "C1 V19R1 1430737: 10 accepted cycles, c10 0.62736 kN = 73.87% peak, c11 h0 hold -7.3744% E_FR +26.42%, 0 healing, early stop. C4 V20 1430749 submitted (v2.2.0 plain d interpolation + d_lb floor + H cap); C3 V8 1430711 queued. Please direct C1 V20 on v2.2.0 and confirm whether C4/C1 V20 family is next; Master OPEN."}}
out = ROOT / "project_coordination/bridge_thesis_review" / f"{HID}.request-draft.txt"
out.write_text("INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n", encoding="utf-8")
print("WROTE", out, "images", len(imgs))
