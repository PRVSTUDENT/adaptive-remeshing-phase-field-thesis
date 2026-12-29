import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE)); import autonomous_driver_v1 as core, build_autodrv_stageb_packages as stageb
CFG=HERE/"autonomous_driver_configs"; EV=HERE/"c2_lp_1431992_preemptive_stop_20261229/evidence"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
src=CFG/"case2_consolidated_v2_d030_lp_c7.json"; dst=CFG/"case2_consolidated_v2_d030_lp_c7_r4.json"
cfg=copy.deepcopy(json.loads(src.read_text(encoding="utf-8")))
cfg["title"]="CASE2 PB LOCAL-PATCH continuation from verified c7 (priority correction R4: stop 1431992 to let queued Case3 1431993 start; resubmit fresh Case2 only after 1431993 starts)"
cfg["status"]="CONFIGURED_V2_D030_PB_LOCAL_PATCH_C7_R4_FROZEN"; cfg["variant"]="CASE2_V2_D030_PB_LOCAL_PATCH_C7_R4"
cfg["cycle"]["rollback"]["resume_from_accepted_cycle"]=7; cfg["cycle"]["rollback"]["allow_config_change_on_resume"]=True; cfg["cycle"]["rollback"]["allow_config_change_on_snap_resume"]=True
cfg["cycle"]["retained_peak_rf2_kN"]=0.52045853; cfg["cycle"]["iteration_cap"]=100
cfg["coverage_guard"]["notes"]=(cfg["coverage_guard"].get("notes") or "")+" | R4 priority-correction continuation from same verified c7 after preemptive stop of 1431992; scientific local-patch config unchanged."
dst.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
loaded=core.load_case_config(path=dst); core.validate_case_config(loaded)
cp=core.assert_resume_checkpoint(EV,loaded); assert cp["case_id"]=="case2" and int(cp["accepted_cycles"])==7
s=json.loads((EV/"attempts/cycle07_att05_h1/mesh_damage_snapshot.json").read_text()); assert s["case_id"]=="case2" and int(s["cycle"])==7 and s["attempt_id"]=="cycle07_att05_h1"
hist=json.loads((EV/"full_history.json").read_text())["rows"]; acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; assert acc[-1]["attempt_id"]=="cycle07_att05_h1" and int(acc[-1]["cycle"])==7
job="PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LP_C7_R4"; out="P1_case2_singlejob_v2d030_lp_c7_r4_lq64_entryq"; bundle="AUTODRV_C2_LP_C7_R4_BUNDLE.tar.gz"; pbs="submit_"+job+".pbs"; man="M1_"+job+"_MANIFEST.json"
spec={"case_id":"case2","config_name":dst.name,"out_dir":out,"bundle_name":bundle,"pbs_name":pbs,"manifest_name":man,"job_name":job,"run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_fresh_r1_lq64_entryq","contract_id":"AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V2D030_LP_C7_R4","batch_name":"M1_"+job,"campaign_id":"AUTODRV_V1_CASE2_V2D030_LP_C7_R4","operation_id":"AUTODRV_V1_CASE2_SINGLEJOB_RUN_V2D030_LP_C7_R4","purpose":"Priority-correction fresh Case2 local-patch continuation from verified accepted c7 (cycle07_att05_h1) after stopping 1431992 to free slot for queued current Case3 1431993; resubmit exactly once and let it queue after verifying 1431993 starts; do not disturb 1431994/1431995.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
built=stageb.build_one(spec); od=REPO/"models/pandey_kumar_mode1/336_autonomous_driver_v1"/out
rec={"schema":"LOCAL_PATCH_C2_C7_R4_PACKAGE_BUILD_V1","date":"2026-12-29","key":"c2_1431992_resubmit_r4","case":"case2","source_config":src.name,"config_path":str(dst.relative_to(REPO)).replace("\\","/"),"config_sha256":sha(dst),"framework_version":cfg["framework_version"],"resume_cycle":7,"attempt":"cycle07_att05_h1","retained_peak":0.52045853,"threshold":0.0260229265,"job_name":job,"out_dir":out,"run_dir":spec["run_dir"],"manifest_path":str((od/man).relative_to(REPO)).replace("\\","/"),"manifest_name":man,"manifest_sha256":built["manifest_sha256"],"pbs_name":pbs,"pbs_sha256":built["pbs_sha256"],"bundle_name":bundle,"bundle_sha256":built["bundle_sha256"],"command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"assertion":{"pass":True,"accepted_cycles":cp["accepted_cycles"],"checkpoint_status":cp.get("status"),"target_cycle":7,"snapshot_case":s["case_id"],"snapshot_cycle":s["cycle"],"snapshot_attempt":s["attempt_id"],"history_u2":acc[-1].get("u2_end_mm"),"history_rf2":acc[-1].get("rf2_end_kN")},"contract_id":spec["contract_id"]}
(HERE/"LOCAL_PATCH_C2_C7_R4_PACKAGE_BUILD_20261229.json").write_text(json.dumps(rec,indent=2)+"\n",encoding="utf-8")
print(json.dumps(rec,indent=2))
