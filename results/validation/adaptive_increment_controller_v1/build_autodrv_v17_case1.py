#!/usr/bin/env python3
"""Build V17 Case 1 path-ahead package (halved advance + stronger settle plateau)."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [{
    "case_id": "case1", "config_name": "case1_v9.json",
    "out_dir": "P0_case1_singlejob_v17_pathahead_entryq",
    "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V17.pbs",
    "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V17_MANIFEST.json",
    "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V17",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v17_pathahead_entryq",
    "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V17",
    "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V17",
    "campaign_id": "AUTODRV_V1_CASE1_V17",
    "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V17",
    "purpose": (
        "Stage B Case 1 single-job autonomous driver V17 (v1.9.0): halves u2_advance "
        "0.00015->0.000075 mm and strengthens Step-2 settle plateau to step2_settle_frac=0.40 "
        "over 80 increments (48 cosine ramp + 32 constant-u2_target staggered settle incs), "
        "matching C4 V17/C3 V7, targeting C1 V16 cycle-9 deterministic Step-1 Hold -6.30% breach "
        "at 25.91% peak. Keeps early-stop, Step-1 controls [120,120,140,200,150,4,100,10], no LS, "
        "frozen UEL/gates/tolerances unchanged."
    ),
}]

def main():
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
