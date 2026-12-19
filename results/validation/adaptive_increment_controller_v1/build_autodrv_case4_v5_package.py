#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build corrected Case 4 V5 path-ahead package with the omitted-node DAT parsing fix."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPEC = {
    "case_id": "case4",
    "config_name": "case4_v3.json",
    "out_dir": "P2_case4_singlejob_v5_pathahead_entryq",
    "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V5.pbs",
    "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V5_MANIFEST.json",
    "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V5",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v5_pathahead_entryq",
    "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V5",
    "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V5",
    "campaign_id": "AUTODRV_V1_CASE4_V5",
    "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V5",
    "purpose": (
        "Corrected Stage B Case 4 seven-hole single-job autonomous driver V5: "
        "fixes DAT N_PHYS parsing for fully constrained nodes omitted by Abaqus (MEASUREMENT_FAILED:114); "
        "path-ahead guard, max_d 0.30, rollback half-advance, h<=l0/2 refinement, EXP_V5_R2 UEL, "
        "conforming 1.25x red-green, cosine ramp, flank-aware, BC-collar, iteration cap, ZZ; "
        "max_cycles=30, u2_advance 0.0004 mm, gates unchanged."
    ),
}


def main() -> None:
    print(json.dumps(stageb.build_one(SPEC), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
