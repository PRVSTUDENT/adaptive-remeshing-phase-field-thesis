#!/usr/bin/env python3
"""Build V18 Case 4 path-ahead package (v2.0.0 max-preserving d/H transfer + d_lb floor + healing early-stop)."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [{
    "case_id": "case4", "config_name": "case4_v10.json",
    "out_dir": "P2_case4_singlejob_v18_pathahead_entryq",
    "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V18.pbs",
    "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V18_MANIFEST.json",
    "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V18",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v18_pathahead_entryq",
    "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V18",
    "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V18",
    "campaign_id": "AUTODRV_V1_CASE4_V18",
    "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V18",
    "purpose": (
        "Stage B Case 4 seven-hole single-job autonomous driver V18 (v2.0.0): retains "
        "V17 cycle parameters (u2_advance=0.0001, 80 Step-2 incs, step2_settle_frac=0.40, "
        "early-stop) and adds max-preserving d/H transfer, d_lb := max(transferred d_lb, "
        "transferred d) floor so healing is impossible by construction, detailed healing "
        "diagnostics (step/inc/elem/gp/xy/dd), and invariant early-stop for healing breaches. "
        "Frozen UEL/gates/tolerances unchanged."
    ),
}]

def main():
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
