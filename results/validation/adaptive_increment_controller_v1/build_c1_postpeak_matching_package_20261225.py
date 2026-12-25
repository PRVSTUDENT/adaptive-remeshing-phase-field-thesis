#!/usr/bin/env python3
"""Build C1 V21DISC4L0 post-peak matching package (checkpoint c11, early intervention half advance at max_d>=0.20, strict rollback)."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

CFG_DIR = HERE / "autonomous_driver_configs"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _prepare_c1() -> Path:
    cfg = copy.deepcopy(json.loads((CFG_DIR / "case1_v16.json").read_text(encoding="utf-8")))
    cfg["title"] = "C1 V21DISC4L0 POST-PEAK MATCHING: checkpoint resume c11, early intervention half advance at max_d>=0.20, strict rollback"
    cyc = cfg["cycle"]
    cyc["max_cycles"] = 120
    cyc["iteration_cap"] = 270
    cyc["wall_budget_sec"] = 122400.0
    cyc["rollback"] = {
        "policy": "half_advance",
        "halve_on_step1_hold_breach": True,
        "resume_after_terminal_snap": False,
        "restart_last_accepted_on_resume": False,
        "allow_config_change_on_snap_resume": True,
        "allow_config_change_on_resume": True,
        "resume_from_accepted_cycle": 11,
    }
    cyc["early_intervention"] = {
        "enabled": True,
        "max_d_threshold": 0.20,
        "advance_scale": 0.5,
    }
    cyc["snap_exception"] = {
        "enabled": False,
        "rf2_below_pct_of_peak": 40,
        "require_healing_zero": True,
        "max_abs_e_fr_hold_jump_pct": 10,
        "require_falling_rf2": True,
        "disclose": True,
    }
    cyc["rf_tail_extension"] = {
        "enabled": True,
        "target_rf2_fraction_of_peak": 0.0005,
        "u2_advance_mm": 3.75e-05,
        "step2_num_increments": 100,
        "step2_settle_frac": 0.45,
        "notes": "Continue past canonical 5% severance at the same half advance (3.75e-5 mm) toward <=0.05% peak; canonical severance gate 0.05 unchanged.",
    }
    cfg["v18_postpeak_note"] = (
        "25 Dec 2026: owner-directed Case1 post-peak matching investigation on the unchanged "
        "V21DISC4L0 disc donor (R=4*l0 at notch/initial tip; no radius/geometry change). "
        "Checkpoint-resume from accepted cycle11 (u2=0.005775mm, RF2=0.750846kN, donor max_d=0.6164; "
        "peak c12 u2=0.00585 RF2=0.753083kN), before the peak. Early intervention trigger "
        "max_d>=0.20 halves the next advance 7.5e-5->3.75e-5mm from the resume onward. "
        "Stricter rollback: snap_exception disabled (no snap acceptance); hold-gate 5%, "
        "severance 5% peak, healing zero, and all prior gates unchanged. No gate weakening."
    )
    out = CFG_DIR / "case1_v18.json"
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out


SPEC = {
    "case_id": "case1",
    "config_name": "case1_v18.json",
    "out_dir": "P0_case1_singlejob_v21disc4l0_postpeak_entryq",
    "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_POSTPEAK.pbs",
    "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_POSTPEAK_MANIFEST.json",
    "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_POSTPEAK",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq",
    "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_POSTPEAK",
    "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_POSTPEAK",
    "campaign_id": "AUTODRV_V1_CASE1_V21DISC4L0_POSTPEAK",
    "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V21DISC4L0_POSTPEAK",
    "purpose": (
        "C1 V21DISC4L0 POST-PEAK MATCHING: formal checkpoint-resume from accepted cycle11 "
        "(before peak) on same disc donor; early_intervention trigger max_d>=0.20 halves advance "
        "7.5e-5->3.75e-5mm; stricter rollback (snap_exception disabled, halve /2,/4,/8 max3); "
        "tail extension target 0.05% peak at same half advance; max_cycles 120; gates unchanged; "
        "compare RF-u area/terminal/energy residual vs fixed 0.793233kN."
    ),
    "walltime": "36:00:00",
    "walltime_hours": 36,
    "memory_gb": 64,
}


def main() -> None:
    tmp_cfg = _prepare_c1()
    # sanity: config validates with the real driver validator
    sys.path.insert(0, str(HERE))
    import autonomous_driver_v1 as core  # noqa: E402
    core.load_case_config(path=tmp_cfg)
    csha = sha256_file(tmp_cfg)
    built = stageb.build_one(SPEC)
    built.update({
        "config_name": SPEC["config_name"],
        "config_sha256": csha,
        "donor_deck": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_disc4l0_donor_v21/PK_C1_DISC4L0_D0.inp",
        "donor_sha256": sha256_file(REPO / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_disc4l0_donor_v21/PK_C1_DISC4L0_D0.inp"),
        "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"],
        "contract_id": SPEC["contract_id"],
        "campaign_id": SPEC["campaign_id"],
        "operation_id": SPEC["operation_id"],
        "job_name": SPEC["job_name"],
        "run_dir": SPEC["run_dir"],
        "pbs_name": SPEC["pbs_name"],
        "bundle_name": SPEC["bundle_name"],
        "manifest_name": SPEC["manifest_name"],
        "walltime_hours": SPEC["walltime_hours"],
        "memory_gb": SPEC["memory_gb"],
    })
    out_path = HERE / "C1_V21DISC4L0_POSTPEAK_PACKAGE_BUILD_20261225.json"
    out_path.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
