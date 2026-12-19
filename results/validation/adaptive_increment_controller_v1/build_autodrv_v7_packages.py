#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build corrected V7 path-ahead packages (Case1/Case4 shortq + Case3 V5 MQ64)
with monotonic rollback (retry holds accepted donor end u2, never below accepted
u2) and the V6 cosine amplitude + monotonic-u2 gate."""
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
        "out_dir": "P0_case1_singlejob_v7_pathahead_entryq",
        "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V7.pbs",
        "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V7_MANIFEST.json",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V7",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v7_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V7",
        "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V7",
        "campaign_id": "AUTODRV_V1_CASE1_V7",
        "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V7",
        "purpose": (
            "Corrected Stage B Case 1 single-job autonomous driver V7 (DRIVER_PATHAHEAD_UPGRADE_V1): "
            "monotonic rollback (retry holds accepted donor end u2, target donor+advance/2^h, never below "
            "accepted u2) with V6 cosine Step-2 amplitude offset fix and monotonic-u2 gate; path-ahead guard, "
            "max_d 0.30, rollback half-advance, h<=l0/2 refinement, EXP_V5_R2 UEL, conforming 1.25x "
            "red-green, flank-aware, BC-collar, iteration cap, ZZ; max_cycles=30, u2_advance 0.0003 mm, "
            "gates/tolerances unchanged."
        ),
    },
    {
        "case_id": "case4",
        "config_name": "case4_v3.json",
        "out_dir": "P2_case4_singlejob_v7_pathahead_entryq",
        "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V7.pbs",
        "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V7_MANIFEST.json",
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V7",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v7_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V7",
        "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V7",
        "campaign_id": "AUTODRV_V1_CASE4_V7",
        "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V7",
        "purpose": (
            "Corrected Stage B Case 4 seven-hole single-job autonomous driver V7: monotonic rollback "
            "(retry holds accepted donor end u2, target donor+advance/2^h, never below accepted u2) with "
            "V6 cosine Step-2 amplitude offset fix and monotonic-u2 gate; path-ahead guard, max_d 0.30, "
            "rollback half-advance, h<=l0/2 refinement, EXP_V5_R2 UEL, conforming 1.25x red-green, "
            "flank-aware, BC-collar, iteration cap, ZZ; max_cycles=30, u2_advance 0.0004 mm, "
            "gates/tolerances unchanged."
        ),
    },
    {
        "case_id": "case3",
        "config_name": "case3_v2.json",
        "out_dir": "P3_case3_singlejob_v5_mediumq64_entryq",
        "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V5_MQ64.pbs",
        "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V5_MQ64_MANIFEST.json",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V5_MQ64",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v5_mediumq64_entryq",
        "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V5_MQ64",
        "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V5_MQ64",
        "campaign_id": "AUTODRV_V1_CASE3_V5_MQ64",
        "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V5_MQ64",
        "walltime": "36:00:00",
        "walltime_hours": 36,
        "memory_gb": 64,
        "purpose": (
            "Corrected Case 3 pin-hole BC mediumq 64GB single-job autonomous driver V5 MQ64: monotonic "
            "rollback (retry holds accepted donor end u2, target donor+advance/2^h, never below accepted u2) "
            "with V6 cosine Step-2 amplitude offset fix and monotonic-u2 gate; 64GB memory to resolve "
            "reproducible cycle-1 receiver preparation OOM at 16GB; same driver/config/bundle content as "
            "V7 Cases 1/4; walltime 36:00:00 routed entryq->mediumq; gates/tolerances unchanged."
        ),
    },
]


def main() -> None:
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
