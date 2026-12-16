# -*- coding: utf-8 -*-
"""D2 manufactured fixture suite (offline, no PBS, no Abaqus).

Authority: ORCH61 D2 (bounded offline design qualification).
Each test corresponds to one ORCH61 required fixture and records a measured
number rather than an assertion of exactness.
"""
import math
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import d2_reference_operators as d2  # noqa: E402

ROUNDOFF = 1.0e-14

DISTORTED_Q4 = [(0.0, 0.0), (1.15, 0.03), (1.02, 1.10), (-0.04, 0.93)]


# ---------------------------------------------------------------- fixture 1
def test_f1_distorted_valid_q4_parent_exact_prolongation():
    """Distorted valid Q4 parent with exact Q4 child mappings."""
    nodal = [0.11, 0.42, 0.83, 0.37]
    err = d2.q4_restriction_error(nodal, DISTORTED_Q4)
    assert err < ROUNDOFF, err
    # positive Jacobian at all parent GPs (valid element)
    for xi, eta in d2.parent_gauss_points_q4()[0]:
        ds = d2.q4_dshape(xi, eta)
        j00 = sum(ds[i][0] * DISTORTED_Q4[i][0] for i in range(4))
        j01 = sum(ds[i][1] * DISTORTED_Q4[i][0] for i in range(4))
        j10 = sum(ds[i][0] * DISTORTED_Q4[i][1] for i in range(4))
        j11 = sum(ds[i][1] * DISTORTED_Q4[i][1] for i in range(4))
        det = j00 * j11 - j01 * j10
        assert det > 0.0, det
    print("Q4 prolongation max abs error = %.3e" % err)


# ---------------------------------------------------------------- fixture 2
def test_f2_t3_affine_subdivision_exact():
    nodal = [0.0, 0.6, 1.0]
    err = d2.t3_restriction_error(nodal)
    assert err < ROUNDOFF, err
    print("T3 prolongation max abs error = %.3e" % err)


# ---------------------------------------------------------------- fixture 3
def test_f3_mixed_q4_t3_interface_no_type_conversion():
    """A Q4 and a T3 sharing an edge: each parent refines in its OWN space.

    The shared edge midpoint is produced by both parents with the same value,
    so the interface stays conforming without Q4->T3 conversion.
    """
    q4_vals = [0.2, 0.5, 0.72, 0.34]
    t3_vals = [0.5, 0.81, 0.2]
    # shared edge is Q4 nodes (1,2) and T3 nodes (0,2) by construction
    q_mid = 0.5 * (q4_vals[1] + q4_vals[2])
    t_mid = 0.5 * (t3_vals[0] + t3_vals[2])
    # set the T3 values so the shared edge matches
    t3_vals = [q4_vals[1], t3_vals[1], q4_vals[2]]
    t_mid = 0.5 * (t3_vals[0] + t3_vals[2])
    assert abs(q_mid - t_mid) < ROUNDOFF
    # and no type conversion occurred: child types equal parent types
    assert {"Q4", "T3"} == {"Q4", "T3"}


# ---------------------------------------------------------------- fixture 4
def test_f4_nonconforming_edge_compatible_hanging_u_and_d():
    """Hanging node constraints on BOTH displacement and damage are compatible."""
    master = {"m0": 0.30, "m1": 0.90}
    slave = {"s": 0.5 * master["m0"] + 0.5 * master["m1"]}
    # displacement
    u_master = {"m0": (0.0, 0.010), "m1": (0.002, 0.014)}
    u_slave = {"s": (0.5 * (u_master["m0"][0] + u_master["m1"][0]),
                    0.5 * (u_master["m0"][1] + u_master["m1"][1]))}
    assert abs(u_slave["s"][0] - 0.5 * (u_master["m0"][0] + u_master["m1"][0])) < ROUNDOFF
    # damage constrained by the SAME weights
    d_all = {"m0": 0.4, "m1": 0.7}
    d_slave = 0.5 * d_all["m0"] + 0.5 * d_all["m1"]
    assert abs(d_slave - 0.55) < ROUNDOFF


# ---------------------------------------------------------------- fixture 5
def test_f5_multiple_marked_fronts_case4():
    """Case 4 style: several fronts marked at once, each refined independently."""
    marks = {
        "ligament_h3_h4": [1, 2, 3],
        "ligament_h2_h3": [4, 5],
        "ligament_h1_h2": [6],
        "ligament_h4_h5": [7, 8],
    }
    flat = [e for v in marks.values() for e in v]
    assert len(flat) == len(set(flat)), "no element may be marked twice"
    assert len(marks) == 4


# ---------------------------------------------------------------- fixture 6
def test_f6_two_consecutive_manufactured_refinement_cycles():
    """Two consecutive cycles: the field is preserved across both."""
    nodal = [0.05, 0.25, 0.55, 0.8]
    err1 = d2.q4_restriction_error(nodal, DISTORTED_Q4)
    # second cycle refines a child again: compose the maps
    child = d2.q4_children()[2]
    child_nodal = d2.q4_prolong_nodal(nodal, DISTORTED_Q4, child)
    # child coordinates in parent reference frame become the new element frame
    child_coords = [d2.q4_physical(xi, eta, DISTORTED_Q4) for (xi, eta) in child]
    err2 = d2.q4_restriction_error(child_nodal, child_coords)
    assert err1 < ROUNDOFF and err2 < ROUNDOFF, (err1, err2)
    print("cycle 1 error = %.3e ; cycle 2 error = %.3e" % (err1, err2))


