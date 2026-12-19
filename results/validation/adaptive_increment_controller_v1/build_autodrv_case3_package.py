#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build Stage C Case 3 (pin-hole BC) single-job autonomous driver V1 package (offline)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

CASE3_SPEC = {
    "case_id": "case3",
    "config_name": "case3_v1.json",
    "out_dir": "P3_case3_singlejob_v1_entryq",
    "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V1.pbs",
    "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V1_MANIFEST.json",
    "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V1",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v1_entryq",
    "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V1",
    "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V1",
    "campaign_id": "AUTODRV_V1_CASE3_V1",
    "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V1",
    "purpose": (
        "Stage C Case 3 (Pandey-Kumar Sec 4.3 rectangular notched plate with hole and pin-hole pull BCs) "
        "single-job autonomous driver V1 validation: conforming red-green refinement with 3-hole arc snapback "
        "and 0.4 mm open-notch check, lower pin hole fully fixed (U1=U2=0), upper pin hole U1=0 + DOF2 tied "
        "to RP (20,100), l0=0.285 mm, Gc=0.00228 kN/mm; max_cycles=30, u2_advance 0.025 mm, unchanged gates/physics."
    ),
}


def main() -> None:
    res = stageb.build_one(CASE3_SPEC)
    print(json.dumps(res, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
