#!/usr/bin/env python3
"""Build Case 3 peak-diagnostic Variant A (R=4*l0) and Variant B (R=6*l0) configs and packages.

Both fresh runs use:
- nominal remesh/state-transfer interval 2 x 0.00625 = 0.0125 mm
- generic Step-2 max prescribed increment = 0.0125/8 = 0.0015625 mm (>=8 solver increments)
- generic post-cycle coverage guard (damage outside h<=l0/2, secondary hotspot, tip <2*l0 coarse boundary)
  rejecting/halving the remesh interval and retrying from previous accepted state
- peak diagnostic stop at RF2<=80% peak or u2>=0.090 mm, preserving checkpoints
- early_intervention/late_stage advance overrides disabled; snap-exception policy, gates, physics unchanged.
Variant B package is built but not submitted until author visual approval of donor previews.
"""
from __future__ import annotations

import argparse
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
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


VARIANTS = [
    {
        "variant": "A",
        "config_name": "case3_v15.json",
        "disc_radius_l0": 4.0,
        "donor_deck": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_disc4l0_donor_v21/PK_C3_DISC4L0_D0.inp",
        "out_dir": "P3_case3_singlejob_v21disc4l0_peaka_mediumq64_entryq",
        "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_PEAKA_MQ64.pbs",
        "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_PEAKA_MQ64_MANIFEST.json",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_PEAKA_MQ64",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc4l0_peaka_mediumq64_entryq",
        "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC4L0_PEAKA",
        "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_PEAKA",
        "campaign_id": "AUTODRV_V1_CASE3_V21DISC4L0_PEAKA",
        "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC4L0_PEAKA",
        "purpose": (
            "C3 peak diagnostic Variant A (fewer transfers, same disc R=4*l0): fresh from initial coarse/disc mesh; "
            "nominal remesh interval 0.0125 mm; Step-2 max increment 0.0015625 mm; generic post-cycle coverage guard "
            "reject/halve/remesh; stop RF2<=80% peak or u2>=0.090 mm; gates/snap policy/physics unchanged; mediumq 64GB/36h."
        ),
    },
    {
        "variant": "B",
        "config_name": "case3_v16.json",
        "disc_radius_l0": 6.0,
        "donor_deck": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_disc6l0_donor_v21/PK_C3_DISC6L0_D0.inp",
        "out_dir": "P3_case3_singlejob_v21disc6l0_peakb_mediumq64_entryq",
        "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_MQ64.pbs",
        "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_MQ64_MANIFEST.json",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_MQ64",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq",
        "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB",
        "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB",
        "campaign_id": "AUTODRV_V1_CASE3_V21DISC6L0_PEAKB",
        "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC6L0_PEAKB",
        "purpose": (
            "C3 peak diagnostic Variant B (fewer transfers, larger disc R=6*l0): identical to Variant A except the generic "
            "disc-radius parameter is R=6*l0 consistently for the initial notch-tip donor disc and subsequent damage-triggered "
            "tip/hotspot discs; fresh from initial coarse/disc6l0 donor; nominal remesh interval 0.0125 mm; Step-2 max "
            "increment 0.0015625 mm; generic post-cycle coverage guard; stop RF2<=80% peak or u2>=0.090 mm; gates/snap "
            "policy/physics unchanged; mediumq 64GB/36h. NOT SUBMITTED until author visual approval of donor previews."
        ),
    },
]


