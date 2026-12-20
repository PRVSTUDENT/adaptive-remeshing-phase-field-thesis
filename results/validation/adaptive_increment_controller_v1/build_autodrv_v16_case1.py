#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build V16 Case 1 path-ahead package (v1.9.0: Step-2 settle plateau + early hold-breach stop)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [
    {
        "case_id": "case1",
        "config_name": "case1_v8.json",
        "out_dir": "P0_case1_singlejob_v16_pathahead_entryq",
        "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V16.pbs",
        "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V16_MANIFEST.json",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V16",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v16_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V16",
        "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V16",
        "campaign_id": "AUTODRV_V1_CASE1_V16",
        "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V16",
        "purpose": (
            "Stage B Case 1 single-job autonomous driver V16 (v1.9.0): adds Step-2 "
            "settle plateau (step2_settle_frac=0.25 over 80 incs -> 60 ramp + 20 "
            "constant-u2_target settle incs), proven on C4 V16 1430645 (-11.52% -> "
            "-0.1938% hold jump), plus stop_on_invariant_hold_breach=true and native "
            "per-cycle cost CSV. Keeps u2_advance=0.00015, Step-1 controls "
            "120,120,140,200,150,4,100,10, no LS, frozen UEL/gates/tolerances unchanged."
        ),
    },
]


def main() -> None:
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
