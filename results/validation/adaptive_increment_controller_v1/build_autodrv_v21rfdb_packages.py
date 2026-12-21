#!/usr/bin/env python3
"""Build frozen v2.3.0 packages for C1/C2 broad, C4 refined, and C3 refined (fixed deck), mediumq 64GB/36h."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

BASE = {
    "case1": {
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
        "purpose": "C1 frozen v2.3.0 V21RFDB broad refined-donor rerun: damage/tip-derived broad band h<=l0/2 from terminal c14 snapshot (d>=0.50, 6*l0; 19,679 el; band max h/l0=0.411), no predefined path coords; causal cutoff max_d~0.30, path-ahead guard unchanged; healing epsilon and conforming refiner fixes; V21 params unchanged; mediumq 64GB/36h.",
        "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
    },
    "case2": {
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
        "purpose": "C2 frozen v2.3.0 V21RFDB broad refined-donor rerun: damage/tip-derived broad band h<=l0/2 from terminal c32 snapshot (d>=0.50, 6*l0; 15,340 el; band max h/l0=0.486; hole untouched), no predefined path coords; loading prefix target 0.0048 after causal max_d~0.30; extended local peak 0.538588 kN (-1.1% vs Normal 0.544716); path-ahead guard unchanged; healing epsilon + conforming slit/repair fix; V21 params unchanged; mediumq 64GB/36h.",
        "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
    },
    "case4": {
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
        "purpose": "C4 frozen v2.3.0 V21RFD refined-donor rerun: HOLES2L0 23,362 el (83.9% fine; all-7-hole annuli; damage-agnostic geometry circles; verified local/external donor peak 0.73856146 kN = -0.28% vs Normal 0.740600); causal cutoff max_d~0.30; path-ahead guard unchanged; V21 params unchanged; C4 coarse severance 1430822 preserved; mediumq 64GB/36h.",
        "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
    },
    "case3": {
        "case_id": "case3", "config_name": "case3_v7.json",
        "out_dir": "P3_case3_singlejob_v21rfd2_mediumq64_entryq",
        "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD2_MQ64.pbs",
        "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD2_MQ64_MANIFEST.json",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD2_MQ64",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21rfd2_mediumq64_entryq",
        "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21RFD2_MQ64",
        "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V21RFD2_MQ64",
        "campaign_id": "AUTODRV_V1_CASE3_V21RFD2_MQ64",
        "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21RFD2_MQ64",
        "purpose": "C3 frozen v2.3.0 V21RFD2 refined-donor rerun (new named job after 1430835 consumed): PK_C3_PA_D0RFD_H05 15,320 el path-ahead refined mesh (h<=l0/2 notch band; 3/3 holes untouched), fixed template-tail blank-line prep defect; causal cutoff max_d~0.30; path-ahead guard unchanged; healing epsilon/conforming fixes; V21 params unchanged; mediumq 64GB/36h.",
        "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
    },
}
SPECS = [BASE["case1"], BASE["case2"], BASE["case4"], BASE["case3"]]

def main():
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
