#!/usr/bin/env python3
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb

SPEC = {
    "case_id": "case1", "config_name": "case1_v15.json",
    "out_dir": "P0_case1_singlejob_v21rfdb_r1_broad_entryq",
    "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB_R1.pbs",
    "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB_R1_MANIFEST.json",
    "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB_R1",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21rfdb_broad_entryq",
    "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21RFDB_R1",
    "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB_R1",
    "campaign_id": "AUTODRV_V1_CASE1_V21RFDB_R1",
    "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V21RFDB_R1",
    "purpose": "C1 frozen v2.3.0 V21RFDB_R1 resume job (new named job after 1431015 consumed; same run_dir/checkpoint state): 1431015 PAUSED_WALL_BUDGET Exit3 wall 11:28:31, 20 accepted cycles 0 rejected, peak 0.75365486 kN, terminal 0.1778257 kN=23.5951% peak, healing 0/0, no snap exceptions, 19,679->20,074 el, random continuous resume cycle21 late_stage active advance 3.75e-5/100incs/settle0.45; broad damage/tip-derived donor 19,679 el unchanged; all fixes included; mediumq 64GB/36h.",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}
print(json.dumps(stageb.build_one(SPEC), indent=2, sort_keys=True))
