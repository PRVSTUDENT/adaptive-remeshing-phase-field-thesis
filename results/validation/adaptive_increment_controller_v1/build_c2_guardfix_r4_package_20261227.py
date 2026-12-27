import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"; CFG=CFG_DIR/"case2_v29.json"; OUT=HERE/"C3_FAKE.json"
OUT=HERE/"C2_V21DISC6L0_GUARDFIX_R4_PACKAGE_BUILD_20261227.json"
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
base=json.loads((CFG_DIR/"case2_v28.json").read_text(encoding="utf-8")); cfg=copy.deepcopy(base)
cfg["title"]="C2 V21DISC6L0_GUARDFIX_R4 near-hole coverage clearance continuation from accepted cycle11"
cfg["status"]="CONFIGURED_R4_HOLECLEAR_0P03_CYCLE11"; cfg["variant"]="C2_GUARDFIX_R4_HOLECLEAR_CYCLE11"
rb=cfg["cycle"]["rollback"]; rb.update({"resume_from_accepted_cycle":11,"restart_last_accepted_on_resume":False,"allow_config_change_on_resume":True,"allow_config_change_on_snap_resume":True,"resume_after_terminal_snap":True})
cfg["cycle"]["retained_peak_rf2_kN"]=0.52063799
corr=cfg["cycle"]["refinement"]["red_green"]["corridor"]; corr["hole_clearance_mm"]=0.03
cg=cfg.get("coverage_guard") or {}; cg["notes"]="R4 generic near-hole coverage domain alignment: coarse hole-boundary ring extends to rim distance 0.0231 mm; hole clearance 0.03 mm aligns coverage exemption with the same receiver/h-guard zone; excluded rim nodes transparently recorded. Thresholds h<=l0/2, damage>=0.15, coarse-ahead4*l0, enlargements3, coverage halvings10, hold5%, healing0, 5% severance unchanged. Resume c11 u2=0.006468268 mm RF2=0.44027161 kN 9279 elems, peak 0.52063799 target 0.0260319."
cfg["v29_change_note"]="27 Dec 2026 Case2 R4 continuation from accepted c11 after c12 stopped max coverage halvings10 on next coarse central-hole rim node 3057 d=0.1500 at rim distance 0.0231 mm just outside 0.02 mm; hole_clearance 0.02->0.03 mm covers full coarse rim polygon ring, thresholds unchanged; retained peak 0.52063799 kN, generic invariant documented snap; donor/advance/physics unchanged."
CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
loaded=core.load_case_config(path=CFG); assert loaded["case_id"]=="case2" and loaded["cycle"]["retained_peak_rf2_kN"]==0.52063799
spec={"case_id":"case2","config_name":"case2_v29.json","out_dir":"P1_case2_singlejob_v21disc6l0_guardfix_r4_lq64_entryq","bundle_name":"AUTODRV_C2_BUNDLE.tar.gz",
 "pbs_name":"submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R4.pbs","manifest_name":"M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R4_MANIFEST.json",
 "job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R4","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_entryq",
 "contract_id":"AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R4","batch_name":"M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R4",
 "campaign_id":"AUTODRV_V1_CASE2_V21DISC6L0_GUARDFIX_R4","operation_id":"AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC6L0_GUARDFIX_R4",
 "purpose":"Case2 R4 continuation from valid accepted c11 after coverage halving-cap stop c12; hole_clearance 0.03 mm aligns full coarse hole-rim polygon exempt zone with transparent exclusion; thresholds unchanged; retained peak 0.52063799 target 0.0260319; submitted after Case2 R3 1431591 harvest.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
built=stageb.build_one(spec)
out={"schema":"C2_GUARDFIX_R4_PACKAGE_BUILD_V1","date":"2026-12-27","status":"BUILT_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
 "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v29.json","config_sha256":sha(CFG),
 "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
 "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
 "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
 "resume_from":{"cycle":11,"u2_mm":0.006468268,"rf2_kN":0.44027161,"elements":9279},"retained_peak_rf2_kN":0.52063799,"severance_threshold_kN":0.0260319,"hole_clearance_mm":0.03}
OUT.write_text(json.dumps(out,indent=2)+"\n"); print(json.dumps(out,indent=2))
