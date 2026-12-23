#!/usr/bin/env python3
"""Build C2 V21DISC4L0 R5 cycle18 checkpoint-resume + quality-repaired multi-hotspot package."""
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


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


SPEC = {
    "case_id": "case2", "config_name": "case2_v14.json",
    "out_dir": "P1_case2_singlejob_v21disc4l0_r5_entryq",
    "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R5.pbs",
    "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R5_MANIFEST.json",
    "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R5",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq",
    "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R5",
    "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R5",
    "campaign_id": "AUTODRV_V1_CASE2_V21DISC4L0_R5",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0_R5",
    "purpose": "C2 V21DISC4L0_R5 owner-directed checkpoint-resume from accepted cycle18 after R4 1431255 cycle19 h1/h2/h3 SOLVER_FAILED NONZERO_EXIT (211 distorted slivers from multi-hotspot refinement; Step1 inc1 10 cutbacks TOO MANY ATTEMPTS). Fix: general constrained-smoothing repair acceptance in conforming_green_refiner (relaxed 3% area/edge cap) + multi-hotspot guard_margin_l0_mult 2.0->0.5; local test h guard PASS h<=l0/2, elements ~13913, only 3 elems <10deg (min angle 7.9deg vs 4.7deg). Same disc4l0 donor/R=4*l0/gates/early intervention/cosine/settle/rollback/documented snap; multi-hotspot d>=0.30 discs with per-hotspot guards; mediumq 64GB/36h; old 1431255 consumed, same run_dir.",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}


def prepare_config():
    base = json.loads((CFG_DIR / "case2_v13.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    cfg["title"] = "C2 V21DISC4L0_R5 checkpoint-resume cycle18 + quality-repaired multi-hotspot"
    cfg["cycle"]["refinement"]["multi_hotspot"]["guard_margin_l0_mult"] = 0.5
    cfg["cycle"]["refinement"]["multi_hotspot"]["notes"] = (
        "Detect separated d>=0.30 hotspots connected on donor mesh; 4*l0 discs with 0.5*l0 guard halo "
        "(reduced from 2*l0 to avoid sliver fan near plate boundary), per-hotspot path-ahead guards, h<=l0/2; "
        "quality-repaired with relaxed constrained smoothing acceptance; no future path seeded."
    )
    rb = cfg["cycle"].setdefault("rollback", {})
    rb["resume_from_accepted_cycle"] = 18
    old = (cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"] = (old + " | " if old else "") + (
        "V21DISC4L0_R5: after R4 1431255 failed cycle19 h1/h2/h3 SOLVER_FAILED NONZERO_EXIT with 211 Abaqus distorted-sliver warnings, "
        "general repair_distorted_elements acceptance now permits Laplacian moves that reduce distorted incidence or improve min angle while "
        "keeping positive area/Jacobian (no 3% area/edge cap); multi-hotspot guard margin 2*l0->0.5*l0; local verified h guard PASS, "
        "h<=l0/2, sliver <10deg 202->3, min angle 4.7->7.9 deg; gates/donor/R=4*l0/early intervention/documented snap unchanged."
    )
    cfg["v14_change_note"] = (
        "23 Dec 2026 urgent R5: resubmit checkpoint cycle18 multi-hotspot after R4 solver failure; "
        "quality repair acceptance + guard halo 0.5*l0; same donor/disc radius/gates."
    )
    out = CFG_DIR / SPEC["config_name"]
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out


def main():
    cfg_path = prepare_config()
    csha = sha256_file(cfg_path)
    built = stageb.build_one(SPEC)
    donor = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp"
    built.update({
        "config_name": SPEC["config_name"], "config_sha256": csha.upper(),
        "donor_deck": donor, "donor_sha256": sha256_file(REPO / donor).upper(),
        "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"],
    })
    out = HERE / "C2_V21DISC4L0_R5_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
