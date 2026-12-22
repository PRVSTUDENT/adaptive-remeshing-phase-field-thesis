#!/usr/bin/env python3
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb

SPEC = {
    "case_id": "case3", "config_name": "case3_v8.json",
    "out_dir": "P3_case3_singlejob_v21rfd3_mediumq64_entryq",
    "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD3_MQ64.pbs",
    "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD3_MQ64_MANIFEST.json",
    "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD3_MQ64",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21rfd3_mediumq64_entryq",
    "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21RFD3_MQ64",
    "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V21RFD3_MQ64",
    "campaign_id": "AUTODRV_V1_CASE3_V21RFD3_MQ64",
    "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21RFD3_MQ64",
    "purpose": "C3 frozen v2.3.0 V21RFD3 broad refined-donor rerun (new named job after 1431023 consumed): PK_C3_BROAD_RFD_D0 13,655 el, h<=l0/2 broad damage/tip-derived band 6*l0 from terminal accepted c4 snapshot d>=0.5 + tip + notch root, no predefined path coords, band max h/l0 0.4971, 3/3 holes untouched; addresses 1431023 cycle5 hold-jump -7.5315% from corridor expansion into coarse unrefined elements; V21 params/gates unchanged; mediumq 64GB/36h.",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}
print(json.dumps(stageb.build_one(SPEC), indent=2, sort_keys=True))