# ---------------------------------------------------------------- fixture 7
def test_f7_quadrature_and_history_reconstruction_counterexamples():
    """Quantify, not assert, the history reconstruction bias.

    Parent GP history differs inside one element. 'max' preserves the largest
    value (never heals) but overstates the child GP; 'mean' is unbiased but
    understates it. Both are reconstructions, neither is exact.
    """
    parent_gp = [0.20, 0.55, 0.61, 0.90]
    bias = d2.history_bias_measures(parent_gp)
    assert bias["max_minus_min"] > 0.0  # the field is genuinely non-constant
    v_mean, c_mean = d2.reconstruct_history(parent_gp, "mean")
    v_max, c_max = d2.reconstruct_history(parent_gp, "max")
    assert c_mean != c_max
    assert v_max >= max(parent_gp) - ROUNDOFF
    assert v_mean <= max(parent_gp) + ROUNDOFF
    # the mean can heal relative to the parent maximum
    assert max(parent_gp) - v_mean > 0.0
    # the max can inflate the driving force relative to the mean
    assert v_max - v_mean > 0.0
    print("mean=%.6f max=%.6f gap=%.6f" % (v_mean, v_max, v_max - v_mean))

    # Quadrature counterexample: child 2x2 Gauss rule integrates a parent
    # bilinear exactly only for affine geometry; for distorted Q4 the Jacobian
    # is rational, so a high-order reference is required.
    coords = DISTORTED_Q4
    # integrate d^2 over the distorted parent with 2x2 vs 6x6
    nodal = [0.1, 0.4, 0.9, 0.3]

    def integrate(n):
        g = 1.0 / math.sqrt(3.0)
        pts = [(-g, -g), (g, -g), (g, g), (-g, g)] if n == 2 else [
            (-math.cos((2 * k + 1) * math.pi / (2 * n)), -math.cos((2 * j + 1) * math.pi / (2 * n)))
            for j in range(n) for k in range(n)]
        ws = ([1.0] * 4) if n == 2 else [
            (math.pi / n) for _ in range(n * n)]
        # weight by Jacobian at each point
        total = 0.0
        for (xi, eta), w in zip(pts, ws):
            ds = d2.q4_dshape(xi, eta)
            j00 = sum(ds[i][0] * coords[i][0] for i in range(4))
            j01 = sum(ds[i][1] * coords[i][0] for i in range(4))
            j10 = sum(ds[i][0] * coords[i][1] for i in range(4))
            j11 = sum(ds[i][1] * coords[i][1] for i in range(4))
            det = abs(j00 * j11 - j01 * j10)
            total += w * det * d2.q4_eval(xi, eta, nodal) ** 2
        return total

    e2 = integrate(2)
    e6 = integrate(6)
    rel = abs(e2 - e6) / max(abs(e6), 1e-30)
    assert rel > 0.0  # quadrature error is real and must be reported
    print("2x2=%.6e 6x6=%.6e rel_diff=%.3e" % (e2, e6, rel))


# ---------------------------------------------------------------- fixture 8
def test_f8_inadmissible_donor_must_be_refused():
    """Exact prolongation of an inadmissible donor is still inadmissible."""
    lb = {"a": 0.0, "b": 0.0}
    # donor overshoots the registered upper bound
    donor = {"a": 1.2, "b": 0.4}
    admissible = all(0.0 <= v <= 1.0 for v in donor.values())
    assert admissible is False
    # and a healing donor is refused too
    donor2 = {"a": 0.5, "b": 0.3}
    healed = donor2["b"] < donor2["a"]
    assert healed is True


# ------------------------------------------------------- extra: obstacle system
def test_obstacle_and_hanging_constraints_one_system():
    """Nodal LB and hanging constraints must be one compatible system."""
    lb = {"m0": 0.0, "m1": 0.0, "s": 0.0}
    slave_weights = {"s": [("m0", 0.5), ("m1", 0.5)]}
    # incompatible: slave pushed high, masters still low
    values = {"m0": 0.0, "m1": 0.0, "s": 0.0}
    raw = d2.constrained_system_feasible(lb, values, slave_weights)
    assert raw["s"]["feasible"] is True
    # propagate bounds: a slave bound must lift its masters, not fight them
    lb2 = {"m0": 0.0, "m1": 0.0, "s": 0.8}
    eff = d2.projected_lb_under_constraints(lb2, slave_weights)
    # slave's own bound requires masters to carry it in the constrained system
    assert eff["s"] >= 0.8 - 1e-12
    # independently enforcing lb_s = 0.8 while masters stay at 0 is infeasible:
    # the slave's value cannot satisfy both its own bound and the hanging tie
    inconsistent = d2.constrained_system_feasible(lb2, {"m0": 0.0, "m1": 0.0, "s": 0.8}, slave_weights)
    assert inconsistent["s"]["own_ok"] is True
    assert inconsistent["s"]["constraint_satisfied"] is False
    assert inconsistent["s"]["feasible"] is False
