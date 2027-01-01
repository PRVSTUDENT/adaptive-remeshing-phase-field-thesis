import copy,hashlib,json,sys
from pathlib import Path
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; CFG=HERE/"autonomous_driver_configs"; sys.path.insert(0,str(HERE)); import autonomous_driver_v1 as core
sha=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
levels=[
 {"level":0,"core_half_angle_deg":30.0,"ring1_half_angle_deg":60.0,"ring2_half_angle_deg":75.0,"width_scale":1.0},
 {"level":1,"core_half_angle_deg":20.0,"ring1_half_angle_deg":50.0,"ring2_half_angle_deg":75.0,"width_scale":0.5},
 {"level":2,"core_half_angle_deg":10.0,"ring1_half_angle_deg":40.0,"ring2_half_angle_deg":75.0,"width_scale":0.25},
 {"level":3,"core_half_angle_deg":5.0,"ring1_half_angle_deg":35.0,"ring2_half_angle_deg":75.0,"width_scale":0.1},
 {"level":4,"core_half_angle_deg":2.5,"ring1_half_angle_deg":32.5,"ring2_half_angle_deg":75.0,"width_scale":0.05},
 {"level":5,"core_half_angle_deg":1.0,"ring1_half_angle_deg":30.0,"ring2_half_angle_deg":72.5,"width_scale":0.025},
 {"level":6,"core_half_angle_deg":0.5,"ring1_half_angle_deg":15.0,"ring2_half_angle_deg":72.5,"width_scale":0.0125},
]
budget_narrowing={"enabled":True,"policy":"v4_2_progressive_wedge_angle_and_graded_width_narrowing_before_budget_failure","levels":levels,
 "note":"Try levels in order; stop when prepared elems <= target_max; record every narrowing level; core h<=l0/2 and strict d>=0.30 incident audit never relaxed; terminal ELEMENT_BUDGET_EXCEEDED only after all levels exhausted."}
def build(src,dst,status,variant,case):
 c=json.loads((CFG/src).read_text(encoding="utf-8")); c=copy.deepcopy(c); pc=c["cycle"]["predictive_refinement"]; v4=pc["v4"]; hs=v4["secondary_hole_protection"]
 hs.pop("far_side_cosine_min",None)
 hs["sector_radius_policy"]="hole_rim_to_nearest_far_side_boundary"
 hs["wedge_enabled"]=True
 hs["wedge_axis_policy"]="tip_through_obstacle_center_to_nearest_far_side_boundary_or_next_obstacle"
 hs["wedge_core_half_angle_deg"]=30.0
 hs["wedge_ring1_half_angle_deg"]=60.0
 hs["wedge_ring2_half_angle_deg"]=75.0
 hs["budget_narrowing"]=copy.deepcopy(budget_narrowing)
 hs["note"]="V4.2 narrow directional ligament wedge: axis tip->obstacle center->nearest far-side boundary/next obstacle; core h<=l0/2 only inside 30deg half-angle wedge; graded ring1 h<=l0 inside ring1 angle 60deg and ring2 h<=2l0 inside ring2 angle 75deg outside core wedge; annulus retained; strict d>=0.30 incident audit unchanged; budget narrowing levels recorded."
 v4["known_limitation"]="V4.2 replaces the V4.1 far-side half-disc core with a bounded directional wedge and adds progressive wedge/width narrowing before terminal budget failure. Live V4.2 peak/cost and live early-abort ODB extraction remain unproven until observed; never credit absent observations."
 v4["version"]="V4.2"
 c["status"]=status; c["variant"]=variant; c["driver_version"]="2.3.2"
 stp=c["cycle"]["predictive_refinement"]["v4"]["stepping"]
 stp["solver_increment_policy"]="damage_growth_adaptive_linear_hold_ramp"
 stp["triggers"]["rf_slope_deadband_fraction_of_peak"]=0.005
 stp["adaptive_cost_note"]="Linear hold-to-target Step-2 amplitude removes cosine+settle peak-slope inflation while preserving max_du2 bound; coarse activates when peak passed and all generic triggers clear; coarse weight scales with 1-growth_ratio; fine automatic re-entry on any trigger."
 c["cycle"]["step2_ramp"]="linear_hold"
 c["cycle"]["step2_settle_frac"]=0.0
 wr={"enabled":True,"policy":"widen_wedge_one_budget_level_while_narrowing_graded_ring_widths_before_terminal; exact local patch coordinates remain first remedy","levels":[{"remedy_level":1,"budget_narrowing_level":4,"width_scale":0.0125},{"remedy_level":2,"budget_narrowing_level":3,"width_scale":0.005},{"remedy_level":3,"budget_narrowing_level":2,"width_scale":0.0025}],"min_width_scale":0.0005,"note":"Recorded coverage remedy levels after local patch retries are exhausted; strict d>=0.30, core h<=l0/2 unchanged; never terminal until local patches and all wedge remedy levels exhausted."}
 for cg_key in ("coverage_guard",):
  if isinstance(c.get(cg_key),dict): c[cg_key]["wedge_widen_remedy"]=copy.deepcopy(wr)
 if isinstance((c.get("cycle") or {}).get("coverage_guard"),dict): c["cycle"]["coverage_guard"]["wedge_widen_remedy"]=copy.deepcopy(wr)
 c["cycle"]["load_stepping"]=copy.deepcopy(stp)
 c["title"]=case+" GENERALISED V4.2 STEPPING-COST FIX: narrow directional wedge + budget narrowing + damage-growth-adaptive fine/coarse stepping with linear_hold ramp, automatic coarse activation/re-entry, producer Repository hotfix, complete peak tracking; mixed lineage disclosed"
 out=CFG/dst; out.write_text(json.dumps(c,indent=2)+"\n",encoding="utf-8",newline="\n"); loaded=core.load_case_config(path=out); core.validate_case_config(loaded); return out,loaded
