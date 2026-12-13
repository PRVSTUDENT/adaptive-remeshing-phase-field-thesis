# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/301_method_c_case3_defect_resolution_r4/pdas_phase_field.py
=====================================================================================
Package 301 R4 Hardened Box-Constrained PDAS Formulation for the Frozen Pandey & Kumar UEL:
Fixes all Stage E/P300 PDAS audit findings:
- P300-PDAS-01: Fails closed on missing, non-finite, or negative GP history H (no silent 0.0 fill).
- P300-PDAS-02: Enforces physical 0.0 <= d_lower <= d_upper <= 1.0 in production_strict mode
  (separate from floating-point equality tolerance) and handles d_lower == d_upper cleanly.
- P300-PDAS-03: Removes hardcoded silent defaults l0=0.285 / Gc=0.00228; requires explicit
  positive parameters or extraction via parse_uel_phase_properties(inp_path).
"""

from __future__ import print_function, division

import math
import re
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
    """Raised fail-closed when physical or box feasibility (0 <= d_lower <= d_upper <= 1) is violated."""

    def __init__(self, violating_nodes, max_excess, reason="lower_exceeds_upper"):
        self.violating_nodes = violating_nodes
        self.max_excess = float(max_excess)
        self.reason = reason
        sample = violating_nodes[:10]
        super(InfeasibleBoundsError, self).__init__(
            "Fail-closed: Infeasible phase-field box bounds (%s) at %d nodes (max_excess=%.6e; sample=%r)"
            % (reason, len(violating_nodes), max_excess, sample)
        )


def parse_uel_phase_properties(inp_path):
    """
    P300-PDAS-03: Extracts (l0, Gc, E, nu, k_res, thickness) directly from *UEL PROPERTY
    matching frozen f42_mixed_uel.for lines 212-217:
      PROPS(1)=E_L0, PROPS(2)=E_GC, PROPS(3)=E_MOD, PROPS(4)=E_NU, PROPS(5)=E_K, PROPS(6)=N_PHYS.
    Plane-strain UEL thickness is 1.0 (verified against *SOLID SECTION if present).
    """
    with open(inp_path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    props = None
    solid_thick = None
    for i, line in enumerate(lines):
        up = line.strip().upper()
        if props is None and up.startswith("*UEL PROPERTY"):
            vals = []
            for j in range(i + 1, len(lines)):
                s = lines[j].strip()
                if s.startswith("**"):
                    continue
                if s.startswith("*"):
                    break
                for tok in s.split(","):
                    tok = tok.strip()
                    if tok:
                        vals.append(float(tok))
                if len(vals) >= 6:
                    break
            if len(vals) >= 5:
                props = {
                    "l0": float(vals[0]),
                    "Gc": float(vals[1]),
                    "E_kN_mm2": float(vals[2]),
                    "nu": float(vals[3]),
                    "k_res": float(vals[4]),
                    "n_phys": int(round(vals[5])) if len(vals) >= 6 else None,
                }
        elif solid_thick is None and up.startswith("*SOLID SECTION"):
            for j in range(i + 1, len(lines)):
                s = lines[j].strip()
                if s.startswith("**"):
                    continue
                if s.startswith("*"):
                    break
                try:
                    solid_thick = float(s.split(",")[0].strip())
                except ValueError:
                    pass
                break
    if props is None:
        raise ValueError("Fail-closed: *UEL PROPERTY with (l0, Gc, E, nu, k_res) not found in %s" % inp_path)
    props["thickness"] = float(solid_thick) if solid_thick is not None else 1.0
    return props


def _lookup_gp_history_strict(h_gp_dict, eid, kpt, allow_missing_history=False):
    """P300-PDAS-01: Strict lookup rejecting missing, non-finite, or negative GP history."""
    key_t = (int(eid), int(kpt))
    key_s = "%d_%d" % (int(eid), int(kpt))
    if key_t in h_gp_dict and key_s in h_gp_dict:
        if abs(float(h_gp_dict[key_t]) - float(h_gp_dict[key_s])) > 1e-12:
            raise ValueError("Fail-closed: Conflicting GP history keys %r and %r" % (key_t, key_s))
        raw = h_gp_dict[key_t]
    elif key_t in h_gp_dict:
        raw = h_gp_dict[key_t]
    elif key_s in h_gp_dict:
        raw = h_gp_dict[key_s]
    else:
        if allow_missing_history:
            return 0.0
        raise KeyError("Fail-closed: Missing GP history for element %d, gp %d" % (int(eid), int(kpt)))
    val = float(raw)
    if not math.isfinite(val) or val < 0.0:
        raise ValueError("Fail-closed: Invalid GP history H=%.6e at (%d, %d); must be finite >= 0" % (val, int(eid), int(kpt)))
    return val


def assemble_phase_system(
    mesh,
    h_gp_dict,
    l0=None,
    Gc=None,
    thickness=1.0,
    allow_missing_history=False,
):
    """
    Assembles global sparse symmetric positive-definite phase stiffness K_d(H) and RHS f_d(H)
    matching frozen f42_mixed_uel.for JTYPE=1 (Q4, 2x2 Gauss) and JTYPE=3 (T3, 1-pt centroid).
    Fixes P300-PDAS-01 (complete/finite/nonnegative H required) & P300-PDAS-03 (explicit l0, Gc).
    """
    if l0 is None or Gc is None:
        raise ValueError("Fail-closed (P300-PDAS-03): Explicit positive l0 and Gc required.")
    l0_f = float(l0)
    gc_f = float(Gc)
    t_f = float(thickness)
    if not (math.isfinite(l0_f) and l0_f > 0.0 and math.isfinite(gc_f) and gc_f > 0.0 and math.isfinite(t_f) and t_f > 0.0):
        raise ValueError("Fail-closed: Positive finite l0, Gc, thickness required (got l0=%r Gc=%r t=%r)" % (l0, Gc, thickness))
    if not isinstance(h_gp_dict, dict):
        raise ValueError("Fail-closed: h_gp_dict must be a dictionary.")

    nodes = mesh["nodes"]
    phys_nids = sorted(nid for nid in nodes.keys() if int(nid) != 999999)
    nid_to_idx = {nid: i for i, nid in enumerate(phys_nids)}
    n_dof = len(phys_nids)

    rows, cols, vals = [], [], []
    f_d = np.zeros(n_dof, dtype=np.float64)

    # JTYPE = 1: 4-Node Quads
    for eid, conn in sorted(mesh.get("quads", {}).items()):
        coords = np.array([nodes[int(n)] for n in conn], dtype=np.float64)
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
            jac = dn @ coords
            detj = jac[0, 0] * jac[1, 1] - jac[0, 1] * jac[1, 0]
            if detj <= 0.0:
                raise ValueError("Non-positive Jacobian in quad %d: %.6e" % (eid, detj))
            cjac = detj * wt * t_f
            invj = np.array([
                [ jac[1, 1] / detj, -jac[0, 1] / detj],
                [-jac[1, 0] / detj,  jac[0, 0] / detj],
            ], dtype=np.float64)
            b_ph = invj @ dn
            hist = _lookup_gp_history_strict(h_gp_dict, eid, kpt, allow_missing_history=allow_missing_history)
            ke += cjac * ((gc_f * l0_f) * (b_ph.T @ b_ph) + (gc_f / l0_f + 2.0 * hist) * np.outer(n_vec, n_vec))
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
        coords = np.array([nodes[int(n)] for n in conn], dtype=np.float64)
        idxs = [nid_to_idx[int(n)] for n in conn]
        jac = dn_tri @ coords
        detj = jac[0, 0] * jac[1, 1] - jac[0, 1] * jac[1, 0]
        if detj <= 0.0:
            raise ValueError("Non-positive Jacobian in tri %d: %.6e" % (eid, detj))
        cjac = detj * wt * t_f
        invj = np.array([
            [ jac[1, 1] / detj, -jac[0, 1] / detj],
            [-jac[1, 0] / detj,  jac[0, 0] / detj],
        ], dtype=np.float64)
        b_tri = invj @ dn_tri
        hist = _lookup_gp_history_strict(h_gp_dict, eid, 1, allow_missing_history=allow_missing_history)
        ke = cjac * ((gc_f * l0_f) * (b_tri.T @ b_tri) + (gc_f / l0_f + 2.0 * hist) * np.outer(n_tri, n_tri))
        fe = cjac * 2.0 * hist * n_tri
        for a in range(3):
            f_d[idxs[a]] += fe[a]
            for b in range(3):
                rows.append(idxs[a])
                cols.append(idxs[b])
                vals.append(ke[a, b])

    k_d = sparse.csc_matrix((vals, (rows, cols)), shape=(n_dof, n_dof))
    return phys_nids, nid_to_idx, k_d, f_d


def validate_or_reject_box_bounds(
    d_lower,
    d_upper=1.0,
    node_ids=None,
    production_strict=True,
    eq_tol=1e-15,
):
    """
    P300-PDAS-02: Strict validation separating exact physical admissibility
    (0.0 <= d_lower <= d_upper <= 1.0) from numerical equal-bound identification (eq_tol).
    Never silently clips or overlooks negative lower bounds or upper > 1.
    """
    lb = np.asarray(d_lower, dtype=np.float64)
    ub = np.full_like(lb, float(d_upper)) if np.ndim(d_upper) == 0 else np.asarray(d_upper, dtype=np.float64)
    if lb.shape != ub.shape:
        raise ValueError("Fail-closed: d_lower shape %s != d_upper shape %s" % (lb.shape, ub.shape))
    if not (np.all(np.isfinite(lb)) and np.all(np.isfinite(ub))):
        raise ValueError("Fail-closed: Non-finite box bounds supplied.")

    if production_strict:
        neg_lb = np.where(lb < 0.0)[0]
        if len(neg_lb) > 0:
            viols = [
                (int(node_ids[i]) if node_ids is not None else int(i), float(lb[i]), float(ub[i]), float(-lb[i]))
                for i in neg_lb
            ]
            raise InfeasibleBoundsError(viols, float(np.max(-lb[neg_lb])), reason="negative_lower_bound")
        over_ub = np.where(ub > 1.0)[0]
        if len(over_ub) > 0:
            viols = [
                (int(node_ids[i]) if node_ids is not None else int(i), float(lb[i]), float(ub[i]), float(ub[i] - 1.0))
                for i in over_ub
            ]
            raise InfeasibleBoundsError(viols, float(np.max(ub[over_ub] - 1.0)), reason="upper_exceeds_one")

    excess = lb - ub
    bad = np.where(excess > 0.0)[0]
    if len(bad) > 0:
        viols = [
            (int(node_ids[i]) if node_ids is not None else int(i), float(lb[i]), float(ub[i]), float(excess[i]))
            for i in bad
        ]
        raise InfeasibleBoundsError(viols, float(np.max(excess[bad])), reason="lower_exceeds_upper")

    tied_mask = np.abs(ub - lb) <= float(eq_tol)
    return lb, ub, tied_mask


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


def solve_box_pdas(K_d, f_d, d_lower, d_upper=1.0, node_ids=None, max_iter=50, tol=1e-11, production_strict=True):
    """
    Solves strictly convex quadratic phase-field box problem:
        min_{d_lower <= d <= d_upper} 0.5 * d^T K_d d - f_d^T d
    Fails closed via InfeasibleBoundsError on invalid/infeasible bounds.
    """
    lb, ub, tied = validate_or_reject_box_bounds(
        d_lower, d_upper=d_upper, node_ids=node_ids, production_strict=production_strict
    )
    n = len(lb)
    K_csc = K_d.tocsc() if not sparse.isspmatrix_csc(K_d) else K_d
    diag_k = np.maximum(K_csc.diagonal(), 1.0e-12)

    d = np.asarray(spsolve(K_csc, f_d), dtype=np.float64)
    lam_net = np.zeros(n, dtype=np.float64)
    act_l = np.zeros(n, dtype=bool)
    act_u = np.zeros(n, dtype=bool)
    history = []

    converged = False
    for it in range(1, max_iter + 1):
        z = d - lam_net / diag_k
        next_l = (z < lb - 1.0e-14)
        next_u = (z > ub + 1.0e-14) & (~next_l)
        if np.any(tied):
            # Equal-bound node: pinned to lb == ub, assign multiplier sign cleanly without ambiguity
            next_l = (next_l & (~tied)) | (tied & (lam_net >= 0.0))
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
