#!/usr/bin/env python3
"""Build frozen v2.3.0 V21RFD refined-donor packages for C1/C2/C4/C3."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [
    {
        "case_id": "case1", "config_name": "case1_v14.json",
        "out_dir": "P0_case1_singlejob_v21rfd_pathahead_entryq",
        "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFD.pbs",
        "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFD_MANIFEST.json",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFD",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21rfd_pathahead_entryq",
        "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21RFD",
        "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V21RFD",
        "campaign_id": "AUTODRV_V1_CASE1_V21RFD",
        "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V21RFD",
        "purpose": ("C1 frozen v2.3.0 refined-donor rerun V21RFD: refined donor V8H05 (3367 el; "
                    "notch-tip band h<=l0/2), causal cutoff max_d~0.30, path-ahead guard unchanged, "
                    "late_stage + documented snap exception same V21 policy; V21 coarse severance "
                    "1430814 preserved as evidence."),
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
        "purpose": ("C4 frozen v2.3.0 refined-donor rerun V21RFD: refined donor HOLES2L0 (23362 el; "
                    "hole/process-zone band refined h<=0.4*l0), causal cutoff max_d~0.30, path-ahead "
                    "guard unchanged, late_stage + documented snap exception same V21 policy."),
    },
    {
        "case_id": "case2", "config_name": "case2_v7.json",
        "out_dir": "P1_case2_singlejob_v21rfd_entryq",
        "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFD.pbs",
        "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFD_MANIFEST.json",
        "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFD",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21rfd_entryq",
        "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21RFD",
        "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21RFD",
        "campaign_id": "AUTODRV_V1_CASE2_V21RFD",
        "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21RFD",
        "purpose": ("C2 frozen v2.3.0 refined-donor rerun V21RFD: refined donor H05_COS (3943 el; "
                    "notch-tip band h<=l0/2), causal cutoff max_d~0.30, path-ahead guard unchanged, "
                    "late_stage + documented snap exception same V21 policy."),
    },
    {
        "case_id": "case3", "config_name": "case3_v7.json",
        "out_dir": "P3_case3_singlejob_v21rfd_mediumq64_entryq",
        "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD_MQ64.pbs",
        "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD_MQ64_MANIFEST.json",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD_MQ64",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21rfd_mediumq64_entryq",
        "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21RFD_MQ64",
        "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V21RFD_MQ64",
        "campaign_id": "AUTODRV_V1_CASE3_V21RFD_MQ64",
        "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21RFD_MQ64",
        "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
        "purpose": ("C3 frozen v2.3.0 refined-donor rerun V21RFD mediumq 64GB/36h: refined donor "
                    "notch-tip band h<=l0/2 (15320 el conforming); causal cutoff max_d~0.30, "
                    "path-ahead guard unchanged, late_stage + documented snap exception same V21 policy."),
    },
]

def main():
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
