#!/usr/bin/env python3
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb

SPEC = {
    "case_id": "case2", "config_name": "case2_v8.json",
    "out_dir": "P1_case2_singlejob_v21rfdb_r1_broad_entryq",
    "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_R1.pbs",
    "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_R1_MANIFEST.json",
    "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_R1",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21rfdb_r1_broad_entryq",
    "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21RFDB_R1",
    "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_R1",
    "campaign_id": "AUTODRV_V1_CASE2_V21RFDB_R1",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21RFDB_R1",
    "purpose": "C2 frozen v2.3.0 V21RFDB_R1 broad refined-donor rerun (new named job after 1431017 consumed): 15,340 el damage/tip-derived broad band h<=l0/2 from terminal c32 snapshot (band max h/l0=0.486; hole untouched), no predefined path coords; loading prefix target 0.0048; fixes slit-tip both-flank host lookup for receiver tip node at (0.5,0.5) (previous min containment dist 0.9358), FIX-13 off-tip flank separation preserved; healing epsilon + conforming slit/repair fixes; V21 params unchanged; mediumq 64GB/36h.",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}

print(json.dumps(stageb.build_one(SPEC), indent=2, sort_keys=True))
