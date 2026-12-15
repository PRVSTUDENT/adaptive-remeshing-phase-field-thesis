# -*- coding: utf-8 -*-
"""IRR-T10 bounded STRONGER continuum certification (ORCH57-F08).

Replaces the V5 conservative *element-level* first-order Lipschitz bound by a
LOCAL difference-field bound plus adaptive subdivision of the receiver/donor
element-pair intersection polygons.

Method (per convex intersection polygon P of receiver element R and donor
element D):

  1. delta(x) = d_rec^FE(x) - d_don^FE(x) on P.
  2. A convex cell C (subset of P) with centroid c and radius
     r = max over vertices v of |v - c| satisfies, for every x in C,
           delta(x) >= delta(c) - L(C) * r - fp_margin
     with L(C) a rigorous bound on |grad delta| over C:
       * Q4: preimage box of C (vertex preimages padded by |grad xi|_el * 2r,
         clamped to [-1,1]^2).  On such a box every entry of J is affine in one
         local coordinate and det(J) is bilinear, so max|J| and min det(J) are
         attained at box corners (rigorous).  ||invJ||_F <= sqrt(2) max|J| /
         min det(J) and |(d_xi, d_eta)| is bounded by the affine extremes of
         the local derivatives over the box.  If min det(J) <= 0 on the box the
         cell is UNRESOLVED (fail closed).
       * T3: the field is affine; the gradient is exact.
     When the receiver and donor element are the SAME element (identical global
     connectivity and coordinates) the difference delta is itself a single
     Q4/T3 field with nodal values (d_rec - d_don), so no triangle-inequality
     loss is incurred.
  3. Cell classification:
        delta(c) < -TOL - fp  -> CERTIFIED_FAIL with explicit witness point
        lower bound >= -TOL   -> CERTIFIED_PASS, whole cell area credited
        otherwise             -> split the cell through its centroid
                                 perpendicular to its longer bounding-box axis
                                 and recurse until the registered subdivision /
                                 leaf / wall-clock limits are reached; the
                                 remaining area is reported UNRESOLVED.

T3-T3 pairs are exact in one shot (delta affine, minimum at a vertex).

Registered limits are read from IRR_T10_REGISTERED_CERTIFICATION_LIMITS.json,
which is written BEFORE any certification execution.
"""

import json
import math
import os
import sys
import time
from collections import OrderedDict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import irr_common as C  # noqa: E402
import c07_v5_transfer_core as core  # noqa: E402

TOL = C.TOL
FP_MARGIN = 1.0e-13
LIMITS_PATH = os.path.join(C.IRRDIR, "IRR_T10_REGISTERED_CERTIFICATION_LIMITS.json")

DEFAULT_LIMITS = OrderedDict([
    ("record", "IRR_T10_REGISTERED_CERTIFICATION_LIMITS"),
    ("registered_before_execution", True),
    ("operation_id", "METHOD_C_SHARED_OPERATIVE_IRREVERSIBILITY_EXPERIMENTAL_CLOSURE_V1"),
    ("max_subdivision_depth", 20),
    ("max_leaves_per_pair", 1024),
    ("max_total_leaves_per_case", 1500000),
    ("max_wall_clock_seconds_per_case", 1800),
    ("max_wall_clock_seconds_total", 5400),
    ("registered_damage_tolerance", 1.0e-7),
    ("threshold_changed", False),
    ("fp_safety", OrderedDict([
        ("fp_margin_absolute", FP_MARGIN),
        ("jacobian_det_safety_factor", 0.999999),
        ("derivative_safety_factor", 1.000001),
        ("note", "lower bounds are made strictly more conservative by these factors; "
                 "fp_margin_absolute is subtracted from every certified lower bound"),
    ])),
    ("note", "When any limit is reached the remaining area is reported UNRESOLVED.  "
             "No limit is ever reported as certification."),
])


