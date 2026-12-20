#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build V16 Case 4 path-ahead package (v1.9.0: Step-2 settle plateau + early hold-breach stop)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [
    {
        "case_id": "case4",
        "config_name": "case4_v8.json",
        "out_dir": "P2_case4_singlejob_v16_pathahead_entryq",
        "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V16.pbs",
        "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V16_MANIFEST.json",
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V16",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v16_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V16",
        "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V16",
        "campaign_id": "AUTODRV_V1_CASE4_V16",
        "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V16",
        "purpose": (
            "Stage B Case 4 seven-hole single-job autonomous driver V16 (v1.9.0): "
            "adds Step-2 settle plateau (step2_settle_frac=0.25 over 60 incs -> 45 ramp "
            "+ 15 constant-u2_target staggered settle increments) to eliminate the 1-pass "
            "staggered snap-through lag seen in C4 V15 c4->c5 (0.3033->0.2684 kN, -11.52% "
            "plateauing in 4 Hold incs despite h<=0.004). Enables stop_on_invariant_hold_breach "
            "and carries v1.8.0 per-cycle cost instrumentation. Frozen UEL/gates/tolerances unchanged."
        ),
    },
]


def main() -> None:
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
