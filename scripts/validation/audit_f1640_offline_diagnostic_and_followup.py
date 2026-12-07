#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Offline diagnostic of F1640 (PBS 1426465.mmaster02) Outer-1..140 trajectory &
non-executable follow-up test definition (CP01 reduced-load donor + Node-7685
Options B/C sensitivity).

ZERO PBS submissions, ZERO solver runs, ZERO Abaqus datachecks, ZERO edits to
frozen UEL CE8D5EDC..., shared engines, package 294, or opdef registration_status.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.state_transfer.c3_int_to_c4_spatial_mapping import Mesh2D, SpatialTransferMapper
from scripts.state_transfer.driver_package146_147_pdas_continuation import FROZEN_UEL_SHA256
from scripts.state_transfer.isoparametric_gp_transfer import transfer_isoparametric_gp_history
from scripts.validation.audit_c5_c6_transfer_conservation_and_stationarity import (
    compute_uel_integrals,
    evaluate_phase_kkt_and_free_solve,
    load_checkpoint_fields,
    load_csv_damage,
    load_csv_displacements,
    parse_solution_inc,
    sha256_file,
    summarize_psi_exceedance,
)


CP01_UY_MM = 0.0018603125442191958
CP02_UY_MM = 0.0018653125442191958


def map_donor_to_c6_with_node7685_option(
    c5_mesh: Mesh2D,
    c6_mesh: Mesh2D,
    node_map: Dict[int, Dict[str, object]],
    map_stats: Dict[str, object],
    u_donor: Dict[int, Tuple[float, float]],
    d_donor: Dict[int, float],
    h_donor: Dict[Tuple[int, int], float],
    h_map: Dict[Tuple[int, int], float],
    donor_integ: Dict[str, object],
    option: str,
) -> Dict[str, object]:
    """
    Reproducible offline C5 -> C6 transfer using unmodified SpatialTransferMapper (nx=50)
    and transfer_isoparametric_gp_history, selecting Option A (min host_eid = LOWER 6437),
    Option B (max host_eid = UPPER 6551), or Option C (symmetric mean of {6437, 6551})
    strictly at unique symmetry-line tie Node 7685 (0.04025, 0.050).
    """
    u_map: Dict[int, Tuple[float, float]] = {}
    d_map: Dict[int, float] = {}
    for nid, info in node_map.items():
        conn = c5_mesh.elements[info["host_eid"]]
        w = info["weights"]
        u_map[nid] = (
            sum(w[i] * u_donor[conn[i]][0] for i in range(4)),
            sum(w[i] * u_donor[conn[i]][1] for i in range(4)),
        )
        d_map[nid] = min(1.0, max(0.0, sum(w[i] * d_donor[conn[i]] for i in range(4))))

    # Verify Node 7685 coordinates and compute exact Option A/B/C values from C5 hosts 6437 & 6551
    n7685 = 7685
    x7, y7 = c6_mesh.nodes[n7685]
    assert abs(x7 - 0.04025) < 1e-12 and abs(y7 - 0.05) < 1e-12

    def _interp_in_elem(eid: int) -> Tuple[Tuple[float, float], float]:
        conn = c5_mesh.elements[eid]
        xs = [c5_mesh.nodes[n][0] for n in conn]
        ys = [c5_mesh.nodes[n][1] for n in conn]
        xmin, xmax = min(xs), max(xs)
        ymin, ymax = min(ys), max(ys)
        xi = 2.0 * (x7 - xmin) / (xmax - xmin) - 1.0
        eta = 2.0 * (y7 - ymin) / (ymax - ymin) - 1.0
        N = []
        for n in conn:
            nx_v, ny_v = c5_mesh.nodes[n]
            sx = -1.0 if abs(nx_v - xmin) < abs(nx_v - xmax) else 1.0
            sy = -1.0 if abs(ny_v - ymin) < abs(ny_v - ymax) else 1.0
            N.append(0.25 * (1.0 + sx * xi) * (1.0 + sy * eta))
        u1 = sum(N[i] * u_donor[conn[i]][0] for i in range(4))
        u2 = sum(N[i] * u_donor[conn[i]][1] for i in range(4))
        dv = sum(N[i] * d_donor[conn[i]] for i in range(4))
        return (u1, u2), dv

    u_lower, d_lower = _interp_in_elem(6437)
    u_upper, d_upper = _interp_in_elem(6551)

    if option == "A_lower_6437":
        assert abs(d_map[n7685] - d_lower) < 1e-12
    elif option == "B_upper_6551":
        u_map[n7685] = u_upper
        d_map[n7685] = d_upper
    elif option == "C_symmetric_mean":
        u_map[n7685] = (0.5 * (u_lower[0] + u_upper[0]), 0.5 * (u_lower[1] + u_upper[1]))
        d_map[n7685] = 0.5 * (d_lower + d_upper)
    else:
        raise ValueError(f"Unknown option: {option}")

    recv_integ = compute_uel_integrals(c6_mesh, u_map, d_map, h_map)
    exc = summarize_psi_exceedance(c6_mesh, recv_integ["psi_gp"], h_map, top_n=5)
    kkt = evaluate_phase_kkt_and_free_solve(c6_mesh, d_map, h_map)

    donor_metrics = {
        "e_elas_kNmm": donor_integ["e_elas_kNmm"],
        "e_frac_kNmm": donor_integ["e_frac_kNmm"],
        "e_tot_kNmm": donor_integ["e_tot_kNmm"],
        "int_h_kN": donor_integ["int_h_kN"],
    }
    recv_metrics = {
        "e_elas_kNmm": recv_integ["e_elas_kNmm"],
        "e_frac_kNmm": recv_integ["e_frac_kNmm"],
        "e_tot_kNmm": recv_integ["e_tot_kNmm"],
        "int_h_kN": recv_integ["int_h_kN"],
    }

    return {
        "option": option,
        "node_7685_d": d_map[n7685],
        "node_7685_u_mm": list(u_map[n7685]),
        "map_stats": {
            "mapped_nodes": map_stats["mapped_nodes"],
            "rejected_nodes": map_stats["rejected_nodes"],
            "flank_violations": map_stats["flank_violations"],
        },
        "donor_uel_metrics": donor_metrics,
        "receiver_c6_t0_metrics": recv_metrics,
        "drift_vs_donor_pct": {
            "e_elas_pct": 100.0 * (recv_metrics["e_elas_kNmm"] - donor_metrics["e_elas_kNmm"]) / donor_metrics["e_elas_kNmm"],
            "e_frac_pct": 100.0 * (recv_metrics["e_frac_kNmm"] - donor_metrics["e_frac_kNmm"]) / donor_metrics["e_frac_kNmm"],
            "e_tot_pct": 100.0 * (recv_metrics["e_tot_kNmm"] - donor_metrics["e_tot_kNmm"]) / donor_metrics["e_tot_kNmm"],
            "int_h_pct": 100.0 * (recv_metrics["int_h_kN"] - donor_metrics["int_h_kN"]) / donor_metrics["int_h_kN"],
        },
        "t0_psi_vs_h0": {
            "psi_max_kN_per_mm2": max(recv_integ["psi_gp"].values()),
            "max_psi_minus_h0_kN_per_mm2": exc["max_excess_MPa"],
            "psi_exceeding_h0_gp_count": exc["exceed_count"],
            "total_gps": exc["total_gps"],
            "exceeding_pct": exc["exceed_pct"],
        },
        "t0_phase_kkt_and_free_solve": {
            "pdas_free_nodes": kkt["pdas_free_count"],
            "pdas_active_nodes": kkt["pdas_active_count"],
            "exact_free_solve_max_abs_dd": kkt["exact_free_solve_max_abs_dd"],
            "kkt_dual_residual_max": kkt["kkt_dual_error_kNmm"],
        },
    }


