#!/usr/bin/env python3
"""Replay R3_CASE1_STATE_SNAPSHOTS.json to close R4-01, R4-02 & R4-06 without new donor ramps or receiver transactions."""
from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any, Dict

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import adaptive_increment_controller as aic  # noqa: E402
import offline_solver_harness as osh  # noqa: E402


def deserialize_committed_state(
    blob: Dict[str, Any],
    *,
    cum_incs: int | None = None,
    cum_iters: int | None = None,
    cum_cuts: int | None = None,
) -> aic.CommittedState:
    m = blob["mesh"]
    mesh = aic.MeshModel(
        nodes={int(k): (float(v[0]), float(v[1])) for k, v in m["nodes"].items()},
        quads={int(k): [int(x) for x in v] for k, v in m["quads"].items()},
        tris={int(k): [int(x) for x in v] for k, v in m["tris"].items()},
        n_top=set(int(x) for x in m["n_top"]),
        n_bottom=set(int(x) for x in m["n_bottom"]),
        n_pin=set(int(x) for x in m["n_pin"]),
        elem_levels={int(k): int(v) for k, v in m.get("elem_levels", {}).items()},
        parent_map={int(k): (int(v[0]), str(v[1]), int(v[2])) for k, v in m.get("parent_map", {}).items()},
        hanging_ties=[
            (int(t[0]), int(t[1]), int(t[2]), tuple(int(d) for d in t[3]))
            for t in m.get("hanging_ties", [])
        ],
        slit_y=m.get("slit_y"),
        slit_a0=m.get("slit_a0"),
    )
    gp_h: Dict[tuple[int, int], float] = {}
    for k, v in blob["gp_h"].items():
        e_s, g_s = str(k).split(".", 1)
        gp_h[(int(e_s), int(g_s))] = float(v)
    return aic.CommittedState(
        ext_step=int(blob["ext_step"]),
        remesh_cycle=int(blob["remesh_cycle"]),
        u_ext_mm=float(blob["u_ext_mm"]),
        u_disp={int(k): (float(v[0]), float(v[1])) for k, v in blob["u_disp"].items()},
        d_node={int(k): float(v) for k, v in blob["d_node"].items()},
        d_elem={int(k): float(v) for k, v in blob["d_elem"].items()},
        gp_h=gp_h,
        d_lb={int(k): float(v) for k, v in blob["d_lb"].items()},
        d_ub={int(k): float(v) for k, v in blob["d_ub"].items()},
        rf2_kN=float(blob["rf2_kN"]),
        rf2_top_kN=float(blob["rf2_top_kN"]),
        rf2_bot_kN=float(blob["rf2_bot_kN"]),
        e_elastic_kNmm=float(blob["e_elastic_kNmm"]),
        e_fracture_kNmm=float(blob["e_fracture_kNmm"]),
        mesh=mesh,
        cumulative_internal_incs=int(blob.get("cumulative_internal_incs", cum_incs or 0)),
        cumulative_internal_iters=int(blob.get("cumulative_internal_iters", cum_iters or 0)),
        cumulative_internal_cutbacks=int(blob.get("cumulative_internal_cutbacks", cum_cuts or 0)),
    )


