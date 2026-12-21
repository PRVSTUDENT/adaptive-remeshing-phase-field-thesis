#!/usr/bin/env python3
"""Build frozen v2.3.0 V21RFD/V21RFDB packages for C1 broad, C2 broad, and rebuilt C4 refined."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [
    {
        "case_id": "case1", "config_name": "case1_v15.json",
        "out_dir": "P0_case1_singlejob_v21rfdb_broad_entryq",
        "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB.pbs",
        "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB_MANIFEST.json",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21rfdb_broad_entryq",
        "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21RFDB",
        "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB",
        "campaign_id": "AUTODRV_V1_CASE1_V21RFDB",
        "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V21RFDB",
        "purpose": "C1 frozen v2.3.0 V21RFDB broad refined-donor rerun: BROAD path-ahead band h<=l0/2 (16,245 el; band max h/l0=0.466), causal cutoff max_d~0.30, path-ahead guard unchanged; healing epsilon and conforming refiner fixes; V21 params unchanged.",
    },
    {
        "case_id": "case2", "config_name": "case2_v8.json",
        "out_dir": "P1_case2_singlejob_v21rfdb_broad_entryq",
        "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB.pbs",
        "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_MANIFEST.json",
        "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21rfdb_broad_entryq",
        "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21RFDB",
        "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB",
        "campaign_id": "AUTODRV_V1_CASE2_V21RFDB",
        "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21RFDB",
        "purpose": "C2 frozen v2.3.0 V21RFDB broad refined-donor rerun: BROAD path-ahead band h<=l0/2 (18,073 el; band max h/l0=0.486; hole untouched), causal cutoff max_d~0.30, path-ahead guard unchanged; healing epsilon + conforming slit/repair fix; V21 params unchanged.",
    },
    {
        "case_id": "case4", "config_name": "case4_v14.json",
        "out_dir": "P2_case4_singlejob_v21rfd_pathahead_entryq",
        "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD.pbs",
        "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD_MANIFEST.json",
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21rfd_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21RFD",
        "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V21RFD",
        "campaign_id": "AUTODRV_V1_CASE4_V21RFD",
        "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V21RFD",
        "purpose": "C4 frozen v2.3.0 V21RFD refined-donor rerun (rebuilt with authorized healing epsilon + conforming slit/repair fixes): HOLES2L0 23,362 el (83.9% fine; all-7-hole annuli), causal cutoff max_d~0.30, path-ahead guard unchanged, V21 params unchanged; C4 coarse severance evidence 1430822 preserved.",
    },
]

def main():
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
