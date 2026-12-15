# -*- coding: utf-8 -*-
"""IRR-T02 corrected manufactured operative-obstacle fixtures (ORCH57-F02/F04).

The V5 acceptance fixture compared two lower bounds (0.15, 0.85) against a free
solution that already exceeded both, so both bounds were INACTIVE and an
implementation with no obstacle was indistinguishable from one with an obstacle
(ORCH57-E03).  This module constructs Q4 and T3 fixtures in which the
unconstrained (free) nodal damage is deliberately BELOW the imposed nodal lower
bound, plus inactive, transition and upper-bound cases, and compares against an
INDEPENDENTLY solved constrained reference problem.

Independent reference: the strictly convex constrained QP
    min  1/2 u' K u - F' u    subject to   D_lb <= u <= 1
is solved by exhaustive active-set enumeration (3^n sign patterns with exact KKT
verification), which is independent of any penalty / augmented-Lagrangian
implementation of the constraint.

Offline only: no Abaqus, no solver execution, no source modification.
"""

import itertools
import os
import sys
from collections import OrderedDict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import irr_common as C  # noqa: E402
import c07_v5_operative_and_closure as v5main  # noqa: E402  (read-only reuse)

L0 = C.L0
GC = C.GC
KFU = v5main.phase_element_system   # frozen-UEL-exact element K, F (audited in V5)


def assemble(nodes, elements):
    """Global K, F by direct assembly of frozen-UEL element matrices."""
    n = len(nodes)
    K = np.zeros((n, n))
    F = np.zeros(n)
    for e in elements:
        co = [nodes[i] for i in e["conn"]]
        Ke, Fe = KFU(e["jtype"], co, e["H_gp"], L0, GC)
        idx = list(e["conn"])
        for a in range(len(idx)):
            F[idx[a]] += Fe[a]
            for b in range(len(idx)):
                K[idx[a], idx[b]] += Ke[a, b]
    return K, F


def _kkt_ok(K, F, u, dl, du, tol=1e-10):
    g = K @ u - F
    states = []
    for i in range(len(u)):
        at_low = abs(u[i] - dl[i]) <= 1e-12
        at_high = abs(u[i] - du[i]) <= 1e-12
        if at_low and not at_high:
            if g[i] < -tol:
                return False, None
            states.append("L")
        elif at_high and not at_low:
            if g[i] > tol:
                return False, None
            states.append("U")
        elif at_low and at_high:
            states.append("LU")
        else:
            if abs(g[i]) > tol:
                return False, None
            states.append("F")
    return True, states


def active_set_reference(K, F, dl, du, tol=1e-10):
    """Exact constrained reference by exhaustive active-set enumeration."""
    K = np.asarray(K, float)
    F = np.asarray(F, float)
    dl = np.asarray(dl, float)
    du = np.asarray(du, float)
    n = len(F)
    best = None
    enumerated = 0
    for combo in itertools.product(("F", "L", "U"), repeat=n):
        enumerated += 1
        free = [i for i, s in enumerate(combo) if s == "F"]
        const = [i for i, s in enumerate(combo) if s != "F"]
        u = np.zeros(n)
        for i in const:
            u[i] = dl[i] if combo[i] == "L" else du[i]
        if free:
            rhs = F[free]
            if const:
                rhs = rhs - K[np.ix_(free, const)] @ u[const]
            try:
                uf = np.linalg.solve(K[np.ix_(free, free)], rhs)
            except np.linalg.LinAlgError:
                continue
            for k, i in enumerate(free):
                u[i] = uf[k]
        if np.any(u < dl - 1e-12) or np.any(u > du + 1e-12):
            continue
        ok, states = _kkt_ok(K, F, u, dl, du, tol=tol)
        if not ok:
            continue
        val = 0.5 * float(u @ K @ u) - float(F @ u)
        if best is None or val < best["objective"] - 1e-15:
            best = {"u": u.copy(), "states": states, "objective": val}
    if best is None:
        raise RuntimeError("active-set reference failed: no feasible KKT point")
    best["n_states_enumerated"] = enumerated
    return best


