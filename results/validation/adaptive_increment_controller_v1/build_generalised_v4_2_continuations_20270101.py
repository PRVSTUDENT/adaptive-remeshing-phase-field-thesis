import copy,hashlib,json,sys
from pathlib import Path
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; CFG=HERE/"autonomous_driver_configs"; sys.path.insert(0,str(HERE)); import autonomous_driver_v1 as core
sha=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
def build(src,dst,status,variant,title,resume_cycle,prior_peak,source_job,accepted_attempt):
 c=json.loads((CFG/src).read_text(encoding="utf-8")); c=copy.deepcopy(c)
 rb=c["cycle"]["rollback"]; rb["resume_from_accepted_cycle"]=int(resume_cycle); rb["allow_config_change_on_resume"]=True; rb["allow_config_change_on_snap_resume"]=True; rb["restart_last_accepted_on_resume"]=False
 c["cycle"]["retained_peak_rf2_kN"]=prior_peak
 c["status"]=status; c["variant"]=variant; c["title"]=title
 c["lineage_provenance"]={"schema":"V4_1_TO_V4_2_MIXED_CONTINUATION_PROVENANCE_V1","source_job_id":source_job,"accepted_cycle":int(resume_cycle),"accepted_attempt_id":accepted_attempt,"source_framework":"V4.1 generalised","continuation_framework":"V4.2 narrow wedge + budget narrowing + Repository-safe producer","same_run_dir_lineage_inherited":True,"mixed_lineage_disclosed":True}
 out=CFG/dst; out.write_text(json.dumps(c,indent=2)+"\n",encoding="utf-8",newline="\n"); loaded=core.load_case_config(path=out); core.validate_case_config(loaded); return out,loaded
c2,cfg2=build("case2_consolidated_v2_d030_predictive_v4_2_generalised_r1.json","case2_consolidated_v2_d030_predictive_v4_2_generalised_cont_c4.json","CONFIGURED_GENERALISED_V4_2_CASE2_CONT_C4","CASE2_V2_D030_PREDICTIVE_V4_2_GENERALISED_CONT_C4","CASE2 GENERALISED V4.2 continuation from V4.1 1432641 accepted cycle4 (mixed V4.1/V4.2 lineage preserved; same run_dir explicit resume; narrow wedge + budget narrowing; producer Repository-safe hotfix)",4,0.54724945,"1432641","cycle04_att02_h0")
c3,cfg3=build("case3_consolidated_v2_d030_reduced_fresh_v4_2_generalised_r1.json","case3_consolidated_v2_d030_reduced_fresh_v4_2_cont_c1.json","CONFIGURED_GENERALISED_V4_2_CASE3_CONT_C1","CASE3_V2_D030_REDUCED_FRESH_V4_2_CONT_C1","CASE3 GENERALISED V4.2 continuation prepared from V4.1 1432640 accepted cycle1 if job stops at sector/budget (mixed lineage disclosed; same run_dir explicit resume; narrow wedge + budget narrowing + Repository-safe producer)",1,None,"1432640","cycle01_att02_h1_PENDING_VERIFY")
print("C2",c2.name,sha(c2),"C3",c3.name,sha(c3))
tpl={"schema":"GENERALISED_V4_2_CONTINUATION_CONFIG_BUILD_20270101_V1","date":"2027-01-01","jobs":[{"case":"case2","config_path":str(c2.relative_to(ROOT)).replace("\\","/"),"config_sha256":sha(c2),"resume_cycle":4,"source_job":"1432641","prior_complete_peak_kN":0.54724945,"accepted_attempt":"cycle04_att02_h0"},{"case":"case3","config_path":str(c3.relative_to(ROOT)).replace("\\","/"),"config_sha256":sha(c3),"resume_cycle":1,"source_job":"1432640","prior_complete_peak_kN":None,"accepted_attempt":"cycle01_att02_h1_PENDING_VERIFY"}]}
(HERE/"GENERALISED_V4_2_CONTINUATION_CONFIG_BUILD_20270101.json").write_text(json.dumps(tpl,indent=2)+"\n",encoding="utf-8")
