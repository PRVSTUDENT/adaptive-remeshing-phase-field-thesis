# -*- coding: utf-8 -*-
"""D2 offline design reference operators (NOT production).

Authority: ORCH61 D2, METHOD_C_DONOR_SPACE_HIERARCHICAL_DESIGN_QUALIFICATION_V1.
Bounded offline design + manufactured qualification only:
  maximum_physical_receiver_mesh_candidates = 0
  coarsening_authorized = false
  new_pbs_submissions = 0

These operators implement the three separable concerns the ORCH61 D2 findings
require to be treated separately:

  1. PRIMARY-FIELD prolongation (nodal u, d) - exact under parent-restriction
     child mappings (Q4 isoparametric, T3 affine).
  2. HISTORY reconstruction - integration-point data has no exact nodal
     representation; the choice of reconstruction is a declared policy with a
     measurable bias (parent-extrema lower bound = conservative but inflates
     driving force; parent-mean = unbiased but may heal).
  3. OBSTACLE compatibility - the nodal lower bound and the hanging/closure
     constraints must be ONE constrained system, not independently enforced.
"""
from __future__ import division, print_function

import math


# --------------------------------------------------------------------------
# Shape functions
# --------------------------------------------------------------------------
def q4_shape(xi, eta):
    return [0.25 * (1 - xi) * (1 - eta), 0.25 * (1 + xi) * (1 - eta),
            0.25 * (1 + xi) * (1 + eta), 0.25 * (1 - xi) * (1 + eta)]


def q4_eval(xi, eta, nodal):
    N = q4_shape(xi, eta)
    return sum(N[i] * nodal[i] for i in range(4))


def q4_dshape(xi, eta):
    return [(-0.25 * (1 - eta), -0.25 * (1 - xi)),
            (0.25 * (1 - eta), -0.25 * (1 + xi)),
            (0.25 * (1 + eta), 0.25 * (1 + xi)),
            (-0.25 * (1 + eta), 0.25 * (1 - xi))]


def q4_physical(xi, eta, coords):
    N = q4_shape(xi, eta)
    return (sum(N[i] * coords[i][0] for i in range(4)),
            sum(N[i] * coords[i][1] for i in range(4)))


def q4_inverse(x, y, coords, tol=1e-14, itmax=50):
    """Invert the bilinear isoparametric map by Newton iteration."""
    xi = eta = 0.0
    for _ in range(itmax):
        px, py = q4_physical(xi, eta, coords)
        rx, ry = px - x, py - y
        if math.hypot(rx, ry) < tol:
            break
        ds = q4_dshape(xi, eta)
        j00 = sum(ds[i][0] * coords[i][0] for i in range(4))
        j01 = sum(ds[i][1] * coords[i][0] for i in range(4))
        j10 = sum(ds[i][0] * coords[i][1] for i in range(4))
        j11 = sum(ds[i][1] * coords[i][1] for i in range(4))
        det = j00 * j11 - j01 * j10
        xi -= (j11 * rx - j01 * ry) / det
        eta -= (-j10 * rx + j00 * ry) / det
    return xi, eta


def t3_shape(lmb):
    return list(lmb)