def r5_penalty_reference(K, F, dl, gamma=10.0, delta_pen=1e-4):
    """Replication of the illustrative r5 penalty lower-bound treatment
    (c07_v5_operative_and_closure.r5_penalty_solution) used ONLY as a diagnostic
    control.  r5 enforces no upper bound."""
    from scipy.optimize import root
    K = np.asarray(K, float)
    F = np.asarray(F, float)
    dl = np.asarray(dl, float)
    n = len(F)

    def residual(U):
        r = F - K @ U
        for i in range(n):
            diff = dl[i] - U[i]
            if diff > 0.0:
                if diff < delta_pen:
                    r[i] += (gamma / (2.0 * delta_pen)) * diff * diff
                else:
                    r[i] += gamma * (diff - 0.5 * delta_pen)
        return r

    sol = root(residual, np.full(n, 0.5), method="hybr")
    return sol.x, bool(sol.success)


def _single(etype, jtype, gname, coords, cls, H_gp, D_lb, note, fid):
    n = len(coords)
    return OrderedDict([
        ("id", fid),
        ("element_class", etype),
        ("geometry", gname),
        ("class", cls),
        ("nodes", [list(map(float, c)) for c in coords]),
        ("elements", [{"jtype": jtype, "conn": list(range(n)), "H_gp": list(H_gp)}]),
        ("D_lb", list(D_lb)),
        ("D_ub", [1.0] * n),
        ("note", note),
    ])


UNIT_Q = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
DIST_Q = [(0.0, 0.0), (1.1, 0.05), (0.95, 1.05), (-0.05, 0.9)]
UNIT_T = [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)]
SKEW_T = [(0.0, 0.0), (1.2, 0.1), (0.1, 0.9)]

# two-T3 patch (shared nodes 2,3): deliberately supports BOTH bounds at once
PATCH_T_NODES = [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (1.0, 1.2)]
PATCH_T_ELEMS = [
    {"jtype": 3, "conn": [0, 1, 2], "H_gp": [4000.0]},
    {"jtype": 3, "conn": [1, 3, 2], "H_gp": [0.002]},
]

H_UNIFORM_STD = [0.004, 0.004, 0.004, 0.004]     # quad: 2H = gc/l0  =>  u_free = 0.5
H_UNIFORM_TRI = [0.004]
H_Q4_UPPER = [60.0, 60.0, 0.001, 0.001]          # u_free = [1.210572, 1.210572, 0.213729, 0.213729]


