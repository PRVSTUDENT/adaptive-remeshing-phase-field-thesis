#!/usr/bin/env python3
"""
UEL-Consistent Analytical Reference for Gate G0 R1 (PK_EXP5R1_PATCH_EQ_Q1)
==========================================================================
Independently computes the exact Step-1 KINC=1 mechanical stiffness reference
matching the ACTUAL implemented discrete degradation operator in frozen
production CE8D5EDC and EXP_V5_R1 (f42_mixed_uel_committed_obstacle_exp_v5_r1.for,
lines 1006-1007 & 4749-4756):
    D_VAL(e) = 0.25 * sum_{a=1}^4 D_LB_N(conn(e, a))
    g(D_VAL) = (1 - D_VAL)^2 + k   (constant over element e)

Preserves the historical Gauss-point-interpolated g0_patch_reference.json
(0.24281210812125065 kN) unchanged and quantifies the exact element-by-element
Jensen-inequality difference E[(1-d)^2] - (1-E[d])^2 = Var(d).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
from typing import Any, Dict, List, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
V2_RES = REPO_ROOT / "results" / "validation" / "cross_benchmark_resolution_v2"
if str(V2_RES) not in sys.path:
    sys.path.insert(0, str(V2_RES))

import donor_space_refiner_v2 as refiner  # noqa: E402
import g0_patch_reference as gp_ref  # noqa: E402


def solve_uel_consistent_reference(degraded: bool = True) -> Dict[str, Any]:
    c_nodes = {
        1: (0.0, 0.0), 2: (0.5, 0.0), 3: (1.0, 0.0),
        4: (0.0, 0.5), 5: (0.5, 0.5), 6: (1.0, 0.5),
        7: (0.0, 1.0), 8: (0.5, 1.0), 9: (1.0, 1.0),
    }
    c_quads = {1: [1, 2, 5, 4], 2: [2, 3, 6, 5], 3: [4, 5, 8, 7], 4: [5, 6, 9, 8]}
    d_coarse = {1: 0.50, 2: 0.50, 3: 0.0, 4: 0.50, 5: 0.50, 6: 0.0, 7: 0.0, 8: 0.0, 9: 0.0}
    if not degraded:
        d_coarse = {k: 0.0 for k in c_nodes}
    u_zero = {k: (0.0, 0.0) for k in c_nodes}
    gp_h = {(eid, gp): (0.25 if (degraded and eid <= 2) else 0.0) for eid in range(1, 5) for gp in range(1, 5)}

    ref = refiner.refine_donor_space_conforming_2to1(
        c_nodes, c_quads, {}, {1, 2}, d_coarse, u_zero, d_coarse, gp_h,
        top_nids={7, 8, 9}, bottom_nids={1, 2, 3}, pin_nids={1},
        elem_levels={eid: 0 for eid in c_quads}, slit_y=None,
    )
    nodes = ref["nodes"]
    quads = ref["quads"]
    d_n = ref["d_by_nid"]
    ties = ref["hanging_ties"]

    nn = len(nodes)
    ndof = 2 * nn
    K = np.zeros((ndof, ndof), dtype=float)
    Cmat = gp_ref.plane_strain_C()
    g0 = 1.0 / math.sqrt(3.0)
    gps = [(-g0, -g0), (g0, -g0), (g0, g0), (-g0, g0)]

    elem_jensen_breakdown: List[Dict[str, Any]] = []
    for eid, conn in sorted(quads.items()):
        xy = np.array([nodes[n] for n in conn], dtype=float)
        d_loc = np.array([d_n[n] for n in conn], dtype=float)
        d_avg = float(np.mean(d_loc))
        deg_uel = (1.0 - d_avg) ** 2 + gp_ref.K_RES
        deg_gps = []
        ke = np.zeros((8, 8), dtype=float)
        for xi, eta in gps:
            N, dN_nat = gp_ref.q4_shape_grad(xi, eta)
            J = dN_nat @ xy
            detJ = float(np.linalg.det(J))
            dN_xy = np.linalg.solve(J, dN_nat)
            B = np.zeros((3, 8), dtype=float)
            for i in range(4):
                B[0, 2 * i] = dN_xy[0, i]
                B[1, 2 * i + 1] = dN_xy[1, i]
                B[2, 2 * i] = dN_xy[1, i]
                B[2, 2 * i + 1] = dN_xy[0, i]
            d_gp = float(np.dot(N, d_loc))
            deg_gps.append((1.0 - d_gp) ** 2 + gp_ref.K_RES)
            ke += detJ * deg_uel * (B.T @ Cmat @ B)
        mean_deg_gp = float(np.mean(deg_gps))
        elem_jensen_breakdown.append({
            "eid": eid,
            "nodal_d": [float(x) for x in d_loc],
            "d_avg_uel": d_avg,
            "g_uel_centroid": deg_uel,
            "mean_g_gp_bilinear": mean_deg_gp,
            "jensen_excess_g": mean_deg_gp - deg_uel,
        })
        dofs = [x for n in conn for x in (2 * (n - 1), 2 * (n - 1) + 1)]
        K[np.ix_(dofs, dofs)] += ke

    dep_to_indep: Dict[int, Tuple[int, int]] = {}
    for mid_nid, na, nb, tie_dofs in ties:
        for dof in tie_dofs:
            if dof in (1, 2):
                dep_to_indep[2 * (mid_nid - 1) + (dof - 1)] = (
                    2 * (na - 1) + (dof - 1),
                    2 * (nb - 1) + (dof - 1),
                )
    indep_dofs = [d for d in range(ndof) if d not in dep_to_indep]
    idx_map = {d: i for i, d in enumerate(indep_dofs)}
    T = np.zeros((ndof, len(indep_dofs)), dtype=float)
    for d in range(ndof):
        if d in dep_to_indep:
            da, db = dep_to_indep[d]
            T[d, idx_map[da]] = 0.5
            T[d, idx_map[db]] = 0.5
        else:
            T[d, idx_map[d]] = 1.0

    K_red = T.T @ K @ T
    fixed: Dict[int, float] = {}
    for nid, (x, y) in nodes.items():
        if abs(y) < 1e-7 and (2 * (nid - 1) + 1) in idx_map:
            fixed[idx_map[2 * (nid - 1) + 1]] = 0.0
        if abs(x) < 1e-7 and abs(y) < 1e-7 and (2 * (nid - 1)) in idx_map:
            fixed[idx_map[2 * (nid - 1)]] = 0.0
        if abs(y - 1.0) < 1e-7:
            if (2 * (nid - 1)) in idx_map:
                fixed[idx_map[2 * (nid - 1)]] = 0.0
            if (2 * (nid - 1) + 1) in idx_map:
                fixed[idx_map[2 * (nid - 1) + 1]] = gp_ref.U2_HOLD

    free = [i for i in range(len(indep_dofs)) if i not in fixed]
    u_indep = np.zeros(len(indep_dofs), dtype=float)
    for idx_f, val in fixed.items():
        u_indep[idx_f] = val
    fixed_keys = sorted(fixed.keys())
    u_indep[free] = np.linalg.solve(K_red[np.ix_(free, free)], -K_red[np.ix_(free, fixed_keys)] @ u_indep[fixed_keys])
    u_full = T @ u_indep
    f_red = T.T @ (K @ u_full)
    top_indep_y = [idx_map[2 * (nid - 1) + 1] for nid, (_, y) in nodes.items() if abs(y - 1.0) < 1e-7]
    rf2_top = float(sum(f_red[idx] for idx in top_indep_y))
    e_elastic = float(0.5 * u_full @ K @ u_full)
    w_ext = float(0.5 * rf2_top * gp_ref.U2_HOLD)
    return {
        "degraded": degraded,
        "operator": "UEL_ELEMENT_CENTROID_D_AVG (f42_mixed_uel JTYPE=2 lines 1006-1007 & 4749-4756)",
        "u2_hold_mm": gp_ref.U2_HOLD,
        "rf2_kN": rf2_top,
        "elastic_energy_kNmm": e_elastic,
        "fixed_stiffness_half_rf2_u2_kNmm": w_ext,
        "elastic_identity_diff_kNmm": abs(e_elastic - w_ext),
        "free_mech_res_inf_kN": float(np.max(np.abs(f_red[free]))),
        "element_jensen_breakdown": elem_jensen_breakdown,
    }


def main() -> int:
    deg_uel = solve_uel_consistent_reference(degraded=True)
    hist_gp = json.loads((V2_RES / "g0_patch_reference.json").read_text(encoding="utf-8"))
    uncr_rf2 = float(hist_gp["uncracked_d0_counter_reference"]["rf2_kN"])
    gp_rf2 = float(hist_gp["degraded_kinc1_reference"]["rf2_kN"])
    uel_rf2 = float(deg_uel["rf2_kN"])

    out = {
        "schema": "G0_PK_EXP5R1_PATCH_EQ_Q1_UEL_CONSISTENT_REFERENCE_V1",
        "implemented_uel_source": "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
        "implemented_uel_lines": "lines 1006-1007 (JTYPE=2 D_VAL=SV_PHASE_COMMITTED(PHYSIDX), DEG=(1-D_VAL)^2+k) and 4749-4756 (SV_PHASE_COMMITTED(K)=mean(D_LB_N(CONN(K,1..4))))",
        "uel_consistent_degraded_kinc1_reference": deg_uel,
        "uel_consistent_acceptance_band_1pct_kN": [uel_rf2 * 0.99, uel_rf2 * 1.01],
        "preserved_historical_gp_interpolated_reference": {
            "source_file": "results/validation/cross_benchmark_resolution_v2/g0_patch_reference.json",
            "rf2_kN": gp_rf2,
            "original_1pct_band_kN": hist_gp["acceptance_band_rf2_kN"],
            "uel_vs_gp_offset_percent": 100.0 * (uel_rf2 / gp_rf2 - 1.0),
            "gp_above_uel_percent": 100.0 * (gp_rf2 / uel_rf2 - 1.0),
            "status_against_native_1429277": "FAILED_HISTORICAL_BAND_PRESERVED_DUE_TO_OFFLINE_GP_VS_UEL_CENTROID_MISMATCH",
        },
        "uncracked_d0_counter_reference_rf2_kN": uncr_rf2,
        "uncracked_above_uel_consistent_percent": 100.0 * (uncr_rf2 / uel_rf2 - 1.0),
        "tolerance_unchanged_note": "Preserves the exact +-1.0% stiffness verification tolerance (never silently relaxed to +-5.0%).",
    }
    out_path = V2_RES / "g0_patch_uel_consistent_reference.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    print(f"UEL-consistent RF2 = {uel_rf2:.12f} kN | +-1% band = [{uel_rf2*0.99:.8f}, {uel_rf2*1.01:.8f}] kN")
    print(f"Historical GP RF2  = {gp_rf2:.12f} kN | offset = {100.0*(uel_rf2/gp_rf2 - 1.0):+.4f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
