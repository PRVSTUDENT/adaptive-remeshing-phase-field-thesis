#!/usr/bin/env python3
"""Build fresh Case 4 V21DISC4L0 guard-fixed disc/annuli rerun package."""
from __future__ import annotations
import copy, hashlib, json, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"
CFG=CFG_DIR/"case4_v21.json"
OUT=HERE/"C4_GUARD_CORRECTION_PACKAGE_BUILD_20261226.json"
def sha(p:Path)->str:
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
def main():
 base=json.loads((CFG_DIR/"case4_v20.json").read_text(encoding="utf-8"))
 cfg=copy.deepcopy(base)
 cfg["title"]="C4 V21DISC4L0 guarDFIX fresh disc/annuli rerun from coarse donor; fewer transfers, smaller solver increments, guard enlargement"
 cfg["status"]="CONFIGURED_GUARD_FIXED_FRESH_RERUN"
 cfg["variant"]="C4_GUARD_ENLARGE_FRESH_RERUN"
 cyc=cfg["cycle"]
 cyc["u2_advance_mm"]=0.0002
 cyc["step2_num_increments"]=80
 cyc["step2_max_u2_increment_mm"]=3.0e-6
 cyc["max_cycles"]=80
 cyc["iteration_cap"]=100
 cyc["wall_budget_sec"]=590400.0
 if isinstance(cyc.get("early_intervention"),dict): cyc["early_intervention"]["enabled"]=False
 if isinstance(cyc.get("late_stage"),dict): cyc["late_stage"]["enabled"]=False
 if isinstance(cyc.get("rf_tail_extension"),dict): cyc["rf_tail_extension"]["enabled"]=False
 rb=cyc.setdefault("rollback",{})
 rb.pop("resume_from_accepted_cycle",None)
 rb["restart_last_accepted_on_resume"]=False
 rb["allow_config_change_on_resume"]=True
 rb["allow_config_change_on_snap_resume"]=True
 cfg["coverage_guard"]={
  "enabled":True,"damage_threshold":0.15,"refined_h_over_l0":0.5,"hotspot_damage_threshold":0.3,"hotspot_min_nodes":1,
  "tip_margin_l0":2.0,"ahead_h_guard_l0":4.0,"max_coverage_halvings":10,
  "notes":"Guard-fixed same-framework fresh Case4 rerun: disc/annuli donor preserved; path-ahead coarse-only rejection returns to prior accepted donor, preserves remesh advance, enlarges damage-derived path-ahead refinement band/evaluation radius by 4*l0 per level (max 3); damage outside refined retains advance halving (max 10). Gates/healing/severance/snap policy unchanged.",
  "coarse_ahead_policy":"enlarge_path_ahead_retry","max_coarse_ahead_enlargements":3,"coarse_ahead_enlarge_step_l0":4.0
 }
 cfg["v21_change_note"]="26 Dec 2026 fresh same-framework Case4 guard-fixed rerun on frozen V21DISC4L0 disc/annuli donor: fewer remesh transfers (u2 interval 2.0e-4 mm), smaller Step-2 prescribed increments (max 3.0e-6 mm; effective subdivision >= bound), early/late advance overrides and near-zero tail extension disabled so canonical 5% severance stops the run; generic coarse-ahead enlargement retry (max 3) with halving retained for damage outside refined; max_cycles 80, iteration_cap 100, longq 168h budget. Physics/UEL/geometry/BCs/hold gate 5%/healing zero/snap criteria/severance 5% unchanged."
 cfg["coarse_donor"]["causal_cutoff"]["expected_from_recorded"]["note"]="same frozen disc4l0/annuli coarse donor; no geometry/physics change in rerun"
 CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
 loaded=core.load_case_config(path=CFG)
 assert loaded["case_id"]=="case4" and loaded["coverage_guard"]["coarse_ahead_policy"]=="enlarge_path_ahead_retry"
 assert float(loaded["cycle"]["u2_advance_mm"])==0.0002 and float(loaded["cycle"]["step2_max_u2_increment_mm"])==3e-6
 spec={
  "case_id":"case4","config_name":"case4_v21.json",
  "out_dir":"P2_case4_singlejob_v21disc4l0_guardfix_entryq",
  "bundle_name":"AUTODRV_C4_BUNDLE.tar.gz",
  "pbs_name":"submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX.pbs",
  "manifest_name":"M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_MANIFEST.json",
  "job_name":"PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX",
  "run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_guardfix_entryq",
  "contract_id":"AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX",
  "batch_name":"M1_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX",
  "campaign_id":"AUTODRV_V1_CASE4_V21DISC4L0_GUARDFIX",
  "operation_id":"AUTODRV_V1_CASE4_SINGLEJOB_RUN_V21DISC4L0_GUARDFIX",
  "purpose":"Fresh same-framework Case4 V21DISC4L0 guard-fixed disc/annuli rerun from frozen coarse donor: fewer transfers (u2 0.0002 mm), smaller solver increments (max 3.0e-6 mm), path-ahead coarse enlargement retry (max 3) with halving for outside-refined damage; canonical 5% severance; 64GB/168h entryq longq.",
  "walltime":"168:00:00","walltime_hours":168,"memory_gb":64,
 }
 built=stageb.build_one(spec)
 manifest=REPO/"models/pandey_kumar_mode1/336_autonomous_driver_v1"/spec["out_dir"]/spec["manifest_name"]
 out={"schema":"C4_GUARD_CORRECTION_PACKAGE_BUILD_V1","date":"2026-12-26","status":"BUILT_VERIFY_PENDING",
  "job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
  "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v21.json","config_sha256":sha(CFG),
  "manifest_path":str(manifest.relative_to(REPO)).replace("\\","/"),"manifest_sha256":built["manifest_sha256"],
  "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
  "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
  "coarse_donor_deck":"models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_disc4l0_donor_v21/PK_C4_DISC4L0_D0.inp",
  "coarse_donor_sha256":sha(REPO/"models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_disc4l0_donor_v21/PK_C4_DISC4L0_D0.inp"),
  "parameters":{"remesh_transfer_interval_mm":0.0002,"step2_max_u2_increment_mm":3.0e-6,"step2_num_increments_base":80,
                "max_cycles":80,"iteration_cap":100,"coverage_guard_enlarge_max":3,"coverage_guard_halvings_max":10,"severance_fraction":0.05}
 }
 OUT.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
 print(json.dumps(out,indent=2))
if __name__=="__main__": main()