def build_fixtures():
    specs = []
    geoms = [
        ("Q4", 1, "unit_square", UNIT_Q, H_UNIFORM_STD),
        ("Q4", 1, "distorted_quad", DIST_Q, H_UNIFORM_STD),
        ("T3", 3, "unit_triangle", UNIT_T, H_UNIFORM_TRI),
        ("T3", 3, "skewed_triangle", SKEW_T, H_UNIFORM_TRI),
    ]
    for (etype, jtype, gname, coords, hstd) in geoms:
        n = len(coords)
        base = "%s_%s" % (etype, gname)
        specs.append(_single(etype, jtype, gname, coords, "INACTIVE", hstd, [0.20] * n,
                             "lower bound far below the free damage: the obstacle must be "
                             "inactive and the constrained solution must equal the free solution",
                             base + "_INACTIVE_LOW"))
        specs.append(_single(etype, jtype, gname, coords, "INACTIVE", hstd, [0.45] * n,
                             "second inactive bound, paired with INACTIVE_LOW: insensitivity "
                             "while inactive (the only regime exercised by the V5 fixture)",
                             base + "_INACTIVE_HIGH"))
        specs.append(_single(etype, jtype, gname, coords,
                             "ACTIVE_LOWER_TRANSITION", hstd, [0.60] * n,
                             "free damage 0.5 < D_lb 0.60: obstacle genuinely active",
                             base + "_ACTIVE_LOWER_0P60"))
        specs.append(_single(etype, jtype, gname, coords, "ACTIVE_LOWER", hstd, [0.85] * n,
                             "free damage 0.5 < D_lb 0.85: obstacle genuinely active; paired "
                             "with ACTIVE_LOWER_0P60 to demonstrate obstacle sensitivity",
                             base + "_ACTIVE_LOWER_0P85"))
        specs.append(_single(etype, jtype, gname, coords, "TRANSITION_ACTIVE_SET", hstd,
                             [0.85] + [0.20] * (n - 1),
                             "heterogeneous obstacle: node 1 at its lower bound, remaining "
                             "nodes free (transition regime of the active set)",
                             base + "_TRANSITION_MIXED"))
        specs.append(_single(etype, jtype, gname, coords, "TRANSITION_NEAR_ACTIVE", hstd,
                             [0.5 + 1.0e-9] + [0.20] * (n - 1),
                             "lower bound 1e-9 above the free damage: barely active; used to "
                             "check semismooth residual/tangent continuity",
                             base + "_TRANSITION_NEAR_ACTIVE"))
        specs.append(_single(etype, jtype, gname, coords, "TRANSITION_NEAR_INACTIVE", hstd,
                             [0.5 - 1.0e-9] + [0.20] * (n - 1),
                             "lower bound 1e-9 below the free damage: barely inactive",
                             base + "_TRANSITION_NEAR_INACTIVE"))
    # upper-bound fixtures
    specs.append(_single("Q4", 1, "unit_square", UNIT_Q, "ACTIVE_UPPER", H_Q4_UPPER, [0.05] * 4,
                         "heterogeneous GP history drives the free nodal damage to 1.2106 > 1; "
                         "the constrained reference clips it at 1 (ORCH57-F04)",
                         "Q4_unit_square_UPPER_BOUND"))
    specs.append(_single("Q4", 1, "distorted_quad", DIST_Q, "ACTIVE_UPPER", H_Q4_UPPER, [0.05] * 4,
                         "distorted quad, free damage above 1; upper bound active",
                         "Q4_distorted_quad_UPPER_BOUND"))
    specs.append(OrderedDict([
        ("id", "T3_two_element_patch_UPPER_AND_LOWER"),
        ("element_class", "T3"),
        ("geometry", "two_triangle_patch"),
        ("class", "ACTIVE_UPPER_AND_LOWER"),
        ("nodes", [list(map(float, c)) for c in PATCH_T_NODES]),
        ("elements", PATCH_T_ELEMS),
        ("D_lb", [0.05, 0.05, 0.05, 0.05]),
        ("D_ub", [1.0, 1.0, 1.0, 1.0]),
        ("note", "two shared-node T3 elements with heterogeneous GP history: the free solution "
                 "is [1.43998, 0.84001, 0.72001, -0.02396], i.e. simultaneously above the upper "
                 "bound and below the lower bound at different nodes (single-element uniform-H "
                 "T3 can never exceed 1, which is itself a documented fixture limitation)"),
    ]))
    return specs


def mixed_patch():
    """Mixed Q4/T3 patch with a shared edge (nodes 2-3): Q4 (1,2,3,4) + T3 (2,5,3)."""
    nodes = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0), (1.75, 0.5)]
    elems = [
        {"jtype": 1, "conn": [0, 1, 2, 3], "H_gp": [0.004, 0.004, 0.004, 0.004]},
        {"jtype": 3, "conn": [1, 4, 2], "H_gp": [0.004]},
    ]
    return OrderedDict([
        ("id", "MIXED_Q4_T3_patch_SHARED_EDGE"),
        ("element_class", "MIXED_Q4_T3"),
        ("geometry", "quad_plus_triangle_patch"),
        ("class", "ACTIVE_LOWER_MIXED_ABI"),
        ("nodes", [list(map(float, c)) for c in nodes]),
        ("elements", elems),
        ("D_lb", [0.85, 0.20, 0.30, 0.20, 0.75]),
        ("D_ub", [1.0] * 5),
        ("note", "one Q4 and one T3 sharing edge nodes 2-3 with heterogeneous lower bounds: "
                 "shared-node obstacle assembly must be single-valued at global nodes 2 and 3 "
                 "(ORCH57-F06); free damage is 0.5 everywhere so nodes 1,3,5 are active"),
    ])


