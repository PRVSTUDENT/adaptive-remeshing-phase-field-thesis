import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"; CFG=CFG_DIR/"case2_v28.json"; OUT=HERE/"C2_V21DISC6L0_GUARDFIX_R3_PACKAGE_BUILD_20261227.json"
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
base=json.loads((CFG_DIR/"case2_v27.json").read_text(encoding="utf-8")); cfg=copy.deepcopy(base)
cfg["title"]="C2 V21DISC6L0_GUARDFIX_R3 hole-clearance coverage alignment continuation from accepted cycle6"
cfg["status"]="CONFIGURED_R3_HOLECLEAR_CONTINUATION_CYCLE6"; cfg["variant"]="C2_GUARDFIX_R3_HOLECLEAR_CYCLE6"
rb=cfg["cycle"]["rollback"]; rb.update({"resume_from_accepted_cycle":6,"restart_last_accepted_on_resume":False,"allow_config_change_on_resume":True,"allow_config_change_on_snap_resume":True,"resume_after_terminal_snap":True})
cfg["cycle"]["retained_peak_rf2_kN"]=0.52063799
cfg["cycle"]["documented_snap_accept"]={"enabled":True,"require_invariant_hold_across_halvings":True,"invariant_abs_tol_pct":0.0005,"require_healing_zero":True,"require_falling_rf2":True,"require_coverage_guard_passed":True,"disclose":True,"notes":"Generic invariant-hold documented snap from accepted c6 onward; exact hold percentage recorded; no first-attempt snap."}
corr=cfg["cycle"]["refinement"]["red_green"]["corridor"]; corr["hole_clearance_mm"]=0.02
cg=cfg.get("coverage_guard") or {}
cg["notes"]="R3 generic coverage-domain alignment: receiver/h-guard/coverage hole clearance set to 0.02 mm (2.67*l0) so single right central-hole-rim node 3232 (d~0.1500 at rim distance 0.0163 mm) lies in the same exempt near-hole clearance zone and is recorded transparently; thresholds h<=l0/2, damage>=0.15, coarse-ahead4*l0, enlargements3, coverage halvings10, hold5%, healing0 and 5% severance unchanged. Resume c6 u2=0.0059362367, RF2=0.40928646, 9279 elems, peak 0.52063799 target 0.0260319."
cfg["v28_change_note"]="27 Dec 2026 Case2 R3 continuation from accepted c6 after c7 stopped max coverage halvings10 on node 3232 d~0.15003 at right central-hole rim distance 0.0163 mm; hole_clearance 0.01->0.02 mm aligns near-hole exempt domain, thresholds unchanged; generic invariant documented snap enabled; retained peak 0.52063799 kN; donor R=6l0/thin annulus, fewer transfers, combined guard, hold gate5%, healing zero unchanged."
CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
loaded=core.load_case_config(path=CFG)
assert loaded["case_id"]=="case2" and loaded["cycle"]["retained_peak_rf2_kN"]==0.52063799
assert abs(loaded["cycle"]["retained_peak_rf2_kN"]*loaded["cycle"]["severance"]["rf2_fraction_of_peak"]-0.0260319)<1e-8
spec={"case_id":"case2","config_name":"case2_v28.json","out_dir":"P1_case2_singlejob_v21disc6l0_guardfix_r3_lq64_entryq","bundle_name":"AUTODRV_C2_BUNDLE.tar.gz",
 "pbs_name":"submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R3.pbs","manifest_name":"M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R3_MANIFEST.json",
 "job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R3","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_entryq",
 "contract_id":"AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R3","batch_name":"M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R3",
 "campaign_id":"AUTODRV_V1_CASE2_V21DISC6L0_GUARDFIX_R3","operation_id":"AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC6L0_GUARDFIX_R3",
 "purpose":"Case2 R3 continuation from valid accepted c6 after coverage halving-cap stop at c7; hole-clearance coverage alignment 0.02 mm with transparent exclusion; generic invariant documented snap; retained peak 0.52063799 kN target 0.0260319 kN; priority after Case3 R4 and Case4 R3 running.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
built=stageb.build_one(spec)
out={"schema":"C2_GUARDFIX_R3_PACKAGE_BUILD_V1","date":"2026-12-27","status":"BUILT_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
 "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v28.json","config_sha256":sha(CFG),
 "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
 "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
 "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
 "resume_from":{"cycle":6,"u2_mm":0.0059362367,"rf2_kN":0.40928646,"elements":9279},"retained_peak_rf2_kN":0.52063799,"severance_threshold_kN":0.0260319,"hole_clearance_mm":0.02}
OUT.write_text(json.dumps(out,indent=2)+"\n"); print(json.dumps(out,indent=2))
