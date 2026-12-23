#!/usr/bin/env python3
"""Build C2 V21DISC4L0 R2 package with corrected rollback-halving driver, resuming same run_dir."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb

SPEC = {
    "case_id": "case2", "config_name": "case2_v11.json",
    "out_dir": "P1_case2_singlejob_v21disc4l0_r2_entryq",
    "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R2.pbs",
    "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R2_MANIFEST.json",
    "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R2",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq",
    "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R2",
    "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R2",
    "campaign_id": "AUTODRV_V1_CASE2_V21DISC4L0_R2",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0_R2",
    "purpose": "C2 V21DISC4L0_R2 continuation after owner-directed qdel of 1431205 (R1, 5 accepted cycles, cycle6 running; Exit 271 confirmed). Same quality-repaired disc4l0 donor/config case2_v11; same run_dir checkpoint resume; corrected driver rollback logic: Step1 hold breach never stops invariant without halving; rollback previous accepted donor, advance/2,/4,/8 max 3, re-equilibrate/check each; hold gate 5%/healing0/severance unchanged; mediumq 64GB/36h; no duplicates/consumed IDs reused.",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    built = stageb.build_one(SPEC)
    cfg = REPO / "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v11.json"
    built["config_name"] = SPEC["config_name"]
    built["config_sha256"] = sha256_file(cfg).upper()
    built["donor_deck"] = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp"
    built["donor_sha256"] = sha256_file(REPO / built["donor_deck"]).upper()
    built["packaged_manifest_path"] = "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"]
    out = HERE / "C2_V21DISC4L0_R2_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