def analyze_1426465_trajectory(raw_extract: Dict[str, object]) -> Dict[str, object]:
    traj = raw_extract["trajectory"]
    cp02_rf2 = 0.17944329015383154
    cp02_etot = 0.0002255006134401627

    def _first(pred):
        for r in traj:
            if pred(r):
                return {
                    "outer": r["outer"],
                    "stage": r["stage"],
                    "rf2_mech_kN": r["rf2_mech_kN"],
                    "rf2_drift_pct": r["rf2_mech_drift_vs_cp02_pct"],
                    "e_el_kNmm": r["e_el_phase_kNmm"],
                    "e_frac_kNmm": r["e_frac_phase_kNmm"],
                    "e_tot_kNmm": r["e_tot_phase_kNmm"],
                    "e_tot_drift_pct": r["e_tot_phase_drift_vs_cp02_pct"],
                    "d_max": r["d_max"],
                    "delta_d": r["delta_d"],
                    "delta_u_relaxed": r["delta_u_relaxed"],
                    "delta_h": r["delta_h"],
                    "pdas_free_count": r["pdas_free_count"],
                }
        return None

    milestones = {
        "outer_1_initial": _first(lambda r: r["outer"] == 1),
        "min_delta_u_and_delta_h": min([r for r in traj if r["delta_u_relaxed"] is not None], key=lambda r: r["delta_u_relaxed"]),
        "min_delta_d": min([r for r in traj if r["delta_d"] is not None], key=lambda r: r["delta_d"]),
        "rf2_leaves_2pct_band": _first(lambda r: abs(r["rf2_mech_drift_vs_cp02_pct"]) > 2.0),
        "d_max_exceeds_085": _first(lambda r: r["d_max"] > 0.85),
        "d_ge_090_nucleates": _first(lambda r: r["crack_front"]["d_ge_90"]["count"] > 0),
        "d_max_exceeds_095": _first(lambda r: r["d_max"] > 0.95),
        "rf2_falls_below_016_kN": _first(lambda r: r["rf2_mech_kN"] < 0.16),
        "rf2_falls_below_013_kN": _first(lambda r: r["rf2_mech_kN"] < 0.13),
        "stage2_switch": _first(lambda r: r["stage"] == 2),
        "e_tot_leaves_2pct_band": _first(lambda r: abs(r["e_tot_phase_drift_vs_cp02_pct"]) > 2.0),
        "outer_140_final": _first(lambda r: r["outer"] == 140),
    }

    # Slim down min_delta_u and min_delta_d dicts
    for mk in ("min_delta_u_and_delta_h", "min_delta_d"):
        r = milestones[mk]
        milestones[mk] = {
            "outer": r["outer"],
            "stage": r["stage"],
            "rf2_mech_kN": r["rf2_mech_kN"],
            "rf2_drift_pct": r["rf2_mech_drift_vs_cp02_pct"],
            "e_tot_kNmm": r["e_tot_phase_kNmm"],
            "e_tot_drift_pct": r["e_tot_phase_drift_vs_cp02_pct"],
            "d_max": r["d_max"],
            "delta_d": r["delta_d"],
            "delta_u_relaxed": r["delta_u_relaxed"],
            "delta_h": r["delta_h"],
            "pdas_free_count": r["pdas_free_count"],
        }

    # Regime breakdown: Plateau (Outer 1..35), Initiation/Nucleation (Outer 36..65), Steady Crack Propagation (Outer 66..140)
    def _regime_summary(o_start: int, o_end: int) -> Dict[str, object]:
        sub = [r for r in traj if o_start <= r["outer"] <= o_end]
        r0, r1 = sub[0], sub[-1]
        d_rf2 = r1["rf2_mech_kN"] - r0["rf2_mech_kN"]
        d_eel = r1["e_el_phase_kNmm"] - r0["e_el_phase_kNmm"]
        d_efr = r1["e_frac_phase_kNmm"] - r0["e_frac_phase_kNmm"]
        d_etot = r1["e_tot_phase_kNmm"] - r0["e_tot_phase_kNmm"]
        ratio = (-d_eel / d_efr) if abs(d_efr) > 1e-18 else None
        return {
            "outer_range": [o_start, o_end],
            "rf2_start_end_kN": [r0["rf2_mech_kN"], r1["rf2_mech_kN"]],
            "delta_rf2_kN": d_rf2,
            "delta_e_el_kNmm": d_eel,
            "delta_e_frac_kNmm": d_efr,
            "delta_e_tot_kNmm": d_etot,
            "elastic_release_to_fracture_cost_ratio_minus_dEel_over_dEfrac": ratio,
            "d_max_start_end": [r0["d_max"], r1["d_max"]],
            "pdas_free_start_end": [r0["pdas_free_count"], r1["pdas_free_count"]],
        }

    # Estimate C6 equilibrium load capacity implications from secant stiffness & Griffith release ratio
    reg_plateau = _regime_summary(1, 35)
    reg_nuc = _regime_summary(36, 65)
    reg_prop = _regime_summary(66, 140)

    # Check iterate-to-iterate downward d excursions (GAP-F1640-EXEC-02)
    worst_dprev = min(traj, key=lambda r: r["min_d_minus_dprev"])
    transient_raw = [
        {
            "outer": r["outer"],
            "raw_healing_min": r["raw_healing_min"],
            "raw_healing_violations": int(r["raw_healing_violations"]),
        }
        for r in traj
        if r["raw_healing_min"] < -1.0e-6 or int(r["raw_healing_violations"]) > 0
    ]

    # Exact secant stiffness at Outer 1 vs Outer 140
    k_sec_cp02 = cp02_rf2 / CP02_UY_MM
    k_sec_o1 = traj[0]["rf2_mech_kN"] / CP02_UY_MM
    k_sec_o140 = traj[-1]["rf2_mech_kN"] / CP02_UY_MM
    # Note on implied load capacity: because E_el drops faster than E_frac grows (-dE_el / dE_frac > 1.0)
    # throughout Outer 36..140, the available energy release rate G exceeds G_c at fixed uy = 0.00186531 mm
    # once damage localizes. In linear-elastic scaling G ~ uy^2, the observed ratio (-dE_el/dE_frac)
    # in the propagation regime (Outer 66..140) gives an order-of-magnitude upper-bound estimate of the
    # reduced displacement uy_est ~ uy_CP02 / sqrt(-dE_el / dE_frac) where G would fall to ~G_c (strictly
    # an indicative diagnostic estimate, NOT a proof of C6 equilibrium capacity!).
    prop_ratio = reg_prop["elastic_release_to_fracture_cost_ratio_minus_dEel_over_dEfrac"]
    uy_est_from_ratio = (CP02_UY_MM / math.sqrt(prop_ratio)) if (prop_ratio and prop_ratio > 1.0) else None
    rf2_est_from_ratio = (k_sec_o1 * uy_est_from_ratio) if uy_est_from_ratio else None

    return {
        "milestones": milestones,
        "regimes": {
            "regime_1_near_neutral_plateau_outer_1_35": reg_plateau,
            "regime_2_localization_onset_outer_36_65": reg_nuc,
            "regime_3_propagating_softening_outer_66_140": reg_prop,
        },
        "stiffness_and_capacity_implications": {
            "cp02_donor_uy_mm": CP02_UY_MM,
            "cp02_donor_rf2_kN": cp02_rf2,
            "cp02_secant_stiffness_kN_per_mm": k_sec_cp02,
            "c6_outer1_secant_stiffness_kN_per_mm": k_sec_o1,
            "c6_outer140_secant_stiffness_kN_per_mm": k_sec_o140,
            "outer1_stiffness_excess_vs_cp02_pct": 100.0 * (k_sec_o1 - k_sec_cp02) / k_sec_cp02,
            "propagation_regime_minus_dEel_over_dEfrac": prop_ratio,
            "indicative_reduced_uy_upper_bound_mm_from_energy_ratio": uy_est_from_ratio,
            "indicative_reduced_rf2_kN_from_energy_ratio": rf2_est_from_ratio,
            "cp01_donor_uy_mm": CP01_UY_MM,
            "cp01_load_reduction_vs_cp02_nm": (CP02_UY_MM - CP01_UY_MM) * 1.0e6,
            "cp01_load_reduction_vs_cp02_pct": 100.0 * (CP01_UY_MM - CP02_UY_MM) / CP02_UY_MM,
            "epistemic_classification_of_snap_through_hypothesis": (
                "CONSISTENT_WITH_AND_PERMITTED_BY_1426465_NOT_ESTABLISHED: "
                "The 1426465 trajectory (minimum residuals at Outers 18/21 followed by flat energy-exchange plateau Outer 1..35, "
                "then steep -dE_el/dE_frac > 1 variational descent across Outers 36..140 with clean straight-line crack growth along y=0.050 mm) "
                "is physically consistent with held uy=0.00186531 mm lying at or slightly above the C6 unstable snap-through threshold, "
                "but a single held-load run CANNOT prove that no stationary unpropagated equilibrium exists on C6 at uy=0.00186531 mm "
                "(e.g., an alternative basin or tie-break perturbation could still behave differently). "
                "Therefore the snap-through explanation remains a TESTABLE HYPOTHESIS, not an established fact."
            ),
        },
        "gap_f1640_exec_02_healing_and_iterate_analysis": {
            "strict_all_140_raw_healing_gate_passed": False,
            "outer_140_final_d_minus_d0_passed": True,
            "transient_raw_undershoots_below_minus_1e6": transient_raw,
            "worst_outer_to_outer_d_decrease": {
                "outer": worst_dprev["outer"],
                "min_d_k_minus_d_prev": worst_dprev["min_d_minus_dprev"],
                "min_d_k_minus_d0_at_same_outer": worst_dprev["min_d_minus_d0"],
                "nodes_decreasing_gt_1e6_vs_prev": worst_dprev["n_heal_vs_prev_gt_1e6"],
            },
            "mechanistic_explanation": (
                "Within a single held-load PDAS re-equilibration step, the enforced irreversibility lower bound is d >= d_0 "
                "(the transferred donor state), NOT d_k >= d_{k-1} between unconverged staggered iterates. As the crack tip advances "
                "past Outer 68, the wake behind the advancing tip elastically unloads, so the unconstrained phase subproblem lowers "
                "damage on wake/flank nodes from their intermediate over-predicted values d_{k-1} while staying strictly above d_0 "
                "(min(d_76 - d_0) = -5.66e-9). This non-monotone iterate behavior above d_0 is expected in alternating minimization "
                "for a single fixed-load step when the crack is actively moving; however, the 14 raw phase subproblem undershoots below "
                "d_0 in Outers 27-29 and 36 (worst -2.714e-6) represent genuine strict-gate failures before PDAS projection."
            ),
        },
    }