def evaluate_fixture(spec):
    nodes = spec["nodes"]
    elems = spec["elements"]
    n = len(nodes)
    K, F = assemble(nodes, elems)
    dl = np.array(spec["D_lb"], float)
    du = np.array(spec["D_ub"], float)
    u_free = np.linalg.solve(K, F)
    ref = active_set_reference(K, F, dl, du)
    u_ref = ref["u"]
    pen_u, pen_ok = r5_penalty_reference(K, F, dl)
    out = OrderedDict()
    out["id"] = spec["id"]
    out["element_class"] = spec["element_class"]
    out["geometry"] = spec["geometry"]
    out["class"] = spec["class"]
    out["note"] = spec["note"]
    out["nodes"] = spec["nodes"]
    out["elements"] = elems
    out["D_lb"] = [float(v) for v in dl]
    out["D_ub"] = [float(v) for v in du]
    out["K"] = [[float(x) for x in row] for row in K]
    out["F"] = [float(v) for v in F]
    out["u_free"] = [float(v) for v in u_free]
    out["u_free_max"] = float(np.max(u_free))
    out["u_free_min"] = float(np.min(u_free))
    out["u_reference"] = [float(v) for v in u_ref]
    out["reference_active_states"] = ref["states"]
    out["reference_objective"] = float(ref["objective"])
    out["reference_n_states_enumerated"] = int(ref["n_states_enumerated"])
    out["reference_solution_method"] = "exhaustive active-set enumeration + exact KKT check"
    out["admissibility"] = {
        "min_u_ref_minus_D_lb": float(np.min(u_ref - dl)),
        "max_u_ref_minus_1": float(np.max(u_ref - 1.0)),
        "lower_bound_satisfied": bool(np.min(u_ref - dl) >= -1e-14),
        "upper_bound_satisfied": bool(np.max(u_ref - 1.0) <= 1e-14),
    }
    out["free_violates_lower_bound"] = bool(np.min(u_free - dl) < -1e-12)
    out["free_violates_upper_bound"] = bool(np.max(u_free - 1.0) > 1e-12)
    out["obstacle_gain_over_free"] = float(np.max(u_ref - u_free))
    out["obstacle_actually_active"] = bool(np.max(u_ref - u_free) > 1e-12
                                           or np.min(u_ref - u_free) < -1e-12)
    out["n_active_lower"] = int(sum(1 for s in ref["states"] if s in ("L", "LU")))
    out["n_active_upper"] = int(sum(1 for s in ref["states"] if s in ("U", "LU")))
    out["n_free_unknowns"] = int(sum(1 for s in ref["states"] if s == "F"))
    out["r5_penalty_control"] = {
        "u": [float(v) for v in pen_u],
        "converged_hybr": bool(pen_ok),
        "lower_bound_violation": float(max(0.0, np.max(dl - pen_u))),
        "upper_bound_violation": float(max(0.0, np.max(pen_u - du))),
        "registered_tolerance": C.TOL,
        "violation_over_tolerance_ratio": float(max(0.0, np.max(dl - pen_u)) / C.TOL),
        "note": "illustrative r5 penalty treatment (gamma=10, delta=1e-4), diagnostic only; "
                "r5 has no upper bound and is not qualified",
    }
    return out


