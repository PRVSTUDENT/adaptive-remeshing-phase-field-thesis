#!/usr/bin/env python3
"""Build Case 1 guard-corrected continuation package (offline; submit only when slot opens)."""
from __future__ import annotations
import hashlib, json, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402
import autonomous_driver_v1 as core  # noqa: E402
CFG=HERE/"autonomous_driver_configs/case1_v21.json"
OUT=HERE/"C1_GUARD_CORRECTION_PACKAGE_BUILD_20261226.json"

def sha(p:Path)->str:
    h=hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda:f.read(1<<20),b""): h.update(c)
    return h.hexdigest().upper()

def main():
    cfg=core.load_case_config(path=CFG)
    assert cfg["case_id"]=="case1"
    assert cfg["cycle"]["rollback"].get("resume_from_accepted_cycle")==16
    assert cfg["coverage_guard"].get("coarse_ahead_policy")=="enlarge_path_ahead_retry"
    assert cfg["cycle"]["hold_gate_pct"]==5.0 and cfg["cycle"]["severance"]["rf2_fraction_of_peak"]==0.05
    spec={
        "case_id":"case1","config_name":"case1_v21.json",
        "out_dir":"P0_case1_singlejob_v21disc4l0_guardfix_entryq",
        "bundle_name":"AUTODRV_C1_BUNDLE.tar.gz",
        "pbs_name":"submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX.pbs",
        "manifest_name":"M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_MANIFEST.json",
        "job_name":"PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX",
        "run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq",
        "contract_id":"AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX",
        "batch_name":"M1_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX",
        "campaign_id":"AUTODRV_V1_CASE1_V21DISC4L0_GUARDFIX",
        "operation_id":"AUTODRV_V1_CASE1_SINGLEJOB_RUN_V21DISC4L0_GUARDFIX",
        "purpose":"Case1 V21DISC4L0 guard-corrected continuation from accepted cycle16 (u2=0.006525, RF2=0.70139545, 6393 elems); generic coarse-ahead enlargement retry with unchanged advance (max 3), damage-outside-refined retains halving (max 10); preserve physics/UEL, R=4*l0 donor, interval 1.5e-4 mm, Step-2 max 1.875e-5 mm, hold gate +-5%, healing zero, snap policy and 5% severance; submit only when a running slot available after duplicate check/datacheck.",
        "walltime":"36:00:00","walltime_hours":36,"memory_gb":64,
    }
    built=stageb.build_one(spec)
    manifest=REPO/"models/pandey_kumar_mode1/336_autonomous_driver_v1"/spec["out_dir"]/spec["manifest_name"]
    prep=json.loads((HERE/"c1_guard_correction_prep_20261226/C1_GUARD_CORRECTION_PREP_20261226.json").read_text(encoding="utf-8"))
    out={
        "schema":"C1_GUARD_CORRECTION_PACKAGE_BUILD_V1","date":"2026-12-26","status":"PREPARED_STAGED_READY_NOT_SUBMITTED",
        "job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
        "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v21.json",
        "config_sha256":sha(CFG),"manifest_path":str(manifest.relative_to(REPO)).replace("\\","/"),"manifest_sha256":built["manifest_sha256"],
        "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
        "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],
        "walltime_hours":36,"memory_gb":64,"ncpus":1,
        "prepared_previews":prep["previews"],"prepared_prep_json":"results/validation/adaptive_increment_controller_v1/c1_guard_correction_prep_20261226/C1_GUARD_CORRECTION_PREP_20261226.json",
        "submission_policy":"Do not submit while three project jobs are running (1431457, 1431472, 1431555 at build time); submit first when a slot opens after duplicate check and datacheck.",
    }
    OUT.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(out,indent=2))

if __name__=="__main__":
    main()
