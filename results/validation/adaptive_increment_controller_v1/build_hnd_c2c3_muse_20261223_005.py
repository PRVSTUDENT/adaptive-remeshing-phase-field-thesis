import json, hashlib, urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
R=Path(r"D:\Master thesis\autonomous-driver-v1")
COMMIT="5426a718cfe34d5c39ad3960db9ad148eda569a2"
HND="HND-AUTODRV-C2C3-MUSE-20261223-005"
TASK="AUTODRV_C2C3_HANDOFF_20261223_005"
BASE="https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/"+COMMIT+"/"
def sha(p):
    h=hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest().upper()
def art(case,rel,kind,mime="image/png"):
    p=R/rel
    return {"case_id":case,"path":rel,"repository_path":rel,"github_blob_url":BASE+rel,"sha256":sha(p),"artifact_kind":kind,"mime_type":mime,"mesh_source_revision":f"V21DISC4L0 family; commit {COMMIT}"}
images=[
 art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R12_cycle15_att01_h0_r9_mesh_only.png","C2_R12_cycle15_mesh_only"),
 art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R12_cycle15_att01_h0_r9_damage_only.png","C2_R12_cycle15_damage_only"),
 art("C3","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle33_mesh_only.png","C3_R4_cycle33_mesh_only"),
 art("C3","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle33_damage_only.png","C3_R4_cycle33_damage_only"),
 art("C4","results/validation/adaptive_increment_controller_v1/C4_R4_fullRF_cycle31_final_RFu_mesh_damage_20261223.png","C4_R4_severed_cycle31_poster"),
]
def check(im):
    try:
        req=urllib.request.Request(im["github_blob_url"],method="HEAD",headers={"User-Agent":"Mozilla/5.0"})
        return urllib.request.urlopen(req,timeout=30).status
    except Exception as ex: return str(ex)
