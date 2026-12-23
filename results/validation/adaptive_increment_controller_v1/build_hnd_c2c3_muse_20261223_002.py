import json, hashlib, urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

R = Path(r"D:\Master thesis\autonomous-driver-v1")
COMMIT = "99f48b82b427ceb27cd2bb5e0e0225f88a0db568"
HND = "HND-AUTODRV-C2C3-MUSE-20261223-002"
TASK = "AUTODRV_C2C3_HANDOFF_20261223_002"
BASE = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/" + COMMIT + "/"

def sha(p):
    h = hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest().upper()

def art(case, rel, kind, mime="image/png"):
    p = R / rel
    return {"case_id": case, "path": rel, "repository_path": rel,
            "github_blob_url": BASE + rel, "sha256": sha(p),
            "artifact_kind": kind, "mime_type": mime,
            "mesh_source_revision": f"autonomous driver V21DISC4L0 family; milestone commit {COMMIT}"}

images = [
    art("C4", "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_cycles1_31_RFu_mesh_damage_20261223.mp4",
        "C4_R4_severed_3column_video_cycles1_31", "video/mp4"),
    art("C4", "results/validation/adaptive_increment_controller_v1/C4_R4_cycle31_final_RFu_mesh_damage_20261223.png",
        "C4_R4_cycle31_final_3column_poster"),
    art("C3", "results/validation/adaptive_increment_controller_v1/C3_C4_R2_LATEST_MESH_DAMAGE_20261223.png",
        "latest_composite_c3_c26_c4_c30"),
    art("C3", "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/figures/cycle_mesh_damage/cycle_26_cycle26_att01_h0_r1_mesh_damage.png",
        "per_cycle_mesh_damage_c26"),
    art("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_cycle24_mesh_only.png",
        "separate_mesh_only_c24"),
    art("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_cycle24_damage_only.png",
        "separate_damage_only_c24"),
    art("C2", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R6_cycle17_att01_h1_r4_mesh_only.png",
        "separate_mesh_only_R6_cycle17_attempt"),
    art("C2", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R6_cycle17_att01_h1_r4_damage_only.png",
        "separate_damage_only_R6_cycle17_attempt"),
]

