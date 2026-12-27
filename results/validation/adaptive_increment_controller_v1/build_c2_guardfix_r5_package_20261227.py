import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"; CFG=CFG_DIR/"case2_v30.json"; OUT=HERE/"C2_V21DISC6L0_GUARDFIX_R5_PACKAGE_BUILD_20261227.json"
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
base=json.loads((CFG_DIR/"case2_v29.json").read_text(encoding="utf-8")); cfg=copy.deepcopy(base)
cfg["title"]="C2 V21DISC6L0_GUARDFIX_R5 outer-boundary low-damage coverage-domain continuation from accepted cycle16"
cfg["status"]="CONFIGURED_R5_BOUNDARY_COVERAGE_CYCLE16"; cfg["variant"]="C2_GUARDFIX_R5_BOUNDARY_COV_CYCLE16"
rb=cfg["cycle"]["rollback"]; rb.update({"resume_from_accepted_cycle":16,"restart_last_accepted_on_resume":False,"allow_config_change_on_resume":True,"allow_config_change_on_snap_resume":True,"resume_after_terminal_snap":True})
cfg["cycle"]["retained_peak_rf2_kN"]=0.52063799
cfg["cycle"]["iteration_cap"]=100
cg=cfg["coverage_guard"]
cg["exclude_plate_boundary_low_damage"]=True
cg["plate_boundary_exclude_max_d"]=0.3
cg["notes"]="R5 continuation from accepted c16 after c17 hit 100-attempt cap repeating coverage halvings on invariant outer plate corner node74 at (1.0,1.0) d~0.1500-0.1629, far from active crack band (tip ~0.613,0.557); node74 is outer boundary low-damage. Generic same coverage-domain exemption as Case4 R4: exclude outer plate-boundary nodes with d<hotspot threshold0.30, record excluded boundary nodes/maxd transparently; interior/high-d boundary gates unchanged. Thresholds h<=l0/2, damage>=0.15, coarse-ahead4*l0, enlargements3, halvings10, hold5%, healing0, 5% severance unchanged. Resume c16 u2=0.0070788149 mm RF2=0.47283421 kN 10078 elems, peak0.52063799 target0.0260319."
cfg["v30_change_note"]="27 Dec 2026 Case2 R5 continuation from accepted c16 after R4 STOPPED_ITERATION_CAP (100 attempts) at c17 repeating coverage halving on outer corner node74 (1,1) d0.1508<0.30 far from active band; generic outer-boundary low-damage coverage exemption with transparent metrics; thresholds unchanged; hole_clearance remains0.03; no widening."
CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
loaded=core.load_case_config(path=CFG); assert loaded["case_id"]=="case2" and loaded["cycle"]["retained_peak_rf2_kN"]==0.52063799
spec={"case_id":"case2","config_name":"case2_v30.json","out_dir":"P1_case2_singlejob_v21disc6l0_guardfix_r5_lq64_entryq","bundle_name":"AUTODRV_C2_BUNDLE.tar.gz",
 "pbs_name":"submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R5.pbs","manifest_name":"M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R5_MANIFEST.json",
 "job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R5","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_r5_entryq",
 "contract_id":"AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R5","batch_name":"M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R5",
 "campaign_id":"AUTODRV_V1_CASE2_V21DISC6L0_GUARDFIX_R5","operation_id":"AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC6L0_GUARDFIX_R5",
 "purpose":"Case2 R5 continuation from accepted c16 after R4 stopped iteration cap100 at c17 on outer corner node74 d0.1508; generic low-d outer-boundary coverage exemption with transparent recording; interior/high-d gates and thresholds unchanged; retained peak0.52063799 target0.0260319; priority Case3>Case1>Case2>Case4; do not disturb Case3 R6 1431623 or Case4 R4 1431676.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
built=stageb.build_one(spec)
out={"schema":"C2_GUARDFIX_R5_PACKAGE_BUILD_V1","date":"2026-12-27","status":"BUILT_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
 "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v30.json","config_sha256":sha(CFG),
 "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
 "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
 "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
 "resume_from":{"cycle":16,"attempt_id":"cycle16_att13_h9_r3","u2_mm":0.0070788149,"rf2_kN":0.47283421,"elements":10078},"retained_peak_rf2_kN":0.52063799,"severance_threshold_kN":0.0260319,"exclude_plate_boundary_low_damage":True,"plate_boundary_exclude_max_d":0.3,"hole_clearance_mm":0.03}
OUT.write_text(json.dumps(out,indent=2)+"\n"); print(json.dumps(out,indent=2))
