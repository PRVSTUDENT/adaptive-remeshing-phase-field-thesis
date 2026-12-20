#!/usr/bin/env python3
"""Build V19R1 Case 4 path-ahead package (repaired V19: bundle includes case4_v11.json)."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [{
    "case_id": "case4", "config_name": "case4_v11.json",
    "out_dir": "P2_case4_singlejob_v19r1_pathahead_entryq",
    "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V19R1.pbs",
    "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V19R1_MANIFEST.json",
    "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V19R1",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v19r1_pathahead_entryq",
    "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V19R1",
    "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V19R1",
    "campaign_id": "AUTODRV_V1_CASE4_V19R1",
    "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V19R1",
    "purpose": (
        "Stage B Case 4 seven-hole single-job autonomous driver V19R1 (v2.1.0): repaired "
        "repackage of V19 after 1430732 exited 1 because case4_v11.json was missing from the "
        "V19 bundle manifest; bundle now includes the V19 config. Driver v2.1.0 d-only "
        "max-preserving + H donor local interpolation cap; V18 cycle params retained."
    ),
}]

def main():
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
