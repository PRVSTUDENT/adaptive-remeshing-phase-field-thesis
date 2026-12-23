#!/usr/bin/env python3
"""Build C3/C4 V21DISC4L0 R1 continuation packages with rollback-halving resume and stronger cosine settle."""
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


SPECS = [
    {
        "case_id": "case3", "base_config": "case3_v9.json", "config_name": "case3_v10.json",
        "donor": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_disc4l0_donor_v21/PK_C3_DISC4L0_D0.inp",
        "title": "C3 V21DISC4L0_R1 rollback-halving resume (last accepted c4; advance/2,/4,/8; cosine settle 0.48)",
        "out_dir": "P3_case3_singlejob_v21disc4l0_r1_mediumq64_entryq",
        "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R1_MQ64.pbs",
        "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R1_MQ64_MANIFEST.json",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R1_MQ64",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21disc4l0_mediumq64_entryq",
        "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R1_MQ64",
        "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R1_MQ64",
        "campaign_id": "AUTODRV_V1_CASE3_V21DISC4L0_R1_MQ64",
        "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC4L0_R1_MQ64",
        "purpose": "C3 V21DISC4L0_R1 continuation from last accepted cycle4 donor (same disc4l0 donor/no wider refinement/no radius change) after cycle5 h0 rejected RF2_HOLD_JUMP -7.1345%. Driver rollback fix: Step1 hold gate breach no longer stops invariant; terminal-snap resume starts at h1 advance .003125 mm (half), then h2 .0015625, h3 .00078125 (max 3 halvings), re-equilibrate/check each; cosine ramp + stronger settle frac 0.48; hold gate 5%/healing0/severance unchanged; mediumq 64GB/36h; old 1431140 consumed, same run_dir continuous checkpoint.",
        "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
    },
    {
        "case_id": "case4", "base_config": "case4_v16.json", "config_name": "case4_v17.json",
        "donor": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_disc4l0_donor_v21/PK_C4_DISC4L0_D0.inp",
        "title": "C4 V21DISC4L0_R1 rollback-halving resume (last accepted c5; advance/2,/4,/8; cosine settle 0.48)",
        "out_dir": "P2_case4_singlejob_v21disc4l0_r1_annuli_entryq",
        "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R1.pbs",
        "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R1_MANIFEST.json",
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R1",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_annuli_entryq",
        "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R1",
        "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R1",
        "campaign_id": "AUTODRV_V1_CASE4_V21DISC4L0_R1",
        "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V21DISC4L0_R1",
        "purpose": "C4 V21DISC4L0_R1 continuation from last accepted cycle5 donor (same annuli-only disc donor/no wider refinement/no radius change) after cycle6 h0 rejected RF2_HOLD_JUMP -7.3010%. Driver rollback fix: Step1 hold gate breach no longer stops invariant; terminal-snap resume starts at h1 advance .00005 mm (half), then h2 .000025, h3 .0000125 (max 3 halvings), re-equilibrate/check each; cosine ramp + stronger settle frac 0.48; hold gate 5%/healing0/severance unchanged; mediumq 64GB/36h; old 1431141 consumed, same run_dir continuous checkpoint.",
        "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
    },
]


def prepare_config(spec):
    base = json.loads((CFG_DIR / spec["base_config"]).read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    donor = REPO / spec["donor"]
    if not donor.is_file():
        raise SystemExit(f"missing donor {donor}")
    dsha = sha256_file(donor)
    cfg["title"] = spec["title"]
    cfg["coarse_donor"]["deck_rel"] = spec["donor"]
    cfg["cycle"]["step2_settle_frac"] = 0.48
    cfg["cycle"]["step2_ramp"] = "cosine"
    if isinstance(cfg["cycle"].get("late_stage"), dict):
        cfg["cycle"]["late_stage"]["step2_settle_frac"] = 0.48
    rb = cfg["cycle"].setdefault("rollback", {})
    rb["policy"] = "half_advance"
    rb["halve_on_step1_hold_breach"] = True
    rb["resume_after_terminal_snap"] = True
    rb["allow_config_change_on_snap_resume"] = True
    old = (cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"] = (old + " | " if old else "") + (
        "V21DISC4L0_R1: owner-directed rollback logic fix: Step1 hold-only breach halving retry from last accepted donor; "
        "terminal-snap resume h1 advance=previous/2, h2 /4, h3 /8 (max 3), re-equilibrate/check each; cosine ramp, settle_frac=0.48; "
        "hold gate 5%, healing0, severance 5% unchanged; same disc donor sha256=" + dsha.upper() + "; no wider refinement/radius change."
    )
    out = CFG_DIR / spec["config_name"]
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return sha256_file(out)


def main():
    results = []
    for spec in SPECS:
        csha = prepare_config(spec)
        built = stageb.build_one(spec)
        built["config_name"] = spec["config_name"]
        built["config_sha256"] = csha.upper()
        built["donor_deck"] = spec["donor"]
        built["donor_sha256"] = sha256_file(REPO / spec["donor"]).upper()
        built["packaged_manifest_path"] = "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + spec["out_dir"] + "/" + spec["manifest_name"]
        results.append(built)
        print(json.dumps(built, indent=2, sort_keys=True))
    out = HERE / "C3C4_V21DISC4L0_R1_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps({"schema": "C3C4_V21DISC4L0_R1_PACKAGE_BUILD_V1", "packages": results}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