def ensure_limits():
    if not os.path.isfile(LIMITS_PATH):
        C.dump_json(LIMITS_PATH, DEFAULT_LIMITS)
    with open(LIMITS_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------------------
# scalar geometry
# ---------------------------------------------------------------------------
def q_inv(x0, y0, x1, y1, x2, y2, x3, y3, px, py, maxit=25):
    """Scalar inverse bilinear map.

    NOTE (fix of a latent V5 defect): c07_v5_transfer_core.inv_quad initialises
    det = 0.0 and updates it only AFTER the convergence test inside the loop, so
    a point that converges on the first check (e.g. exactly the element centre
    (xi,eta) = (0,0)) returns det = 0.0 and is wrongly reported as
    non-converged.  Here det and the residual are always evaluated at the final
    iterate; acceptance semantics (resid < 1e-8 and det > 0) are unchanged.
    """
    xi = 0.0
    eta = 0.0
    for _ in range(maxit):
        a = 0.25 * (1 - xi) * (1 - eta)
        b = 0.25 * (1 + xi) * (1 - eta)
        cc = 0.25 * (1 + xi) * (1 + eta)
        e = 0.25 * (1 - xi) * (1 + eta)
        rx = a * x0 + b * x1 + cc * x2 + e * x3 - px
        ry = a * y0 + b * y1 + cc * y2 + e * y3 - py
        if abs(rx) < 1e-13 and abs(ry) < 1e-13:
            break
        j00 = -0.25 * (1 - eta) * x0 + 0.25 * (1 - eta) * x1 + 0.25 * (1 + eta) * x2 - 0.25 * (1 + eta) * x3
        j01 = -0.25 * (1 - xi) * x0 - 0.25 * (1 + xi) * x1 + 0.25 * (1 + xi) * x2 + 0.25 * (1 - xi) * x3
        j10 = -0.25 * (1 - eta) * y0 + 0.25 * (1 - eta) * y1 + 0.25 * (1 + eta) * y2 - 0.25 * (1 + eta) * y3
        j11 = -0.25 * (1 - xi) * y0 - 0.25 * (1 + xi) * y1 + 0.25 * (1 + xi) * y2 + 0.25 * (1 - xi) * y3
        det = j00 * j11 - j01 * j10
        if abs(det) < 1e-18:
            return 0.0, 0.0, False, float("inf"), 0.0
        xi -= (j11 * rx - j01 * ry) / det
        eta -= (-j10 * rx + j00 * ry) / det
    a = 0.25 * (1 - xi) * (1 - eta)
    b = 0.25 * (1 + xi) * (1 - eta)
    cc = 0.25 * (1 + xi) * (1 + eta)
    e = 0.25 * (1 - xi) * (1 + eta)
    rx = a * x0 + b * x1 + cc * x2 + e * x3 - px
    ry = a * y0 + b * y1 + cc * y2 + e * y3 - py
    j00 = -0.25 * (1 - eta) * x0 + 0.25 * (1 - eta) * x1 + 0.25 * (1 + eta) * x2 - 0.25 * (1 + eta) * x3
    j01 = -0.25 * (1 - xi) * x0 - 0.25 * (1 + xi) * x1 + 0.25 * (1 + xi) * x2 + 0.25 * (1 - xi) * x3
    j10 = -0.25 * (1 - eta) * y0 + 0.25 * (1 - eta) * y1 + 0.25 * (1 + eta) * y2 - 0.25 * (1 + eta) * y3
    j11 = -0.25 * (1 - xi) * y0 - 0.25 * (1 + xi) * y1 + 0.25 * (1 + xi) * y2 + 0.25 * (1 - xi) * y3
    det = j00 * j11 - j01 * j10
    resid = max(abs(rx), abs(ry))
    conv = resid < 1e-8 and det > 0.0
    return xi, eta, conv, resid, det


def tri_bary(x0, y0, x1, y1, x2, y2, px, py):
    det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if abs(det) < 1e-18:
        return 0.0, 0.0, 0.0, False, 0.0
    l1 = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / det
    l2 = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / det
    l0 = 1.0 - l1 - l2
    return l0, l1, l2, (min(l0, l1, l2) >= -1e-6), det


def poly_area(p):
    s = 0.0
    n = len(p)
    for i in range(n):
        x0, y0 = p[i]
        x1, y1 = p[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return 0.5 * s


def clip_halfplane(poly, px, py, nx, ny):
    """Clip a convex polygon by the half-plane (x - p).n >= 0."""
    out = []
    k = len(poly)
    for i in range(k):
        a = poly[i]
        b = poly[(i + 1) % k]
        da = (a[0] - px) * nx + (a[1] - py) * ny
        db = (b[0] - px) * nx + (b[1] - py) * ny
        if da >= 0.0:
            out.append((a[0], a[1]))
        if (da > 0.0 and db < 0.0) or (da < 0.0 and db > 0.0):
            t = da / (da - db)
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
    return out


def split_cell(poly, cx, cy, w0, w1):
    if w0 >= w1:
        n = (1.0, 0.0)
    else:
        n = (0.0, 1.0)
    a = clip_halfplane(poly, cx, cy, n[0], n[1])
    b = clip_halfplane(poly, cx, cy, -n[0], -n[1])
    out = []
    if len(a) >= 3:
        out.append(a)
    if len(b) >= 3:
        out.append(b)
    return out


# ---------------------------------------------------------------------------
# element contexts
# ---------------------------------------------------------------------------
class Q4Elem(object):
    __slots__ = ("x", "y", "d", "ok", "maxJ", "minDet", "gxi")

    def __init__(self, coords, d):
        self.x = [float(c[0]) for c in coords]
        self.y = [float(c[1]) for c in coords]
        self.d = [float(v) for v in d]
        mj, md = _q_box_jac(self.x, self.y, -1.0, 1.0, -1.0, 1.0)
        self.maxJ = mj
        self.minDet = md
        self.ok = md > 0.0
        self.gxi = (math.sqrt(2.0) * mj / md) if self.ok else float("inf")

    def value(self, px, py):
        xi, eta, conv, resid, det = q_inv(self.x[0], self.y[0], self.x[1], self.y[1],
                                          self.x[2], self.y[2], self.x[3], self.y[3], px, py)
        if not conv:
            return None
        a = 0.25 * (1 - xi) * (1 - eta)
        b = 0.25 * (1 + xi) * (1 - eta)
        c = 0.25 * (1 + xi) * (1 + eta)
        e = 0.25 * (1 - xi) * (1 + eta)
        return a * self.d[0] + b * self.d[1] + c * self.d[2] + e * self.d[3]

    def grad_bound(self, cell, r):
        pad = self.gxi * 2.0 * r
        xs = []
        ys = []
        x0, y0, x1, y1, x2, y2, x3, y3 = (self.x[0], self.y[0], self.x[1], self.y[1],
                                          self.x[2], self.y[2], self.x[3], self.y[3])
        for v in cell:
            xi, eta, conv, resid, det = q_inv(x0, y0, x1, y1, x2, y2, x3, y3, v[0], v[1])
            if not conv:
                return None
            xs.append(xi)
            ys.append(eta)
        xi0 = max(-1.0, min(xs) - pad)
        xi1 = min(1.0, max(xs) + pad)
        eta0 = max(-1.0, min(ys) - pad)
        eta1 = min(1.0, max(ys) + pad)
        return _q_local_grad(self.x, self.y, self.d, xi0, xi1, eta0, eta1)


def _q_box_jac(x, y, xi0, xi1, eta0, eta1):
    maxj = 0.0
    mindet = float("inf")
    for xi in (xi0, xi1):
        for eta in (eta0, eta1):
            j00 = (-0.25 * (1 - eta) * x[0] + 0.25 * (1 - eta) * x[1]
                   + 0.25 * (1 + eta) * x[2] - 0.25 * (1 + eta) * x[3])
            j01 = (-0.25 * (1 - xi) * x[0] - 0.25 * (1 + xi) * x[1]
                   + 0.25 * (1 + xi) * x[2] + 0.25 * (1 - xi) * x[3])
            j10 = (-0.25 * (1 - eta) * y[0] + 0.25 * (1 - eta) * y[1]
                   + 0.25 * (1 + eta) * y[2] - 0.25 * (1 + eta) * y[3])
            j11 = (-0.25 * (1 - xi) * y[0] - 0.25 * (1 + xi) * y[1]
                   + 0.25 * (1 + xi) * y[2] + 0.25 * (1 - xi) * y[3])
            m = max(abs(j00), abs(j01), abs(j10), abs(j11))
            if m > maxj:
                maxj = m
            det = j00 * j11 - j01 * j10
            if det < mindet:
                mindet = det
    return maxj, mindet


def _q_local_grad(x, y, d, xi0, xi1, eta0, eta1):
    if xi1 <= xi0 or eta1 <= eta0:
        return None
    maxj, mindet = _q_box_jac(x, y, xi0, xi1, eta0, eta1)
    mindet *= 0.999999
    if mindet <= 0.0:
        return None
    d0, d1, d2, d3 = d
    s_xi = 0.0
    for eta in (eta0, eta1):
        v = 0.25 * (-(1 - eta) * d0 + (1 - eta) * d1 + (1 + eta) * d2 - (1 + eta) * d3)
        if abs(v) > s_xi:
            s_xi = abs(v)
    s_eta = 0.0
    for xi in (xi0, xi1):
        v = 0.25 * (-(1 - xi) * d0 - (1 + xi) * d1 + (1 + xi) * d2 + (1 - xi) * d3)
        if abs(v) > s_eta:
            s_eta = abs(v)
    return math.sqrt(2.0) * maxj / mindet * math.sqrt(s_xi * s_xi + s_eta * s_eta) * 1.000001


class T3Elem(object):
    __slots__ = ("x", "y", "d", "ok", "g")

    def __init__(self, coords, d):
        self.x = [float(c[0]) for c in coords]
        self.y = [float(c[1]) for c in coords]
        self.d = [float(v) for v in d]
        x, y, dd = self.x, self.y, self.d
        det = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
        self.ok = det > 0.0
        g = None
        if self.ok:
            j00 = x[1] - x[0]
            j01 = x[2] - x[0]
            j10 = y[1] - y[0]
            j11 = y[2] - y[0]
            inv00 = j11 / det
            inv01 = -j01 / det
            inv10 = -j10 / det
            inv11 = j00 / det
            gx = inv00 * (dd[1] - dd[0]) + inv01 * (dd[2] - dd[0])
            gy = inv10 * (dd[1] - dd[0]) + inv11 * (dd[2] - dd[0])
            g = math.sqrt(gx * gx + gy * gy) * 1.000001
        self.g = g

    def value(self, px, py):
        l0, l1, l2, inside, det = tri_bary(self.x[0], self.y[0], self.x[1], self.y[1],
                                           self.x[2], self.y[2], px, py)
        if not inside:
            return None
        return l0 * self.d[0] + l1 * self.d[1] + l2 * self.d[2]

    def grad_bound(self, cell, r):
        return self.g


def make_elem(kind, coords, d):
    return Q4Elem(coords, d) if kind == 0 else T3Elem(coords, d)


# ---------------------------------------------------------------------------
# per-case certification
# ---------------------------------------------------------------------------
def certify_case(rec_mesh, d_rec_dict, don_mesh, d_don_dict, limits, label,
                 verbose=True, max_pairs=None, time_budget=None, also_v5_method=False):
    t0 = time.time()
    rec_nodes = rec_mesh["nodes"]
    don_nodes = don_mesh["nodes"]

    cases = core.build_intersection_cases(rec_mesh, don_mesh, d_don_dict, bin_size=1.0, verbose=verbose)
    rarr = cases["receiver_mesh_arrays"]
    darr = cases["donor_mesh_arrays"]
    d_rec = [float(d_rec_dict[n]) for n in rarr["nids"]]
    d_don = [float(d_don_dict[n]) for n in darr["nids"]]
    rX = rarr["X"]; rY = rarr["Y"]
    dX = darr["X"]; dY = darr["Y"]
    rq = rarr["qconn"]; rt = rarr["tconn"]
    dq = darr["qconn"]; dt = darr["tconn"]

    n_pairs = len(cases["case_poly"])
    if max_pairs is not None:
        n_pairs = min(n_pairs, max_pairs)

    rec_cache = {}
    don_cache = {}

    def rec_elem(kind, idx):
        key = (kind, idx)
        e = rec_cache.get(key)
        if e is None:
            conn = rq[idx] if kind == 0 else rt[idx]
            coords = [(float(rX[k]), float(rY[k])) for k in conn]
            e = make_elem(kind, coords, [d_rec[int(k)] for k in conn])
            rec_cache[key] = e
        return e

    def don_elem(kind, idx):
        key = (kind, idx)
        e = don_cache.get(key)
        if e is None:
            conn = dq[idx] if kind == 0 else dt[idx]
            coords = [(float(dX[k]), float(dY[k])) for k in conn]
            e = make_elem(kind, coords, [d_don[int(k)] for k in conn])
            don_cache[key] = e
        return e

    max_depth = int(limits["max_subdivision_depth"])
    max_leaves_pair = int(limits["max_leaves_per_pair"])
    max_total_leaves = int(limits["max_total_leaves_per_case"])
    wall_limit = float(limits["max_wall_clock_seconds_per_case"])
    if time_budget is not None:
        wall_limit = min(wall_limit, float(time_budget))

    cls = np.full(n_pairs, 2, dtype=np.int8)
    area_pass = np.zeros(n_pairs)
    area_fail = np.zeros(n_pairs)
    area_unres = np.zeros(n_pairs)
    min_lower = np.full(n_pairs, np.nan)
    min_sample = np.full(n_pairs, np.nan)
    n_leaves = np.zeros(n_pairs, dtype=np.int64)
    n_fail_witness = 0
    witnesses = []
    total_leaves = 0
    stopped_by = "completed"
    n_skipped_no_map = 0
    cells_verified_total = 0

    for pid in range(n_pairs):
        if total_leaves >= max_total_leaves:
            stopped_by = "total_leaves_limit"
            break
        if (time.time() - t0) > wall_limit:
            stopped_by = "wall_clock_limit"
            break
        poly = [(float(v[0]), float(v[1])) for v in cases["case_poly"][pid]]
        A = float(cases["case_area"][pid])
        rkind = int(cases["case_rkind"][pid])
        ridx = int(cases["case_ridx"][pid])
        dkind = int(cases["case_dkind"][pid])
        didx = int(cases["case_didx"][pid])
        R = rec_elem(rkind, ridx)
        D = don_elem(dkind, didx)
        if not R.ok or not D.ok:
            area_unres[pid] = A
            n_skipped_no_map += 1
            continue

        rconn = rq[ridx] if rkind == 0 else rt[ridx]
        dconn = dq[didx] if dkind == 0 else dt[didx]
        same = (rkind == dkind) and len(rconn) == len(dconn) \
            and all(int(rconn[k]) == int(dconn[k]) for k in range(len(rconn)))
        if same:
            # delta is a single Q4/T3 field with nodal values (d_rec - d_don)
            DELTA = make_elem(rkind, [(float(rX[k]), float(rY[k])) for k in rconn],
                              [d_rec[int(k)] - d_don[int(k)] for k in rconn])
            if not DELTA.ok:
                area_unres[pid] = A
                continue
        else:
            DELTA = None

        def delta_at(px, py):
            if DELTA is not None:
                return DELTA.value(px, py)
            rv = R.value(px, py)
            if rv is None:
                return None
            dv = D.value(px, py)
            if dv is None:
                return None
            return rv - dv

        # exact T3-T3 affine shortcut (both fields affine in physical coordinates)
        if rkind == 1 and dkind == 1:
            vals = []
            bad = False
            for v in poly:
                dv = delta_at(v[0], v[1])
                if dv is None:
                    bad = True
                    break
                vals.append(dv)
            if bad:
                area_unres[pid] = A
                n_skipped_no_map += 1
                total_leaves += 1
                continue
            m = min(vals)
            min_sample[pid] = m
            min_lower[pid] = m
            if m < -TOL - FP_MARGIN:
                cls[pid] = 1
                area_fail[pid] = A
                n_fail_witness += 1
            else:
                cls[pid] = 0
                area_pass[pid] = A
            n_leaves[pid] = 1
            total_leaves += 1
            cells_verified_total += 1
            continue

        stack = [(poly, 0)]
        best_low = float("inf")
        worst_val = float("inf")
        pair_leaves = 0
        while stack:
            if pair_leaves >= max_leaves_pair or total_leaves >= max_total_leaves \
                    or (time.time() - t0) > wall_limit:
                break
            cell, depth = stack.pop()
            n = len(cell)
            cx = sum(v[0] for v in cell) / n
            cy = sum(v[1] for v in cell) / n
            xmin = min(v[0] for v in cell); xmax = max(v[0] for v in cell)
            ymin = min(v[1] for v in cell); ymax = max(v[1] for v in cell)
            r = 0.0
            for v in cell:
                dd2 = (v[0] - cx) ** 2 + (v[1] - cy) ** 2
                if dd2 > r:
                    r = dd2
            r = math.sqrt(r)
            pair_leaves += 1
            total_leaves += 1
            cells_verified_total += 1
            dcv = delta_at(cx, cy)
            if dcv is None:
                area_unres[pid] += abs(poly_area(cell))
                continue
            if dcv < worst_val:
                worst_val = dcv
            if dcv < -TOL - FP_MARGIN:
                n_fail_witness += 1
                if len(witnesses) < 2000:
                    witnesses.append({"pair": pid, "x": cx, "y": cy, "delta": dcv,
                                      "depth": depth})
                area_fail[pid] += abs(poly_area(cell))
                continue
            if DELTA is not None:
                L = DELTA.grad_bound(cell, r)
            else:
                gr = R.grad_bound(cell, r)
                gd = D.grad_bound(cell, r)
                L = None if (gr is None or gd is None) else gr + gd
            if L is None:
                area_unres[pid] += abs(poly_area(cell))
                continue
            low = dcv - L * r - FP_MARGIN
            if low < best_low:
                best_low = low
            if low >= -TOL:
                area_pass[pid] += abs(poly_area(cell))
                continue
            if depth >= max_depth:
                area_unres[pid] += abs(poly_area(cell))
                continue
            kids = split_cell(cell, cx, cy, xmax - xmin, ymax - ymin)
            if len(kids) != 2:
                area_unres[pid] += abs(poly_area(cell))
                continue
            for kid in kids:
                stack.append((kid, depth + 1))
        if stack:
            for cell, _ in stack:
                area_unres[pid] += abs(poly_area(cell))
        n_leaves[pid] = pair_leaves
        min_sample[pid] = worst_val
        min_lower[pid] = best_low if best_low < float("inf") else float("nan")
        if area_fail[pid] > 0.0:
            cls[pid] = 1
        elif area_pass[pid] > 0.0 and area_unres[pid] <= 1e-14:
            cls[pid] = 0
        else:
            cls[pid] = 2

    areas = cases["case_area"][:n_pairs]
    elapsed = time.time() - t0
    summary = OrderedDict([
        ("label", label),
        ("n_pairs", int(n_pairs)),
        ("n_pairs_total_available", int(len(cases["case_poly"]))),
        ("total_intersection_area_mm2", float(areas.sum())),
        ("area_CERTIFIED_PASS_mm2", float(area_pass.sum())),
        ("area_CERTIFIED_FAIL_mm2", float(area_fail.sum())),
        ("area_UNRESOLVED_mm2", float(area_unres.sum())),
        ("area_pass_fraction", float(area_pass.sum() / areas.sum()) if areas.sum() else None),
        ("area_fail_fraction", float(area_fail.sum() / areas.sum()) if areas.sum() else None),
        ("area_unresolved_fraction", float(area_unres.sum() / areas.sum()) if areas.sum() else None),
        ("pairs_CERTIFIED_PASS", int((cls == 0).sum())),
        ("pairs_CERTIFIED_FAIL", int((cls == 1).sum())),
        ("pairs_UNRESOLVED", int((cls == 2).sum())),
        ("pairs_with_any_fail_area", int((area_fail > 0).sum())),
        ("pairs_with_any_pass_area", int((area_pass > 0).sum())),
        ("pairs_with_any_unresolved_area", int((area_unres > 0).sum())),
        ("min_sample_delta_overall",
         float(np.nanmin(min_sample)) if np.any(np.isfinite(min_sample)) else None),
        ("min_lower_bound_overall",
         float(np.nanmin(min_lower)) if np.any(np.isfinite(min_lower)) else None),
        ("total_leaves", int(total_leaves)),
        ("cells_verified", int(cells_verified_total)),
        ("max_leaves_single_pair", int(n_leaves.max()) if n_pairs else 0),
        ("mean_leaves_per_pair", float(n_leaves[:n_pairs].mean()) if n_pairs else 0.0),
        ("stopped_by", stopped_by),
        ("n_pairs_skipped_no_inverse_map", int(n_skipped_no_map)),
        ("n_fail_witnesses_recorded", int(n_fail_witness)),
        ("runtime_s", float(elapsed)),
        ("area_accounting_residual_mm2",
         float(areas.sum() - (area_pass.sum() + area_fail.sum() + area_unres.sum()))),
        ("certified_for_physical_acceptance",
         bool(float(area_fail.sum()) <= 1e-12 and float(area_unres.sum()) <= 1e-12
              and stopped_by == "completed")),
    ])
    type_names = {(0, 0): "Q4-Q4", (0, 1): "Q4-T3", (1, 0): "T3-Q4", (1, 1): "T3-T3"}
    by_type = OrderedDict()
    for (rk, dk), nm in type_names.items():
        m = (cases["case_rkind"][:n_pairs] == rk) & (cases["case_dkind"][:n_pairs] == dk)
        if not m.any():
            continue
        by_type[nm] = OrderedDict([
            ("pairs", int(m.sum())),
            ("area_mm2", float(areas[m].sum())),
            ("pass_area_mm2", float(area_pass[m].sum())),
            ("fail_area_mm2", float(area_fail[m].sum())),
            ("unresolved_area_mm2", float(area_unres[m].sum())),
            ("min_sample_delta",
             float(np.nanmin(min_sample[m])) if np.any(np.isfinite(min_sample[m])) else None),
        ])
    summary["by_type_pair"] = by_type

    v5_summary = None
    if also_v5_method:
        d_rec_arr = np.array([float(d_rec_dict[n]) for n in rarr["nids"]], dtype=float)
        d_don_arr = np.array([float(d_don_dict[n]) for n in darr["nids"]], dtype=float)
        _cls, _ms, _lb, v5_summary = core.classify_pairs(cases, d_rec_arr, d_don_arr)
        v5_summary = OrderedDict([
            ("method", "V5 element-level first-order Lipschitz bound (classify_pairs)"),
            ("by_class", v5_summary["by_class"]),
            ("min_sample_delta_overall", v5_summary["min_sample_delta_overall"]),
            ("min_lower_bound_overall", v5_summary["min_lower_bound_overall"]),
        ])
    summary["v5_method_reference"] = v5_summary

    pairdata = {
        "case_area": areas,
        "area_pass": area_pass[:n_pairs],
        "area_fail": area_fail[:n_pairs],
        "area_unres": area_unres[:n_pairs],
        "cls": cls[:n_pairs],
        "min_sample": min_sample[:n_pairs],
        "min_lower": min_lower[:n_pairs],
        "n_leaves": n_leaves[:n_pairs],
        "case_rkind": cases["case_rkind"][:n_pairs],
        "case_dkind": cases["case_dkind"][:n_pairs],
        "case_centroid": np.array([np.mean(np.asarray(p, dtype=float), axis=0)
                                   for p in cases["case_poly"][:n_pairs]]),
    }
    return summary, witnesses, pairdata


def classify_V5_method(rec_mesh, d_rec_dict, don_mesh, d_don_dict):
    """Re-run the V5 (weak element-level Lipschitz) classifier on the same
    field/mesh pair so that the comparison is exact and reproducible."""
    cases = core.build_intersection_cases(rec_mesh, don_mesh, d_don_dict, bin_size=1.0, verbose=False)
    rarr = cases["receiver_mesh_arrays"]
    darr = cases["donor_mesh_arrays"]
    d_rec = np.array([float(d_rec_dict[n]) for n in rarr["nids"]], dtype=float)
    d_don = np.array([float(d_don_dict[n]) for n in darr["nids"]], dtype=float)
    cls, ms, lb, summary = core.classify_pairs(cases, d_rec, d_don)
    return summary
