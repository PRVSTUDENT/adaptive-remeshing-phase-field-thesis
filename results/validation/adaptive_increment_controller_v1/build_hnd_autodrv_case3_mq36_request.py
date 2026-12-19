#!/usr/bin/env python3
"""Build guarded bridge handoff for CASE3_DRIVER_MEDIUMQ_V1."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HID = "HND-AUTODRV-CASE3-MQ36-20261219-001"
TASK_ID = "CASE3_DRIVER_MEDIUMQ_V1"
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
        "current_state": "project_coordination/CURRENT_STATE.md",
        "hpc_job_ledger": "project_coordination/HPC_JOB_LEDGER.csv",
        "mode1_batch_submissions": "project_coordination/MODE1_BATCH_SUBMISSIONS.json",
        "mq36_manifest": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P3_case3_singlejob_v3_mediumq36_entryq/M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36_MANIFEST.json",
        "mq36_build_summary": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P3_case3_singlejob_v3_mediumq36_entryq/BUILD_SUMMARY.json",
        "mq36_pbs": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P3_case3_singlejob_v3_mediumq36_entryq/submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36.pbs",
        "mq36_verify_proof": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P3_case3_singlejob_v3_mediumq36_entryq/STAGE_C_C3_V3_MQ36_PREFLIGHT_PROOF_20261219.json",
        "mq36_submit_proof": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P3_case3_singlejob_v3_mediumq36_entryq/STAGE_C_C3_V3_MQ36_SUBMIT_PREFLIGHT_PROOF_20261219.json",
        "shortq_c3_manifest": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P3_case3_singlejob_v3_pathahead_entryq/M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MANIFEST.json",
        "mq36_builder": f"{BASE}/build_autodrv_case3_mediumq36_package.py",
        "gate": "scripts/hpc/mode1_execution_gate.py",
        "trust_root": "scripts/hpc/autonomous_driver_trust_root.py",
        "preflight": "scripts/hpc/preflight_package49_authorization.py",
        "test_upgrade": f"{BASE}/tests/test_autonomous_driver_pathahead_upgrade.py",
    }
    missing = [r for r in rels.values() if not (ROOT / r).is_file()]
    if missing:
        raise SystemExit("missing evidence: " + ", ".join(missing))
    image_manifest = []
    for case, pkg_manifest in (
        ("case1_real_v3", "models/pandey_kumar_mode1/336_autonomous_driver_v1/P0_case1_singlejob_v3_pathahead_entryq/M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V3_MANIFEST.json"),
        ("case4_real_v3", "models/pandey_kumar_mode1/336_autonomous_driver_v1/P2_case4_singlejob_v3_pathahead_entryq/M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V3_MANIFEST.json"),
    ):
        d = ROOT / EV / case / "figures/cycle_mesh_damage"
        for p in sorted(d.glob("cycle_*.png")):
            relp = p.relative_to(ROOT).as_posix()
            image_manifest.append({
                "case_id": case.split("_")[0].upper(),
                "case_dir": case,
                "path": relp,
                "github_blob_url": url(commit, relp),
                "sha256": sha256_of(relp),
                "mesh_source_revision": f"V3 package manifest {sha256_of(pkg_manifest)[:16]} / commit {commit[:12]}",
                "artifact_kind": "per_cycle_mesh_damage_composite" if "composite" in p.name else "per_cycle_mesh_damage",
                "phase": "pre_solve_transferred_receiver_mesh_damage",
                "note": "V3 terminal harvest pre-solve snapshot images (cycle 1 attempts); MQ36/V4 per-cycle images will be added on terminal harvest.",
            })
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": TASK_ID,
        "title": "CASE3_DRIVER_MEDIUMQ_V1: identical Case 3 V3 36h mediumq package submitted via entryq (1430388); shortq 1430383 comparison; V4 C1/C4 running",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/autonomous-driver-v1",
        "commit_sha": commit,
        "model_used": "DeepSeek coordinator",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": (
                "Case 3 path-ahead driver job 1430383 (shortq, 12h walltime) risks the 2h watchdog; "
                "submitted identical Case 3 V3 package at 36h (mediumq via entryq) as 1430388.mmaster02 "
                "(Q mediumq, walltime=36:00:00, bundle 0D1A2861 byte-identical to shortq, same config/"
                "driver/physics). V4 Case1 1430381 and V4 Case4 1430382 running in shortq; no duplicate "
                "V4 submissions. Execution gate updated to allow AUTODRV walltime up to 36h; tests 8/8 PASS."
            ),
            "expected_numerical_result": (
                "Confirm mediumq-36h parallel Case3 V3 submission (1430388) and shortq comparison 1430383, "
                "policy that future Case 3 submissions use mediumq minimum (36h), and next bounded step: "
                "monitor to terminal, harvest whichever completes with per-cycle images, terminal bridge handoff."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "MISSING",
        },
        "governance_status": {
            "task": "CASE3_DRIVER_MEDIUMQ_V1 (mediumq 36h Case3 V3 submitted; V4 C1/C4 running)",
            "model_used": "DeepSeek coordinator",
            "pbs_submissions_this_task": 1,
            "pbs_submission_note": "Submitted identical Case3 V3 36h mediumq package as 1430388; no duplicate of V4 Case1/4 (1430381/1430382) or shortq Case3 V3 (1430383, kept as comparison).",
            "cumulative_pbs_submissions_accounting_only": 179,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "r2_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak",
            "future_case3_policy": "mediumq minimum (36h) for future Case 3 submissions",
            "master_goal_status": "OPEN",
        },
        "submission": {
            "mq36": {
                "pbs_job_id": "1430388.mmaster02",
                "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36",
                "state": "Q mediumq 36:00:00 via entryq",
                "manifest_sha256": "F63242CBE319ADBFD34FF17A67129C7079253530D5BA7965CC70AD15AF343398",
                "pbs_sha256": "7BFCC0B46BAE44F48436E8D9C0375BCC9F9114059B293788057F7250062FBA1D",
                "bundle_sha256": "0D1A2861F458D5A8F923143A85FE921B687315425CD88AFBB059345D4198DD4A",
                "command_sha256": "99E70F657B7F2BEB4400131E279DE163295100DA2F4F20EDB23A169FB374A834",
            },
            "shortq_comparison": "1430383.mmaster02 PK_AUTODRV_C3_SINGLEJOB_EQ_V3 (kept as comparison)",
            "v4_running": ["1430381.mmaster02 PK_AUTODRV_C1_SINGLEJOB_EQ_V4", "1430382.mmaster02 PK_AUTODRV_C4_SINGLEJOB_EQ_V4"],
        },
        "image_manifest": image_manifest,
        "image_manifest_note": (
            "Image manifest currently lists the 10 commit-pinned V3 terminal per-cycle mesh+damage images/composites; "
            "per-cycle images for the running V4/V3/MQ36 jobs will be rendered by harvest_autodrv_run.py at terminal harvest."
        ),
        "model_usage": {
            "coordinator_sole_writer": "DeepSeek coordinator",
            "free_worker": "reflection/beam-contributor:free (completed per-cycle image renderer)",
            "free_explorer": "stealth/crux-alpha:free (completed package/profile integration; second dispatch stopped >6 min)",
            "free_auditor": "stealth/glyph-cluster:free (dispatched; stopped >6 min without return; coordinator verified hashes/tests/gate directly)",
        },
        "evidence_urls": {k: url(commit, v) for k, v in rels.items()},
        "evidence_sha256": {k: sha256_of(v) for k, v in rels.items()},
        "requested_review": {
            "decision_type_A_permission": "Confirm mediumq-36h parallel Case3 V3 submission (1430388), shortq comparison 1430383, and future Case3 mediumq-minimum policy; no additional PBS requested.",
            "decision_type_B_scientific_acceptance": "Accept package identity (bundle 0D1A2861 identical), gate/trust/preflight 36h qualification, tests 8/8 and submission receipts.",
            "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
            "question": (
                "CASE3_DRIVER_MEDIUMQ_V1: Case3 V3 shortq job 1430383 has 12h walltime watchdog risk; "
                "submitted identical Case3 V3 package at 36h mediumq via entryq as 1430388 (Q mediumq, "
                "walltime 36:00:00, identical bundle 0D1A2861). V4 Case1/Case4 1430381/1430382 continue "
                "in shortq with no duplicates. Please confirm submission/policy and terminal harvest plan. "
                "Master OPEN; no GOAL_COMPLETE."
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
