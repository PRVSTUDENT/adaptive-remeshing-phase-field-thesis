#!/usr/bin/env python3
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb

SPEC = {
    "case_id": "case4", "config_name": "case4_v15.json",
    "out_dir": "P2_case4_singlejob_v21rfd_r1_pathahead_entryq",
    "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD_R1.pbs",
    "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD_R1_MANIFEST.json",
    "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD_R1",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21rfd_r1_pathahead_entryq",
    "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21RFD_R1",
    "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V21RFD_R1",
    "campaign_id": "AUTODRV_V1_CASE4_V21RFD_R1",
    "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V21RFD_R1",
    "purpose": "C4 frozen v2.3.0 V21RFD_R1 refined-donor rerun (new named job after 1431019 consumed): HOLES2L0 23,362 el refined donor (83.9% fine; all-7-hole annuli; local/external donor peak 0.73856146 kN=-0.28% vs Normal 0.740600); fixes 1431019 4h per_attempt_timeout at donor Step1 inc651 (still converging, 0.873 time) by raising solver per_attempt_timeout_sec to 28800s within unchanged 11h wall_budget/36h walltime; causal cutoff max_d~0.30, path-ahead guard,V21 params/gates/healing/snap unchanged; mediumq 64GB/36h.",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}
print(json.dumps(stageb.build_one(SPEC), indent=2, sort_keys=True))
