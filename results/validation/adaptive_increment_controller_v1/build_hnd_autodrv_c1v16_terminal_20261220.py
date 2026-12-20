#!/usr/bin/env python3
"""Build C1 V16 terminal bridge handoff request."""
import hashlib, json, subprocess, sys
from pathlib import Path

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
HID = "HND-AUTODRV-C1V16-TERM-20261220-001"
TASK = "AUTODRV_C1_V16_TERMINAL_20261220"
EV = "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v16"
MODEL = "Command Code coordinator; free subagent stealth/crux-alpha:free (read-only audit)"
def sha(r): return hashlib.sha256((ROOT / r).read_bytes()).hexdigest().upper()
def url(c, r): return f"https://github.com/{REPO}/blob/{c}/{r}"
commit = sys.argv[1] if len(sys.argv) > 1 else subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
imgs = []
for p in sorted((ROOT / EV / "figures/cycle_mesh_damage").glob("*.png")):
    r = p.relative_to(ROOT).as_posix()
    imgs.append({"case_id": "CASE1", "case_dir": "case1_real_v16", "path": r,
                 "github_blob_url": url(commit, r), "sha256": sha(r),
                 "artifact_kind": "per_cycle_mesh_damage_composite" if "composite" in p.name else "per_cycle_mesh_damage",
                 "mesh_source_revision": f"case1_v8.json v1.9.0 / commit {commit[:12]}"})
req = {
 "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
 "correlation_id": HID, "task_id": TASK,
 "title": "C1 V16 1430649 terminal (8 accepted, c8 49.43% peak, c9 25.9% peak rejected -6.30% hold early stop h0)",
 "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
 "branch": "exp/autonomous-driver-v1", "commit_sha": commit, "model_used": MODEL,
 "research_contract": {
  "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1", "method": "METHOD_C",
  "operation": "method_c_complex_models_sequential",
  "numerical_uncertainty": "C1 V16 1430649 F/Exit0 01:26:19 mem 8.58GB: 8 accepted cycles, peak RF2 0.88275097 kN, c8 0.4363813 kN = 49.4342% peak (severance <=5% not reached), 0 healing; c9 h0 solved RF2 0.22871734 kN (25.91% peak) rejected RF2_HOLD_JUMP_-6.2962PCT, early stop h0. Active C4 V17 1430652 (2 accepted c3), C3 V7 MQ64 1430653 (1 accepted c2).",
  "expected_numerical_result": "Review C1 V16 terminal/cost/images and direct next C1 V17 fix; Master OPEN.",
  "indicator_type": "METHOD_C_COMBINED_DRIVER", "indicator_role": "METHOD_C_DRIVER", "causal_evidence_status": "MISSING"},
 "governance_status": {"model_used": MODEL,
  "active_jobs": ["1430652.mmaster02 (C4 V17, R shortq, 2 accepted, c3)", "1430653.mmaster02 (C3 V7 MQ64, R mediumq, 64GB/36h, 1 accepted, c2)"],
  "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak", "master_goal_status": "OPEN"},
 "terminal_results": {"1430649": {
  "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V16", "case": "case1", "queue": "shortq", "exit_status": 0,
  "walltime": "01:26:19", "cput": "01:23:39", "mem_kb": 8581872,
  "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 8, "rejected_attempts": 1,
  "peak_rf2_kN": 0.88275097, "last_accepted_rf2_kN": 0.4363813, "last_accepted_pct_peak": 49.4342,
  "cycle9_rf2_kN": 0.22871734, "cycle9_pct_peak": 25.91, "severance_threshold_kN": 0.0441375485,
  "max_elems_accepted": 9112, "d_healing_accepted": 0, "driver_version": "1.9.0", "config": "case1_v8.json",
  "cycle9": "u2 0.007496->0.007646; 12327 el; RF2_HOLD_JUMP_-6.2962PCT; early stop STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE after h0",
  "termination_reason": "STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE"}},
 "per_cycle_cost_table_c1_v16": [
  {"cycle": 1, "elems": 3778, "rf2_pct": 100.0}, {"cycle": 2, "elems": 4133, "rf2_pct": 100.0},
  {"cycle": 3, "elems": 4216, "rf2_pct": 100.0}, {"cycle": 4, "elems": 4248, "rf2_pct": 100.0},
  {"cycle": 5, "elems": 4295, "rf2_pct": 99.3983}, {"cycle": 6, "elems": 4555, "rf2_pct": 84.3076},
  {"cycle": 7, "elems": 6487, "rf2_pct": 67.1393}, {"cycle": 8, "elems": 9112, "rf2_pct": 49.4342},
  {"cycle": 9, "accepted": False, "elems": 12327, "note": "h0 rejected -6.2962% hold jump, early stop"}],
 "image_manifest": imgs,
 "evidence_urls": {
  "report": url(commit, "docs/validation/AUTONOMOUS_DRIVER_V1_C1_V16_TERMINAL_20261220.md"),
  "run_summary": url(commit, f"{EV}/run_summary.json"), "full_history": url(commit, f"{EV}/full_history.csv"),
  "harvest_audit": url(commit, f"{EV}/harvest_audit.json"), "cost_csv": url(commit, f"{EV}/cycle_cost_breakdown.csv")},
 "evidence_sha256": {"report": sha("docs/validation/AUTONOMOUS_DRIVER_V1_C1_V16_TERMINAL_20261220.md"),
  "run_summary": sha(f"{EV}/run_summary.json"), "full_history": sha(f"{EV}/full_history.csv"),
  "harvest_audit": sha(f"{EV}/harvest_audit.json"), "cost_csv": sha(f"{EV}/cycle_cost_breakdown.csv")},
 "requested_review": {
  "decision_type_B_scientific_acceptance": "Accept C1 V16 terminal evidence, cost table, images, and early-stop result.",
  "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
  "question": "Please review C1 V16 1430649 terminal: 8 accepted cycles, c8 49.43% peak, c9 h0 solved 25.91% peak but rejected -6.2962% hold jump, early stop. Direct next C1 V17 fix; Master OPEN."}}
body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
out = ROOT / "project_coordination/bridge_thesis_review" / f"{HID}.request-draft.txt"
out.write_text(body, encoding="utf-8")
print("WROTE", out, "chars", len(body), "images", len(imgs))
