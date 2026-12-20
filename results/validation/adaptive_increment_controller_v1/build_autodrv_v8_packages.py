#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build V8 path-ahead packages for Case 1 and Case 4.

V8 = V7 + cap transferred obstacle d_lb strictly below upper bound (0.999)
and constrained repair of distorted interior elements before transfer.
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
        "out_dir": "P0_case1_singlejob_v8_pathahead_entryq",
        "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V8.pbs",
        "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V8_MANIFEST.json",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V8",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v8_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V8",
        "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V8",
        "campaign_id": "AUTODRV_V1_CASE1_V8",
        "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V8",
        "purpose": (
            "Stage B Case 1 single-job autonomous driver V8 (DRIVER_PATHAHEAD_UPGRADE_V1): "
            "V7 monotonic rollback + V8 obstacle d_lb cap <1.0 (0.999) to remove degenerate "
            "d_lb=d_ub=1 bound from first max_d=1 cycle, plus constrained interior-node repair "
            "of distorted elements; path-ahead guard, max_d 0.30, rollback half-advance, "
            "h<=l0/2 refinement, EXP_V5_R2 UEL, conforming 1.25x red-green, flank-aware, "
            "BC-collar, iteration cap, ZZ; max_cycles=30, u2_advance 0.0003 mm, gates unchanged."
        ),
    },
    {
        "case_id": "case4",
        "config_name": "case4_v3.json",
        "out_dir": "P2_case4_singlejob_v8_pathahead_entryq",
        "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V8.pbs",
        "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V8_MANIFEST.json",
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V8",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v8_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V8",
        "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V8",
        "campaign_id": "AUTODRV_V1_CASE4_V8",
        "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V8",
        "purpose": (
            "Stage B Case 4 seven-hole single-job autonomous driver V8: V7 monotonic rollback + "
            "V8 obstacle d_lb cap <1.0 (0.999) and constrained repair of distorted interior "
            "elements; path-ahead guard, max_d 0.30, rollback half-advance, h<=l0/2 refinement, "
            "EXP_V5_R2 UEL, conforming 1.25x red-green, flank-aware, BC-collar, iteration cap, "
            "ZZ; max_cycles=30, u2_advance 0.0004 mm, gates unchanged."
        ),
    },
]


def main() -> None:
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
