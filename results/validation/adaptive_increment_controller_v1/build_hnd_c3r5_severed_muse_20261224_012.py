#!/usr/bin/env python3
"""Build HND-AUTODRV-C3R5-SEVERED-MUSE-20261224-012 with HTTP-200 verified GitHub URLs."""
import hashlib
import json
import subprocess
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

R = Path(r"D:\Master thesis\autonomous-driver-v1")
FULL_COMMIT = subprocess.check_output(["git", "-C", str(R), "rev-parse", "HEAD"], text=True).strip()
HND = "HND-AUTODRV-C3R5-SEVERED-MUSE-20261224-012"
TASK = "AUTODRV_C3R5_SEVERED_MUSE_20261224_012"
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
        "case_id": case,
        "path": rel,
        "repository_path": rel,
        "github_blob_url": BASE + rel,
        "sha256": sha(p),
        "artifact_kind": kind,
        "mime_type": mime,
        "mesh_source_revision": f"V21DISC4L0 R5 lvl6; commit {FULL_COMMIT}",
    }


images = [
    art("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle54_mesh_only.png", "C3_R5_cycle54_mesh_only_final"),
    art("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle54_damage_only.png", "C3_R5_cycle54_damage_only_final"),
    art("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle53_mesh_only.png", "C3_R5_cycle53_mesh_only"),
    art("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle53_damage_only.png", "C3_R5_cycle53_damage_only"),
    art("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle52_mesh_only.png", "C3_R5_cycle52_mesh_only"),
    art("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle52_damage_only.png", "C3_R5_cycle52_damage_only"),
]

data_urls = [
    BASE + "results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R5_RF_u_from_zero_20261224.csv",
    BASE + "results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R5_HARVEST_20261224.json",
    BASE + "results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R5_all_cycles_separate_frames_20261224.json",
]


def check(url: str):
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        return urllib.request.urlopen(req, timeout=30).status
    except Exception as ex:
        return str(ex)


all_urls = [im["github_blob_url"] for im in images] + data_urls
with ThreadPoolExecutor(max_workers=6) as ex:
    st = list(ex.map(check, all_urls))
bad = [(u, s) for u, s in zip(all_urls, st) if s != 200]
if bad:
    print("BAD_URLS", bad)
    raise SystemExit(1)
print(f"verified {len(all_urls)} URLs HTTP 200 at {FULL_COMMIT}")

harvest = json.loads((R / "results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R5_HARVEST_20261224.json").read_text(encoding="utf-8"))

