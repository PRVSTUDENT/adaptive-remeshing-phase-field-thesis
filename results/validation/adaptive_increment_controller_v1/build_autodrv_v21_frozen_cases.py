#!/usr/bin/env python3
"""Build frozen v2.3.0 V21 packages for C4, C2, and prepared C3."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [{
    "case_id": "case4", "config_name": "case4_v13.json",
    "out_dir": "P2_case4_singlejob_v21_pathahead_entryq",
    "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21.pbs",
    "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21_MANIFEST.json",
    "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V21",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21_pathahead_entryq",
    "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21",
    "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V21",
    "campaign_id": "AUTODRV_V1_CASE4_V21",
    "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V21",
    "purpose": (
        "Stage B Case 4 seven-hole single-job frozen v2.3.0 family V21: same driver as C1 V21 "
        "severance run (v2.3.0, plain d + d_lb floor + H cap + 12-decimal u2 + healing early-stop); "
        "late_stage below 50% peak: u2_advance=0.00005, 100 Step-2 incs, settle 0.45; opt-in "
        "documented snap exception with same strict criteria and disclosure. Frozen UEL/gates unchanged."
    ),
}, {
    "case_id": "case2", "config_name": "case2_v6.json",
    "out_dir": "P1_case2_singlejob_v21_entryq",
    "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21.pbs",
    "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21_MANIFEST.json",
    "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21_entryq",
    "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21",
    "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21",
    "campaign_id": "AUTODRV_V1_CASE2_V21",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21",
    "purpose": (
        "Case 2 single-job frozen v2.3.0 family V21 rerun: same driver v2.3.0 as C1 V21 "
        "severance run; base u2_advance=0.0003, 80 incs, settle 0.40, cosine ramp, 12-decimal u2; "
        "late_stage below 50% peak: u2_advance=0.00015, 100 incs, settle 0.45; opt-in documented "
        "snap exception same strict criteria and disclosure. Frozen UEL/gates unchanged."
    ),
}, {
    "case_id": "case3", "config_name": "case3_v6.json",
    "out_dir": "P3_case3_singlejob_v21_mediumq64_entryq",
    "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21_MQ64.pbs",
    "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21_MQ64_MANIFEST.json",
    "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21_MQ64",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21_mediumq64_entryq",
    "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21_MQ64",
    "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V21_MQ64",
    "campaign_id": "AUTODRV_V1_CASE3_V21_MQ64",
    "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21_MQ64",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
    "purpose": (
        "Case 3 pin-hole BC mediumq 64GB single-job frozen v2.3.0 family V21 (prepared; not submitted "
        "while pre-freeze V8 1430711 is queued): same driver v2.3.0 as C1 V21 severance run; base "
        "u2_advance=0.00625, 100 incs, settle 0.45; late_stage below 50% peak: u2_advance=0.003125, "
        "120 incs, settle 0.48; opt-in documented snap exception same strict criteria and disclosure. "
        "Frozen UEL/gates unchanged."
    ),
}]

def main():
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