def check(im):
    try:
        req = urllib.request.Request(im["github_blob_url"], method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        return urllib.request.urlopen(req, timeout=30).status
    except Exception as ex:
        return str(ex)

with ThreadPoolExecutor(max_workers=8) as ex:
    statuses = list(ex.map(check, images))
bad = [(im["path"], s) for im, s in zip(images, statuses) if s != 200]
if bad:
    print("BAD_URLS", bad); raise SystemExit(1)
print("verified", len(images), "artifact URLs HTTP 200")

cases = {
    "C2": {
        "latest_state": "R7 1431313.mmaster02 RUNNING mediumq mnode005, checkpoint-resume accepted cycle16, line_search=false root-cause fix; no accepted cycle17 yet",
        "peak": {"peak_rf2_kN": 0.54434311, "last_accepted_cycle": 16,
                 "last_accepted_attempt_id": "cycle16_att01_h0_r1",
                 "last_accepted_rf2_kN": 0.39396892,
                 "rf2_pct_of_peak": 72.3751, "severed": False},
        "R6_1431312": {
            "job_id": "1431312.mmaster02", "pbs_state": "F", "exit_status": 0,
            "walltime": "00:19:54", "accepted_cycles": 16, "elements": 11743,
            "cycle17_attempts": ["cycle17_att01_h1_r4", "cycle17_att02_h2_r4", "cycle17_att03_h3_r4"],
            "outcome": "all SOLVER_FAILED NONZERO_EXIT; Step-1 increment1; accepted terminal c16 RF2 0.39396892 kN = 72.3751% peak (corrected from earlier c18/59.164% typo)",
            "root_cause": "Iterations 1-10 converged normally (residual 17.5 -> 3.3e-4); at iteration 11 Abaqus line-search trial exploded residual to 577 at node5873 DOF3 (d=0.9768) and stuck at alpha=1e-4; original accepted cycle17 used line-search=0.",
            "evidence": {
                "failure_json": "results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R6_FAILURE_HARVEST_20261223.json",
                "attempt_snapshot": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r6/attempts/cycle17_att01_h1_r4/mesh_damage_snapshot.json",
                "prepare_meta": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r6/attempts/cycle17_att01_h1_r4/prepare_meta.json"
            }
        },
        "R7_1431313": {
            "job_id": "1431313.mmaster02", "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R7",
            "queue": "mediumq", "memory_gb": 64, "walltime_hours": 36, "node": "mnode005/1",
            "config": "case2_v16.json", "resume_from_accepted_cycle": 16,
            "fix": "step1_line_search=false and step2_line_search=false; same donor/4*l0 disc/R=0.03mm/gradual rings/halo 0.5*l0/h<=l0/2 gates",
            "offline_verify": {"elems": 11739, "q4": 7621, "t3": 4118, "nodes": 9945,
                               "min_angle_deg": 7.9, "lt15": 12, "lt10": 1,
                               "h_guard_after": True, "h_max_mm": 0.003746241716708428,
                               "hotspot_guards_passed": [True, True], "disc_radius_mm": 0.03},
            "evidence": {
                "submission_json": "results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R7_SUBMISSION_20261223.json",
                "package_build": "results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R7_PACKAGE_BUILD_20261223.json",
                "submit_log": "results/validation/adaptive_increment_controller_v1/SUBMIT_C2_V21DISC4L0_R7_20261223.log"
            }
        }
    },
    "C3": {
        "latest_state": "RUNNING mediumq 64GB/36h; R3 1431259 checkpoint-resume c16 multi-hotspot; latest accepted cycle 26; cycle27 running; no hold/healing breach",
        "job_id": "1431259.mmaster02", "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R3_MQ64",
        "config": "case3_v12.json", "accepted_cycles_since_resume": [17,18,19,20,21,22,23,24,25,26],
        "latest_accepted": {"cycle": 26, "attempt_id": "cycle26_att01_h0_r1",
                           "rf2_end_kN": 1.4947777, "rf2_pct_of_peak": 36.8792,
                           "peak_rf2_kN": 4.0531747, "elems": 27831,
                           "hold_end_jump_pct": 0.0, "d_healing_count": 0, "h_healing_count": 0,
                           "snap_exception_applied": False, "u2_end_mm": 0.13661533},
        "checkpoint": {"status": "RUNNING", "phase": "cycle_loop", "accepted_cycles": 26, "current_cycle": 27},
        "audit": {"cycle21_audit": "25 damage-bearing elements >0.5 l0 near central-hole upper rim persist (hole-clearance-excluded); no separated secondary coarse hotspot; accepted cycles stable hold 0.0 healing 0/0",
                  "multi_hotspot_offline_preview": "h guard PASS h_max 0.14216 mm = 0.499 l0; hotspot guard PASS"},
        "evidence": {
            "monitor_md": "results/validation/adaptive_increment_controller_v1/C3_C4_V21DISC4L0_R2_MONITOR_20261223.md",
            "monitor_json": "results/validation/adaptive_increment_controller_v1/C3_C4_R2_SECONDARY_HOTSPOT_MONITOR_20261223.json",
            "cycle26_snapshot": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/attempts/cycle26_att01_h0_r1/mesh_damage_snapshot.json"
        }
    },
    "C4": {
        "latest_state": "COMPLETED_SEVERANCE R4 1431301; 3-column video cycles1-31 built and verified",
        "job_id": "1431301.mmaster02", "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R4",
        "severed": True,
        "terminal": {"cycle": 31, "attempt_id": "cycle31_att01_h1_r3",
                     "rf2_end_kN": 0.026873496, "rf2_pct_of_peak": 3.7069,
                     "threshold_kN": 0.036248383, "hold_end_jump_pct": -5.9347,
                     "e_fr_hold_end_jump_pct": 0.849, "d_healing_count": 0, "h_healing_count": 0,
                     "elems": 22954, "snap_exception_applied": True},
        "peak": {"peak_rf2_kN": 0.72496766, "vs_normal_pct": -2.111, "vs_methodA_pct": -0.016,
                 "normal_5pct_pass": True, "methodA_5pct_pass": True},
        "video": {"path": "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_cycles1_31_RFu_mesh_damage_20261223.mp4",
                  "frames": 31, "cycles": "1-31", "resolution": "1980x682", "fps": 2, "duration_s": 15.5,
                  "bytes": 449430,
                  "manifest_json": "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_cycles1_31_RFu_mesh_damage_20261223.json",
                  "poster_png": "results/validation/adaptive_increment_controller_v1/C4_R4_cycle31_final_RFu_mesh_damage_20261223.png",
                  "note": "cycle6 uses documented-snap attempt; cycle31 uses ACCEPTED_SNAP_EXCEPTION severance attempt; columns RF2-u accepted path | mesh-only | damage-only contour"},
        "evidence": {
            "severance_json": "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_SEVERANCE_HARVEST_20261223.json",
            "video_json": "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_cycles1_31_RFu_mesh_damage_20261223.json"
        }
    }
}

payload = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": HND,
    "task_id": TASK,
    "title": "23 Dec 2026 C2 R7 line-search root-cause fix 1431313 running; C3 R3 c26 accepted; C4 R4 severed video+poster; request next task",
    "branch": "exp/autonomous-driver-v1",
    "commit_sha": COMMIT,
    "model_used": "Command Code coordinator Agent2; guarded SSH/preflight; local quality diagnostics; no PAD/GUI automation by model beyond guarded bridge publisher.",
    "cases": cases,
    "image_manifest": images,
    "report_artifacts": {
        "base_url": BASE,
        "c2_r7_submission": BASE + "results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R7_SUBMISSION_20261223.json",
        "c2_r6_failure": BASE + "results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R6_FAILURE_HARVEST_20261223.json",
        "c3_monitor_md": BASE + "results/validation/adaptive_increment_controller_v1/C3_C4_V21DISC4L0_R2_MONITOR_20261223.md",
        "c4_video_json": BASE + "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_cycles1_31_RFu_mesh_damage_20261223.json",
        "c4_severance_json": BASE + "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_SEVERANCE_HARVEST_20261223.json"
    },
    "governance_status": {
        "master_goal_status": "OPEN",
        "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; severance RF2<=5% peak; peak 5% Normal PASS with MethodA comparison; no gate weakening; disc radius 4*l0=0.03mm unchanged.",
        "active_jobs": {"1431313": "C2 R7 mediumq mnode005 running c16 resume line_search=false",
                        "1431259": "C3 R3 mediumq mnode027 running cycle27",
                        "1431302": "shortq helper unrelated"},
        "c2_status": "R7 running; expected acceptance at cycle17 or diagnostic if fails",
        "c3_status": "running stable accepted c26 RF2 1.4947777 kN=36.8792% peak; continue to severance",
        "c4_status": "R4 COMPLETED_SEVERANCE cycle31 3.7069% peak; 3-column video cycles1-31 built"
    },
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "normal_baseline_diagnosis_and_rerun",
        "numerical_uncertainty": "C2 R6 c17 Step-1 line-search trial failure isolated to iteration11 residual blowup; R7 disables line search on same refined mesh, no accepted c17 yet. C3 R3 accepted c26 RF2 1.4947777 kN=36.8792% peak, not severed; C4 R4 severed at 3.7069% peak.",
        "expected_numerical_result": "C2 R7 1431313 accepts cycle17 and continues multi-hotspot refinement to severance; C3 R3 1431259 continues c27+ to severance with hold0/healing0; Muse reviews C4 video/severance and C2 root-cause fix and provides next bounded operation with acceptance criteria; master OPEN.",
        "indicator_type": "METHOD_C_COMBINED_DRIVER",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "MISSING"
    },
    "requested_review": {
        "decision_type_B_scientific_acceptance": "Review C2 R6 line-search root-cause diagnosis and R7 fix, C3 R3 c26 accepted evidence, C4 R4 severance video/poster; confirm no gate/radius weakening.",
        "decision_type_C_overall_goal": "Master OPEN; return APPROVE/REJECT/INSUFFICIENT_EVIDENCE with concise review_summary, evidence/gaps, master_goal_status OPEN, next_instruction_to_antigravity and matching top-level next_operation JSON object.",
        "question": [
            "Confirm C2 R7 1431313 line_search=false fix is the right next operation and define acceptance/monitoring gate for cycles17+ until severance.",
            "Confirm C3 R3 1431259 continues monitoring c26+ to severance and what acceptance gate/audit is required.",
            "Confirm C4 R4 severance 3.7069% peak and 3-column video cycles1-31 are accepted evidence; specify next thesis milestone after C2+C3 severance."
        ]
    }
}

out = R / "project_coordination/bridge_thesis_review" / (HND + ".request-draft.txt")
out.write_text("[BRIDGE_HANDOFF_ID=" + HND + "]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
print(out, out.stat().st_size, "images", len(images))
