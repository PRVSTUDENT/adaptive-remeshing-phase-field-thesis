import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"; CFG=CFG_DIR/"case3_v21.json"; OUT=HERE/"C3_PEAKB_R6_PACKAGE_BUILD_20261227.json"
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
base=json.loads((CFG_DIR/"case3_v20.json").read_text(encoding="utf-8")); cfg=copy.deepcopy(base)
cfg["title"]="C3 V21DISC6L0_PEAKB_FIX_LQ64_R6 u2-hold rounding-tolerance continuation from accepted cycle12"
cfg["status"]="CONFIGURED_R6_U2_TOL_CYCLE12"; cfg["variant"]="C3_PEAKB_R6_U2TOL_CYCLE12"
rb=cfg["cycle"]["rollback"]; rb.update({"resume_from_accepted_cycle":12,"restart_last_accepted_on_resume":False,"allow_config_change_on_resume":True,"allow_config_change_on_snap_resume":True,"resume_after_terminal_snap":True})
cfg["cycle"]["retained_peak_rf2_kN"]=4.7555836
cfg["cycle"]["u2_hold_compare_tol_mm"]=1.0e-8
cfg["v21_change_note"]="27 Dec 2026 Case3 R6 continuation from accepted c12 after R5 Exit1 in c13 attempt1 prepare with ROLLBACK_U2_HOLD_BELOW_ACCEPTED_DONOR hold=0.10575595 vs accepted_donor=0.105755951 (1e-9 mm decimal-reporting rounding). Generic fix: compare hold vs accepted donor displacement with 1e-8 mm tolerance (pure validator + 3 offline tests; true larger rollback still rejected). R5 receiver level headroom allowed8/max8 retained, h<=l0/2 gate unchanged, hole-clearance coverage alignment/invariant documented snap retained."
CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
loaded=core.load_case_config(path=CFG); assert loaded["case_id"]=="case3" and loaded["cycle"]["retained_peak_rf2_kN"]==4.7555836
spec={"case_id":"case3","config_name":"case3_v21.json","out_dir":"P3_case3_singlejob_v21disc6l0_peakb_guardfix_r6_lq64_entryq","bundle_name":"AUTODRV_C3_BUNDLE.tar.gz",
 "pbs_name":"submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R6.pbs","manifest_name":"M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R6_MANIFEST.json",
 "job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R6","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq",
 "contract_id":"AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R6","batch_name":"M1_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R6",
 "campaign_id":"AUTODRV_V1_CASE3_V21DISC6L0_PEAKB_R6","operation_id":"AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC6L0_PEAKB_FIX_LQ64_R6",
 "purpose":"Case3 R6 continuation from valid accepted c12 after R5 failed Exit1 on 1e-9mm u2-hold rounding guard; generic 1e-8mm tolerance added and tested; receiver level headroom 8 retained; h<=l0/2 gate unchanged; priority Case3 first; running Case2 R4 1431619 and Case4 R3 1431580 untouched.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
built=stageb.build_one(spec)
out={"schema":"C3_PEAKB_R6_PACKAGE_BUILD_V1","date":"2026-12-27","status":"BUILT_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
 "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v21.json","config_sha256":sha(CFG),
 "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
 "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
 "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
 "resume_from":{"cycle":12,"attempt_id":"cycle12_att05_h1_r4","u2_mm":0.10575595,"rf2_kN":1.89049,"elements":47248},"retained_peak_rf2_kN":4.7555836,"severance_threshold_kN":0.23777918,"u2_hold_compare_tol_mm":1e-8,"receiver_allowed_max_level":8,"receiver_max_refinement_iterations":8}
OUT.write_text(json.dumps(out,indent=2)+"\n"); print(json.dumps(out,indent=2))
