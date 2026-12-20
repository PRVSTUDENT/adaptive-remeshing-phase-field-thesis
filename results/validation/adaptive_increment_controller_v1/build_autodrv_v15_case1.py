#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build V15 Case 1 path-ahead package (v1.8.0 cost instrumentation + u2_advance 0.00015)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [
    {
        "case_id": "case1",
        "config_name": "case1_v7.json",
        "out_dir": "P0_case1_singlejob_v15_pathahead_entryq",
        "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V15.pbs",
        "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V15_MANIFEST.json",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V15",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v15_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V15",
        "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V15",
        "campaign_id": "AUTODRV_V1_CASE1_V15",
        "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V15",
        "purpose": (
            "Stage B Case 1 single-job autonomous driver V15 (v1.8.0): adds per-cycle "
            "cost instrumentation (cycle_cost_breakdown JSON/CSV) and halves "
            "u2_advance_mm 0.0003->0.00015 (60 Step-2 incs, max_cycles=40, projected "
            "0.012296 mm) to remesh twice as often during softening and stay inside +-5% "
            "past V14 c6 (-8.71% after c5 dropped RF2 -31% to 50.58% peak). Keeps V14 "
            "widened Step-1 controls 120,120,140,200,150,4,100,10, no line search, "
            "EXP_V5_R2 UEL, gates unchanged."
        ),
    },
]


def main() -> None:
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
