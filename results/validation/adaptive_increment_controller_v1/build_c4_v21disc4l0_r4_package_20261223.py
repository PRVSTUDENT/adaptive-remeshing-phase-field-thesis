#!/usr/bin/env python3
"""Build C4 V21DISC4L0 R4 checkpoint-resume cycle30 multi-hotspot package (u2 precision fix)."""
import hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb
CFG_DIR = HERE / "autonomous_driver_configs"

def sha256_file(p):
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()

SPEC = {
    "case_id": "case4", "config_name": "case4_v19.json",
    "out_dir": "P2_case4_singlejob_v21disc4l0_r4_annuli_entryq",
    "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R4.pbs",
    "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R4_MANIFEST.json",
    "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R4",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_annuli_entryq",
    "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R4",
    "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R4",
    "campaign_id": "AUTODRV_V1_CASE4_V21DISC4L0_R4",
    "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V21DISC4L0_R4",
    "purpose": "C4 V21DISC4L0_R4 checkpoint-resume from accepted cycle30 after R3 1431299 failed immediately with ROLLBACK_U2_HOLD_BELOW_ACCEPTED_DONOR (hold=0.0070200653 accepted_donor=0.00702007) caused by rounded history u2_end_mm in explicit resume; fixed donor u2 reconstruction to use precise target_u2_mm; same config case4_v19 multi-hotspot + cycle30 resume; annuli-only donor/R=4*l0/gates unchanged; mediumq 64GB/36h; old 1431299 consumed, same run_dir.",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}

def main():
    cfg_path = CFG_DIR / SPEC["config_name"]
    csha = sha256_file(cfg_path)
    built = stageb.build_one(SPEC)
    donor = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_disc4l0_donor_v21/PK_C4_DISC4L0_D0.inp"
    built.update({"config_name": SPEC["config_name"], "config_sha256": csha.upper(),
                  "donor_deck": donor, "donor_sha256": sha256_file(REPO / donor).upper(),
                  "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"]})
    out = HERE / "C4_V21DISC4L0_R4_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
