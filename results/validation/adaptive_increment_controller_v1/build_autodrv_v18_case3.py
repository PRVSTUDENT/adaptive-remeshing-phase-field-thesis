#!/usr/bin/env python3
"""Build V8 Case 3 MQ64 package (v2.0.0 + halved advance 0.00625 + settle 0.45/100)."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

SPECS = [{
    "case_id": "case3", "config_name": "case3_v5.json",
    "out_dir": "P3_case3_singlejob_v8_mediumq64_entryq",
    "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V8_MQ64.pbs",
    "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V8_MQ64_MANIFEST.json",
    "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V8_MQ64",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v8_mediumq64_entryq",
    "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V8_MQ64",
    "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V8_MQ64",
    "campaign_id": "AUTODRV_V1_CASE3_V8_MQ64",
    "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V8_MQ64",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
    "purpose": (
        "Case 3 pin-hole BC mediumq 64GB single-job autonomous driver V8 MQ64 (v2.0.0): "
        "halves u2_advance 0.0125->0.00625 mm and strengthens Step-2 settle plateau to "
        "step2_settle_frac=0.45 over 100 increments (55 ramp + 45 constant-u2_target settle incs), "
        "targeting C3 V7 cycle-4 invariant -8.938% hold breach; adds max-preserving d/H transfer, "
        "d_lb floor, 12-decimal u2 precision, healing diagnostics, invariant healing early-stop. "
        "Keeps allowed_max_level=4, max_refinement_iterations=5, 64GB/36h, frozen UEL/gates unchanged."
    ),
}]

def main():
    print(json.dumps([stageb.build_one(s) for s in SPECS], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