def run_replay() -> Dict[str, Any]:
    snap_path = THIS_DIR / "R3_CASE1_STATE_SNAPSHOTS.json"
    snaps = json.loads(snap_path.read_text(encoding="utf-8"))
    r3_diag = json.loads((THIS_DIR / "R3_CASE1_FOCUSED_DIAGNOSTIC.json").read_text(encoding="utf-8"))
    acc_hist = r3_diag["strict_qualified_ramp"]["accepted_history"]
    donor_incs = sum(int(h["metrics"]["internal_increments"]) for h in acc_hist)
    donor_iters = sum(int(h["metrics"]["internal_iters"]) for h in acc_hist)
    donor_cuts = sum(int(h["metrics"]["internal_cutbacks"]) for h in acc_hist)

    donor = deserialize_committed_state(
        snaps["donor_state"], cum_incs=donor_incs, cum_iters=donor_iters, cum_cuts=donor_cuts
    )
    transferred = deserialize_committed_state(
        snaps["transferred_state"], cum_incs=donor_incs, cum_iters=donor_iters, cum_cuts=donor_cuts
    )
    rejected_reeq = deserialize_committed_state(snaps["reeq_attempt_state"])

    # Verify exact SHA-256 fingerprint reconstruction from deserialized state fields
    fp_checks = {
        "donor_state": {
            "expected_sha256": snaps["donor_state"]["state_sha256"],
            "recomputed_sha256": donor.fingerprint(),
            "match": donor.fingerprint() == snaps["donor_state"]["state_sha256"],
        },
        "transferred_state": {
            "expected_sha256": snaps["transferred_state"]["state_sha256"],
            "recomputed_sha256": transferred.fingerprint(),
            "match": transferred.fingerprint() == snaps["transferred_state"]["state_sha256"],
        },
        "reeq_attempt_state": {
            "expected_sha256": snaps["reeq_attempt_state"]["state_sha256"],
            "recomputed_sha256": rejected_reeq.fingerprint(),
            "match": rejected_reeq.fingerprint() == snaps["reeq_attempt_state"]["state_sha256"],
        },
    }
    assert all(v["match"] for v in fp_checks.values()), fp_checks

    solver = osh.RealStaggeredCase1Backend(stag_tol=1.0e-4, max_stag_per_inc=80, max_internal_cutbacks=3)
    eq_donor = osh.verify_state_coupled_equilibrium(donor, solver, trial_obstacle_lb=donor.d_lb)
    eq_transferred = osh.verify_state_coupled_equilibrium(transferred, solver, trial_obstacle_lb=transferred.d_lb)
    eq_rejected = osh.verify_state_coupled_equilibrium(rejected_reeq, solver, trial_obstacle_lb=transferred.d_lb)

    # Full parent-child attribution + transferred scalar separation + 3-stage mechanism isolation (R4-01, R4-02, R4-06)
    attr = osh.diagnose_fix13_receiver_history_and_stiffness(donor, transferred, solver)
    assert attr["subdivided_parents_count"] == 43, f"Expected 43 subdivided parents, got {attr['subdivided_parents_count']}"
    assert attr["subdivided_children_count"] == 172, f"Expected 172 Q4 children, got {attr['subdivided_children_count']}"
    assert len(attr["top_5_parent_child_stiffness_shifts"]) == 5

    # Compare reeq scalar energy/force changes consistently against BOTH donor and evaluated transferred state
    sep = attr["transferred_energy_separation"]
    el_rej = float(eq_rejected["e_elastic_kNmm"])
    fr_rej = float(eq_rejected["e_fracture_kNmm"])
    rf_rej = float(eq_rejected["rf2_top_kN"])
    continuity_comparison = {
        "vs_donor_committed": {
            "force_pct": (rf_rej - float(donor.rf2_kN)) / float(donor.rf2_kN) * 100.0,
            "e_el_pct": (el_rej - sep["inherited_donor_e_elastic_kNmm"]) / sep["inherited_donor_e_elastic_kNmm"] * 100.0,
            "e_fr_pct": (fr_rej - sep["inherited_donor_e_fracture_kNmm"]) / sep["inherited_donor_e_fracture_kNmm"] * 100.0,
        },
        "vs_evaluated_transferred": {
            "force_pct": (rf_rej - float(eq_transferred["rf2_top_kN"])) / float(eq_transferred["rf2_top_kN"]) * 100.0,
            "e_el_pct": (el_rej - sep["evaluated_transferred_e_elastic_kNmm"]) / sep["evaluated_transferred_e_elastic_kNmm"] * 100.0,
            "e_fr_pct": (fr_rej - sep["evaluated_transferred_e_fracture_kNmm"]) / sep["evaluated_transferred_e_fracture_kNmm"] * 100.0,
        },
    }

    report = {
        "schema": "METHOD_C_R4_SNAPSHOT_ATTRIBUTION_REPLAY_V1",
        "source_snapshots_file": "results/validation/adaptive_increment_controller_v1/R3_CASE1_STATE_SNAPSHOTS.json",
        "new_full_donor_ramps": 0,
        "new_receiver_transactions": 0,
        "fingerprint_reconstruction": fp_checks,
        "replayed_coupled_audits": {
            "donor": eq_donor,
            "pre_reeq_transferred": eq_transferred,
            "rejected_reeq_attempt": eq_rejected,
        },
        "r4_01_stiffness_attribution": {
            "subdivided_parents_count": attr["subdivided_parents_count"],
            "subdivided_children_count": attr["subdivided_children_count"],
            "top_5_parent_child_stiffness_shifts": attr["top_5_parent_child_stiffness_shifts"],
            "all_43_parent_child_stiffness_shifts": attr["all_parent_child_stiffness_shifts"],
        },
        "r4_02_transferred_scalar_separation": {
            "transferred_energy_separation": sep,
            "reeq_continuity_comparison": continuity_comparison,
        },
        "r4_06_mechanism_isolation": attr["mechanism_isolation"],
        "fixed_damage_mechanical_solve": attr["fixed_damage_mechanical_solve"],
    }
    out_p = THIS_DIR / "R4_CASE1_SNAPSHOT_ATTRIBUTION_REPLAY.json"
    out_p.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = run_replay()
    print(json.dumps({
        "fingerprints_ok": all(v["match"] for v in rep["fingerprint_reconstruction"].values()),
        "subdivided_parents_count": rep["r4_01_stiffness_attribution"]["subdivided_parents_count"],
        "subdivided_children_count": rep["r4_01_stiffness_attribution"]["subdivided_children_count"],
        "top_shift_parent": rep["r4_01_stiffness_attribution"]["top_5_parent_child_stiffness_shifts"][0],
        "r4_02_separation": rep["r4_02_transferred_scalar_separation"]["transferred_energy_separation"],
        "r4_06_mechanism_isolation_summary": {
            "stage1": rep["r4_06_mechanism_isolation"]["stage1_history_sampling_and_interpolation_shortfall"],
            "stage2": rep["r4_06_mechanism_isolation"]["stage2_parent_child_centroid_stiffness_heterogeneity"],
            "stage3_counts_and_max": {
                k: v for k, v in rep["r4_06_mechanism_isolation"]["stage3_fixed_d_strain_redistribution"].items()
                if k != "top_5_fixed_d_shortfall_gps"
            },
        },
    }, indent=2))
