import json, hashlib, urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
R=Path(r"D:\Master thesis\autonomous-driver-v1")
COMMIT="90eba84b007d3d5cd290d336a7fae0596eee39ec"
HND="HND-AUTODRV-C2R14-MUSE-20261224-007"
TASK="AUTODRV_C2R14_HANDOFF_20261224_007"
BASE="https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/"+COMMIT+"/"
def sha(p):
 h=hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest().upper()
def art(case,rel,kind,mime="image/png",rev="V21DISC4L0 family; commit "+COMMIT):
 p=R/rel
 return {"case_id":case,"path":rel,"repository_path":rel,"github_blob_url":BASE+rel,"sha256":sha(p),"artifact_kind":kind,"mime_type":mime,"mesh_source_revision":rev}
images=[
 art("C2","results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R14_fullRF_donor_cycles1_23_RFu_mesh_damage_20261224.mp4","C2_R14_severed_fullRF_donor_cycles1_23_video","video/mp4"),
 art("C2","results/validation/adaptive_increment_controller_v1/C2_R14_fullRF_cycle23_final_RFu_mesh_damage_20261224.png","C2_R14_cycle23_final_3col_poster"),
 art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R14_all_cycles/C2_R14_cycle23_mesh_only.png","C2_R14_cycle23_mesh_only_final_stage_band"),
 art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R14_all_cycles/C2_R14_cycle23_damage_only.png","C2_R14_cycle23_damage_only_final_stage_band"),
 art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R14_all_cycles/C2_R14_cycle22_mesh_only.png","C2_R14_cycle22_mesh_only_pre_final_stage_trigger"),
 art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R14_all_cycles/C2_R14_cycle22_damage_only.png","C2_R14_cycle22_damage_only_pre_final_stage_trigger"),
 art("C3","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle49_mesh_only.png","C3_R4_cycle49_mesh_only_running"),
 art("C3","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle49_damage_only.png","C3_R4_cycle49_damage_only_running"),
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
  "latest_state":"R14 1431417 COMPLETED_SEVERANCE c23 (final-stage band tip>=0.85W active at c23; frames/video/harvest uploaded); fresh 1431333 and R9 1431316 preserved",
  "R14_1431417":{
   "job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14","config":"case2_v23.json","resume_from_accepted_cycle":21,
   "queue":"mediumq","memory_gb":64,"walltime_hours":36,"node":"mnode012/0",
   "pbs_state":"F","exit_status":0,"pbs_log_finish":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14_FINISHED",
   "resources_used_walltime":"00:25:33","resources_used_cput":"00:25:09","resources_used_mem_kb":4646172,
   "status":"COMPLETED_SEVERANCE","termination_reason":"RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK","accepted_cycles":23,
   "terminal_cycle":23,"terminal_attempt_id":"cycle23_att01_h0_r1","terminal_status":"ACCEPTED_DOCUMENTED_SNAP",
   "terminal_rf2_kN":0.00045687845,"terminal_rf2_pct_of_peak":0.0843,"peak_rf2_kN":0.54208164,"threshold_kN":0.027104082,
   "hold_end_jump_pct":-12.7137,"e_el_hold_end_jump_pct":-13.5111,"e_fr_hold_end_jump_pct":7.6998,
   "d_healing_count":0,"h_healing_count":0,"elems":12848,"u2_end_mm":0.0078651429,"severed":True,
   "final_stage_band":{"triggered":True,"tip_x_mm":0.8875051141,"threshold_x_mm":0.85,"rect_mm":[0.85,1.0,0.6178603768,0.66565580059],
     "rule":"tip_x>=0.85*plate_width; rectangular x=0.85W..right edge; y extent same as tip/rightmost hotspot bbox; h<=l0/2 inside band (base limit, no gradual-ring relaxation)",
     "h_guard_before":{"h_max_mm":0.0225605515,"frac_h_le_l0_half":0.9757314584,"passed":False},
     "h_guard_after":{"h_max_mm":0.0037332113,"frac_h_le_l0_half":1.0,"passed":True,"band_elem_count":6619,"max_allowed_h_mm":0.00375},
     "hotspot_guards":"id0 PASS selected=0; id1 PASS max_selected_x_mm=0.92581897975 <= allowed=0.9725061141",
     "refinement_iterations":3,"receiver_elems":12848,"min_q4_jacobian":1.323175710599158e-07,"min_t3_area":8.742906308922826e-07},
   "run":"resume accepted cycle21 from fresh checkpoint; c22 tip 0.780318<0.85 band inactive, accepted documented snap 0.29434945 kN=54.2998% peak, 9448 elems; c23 donor c22 tip 0.887505>=0.85 triggers band, h_guard PASS, terminal severance 0.0843% peak; healing 0/0; 0 cutbacks"
  },
  "fresh_1431333":"COMPLETED_SEVERANCE c23 old run 0.2277% peak; preserved",
  "R9_1431316":"COMPLETED_SEVERANCE c17 0.2168% peak; preserved",
  "artifacts":{
   "harvest_json":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R14_SEVERANCE_HARVEST_20261224.json",
   "all_cycles_frames_manifest":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R14_all_cycles_separate_frames_20261224.json",
   "all_cycles_frames_dir":"results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R14_all_cycles/ (46 PNGs cycles1-23)",
   "video_mp4":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R14_fullRF_donor_cycles1_23_RFu_mesh_damage_20261224.mp4",
   "video_json":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R14_fullRF_donor_cycles1_23_RFu_mesh_damage_20261224.json",
   "video_sha256":sha(R/"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R14_fullRF_donor_cycles1_23_RFu_mesh_damage_20261224.mp4"),
   "video_bytes":(R/"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R14_fullRF_donor_cycles1_23_RFu_mesh_damage_20261224.mp4").stat().st_size,
   "video_frames":23,"donor_increments":312,"donor_cutoff_inc":311,"donor_endpoint_u2_mm":0.004265143070369959,"donor_endpoint_rf2_kN":0.4633632302284241,
   "run_summary":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r14/run_summary.json",
   "full_history":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r14/full_history.json",
   "cycle23_prepare_meta":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r14/attempts/cycle23_att01_h0_r1/prepare_meta.json"
  }
 },
 "C3":{
  "latest_state":"R4 1431324 RUNNING mediumq mnode039/0; accepted cycle49; cycle50 continuing; not severed",
  "job_id":"1431324.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R4_MQ64","queue":"mediumq","memory_gb":64,"walltime_hours":36,
  "accepted_cycles":49,"latest_accepted":{"cycle":49,"attempt_id":"cycle49_att01_h0_r2","rf2_end_kN":2.1574713,"rf2_pct_of_peak":53.2292,
   "peak_rf2_kN":4.0531747,"elems":32788,"hold_end_jump_pct":-0.0193,"d_healing_count":0,"h_healing_count":0,"u2_end_mm":0.20849033},
  "frames_1_49_manifest":"results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R4_all_cycles_separate_frames_20261224.json",
  "video_1_49_mp4":"results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R4_fullRF_donor_cycles1_49_RFu_mesh_damage_20261224.mp4"
 },
 "C4":{"latest_state":"R4 1431301 COMPLETED_SEVERANCE c31 3.7069% peak; preserved","severed":True}
}
payload={
 "protocol":"INDEPENDENT_STRUCTURED_REVIEW_V1","correlation_id":HND,"task_id":TASK,
 "title":"24 Dec 2026 C2 R14 1431417 COMPLETED_SEVERANCE c23 0.0843% peak via final-stage band tip>=0.85W; frames/video/harvest pushed; C3 R4 c49 53.23% running; request next task",
 "branch":"exp/autonomous-driver-v1","commit_sha":COMMIT,
 "model_used":"Command Code coordinator Agent2; guarded SSH/preflight; local rendering/audit; guarded bridge publisher.",
 "cases":cases,"image_manifest":images,
 "report_artifacts":{
  "base_url":BASE,
  "c2_r14_harvest":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R14_SEVERANCE_HARVEST_20261224.json",
  "c2_r14_frames_manifest":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R14_all_cycles_separate_frames_20261224.json",
  "c2_r14_video_json":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R14_fullRF_donor_cycles1_23_RFu_mesh_damage_20261224.json",
  "c2_r14_prepare_meta":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r14/attempts/cycle23_att01_h0_r1/prepare_meta.json",
  "c2_r14_run_summary":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r14/run_summary.json",
  "c3_frames_manifest":"results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R4_all_cycles_separate_frames_20261224.json",
  "c3_video_json":"results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R4_fullRF_donor_cycles1_49_RFu_mesh_damage_20261224.json"
 },
 "governance_status":{
  "master_goal_status":"OPEN",
  "tolerances_unchanged":"hold gate +/-5% RF2; healing==0; severance RF2<=5% peak; peak 5% Normal PASS; no gate weakening; disc radius 4*l0=0.03mm unchanged; final-stage band authorized by owner directive and verified h<=l0/2.",
  "active_jobs":{"1431324":"C3 R4 mediumq running c50; latest accepted c49 53.2292% peak"},
  "c2_status":"R14 1431417 COMPLETED_SEVERANCE c23 0.00045687845kN=0.0843% peak; final-stage band tip>=0.85W triggered; frames/video/harvest uploaded; fresh 1431333 and R9 1431316 preserved",
  "c3_status":"R4 running; accepted c49 2.1574713kN=53.2292% peak hold -0.0193% healing0/0; not severed",
  "c4_status":"COMPLETED_SEVERANCE c31 3.7069% peak"
 },
 "research_contract":{
  "goal_id":"METHOD_C_NORMAL_BASELINE_RESOLUTION_V1","method":"METHOD_C","operation":"normal_baseline_diagnosis_and_rerun",
  "numerical_uncertainty":"C2 R14 1431417 COMPLETED_SEVERANCE c23 RF2 0.00045687845kN=0.0843% peak after final-stage band trigger at tip_x 0.887505>=0.85 (h_guard before 0.02256/0.9757 FAIL -> after 0.0037332/1.0 PASS, 6619 band elems, 12848 elems); C3 R4 accepted c49 2.1574713kN=53.2292% peak still running; C3 severance pending.",
  "expected_numerical_result":"Muse reviews C2 R14 final-stage band severance c23, frames cycles1-23, full-RF video and prepare_meta, confirms no gate/radius weakening, and specifies the next bounded task; C3 R4 continues c50+ to RF2<=5% peak with hold/healing gates unchanged; master OPEN until C3 severed.",
  "indicator_type":"METHOD_C_COMBINED_DRIVER","indicator_role":"METHOD_C_DRIVER","causal_evidence_status":"MISSING"
 },
 "requested_review":{
  "decision_type_B_scientific_acceptance":"Review C2 R14 1431417 severance c23 with final-stage band tip>=0.85W (rect [0.85,1.0,0.61786,0.665656], h<=l0/2), all 23-cycle separate frames, full-RF video and harvest/prepare_meta, and C3 R4 c49 accepted 53.2292% peak; confirm no gate/radius weakening.",
  "decision_type_C_overall_goal":"Master OPEN; return APPROVE/REJECT/INSUFFICIENT_EVIDENCE with concise review_summary, evidence/gaps, master_goal_status OPEN, next_instruction_to_antigravity and matching top-level next_operation JSON object.",
  "question":[
   "Confirm C2 R14 1431417 COMPLETED_SEVERANCE c23 (0.0843% peak) with final-stage band evidence is accepted; specify any C2 closure task.",
   "Confirm C3 R4 1431324 continues c50+ to severance with existing gates and frame/handoff cadence.",
   "Confirm C2 fresh 1431333, R9 1431316 and C4 R4 1431301 remain accepted severance evidence; no duplicates."
  ]
 }
}
out=R/"project_coordination/bridge_thesis_review"/(HND+".request-draft.txt")
out.write_text("[BRIDGE_HANDOFF_ID="+HND+"]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n"+json.dumps(payload,indent=2)+"\n",encoding="utf-8",newline="\n")
print(out,out.stat().st_size,"images",len(images))
