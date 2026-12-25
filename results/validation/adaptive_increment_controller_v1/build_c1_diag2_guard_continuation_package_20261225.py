#!/usr/bin/env python3
"""Build C1 DIAG2 GUARD continuation package: resume accepted c16, generic coverage guard,
preserve c11-c16 peak evidence, interval 1.50e-4 mm, Step-2 max increment 1.875e-5 mm."""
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


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


SPEC = {
    "case_id": "case1",
    "config_name": "case1_v20.json",
    "out_dir": "P0_case1_singlejob_v21disc4l0_diag2_guard_entryq",
    "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2_GUARD.pbs",
    "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2_GUARD_MANIFEST.json",
    "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2_GUARD",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq",
    "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_DIAG2_GUARD",
    "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2_GUARD",
    "campaign_id": "AUTODRV_V1_CASE1_V21DISC4L0_DIAG2_GUARD",
    "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V21DISC4L0_DIAG2_GUARD",
    "purpose": (
        "C1 V21DISC4L0 DIAG2 GUARD continuation: checkpoint-resume accepted diagnostic cycle16 "
        "(u2=0.006525, RF2=0.70139545, 6393 elems; last audited state with no damage outside refined elements), "
        "preserve diagnostic peak 0.77496236 kN at u2=0.00606908; nominal remesh interval 1.50e-4 mm; "
        "Step-2 max prescribed increment 1.875e-5 mm; generic post-cycle coverage guard audits damage "
        "d>=0.15 outside h<=l0/2 elements, secondary hotspot outside refined region, tip within 2*l0 of "
        "coarse/refined boundary, and any coarse element h>l0/2 within 4*l0 ahead of tip; reject coverage, "
        "return previous accepted state, halve only remesh interval and continue; gates/snap policy/physics "
        "unchanged; continue to complete fracture RF2<=5% peak and deep tail if reached; mediumq 64GB/36h."
    ),
    "walltime": "36:00:00",
    "walltime_hours": 36,
    "memory_gb": 64,
}


def prepare_config() -> Path:
    cfg = copy.deepcopy(json.loads((CFG_DIR / "case1_v19.json").read_text(encoding="utf-8")))
    cfg["title"] = (
        "C1 V21DISC4L0 DIAG2 GUARD continuation: resume accepted c16; interval 1.50e-4 mm; "
        "Step-2 max increment 1.875e-5 mm; generic post-cycle coverage guard"
    )
    cfg["variant"] = "C1_DIAG2_GUARD_CONTINUATION_FROM_C16"
    cyc = cfg["cycle"]
    rb = cyc.get("rollback") or {}
    rb["resume_from_accepted_cycle"] = 16
    rb["allow_config_change_on_resume"] = True
    rb["allow_config_change_on_snap_resume"] = True
    rb["restart_last_accepted_on_resume"] = False
    cyc["rollback"] = rb
    cyc.pop("peak_diagnostic_stop", None)
    cfg["coverage_guard"] = {
        "enabled": True,
        "damage_threshold": 0.15,
        "refined_h_over_l0": 0.5,
        "hotspot_damage_threshold": 0.30,
        "hotspot_min_nodes": 1,
        "tip_margin_l0": 2.0,
        "ahead_h_guard_l0": 4.0,
        "max_coverage_halvings": 10,
        "notes": (
            "Generic post-cycle guard: reject cycle for coverage and halve only remesh interval when "
            "(1) new damage d>=0.15 develops outside elements h<=l0/2, (2) separated secondary d>=0.30 hotspot "
            "develops outside refined region, (3) tip is within 2*l0 of coarse/refined element boundary, or "
            "(4) any element centroid within 4*l0 ahead of tip has h>l0/2. Returns to previous accepted donor."
        ),
    }
    cfg["note"] = (
        "25 Dec 2026 Case 1 DIAG2 guard continuation. Formal checkpoint resume from accepted diagnostic cycle16 "
        "(u2=0.006525, RF2=0.70139545 kN, 6393 elems; kept history c1-c16, preserving peak evidence at c13 "
        "solver increment 0.77496236 kN at u2=0.00606908). Unchanged Case 1 V21DISC4L0 donor R=4*l0, geometry, "
        "BCs, material, UEL, refinement rule, hold gate +-5%, healing 0, severity RF2<=5% peak, original "
        "snap-exception and documented-snap policy, max Step-2 increment 1.875e-5 mm. Added generic coverage guard "
        "with reject/rollback/half-remesh-interval; nominal interval 1.50e-4 mm; no hard-coded crack path."
    )
    out = CFG_DIR / SPEC["config_name"]
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out


def main() -> None:
    cp = prepare_config()
    cfg = core.load_case_config(path=cp)
    cfg14 = json.loads((CFG_DIR / "case1_v19.json").read_text(encoding="utf-8"))
    built = stageb.build_one(SPEC)
    donor = cfg["coarse_donor"]["deck_rel"]
    built.update({
        "config_name": SPEC["config_name"],
        "config_sha256": sha(cp),
        "donor_deck": donor,
        "donor_sha256": sha(REPO / donor),
        "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"],
        "contract_id": SPEC["contract_id"],
        "campaign_id": SPEC["campaign_id"],
        "operation_id": SPEC["operation_id"],
        "job_name": SPEC["job_name"],
        "run_dir": SPEC["run_dir"],
        "pbs_name": SPEC["pbs_name"],
        "bundle_name": SPEC["bundle_name"],
        "manifest_name": SPEC["manifest_name"],
        "resume_from_accepted_cycle": 16,
        "u2_advance_mm": float(cfg["cycle"]["u2_advance_mm"]),
        "step2_max_u2_increment_mm": float(cfg["cycle"]["step2_max_u2_increment_mm"]),
        "coverage_guard": cfg["coverage_guard"],
        "walltime_hours": 36,
        "memory_gb": 64,
    })
    out = HERE / "C1_V21DISC4L0_DIAG2_GUARD_PACKAGE_BUILD_20261225.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
