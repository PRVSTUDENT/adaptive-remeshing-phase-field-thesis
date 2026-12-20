#!/usr/bin/env python3
"""Build C4 V18 terminal bridge handoff request."""
import hashlib, json, subprocess, sys
from pathlib import Path
ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
HID = "HND-AUTODRV-C4V18-TERM-20261220-001"
TASK = "AUTODRV_C4_V18_TERMINAL_20261220"
EV = "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case4_real_v18"
REPORT = "docs/validation/AUTONOMOUS_DRIVER_V1_C4_V18_TERMINAL_20261220.md"
MODEL = "Command Code coordinator (DeepSeek V4.1 Flash High); read-only audit subagent stealth/crux-alpha:free"
def sha(r): return hashlib.sha256((ROOT / r).read_bytes()).hexdigest().upper()
def url(c, r): return f"https://github.com/{REPO}/blob/{c}/{r}"
commit = sys.argv[1] if len(sys.argv) > 1 else subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
imgs = []
for p in sorted((ROOT / EV / "figures/cycle_mesh_damage").glob("*.png")):
    r = p.relative_to(ROOT).as_posix()
    imgs.append({"case_id": "CASE4", "case_dir": "case4_real_v18", "path": r,
                 "github_blob_url": url(commit, r), "sha256": sha(r),
                 "artifact_kind": "per_cycle_mesh_damage",
                 "mesh_source_revision": f"case4_v10.json v2.0.0 / commit {commit[:12]}"})
req = {
 "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
 "correlation_id": HID, "task_id": TASK,
 "title": "C4 V18 1430705 regression terminal (0 accepted, c1 h0 hold -6.3724% and E_FR +114.44% from max-preserving H element-max floor)",
 "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
 "branch": "exp/autonomous-driver-v1", "commit_sha": commit, "model_used": MODEL,
 "research_contract": {
  "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1", "method": "METHOD_C",
  "operation": "method_c_complex_models_sequential",
   "numerical_uncertainty": "C4 V18 1430705 F/Exit0 00:30:54 mem 5.27GB: 0 accepted cycles, peak 0.74828066 kN (coarse donor); c1 h0 solved 4764 elems, 0 healing, 7/7 holes OK, path guard passed, rejected RF2_HOLD_JUMP -6.3724% with E_FR +114.4428%. Early-stop after h0. Regression vs V17 c1 -2.6395% accepted. C1 V18 1430710 has since terminated (see separate C1 V18 handoff); C3 V8 1430711 remains queued.",
  "expected_numerical_result": "Review C4 V18 regression and direct corrective V19 transfer/hold fix; Master OPEN.",
  "indicator_type": "METHOD_C_COMBINED_DRIVER", "indicator_role": "METHOD_C_DRIVER",
  "causal_evidence_status": "MISSING"},
 "governance_status": {"model_used": MODEL,
  "active_jobs": ["1430711.mmaster02 (C3 V8 MQ64, Q mediumq 64GB/36h)"],
  "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak", "master_goal_status": "OPEN"},
 "terminal_results": {"1430705": {
  "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V18", "case": "case4", "queue": "shortq", "exit_status": 0,
  "walltime": "00:30:54", "cput": "00:27:46", "mem_kb": 5273632, "eligible_time": "02:54:53",
  "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 0, "rejected_attempts": 1,
  "peak_rf2_kN": 0.74828066, "cycle1_rf2_end_kN": 0.71152482, "cycle1_pct_peak": 95.088,
  "rf2_transfer_inc1_jump_pct": -5.0046, "rf2_hold_end_jump_pct": -6.3724,
  "e_el_hold_end_jump_pct": -6.3656, "e_fr_hold_end_jump_pct": 114.4428,
  "max_d_before": 0.300068, "max_d_after_hold": 0.389303, "max_d_end": 0.411205,
  "cycle1_elems": 4764, "q4": 4070, "t3": 694, "n_nodes": 4660,
  "d_healing_count": 0, "h_healing_count": 0, "min_dd": -3.725290298461914e-09,
  "holes_untouched": True, "path_ahead_guard_passed": True,
  "driver_version": "2.0.0", "config": "case4_v10.json",
  "prepare_meta": {"transfer_max_preserving": True, "d_lb_floor": {"enabled": True, "raised_nodes": 0},
                   "damage_pin": {"enabled": False, "node_count": 0}},
  "termination_reason": "STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE"}},
 "per_cycle_cost_table_c4_v18": [
  {"cycle": 0, "attempt": "coarse_donor", "elems": 2566, "solve_sec": 1570.03, "total_sec": 1630.24},
  {"cycle": 1, "accepted": False, "elems": 4764, "rf2_hold_jump_pct": -6.3724, "solve_sec": 186.32, "total_sec": 218.76}],
 "image_manifest": imgs,
 "evidence_urls": {
  "report": url(commit, REPORT), "run_summary": url(commit, f"{EV}/run_summary.json"),
  "full_history": url(commit, f"{EV}/full_history.csv"), "harvest_audit": url(commit, f"{EV}/harvest_audit.json"),
  "cost_csv": url(commit, f"{EV}/cycle_cost_breakdown.csv"),
  "prepare_meta": url(commit, f"{EV}/attempts/cycle01_att01_h0/prepare_meta.json")},
 "evidence_sha256": {"report": sha(REPORT), "run_summary": sha(f"{EV}/run_summary.json"),
  "full_history": sha(f"{EV}/full_history.csv"), "harvest_audit": sha(f"{EV}/harvest_audit.json"),
  "cost_csv": sha(f"{EV}/cycle_cost_breakdown.csv"),
  "prepare_meta": sha(f"{EV}/attempts/cycle01_att01_h0/prepare_meta.json")},
 "requested_review": {
  "decision_type_B_scientific_acceptance": "Accept C4 V18 regression finding (max-preserving H element-max floor inflated E_FR +114% and broke hold); review corrective path.",
  "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
  "question": "C4 V18 1430705 regressed: c1 h0 hold -6.3724%, E_FR +114.4428%, transfer inc1 -5.0046%, max_d 0.300->0.389->0.411, 0 healing, 7/7 holes OK; max-preserving H was implemented as host-element max floor; d_lb floor raised 0 nodes. C1 V18 1430710 terminal (separate handoff); C3 V8 1430711 queued. Please direct corrective C4 V19 transfer/hold fix; Master OPEN."}}
out = ROOT / "project_coordination/bridge_thesis_review" / f"{HID}.request-draft.txt"
out.write_text("INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n", encoding="utf-8")
print("WROTE", out, "images", len(imgs))
