#!/usr/bin/env python3
"""Build C3 V21DISC4L0 R5: checkpoint-resume cycle51 with allowed_max_level=6, max_refinement_iterations=6, max_cycles=100."""
import copy, hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

CFG_DIR = HERE / "autonomous_driver_configs"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


SPEC = {
    "case_id": "case3",
    "config_name": "case3_v14.json",
    "out_dir": "P3_case3_singlejob_v21disc4l0_r5_mediumq64_entryq",
    "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R5_MQ64.pbs",
    "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R5_MQ64_MANIFEST.json",
    "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R5_MQ64",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21disc4l0_mediumq64_entryq",
    "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R5_MQ64",
    "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R5_MQ64",
    "campaign_id": "AUTODRV_V1_CASE3_V21DISC4L0_R5_MQ64",
    "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC4L0_R5_MQ64",
    "purpose": (
        "C3 V21DISC4L0_R5 continuation after R4 1431324 FAILED Exit1 during cycle52 prep with "
        "DONOR_H_GUARD_UNSATISFIED (h_max=0.2528 > 0.1425 at 53.46,52.34, iterations_used=4, cap=4). "
        "Offline cycle51 reproduction confirmed cap=4 (h_max=0.2580) and cap=5 (h_max=0.1557) fail "
        "while allowed_max_level=6, max_refinement_iterations=6 passes DONOR_H_GUARD unchanged. "
        "Checkpoint-resume from accepted cycle51 (u2=0.21200596, RF2=1.6847944kN=41.5673% peak, 33566 elems), "
        "max_cycles=100, iteration_cap=120, mediumq 64GB/36h; all gates/disc/donor/UEL unchanged."
    ),
    "walltime": "36:00:00",
    "walltime_hours": 36,
    "memory_gb": 64,
}


def prepare_config() -> Path:
    cfg = copy.deepcopy(json.loads((CFG_DIR / "case3_v13.json").read_text(encoding="utf-8")))
    cfg["title"] = "C3 V21DISC4L0_R5 checkpoint-resume cycle51 allowed_max_level6 max_cycles100"
    rg = cfg["cycle"]["refinement"]["red_green"]
    rg["allowed_max_level"] = 6
    rg["max_refinement_iterations"] = 6
    rg["notes"] = (
        "R5 fix: allowed_max_level 4->6 and max_refinement_iterations 5->6 after R4 1431324 "
        "cycle52 hit DONOR_H_GUARD_UNSATISFIED (h_max=0.2528 > 0.1425, cap=4) right of central hole "
        "in coarse background Q4 region; offline cycle51 test confirmed lvl=4/5 fail, lvl=6 passes "
        "h<=l0/2=0.1425 unchanged."
    )
    cfg["cycle"]["max_cycles"] = 100
    cfg["cycle"]["iteration_cap"] = 120
    rb = cfg["cycle"].setdefault("rollback", {})
    rb["resume_from_accepted_cycle"] = 51
    rb["restart_last_accepted_on_resume"] = False
    rb["allow_config_change_on_resume"] = True
    rb["allow_config_change_on_snap_resume"] = True
    old = (cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"] = (old + " | " if old else "") + (
        "V21DISC4L0_R5: resume accepted cycle51 (u2=0.21200596, RF2=1.6847944kN=41.5673% peak, 33566 elems); "
        "allowed_max_level=6, max_refinement_iterations=6, max_cycles=100, iteration_cap=120; "
        "no gate weakening, no hard-coded crack path, mediumq 64GB/36h."
    )
    cfg["v14_change_note"] = "24 Dec 2026: R5 resume accepted cycle51, allowed_max_level=6/max_ref_iter=6, max_cycles=100."
    out = CFG_DIR / SPEC["config_name"]
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out


def main() -> None:
    cp = prepare_config()
    csha = sha256_file(cp)
    built = stageb.build_one(SPEC)
    donor = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_disc4l0_donor_v21/PK_C3_DISC4L0_D0.inp"
    built.update({
        "config_name": SPEC["config_name"],
        "config_sha256": csha,
        "donor_deck": donor,
        "donor_sha256": sha256_file(REPO / donor),
        "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"],
        "contract_id": SPEC["contract_id"],
        "campaign_id": SPEC["campaign_id"],
        "operation_id": SPEC["operation_id"],
        "job_name": SPEC["job_name"],
        "run_dir": SPEC["run_dir"],
        "pbs_name": SPEC["pbs_name"],
        "bundle_name": SPEC["bundle_name"],
        "manifest_name": SPEC["manifest_name"],
    })
    out = HERE / "C3_V21DISC4L0_R5_PACKAGE_BUILD_20261224.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
