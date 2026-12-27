import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"; CFG=CFG_DIR/"case4_v23.json"; OUT=HERE/"c4_r2_prep_20261226/C4_GUARDFIX_R4_PACKAGE_BUILD_20261227.json"
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
base=json.loads((CFG_DIR/"case4_v22.json").read_text(encoding="utf-8")); cfg=copy.deepcopy(base)
cfg["title"]="C4 V21DISC4L0_GUARDFIX_R4 outer-boundary low-damage coverage-domain continuation from accepted cycle9"
cfg["status"]="CONFIGURED_R4_BOUNDARY_COVERAGE_CYCLE9"; cfg["variant"]="C4_GUARDFIX_R4_BOUNDARY_COV_CYCLE9"
rb=cfg["cycle"]["rollback"]; rb.update({"resume_from_accepted_cycle":9,"restart_last_accepted_on_resume":False,"allow_config_change_on_resume":True,"allow_config_change_on_snap_resume":True,"resume_after_terminal_snap":True})
cfg["cycle"]["retained_peak_rf2_kN"]=0.71750227
cfg["coverage_guard"]["exclude_plate_boundary_low_damage"]=True
cfg["coverage_guard"]["plate_boundary_exclude_max_d"]=0.3
cfg["coverage_guard"]["notes"]=(cfg["coverage_guard"].get("notes") or "")+" R4: outer plate-boundary nodes below hotspot threshold 0.30 excluded transparently from outside-refined count to avoid invariant single boundary node 105 (d=0.1567 at c10, far from active crack band); high-damage boundary/exit nodes and all interior nodes remain gated; thresholds h<=l0/2, damage>=0.15, coarse-ahead4*l0, enlargements3, halvings10, hold5%, healing0, 5% severance unchanged. Resume c9 u2=0.00677007 RF2=0.27269996 21546 elems, peak 0.71750227 target 0.035875113."
cfg["v23_change_note"]="27 Dec 2026 Case4 R4 continuation from accepted c9 after c10 stopped max coverage halvings10 on invariant single left-boundary node105 d=0.1567 far from tip band. Generic coverage-domain fix: exclude low-damage (<hotspot threshold 0.30) outer plate-boundary nodes from outside-refined count with transparent excluded metrics; interior/high-d boundary gates unchanged; retained peak 0.71750227 kN; annuli-only donor/R6l0 discs/u2 advance/Step2 max/combined guard unchanged."
CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
loaded=core.load_case_config(path=CFG); assert loaded["case_id"]=="case4" and loaded["cycle"]["retained_peak_rf2_kN"]==0.71750227
spec={"case_id":"case4","config_name":"case4_v23.json","out_dir":"P2_case4_singlejob_v21disc4l0_guardfix_r4_lq64_entryq","bundle_name":"AUTODRV_C4_BUNDLE.tar.gz",
 "pbs_name":"submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R4.pbs","manifest_name":"M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R4_MANIFEST.json",
 "job_name":"PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R4","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_guardfix_r4_entryq",
 "contract_id":"AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX_R4","batch_name":"M1_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R4",
 "campaign_id":"AUTODRV_V1_CASE4_V21DISC4L0_GUARDFIX_R4","operation_id":"AUTODRV_V1_CASE4_SINGLEJOB_RUN_V21DISC4L0_GUARDFIX_R4",
 "purpose":"Case4 R4 continuation from accepted c9 after c10 max coverage halvings10 on low-d boundary node105; generic outer-boundary low-d coverage-domain exemption with transparent metrics; thresholds unchanged; retained peak 0.71750227 target 0.035875113; priority behind Case3 R6/Case2 R4 running; do not disturb.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
built=stageb.build_one(spec)
out={"schema":"C4_GUARDFIX_R4_PACKAGE_BUILD_V1","date":"2026-12-27","status":"BUILT_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
 "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v23.json","config_sha256":sha(CFG),
 "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
 "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
 "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
 "resume_from":{"cycle":9,"attempt_id":"cycle09_att02_h1","u2_mm":0.00677007,"rf2_kN":0.27269996,"elements":21546},"retained_peak_rf2_kN":0.71750227,"severance_threshold_kN":0.035875113,"exclude_plate_boundary_low_damage":True,"plate_boundary_exclude_max_d":0.3}
OUT.write_text(json.dumps(out,indent=2)+"\n"); print(json.dumps(out,indent=2))
