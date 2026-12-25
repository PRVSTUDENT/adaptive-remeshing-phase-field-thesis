#!/usr/bin/env python3
"""Build C1 V21DISC4L0 DIAG2 fewer-transfer package: checkpoint c11, fixed 1.5e-4 mm remesh interval,
max Step-2 prescribed displacement increment <=1.875e-5 mm, original snap-exception restored."""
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
import autonomous_driver_v1 as core  # noqa: E402

CFG_DIR = HERE / "autonomous_driver_configs"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _prepare_c1() -> Path:
    cfg = copy.deepcopy(json.loads((CFG_DIR / "case1_v16.json").read_text(encoding="utf-8")))
    cfg["title"] = "C1 V21DISC4L0 DIAG2 FEWER-TRANSFER: checkpoint c11, fixed remesh interval 1.50e-4 mm, Step-2 max increment <=1.875e-5 mm, original snap-exception"
    cyc = cfg["cycle"]
    cyc["u2_advance_mm"] = 1.50e-4
    cyc["step2_num_increments"] = 8
    cyc["step2_settle_frac"] = 0.4
    cyc["cosine_ramp_points"] = 25
    cyc["step2_max_u2_increment_mm"] = 1.875e-5
    cyc["max_cycles"] = 80
    cyc["iteration_cap"] = 180
    cyc["wall_budget_sec"] = 122400.0
    cyc["early_intervention"] = {"enabled": False, "max_d_threshold": 0.20, "advance_scale": 0.5}
    late = cyc.get("late_stage") or {}
    late["enabled"] = False
    cyc["late_stage"] = late
    cyc["rollback"] = {
        "policy": "half_advance",
        "halve_on_step1_hold_breach": True,
        "resume_after_terminal_snap": False,
        "restart_last_accepted_on_resume": False,
        "allow_config_change_on_snap_resume": True,
        "allow_config_change_on_resume": True,
        "resume_from_accepted_cycle": 11,
    }
    cyc["snap_exception"] = {
        "enabled": True,
        "rf2_below_pct_of_peak": 40,
        "require_healing_zero": True,
        "max_abs_e_fr_hold_jump_pct": 10,
        "require_falling_rf2": True,
        "disclose": True,
    }
    cyc["rf_tail_extension"] = {
        "enabled": True,
        "target_rf2_fraction_of_peak": 0.0005,
        "u2_advance_mm": 1.50e-4,
        "step2_num_increments": 8,
        "step2_settle_frac": 0.4,
        "notes": "After canonical 5% severance, continue at the same 1.50e-4 mm remesh interval with the same Step-2 max-increment bound toward <=0.05% peak; canonical severance fraction 0.05 unchanged.",
    }
    cfg["v19_diag2_note"] = (
        "25 Dec 2026: owner-directed Case1 DIAG2 fewer-transfer diagnostic on the unchanged "
        "V21DISC4L0 disc donor (R=4*l0; no radius/geometry/BC/material/UEL/refinement change). "
        "Formal checkpoint-resume from accepted cycle 11 (u2=0.005775, RF2=0.750846, max_d=0.616436). "
        "Remesh/state-transfer interval fixed at Delta_u2_remesh=1.50e-4 mm (2x original 7.5e-5, "
        "4x previous 3.75e-5 diagnostic); early_intervention and late_stage advance overrides disabled; "
        "within each mesh, Step-2 maximum prescribed displacement increment <=1.875e-5 mm enforced "
        "generically from the actual tabular cosine amplitude (base 8 increments -> effective 21, "
        "bound 1.8647e-5 mm <= 1.875e-5 mm; every 1.50e-4 interval contains 21 solver increments >=8). "
        "Record RF2-u2 at every solver increment via generic rf_u_increments.csv. "
        "Original Case1 snap-exception policy restored (enabled, rf2<40% peak, healing 0, |E_fr|<=10%, "
        "RF2 falling); hold gate 5%, healing zero, canonical severance 5% peak unchanged; no gate weakening."
    )
    out = CFG_DIR / "case1_v19.json"
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out


SPEC = {
    "case_id": "case1",
    "config_name": "case1_v19.json",
    "out_dir": "P0_case1_singlejob_v21disc4l0_diag2_fewer_transfer_entryq",
    "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2.pbs",
    "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2_MANIFEST.json",
    "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq",
    "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_DIAG2",
    "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2",
    "campaign_id": "AUTODRV_V1_CASE1_V21DISC4L0_DIAG2",
    "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V21DISC4L0_DIAG2",
    "purpose": (
        "C1 V21DISC4L0 DIAG2 FEWER-TRANSFER diagnostic: formal checkpoint-resume from accepted "
        "cycle11 (u2 0.005775); fixed remesh/state-transfer interval 1.50e-4 mm; generic Step-2 "
        "max prescribed increment 1.875e-5 mm (effective 21 increments per mesh); per-increment "
        "RF2-u2 recording; original snap-exception restored; hold 5%, healing 0, severance 5% "
        "unchanged; mediumq 64GB 36h; compare fewer transfers vs fixed/original/half-advance."
    ),
    "walltime": "36:00:00",
    "walltime_hours": 36,
    "memory_gb": 64,
}


def main() -> None:
    cfg_path = _prepare_c1()
    loaded = core.load_case_config(path=cfg_path)
    csha = sha256_file(cfg_path)
    built = stageb.build_one(SPEC)
    built.update({
        "config_name": SPEC["config_name"],
        "config_sha256": csha,
        "donor_deck": loaded["coarse_donor"]["deck_rel"],
        "donor_sha256": sha256_file(REPO / loaded["coarse_donor"]["deck_rel"]),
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
    out_path = HERE / "C1_V21DISC4L0_DIAG2_PACKAGE_BUILD_20261225.json"
    out_path.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
