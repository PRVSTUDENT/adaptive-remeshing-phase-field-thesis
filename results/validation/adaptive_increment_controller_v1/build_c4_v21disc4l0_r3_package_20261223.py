#!/usr/bin/env python3
"""Build C4 V21DISC4L0 R3 checkpoint-resume cycle30 + multi-hotspot package."""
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
    "case_id": "case4", "config_name": "case4_v19.json",
    "out_dir": "P2_case4_singlejob_v21disc4l0_r3_annuli_entryq",
    "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R3.pbs",
    "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R3_MANIFEST.json",
    "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R3",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_annuli_entryq",
    "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R3",
    "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R3",
    "campaign_id": "AUTODRV_V1_CASE4_V21DISC4L0_R3",
    "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V21DISC4L0_R3",
    "purpose": "C4 V21DISC4L0_R3 owner-directed explicit checkpoint-resume from accepted cycle30 (R2 1431218 ended PBS F Exit_status -20 during cycle31, no driver terminal event; last accepted c30 RF2 0.044232233 kN=6.1013% peak not severed) + multi-hotspot refinement: detect separated d>=0.30 hotspots, 4*l0 discs with 0.5*l0 guard halo and per-hotspot guards, h<=l0/2; same annuli-only disc4l0 donor/R=4*l0/gates/early intervention/cosine settle 0.49/documented snap; relaxed constrained distortion repair; mediumq 64GB/36h; old 1431218 consumed, same run_dir.",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}

def prepare_config():
    base = json.loads((CFG_DIR / "case4_v18.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    cfg["title"] = "C4 V21DISC4L0_R3 checkpoint-resume cycle30 + multi-hotspot d>=0.30 disc refinement"
    cfg["cycle"]["refinement"]["multi_hotspot"] = {
        "enabled": True, "damage_node_threshold": 0.30, "disc_radius_l0_mult": 4.0,
        "guard_margin_l0_mult": 0.5, "min_hotspot_nodes": 1,
        "notes": "Detect separated d>=0.30 mesh-connected hotspots (C4 c30 six hotspots all damage-bearing h<=0.5l0); 4*l0 discs + 0.5*l0 guard halo; per-hotspot path-ahead guards; h<=l0/2; no future path seeded.",
    }
    rb = cfg["cycle"].setdefault("rollback", {})
    rb["resume_from_accepted_cycle"] = 30
    old = (cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"] = (old + " | " if old else "") + (
        "V21DISC4L0_R3 owner-directed: R2 1431218 ended PBS F Exit_status -20 during cycle31 with no driver terminal event; "
        "checkpoint-resume from accepted cycle30 (RF2 0.044232233 kN=6.1013% peak, not severed) with multi-hotspot refinement "
        "(d>=0.30 hotspots, 4*l0 discs + 0.5*l0 halo, per-hotspot guards, h<=l0/2) + quality repair; same annuli-only donor/R=4*l0/gates."
    )
    cfg["v19_change_note"] = ("23 Dec 2026: explicit checkpoint-resume cycle30 + multi-hotspot for C4; gates/advance/early intervention unchanged.")
    out = CFG_DIR / SPEC["config_name"]
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out

def main():
    cp = prepare_config(); csha = sha256_file(cp); built = stageb.build_one(SPEC)
    donor = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_disc4l0_donor_v21/PK_C4_DISC4L0_D0.inp"
    built.update({"config_name": SPEC["config_name"], "config_sha256": csha.upper(),
                  "donor_deck": donor, "donor_sha256": sha256_file(REPO / donor).upper(),
                  "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"]})
    out = HERE / "C4_V21DISC4L0_R3_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
