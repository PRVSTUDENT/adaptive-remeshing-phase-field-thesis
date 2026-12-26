#!/usr/bin/env python3
"""Build Case 3 Variant B R3 combined-rejection guard-fixed continuation from accepted cycle 6."""
from __future__ import annotations
import copy, hashlib, json, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"
CFG=CFG_DIR/"case3_v18.json"
OUT=HERE/"C3_PEAKB_COMBINED_GUARDFIX_R3_PACKAGE_BUILD_20261226.json"
def sha(p:Path)->str:
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
def main():
 base=json.loads((CFG_DIR/"case3_v17.json").read_text(encoding="utf-8"))
 cfg=copy.deepcopy(base)
 cfg["title"]="C3 V21DISC6L0_PEAKB combined-rejection guard-fixed continuation from accepted cycle6 to complete fracture"
 cfg["status"]="CONFIGURED_COMBINED_GUARD_FIX_CONTINUATION_CYCLE6"
 cfg["variant"]="C3_PEAKB_COMBINED_GUARD_FIX_R3"
 rb=cfg["cycle"]["rollback"]
 rb["resume_from_accepted_cycle"]=6
 rb["restart_last_accepted_on_resume"]=False
 rb["allow_config_change_on_resume"]=True
 rb["allow_config_change_on_snap_resume"]=True
 cfg["cycle"]["max_cycles"]=80
 cfg["cycle"]["iteration_cap"]=100
 cfg["cycle"]["wall_budget_sec"]=590400.0
 cg=cfg["coverage_guard"]
 cg["notes"]=("Combined-rejection guard-fixed continuation: whenever coarse elements remain within the path-ahead guard distance, enlarge the damage-derived refinement band/evaluation radius first by 4*l0 per level (max 3), even when outside-refined damage is simultaneously present; keep remesh advance unchanged during enlargement. Only after enlargements are exhausted with outside-refined damage persisting, or when no coarse-ahead reason exists, retain advance halving (max 8). Hold gate 5%, healing 0, severance RF2<=5% peak and snap policy unchanged.")
 cg["coarse_ahead_policy"]="enlarge_path_ahead_retry"
 cg["max_coarse_ahead_enlargements"]=3
 cg["coarse_ahead_enlarge_step_l0"]=4.0
 cfg["v18_change_note"]=("26 Dec 2026 Case3 Variant B R3 continuation from accepted cycle6 (u2=0.071380951 mm, RF2=3.9014177 kN, 17,620 elems, documented-snap accept): "
 "generic combined-rejection guard correction enlarges damage-derived path-ahead coverage first whenever coarse elements remain ahead, regardless of simultaneous outside-refined damage; advance halving retained only after enlargement exhaustion with persistent outside damage or when no coarse-ahead reason exists. "
 "Preserves R=6*l0 disc, remesh interval 0.0125 mm, Step-2 max increment 0.0015625 mm, physics/UEL, hold gate +/-5%, healing zero, snap policy and 5% severance; longq 168h budget.")
 cfg["coarse_donor"]["causal_cutoff"]["expected_from_recorded"]["note"]="unchanged frozen Variant B R=6*l0 donor and accepted c6 continuation state"
 CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
 loaded=core.load_case_config(path=CFG)
 assert loaded["case_id"]=="case3" and loaded["cycle"]["rollback"]["resume_from_accepted_cycle"]==6
 assert loaded["coverage_guard"]["coarse_ahead_policy"]=="enlarge_path_ahead_retry"
 assert loaded["cycle"]["hold_gate_pct"]==5.0 and loaded["cycle"]["severance"]["rf2_fraction_of_peak"]==0.05
 spec={
  "case_id":"case3","config_name":"case3_v18.json",
  "out_dir":"P3_case3_singlejob_v21disc6l0_peakb_guardfix_r3_lq64_entryq",
  "bundle_name":"AUTODRV_C3_BUNDLE.tar.gz",
  "pbs_name":"submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R3.pbs",
  "manifest_name":"M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R3_MANIFEST.json",
  "job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R3",
  "run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq",
  "contract_id":"AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R3",
  "batch_name":"M1_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R3",
  "campaign_id":"AUTODRV_V1_CASE3_V21DISC6L0_PEAKB_FIX_LQ64_R3",
  "operation_id":"AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC6L0_PEAKB_FIX_LQ64_R3",
  "purpose":"Case3 Variant B R3 continuation from accepted cycle6 (u2=0.071380951 mm, RF2=3.9014177 kN, 17620 elems): combined-rejection guard correction enlarges damage-derived path-ahead coverage first whenever coarse elements remain ahead, regardless of simultaneous outside-refined damage; preserves R=6*l0, remesh interval 0.0125, Step-2 max 0.0015625, physics/UEL, hold +/-5%, healing zero, snap policy, severance 5%; 64GB/168h longq.",
  "walltime":"168:00:00","walltime_hours":168,"memory_gb":64,
 }
 built=stageb.build_one(spec)
 out={"schema":"C3_PEAKB_COMBINED_GUARD_FIX_R3_PACKAGE_BUILD_V1","date":"2026-12-26","status":"BUILT_VERIFY_PENDING",
  "job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
  "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v18.json","config_sha256":sha(CFG),
  "manifest_path":("models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"]),"manifest_sha256":built["manifest_sha256"],
  "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
  "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
  "resume_from":{"u2_mm":0.071380951,"rf2_kN":3.9014177,"elements":17620,"cycle":6,"attempt_id":"cycle06_att04_h3_r2"},
  "guard_correction":"combined rejection with coarse-ahead -> enlarge first regardless of outside-refined damage; halve only after max enlargements with persistent outside damage or no coarse-ahead",
  "parameters":{"disc_radius_l0":6.0,"remesh_interval_mm":0.0125,"step2_max_u2_increment_mm":0.0015625,"max_cycles":80,"iteration_cap":100,"max_coarse_enlargements":3,"max_coverage_halvings":8,"severance_fraction":0.05}
 }
 OUT.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
 print(json.dumps(out,indent=2))
if __name__=="__main__": main()