def prepare_config(v: dict) -> Path:
    cfg = copy.deepcopy(json.loads((CFG_DIR / "case3_v14.json").read_text(encoding="utf-8")))
    variant = v["variant"]
    rl0 = float(v["disc_radius_l0"])
    cfg["title"] = f"C3 V21DISC{rl0:g}L0 PEAK{ ('A' if rl0 == 4 else 'B') } diagnostic: nominal 0.0125mm remesh, Step-2 max 0.0015625mm, coverage guard"
    cfg["variant"] = f"{variant}_fewer_transfers_disc{rl0:g}l0"
    cfg["coarse_donor"]["deck_rel"] = v["donor_deck"]
    cyc = cfg["cycle"]
    cyc["u2_advance_mm"] = 0.0125
    cyc["step2_num_increments"] = 8
    cyc["step2_max_u2_increment_mm"] = 0.0125 / 8.0
    cyc["max_cycles"] = 40
    cyc["iteration_cap"] = 80
    cyc["wall_budget_sec"] = 122400.0
    early = cyc.get("early_intervention") or {}
    early["enabled"] = False
    cyc["early_intervention"] = early
    late = cyc.get("late_stage") or {}
    late["enabled"] = False
    cyc["late_stage"] = late
    rb = cyc.get("rollback") or {}
    rb.pop("resume_from_accepted_cycle", None)
    rb["allow_config_change_on_resume"] = True
    rb["allow_config_change_on_snap_resume"] = True
    rb["restart_last_accepted_on_resume"] = False
    cyc["rollback"] = rb
    cyc["peak_diagnostic_stop"] = {
        "enabled": True,
        "rf2_fraction_of_peak": 0.80,
        "u2_limit_mm": 0.090,
        "notes": "Stop the peak diagnostic after RF2 falls to <=80% of accepted peak or u2 reaches 0.090 mm, whichever first; terminal checkpoint preserved for continuation of the better variant.",
    }
    # Apply the same generic disc-radius parameter consistently to subsequent
    # damage-triggered tip/hotspot discs (Variant A R=4*l0, Variant B R=6*l0).
    mh = (cyc.get("refinement") or {}).get("multi_hotspot") or {}
    mh["disc_radius_l0_mult"] = rl0
    mh["notes"] = (
        f"Detect separated d>=0.30 hotspots connected on the donor mesh; each hotspot node defines a {rl0:g}*l0 "
        "refinement disc with 2*l0 guard margin and per-hotspot path-ahead guard; h<=l0/2 enforced; no future path seeded."
    )
    cyc.setdefault("refinement", {})["multi_hotspot"] = mh
    cfg["coverage_guard"] = {
        "enabled": True,
        "damage_threshold": 0.15,
        "refined_h_over_l0": 0.5,
        "hotspot_damage_threshold": 0.30,
        "hotspot_min_nodes": 1,
        "tip_margin_l0": 2.0,
        "ahead_h_guard_l0": 4.0,
        "max_coverage_halvings": 8,
        "notes": "Post-cycle generic coverage audit: reject cycle, return to previous accepted donor, halve only remesh interval, remesh earlier and continue if (a) new damage d>=0.15 develops outside elements h<=l0/2, (b) separated secondary hotspot appears (d>=0.30 components > baseline/max(1,baseline)), (c) crack tip comes within 2*l0 of coarse/refined element boundary, or (d) an element within 4*l0 ahead of the tip has h>l0/2. Does not weaken force/healing gates.",
    }
    cfg["note"] = (
        f"25 Dec 2026 Case3 peak diagnostic Variant {variant}: fresh from initial coarse/disc mesh (R={rl0:g}*l0={rl0*0.285:g} mm at notch tip 10,70); "
        f"same generic disc radius R={rl0:g}*l0 applied consistently to initial notch-tip donor disc and subsequent damage-triggered tip/hotspot discs; "
        "same geometry/holes/BC/material/UEL/refinement h<=l0/2; nominal remesh interval 2x current 0.00625=0.0125 mm; "
        "Step-2 max prescribed increment 0.0125/8=0.0015625 mm enforced generically from actual cosine amplitude; "
        "early_intervention and late_stage advance overrides disabled (only coverage-guard halving changes interval); "
        "post-cycle coverage guard enabled; stop at RF2<=80% peak or u2>=0.090 mm; snap_exception/documented_snap_accept, "
        "hold gate 5%, healing 0, severance 5% unchanged; no hard-coded crack path; mediumq 64GB/36h."
    )
    out = CFG_DIR / v["config_name"]
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default="A,B", help="Comma-separated variant labels to rebuild (default A,B)")
    args = ap.parse_args()
    wanted = {s.strip().upper() for s in args.variants.split(",") if s.strip()}
    results = []
    for v in VARIANTS:
        if v["variant"].upper() not in wanted:
            continue
        cp = prepare_config(v)
        cfg = core.load_case_config(path=cp)
        assert cfg["coarse_donor"]["deck_rel"] == v["donor_deck"]
        spec = {
            "case_id": "case3",
            "config_name": v["config_name"],
            "out_dir": v["out_dir"],
            "bundle_name": v["bundle_name"],
            "pbs_name": v["pbs_name"],
            "manifest_name": v["manifest_name"],
            "job_name": v["job_name"],
            "run_dir": v["run_dir"],
            "contract_id": v["contract_id"],
            "batch_name": v["batch_name"],
            "campaign_id": v["campaign_id"],
            "operation_id": v["operation_id"],
            "purpose": v["purpose"],
            "walltime": "36:00:00",
            "walltime_hours": 36,
            "memory_gb": 64,
        }
        built = stageb.build_one(spec)
        donor_p = REPO / v["donor_deck"]
        built.update({
            "variant": v["variant"],
            "variant_description": f"R={v['disc_radius_l0']:g}*l0",
            "config_name": v["config_name"],
            "config_sha256": sha256_file(cp),
            "donor_deck": v["donor_deck"],
            "donor_sha256": sha256_file(donor_p),
            "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + v["out_dir"] + "/" + v["manifest_name"],
            "contract_id": v["contract_id"],
            "campaign_id": v["campaign_id"],
            "operation_id": v["operation_id"],
            "job_name": v["job_name"],
            "run_dir": v["run_dir"],
            "pbs_name": v["pbs_name"],
            "bundle_name": v["bundle_name"],
            "manifest_name": v["manifest_name"],
            "walltime_hours": 36,
            "memory_gb": 64,
        })
        results.append(built)
    out = HERE / "C3_PEAK_DIAGNOSTICS_PACKAGE_BUILD_20261225.json"
    if out.exists() and wanted != {"A", "B"}:
        old = json.loads(out.read_text(encoding="utf-8"))
        by = {x.get("variant"): x for x in old.get("variants", []) if x.get("variant")}
        for x in results:
            by[x.get("variant")] = x
        results = [by[k] for k in sorted(by)]
    out.write_text(json.dumps({"schema": "C3_PEAK_DIAG_BUILD_V1", "variants": results}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"variants": results}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