def run_diagnostic_and_followup() -> Dict[str, object]:
    c5_inp = REPO_ROOT / "models/pandey_kumar_mode1/173_c5_same_mesh_corrected_control/P173_MECHANICAL_DC.inp"
    c6_inp = REPO_ROOT / "models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1/M1_C6_CP02_HELD_LOAD_R1.inp"
    cp01_json_path = REPO_ROOT / "models/pandey_kumar_mode1/166_c5_package166_r3_c2_0_nonaccumulating_history/evidence/1419485.mmaster02/converged_checkpoint_01.json"
    cp01_summary_path = REPO_ROOT / "models/pandey_kumar_mode1/166_c5_package166_r3_c2_0_nonaccumulating_history/evidence/1419485.mmaster02/re_equilibration_summary.json"
    cp02_u_path = REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_displacements_initial.csv"
    cp02_d_path = REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_phase_field_initial.csv"
    cp02_h_path = REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/initial_conditions_solution.inc"
    raw_1426465_path = REPO_ROOT / "runs/hpc/mode1_f1640_c6_cp02_held_load_r1/evidence/1426465.mmaster02/f1640_1426465_raw_extract.json"
    snap_gz_path = REPO_ROOT / "runs/hpc/mode1_f1640_c6_cp02_held_load_r1/evidence/1426465.mmaster02/f1640_1426465_snapshots.csv.gz"
    eval_1426465_path = REPO_ROOT / "results/validation/method_c_f1640_hpc_execution_evaluation.json"
    uel_path = REPO_ROOT / "models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1/f42_mixed_uel.for"

    assert sha256_file(uel_path) == FROZEN_UEL_SHA256

    c5_mesh = Mesh2D.from_inp(c5_inp, name="C5_12996", max_physical_node=13278)
    c6_mesh = Mesh2D.from_inp(c6_inp, name="C6_15252", max_physical_node=15559)

    cp01_meta, u_cp01, d_cp01, h_cp01 = load_checkpoint_fields(cp01_json_path)
    cp01_summary = json.loads(cp01_summary_path.read_text(encoding="utf-8"))
    cp01_rf2 = float(cp01_summary["reaction_force_kN"])
    cp01_uy = float(cp01_meta["target_uy_mm"])
    cp01_kkt = evaluate_phase_kkt_and_free_solve(c5_mesh, d_cp01, h_cp01)
    c5_cp01_to_cp02_drf2 = 0.17944329015383154 - cp01_rf2
    c5_cp01_to_cp02_duy = CP02_UY_MM - cp01_uy
    c5_cp01_to_cp02_tangent_kN_per_mm = c5_cp01_to_cp02_drf2 / c5_cp01_to_cp02_duy

    u_cp02 = load_csv_displacements(cp02_u_path)
    d_cp02 = load_csv_damage(cp02_d_path)
    h_cp02 = parse_solution_inc(cp02_h_path)

    # Build shared C5->C6 nodal transfer map once and GP history transfers once per donor
    mapper = SpatialTransferMapper(c5_mesh, c6_mesh)
    node_map, map_stats, rejected_nodes = mapper.build_node_transfer_map()
    assert not rejected_nodes and len(node_map) == 15559 and node_map[7685]["host_eid"] == 6437

    def _xfer_h(h_dict: Dict[Tuple[int, int], float]) -> Dict[Tuple[int, int], float]:
        h_res = transfer_isoparametric_gp_history(
            donor_mesh={"nodes": c5_mesh.nodes, "elements": c5_mesh.elements},
            donor_history_dict=h_dict,
            receiver_mesh={
                "nodes": c6_mesh.nodes,
                "elements": c6_mesh.elements,
                "coincident_slit_pairs": [(p[0], p[1]) for p in c6_mesh.seam_pairs],
            },
            limiter_mode="convex_clamp",
            slit_y=0.050,
            slit_a0=0.040,
            bin_size=0.005,
        )
        return {(eid, g + 1): vals[g] for eid, vals in h_res["transferred_history"].items() for g in range(4)}

    h_map_cp01 = _xfer_h(h_cp01)
    h_map_cp02 = _xfer_h(h_cp02)
    donor_integ_cp01 = compute_uel_integrals(c5_mesh, u_cp01, d_cp01, h_cp01)
    donor_integ_cp02 = compute_uel_integrals(c5_mesh, u_cp02, d_cp02, h_cp02)

    # Evaluate all 3 Node-7685 tie-break options for BOTH CP01 -> C6 and CP02 -> C6!
    cp01_options = {}
    cp02_options = {}
    for opt in ("A_lower_6437", "B_upper_6551", "C_symmetric_mean"):
        cp01_options[opt] = map_donor_to_c6_with_node7685_option(
            c5_mesh, c6_mesh, node_map, map_stats, u_cp01, d_cp01, h_cp01, h_map_cp01, donor_integ_cp01, opt
        )
        cp02_options[opt] = map_donor_to_c6_with_node7685_option(
            c5_mesh, c6_mesh, node_map, map_stats, u_cp02, d_cp02, h_cp02, h_map_cp02, donor_integ_cp02, opt
        )

    raw_1426465 = json.loads(raw_1426465_path.read_text(encoding="utf-8"))
    diag_1426465 = analyze_1426465_trajectory(raw_1426465)

    pinned_sources = {
        "c5_mesh_p173_inp": {"path": "models/pandey_kumar_mode1/173_c5_same_mesh_corrected_control/P173_MECHANICAL_DC.inp", "sha256": sha256_file(c5_inp)},
        "c6_mesh_f1640_inp": {"path": "models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1/M1_C6_CP02_HELD_LOAD_R1.inp", "sha256": sha256_file(c6_inp)},
        "cp01_donor_checkpoint_json": {"path": "models/pandey_kumar_mode1/166_c5_package166_r3_c2_0_nonaccumulating_history/evidence/1419485.mmaster02/converged_checkpoint_01.json", "sha256": sha256_file(cp01_json_path)},
        "cp01_donor_summary_json": {"path": "models/pandey_kumar_mode1/166_c5_package166_r3_c2_0_nonaccumulating_history/evidence/1419485.mmaster02/re_equilibration_summary.json", "sha256": sha256_file(cp01_summary_path)},
        "cp02_donor_u_csv": {"path": "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_displacements_initial.csv", "sha256": sha256_file(cp02_u_path)},
        "cp02_donor_d_csv": {"path": "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_phase_field_initial.csv", "sha256": sha256_file(cp02_d_path)},
        "cp02_donor_h_inc": {"path": "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/initial_conditions_solution.inc", "sha256": sha256_file(cp02_h_path)},
        "f1640_1426465_raw_extract_json": {"path": "runs/hpc/mode1_f1640_c6_cp02_held_load_r1/evidence/1426465.mmaster02/f1640_1426465_raw_extract.json", "sha256": sha256_file(raw_1426465_path)},
        "f1640_1426465_snapshots_csv_gz": {"path": "runs/hpc/mode1_f1640_c6_cp02_held_load_r1/evidence/1426465.mmaster02/f1640_1426465_snapshots.csv.gz", "sha256": sha256_file(snap_gz_path)},
        "f1640_1426465_evaluation_json": {"path": "results/validation/method_c_f1640_hpc_execution_evaluation.json", "sha256": sha256_file(eval_1426465_path)},
        "frozen_uel": {"path": "models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1/f42_mixed_uel.for", "sha256": sha256_file(uel_path)},
    }

    ind_drop_pct = abs(100.0 * (diag_1426465["stiffness_and_capacity_implications"]["indicative_reduced_uy_upper_bound_mm_from_energy_ratio"] - CP02_UY_MM) / CP02_UY_MM)
    cp01_dmax = max(d_cp01.values())
    out_obj = {
        "schema": 1,
        "task_id": "METHOD-C-F1640-OFFLINE-DIAGNOSTIC-AND-FOLLOWUP-20261207",
        "operation": "method_c_c5_c6_f1640_offline_diagnostic_and_followup_definition",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "scope_and_non_executable_status": {
            "offline_diagnostic_and_non_executable_definition_only": True,
            "executable_package_created": False,
            "pbs_submissions": 0,
            "solver_runs": 0,
            "datachecks_executed": 0,
            "frozen_uel_modified": False,
            "shared_engines_modified": False,
            "opdef_registration_status_modified": False,
            "dispatcher_receipts_fabricated": 0,
        },
        "pinned_sources": pinned_sources,
        "donor_cp01_baseline_verified": {
            "job_id": "1419485.mmaster02",
            "checkpoint": "CP01 (P166-R3 Step 1 converged, ALREADY post-peak softening vs C4 donor 0.184117 kN)",
            "uy_mm": cp01_uy,
            "rf2_kN": cp01_rf2,
            "c4_predecessor_rf2_kN": float(cp01_summary["donor_reference_force_kN"]),
            "summary_e_el_kNmm": float(cp01_summary["elastic_energy_kNmm"]),
            "summary_e_frac_kNmm": float(cp01_summary["fracture_energy_kNmm"]),
            "summary_e_tot_kNmm": float(cp01_summary["total_energy_kNmm"]),
            "d_max": max(d_cp01.values()),
            "d_min": min(d_cp01.values()),
            "c5_uel_metrics": cp01_options["A_lower_6437"]["donor_uel_metrics"],
            "c5_pdas_free_nodes": cp01_kkt["pdas_free_count"],
            "c5_kkt_dual_residual_max": cp01_kkt["kkt_dual_error_kNmm"],
            "c5_cp01_to_cp02_softening_regime_verified": {
                "delta_uy_mm": c5_cp01_to_cp02_duy,
                "delta_rf2_kN": c5_cp01_to_cp02_drf2,
                "delta_rf2_pct": 100.0 * c5_cp01_to_cp02_drf2 / cp01_rf2,
                "tangent_stiffness_dRF2_duy_kN_per_mm": c5_cp01_to_cp02_tangent_kN_per_mm,
                "post_peak_softening_confirmed_on_c5": c5_cp01_to_cp02_tangent_kN_per_mm < 0.0,
            },
        },
        "diagnostic_1426465_onset_and_regimes": diag_1426465,
        "offline_t0_transfer_matrix_c5_to_c6": {
            "cp01_1419485_to_c6": cp01_options,
            "cp02_1419499_to_c6": cp02_options,
        },
        "gap_remediations_included": {
            "GAP-F1640-EXEC-01": {
                "status": "CLOSED_COMMITTED_SNAPSHOTS_GZ",
                "committed_path": "runs/hpc/mode1_f1640_c6_cp02_held_load_r1/evidence/1426465.mmaster02/f1640_1426465_snapshots.csv.gz",
                "sha256": pinned_sources["f1640_1426465_snapshots_csv_gz"]["sha256"],
                "note": "audit_f1640_hpc_results.py now supports .csv.gz directly so all 3 figures + evaluation JSON + report are 100% regenerable from the commit alone.",
            },
            "GAP-F1640-EXEC-02": {
                "status": "DOCUMENTED_WITH_STRICT_GATE_DISCIPLINE",
                "note": "Strict all-140 raw healing gate FAIL (14 transient undershoots in Outers 27-29, 36 down to -2.714e-6) is always reported alongside Outer-140 PASS (-7.987e-10) and intermediate d_k - d_{k-1} analysis (-4.082e-3 at Outer 76 above d_0).",
            },
            "GAP-F1640-EXEC-04": {
                "status": "INCLUDED_IN_FOLLOWUP_DECK_SPEC",
                "note": "All proposed follow-up subproblem decks explicitly add *ELEMENT OUTPUT, ELSET=UMATELEM -> SDV (including SDV1/SDV14/SDV17/SDV18) so ODB-level IP irreversibility is directly verifiable.",
            },
            "donor_sha256_mapping_clarification": {
                "sha256": pinned_sources["cp02_donor_h_inc"]["sha256"],
                "committed_path": pinned_sources["cp02_donor_h_inc"]["path"],
                "note": "Explicitly maps CP02 history donor SHA 0C9D7DF0... to its committed repository file.",
            },
            "GAP-F1640-10": {
                "status": "OPEN_GOVERNANCE_GAP_PRESERVED",
                "note": "No second PBS job is proposed for execution until Muse reviews this definition AND GAP-F1640-10 (review_dispatcher --check-review vs unsigned UI bridge) is either repaired or explicitly decided by the user.",
            },
        },
        "proposed_non_executable_followup_candidates": {
            "primary_candidate_F1641_CP01_OptionA": {
                "candidate_id": "F1641_C6_CP01_HELD_LOAD_OPT_A",
                "status": "NON_EXECUTABLE_DEFINITION_ONLY_PENDING_REVIEW",
                "scientific_question": f"Does reducing the held displacement by 5 nm (-0.268%) to strictly stationary donor CP01 (1419485, uy=0.0018603125442191958 mm, RF2={cp01_rf2:.6f} kN, d_max={cp01_dmax:.4f} vs CP02 RF2=0.179443 kN / d_max=0.6910; note BOTH CP01 and CP02 are already on the C5 post-peak softening branch, dRF2/du_y = {c5_cp01_to_cp02_tangent_kN_per_mm:.2f} kN/mm) stabilize C5->C6 held-load re-equilibration under the exact same Option A mapping and solver controls as 1426465?",
                "donor": "CP01 (1419485.mmaster02, uy=0.0018603125442191958 mm, 0.0 nm advance, 0 C5 free nodes)",
                "node_7685_rule": "Option A (min host_eid -> LOWER 6437, identical to 1426465 so ONLY donor load/state changes)",
                "offline_t0_prediction": {
                    "e_tot_drift_pct": cp01_options["A_lower_6437"]["drift_vs_donor_pct"]["e_tot_pct"],
                    "int_h_drift_pct": cp01_options["A_lower_6437"]["drift_vs_donor_pct"]["int_h_pct"],
                    "psi_max_kN_per_mm2": cp01_options["A_lower_6437"]["t0_psi_vs_h0"]["psi_max_kN_per_mm2"],
                    "pdas_free_nodes": cp01_options["A_lower_6437"]["t0_phase_kkt_and_free_solve"]["pdas_free_nodes"],
                    "exact_free_solve_max_abs_dd": cp01_options["A_lower_6437"]["t0_phase_kkt_and_free_solve"]["exact_free_solve_max_abs_dd"],
                },
                "odb_output_upgrade": "Request *ELEMENT OUTPUT, ELSET=UMATELEM -> SDV on subproblem decks (closes GAP-F1640-EXEC-04).",
                "resources_if_later_authorized": {"cpus": 1, "memory_gb": 16, "walltime_hours": 8, "max_outer": 140, "anderson": False, "max_submissions": 1},
                "predeclared_thresholds": {
                    "delta_d_max": 1.0e-5,
                    "delta_u_mm_max": 1.0e-9,
                    "delta_h_kN_per_mm2_max": 1.0e-4,
                    "kkt_max": 1.0e-6,
                    "strict_all_outer_raw_healing_min": -1.0e-6,
                    "rf2_rel_pct_max_vs_cp01": 2.0,
                    "etot_rel_pct_max_vs_cp01": 2.0,
                },
                "diagnostic_risk_note": (
                    f"Offline t_0 metrics for CP01 -> C6 (Option A) still show {cp01_options['A_lower_6437']['t0_phase_kkt_and_free_solve']['pdas_free_nodes']} PDAS free nodes "
                    f"and E_tot {cp01_options['A_lower_6437']['drift_vs_donor_pct']['e_tot_pct']:+.4f}% / psi_max {cp01_options['A_lower_6437']['t0_psi_vs_h0']['psi_max_kN_per_mm2']:.2f} kN/mm^2 "
                    f"because the C5->C6 first-tied-node shift (0.0405 -> 0.04025 mm) and mesh refinement persist at CP01 (-0.268% load is much smaller "
                    f"than the ~{ind_drop_pct:.2f}% indicative energy-ratio margin estimated from 1426465 Outer 66..140, and CP01 is already post-peak on C5). "
                    "Therefore CP01 alone may still propagate if C6 snap-through lies below 0.00186031 mm — making CP01 a sharp falsifiable test of whether the 5 nm CP01->CP02 step crossed the threshold."
                ),
            },
            "secondary_candidate_F1642_CP02_OptionC": {
                "candidate_id": "F1642_C6_CP02_HELD_LOAD_OPT_C",
                "status": "NON_EXECUTABLE_DEFINITION_ONLY_PENDING_REVIEW",
                "scientific_question": "Does removing the asymmetric Option A single-host spike at Node 7685 via Option C symmetric mean {6437, 6551} (which cuts t_0 psi_max from 230.68 to 87.90 kN/mm^2 and t_0 E_tot drift from +0.837% to +0.506%) eliminate or delay the Outer-18..36 propagation onset on C6 at the exact same CP02 load as 1426465?",
                "donor": "CP02 (1419499.mmaster02, uy=0.0018653125442191958 mm, 0.0 nm advance, identical to 1426465)",
                "node_7685_rule": "Option C (symmetric mean of LOWER 6437 and UPPER 6551 at Node 7685 only; all other 15,558 nodes unchanged)",
                "offline_t0_prediction": {
                    "e_tot_drift_pct": cp02_options["C_symmetric_mean"]["drift_vs_donor_pct"]["e_tot_pct"],
                    "int_h_drift_pct": cp02_options["C_symmetric_mean"]["drift_vs_donor_pct"]["int_h_pct"],
                    "psi_max_kN_per_mm2": cp02_options["C_symmetric_mean"]["t0_psi_vs_h0"]["psi_max_kN_per_mm2"],
                    "pdas_free_nodes": cp02_options["C_symmetric_mean"]["t0_phase_kkt_and_free_solve"]["pdas_free_nodes"],
                    "exact_free_solve_max_abs_dd": cp02_options["C_symmetric_mean"]["t0_phase_kkt_and_free_solve"]["exact_free_solve_max_abs_dd"],
                },
                "odb_output_upgrade": "Request *ELEMENT OUTPUT, ELSET=UMATELEM -> SDV on subproblem decks (closes GAP-F1640-EXEC-04).",
                "resources_if_later_authorized": {"cpus": 1, "memory_gb": 16, "walltime_hours": 8, "max_outer": 140, "anderson": False, "max_submissions": 1},
                "predeclared_thresholds": {
                    "delta_d_max": 1.0e-5,
                    "delta_u_mm_max": 1.0e-9,
                    "delta_h_kN_per_mm2_max": 1.0e-4,
                    "kkt_max": 1.0e-6,
                    "strict_all_outer_raw_healing_min": -1.0e-6,
                    "rf2_rel_pct_max_vs_cp02": 2.0,
                    "etot_rel_pct_max_vs_cp02": 2.0,
                },
                "diagnostic_risk_note": (
                    "Option C cuts t_0 E_tot drift (+0.837% -> +0.506%) and psi_max (230.68 -> 87.90 kN/mm^2) substantially, "
                    "but does NOT reduce t_0 PDAS free nodes (1,302 vs 1,301) or exact free-solve max|dd| (7.552e-3 vs 7.505e-3). "
                    "Comparing F1642 directly against 1426465 isolates whether Node 7685 asymmetry triggered the instability or whether the instability is intrinsic to C6 at uy=0.00186531 mm."
                ),
            },
            "alternative_diagnostic_note_fixed_c6_monotonic_curve": (
                "If Muse prefers directly establishing the true C6 peak/snap-through load uy_peak(C6) rather than testing a single -5 nm step (CP01) or Node-7685 Option C, "
                "a clean monotonic fixed-C6 baseline curve from u_y = 0 to 0.0020 mm (or an earlier pre-peak donor well below 0.00186 mm) would directly bracket uy_peak(C6) vs uy_CP02."
            ),
        },
    }

    out_json = REPO_ROOT / "results/validation/method_c_f1640_offline_diagnostic_and_followup_definition.json"
    out_json.write_text(json.dumps(out_obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    # Write clean Markdown report
    m = diag_1426465["milestones"]
    r1 = diag_1426465["regimes"]["regime_1_near_neutral_plateau_outer_1_35"]
    r2 = diag_1426465["regimes"]["regime_2_localization_onset_outer_36_65"]
    r3 = diag_1426465["regimes"]["regime_3_propagating_softening_outer_66_140"]
    cap = diag_1426465["stiffness_and_capacity_implications"]

    def _opt_row(label: str, d: Dict[str, object]) -> str:
        return (
            f"| {label} | `{d['drift_vs_donor_pct']['e_elas_pct']:+.3f}%` | "
            f"`{d['drift_vs_donor_pct']['e_frac_pct']:+.4f}%` | "
            f"`{d['drift_vs_donor_pct']['e_tot_pct']:+.4f}%` | "
            f"`{d['drift_vs_donor_pct']['int_h_pct']:+.4f}%` | "
            f"`{d['t0_psi_vs_h0']['psi_max_kN_per_mm2']:.2f}` | "
            f"`{d['t0_psi_vs_h0']['psi_exceeding_h0_gp_count']}` | "
            f"`{d['t0_phase_kkt_and_free_solve']['pdas_free_nodes']}` | "
            f"`{d['t0_phase_kkt_and_free_solve']['exact_free_solve_max_abs_dd']:.4e}` |"
        )

    md = f"""# Method C `F1640` (`1426465.mmaster02`) Offline Diagnostic & Non-Executable Follow-Up Test Definition

- **Task ID:** `METHOD-C-F1640-OFFLINE-DIAGNOSTIC-AND-FOLLOWUP-20261207`
- **Operation:** `method_c_c5_c6_f1640_offline_diagnostic_and_followup_definition`
- **Goal ID:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`master_goal_status = OPEN`)
- **Execution Boundary:** **100% OFFLINE DIAGNOSTIC & NON-EXECUTABLE DEFINITION ONLY** (`0` PBS submissions, `0` Abaqus solver runs, `0` datachecks, `0` executable package files built, `0` edits to frozen UEL `CE8D5EDC...`, shared engines, package `294`, or opdef `registration_status`, `0` fabricated receipts; `GAP-F1640-10` preserved OPEN).

---

## 1. Quantitative Onset & Regime Diagnostic of PBS `1426465.mmaster02` (`Outer 1..140`)

Source: committed [f1640_1426465_raw_extract.json](file:///D:/Master%20thesis/Adaptive%20remeshing/runs/hpc/mode1_f1640_c6_cp02_held_load_r1/evidence/1426465.mmaster02/f1640_1426465_raw_extract.json) (`{pinned_sources['f1640_1426465_raw_extract_json']['sha256'][:16]}...`).

### 1.1 Exact Onset Milestones

| Milestone | First Outer | Stage | `RF2` [kN] (vs CP02) | `E_tot` [kN·mm] (vs CP02) | `d_max` | `Delta d` | `Delta u` [mm] | `Delta H` [kN/mm²] | Free Nodes |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Initial response | {m['outer_1_initial']['outer']} | S{m['outer_1_initial']['stage']} | {m['outer_1_initial']['rf2_mech_kN']:.6f} ({m['outer_1_initial']['rf2_drift_pct']:+.2f}%) | {m['outer_1_initial']['e_tot_kNmm']:.6e} ({m['outer_1_initial']['e_tot_drift_pct']:+.2f}%) | {m['outer_1_initial']['d_max']:.4f} | {m['outer_1_initial']['delta_d']:.3e} | n/a | n/a | {m['outer_1_initial']['pdas_free_count']} |
| Min `Delta u` & `Delta H` | {m['min_delta_u_and_delta_h']['outer']} | S{m['min_delta_u_and_delta_h']['stage']} | {m['min_delta_u_and_delta_h']['rf2_mech_kN']:.6f} ({m['min_delta_u_and_delta_h']['rf2_drift_pct']:+.2f}%) | {m['min_delta_u_and_delta_h']['e_tot_kNmm']:.6e} ({m['min_delta_u_and_delta_h']['e_tot_drift_pct']:+.2f}%) | {m['min_delta_u_and_delta_h']['d_max']:.4f} | {m['min_delta_u_and_delta_h']['delta_d']:.3e} | {m['min_delta_u_and_delta_h']['delta_u_relaxed']:.3e} | {m['min_delta_u_and_delta_h']['delta_h']:.3e} | {m['min_delta_u_and_delta_h']['pdas_free_count']} |
| Min `Delta d` | {m['min_delta_d']['outer']} | S{m['min_delta_d']['stage']} | {m['min_delta_d']['rf2_mech_kN']:.6f} ({m['min_delta_d']['rf2_drift_pct']:+.2f}%) | {m['min_delta_d']['e_tot_kNmm']:.6e} ({m['min_delta_d']['e_tot_drift_pct']:+.2f}%) | {m['min_delta_d']['d_max']:.4f} | {m['min_delta_d']['delta_d']:.3e} | {m['min_delta_d']['delta_u_relaxed']:.3e} | {m['min_delta_d']['delta_h']:.3e} | {m['min_delta_d']['pdas_free_count']} |
| `RF2` leaves `±2%` band | {m['rf2_leaves_2pct_band']['outer']} | S{m['rf2_leaves_2pct_band']['stage']} | {m['rf2_leaves_2pct_band']['rf2_mech_kN']:.6f} ({m['rf2_leaves_2pct_band']['rf2_drift_pct']:+.2f}%) | {m['rf2_leaves_2pct_band']['e_tot_kNmm']:.6e} ({m['rf2_leaves_2pct_band']['e_tot_drift_pct']:+.2f}%) | {m['rf2_leaves_2pct_band']['d_max']:.4f} | {m['rf2_leaves_2pct_band']['delta_d']:.3e} | {m['rf2_leaves_2pct_band']['delta_u_relaxed']:.3e} | {m['rf2_leaves_2pct_band']['delta_h']:.3e} | {m['rf2_leaves_2pct_band']['pdas_free_count']} |
| `d_max > 0.85` | {m['d_max_exceeds_085']['outer']} | S{m['d_max_exceeds_085']['stage']} | {m['d_max_exceeds_085']['rf2_mech_kN']:.6f} ({m['d_max_exceeds_085']['rf2_drift_pct']:+.2f}%) | {m['d_max_exceeds_085']['e_tot_kNmm']:.6e} ({m['d_max_exceeds_085']['e_tot_drift_pct']:+.2f}%) | {m['d_max_exceeds_085']['d_max']:.4f} | {m['d_max_exceeds_085']['delta_d']:.3e} | {m['d_max_exceeds_085']['delta_u_relaxed']:.3e} | {m['d_max_exceeds_085']['delta_h']:.3e} | {m['d_max_exceeds_085']['pdas_free_count']} |
| `d >= 0.90` nucleates | {m['d_ge_090_nucleates']['outer']} | S{m['d_ge_090_nucleates']['stage']} | {m['d_ge_090_nucleates']['rf2_mech_kN']:.6f} ({m['d_ge_090_nucleates']['rf2_drift_pct']:+.2f}%) | {m['d_ge_090_nucleates']['e_tot_kNmm']:.6e} ({m['d_ge_090_nucleates']['e_tot_drift_pct']:+.2f}%) | {m['d_ge_090_nucleates']['d_max']:.4f} | {m['d_ge_090_nucleates']['delta_d']:.3e} | {m['d_ge_090_nucleates']['delta_u_relaxed']:.3e} | {m['d_ge_090_nucleates']['delta_h']:.3e} | {m['d_ge_090_nucleates']['pdas_free_count']} |
| `d_max > 0.95` | {m['d_max_exceeds_095']['outer']} | S{m['d_max_exceeds_095']['stage']} | {m['d_max_exceeds_095']['rf2_mech_kN']:.6f} ({m['d_max_exceeds_095']['rf2_drift_pct']:+.2f}%) | {m['d_max_exceeds_095']['e_tot_kNmm']:.6e} ({m['d_max_exceeds_095']['e_tot_drift_pct']:+.2f}%) | {m['d_max_exceeds_095']['d_max']:.4f} | {m['d_max_exceeds_095']['delta_d']:.3e} | {m['d_max_exceeds_095']['delta_u_relaxed']:.3e} | {m['d_max_exceeds_095']['delta_h']:.3e} | {m['d_max_exceeds_095']['pdas_free_count']} |
| `RF2 < 0.16` kN | {m['rf2_falls_below_016_kN']['outer']} | S{m['rf2_falls_below_016_kN']['stage']} | {m['rf2_falls_below_016_kN']['rf2_mech_kN']:.6f} ({m['rf2_falls_below_016_kN']['rf2_drift_pct']:+.2f}%) | {m['rf2_falls_below_016_kN']['e_tot_kNmm']:.6e} ({m['rf2_falls_below_016_kN']['e_tot_drift_pct']:+.2f}%) | {m['rf2_falls_below_016_kN']['d_max']:.4f} | {m['rf2_falls_below_016_kN']['delta_d']:.3e} | {m['rf2_falls_below_016_kN']['delta_u_relaxed']:.3e} | {m['rf2_falls_below_016_kN']['delta_h']:.3e} | {m['rf2_falls_below_016_kN']['pdas_free_count']} |
| `RF2 < 0.13` kN | {m['rf2_falls_below_013_kN']['outer']} | S{m['rf2_falls_below_013_kN']['stage']} | {m['rf2_falls_below_013_kN']['rf2_mech_kN']:.6f} ({m['rf2_falls_below_013_kN']['rf2_drift_pct']:+.2f}%) | {m['rf2_falls_below_013_kN']['e_tot_kNmm']:.6e} ({m['rf2_falls_below_013_kN']['e_tot_drift_pct']:+.2f}%) | {m['rf2_falls_below_013_kN']['d_max']:.4f} | {m['rf2_falls_below_013_kN']['delta_d']:.3e} | {m['rf2_falls_below_013_kN']['delta_u_relaxed']:.3e} | {m['rf2_falls_below_013_kN']['delta_h']:.3e} | {m['rf2_falls_below_013_kN']['pdas_free_count']} |
| Stage 2 switch | {m['stage2_switch']['outer']} | S{m['stage2_switch']['stage']} | {m['stage2_switch']['rf2_mech_kN']:.6f} ({m['stage2_switch']['rf2_drift_pct']:+.2f}%) | {m['stage2_switch']['e_tot_kNmm']:.6e} ({m['stage2_switch']['e_tot_drift_pct']:+.2f}%) | {m['stage2_switch']['d_max']:.4f} | {m['stage2_switch']['delta_d']:.3e} | {m['stage2_switch']['delta_u_relaxed']:.3e} | {m['stage2_switch']['delta_h']:.3e} | {m['stage2_switch']['pdas_free_count']} |
| `E_tot` leaves `±2%` band | {m['e_tot_leaves_2pct_band']['outer']} | S{m['e_tot_leaves_2pct_band']['stage']} | {m['e_tot_leaves_2pct_band']['rf2_mech_kN']:.6f} ({m['e_tot_leaves_2pct_band']['rf2_drift_pct']:+.2f}%) | {m['e_tot_leaves_2pct_band']['e_tot_kNmm']:.6e} ({m['e_tot_leaves_2pct_band']['e_tot_drift_pct']:+.2f}%) | {m['e_tot_leaves_2pct_band']['d_max']:.4f} | {m['e_tot_leaves_2pct_band']['delta_d']:.3e} | {m['e_tot_leaves_2pct_band']['delta_u_relaxed']:.3e} | {m['e_tot_leaves_2pct_band']['delta_h']:.3e} | {m['e_tot_leaves_2pct_band']['pdas_free_count']} |
| Final state | {m['outer_140_final']['outer']} | S{m['outer_140_final']['stage']} | {m['outer_140_final']['rf2_mech_kN']:.6f} ({m['outer_140_final']['rf2_drift_pct']:+.2f}%) | {m['outer_140_final']['e_tot_kNmm']:.6e} ({m['outer_140_final']['e_tot_drift_pct']:+.2f}%) | {m['outer_140_final']['d_max']:.4f} | {m['outer_140_final']['delta_d']:.3e} | {m['outer_140_final']['delta_u_relaxed']:.3e} | {m['outer_140_final']['delta_h']:.3e} | {m['outer_140_final']['pdas_free_count']} |

### 1.2 Three-Regime Energy Exchange & Implied `C6` Equilibrium Load Capacity

| Regime (Outers) | `Delta RF2` [kN] | `Delta E_el` [kN·mm] | `Delta E_frac` [kN·mm] | `Delta E_tot` [kN·mm] | Ratio `-Delta E_el / Delta E_frac` | `d_max` range | Free nodes |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1. Near-neutral saddle plateau (`1..35`) | `{r1['delta_rf2_kN']:+.6f}` | `{r1['delta_e_el_kNmm']:+.3e}` | `{r1['delta_e_frac_kNmm']:+.3e}` | `{r1['delta_e_tot_kNmm']:+.3e}` | `{r1['elastic_release_to_fracture_cost_ratio_minus_dEel_over_dEfrac']:.4f}` | `{r1['d_max_start_end'][0]:.4f} -> {r1['d_max_start_end'][1]:.4f}` | `{r1['pdas_free_start_end'][0]} -> {r1['pdas_free_start_end'][1]}` |
| 2. Localization onset (`36..65`) | `{r2['delta_rf2_kN']:+.6f}` | `{r2['delta_e_el_kNmm']:+.3e}` | `{r2['delta_e_frac_kNmm']:+.3e}` | `{r2['delta_e_tot_kNmm']:+.3e}` | `{r2['elastic_release_to_fracture_cost_ratio_minus_dEel_over_dEfrac']:.4f}` | `{r2['d_max_start_end'][0]:.4f} -> {r2['d_max_start_end'][1]:.4f}` | `{r2['pdas_free_start_end'][0]} -> {r2['pdas_free_start_end'][1]}` |
| 3. Propagating softening (`66..140`) | `{r3['delta_rf2_kN']:+.6f}` | `{r3['delta_e_el_kNmm']:+.3e}` | `{r3['delta_e_frac_kNmm']:+.3e}` | `{r3['delta_e_tot_kNmm']:+.3e}` | `{r3['elastic_release_to_fracture_cost_ratio_minus_dEel_over_dEfrac']:.4f}` | `{r3['d_max_start_end'][0]:.4f} -> {r3['d_max_start_end'][1]:.4f}` | `{r3['pdas_free_start_end'][0]} -> {r3['pdas_free_start_end'][1]}` |

- **Critical Discovery from Committed `C5` Donor Summaries (`CP01` vs `CP02`):**
  Comparing committed `CP01` (`1419485`, `u_y = 0.00186031` mm, `RF2 = {cp01_rf2:.8f}` kN, `E_el = {float(cp01_summary['elastic_energy_kNmm']):.6e}` kN·mm, `E_frac = {float(cp01_summary['fracture_energy_kNmm']):.6e}` kN·mm) against `CP02` (`1419499`, `u_y = 0.00186531` mm, `+5 nm`, `RF2 = 0.17944329` kN, `E_el = 1.673588e-4` kN·mm, `E_frac = 5.814179e-5` kN·mm) establishes that **`CP01` AND `CP02` are ALREADY on the post-peak softening branch on `C5`**: across that `+5 nm` increment, `RF2` fell `{c5_cp01_to_cp02_drf2:+.6f}` kN (`{100.0*c5_cp01_to_cp02_drf2/cp01_rf2:+.3f}%`), giving a strongly negative tangent stiffness **`dRF2/du_y = {c5_cp01_to_cp02_tangent_kN_per_mm:.2f}` kN/mm** (and `CP01` itself had already softened `-1.82%` below its `C4` predecessor `RF2 = {float(cp01_summary['donor_reference_force_kN']):.6f}` kN). Neither `CP01` nor `CP02` is pre-peak.
- **What this implies for `C6` equilibrium load capacity (diagnostic estimate only):**
  - Across Outers `1..35`, `-Delta E_el / Delta E_frac = {r1['elastic_release_to_fracture_cost_ratio_minus_dEel_over_dEfrac']:.4f} ≈ 1.000` (`Delta E_tot = {r1['delta_e_tot_kNmm']:+.3e}` kN·mm), indicating the transferred state starts right on a nearly flat energy-exchange plateau while residuals dip to their minima at Outer 18 (`Delta u = 1.348e-6` mm, `Delta H = 0.3408` kN/mm²) and Outer 21 (`Delta d = 1.944e-3`).
  - Once localization crosses `d_max ~ 0.85–0.95` (Outers 51–60), `-Delta E_el / Delta E_frac` climbs to `{r3['elastic_release_to_fracture_cost_ratio_minus_dEel_over_dEfrac']:.4f}` across Outers `66..140`: elastic strain energy release exceeds fracture surface energy creation by `~{(r3['elastic_release_to_fracture_cost_ratio_minus_dEel_over_dEfrac']-1.0)*100:.1f}%`, driving spontaneous crack propagation along `y = 0.050` mm.
  - Using quadratic elastic scaling (`G ~ u_y^2`), `-Delta E_el / Delta E_frac = {r3['elastic_release_to_fracture_cost_ratio_minus_dEel_over_dEfrac']:.4f}` gives an **indicative** order-of-magnitude upper-bound estimate `u_y,est ~ u_y,CP02 / sqrt({r3['elastic_release_to_fracture_cost_ratio_minus_dEel_over_dEfrac']:.4f}) = {cap['indicative_reduced_uy_upper_bound_mm_from_energy_ratio']:.8f}` mm (`RF2 ~ {cap['indicative_reduced_rf2_kN_from_energy_ratio']:.5f}` kN, roughly `{(cap['indicative_reduced_uy_upper_bound_mm_from_energy_ratio']-CP02_UY_MM)/CP02_UY_MM*100:.2f}%` below `CP02`). Notice `CP01` (`0.00186031` mm) is only `-0.268%` (`-5 nm`) below `CP02`, which is much smaller than this indicative `~{(1.0 - 1.0/math.sqrt(r3['elastic_release_to_fracture_cost_ratio_minus_dEel_over_dEfrac']))*100:.1f}%` energy-ratio excess — a critical caveat for Candidate `F1641`.
- **Epistemic Status of the Snap-Through Hypothesis:**
  The `1426465` data are **consistent with and permit** the `C6` brittle snap-through hypothesis, but do **NOT establish** it: a single held-load run cannot rule out that a different tie-break perturbation (Option C) or a different basin/continuation path could admit a stationary equilibrium on `C6` at `u_y = 0.00186531` mm.
- **`GAP-F1640-EXEC-02` Strict Healing & Iterate-to-Iterate Explanation:**
  Strict all-140 raw healing **FAILED** (`14` transient node-iteration undershoots below `-1e-6` in Outers `27` [`1`, `-1.052e-6`], `28` [`4`, `-2.714e-6`], `29` [`8`, `-2.686e-6`], `36` [`1`, `-1.313e-6`]), whereas Outer 140 alone passed (`min(d_140 - d_0) = -7.987e-10`, `0` violations). Intermediate iterate-to-iterate downward adjustments (`min(d_k - d_{{k-1}}) = -4.082e-3` at Outer 76, `1,756` nodes, while `min(d_76 - d_0) = -5.660e-9`) occur on wake/flank nodes unloading behind the advancing tip because the step lower bound is `d >= d_0`, not `d_k >= d_{{k-1}}`.

---

## 2. Offline `t_0` Transfer Matrix: `CP01 -> C6` vs `CP02 -> C6` (Options A, B, C)

Donor `CP01` verified from committed [converged_checkpoint_01.json](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/166_c5_package166_r3_c2_0_nonaccumulating_history/evidence/1419485.mmaster02/converged_checkpoint_01.json) (`{pinned_sources['cp01_donor_checkpoint_json']['sha256'][:16]}...`): `u_y = 0.0018603125442191958` mm, `RF2 = {cp01_rf2:.8f}` kN, `d_max = {max(d_cp01.values()):.6f}`, `0` C5 PDAS free nodes (`kkt_dual = {cp01_kkt['kkt_dual_error_kNmm']:.3e}`).

| Donor & Node-7685 Option | `Delta E_el` | `Delta E_frac` | `Delta E_tot` | `Delta int_H` | `psi_max` [kN/mm²] | `psi > H_0` GPs | `t_0` Free Nodes | Exact Free `max abs(dd)` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
{_opt_row('CP01 (1419485) -> C6 Opt A (6437)', cp01_options['A_lower_6437'])}
{_opt_row('CP01 (1419485) -> C6 Opt B (6551)', cp01_options['B_upper_6551'])}
{_opt_row('CP01 (1419485) -> C6 Opt C (mean)', cp01_options['C_symmetric_mean'])}
{_opt_row('CP02 (1419499) -> C6 Opt A (6437) [1426465]', cp02_options['A_lower_6437'])}
{_opt_row('CP02 (1419499) -> C6 Opt B (6551)', cp02_options['B_upper_6551'])}
{_opt_row('CP02 (1419499) -> C6 Opt C (mean)', cp02_options['C_symmetric_mean'])}

---

## 3. Non-Executable Follow-Up Test Candidates (Pending Independent Review)

No package files have been built and **zero** PBS jobs are authorized here. Two cleanly isolated single-variable follow-up definitions are presented for independent Muse review (both add `*ELEMENT OUTPUT, ELSET=UMATELEM -> SDV` to subproblem decks to close `GAP-F1640-EXEC-04`, preserve frozen UEL `CE8D5EDC...`, `1` CPU / `16` GB / `8` h / `--max-outer 140` / `--no-anderson`, and predeclared thresholds with strict all-outer raw healing `>= -1e-6`):

1. **Candidate `F1641` (`CP01 -> C6`, Option A, `-5 nm` reduced held load `u_y = 0.0018603125442191958` mm):**
   - Changes **only** the stationary donor (`CP01` vs `CP02`) while keeping Option A (`LOWER 6437`) identical to `1426465`.
   - Sharp test of whether the `5 nm` step `CP01 -> CP02` crossed the `C6` snap-through boundary; risk disclosed above (`-0.268%` load reduction vs `~{ind_drop_pct:.2f}%` indicative energy-ratio excess; `CP01` is already post-peak on `C5`; `t_0` free nodes `{cp01_options['A_lower_6437']['t0_phase_kkt_and_free_solve']['pdas_free_nodes']}` vs `{cp02_options['A_lower_6437']['t0_phase_kkt_and_free_solve']['pdas_free_nodes']}`).
2. **Candidate `F1642` (`CP02 -> C6`, Option C symmetric mean at Node 7685, identical held load `u_y = 0.0018653125442191958` mm):**
   - Changes **only** the Node 7685 tie-break (`LOWER 6437 -> symmetric mean {{6437, 6551}}`), cutting `t_0` `psi_max` (`{cp02_options['A_lower_6437']['t0_psi_vs_h0']['psi_max_kN_per_mm2']:.2f} -> {cp02_options['C_symmetric_mean']['t0_psi_vs_h0']['psi_max_kN_per_mm2']:.2f}` kN/mm²) and `E_tot` drift (`+0.837% -> +0.506%`) while keeping load and donor identical to `1426465`.
   - Directly isolates whether the asymmetric Option A crack-tip perturbation triggered the Outer-18..36 runaway or whether `C6` still propagates at `u_y = 0.00186531` mm.
3. **Diagnostic Alternative (For Reviewer Decision):** If `C6`'s true equilibrium capacity `u_y,peak(C6)` lies meaningfully below both `CP02` (`0.00186531` mm) and `CP01` (`0.00186031` mm), a fixed-`C6` monotonic load-displacement sweep up to `0.0020` mm (or an earlier pre-peak donor well below `0.00186` mm) would directly measure `u_y,peak(C6)` instead of probing only a `-5 nm` window.

---

## 4. Gap & Provenance Closure Record

- **`GAP-F1640-EXEC-01` CLOSED:** Committed deterministic [f1640_1426465_snapshots.csv.gz](file:///D:/Master%20thesis/Adaptive%20remeshing/runs/hpc/mode1_f1640_c6_cp02_held_load_r1/evidence/1426465.mmaster02/f1640_1426465_snapshots.csv.gz) (`771,923` B, `SHA256 {pinned_sources['f1640_1426465_snapshots_csv_gz']['sha256']}`) and updated [audit_f1640_hpc_results.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/validation/audit_f1640_hpc_results.py) to read `.csv.gz` directly so all 3 figures + evaluation JSON + report are 100% reproducible from the commit alone.
- **Donor SHA Mapping:** `0C9D7DF05CA1FCF2FD1A0EC850210A999FD91F0034981036285249CF75B23197` maps explicitly to committed [initial_conditions_solution.inc](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/initial_conditions_solution.inc) (`CP02` history `.inc`).
- **`GAP-F1640-10` OPEN:** No second PBS job will be submitted until this follow-up definition is reviewed AND `GAP-F1640-10` (signed-receipt dispatcher deadlock vs unsigned UI bridge) is repaired or explicitly decided by the user.
"""
    out_md = REPO_ROOT / "docs/validation/METHOD_C_F1640_OFFLINE_DIAGNOSTIC_AND_FOLLOWUP_DEFINITION.md"
    out_md.write_text(md, encoding="utf-8")
    print(f"F1640_DIAGNOSTIC_OK: json={out_json} md={out_md}")
    return out_obj


if __name__ == "__main__":
    run_diagnostic_and_followup()
