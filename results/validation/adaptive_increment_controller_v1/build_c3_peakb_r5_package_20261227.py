import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"; CFG=CFG_DIR/"case3_v20.json"; OUT=HERE/"C3_PEAKB_R5_PACKAGE_BUILD_20261227.json"
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
base=json.loads((CFG_DIR/"case3_v19.json").read_text(encoding="utf-8")); cfg=copy.deepcopy(base)
cfg["title"]="C3 V21DISC6L0_PEAKB_FIX_LQ64_R5 receiver h-guard cap headroom continuation from accepted cycle12"
cfg["status"]="CONFIGURED_R5_RECEIVER_CAP_HEADROOM_CYCLE12"; cfg["variant"]="C3_PEAKB_R5_RECAP_CYCLE12"
rb=cfg["cycle"]["rollback"]; rb.update({"resume_from_accepted_cycle":12,"restart_last_accepted_on_resume":False,"allow_config_change_on_resume":True,"allow_config_change_on_snap_resume":True,"resume_after_terminal_snap":True})
cfg["cycle"]["retained_peak_rf2_kN"]=4.7555836
rg=cfg["cycle"]["refinement"]["red_green"]; rg["allowed_max_level"]=8; rg["max_refinement_iterations"]=8
rg["notes"]=(rg.get("notes") or "")+" R5: allowed_max_level/max_refinement_iterations 6->8 (with coverage enlarge level2 cap=10) after c13 receiver prepare failed DONOR_H_GUARD_UNSATISFIED at cap8 with worst late T3 h=0.145879>0.1425; late red-green-created T3 needs one more local refinement pass. Gate h<=l0/2 unchanged."
cfg["v20_change_note"]="27 Dec 2026 Case3 R5 continuation from valid accepted c12 (cycle12_att05_h1_r4, u2=0.10575595 mm, RF2=1.89049 kN, 47248 elems, peak retained 4.7555836, target 0.23777918). Root cause of R4 Exit1: c13 attempt3 receiver build at enlarge level2 exhausted cap8 red-green iterations on late T3 h=0.145879 > allowed0.1425 with 0 post-repair passes. Generic fix: raise receiver allowed_max_level and max_refinement_iterations 6->8 (cap10 at lvl2) so late T3 can refine; gate unchanged; hole-clearance domain alignment and invariant documented snap retained."
CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
loaded=core.load_case_config(path=CFG); assert loaded["case_id"]=="case3" and loaded["cycle"]["retained_peak_rf2_kN"]==4.7555836
spec={"case_id":"case3","config_name":"case3_v20.json","out_dir":"P3_case3_singlejob_v21disc6l0_peakb_guardfix_r5_lq64_entryq","bundle_name":"AUTODRV_C3_BUNDLE.tar.gz",
 "pbs_name":"submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R5.pbs","manifest_name":"M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R5_MANIFEST.json",
 "job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R5","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq",
 "contract_id":"AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R5","batch_name":"M1_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R5",
 "campaign_id":"AUTODRV_V1_CASE3_V21DISC6L0_PEAKB_R5","operation_id":"AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC6L0_PEAKB_FIX_LQ64_R5",
 "purpose":"Case3 R5 continuation from valid accepted c12 after R4 Exit1 receiver DONOR_H_GUARD_UNSATISFIED at cap8; raise red-green allowed_max_level/max_refinement_iterations 6->8 for late-T3 refinement headroom; gates unchanged; priority Case3 first; running Case2 R4 1431619 and Case4 R3 1431580 untouched.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
built=stageb.build_one(spec)
out={"schema":"C3_PEAKB_R5_PACKAGE_BUILD_V1","date":"2026-12-27","status":"BUILT_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
 "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v20.json","config_sha256":sha(CFG),
 "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
 "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
 "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
 "resume_from":{"cycle":12,"attempt_id":"cycle12_att05_h1_r4","u2_mm":0.10575595,"rf2_kN":1.89049,"elements":47248},"retained_peak_rf2_kN":4.7555836,"severance_threshold_kN":0.23777918,"receiver_level_headroom":{"allowed_max_level":8,"max_refinement_iterations":8}}
OUT.write_text(json.dumps(out,indent=2)+"\n"); print(json.dumps(out,indent=2))
