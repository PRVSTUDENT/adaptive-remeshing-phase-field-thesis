#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build corrected Stage B V4 (Cases 1 and 4) and Stage C V3 (Case 3)
autonomous-driver packages with the BC-collar d_lb consistency fix.

Existing V1/V2/V3 packages are preserved untouched.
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
        "out_dir": "P0_case1_singlejob_v4_pathahead_entryq",
        "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V4.pbs",
        "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V4_MANIFEST.json",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V4",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v4_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V4",
        "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V4",
        "campaign_id": "AUTODRV_V1_CASE1_V4",
        "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V4",
        "purpose": (
            "Corrected Stage B Case 1 single-job autonomous driver V4 (DRIVER_PATHAHEAD_UPGRADE_V1 "
            "with BC-collar obstacle d_lb consistency fix): path-ahead guard, max_d cutoff 0.30, rollback "
            "half-advance, active-band h<=l0/2 refinement, EXP_V5_R2 UEL, conforming 1.25x red-green, "
            "cosine ramp, flank-aware, BC-collar, iteration cap, ZZ; max_cycles=30, u2_advance 0.0003 mm, "
            "gates unchanged."
        ),
    },
    {
        "case_id": "case4",
        "config_name": "case4_v3.json",
        "out_dir": "P2_case4_singlejob_v4_pathahead_entryq",
        "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V4.pbs",
        "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V4_MANIFEST.json",
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V4",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v4_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V4",
        "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V4",
        "campaign_id": "AUTODRV_V1_CASE4_V4",
        "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V4",
        "purpose": (
            "Corrected Stage B Case 4 seven-hole single-job autonomous driver V4 (DRIVER_PATHAHEAD_UPGRADE_V1 "
            "with BC-collar obstacle d_lb consistency fix): path-ahead guard, max_d cutoff 0.30, rollback "
            "half-advance, active-band h<=l0/2 refinement with 7-hole clearance/snapback, EXP_V5_R2 UEL, "
            "conforming 1.25x red-green, cosine ramp, flank-aware, BC-collar, iteration cap, ZZ; "
            "max_cycles=30, u2_advance 0.0004 mm, gates unchanged."
        ),
    },
    {
        "case_id": "case3",
        "config_name": "case3_v2.json",
        "out_dir": "P3_case3_singlejob_v3_pathahead_entryq",
        "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V3.pbs",
        "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MANIFEST.json",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V3",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v3_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V3",
        "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V3",
        "campaign_id": "AUTODRV_V1_CASE3_V3",
        "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V3",
        "purpose": (
            "Corrected Stage C Case 3 pin-hole BC single-job autonomous driver V3 (DRIVER_PATHAHEAD_UPGRADE_V1 "
            "with BC-collar obstacle d_lb consistency fix): pin-hole collars radius 2.0 mm, path-ahead guard, "
            "max_d cutoff 0.30, rollback half-advance, active-band h<=l0/2 refinement, EXP_V5_R2 UEL, "
            "conforming 1.25x red-green with 3-hole arc snapback, cosine ramp, flank-aware, ZZ; max_cycles=30, "
            "u2_advance 0.025 mm, gates unchanged."
        ),
    },
]


def main() -> None:
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
