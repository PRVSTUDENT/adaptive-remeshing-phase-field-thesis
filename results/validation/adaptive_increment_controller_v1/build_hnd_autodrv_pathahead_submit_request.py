#!/usr/bin/env python3
"""Build guarded bridge submission handoff for DRIVER_PATHAHEAD_UPGRADE_V1."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HID = "HND-AUTODRV-PATHAHEAD-V3-SUBMIT-20261219-001"
TASK_ID = "DRIVER_PATHAHEAD_UPGRADE_V1"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
BASE = "results/validation/adaptive_increment_controller_v1"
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
        "config_case1_v3": f"{BASE}/autonomous_driver_configs/case1_v3.json",
        "config_case4_v3": f"{BASE}/autonomous_driver_configs/case4_v3.json",
        "config_case3_v2": f"{BASE}/autonomous_driver_configs/case3_v2.json",
        "harvester": f"{BASE}/harvest_autodrv_run.py",
        "test_upgrade": f"{BASE}/tests/test_autonomous_driver_pathahead_upgrade.py",
        "test_harvest": f"{BASE}/tests/test_harvest_autodrv_run.py",
        "c1_v3_manifest": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P0_case1_singlejob_v3_pathahead_entryq/M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V3_MANIFEST.json",
        "c1_v3_verify_proof": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P0_case1_singlejob_v3_pathahead_entryq/STAGE_B_C1_V3_PREFLIGHT_PROOF_20261219.json",
        "c1_v3_submit_proof": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P0_case1_singlejob_v3_pathahead_entryq/STAGE_B_C1_V3_SUBMIT_PREFLIGHT_PROOF_20261219.json",
        "c4_v3_manifest": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P2_case4_singlejob_v3_pathahead_entryq/M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V3_MANIFEST.json",
        "c4_v3_verify_proof": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P2_case4_singlejob_v3_pathahead_entryq/STAGE_B_C4_V3_PREFLIGHT_PROOF_20261219.json",
        "c4_v3_submit_proof": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P2_case4_singlejob_v3_pathahead_entryq/STAGE_B_C4_V3_SUBMIT_PREFLIGHT_PROOF_20261219.json",
        "hpc_job_ledger": "project_coordination/HPC_JOB_LEDGER.csv",
        "mode1_batch_submissions": "project_coordination/MODE1_BATCH_SUBMISSIONS.json",
        "current_state": "project_coordination/CURRENT_STATE.md",
        "case4_v2_run_summary": f"{BASE}/autonomous_driver_v1_evidence/case4_real_v2/run_summary.json",
        "case4_v2_full_history": f"{BASE}/autonomous_driver_v1_evidence/case4_real_v2/full_history.csv",
        "case4_v2_harvest_audit": f"{BASE}/autonomous_driver_v1_evidence/case4_real_v2/harvest_audit.json",
        "comparison_table_md": f"{BASE}/AUTONOMOUS_DRIVER_V1_COMPARISON_TABLE.md",
    }
    missing = [r for r in rels.values() if not (ROOT / r).is_file()]
    if missing:
        raise SystemExit("missing evidence files: " + ", ".join(missing))
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": TASK_ID,
        "title": "DRIVER_PATHAHEAD_UPGRADE_V1 implemented; V3 Case1+4 path-ahead packages submitted in parallel (1430375, 1430376); old V2 1430272 harvested",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/autonomous-driver-v1",
        "commit_sha": commit,
        "model_used": "DeepSeek coordinator",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": (
                "DRIVER_PATHAHEAD_UPGRADE_V1 driver (12 features: path-ahead corridor + tip "
                "regression/jump guard, max_d cutoff 0.30, rollback half-advance, active-band donor "
                "h<=l0/2 iterative refinement with iteration cap, EXP_V5_R2 UEL, conforming Q4+T3, "
                "cosine Step-2 ramp, flank-aware transfer, BC-collar, iteration cap, ZZ proxy, 1.25x) "
                "passed 50/50 driver/harvester tests including Case 1/4 offline prepare guards. "
                "Submitted V3 Case1 1430375 and Case4 1430376 to shortq; no terminal run results yet."
            ),
            "expected_numerical_result": (
                "Independent review of the upgrade evidence, V3 package submissions (1430375/1430376) "
                "and the old-design V2 Case4 result (1430272 STOPPED_PHYSICAL_SNAP_EVENT at 65.29% peak); "
                "confirm next bounded step: monitor V3 jobs to terminal, harvest with per-cycle mesh+damage "
                "images, and publish terminal bridge handoff with commit-pinned image manifest. No new PBS "
                "requested in this handoff beyond the two jobs already submitted."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "MISSING",
        },
        "governance_status": {
            "task": "DRIVER_PATHAHEAD_UPGRADE_V1 (V3 Case1+4 submitted; awaiting terminal results)",
            "model_used": "DeepSeek coordinator",
            "pbs_submissions_this_task": 2,
            "pbs_submission_note": (
                "Submitted V3 Case1 1430375.mmaster02 (PK_AUTODRV_C1_SINGLEJOB_EQ_V3) and V3 Case4 "
                "1430376.mmaster02 (PK_AUTODRV_C4_SINGLEJOB_EQ_V3) in parallel; no duplicate V3 job. "
                "Old-design V2 jobs: 1430271 still running, 1430272 completed Exit 0 and harvested."
            ),
            "cumulative_pbs_submissions_accounting_only": 175,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "r2_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak",
            "protocol_active": "ROLLBACK-ON-GATE-BREACH",
            "prior_review_reconciled": "HND-AUTODRV-BUILD-20261218-001",
            "master_goal_status": "OPEN",
        },
        "image_manifest": [],
        "image_manifest_note": (
            "Submission handoff: V3 run results do not exist yet. The upgraded driver writes lightweight "
            "per-attempt attempts/<id>/mesh_damage_snapshot.json and harvest_autodrv_run.py renders "
            "figures/cycle_mesh_damage/cycle_XX_<attempt>_mesh_damage.png; the terminal handoff will carry "
            "verified commit-pinned per-cycle mesh+damage image URLs and hashes. No historical images are "
            "substituted for current results."
        ),
        "model_usage": {
            "coordinator_sole_writer": "DeepSeek coordinator",
            "free_worker": "reflection/beam-contributor:free (completed per-cycle mesh+damage harvester image rendering + tests)",
            "free_explorer": "stealth/crux-alpha:free (completed package/profile integration report; second code-review dispatch stopped after >6 min)",
            "free_auditor": "stealth/glyph-cluster:free (dispatched for independent artifact audit; stopped after >6 min without returning; coordinator verified hashes/gate/tests directly)",
        },
        "submission": {
            "c1_v3": {
                "pbs_job_id": "1430375.mmaster02",
                "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V3",
                "reservation_id": "RES-M1C3-N2-EC4DFA3403A1-PK_AUTODRV_C1_SINGLEJOB_EQ_V3",
                "remote_run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v3_pathahead_entryq",
                "manifest_sha256": "EC4DFA3403A18EDFE6520756A48D9885CD1721FA46B880617EC1947CBB750759",
                "bundle_sha256": "CA0A562802E1198D44E8969D073EB86C36C1D79D3545DDC4A5D326D94A562A3E",
                "pbs_sha256": "82E3E6ADD1C6BCFB710FA466D570251A97E52045D4BB84406CB28D836694F8A7",
                "command_sha256": "FE8C87E886777CC81A008A044C2E6C73500378C786D67CE82F7D779309C862AA",
            },
            "c4_v3": {
                "pbs_job_id": "1430376.mmaster02",
                "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V3",
                "reservation_id": "RES-M1C3-N2-58B25E8E9C83-PK_AUTODRV_C4_SINGLEJOB_EQ_V3",
                "remote_run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v3_pathahead_entryq",
                "manifest_sha256": "58B25E8E9C83F7EC9C6E05087205616A5D5142929F25BDD619B6875B259818CD",
                "bundle_sha256": "A45868934D9C10A78B054BA46FE2863AFDCC96186A18515F28633659248269F4",
                "pbs_sha256": "0BBFEBF572066A1B742237D95F5D7B845C9A80DED1A8C0903AE7F1F1AAE454FA",
                "command_sha256": "04AFA5E25CB8C253DB5EFA1BF165E6541990C35836D46C592007ADD45307ADBE",
            },
            "verify_only_all_pass": True,
            "queue_state_at_check": "1430375 R shortq; 1430376 R shortq; 1430271 V2 C1 R shortq; 1430272 V2 C4 F/Exit0",
        },
        "old_v2_case4_harvest": {
            "job_id": "1430272.mmaster02",
            "status": "STOPPED_PHYSICAL_SNAP_EVENT",
            "exit_status": 0,
            "accepted_cycles": 2,
            "rejected_attempts": 4,
            "final_rf2_kN": 0.49816473,
            "final_rf2_pct_of_peak": 65.2921,
            "holes_untouched_accepted": True,
            "note": "Old-design V2 baseline result; preserved; not the V3 path-ahead design.",
        },
        "evidence_urls": {k: url(commit, v) for k, v in rels.items()},
        "evidence_sha256": {k: sha256_of(v) for k, v in rels.items()},
        "requested_review": {
            "decision_type_A_permission": (
                "Acknowledge the two V3 path-ahead submissions (1430375/1430376) already executed via "
                "guarded Invoke-Mode1Execution.ps1; approve continuing to monitor them to terminal and "
                "harvesting with per-cycle mesh+damage images; no additional PBS requested."
            ),
            "decision_type_B_scientific_acceptance": (
                "Review DRIVER_PATHAHEAD_UPGRADE_V1 feature implementation/tests and V3 package/profile "
                "hashes; accept V3 as the upgraded design and old V2 1430272 as preserved baseline."
            ),
            "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
            "question": (
                "DRIVER_PATHAHEAD_UPGRADE_V1 has been implemented (path-ahead guard, max_d 0.30, rollback "
                "half-advance, donor h<=l0/2, R2 UEL, conforming, cosine, flank-aware, BC-collar, iteration "
                "cap, ZZ, 1.25x) with 50/50 tests passing; V3 Case1 and Case4 packages were staged, verified "
                "and submitted in parallel as PBS 1430375 and 1430376 (both R shortq). Old V2 Case4 1430272 "
                "finished Exit0 and was harvested (STOPPED_PHYSICAL_SNAP_EVENT, 65.29% peak). Please review "
                "the submission handoff and confirm the terminal-harvest + image-manifest plan. Master OPEN; no GOAL_COMPLETE."
            ),
            "model_used": "DeepSeek coordinator",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body), "commit", commit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
