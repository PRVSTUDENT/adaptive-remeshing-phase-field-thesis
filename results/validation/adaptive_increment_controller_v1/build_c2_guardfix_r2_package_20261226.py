#!/usr/bin/env python3
"""Build corrected Case2 R2 continuation from accepted cycle1 after receiver h-guard fix."""
from __future__ import annotations
import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"
CFG=CFG_DIR/"case2_v27.json"
OUT=HERE/"C2_V21DISC6L0_GUARDFIX_R2_PACKAGE_BUILD_20261226.json"
def sha(p:Path)->str:
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
def main():
 base=json.loads((CFG_DIR/"case2_v26.json").read_text(encoding="utf-8"))
 cfg=copy.deepcopy(base)
 cfg["title"]="C2 V21DISC6L0_GUARDFIX_R2 corrected continuation from accepted cycle1 after receiver h-guard post-repair fix"
 cfg["status"]="CONFIGURED_CORRECTED_RECEIVER_HGUARD_CONTINUATION_CYCLE1"
 cfg["variant"]="C2_V21DISC6L0_GUARDFIX_R2"
 rb=cfg["cycle"]["rollback"]
 rb["resume_from_accepted_cycle"]=1
 rb["restart_last_accepted_on_resume"]=False
 rb["allow_config_change_on_resume"]=True
 rb["allow_config_change_on_snap_resume"]=True
 cfg["v27_change_note"]="26 Dec 2026 Case2 R2 corrected continuation from accepted cycle1 (u2=0.0048651429 mm, RF2=0.52063799 kN, 6471 elems) after 1431571 failed in cycle2 attempt2 prep with DONOR_H_GUARD_UNSATISFIED (receiver band h_max 0.0063766 > 0.00375 after arc-snapback/repair). Generic receiver fix: h-target selection now uses strict h<=l0/2 on the exact donor_h_guard_eval corridor/hotspot/final band (not relaxed gradual-ring thresholds), and post-snapback/post-repair guarded-band refinement repeats within the existing iteration cap if repair breaks h<=l0/2. No gate weakening; donor R=6*l0/thin annulus, fewer transfers 6e-4 mm, Step-2 max 1e-5 mm, combined guard enlargement, hold gate 5%, healing zero, snap policy and 5% severance unchanged."
 CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
 loaded=core.load_case_config(path=CFG)
 assert loaded["case_id"]=="case2" and loaded["cycle"]["rollback"]["resume_from_accepted_cycle"]==1
 assert loaded["cycle"]["hold_gate_pct"]==5.0 and loaded["cycle"]["severance"]["rf2_fraction_of_peak"]==0.05
 spec={"case_id":"case2","config_name":"case2_v27.json",
  "out_dir":"P1_case2_singlejob_v21disc6l0_guardfix_r2_lq64_entryq",
  "bundle_name":"AUTODRV_C2_BUNDLE.tar.gz",
  "pbs_name":"submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R2.pbs",
  "manifest_name":"M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R2_MANIFEST.json",
  "job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R2",
  "run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_entryq",
  "contract_id":"AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R2",
  "batch_name":"M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R2",
  "campaign_id":"AUTODRV_V1_CASE2_V21DISC6L0_GUARDFIX_R2",
  "operation_id":"AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC6L0_GUARDFIX_R2",
  "purpose":"Case2 R=6*l0 autodrive R2 corrected continuation from accepted c1 (u2=0.0048651429 mm, RF2=0.52063799 kN, 6471 elems) with generic receiver strict-band h targeting and post-repair h-guard reinforcement; submit to PBS queue immediately; longq 168h.",
  "walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
 built=stageb.build_one(spec)
 out={"schema":"C2_GUARDFIX_R2_PACKAGE_BUILD_V1","date":"2026-12-26","status":"BUILT_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
  "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v27.json","config_sha256":sha(CFG),
  "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
  "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
  "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
  "resume_from":{"cycle":1,"u2_mm":0.0048651429,"rf2_kN":0.52063799,"elements":6471},
  "root_cause_fix":"Strict evaluated-band h<=l0/2 targeting + post-repair guarded-band refinement within existing iteration cap; no gate weakening"}
 OUT.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
 print(json.dumps(out,indent=2))
if __name__=="__main__":main()
