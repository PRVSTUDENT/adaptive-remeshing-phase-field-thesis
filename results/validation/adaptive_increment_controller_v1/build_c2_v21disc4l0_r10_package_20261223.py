#!/usr/bin/env python3
"""Build C2 V21DISC4L0 R10: checkpoint-resume accepted cycle8 with multi-hotspot hole-right refinement guard."""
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
    "case_id": "case2", "config_name": "case2_v19.json",
    "out_dir": "P1_case2_singlejob_v21disc4l0_r10_entryq",
    "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R10.pbs",
    "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R10_MANIFEST.json",
    "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R10",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq",
    "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R10",
    "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R10",
    "campaign_id": "AUTODRV_V1_CASE2_V21DISC4L0_R10",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0_R10",
    "purpose": ("C2 V21DISC4L0_R10 owner-directed checkpoint-resume accepted cycle8 with multi-hotspot hole-right refinement guard: right-of-hole d max 0.288 at c8, crosses 0.3 at c9, so multi-hotspot detects separated right hotspot at cycle10 with 4*l0 disc + 0.5*l0 guard halo + gradual outer rings + per-hotspot path-ahead guard + h<=l0/2. Keeps enhanced sliver repair, saturated_tol 0.02, line_search=false, same donor/disc/gates; mediumq 64GB/36h."),
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}

def prepare_config():
    base = json.loads((CFG_DIR / "case2_v18.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    cfg["title"] = "C2 V21DISC4L0_R10 checkpoint-resume cycle8 + multi-hotspot hole-right refinement guard"
    rb = cfg["cycle"].setdefault("rollback", {})
    rb["resume_from_accepted_cycle"] = 8
    old = (cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"] = (old + " | " if old else "") + (
        "V21DISC4L0_R10 owner-directed: resume accepted cycle8 (c8 right-of-hole max_d 0.288; c9 crosses 0.3; c10 detects separated hole-right hotspot) with multi-hotspot 4*l0 disc R=0.03mm, 0.5*l0 guard halo, two gradual outer rings, per-hotspot path-ahead guard, h<=l0/2, enhanced sliver repair, saturated_tol 0.02, line_search=false; same donor/gates."
    )
    cfg["v19_change_note"] = ("23 Dec 2026: R10 checkpoint resume accepted cycle8 with multi-hotspot hole-right refinement/guard; same donor/R=4*l0/gates/healing/snap/hold criteria; enhanced sliver repair + saturated_tol 0.02 + line_search=false.")
    out = CFG_DIR / SPEC["config_name"]
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out

def main():
    cp = prepare_config(); csha = sha256_file(cp); built = stageb.build_one(SPEC)
    donor = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp"
    built.update({"config_name": SPEC["config_name"], "config_sha256": csha.upper(),
                  "donor_deck": donor, "donor_sha256": sha256_file(REPO / donor).upper(),
                  "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"]})
    out = HERE / "C2_V21DISC4L0_R10_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
