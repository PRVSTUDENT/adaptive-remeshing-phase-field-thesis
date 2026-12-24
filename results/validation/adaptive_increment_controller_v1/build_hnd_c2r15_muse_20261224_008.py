import json, hashlib, urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
R=Path(r"D:\Master thesis\autonomous-driver-v1")
COMMIT="146b96e9a42f7b1d29449da0026e40bb8d41f73b"
HND="HND-AUTODRV-C2R15-MUSE-20261224-008"
TASK="AUTODRV_C2R15_HANDOFF_20261224_008"
BASE="https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/"+COMMIT+"/"
def sha(p):
 h=hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest().upper()
def art(case,rel,kind,mime="image/png",rev="V21DISC4L0 family; commit "+COMMIT):
 p=R/rel
 return {"case_id":case,"path":rel,"repository_path":rel,"github_blob_url":BASE+rel,"sha256":sha(p),"artifact_kind":kind,"mime_type":mime,"mesh_source_revision":rev}
images=[
 art("C2","results/validation/adaptive_increment_controller_v1/C2_R15_cycle22_final_NONSEVERED_RFu_mesh_damage_20261224.png","C2_R15_cycle22_final_3col_NONSEVERED_poster"),
 art("C2","results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.mp4","C2_R15_nonsevered_fullRF_donor_cycles1_22_video","video/mp4"),
 art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R15_all_cycles/C2_R15_cycle22_mesh_only.png","C2_R15_cycle22_mesh_only_tip075_band"),
 art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R15_all_cycles/C2_R15_cycle22_damage_only.png","C2_R15_cycle22_damage_only_tip075_band"),
 art("C3","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle49_mesh_only.png","C3_R4_cycle49_mesh_only_running"),
 art("C3","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle49_damage_only.png","C3_R4_cycle49_damage_only_running"),
]
def check(im):
 try:
  req=urllib.request.Request(im["github_blob_url"],method="HEAD",headers={"User-Agent":"Mozilla/5.0"})
  return urllib.request.urlopen(req,timeout=30).status
 except Exception as ex: return str(ex)
