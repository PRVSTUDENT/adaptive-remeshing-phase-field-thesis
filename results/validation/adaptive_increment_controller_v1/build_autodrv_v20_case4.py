#!/usr/bin/env python3
"""Build V20 Case 4 path-ahead package (v2.2.0: plain d interpolation + d_lb floor + H interpolation cap)."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [{
    "case_id": "case4", "config_name": "case4_v12.json",
    "out_dir": "P2_case4_singlejob_v20_pathahead_entryq",
    "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V20.pbs",
    "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V20_MANIFEST.json",
    "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V20",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v20_pathahead_entryq",
    "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V20",
    "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V20",
    "campaign_id": "AUTODRV_V1_CASE4_V20",
    "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V20",
    "purpose": (
        "Stage B Case 4 seven-hole single-job autonomous driver V20 (v2.2.0): revert nodally "
        "max-preserving d to plain donor interpolation; keep d_lb := max(d_lb, d_transferred) "
        "floor so healing is impossible by construction; keep H donor local interpolation cap "
        "(no host-element max), 12-decimal u2 precision, 80 Step-2 incs, step2_settle_frac=0.40, "
        "early-stop; retain u2_advance=0.0001 and frozen UEL/gates/tolerances unchanged. "
        "Targets C4 V19R1 residual hold -5.91% / E_FR +104% caused by d max-preserving."
    ),
}]

def main():
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
