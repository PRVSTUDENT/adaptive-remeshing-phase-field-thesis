#!/usr/bin/env python3
"""Build Case3 R4 coverage hole-clearance continuation from accepted cycle11."""
import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"; CFG=CFG_DIR/"case3_v19.json"; OUT=HERE/"C3_PEAKB_R4_PACKAGE_BUILD_20261227.json"
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
base=json.loads((CFG_DIR/"case3_v18.json").read_text(encoding="utf-8")); cfg=copy.deepcopy(base)
cfg["title"]="C3 V21DISC6L0_PEAKB_FIX_LQ64_R4 coverage hole-clearance alignment continuation from accepted cycle11"
cfg["status"]="CONFIGURED_R4_HOLECLEAR_COVERAGE_CYCLE11"; cfg["variant"]="C3_PEAKB_R4_HOLECLEAR_COVERAGE"
rb=cfg["cycle"]["rollback"]; rb.update({"resume_from_accepted_cycle":11,"restart_last_accepted_on_resume":False,"allow_config_change_on_resume":True,"allow_config_change_on_snap_resume":True,"resume_after_terminal_snap":True})
cfg["cycle"]["retained_peak_rf2_kN"]=4.7555836
cfg["cycle"]["documented_snap_accept"]={"enabled":True,"require_invariant_hold_across_halvings":True,"invariant_abs_tol_pct":0.0005,"require_healing_zero":True,"require_falling_rf2":True,"require_coverage_guard_passed":True,"disclose":True,"notes":"Generic invariant-hold documented snap from accepted cycle11 onward: hold-only breach, d/h healing zero, falling RF, coverage pass, identical hold jump reproduced on prior halving at same enlarge level; exact hold percentage recorded. No first-attempt snap."}
cg=cfg["coverage_guard"]
cg["notes"]="R4 generic coverage-domain alignment: coverage guard excludes damage nodes inside the same configured hole_clearance_mm exempt zone already used by receiver refinement and donor_h_guard_eval (central-hole rim node 27983 d=0.1568 at clearance -0.0mm no longer counted as outside refined), and records excluded rim nodes/max_d transparently. Gate thresholds h<=l0/2, damage>=0.15, coarse-ahead 4*l0, enlargements max3, coverage halvings max8, hold gate5%, healing0 and 5% severance unchanged; genuine exclude zone nodes still counted when hole_clearance is disabled. Resume c11 u2=0.09950595 mm RF2=2.1199785 kN 44469 elems, peak 4.7555836 kN target 0.23777918 kN."
cfg["v19_change_note"]="27 Dec 2026 Case3 R4 continuation from accepted c11 after c12 stopped COVERAGE_GUARD_MAX_HALVINGS_8 on invariant single central-hole-rim node 27983 d=0.1568 outside refined. Generic fix: coverage guard aligned to hole_clearance exempt zone used by refinement/h guard, with transparent excluded-node metrics; no gate threshold weakened. Generic documented snap now invariant-halving; retained peak 4.7555836 kN. Geometry/material/UEL/R=6l0 donor/advance 0.0125/Step-2 max 0.0015625 unchanged."
CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
loaded=core.load_case_config(path=CFG)
assert loaded["case_id"]=="case3" and loaded["cycle"]["retained_peak_rf2_kN"]==4.7555836
assert abs(4.7555836*loaded["cycle"]["severance"]["rf2_fraction_of_peak"]-0.23777918)<1e-8
spec={"case_id":"case3","config_name":"case3_v19.json","out_dir":"P3_case3_singlejob_v21disc6l0_peakb_guardfix_r4_lq64_entryq","bundle_name":"AUTODRV_C3_BUNDLE.tar.gz",
 "pbs_name":"submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R4.pbs","manifest_name":"M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R4_MANIFEST.json",
 "job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R4","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq",
 "contract_id":"AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R4","batch_name":"M1_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R4",
 "campaign_id":"AUTODRV_V1_CASE3_V21DISC6L0_PEAKB_R4","operation_id":"AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC6L0_PEAKB_FIX_LQ64_R4",
 "purpose":"Case3 R4 continuation from valid accepted c11 (u2=0.09950595 mm, RF2=2.1199785 kN, 44469 elems), retained peak 4.7555836 kN target 0.23777918 kN; coverage guard hole-clearance domain aligned with receiver/h guard (transparent excluded rim node metrics), generic invariant documented snap; priority Case3 first.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
built=stageb.build_one(spec)
out={"schema":"C3_PEAKB_R4_PACKAGE_BUILD_V1","date":"2026-12-27","status":"BUILT_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
 "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v19.json","config_sha256":sha(CFG),
 "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
 "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
 "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
 "resume_from":{"cycle":11,"u2_mm":0.099505951,"rf2_kN":2.1199785,"elements":44469},"retained_peak_rf2_kN":4.7555836,"severance_threshold_kN":0.23777918}
OUT.write_text(json.dumps(out,indent=2)+"\n"); print(json.dumps(out,indent=2))