def main():
    specs = build_fixtures()
    specs.append(mixed_patch())
    results = []
    for s in specs:
        r = evaluate_fixture(s)
        results.append(r)
        print("%-46s free=[%s] ref=[%s] active=%s" % (
            r["id"],
            ",".join("%.6f" % v for v in r["u_free"]),
            ",".join("%.6f" % v for v in r["u_reference"]),
            r["obstacle_actually_active"]), flush=True)

    byid = {r["id"]: r for r in results}
    sens = []
    for base in ("Q4_unit_square", "Q4_distorted_quad", "T3_unit_triangle", "T3_skewed_triangle"):
        a = byid["%s_ACTIVE_LOWER_0P60" % base]
        b = byid["%s_ACTIVE_LOWER_0P85" % base]
        i1 = byid["%s_INACTIVE_LOW" % base]
        i2 = byid["%s_INACTIVE_HIGH" % base]
        sens.append(OrderedDict([
            ("fixture_base", base),
            ("active_pair", [a["id"], b["id"]]),
            ("max_abs_u_diff_active",
             float(np.max(np.abs(np.array(a["u_reference"]) - np.array(b["u_reference"]))))),
            ("inactive_pair", [i1["id"], i2["id"]]),
            ("max_abs_u_diff_inactive",
             float(np.max(np.abs(np.array(i1["u_reference"]) - np.array(i2["u_reference"]))))),
            ("inactive_solution_equals_free", bool(
                np.max(np.abs(np.array(i1["u_reference"]) - np.array(i1["u_free"]))) <= 1e-14)),
            ("obstacle_sensitivity_demonstrated", bool(
                np.max(np.abs(np.array(a["u_reference"]) - np.array(b["u_reference"]))) > 1e-3)),
        ]))

    # upper-bound audit: report the free-solution upper-bound violation of the V5 fixture
    v5_free = [0.9994851167482073, 0.9999407900767491, 0.9999131119835925, 1.0000851030080222]
    out = OrderedDict()
    out["record"] = "IRR_T02_MANUFACTURED_ACTIVE_OBSTACLE_FIXTURES"
    out["operation_id"] = "METHOD_C_SHARED_OPERATIVE_IRREVERSIBILITY_EXPERIMENTAL_CLOSURE_V1"
    out["executor_agent"] = "AGENT_1"
    out["pbs_this_operation"] = 0
    out["addressed_findings"] = ["ORCH57-F02", "ORCH57-F04", "ORCH57-E03"]
    out["prior_fixture_limitation"] = OrderedDict([
        ("artifact", "results/validation/case3_orchestration/agent1_c07_v5/"
                     "C07_V5_MANUFACTURED_OPERATIVE_STATE_REGRESSION.json"),
        ("stated_obstacles_compared", [0.15, 0.85]),
        ("reported_operative_U_A", v5_free),
        ("max_reported_operative_U", max(v5_free)),
        ("limitation",
         "The V5 manufactured Q4/T3 fixture used committed H = [12.5, 30, 55, 80] MPa (quad) and "
         "H = [42, 42, 42] MPa (tri), for which the unconstrained frozen-UEL solution already "
         "exceeds 0.9995 at every node.  Both tested lower bounds (0.15 and 0.85) were therefore "
         "INACTIVE, so the comparison could not distinguish an obstacle-enforcing implementation "
         "from one without an obstacle (ORCH57-E03).  It also recorded a nodal phase value "
         "1.0000851 > 1, i.e. an unaudited upper-bound inadmissibility (ORCH57-F04)."),
        ("preserved_unchanged", True),
        ("v5_record_modified", False),
    ])
    out["independent_reference_method"] = OrderedDict([
        ("problem", "min 1/2 u' K u - F' u  subject to  D_lb <= u <= 1"),
        ("solver", "exhaustive active-set enumeration (3^n sign patterns) with exact KKT "
                   "verification of each candidate; independent of any penalty or "
                   "augmented-Lagrangian implementation of the constraint"),
        ("element_matrices", "K, F from c07_v5_operative_and_closure.phase_element_system "
                             "(frozen-UEL-exact Q4 2x2 / T3 1-point assembly, audited in V5)"),
        ("properties", {"E_L0": L0, "E_GC": GC,
                        "free_solution_uniform_H": "u_free = 2H/(gc/l0 + 2H) = 0.5 at H = 0.004"}),
    ])
    out["fixtures"] = results
    out["obstacle_sensitivity"] = sens
    out["counts"] = OrderedDict([
        ("n_fixtures", len(results)),
        ("n_obstacle_actually_active", sum(1 for r in results if r["obstacle_actually_active"])),
        ("n_quad_only", sum(1 for r in results if r["element_class"] == "Q4")),
        ("n_tri_only", sum(1 for r in results if r["element_class"] == "T3")),
        ("n_mixed", sum(1 for r in results if r["element_class"] == "MIXED_Q4_T3")),
        ("n_free_below_lower_bound", sum(1 for r in results if r["free_violates_lower_bound"])),
        ("n_free_above_upper_bound", sum(1 for r in results if r["free_violates_upper_bound"])),
        ("n_lower_active", sum(1 for r in results if r["n_active_lower"] > 0)),
        ("n_upper_active", sum(1 for r in results if r["n_active_upper"] > 0)),
        ("all_reference_admissible", bool(all(r["admissibility"]["lower_bound_satisfied"]
                                              and r["admissibility"]["upper_bound_satisfied"]
                                              for r in results))),
        ("r5_penalty_max_lower_violation",
         max(r["r5_penalty_control"]["lower_bound_violation"] for r in results)),
        ("r5_penalty_max_upper_violation",
         max(r["r5_penalty_control"]["upper_bound_violation"] for r in results)),
        ("r5_penalty_max_violation_over_tol",
         max(r["r5_penalty_control"]["violation_over_tolerance_ratio"] for r in results)),
    ])
    p = os.path.join(C.IRRDIR, "IRR_T02_MANUFACTURED_ACTIVE_OBSTACLE_FIXTURES.json")
    sha = C.dump_json(p, out)
    print("WROTE", C.rp(p), sha)
    return 0


if __name__ == "__main__":
    sys.exit(main())
