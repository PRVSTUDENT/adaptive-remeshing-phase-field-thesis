#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build Case 3 V6 MQ64 package (v1.9.0: allowed_max_level=4, max_refinement_iterations=5)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [
    {
        "case_id": "case3",
        "config_name": "case3_v3.json",
        "out_dir": "P3_case3_singlejob_v6_mediumq64_entryq",
        "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V6_MQ64.pbs",
        "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V6_MQ64_MANIFEST.json",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V6_MQ64",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v6_mediumq64_entryq",
        "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V6_MQ64",
        "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V6_MQ64",
        "campaign_id": "AUTODRV_V1_CASE3_V6_MQ64",
        "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V6_MQ64",
        "walltime": "36:00:00",
        "walltime_hours": 36,
        "memory_gb": 64,
        "purpose": (
            "Case 3 pin-hole BC mediumq 64GB single-job autonomous driver V6 MQ64 (v1.9.0): "
            "raises allowed_max_level 3->4 and max_refinement_iterations 3->5 after V5 MQ64 "
            "1430584 accepted c1/c2 (6878el, 0 healing, 3/3 holes OK, peak 20.68GB) and hit "
            "DONOR_H_GUARD_UNSATISFIED (h_max=0.17075>0.1425, required=4, cap=3) at c3 prep. "
            "Includes v1.9.0 saturated-damage pinning, widened Step-1 controls, Step-2 settle "
            "plateau 0.25, early invariant hold-breach stop, and per-cycle cost CSV. Frozen UEL/gates unchanged."
        ),
    },
]


def main() -> None:
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
