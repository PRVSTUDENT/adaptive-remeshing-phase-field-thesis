import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"; CFG=CFG_DIR/"case2_v31.json"; OUT=HERE/"C2_V21DISC6L0_GUARDFIX_R6_PACKAGE_BUILD_20261227.json"
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
base=json.loads((CFG_DIR/"case2_v30.json").read_text(encoding="utf-8")); cfg=copy.deepcopy(base)
cfg["title"]="C2 V21DISC6L0_GUARDFIX_R6 consolidated receiver-coverage continuation from accepted cycle2"
cfg["status"]="CONFIGURED_R6_CONSOLIDATED_CYCLE2"; cfg["variant"]="C2_GUARDFIX_R6_CONSOLIDATED_CYCLE2"
rb=cfg["cycle"]["rollback"]; rb.update({"resume_from_accepted_cycle":2,"restart_last_accepted_on_resume":False,"allow_config_change_on_resume":True,"allow_config_change_on_snap_resume":True,"resume_after_terminal_snap":True})
cfg["cycle"]["retained_peak_rf2_kN"]=0.52064362
corr=cfg["cycle"]["refinement"]["red_green"]["corridor"]; corr.update({"corridor_x_max_mm":1.0,"corridor_x_min_mm":0.0,"corridor_y_max_mm":1.0,"corridor_y_min_mm":0.0,"hole_clearance_mm":0.03,"tip_ahead_mm":0.085,"wake_back_mm":0.002,"damage_node_threshold":0.15,"include_damage_wake":True})
cfg["cycle"]["refinement"]["red_green"]["allowed_max_level"]=8
cfg["cycle"]["refinement"]["red_green"]["max_refinement_iterations"]=8
cg=cfg["coverage_guard"]; cg["band_include_damage_threshold"]=0.15; cg["exclude_plate_boundary_low_damage"]=True; cg["plate_boundary_exclude_max_d"]=0.3
cg["notes"]="R6 consolidated continuation from accepted R5 c2 after R5 fresh-dir unintended restart and c3 max path-ahead enlargements3 on coarse elements at x~0.614-0.638 clipped by corridor_x_max0.635 plus receiver level cap4. Consolidated generic fixes: (1) full-plate corridor bounds x/y0..1 so causal band centers are not clipped; (2) band_include_damage_threshold0.15 aligning receiver band centers with coverage d>=0.15 as Case3 R7; (3) receiver allowed_max_level8/max_iterations8 headroom; (4) existing low-d outer-boundary coverage exemption with transparent recording. hole_clearance0.03 unchanged; thresholds h<=l0/2, d>=0.15, coarse-ahead4*l0, enlargements3, halvings10, hold5%, healing0, 5% severance unchanged. Resume c2 u2=0.0054651429 mm RF2=0.49761119 kN 7553 elems, peak0.52064362 target0.026032181."
cfg["v31_change_note"]="27 Dec 2026 Case2 R6 continuation from accepted c2 in same R5 checkpoint dir after R5 STOPPED max coarse-ahead enlargements3 at c3 on elements coupled to corridor clip0.635 and level cap4. Consolidated fixes: full-plate corridor; band_include_damage_threshold0.15; receiver headroom8; low-d boundary exemption retained. No gate thresholds changed; hole_clearance0.03 unchanged."
CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
loaded=core.load_case_config(path=CFG); assert loaded["case_id"]=="case2" and loaded["cycle"]["retained_peak_rf2_kN"]==0.52064362
spec={"case_id":"case2","config_name":"case2_v31.json","out_dir":"P1_case2_singlejob_v21disc6l0_guardfix_r6_lq64_entryq","bundle_name":"AUTODRV_C2_BUNDLE.tar.gz",
 "pbs_name":"submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R6.pbs","manifest_name":"M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R6_MANIFEST.json",
 "job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R6","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_r5_entryq",
 "contract_id":"AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R6","batch_name":"M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R6",
 "campaign_id":"AUTODRV_V1_CASE2_V21DISC6L0_GUARDFIX_R6","operation_id":"AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC6L0_GUARDFIX_R6",
 "purpose":"Case2 R6 continuation from R5 accepted c2 in same remote checkpoint dir; consolidated full-plate corridor, band_include_damage_threshold0.15, receiver headroom8, low-d outer-boundary coverage exemption retained; thresholds unchanged; priority Case3 R7 1431692 and Case4 R4 1431676 untouched.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
built=stageb.build_one(spec)
out={"schema":"C2_GUARDFIX_R6_PACKAGE_BUILD_V1","date":"2026-12-27","status":"BUILT_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
 "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v31.json","config_sha256":sha(CFG),
 "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
 "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
 "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
 "resume_from":{"cycle":2,"attempt_id":"cycle02_att03_h0","u2_mm":0.0054651429,"rf2_kN":0.49761119,"elements":7553},"retained_peak_rf2_kN":0.52064362,"severance_threshold_kN":0.026032181,"band_include_damage_threshold":0.15,"corridor_full_plate":True,"receiver_allowed_max_level":8,"hole_clearance_mm":0.03}
OUT.write_text(json.dumps(out,indent=2)+"\n"); print(json.dumps(out,indent=2))
