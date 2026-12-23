import json, hashlib, urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
R = Path(r"D:\Master thesis\autonomous-driver-v1")
COMMIT = "3afe584c1768a8ed37fe774b96480bf8363d4df9"
HND = "HND-AUTODRV-C2C3-MUSE-20261223-001"
TASK = "AUTODRV_C2C3_HANDOFF_20261223"
BASE = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/" + COMMIT + "/"

def sha(p):
    h = hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest().upper()

def img(case, rel, kind):
    p = R / rel
    return {"case_id": case, "path": rel, "github_blob_url": BASE + rel, "sha256": sha(p),
            "artifact_kind": kind, "mesh_source_revision": f"driver v2.3.0 family; harvest commit {COMMIT}"}

images = [
    img("C3", "results/validation/adaptive_increment_controller_v1/C3_C4_R2_LATEST_MESH_DAMAGE_20261223.png", "latest_composite_c3_c21_c4_c30"),
    img("C3", "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/figures/cycle_mesh_damage/cycle_21_cycle21_att01_h0_r1_mesh_damage.png", "per_cycle_mesh_damage_c21"),
    img("C3", "results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R2_CYCLE15_HOLE_AUDIT_20261223.png", "hole_directional_audit_c15"),
    img("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_cycle16_mesh_only.png", "separate_mesh_only_c16"),
    img("C3", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_cycle16_damage_only.png", "separate_damage_only_c16"),
    img("C2", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_cycle19_mesh_only.png", "separate_mesh_only_c19"),
    img("C2", "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_cycle19_damage_only.png", "separate_damage_only_c19"),
    img("C2", "results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R4_MULTIHOTSPOT_PREVIEW_20261223.png", "multi_hotspot_receiver_preview"),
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
print("verified", len(images), "image URLs HTTP 200")

cases = {
    "C2": {
        "latest_state": "NO_ACTIVE_C2_JOB; last accepted cycle 18; R4 and R5 both terminal STOPPED_PHYSICAL_SNAP_EVENT after cycle19 h1/h2/h3 SOLVER_FAILED NONZERO_EXIT",
        "peak": {"peak_rf2_kN": 0.54434311, "last_accepted_cycle": 18, "last_accepted_attempt_id": "cycle18_att01_h0_r1", "last_accepted_rf2_kN": 0.32205491, "peak_vs_normal_pct": -0.068, "peak_vs_methodA_pct": -8.966, "peak_5pct_normal_pass": True, "peak_5pct_methodA_pass": False},
        "R4": {"job_id": "1431255.mmaster02", "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R4", "pbs_state": "F", "exit_status": 0, "walltime": "00:16:33", "accepted_cycles": 18, "elements": 15076, "solver_attempts": ["cycle19_att01_h1_r2", "cycle19_att02_h2_r2", "cycle19_att03_h3_r2"], "outcome": "all SOLVER_FAILED exit_status=1 NON_CONVERGENCE_OR_INCOMPLETE_SOLVE:NONZERO_EXIT", "diagnosis": "Step1 increment 1; 25 iterations x 10 cutbacks; TOO MANY ATTEMPTS; 211 Abaqus distorted-sliver warnings; refined 7354->15076; 213 elems <10deg; old repair moved 0 nodes due 3% area/edge cap"},
        "R5": {"job_id": "1431298.mmaster02", "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R5", "pbs_state": "F", "exit_status": 0, "walltime": "00:10:50", "config": "case2_v14.json", "accepted_cycles": 18, "elements": 13913, "mesh": {"q4": 9853, "t3": 4060, "nodes": 12148, "min_q4_jacobian": 1.323175710599158e-7, "min_t3_area": 7.657479544620482e-7, "distorted_after": 35, "abaqus_distorted_warning": 26, "h_guard_after_passed": True, "h_max_mm": 0.0037460446088372255}, "solver_attempts": ["cycle19_att01_h1_r3", "cycle19_att02_h2_r3", "cycle19_att03_h3_r3"], "outcome": "all SOLVER_FAILED exit_status=1; Step1 inc1 10 cutbacks, 200 iterations, TOO MANY ATTEMPTS; residual 26.8 at node 930 DOF3; correction 7.463e-3 at node 5641", "fix_applied": "Relaxed repair_distorted_elements acceptance (positive area/Jacobian + reduced distorted count or improved min angle, no 3% area/edge cap); multi-hotspot guard halo 2.0 -> 0.5*l0; local h guard PASS"},
        "blocker": "Even after R5 quality improvement (211->26 distorted warnings), multi-hotspot refined mesh fails Step1 increment 1 at hold target 0.0098151429 mm from accepted cycle18 donor; no accepted cycle19. Need Muse direction before any further resubmit; no blind retry.",
        "evidence": {
            "r4_failure_json": "results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R4_FAILURE_HARVEST_20261223.json",
            "r5_failure_json": "results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R5_FAILURE_HARVEST_20261223.json",
            "r4_evidence_dir": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r4",
            "r5_evidence_dir": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r5",
            "r5_prepare_meta": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r5/attempts/cycle19_att01_h1_r3/prepare_meta.json",
            "r5_dat": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r5/attempts/cycle19_att01_h1_r3/AUTOC2_CYCLE19_ATT01_H1_R3.dat"
        }
    },
    "C3": {
        "latest_state": "RUNNING mediumq 64GB/36h; R3 1431259 checkpoint-resume from accepted cycle16 + multi-hotspot; latest accepted cycle 22; cycle23 running; no hold/healing breach",
        "job_id": "1431259.mmaster02",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R3_MQ64",
        "config": "case3_v12.json",
        "accepted_cycles_since_resume": [17, 18, 19, 20, 21, 22],
        "latest_accepted": {"cycle": 22, "attempt_id": "cycle22_att01_h0_r1", "rf2_end_kN": 1.3678067, "rf2_pct_of_peak": 33.7466, "peak_rf2_kN": 4.0531747, "elems": 27831, "hold_end_jump_pct": 0.0, "d_healing_count": 0, "h_healing_count": 0, "snap_exception_applied": False, "u2_end_mm": 0.12411533},
        "checkpoint": {"status": "RUNNING", "phase": "cycle_loop", "accepted_cycles": 22, "current_cycle": 23, "in_progress_attempt": "cycle23_att01_h0_r1", "target_u2_mm": 0.12724032999999998},
        "audit": {"cycle15_hole_audit": "1 connected hotspot 5298 nodes; 25 damage-bearing elements >0.5 l0 (max 2.39 l0) in N/tip sector near central-hole upper rim; hole ring coarse in all directions (149 elements >0.5 l0); no separated secondary coarse hotspot before R3", "cycle21_audit": "same 5298-node hotspot; 25 coarse damage-bearing elements >0.5 l0 near hole-upper-rim (hole-clearance-excluded rim region) persist; max 2.39 l0; offsets/multi-hotspot active but radius excludes hole-clearance rim; accepted cycles stable hold 0.0, healing 0/0", "multi_hotspot_offline_preview": "C3 V21DISC4L0_R3_MULTIHOTSPOT_PREVIEW: h guard PASS, h_max 0.14216 mm = 0.499 l0, elems 26412->27560, hotspot guard PASS"},
        "evidence": {
            "monitor_json": "results/validation/adaptive_increment_controller_v1/C3_C4_R2_SECONDARY_HOTSPOT_MONITOR_20261223.json",
            "monitor_md": "results/validation/adaptive_increment_controller_v1/C3_C4_V21DISC4L0_R2_MONITOR_20261223.md",
            "hole_audit_json": "results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R2_CYCLE15_HOLE_AUDIT_20261223.json",
            "cycle21_snapshot": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/attempts/cycle21_att01_h0_r1/mesh_damage_snapshot.json"
        }
    },
    "C4_context": {
        "R2_1431218": "terminal F Exit_status -20 during cycle31, no driver terminal event, checkpoint RUNNING; last accepted cycle30 RF2 0.044232233 kN = 6.1013% peak (threshold 0.036248 kN), NOT severed; peak 0.72496766 kN (-2.111% Normal PASS / -0.016% MethodA PASS); 1 documented snap cycle6 h1_r1 -7.3010% 69.2547% peak; total solver cost 28900.166s incl rejected",
        "R3_1431299": "failed immediately Exit1 ROLLBACK_U2_HOLD_BELOW_ACCEPTED_DONOR (hold 0.0070200653 < accepted donor 0.00702007) due rounded history u2_end_mm in explicit resume; fixed donor reconstruction to use precise target_u2_mm",
        "R4_1431301": "submitted mediumq 64GB/36h; running cycle31 h1_r3 (resume_from_accepted_cycle 30; multi-hotspot enabled)"
    }
}

payload = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": HND,
    "task_id": TASK,
    "title": "23 Dec 2026 C2 R4/R5 cycle18 multi-hotspot solver blocker + C3 R3 multi-hotspot running cycle22; request Muse next task",
    "branch": "exp/autonomous-driver-v1",
    "commit_sha": COMMIT,
    "model_used": "Command Code coordinator Agent2; guarded SSH/preflight; local quality diagnostics; no PAD/GUI automation by model beyond guarded bridge publisher.",
    "cases": cases,
    "image_manifest": images,
    "report_artifacts": {
        "base_url": BASE,
        "c2_r4_failure_json": BASE + "results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R4_FAILURE_HARVEST_20261223.json",
        "c2_r5_failure_json": BASE + "results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R5_FAILURE_HARVEST_20261223.json",
        "c3_monitor_md": BASE + "results/validation/adaptive_increment_controller_v1/C3_C4_V21DISC4L0_R2_MONITOR_20261223.md",
        "c4_harvest_md": BASE + "results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R2_HARVEST_20261223.md"
    },
    "governance_status": {
        "master_goal_status": "OPEN",
        "tolerances_unchanged": "hold gate +/-5% RF2; healing==0; severance RF2<=5% peak; peak 5% Normal PASS with MethodA comparison; no gate weakening or wider refinement/radius change without approval.",
        "active_jobs": {"1431259": "C3 R3 R mediumq multi-hotspot", "1431301": "C4 R4 R mediumq multi-hotspot cycle30 resume", "1431302": "shortq helper unrelated"},
        "c2_status": "no active C2; R4/R5 failed cycle19; need Muse next task",
        "c3_status": "running stable c22; monitor/continue or adjust per Muse",
        "c4_status": "R4 running c31 h1_r3 after u2 precision fix"
    },
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "normal_baseline_diagnosis_and_rerun",
        "numerical_uncertainty": "C2 multi-hotspot refined meshes at cycle19 fail Step1 inc1: R4 15076 elems 211 distorted; R5 13913 elems 26 distorted; residual 26.8 at node930; no accepted cycle19. C3 R3 multi-hotspot accepted cycles17-22 with hold0/healing0 and terminal c22 RF2 1.3678067 kN=33.7466% peak; C3 c21 still has 25 coarse damage-bearing rim elements excluded by hole clearance. C4 R2 cycle31 ended PBS Exit -20 (not severed, last c30 6.1013% peak); R3 failed u2 rounding; R4 running.",
        "expected_numerical_result": "Muse specifies concrete next bounded task for C2 (resolve cycle19 Step1 solver failure of multi-hotspot mesh without gate weakening; e.g. approved mesh-quality/strategy correction or alternate donor path) and C3 (continue monitoring c22+ or targeted certification/refinement), with acceptance criteria and next_operation; master goal OPEN.",
        "indicator_type": "METHOD_C_COMBINED_DRIVER",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "MISSING"
    },
    "requested_review": {
        "decision_type_B_scientific_acceptance": "Review C2 R4/R5 failure diagnosis and evidence, C3 R3 multi-hotspot running history/cycle audit, and propose next bounded task; do not infer C4 exit-20 cause beyond observed PBS state.",
        "decision_type_C_overall_goal": "Master OPEN; return APPROVE/REJECT/INSUFFICIENT_EVIDENCE with concise review_summary, evidence/gaps, master_goal_status OPEN, next_instruction_to_antigravity and matching top-level next_operation JSON object.",
        "question": [
            "What concrete next task should Agent2 execute for C2 after R5 cycle19 Step1 inc1 solver failure (26 distorted elements, 13913 elems)?",
            "Should C3 R3 continue monitoring at cycle22+ with multi-hotspot, and what check/acceptance gate?",
            "Confirm no gate weakening/refinement expansion; require commit-pinned evidence before resubmission."
        ]
    }
}

out = R / "project_coordination/bridge_thesis_review" / (HND + ".request-draft.txt")
out.write_text("[BRIDGE_HANDOFF_ID=" + HND + "]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
print(out, out.stat().st_size, "images", len(images))
