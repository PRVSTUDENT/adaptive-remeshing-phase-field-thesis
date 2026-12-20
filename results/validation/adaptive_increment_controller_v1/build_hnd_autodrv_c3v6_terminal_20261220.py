#!/usr/bin/env python3
"""Build C3 V6 MQ64 terminal bridge handoff request."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
HID = "HND-AUTODRV-C3V6-TERM-20261220-001"
TASK = "AUTODRV_C3_V6_MQ64_TERMINAL_20261220"
BASE = "results/validation/adaptive_increment_controller_v1"
EV = f"{BASE}/autonomous_driver_v1_evidence/case3_real_v6_mq64"
MODEL = "Command Code coordinator; free subagent stealth/crux-alpha:free (read-only audit)"


def sha(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().upper()


def url(commit: str, rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{commit}/{rel}"


def main() -> int:
    commit = sys.argv[1] if len(sys.argv) > 1 else subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    pkg_manifest = "models/pandey_kumar_mode1/336_autonomous_driver_v1/P3_case3_singlejob_v6_mediumq64_entryq/M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V6_MQ64_MANIFEST.json"
    imgs = []
    for p in sorted((ROOT / EV / "figures/cycle_mesh_damage").glob("*.png")):
        rel = p.relative_to(ROOT).as_posix()
        imgs.append({
            "case_id": "CASE3", "case_dir": "case3_real_v6_mq64", "path": rel,
            "github_blob_url": url(commit, rel), "sha256": sha(rel),
            "artifact_kind": "per_cycle_mesh_damage_composite" if "composite" in p.name else "per_cycle_mesh_damage",
            "mesh_source_revision": f"{pkg_manifest} ({sha(pkg_manifest)[:16]}) / driver v1.9.0 / commit {commit[:12]}",
        })
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": TASK,
        "title": "C3 V6 MQ64 1430648 terminal (2 accepted, 90.72% peak, 22.4/64GB OOM cleared, 3/3 holes OK; c3 -12.13% hold breach early stop h1)",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/autonomous-driver-v1",
        "commit_sha": commit,
        "model_used": MODEL,
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": "C3 V6 MQ64 1430648 F/Exit0 01:26:28, mem 22.41GB/64GB: 2 accepted cycles, donor 3.3764779 kN, c1 4.795315 kN (100% peak), c2 4.3504048 kN (90.722% peak), 0 healing accepted, 3/3 holes OK; c3 h0/h1 on 13487-el mesh identical RF2_HOLD_JUMP_-12.1343PCT (h0 also DAMAGE_HEALING_COUNT_2), early stop after h1. Severance not reached. C1 V16 1430649 active (5 accepted, 99.40% peak, c6); C4 V17 1430652 active (donor).",
            "expected_numerical_result": "Review C3 V6 terminal/cost/images and direct next C3 V7 fix for deterministic cycle-3 Hold breach; Master OPEN.",
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "MISSING",
        },
        "governance_status": {
            "model_used": MODEL,
            "active_jobs": [
                "1430649.mmaster02 (C1 V16, R shortq, 5 accepted, 99.40% peak, c6)",
                "1430652.mmaster02 (C4 V17, R shortq, donor active)",
            ],
            "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak",
            "master_goal_status": "OPEN",
        },
        "terminal_results": {
            "1430648": {
                "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V6_MQ64", "case": "case3", "queue": "mediumq",
                "exit_status": 0, "walltime": "01:26:28", "cput": "01:23:18", "mem_kb": 22409728,
                "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 2, "rejected_attempts": 2,
                "peak_rf2_kN": 4.795315, "last_accepted_rf2_kN": 4.3504048, "last_accepted_pct_peak": 90.722,
                "driver_version": "1.9.0", "config": "case3_v3.json", "max_elems_accepted": 7312,
                "cycle3_elems": 13487, "cycle3_rf2_h0_kN": 2.7831129, "cycle3_rf2_h1_kN": 2.8075309,
                "cycle3_h0_reasons": ["RF2_HOLD_JUMP_-12.1343PCT_OUTSIDE_PM5PCT", "DAMAGE_HEALING_COUNT_2"],
                "cycle3_h1_reasons": ["RF2_HOLD_JUMP_-12.1343PCT_OUTSIDE_PM5PCT"],
                "all_holes_untouched_accepted": True, "d_healing_accepted": 0,
                "termination_reason": "STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE",
            },
        },
        "per_cycle_cost_table_c3_v6": [
            {"cycle": 0, "attempt": "coarse_donor", "elems": 4671, "solve_sec": 987.45, "total_sec": 1033.94},
            {"cycle": 1, "attempt": "cycle01_att01_h0", "elems": 5416, "solve_sec": 313.69, "total_sec": 597.16},
            {"cycle": 2, "attempt": "cycle02_att01_h0", "elems": 7312, "solve_sec": 528.95, "total_sec": 822.63},
            {"cycle": 3, "attempt": "cycle03_att01_h0", "accepted": False, "elems": 13487, "solve_sec": 989.97, "total_sec": 1328.24},
            {"cycle": 3, "attempt": "cycle03_att02_h1", "accepted": False, "elems": 13487, "solve_sec": 1049.83, "total_sec": 1401.17},
        ],
        "image_manifest": imgs,
        "evidence_urls": {
            "report": url(commit, "docs/validation/AUTONOMOUS_DRIVER_V1_C3_V6_MQ64_TERMINAL_20261220.md"),
            "run_summary": url(commit, f"{EV}/run_summary.json"),
            "full_history": url(commit, f"{EV}/full_history.csv"),
            "harvest_audit": url(commit, f"{EV}/harvest_audit.json"),
            "cost_csv": url(commit, f"{EV}/cycle_cost_breakdown.csv"),
        },
        "evidence_sha256": {
            "report": sha("docs/validation/AUTONOMOUS_DRIVER_V1_C3_V6_MQ64_TERMINAL_20261220.md"),
            "run_summary": sha(f"{EV}/run_summary.json"),
            "full_history": sha(f"{EV}/full_history.csv"),
            "harvest_audit": sha(f"{EV}/harvest_audit.json"),
            "cost_csv": sha(f"{EV}/cycle_cost_breakdown.csv"),
        },
        "requested_review": {
            "decision_type_B_scientific_acceptance": "Accept C3 V6 terminal evidence, cost table, images, and OOM-cleared result.",
            "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
            "question": "Please review C3 V6 MQ64 terminal (2 accepted, 90.72% peak, 22.41/64GB OOM cleared, 3/3 holes OK; c3 h0/h1 identical -12.13% Step-1 Hold breach on 13487-el mesh, h0 2 healing, early stop h1). Direct next C3 V7 fix and overnight submission; Master OPEN.",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    out = ROOT / "project_coordination/bridge_thesis_review" / f"{HID}.request-draft.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(body, encoding="utf-8")
    print("WROTE", out, "chars", len(body), "images", len(imgs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
