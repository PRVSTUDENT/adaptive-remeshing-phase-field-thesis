#!/usr/bin/env python3
"""Build guarded bridge terminal handoff for V6 Case1/Case4 + Case3 V4 MQ36 runs."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HID = "HND-AUTODRV-V6-TERMINAL-20261219-001"
TASK_ID = "AUTODRV_V5_COSINE_AMPLITUDE_DEFECT_V1"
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
        "report": "docs/validation/AUTONOMOUS_DRIVER_V1_V6_TERMINAL_20261219.md",
        "case1_run_summary": f"{EV}/case1_real_v6/run_summary.json",
        "case1_full_history": f"{EV}/case1_real_v6/full_history.csv",
        "case1_harvest_audit": f"{EV}/case1_real_v6/harvest_audit.json",
        "case1_qstat": f"{EV}/case1_real_v6/qstat_xf_1430404.mmaster02.txt",
        "case1_composite": f"{EV}/case1_real_v6/figures/cycle_mesh_damage/C1_V6_composite_accepted_cycles01_03_04h1_05_mesh_damage.png",
        "case4_run_summary": f"{EV}/case4_real_v6/run_summary.json",
        "case4_full_history": f"{EV}/case4_real_v6/full_history.csv",
        "case4_harvest_audit": f"{EV}/case4_real_v6/harvest_audit.json",
        "case4_qstat": f"{EV}/case4_real_v6/qstat_xf_1430405.mmaster02.txt",
        "case4_composite": f"{EV}/case4_real_v6/figures/cycle_mesh_damage/C4_V6_composite_cycles01_02_03h0_03h3_mesh_damage.png",
        "case3_harvest_audit": f"{EV}/case3_real_v4_mq36/harvest_audit.json",
        "case3_driver_log": f"{EV}/case3_real_v4_mq36/driver.log.jsonl",
        "case3_qstat": f"{EV}/case3_real_v4_mq36/qstat_xf_1430406.mmaster02.txt",
        "case1_v6_manifest": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P0_case1_singlejob_v6_pathahead_entryq/M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V6_MANIFEST.json",
        "case4_v6_manifest": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P2_case4_singlejob_v6_pathahead_entryq/M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V6_MANIFEST.json",
        "case3_v4_mq36_manifest": "models/pandey_kumar_mode1/336_autonomous_driver_v1/P3_case3_singlejob_v4_mediumq36_entryq/M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V4_MQ36_MANIFEST.json",
        "hpc_job_ledger": "project_coordination/HPC_JOB_LEDGER.csv",
        "current_state": "project_coordination/CURRENT_STATE.md",
    }
    missing = [r for r in rels.values() if not (ROOT / r).is_file()]
    if missing:
        raise SystemExit("missing evidence: " + ", ".join(missing))
    image_manifest = []
    for case, pkg_manifest, rev_label in (
        ("case1_real_v6", "models/pandey_kumar_mode1/336_autonomous_driver_v1/P0_case1_singlejob_v6_pathahead_entryq/M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V6_MANIFEST.json", "C1 V6 package manifest 5BC9BA6F"),
        ("case4_real_v6", "models/pandey_kumar_mode1/336_autonomous_driver_v1/P2_case4_singlejob_v6_pathahead_entryq/M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V6_MANIFEST.json", "C4 V6 package manifest D5503E3A"),
    ):
        d = ROOT / EV / case / "figures/cycle_mesh_damage"
        pkg_sha = sha256_of(pkg_manifest)
        for p in sorted(d.glob("*.png")):
            relp = p.relative_to(ROOT).as_posix()
            is_comp = "composite" in p.name
            image_manifest.append({
                "case_id": case.split("_")[0].upper(),
                "case_dir": case,
                "path": relp,
                "github_blob_url": url(commit, relp),
                "sha256": sha256_of(relp),
                "mesh_source_revision": f"{rev_label} ({pkg_sha[:16]}) / driver v1.1.0 run commit {commit[:12]}",
                "artifact_kind": "per_cycle_mesh_damage_composite" if is_comp else "per_cycle_mesh_damage",
                "phase": "post_solve_receiver_mesh_damage_snapshot",
                "note": (
                    "2x2 composite of accepted/rejected per-cycle mesh+damage snapshots rendered by harvest_autodrv_run.py."
                    if is_comp else
                    "Per-cycle receiver mesh+damage snapshot (SOLVED_PENDING_GATE) rendered from attempts/*/mesh_damage_snapshot.json."
                ),
            })
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": TASK_ID,
        "title": "AUTODRV V6 terminal: C1 5 monotonic cycles (gate rejects rollback below-donor h2/h3), C4 2 accepted cycles holes untouched, C3 V4 MQ36 reproducible 16GB OOM; images published",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/autonomous-driver-v1",
        "commit_sha": commit,
        "model_used": "Command Code coordinator (resumed DeepSeek-authored session)",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": (
                "V6 cosine-fixed runs are terminal: C1 1430404 5 accepted cycles (u2 0.006596->0.007496, "
                "peak RF2 0.88293228 kN, final 59.45 kN 67.34% peak, max 6239 el, 0 healing) stopped at cycle 6 "
                "when new monotonic-u2 gate rejected h2/h3 (U2_END 0.007315/0.007244 below donor 0.007496; h3 "
                "STEP2_U2_DROP 4.607e-07MM); C4 1430405 2 accepted cycles (0.00605->0.00645, peak 0.75992393, "
                "final 0.45790712 kN 60.26% peak, 7/7 holes untouched, max 7164 el, 0 healing) stopped at cycle 3 "
                "(h2/h3 RF2 hold jump -22.2%/-41.8%, h3 damage healing 1, U2 below donor); C3 V4 MQ36 1430406 "
                "Exit137 OOM at 00:26:15 during cycle 1 receiver prep after identical 4671-el coarse donor, "
                "reproducible with V3 MQ36 1430388. No new PBS this turn."
            ),
            "expected_numerical_result": (
                "Independent review of terminal evidence, per-cycle images, gate behavior, and rollback donor "
                "step-back finding; decide next bounded operation for rollback monotonicity and Case 3 OOM."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "MISSING",
        },
        "governance_status": {
            "task": TASK_ID,
            "model_used": "Command Code coordinator (resumed DeepSeek-authored session)",
            "pbs_submissions_this_turn": 0,
            "pbs_submission_note": (
                "No new PBS submitted this session. Terminal jobs 1430404 (C1 V6), 1430405 (C4 V6), 1430406 "
                "(C3 V4 MQ36) were already submitted under HND-AUTODRV-V5-COSINE-STEP2-DEFECT-20261219-001; "
                "no duplicates."
            ),
            "cumulative_pbs_submissions_accounting_only": 184,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "r2_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; max 3 halvings; severance RF2<=5% peak",
            "master_goal_status": "OPEN",
        },
        "terminal_results": {
            "1430404": {
                "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V6", "case": "case1", "queue": "shortq",
                "exit_status": 0, "walltime": "01:08:04", "cput": "01:05:33", "mem_kb": 7922100,
                "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 5, "rejected_attempts": 5,
                "peak_rf2_kN": 0.88293228, "final_rf2_kN": 0.59454584, "final_rf2_pct_of_peak": 67.3376,
                "accepted_u2_mm": [0.006596, 0.006896, 0.007196, 0.007196, 0.007496],
                "max_elems": 6239, "d_healing_accepted": 0, "max_abs_rf2_hold_jump_pct_accepted": 3.2123,
                "termination_reason": "GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW",
                "cycle6": "h0/h1 NONZERO_EXIT; h2 solved ended u2=0.007315 rejected U2_END_BELOW_DONOR_0.007496; h3 solved ended u2=0.007244 rejected STEP2_U2_NON_MONOTONIC; STEP2_U2_DROP_4.607e-07MM; U2_END_BELOW_DONOR_0.007496",
            },
            "1430405": {
                "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V6", "case": "case4", "queue": "shortq",
                "exit_status": 0, "walltime": "01:04:39", "cput": "01:01:06", "mem_kb": 9271024,
                "status": "STOPPED_PHYSICAL_SNAP_EVENT", "accepted_cycles": 2, "rejected_attempts": 4,
                "peak_rf2_kN": 0.75992393, "final_rf2_kN": 0.45790712, "final_rf2_pct_of_peak": 60.257,
                "accepted_u2_mm": [0.00605, 0.00645],
                "max_elems": 7164, "d_healing_accepted": 0, "all_holes_untouched_accepted": True,
                "termination_reason": "GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW",
                "cycle3": "h0/h1 NONZERO_EXIT; h2 rejected RF2_HOLD_JUMP_-22.2034PCT + U2_END_0.006209_BELOW_DONOR_0.00645; h3 rejected RF2_HOLD_JUMP_-41.7951PCT + DAMAGE_HEALING_COUNT_1 + U2_END_0.006115_BELOW_DONOR_0.00645",
            },
            "1430406": {
                "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V4_MQ36", "case": "case3", "queue": "mediumq",
                "exit_status": 137, "walltime": "00:26:15", "cput": "00:24:04", "mem_kb": 16777216,
                "status": "OOM_KILLED_CGROUP_MEMCG", "accepted_cycles": 0,
                "coarse_donor": {"cutoff_inc": 426, "u2_mm": 0.042526627, "max_d": 0.30019026, "elems": 4671, "rf2_kN": 3.3764779},
                "cycle1_target_u2_mm": 0.067526627,
                "note": "Reproducible identical OOM with V3 MQ36 1430388; 36h walltime does not mitigate 16GB cap.",
            },
        },
        "findings": {
            "cosine_fix_verified": "Accepted V6 cycles advance monotonically in Step-2 u2 and show 0 healing; C1 reached 5 accepted cycles, C4 2 accepted cycles with holes untouched.",
            "rollback_donor_stepback": "At halving_level>=2 the rollback donor step-back selects donor Step-2 inc 100/2^h (inc 25/12/10), whose u2 lies below the last accepted donor end; retries then target/end below donor and the monotonic-u2 gate rejects them -> STOPPED_PHYSICAL_SNAP_EVENT. Cycle 4 h1 accepted with u2_start 0.007046 < previous accepted end 0.007196 but u2_end equal.",
            "tiny_drop_gate": "h3 STEP2_U2_DROP 4.607e-07 mm (~0.006% u2) flagged by strict non-monotonic gate; precision policy item.",
            "case3_oom_reproducible": "Case 3 receiver cycle-1 preparation exceeds 16GB after a clean 4671-el coarse donor; needs reviewed memory-limit or receiver-memory fix.",
        },
        "image_manifest": image_manifest,
        "image_manifest_note": (
            "18 commit-pinned PNGs: C1 10 per-cycle + 2x2 composite (11), C4 6 per-cycle + 2x2 composite (7); "
            "Case 3 has 0 images (OOM before cycle snapshot). All generated by harvest_autodrv_run.py from "
            "attempts/*/mesh_damage_snapshot.json and verified in repo at commit."
        ),
        "model_usage": {
            "coordinator_sole_writer": "Command Code coordinator (resumed DeepSeek-authored session)",
            "free_subagents": "none dispatched this turn",
        },
        "evidence_urls": {k: url(commit, v) for k, v in rels.items()},
        "evidence_sha256": {k: sha256_of(v) for k, v in rels.items()},
        "requested_review": {
            "decision_type_A_permission": "Review and direct the next bounded operation; no new PBS submitted this turn.",
            "decision_type_B_scientific_acceptance": "Accept V6 terminal evidence, per-cycle images, monotonic gate behavior, and Case 3 OOM finding.",
            "decision_type_C_overall_goal": "Master goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 remains OPEN.",
            "question": (
                "V6 corrected runs are terminal and harvested: C1 1430404 5 accepted monotonic cycles (RF2 "
                "0.8829 kN peak -> 0.5945 kN 67.34% peak; max 6239 el; 0 healing), stopped cycle 6 when the "
                "monotonic-u2 gate rejected rollback h2/h3 whose donor step-back placed u2 below the accepted "
                "donor; C4 1430405 2 accepted cycles (peak 0.7599 kN -> 0.4579 kN 60.26% peak; 7/7 holes "
                "untouched; max 7164 el; 0 healing), stopped cycle 3 with gate breach; C3 V4 MQ36 1430406 "
                "F Exit137 OOM at 00:26:15 during cycle 1 receiver prep after identical coarse donor, "
                "reproducible with V3 MQ36 1430388. Per-cycle images and composites are published. Please review "
                "images/evidence and direct next steps for rollback monotonicity and Case 3 memory. Master OPEN; no GOAL_COMPLETE."
            ),
            "model_used": "Command Code coordinator (resumed DeepSeek-authored session)",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body), "commit", commit, "images", len(image_manifest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
