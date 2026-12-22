#!/usr/bin/env python3
"""Build C1/C2/C3 disc4l0 donor V21 single-job packages (owner-approved; C4 held)."""
import copy
import json
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb

CFG_DIR = HERE / "autonomous_driver_configs"
APPROVAL_ID = "HND-AUTODRV-DISC4L0-APPROVAL-20261222-001"

SPECS = [
    {
        "case_id": "case1",
        "base_config": "case1_v15.json",
        "config_name": "case1_v16.json",
        "donor_deck": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_disc4l0_donor_v21/PK_C1_DISC4L0_D0.inp",
        "donor_sha": "8db817ee320bfa9b99a4f969007a628bbd2f7f9fac6f1ce1fbcba25b34c8b551",
        "title": "C1 V21DISC4L0 disc donor (R=4*l0 at notch tip; h<=l0/2 inside disc)",
        "out_dir": "P0_case1_singlejob_v21disc4l0_entryq",
        "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0.pbs",
        "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_MANIFEST.json",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq",
        "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0",
        "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0",
        "campaign_id": "AUTODRV_V1_CASE1_V21DISC4L0",
        "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V21DISC4L0",
        "purpose": "C1 frozen v2.3.0/V21 disc-donor single-job run (owner visual approval HND-AUTODRV-DISC4L0-APPROVAL-20261222-001): framework step-0 coarse global mesh + one R=4*l0 disc at notch tip (0.5,0.5), h<=l0/2 inside disc (3718 elems; disc 481; max sqrt-area h/l0=0.409007, max edge/l0=0.425327, 100% <=0.5; no path band); only donor deck changed vs prior frozen V21 config; all V21 cycle physics/gates/healing/snap unchanged; C1/C2 queue shortq/mediumq (submitted mediumq resources 64GB/36h); no C4 submission (held).",
        "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
    },
    {
        "case_id": "case2",
        "base_config": "case2_v9.json",
        "config_name": "case2_v10.json",
        "donor_deck": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp",
        "donor_sha": "435db609ab2e639bfb55a80f4c3180e54f57de1dde1fa6ca0e09c1cbf4ce3300",
        "title": "C2 V21DISC4L0 disc donor (R=4*l0 at notch tip; hole annulus)",
        "out_dir": "P1_case2_singlejob_v21disc4l0_entryq",
        "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0.pbs",
        "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_MANIFEST.json",
        "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_entryq",
        "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0",
        "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0",
        "campaign_id": "AUTODRV_V1_CASE2_V21DISC4L0",
        "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0",
        "purpose": "C2 frozen v2.3.0/V21 disc-donor single-job run (owner visual approval HND-AUTODRV-DISC4L0-APPROVAL-20261222-001): framework step-0 coarse global mesh + one R=4*l0 disc at notch tip (0.5,0.5), h<=l0/2 inside disc + one thin off-axis hole annulus only (5468 elems; disc 625; max sqrt-area h/l0=0.387871, max edge/l0=0.425325, 100% <=0.5; annulus 443 max 0.44573; hole untouched; no path band); only donor deck changed; V21 cycle physics/gates/healing/snap unchanged; C1/C2 queue shortq/mediumq (submitted mediumq resources 64GB/36h); no C4 submission (held).",
        "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
    },
    {
        "case_id": "case3",
        "base_config": "case3_v8.json",
        "config_name": "case3_v9.json",
        "donor_deck": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_disc4l0_donor_v21/PK_C3_DISC4L0_D0.inp",
        "donor_sha": "b9daade5b916d9049563e9c62515c6cdcf3ccec7127b9972f9777a14d754cca2",
        "title": "Pandey & Kumar (2025) Sec 4.3 C3 V21DISC4L0 disc donor (R=4*l0 at notch tip)",
        "out_dir": "P3_case3_singlejob_v21disc4l0_mediumq64_entryq",
        "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_MQ64.pbs",
        "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_MQ64_MANIFEST.json",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_MQ64",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21disc4l0_mediumq64_entryq",
        "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC4L0_MQ64",
        "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_MQ64",
        "campaign_id": "AUTODRV_V1_CASE3_V21DISC4L0_MQ64",
        "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC4L0_MQ64",
        "purpose": "C3 frozen v2.3.0/V21 disc-donor single-job run (owner visual approval HND-AUTODRV-DISC4L0-APPROVAL-20261222-001): framework step-0 coarse global mesh + one R=4*l0 disc at open-notch tip (10,70), h<=l0/2 inside disc (5600 elems; disc 931; max sqrt-area h/l0=0.456269, max edge/l0=0.495656, 100% <=0.5; 3/3 holes untouched; no path band); includes case3_v9.json in bundle; only donor deck changed; all V21 cycle physics/gates/healing/snap unchanged; C3 queue mediumq/longq (submitted mediumq resources 64GB/36h); no C4 submission (held).",
        "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
    },
    {
        "case_id": "case4",
        "base_config": "case4_v15.json",
        "config_name": "case4_v16.json",
        "donor_deck": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_disc4l0_donor_v21/PK_C4_DISC4L0_D0.inp",
        "donor_sha": "7e247d4a556aabd1fb3551344b6f299015d024e55e4763eb16e14c7da698e808",
        "title": "C4 V21DISC4L0 annuli-only donor (no geometric notch; 7 thin hole annuli; no disc/hotspot)",
        "out_dir": "P2_case4_singlejob_v21disc4l0_annuli_entryq",
        "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0.pbs",
        "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_MANIFEST.json",
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_annuli_entryq",
        "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0",
        "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0",
        "campaign_id": "AUTODRV_V1_CASE4_V21DISC4L0",
        "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V21DISC4L0",
        "purpose": "C4 frozen v2.3.0/V21 generalized step-0 annuli-only disc-donor single-job run (owner decision Option1: no geometric notch/slit in seven-hole base mesh -> no disc, no hotspot/prior-solution centre; thin annuli r+0.5*l0 at all 7 holes only; 9847 elems; annulus 2458; max sqrt-area h/l0=0.408379; 7/7 holes untouched; first tip-disc created by damage trigger at initiation); only donor deck changed; V21 cycle physics/gates/healing/snap unchanged; C4 mediumq 64GB/36h; submitted with owner-approved Cases1-3.",
        "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
    },
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def prepare_config(spec):
    base = json.loads((CFG_DIR / spec["base_config"]).read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    donor_p = REPO / spec["donor_deck"]
    if not donor_p.is_file():
        raise SystemExit(f"missing donor deck: {donor_p}")
    got_sha = sha256_file(donor_p)
    if got_sha != spec["donor_sha"]:
        raise SystemExit(f"{spec['case_id']}: donor sha mismatch {got_sha} != {spec['donor_sha']}")
    cfg["title"] = spec["title"]
    cfg["coarse_donor"]["deck_rel"] = spec["donor_deck"]
    old_note = (cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"] = (old_note + " | " if old_note else "") + (
        "V21DISC4L0: framework step-0 disc-only donor (R=4*l0 at notch/initial tip, h<=l0/2 inside disc, "
        "Case2 thin hole annulus only, no path band); approved visually via "
        + APPROVAL_ID + " (APPROVE Cases1-3, HOLD Case4); donor deck sha256=" + got_sha.upper()
        + "; cycle V21 parameters/gates/healing/snap unchanged."
    )
    out_cfg = CFG_DIR / spec["config_name"]
    out_cfg.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    # verify only allowed paths differ from base
    diffs = []
    def walk(a, b, path=""):
        if type(a) is not type(b):
            diffs.append(path); return
        if isinstance(a, dict):
            for k in sorted(set(a) | set(b)):
                if k not in a or k not in b:
                    diffs.append(path + "." + k); continue
                walk(a[k], b[k], path + "." + k)
        elif isinstance(a, list):
            if a != b:
                diffs.append(path)
        elif a != b:
            diffs.append(path)
    walk(base, cfg)
    allowed = {"title", "upgrade_note", "coarse_donor.deck_rel"}
    extra = [d for d in diffs if d.lstrip(".") not in allowed]
    if extra:
        raise SystemExit(f"{spec['case_id']}: unexpected config diffs {extra}")
    return sha256_file(out_cfg)


def main():
    results = []
    for spec in SPECS:
        cfg_sha = prepare_config(spec)
        built = stageb.build_one(spec)
        built["config_name"] = spec["config_name"]
        built["config_sha256"] = cfg_sha.upper()
        built["donor_deck"] = spec["donor_deck"]
        built["donor_sha256"] = spec["donor_sha"].upper()
        built["packaged_manifest_path"] = f"models/pandey_kumar_mode1/336_autonomous_driver_v1/{spec['out_dir']}/{spec['manifest_name']}"
        results.append(built)
        print(json.dumps(built, indent=2, sort_keys=True), flush=True)
    out = HERE / "DISC4L0_V21_PACKAGE_BUILD_20261222.json"
    out.write_text(json.dumps({
        "schema": "DISC4L0_V21_PACKAGE_BUILD_V1",
        "approval_handoff": APPROVAL_ID,
        "scope": "Cases 1,2,3 only; Case4 HOLD not submitted",
        "packages": results,
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
