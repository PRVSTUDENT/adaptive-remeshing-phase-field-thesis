#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build V9 path-ahead packages for Case 1 and Case 4.

V9 = V8 fixes with constrained element-area-non-increasing distortion repair
so the donor h<=l0/2 guard remains satisfied, plus d_lb<1.0 (0.999) cap.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [
    {
        "case_id": "case1",
        "config_name": "case1_v3.json",
        "out_dir": "P0_case1_singlejob_v9_pathahead_entryq",
        "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V9.pbs",
        "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V9_MANIFEST.json",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V9",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v9_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V9",
        "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V9",
        "campaign_id": "AUTODRV_V1_CASE1_V9",
        "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V9",
        "purpose": (
            "Stage B Case 1 single-job autonomous driver V9: V7 monotonic rollback + "
            "V8 obstacle d_lb cap <1.0 (0.999) + constrained distortion repair requiring "
            "per-element area and max-edge non-increase to preserve h<=l0/2 guard; "
            "path-ahead guard, max_d 0.30, rollback half-advance, EXP_V5_R2 UEL, "
            "conforming 1.25x red-green, flank-aware, BC-collar, iteration cap, ZZ; "
            "max_cycles=30, u2_advance 0.0003 mm, gates unchanged."
        ),
    },
    {
        "case_id": "case4",
        "config_name": "case4_v3.json",
        "out_dir": "P2_case4_singlejob_v9_pathahead_entryq",
        "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V9.pbs",
        "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V9_MANIFEST.json",
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V9",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v9_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V9",
        "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V9",
        "campaign_id": "AUTODRV_V1_CASE4_V9",
        "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V9",
        "purpose": (
            "Stage B Case 4 seven-hole single-job autonomous driver V9: V7 monotonic rollback + "
            "V8 obstacle d_lb cap <1.0 (0.999) + constrained distortion repair requiring "
            "per-element area and max-edge non-increase to preserve h<=l0/2 guard; "
            "path-ahead guard, max_d 0.30, rollback half-advance, EXP_V5_R2 UEL, "
            "conforming 1.25x red-green, flank-aware, BC-collar, iteration cap, ZZ; "
            "max_cycles=30, u2_advance 0.0004 mm, gates unchanged."
        ),
    },
]


def main() -> None:
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
