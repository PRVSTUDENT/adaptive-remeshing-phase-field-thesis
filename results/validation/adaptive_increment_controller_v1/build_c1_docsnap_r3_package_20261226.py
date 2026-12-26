#!/usr/bin/env python3
"""Build Case1 R3 documented-snap continuation from accepted cycle24."""
from __future__ import annotations
import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"; CFG=CFG_DIR/"case1_v23.json"
OUT=HERE/"C1_V21DISC4L0_DOCSNAP_R3_PACKAGE_BUILD_20261226.json"
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
def main():
 base=json.loads((CFG_DIR/"case1_v22.json").read_text(encoding="utf-8")); cfg=copy.deepcopy(base)
 cfg["title"]="C1 V21DISC4L0_DOCSNAP_R3 documented-snap continuation from accepted cycle24 to 5% severance"
 cfg["status"]="CONFIGURED_DOCUMENTED_SNAP_R3_CYCLE24"
 cfg["variant"]="C1_DOCSNAP_R3_FROM_C24"
 rb=cfg["cycle"]["rollback"]; rb["resume_from_accepted_cycle"]=24; rb["restart_last_accepted_on_resume"]=False; rb["allow_config_change_on_resume"]=True; rb["allow_config_change_on_snap_resume"]=True
 cfg["cycle"]["retained_peak_rf2_kN"]=0.77496236
 cfg["cycle"]["documented_snap_accept"]={
   "enabled":True,
   "require_invariant_hold_across_halvings":True,
   "invariant_abs_tol_pct":0.0005,
   "require_healing_zero":True,
   "require_falling_rf2":True,
   "require_coverage_guard_passed":True,
   "disclose":True,
   "notes":"Generic disclosed documented snap: accept hold-jump-only gate breach only after identical hold jump reproduced across an advance-halving retry at same coverage-enlargement level, with d/h healing zero, RF2 falling (donor>hold>end) and coverage guard passed; exact hold jump percentage recorded in documented_snap_criteria. Avoids repeated invariant halvings; gates unchanged."
 }
 cfg["v23_change_note"]="26 Dec 2026 Case1 R3 documented-snap continuation from accepted cycle24 (u2=0.007125 mm, RF2=0.44558794 kN, 13450 elems), retained peak 0.77496236 kN threshold 0.038748118 kN. Generic documented_snap_accept enabled: invariant hold jump across advance halvings, healing zero, falling RF2 and coverage guard passed required; exact -5.0098% hold jump recorded; avoids repeated h2/h3 halving. Geometry/material/UEL/R=4l0 donor/remesh interval 1.5e-4/Step-2 max 1.875e-5/hold gate 5%/healing zero/5% severance unchanged."
 CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
 loaded=core.load_case_config(path=CFG)
 assert loaded["case_id"]=="case1" and loaded["cycle"]["retained_peak_rf2_kN"]==0.77496236
 assert abs(0.77496236*loaded["cycle"]["severance"]["rf2_fraction_of_peak"]-0.038748118)<1e-9
 assert loaded["cycle"]["documented_snap_accept"]["enabled"] is True
 spec={"case_id":"case1","config_name":"case1_v23.json",
  "out_dir":"P1_case1_singlejob_v21disc4l0_docsnap_r3_lq64_entryq",
  "bundle_name":"AUTODRV_C1_BUNDLE.tar.gz",
  "pbs_name":"submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DOCSNAP_R3.pbs",
  "manifest_name":"M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DOCSNAP_R3_MANIFEST.json",
  "job_name":"PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DOCSNAP_R3",
  "run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq",
  "contract_id":"AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_DOCSNAP_R3",
  "batch_name":"M1_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DOCSNAP_R3",
  "campaign_id":"AUTODRV_V1_CASE1_V21DISC4L0_DOCSNAP_R3",
  "operation_id":"AUTODRV_V1_CASE1_SINGLEJOB_RUN_V21DISC4L0_DOCSNAP_R3",
  "purpose":"Case1 R3 documented-snap continuation from valid accepted c24 checkpoint (u2=0.007125, RF2=0.44558794, 13450 elems), retained peak 0.77496236 kN target 0.038748118 kN; generic invariant-hold documented snap with coverage guard passed/healing zero/RF falling and exact hold percentage; queued after Case4 1431577 deleted to preserve priority.",
  "walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
 built=stageb.build_one(spec)
 out={"schema":"C1_DOCSNAP_R3_PACKAGE_BUILD_V1","date":"2026-12-26","status":"BUILT_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
  "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v23.json","config_sha256":sha(CFG),
  "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
  "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
  "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
  "resume_from":{"cycle":24,"u2_mm":0.007125,"rf2_kN":0.44558794,"elements":13450},
  "retained_peak_rf2_kN":0.77496236,"severance_threshold_kN":0.038748118,
  "documented_snap_accept":cfg["cycle"]["documented_snap_accept"]}
 OUT.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8"); print(json.dumps(out,indent=2))
if __name__=="__main__":main()
