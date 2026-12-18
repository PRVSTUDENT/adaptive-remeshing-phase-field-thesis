#!/usr/bin/env python3
"""Build HND-AUTODRV-BUILD-20261218-001 INDEPENDENT_STRUCTURED_REVIEW_V1 request for AUTONOMOUS_DRIVER_BUILD_V1."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
OUT = ROOT / "project_coordination/bridge_thesis_review/HND-AUTODRV-BUILD-20261218-001.request-draft.txt"
HID = "HND-AUTODRV-BUILD-20261218-001"
TASK_ID = "AUTONOMOUS_DRIVER_BUILD_V1"
COMMIT = "19281f1c6beb7949ec9f3babbea09a16b07551bc"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
BASE = "results/validation/adaptive_increment_controller_v1"
EVD = f"{BASE}/autonomous_driver_v1_evidence"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def sha256_of(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().upper()


def main() -> int:
    rels = {
        "driver_core": f"{BASE}/autonomous_driver_v1.py",
        "driver_abaqus_backend": f"{BASE}/autonomous_driver_abaqus.py",
        "config_case1": f"{BASE}/autonomous_driver_configs/case1.json",
        "config_case2": f"{BASE}/autonomous_driver_configs/case2.json",
        "config_case3": f"{BASE}/autonomous_driver_configs/case3.json",
        "config_case4": f"{BASE}/autonomous_driver_configs/case4.json",
        "tests_core": f"{BASE}/tests/test_autonomous_driver_v1.py",
        "tests_abaqus_offline": f"{BASE}/tests/test_autonomous_driver_abaqus_offline.py",
        "build_report": f"{BASE}/AUTONOMOUS_DRIVER_V1_BUILD_REPORT_20261218.md",
        "evidence_manifest": f"{EVD}/AUTONOMOUS_DRIVER_V1_EVIDENCE_20261218.json",
        "test_run_new": f"{EVD}/AUTONOMOUS_DRIVER_V1_TEST_RUN_NEW_20261218.txt",
        "test_run_full_suite": f"{EVD}/AUTONOMOUS_DRIVER_V1_TEST_RUN_FULL_SUITE_20261218.txt",
        "case2_replay_summary": f"{EVD}/case2_replay/run_summary.json",
        "case2_replay_history_csv": f"{EVD}/case2_replay/full_history.csv",
        "case2_replay_history_json": f"{EVD}/case2_replay/full_history.json",
        "case2_replay_cost": f"{EVD}/case2_replay/cost_accounting.json",
        "case2_replay_log": f"{EVD}/case2_replay/driver.log.jsonl",
        "case2_dry_run_summary": f"{EVD}/case2_dry_run/run_summary.json",
        "case2_dry_run_cost": f"{EVD}/case2_dry_run/cost_accounting.json",
        "case2_recorded_metrics": f"{BASE}/C2_R125_NOLS_CYCLE_METRICS.json",
        "rollback_protocol": "project_coordination/PROTOCOL_ROLLBACK_ON_GATE_BREACH_20261217.md",
    }
    ev = json.loads((ROOT / rels["evidence_manifest"]).read_text(encoding="utf-8"))
    replay = json.loads((ROOT / rels["case2_replay_summary"]).read_text(encoding="utf-8"))
    dry = json.loads((ROOT / rels["case2_dry_run_summary"]).read_text(encoding="utf-8"))
    cost = json.loads((ROOT / rels["case2_replay_cost"]).read_text(encoding="utf-8"))
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": TASK_ID,
        "title": "Autonomous Method C single-job driver v1 offline build + tests (0 PBS; review before PBS validation)",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/autonomous-driver-v1",
        "base_branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "base_commit": "86d100d4c3cfaffa140b7332b497bca71ae8ddf6",
        "commit_sha": COMMIT,
        "model_used": "DeepSeek V4.1 Flash (latest)",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_autonomous_driver_build",
            "numerical_uncertainty": (
                "Offline software build only (0 PBS, no solver execution): the single-job autonomous Method C "
                "driver wraps existing cycle modules with EXP_V5_R2 UEL 3DCE168B and frozen CE8D5EDC untouched. "
                "Verified offline: gate/replay vs recorded Case 2 cycle metrics (C06 -12.1389% rejected/rollback, "
                "C08 3.63% peak severance), A6 contract/obstacle byte parity, synthetic-state receiver prepare for "
                "Cases 1/2/4 (0 ties, expected holes untouched), synthetic measurement fixture, strict missing-hole "
                "gate and separate post-processing failure classification, Case 3 real-mode fail-closed, "
                "free-auditor independent verification. Unverified until approved PBS validation: inline Abaqus "
                "subprocess execution/extraction and authentic ODB/DAT measurement; Case 3 pin-hole BC deck "
                "parameterization is pending (config only, real mode blocked)."
            ),
            "expected_numerical_result": (
                "Review of offline build + tests + free-auditor audit resolutions and approval decision for the "
                "next bounded stage: Case 2 single-job PBS known-answer validation first, then Cases 1+4 in "
                "parallel, then Case 3. No new PBS job is requested in this handoff; 0 PBS submitted; total PBS "
                "remains 166 (accounting only)."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "MISSING",
        },
        "governance_status": {
            "task": "TASK 2 — AUTONOMOUS_DRIVER_BUILD_V1 (offline, 0 PBS until validation approved)",
            "model_used": "DeepSeek V4.1 Flash (latest)",
            "pbs_submissions_this_task": 0,
            "cumulative_pbs_submissions_accounting_only": 166,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "r2_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak",
            "live_hpc_scripts_modified": False,
            "live_gate_modified": False,
            "protocol_active": "ROLLBACK-ON-GATE-BREACH (owner-approved 2026-12-17 21:57 CET)",
            "prior_review_reconciled": "HND-C22R-ADAPTINC-C4SEV-20261218-028 (raw APPROVE / CONTINUE; master OPEN)",
            "master_goal_status": "OPEN",
        },
        "image_manifest": [],
        "image_manifest_note": (
            "No mesh/damage images regenerated: this is an offline software build (0 PBS) with no physics, UEL, "
            "framework or gate change. Genuine single-job meshes/figures will be generated only after the "
            "approved PBS validation runs. Evidence consists of commit-pinned source/tests/replay/dry-run "
            "artifacts listed in evidence_urls and evidence_manifest."
        ),
        "model_usage": ev.get("model_usage"),
        "audit_and_fixes": ev.get("audit_and_fixes"),
        "evidence_urls": {k: url(v) for k, v in rels.items()},
        "evidence_sha256": {k: sha256_of(v) for k, v in rels.items()},
        "build_summary": {
            "deliverables": [
                "autonomous_driver_v1.py (state machine, gate, rollback, checkpoint/resume, history+cost, deterministic JSONL log, replay/mock/dry-run backends, CLI)",
                "autonomous_driver_abaqus.py (real Abaqus backend: state loader, adaptive mark/remesh/transfer, EXP_V5_R2 deck + A6 contracts, inline subprocess solver/ODB extraction/measurement, bundle source manifest)",
                "autonomous_driver_configs/case1..case4.json (pinned E=210, nu=0.3, k=1e-7, Gc=0.0027/0.00228(C3), l0=0.0075/0.0075/0.285/0.0080, hold gate 5%, max halvings 3, severance 5%, holes 0/1/3/7)",
                "tests/test_autonomous_driver_v1.py + tests/test_autonomous_driver_abaqus_offline.py (23 tests)",
                "AUTONOMOUS_DRIVER_V1_BUILD_REPORT_20261218.md + autonomous_driver_v1_evidence/ (manifest, replay + dry-run examples, test logs)",
            ],
            "single_job_loop": (
                "One PBS allocation (1 CPU serial, no qsub): coarse donor Abaqus solve -> causal cutoff -> "
                "loop[mark -> remesh (existing conforming refiner/cavity) -> transfer (FIX-13/GAP-TG-06/POS_M) -> "
                "EXP_V5_R2 deck + fresh A6 contracts -> inline Abaqus solve -> ODB extraction -> metrics -> "
                "hold-gate -> accept/rollback+advance] -> severance. No agent between cycles. PBS launcher "
                "invokes driver from a repository-layout-preserving BUNDLE_ROOT (bundle_source_manifest)."
            ),
            "rollback": (
                "Internal ROLLBACK-ON-GATE-BREACH: donor unchanged on rejection, preserve rejected evidence, "
                "halve advance (target=donor.u2+advance/2), retry up to max_halvings=3; after 4th attempt stop "
                "STOPPED_PHYSICAL_SNAP_EVENT for review; non-convergence and post-processing failures follow "
                "the same path with distinct statuses REJECTED_NONCONVERGENCE / REJECTED_POSTPROCESS_FAILED."
            ),
            "gate_strictness": (
                "Hold gate: |RF2 hold-end jump|<=5%, d/h healing==0, expected holes detected & untouched. "
                "Missing hole-untouched evidence for a with-holes case is rejected fail-closed "
                "(MISSING_HOLE_UNTOUCHED_EVIDENCE) in real/dry/mock modes; only --mode replay uses an explicit "
                "recorded-metric-limited exemption (C2 metrics JSON lacks the field; status source recorded "
                "NOT_PRESENT_IN_RECORDED_METRICS_JSON). Case 3 real mode is fail-closed "
                "(REAL_EXECUTION_BLOCKED:case3) until pin-hole BC/deck parameterization exists."
            ),
            "checkpoint_resume": (
                "Atomic checkpoint before each solver call and after each attempt; interrupted in-progress "
                "attempt recorded as INTERRUPTED row, evidence preserved, same attempt spec rerun in fresh _rN "
                "dir without consuming a halving; terminal resume no-op; config/mode mismatch fails closed."
            ),
            "outputs": "config_snapshot.json, checkpoint.json, driver.log.jsonl (seq-monotonic), full_history.json/.csv (incl. rejected+interrupted), cost_accounting.json (incl. rejected walltime), run_summary.json, manifest.json",
            "tests_new": ev["tests"]["new_tests_result"],
            "tests_full_suite": ev["tests"]["full_suite_result"],
            "case2_replay": {
                "status": replay["status"], "accepted_cycles": replay["accepted_cycles"],
                "rejected_attempts_count": replay["rejected_attempts_count"],
                "peak_rf2_kN": replay["peak_rf2_kN"], "final_rf2_kN": replay["final_rf2_kN"],
                "final_rf2_pct_of_peak": replay["final_rf2_pct_of_peak"],
                "severance_achieved": replay["severance_achieved"],
                "rejected_record": {
                    "label": "C06_R125_NOLS_HOLD_DIAGNOSTIC", "rf2_hold_end_jump_pct": -12.1389,
                    "d_healing_count": 1, "status": "REJECTED_GATE_BREACH",
                    "reasons": "RF2_HOLD_JUMP_-12.1389PCT_OUTSIDE_PM5PCT;DAMAGE_HEALING_COUNT_1",
                },
                "retry_after_halving": {
                    "cycle": 6, "attempt_index": 2, "halving_level": 1, "advance_mm": 0.00015,
                    "target_u2_mm": 0.00685, "label_consumed": "C07_R125_NOLS", "accepted": True,
                },
                "cost_totals": cost["totals"],
            },
            "dry_run": {
                "status": dry["status"], "accepted_cycles": dry["accepted_cycles"],
                "peak_rf2_kN": dry["peak_rf2_kN"], "final_rf2_kN": dry["final_rf2_kN"],
                "final_rf2_pct_of_peak": dry["final_rf2_pct_of_peak"],
                "note": "synthetic deterministic backend, no Abaqus, non-physical",
            },
            "offline_geometry_and_contracts": ev["offline_geometry_checks"],
            "invariants": ev["pinned_invariants"],
            "honest_gaps": [
                "0 PBS offline build: real Abaqus subprocess/extraction and authentic ODB/DAT measurement unexecuted; next stage is approved PBS validation.",
                "Case 3 config-only AND real-mode fail-closed (REAL_EXECUTION_BLOCKED:case3): cycle deck writer implements top-displacement Mode-I BCs; pin-hole pull BCs and coarse donor package pending; validate Case 3 last.",
                "Cluster python 3.11.7 module must provide numpy/scipy/matplotlib imported by existing cycle modules; PBS launcher requires a BUNDLE_ROOT preserving repo-relative paths (bundle_source_manifest) and job_notifications.sh in RUN_DIR.",
                "Case 2 recorded metrics JSON lacks explicit hole-untouched field; replay uses declared recorded-metric-limited exemption (NOT_PRESENT_IN_RECORDED_METRICS_JSON); real/dry/mock strict fail-closed and real backend checks receiver holes.",
                "Deterministic logging byte-identical only in dry-run/replay (DeterministicClock); real mode uses real UTC/walltime with deterministic event order/seq format.",
                "Post-processing failures after a completed solve are REJECTED_POSTPROCESS_FAILED (failure_phase/failure_reason, separate cost counter) and follow rollback; real backend broad exception capture is fail-closed by design.",
                "Pre-existing unrelated full-suite failure: missing untracked fixture 155_c5_candidate_mesh/f42_mixed_uel.for in clean worktree; latest run 91 passed / 1 failed / 18 deselected; earlier transient WinError 6 on test_entryq_reroute_candidate::test_08 did not recur in latest run; 23 new tests passed in all runs.",
            ],
            "validation_plan_after_approval": [
                "Stage A: Case 2 single-job known-answer PBS validation (1 CPU, 16 GB, dual-channel notifications, no per-cycle qsub) via staged bundle_source_manifest + emit-pbs-template; compare gate/decision/severance behavior and metrics to recorded Case 2 cycle metrics; verify checkpointed resume.",
                "Stage B: Cases 1 and 4 single-job runs in parallel.",
                "Stage C: Case 3 after pin-hole BC/coarse donor parameterization and config review.",
            ],
            "stop_boundary": "STOP for independent review before any PBS validation submission; 0 PBS executed; master goal OPEN; no GOAL_COMPLETE.",
        },
        "requested_review": {
            "decision_type_A_permission": (
                "No execution requested in this handoff (0 PBS; STOP for review). After independent APPROVE, "
                "proceed only in the stated validation order: Case 2 single-job known-answer first, then "
                "Cases 1+4 parallel, then Case 3. Any new PBS job remains subject to the reviewed validation scope."
            ),
            "decision_type_B_scientific_acceptance": (
                "Review offline autonomous driver build/tests/evidence: single-job loop, per-cycle checkpoint/resume, "
                "internal rollback-on-gate-breach (halve, max 3, preserve rejected), full history+cost incl. rejected "
                "attempts, deterministic logging boundary, per-case configs with frozen physics/tolerances, replay "
                "vs Case 2 recorded metrics (C06 gate breach + rollback, C08 severance), dry-run, contract/obstacle "
                "parity, free-auditor findings/resolutions (Case 3 real-mode block, strict missing-hole gate, separate "
                "postprocess failure classification), PBS bundle-root staging layout, and that frozen CE8D5EDC / "
                "EXP_V5_R2 3DCE168B and gates were not changed (no live scripts/hpc edits)."
            ),
            "decision_type_C_overall_goal": (
                "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN. This subtask (TASK 2) stops at "
                "build-complete pending review; autonomous driver PBS validation and Case 3 strategy are next."
            ),
            "question": (
                "Autonomous Method C single-job driver v1 offline build is complete at commit 19281f1c6 on branch "
                "exp/autonomous-driver-v1 from r3 HEAD 86d100d4c: 0 PBS, frozen CE8D5EDC and EXP_V5_R2 3DCE168B "
                "untouched, tolerances unchanged, 23 new tests passed (Case 2 recorded-metrics replay: C06 -12.14% "
                "rejected -> halve 0.0003->0.00015 mm -> retry accepted, C08 0.0232 kN = 3.63% peak severance; "
                "dry-run COMPLETED_SEVERANCE; A6 contract/obstacle byte parity; synthetic-state receiver prepare "
                "Cases 1/2/4 with 0 ties and expected holes untouched). free-auditor (stealth/glyph-cluster:free) "
                "verified hashes/scope and its high/medium findings (Case 3 real-mode block, strict missing-hole "
                "gate + explicit replay exemption, separate REJECTED_POSTPROCESS_FAILED) were fixed, re-tested, "
                "and documented; PBS template stages a repo-relative BUNDLE_ROOT. Case 3 is config-only and "
                "real-mode blocked pending pin-hole BC parameterization. Please review build/tests/evidence and "
                "decide on the bounded next stage (Case 2 single-job approved validation -> Cases 1+4 -> Case 3). "
                "Master OPEN; no GOAL_COMPLETE."
            ),
            "model_used": "DeepSeek V4.1 Flash (latest)",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
