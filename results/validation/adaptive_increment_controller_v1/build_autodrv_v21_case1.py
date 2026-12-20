#!/usr/bin/env python3
"""Build V21 Case 1 path-ahead package (v2.3.0: late-stage smaller advance/stronger settle + documented snap exception)."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [{
    "case_id": "case1", "config_name": "case1_v13.json",
    "out_dir": "P0_case1_singlejob_v21_pathahead_entryq",
    "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21.pbs",
    "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21_MANIFEST.json",
    "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V21",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21_pathahead_entryq",
    "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21",
    "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V21",
    "campaign_id": "AUTODRV_V1_CASE1_V21",
    "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V21",
    "purpose": (
        "Stage B Case 1 single-job autonomous driver V21 (v2.3.0): retain v2.2.0 plain "
        "donor d interpolation + d_lb floor + H donor local interpolation cap + 12-decimal u2 "
        "+ healing early-stop; add late-stage rule when donor RF2 <50% of peak: u2_advance="
        "0.0000375 mm, 100 Step-2 increments, step2_settle_frac=0.45; add opt-in documented "
        "snap exception eligible ONLY for hold-jump-only breach with both hold-end and end RF2 "
        "<40% peak, d/h healing=0, |E_fr hold jump|<=10%, RF2 falling, disclosed in row/CSV/"
        "handoff. Frozen UEL/gate thresholds unchanged."
    ),
}]

def main():
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
