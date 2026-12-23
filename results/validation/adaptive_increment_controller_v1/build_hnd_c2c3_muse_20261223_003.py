import json, hashlib, urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
R = Path(r"D:\Master thesis\autonomous-driver-v1")
COMMIT = "ba868ca0b57efab772eee4839e57e788227a9a3f"
HND = "HND-AUTODRV-C2C3-MUSE-20261223-003"
TASK = "AUTODRV_C2C3_HANDOFF_20261223_003"
BASE = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/" + COMMIT + "/"
def sha(p):
    h=hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest().upper()
def art(case, rel, kind, mime="image/png"):
    p=R/rel
    return {"case_id":case,"path":rel,"repository_path":rel,"github_blob_url":BASE+rel,"sha256":sha(p),
            "artifact_kind":kind,"mime_type":mime,"mesh_source_revision":f"autonomous driver V21DISC4L0 family; milestone commit {COMMIT}"}
images=[
    art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R9_cycle17_att01_h1_r7_mesh_only.png","C2_R9_severed_cycle17_mesh_only"),
    art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R9_cycle17_att01_h1_r7_damage_only.png","C2_R9_severed_cycle17_damage_only"),
    art("C4","results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_fullRF_donor_cycles1_31_RFu_mesh_damage_20261223.mp4","C4_R4_fullRF_donor_cycles1_31_video","video/mp4"),
    art("C4","results/validation/adaptive_increment_controller_v1/C4_R4_fullRF_cycle31_final_RFu_mesh_damage_20261223.png","C4_R4_fullRF_cycle31_final_poster"),
    art("C3","results/validation/adaptive_increment_controller_v1/C3_C4_R2_LATEST_MESH_DAMAGE_20261223.png","latest_composite_c3_c28_c4_c30"),
    art("C3","results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/figures/cycle_mesh_damage/cycle_28_cycle28_att01_h0_r1_mesh_damage.png","per_cycle_mesh_damage_c28"),
]
def check(im):
    try:
        req=urllib.request.Request(im["github_blob_url"],method="HEAD",headers={"User-Agent":"Mozilla/5.0"})
        return urllib.request.urlopen(req,timeout=30).status
    except Exception as ex:
        return str(ex)
