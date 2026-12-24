#!/usr/bin/env python3
"""Build HND-AUTODRV-C1C2C3C4-TAIL-MUSE-20261224-009 request draft with HTTP-200 verified URLs."""
import hashlib, json, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

R = Path(r"D:\Master thesis\autonomous-driver-v1")
COMMIT = "bae8c11f6"
# Resolve full SHA
import subprocess
FULL_COMMIT = subprocess.check_output(["git", "-C", str(R), "rev-parse", "HEAD"], text=True).strip()
HND = "HND-AUTODRV-C1C2C3C4-TAIL-MUSE-20261224-009"
TASK = "AUTODRV_C1C2C3C4_TAIL_AND_C3R5_HANDOFF_20261224_009"
BASE = f"https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/{FULL_COMMIT}/"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def art(case: str, rel: str, kind: str, mime: str = "image/png"):
    p = R / rel
    return {
        "case_id": case,
        "path": rel,
        "repository_path": rel,
        "github_blob_url": BASE + rel,
        "sha256": sha(p),
        "artifact_kind": kind,
        "mime_type": mime,
        "mesh_source_revision": f"V21DISC4L0 family; commit {FULL_COMMIT}",
    }


images = [
    art("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle50_mesh_only.png", "C3_R4_cycle50_mesh_only"),
    art("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle50_damage_only.png", "C3_R4_cycle50_damage_only"),
    art("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle51_mesh_only.png", "C3_R4_cycle51_mesh_only_latest_accepted"),
    art("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle51_damage_only.png", "C3_R4_cycle51_damage_only_latest_accepted"),
]


