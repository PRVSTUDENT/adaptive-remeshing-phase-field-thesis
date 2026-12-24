import json, hashlib, urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
R=Path(r"D:\Master thesis\autonomous-driver-v1")
COMMIT="4433580d4e16915a45c94baa5e835d29ee001ceb"
HND="HND-AUTODRV-C2C3-MUSE-20261224-006"
TASK="AUTODRV_C2C3_HANDOFF_20261224_006"
BASE="https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/"+COMMIT+"/"
def sha(p):
 h=hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest().upper()
def art(case,rel,kind,mime="image/png"):
 p=R/rel
 return {"case_id":case,"path":rel,"repository_path":rel,"github_blob_url":BASE+rel,"sha256":sha(p),"artifact_kind":kind,"mime_type":mime,"mesh_source_revision":f"V21DISC4L0 family; commit {COMMIT}"}
images=[
 art("C2","results/validation/adaptive_increment_controller_v1/C2_FRESH_V21DISC4L0_fullRF_donor_cycles1_23_RFu_mesh_damage_20261223.mp4","C2_fresh_severed_fullRF_donor_cycles1_23_video","video/mp4"),
 art("C2","results/validation/adaptive_increment_controller_v1/C2_FRESH_fullRF_cycle23_final_RFu_mesh_damage_20261223.png","C2_fresh_cycle23_final_3col_poster"),
 art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_fresh_all_cycles/C2_fresh_cycle01_mesh_only.png","C2_fresh_all_cycles_cycle01_mesh_only"),
 art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_fresh_all_cycles/C2_fresh_cycle23_mesh_only.png","C2_fresh_all_cycles_cycle23_mesh_only"),
 art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_fresh_all_cycles/C2_fresh_cycle23_damage_only.png","C2_fresh_all_cycles_cycle23_damage_only"),
 art("C3","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C3_all_cycles/C3_cycle33_mesh_only.png","C3_R4_cycle33_mesh_only"),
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
  "latest_state":"FRESH backup 1431333 COMPLETED_SEVERANCE c23 (all frames/CSV/video uploaded); R13 1431329 failed c15/c16; R9 1431316 COMPLETED_SEVERANCE c17 preserved",
  "fresh_1431333":{
   "job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_FRESH","config":"case2_v22.json","queue":"mediumq","memory_gb":64,"walltime_hours":36,"node":"mnode012/0",
   "pbs_state":"F","exit_status":0,"resources_used_walltime":"02:28:08","status":"COMPLETED_SEVERANCE",
   "termination_reason":"RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK","accepted_cycles":23,
   "terminal_cycle":23,"terminal_attempt_id":"cycle23_att01_h0","terminal_status":"ACCEPTED_DOCUMENTED_SNAP",
   "terminal_rf2_kN":0.0012344304,"terminal_rf2_pct_of_peak":0.2277,"peak_rf2_kN":0.54208164,"threshold_kN":0.027104082,
   "hold_end_jump_pct":-12.5606,"e_el_hold_end_jump_pct":-13.3399,"e_fr_hold_end_jump_pct":7.6409,
   "d_healing_count":0,"h_healing_count":0,"elems":11990,"u2_end_mm":0.0078651429,"severed":True,
   "run":"fresh coarse donor cycle1-23 multi-hotspot enabled from start; cycle5 peak 0.54208164; c22/c23 documented snaps"},
  "R13_1431329":"FAILED PBS F Exit1 wall 00:17:43; STOPPED_PHYSICAL_SNAP_EVENT accepted c15 (0.3102266 kN=56.991% peak); c16 h0-h3 SOLVER_FAILED 12,007 elems",
  "R9_1431316":"COMPLETED_SEVERANCE c17 (cycle17_att01_h1_r7 ACCEPTED_DOCUMENTED_SNAP) RF2 0.0011803 kN=0.2168% peak; preserved",
  "artifacts":{
   "all_cycles_frames_manifest":"results/validation/adaptive_increment_controller_v1/C2_FRESH_V21DISC4L0_all_cycles_separate_frames_20261223.json",
   "all_cycles_frames_dir":"results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_fresh_all_cycles/ (46 PNGs cycles1-23)",
   "rfu_full_csv":"results/validation/adaptive_increment_controller_v1/C2_FRESH_V21DISC4L0_RFu_donor_cycles1_23_20261223.csv",
   "rfu_cycles_csv":"results/validation/adaptive_increment_controller_v1/C2_FRESH_V21DISC4L0_RFu_cycles1_23_20261223.csv",
   "rfu_meta":"results/validation/adaptive_increment_controller_v1/C2_FRESH_RFU_CSV_20261223.json",
   "video_mp4":"results/validation/adaptive_increment_controller_v1/C2_FRESH_V21DISC4L0_fullRF_donor_cycles1_23_RFu_mesh_damage_20261223.mp4",
   "video_json":"results/validation/adaptive_increment_controller_v1/C2_FRESH_V21DISC4L0_fullRF_donor_cycles1_23_RFu_mesh_damage_20261223.json",
   "video_sha256":"ff3963c096256fe53379467a285293f10af013a64d7b0452230ba79ffb6ce038",
   "video_bytes":362914,"video_frames":23,
   "donor_increments":312,"donor_cutoff_inc":311,"donor_endpoint_u2_mm":0.004265143070369959,"donor_endpoint_rf2_kN":0.4633632302284241,
   "run_summary":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_fresh/run_summary.json",
   "full_history":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_fresh/full_history.json"
  }
 },
 "C3":{
  "latest_state":"R4 1431324 RUNNING mediumq mnode039/0; accepted cycle47; cycle48 running; not severed",
  "job_id":"1431324.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R4_MQ64","queue":"mediumq","memory_gb":64,"walltime_hours":36,
  "state_at_check":"R","checkpoint_status":"RUNNING","accepted_cycles":47,"current_cycle":48,
  "latest_accepted":{"cycle":47,"attempt_id":"cycle47_att01_h0_r2","rf2_end_kN":2.1043044,"rf2_pct_of_peak":51.9174,
    "peak_rf2_kN":4.0531747,"elems":32434,"hold_end_jump_pct":-0.0161,"d_healing_count":0,"h_healing_count":0,
    "u2_end_mm":0.20224033},
  "R3_1431259":"TERMINAL STOPPED_MAX_CYCLES c30 1.6048034kN=39.5937% peak not severed",
  "all_cycles_frames":"cycles 1-33 separate 66 PNGs committed 4e865f2e1/5426a718c; c34+ pending",
  "evidence":{"monitor_md":"results/validation/adaptive_increment_controller_v1/C3_C4_V21DISC4L0_R2_MONITOR_20261223.md"}
 },
 "C4":{"latest_state":"R4 1431301 COMPLETED_SEVERANCE c31 3.7069% peak; full-RF video accepted","severed":True}
}
payload={
 "protocol":"INDEPENDENT_STRUCTURED_REVIEW_V1","correlation_id":HND,"task_id":TASK,
 "title":"24 Dec 2026 C2 fresh backup 1431333 COMPLETED_SEVERANCE c23 0.2277% peak; all frames/CSV/video pushed; C3 R4 c47 51.92% running; request next task",
 "branch":"exp/autonomous-driver-v1","commit_sha":COMMIT,
 "model_used":"Command Code coordinator Agent2; guarded SSH/preflight; local rendering/audit; guarded bridge publisher.",
 "cases":cases,"image_manifest":images,
 "report_artifacts":{
   "base_url":BASE,
   "c2_frames_manifest":"results/validation/adaptive_increment_controller_v1/C2_FRESH_V21DISC4L0_all_cycles_separate_frames_20261223.json",
   "c2_rfu_full_csv":"results/validation/adaptive_increment_controller_v1/C2_FRESH_V21DISC4L0_RFu_donor_cycles1_23_20261223.csv",
   "c2_video_json":"results/validation/adaptive_increment_controller_v1/C2_FRESH_V21DISC4L0_fullRF_donor_cycles1_23_RFu_mesh_damage_20261223.json",
   "c2_run_summary":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_fresh/run_summary.json",
   "c3_monitor":"results/validation/adaptive_increment_controller_v1/C3_C4_V21DISC4L0_R2_MONITOR_20261223.md"
 },
 "governance_status":{
  "master_goal_status":"OPEN",
  "tolerances_unchanged":"hold gate +/-5% RF2; healing==0; severance RF2<=5% peak; peak 5% Normal PASS; no gate weakening; disc radius 4*l0=0.03mm unchanged.",
  "active_jobs":{"1431324":"C3 R4 mediumq running c48"},
  "c2_status":"FRESH 1431333 COMPLETED_SEVERANCE c23 0.0012344304kN=0.2277% peak; all frames/CSV/video uploaded; R9 1431316 COMPLETED_SEVERANCE c17 preserved",
  "c3_status":"R4 running c48; accepted c47 2.1043044kN=51.9174% peak hold -0.0161% healing0/0; not severed",
  "c4_status":"COMPLETED_SEVERANCE c31 3.7069% peak"
 },
 "research_contract":{
  "goal_id":"METHOD_C_NORMAL_BASELINE_RESOLUTION_V1","method":"METHOD_C","operation":"normal_baseline_diagnosis_and_rerun",
  "numerical_uncertainty":"C2 fresh backup 1431333 COMPLETED_SEVERANCE c23 RF2 0.0012344304kN=0.2277% peak; C2 R13 failed c15/c16; C3 R4 accepted c47 2.1043044kN=51.9174% peak still running; C3 severance pending.",
  "expected_numerical_result":"Muse confirms C2 fresh severance/frames/RF-u CSV/video and specifies next bounded task (C2 complete); C3 R4 continues c48+ to RF2<=5% peak with hold/healing gates unchanged; master OPEN until C3 severed.",
  "indicator_type":"METHOD_C_COMBINED_DRIVER","indicator_role":"METHOD_C_DRIVER","causal_evidence_status":"MISSING"
 },
 "requested_review":{
  "decision_type_B_scientific_acceptance":"Review C2 fresh backup C2 severance c23, all 23 cycles separate frames, RF-u CSV and full-RF 3-col video, and C3 R4 c47 accepted 51.9174% peak; confirm no gate/radius weakening.",
  "decision_type_C_overall_goal":"Master OPEN; return APPROVE/REJECT/INSUFFICIENT_EVIDENCE with concise review_summary, evidence/gaps, master_goal_status OPEN, next_instruction_to_antigravity and matching top-level next_operation JSON object.",
  "question":[
    "Confirm C2 fresh 1431333 COMPLETED_SEVERANCE c23 and uploaded frames/RF-u CSV/full-RF video are accepted; specify next C2 closure task if any.",
    "Confirm C3 R4 1431324 continues c48+ to severance with existing gates and frame/handoff cadence.",
    "Confirm C2 R9 1431316 and C4 R4 1431301 remain accepted severance evidence; no duplicates."
  ]
 }
}
out=R/"project_coordination/bridge_thesis_review"/(HND+".request-draft.txt")
out.write_text("[BRIDGE_HANDOFF_ID="+HND+"]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n"+json.dumps(payload,indent=2)+"\n",encoding="utf-8",newline="\n")
print(out,out.stat().st_size,"images",len(images))
