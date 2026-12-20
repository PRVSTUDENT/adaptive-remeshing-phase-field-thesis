#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build V15 Case 4 path-ahead package (v1.8.0 cost instrumentation + u2_advance 0.0002)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [
    {
        "case_id": "case4",
        "config_name": "case4_v7.json",
        "out_dir": "P2_case4_singlejob_v15_pathahead_entryq",
        "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V15.pbs",
        "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V15_MANIFEST.json",
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V15",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v15_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V15",
        "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V15",
        "campaign_id": "AUTODRV_V1_CASE4_V15",
        "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V15",
        "purpose": (
            "Stage B Case 4 seven-hole single-job autonomous driver V15 (v1.8.0): "
            "adds per-cycle cost instrumentation (cycle_cost_breakdown JSON/CSV) and "
            "halves u2_advance_mm 0.0004->0.0002 (max_cycles=40, projected 0.01365 mm) "
            "to remesh before the -40% RF2 plunge at u2=0.00645 that triggered V14 c3 "
            "hold jump -16.42%. Keeps V14 widened Step-1 controls "
            "120,120,140,200,150,4,100,10, no line search, EXP_V5_R2 UEL, gates unchanged."
        ),
    },
]


def main() -> None:
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
