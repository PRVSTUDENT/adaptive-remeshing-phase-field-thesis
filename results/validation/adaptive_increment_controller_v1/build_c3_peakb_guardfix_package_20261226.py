#!/usr/bin/env python3
"""Build Case 3 Variant B guard-corrected longq continuation config + package (offline)."""
from __future__ import annotations
import copy, hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402
import autonomous_driver_v1 as core  # noqa: E402
CFG_DIR = HERE / "autonomous_driver_configs"
OUT = HERE / "C3_V21DISC6L0_PEAKB_GUARDFIX_R2_CONTINUATION_PREP_20261226.json"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def prepare_config():
    base = json.loads((CFG_DIR / "case3_v16.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    cfg["title"] = (
        "C3 V21DISC6L0 PEAKB guard-corrected longq continuation from accepted c4: coarse-ahead-only "
        "rejection enlarges damage-derived path-ahead refinement band and retries unchanged advance; "
        "damage-outside-refined retains halving; disc R=6*l0; interval 0.0125 mm; Step-2 max 0.0015625 mm"
    )
    cfg["variant"] = "B_fewer_transfers_disc6l0_guardfix_continuation"
    cyc = cfg["cycle"]
    rb = cyc.get("rollback") or {}
    rb["resume_from_accepted_cycle"] = 4
    rb["allow_config_change_on_resume"] = True
    rb["allow_config_change_on_snap_resume"] = True
    rb["restart_last_accepted_on_resume"] = False
    rb["resume_after_terminal_snap"] = True
    cyc["rollback"] = rb
    cyc.pop("peak_diagnostic_stop", None)
    cyc["max_cycles"] = 80
    cyc["iteration_cap"] = 100
    cyc["wall_budget_sec"] = 590400.0
    cg = cfg["coverage_guard"]
    cg["coarse_ahead_policy"] = "enlarge_path_ahead_retry"
    cg["max_coarse_ahead_enlargements"] = 3
    cg["coarse_ahead_enlarge_step_l0"] = 4.0
    cg["notes"] = (
        "Guard-corrected continuation: post-cycle generic coverage audit preserves full physics/refinement. "
        "Coarse-ahead-only rejection (h>l0/2 element within 4*l0 ahead of tip, no damage-outside-refined/secondary "
        "hotspot reason) returns prior accepted donor, keeps remesh interval unchanged, increments coverage_enlarge_level "
        "and retries with enlarged damage-derived path-ahead refinement band/eval radius by 4*l0 per level until "
        "guard-zone h<=l0/2; max 3 enlargements. Damage outside refined elements or secondary hotspot outside refined "
        "retains remesh-interval advance halving (max 8). Hold gate 5%, healing 0, severance 5% peak and snap policy unchanged."
    )
    cfg["v17_change_note"] = (
        "26 Dec 2026: guard-corrected longq continuation from accepted Variant B cycle 4 "
        "(u2=0.068255951 mm, RF2=4.4731033 kN, 10,755 elems; peak retained 4.8718279 kN solver / 4.7555836 kN endpoint). "
        "No physics/geometry/material/UEL/disc R=6*l0/remesh interval 0.0125 mm/Step-2 max increment 0.0015625 mm change; "
        "hold gate 5%, healing zero, severance 5% peak and snap policy unchanged. Removed peak-diagnostic stop; raised "
        "max_cycles 40->80, iteration_cap 80->100, wall budget to 590400 s (PBS 168h longq) for full-fracture continuation; "
        "added generic coarse-ahead enlargement retry (max 3) while retaining halving for damage outside refined elements."
    )
    cfg["note"] = (
        "26 Dec 2026 Case3 Variant B guard-corrected continuation from accepted c4: same V21DISC6L0 donor R=6*l0=1.71 mm, "
        "same generic R=6*l0 hotspot/tip discs, geometry/holes/BC/material/UEL, refinement h<=l0/2, fewer-transfer interval "
        "0.0125 mm, Step-2 max 0.0015625 mm, hold gate 5%, healing 0, snap policy and severance 5% peak; generic coarse-ahead "
        "guard correction (enlarge damage-derived path-ahead refinement band and retry unchanged advance; halving retained "
        "for damage outside refined elements); max_cycles 80 / iteration_cap 100 / wall budget 590400 s for 168h longq "
        "complete-fracture continuation; no peak-diagnostic stop; no hard-coded crack path."
    )
    # Verify preserved values
    for path, expected in [
        (("coarse_donor", "deck_rel"), base["coarse_donor"]["deck_rel"]),
        (("cycle", "refinement", "multi_hotspot", "disc_radius_l0_mult"), 6.0),
        (("cycle", "u2_advance_mm"), 0.0125),
        (("cycle", "step2_max_u2_increment_mm"), 0.0015625),
        (("cycle", "hold_gate_pct"), 5.0),
        (("cycle", "severance", "rf2_fraction_of_peak"), 0.05),
        (("cycle", "refinement", "red_green", "allowed_max_level"), base["cycle"]["refinement"]["red_green"]["allowed_max_level"]),
    ]:
        cur = cfg
        for k in path:
            cur = cur[k]
        assert cur == expected, (path, cur, expected)
    assert cfg["cycle"]["snap_exception"] == base["cycle"]["snap_exception"]
    assert cfg["cycle"]["documented_snap_accept"] == base["cycle"]["documented_snap_accept"]
    assert cfg["coverage_guard"]["max_coverage_halvings"] == 8
    assert cfg["coverage_guard"]["ahead_h_guard_l0"] == 4.0
    core.validate_case_config(cfg)
    p = CFG_DIR / "case3_v17.json"
    p.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    # exact diff vs v16
    diff = {}
    def walk(a, b, prefix=""):
        if isinstance(a, dict) and isinstance(b, dict):
            for k in sorted(set(a) | set(b)):
                q = f"{prefix}.{k}" if prefix else k
                if k not in a: diff[q] = {"added": b[k]}
                elif k not in b: diff[q] = {"removed": a[k]}
                elif a[k] != b[k]: walk(a[k], b[k], q)
        else:
            diff[prefix] = {"from": a, "to": b}
    walk(base, cfg)
    return p, diff


def main():
    cp, diff = prepare_config()
    cfg = core.load_case_config(path=cp)
    spec = {
        "case_id": "case3", "config_name": "case3_v17.json",
        "out_dir": "P3_case3_singlejob_v21disc6l0_peakb_guardfix_r2_lq64_entryq",
        "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R2.pbs",
        "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R2_MANIFEST.json",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R2",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq",
        "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R2",
        "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R2",
        "campaign_id": "AUTODRV_V1_CASE3_V21DISC6L0_PEAKB_FIX_LQ64_R2",
        "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC6L0_PEAKB_FIX_LQ64_R2",
        "purpose": (
            "C3 Variant B guard-corrected longq continuation from accepted cycle 4 (u2=0.068255951 mm, RF2=4.4731033 kN, "
            "10,755 elems) to complete fracture RF2<=5% peak. Preserves R=6*l0 donor/hotspot discs, fewer-transfer interval "
            "0.0125 mm, Step-2 max increment 0.0015625 mm, physics/UEL, hold gate +-5%, healing zero, snap policy and 5% "
            "severance. Generic coarse-ahead enlargement retry (max 3) with advance halving retained for damage outside refined; "
            "peak diagnostic stop removed; max_cycles 80 / iteration_cap 100; PBS longq routing via entryq 1 CPU 64GB 168h."
        ),
        "walltime": "168:00:00", "walltime_hours": 168, "memory_gb": 64,
    }
    built = stageb.build_one(spec)
    manifest_path = REPO / "models/pandey_kumar_mode1/336_autonomous_driver_v1" / spec["out_dir"] / spec["manifest_name"]
    pbs_path = manifest_path.parent / spec["pbs_name"]
    bundle_path = manifest_path.parent / spec["bundle_name"]
    prep = {
        "schema": "C3_V21DISC6L0_PEAKB_GUARDFIX_R2_PREP_V1", "date": "2026-12-26",
        "status": "PREPARED_NOT_SUBMITTED", "job_name": spec["job_name"],
        "correction_note": "R2 corrected resume terminal-frame provenance: previous job 1431554 failed before solving because legacy accepted c4 row donor cutoff_inc=13 was used instead of actual terminal Step-2 inc=8; driver now stores terminal_step/inc and resume prefers terminal fields, matching checkpoint donor state_loader, or last rf_u_increments.csv row.",
        "run_dir": spec["run_dir"], "pbs_name": spec["pbs_name"], "bundle_name": spec["bundle_name"],
        "manifest_name": spec["manifest_name"], "packaged_manifest_path": str(manifest_path.relative_to(REPO)).replace("\\", "/"),
        "config_path": "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v17.json",
        "config_sha256": sha(cp), "manifest_sha256": built["manifest_sha256"],
        "pbs_sha256": built["pbs_sha256"], "bundle_sha256": built["bundle_sha256"],
        "command_sha256": built["command_sha256"], "notif_sha256": built["notif_sha256"],
        "pool": {"ncpus": 1, "memory_gb": 64, "walltime_hours": 168, "queue_routing": "entryq -> longq expected"},
        "config_diff_vs_case3_v16": diff,
        "preserved_checks": {
            "disc_radius_l0_mult": 6.0, "u2_advance_mm": 0.0125, "step2_max_u2_increment_mm": 0.0015625,
            "hold_gate_pct": 5.0, "severance_rf2_fraction_of_peak": 0.05,
            "snap_exception_unchanged": True, "documented_snap_accept_unchanged": True,
            "coarse_donor_deck": cfg["coarse_donor"]["deck_rel"],
            "uel_rel": cfg["coarse_donor"]["uel_rel"],
            "max_coverage_halvings": 8, "ahead_h_guard_l0": 4.0,
            "coarse_ahead_policy": "enlarge_path_ahead_retry", "max_coarse_ahead_enlargements": 3,
            "coarse_ahead_enlarge_step_l0": 4.0,
        },
        "resume": {"from_accepted_cycle": 4, "u2_mm": 0.068255951, "rf2_kN": 4.4731033, "elems": 10755,
                   "prior_peak_solver_kN": 4.8718279, "prior_peak_endpoint_kN": 4.7555836,
                   "prior_source_job_id": "1431549.mmaster02"},
        "pbs_submitted": False,
    }
    OUT.write_text(json.dumps(prep, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"config": str(cp), "prep": str(OUT), "built": built, "diff": diff}, indent=2))


if __name__ == "__main__":
    main()