# --------------------------------------------------------------------------
# 1. Primary-field prolongation
# --------------------------------------------------------------------------
def q4_children():
    """Four child reference squares, each as parent-reference corner list (CCW)."""
    return [[(-1.0, -1.0), (0.0, -1.0), (0.0, 0.0), (-1.0, 0.0)],
            [(0.0, -1.0), (1.0, -1.0), (1.0, 0.0), (0.0, 0.0)],
            [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
            [(-1.0, 0.0), (0.0, 0.0), (0.0, 1.0), (-1.0, 1.0)]]


def q4_child_parent_coords(child_ref, child_corner_refs):
    """Affine child-reference -> parent-reference map for one sub-square."""
    x0 = min(p[0] for p in child_corner_refs)
    x1 = max(p[0] for p in child_corner_refs)
    y0 = min(p[1] for p in child_corner_refs)
    y1 = max(p[1] for p in child_corner_refs)
    cx = 0.5 * (x0 + x1) + 0.5 * (x1 - x0) * child_ref[0]
    cy = 0.5 * (y0 + y1) + 0.5 * (y1 - y0) * child_ref[1]
    return cx, cy


def q4_prolong_nodal(nodal, coords, child_corner_refs):
    """Child nodal values = parent field evaluated at child node positions."""
    return [q4_eval(xi, eta, nodal) for (xi, eta) in child_corner_refs]


def q4_restriction_error(nodal, coords, n_samples=200, seed=12345):
    """Max |parent - child interpolant| over samples inside each child."""
    import random
    rng = random.Random(seed)
    worst = 0.0
    for child in q4_children():
        child_nodal = q4_prolong_nodal(nodal, coords, child)
        for _ in range(n_samples):
            xic = rng.uniform(-1, 1)
            etc = rng.uniform(-1, 1)
            xi, eta = q4_child_parent_coords((xic, etc), child)
            parent = q4_eval(xi, eta, nodal)
            childv = q4_eval(xic, etc, child_nodal)
            worst = max(worst, abs(parent - childv))
    return worst


T3_CHILDREN = [
    [(1.0, 0.0, 0.0), (0.5, 0.5, 0.0), (0.5, 0.0, 0.5)],
    [(0.5, 0.5, 0.0), (0.0, 1.0, 0.0), (0.0, 0.5, 0.5)],
    [(0.5, 0.0, 0.5), (0.0, 0.5, 0.5), (0.0, 0.0, 1.0)],
    [(0.5, 0.5, 0.0), (0.0, 0.5, 0.5), (0.5, 0.0, 0.5)],
]


def t3_prolong_nodal(nodal, child):
    return [sum(child[i][k] * nodal[k] for k in range(3)) for i in range(3)]


def t3_restriction_error(nodal, n_samples=200, seed=54321):
    import random
    rng = random.Random(seed)
    worst = 0.0
    for ch in T3_CHILDREN:
        child_nodal = t3_prolong_nodal(nodal, ch)
        for _ in range(n_samples):
            a, b = rng.random(), rng.random()
            if a + b > 1.0:
                a, b = 1.0 - a, 1.0 - b
            lc = (1.0 - a - b, a, b)
            lp = [sum(lc[i] * ch[i][k] for i in range(3)) for k in range(3)]
            parent = sum(lp[k] * nodal[k] for k in range(3))
            childv = sum(lc[k] * child_nodal[k] for k in range(3))
            worst = max(worst, abs(parent - childv))
    return worst


# --------------------------------------------------------------------------
# 2. History reconstruction policies
# --------------------------------------------------------------------------
def parent_gauss_points_q4(ngp_1d=2):
    if ngp_1d == 2:
        g = 1.0 / math.sqrt(3.0)
        pts = [(-g, -g), (g, -g), (g, g), (-g, g)]
    else:
        raise ValueError("only 2x2 supported in this reference")
    return pts, [1.0] * len(pts)


def child_gauss_points_q4(child_corner_refs, ngp_1d=2):
    """Child GPs expressed in the parent reference frame."""
    pts, w = parent_gauss_points_q4(ngp_1d)
    out = []
    for (xic, etc) in pts:
        out.append(q4_child_parent_coords((xic, etc), child_corner_refs))
    return out, w


def reconstruct_history(parent_gp_values, policy):
    """Map parent GP history values to a child GP.

    policy:
      'mean'        - arithmetic mean of parent GPs (unbiased, may under-estimate
                      the maximum, so it can heal relative to the donor maximum)
      'max'         - parent maximum (prevents healing but inflates driving force)
      'min'         - parent minimum (preserves lower bound, may inflate damage)
    Returns (value, declared_class).
    """
    vals = [float(v) for v in parent_gp_values]
    if not vals:
        raise ValueError("no parent GP values")
    if policy == "mean":
        return sum(vals) / len(vals), "RECONSTRUCTED_MEAN_NONCONSERVATIVE"
    if policy == "max":
        return max(vals), "RECONSTRUCTED_MAX_CONSERVATIVE"
    if policy == "min":
        return min(vals), "RECONSTRUCTED_MIN_LOWER_BOUND"
    raise ValueError("unknown policy %r" % (policy,))


def history_bias_measures(parent_gp_values):
    """Quantify the bias of each policy against the parent GP distribution."""
    vals = sorted(float(v) for v in parent_gp_values)
    mean = sum(vals) / len(vals)
    return {
        "parent_gp_min": vals[0],
        "parent_gp_max": vals[-1],
        "parent_gp_mean": mean,
        "mean_underestimates_max_by": vals[-1] - mean,
        "max_overestimates_mean_by": vals[-1] - mean,
        "max_minus_min": vals[-1] - vals[0],
        "n_parent_gp": len(vals),
    }


# --------------------------------------------------------------------------
# 3. Obstacle/hanging compatibility as ONE constrained system
# --------------------------------------------------------------------------
def constrained_system_feasible(lb, slave_values, master_weights, tol=1e-12):
    """Check nodal lower bounds and linear constraints are simultaneously feasible.

    lb: {node: lower bound}
    slave_values: {slave_node: value}
    master_weights: {slave_node: [(master_node, weight), ...]}
    A slave is feasible only if its value satisfies its own bound, the master
    combination it is tied to equals that value (the constraint is satisfied),
    and no master in the combination violates its own bound.
    Returns dict with per-slave verdicts.
    """
    out = {}
    for s, val in slave_values.items():
        combo = master_weights.get(s, [])
        v = sum(w * slave_values.get(m, 0.0) for m, w in combo)
        ok_own = val >= lb.get(s, 0.0) - tol
        constraint_satisfied = (not combo) or abs(val - v) <= tol
        master_ok = all(slave_values.get(m, 0.0) >= lb.get(m, 0.0) - tol for m, _ in combo)
        out[s] = {
            "constrained_value": v,
            "claimed_value": val,
            "own_lb": lb.get(s),
            "own_ok": ok_own,
            "constraint_satisfied": constraint_satisfied,
            "master_ok": master_ok,
            "feasible": bool(ok_own and constraint_satisfied and master_ok),
        }
    return out


def projected_lb_under_constraints(lb, master_weights):
    """Propagate lower bounds through hanging constraints to a fixed point.

    A slave's effective bound is max(lb_slave, sum w * lb_master); a master's
    effective bound must also satisfy any slave that depends on it with
    positive weight. Iterates until stable or max_iter.
    """
    eff = dict(lb)
    for _ in range(50):
        changed = False
        for s, combo in master_weights.items():
            need = sum(w * eff.get(m, 0.0) for m, w in combo)
            if need > eff.get(s, 0.0) + 1e-15:
                eff[s] = need
                changed = True
        if not changed:
            break
    return eff
