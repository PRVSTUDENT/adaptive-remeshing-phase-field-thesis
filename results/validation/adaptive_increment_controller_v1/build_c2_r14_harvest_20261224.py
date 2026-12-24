#!/usr/bin/env python3
"""Write C2 R14 1431417 severance harvest JSON."""
import hashlib, json
from pathlib import Path
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"
EV=HERE/"autonomous_driver_v1_evidence/case2_real_v21disc4l0_r14"
def sha(p):
 h=hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest()
def rel(p): return str(Path(p).relative_to(ROOT)).replace("\\","/")
hist=json.loads((EV/"full_history.json").read_text()); acc=[r for r in hist["rows"] if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted") is True]; acc.sort(key=lambda r:int(r["cycle"]))
rs=json.loads((EV/"run_summary.json").read_text())
pm=json.loads((EV/"attempts/cycle23_att01_h0_r1/prepare_meta.json").read_text())
vm=json.loads((HERE/"C2_V21DISC4L0_R14_fullRF_donor_cycles1_23_RFu_mesh_damage_20261224.json").read_text())
fm=json.loads((HERE/"C2_V21DISC4L0_R14_all_cycles_separate_frames_20261224.json").read_text())
term=acc[-1]; c22=acc[-2]
out={
 "schema":"C2_V21DISC4L0_R14_SEVERANCE_HARVEST_V1",
 "job_id":"1431417.mmaster02","job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14",
 "pbs_state":"F","pbs_exit_status":0,"finish_confirmed_log":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14_FINISHED",
 "queue":"mediumq","memory_gb":64,"node":"mnode012/0","resources_used_walltime":"00:25:33","resources_used_cput":"00:25:09","resources_used_mem_kb":4646172,
 "config":"case2_v23.json","resume_from_accepted_cycle":21,"driver_version":"2.3.0",
 "status":"COMPLETED_SEVERANCE","termination_reason":"RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK",
 "accepted_cycles":len(acc),"peak_rf2_kN":rs["peak_rf2_kN"],"severance_threshold_kN":rs["severance_threshold_kN"],
 "terminal":{"cycle":int(term["cycle"]),"attempt_id":term["attempt_id"],"status":term["status"],
   "rf2_end_kN":term["rf2_end_kN"],"rf2_pct_of_peak":term["rf2_pct_of_peak"],"rf2_hold_end_jump_pct":term["rf2_hold_end_jump_pct"],
   "e_el_hold_end_jump_pct":term.get("e_el_hold_end_jump_pct"),"e_fr_hold_end_jump_pct":term.get("e_fr_hold_end_jump_pct"),
   "d_healing_count":term.get("d_healing_count"),"h_healing_count":term.get("h_healing_count"),
   "elems":int(term["elems"]),"u2_end_mm":term["u2_end_mm"],"max_d_end":term.get("max_d_end"),"severed":bool(term.get("severance_reached"))},
 "cycle22":{"cycle":22,"attempt_id":c22["attempt_id"],"status":c22["status"],"rf2_end_kN":c22["rf2_end_kN"],"rf2_pct_of_peak":c22["rf2_pct_of_peak"],"elems":int(c22["elems"]),"u2_end_mm":c22["u2_end_mm"]},
 "final_stage_band_cycle23":{"triggered":pm["refinement"]["final_stage_band"]["triggered"],
   "tip_x_mm":pm["refinement"]["final_stage_band"]["tip_x_mm"],"threshold_x_mm":pm["refinement"]["final_stage_band"]["threshold_x_mm"],
   "rect_mm":pm["refinement"]["final_stage_band"]["rect_mm"],"hotspot_id":pm["refinement"]["final_stage_band"]["hotspot_id"],
   "h_limit_over_l0":pm["refinement"]["final_stage_band"]["h_limit_over_l0"],
   "h_guard_before":{"h_max_mm":pm["refinement"]["donor_h_guard"]["before"]["h_max_mm"],"frac_h_le_l0_half":pm["refinement"]["donor_h_guard"]["before"]["frac_h_le_l0_half"],"passed":pm["refinement"]["donor_h_guard"]["before"]["passed"]},
   "h_guard_after":{"h_max_mm":pm["refinement"]["donor_h_guard"]["after"]["h_max_mm"],"frac_h_le_l0_half":pm["refinement"]["donor_h_guard"]["after"]["frac_h_le_l0_half"],"passed":pm["refinement"]["donor_h_guard"]["after"]["passed"],"band_elem_count":pm["refinement"]["donor_h_guard"]["after"]["band_elem_count"]},
   "hotspot_guards":pm["refinement"]["multi_hotspot"]["hotspot_guards"],
   "refinement_iterations":pm["refinement"]["refinement_iterations"],
   "receiver_elems":pm["receiver"]["elems"],"min_q4_jacobian":pm["conformity"]["min_q4_jacobian"],"min_t3_area":pm["conformity"]["min_t3_area"]},
 "artifacts":{
   "hist":rel(EV/"full_history.json"),"hist_sha256":sha(EV/"full_history.json"),
   "run_summary":rel(EV/"run_summary.json"),"run_summary_sha256":sha(EV/"run_summary.json"),
   "cycle23_prepare_meta":rel(EV/"attempts/cycle23_att01_h0_r1/prepare_meta.json"),"cycle23_prepare_meta_sha256":sha(EV/"attempts/cycle23_att01_h0_r1/prepare_meta.json"),
   "cycle22_snapshot":rel(EV/"attempts/cycle22_att01_h1_r1/mesh_damage_snapshot.json"),"cycle22_snapshot_sha256":sha(EV/"attempts/cycle22_att01_h1_r1/mesh_damage_snapshot.json"),
   "cycle23_snapshot":rel(EV/"attempts/cycle23_att01_h0_r1/mesh_damage_snapshot.json"),"cycle23_snapshot_sha256":sha(EV/"attempts/cycle23_att01_h0_r1/mesh_damage_snapshot.json"),
   "frames_manifest":rel(HERE/"C2_V21DISC4L0_R14_all_cycles_separate_frames_20261224.json"),"frames_manifest_sha256":sha(HERE/"C2_V21DISC4L0_R14_all_cycles_separate_frames_20261224.json"),"frames_dir":"results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C2_R14_all_cycles/","frames_files":fm["files_count"],
   "video_mp4":rel(HERE/"C2_V21DISC4L0_R14_fullRF_donor_cycles1_23_RFu_mesh_damage_20261224.mp4"),"video_mp4_sha256":sha(HERE/"C2_V21DISC4L0_R14_fullRF_donor_cycles1_23_RFu_mesh_damage_20261224.mp4"),"video_mp4_bytes":(HERE/"C2_V21DISC4L0_R14_fullRF_donor_cycles1_23_RFu_mesh_damage_20261224.mp4").stat().st_size,"video_frames":vm["frames"],"video_fps":vm["fps"],"video_donor_increments":vm["donor_curve"]["increments_plotted"],"video_donor_cutoff_inc":vm["donor_curve"]["cutoff_inc"],
   "video_manifest":rel(HERE/"C2_V21DISC4L0_R14_fullRF_donor_cycles1_23_RFu_mesh_damage_20261224.json"),"video_manifest_sha256":sha(HERE/"C2_V21DISC4L0_R14_fullRF_donor_cycles1_23_RFu_mesh_damage_20261224.json"),
   "poster":rel(HERE/"C2_R14_fullRF_cycle23_final_RFu_mesh_damage_20261224.png"),"poster_sha256":sha(HERE/"C2_R14_fullRF_cycle23_final_RFu_mesh_damage_20261224.png"),
   "cycle23_mesh_only":rel(HERE/"separate_frames_20261223/C2_R14_all_cycles/C2_R14_cycle23_mesh_only.png"),"cycle23_mesh_only_sha256":sha(HERE/"separate_frames_20261223/C2_R14_all_cycles/C2_R14_cycle23_mesh_only.png"),
   "cycle23_damage_only":rel(HERE/"separate_frames_20261223/C2_R14_all_cycles/C2_R14_cycle23_damage_only.png"),"cycle23_damage_only_sha256":sha(HERE/"separate_frames_20261223/C2_R14_all_cycles/C2_R14_cycle23_damage_only.png"),
 },
}
p=HERE/"C2_V21DISC4L0_R14_SEVERANCE_HARVEST_20261224.json"; p.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n",encoding="utf-8"); print(json.dumps({"path":str(p),"bytes":p.stat().st_size,"artifacts":len(out["artifacts"])}))
