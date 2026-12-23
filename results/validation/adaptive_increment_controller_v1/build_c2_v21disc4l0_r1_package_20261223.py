#!/usr/bin/env python3
"""Build C2 V21DISC4L0 R1 package after one donor mesh-quality fix (1431139 consumed, never reused)."""
import copy
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb

CFG_DIR = HERE / "autonomous_driver_configs"
DONOR = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp"

SPEC = {
    "case_id": "case2", "config_name": "case2_v11.json",
    "out_dir": "P1_case2_singlejob_v21disc4l0_r1_entryq",
    "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R1.pbs",
    "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R1_MANIFEST.json",
    "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R1",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq",
    "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R1",
    "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R1",
    "campaign_id": "AUTODRV_V1_CASE2_V21DISC4L0_R1",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0_R1",
    "purpose": "C2 frozen v2.3.0/V21 disc-donor R1 after 1431139 FAILED_COARSE_DONOR (Exit0, 00:04:31, donor nonzero exit at Step-1 inc104: too many attempts, slow line-search convergence at notch-tip damage DOF; 40 distorted sliver triangles in old donor). One fix: framework constrained Laplacian quality repair of C2 donor (123 nodes moved, max 0.012973 mm; bad triangles <10deg 40->0; bad <15deg 91->5; h limits preserved: disc max sqrt-area h/l0=0.454047, max-edge=0.483385, annulus max=0.44573; 1/1 hole untouched; same disc R=4*l0 + thin hole annulus only, no path band, no wider refinement). Same frozen V21 driver physics/gates; new named job/contract/run_dir; old 1431139 consumed, never resubmitted; mediumq 64GB/36h.",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    base = json.loads((CFG_DIR / "case2_v10.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    cfg["title"] = "C2 V21DISC4L0_R1 disc donor (quality-repaired sliver mesh; same disc R=4*l0 + hole annulus)"
    old = (cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"] = (old + " | " if old else "") + (
        "C2 V21DISC4L0_R1 quality repair after 1431139 FAILED_COARSE_DONOR: constrained Laplacian smoothing of sliver triangles, "
        "fixed boundaries/slit/hole, positive Jacobians and h<=l0/2 preserved; no geometry/region expansion; same V21 physics/gates."
    )
    donor = REPO / DONOR
    if not donor.is_file():
        raise SystemExit(f"missing donor {donor}")
    donor_sha = sha256_file(donor)
    cfg["coarse_donor"]["deck_rel"] = DONOR
    out_cfg = CFG_DIR / SPEC["config_name"]
    out_cfg.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    built = stageb.build_one(SPEC)
    built["donor_deck"] = DONOR
    built["donor_sha256"] = donor_sha.upper()
    built["config_name"] = SPEC["config_name"]
    built["packaged_manifest_path"] = "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"]
    out = HERE / "C2_V21DISC4L0_R1_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