c2,cfg2=build("case2_consolidated_v2_d030_predictive_v4_1_generalised_r1.json","case2_consolidated_v2_d030_predictive_v4_2_generalised_r1.json","CONFIGURED_GENERALISED_V4_2_CASE2_R1","CASE2_V2_D030_PREDICTIVE_V4_2_GENERALISED_R1","CASE2")
c3,cfg3=build("case3_consolidated_v2_d030_reduced_fresh_v4_1_generalised_r1.json","case3_consolidated_v2_d030_reduced_fresh_v4_2_generalised_r1.json","CONFIGURED_GENERALISED_V4_2_CASE3_R1","CASE3_V2_D030_REDUCED_FRESH_V4_2_GENERALISED_R1","CASE3")
v42=cfg2["cycle"]["predictive_refinement"]["v4"]; v43=cfg3["cycle"]["predictive_refinement"]["v4"]
assert v42["secondary_hole_protection"]["budget_narrowing"]==v43["secondary_hole_protection"]["budget_narrowing"]
assert v42["secondary_hole_protection"]["wedge_core_half_angle_deg"]==v43["secondary_hole_protection"]["wedge_core_half_angle_deg"]==30.0
assert "far_side_cosine_min" not in v42["secondary_hole_protection"] and "far_side_cosine_min" not in v43["secondary_hole_protection"]
tpl={"schema":"GENERALISED_V4_2_FRAMEWORK_TEMPLATE_20270101_V1","frozen_framework":{"driver_version":"2.3.2","wedge_common":{k:v for k,v in v42["secondary_hole_protection"].items() if k not in ("element_budget","note")},"budget_narrowing":budget_narrowing,"stepping":copy.deepcopy(v42["stepping"]),"step2_inc_limit":copy.deepcopy(cfg2["cycle"]["step2_inc_limit"]),"documented_snap_recovery":True,"producer_repository_hotfix":True,"complete_peak_tracking":True,"l0_scope_fix":True},"case_differences":["geometry (holes/plate/notch/l0)","material/loading inputs","element budget scaled domain/l0: Case2 14000/16000; Case3 40000/50000","nominal advance Case2 0.0006/Case3 0.0125","pre-existing legacy case config fields inherited unchanged beyond common V4.2 template"],"configs":{"case2":str(c2.relative_to(ROOT)).replace("\\","/"),"case2_sha256":sha(c2),"case3":str(c3.relative_to(ROOT)).replace("\\","/"),"case3_sha256":sha(c3)}}
(CFG/"GENERALISED_V4_2_FRAMEWORK_TEMPLATE_20270101.json").write_text(json.dumps(tpl,indent=2)+"\n",encoding="utf-8")
print("C2",c2.name,sha(c2),"C3",c3.name,sha(c3),"WEDGE_EQ",True)
