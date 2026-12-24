#!/usr/bin/env python3
"""Build HND-AUTODRV-C4TAIL-DONE-MUSE-20261224-011 with HTTP-200 verified GitHub URLs."""
import hashlib, json, subprocess, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

R = Path(r"D:\Master thesis\autonomous-driver-v1")
FULL_COMMIT = subprocess.check_output(["git", "-C", str(R), "rev-parse", "HEAD"], text=True).strip()
HND = "HND-AUTODRV-C4TAIL-DONE-MUSE-20261224-011"
TASK = "AUTODRV_C4TAIL_DONE_MUSE_20261224_011"
BASE = f"https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/{FULL_COMMIT}/"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def art(case: str, rel: str, kind: str, mime: str = "image/png"):
    p = R / rel
    return {
        "case_id": case, "path": rel, "repository_path": rel,
        "github_blob_url": BASE + rel, "sha256": sha(p),
        "artifact_kind": kind, "mime_type": mime,
        "mesh_source_revision": f"V21DISC4L0 family; commit {FULL_COMMIT}",
    }


images = [
    art("C4", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C4_R5_TAIL/C4_R5_TAIL_cycle55_mesh_only.png", "C4_R5_TAIL_cycle55_mesh_only"),
    art("C4", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C4_R5_TAIL/C4_R5_TAIL_cycle55_damage_only.png", "C4_R5_TAIL_cycle55_damage_only"),
    art("C4", "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R5_TAIL_fullRF_donor_cycles1_55_RFu_mesh_damage_20261224.mp4", "C4_R5_TAIL_fullRF_donor_cycles1_55_video", "video/mp4"),
]


def check(im):
    try:
        req = urllib.request.Request(im["github_blob_url"], method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        return urllib.request.urlopen(req, timeout=30).status
    except Exception as ex:
        return str(ex)


with ThreadPoolExecutor(max_workers=3) as ex:
    st = list(ex.map(check, images))
bad = [(im["path"], s) for im, s in zip(images, st) if s != 200]
if bad:
    print("BAD_URLS", bad)
    raise SystemExit(1)
print(f"verified {len(images)} artifact URLs HTTP 200 at {FULL_COMMIT}")

payload = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": HND,
    "task_id": TASK,
    "title": "24 Dec 2026 C4 R5 TAIL 1431428 finished Exit0 (c55 0.000791kN = 0.1091% peak, beats Normal C4 0.1099%, 0 healing, 0 tail rej) + full-RF 1-55 video; C3 R5 1431436 c52 solving inc9/10 0 cutbacks; C2 R14 TAIL 1431430 c24 h3",
    "branch": "exp/autonomous-driver-v1",
    "commit_sha": FULL_COMMIT,
    "model_used": "Gemini Helium (High) coordinator Agent2; research subagent (flash) for C4 cost/healing/snap forensic audit; hidden PowerShell; guarded SSH & bridge publisher.",
    "cases": {
        "C4_R5_TAIL_1431428": {
            "pbs_state": "F", "exit_status": 0, "walltime": "04:56:45", "walltime_sec": 17805,
            "cput": "04:49:48", "mem_kb": 46096436,
            "status": "STOPPED_MAX_CYCLES", "termination_reason": "ACCEPTED_CYCLES_REACHED_MAX_CYCLES",
            "canonical_severance_already_reached": True,
            "tail_target_pct_peak": 0.05, "tail_target_reached": False,
            "accepted_cycles": 55, "final_attempt_id": "cycle55_att01_h0_r4",
            "baseline_c31_rf2_kN": 0.026873496, "baseline_c31_pct_peak": 3.7069,
            "final_c55_u2_mm": 0.0082700653, "final_c55_rf2_kN": 0.00079060325,
            "final_c55_pct_peak": 0.1091, "peak_rf2_kN": 0.72496766,
            "final_elems": 23644, "q4": 7751, "t3": 15893, "n_nodes": 16462,
            "holes_untouched": True, "max_d_healing_accepted": 0, "max_h_healing_accepted": 0,
            "accepted_snaps": [
                {"cycle": 6, "attempt_id": "cycle06_att04_h1_r1", "status": "ACCEPTED_DOCUMENTED_SNAP", "rf2_hold_end_jump_pct": -7.301},
                {"cycle": 31, "attempt_id": "cycle31_att01_h1_r3", "status": "ACCEPTED_SNAP_EXCEPTION", "rf2_hold_end_jump_pct": -5.9347},
                {"cycle": 32, "attempt_id": "cycle32_att01_h0_r4", "status": "ACCEPTED_SNAP_EXCEPTION", "rf2_hold_end_jump_pct": -10.0659}
            ],
            "rejected_attempts": 2, "rejected_note": "Historical cycle06 att01/att02 only (RF2_HOLD_JUMP_-7.3010PCT); 1 historical interrupted cycle06_att03_h2; ZERO rejections in tail cycles c32-c55.",
            "cost_all_59_rows_sec": {"abaqus_solve": 44961.32, "preprocess": 2165.02, "postprocess": 3785.74, "total_incl_rejected": 50912.53},
            "cost_tail_c32_c55_sec": {"abaqus_solve": 14906.36, "preprocess": 1192.94, "postprocess": 1698.37, "total": 17797.85},
            "cost_rejected_sec": {"abaqus_solve": 1615.14, "preprocess": 113.44, "postprocess": 101.81, "total": 1830.41},
            "normal_c4_comparison": {"rf2_kN": 0.00081367231, "pct_peak": 0.1099, "u2_mm": 0.010105413},
            "rf_u_csv": "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R5_TAIL_RF_u_20261224.csv",
            "harvest_json": "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R5_TAIL_HARVEST_20261224.json",
            "full_rf_video_mp4": "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R5_TAIL_fullRF_donor_cycles1_55_RFu_mesh_damage_20261224.mp4"
        },
        "C1_TAIL_1431429": "Accepted in HND 010 (c40 0.001920kN = 0.255% peak, matches Normal C1 0.2471%, 0 healing); no further C1 job.",
        "C2_R14_TAIL_1431430": {
            "state": "R mediumq mnode012/9 (00:50 elapsed)",
            "current": "cycle24_att04_h3_r2 (final halving)",
            "finding": "c24 att01/att02 solved to 0.00002858kN (0.00527% peak!), 0 healing, |E_fr|=0.48%, rejected only because at pure k_res=1e-7 stiffness linear reloading raises RF2 slightly (2.804e-5 -> 2.858e-5 kN, triggering RF2_NOT_FALLING after -93.86% hold drop). R14 0.0843% severance stays preserved."
        },
        "C3_R5_1431436": {
            "state": "R mediumq mnode043/0 (00:18 elapsed)",
            "milestone": "lvl=6 DONOR_H_GUARD PASSED ON HPC (37,761 elems, 0 hanging ties, 3/3 holes untouched)! Abaqus solving cycle52_att01_h1_r3: Step-1 Hold at inc 9/10 (t=0.900, 0 cutbacks)."
        }
    },
    "image_manifest": images,
    "report_artifacts": {
        "base_url": BASE,
        "c4_r5_tail_harvest": "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R5_TAIL_HARVEST_20261224.json",
        "c4_r5_tail_rf_u_csv": "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R5_TAIL_RF_u_20261224.csv",
        "c4_r5_tail_video_json": "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R5_TAIL_fullRF_donor_cycles1_55_RFu_mesh_damage_20261224.json"
    },
    "governance_status": {
        "master_goal_status": "OPEN",
        "tolerances_unchanged": "Canonical severance=5% unchanged; healing==0; no gate weakening; no hard-coded crack path."
    },
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "normal_baseline_diagnosis_and_rerun",
        "numerical_uncertainty": "C4 c55 at 0.1091% peak (0.05% target not reached, stopped max_cycles=55); C3 R5 1431436 actively solving c52 Step-1 inc9/10 toward severance; C2 tail 1431430 hitting pure k_res reloading floor at 0.00527% peak.",
        "expected_numerical_result": "Accept C4 c55 (beats Normal C4 0.1099%), accept C2 R14 0.0843% (note 0.00527% solved reloading floor), and monitor C3 R5 1431436 to severance RF2<=5% peak.",
        "indicator_type": "METHOD_C_COMBINED_DRIVER",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "MISSING"
    },
    "requested_review": {
        "decision_type_B_scientific_acceptance": "Review C4 R5 TAIL 1431428 completion (c55 0.000791kN = 0.1091% peak, beats Normal C4 0.1099%, 0 healing, 0 tail rejections, 3 disclosed snaps, cost incl. rejected 50912.5s, CSV/frames/full-RF 1-55 MP4) and C3 R5 c52 lvl=6 HPC pass.",
        "decision_type_C_overall_goal": "Master OPEN; confirm whether C4 c55 and C2 R14 (no further C2/C4 jobs) are sufficient while continuing to monitor C3 R5 1431436 to severance."
    }
}
out = R / "project_coordination/bridge_thesis_review" / f"{HND}.request-draft.txt"
out.write_text(f"[BRIDGE_HANDOFF_ID={HND}]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
print(out, out.stat().st_size, "images", len(images))