with ThreadPoolExecutor(max_workers=6) as ex: st=list(ex.map(check,images))
bad=[(im["path"],s) for im,s in zip(images,st) if s!=200]
if bad: print("BAD_URLS",bad); raise SystemExit(1)
print("verified",len(images),"artifact URLs HTTP 200")
cases={
 "C2":{
  "latest_state":"R15 1431424 STOPPED_PHYSICAL_SNAP_EVENT (NOT SEVERED): final-stage trigger tip>=0.75W fired at c22; c22 accepted documented snap 33.5802% peak; c23 h0-h3 all SOLVER_FAILED NONZERO_EXIT; R14 1431417 COMPLETED_SEVERANCE c23 0.0843% peak preserved",
  "R15_1431424":{
   "job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R15","config":"case2_v24.json","resume_from_accepted_cycle":21,
   "queue":"mediumq","memory_gb":64,"node":"mnode003/0*0","pbs_state":"F","exit_status":0,
   "pbs_log_finish":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R15_FINISHED","resources_used_walltime":"00:31:53","resources_used_cput":"00:31:29",
   "status":"STOPPED_PHYSICAL_SNAP_EVENT","termination_reason":"GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW","severance_achieved":False,"accepted_cycles":22,"rejected_attempts":4,
   "peak_rf2_kN":0.54208164,"severance_threshold_kN":0.027104082,
   "latest_accepted":{"cycle":22,"attempt_id":"cycle22_att01_h1_r2","status":"ACCEPTED_DOCUMENTED_SNAP","rf2_end_kN":0.18203183,"rf2_pct_of_peak":33.5802,"hold_end_jump_pct":-7.2191,"e_el_hold_end_jump_pct":-7.3554,"e_fr_hold_end_jump_pct":11.8221,"d_healing_count":0,"h_healing_count":0,"elems":12176,"u2_end_mm":0.0077151429,"tip_x_mm":0.94624100255},
   "final_stage_band_cycle22":{"triggered":True,"tip_x_mm":0.78031848182,"threshold_x_mm":0.75,"tip_x_fraction_of_width":0.75,"rect_mm":[0.75,1.0,0.62095411968,0.66539928009],"h_guard_after":{"band_elem_count":5535,"h_max_mm":0.0037332113,"frac_h_le_l0_half":1.0,"passed":True,"max_allowed_h_mm":0.00375},"hotspot_guards":"id0 PASS selected=0; id1 PASS max_selected_x_mm=0.8249495824 < allowed=0.8749808629","receiver_elems":12176,"iterations":4},
   "cycle23_failed_attempts":[
     {"attempt_id":"cycle23_att01_h0_r2","halving_level":0,"advance_mm":0.00015,"target_u2_mm":0.0078651429,"status":"REJECTED_NONCONVERGENCE","solver_status":"SOLVER_FAILED","failure_reason":"NON_CONVERGENCE_OR_INCOMPLETE_SOLVE:NONZERO_EXIT","elems":13573,"solver_wall_sec":198.625987,"total_iterations":250,"total_cutbacks":10},
     {"attempt_id":"cycle23_att02_h1_r2","halving_level":1,"advance_mm":0.000075,"target_u2_mm":0.0077901429,"status":"REJECTED_NONCONVERGENCE","solver_status":"SOLVER_FAILED","failure_reason":"NON_CONVERGENCE_OR_INCOMPLETE_SOLVE:NONZERO_EXIT","elems":13573,"solver_wall_sec":199.279301,"total_iterations":250,"total_cutbacks":10},
     {"attempt_id":"cycle23_att03_h2_r2","halving_level":2,"advance_mm":0.0000375,"target_u2_mm":0.0077526429,"status":"REJECTED_NONCONVERGENCE","solver_status":"SOLVER_FAILED","failure_reason":"NON_CONVERGENCE_OR_INCOMPLETE_SOLVE:NONZERO_EXIT","elems":13573,"solver_wall_sec":196.877772,"total_iterations":250,"total_cutbacks":10},
     {"attempt_id":"cycle23_att04_h3_r2","halving_level":3,"advance_mm":0.00001875,"target_u2_mm":0.0077338929,"status":"REJECTED_NONCONVERGENCE","solver_status":"SOLVER_FAILED","failure_reason":"NON_CONVERGENCE_OR_INCOMPLETE_SOLVE:NONZERO_EXIT","elems":13573,"solver_wall_sec":197.924942,"total_iterations":250,"total_cutbacks":10}],
   "cycle23_receiver_diagnostics":{"final_stage_band_rect_mm":[0.75,1.0,0.61337027886,0.66565580059],"tip_x_mm":0.94624100255,"h_guard_after":{"band_elem_count":7676,"h_max_mm":0.0036850027,"frac_h_le_l0_half":1.0,"passed":True},"hotspot_guards":"both PASS","elems":13573,"n_nodes":10909,"damage_pin_node_count":315,"distorted_after":103,"min_q4_jacobian":1.323175710599158e-07,"min_t3_area":7.046068652427628e-07},
   "failure_signature":"Step1 inc1: 10 cutbacks x 25 iterations (250/attempt); msg SOLUTION APPEARS TO BE DIVERGING / TOO MANY ATTEMPTS; largest scaled residual DOF3 node4057; largest increment DOF3 node172; all h0-h3 failed; no converged increment; fixed-load Step1 re-equilibration fails even at advance 1.875e-5.",
   "interpretation":"Guard and final-stage band did NOT breach (h_guard PASS h_max 0.003685<=0.00375, hotspot guards PASS). R15 cycle22 accepted with final band active and snap RF2 0.18203183 kN=33.5802% peak; c23 fixed-load re-equilibration nonconvergent on 13,573-elem receiver. Scientific/numerical failure requiring review, not blind retry.",
   "requested_next_task":"Review R15 failure evidence; prescribe next bounded C2 action (diagnose DOF3 near-saturated/pinning vs refined-band state transfer, or choose alternate route). Do not treat R15 as severance."
  },
  "R14_1431417":"COMPLETED_SEVERANCE c23 0.00045687845kN=0.0843% peak with trigger0.85W; preserved",
  "artifacts":{
   "failure_harvest_json":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R15_FAILURE_NONSEVERED_HARVEST_20261224.json",
   "all_cycles_frames_manifest":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R15_all_cycles_separate_frames_20261224.json","all_cycles_frames_dir":"results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R15_all_cycles/ (44 PNGs cycles1-22, nonsevered)",
   "video_mp4":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.mp4","video_json":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.json","video_sha256":sha(R/"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.mp4"),"video_bytes":(R/"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.mp4").stat().st_size,"video_frames":22,
   "c22_prepare_meta":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r15/attempts/cycle22_att01_h1_r2/prepare_meta.json","c23_att01_prepare_meta":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r15/attempts/cycle23_att01_h0_r2/prepare_meta.json","full_history":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r15/full_history.json","run_summary":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r15/run_summary.json"
  }
 },
 "C3":{
  "latest_state":"R4 1431324 RUNNING mediumq mnode039/0 (~9h03m); cycle50 att01 rejected GATE_BREACH PATH_TIP_JUMP_14.866625MM_GT_10MM; latest accepted still c49; not severed",
  "job_id":"1431324.mmaster02","accepted_cycles":49,"cycle50_status":"REJECTED_GATE_BREACH PATH_TIP_JUMP_14.866625MM_GT_10MM","latest_accepted":{"cycle":49,"attempt_id":"cycle49_att01_h0_r2","rf2_end_kN":2.1574713,"rf2_pct_of_peak":53.2292,"elems":32788,"hold_end_jump_pct":-0.0193},"frames_video_1_49":"pushed commit c44ac8eb5"
 },
 "C4":{"latest_state":"R4 1431301 COMPLETED_SEVERANCE c31 3.7069% peak; preserved","severed":True}
}
payload={
 "protocol":"INDEPENDENT_STRUCTURED_REVIEW_V1","correlation_id":HND,"task_id":TASK,
 "title":"24 Dec 2026 C2 R15 1431424 STOPPED_PHYSICAL_SNAP_EVENT NOT SEVERED: final-stage trigger tip>=0.75W fired c22 (33.58% peak), c23 h0-h3 SOLVER_FAILED; guard PASS; request next task",
 "branch":"exp/autonomous-driver-v1","commit_sha":COMMIT,
 "model_used":"Command Code coordinator Agent2; guarded SSH/preflight; local rendering/audit; guarded bridge publisher.",
 "cases":cases,"image_manifest":images,
 "report_artifacts":{
  "base_url":BASE,
  "c2_r15_failure_harvest":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R15_FAILURE_NONSEVERED_HARVEST_20261224.json",
  "c2_r15_frames_manifest":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R15_all_cycles_separate_frames_20261224.json",
  "c2_r15_video_json":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.json",
  "c2_r15_c22_prepare_meta":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r15/attempts/cycle22_att01_h1_r2/prepare_meta.json",
  "c2_r15_c23_prepare_meta":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r15/attempts/cycle23_att01_h0_r2/prepare_meta.json",
  "c2_r15_full_history":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r15/full_history.json"
 },
 "governance_status":{
  "master_goal_status":"OPEN",
  "tolerances_unchanged":"hold gate +/-5% RF2; healing==0; severance RF2<=5% peak; peak 5% Normal PASS; no gate weakening; disc radius 4*l0=0.03mm unchanged; final-stage trigger 0.75W with guard PASS but c23 solver nonconvergence preserved, no blind retry.",
  "active_jobs":{"1431324":"C3 R4 running c51 after c50 PATH_TIP_JUMP_14.8666mm>10mm gate rejection; latest accepted c49 53.2292% peak"},
  "c2_status":"R15 1431424 STOPPED_PHYSICAL_SNAP_EVENT NOT SEVERED: c22 accepted 0.18203183kN=33.5802% peak; c23 h0-h3 SOLVER_FAILED NONZERO_EXIT; R14 1431417 severance c23 0.0843% peak preserved",
  "c3_status":"R4 running; c50 rejected path tip jump; latest accepted c49 2.1574713kN=53.2292% peak not severed",
  "c4_status":"COMPLETED_SEVERANCE c31 3.7069% peak"
 },
 "research_contract":{
  "goal_id":"METHOD_C_NORMAL_BASELINE_RESOLUTION_V1","method":"METHOD_C","operation":"normal_baseline_diagnosis_and_rerun",
  "numerical_uncertainty":"C2 R15 1431424 NOT SEVERED: c22 accepted documented snap RF2 0.18203183kN=33.5802% peak; c23 receiver 13573 elems guard PASS (h_max 0.003685<=0.00375) but all four attempts h0-h3 failed Step1 inc1 NONZERO_EXIT after 250 iterations/10 cutbacks; R14 1431417 severance c23 0.0843% peak preserved; C3 R4 c50 path-tip-jump rejected, latest accepted c49 53.2292% peak.",
  "expected_numerical_result":"Muse reviews R15 failure evidence (not a severance) and gives the next bounded C2 action (diagnose DOF3/pinning vs refined-band state transfer, or alternate route) plus C3 continuation; master OPEN.",
  "indicator_type":"METHOD_C_COMBINED_DRIVER","indicator_role":"METHOD_C_DRIVER","causal_evidence_status":"MISSING"
 },
 "requested_review":{
  "decision_type_B_scientific_acceptance":"Review C2 R15 final-stage trigger 0.75W c22 acceptance and c23 nonconvergence failure evidence, guard PASS, nonsevered video/frames; reject any severance claim for R15.",
  "decision_type_C_overall_goal":"Master OPEN; return APPROVE/REJECT/INSUFFICIENT_EVIDENCE with concise review_summary, evidence/gaps, master_goal_status OPEN, next_instruction_to_antigravity and matching top-level next_operation JSON object.",
  "question":[
   "Confirm R15 1431424 is NOT severed (STOPPED_PHYSICAL_SNAP_EVENT c23 h0-h3 SOLVER_FAILED) despite final-stage trigger 0.75W and guards PASS; specify next bounded C2 diagnostic/correction.",
   "Confirm R14 1431417 c23 severance with 0.85W trigger remains accepted and preserved.",
   "Confirm C3 R4 1431324 continues after c50 PATH_TIP_JUMP gate rejection with latest accepted c49; specify continuation."
  ]
 }
}
out=R/"project_coordination/bridge_thesis_review"/(HND+".request-draft.txt")
out.write_text("[BRIDGE_HANDOFF_ID="+HND+"]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n"+json.dumps(payload,indent=2)+"\n",encoding="utf-8",newline="\n")
print(out,out.stat().st_size,"images",len(images))