with ThreadPoolExecutor(max_workers=8) as ex: st=list(ex.map(check,images))
bad=[(im["path"],s) for im,s in zip(images,st) if s!=200]
if bad: print("BAD_URLS",bad); raise SystemExit(1)
print("verified",len(images),"artifact URLs HTTP 200")
cases={
 "C2":{
  "latest_state":"R9 1431316 COMPLETED_SEVERANCE c17 (preserved); R12 1431325 TERMINAL STOPPED_PHYSICAL_SNAP_EVENT accepted c15, c16 h0-h3 SOLVER_FAILED; not severed",
  "R9_1431316":{"status":"COMPLETED_SEVERANCE","pbs_state":"F","exit_status":0,"walltime":"00:16:43","accepted_cycles":17,
    "terminal_attempt_id":"cycle17_att01_h1_r7","terminal_status":"ACCEPTED_DOCUMENTED_SNAP",
    "terminal_rf2_kN":0.0011802999,"terminal_rf2_pct_of_peak":0.2168,"peak_rf2_kN":0.54434311,
    "threshold_kN":0.027217156,"hold_end_jump_pct":-21.2633,"e_fr_hold_end_jump_pct":17.0101,"d_healing_count":0,"h_healing_count":0,"elems":11738},
  "R12_1431325":{"job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R12","config":"case2_v20.json",
    "queue":"mediumq","memory_gb":64,"walltime_hours":36,"node":"mnode039/1","pbs_state":"F","exit_status":0,"resources_used_walltime":"01:13:59",
    "status":"STOPPED_PHYSICAL_SNAP_EVENT","termination_reason":"GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW",
    "accepted_cycles":15,"last_accepted_cycle":15,"last_accepted_attempt_id":"cycle15_att01_h0_r9",
    "last_accepted_status":"ACCEPTED_DOCUMENTED_SNAP","last_accepted_rf2_kN":0.3102266,"last_accepted_rf2_pct_of_peak":56.991,
    "hold_end_jump_pct":-6.7962,"d_healing_count":0,"h_healing_count":0,"last_accepted_elems":9347,"u2_end_mm":0.00771514,
    "peak_rf2_kN":0.54434311,"severance_threshold_kN":0.027217156,"severed":False,
    "cycle16_attempts":[
      {"attempt":"cycle16_att01_h0_r9","status":"REJECTED_NONCONVERGENCE","solver_status":"SOLVER_FAILED","elems":12007},
      {"attempt":"cycle16_att02_h1_r9","status":"REJECTED_NONCONVERGENCE","solver_status":"SOLVER_FAILED","elems":12007},
      {"attempt":"cycle16_att03_h2_r9","status":"REJECTED_NONCONVERGENCE","solver_status":"SOLVER_FAILED","elems":12007},
      {"attempt":"cycle16_att04_h3_r9","status":"REJECTED_NONCONVERGENCE","solver_status":"SOLVER_FAILED","elems":12007}
    ],
    "cycle16_diag":{"elems":12007,"distorted_after":19,"abaqus_distorted_warning":21,"nodes_moved":0,"pinned_nodes":232,"saturated_tol":0.05,"h_guard_passed":True,"hotspots":2,"hotspot_guards_passed":[True,True]},
    "resume_from_accepted_cycle":8,"multi_hotspot_hole_right":{"threshold":0.3,"disc_radius_mm":0.03,"guard_margin_l0_mult":0.5,"gradual_ring_count":2,"h_limit_l0":0.5},
    "note":"R12 resolved R11 c9 divergence via saturated_tol 0.05 and advanced to accepted c15 documented snap, then failed c16 h0-h3 with 12007 elems; not severed. Requires next Muse/owner operation for early cycle8 line; R9 remains severed c17."
  },
  "evidence":{
    "r12_terminal":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R12_TERMINAL_HARVEST_20261223.json",
    "r12_run_summary":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r12/run_summary.json",
    "r12_full_history":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r12/full_history.json",
    "r9_severance":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R9_SEVERANCE_HARVEST_20261223.json"
  }
 },
 "C3":{
  "latest_state":"R4 1431324 RUNNING mediumq mnode039/0 cycle34; accepted cycle33; not severed",
  "job_id":"1431324.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R4_MQ64",
  "config":"case3_v13.json","queue":"mediumq","memory_gb":64,"walltime_hours":36,
  "state_at_check":"R","checkpoint_status":"RUNNING","accepted_cycles":33,"current_cycle":34,
  "resume_from_accepted_cycle":30,"max_cycles":80,
  "latest_accepted":{"cycle":33,"attempt_id":"cycle33_att01_h0_r2","rf2_end_kN":1.6932521,"rf2_pct_of_peak":41.7759,
    "peak_rf2_kN":4.0531747,"elems":29912,"hold_end_jump_pct":-0.0647,"d_healing_count":0,"h_healing_count":0,
    "u2_end_mm":0.15849033,"solver_wall_sec":1072.382372},
  "R3_1431259":"TERMINAL STOPPED_MAX_CYCLES c30 1.6048034kN=39.5937% peak not severed (PBS F Exit0 wall 06:10:10)",
  "separate_frames":"all accepted C3 cycles 1-33 (66 PNGs) in results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/ + manifest C3_V21DISC4L0_R3_all_cycles_separate_frames_20261223.json; cycles31-33 added after R4 accepted them",
  "evidence":{
    "monitor_md":"results/validation/adaptive_increment_controller_v1/C3_C4_V21DISC4L0_R2_MONITOR_20261223.md",
    "full_history":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/full_history.json",
    "cycle33_snapshot":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/attempts/cycle33_att01_h0_r2/mesh_damage_snapshot.json",
    "all_cycles_frames_manifest":"results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R3_all_cycles_separate_frames_20261223.json"
  }
 },
 "C4":{
  "latest_state":"R4 1431301 COMPLETED_SEVERANCE c31; full-RF video accepted",
  "severed":True,"terminal_rf2_kN":0.026873496,"terminal_pct_of_peak":3.7069,"peak_rf2_kN":0.72496766,
  "hold_end_jump_pct":-5.9347,"d_healing_count":0,"h_healing_count":0,"elems":22954
 }
}
payload={
 "protocol":"INDEPENDENT_STRUCTURED_REVIEW_V1","correlation_id":HND,"task_id":TASK,
 "title":"23 Dec 2026 C2 R12 terminal c15/c16 failed (not severed; R9 severed preserved); C3 R4 c33 accepted 41.78% peak running; request next task",
 "branch":"exp/autonomous-driver-v1","commit_sha":COMMIT,
 "model_used":"Command Code coordinator Agent2; guarded SSH/preflight; local diagnostics; guarded bridge publisher.",
 "cases":cases,"image_manifest":images,
 "report_artifacts":{
   "base_url":BASE,
   "c2_r12_terminal":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R12_TERMINAL_HARVEST_20261223.json",
   "c2_r9_severance":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R9_SEVERANCE_HARVEST_20261223.json",
   "c3_monitor_md":"results/validation/adaptive_increment_controller_v1/C3_C4_V21DISC4L0_R2_MONITOR_20261223.md",
   "c3_all_cycles_frames_manifest":"results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R3_all_cycles_separate_frames_20261223.json"
 },
 "governance_status":{
   "master_goal_status":"OPEN",
   "tolerances_unchanged":"hold gate +/-5% RF2; healing==0; severance RF2<=5% peak; peak 5% Normal PASS; no gate weakening; disc radius 4*l0=0.03mm unchanged.",
   "active_jobs":{"1431324":"C3 R4 mediumq running c34 from c33 accepted"},
   "c2_status":"R12 terminal STOPPED_PHYSICAL_SNAP_EVENT c15/c16 failed; R9 1431316 COMPLETED_SEVERANCE c17 0.2168% peak preserved",
   "c3_status":"R4 running c34; accepted c33 1.6932521kN=41.7759% peak, hold -0.0647%, healing0/0",
   "c4_status":"COMPLETED_SEVERANCE c31 3.7069% peak",
   "shutdown_plan":"C3 R4 1431324 overnight; C2 R12 terminal awaiting Muse task; checkpoint committed 5426a718c."
 },
 "research_contract":{
   "goal_id":"METHOD_C_NORMAL_BASELINE_RESOLUTION_V1","method":"METHOD_C","operation":"normal_baseline_diagnosis_and_rerun",
   "numerical_uncertainty":"C2 R12 1431325 STOPPED_PHYSICAL_SNAP_EVENT accepted c15 documented snap RF2 .3102266kN=56.991% peak, c16 h0-h3 SOLVER_FAILED 12007 elems 21 distorted warnings (not severed); C3 R4 1431324 running accepted c33 1.6932521kN=41.7759% peak; C3 severance pending.",
   "expected_numerical_result":"Muse reviews C2 R12 c16 failure (12007 elems, 21 distorted, repair nodes_moved0, pin232/tol.05) and gives next bounded C2 operation while preserving R9 severance; C3 R4 continues c34+ to RF2<=5% peak; master OPEN.",
   "indicator_type":"METHOD_C_COMBINED_DRIVER","indicator_role":"METHOD_C_DRIVER","causal_evidence_status":"MISSING"
 },
 "requested_review":{
   "decision_type_B_scientific_acceptance":"Review C2 R12 c15/c16 failure root cause/evidence and C3 R4 c33 accepted 41.7759% peak; confirm all C3 cycle frames 1-33 and no gate weakening.",
   "decision_type_C_overall_goal":"Master OPEN; return APPROVE/REJECT/INSUFFICIENT_EVIDENCE with concise review_summary, evidence/gaps, master_goal_status OPEN, next_instruction_to_antigravity and matching top-level next_operation JSON object.",
   "question":[
     "What bounded next operation for C2 after R12 terminal STOPPED_PHYSICAL_SNAP_EVENT at c15/c16 failure (R9 already severed)? Keep or change near-saturated pin/repair/refinement strategy; specify exact checkpoint and acceptance.",
     "Confirm C3 R4 1431324 continues from c34 to severance with gate/healing unchanged; specify if any adjustment needed.",
     "Confirm only C3 R4 is overnight active; morning qstat no duplicates."
   ]
 }
}
out=R/"project_coordination/bridge_thesis_review"/(HND+".request-draft.txt")
out.write_text("[BRIDGE_HANDOFF_ID="+HND+"]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n"+json.dumps(payload,indent=2)+"\n",encoding="utf-8",newline="\n")
print(out,out.stat().st_size,"images",len(images))