def check(im):
    try:
        req = urllib.request.Request(im["github_blob_url"], method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        return urllib.request.urlopen(req, timeout=30).status
    except Exception as ex:
        return str(ex)


with ThreadPoolExecutor(max_workers=4) as ex:
    statuses = list(ex.map(check, images))
bad = [(im["path"], s) for im, s in zip(images, statuses) if s != 200]
if bad:
    print("BAD_URLS", bad)
    raise SystemExit(1)
print(f"verified {len(images)} artifact URLs HTTP 200 at {FULL_COMMIT}")

payload = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": HND,
    "task_id": TASK,
    "title": "24 Dec 2026 Agent2 status & confirmation: C1/C2/C4 near-zero RF tail jobs live (C4 at 0.133% peak, C1 at 0.411%), C3 R4 failed c52 DONOR_H_GUARD (51 accepted, 41.57% peak), C3 R5 1431436 resumed c51 lvl6",
    "branch": "exp/autonomous-driver-v1",
    "commit_sha": FULL_COMMIT,
    "model_used": "Gemini Helium (High) coordinator Agent2; research subagent (flash) for read-only audits; hidden PowerShell; guarded SSH & bridge publisher.",
    "cases": {
        "C1_TAIL": {
            "job_id": "1431429.mmaster02",
            "state": "R shortq (16GB/12h, 00:32 elapsed)",
            "resume_from_cycle": 21,
            "baseline_c21_rf2_kN": 0.00387053,
            "baseline_c21_pct_peak": 0.514,
            "latest_accepted_cycle": 24,
            "latest_rf2_kN": 0.0030970679,
            "latest_pct_peak": 0.4113,
            "in_progress": "cycle25_att01_h0_r1",
            "target_rf2_pct_peak": 0.05,
            "config": "case1_v17.json",
            "note": "Opt-in rf_tail_extension enabled; canonical 5% severance gate unchanged."
        },
        "C2_R14_TAIL": {
            "job_id": "1431430.mmaster02",
            "state": "Q mediumq (64GB/36h)",
            "resume_from_cycle": 23,
            "baseline_c23_rf2_kN": 0.00045687845,
            "baseline_c23_pct_peak": 0.0843,
            "target_rf2_pct_peak": 0.01,
            "config": "case2_v25.json",
            "run_dir_isolation": "Clean dedicated run_dir mode1_autodrv_c2_singlejob_v21disc4l0_r14_tail_entryq seeded from pre_resume_backups/cycle21_20261224T053359Z + donor/coarse_donor + attempts/cycle23_att01_h0_r1; R14 and R15 preserved untouched."
        },
        "C3": {
            "R4_1431324_failed": {
                "pbs_state": "F",
                "exit_status": 1,
                "walltime": "10:55:26",
                "obittime_utc": "2026-12-24T08:09:30Z",
                "accepted_cycles": 51,
                "latest_accepted": {
                    "cycle": 51,
                    "attempt_id": "cycle51_att01_h0_r2",
                    "u2_end_mm": 0.21200596,
                    "rf2_end_kN": 1.6847944,
                    "rf2_pct_of_peak": 41.5673,
                    "peak_rf2_kN": 4.0531747,
                    "elems": 33566,
                    "tip_x_mm": 52.062743638,
                    "tip_y_mm": 52.943534907,
                    "rf2_hold_end_jump_pct": -0.0185,
                    "d_healing_count": 0,
                    "h_healing_count": 0,
                    "holes_untouched": True
                },
                "rejected_attempts": 7,
                "rejected_summary": "c05 att01-04 (RF2_HOLD_JUMP_-7.1345PCT); c50 att01-03 (PATH_TIP_JUMP_14.87/13.44/10.08MM_GT_10MM)",
                "failure_error": "RuntimeError: DONOR_H_GUARD_UNSATISFIED at c52 prep (h_max=0.252796 > 0.1425, iterations_used=4, cap=4, eid=15162 at (53.461,52.344) right of central hole in coarse Q4 region)",
                "offline_verification": "cycle51 snapshot: lvl=4 FAIL (0.258047), lvl=5 FAIL (0.155687), lvl=6/max_ref_iter=6 PASS DONOR_H_GUARD_AFTER (no gate weakening)",
                "separate_frames": "102 PNGs (cycles 1-51 mesh-only and damage-only)"
            },
            "R5_1431436_submitted": {
                "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R5_MQ64",
                "state": "Q mediumq (64GB/36h)",
                "resume_from_cycle": 51,
                "target_u2_mm": 0.21200596,
                "config": "case3_v14.json",
                "changes": "allowed_max_level 4->6, max_refinement_iterations 5->6, max_cycles 80->100, iteration_cap 90->120; all gates/disc/donor/UEL unchanged."
            }
        },
        "C4_R5_TAIL": {
            "job_id": "1431428.mmaster02",
            "state": "R mediumq (64GB/36h, 01:51 elapsed)",
            "resume_from_cycle": 31,
            "baseline_c31_rf2_kN": 0.026873496,
            "baseline_c31_pct_peak": 3.7069,
            "latest_accepted_cycle": 39,
            "latest_rf2_kN": 0.00096351473,
            "latest_pct_peak": 0.1329,
            "in_progress": "cycle40_att01_h0_r4",
            "target_rf2_pct_peak": 0.05,
            "config": "case4_v20.json",
            "note": "30x RF2 drop in 8 clean cycles toward <=0.05% peak."
        }
    },
    "other_jobs": {
        "1431420": "Normal C3 BAND6 R longq (16GB, 03:27 elapsed, other worktree)"
    },
    "image_manifest": images,
    "report_artifacts": {
        "base_url": BASE,
        "c3_r4_failure_harvest": "results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R4_FAILURE_HARVEST_20261224.json",
        "c3_r4_frames_manifest": "results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R4_all_cycles_separate_frames_20261224.json",
        "c3_r5_package_build": "results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R5_PACKAGE_BUILD_20261224.json",
        "c1_tail_build": "results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_TAIL_PACKAGE_BUILD_20261224.json",
        "c2_r14_tail_build": "results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R14_TAIL_PACKAGE_BUILD_20261224.json",
        "c4_r5_tail_build": "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R5_TAIL_PACKAGE_BUILD_20261224.json",
        "driver_rf_tail_test": "results/validation/adaptive_increment_controller_v1/tests/test_autonomous_driver_rf_tail_extension.py"
    },
    "governance_status": {
        "master_goal_status": "OPEN",
        "tolerances_unchanged": "Canonical severance.rf2_fraction_of_peak=0.05 unchanged; opt-in rf_tail_extension only accepts target in (0, 0.05). Hold gate +/-5%, healing==0, DONOR_H_GUARD h<=l0/2, PATH_AHEAD_GUARD unchanged. No hard-coded crack path.",
        "c2_r15_open_item": "HND 008 noted diagnosing C2 R15 c23 DOF3 pinning/sliver divergence separately from R14; confirm whether to prioritize that offline diagnosis while 1431428/1431429/1431430/1431436 run."
    },
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "normal_baseline_diagnosis_and_rerun",
        "numerical_uncertainty": "C3 R5 (1431436) queued with allowed_max_level=6 to pass DONOR_H_GUARD past central hole toward right edge (x=52.06/65mm, 41.57% peak); C1 (1431429, 0.411%), C2 R14 (1431430, 0.084%), and C4 (1431428, 0.133%) extending RF tails toward 0.05%/0.01%/0.05% peak.",
        "expected_numerical_result": "C3 reaches severance (RF2<=5% peak); C1/C2/C4 RF tails converge near-zero (<=0.05%/0.01%/0.05% peak) with healing==0.",
        "indicator_type": "METHOD_C_COMBINED_DRIVER",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "MISSING"
    },
    "requested_review": {
        "decision_type_B_scientific_acceptance": "Review C3 R4 failure harvest (c51 41.57% peak, c52 DONOR_H_GUARD h_max=0.2528), offline lvl=4/5/6 verification, C3 R5 (1431436) resume from c51, and C1/C2/C4 opt-in near-zero RF tail extension jobs (1431429/1431430/1431428).",
        "decision_type_C_overall_goal": "Master OPEN; confirm whether Agent2 may pause/wait for running HPC jobs or should run offline C2 R15 c23 DOF3/sliver diagnosis next. Return json-fenced INDEPENDENT_STRUCTURED_REVIEW_V1 response with decision, action, review_summary, evidence, gaps, master_goal_status, next_instruction_to_antigravity, and next_operation."
    }
}

out = R / "project_coordination/bridge_thesis_review" / f"{HND}.request-draft.txt"
out.write_text(f"[BRIDGE_HANDOFF_ID={HND}]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
print(out, out.stat().st_size, "images", len(images))
