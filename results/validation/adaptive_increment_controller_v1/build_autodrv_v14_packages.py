#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build V14 path-ahead packages for Case 1 and Case 4.

V14 = V11 saturated-damage pinning + constrained distortion repair, with line
search disabled in both steps and Step-1 *CONTROLS, PARAMETERS=TIME INCREMENTATION
widened to 120, 120, 140, 200, 150, 4, 100, 10 (matching approved Case 2 C08_R2
commit 06d76001d) so multi-wave C1 quadratic obstacle-penalty settlement converges
instead of aborting at I_0=20 (C1 V11 c5 iter 21, C4 V13 c3 iter 20).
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
        "config_name": "case1_v6.json",
        "out_dir": "P0_case1_singlejob_v14_pathahead_entryq",
        "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V14.pbs",
        "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V14_MANIFEST.json",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V14",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v14_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V14",
        "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V14",
        "campaign_id": "AUTODRV_V1_CASE1_V14",
        "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V14",
        "purpose": (
            "Stage B Case 1 single-job autonomous driver V14: V11 monotonic rollback + "
            "saturated-damage nodes pinned Dirichlet phase DOF3=1 + constrained distortion "
            "repair + no line search + widened Step-1 *CONTROLS TIME INCREMENTATION "
            "120,120,140,200,150,4,100,10 (matching approved C2 C08_R2 06d76001d); "
            "path-ahead guard, max_d 0.30, rollback half-advance, EXP_V5_R2 UEL, "
            "conforming 1.25x red-green, flank-aware, BC-collar, iteration cap, ZZ; "
            "max_cycles=30, u2_advance 0.0003 mm, gates unchanged."
        ),
    },
    {
        "case_id": "case4",
        "config_name": "case4_v6.json",
        "out_dir": "P2_case4_singlejob_v14_pathahead_entryq",
        "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V14.pbs",
        "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V14_MANIFEST.json",
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V14",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v14_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V14",
        "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V14",
        "campaign_id": "AUTODRV_V1_CASE4_V14",
        "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V14",
        "purpose": (
            "Stage B Case 4 seven-hole single-job autonomous driver V14: V11 monotonic "
            "rollback + saturated-damage nodes pinned Dirichlet phase DOF3=1 + constrained "
            "distortion repair + no line search + widened Step-1 *CONTROLS TIME "
            "INCREMENTATION 120,120,140,200,150,4,100,10 (matching approved C2 C08_R2 "
            "06d76001d); path-ahead guard, max_d 0.30, rollback half-advance, EXP_V5_R2 "
            "UEL, conforming 1.25x red-green, flank-aware, BC-collar, iteration cap, ZZ; "
            "max_cycles=30, u2_advance 0.0004 mm, gates unchanged."
        ),
    },
]


def main() -> None:
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
