#!/usr/bin/env python3
"""Build C1 V20 terminal bridge handoff request."""
import hashlib, json, subprocess, sys
from pathlib import Path
ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
HID = "HND-AUTODRV-C1V20-TERM-20261220-001"
TASK = "AUTODRV_C1_V20_TERMINAL_20261220"
EV = "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v20"
REPORT = "docs/validation/AUTONOMOUS_DRIVER_V1_C1_V20_TERMINAL_20261220.md"
MODEL = "Command Code coordinator (DeepSeek V4.1 Flash High); read-only audit subagent stealth/crux-alpha:free"
def sha(r): return hashlib.sha256((ROOT / r).read_bytes()).hexdigest().upper()
def url(c, r): return f"https://github.com/{REPO}/blob/{c}/{r}"
commit = sys.argv[1] if len(sys.argv) > 1 else subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
imgs = []
for p in sorted((ROOT / EV / "figures/cycle_mesh_damage").glob("*.png")):
    r = p.relative_to(ROOT).as_posix()
    imgs.append({"case_id": "CASE1", "case_dir": "case1_real_v20", "path": r,
                 "github_blob_url": url(commit, r), "sha256": sha(r),
                 "artifact_kind": "per_cycle_mesh_damage_composite" if "composite" in p.name else "per_cycle_mesh_damage",
                 "mesh_source_revision": f"case1_v12.json v2.2.0 / commit {commit[:12]}"})
req = {
 "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
 "correlation_id": HID, "task_id": TASK,
 "title": "C1 V20 1430751 terminal (13 accepted, c13 36.46% peak, c14 h0 10.24% peak hold -8.0416%, 0 healing; near severance)",
 "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
 "branch": "exp/autonomous-driver-v1", "commit_sha": commit, "model_used": MODEL,
 "research_contract": {
  "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1", "method": "METHOD_C",
  "operation": "method_c_complex_models_sequential",
  "numerical_uncertainty": "C1 V20 1430751 F/Exit0 01:35:21 mem 11.06GB: 13 accepted cycles, peak 0.88753303 kN; c13 0.32362511 kN = 36.4634% peak; c14 h0 solved 13638 elems, 0 healing, RF2 end 0.090888552 kN = 10.2406% peak (near <=5% severance), rejected RF2_HOLD_JUMP -8.0416% (E_EL -8.4531%, E_FR +3.6614%), early-stop after h0. C4 V20 1430749 running (8 accepted, c8 36.05% peak, 0 healing, cycle 9 running). C3 V8 1430711 queued mediumq.",
  "expected_numerical_result": "Review C1 V20 terminal and direct late-cycle hold fix (V21) to convert c14 10.24% peak into accepted/severance; Master OPEN.",
  "indicator_type": "METHOD_C_COMBINED_DRIVER", "indicator_role": "METHOD_C_DRIVER",
  "causal_evidence_status": "MISSING"},
 "governance_status": {"model_used": MODEL,
  "active_jobs": ["1430749.mmaster02 (C4 V20, R shortq, 8 accepted, c9 running)", "1430711.mmaster02 (C3 V8 MQ64, Q mediumq 64GB/36h)"],
  "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak", "master_goal_status": "OPEN"},
 "terminal_results": {"1430751": {
  "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V20", "case": "case1", "queue": "shortq", "exit_status": 0,
  "walltime": "01:35:21", "cput": "01:31:37", "mem_kb": 11058708,
  "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 13, "rejected_attempts": 1,
  "peak_rf2_kN": 0.88753303, "last_accepted_rf2_kN": 0.32362511, "last_accepted_pct_peak": 36.4634,
  "cycle14_rf2_kN": 0.090888552, "cycle14_pct_peak": 10.2406, "cycle14_elems": 13638,
  "rf2_hold_end_jump_pct": -8.0416, "e_el_hold_end_jump_pct": -8.4531, "e_fr_hold_end_jump_pct": 3.6614,
  "max_d_end": 1.0, "max_elems_accepted": 11059, "d_healing_accepted": 0, "h_healing_accepted": 0,
  "max_abs_rf2_hold_jump_pct_accepted": 4.935, "min_dd_last_cycles": 0.0,
  "driver_version": "2.2.0", "config": "case1_v12.json",
  "termination_reason": "STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE"}},
 "per_cycle_cost_table_c1_v20": [
  {"cycle": 0, "attempt": "coarse_donor", "elems": 2906, "solve_sec": 375.38, "total_sec": 391.18},
  {"cycle": 10, "elems": 4395, "rf2_pct": 87.0509, "solve_sec": 350.31, "total_sec": 373.84},
  {"cycle": 11, "elems": 6055, "rf2_pct": 71.1856, "solve_sec": 442.72, "total_sec": 474.60},
  {"cycle": 12, "elems": 8604, "rf2_pct": 52.4794, "solve_sec": 623.58, "total_sec": 668.30},
  {"cycle": 13, "elems": 11059, "rf2_pct": 36.4634, "solve_sec": 807.03, "total_sec": 866.71},
  {"cycle": 14, "accepted": False, "elems": 13638, "rf2_pct": 10.2406, "rf2_hold_jump_pct": -8.0416, "solve_sec": 922.15, "total_sec": 995.70}],
 "image_manifest": imgs,
 "evidence_urls": {
  "report": url(commit, REPORT), "run_summary": url(commit, f"{EV}/run_summary.json"),
  "full_history": url(commit, f"{EV}/full_history.csv"), "harvest_audit": url(commit, f"{EV}/harvest_audit.json"),
  "cost_csv": url(commit, f"{EV}/cycle_cost_breakdown.csv")},
 "evidence_sha256": {"report": sha(REPORT), "run_summary": sha(f"{EV}/run_summary.json"),
  "full_history": sha(f"{EV}/full_history.csv"), "harvest_audit": sha(f"{EV}/harvest_audit.json"),
  "cost_csv": sha(f"{EV}/cycle_cost_breakdown.csv")},
 "requested_review": {
  "decision_type_B_scientific_acceptance": "Accept C1 V20 terminal evidence, cost table, images, and near-severance c14 10.24% peak hold -8.04% finding.",
  "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
  "question": "C1 V20 1430751: 13 accepted cycles, c13 0.3236 kN = 36.46% peak; c14 h0 solved RF2 0.09089 kN = 10.24% peak with 0 healing but hold -8.0416% rejected; early-stop after h0. C4 V20 1430749 running 8 accepted (c7/c8 passed healing wall, c8 36.05% peak); C3 V8 1430711 queued. Please direct V21 late-cycle hold fix (e.g. late-cycle smaller advance/stronger settle or transfer hold stabilization) and whether to prepare C1 V21; Master OPEN."}}
out = ROOT / "project_coordination/bridge_thesis_review" / f"{HID}.request-draft.txt"
out.write_text("INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n", encoding="utf-8")
print("WROTE", out, "images", len(imgs))
