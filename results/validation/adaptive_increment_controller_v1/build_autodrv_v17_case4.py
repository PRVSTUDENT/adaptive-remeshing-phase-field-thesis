#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build V17 Case 4 path-ahead package (halved advance + stronger Step-2 settle plateau)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [
    {
        "case_id": "case4",
        "config_name": "case4_v9.json",
        "out_dir": "P2_case4_singlejob_v17_pathahead_entryq",
        "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V17.pbs",
        "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V17_MANIFEST.json",
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V17",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v17_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V17",
        "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V17",
        "campaign_id": "AUTODRV_V1_CASE4_V17",
        "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V17",
        "purpose": (
            "Stage B Case 4 seven-hole single-job autonomous driver V17 (v1.9.0): "
            "halves u2_advance from 0.0002 to 0.0001 mm and strengthens the Step-2 "
            "settle plateau to step2_settle_frac=0.4 over 80 increments (48 cosine "
            "ramp + 32 constant-u2_target staggered settle increments), targeting "
            "the deterministic C4 V16 cycle-8 Step-1 Hold -27.28% breach at 10.12% "
            "peak. Keeps stop_on_invariant_hold_breach=true, Step-1 controls "
            "[120,120,140,200,150,4,100,10], no line search, frozen UEL/gates/tolerances unchanged."
        ),
    },
]


def main() -> None:
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
