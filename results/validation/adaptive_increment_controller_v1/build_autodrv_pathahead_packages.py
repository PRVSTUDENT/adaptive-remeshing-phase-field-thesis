#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build Stage B V3 (Cases 1 and 4) and Stage C V2 (Case 3) single-job
autonomous-driver packages using the DRIVER_PATHAHEAD_UPGRADE_V1 driver.

Only builds the new packages; existing V1/V2 package directories and
profiles are preserved untouched.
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
        "out_dir": "P0_case1_singlejob_v3_pathahead_entryq",
        "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V3.pbs",
        "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V3_MANIFEST.json",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V3",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v3_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V3",
        "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V3",
        "campaign_id": "AUTODRV_V1_CASE1_V3",
        "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V3",
        "purpose": (
            "Stage B Case 1 single-job autonomous driver V3 (DRIVER_PATHAHEAD_UPGRADE_V1): path-ahead "
            "corridor guard, max_d cutoff ~0.30, rollback half-advance + donor step-back, active-band "
            "h<=l0/2 refinement iterations capped at 3, EXP_V5_R2 UEL, conforming 1.25x red-green, "
            "cosine Step-2 ramp, flank-aware transfer, BC-collar, ZZ proxy, iteration_cap=90; "
            "max_cycles=30, u2_advance 0.0003 mm, gates/tolerances unchanged."
        ),
    },
    {
        "case_id": "case4",
        "config_name": "case4_v3.json",
        "out_dir": "P2_case4_singlejob_v3_pathahead_entryq",
        "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V3.pbs",
        "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V3_MANIFEST.json",
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V3",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v3_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V3",
        "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V3",
        "campaign_id": "AUTODRV_V1_CASE4_V3",
        "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V3",
        "purpose": (
            "Stage B Case 4 seven-hole single-job autonomous driver V3 (DRIVER_PATHAHEAD_UPGRADE_V1): "
            "path-ahead corridor guard, max_d cutoff 0.30, rollback half-advance + donor step-back, "
            "active-band h<=l0/2 refinement iterations capped at 3 with 7-hole clearance/arc snapback, "
            "EXP_V5_R2 UEL, conforming 1.25x red-green, cosine Step-2 ramp, flank-aware transfer, "
            "BC-collar, ZZ proxy, iteration_cap=90; max_cycles=30, u2_advance 0.0004 mm, gates unchanged."
        ),
    },
    {
        "case_id": "case3",
        "config_name": "case3_v2.json",
        "out_dir": "P3_case3_singlejob_v2_pathahead_entryq",
        "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2.pbs",
        "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2_MANIFEST.json",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V2",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v2_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2",
        "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V2",
        "campaign_id": "AUTODRV_V1_CASE3_V2",
        "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V2",
        "purpose": (
            "Stage C Case 3 (Pandey-Kumar Sec 4.3 rectangular notched plate with hole and pin-hole pull "
            "BCs) single-job autonomous driver V2 (DRIVER_PATHAHEAD_UPGRADE_V1): pin-hole BC collars "
            "(radius 2.0 mm, phase DOF3 constrained to 0), path-ahead corridor guard, max_d cutoff ~0.30, "
            "rollback half-advance + donor step-back, active-band h<=l0/2 refinement, EXP_V5_R2 UEL, "
            "conforming 1.25x red-green with 3-hole arc snapback, cosine Step-2 ramp, flank-aware "
            "transfer, ZZ proxy, iteration_cap=90; max_cycles=30, u2_advance 0.025 mm, gates unchanged."
        ),
    },
]


def main() -> None:
    out = []
    for spec in SPECS:
        out.append(stageb.build_one(spec))
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
