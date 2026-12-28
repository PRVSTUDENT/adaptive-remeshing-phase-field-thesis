import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"; TPL_V1=CFG_DIR/"CONSOLIDATED_GENERIC_FRAMEWORK_TEMPLATE_V1.json"; TPL=CFG_DIR/"CONSOLIDATED_GENERIC_FRAMEWORK_TEMPLATE_V2_ALIGNED_D030.json"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
# Build V2 template from frozen V1 structure.
tpl=json.loads(TPL_V1.read_text(encoding="utf-8"))
tpl["schema"]="AUTONOMOUS_DRIVER_CONSOLIDATED_FRAMEWORK_TEMPLATE_V2"
tpl["framework_version"]="CONSOLIDATED_GUARD_RECEIVER_V2_ALIGNED_D030"
tpl["description"]="V2 aligned d>=0.30 framework: coverage guard and receiver band centres aligned to d>=0.30; full-plate corridor mode; path-ahead envelope aligned to max allowed tip jump (24*l0 jump + 4*l0 guard = 28*l0 ahead) and receiver enlargement cap 6 (28*l0 eval/refine envelope); consistent max-x d>=0.5 tip across re-nucleated components; keeps h<=l0/2, base refinement 6*l0, eval 4*l0, receiver 8/8, boundary/hole clearance recording and checkpoint inheritance assertion."
fp=tpl["framework_parameters"]
cg=fp["coverage_guard"]; cg["damage_threshold"]=0.30; cg["band_include_damage_threshold"]=0.30; cg["hotspot_damage_threshold"]=0.30; cg["max_coarse_ahead_enlargements"]=6
cg["notes"]="V2 aligned d>=0.30 framework: coverage guard and receiver band use same d>=0.30 threshold; path-ahead 4*l0 guard and max enlargement 6 (4*l0 eval/refine base + 6*4*l0 => 28*l0 forward envelope) aligned with max_tip_jump 24*l0; full-plate corridor; explicit boundary/hole-clearance exclusions recorded; h<=l0/2 unchanged; checkpoint assertion unchanged."
fp["path_ahead_guard"]={"enabled":True,"max_ahead_l0_mult":28.0,"max_tip_jump_l0_mult":24.0,"max_tip_regression_l0_mult":2.0,"tip_definition":"max_x_d_ge_0p5_across_components","notes":"V2: max-x d>=0.5 across all components consistently for donor and attempt; allowed tip jump 24*l0 and max corridor ahead 28*l0 = jump24*l0 + ahead guard4*l0, matched by max enlargement6 receiver envelope."}
fp["cycle"]["refinement"]["red_green"]["corridor"]["corridor_bounds_mode"]="full_plate"
fp["cycle"]["refinement"]["red_green"]["corridor"]["notes"]="V2 full_plate corridor: bounds equal geometry.plate_bounds; path-ahead guard max_ahead=28*l0 and max_tip_jump=24*l0 provide full allowed forward re-nucleation envelope with receiver enlargement6 radius28*l0; hole_clearance geometry-specific and recorded; base refinement 6*l0/eval4*l0 retained."
TPL.write_text(json.dumps(tpl,indent=2)+"\n",encoding="utf-8",newline="\n")
CASES={
 "case1":("case1_consolidated_v24.json","case1_consolidated_v2_d030_v25.json",None),
 "case2":("case2_consolidated_v32.json","case2_consolidated_v2_d030_v33.json",6),
 "case3":("case3_consolidated_v23.json","case3_consolidated_v2_d030_v24.json",23),
 "case4":("case4_consolidated_v24.json","case4_consolidated_v2_d030_v25.json",None),
}
out={"framework_version":tpl["framework_version"],"template_path":str(TPL.relative_to(REPO)).replace("\\","/"),"template_sha256":sha(TPL),"configs":{}}
for cid,(src,dst,resume_override) in CASES.items():
 base=json.loads((CFG_DIR/src).read_text(encoding="utf-8")); cfg=copy.deepcopy(base); l0=float(cfg["l0_mm"])
 for k in list(cfg):
  if k.endswith("_change_note") or k.endswith("_note") or k in ("note","upgrade_note"): cfg.pop(k,None)
 cfg["title"]=f"{cid.upper()} V2 aligned d>=0.30 framework continuation"; cfg["status"]="CONFIGURED_V2_ALIGNED_D030_FROZEN"; cfg["variant"]=str(cfg.get("variant") or cid.upper())+"_V2_D030"; cfg["framework_version"]=tpl["framework_version"]; cfg["framework_template"]=str(TPL.relative_to(REPO)).replace("\\","/")
 cfg["coverage_guard"]=copy.deepcopy(fp["coverage_guard"]); cfg["donor_h_guard"]=copy.deepcopy(fp["donor_h_guard"])
 pg=cfg.setdefault("path_ahead_guard",{}); pg["enabled"]=True; pg["max_ahead_mm"]=28.0*l0; pg["max_tip_jump_mm"]=24.0*l0; pg["max_tip_regression_mm"]=2.0*l0; pg["tip_definition"]="max_x_d_ge_0p5_across_components"
 cyc=cfg["cycle"]
 for k in ("max_cycles","iteration_cap","hold_gate_pct","max_halvings","u2_hold_compare_tol_mm","severance"): cyc[k]=copy.deepcopy(fp["cycle"][k])
 rb=cyc.setdefault("rollback",{})
 for k,v in fp["cycle"]["rollback"].items(): rb[k]=copy.deepcopy(v)
 if resume_override is not None: rb["resume_from_accepted_cycle"]=int(resume_override)
 if not rb.get("resume_after_terminal_snap"): rb["resume_after_terminal_snap"]=True
 ref=cyc["refinement"]; ref["strategy"]=fp["cycle"]["refinement"]["strategy"]; ref["ratio"]=fp["cycle"]["refinement"]["ratio"]
 ref["multi_hotspot"]=copy.deepcopy(fp["cycle"]["refinement"]["multi_hotspot"]); ref["multi_hotspot"]["damage_node_threshold"]=0.30; ref["final_stage_band"]=copy.deepcopy(fp["cycle"]["refinement"]["final_stage_band"]); ref.pop("cavity",None); ref.pop("ratio_max_power",None); ref.pop("ratio_power_rule",None)
 rg=ref["red_green"]; frg=copy.deepcopy(fp["cycle"]["refinement"]["red_green"])
 for k,v in frg.items():
  if k!="corridor": rg[k]=v
 geom=cfg["geometry"]; pb=[float(x) for x in geom["plate_bounds"]]; old=rg.get("corridor",{}) if isinstance(rg.get("corridor"),dict) else {}
 corr=copy.deepcopy(frg["corridor"]); corr["corridor_x_min_mm"]=pb[0]; corr["corridor_x_max_mm"]=pb[1]; corr["corridor_y_min_mm"]=pb[2]; corr["corridor_y_max_mm"]=pb[3]; corr["hole_clearance_mm"]=float(old.get("hole_clearance_mm",0.0)); corr["tip_ahead_mm"]=float(old.get("tip_ahead_mm",12.0*l0)); corr["wake_back_mm"]=float(old.get("wake_back_mm",0.3*l0)); corr["half_height_mm"]=float(old.get("half_height_mm",6.0*l0)); corr["damage_node_threshold"]=0.30; corr["corridor_bounds_mode"]="full_plate"; rg["corridor"]=corr
 dstp=CFG_DIR/dst; dstp.write_text(json.dumps(cfg,indent=2,sort_keys=False)+"\n",encoding="utf-8",newline="\n"); loaded=core.load_case_config(path=dstp); core.validate_case_config(loaded)
 out["configs"][cid]={"source_config":src,"config":dst,"sha256":sha(dstp),"l0_mm":l0,"resume_from_accepted_cycle":rb.get("resume_from_accepted_cycle"),"retained_peak_rf2_kN":cyc.get("retained_peak_rf2_kN"),"max_ahead_mm":pg["max_ahead_mm"],"max_tip_jump_mm":pg["max_tip_jump_mm"],"max_enlarge":cfg["coverage_guard"]["max_coarse_ahead_enlargements"],"damage_threshold":cfg["coverage_guard"]["damage_threshold"],"band_threshold":cfg["coverage_guard"]["band_include_damage_threshold"],"corridor_mode":corr["corridor_bounds_mode"]}
 print(cid,dst,"validated",sha(dstp),out["configs"][cid])
(HERE/"CONSOLIDATED_GUARD_RECEIVER_V2_CONFIG_BUILD_20261228.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
