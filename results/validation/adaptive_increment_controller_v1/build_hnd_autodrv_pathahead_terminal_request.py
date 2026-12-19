#!/usr/bin/env python3
"""Build guarded bridge terminal handoff for V3 path-ahead Case1+4 run."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HID = "HND-AUTODRV-PATHAHEAD-V3-TERMINAL-20261219-001"
TASK_ID = "DRIVER_PATHAHEAD_UPGRADE_V1"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
BASE = "results/validation/adaptive_increment_controller_v1"
EV = f"{BASE}/autonomous_driver_v1_evidence"
OUT = ROOT / "project_coordination/bridge_thesis_review" / f"{HID}.request-draft.txt"


def url(commit: str, rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{commit}/{rel}"


def sha256_of(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().upper()


def main() -> int:
    commit = sys.argv[1] if len(sys.argv) > 1 else subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    if len(commit) != 40:
        raise SystemExit(f"bad commit: {commit}")
    rels = {
        "report": "docs/validation/AUTONOMOUS_DRIVER_V1_PATHAHEAD_UPGRADE_V1_REPORT_20261219.md",
        "driver_core": f"{BASE}/autonomous_driver_v1.py",
        "driver_abaqus": f"{BASE}/autonomous_driver_abaqus.py",
        "test_upgrade": f"{BASE}/tests/test_autonomous_driver_pathahead_upgrade.py",
        "harvester": f"{BASE}/harvest_autodrv_run.py",
        "case1_run_summary": f"{EV}/case1_real_v3/run_summary.json",
        "case1_full_history": f"{EV}/case1_real_v3/full_history.csv",
        "case1_harvest_audit": f"{EV}/case1_real_v3/harvest_audit.json",
        "case1_qstat": f"{EV}/case1_real_v3/qstat_xf_1430375.mmaster02.txt",
        "case1_prepare_meta": f"{EV}/case1_real_v3/attempts/cycle01_att01_h0/prepare_meta.json",
        "case4_run_summary": f"{EV}/case4_real_v3/run_summary.json",
        "case4_full_history": f"{EV}/case4_real_v3/full_history.csv",
        "case4_harvest_audit": f"{EV}/case4_real_v3/harvest_audit.json",
        "case4_qstat": f"{EV}/case4_real_v3/qstat_xf_1430376.mmaster02.txt",
        "case4_prepare_meta": f"{EV}/case4_real_v3/attempts/cycle01_att01_h0/prepare_meta.json",
        "case1_v4_manifest": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P0_case1_singlejob_v4_pathahead_entryq/M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V4_MANIFEST.json",
        "case4_v4_manifest": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P2_case4_singlejob_v4_pathahead_entryq/M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V4_MANIFEST.json",
        "case3_v3_manifest": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P3_case3_singlejob_v3_pathahead_entryq/M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MANIFEST.json",
        "hpc_job_ledger": "project_coordination/HPC_JOB_LEDGER.csv",
        "current_state": "project_coordination/CURRENT_STATE.md",
    }
    missing = [r for r in rels.values() if not (ROOT / r).is_file()]
    if missing:
        raise SystemExit("missing evidence: " + ", ".join(missing))
    image_rels = []
    for case, pkg_manifest in (
        ("case1_real_v3", "models/pandey_kumar_mode1/336_autonomous_driver_v1/P0_case1_singlejob_v3_pathahead_entryq/M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V3_MANIFEST.json"),
        ("case4_real_v3", "models/pandey_kumar_mode1/336_autonomous_driver_v1/P2_case4_singlejob_v3_pathahead_entryq/M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V3_MANIFEST.json"),
    ):
        d = ROOT / EV / case / "figures/cycle_mesh_damage"
        for p in sorted(d.glob("cycle_*.png")):
            relp = p.relative_to(ROOT).as_posix()
            image_rels.append((case, relp, sha256_of(relp), sha256_of(pkg_manifest),
                               "per_cycle_mesh_damage_composite" if "composite" in p.name else "per_cycle_mesh_damage"))
    image_manifest = [
        {
            "case_id": case.split("_")[0].upper(),
            "case_dir": case,
            "path": relp,
            "github_blob_url": url(commit, relp),
            "sha256": img_sha,
            "mesh_source_revision": f"V3 package manifest {pkg_sha[:16]} / driver v1.1.0 run commit {commit[:12]}",
            "artifact_kind": kind,
            "phase": "pre_solve_transferred_receiver_mesh_damage",
            "note": "Cycle 1 attempt pre-solve snapshot (solver aborted at first increment with BC-collar d_lb_violation); rendered by harvest_autodrv_run.py.",
        }
        for case, relp, img_sha, pkg_sha, kind in image_rels
    ]
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": TASK_ID,
        "title": "V3 path-ahead Case1+4 terminal: both STOPPED_PHYSICAL_SNAP_EVENT at cycle 1 from BC-collar d_lb mismatch; fix + corrected V4/V3 packages ready; per-cycle images published",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/autonomous-driver-v1",
        "commit_sha": commit,
        "model_used": "DeepSeek coordinator",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": (
                "Both V3 path-ahead jobs terminated at cycle 1 with 0 accepted cycles: 1430375 (Case1, "
                "wall 00:07:38) and 1430376 (Case4, wall 00:26:09), all 4 halved attempts SOLVER "
                "NONZERO_EXIT. Coarse donors succeeded (Case1 u2=0.006296 max_d=0.300894 RF2 0.82365 kN; "
                "Case4 u2=0.00565 max_d=0.300068 RF2 0.74828 kN). Abaqus .msg root cause: A6-FATAL EXP_V1 "
                "operative bound violation d_lb_violation=0.1374 (Case1) because BC-collar clamped "
                "d_node=0 at 102 collar nodes but left obstacle d_lb unchanged. Fix clamps tr_state.d_lb=0 "
                "at collar nodes; targeted regression test test_06b passes; 8/8 upgrade tests pass. "
                "Corrected packages built as V4 Case1/Case4 and V3 Case3 (not yet submitted)."
            ),
            "expected_numerical_result": (
                "Independent review of the V3 terminal failure evidence, per-cycle mesh+damage images "
                "(pre-solve snapshots), BC-collar d_lb fix and corrected V4/V3 package hashes; approve "
                "bounded next operation to stage/VerifyOnly and submit corrected Case1 V4 and Case4 V4 "
                "path-ahead jobs in parallel (and Case3 V3 pin-hole BC when applicable). No new PBS beyond "
                "that proposed operation."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "MISSING",
        },
        "governance_status": {
            "task": "DRIVER_PATHAHEAD_UPGRADE_V1 (V3 Case1+4 terminal failures diagnosed; corrected V4/V3 packages ready)",
            "model_used": "DeepSeek coordinator",
            "pbs_submissions_this_task": 2,
            "pbs_submission_note": (
                "Submitted V3 Case1 1430375 and V3 Case4 1430376 in parallel; both terminal Exit 0 with "
                "STOPPED_PHYSICAL_SNAP_EVENT (0 accepted). No duplicates. Old V2 1430271 still running."
            ),
            "cumulative_pbs_submissions_accounting_only": 175,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "r2_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak",
            "protocol_active": "ROLLBACK-ON-GATE-BREACH",
            "prior_review_reconciled": "HND-AUTODRV-PATHAHEAD-V3-SUBMIT-20261219-001 (APPROVE/CONTINUE/OPEN)",
            "master_goal_status": "OPEN",
        },
        "terminal_results": {
            "1430375": {
                "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V3", "status": "STOPPED_PHYSICAL_SNAP_EVENT",
                "exit_status": 0, "walltime": "00:07:38", "accepted_cycles": 0, "rejected_attempts": 4,
                "coarse_donor": {"u2_mm": 0.006296, "max_d": 0.300894, "rf2_kN": 0.82365103, "inc": 226},
                "failure": "A6-FATAL EXP_V1 operative bound violation; UEL d_lb_violation=0.13740559 at node DOF3",
            },
            "1430376": {
                "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V3", "status": "STOPPED_PHYSICAL_SNAP_EVENT",
                "exit_status": 0, "walltime": "00:26:09", "accepted_cycles": 0, "rejected_attempts": 4,
                "coarse_donor": {"u2_mm": 0.0056497, "max_d": 0.300068, "rf2_kN": 0.74828066, "inc": 733},
                "failure": "A6-FATAL EXP_V1 operative bound violation (same BC-collar d_lb inconsistency)",
            },
            "old_v2_1430271": "still R in shortq (~01:42 elapsed) at terminal handoff time",
        },
        "fix_and_corrected_packages": {
            "fix": "autonomous_driver_abaqus.prepare_cycle_attempt BC-collar now clamps tr_state.d_lb[n]=0.0 with d_node[n]=0.0",
            "regression_test": "test_06b_bc_collar_clamps_damage_and_lower_bound_consistently",
            "tests": "8/8 pathahead upgrade tests PASS (test_autonomous_driver_pathahead_upgrade.py)",
            "v4_case1_manifest_sha256": "2646B37D56D71BE8718B175CF310E6BD64966EBC54EB31156ADC83BA6363F1D4",
            "v4_case1_bundle_sha256": "724995DE836A9E04C01CE764AEACE82E671072AF91A51319A040A4DE54F5FDC2",
            "v4_case4_manifest_sha256": "F7FBFE416B4DF7C8092CA1E8BB3355DF2E41F5FE64329E20E9FD8D557D2CBA31",
            "v4_case4_bundle_sha256": "ED80DBC0CA3932D005D0D88C4369AE5394F95125482D0B02E61050FAF61304A4",
            "v3_case3_manifest_sha256": "1BF2F3F6490D0B12B3B4AE8043F9DF37FA3418E4332E6F126921AA286A4EB652",
            "v3_case3_bundle_sha256": "0D1A2861F458D5A8F923143A85FE921B687315425CD88AFBB059345D4198DD4A",
        },
        "image_manifest": image_manifest,
        "image_manifest_note": (
            "8 per-cycle mesh+damage PNGs (4 per case, cycle 1 attempts h0..h3) plus 2x2 composites, generated by "
            "harvest_autodrv_run.py from attempts/*/mesh_damage_snapshot.json; all commit-pinned and hash-verified. "
            "Because cycle-1 solver aborted at first increment, images are pre-solve transferred receiver mesh+damage."
        ),
        "model_usage": {
            "coordinator_sole_writer": "DeepSeek coordinator",
            "free_worker": "reflection/beam-contributor:free (completed per-cycle image renderer)",
            "free_explorer": "stealth/crux-alpha:free (completed package/profile integration report; second dispatch stopped >6 min)",
            "free_auditor": "stealth/glyph-cluster:free (dispatched; stopped >6 min without return; coordinator verified hashes/tests directly)",
        },
        "evidence_urls": {k: url(commit, v) for k, v in rels.items()},
        "evidence_sha256": {k: sha256_of(v) for k, v in rels.items()},
        "requested_review": {
            "decision_type_A_permission": (
                "Approve the bounded next operation: stage and -VerifyOnly (+ submit if approved) the corrected "
                "V4 Case1 and V4 Case4 path-ahead packages in parallel, then Case3 V3 pin-hole BC; no other PBS."
            ),
            "decision_type_B_scientific_acceptance": (
                "Accept V3 terminal failure evidence, BC-collar d_lb root-cause diagnosis and fix, per-cycle "
                "mesh+damage images and corrected package hashes."
            ),
            "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
            "question": (
                "V3 Case1 1430375 and Case4 1430376 both reached terminal with STOPPED_PHYSICAL_SNAP_EVENT at "
                "cycle 1 due to BC-collar clamping d_node=0 while obstacle d_lb remained nonzero (A6-FATAL "
                "d_lb_violation=0.1374). Fix clamps d_lb too; test_06b and 8/8 upgrade tests pass; corrected "
                "V4 Case1/Case4 and V3 Case3 packages are built and hash-registered; per-cycle mesh+damage "
                "images are published in the image manifest. Please review images and evidence and approve "
                "submission of the corrected packages. Master OPEN; no GOAL_COMPLETE."
            ),
            "model_used": "DeepSeek coordinator",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body), "commit", commit, "images", len(image_manifest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
