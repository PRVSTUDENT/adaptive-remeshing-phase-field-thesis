#!/usr/bin/env python3
"""Build fresh Case 2 same-framework autodrive package: coarse global mesh + R=6*l0 notch disc + thin hole annulus."""
from __future__ import annotations
import copy, hashlib, json, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"
CFG=CFG_DIR/"case2_v26.json"
OUT=HERE/"C2_V21DISC6L0_GUARDFIX_PACKAGE_BUILD_20261226.json"
def sha(p:Path)->str:
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
def main():
 base=json.loads((CFG_DIR/"case2_v25.json").read_text(encoding="utf-8"))
 cfg=copy.deepcopy(base)
 cfg["title"]="C2 V21DISC6L0_GUARDFIX fresh same-framework autodrive rerun (coarse global + R=6*l0 notch disc + thin hole annulus)"
 cfg["status"]="CONFIGURED_GUARD_FIX_FRESH_RERUN"
 cfg["variant"]="C2_V21DISC6L0_GUARDFIX_FRESH"
 donor_deck="models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc6l0_donor_v21/PK_C2_DISC6L0_D0.inp"
 cfg["coarse_donor"]["deck_rel"]=donor_deck
 cfg["coarse_donor"]["job_base"]="AUTOC2_DISC6L0_D0"
 exp=cfg["coarse_donor"]["causal_cutoff"]["expected_from_recorded"]
 exp["note"]="fresh R=6*l0 notch disc + thin hole annulus donor (6371 elems); causal max_d>=0.30 cutoff unchanged"
 exp["elems"]=6371
 cyc=cfg["cycle"]
 cyc["u2_advance_mm"]=0.0006
 cyc["step2_num_increments"]=80
 cyc["step2_settle_frac"]=0.49
 cyc["step2_max_u2_increment_mm"]=1.0e-5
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
 mh=cyc.get("refinement",{}).get("multi_hotspot")
 if isinstance(mh,dict):
  mh["disc_radius_l0_mult"]=6.0
  mh["notes"]="R=6*l0 damage-triggered discs + 0.5*l0 guard; preserve gradual outer rings and h<=l0/2 gate; no future path seeded."
 cfg["coverage_guard"]={
  "enabled":True,"damage_threshold":0.15,"refined_h_over_l0":0.5,"hotspot_damage_threshold":0.3,"hotspot_min_nodes":1,
  "tip_margin_l0":2.0,"ahead_h_guard_l0":4.0,"max_coverage_halvings":10,
  "notes":"Combined-rejection guard-fixed Case2 fresh rerun: coarse-ahead rejection enlarges damage-derived coverage first by 4*l0 per level (max 3) regardless of simultaneous outside-refined damage; advance halving retained only after enlargement exhaustion with persistent outside damage or no coarse-ahead reason (max 10). Hold gate 5%, healing zero, severance 5% peak and snap policy unchanged.",
  "coarse_ahead_policy":"enlarge_path_ahead_retry","max_coarse_ahead_enlargements":3,"coarse_ahead_enlarge_step_l0":4.0
 }
 cfg["v26_change_note"]="26 Dec 2026 fresh same-framework Case2 autodrive rerun: coarse global donor mesh + generic framework-generated notch-tip disc R=6*l0=0.045 mm with h<=l0/2 + thin hole annulus r+0.5*l0 (hole untouched); fewer remesh transfers (uniform interval 6.0e-4 mm; early/late overrides and tail extension disabled), smaller solver increments (Step-2 max 1.0e-5 mm; base 80 subdivision enforced), combined-rejection guard enlargement; max_cycles 80, iteration_cap 100, longq 168h. Geometry/material/UEL/hold gate 5%/healing zero/snap policy/severance 5% unchanged."
 CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
 loaded=core.load_case_config(path=CFG)
 assert loaded["case_id"]=="case2" and loaded["coverage_guard"]["coarse_ahead_policy"]=="enlarge_path_ahead_retry"
 assert float(loaded["cycle"]["step2_max_u2_increment_mm"])==1.0e-5
 spec={
  "case_id":"case2","config_name":"case2_v26.json",
  "out_dir":"P1_case2_singlejob_v21disc6l0_guardfix_entryq",
  "bundle_name":"AUTODRV_C2_BUNDLE.tar.gz",
  "pbs_name":"submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX.pbs",
  "manifest_name":"M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_MANIFEST.json",
  "job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX",
  "run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_entryq",
  "contract_id":"AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX",
  "batch_name":"M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX",
  "campaign_id":"AUTODRV_V1_CASE2_V21DISC6L0_GUARDFIX",
  "operation_id":"AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC6L0_GUARDFIX",
  "purpose":"Fresh same-framework Case2 autodrive rerun from coarse global mesh with framework-generated notch-tip disc R=6*l0 and thin hole annulus; fewer transfers (6.0e-4 mm), smaller solver increments (max 1.0e-5 mm), combined-rejection guard enlargement; 64GB/168h entryq longq.",
  "walltime":"168:00:00","walltime_hours":168,"memory_gb":64,
 }
 built=stageb.build_one(spec)
 out={"schema":"C2_V21DISC6L0_GUARDFIX_PACKAGE_BUILD_V1","date":"2026-12-26","status":"BUILT_VERIFY_PENDING",
  "job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
  "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v26.json","config_sha256":sha(CFG),
  "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
  "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
  "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
  "donor_deck":donor_deck,"donor_sha256":sha(REPO/donor_deck),
  "parameters":{"disc_radius_l0":6.0,"disc_radius_mm":0.045,"thin_hole_annulus":"r+0.5*l0","remesh_transfer_interval_mm":0.0006,"step2_max_u2_increment_mm":1.0e-5,"step2_num_increments_base":80,"max_cycles":80,"iteration_cap":100,"max_coarse_enlargements":3,"max_coverage_halvings":10,"severance_fraction":0.05}
 }
 OUT.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
 print(json.dumps(out,indent=2))
if __name__=="__main__": main()
