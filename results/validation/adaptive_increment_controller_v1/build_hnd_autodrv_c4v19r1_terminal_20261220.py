#!/usr/bin/env python3
"""Build C4 V19R1 terminal bridge handoff request."""
import hashlib, json, subprocess, sys
from pathlib import Path
ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
HID = "HND-AUTODRV-C4V19R1-TERM-20261220-001"
TASK = "AUTODRV_C4_V19R1_TERMINAL_20261220"
EV = "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case4_real_v19r1"
REPORT = "docs/validation/AUTONOMOUS_DRIVER_V1_C4_V19R1_TERMINAL_20261220.md"
MODEL = "Command Code coordinator (DeepSeek V4.1 Flash High); read-only audit subagent stealth/crux-alpha:free"
def sha(r): return hashlib.sha256((ROOT / r).read_bytes()).hexdigest().upper()
def url(c, r): return f"https://github.com/{REPO}/blob/{c}/{r}"
commit = sys.argv[1] if len(sys.argv) > 1 else subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
imgs = []
for p in sorted((ROOT / EV / "figures/cycle_mesh_damage").glob("*.png")):
    r = p.relative_to(ROOT).as_posix()
    imgs.append({"case_id": "CASE4", "case_dir": "case4_real_v19r1", "path": r,
                 "github_blob_url": url(commit, r), "sha256": sha(r),
                 "artifact_kind": "per_cycle_mesh_damage",
                 "mesh_source_revision": f"case4_v11.json v2.1.0 / commit {commit[:12]}"})
req = {
 "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
 "correlation_id": HID, "task_id": TASK,
 "title": "C4 V19R1 1430736 terminal (0 accepted, c1 hold -5.9071% by 0.91pp; E_FR +104.48%; H-floor fix removed but d max-preserving still inflates)",
 "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
 "branch": "exp/autonomous-driver-v1", "commit_sha": commit, "model_used": MODEL,
 "research_contract": {
  "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1", "method": "METHOD_C",
  "operation": "method_c_complex_models_sequential",
  "numerical_uncertainty": "C4 V19R1 1430736 F/Exit0 00:26:40 mem 5.59GB: 0 accepted, peak 0.74828066 kN; c1 h0 4764 elems, 0 healing, 7/7 holes OK, path guard passed, rejected RF2_HOLD_JUMP -5.9071% (breach by 0.9071pp), E_FR +104.4819%, max_d_after_hold 0.38384, d_lb_floor raised 0. V17 c1 was -2.6395% / E_FR +18.64% (plain d); V18 c1 -6.3724% / E_FR +114.44%. C1 V19R1 1430737 running (9 accepted, c9 92.54% peak); C3 V8 1430711 queued.",
  "expected_numerical_result": "Review C4 V19R1 residual hold regression and direct V20 fix (revert nodal d max-preserving, keep d_lb floor + H interpolation cap); Master OPEN.",
  "indicator_type": "METHOD_C_COMBINED_DRIVER", "indicator_role": "METHOD_C_DRIVER",
  "causal_evidence_status": "MISSING"},
 "governance_status": {"model_used": MODEL,
  "active_jobs": ["1430737.mmaster02 (C1 V19R1, R shortq, 9 accepted)", "1430711.mmaster02 (C3 V8 MQ64, Q mediumq 64GB/36h)"],
  "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak", "master_goal_status": "OPEN"},
 "terminal_results": {"1430736": {
  "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V19R1", "case": "case4", "queue": "shortq", "exit_status": 0,
  "walltime": "00:26:40", "cput": "00:24:09", "mem_kb": 5590984,
  "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 0, "rejected_attempts": 1,
  "peak_rf2_kN": 0.74828066, "cycle1_rf2_end_kN": 0.71512641, "cycle1_pct_peak": 95.5693,
  "rf2_transfer_inc1_jump_pct": -5.0104, "rf2_hold_end_jump_pct": -5.9071,
  "e_el_hold_end_jump_pct": -5.9064, "e_fr_hold_end_jump_pct": 104.4819,
  "max_d_before": 0.300068, "max_d_after_hold": 0.383840, "max_d_end": 0.405956,
  "cycle1_elems": 4764, "q4": 4070, "t3": 694, "n_nodes": 4660,
  "d_healing_count": 0, "h_healing_count": 0, "min_dd": -4.656612873077393e-10,
  "holes_untouched": True, "path_ahead_guard_passed": True,
  "driver_version": "2.1.0", "config": "case4_v11.json",
  "prepare_meta": {"transfer_max_preserving": True, "d_lb_floor": {"enabled": True, "raised_nodes": 0},
                   "damage_pin": {"enabled": False, "node_count": 0},
                   "h_transfer_policy": "donor_local_interpolation_cap"},
  "termination_reason": "STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE"}},
 "comparison": {
  "C4_V17_c1": {"hold_pct": -2.6395, "transfer_inc1_pct": -1.5363, "e_fr_pct": 18.6351, "max_d_after_hold": 0.362438, "accepted": True},
  "C4_V18_c1": {"hold_pct": -6.3724, "transfer_inc1_pct": -5.0046, "e_fr_pct": 114.4428, "max_d_after_hold": 0.389303, "accepted": False},
  "C4_V19R1_c1": {"hold_pct": -5.9071, "transfer_inc1_pct": -5.0104, "e_fr_pct": 104.4819, "max_d_after_hold": 0.383840, "accepted": False}},
 "per_cycle_cost_table_c4_v19r1": [
  {"cycle": 0, "attempt": "coarse_donor", "elems": 2566, "solve_sec": 1363.81, "total_sec": 1414.36},
  {"cycle": 1, "accepted": False, "elems": 4764, "rf2_hold_jump_pct": -5.9071, "solve_sec": 153.88, "total_sec": 181.56}],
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
  "decision_type_B_scientific_acceptance": "Accept C4 V19R1 residual regression finding (hold -5.9071%, E_FR +104.48%; H floor removal insufficient, d max-preserving remains likely cause).",
  "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
  "question": "C4 V19R1 1430736: c1 h0 hold -5.9071% (0.91pp outside), transfer inc1 -5.0104%, E_FR +104.48%, max_d_after_hold 0.38384, 0 healing, 7/7 holes OK. Proposed V20: revert nodal d max-preserving to plain donor interpolation, keep d_lb := max(d_lb, d_transferred) floor (healing impossible by construction), keep H interpolation cap and 12-decimal u2/early-stop; test E_fr proxy vs donor and submit once. Please decide; Master OPEN."}}
out = ROOT / "project_coordination/bridge_thesis_review" / f"{HID}.request-draft.txt"
out.write_text("INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n", encoding="utf-8")
print("WROTE", out, "images", len(imgs))
