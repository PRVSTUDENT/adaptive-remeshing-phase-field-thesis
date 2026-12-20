#!/usr/bin/env python3
"""Build bridge terminal handoff requests for C1 V15 (+ V16 submit) and C4 V16."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
BASE = "results/validation/adaptive_increment_controller_v1"
EV = f"{BASE}/autonomous_driver_v1_evidence"
OUTDIR = ROOT / "project_coordination/bridge_thesis_review"
MODEL = "Command Code coordinator; free subagent stealth/crux-alpha:free (free-explorer read-only audit)"


def sha(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().upper()


def url(commit: str, rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{commit}/{rel}"


def images(commit: str, case_dir: str, pkg_manifest: str, driver: str) -> list[dict]:
    pkg_sha = sha(pkg_manifest)
    d = ROOT / EV / case_dir / "figures/cycle_mesh_damage"
    out = []
    for p in sorted(d.glob("*.png")):
        rel = p.relative_to(ROOT).as_posix()
        out.append({
            "case_id": case_dir.split("_")[0].upper(),
            "case_dir": case_dir,
            "path": rel,
            "github_blob_url": url(commit, rel),
            "sha256": sha(rel),
            "artifact_kind": "per_cycle_mesh_damage_composite" if "composite" in p.name else "per_cycle_mesh_damage",
            "mesh_source_revision": f"{pkg_manifest} ({pkg_sha[:16]}) / {driver} / commit {commit[:12]}",
        })
    return out


def main() -> int:
    commit = sys.argv[1] if len(sys.argv) > 1 else subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    hid1 = "HND-AUTODRV-C1V15-TERM-C1V16-20261220-001"
    hid2 = "HND-AUTODRV-C4V16-TERM-20261220-001"
    c1_manifest = "models/pandey_kumar_mode1/336_autonomous_driver_v1/P0_case1_singlejob_v15_pathahead_entryq/M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V15_MANIFEST.json"
    c4_manifest = "models/pandey_kumar_mode1/336_autonomous_driver_v1/P2_case4_singlejob_v16_pathahead_entryq/M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V16_MANIFEST.json"
    common = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/autonomous-driver-v1",
        "commit_sha": commit,
        "model_used": MODEL,
    }
    r1 = {
        **common,
        "correlation_id": hid1,
        "task_id": "AUTODRV_C1_V15_TERMINAL_C1_V16_SUBMIT_20261220",
        "title": "C1 V15 1430644 terminal (8 accepted, 55.25% peak, c9 deterministic Step-1 Hold -6.09%); C1 V16 1430649 submitted once",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": "C1 V15 1430644 F/Exit0 01:50:54: 8 accepted cycles, peak RF2 0.89448193 kN, final 0.49415926 kN = 55.2453% peak (severance <=5% peak not reached); 0 healing; cycle 9 h0..h3 all solved and rejected with identical RF2_HOLD_JUMP_-6.0942PCT on same 10852-el/9103-node mesh. C4 V16 1430645 also terminal (7 accepted, 29.31% peak, c8 -27.279% hold breach, early stop); C3 V6 MQ64 1430648 active (2 accepted, 90.72% peak, c3).",
            "expected_numerical_result": "Review C1 V15 terminal and C1 V16 (v1.9.0 settle plateau + invariant-hold early stop) submission; direct overnight next step; Master OPEN.",
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "MISSING",
        },
        "governance_status": {
            "model_used": MODEL,
            "active_jobs": [
                "1430649.mmaster02 (C1 V16, R shortq, v1.9.0, c1 running)",
                "1430648.mmaster02 (C3 V6 MQ64, R mediumq, 64GB/36h, 2 accepted, c3)",
            ],
            "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak",
            "master_goal_status": "OPEN",
        },
        "terminal_results": {
            "1430644": {
                "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V15", "case": "case1", "queue": "shortq",
                "exit_status": 0, "walltime": "01:50:54", "cput": "01:47:57", "mem_kb": 10161416,
                "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 8, "rejected_attempts": 4,
                "peak_rf2_kN": 0.89448193, "final_rf2_kN": 0.49415926, "final_rf2_pct_of_peak": 55.2453,
                "severance_threshold_kN": 0.044724097, "driver_version": "1.8.0", "config": "case1_v7.json",
                "accepted_u2_mm": [0.006446, 0.006596, 0.006746, 0.006896, 0.007046, 0.007196, 0.007346, 0.007496],
                "max_elems_accepted": 8540, "d_healing_accepted": 0, "zero_hanging_ties": True,
                "cycle9": "h0..h3 SOLVED then rejected identical RF2_HOLD_JUMP_-6.0942PCT; all 10852 elems / 9103 nodes; early halving did not change Step-1 Hold response",
                "termination_reason": "GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW",
            },
        },
        "submission_after_terminal": {
            "job_id": "1430649.mmaster02", "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V16",
            "case": "case1", "queue": "shortq", "driver_version": "1.9.0", "config": "case1_v8.json",
            "submitted_once_after_1430644_exit": True, "preflight": "PASS, once-only accounting",
            "changes": "80 Step-2 increments with step2_settle_frac=0.25 (settle plateau) + stop_on_invariant_hold_breach=true + native cost CSV",
        },
        "findings": {
            "accepted_cycle_record": "C1 furthest autonomous run (8 accepted) and final RF2 55.25% peak; peak 0.89448193 kN at cycle 5.",
            "deterministic_hold_breach": "Cycle 9 all halvings share same Step-1 Hold end state because hold-only re-equilibration is independent of advance; halving cannot remove the breach.",
            "v16_mitigation": "Settle plateau targets unreleased Step-2 lag; invariant-hold early stop avoids repeating identical halvings.",
            "c4_v16_terminal": "1430645 terminal 10:45:03 UTC: 7 accepted cycles, c7 0.2193272 kN (29.31% peak), 7/7 holes untouched, 0 healing; c8 solved 0.075738847 kN (10.12% peak) then rejected -27.279% hold jump; early stop after h0.",
            "c3_v6_status": "1430648 running: c1/c2 accepted, 3/3 holes OK, 0 healing, 90.72% peak at c2; c3 h1 retry after h0 -12.13% + 2 damage healing.",
        },
        "image_manifest": images(commit, "case1_real_v15", c1_manifest, "driver v1.8.0"),
        "evidence_urls": {
            "report": url(commit, "docs/validation/AUTONOMOUS_DRIVER_V1_C1_V15_TERMINAL_20261220.md"),
            "run_summary": url(commit, f"{EV}/case1_real_v15/run_summary.json"),
            "full_history": url(commit, f"{EV}/case1_real_v15/full_history.csv"),
            "harvest_audit": url(commit, f"{EV}/case1_real_v15/harvest_audit.json"),
            "composite": url(commit, f"{EV}/case1_real_v15/figures/cycle_mesh_damage/C1_V15_composite_cycles04_08_09h1_09h3_mesh_damage.png"),
            "c1_v16_manifest": url(commit, "models/pandey_kumar_mode1/336_autonomous_driver_v1/P0_case1_singlejob_v16_pathahead_entryq/M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V16_MANIFEST.json"),
        },
        "evidence_sha256": {
            "report": sha("docs/validation/AUTONOMOUS_DRIVER_V1_C1_V15_TERMINAL_20261220.md"),
            "run_summary": sha(f"{EV}/case1_real_v15/run_summary.json"),
            "full_history": sha(f"{EV}/case1_real_v15/full_history.csv"),
            "harvest_audit": sha(f"{EV}/case1_real_v15/harvest_audit.json"),
        },
        "requested_review": {
            "decision_type_B_scientific_acceptance": "Accept C1 V15 terminal evidence, images, deterministic Step-1 Hold breach finding, and C1 V16 submission.",
            "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
            "question": "Please review C1 V15 terminal (8 accepted, 55.25% peak, c9 deterministic Hold-only -6.09% breach identical across h0-h3), C1 V16 1430649 submitted once (settle plateau + early stop), C4 V16 1430645 terminal (7 accepted, 29.31% peak, c8 -27.28% hold breach, 10.12% peak at rejected c8), and direct next numbered overnight step for C1/C4/C3. No duplicates. Master OPEN.",
        },
    }
    r2 = {
        **common,
        "correlation_id": hid2,
        "task_id": "AUTODRV_C4_V16_TERMINAL_20261220",
        "title": "C4 V16 1430645 terminal (7 accepted, peak 0.7483 kN, c7 29.31% peak, 7/7 holes OK; c8 -27.28% hold breach, early stop)",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": "C4 V16 1430645 F/Exit0 01:54:13: 7 accepted cycles, peak RF2 0.74828066 kN, c7 0.2193272 kN = 29.3108% peak, final accepted 29.31% peak (severance <=5% peak not reached); 0 healing; 7/7 holes untouched; cycle 8 solved 0.075738847 kN = 10.1217% peak then rejected RF2_HOLD_JUMP_-27.2790PCT; early stop after h0. C1 V16 1430649 active; C3 V6 MQ64 1430648 active.",
            "expected_numerical_result": "Review C4 V16 terminal/cost/images and direct next fix for deterministic cycle-8 Step-1 Hold breach; Master OPEN.",
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "MISSING",
        },
        "governance_status": {
            "model_used": MODEL,
            "active_jobs": [
                "1430649.mmaster02 (C1 V16, R shortq, v1.9.0)",
                "1430648.mmaster02 (C3 V6 MQ64, R mediumq, 64GB/36h, 2 accepted, c3)",
            ],
            "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak",
            "master_goal_status": "OPEN",
        },
        "terminal_results": {
            "1430645": {
                "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V16", "case": "case4", "queue": "shortq",
                "exit_status": 0, "walltime": "01:54:13", "cput": "01:49:37", "mem_kb": 13093700,
                "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 7, "rejected_attempts": 1,
                "peak_rf2_kN": 0.74828066, "last_accepted_rf2_kN": 0.2193272, "last_accepted_pct_peak": 29.3108,
                "cycle8_rf2_kN": 0.075738847, "cycle8_pct_peak": 10.1217, "severance_threshold_kN": 0.037996197,
                "driver_version": "1.9.0", "config": "case4_v8.json",
                "accepted_u2_mm": [0.00585, 0.00605, 0.00625, 0.00645, 0.00665, 0.00685, 0.00705],
                "max_elems_accepted": 14404, "cycle8_elems": 16078, "d_healing_accepted": 0,
                "all_holes_untouched_accepted": True, "zero_hanging_ties": True,
                "cycle8": "u2 0.00705->0.00725; RF2 0.075738847 kN; RF2_HOLD_JUMP_-27.2790PCT; early stop STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE after h0",
                "termination_reason": "STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE",
            },
        },
        "findings": {
            "settle_plateau_effect": "Cycle 5-7 hold jumps small (-0.1938/-0.0937/-0.2472%) after v1.9.0 settle plateau.",
            "cycle8_breach": "On 16078-el refined mesh the Step-1 Hold re-equilibrated RF2 dropped -27.279%; solved response reached 0.075738847 kN = 10.12% peak, just above 5% severance threshold. Early stop prevented repeated identical halvings.",
            "c1_v16_status": "1430649 submitted once after C1 V15 terminal; active.",
            "c3_v6_status": "1430648 active; 2 accepted cycles, 3/3 holes OK, 0 healing, 90.72% peak.",
        },
        "image_manifest": images(commit, "case4_real_v16", c4_manifest, "driver v1.9.0"),
        "evidence_urls": {
            "report": url(commit, "docs/validation/AUTONOMOUS_DRIVER_V1_C4_V16_TERMINAL_20261220.md"),
            "run_summary": url(commit, f"{EV}/case4_real_v16/run_summary.json"),
            "full_history": url(commit, f"{EV}/case4_real_v16/full_history.csv"),
            "harvest_audit": url(commit, f"{EV}/case4_real_v16/harvest_audit.json"),
            "cost_csv": url(commit, f"{EV}/case4_real_v16/cycle_cost_breakdown.csv"),
            "composite": url(commit, f"{EV}/case4_real_v16/figures/cycle_mesh_damage/C4_V16_composite_cycles04_06_07_08_mesh_damage.png"),
        },
        "evidence_sha256": {
            "report": sha("docs/validation/AUTONOMOUS_DRIVER_V1_C4_V16_TERMINAL_20261220.md"),
            "run_summary": sha(f"{EV}/case4_real_v16/run_summary.json"),
            "full_history": sha(f"{EV}/case4_real_v16/full_history.csv"),
            "harvest_audit": sha(f"{EV}/case4_real_v16/harvest_audit.json"),
            "cost_csv": sha(f"{EV}/case4_real_v16/cycle_cost_breakdown.csv"),
        },
        "requested_review": {
            "decision_type_B_scientific_acceptance": "Accept C4 V16 terminal evidence, cost table, images, and early-stop finding.",
            "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
            "question": "Please review C4 V16 terminal: 7 accepted cycles (c7 29.31% peak, 7/7 holes untouched, 0 healing), c8 solved to 10.12% peak but rejected -27.279% Step-1 Hold jump, early stop after h0. Direct next overnight fix/submission step for C4 and confirm C1 V16/C3 V6 monitoring. No duplicates. Master OPEN.",
        },
    }
    for hid, req in ((hid1, r1), (hid2, r2)):
        body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
        out = OUTDIR / f"{hid}.request-draft.txt"
        out.write_text(body, encoding="utf-8")
        print("WROTE", out, "chars", len(body), "images", len(req["image_manifest"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
