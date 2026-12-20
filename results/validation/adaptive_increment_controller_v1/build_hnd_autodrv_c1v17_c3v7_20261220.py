#!/usr/bin/env python3
"""Build C1 V17 and C3 V7 terminal bridge handoff requests."""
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

def make(hid, task, title, case_dir, report, terminal, uncertainty, question, extra_evidence=None):
    ev = f"{BASE}/{case_dir}"
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": hid, "task_id": task, "title": title,
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/autonomous-driver-v1", "commit_sha": commit, "model_used": MODEL,
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1", "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": uncertainty,
            "expected_numerical_result": "Independent terminal evidence acceptance and next fix direction; Master OPEN.",
            "indicator_type": "METHOD_C_COMBINED_DRIVER", "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "MISSING"},
        "governance_status": {"model_used": MODEL,
            "active_jobs": ["1430705.mmaster02 (C4 V18, R shortq, v2.0.0 max-preserving d/H transfer + d_lb floor + healing early-stop)"],
            "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak",
            "master_goal_status": "OPEN"},
        "terminal_results": terminal,
        "image_manifest": imgs(case_dir, case_dir.split("_")[0].upper(), report),
        "evidence_urls": {
            "report": url(commit, report),
            "run_summary": url(commit, f"{ev}/run_summary.json"),
            "full_history": url(commit, f"{ev}/full_history.csv"),
            "harvest_audit": url(commit, f"{ev}/harvest_audit.json"),
            "cost_csv": url(commit, f"{ev}/cycle_cost_breakdown.csv"),
            **(extra_evidence or {}),
        },
        "evidence_sha256": {
            "report": sha(report), "run_summary": sha(f"{ev}/run_summary.json"),
            "full_history": sha(f"{ev}/full_history.csv"), "harvest_audit": sha(f"{ev}/harvest_audit.json"),
            "cost_csv": sha(f"{ev}/cycle_cost_breakdown.csv"),
        },
        "requested_review": {
            "decision_type_B_scientific_acceptance": f"Accept {title.split()[0]} terminal evidence, cost table, images, and healing finding.",
            "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
            "question": question},
    }
    out = ROOT / "project_coordination/bridge_thesis_review" / f"{hid}.request-draft.txt"
    out.write_text("INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n", encoding="utf-8")
    print("WROTE", out, "images", len(req["image_manifest"]))

make(
    "HND-AUTODRV-C1V17-TERM-20261220-001", "AUTODRV_C1_V17_TERMINAL_20261220",
    "C1 V17 1430701 terminal (9 accepted, peak 0.8875 kN 100%, c10 h0-h3 DAMAGE_HEALING_COUNT_2 min_dd -2.98e-8)",
    "case1_real_v17", "docs/validation/AUTONOMOUS_DRIVER_V1_C1_V17_TERMINAL_20261220.md",
    {"1430701": {
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V17", "case": "case1", "queue": "shortq", "exit_status": 0,
        "walltime": "01:05:09", "cput": "01:02:13", "mem_kb": 8160288,
        "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 9, "rejected_attempts": 4,
        "peak_rf2_kN": 0.88753271, "last_accepted_rf2_kN": 0.88753271, "last_accepted_pct_peak": 100.0,
        "cycle10_rf2_kN": 0.77253063, "cycle10_pct_peak": 87.0425, "max_elems_accepted": 4289,
        "d_healing_accepted": 0, "driver_version": "1.9.0", "config": "case1_v9.json",
        "cycle10": "h0-h3 solved on 4395-el mesh, hold jump -0.1002%, all DAMAGE_HEALING_COUNT_2 (min_dd -2.98e-8); h1/h3 also STEP2_U2_NON_MONOTONIC; terminal after 4 attempts",
        "termination_reason": "GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW"}},
    "C1 V17 1430701 F/Exit0 01:05:09 mem 8.16GB: 9 accepted cycles, peak RF2 0.88753271 kN (100% peak at c9), c10 h0-h3 solved ~0.770-0.773 kN (86.8-87.0% peak), hold -0.1002%, all DAMAGE_HEALING_COUNT_2 (min_dd -2.98e-8), h1/h3 STEP2_U2_NON_MONOTONIC; severance not reached. C4 V18 1430705 active with v2.0.0 healing fix; C3 V7 terminal handoff separate.",
    "Please review C1 V17 terminal and direct C1 V18 on v2.0.0 driver (max-preserving d/H transfer + d_lb floor + healing early-stop); Master OPEN.",
)

make(
    "HND-AUTODRV-C3V7-TERM-20261220-001", "AUTODRV_C3_V7_MQ64_TERMINAL_20261220",
    "C3 V7 MQ64 1430653 terminal (3 accepted, c3 3.7329 kN 85.22% peak, 3/3 holes OK, c4 -8.94% hold + healing 1/1/2/3)",
    "case3_real_v7_mq64", "docs/validation/AUTONOMOUS_DRIVER_V1_C3_V7_MQ64_TERMINAL_20261220.md",
    {"1430653": {
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V7_MQ64", "case": "case3", "queue": "mediumq", "exit_status": 0,
        "walltime": "02:19:06", "cput": "02:14:35", "mem_kb": 27152824,
        "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 3, "rejected_attempts": 4,
        "peak_rf2_kN": 4.3803378, "last_accepted_rf2_kN": 3.7328687, "last_accepted_pct_peak": 85.2187,
        "cycle4_rf2_kN": 2.7501846, "cycle4_pct_peak": 62.7848, "max_elems_accepted": 8751,
        "d_healing_accepted": 0, "all_holes_untouched_accepted": True, "driver_version": "1.9.0", "config": "case3_v4.json",
        "cycle4": "h0-h3 solved on 14662-el mesh, invariant hold -8.9380%, DAMAGE_HEALING_COUNT 1/1/2/3 (min_dd -5.96e-8); terminal after 4 attempts",
        "termination_reason": "GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW"}},
    "C3 V7 MQ64 1430653 F/Exit0 02:19:06 mem 27.15GB/64GB: 3 accepted cycles, peak RF2 4.3803378 kN, c3 3.7328687 kN = 85.2187% peak, 0 healing, 3/3 holes OK; c4 h0-h3 solved on 14662-el mesh, invariant -8.9380% hold jump, healing counts 1/1/2/3 (min_dd -5.96e-8, numerical roundoff); early-stop did not fire because healing count varied, 4 attempts ran.",
    "Please review C3 V7 terminal and direct C3 V8 MQ64 on v2.0.0 driver (max-preserving d/H transfer + d_lb floor + healing early-stop); Master OPEN.",
)
