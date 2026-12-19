#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build identical Case 3 V3 path-ahead package at 36h (mediumq via entryq)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPEC = {
    "case_id": "case3",
    "config_name": "case3_v2.json",
    "out_dir": "P3_case3_singlejob_v3_mediumq36_entryq",
    "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36.pbs",
    "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36_MANIFEST.json",
    "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v3_mediumq36_entryq",
    "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V3_MQ36",
    "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36",
    "campaign_id": "AUTODRV_V1_CASE3_V3_MQ36",
    "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V3_MQ36",
    "walltime": "36:00:00",
    "walltime_hours": 36,
    "purpose": (
        "Identical Case 3 V3 pin-hole BC path-ahead driver package submitted at 36h "
        "(PBS walltime=36:00:00 routed entryq->mediumq) in parallel with the 12h shortq "
        "comparison job 1430383; same driver/config/bundle content, no physics/gate change."
    ),
}


def main() -> None:
    print(json.dumps(stageb.build_one(SPEC), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
