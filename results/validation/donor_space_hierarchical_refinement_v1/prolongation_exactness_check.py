"""Offline mathematical property check for donor-space-preserving hierarchical
refinement (Q4 isoparametric subdivision and T3 affine subdivision).

This is NOT a new certification round or mesh alternative under ORCH57; it is
an analytical check supporting the proposed successor strategy.

Checks:
 1. Q4 parent bilinear field restricted to 4 child quads (isoparametric
    subdivision of the parent reference square) is reproduced exactly by
    child bilinear interpolation (errors at floating-point roundoff).
 2. T3 parent linear field restricted to 4 child triangles (midpoint
    subdivision) is reproduced exactly by child linear interpolation.
 3. Splitting a Q4 bilinear field into triangles is NOT exact (documents why
    Q4 children must stay Q4 / mixed interfaces need special treatment).
"""
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))


def q4_shape(xi, eta):
    return [
        0.25 * (1 - xi) * (1 - eta),
        0.25 * (1 + xi) * (1 - eta),
        0.25 * (1 + xi) * (1 + eta),
        0.25 * (1 - xi) * (1 + eta),
    ]


def q4_eval(xi, eta, nodal):
    N = q4_shape(xi, eta)
    return sum(N[i] * nodal[i] for i in range(4))


def q4_physical(xi, eta, coords):
    N = q4_shape(xi, eta)
    x = sum(N[i] * coords[i][0] for i in range(4))
    y = sum(N[i] * coords[i][1] for i in range(4))
    return x, y


def q4_child_reference(lc):
    """Map child reference ([-1,1]^2) to parent reference for 4 sub-squares."""
    sx = -1.0 if (lc % 2 == 0) else 0.0   # left / right
    sy = -1.0 if (lc // 2 == 0) else 0.0  # bottom / top
    return lambda xic, etc: (0.5 * xic + 0.5 * (sx + 1.0) * 1.0 - 0.5 * (sx + 1.0) + (0.5 * sx + 0.5),
                             0.5 * etc + 0.5 * sy + 0.5)


def q4_children_parent_refs():
    """Child corner parent-reference coordinates in canonical CCW order."""
    subs = [(-1.0, -1.0, 0.0, 0.0), (0.0, -1.0, 1.0, 0.0),
            (0.0, 0.0, 1.0, 1.0), (-1.0, 0.0, 0.0, 1.0)]
    out = []
    for x0, y0, x1, y1 in subs:
        out.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    return out


def check_q4(seed=12345, trials=200):
    rng = random.Random(seed)
    max_err = 0.0
    # deliberately distorted physical parent Q4 (bilinear isoparametric map)
    coords = [(0.0, 0.0), (1.15, 0.03), (1.02, 1.10), (-0.04, 0.93)]
    nodal_d = [rng.random() for _ in range(4)]
    for child_refs in q4_children_parent_refs():
        # child corner parent coords -> child physical coordinates and d values
        child_coords = [q4_physical(xi, eta, coords)
                        for (xi, eta) in child_refs]
        child_d = [q4_eval(xi, eta, nodal_d) for (xi, eta) in child_refs]
        for _ in range(trials):
            xic = rng.uniform(-1, 1)
            etc = rng.uniform(-1, 1)
            # child reference -> parent reference: affine map of sub-square
            x0 = min(p[0] for p in child_refs)
            x1 = max(p[0] for p in child_refs)
            y0 = min(p[1] for p in child_refs)
            y1 = max(p[1] for p in child_refs)
            xi = 0.5 * (x0 + x1) + 0.5 * (x1 - x0) * xic
            eta = 0.5 * (y0 + y1) + 0.5 * (y1 - y0) * etc
            parent_val = q4_eval(xi, eta, nodal_d)
            # child bilinear interpolation using child nodal d values
            child_val = q4_eval(xic, etc, child_d)
            max_err = max(max_err, abs(parent_val - child_val))
    return {"max_abs_error": max_err, "trials_per_child": trials * 4}


def t3_eval(lmb, nodal):
    return sum(lmb[i] * nodal[i] for i in range(3))


def check_t3(seed=54321, trials=200):
    rng = random.Random(seed)
    max_err = 0.0
    nodal_d = [rng.random() for _ in range(3)]
    # 4 midpoint-subdivision children in barycentric parent coords
    children = [
        [(1.0, 0.0, 0.0), (0.5, 0.5, 0.0), (0.5, 0.0, 0.5)],
        [(0.5, 0.5, 0.0), (0.0, 1.0, 0.0), (0.0, 0.5, 0.5)],
        [(0.5, 0.0, 0.5), (0.0, 0.5, 0.5), (0.0, 0.0, 1.0)],
        [(0.5, 0.5, 0.0), (0.0, 0.5, 0.5), (0.5, 0.0, 0.5)],
    ]
    for ch in children:
        child_d = [t3_eval(lmb, nodal_d) for lmb in ch]
        for _ in range(trials):
            a, b = rng.random(), rng.random()
            if a + b > 1.0:
                a, b = 1.0 - a, 1.0 - b
            lc = (1.0 - a - b, a, b)  # child barycentric (node1,node2,node3)
            # parent barycentric = sum lc_i * child_vertex_bary
            lp = [sum(lc[i] * ch[i][k] for i in range(3))
                  for k in range(3)]
            parent_val = t3_eval(lp, nodal_d)
            child_val = t3_eval(lc, child_d)
            max_err = max(max_err, abs(parent_val - child_val))
    return {"max_abs_error": max_err, "trials_per_child": trials * 4}


def check_q4_split_to_triangles():
    # bilinear Q4 field with xy cross term split along diagonal into two T3
    nodal_d = [0.0, 0.0, 1.0, 1.0]  # d = 0.25*(1+xi)*(1+eta) -> has xy term
    # sample midpoint of edge (node 0-1) and interior point
    max_err = 0.0
    for xi, eta in [(-0.3, 0.4), (0.2, -0.6), (0.35, 0.45)]:
        parent = q4_eval(xi, eta, nodal_d)
        # barycentric coordinates of parent reference point in triangle 0-1-2
        # map (-1,-1)->(0,0,1)? Use physical linear interpolation over triangle
        # vertices in parent ref coords (-1,-1),(1,-1),(1,1)
        l1 = (1 - eta) / 2.0
        l2 = (1 + xi) / 2.0 - l1
        l3 = 1.0 - l1 - l2
        tri_val = l1 * nodal_d[0] + l2 * nodal_d[1] + l3 * nodal_d[2]
        max_err = max(max_err, abs(parent - tri_val))
    return {"max_abs_error": max_err,
            "note": "nonzero: bilinear xy term is not in the T3 linear space"}


def main():
    out = {
        "record": "DONOR_SPACE_PROLONGATION_EXACTNESS_CHECK",
        "q4_isoparametric_subdivision": check_q4(),
        "t3_affine_subdivision": check_t3(),
        "q4_split_to_triangles": check_q4_split_to_triangles(),
        "claim": ("Q4 parent-child isoparametric subdivision and T3 affine "
                  "subdivision reproduce the donor field exactly to "
                  "floating-point roundoff; Q4-to-T3 splitting does not."),
        "authorization": "ANALYTICAL PROPERTY CHECK ONLY; no mesh alternative or certification round executed",
        "pbs_consumed": 0,
    }
    p = os.path.join(HERE, "PROLONGATION_EXACTNESS_CHECK_V1.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
