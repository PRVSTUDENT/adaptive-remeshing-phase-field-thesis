#!/usr/bin/env python3
"""Build C3 V21DISC4L0 R3 checkpoint-resume cycle16 + multi-hotspot package."""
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
    "case_id": "case3", "config_name": "case3_v12.json",
    "out_dir": "P3_case3_singlejob_v21disc4l0_r3_mediumq64_entryq",
    "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R3_MQ64.pbs",
    "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R3_MQ64_MANIFEST.json",
    "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R3_MQ64",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21disc4l0_mediumq64_entryq",
    "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R3_MQ64",
    "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R3_MQ64",
    "campaign_id": "AUTODRV_V1_CASE3_V21DISC4L0_R3_MQ64",
    "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC4L0_R3_MQ64",
    "purpose": "C3 V21DISC4L0_R3 owner-directed explicit checkpoint-resume from accepted cycle16 (no coarse re-initiation; cycle15 central-hole audit found 25 coarse damage-bearing elements ahead at N/tip sector, h/l0 up to 2.39, ring coarse all directions) + multi-hotspot refinement: detect separated d>=0.30 hotspots, 4*l0 disc each with 2*l0 guard margin and per-hotspot path-ahead guards, h<=l0/2 enforced; early intervention max_d>=0.20 -> advance/2 (0.00625->0.003125); cosine 41 points + settle 0.49; documented snap accept only hold>5% healing0 RF falling; same disc4l0 donor/R=4*l0/gates; mediumq 64GB/36h; old 1431217 stopped by owner decision, same run_dir.",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}


def prepare_config():
    base = json.loads((CFG_DIR / "case3_v11.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    cfg["title"] = "C3 V21DISC4L0_R3 checkpoint-resume cycle16 + multi-hotspot d>=0.30 disc refinement"
    cfg["cycle"]["refinement"]["multi_hotspot"] = {
        "enabled": True,
        "damage_node_threshold": 0.30,
        "disc_radius_l0_mult": 4.0,
        "guard_margin_l0_mult": 2.0,
        "min_hotspot_nodes": 1,
        "notes": "Detect separated d>=0.30 hotspots connected on the donor mesh (cycle15 hole audit: central-hole N/tip-ahead coarse damage path); each hotspot node defines a 4*l0 refinement disc with 2*l0 guard margin and per-hotspot path-ahead guard; h<=l0/2 enforced; no future path seeded.",
    }
    rb = cfg["cycle"].setdefault("rollback", {})
    rb["resume_from_accepted_cycle"] = 16
    old = (cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"] = (old + " | " if old else "") + (
        "V21DISC4L0_R3 owner-directed multi-hotspot checkpoint-resume from accepted cycle16 after cycle15 central-hole audit: "
        "25 damage-bearing elements ahead at N/tip sector had h/l0 up to 2.39 (ring coarse in all directions); "
        "separated d>=0.30 hotspots get 4*l0 discs with 2*l0 guard margin and per-hotspot guards; h<=l0/2 enforced; "
        "early intervention/cosine/settle/rollback/documented-snap logic and same disc donor/R=4*l0/gates unchanged."
    )
    cfg["v12_change_note"] = ("23 Dec 2026: explicit checkpoint-resume from accepted cycle16 (later cycles removed from active history with pre-resume backup) + multi-hotspot d>=0.30 disc refinement (4*l0 per hotspot, 2*l0 guard margin, per-hotspot guards, h<=l0/2); gates/advance/early intervention unchanged.")
    out = CFG_DIR / SPEC["config_name"]
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out


def main():
    cfg_path = prepare_config()
    csha = sha256_file(cfg_path)
    built = stageb.build_one(SPEC)
    donor = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_disc4l0_donor_v21/PK_C3_DISC4L0_D0.inp"
    built.update({
        "config_name": SPEC["config_name"], "config_sha256": csha.upper(),
        "donor_deck": donor, "donor_sha256": sha256_file(REPO / donor).upper(),
        "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"],
    })
    out = HERE / "C3_V21DISC4L0_R3_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
