#!/usr/bin/env python3
"""Write C2 R15 1431424 failure/nonsevered harvest JSON."""
import hashlib, json
from pathlib import Path
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"
EV=HERE/"autonomous_driver_v1_evidence/case2_real_v21disc4l0_r15"
def sha(p):
 h=hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest()
def rel(p): return str(Path(p).relative_to(ROOT)).replace("\\","/")
hist=json.loads((EV/"full_history.json").read_text()); rows=hist["rows"]
acc=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted") is True]; acc.sort(key=lambda r:int(r["cycle"]))
rej=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted") is False]
rs=json.loads((EV/"run_summary.json").read_text()); c22=acc[-1]
vm=json.loads((HERE/"C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.json").read_text())
fm=json.loads((HERE/"C2_V21DISC4L0_R15_all_cycles_separate_frames_20261224.json").read_text())
pm22=json.loads((EV/"attempts/cycle22_att01_h1_r2/prepare_meta.json").read_text()); pm23=json.loads((EV/"attempts/cycle23_att01_h0_r2/prepare_meta.json").read_text())
out={
 "schema":"C2_V21DISC4L0_R15_FAILURE_NONSEVERED_HARVEST_V1",
 "job_id":"1431424.mmaster02","job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R15",
 "pbs_state":"F","pbs_exit_status":0,"finish_confirmed_log":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R15_FINISHED",
 "queue":"mediumq","memory_gb":64,"node":"mnode003/0*0","resources_used_walltime":"00:31:53","resources_used_cput":"00:31:29","resources_used_mem_kb":3870748,
 "config":"case2_v24.json","resume_from_accepted_cycle":21,"driver_version":"2.3.0",
 "status":"STOPPED_PHYSICAL_SNAP_EVENT","termination_reason":"GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW",
 "severance_achieved":False,"accepted_cycles":len(acc),"rejected_attempts":len(rej),"peak_rf2_kN":rs["peak_rf2_kN"],"severance_threshold_kN":rs["severance_threshold_kN"],
 "latest_accepted":{"cycle":int(c22["cycle"]),"attempt_id":c22["attempt_id"],"status":c22["status"],"rf2_end_kN":c22["rf2_end_kN"],"rf2_pct_of_peak":c22["rf2_pct_of_peak"],
   "rf2_hold_end_jump_pct":c22["rf2_hold_end_jump_pct"],"e_el_hold_end_jump_pct":c22.get("e_el_hold_end_jump_pct"),"e_fr_hold_end_jump_pct":c22.get("e_fr_hold_end_jump_pct"),
   "d_healing_count":c22.get("d_healing_count"),"h_healing_count":c22.get("h_healing_count"),"elems":int(c22["elems"]),"u2_end_mm":c22["u2_end_mm"],"max_d_end":c22.get("max_d_end"),"tip_x_mm":c22.get("tip_x_mm"),"tip_y_mm":c22.get("tip_y_mm")},
 "final_stage_band_cycle22":{"triggered":pm22["refinement"]["final_stage_band"]["triggered"],"trigger_threshold":0.75,"tip_x_mm":pm22["refinement"]["final_stage_band"]["tip_x_mm"],
   "threshold_x_mm":pm22["refinement"]["final_stage_band"]["threshold_x_mm"],"rect_mm":pm22["refinement"]["final_stage_band"]["rect_mm"],
   "h_guard_after":{"band_elem_count":pm22["refinement"]["donor_h_guard"]["after"]["band_elem_count"],"h_max_mm":pm22["refinement"]["donor_h_guard"]["after"]["h_max_mm"],"frac_h_le_l0_half":pm22["refinement"]["donor_h_guard"]["after"]["frac_h_le_l0_half"],"passed":pm22["refinement"]["donor_h_guard"]["after"]["passed"]},
   "hotspot_guards":pm22["refinement"]["multi_hotspot"]["hotspot_guards"],"receiver_elems":pm22["receiver"]["elems"],"iterations":pm22["refinement"]["refinement_iterations"]},
 "cycle23_failed_attempts":[{"cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"attempt_index":r.get("attempt_index"),"halving_level":r.get("halving_level"),
   "advance_mm":r.get("advance_mm"),"target_u2_mm":r.get("target_u2_mm"),"status":r.get("status"),"failure_reason":r.get("failure_reason"),
   "solver_status":r.get("solver_status"),"elems":r.get("elems"),"solver_wall_sec":r.get("solver_wall_sec"),"total_iterations":r.get("total_iterations"),"total_cutbacks":r.get("total_cutbacks")} for r in rej if int(r.get("cycle",-1))==23],
 "cycle23_receiver_diagnostics":{"final_stage_band":pm23["refinement"]["final_stage_band"],"h_guard_after":{"band_elem_count":pm23["refinement"]["donor_h_guard"]["after"]["band_elem_count"],"h_max_mm":pm23["refinement"]["donor_h_guard"]["after"]["h_max_mm"],"frac_h_le_l0_half":pm23["refinement"]["donor_h_guard"]["after"]["frac_h_le_l0_half"],"passed":pm23["refinement"]["donor_h_guard"]["after"]["passed"]},
   "hotspot_guards":pm23["refinement"]["multi_hotspot"]["hotspot_guards"],"refinement_iterations":pm23["refinement"]["refinement_iterations"],"receiver":pm23["receiver"],"damage_pin":pm23.get("damage_pin"),"distorted_repair":pm23.get("distorted_repair"),"conformity":pm23.get("conformity")},
 "failure_signature":"Step1 increment1: 10 cutbacks, 25 iterations each (250 total/attempt); largest residual DOF3 node4057; largest increment DOF3 node172; msg 'SOLUTION APPEARS TO BE DIVERGING / TOO MANY ATTEMPTS' across h0-h3; no converged increment",
 "interpretation":"Cycle22 accepted documented snap at RF2 0.18203183 kN=33.5802% peak, then c23 fixed-load Step1 failed on all four attempts (advance halved to 1.875e-5). Final-stage band itself passed h/hotspot guards (h_max 0.003685<=0.00375; 13573 elems). This is a numerical nonconvergence failure, not a guard breach; no blind retry.",
 "artifacts":{
   "hist":rel(EV/"full_history.json"),"hist_sha256":sha(EV/"full_history.json"),
   "run_summary":rel(EV/"run_summary.json"),"run_summary_sha256":sha(EV/"run_summary.json"),
   "c22_snapshot":rel(EV/"attempts/cycle22_att01_h1_r2/mesh_damage_snapshot.json"),"c22_snapshot_sha256":sha(EV/"attempts/cycle22_att01_h1_r2/mesh_damage_snapshot.json"),
   "c22_prepare_meta":rel(EV/"attempts/cycle22_att01_h1_r2/prepare_meta.json"),"c22_prepare_meta_sha256":sha(EV/"attempts/cycle22_att01_h1_r2/prepare_meta.json"),
   "c23_att01_prepare_meta":rel(EV/"attempts/cycle23_att01_h0_r2/prepare_meta.json"),"c23_att01_prepare_meta_sha256":sha(EV/"attempts/cycle23_att01_h0_r2/prepare_meta.json"),
   "c23_att04_prepare_meta":rel(EV/"attempts/cycle23_att04_h3_r2/prepare_meta.json"),"c23_att04_prepare_meta_sha256":sha(EV/"attempts/cycle23_att04_h3_r2/prepare_meta.json"),
   "frames_manifest":rel(HERE/"C2_V21DISC4L0_R15_all_cycles_separate_frames_20261224.json"),"frames_manifest_sha256":sha(HERE/"C2_V21DISC4L0_R15_all_cycles_separate_frames_20261224.json"),"frames_dir":"results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R15_all_cycles/","frames_files":fm["files_count"],
   "video_mp4":rel(HERE/"C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.mp4"),"video_mp4_sha256":sha(HERE/"C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.mp4"),"video_mp4_bytes":(HERE/"C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.mp4").stat().st_size,"video_frames":vm["frames"],"video_fps":vm["fps"],"video_donor_increments":vm["donor_curve"]["increments_plotted"],"video_donor_cutoff_inc":vm["donor_curve"]["cutoff_inc"],
   "video_manifest":rel(HERE/"C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.json"),"video_manifest_sha256":sha(HERE/"C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.json"),
   "poster":rel(HERE/"C2_R15_cycle22_final_NONSEVERED_RFu_mesh_damage_20261224.png"),"poster_sha256":sha(HERE/"C2_R15_cycle22_final_NONSEVERED_RFu_mesh_damage_20261224.png"),
   "cycle22_mesh_only":rel(HERE/"separate_frames_20261223/C2_R15_all_cycles/C2_R15_cycle22_mesh_only.png"),"cycle22_mesh_only_sha256":sha(HERE/"separate_frames_20261223/C2_R15_all_cycles/C2_R15_cycle22_mesh_only.png"),
   "cycle22_damage_only":rel(HERE/"separate_frames_20261223/C2_R15_all_cycles/C2_R15_cycle22_damage_only.png"),"cycle22_damage_only_sha256":sha(HERE/"separate_frames_20261223/C2_R15_all_cycles/C2_R15_cycle22_damage_only.png"),
 },
}
p=HERE/"C2_V21DISC4L0_R15_FAILURE_NONSEVERED_HARVEST_20261224.json"; p.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n",encoding="utf-8"); print(json.dumps({"path":str(p),"bytes":p.stat().st_size,"artifacts":len(out["artifacts"])}))
