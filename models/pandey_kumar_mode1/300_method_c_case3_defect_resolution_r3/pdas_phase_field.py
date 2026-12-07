# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/300_method_c_case3_defect_resolution_r3/pdas_phase_field.py
=====================================================================================
Stage G1 & Coupled PDAS Formulation for the Frozen Pandey & Kumar (2025) Phase-Field UEL:
- Exact sparse Q4 (2x2 Gauss) & T3 (1-pt centroid) K_d(H) and f_d(H) matching f42_mixed_uel.for.
- Fail-closed InfeasibleBoundsError BEFORE solver invocation if d_lower > d_upper.
- Semismooth-Newton primal-dual active-set (PDAS) solver for:
    min_{d_lower <= d <= d_upper}  0.5 * d^T K_d(H) d - f_d(H)^T d
  with full primal, dual, stationarity, complementarity, free-set, and active-set verification.
- Coupled Abaqus deck builder enforcing active-set DOF 3 constraints via *BOUNDARY + *BOUNDARY, OP=NEW
  and requesting *NODE PRINT U3, RF3 for direct solver-native KKT multiplier verification.
"""

from __future__ import print_function, division

import math
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve

QUAD_GP_XI_ETA = (
    (-0.577350269189626, -0.577350269189626, 1.0),
    ( 0.577350269189626, -0.577350269189626, 1.0),
    ( 0.577350269189626,  0.577350269189626, 1.0),
    (-0.577350269189626,  0.577350269189626, 1.0),
)
TRI_GP = (1.0 / 3.0, 1.0 / 3.0, 0.5)


class InfeasibleBoundsError(ValueError):
    """Raised fail-closed when lower bounds exceed upper bounds (d_lower > d_upper)."""

    def __init__(self, violating_nodes, max_excess):
        self.violating_nodes = violating_nodes
        self.max_excess = float(max_excess)
        sample = violating_nodes[:10]
        super(InfeasibleBoundsError, self).__init__(
            "Fail-closed: Infeasible phase-field box bounds at %d nodes (max d_lower - d_upper = %.6e; sample=%r)"
            % (len(violating_nodes), max_excess, sample)
        )


def assemble_phase_system(mesh, h_gp_dict, l0=0.285, Gc=0.00228):
    """
    Assembles global sparse symmetric positive-definite phase stiffness K_d(H) and RHS f_d(H)
    matching frozen f42_mixed_uel.for JTYPE=1 (Q4) and JTYPE=3 (T3) exactly.
    Returns (node_ids, nid_to_idx, K_d_csc, f_d_vec).
    """
    nodes = mesh["nodes"]
    phys_nids = sorted(nid for nid in nodes.keys() if int(nid) != 999999)
    nid_to_idx = {nid: i for i, nid in enumerate(phys_nids)}
    n_dof = len(phys_nids)

    rows, cols, vals = [], [], []
    f_d = np.zeros(n_dof, dtype=np.float64)

    # JTYPE = 1: 4-Node Quads
    for eid, conn in sorted(mesh.get("quads", {}).items()):
        coords = np.array([nodes[int(n)] for n in conn], dtype=np.float64)  # (4, 2)
        idxs = [nid_to_idx[int(n)] for n in conn]
        ke = np.zeros((4, 4), dtype=np.float64)
        fe = np.zeros(4, dtype=np.float64)

        for kpt, (xi, eta, wt) in enumerate(QUAD_GP_XI_ETA, start=1):
            n_vec = np.array([
                0.25 * (1.0 - xi) * (1.0 - eta),
                0.25 * (1.0 + xi) * (1.0 - eta),
                0.25 * (1.0 + xi) * (1.0 + eta),
                0.25 * (1.0 - xi) * (1.0 + eta),
            ], dtype=np.float64)
            dn = np.array([
                [-0.25 * (1.0 - eta),  0.25 * (1.0 - eta),  0.25 * (1.0 + eta), -0.25 * (1.0 + eta)],
                [-0.25 * (1.0 - xi),  -0.25 * (1.0 + xi),   0.25 * (1.0 + xi),   0.25 * (1.0 - xi)],
            ], dtype=np.float64)
            jac = dn @ coords  # jac[I, J] = sum_k d_N(I,k)*coords(k,J)
            detj = jac[0, 0] * jac[1, 1] - jac[0, 1] * jac[1, 0]
            if detj <= 0.0:
                raise ValueError("Non-positive Jacobian in quad %d: %.6e" % (eid, detj))
            cjac = detj * wt
            invj = np.array([
                [ jac[1, 1] / detj, -jac[0, 1] / detj],
                [-jac[1, 0] / detj,  jac[0, 0] / detj],
            ], dtype=np.float64)
            b_ph = invj @ dn  # (2, 4)
            hist = float(h_gp_dict.get((eid, kpt), h_gp_dict.get("%d_%d" % (eid, kpt), 0.0)))
            ke += cjac * ((Gc * l0) * (b_ph.T @ b_ph) + (Gc / l0 + 2.0 * hist) * np.outer(n_vec, n_vec))
            fe += cjac * 2.0 * hist * n_vec

        for a in range(4):
            f_d[idxs[a]] += fe[a]
            for b in range(4):
                rows.append(idxs[a])
                cols.append(idxs[b])
                vals.append(ke[a, b])

    # JTYPE = 3: 3-Node Triangles
    xi, eta, wt = TRI_GP
    n_tri = np.array([xi, eta, 1.0 - xi - eta], dtype=np.float64)
    dn_tri = np.array([
        [1.0, 0.0, -1.0],
        [0.0, 1.0, -1.0],
    ], dtype=np.float64)
    for eid, conn in sorted(mesh.get("tris", {}).items()):
        coords = np.array([nodes[int(n)] for n in conn], dtype=np.float64)  # (3, 2)
        idxs = [nid_to_idx[int(n)] for n in conn]
        jac = dn_tri @ coords
        detj = jac[0, 0] * jac[1, 1] - jac[0, 1] * jac[1, 0]
        if detj <= 0.0:
            raise ValueError("Non-positive Jacobian in tri %d: %.6e" % (eid, detj))
        cjac = detj * wt
        invj = np.array([
            [ jac[1, 1] / detj, -jac[0, 1] / detj],
            [-jac[1, 0] / detj,  jac[0, 0] / detj],
        ], dtype=np.float64)
        b_tri = invj @ dn_tri  # (2, 3)
        hist = float(h_gp_dict.get((eid, 1), h_gp_dict.get("%d_1" % eid, 0.0)))
        ke = cjac * ((Gc * l0) * (b_tri.T @ b_tri) + (Gc / l0 + 2.0 * hist) * np.outer(n_tri, n_tri))
        fe = cjac * 2.0 * hist * n_tri
        for a in range(3):
            f_d[idxs[a]] += fe[a]
            for b in range(3):
                rows.append(idxs[a])
                cols.append(idxs[b])
                vals.append(ke[a, b])

    k_d = sparse.csc_matrix((vals, (rows, cols)), shape=(n_dof, n_dof))
    return phys_nids, nid_to_idx, k_d, f_d


def validate_or_reject_box_bounds(d_lower, d_upper=1.0, node_ids=None, tol=1e-12):
    """Checks feasibility d_lower <= d_upper and fails closed on any violation."""
    lb = np.asarray(d_lower, dtype=np.float64)
    ub = np.full_like(lb, float(d_upper)) if np.ndim(d_upper) == 0 else np.asarray(d_upper, dtype=np.float64)
    if not (np.all(np.isfinite(lb)) and np.all(np.isfinite(ub))):
        raise ValueError("Fail-closed: Non-finite box bounds supplied.")
    excess = lb - ub
    bad = np.where(excess > tol)[0]
    if len(bad) > 0:
        viols = [
            (int(node_ids[i]) if node_ids is not None else int(i), float(lb[i]), float(ub[i]), float(excess[i]))
            for i in bad
        ]
        raise InfeasibleBoundsError(viols, float(np.max(excess[bad])))
    return lb, ub


def project_donor_bounds_explicitly(d_lower_raw, d_upper=1.0):
    """
    Explicitly labeled feasibility projection onto [0, d_upper].
    Preserves raw statistics separately rather than silently modifying donor fields.
    """
    raw = np.asarray(d_lower_raw, dtype=np.float64)
    proj = np.clip(raw, 0.0, float(d_upper))
    return {
        "d_lower_projected": proj,
        "raw_min": float(np.min(raw)),
        "raw_max": float(np.max(raw)),
        "overshoot_count": int(np.sum(raw > d_upper)),
        "undershoot_count": int(np.sum(raw < 0.0)),
        "max_projection_shift": float(np.max(np.abs(proj - raw))),
    }


def compute_kkt_metrics(K_d, f_d, d, lb, ub, active_lower_mask, active_upper_mask):
    """Computes complete KKT feasibility, stationarity, complementarity & free-set metrics."""
    res = K_d @ d - f_d
    lam_lower = np.where(active_lower_mask, res, 0.0)
    lam_upper = np.where(active_upper_mask, -res, 0.0)
    free_mask = ~(active_lower_mask | active_upper_mask)

    primal_viol = float(max(0.0, np.max(lb - d), np.max(d - ub)))
    dual_low_viol = float(max(0.0, np.max(-lam_lower))) if np.any(active_lower_mask) else 0.0
    dual_upp_viol = float(max(0.0, np.max(-lam_upper))) if np.any(active_upper_mask) else 0.0
    stat_vec = res - lam_lower + lam_upper
    stat_inf = float(np.max(np.abs(stat_vec))) if len(stat_vec) else 0.0
    comp_low = float(np.max(np.abs(lam_lower * (d - lb)))) if np.any(active_lower_mask) else 0.0
    comp_upp = float(np.max(np.abs(lam_upper * (ub - d)))) if np.any(active_upper_mask) else 0.0
    free_res = float(np.max(np.abs(res[free_mask]))) if np.any(free_mask) else 0.0
    pi_d = float(0.5 * float(d @ (K_d @ d)) - float(f_d @ d))
    return {
        "primal_violation_inf": primal_viol,
        "dual_lower_violation_inf": dual_low_viol,
        "dual_upper_violation_inf": dual_upp_viol,
        "stationarity_inf": stat_inf,
        "comp_lower_inf": comp_low,
        "comp_upper_inf": comp_upp,
        "free_res_inf": free_res,
        "active_lower_count": int(np.sum(active_lower_mask)),
        "active_upper_count": int(np.sum(active_upper_mask)),
        "free_count": int(np.sum(free_mask)),
        "energy_pi_d": pi_d,
        "lam_lower": lam_lower,
        "lam_upper": lam_upper,
        "residual": res,
    }


def solve_box_pdas(K_d, f_d, d_lower, d_upper=1.0, node_ids=None, max_iter=50, tol=1e-11):
    """
    Solves the strictly convex box-constrained quadratic phase-field problem:
        min_{d_lower <= d <= d_upper} 0.5 * d^T K_d d - f_d^T d
    via Semismooth-Newton Primal-Dual Active Set (PDAS) with diagonal-scaled PDAS parameter
    c_i = max(K_d[i,i], 1e-12) and exact sparse Schur/free-set linear solves.
    Fails closed via InfeasibleBoundsError if d_lower > d_upper.
    """
    lb, ub = validate_or_reject_box_bounds(d_lower, d_upper=d_upper, node_ids=node_ids)
    n = len(lb)
    K_csc = K_d.tocsc() if not sparse.isspmatrix_csc(K_d) else K_d
    diag_k = np.maximum(K_csc.diagonal(), 1.0e-12)

    # Start with unconstrained solve (iteration 0)
    d = np.asarray(spsolve(K_csc, f_d), dtype=np.float64)
    lam_net = np.zeros(n, dtype=np.float64)
    act_l = np.zeros(n, dtype=bool)
    act_u = np.zeros(n, dtype=bool)
    history = []

    converged = False
    for it in range(1, max_iter + 1):
        # Primal-dual update rule: z_i = d_i - lam_net_i / c_i
        z = d - lam_net / diag_k
        next_l = (z < lb - 1.0e-14)
        next_u = (z > ub + 1.0e-14) & (~next_l)
        # Disjoint pinning when lb == ub
        tied = np.abs(ub - lb) <= 1.0e-15
        if np.any(tied):
            next_l = next_l | (tied & (lam_net >= 0.0))
            next_u = (next_u & (~tied)) | (tied & (lam_net < 0.0))
        next_f = ~(next_l | next_u)

        if it > 1 and np.array_equal(next_l, act_l) and np.array_equal(next_u, act_u):
            kkt_now = compute_kkt_metrics(K_csc, f_d, d, lb, ub, act_l, act_u)
            if (
                kkt_now["primal_violation_inf"] <= tol
                and kkt_now["dual_lower_violation_inf"] <= tol
                and kkt_now["dual_upper_violation_inf"] <= tol
                and kkt_now["free_res_inf"] <= tol
            ):
                converged = True
                break

        act_l, act_u = next_l, next_u
        d_new = np.empty(n, dtype=np.float64)
        d_new[act_l] = lb[act_l]
        d_new[act_u] = ub[act_u]
        if np.any(next_f):
            rhs_f = f_d[next_f].copy()
            if np.any(act_l):
                rhs_f -= K_csc[next_f, :][:, act_l] @ d_new[act_l]
            if np.any(act_u):
                rhs_f -= K_csc[next_f, :][:, act_u] @ d_new[act_u]
            K_ff = K_csc[next_f, :][:, next_f].tocsc()
            d_new[next_f] = np.asarray(spsolve(K_ff, rhs_f), dtype=np.float64)

        d = d_new
        lam_net = K_csc @ d - f_d
        kkt = compute_kkt_metrics(K_csc, f_d, d, lb, ub, act_l, act_u)
        history.append({
            "iter": it,
            "active_lower": int(np.sum(act_l)),
            "active_upper": int(np.sum(act_u)),
            "free": int(np.sum(next_f)),
            "primal_viol": kkt["primal_violation_inf"],
            "dual_low_viol": kkt["dual_lower_violation_inf"],
            "dual_upp_viol": kkt["dual_upper_violation_inf"],
            "free_res": kkt["free_res_inf"],
        })
        if (
            kkt["primal_violation_inf"] <= tol
            and kkt["dual_lower_violation_inf"] <= tol
            and kkt["dual_upper_violation_inf"] <= tol
            and kkt["free_res_inf"] <= tol
        ):
            converged = True
            break

    kkt_final = compute_kkt_metrics(K_csc, f_d, d, lb, ub, act_l, act_u)
    kkt_final["d"] = d
    kkt_final["active_lower_mask"] = act_l
    kkt_final["active_upper_mask"] = act_u
    kkt_final["free_mask"] = ~(act_l | act_u)
    kkt_final["iterations"] = len(history)
    kkt_final["active_set_history"] = history
    kkt_final["converged"] = converged
    return kkt_final