with ThreadPoolExecutor(max_workers=8) as ex: statuses=list(ex.map(check,images))
bad=[(im["path"],s) for im,s in zip(images,statuses) if s!=200]
if bad: print("BAD_URLS",bad); raise SystemExit(1)
print("verified",len(images),"artifact URLs HTTP 200")
cases={
 "C2":{
  "latest_state":"COMPLETED_SEVERANCE R9 1431316; cycle17 accepted documented snap; C2 DONE",
  "job_id":"1431316.mmaster02","queue":"mediumq","memory_gb":64,"walltime_hours":36,"node":"mnode005/1",
  "pbs_state":"F","exit_status":0,"resources_used_walltime":"00:16:43",
  "status":"COMPLETED_SEVERANCE","termination_reason":"RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK",
  "accepted_cycles":17,"terminal_cycle":17,"terminal_attempt_id":"cycle17_att01_h1_r7",
  "terminal_status":"ACCEPTED_DOCUMENTED_SNAP",
  "resume_from_accepted_cycle":16,"donor_attempt_id":"cycle16_att01_h0_r1",
  "donor_rf2_kN":0.39396892,"donor_rf2_pct_of_peak":72.3751,
  "peak_rf2_kN":0.54434311,"severance_threshold_kN":0.027217156,
  "terminal_rf2_kN":0.0011802999,"terminal_rf2_pct_of_peak":0.2168,"severed_reached":True,
  "hold_end_jump_pct":-21.2633,"e_el_hold_end_jump_pct":-22.3146,"e_fr_hold_end_jump_pct":17.0101,
  "d_healing_count":0,"h_healing_count":0,"snap_exception_applied":True,
  "elems":11738,"q4":7618,"t3":4120,"n_nodes":9943,"nodes_d_ge_0p5":1444,
  "solver_wall_sec":910.817835,"driver_wall_sec":998.347504,"total_increments":90,"total_iterations":820,"total_cutbacks":0,
  "root_cause_fix":"R7 proved line_search=false insufficient; R8 saturated_tol=0.02 pinned185 still failed at node5873 adjacent to 7.9deg sliver9461; R9 enhanced sliver repair (angle-deficit/min-angle blended Laplacian) + saturated_tol=0.02; cycle17 accepted documented snap and severed.",
  "R7_1431313":"PBS F Exit0 wall 00:12:36 accepted16; c17 h1/h2/h3 SOLVER_FAILED 210 iter; line_search=false not root cause",
  "R8_1431314":"PBS F Exit0 wall 00:12:36 accepted16; c17 h1/h2/h3 SOLVER_FAILED 210 iter; pin185/tol0.02 not sufficient; sliver9461 adjacent node5873",
  "evidence":{
   "severance_json":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R9_SEVERANCE_HARVEST_20261223.json",
   "run_summary":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r9/run_summary.json",
   "r9_submission":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R9_SUBMISSION_20261223.json",
   "r7_failure":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R7_FAILURE_HARVEST_20261223.json",
   "r8_failure":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R8_FAILURE_HARVEST_20261223.json"
  }
 },
 "C3":{
  "latest_state":"RUNNING mediumq 64GB/36h; R3 1431259 accepted cycle28, cycle29 running; no hold/healing breach",
  "job_id":"1431259.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R3_MQ64",
  "config":"case3_v12.json","accepted_cycles_since_resume":[17,18,19,20,21,22,23,24,25,26,27,28],
  "latest_accepted":{"cycle":28,"attempt_id":"cycle28_att01_h0_r1","rf2_end_kN":1.5480773,"rf2_pct_of_peak":38.1942,
    "peak_rf2_kN":4.0531747,"elems":27919,"q4":13906,"t3":14013,"n_nodes":21132,
    "hold_end_jump_pct":-0.6648,"d_healing_count":0,"h_healing_count":0,"snap_exception_applied":False,
    "u2_end_mm":0.14286533,"solver_wall_sec":1575.51},
  "checkpoint":{"status":"RUNNING","phase":"cycle_loop","accepted_cycles":28,"current_cycle":29},
  "evidence":{
    "monitor_md":"results/validation/adaptive_increment_controller_v1/C3_C4_V21DISC4L0_R2_MONITOR_20261223.md",
    "monitor_json":"results/validation/adaptive_increment_controller_v1/C3_C4_R2_SECONDARY_HOTSPOT_MONITOR_20261223.json",
    "cycle28_snapshot":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/attempts/cycle28_att01_h0_r1/mesh_damage_snapshot.json"
  }
 },
 "C4":{
  "latest_state":"COMPLETED_SEVERANCE R4 1431301; full-RF donor+cycles video rebuilt",
  "job_id":"1431301.mmaster02","severed":True,
  "terminal":{"cycle":31,"attempt_id":"cycle31_att01_h1_r3","rf2_end_kN":0.026873496,"rf2_pct_of_peak":3.7069,
    "threshold_kN":0.036248383,"hold_end_jump_pct":-5.9347,"e_fr_hold_end_jump_pct":0.849,"d_healing_count":0,"h_healing_count":0,"elems":22954},
  "peak":{"peak_rf2_kN":0.72496766,"vs_normal_pct":-2.111,"vs_methodA_pct":-0.016},
  "video":{"path":"results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_fullRF_donor_cycles1_31_RFu_mesh_damage_20261223.mp4",
    "manifest_json":"results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_fullRF_donor_cycles1_31_RFu_mesh_damage_20261223.json",
    "poster_png":"results/validation/adaptive_increment_controller_v1/C4_R4_fullRF_cycle31_final_RFu_mesh_damage_20261223.png",
    "frames":31,"fps":2,"bytes":469158,"sha256":"2f4fd01306c88b84c8eed5006e03b204e66a59789d619e5dd4c1ecc87cc35709",
    "rf_curve":"from (0,0) donor increments 0-426 (coarse donor job 1429962 extraction; endpoint u2 0.00527007mm RF2 0.69171104kN) then accepted cycles 1-31 rising to peak 0.72496766kN and descending to severance",
    "columns":["RF2-u2 from (0,0) donor inc 0-426 + cycles 1-31","mesh-only snapshot","damage-only contour no mesh edges"]},
  "evidence":{
   "severance_json":"results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_SEVERANCE_HARVEST_20261223.json",
   "video_json":"results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_fullRF_donor_cycles1_31_RFu_mesh_damage_20261223.json"
  }
 }
}
payload={
 "protocol":"INDEPENDENT_STRUCTURED_REVIEW_V1","correlation_id":HND,"task_id":TASK,
 "title":"23 Dec 2026 C2 R9 SEVERED c17 0.2168% peak; C4 full-RF video; C3 R3 c28 38.1942%; request next task + overnight plan",
 "branch":"exp/autonomous-driver-v1","commit_sha":COMMIT,
 "model_used":"Command Code coordinator Agent2; guarded SSH/preflight; local quality diagnostics; guarded bridge publisher.",
 "cases":cases,"image_manifest":images,
 "report_artifacts":{
   "base_url":BASE,
   "c2_r9_severance":BASE+"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R9_SEVERANCE_HARVEST_20261223.json",
   "c3_monitor_md":BASE+"results/validation/adaptive_increment_controller_v1/C3_C4_V21DISC4L0_R2_MONITOR_20261223.md",
   "c4_fullrf_video_json":BASE+"results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_fullRF_donor_cycles1_31_RFu_mesh_damage_20261223.json",
   "c4_severance_json":BASE+"results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_SEVERANCE_HARVEST_20261223.json"
 },
 "governance_status":{
   "master_goal_status":"OPEN",
   "tolerances_unchanged":"hold gate +/-5% RF2; healing==0; severance RF2<=5% peak; peak 5% Normal PASS with MethodA comparison; no gate weakening; disc radius 4*l0=0.03mm unchanged.",
   "active_jobs":{"1431259":"C3 R3 mediumq running cycle29","1431316":"C2 R9 completed severance cycle17"},
   "c2_status":"COMPLETED_SEVERANCE c17 RF2 0.0011803kN=0.2168% peak",
   "c3_status":"RUNNING accepted c28 RF2 1.5480773kN=38.1942% peak; monitor to severance",
   "c4_status":"COMPLETED_SEVERANCE c31 3.7069% peak; full-RF donor+cycles video built",
   "overnight_plan":"C3 1431259 continues mediumq overnight; C2/C4 done; no duplicate submissions; checkpoint before 22:47 shutdown; morning qstat + ledger reconciliation; 1hr and 1.5hr in-session checks of PK_AUTODR jobs with Muse escalation if exit."
 },
 "research_contract":{
   "goal_id":"METHOD_C_NORMAL_BASELINE_RESOLUTION_V1","method":"METHOD_C","operation":"normal_baseline_diagnosis_and_rerun",
   "numerical_uncertainty":"C2 R9 severed c17 0.2168% peak after enhanced sliver repair; C4 R4 severed c31 3.7069% peak; C3 R3 accepted c28 38.1942% peak and remains running overnight; C3 severance pending.",
   "expected_numerical_result":"C3 R3 1431259 continues c29+ to RF2<=5% peak severance with hold gate and healing0; C2 and C4 severance accepted; Muse confirms C2/C4 evidence and provides next bounded operation after C3 severance or for C3 overnight monitoring; master OPEN until C3 severed.",
   "indicator_type":"METHOD_C_COMBINED_DRIVER","indicator_role":"METHOD_C_DRIVER","causal_evidence_status":"MISSING"
 },
 "requested_review":{
   "decision_type_B_scientific_acceptance":"Review C2 R9 severance c17 0.0011803kN 0.2168% peak (documented snap hold -21.2633%, healing0), C4 full-RF donor+cycles video/poster, C3 R3 c28 accepted 1.5480773kN 38.1942%; confirm no gate/radius weakening.",
   "decision_type_C_overall_goal":"Master OPEN; return APPROVE/REJECT/INSUFFICIENT_EVIDENCE with concise review_summary, evidence/gaps, master_goal_status OPEN, next_instruction_to_antigravity and matching top-level next_operation JSON object.",
   "question":[
     "Confirm C2 R9 COMPLETED_SEVERANCE c17 0.2168% peak and C4 R4 COMPLETED_SEVERANCE 3.7069% peak are accepted; specify next thesis milestone.",
     "Confirm C3 R3 1431259 continues overnight to severance with c29+ monitoring and acceptance gate.",
     "Confirm no new duplicate job needed overnight; morning qstat reconciliation and resume condition."
   ]
 }
}
out=R/"project_coordination/bridge_thesis_review"/(HND+".request-draft.txt")
out.write_text("[BRIDGE_HANDOFF_ID="+HND+"]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n"+json.dumps(payload,indent=2)+"\n",encoding="utf-8",newline="\n")
print(out,out.stat().st_size,"images",len(images))
