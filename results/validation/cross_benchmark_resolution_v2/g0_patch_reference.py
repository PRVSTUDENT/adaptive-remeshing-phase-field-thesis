# -*- coding: utf-8 -*-
"""
Analytical / Python Q4 Bilinear FEM Reference for Gate G0 (PK_EXP5_PATCH_EQ_Q1)
==============================================================================
Computes exact reference nodal displacements, RF2 reaction, elastic strain energy,
and hanging-node MPC residuals at Step-1-Hold u2 = 0.0020 mm on the 10-element
2:1 balanced mesh with prescribed nonzero transferred damage d_lb = 0.50 in
[0, 0.5] x [0, 0.5], plus the uncracked (d=0) counter-reference to discriminate
Defect-E failures cleanly.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
V2_RES = REPO_ROOT / "results" / "validation" / "cross_benchmark_resolution_v2"
import sys
if str(V2_RES) not in sys.path:
    sys.path.insert(0, str(V2_RES))

import donor_space_refiner_v2 as refiner  # noqa: E402

E_GPA = 210.0
NU = 0.30
K_RES = 1.0e-7
U2_HOLD = 0.0020


def plane_strain_C(e_gpa: float = E_GPA, nu: float = NU) -> np.ndarray:
    fac = e_gpa / ((1.0 + nu) * (1.0 - 2.0 * nu))
    return fac * np.array([
        [1.0 - nu, nu, 0.0],
        [nu, 1.0 - nu, 0.0],
        [0.0, 0.0, 0.5 * (1.0 - 2.0 * nu)],
    ], dtype=float)


def q4_shape_grad(xi: float, eta: float):
    N = np.array([
        0.25 * (1.0 - xi) * (1.0 - eta),
        0.25 * (1.0 + xi) * (1.0 - eta),
        0.25 * (1.0 + xi) * (1.0 + eta),
        0.25 * (1.0 - xi) * (1.0 + eta),
    ], dtype=float)
    dN = np.array([
        [-0.25 * (1.0 - eta), 0.25 * (1.0 - eta), 0.25 * (1.0 + eta), -0.25 * (1.0 + eta)],
        [-0.25 * (1.0 - xi), -0.25 * (1.0 + xi), 0.25 * (1.0 + xi), 0.25 * (1.0 - xi)],
    ], dtype=float)
    return N, dN


def solve_g0_patch_reference(degraded: bool = True) -> Dict[str, Any]:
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

    bot = {1, 2, 3}
    top = {7, 8, 9}
    ref = refiner.refine_donor_space_conforming_2to1(
        c_nodes, c_quads, {}, {1, 2}, d_coarse, u_zero, d_coarse, gp_h,
        top_nids=top, bottom_nids=bot, pin_nids={1},
        elem_levels={eid: 0 for eid in c_quads}, slit_y=None,
    )
    nodes = ref["nodes"]
    quads = ref["quads"]
    d_n = ref["d_by_nid"]
    ties = ref["hanging_ties"]

    nn = len(nodes)
    ndof = 2 * nn
    K = np.zeros((ndof, ndof), dtype=float)
    Cmat = plane_strain_C()
    g0 = 1.0 / np.sqrt(3.0)
    gps = [(-g0, -g0), (g0, -g0), (g0, g0), (-g0, g0)]

    for eid, conn in sorted(quads.items()):
        xy = np.array([nodes[n] for n in conn], dtype=float)
        d_loc = np.array([d_n[n] for n in conn], dtype=float)
        ke = np.zeros((8, 8), dtype=float)
        for xi, eta in gps:
            N, dN_nat = q4_shape_grad(xi, eta)
            J = dN_nat @ xy
            detJ = np.linalg.det(J)
            dN_xy = np.linalg.solve(J, dN_nat)
            B = np.zeros((3, 8), dtype=float)
            for i in range(4):
                B[0, 2 * i] = dN_xy[0, i]
                B[1, 2 * i + 1] = dN_xy[1, i]
                B[2, 2 * i] = dN_xy[1, i]
                B[2, 2 * i + 1] = dN_xy[0, i]
            d_gp = float(np.dot(N, d_loc))
            deg = (1.0 - d_gp) ** 2 + K_RES
            ke += detJ * deg * (B.T @ Cmat @ B)
        dofs = []
        for n in conn:
            dofs.extend([2 * (n - 1), 2 * (n - 1) + 1])
        K[np.ix_(dofs, dofs)] += ke

    # Apply MPC elimination T for hanging ties on u1, u2 (mid = 0.5*na + 0.5*nb)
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

    # Dirichlet BCs in independent space
    fixed: Dict[int, float] = {}
    for nid, (x, y) in nodes.items():
        if abs(y) < 1e-7:
            d2 = 2 * (nid - 1) + 1
            if d2 in idx_map:
                fixed[idx_map[d2]] = 0.0
        if abs(x) < 1e-7 and abs(y) < 1e-7:
            d1 = 2 * (nid - 1)
            if d1 in idx_map:
                fixed[idx_map[d1]] = 0.0
        if abs(y - 1.0) < 1e-7:
            d1 = 2 * (nid - 1)
            d2 = 2 * (nid - 1) + 1
            if d1 in idx_map:
                fixed[idx_map[d1]] = 0.0
            if d2 in idx_map:
                fixed[idx_map[d2]] = U2_HOLD

    free = [i for i in range(len(indep_dofs)) if i not in fixed]
    u_indep = np.zeros(len(indep_dofs), dtype=float)
    for idx_f, val in fixed.items():
        u_indep[idx_f] = val
    rhs = -K_red[np.ix_(free, sorted(fixed.keys()))] @ u_indep[sorted(fixed.keys())]
    u_indep[free] = np.linalg.solve(K_red[np.ix_(free, free)], rhs)
    u_full = T @ u_indep
    f_full = K @ u_full
    f_red = T.T @ f_full

    top_indep_y = [idx_map[2 * (nid - 1) + 1] for nid, (_, y) in nodes.items() if abs(y - 1.0) < 1e-7 and (2 * (nid - 1) + 1) in idx_map]
    rf2_top = float(sum(f_red[idx] for idx in top_indep_y))
    e_elastic = float(0.5 * u_full @ K @ u_full)
    w_ext = float(0.5 * rf2_top * U2_HOLD)

    mpc_err = 0.0
    for mid_nid, na, nb, tie_dofs in ties:
        for dof in tie_dofs:
            if dof in (1, 2):
                dm = 2 * (mid_nid - 1) + (dof - 1)
                da, db = dep_to_indep[dm]
                mpc_err = max(mpc_err, abs(u_full[dm] - 0.5 * (u_full[da] + u_full[db])))

    free_mech_res = float(np.max(np.abs(f_red[free])))
    return {
        "degraded": degraded,
        "u2_hold_mm": U2_HOLD,
        "rf2_kN": rf2_top,
        "elastic_energy_kNmm": e_elastic,
        "external_work_kNmm": w_ext,
        "energy_balance_diff_kNmm": abs(e_elastic - w_ext),
        "free_mech_res_inf_kN": free_mech_res,
        "mpc_kinematic_res_inf_mm": float(mpc_err),
        "d_lb_max": float(max(d_n.values())),
        "hanging_ties_count": len(ties),
    }


def main() -> None:
    deg = solve_g0_patch_reference(degraded=True)
    uncr = solve_g0_patch_reference(degraded=False)
    ratio = deg["rf2_kN"] / uncr["rf2_kN"]
    report = {
        "schema": "G0_PK_EXP5_PATCH_EQ_Q1_ANALYTICAL_REFERENCE_V1",
        "degraded_kinc1_reference": deg,
        "uncracked_d0_counter_reference": uncr,
        "degraded_to_uncracked_stiffness_ratio": ratio,
        "uncracked_above_degraded_percent": 100.0 * (uncr["rf2_kN"] / deg["rf2_kN"] - 1.0),
        "acceptance_band_rf2_kN": [deg["rf2_kN"] * 0.99, deg["rf2_kN"] * 1.01],
        "note": (
            "Prescribed-damage linear-elastic KINC=1 stiffness reference (not a full coupled nonlinear "
            "phase-field reference). Discriminates EXP_V5 (uses D_LB_N at KINC=1) from Defect-E "
            "uncracked KINC=1 stiffness (uncracked RF2 is approximately 100.05% higher than degraded RF2)."
        ),
    }
    (V2_RES / "g0_patch_reference.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