payload = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": HND,
    "task_id": TASK,
    "title": "24 Dec 2026 MILESTONE: C3 R5 1431436 COMPLETED_SEVERANCE Exit0 (c54 0.003026kN = 0.0747% peak, tip [65.0,55.0], 47561 elems, 0 healing, 0 R5 rej) + C2 tail 1431430 harvested; ALL 4 CASES SEVERED <=0.26% peak! BAND8 1431457 R 02:52 inc94",
    "branch": "exp/autonomous-driver-v1",
    "commit_sha": FULL_COMMIT,
    "model_used": "Gemini Helium (High) coordinator Agent2; research subagent (flash) for C3 render/CSV schema check; hidden PowerShell; guarded SSH & bridge publisher.",
    "cases": {
        "C3_R5_1431436": {
            "pbs_state": "F",
            "exit_status": 0,
            "exec_host": "mnode043/0",
            "walltime": "03:00:24",
            "walltime_sec": 10824,
            "cput": "02:57:35",
            "mem_kb": 26040340,
            "status": harvest["status"],
            "termination_reason": harvest["termination_reason"],
            "severance_achieved": True,
            "severance_threshold_kN": harvest["severance_threshold_kN"],
            "accepted_cycles": 54,
            "rejected_attempts_count": 7,
            "r5_rejected_attempts_count": 0,
            "interrupted_attempts_count": 0,
            "rejected_note": "7 historical R4 rejections only (c05 att01..04 hold -7.1345%, c50 att01..03 PATH_TIP_JUMP 14.87/13.44/10.08mm); ZERO rejections in R5 c52-c54.",
            "peak_rf2_kN": harvest["peak_rf2_kN"],
            "final_cycle": 54,
            "final_attempt_id": "cycle54_att01_h0_r3",
            "final_u2_mm": harvest["final_u2_mm"],
            "final_rf2_kN": harvest["final_rf2_kN"],
            "final_rf2_pct_of_peak": harvest["final_rf2_pct_of_peak"],
            "final_mesh_stats": harvest["final_mesh_stats"],
            "r5_cycles_trajectory": [
                {"cycle": 51, "rf2_kN": 1.6847944, "pct_peak": 41.5673, "elems": 33566, "status": "ACCEPTED (R4 baseline)"},
                {"cycle": 52, "rf2_kN": 1.3632922, "pct_peak": 33.6352, "elems": 37761, "status": "ACCEPTED_SNAP_EXCEPTION (-8.6896%, E_fr +4.6849%)"},
                {"cycle": 53, "rf2_kN": 1.0459511, "pct_peak": 25.8057, "elems": 42267, "status": "ACCEPTED_SNAP_EXCEPTION (-7.3923%, E_fr +2.7357%)"},
                {"cycle": 54, "rf2_kN": 0.0030264344, "pct_peak": 0.0747, "elems": 47561, "status": "ACCEPTED_SNAP_EXCEPTION (-6.0365%, E_fr +1.7145%, tip=[65.0,55.0])"},
            ],
            "holes_untouched_all_checked": True,
            "max_d_healing_accepted": 0,
            "max_h_healing_accepted": 0,
            "accepted_snaps_count": harvest["accepted_snaps_count"],
            "accepted_snaps": harvest["accepted_snaps"],
            "cost_breakdown_sec": harvest["cost_breakdown"],
            "r5_fix": harvest["r5_fix_summary"],
            "rf_u_csv": harvest["rf_u_csv"],
            "rf_u_csv_rows_incl_donor": harvest["rf_u_csv_rows_incl_donor"],
            "donor_curve_points": harvest["donor_curve_points"],
            "donor_start_point": harvest["donor_start_point"],
            "harvest_json": "results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R5_HARVEST_20261224.json",
            "frames_manifest": harvest["frames_manifest"],
            "frames_count": 54,
            "png_files_count": 108,
        },
        "ALL_4_CASES_SEVERED_SUMMARY": {
            "C1_TAIL_1431429": "c40, RF2=0.001920 kN (0.255% peak), 16,357 elems, 0 healing (accepted HND 010)",
            "C2_R14_1431417_and_TAIL_1431430": "R14 c23 preserved RF2=0.000457 kN (0.0843% peak), 0 healing; tail 1431430 harvested commit 771a655d9 (c24 0.00527% reloading floor disclosed, accepted HND 011)",
            "C3_R5_1431436": "c54, RF2=0.003026 kN (0.0747% peak), 47,561 elems, tip=[65.0,55.0], 0 healing, 0 R5 rej (THIS HANDOFF)",
            "C4_R5_TAIL_1431428": "c55, RF2=0.000791 kN (0.1091% peak), 23,644 elems, 0 healing, 0 tail rej (accepted HND 011)",
        },
        "BAND8_1431457_NORMAL_CASE3": {
            "state": "R",
            "queue": "longq",
            "exec_host": "mnode003/0",
            "elapsed": "02:52:19",
            "mem_kb": 6465312,
            "step2_inc": 94,
            "step2_time": 0.0940,
            "cutbacks": 0,
            "note": "Running cleanly in separate exp/normal-baselines-20261217 worktree; untouched.",
        },
    },
    "image_manifest": images,
    "report_artifacts": {
        "base_url": BASE,
        "c3_r5_rf_u_csv_url": data_urls[0],
        "c3_r5_harvest_url": data_urls[1],
        "c3_r5_frames_manifest_url": data_urls[2],
    },
    "governance_status": {
        "master_goal_status": "OPEN",
        "tolerances_unchanged": "Canonical severance=5%, hold +-5%, healing==0, DONOR_H_GUARD h<=0.1425, PATH_AHEAD_GUARD unchanged; no hard-coded crack path.",
    },
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "normal_baseline_diagnosis_and_rerun",
        "numerical_uncertainty": "All 4 autonomous-driver cases (C1/C2/C3/C4) now severed <=0.255% peak with 0 healing; Normal C3 BAND8 (1431457) still running at Step-2 inc 94 (t=0.094, 0 cutbacks) for baseline comparison.",
        "expected_numerical_result": "Accept C3 R5 c54 severance (0.0747% peak, tip at x=65mm exit, 0 healing, 0 R5 rejections) and confirm next step (monitor BAND8 1431457 / finalize comparison tables once BAND8 finishes).",
        "indicator_type": "METHOD_C_COMBINED_DRIVER",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "MISSING",
    },
    "requested_review": {
        "decision_type_B_scientific_acceptance": "Review C3 R5 1431436 COMPLETED_SEVERANCE (c54 0.003026 kN = 0.0747% peak, 47561 elems, tip=[65.0,55.0], 0 healing, 7 disclosed snaps, 0 R5 rejections / 7 historical R4 rejections, cost incl. rejected 97909.14s / R5 10817.58s, RF-u CSV from (0,0) 506 rows, 108 separate PNG frames c1-c54) and C2 tail 1431430 harvest commit 771a655d9.",
        "decision_type_C_overall_goal": "All 4 autonomous-driver cases (C1/C2/C3/C4) are now severed <=0.255% peak with 0 healing! Confirm whether any further autonomous-driver job is needed and state exact next step while Normal C3 BAND8 1431457 finishes (master remains OPEN until BAND8 / independent final acceptance).",
    },
}

out = R / "project_coordination/bridge_thesis_review" / f"{HND}.request-draft.txt"
out.write_text(
    f"[BRIDGE_HANDOFF_ID={HND}]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n"
    + json.dumps(payload, indent=2)
    + "\n",
    encoding="utf-8",
    newline="\n",
)
print(out, out.stat().st_size, "images", len(images), "urls", len(all_urls))
