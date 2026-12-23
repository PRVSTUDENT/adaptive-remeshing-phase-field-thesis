#!/usr/bin/env python3
"""Build C2 V21DISC4L0 R8: cycle16 checkpoint-resume, near-saturated damage pin tolerance 0.02."""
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
    "case_id": "case2", "config_name": "case2_v17.json",
    "out_dir": "P1_case2_singlejob_v21disc4l0_r8_entryq",
    "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R8.pbs",
    "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R8_MANIFEST.json",
    "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R8",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq",
    "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R8",
    "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R8",
    "campaign_id": "AUTODRV_V1_CASE2_V21DISC4L0_R8",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0_R8",
    "purpose": ("C2 V21DISC4L0_R8 root-cause fix for R7 cycle17 Step-1 solver failure: residual diverged at phase-field DOF3 nodes 172(d=0.999), 3252(d=0.9865), 6689(d=0.9886), 5961(d=0.9978), all near-saturated transferred-damage nodes left unpinned because saturated_tol=1e-9. Config sets cycle.damage_pin.saturated_tol=0.02 (pins ~185 d>=0.98 nodes to Dirichlet DOF3=1); same cycle16 resume, donor/4*l0 disc/gradual rings/halo 0.5*l0/h<=l0/2 gates, line_search=false. mediumq 64GB/36h."),
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}

def prepare_config():
    base = json.loads((CFG_DIR / "case2_v16.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    cfg["title"] = "C2 V21DISC4L0_R8 cycle16 resume near-saturated damage pin tolerance 0.02"
    cfg["cycle"].setdefault("damage_pin", {})["saturated_tol"] = 0.02
    rb = cfg["cycle"].setdefault("rollback", {})
    rb["resume_from_accepted_cycle"] = 16
    old = (cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"] = (old + " | " if old else "") + (
        "V21DISC4L0_R8 root-cause fix: R7 1431313 cycle17 Step-1 iterations 1-10 converged then diverged at phase DOF3 near-saturated nodes 172(d=0.999),3252(.9865),6689(.9886),5961(.9978) unpinned with saturated_tol=1e-9; config extends saturation pin tolerance to 0.02 (pins ~185 nodes d>=0.98) so UEL obstacle tangent kink at upper bound cannot oscillate. Same c16 donor, 4*l0 disc, gradual rings, halo 0.5*l0, h<=l0/2 gates, line_search=false."
    )
    cfg["v17_change_note"] = ("23 Dec 2026: R8 near-saturated damage pin tolerance 0.02 after R7 divergence at phase DOF3 nodes d>=0.986; same donor/disc/refinement/gates; line_search=false.")
    out = CFG_DIR / SPEC["config_name"]
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out

def main():
    cp = prepare_config(); csha = sha256_file(cp); built = stageb.build_one(SPEC)
    donor = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp"
    built.update({"config_name": SPEC["config_name"], "config_sha256": csha.upper(),
                  "donor_deck": donor, "donor_sha256": sha256_file(REPO / donor).upper(),
                  "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"]})
    out = HERE / "C2_V21DISC4L0_R8_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
