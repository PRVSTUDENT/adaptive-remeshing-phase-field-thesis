#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build V7 Case 3 MQ64 package (halved advance + stronger Step-2 settle plateau)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [
    {
        "case_id": "case3",
        "config_name": "case3_v4.json",
        "out_dir": "P3_case3_singlejob_v7_mediumq64_entryq",
        "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V7_MQ64.pbs",
        "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V7_MQ64_MANIFEST.json",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V7_MQ64",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v7_mediumq64_entryq",
        "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V7_MQ64",
        "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V7_MQ64",
        "campaign_id": "AUTODRV_V1_CASE3_V7_MQ64",
        "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V7_MQ64",
        "walltime": "36:00:00",
        "walltime_hours": 36,
        "memory_gb": 64,
        "purpose": (
            "Case 3 pin-hole BC mediumq 64GB single-job autonomous driver V7 MQ64 (v1.9.0): "
            "halves u2_advance 0.025->0.0125 mm and strengthens Step-2 settle plateau to "
            "step2_settle_frac=0.40 over 80 increments (48 ramp + 32 constant-u2_target settle incs), "
            "matching C4 V17, targeting C3 V6 cycle-3 deterministic Step-1 Hold -12.13% breach on "
            "the 13487-el mesh. Keeps allowed_max_level=4, max_refinement_iterations=5, "
            "stop_on_invariant_hold_breach=true, 64GB/36h, frozen UEL/gates/tolerances unchanged."
        ),
    },
]


def main() -> None:
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
