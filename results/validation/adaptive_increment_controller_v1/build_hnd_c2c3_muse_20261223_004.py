import json, hashlib, urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
R=Path(r"D:\Master thesis\autonomous-driver-v1")
COMMIT="1516a2301b4ad9073483a447b6fc599ef69431c1"
HND="HND-AUTODRV-C2C3-MUSE-20261223-004"
TASK="AUTODRV_C2C3_HANDOFF_20261223_004"
BASE="https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/"+COMMIT+"/"
def sha(p):
    h=hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest().upper()
def art(case,rel,kind,mime="image/png"):
    p=R/rel
    return {"case_id":case,"path":rel,"repository_path":rel,"github_blob_url":BASE+rel,"sha256":sha(p),
            "artifact_kind":kind,"mime_type":mime,"mesh_source_revision":f"V21DISC4L0 family; commit {COMMIT}"}
images=[
 art("C3","results/validation/adaptive_increment_controller_v1/C3_C4_R2_LATEST_MESH_DAMAGE_20261223.png","latest_composite_c3_c30_c4_c30"),
 art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R9_cycle17_att01_h1_r7_mesh_only.png","C2_R9_severed_c17_mesh_only"),
 art("C2","results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R9_cycle17_att01_h1_r7_damage_only.png","C2_R9_severed_c17_damage_only"),
 art("C4","results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_fullRF_donor_cycles1_31_RFu_mesh_damage_20261223.mp4","C4_R4_fullRF_donor_cycles1_31_video","video/mp4"),
 art("C4","results/validation/adaptive_increment_controller_v1/C4_R4_fullRF_cycle31_final_RFu_mesh_damage_20261223.png","C4_R4_fullRF_cycle31_poster"),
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
 "C3":{
  "latest_state":"TERMINAL STOPPED_MAX_CYCLES; job 1431259 PBS F Exit0 wall 06:10:10; accepted 30 cycles; NOT severed; Muse next operation required",
  "job_id":"1431259.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R3_MQ64",
  "queue":"mediumq","memory_gb":64,"walltime_hours":36,"node":"mnode027/1",
  "pbs_state":"F","exit_status":0,"resources_used_walltime":"06:10:10",
  "status":"STOPPED_MAX_CYCLES","termination_reason":"ACCEPTED_CYCLES_REACHED_MAX_CYCLES",
  "severed":False,"accepted_cycles":30,"last_accepted_cycle":30,
  "last_accepted_attempt_id":"cycle30_att01_h0_r1","last_accepted_rf2_kN":1.6048034,"last_accepted_rf2_pct_of_peak":39.5937,
  "peak_rf2_kN":4.0531747,"severance_threshold_kN":0.202658735,
  "hold_end_jump_pct":-0.1071,"e_el_hold_end_jump_pct":-0.1071,"e_fr_hold_end_jump_pct":0.0542,
  "d_healing_count":0,"h_healing_count":0,"elems":28289,"q4":14083,"t3":14206,"n_nodes":21411,
  "solver_wall_sec":1254.649962,"driver_wall_sec":1646.654028,
  "note":"Reached max accepted cycles 30 without reaching <=5% peak; hold -0.1071% within gate, healing 0/0. Not severed; severance video NOT built. Need Muse/owner decision to resume cycle30 with extended max_cycles or alternate bounded task.",
  "evidence":{
   "terminal_json":"results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R3_TERMINAL_HARVEST_20261223.json",
   "run_summary":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/run_summary.json",
   "full_history":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/full_history.json",
   "cycle30_snapshot":"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/attempts/cycle30_att01_h0_r1/mesh_damage_snapshot.json"
  }
 },
 "C2":{
  "latest_state":"R9 1431316 COMPLETED_SEVERANCE c17; owner-directed R11 1431323 RUNNING mediumq from accepted cycle8 multi-hotspot hole-right guard",
  "R9":{"job_id":"1431316.mmaster02","status":"COMPLETED_SEVERANCE","pbs_state":"F","exit_status":0,"walltime":"00:16:43",
        "accepted_cycles":17,"terminal_attempt_id":"cycle17_att01_h1_r7","terminal_status":"ACCEPTED_DOCUMENTED_SNAP",
        "terminal_rf2_kN":0.0011802999,"terminal_rf2_pct_of_peak":0.2168,"peak_rf2_kN":0.54434311,"threshold_kN":0.027217156,
        "hold_end_jump_pct":-21.2633,"e_fr_hold_end_jump_pct":17.0101,"d_healing_count":0,"h_healing_count":0,"elems":11738},
  "R10":{"job_id":"1431322.mmaster02","pbs_state":"F","exit_status":1,"walltime":"00:00:06",
         "failure":"ValueError checkpoint config_sha256 mismatch: terminal COMPLETED_SEVERANCE checkpoint rejected config change v18->v19",
         "fix":"autonomous_driver_v1._load_checkpoint allows config change when allow_config_change_on_resume true and explicit rollback.resume_from_accepted_cycle set"},
  "R11":{"job_id":"1431323.mmaster02","job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R11",
         "config":"case2_v19.json","queue":"mediumq","memory_gb":64,"walltime_hours":36,"node":"mnode039/0",
         "state_at_check":"R","checkpoint_status":"RUNNING","accepted_cycles":8,"current_cycle":9,
         "donor_attempt_id":"cycle08_att01_h0_r1","in_progress_attempt":"cycle09_att01_h1_r8","target_u2_mm":0.0068151429,
         "right_of_hole_audit":{"c8_max_d":0.288,"c9_max_d":0.331,"c9_nodes_d_ge_0p3":30,
             "note":"c8 right max_d just below 0.3; c9 crosses 0.3 so multi-hotspot detects/guards right hotspot at cycle10"},
         "multi_hotspot":{"enabled":True,"threshold":0.3,"disc_radius_l0_mult":4.0,"disc_radius_mm":0.03,"guard_margin_l0_mult":0.5,
             "gradual_ring_count":2,"h_limit_l0":0.5,"path_ahead_guard":True},
         "fixes_retained":{"enhanced_sliver_repair":True,"damage_pin_saturated_tol":0.02,"step1_line_search":False,"step2_line_search":False},
         "manifest_sha256":"E9E85200C49B8A64FB77E969D78582F1559BDAA50D25CCC94E25945275926F97",
         "bundle_sha256":"FE6878036A172F5CC498DED082EE907053632770EAA0C2899EF19A6BFD647FE7"},
  "evidence":{
   "r9_severance":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R9_SEVERANCE_HARVEST_20261223.json",
   "r10_r11_resume":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R10_R11_CYCLE8_RESUME_20261223.json",
   "r11_build":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R11_PACKAGE_BUILD_20261223.json"
  }
 },
 "C4":{
  "latest_state":"R4 1431301 COMPLETED_SEVERANCE cycle31; full-RF donor+cycles video accepted",
  "severed":True,"terminal_rf2_kN":0.026873496,"terminal_pct_of_peak":3.7069,"peak_rf2_kN":0.72496766,
  "hold_end_jump_pct":-5.9347,"d_healing_count":0,"h_healing_count":0,"elems":22954,
  "video":"results/validation/adaptive_increment_controller_v1/C4_V21DISC4L0_R4_fullRF_donor_cycles1_31_RFu_mesh_damage_20261223.mp4"
 }
}
payload={
 "protocol":"INDEPENDENT_STRUCTURED_REVIEW_V1","correlation_id":HND,"task_id":TASK,
 "title":"23 Dec 2026 C3 1431259 TERMINAL STOPPED_MAX_CYCLES c30 1.6048kN 39.59% NOT severed; C2 R11 1431323 cycle8 early hole-right running; request next task",
 "branch":"exp/autonomous-driver-v1","commit_sha":COMMIT,
 "model_used":"Command Code coordinator Agent2; guarded SSH/preflight; local diagnostics; guarded bridge publisher.",
 "cases":cases,"image_manifest":images,
 "report_artifacts":{
   "base_url":BASE,
   "c3_terminal":"results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R3_TERMINAL_HARVEST_20261223.json",
   "c2_r11_resume":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R10_R11_CYCLE8_RESUME_20261223.json",
   "c2_r9_severance":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R9_SEVERANCE_HARVEST_20261223.json",
   "monitor_md":"results/validation/adaptive_increment_controller_v1/C3_C4_V21DISC4L0_R2_MONITOR_20261223.md"
 },
 "governance_status":{
   "master_goal_status":"OPEN",
   "tolerances_unchanged":"hold gate +/-5% RF2; healing==0; severance RF2<=5% peak; peak 5% Normal PASS; no gate weakening; disc radius 4*l0=0.03mm unchanged.",
   "active_jobs":{"1431323":"C2 R11 mediumq running c9 from accepted c8"},
   "c2_status":"R9 severed c17; R11 owner-directed c8 early hole-right running; R10 fail fixed",
   "c3_status":"STOPPED_MAX_CYCLES c30 1.6048kN=39.5937% peak; not severed; pending Muse continuation decision",
   "c4_status":"COMPLETED_SEVERANCE c31 3.7069% peak; video built",
   "shutdown_plan":"C2 R11 1431323 active overnight; C3 terminal awaiting Muse; checkpoint before 22:47; morning qstat no duplicates; 1hr/1.5hr checks scheduled."
 },
 "research_contract":{
   "goal_id":"METHOD_C_NORMAL_BASELINE_RESOLUTION_V1","method":"METHOD_C","operation":"normal_baseline_diagnosis_and_rerun",
   "numerical_uncertainty":"C3 1431259 stopped at max cycles 30 with RF2 1.6048034 kN=39.5937% peak (not severed), hold -0.1071%, healing0/0; need bounded continuation decision. C2 R11 1431323 running c9 after accepted c8; right max_d crosses 0.3 at c9.",
   "expected_numerical_result":"Muse specifies next bounded operation for C3 beyond STOPPED_MAX_CYCLES c30 (e.g. checkpoint resume c30 with extended max_cycles to reach RF2<=5% peak with gates/healing unchanged) and confirms C2 R11 c8 early hole-right refinement; master OPEN.",
   "indicator_type":"METHOD_C_COMBINED_DRIVER","indicator_role":"METHOD_C_DRIVER","causal_evidence_status":"MISSING"
 },
 "requested_review":{
   "decision_type_B_scientific_acceptance":"Review C3 terminal STOPPED_MAX_CYCLES c30 1.6048034kN 39.5937% peak not severed (hold -0.1071%, healing0/0) and C2 R11 c8 resume; confirm no gate/radius weakening.",
   "decision_type_C_overall_goal":"Master OPEN; return APPROVE/REJECT/INSUFFICIENT_EVIDENCE with concise review_summary, evidence/gaps, master_goal_status OPEN, next_instruction_to_antigravity and matching top-level next_operation JSON object.",
   "question":[
     "What bounded next operation should Agent2 execute for C3 after STOPPED_MAX_CYCLES at accepted cycle30 (not severed, 39.59% peak)? Specify resume cycle/max_cycles/acceptance and no gate weakening.",
     "Confirm C2 R11 1431323 cycle8 early multi-hotspot hole-right refinement guard is the right continuation while R9 severance is preserved.",
     "Confirm C2 R11 is the only overnight PK_AUTODRV job and morning qstat/no-duplicate plan."
   ]
 }
}
out=R/"project_coordination/bridge_thesis_review"/(HND+".request-draft.txt")
out.write_text("[BRIDGE_HANDOFF_ID="+HND+"]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n"+json.dumps(payload,indent=2)+"\n",encoding="utf-8",newline="\n")
print(out,out.stat().st_size,"images",len(images))
