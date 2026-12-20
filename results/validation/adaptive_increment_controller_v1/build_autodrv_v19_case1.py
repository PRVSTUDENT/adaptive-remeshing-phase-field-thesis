#!/usr/bin/env python3
"""Build V19 Case 1 path-ahead package (v2.1.0 d-only max-preserving + local-interpolated H cap + u2 precision + healing early-stop)."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [{
    "case_id": "case1", "config_name": "case1_v11.json",
    "out_dir": "P0_case1_singlejob_v19_pathahead_entryq",
    "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V19.pbs",
    "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V19_MANIFEST.json",
    "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V19",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v19_pathahead_entryq",
    "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V19",
    "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V19",
    "campaign_id": "AUTODRV_V1_CASE1_V19",
    "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V19",
    "purpose": (
        "Stage B Case 1 single-job autonomous driver V19 (v2.1.0): retains V18 cycle "
        "parameters (u2_advance=0.000075, 80 Step-2 incs, step2_settle_frac=0.40, early stop, "
        "12-decimal u2) and applies max-preserving ONLY for d (nodal d_lb floor from donor d); "
        "H is transferred by donor local interpolation/shape-function sampling and capped "
        "at the donor local interpolated value (NEVER host-element max); detailed healing "
        "diagnostics and invariant healing early-stop kept. Frozen UEL/gates/tolerances unchanged."
    ),
}]

def main():
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
