#!/usr/bin/env python3
"""Build HND-AUTODRV-C1TAIL-DONE-MUSE-20261224-010 with HTTP-200 verified URLs."""
import hashlib, json, subprocess, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

R = Path(r"D:\Master thesis\autonomous-driver-v1")
FULL_COMMIT = subprocess.check_output(["git", "-C", str(R), "rev-parse", "HEAD"], text=True).strip()
HND = "HND-AUTODRV-C1TAIL-DONE-MUSE-20261224-010"
TASK = "AUTODRV_C1TAIL_DONE_MUSE_20261224_010"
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
    art("C1", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C1_TAIL/C1_TAIL_cycle40_mesh_only.png", "C1_TAIL_cycle40_mesh_only"),
    art("C1", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C1_TAIL/C1_TAIL_cycle40_damage_only.png", "C1_TAIL_cycle40_damage_only"),
]


def check(im):
    try:
        req = urllib.request.Request(im["github_blob_url"], method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        return urllib.request.urlopen(req, timeout=30).status
    except Exception as ex:
        return str(ex)


with ThreadPoolExecutor(max_workers=2) as ex:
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
    "title": "24 Dec 2026 C1 TAIL 1431429 finished Exit0 (c40 0.001920kN = 0.255% peak, matches Normal C1 0.001960kN); C2 R14 TAIL 1431430 RUNNING; C4 R5 TAIL 1431428 at c51 (0.1147% peak); C2 R15 offline diagnosis pushed",
    "branch": "exp/autonomous-driver-v1",
    "commit_sha": FULL_COMMIT,
    "model_used": "Gemini Helium (High) coordinator Agent2; research subagent (flash) for offline C2 R15 diagnosis; hidden PowerShell; guarded SSH & bridge publisher.",
    "cases": {
        "C1_TAIL_1431429": {
            "pbs_state": "F", "exit_status": 0, "walltime": "02:49:18", "cput": "02:43:54",
            "status": "STOPPED_MAX_CYCLES", "termination_reason": "ACCEPTED_CYCLES_REACHED_MAX_CYCLES",
            "canonical_severance_already_reached": True,
            "accepted_cycles": 40, "rejected_attempts": 0,
            "baseline_c21_rf2_kN": 0.00387053, "baseline_c21_pct_peak": 0.514,
            "final_c40_u2_mm": 0.00835, "final_c40_rf2_kN": 0.0019199938, "final_c40_pct_peak": 0.255,
            "final_c40_elems": 16357, "max_d_healing_accepted": 0, "max_h_healing_accepted": 0,
            "normal_c1_comparison": {"rf2_kN": 0.0019597322, "pct_peak": 0.2471, "u2_mm": 0.009734},
            "rf_u_csv": "results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_TAIL_RF_u_20261224.csv",
            "harvest_json": "results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_TAIL_HARVEST_20261224.json"
        },
        "C2_R14_TAIL_1431430": {
            "state": "R mediumq mnode012/9 (just started 10:59 UTC)",
            "resume_from_cycle": 23, "in_progress": "cycle24_att01_h0_r2",
            "target_u2_mm": 0.0080151429, "baseline_c23_rf2_kN": 0.00045687845,
            "baseline_c23_pct_peak": 0.0843, "target_rf2_pct_peak": 0.01,
            "tail_extension_active": True
        },
        "C2_R15_OFFLINE_DIAGNOSIS": {
            "report": "results/validation/adaptive_increment_controller_v1/C2_R15_C23_DOF3_SLIVER_DIAGNOSIS_20261224.md",
            "root_cause": "t-independent CONST_HOLD (1.0 from t=0) in Step-1-Hold caused node 4057 (d=0.2718, 0.0025mm above 0.75W band corner) to oscillate across IENFORCE C_V=0 kink; cutbacks and h0..h3 repeated identical system (250 iters/10 cutbacks). 0.75W band also added 57 <20deg (13 T3 <10deg) boundary slivers along fixed x=1.0, none touching d>=0.80 distal nodes.",
            "proposed_fix": "Ramp CONST_HOLD over t=[0,0.5] then hold 1.0 over [0.5,1.0] in write_cycle_deck; optionally 1D tangential sliding on non-BC outer edges. Ready if any active run hits Step-1 shock; R14 preserved."
        },
        "C3_R5_1431436": {
            "state": "Q mediumq 64GB", "resume_from_cycle": 51,
            "allowed_max_level": 6, "max_refinement_iterations": 6, "max_cycles": 100
        },
        "C4_R5_TAIL_1431428": {
            "state": "R mediumq (04:07 elapsed)", "accepted_cycles": 51,
            "latest_rf2_kN": 0.00083128243, "latest_pct_peak": 0.1147,
            "normal_c4_comparison": {"rf2_kN": 0.00081367231, "pct_peak": 0.1099},
            "in_progress": "cycle52_att01_h0_r4", "eta_to_c55_min": 35
        }
    },
    "other_jobs": {"1431420": "Normal C3 BAND6 R longq (05:43 elapsed, other worktree)"},
    "image_manifest": images,
    "report_artifacts": {
        "base_url": BASE,
        "c1_tail_harvest": "results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_TAIL_HARVEST_20261224.json",
        "c1_tail_rf_u_csv": "results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_TAIL_RF_u_20261224.csv",
        "c2_r15_diagnosis": "results/validation/adaptive_increment_controller_v1/C2_R15_C23_DOF3_SLIVER_DIAGNOSIS_20261224.md"
    },
    "governance_status": {
        "master_goal_status": "OPEN",
        "tolerances_unchanged": "Canonical severance=5% unchanged; healing==0; no gate weakening; no hard-coded crack path."
    },
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "normal_baseline_diagnosis_and_rerun",
        "numerical_uncertainty": "C1 TAIL c40 reached 0.255% peak (0.001920kN vs Normal C1 0.001960kN=0.2471%); C4 TAIL c51 at 0.1147% peak (~35 min to c55); C2 R14 TAIL started c24; C3 R5 queued for severance.",
        "expected_numerical_result": "Accept C1 c40 (or direct further extension if wanted); monitor C4 c55, C2 tail, and C3 R5 to completion.",
        "indicator_type": "METHOD_C_COMBINED_DRIVER",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "MISSING"
    },
    "requested_review": {
        "decision_type_B_scientific_acceptance": "Review C1 TAIL 1431429 completion (c40 0.001920kN = 0.255% peak, 0 healing/0 rejected, matches Normal C1), C2 R15 offline diagnosis, C2 R14 TAIL 1431430 start, and C4 R5 TAIL 1431428 near completion (0.1147% peak).",
        "decision_type_C_overall_goal": "Master OPEN; confirm whether C1 c40 is sufficient (no further C1 extension needed) and next steps while C4/C2/C3 run."
    }
}
out = R / "project_coordination/bridge_thesis_review" / f"{HND}.request-draft.txt"
out.write_text(f"[BRIDGE_HANDOFF_ID={HND}]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
print(out, out.stat().st_size, "images", len(images))
