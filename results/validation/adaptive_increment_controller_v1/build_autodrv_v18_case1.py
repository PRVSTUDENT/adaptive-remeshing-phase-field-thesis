#!/usr/bin/env python3
"""Build V18 Case 1 path-ahead package (v2.0.0 max-preserving transfer/d_lb floor/u2 precision/healing early-stop)."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [{
    "case_id": "case1", "config_name": "case1_v10.json",
    "out_dir": "P0_case1_singlejob_v18_pathahead_entryq",
    "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V18.pbs",
    "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V18_MANIFEST.json",
    "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V18",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v18_pathahead_entryq",
    "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V18",
    "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V18",
    "campaign_id": "AUTODRV_V1_CASE1_V18",
    "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V18",
    "purpose": (
        "Stage B Case 1 single-job autonomous driver V18 (v2.0.0): retains V17 cycle "
        "parameters (u2_advance=0.000075, 80 Step-2 incs, step2_settle_frac=0.40, early stop) "
        "and adds max-preserving d/H transfer, d_lb := max(d_lb, transferred d) floor, "
        "12-decimal u2 hold/target deck precision (fixes STEP2_U2_NON_MONOTONIC roundoff drop), "
        "detailed healing diagnostics, and invariant healing early-stop. Frozen UEL/gates unchanged."
    ),
}]

def main():
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
