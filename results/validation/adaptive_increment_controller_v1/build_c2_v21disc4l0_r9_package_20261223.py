#!/usr/bin/env python3
"""Build C2 V21DISC4L0 R9: cycle16 resume, near-saturated pin tol 0.02 + enhanced angle-repair."""
import copy, hashlib, json, sys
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
    "case_id": "case2", "config_name": "case2_v18.json",
    "out_dir": "P1_case2_singlejob_v21disc4l0_r9_entryq",
    "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R9.pbs",
    "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R9_MANIFEST.json",
    "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R9",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq",
    "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R9",
    "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R9",
    "campaign_id": "AUTODRV_V1_CASE2_V21DISC4L0_R9",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0_R9",
    "purpose": ("C2 V21DISC4L0_R9 root-cause fix: R8 h1 divergence at node5873 DOF3 adjacent to 7.9deg sliver triangle 9461; old repair rejected moves because incident sliver count could rise even while min angle improved. Enhanced repair uses total angle-deficit/min-angle coordinate search with blended Laplacian candidates (moved 35 nodes, eliminated all near5873 slivers on actual R8 mesh). R9 keeps R8 saturated pin tol 0.02, same c16 resume/donor/4*l0 disc/gradual rings/halo0.5*l0/h<=l0/2/line_search=false; mediumq 64GB/36h."),
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}

def prepare_config():
    base = json.loads((CFG_DIR / "case2_v17.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    cfg["title"] = "C2 V21DISC4L0_R9 cycle16 resume near-saturated pin 0.02 + enhanced sliver repair"
    rb = cfg["cycle"].setdefault("rollback", {})
    rb["resume_from_accepted_cycle"] = 16
    old = (cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"] = (old + " | " if old else "") + (
        "V21DISC4L0_R9 root-cause fix: R8 h1 still failed with divergence at node5873 DOF3 adjacent to 7.9deg sliver triangle 9461; constrained repair had nodes_moved=0 because acceptance required incident sliver count decrease. Enhanced repair uses total angle-deficit/min-angle objective with blended Laplacian candidates (alpha 1..1/16), moving 35 nodes on the actual R8 mesh and eliminating all near5873 slivers. Keeps saturated_tol 0.02, same c16 donor, 4*l0 disc, gradual rings, halo 0.5*l0, h<=l0/2 gates, line_search=false."
    )
    cfg["v18_change_note"] = ("23 Dec 2026: R9 enhanced sliver repair (blended Laplacian min-angle/deficit acceptance) + saturated_tol 0.02; same donor/disc/refinement/gates; line_search=false.")
    out = CFG_DIR / SPEC["config_name"]
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out

def main():
    cp = prepare_config(); csha = sha256_file(cp); built = stageb.build_one(SPEC)
    donor = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp"
    built.update({"config_name": SPEC["config_name"], "config_sha256": csha.upper(),
                  "donor_deck": donor, "donor_sha256": sha256_file(REPO / donor).upper(),
                  "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"]})
    out = HERE / "C2_V21DISC4L0_R9_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
