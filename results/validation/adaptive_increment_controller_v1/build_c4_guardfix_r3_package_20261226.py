#!/usr/bin/env python3
"""Build Case4 R3 clean annuli-only package queued behind Case1 R3."""
import hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG=HERE/"autonomous_driver_configs/case4_v22.json"; OUT=HERE/"c4_r2_prep_20261226/C4_GUARDFIX_R3_PACKAGE_BUILD_20261226.json"
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
cfg=core.load_case_config(path=CFG)
assert cfg["case_id"]=="case4" and cfg["cycle"]["refinement"]["multi_hotspot"]["disc_radius_l0_mult"]==6.0
spec={"case_id":"case4","config_name":"case4_v22.json",
 "out_dir":"P2_case4_singlejob_v21disc4l0_guardfix_r3_lq64_entryq","bundle_name":"AUTODRV_C4_BUNDLE.tar.gz",
 "pbs_name":"submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R3.pbs",
 "manifest_name":"M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R3_MANIFEST.json",
 "job_name":"PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R3",
 "run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_guardfix_r3_entryq",
 "contract_id":"AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX_R3",
 "batch_name":"M1_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R3",
 "campaign_id":"AUTODRV_V1_CASE4_V21DISC4L0_GUARDFIX_R3",
 "operation_id":"AUTODRV_V1_CASE4_SINGLEJOB_RUN_V21DISC4L0_GUARDFIX_R3",
 "purpose":"Case4 R3 clean annuli-only same-framework rerun queued behind Case1 R3 1431579 after Case4 R2 1431577 was deleted Q before start; frozen annuli-only donor 9847 elems, R=6*l0 discs, advance 2e-4, Step-2 max 3e-6/80; combined guard; gates unchanged.",
 "walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
built=stageb.build_one(spec)
out={"schema":"C4_GUARDFIX_R3_PACKAGE_BUILD_V1","date":"2026-12-26","status":"BUILT_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
 "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v22.json","config_sha256":sha(CFG),
 "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
 "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
 "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
 "donor_preview":"results/validation/adaptive_increment_controller_v1/c4_r2_prep_20261226/C4_R2_DONOR_PREVIEW_20261226.json",
 "donor_annuli_only":True,"donor_elems":9847,"disc_radius_l0_mult":6.0,"u2_advance_mm":0.0002,"step2_max_u2_increment_mm":0.000003}
OUT.write_text(json.dumps(out,indent=2)+"\n"); print(json.dumps(out,indent=2))
