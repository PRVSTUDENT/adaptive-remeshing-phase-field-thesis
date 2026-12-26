#!/usr/bin/env python3
"""Build Case1 combined-rejection guard-fixed R2 continuation from accepted cycle24."""
from __future__ import annotations
import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"
CFG=CFG_DIR/"case1_v22.json"
OUT=HERE/"C1_GUARD_GUARD_FIX_R2_PACKAGE_BUILD_20261226.json"
def sha(p:Path)->str:
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
def main():
 base=json.loads((CFG_DIR/"case1_v21.json").read_text(encoding="utf-8"))
 cfg=copy.deepcopy(base)
 cfg["title"]="C1 V21DISC4L0_GUARDFIX_R2 combined-rejection continuation from accepted cycle24 to 5% severance"
 cfg["status"]="CONFIGURED_COMBINED_GUARD_FIX_CONTINUATION_CYCLE24"
 cfg["variant"]="C1_GUARD_R2_FROM_C24"
 rb=cfg["cycle"]["rollback"]
 rb["resume_from_accepted_cycle"]=24
 rb["restart_last_accepted_on_resume"]=False
 rb["allow_config_change_on_resume"]=True
 rb["allow_config_change_on_snap_resume"]=True
 cfg["cycle"]["retained_peak_rf2_kN"]=0.77496236
 cfg["cycle"]["max_cycles"]=80
 cfg["cycle"]["wall_budget_sec"]=590400.0
 if isinstance(cfg["cycle"].get("rf_tail_extension"),dict):
  cfg["cycle"]["rf_tail_extension"]["enabled"]=False
  cfg["cycle"]["rf_tail_extension"]["notes"]="Disabled for R2 continuation: stop at canonical RF2<=5% retained peak (0.038748118 kN) severance criterion."
 cg=cfg["coverage_guard"]
 cg["notes"]=("Combined-rejection guard-fixed Case1 R2 continuation from accepted cycle24: coarse-ahead rejection enlarges damage-derived path-ahead refinement band/evaluation radius first by 4*l0 per level (max 3) regardless of simultaneous outside-refined damage, keeping remesh advance unchanged; advance halving retained only after enlargement exhaustion with persistent outside damage or when no coarse-ahead reason exists (max 10). Hold gate 5%, healing zero, severance 5% retained peak (0.038748 kN), snap policy and R=4*l0 donor/geometry/material/UEL/1.5e-4 mm interval/Step-2 max 1.875e-5 mm unchanged.")
 cg["coarse_ahead_policy"]="enlarge_path_ahead_retry"
 cg["max_coarse_ahead_enlargements"]=3
 cg["coarse_ahead_enlarge_step_l0"]=4.0
 cfg["v22_change_note"]="26 Dec 2026 Case1 R2 continuation from accepted cycle24 (u2=0.007125 mm, RF2=0.44558794 kN, 13,450 elems): enables combined-rejection guard correction in driver, retains peak 0.77496236 kN via validated cycle.retained_peak_rf2_kN override so canonical 5% severance threshold=0.038748118 kN, disables tail extension, raises max_cycles to 80 and wall budget 590400 s (longq 168h). Geometry/material/UEL/R=4*l0 donor/remesh interval 1.5e-4 mm/Step-2 max 1.875e-5 mm/hold gate 5%/healing zero/snap policy unchanged."
 CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
 loaded=core.load_case_config(path=CFG)
 assert loaded["case_id"]=="case1" and loaded["cycle"]["rollback"]["resume_from_accepted_cycle"]==24
 assert abs(float(loaded["cycle"]["retained_peak_rf2_kN"])-0.77496236)<1e-12
 assert abs(float(loaded["cycle"]["retained_peak_rf2_kN"])*float(loaded["cycle"]["severance"]["rf2_fraction_of_peak"])-0.038748118)<1e-9
 assert loaded["coverage_guard"]["coarse_ahead_policy"]=="enlarge_path_ahead_retry"
 spec={"case_id":"case1","config_name":"case1_v22.json",
  "out_dir":"P0_case1_singlejob_v21disc4l0_guardfix_r2_lq64_entryq",
  "bundle_name":"AUTODRV_C1_BUNDLE.tar.gz",
  "pbs_name":"submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2.pbs",
  "manifest_name":"M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2_MANIFEST.json",
  "job_name":"PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2",
  "run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq",
  "contract_id":"AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX_R2",
  "batch_name":"M1_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2",
  "campaign_id":"AUTODRV_V1_CASE1_V21DISC4L0_GUARDFIX_R2",
  "operation_id":"AUTODRV_V1_CASE1_SINGLEJOB_RUN_V21DISC4L0_GUARDFIX_R2",
  "purpose":"Case1 R2 combined-rejection guard continuation from accepted cycle24 (u2=0.007125 mm, RF2=0.44558794 kN, 13450 elems; retained peak 0.77496236 kN, 5% threshold 0.038748118 kN); submit now into PBS queue while three jobs run; longq 168h.",
  "walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
 built=stageb.build_one(spec)
 out={"schema":"C1_GUARD_R2_PACKAGE_BUILD_V1","date":"2026-12-26","status":"BUILT_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
  "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v22.json","config_sha256":sha(CFG),
  "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
  "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
  "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
  "resume_from":{"cycle":24,"u2_mm":0.007125,"rf2_kN":0.44558794,"elements":13450},
  "retained_peak_rf2_kN":0.77496236,"severance_threshold_kN":0.038748118,
  "parameters":{"disc_radius_l0":4.0,"remesh_interval_mm":0.00015,"step2_max_u2_increment_mm":1.875e-5,"hold_gate_pct":5.0,"severance_fraction":0.05,"max_cycles":80,"iteration_cap":180,"max_coarse_enlargements":3,"max_coverage_halvings":10}}
 OUT.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
 print(json.dumps(out,indent=2))
if __name__=="__main__":main()
