import copy,hashlib,json,sys
from pathlib import Path
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; CFG=HERE/"autonomous_driver_configs"; sys.path.insert(0,str(HERE)); import autonomous_driver_v1 as core
sha=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
inc_policy={"enabled":True,"safety_factor":1.25,"safety_margin":100,"minimum":200,
 "policy":"max(minimum, ceil(max(step2_num_increments,ceil(|advance|/max_du2),ceil(|u2_target|*max_amp_slope/max_du2))*safety_factor)+safety_margin); applied to every fine/coarse/halving Step-2 deck"}
def build(src,dst,status,variant,case):
 c=json.loads((CFG/src).read_text(encoding="utf-8")); c=copy.deepcopy(c); cyc=c["cycle"]; pc=cyc["predictive_refinement"]; v4=pc["v4"]
 cyc["step2_inc_limit"]=copy.deepcopy(inc_policy)
 v4["step2_inc_limit"]=copy.deepcopy(inc_policy)
 v4["secondary_hole_protection"]["note"]="Far-side ligament sector from every hole rim to nearest domain boundary in far-side direction derived from tip-to-hole vector plus plate_bounds; core h<=l0/2 plus graded rings; annuli never downgraded to zero before terminal severance; budget and advance scale from domain/l0 config."
 v4["known_limitation"]="V4.1 fixes l0 scope in non-empty ligament sector context, generic Step-2 INC limit, Python2.7 Abaqus producer, and separate complete raw-solver vs endpoint peak tracking. Live ODB concurrent access and live peak/cost remain unproven offline and must be observed live."
 ea=pc["early_abort"]; ea["note"]="Python2.7-compatible automatic ODB producer writes atomic feed during solve; backend polls and aborts doomed attempts. Live feed must be observed and reported; never credit abort if feed absent."
 c["status"]=status; c["variant"]=variant; c["driver_version"]="2.3.1"
 c["title"]=case+" GENERALISED V4.1 fresh validation: same one frozen framework template; fine initiation 0.5x nominal + >=80 Step2 inc/max1e-5, coarse stable propagation up to1.25x + V3 40/2e-5 with auto re-entry; generic Step-2 INC limit; l0 scope fixed; Python2.7 producer; complete raw-increment peak tracking"
 out=CFG/dst; out.write_text(json.dumps(c,indent=2)+"\n",encoding="utf-8",newline="\n"); loaded=core.load_case_config(path=out); core.validate_case_config(loaded); return out,loaded
c2,cfg2=build("case2_consolidated_v2_d030_predictive_v4_generalised_r1.json","case2_consolidated_v2_d030_predictive_v4_1_generalised_r1.json","CONFIGURED_GENERALISED_V4_1_CASE2_R1","CASE2_V2_D030_PREDICTIVE_V4_1_GENERALISED_R1","CASE2")
c3,cfg3=build("case3_consolidated_v2_d030_reduced_fresh_v4_generalised_r1.json","case3_consolidated_v2_d030_reduced_fresh_v4_1_generalised_r1.json","CONFIGURED_GENERALISED_V4_1_CASE3_R1","CASE3_V2_D030_REDUCED_FRESH_V4_1_GENERALISED_R1","CASE3")
v42=copy.deepcopy(cfg2["cycle"]["predictive_refinement"]["v4"]); v43=copy.deepcopy(cfg3["cycle"]["predictive_refinement"]["v4"])
assert v42["stepping"]==v43["stepping"]
assert v42["step2_inc_limit"]==v43["step2_inc_limit"]
assert {k:v for k,v in v42["secondary_hole_protection"].items() if k not in ("element_budget","note")}=={k:v for k,v in v43["secondary_hole_protection"].items() if k not in ("element_budget","note")}
assert cfg2["cycle"]["predictive_refinement"]["early_abort"]["policy"]==cfg3["cycle"]["predictive_refinement"]["early_abort"]["policy"]
tpl={"schema":"GENERALISED_V4_1_FRAMEWORK_TEMPLATE_20261231_V1","frozen_framework":{"driver_version":"2.3.1","stepping":copy.deepcopy(cfg2["cycle"]["predictive_refinement"]["v4"]["stepping"]),"step2_inc_limit":inc_policy,"v4_common":{k:v for k,v in v42.items() if k not in ("stepping","element_budget","secondary_hole_protection")},"secondary_hole_protection_common":{k:v for k,v in v42["secondary_hole_protection"].items() if k not in ("element_budget","note")},"documented_snap_recovery":True,"early_abort_producer_python27":True,"complete_peak_tracking":True,"l0_scope_fix":True},"case_differences":["geometry (holes/plate/notch/l0)","material/loading inputs","element budget scaled by domain/l0: Case2 14000 target/16000 fail-closed; Case3 40000 target/50000 fail-closed","nominal advance Case2 0.0006/Case3 0.0125"],"configs":{"case2":str(c2.relative_to(ROOT)).replace("\\","/"),"case2_sha256":sha(c2),"case3":str(c3.relative_to(ROOT)).replace("\\","/"),"case3_sha256":sha(c3)}}
(CFG/"GENERALISED_V4_1_FRAMEWORK_TEMPLATE_20261231.json").write_text(json.dumps(tpl,indent=2)+"\n",encoding="utf-8")
print("C2",c2.name,sha(c2),"C3",c3.name,sha(c3),"STEP_EQ",True,"INC_POLICY_EQ",True)
