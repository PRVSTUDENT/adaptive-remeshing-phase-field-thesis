#!/usr/bin/env python3
"""Build C2 V21DISC4L0 R3 early-intervention + documented-snap-accept resume package."""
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
    "case_id": "case2", "config_name": "case2_v12.json",
    "out_dir": "P1_case2_singlejob_v21disc4l0_r3_entryq",
    "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R3.pbs",
    "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R3_MANIFEST.json",
    "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R3",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq",
    "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R3",
    "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R3",
    "campaign_id": "AUTODRV_V1_CASE2_V21DISC4L0_R3",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0_R3",
    "purpose": "C2 V21DISC4L0_R3 owner-approved early-intervention continuation from last accepted cycle19 donor (same quality-repaired disc4l0 donor/R=4*l0/gates, no wider refinement). Trigger max_d>=0.20 -> advance .0003->.00015; cosine ramp 41 + settle .49; restart from accepted cycle19; rollback /2,/4,/8 max3 preserved; documented snap accept if hold >5% with healing 0 and RF falling, then continue post-snap to severance; cycle20 h0-h3 hold was -69.611% at 9.5-9.8% peak; mediumq 64GB/36h; old 1431215 consumed, same run_dir.",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}


def main():
    base = json.loads((CFG_DIR / "case2_v11.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    cfg["title"] = "C2 V21DISC4L0_R3 early-intervention resume (max_d>=0.20 -> advance/2; cosine settle 0.49; documented snap accept)"
    cfg["cycle"]["step2_settle_frac"] = 0.49
    cfg["cycle"]["cosine_ramp_points"] = 41
    cfg["cycle"]["step2_ramp"] = "cosine"
    if isinstance(cfg["cycle"].get("late_stage"), dict):
        cfg["cycle"]["late_stage"]["step2_settle_frac"] = 0.49
    cfg["cycle"]["early_intervention"] = {"enabled": True, "max_d_threshold": 0.20, "advance_scale": 0.5}
    cfg["cycle"]["documented_snap_accept"] = {"enabled": True, "require_healing_zero": True, "require_rf2_falling": True}
    rb = cfg["cycle"].setdefault("rollback", {})
    rb["policy"] = "half_advance"
    rb["halve_on_step1_hold_breach"] = True
    rb["resume_after_terminal_snap"] = True
    rb["restart_last_accepted_on_resume"] = True
    rb["allow_config_change_on_snap_resume"] = True
    rb["allow_config_change_on_resume"] = True
    old = (cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"] = (old + " | " if old else "") + (
        "V21DISC4L0_R3 owner-approved early intervention: trigger max_d>=0.20 halves next advance (.0003->.00015); "
        "cosine 41 points + settle 0.49; restart last accepted cycle19; rollback /2,/4,/8 max3; documented snap accept only "
        "hold >5% healing0 RF2 falling, then continue post-snap to severance; same quality-repaired disc donor, no wider refinement/gate weakening."
    )
    out_cfg = CFG_DIR / SPEC["config_name"]
    out_cfg.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    csha = sha256_file(out_cfg)
    built = stageb.build_one(SPEC)
    donor = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp"
    built.update({
        "config_name": SPEC["config_name"], "config_sha256": csha.upper(),
        "donor_deck": donor, "donor_sha256": sha256_file(REPO / donor).upper(),
        "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"],
    })
    out = HERE / "C2_V21DISC4L0_R3_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
