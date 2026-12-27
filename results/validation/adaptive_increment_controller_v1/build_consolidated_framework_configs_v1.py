import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"
TPL=CFG_DIR/"CONSOLIDATED_GENERIC_FRAMEWORK_TEMPLATE_V1.json"
tpl=json.loads(TPL.read_text(encoding="utf-8")); fp=tpl["framework_parameters"]
CASES={
 "case1":("case1_v23.json","case1_consolidated_v24.json"),
 "case2":("case2_v31.json","case2_consolidated_v32.json"),
 "case3":("case3_v22.json","case3_consolidated_v23.json"),
 "case4":("case4_v23.json","case4_consolidated_v24.json"),
}
out_summary={"framework_version":tpl["framework_version"],"template_path":str(TPL.relative_to(REPO)).replace("\\","/"),"template_sha256":hashlib.sha256(TPL.read_bytes()).hexdigest().upper(),"configs":{}}
for cid,(src,dst) in CASES.items():
 base=json.loads((CFG_DIR/src).read_text(encoding="utf-8")); cfg=copy.deepcopy(base)
 # Strip historical patch-by-patch narratives; keep case provenance only.
 for k in list(cfg):
  if k.endswith("_change_note") or k.endswith("_note") or k in ("note","upgrade_note"):
   cfg.pop(k,None)
 cfg["title"]=f"{cid.upper()} consolidated frozen guard/receiver framework v1"
 cfg["status"]="CONFIGURED_CONSOLIDATED_FROZEN_V1"
 cfg["variant"]=str(cfg.get("variant") or cid.upper())+"_CONSOLIDATED_V1"
 cfg["framework_version"]=tpl["framework_version"]
 cfg["framework_template"]=str(TPL.relative_to(REPO)).replace("\\","/")
 # Frozen framework domains.
 cfg["coverage_guard"]=copy.deepcopy(fp["coverage_guard"])
 dg=copy.deepcopy(fp["donor_h_guard"]); cfg["donor_h_guard"]=dg
 cfg.setdefault("path_ahead_guard",{})["enabled"]=True
 cyc=cfg["cycle"]
 for k in ("max_cycles","iteration_cap","hold_gate_pct","max_halvings","u2_hold_compare_tol_mm","severance"):
  cyc[k]=copy.deepcopy(fp["cycle"][k])
 rb=cyc.setdefault("rollback",{})
 for k,v in fp["cycle"]["rollback"].items(): rb[k]=copy.deepcopy(v)
 # Keep resume target/run state from latest config but reset per-continuation restart flags generic.
 cyc.setdefault("retained_peak_rf2_kN", base.get("cycle",{}).get("retained_peak_rf2_kN"))
 ref=cyc["refinement"]; ref["strategy"]=fp["cycle"]["refinement"]["strategy"]; ref["ratio"]=fp["cycle"]["refinement"]["ratio"]
 ref["multi_hotspot"]=copy.deepcopy(fp["cycle"]["refinement"]["multi_hotspot"])
 ref["final_stage_band"]=copy.deepcopy(fp["cycle"]["refinement"]["final_stage_band"])
 ref.pop("cavity",None)  # stale second conflicting corridor rule; red_green_current only
 ref.pop("ratio_max_power",None); ref.pop("ratio_power_rule",None)
 rg=ref["red_green"]; frg=copy.deepcopy(fp["cycle"]["refinement"]["red_green"])
 for k,v in frg.items():
  if k!="corridor": rg[k]=v
 geom=cfg["geometry"]; l0=float(cfg["l0_mm"]); pb=[float(x) for x in geom["plate_bounds"]]
 oldcorr=rg.get("corridor",{}) if isinstance(rg.get("corridor"),dict) else {}
 corr=copy.deepcopy(frg["corridor"])
 corr["corridor_x_min_mm"]=pb[0]; corr["corridor_x_max_mm"]=pb[1]; corr["corridor_y_min_mm"]=pb[2]; corr["corridor_y_max_mm"]=pb[3]
 ahead_guard=float((cfg.get("path_ahead_guard") or {}).get("max_ahead_mm",0.0))
 corr["tip_ahead_mm"]=max(float(frg["corridor"]["tip_ahead_l0_mult"])*l0, ahead_guard, float(oldcorr.get("tip_ahead_mm",0.0)))
 corr["wake_back_mm"]=max(float(frg["corridor"]["wake_back_l0_mult"])*l0, float(oldcorr.get("wake_back_mm",0.0)))
 corr["half_height_mm"]=max(float(frg["corridor"]["half_height_l0_mult"])*l0, float(oldcorr.get("half_height_mm",0.0)))
 corr["hole_clearance_mm"]=float(oldcorr.get("hole_clearance_mm",0.0))
 corr.pop("corridor_bounds_mode",None); corr.pop("tip_ahead_l0_mult",None); corr.pop("wake_back_l0_mult",None); corr.pop("half_height_l0_mult",None)
 for k in ("corridor_bounds_mode","tip_ahead_l0_mult","wake_back_l0_mult","half_height_l0_mult"): corr.pop(k,None)
 rg["corridor"]=corr
 # Run-time resume target must not be present in frozen template; keep latest case run state for future continuation.
 dstp=CFG_DIR/dst
 dstp.write_text(json.dumps(cfg,indent=2,sort_keys=False)+"\n",encoding="utf-8",newline="\n")
 loaded=core.load_case_config(path=dstp); core.validate_case_config(loaded)
 out_summary["configs"][cid]={"source_config":src,"consolidated_config":dst,"sha256":hashlib.sha256(dstp.read_bytes()).hexdigest().upper(),"l0_mm":l0,"plate_bounds":pb,"hole_clearance_mm":corr["hole_clearance_mm"],"corridor_bounds_mm":[corr["corridor_x_min_mm"],corr["corridor_x_max_mm"],corr["corridor_y_min_mm"],corr["corridor_y_max_mm"]],"tip_ahead_mm":corr["tip_ahead_mm"],"wake_back_mm":corr["wake_back_mm"],"half_height_mm":corr["half_height_mm"],"iter_cap":cyc["iteration_cap"],"retained_peak_rf2_kN":cyc.get("retained_peak_rf2_kN"),"resume_from_accepted_cycle":rb.get("resume_from_accepted_cycle")}
 print(cid,dst,"validated",out_summary["configs"][cid]["sha256"])
( HERE/"CONSOLIDATED_GUARD_RECEIVER_V1_CONFIG_BUILD_20261227.json").write_text(json.dumps(out_summary,indent=2)+"\n",encoding="utf-8")
print(json.dumps(out_summary,indent=2))
