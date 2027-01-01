import copy,hashlib,json,sys
from pathlib import Path
BASE=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1"); sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as core
CFG=BASE/"autonomous_driver_configs"; src=CFG/"case2_consolidated_v2_d030_predictive_v4_2_generalised_cont_c4.json"; dst=CFG/"case2_consolidated_v2_d030_predictive_v4_3_generalised_cont_c8.json"
sha=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
cfg=copy.deepcopy(json.loads(src.read_text(encoding="utf-8")))
cfg["title"]="CASE2 GENERALISED V4.3 continuation from 1432659 accepted cycle8 (sector-flip anchor/cap + steep ring2 budget narrowing; no submission yet)"
cfg["status"]="CONFIGURED_GENERALISED_V4_3_CASE2_CONT_C8"
cfg["variant"]="CASE2_V2_D030_PREDICTIVE_V4_3_GENERALISED_CONT_C8"
cfg["lineage_provenance"]={"schema":"V4_2_TO_V4_3_CONTINUATION_PROVENANCE_V1","source_framework":"V4.2 generalised stepfix (1432659 accepted cycle8)","continuation_framework":"V4.3 sector-flip anchor/cap + steep ring2 narrowing","source_job_id":"1432659","accepted_cycle":8,"accepted_attempt_id":"cycle08_att01_h0_r2","mixed_lineage_disclosed":True,"same_run_dir_lineage_inherited":True}
cfg["cycle"]["rollback"]["resume_from_accepted_cycle"]=8
cfg["cycle"]["retained_peak_rf2_kN"]=0.54724945
hs=cfg["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]
levels=[
 {"level":0,"core_half_angle_deg":30.0,"ring1_half_angle_deg":60.0,"ring2_half_angle_deg":75.0,"width_scale":1.0},
 {"level":1,"core_half_angle_deg":20.0,"ring1_half_angle_deg":40.0,"ring2_half_angle_deg":45.0,"width_scale":0.5},
 {"level":2,"core_half_angle_deg":10.0,"ring1_half_angle_deg":25.0,"ring2_half_angle_deg":30.0,"width_scale":0.25},
 {"level":3,"core_half_angle_deg":5.0,"ring1_half_angle_deg":12.0,"ring2_half_angle_deg":15.0,"width_scale":0.1},
 {"level":4,"core_half_angle_deg":2.5,"ring1_half_angle_deg":4.0,"ring2_half_angle_deg":5.0,"width_scale":0.05},
 {"level":5,"core_half_angle_deg":1.0,"ring1_half_angle_deg":2.5,"ring2_half_angle_deg":5.0,"width_scale":0.025},
 {"level":6,"core_half_angle_deg":0.5,"ring1_half_angle_deg":1.0,"ring2_half_angle_deg":5.0,"width_scale":0.0125},
]
hs["budget_narrowing"]["levels"]=levels
hs["budget_narrowing"]["note"]="V4.3: try levels in order; steep ring2 75->45->30->15->5deg while core<=ring1<=ring2; stop when prepared elems <= target_max; core h<=l0/2 and strict d>=0.30 incident audit never relaxed; terminal ELEMENT_BUDGET_EXCEEDED only after all levels exhausted."
hs["budget_narrowing"]["policy"]="v4_3_steep_ring2_progressive_wedge_angle_and_graded_width_narrowing_before_budget_failure"
hs["sector_flip_policy"]="anchor_sector_to_persisted_incoming_tip_to_hole_direction_forbid_backward_ray_cap_radius_to_hole_r_plus_6l0_after_far_side_renucleation"
hs["note"]="V4.3 narrow directional ligament wedge: anchor/forbid backward ray/cap on far-side re-nucleation; core h<=l0/2; graded ring1<=l0/ring2<=2l0; strict d>=0.30 incident audit unchanged; budget levels ring2 steep 75->45->30->15->5deg; no submission without later owner/Muse instruction."
dst.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
loaded=core.load_case_config(path=dst); core.validate_case_config(loaded)
rec={"schema":"GENERALISED_V4_3_CONFIG_BUILD_20270101_V1","date":"2027-01-01","source_config":{"path":str(src.relative_to(BASE.parents[2])).replace("\\","/"),"sha256":sha(src)},"config":{"path":str(dst.relative_to(BASE.parents[2])).replace("\\","/"),"sha256":sha(dst)},"resume_from_accepted_cycle":8,"levels":levels,"validated":True}
(BASE/"GENERALISED_V4_3_CONFIG_BUILD_20270101.json").write_text(json.dumps(rec,indent=2)+"\n",encoding="utf-8",newline="\n")
print("V43_CONFIG",sha(dst),"resume",loaded["cycle"]["rollback"]["resume_from_accepted_cycle"],"rings",[x["ring2_half_angle_deg"] for x in levels])
