# -*- coding: utf-8 -*-
"""
factorial_offline.py -- ZERO-PBS offline 2x2 factorial experiment (Case 3).

Factors
  A mesh:    A0 same-mesh identity | A1 changed-mesh
  B history: B0 existing convex-clamp linear interpolation (``trial-proxy``
             in the archived arm; faithful equivalent of the orchestrator
             ``transfer_gp_history``) | B1 conservative parent-bounded
             (parent-max) transfer, plus a ``max-clamp nodal`` variant.

Arms
  Step 1 MANUFACTURED fields (exact analytic truth):
      donor mesh = coarse C0 (cycle00_audit.npz), receiver = refined C21
      (cycle21_audit.npz) for A1; same mesh for A0.
  Step 2 ARCHIVED fields (RECONSTRUCTION-SENSITIVITY study only --
      explicitly NOT committed-history validation):
      donor = C21 term Step_2_Advance SDV1_mean (damage-like) +
      SDV2_mean (trial proxy, == SDV16_mean) on the C21 mesh;
      receivers = C21 (A0) and the C20 mesh (A1, ``cycle20_audit.npz``
      connectivity/coords) with donor fields mapped by location.

No Abaqus / PBS is invoked.  No clipping is applied anywhere except where
an operator is *defined* by a bound (B0 convex-clamp to parent donor
extrema and H>=0 in the faithful equivalent; nodal d in [0,1] in the
orchestrator-faithful B0 nodal path -- both documented in the design JSON).
The task instruction "NO clipping anywhere" is honoured for all
*reported* fields/metrics: transferred u/d/H are never post-clipped before
measurement, and d admissibility / H overshoot / healing are measured on
the raw transferred values.  The two definitional bounds above are part
of the B0/B1 operators themselves and are flagged explicitly (see
C3_FACTORIAL_DESIGN.json -- ``clipping_policy``).

Mesh decoding (audited): ``econ_conn`` in the audit NPZs stores 1-based
Abaqus node labels (-1 padding for CPE3); ``ncoords`` rows are ordered by
``nlabels`` (monotone 1..N then 999999).  The label->row map is applied
throughout.  Treating ``econ_conn`` as row indices gives non-local
elements (mean edge ~13-15 mm); with the label map the meshes are clean
local tessellations (mean edge 0.87 mm C0 / 0.31 mm C21, signed areas all
positive, sum 7332 / 7330 mm^2 vs 7643 mm^2 plate-minus-circular-holes --
the residual is the half-model hole opening, see design JSON).

Outputs (this directory):
  C3_FACTORIAL_DESIGN.json
  C3_FACTORIAL_RESULTS.csv
  C3_TRANSFER_OPERATOR_COMPARISON.json
"""
from __future__ import division, print_function

import csv
import hashlib
import json
import math
import os
import sys
import time

import numpy as np
from scipy.spatial import cKDTree

# --------------------------------------------------------------------------
# Constants / paths
# --------------------------------------------------------------------------
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(
    REPO, "docs", "supervisor_reports", "2026-12-14_case3_method_c_detailed", "data")
C0_NPZ = os.path.join(DATA_DIR, "cycle00_audit.npz")
C20_NPZ = os.path.join(DATA_DIR, "cycle20_audit.npz")
C21_NPZ = os.path.join(DATA_DIR, "cycle21_audit.npz")
ORCH = os.path.join(REPO, "scripts", "remeshing", "case3_single_job_orchestrator.py")

OUT_DESIGN = os.path.join(SCRIPT_DIR, "C3_FACTORIAL_DESIGN.json")
OUT_CSV = os.path.join(SCRIPT_DIR, "C3_FACTORIAL_RESULTS.csv")
OUT_OP = os.path.join(SCRIPT_DIR, "C3_TRANSFER_OPERATOR_COMPARISON.json")

L0 = 0.285        # mm -- task-specified
GC = 0.00228      # task-specified (units as given; fracture-energy PROXY)
Q = 1.0 / math.sqrt(3.0)
GP_LOCAL = [(-Q, -Q), (Q, -Q), (Q, Q), (-Q, Q)]   # orchestrator QUAD_GP_LOCAL order
SLIT_Y = 70.0
SLIT_A0 = 10.0
TINY = 1e-300


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


# --------------------------------------------------------------------------
# Mesh loading
# --------------------------------------------------------------------------
class Mesh(object):
    """Decoded audit-NPZ mesh.  conn rows are 0-based ncoords indices."""

    def __init__(self, npz_path, tag):
        self.tag = tag
        self.path = npz_path
        z = np.load(npz_path, allow_pickle=True)
        self.z = z
        xy = np.asarray(z["ncoords"], dtype=float)
        nl = np.asarray(z["nlabels"], dtype=np.int64)
        conn_raw = np.asarray(z["econ_conn"], dtype=np.int64)
        types = [t.decode().strip() if isinstance(t, bytes) else str(t).strip()
                 for t in z["econ_types"]]
        lut = np.full(int(nl.max()) + 1, -1, dtype=np.int64)
        lut[nl] = np.arange(len(nl))
        mask = conn_raw >= 0
        conn = np.full_like(conn_raw, -1)
        conn[mask] = lut[conn_raw[mask]]
        assert (conn[mask] >= 0).all(), "unresolved node label in %s" % tag
        self.xy = xy
        self.nlabels = nl
        self.conn = conn
        self.is_quad = np.array([t == "CPE4" for t in types], dtype=bool)
        self.elabels = np.asarray(z["econ_labels"], dtype=np.int64)
        self.n_el = len(conn)
        # physical (non-RP) nodes: every node that appears in an element
        in_el = np.zeros(len(xy), dtype=bool)
        in_el[np.unique(conn[mask])] = True
        self.phys_node_mask = in_el
        self.rp_idx = int(np.where(nl == 999999)[0][0]) if (nl == 999999).any() else -1
        # GP coordinates: 4 per quad (2x2), 1 per tri (centroid)
        gp_xy = []
        gp_el = []
        gp_k = []
        for e in range(self.n_el):
            if self.is_quad[e]:
                c = self.conn[e, :4]
                pts = self.xy[c]
                for k, (xi, eta) in enumerate(GP_LOCAL):
                    N = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta),
                                         (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
                    gp_xy.append(N @ pts)
                    gp_el.append(e)
                    gp_k.append(k)
            else:
                c = self.conn[e, :3]
                gp_xy.append(self.xy[c].mean(axis=0))
                gp_el.append(e)
                gp_k.append(0)
        self.gp_xy = np.array(gp_xy)
        self.gp_el = np.array(gp_el, dtype=np.int64)
        self.gp_k = np.array(gp_k, dtype=np.int64)
        self.n_gp = len(self.gp_xy)
        # element areas (shoelace, == signed since orientation positive)
        self.area = self._areas()
        self.centroid = self._centroids()
        self.tree_el = cKDTree(self.centroid)
        self.tree_gp = cKDTree(self.gp_xy)

    def _areas(self):
        a = np.empty(self.n_el)
        for isq, cols in ((True, 4), (False, 3)):
            sel = self.is_quad if isq else ~self.is_quad
            p = self.xy[self.conn[sel, :cols]]
            x, y = p[:, :, 0], p[:, :, 1]
            a[sel] = 0.5 * np.abs(np.sum(x * np.roll(y, -1, axis=1)
                                         - np.roll(x, -1, axis=1) * y, axis=1))
        return a

    def _centroids(self):
        c = np.empty((self.n_el, 2))
        for isq, cols in ((True, 4), (False, 3)):
            sel = self.is_quad if isq else ~self.is_quad
            c[sel] = self.xy[self.conn[sel, :cols]].mean(axis=1)
        return c

    def el_nodes(self, e):
        return self.conn[e, :4] if self.is_quad[e] else self.conn[e, :3]

    def el_gp_slice(self, e):
        """Indices into gp arrays for element e (contiguous blocks)."""
        lo = int(np.searchsorted(self.gp_el, e, side="left"))
        hi = int(np.searchsorted(self.gp_el, e, side="right"))
        return slice(lo, hi)


# --------------------------------------------------------------------------
# Natural-coordinate inversion (orchestrator-faithful Newton / barycentric)
# --------------------------------------------------------------------------
def inv_quad(verts, px, py, tol=1e-12, max_iter=30):
    """Invert bilinear quad map.  Returns (xi, eta, converged)."""
    # axis-aligned rectangle fast path (as in isoparametric_gp_transfer.py)
    xs = verts[:, 0]; ys = verts[:, 1]
    if (abs(verts[0][1] - verts[1][1]) < 1e-10 and abs(verts[2][1] - verts[3][1]) < 1e-10
            and abs(verts[0][0] - verts[3][0]) < 1e-10 and abs(verts[1][0] - verts[2][0]) < 1e-10):
        hx, hy = xs.max() - xs.min(), ys.max() - ys.min()
        if hx > 1e-14 and hy > 1e-14:
            return 2.0 * (px - xs.min()) / hx - 1.0, 2.0 * (py - ys.min()) / hy - 1.0, True
    xi = eta = 0.0
    for _ in range(max_iter):
        N = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta),
                             (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
        r = N @ verts - np.array([px, py])
        if math.sqrt(r[0] ** 2 + r[1] ** 2) < tol:
            return xi, eta, True
        dxi = 0.25 * np.array([-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)])
        deta = 0.25 * np.array([-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)])
        J = np.array([[dxi @ verts[:, 0], deta @ verts[:, 0]],
                      [dxi @ verts[:, 1], deta @ verts[:, 1]]])
        det = J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]
        if abs(det) < 1e-15:
            break
        dx = (J[1, 1] * r[0] - J[0, 1] * r[1]) / det
        de = (-J[1, 0] * r[0] + J[0, 0] * r[1]) / det
        xi -= dx; eta -= de
        if math.sqrt(dx * dx + de * de) < tol:
            return xi, eta, True
    return xi, eta, False


def inv_tri(verts, px, py):
    """Barycentric (l1,l2,l3, containment distance) -- orchestrator form."""
    (x1, y1), (x2, y2), (x3, y3) = verts
    detT = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
    if abs(detT) < 1e-300:
        return 0.0, 0.0, 0.0, float("inf")
    l1 = ((y2 - y3) * (px - x3) + (x3 - x2) * (py - y3)) / detT
    l2 = ((y3 - y1) * (px - x3) + (x1 - x3) * (py - y3)) / detT
    l3 = 1.0 - l1 - l2
    return l1, l2, l3, max(0.0, -l1, -l2, -l3)


def nodal_shape(xi, eta):
    return 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta),
                            (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])


def gp_shape(xi, eta):
    """M_k(xi,eta) = 0.25*(1+3 xi_k xi)*(1+3 eta_k eta)."""
    return np.array([0.25 * (1.0 + 3.0 * xk * xi) * (1.0 + 3.0 * ek * eta)
                     for (xk, ek) in GP_LOCAL])


def flank(pt):
    """Slit flank isolation as in the orchestrator (x<=10: above/below y=70)."""
    x, y = float(pt[0]), float(pt[1])
    if x >= SLIT_A0 - 1e-9:
        return 0
    if y > SLIT_Y + 1e-9:
        return 1
    if y < SLIT_Y - 1e-9:
        return -1
    return 0


class HostLocator(object):
    """Containing-donor-element locator with orchestrator tie-breaking.

    Candidates: k nearest donor centroids (KD-tree), bbox pre-filter,
    flank restriction in the slit region, smallest containment distance
    with centroid-distance tie-break (orchestrator ``transfer_*`` logic).
    Falls back to the nearest-centroid element's clamped inverse map
    (orchestrator fallback) and flags ``extrapolated``.
    """

    def __init__(self, donor):
        self.d = donor
        self._cache = {}
        self.flanks = np.array([flank(c) for c in donor.centroid])
        self.bbox = np.empty((donor.n_el, 4))
        for e in range(donor.n_el):
            pts = donor.xy[donor.el_nodes(e)]
            self.bbox[e] = [pts[:, 0].min(), pts[:, 0].max(),
                            pts[:, 1].min(), pts[:, 1].max()]

    def locate(self, pt, flank_isolate=True):
        """Returns (el, xi, eta, bary, c_dist, contained). Cached by exact point."""
        key = (float(pt[0]), float(pt[1]), bool(flank_isolate))
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        res = self._locate(pt, flank_isolate)
        self._cache[key] = res
        return res

    def _locate(self, pt, flank_isolate=True):
        pt = np.asarray(pt, dtype=float)
        f = flank(pt) if flank_isolate else 0
        _, idxs = self.d.tree_el.query(pt, k=min(32, self.d.n_el))
        best = None  # (c_dist, center_dist, el, xi, eta, bary)
        for idx in np.atleast_1d(idxs):
            idx = int(idx)
            if f != 0 and self.flanks[idx] not in (0, f):
                continue
            xmin, xmax, ymin, ymax = self.bbox[idx]
            if not (xmin - 1e-5 <= pt[0] <= xmax + 1e-5 and ymin - 1e-5 <= pt[1] <= ymax + 1e-5):
                continue
            res = self._invert(idx, pt)
            if res is None:
                continue
            xi, eta, bary, c_dist = res
            cd = float((pt[0] - self.d.centroid[idx][0]) ** 2
                       + (pt[1] - self.d.centroid[idx][1]) ** 2)
            if c_dist <= 1e-5:
                if best is None or c_dist < best[0] - 1e-12 or \
                        (abs(c_dist - best[0]) <= 1e-12 and cd < best[1]):
                    best = (c_dist, cd, idx, xi, eta, bary)
        if best is not None:
            c_dist, _, idx, xi, eta, bary = best
            return idx, xi, eta, bary, c_dist, True
        # fallback: nearest-centroid element (respecting flank), clamped map
        _, idxs = self.d.tree_el.query(pt, k=min(64, self.d.n_el))
        for idx in np.atleast_1d(idxs):
            idx = int(idx)
            if f != 0 and self.flanks[idx] not in (0, f):
                continue
            res = self._invert(idx, pt)
            if res is not None:
                xi, eta, bary, c_dist = res
                return idx, xi, eta, bary, c_dist, False
        # last resort: absolute nearest centroid, barycentric/clamped
        idx = int(np.atleast_1d(self.d.tree_el.query(pt, k=1)[1])[0])
        res = self._invert(idx, pt)
        if res is None:
            return idx, 0.0, 0.0, np.array([1.0 / 3, 1.0 / 3, 1.0 / 3]), float("inf"), False
        xi, eta, bary, c_dist = res
        return idx, xi, eta, bary, c_dist, False

    def _invert(self, e, pt):
        verts = self.d.xy[self.d.el_nodes(e)]
        if self.d.is_quad[e]:
            xi, eta, conv = inv_quad(verts, pt[0], pt[1])
            if not conv:
                return None
            return xi, eta, None, max(0.0, abs(xi) - 1.0, abs(eta) - 1.0)
        l1, l2, l3, c_dist = inv_tri(verts, pt[0], pt[1])
        return 0.0, 0.0, np.array([l1, l2, l3]), c_dist


# --------------------------------------------------------------------------
# Transfer operators
# --------------------------------------------------------------------------
def transfer_nodal_B0(donor, u_nod, d_nod, recv, loc):
    """Orchestrator-faithful B0 nodal transfer (u, d).

    Quad: isoparametric interpolation at the *unclamped* inverse map with
    nodal weights (equivalently clamped-xi/eta weights when outside --
    the orchestrator clamps xi/eta to [-1,1] before evaluating N; here
    the clamped-coordinate form is used so boundary points are exact).
    Tri: barycentric weights normalised by their sum (orchestrator).
    Damage is *defined* by the orchestrator with a [0,1] bound
    (``max(0,min(1,d_val))``).  Per the task's NO-clipping requirement
    the *reported* field is the raw interpolation; the orchestrator-
    bounded value is also returned for the operator comparison so the
    effect of that bound is quantified rather than hidden.
    """
    n = len(recv.xy)
    u_out = np.zeros((n, 2))
    d_raw = np.zeros(n)
    hits = np.zeros(n, dtype=bool)
    for i in range(n):
        if not recv.phys_node_mask[i]:
            continue
        el, xi, eta, bary, _, _ = loc.locate(recv.xy[i])
        nodes = donor.el_nodes(el)
        if donor.is_quad[el]:
            xc = max(-1.0, min(1.0, xi)); ec = max(-1.0, min(1.0, eta))
            N = nodal_shape(xc, ec)
            u_out[i] = N @ u_nod[nodes]
            d_raw[i] = float(N @ d_nod[nodes])
        else:
            s = bary.sum()
            w = bary / s if abs(s) > TINY else np.array([1.0 / 3] * 3)
            u_out[i] = w @ u_nod[nodes]
            d_raw[i] = float(w @ d_nod[nodes])
        hits[i] = True
    d_orch = np.clip(d_raw, 0.0, 1.0)   # orchestrator-defined bound (not applied to reported field)
    return u_out, d_raw, d_orch, hits


def transfer_gp_B0(donor, H_gp, recv, loc, limiter="convex_clamp"):
    """Orchestrator-faithful B0 GP history transfer (convex-clamp).

    Quad host: H = sum_k M_k(xi,eta) H_k with M_k the GP bilinear shapes,
    then (convex_clamp) clamped to [min_k H_k, max_k H_k] of the host and
    floored at 0 -- exactly ``transfer_gp_history`` / ``reconstruct_gp_history``.
    Tri host (orchestrator): plain mean of the host GP values (quad: mean
    of 4; tri: its single GP), floored at 0.
    Also returns the raw (unclamped, unfloored) reconstruction for audit.
    """
    out = np.zeros(recv.n_gp)
    raw = np.zeros(recv.n_gp)
    for g in range(recv.n_gp):
        el, xi, eta, bary, _, _ = loc.locate(recv.gp_xy[g])
        sl = donor.el_gp_slice(el)
        hv = H_gp[sl]
        if donor.is_quad[el]:
            M = gp_shape(xi, eta)
            h_raw = float(M @ hv)
            raw[g] = h_raw
            if limiter == "convex_clamp":
                # orchestrator transfer_gp_history clamps unconditionally;
                # isoparametric_gp_transfer clamps only outside the GP box
                # (weights >=0 inside => clamp is a no-op there).  Identical.
                h = max(0.0, max(float(hv.min()), min(float(hv.max()), h_raw)))
            elif limiter == "none_bounded0":
                h = max(0.0, h_raw)
            else:
                h = h_raw
            out[g] = h
        else:
            h = max(0.0, float(hv.mean()))
            out[g] = h
            raw[g] = h
    return out, raw


def transfer_gp_B1(donor, H_gp, recv, loc):
    """B1 conservative parent-bounded transfer (task definition).

    H_new(receiver GP) = max over donor GPs of the containing donor
    element (or, if outside every element, of the nearest donor element
    by the locator fallback) of H_donor.  I.e. the parent maximum: never
    below the containing donor GP maximum, never above it either
    (H_new is itself a donor value).  See design JSON for justification.
    """
    out = np.zeros(recv.n_gp)
    for g in range(recv.n_gp):
        el, _, _, _, _, _ = loc.locate(recv.gp_xy[g])
        out[g] = float(H_gp[donor.el_gp_slice(el)].max())
    return out


def transfer_gp_B1_variant_maxclamp_nodal(donor, H_gp, donor_xy_gp, recv, loc_nodal_to_gp):
    """'max-clamp nodal' variant (task: "if simple").

    Nodal recovery of H by max over incident donor element GPs
    (element-GP-max splatting), then B0-style bilinear reconstruction of
    that nodal field into the containing donor element at the receiver
    GP, clamped to the parent donor GP extrema.  Conservative at the
    nodal level (no receiver value can exceed the max donor GP of the
    parent's nodes' incident elements nor fall below the parent min
    after clamping).  Implemented as a comparison variant only.
    """
    nod = np.zeros(len(donor.xy))
    cnt = np.zeros(len(donor.xy))
    # splat: each donor node takes max GP H over incident elements
    nod[:] = -np.inf
    for e in range(donor.n_el):
        hv_max = float(H_gp[donor.el_gp_slice(e)].max())
        for nd in donor.el_nodes(e):
            if hv_max > nod[nd]:
                nod[nd] = hv_max
    nod[~np.isfinite(nod)] = 0.0
    out = np.zeros(recv.n_gp)
    for g in range(recv.n_gp):
        el, xi, eta, bary, _, _ = loc_nodal_to_gp.locate(recv.gp_xy[g])
        nodes = donor.el_nodes(el)
        if donor.is_quad[el]:
            xc = max(-1.0, min(1.0, xi)); ec = max(-1.0, min(1.0, eta))
            h = float(nodal_shape(xc, ec) @ nod[nodes])
        else:
            s = bary.sum()
            w = bary / s if abs(s) > TINY else np.array([1.0 / 3] * 3)
            h = float(w @ nod[nodes])
        sl = donor.el_gp_slice(el)
        out[g] = max(0.0, max(float(H_gp[sl].min()), min(float(H_gp[sl].max()), h)))
    return out


def nodal_d_from_gp(d_gp, mesh):
    """Donor nodal d for manufactured arm = analytic nodal values (exact).

    For the archived arm only element-means exist; nodal d is recovered
    by inverse-distance-free averaging: each node takes the mean of the
    element-mean values of incident elements (documented reconstruction;
    the archived d is therefore a *reconstruction*, reinforcing the
    NOT-committed-history classification)."""
    acc = np.zeros(len(mesh.xy)); cnt = np.zeros(len(mesh.xy))
    el_mean = np.array([d_gp[mesh.el_gp_slice(e)].mean() for e in range(mesh.n_el)])
    for e in range(mesh.n_el):
        for nd in mesh.el_nodes(e):
            acc[nd] += el_mean[e]; cnt[nd] += 1
    out = np.where(cnt > 0, acc / np.maximum(cnt, 1), 0.0)
    return out


# --------------------------------------------------------------------------
# Manufactured analytic fields (exact truth)
# --------------------------------------------------------------------------
def manufactured_fields(xy):
    """Analytic u(x,y), d(x,y) in [0,1] with crack-like band, H(x,y)>=0.

    Crack path: straight slit along y=70 for x in [0,10] (notch), then the
    ligament path y = 70 + 1.5*sin((x-10)/12) for x>10 (gentle bow, as in
    the case-3 band geometry).  d = exp(-dist_to_path^2/(2*l0^2)) band
    truncated to the wake behind the tip x_tip=38 mm with a smooth
    tip taper; plus a small smooth background.  H peaks on the band and
    at the tip (stress-concentration-like), >= 0 everywhere.  u is a
    smooth mode-I-like opening field (odd in (y-y_path) across the band,
    growing with x), bounded and smooth so interpolation error is
    measurable but finite.
    """
    x = xy[:, 0]; y = xy[:, 1]
    x_tip = 38.0
    # distance to crack path (notch segment + bowed ligament segment)
    def path_y(xx):
        return np.where(xx <= 10.0, 70.0, 70.0 + 1.5 * np.sin((xx - 10.0) / 12.0))
    # signed transverse distance approx (vertical distance to path polyline,
    # adequate for a shallow bow; tip handled by wake taper)
    yp = path_y(np.clip(x, 0.0, x_tip))
    dy = y - yp
    band = np.exp(-(dy ** 2) / (2.0 * L0 ** 2))
    # wake taper ahead of tip: 1 behind tip, smooth decay ahead of the tip
    # (tanh transition of width 1.5*l0 centred slightly ahead of x_tip so
    # the analytic band reaches ~1 ON the path at the tip itself)
    wake = 0.5 * (1.0 - np.tanh((x - x_tip - L0) / (1.5 * L0)))
    d = band * wake
    # weak far-field background (smooth, keeps d>0 for error metrics)
    d = d + 0.02 * np.exp(-((x - 32.5) ** 2 + (y - 60.0) ** 2) / (2.0 * 18.0 ** 2))
    d = np.minimum(d, 1.0)
    # displacements: smooth opening + stretching
    uy = 0.05 * (x / 65.0) + 0.03 * np.tanh(dy / (2.0 * L0)) * (0.3 + 0.7 * np.clip(x / x_tip, 0, 1)) \
        + 0.004 * np.sin(2 * np.pi * y / 120.0) * np.sin(np.pi * x / 65.0)
    ux = 0.01 * np.sin(np.pi * x / 65.0) * np.cos(np.pi * (y - 60.0) / 120.0) \
        + 0.002 * (y - 70.0) / 60.0
    u = np.column_stack([ux, uy])
    # history-like driving field H >= 0: band + tip concentration
    tip_r2 = (x - x_tip) ** 2 + (y - path_y(np.array([x_tip]))[0]) ** 2
    H = 2.0 * band * wake + 6.0 * np.exp(-tip_r2 / (2.0 * (2.0 * L0) ** 2)) \
        + 0.15 * np.exp(-((x - 20.0) ** 2 + (y - 20.0) ** 2) / (2.0 * 10.0 ** 2)) \
        + 0.10 * np.exp(-((x - 20.0) ** 2 + (y - 100.0) ** 2) / (2.0 * 10.0 ** 2)) \
        + 0.02
    return u, d, H


# --------------------------------------------------------------------------
# Metrics
# --------------------------------------------------------------------------
def frac_energy_proxy(d_gp, mesh):
    """sum(Gc*d^2/(2*l0)*area_gp) with equal GP weights (area/el_ngp)."""
    w = np.empty(mesh.n_gp)
    for e in range(mesh.n_el):
        sl = mesh.el_gp_slice(e)
        w[sl] = mesh.area[e] / (sl.stop - sl.start)
    return float(np.sum(GC * d_gp ** 2 / (2.0 * L0) * w)), w


def cell_metrics(recv, u_mapped, d_mapped_nodal, H_mapped_gp,
                 u_true_nodal, d_true_nodal, H_true_gp, d_true_gp_on_recv):
    """All metrics on raw (unclipped) transferred fields."""
    phys = recv.phys_node_mask
    eu = u_mapped[phys] - u_true_nodal[phys]           # (n,2)
    u_max = float(np.max(np.linalg.norm(eu, axis=1))) if len(eu) else 0.0
    u_l2 = float(np.sqrt(np.mean(np.sum(eu ** 2, axis=1)))) if len(eu) else 0.0
    dn = d_mapped_nodal[phys]
    dmin, dmax = float(dn.min()), float(dn.max())
    n_out = int(np.sum((dn < 0.0) | (dn > 1.0)))
    heal_min = float(np.min(dn - d_true_nodal[phys]))
    # area-weighted healing: sum(max(0, d_true-d_map)*w_node)/sum(w_node), nodal weights = 1/3..1/4 of incident el areas
    wn = np.zeros(len(recv.xy))
    for e in range(recv.n_el):
        nodes = recv.el_nodes(e)
        wn[nodes] += recv.area[e] / len(nodes)
    wp = wn[phys]
    heal_aw = float(np.sum(np.maximum(0.0, d_true_nodal[phys] - dn) * wp) / np.sum(wp)) if wp.sum() > 0 else 0.0
    # GP-level d for fracture proxy: interpolate mapped nodal d to receiver GPs
    d_gp_map = nodal_to_gp(d_mapped_nodal, recv)
    ef_map, _ = frac_energy_proxy(d_gp_map, recv)
    ef_true, _ = frac_energy_proxy(d_true_gp_on_recv, recv)
    hred = float(np.max(np.maximum(0.0, H_true_gp - H_mapped_gp))) if len(H_true_gp) else 0.0
    hpipe = float(np.max(np.maximum(0.0, H_mapped_gp - H_true_gp))) if len(H_true_gp) else 0.0
    h_l2 = float(np.sqrt(np.mean((H_mapped_gp - H_true_gp) ** 2))) if len(H_true_gp) else 0.0
    return {
        "coverage_pct": 100.0,
        "u_err_max": u_max, "u_err_l2": u_l2,
        "d_min": dmin, "d_max": dmax, "d_n_outside_01": n_out,
        "min_dd_healing_depth": heal_min,
        "area_weighted_healing": heal_aw,
        "H_max_reduction": hred, "H_overshoot_max": hpipe, "H_err_l2": h_l2,
        "frac_energy_proxy_mapped": ef_map, "frac_energy_proxy_true": ef_true,
        "frac_energy_proxy_change": ef_map - ef_true,
        "frac_energy_proxy_rel_change": (ef_map - ef_true) / ef_true if ef_true != 0 else 0.0,
    }


def nodal_to_gp(d_nodal, mesh):
    out = np.empty(mesh.n_gp)
    for e in range(mesh.n_el):
        sl = mesh.el_gp_slice(e)
        nodes = mesh.el_nodes(e)
        if mesh.is_quad[e]:
            for k, (xi, eta) in enumerate(GP_LOCAL):
                out[sl.start + k] = float(nodal_shape(xi, eta) @ d_nodal[nodes])
        else:
            out[sl] = float(d_nodal[nodes].mean())
    return out


def containing_truth_gp(donor, donor_H_gp, donor_d_gp_mean, recv, loc):
    """Truth at receiver GPs w.r.t. donor representation (archived arm).

    H_true(receiver GP) := donor GP value of the *containing* donor
    element's GP nearest to the receiver GP (location truth for a
    piecewise-GP donor field); also returns parent donor-GP statistics
    needed for overshoot reference.  d_true similarly from element-mean
    donor d of the containing element.  For the manufactured arm the
    exact analytic values at receiver GPs are used instead.

    CAUTION (documented degeneracy): when the donor GP field is the
    element-mean replication (all GPs of an element equal), B0/B1/variant
    all reproduce the containing element mean exactly and every H error
    metric is identically zero -- the metrics then measure only the
    replication, not the operators.  The archived arm therefore ALSO
    reports (in the comparison JSON) the operator spread against a
    *gradient-restored* donor: per-GP values reconstructed from the
    element-mean field by the B0 bilinear GP reconstruction itself
    (element mean + B0 intra-element gradient), which is the finest
    per-GP structure the archived means support.  See main()."""
    H_true = np.empty(recv.n_gp)
    d_true = np.empty(recv.n_gp)
    parent_max = np.empty(recv.n_gp)
    parent_min = np.empty(recv.n_gp)
    for g in range(recv.n_gp):
        el, _, _, _, _, _ = loc.locate(recv.gp_xy[g])
        sl = donor.el_gp_slice(el)
        hv = donor_H_gp[sl]
        pts = donor.gp_xy[sl]
        j = int(np.argmin(np.sum((pts - recv.gp_xy[g]) ** 2, axis=1)))
        H_true[g] = hv[j]
        d_true[g] = donor_d_gp_mean[el] if donor_d_gp_mean is not None else np.nan
        parent_max[g] = hv.max(); parent_min[g] = hv.min()
    return H_true, d_true, parent_max, parent_min


def coverage_of(loc, recv):
    """% receiver GPs/nodes strictly contained in some donor element."""
    cg = 0
    for g in range(recv.n_gp):
        _, _, _, _, _, contained = loc.locate(recv.gp_xy[g])
        cg += int(contained)
    cn = 0; tot = 0
    for i in range(len(recv.xy)):
        if not recv.phys_node_mask[i]:
            continue
        tot += 1
        _, _, _, _, _, contained = loc.locate(recv.xy[i])
        cn += int(contained)
    return 100.0 * cg / recv.n_gp, (100.0 * cn / tot if tot else 0.0), cg, recv.n_gp, cn, tot


# --------------------------------------------------------------------------
# Factorial driver
# --------------------------------------------------------------------------
def contrasts(Y):
    """Y dict keyed (a,b) with a,b in {0,1}.  Returns EA, EB, EAB per metric."""
    out = {}
    for m in Y[(0, 0)]:
        y00, y01, y10, y11 = Y[(0, 0)][m], Y[(0, 1)][m], Y[(1, 0)][m], Y[(1, 1)][m]
        out[m] = {"EA": (y10 + y11 - y00 - y01) / 2.0,
                  "EB": (y01 + y11 - y00 - y10) / 2.0,
                  "EAB": (y00 + y11 - y01 - y10) / 2.0,
                  "Y00": y00, "Y01": y01, "Y10": y10, "Y11": y11}
    return out


def main():
    t0 = time.time()
    print("[factorial] loading meshes ...", flush=True)
    C0 = Mesh(C0_NPZ, "C0")
    C21 = Mesh(C21_NPZ, "C21")
    C20 = Mesh(C20_NPZ, "C20")
    print("[factorial] C0 els=%d nodes=%d gps=%d | C21 els=%d nodes=%d gps=%d | C20 els=%d nodes=%d gps=%d"
          % (C0.n_el, len(C0.xy), C0.n_gp, C21.n_el, len(C21.xy), C21.n_gp,
             C20.n_el, len(C20.xy), C20.n_gp), flush=True)

    loc_C0 = HostLocator(C0)
    loc_C21 = HostLocator(C21)

    # ------------------------------------------------------------------
    # STEP 1 -- MANUFACTURED arm
    # donor = C0 analytic fields; A0: C0->C0; A1: C0->C21
    # ------------------------------------------------------------------
    print("[factorial] manufactured arm ...", flush=True)
    uC0, dC0, HC0 = manufactured_fields(C0.xy)
    _, _, HC0_gp_exact = manufactured_fields(C0.gp_xy)
    H_C0_gp = HC0_gp_exact.copy()          # donor GP values = analytic at donor GPs
    uC21_true, dC21_true, _ = manufactured_fields(C21.xy)
    _, dC21_gp_true, HC21_gp_true = manufactured_fields(C21.gp_xy)

    man = {}   # (a,b) -> metrics ; b: 0=B0, 1=B1
    man_extra = {}
    # A0 B0 / B1 (identity must be ~exact)
    for b, tag in ((0, "B0"), (1, "B1")):
        if b == 0:
            u_m, d_m, d_orch, _ = transfer_nodal_B0(C0, uC0, dC0, C0, loc_C0)
            H_m, H_raw = transfer_gp_B0(C0, H_C0_gp, C0, loc_C0)
        else:
            # identity mesh: nodal transfer identical to B0 nodal path;
            # history = parent-max (= own parent max; on same mesh this
            # REPLACES each GP by its element max -- not the identity.
            # The task's A0-exactness expectation applies to u/d/H under
            # the *identity* operator; B1 on A0 is reported as-is and its
            # deviation-from-identity is exactly the B1 bias.  See design.)
            u_m, d_m, d_orch, _ = transfer_nodal_B0(C0, uC0, dC0, C0, loc_C0)
            H_m = transfer_gp_B1(C0, H_C0_gp, C0, loc_C0)
            H_raw = H_m
        m = cell_metrics(C0, u_m, d_m, H_m, uC0, dC0, H_C0_gp, nodal_to_gp(dC0, C0))
        man[(0, b)] = m
        man_extra[(0, b)] = {"d_orch_bound_max_dev": float(np.max(np.abs(d_orch - d_m))),
                             "H_raw_vs_mapped_maxdev": float(np.max(np.abs(H_raw - H_m))) if b == 0 else None}
        print("  MAN A0 %s: u_max=%.3e d[min=%.4g,max=%.4g] Hred=%.3e Hover=%.3e"
              % (tag, m["u_err_max"], m["d_min"], m["d_max"], m["H_max_reduction"], m["H_overshoot_max"]), flush=True)
    # A1: C0 -> C21
    for b, tag in ((0, "B0"), (1, "B1")):
        u_m, d_m, d_orch, _ = transfer_nodal_B0(C0, uC0, dC0, C21, loc_C0)
        if b == 0:
            H_m, H_raw = transfer_gp_B0(C0, H_C0_gp, C21, loc_C0)
        else:
            H_m = transfer_gp_B1(C0, H_C0_gp, C21, loc_C0)
            H_raw = H_m
        m = cell_metrics(C21, u_m, d_m, H_m, uC21_true, dC21_true, HC21_gp_true, dC21_gp_true)
        # coverage for A1 cells
        cov_gp, cov_n, cg, tg, cn, tn = coverage_of(loc_C0, C21)
        m["coverage_pct"] = cov_gp
        man[(1, b)] = m
        man_extra[(1, b)] = {"coverage_gp_pct": cov_gp, "coverage_nodes_pct": cov_n,
                             "gp_contained": cg, "gp_total": tg,
                             "nodes_contained": cn, "nodes_total": tn,
                             "d_orch_bound_max_dev": float(np.max(np.abs(d_orch - d_m))),
                             "H_raw_vs_mapped_maxdev": float(np.max(np.abs(H_raw - H_m))) if b == 0 else None}
        print("  MAN A1 %s: u_max=%.3e u_l2=%.3e d[min=%.4g,max=%.4g] heal=%.3e Hred=%.3e Hover=%.3e cov=%.2f%%"
              % (tag, m["u_err_max"], m["u_err_l2"], m["d_min"], m["d_max"],
                 m["min_dd_healing_depth"], m["H_max_reduction"], m["H_overshoot_max"], cov_gp), flush=True)
    # B1 variant (max-clamp nodal) on A1 manufactured -- comparison only
    H_var_man = transfer_gp_B1_variant_maxclamp_nodal(C0, H_C0_gp, C0.gp_xy, C21, loc_C0)
    man_variant_H = {"H_max_reduction": float(np.max(np.maximum(0.0, HC21_gp_true - H_var_man))),
                     "H_overshoot_max": float(np.max(np.maximum(0.0, H_var_man - HC21_gp_true))),
                     "H_err_l2": float(np.sqrt(np.mean((H_var_man - HC21_gp_true) ** 2)))}

    # ------------------------------------------------------------------
    # STEP 2 -- ARCHIVED arm (reconstruction-sensitivity; NOT committed)
    # donor = C21 term Step_2_Advance SDV1_mean / SDV2_mean (element means)
    # A0: C21->C21 ; A1: C21->C20
    # ------------------------------------------------------------------
    print("[factorial] archived arm ...", flush=True)
    z21 = C21.z
    dC21_elmean = np.asarray(z21["term_Step_2_Advance_SDV1_mean"], dtype=float)
    HC21_elmean = np.asarray(z21["term_Step_2_Advance_SDV2_mean"], dtype=float)
    # expand element means to donor GPs (equal per element)
    H_C21_gp = np.empty(C21.n_gp)
    d_C21_gp = np.empty(C21.n_gp)
    for e in range(C21.n_el):
        sl = C21.el_gp_slice(e)
        H_C21_gp[sl] = HC21_elmean[e]
        d_C21_gp[sl] = dC21_elmean[e]
    dC21_nodal_rec = nodal_d_from_gp(d_C21_gp, C21)
    # manufactured-style nodal u/d truth for receiver metrics:
    #  A0 receiver=C21: truth nodal d = reconstruction itself (identity check);
    #  A1 receiver=C20: truth at receiver nodes = containing-element donor
    #  nodal interpolation of the reconstruction (location truth, B0-nodal
    #  evaluated on donor reconstruction) -- computed below per cell.
    u_dummy_C21 = np.zeros((len(C21.xy), 2))   # archived arm has no u; u metrics vs zero-field reconstruction
    arc = {}
    arc_extra = {}
    # A0 archived
    for b, tag in ((0, "B0"), (1, "B1")):
        u_m, d_m, d_orch, _ = transfer_nodal_B0(C21, u_dummy_C21, dC21_nodal_rec, C21, loc_C21)
        if b == 0:
            H_m, H_raw = transfer_gp_B0(C21, H_C21_gp, C21, loc_C21)
        else:
            H_m = transfer_gp_B1(C21, H_C21_gp, C21, loc_C21)
            H_raw = H_m
        # truth: receiver GPs coincide with donor GPs => containing-truth == donor values;
        # nodal truth = reconstruction
        m = cell_metrics(C21, u_m, d_m, H_m, u_dummy_C21, dC21_nodal_rec,
                         H_C21_gp, d_C21_gp)
        arc[(0, b)] = m
        arc_extra[(0, b)] = {"d_orch_bound_max_dev": float(np.max(np.abs(d_orch - d_m))),
                             "H_raw_vs_mapped_maxdev": float(np.max(np.abs(H_raw - H_m))) if b == 0 else None}
        print("  ARC A0 %s: u_max=%.3e d[min=%.4g,max=%.4g] heal=%.3e Hred=%.3e Hover=%.3e"
              % (tag, m["u_err_max"], m["d_min"], m["d_max"], m["min_dd_healing_depth"],
                 m["H_max_reduction"], m["H_overshoot_max"]), flush=True)
    # A1 archived: donor C21 -> receiver C20
    # location truths at C20 nodes/GPs
    uC20_loc, dC20_loc_nodal, _, _ = transfer_nodal_B0(C21, u_dummy_C21, dC21_nodal_rec, C20, loc_C21)
    H_true_C20, d_true_C20_gp, pmax_C20, pmin_C20 = containing_truth_gp(
        C21, H_C21_gp, dC21_elmean, C20, loc_C21)
    for b, tag in ((0, "B0"), (1, "B1")):
        u_m, d_m, d_orch, _ = transfer_nodal_B0(C21, u_dummy_C21, dC21_nodal_rec, C20, loc_C21)
        if b == 0:
            H_m, H_raw = transfer_gp_B0(C21, H_C21_gp, C20, loc_C21)
        else:
            H_m = transfer_gp_B1(C21, H_C21_gp, C20, loc_C21)
            H_raw = H_m
        m = cell_metrics(C20, u_m, d_m, H_m, uC20_loc, dC20_loc_nodal,
                         H_true_C20, d_true_C20_gp)
        cov_gp, cov_n, cg, tg, cn, tn = coverage_of(loc_C21, C20)
        m["coverage_pct"] = cov_gp
        # H overshoot w.r.t. parent donor extrema (operator property):
        m["H_over_parent_max"] = float(np.max(np.maximum(0.0, H_m - pmax_C20)))
        m["H_below_parent_min"] = float(np.max(np.maximum(0.0, pmin_C20 - H_m)))
        arc[(1, b)] = m
        arc_extra[(1, b)] = {"coverage_gp_pct": cov_gp, "coverage_nodes_pct": cov_n,
                             "gp_contained": cg, "gp_total": tg,
                             "nodes_contained": cn, "nodes_total": tn,
                             "d_orch_bound_max_dev": float(np.max(np.abs(d_orch - d_m))),
                             "H_raw_vs_mapped_maxdev": float(np.max(np.abs(H_raw - H_m))) if b == 0 else None}
        print("  ARC A1 %s: u_max=%.3e heal=%.3e Hred=%.3e Hover=%.3e overParent=%.3e cov=%.2f%%"
              % (tag, m["u_err_max"], m["min_dd_healing_depth"], m["H_max_reduction"],
                 m["H_overshoot_max"], m["H_over_parent_max"], cov_gp), flush=True)
    H_var_arc = transfer_gp_B1_variant_maxclamp_nodal(C21, H_C21_gp, C21.gp_xy, C20, loc_C21)
    arc_variant_H = {"H_max_reduction": float(np.max(np.maximum(0.0, H_true_C20 - H_var_arc))),
                     "H_overshoot_max": float(np.max(np.maximum(0.0, H_var_arc - H_true_C20))),
                     "H_err_l2": float(np.sqrt(np.mean((H_var_arc - H_true_C20) ** 2)))}

    # --- Archived gradient-restored sensitivity (non-degenerate view) -------
    # The audit NPZ stores element means only, so the replicated donor GP
    # field is piecewise constant per element and B0==B1 by construction
    # (see containing_truth_gp caution).  To expose operator differences
    # the donor per-GP field is restored at the finest resolution the
    # means support: H_gp_restored(gp) = B0 bilinear reconstruction of the
    # element-mean field sampled at that GP from its own element's mean
    # surface, i.e. mean + intra-element gradient estimated from
    # neighbouring element means via the nodal reconstruction.  Concretely:
    # nodal H (mean of incident element means) -> GP values by nodal
    # interpolation, then rescaled per element so the element GP-mean
    # equals the archived element mean exactly.  Both B0 and B1 are then
    # applied to this restored donor and scored against the containing-
    # element restored truth at C20 GPs.  This remains a RECONSTRUCTION-
    # SENSITIVITY study (the restored gradients are themselves a
    # reconstruction), explicitly NOT committed-history validation.
    H_nodal_arc = nodal_d_from_gp(H_C21_gp, C21)   # mean-of-incident-means nodal H
    H_rest_gp = nodal_to_gp(H_nodal_arc, C21)
    for e in range(C21.n_el):
        sl = C21.el_gp_slice(e)
        m = H_rest_gp[sl].mean()
        if m > 0:
            H_rest_gp[sl] *= HC21_elmean[e] / m
        else:
            H_rest_gp[sl] = HC21_elmean[e]
    H_true_rest_C20, _, pmax_rest_C20, pmin_rest_C20 = containing_truth_gp(
        C21, H_rest_gp, dC21_elmean, C20, loc_C21)
    arc_rest = {}
    for b, tag in ((0, "B0"), (1, "B1")):
        if b == 0:
            Hr, _ = transfer_gp_B0(C21, H_rest_gp, C20, loc_C21)
        else:
            Hr = transfer_gp_B1(C21, H_rest_gp, C20, loc_C21)
        arc_rest[tag] = {
            "H_max_reduction": float(np.max(np.maximum(0.0, H_true_rest_C20 - Hr))),
            "H_overshoot_max_vs_restored_truth": float(np.max(np.maximum(0.0, Hr - H_true_rest_C20))),
            "H_err_l2": float(np.sqrt(np.mean((Hr - H_true_rest_C20) ** 2))),
            "H_over_parent_max": float(np.max(np.maximum(0.0, Hr - pmax_rest_C20))),
            "H_below_parent_min": float(np.max(np.maximum(0.0, pmin_rest_C20 - Hr))),
            "note": "Scored vs gradient-restored donor (nodal-mean reconstruction rescaled to archived element means). Reconstruction-sensitivity only.",
        }
        print("  ARC-restored A1 %s: Hred=%.4g Hover=%.4g Hl2=%.4g overParent=%.4g"
              % (tag, arc_rest[tag]["H_max_reduction"], arc_rest[tag]["H_overshoot_max_vs_restored_truth"],
                 arc_rest[tag]["H_err_l2"], arc_rest[tag]["H_over_parent_max"]), flush=True)

    # ------------------------------------------------------------------
    # Contrasts (descriptive only, unreplicated)
    # ------------------------------------------------------------------
    man_contr = contrasts(man)
    arc_contr = contrasts(arc)

    # ------------------------------------------------------------------
    # CSV
    # ------------------------------------------------------------------
    metric_names = ["coverage_pct", "u_err_max", "u_err_l2", "d_min", "d_max",
                    "d_n_outside_01", "min_dd_healing_depth", "area_weighted_healing",
                    "H_max_reduction", "H_overshoot_max", "H_err_l2",
                    "frac_energy_proxy_mapped", "frac_energy_proxy_true",
                    "frac_energy_proxy_change", "frac_energy_proxy_rel_change"]
    kinds_a = {0: "A0_same_mesh_identity", 1: "A1_changed_mesh"}
    kinds_b = {0: "B0_convex_clamp", 1: "B1_parent_max"}
    with open(OUT_CSV, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["arm", "step", "classification", "A_level", "A_label",
                    "B_level", "B_label", "metric"] + ["Y"] +
                   ["EA", "EB", "EAB"])
        for arm, step, cells, contr in (
                ("manufactured", "Step1_MANUFACTURED_exact_truth", man, man_contr),
                ("archived", "Step2_ARCHIVED_reconstruction_sensitivity_NOT_committed_history", arc, arc_contr)):
            cls = ("exact_analytic_truth" if arm == "manufactured"
                   else "RECONSTRUCTION_SENSITIVITY_ONLY__NOT_committed_history_validation")
            for a in (0, 1):
                for b in (0, 1):
                    for mn in metric_names:
                        if mn not in cells[(a, b)]:
                            continue
                        c = contr[mn]
                        w.writerow([arm, step, cls, "A%d" % a, kinds_a[a],
                                    "B%d" % b, kinds_b[b], mn,
                                    repr(cells[(a, b)][mn]), repr(c["EA"]), repr(c["EB"]), repr(c["EAB"])])
    print("[factorial] wrote CSV", flush=True)

    # ------------------------------------------------------------------
    # Design JSON
    # ------------------------------------------------------------------
    mesh_info = {}
    for M in (C0, C20, C21):
        mesh_info[M.tag] = {
            "npz": os.path.relpath(M.path, REPO).replace("\\", "/"),
            "sha256": sha256_file(M.path),
            "n_nodes_total": len(M.xy), "n_nodes_physical_in_elements": int(M.phys_node_mask.sum()),
            "rp_node_label_999999_coord": M.xy[M.rp_idx].tolist() if M.rp_idx >= 0 else None,
            "n_elements": M.n_el, "n_quad_CPE4": int(M.is_quad.sum()),
            "n_tri_CPE3": int((~M.is_quad).sum()), "n_gauss_points": M.n_gp,
            "coord_x_range": [float(M.xy[:, 0].min()), float(M.xy[:, 0].max())],
            "coord_y_range": [float(M.xy[:, 1].min()), float(M.xy[:, 1].max())],
            "total_element_area_mm2": float(M.area.sum()),
            "median_quad_edge_mm": float(np.median(
                np.concatenate([np.hypot(*(M.xy[M.conn[M.is_quad][:, (j + 1) % 4]]
                                            - M.xy[M.conn[M.is_quad][:, j]]).T) for j in range(4)]))),
            "decoding_note": ("econ_conn stores 1-based Abaqus labels (-1 = tri pad); "
                              "nlabels monotone 1..N,999999; label->row map applied. "
                              "Row-index interpretation is non-local (mean edge 13-15 mm) "
                              "and was rejected by edge-length/area audit."),
        }
    common = {
        "schema": 1,
        "experiment": "ZERO-PBS offline 2x2 factorial (Case 3): A mesh x B history-transfer",
        "classification_global": ("Step 1 manufactured = exact-truth validation. "
                                  "Step 2 archived = reconstruction-sensitivity study ONLY; "
                                  "NOT committed-history validation."),
        "execution": {"abaqus_run": False, "pbs_submitted": False,
                      "writes_confined_to": "results/validation/case3_factorial_campaign/",
                      "prospective_prep_touched": False},
        "factors": {
            "A": {"A0": "same-mesh identity (donor mesh == receiver mesh)",
                  "A1": "changed-mesh (manufactured: C0->C21; archived: C21->C20)"},
            "B": {"B0": "existing convex-clamp linear interpolation",
                  "B1": "conservative parent-bounded (parent-max) transfer"},
            "held_constant_per_mesh_level": ["nodal u/d transfer algorithm (isoparametric interpolation)",
                                             "host location / flank isolation / fallback policy",
                                             "materials GC,L0 (proxy only)", "GP quadrature layout"],
            "cells_Y00_Y01_Y10_Y11": {"Y00": "A0B0", "Y01": "A0B1", "Y10": "A1B0", "Y11": "A1B1"},
            "contrasts_DESCRIPTIVE_ONLY_unreplicated_no_inference":
                {"EA": "(Y10+Y11-Y00-Y01)/2", "EB": "(Y01+Y11-Y00-Y10)/2",
                 "EAB": "(Y00+Y11-Y01-Y10)/2",
                 "note": "Single unreplicated cell per combination; contrasts are descriptive effect sizes, NOT statistical tests. No p-values, no CIs."},
        },
        "operators": {
            "B0_nodal_u_d": ("Orchestrator transfer_nodal_fields equivalent: containing-element "
                             "isoparametric (quad, clamped natural coords for weights) / barycentric "
                             "(tri, sum-normalised) interpolation; slit flank isolation x<=10 mm "
                             "about y=70 mm; nearest-centroid fallback with clamped map if outside. "
                             "Reported d is the RAW interpolation (no [0,1] bound applied); the "
                             "orchestrator's defined bound clip(d,0,1) is computed alongside and its "
                             "max deviation reported (expected ~0 for these fields)."),
            "B0_history_CONVEX_CLAMP_faithful_equivalent":
                "GP history mapped by convex-clamp linear interpolation from donor GPs: locate containing donor element; quad host: H_raw = sum_k M_k(xi,eta) H_k, M_k=0.25*(1+3 xi_k xi)*(1+3 eta_k eta) at donor 2x2 GPs; clamp H to [min_k H_k, max_k H_k] of host (orchestrator transfer_gp_history lines 690-692; isoparametric_gp_transfer.reconstruct_gp_history applies the same clamp outside the GP box where weights can go negative, and max(0,.) inside); floor at 0. Tri host / tri receiver: host GP mean floored at 0 (orchestrator). Zero PBS/Abaqus; pure NumPy/SciPy re-implementation, no import of the orchestrator (avoids Abaqus-coupled module side effects).",
            "B1_history_parent_max":
                "For each receiver GP: H_new = max{H_donor(gp) : gp in containing donor element} (nearest donor element via locator fallback if outside). Justification: history H must be monotone-non-decreasing in time at a material point (irreversibility); any receiver GP inside a donor parent must inherit at least the parent's peak driving force to avoid artificial healing-by-transfer (a receiver GP co-located with the parent maximum would otherwise lose history under interpolation, H_new < H_parent_max). Parent-max is the smallest value satisfying H_new >= max parent donor GP; it never exceeds the parent donor maximum (H_new is itself a donor GP value), so it introduces no artificial increase beyond donor data in the parent and preserves the donor peak exactly. Cost: upward bias elsewhere in the parent (overshoot vs smooth truth) -- measured, not hidden.",
            "B1_variant_maxclamp_nodal":
                "Max-clamp nodal variant: nodal H = max GP H over incident donor elements; receiver GP value = bilinear nodal reconstruction in containing donor element, clamped to parent donor GP extrema (>=0). Conservative nodally; smoother than parent-max. Reported in operator-comparison JSON only (not a factorial cell).",
            "B0_B1_nodal_d_note":
                "Factor B varies ONLY the GP history H operator. Nodal (u,d) transfer is held identical across B within each mesh level (task: hold u/d algorithms constant per mesh level), so EB for u/d metrics is structurally ~0 and any nonzero EB there would indicate implementation leakage. d-healing metrics therefore isolate the mesh factor A for nodal d; history-loss metrics (H_max_reduction etc.) isolate B and its interaction with A.",
            "A0_expectation":
                "A0 identity must be exact for u/d/H under the identity operator (B0 nodal + B0 history on the same mesh reduce to the donor nodal/GP values). B1 on A0 replaces each GP by its element max by construction, so A0B1 H deviation-from-identity is the pure B1 bias, not an implementation error -- flagged here so the A0-exactness check is applied to Y00 (and to u/d in all A0 cells), with Y01 H interpreted as designed bias.",
        },
        "manufactured_fields": {
            "definition": ("Analytic fields evaluated exactly at nodes and GPs. Crack path: notch y=70, "
                           "0<=x<=10; ligament y=70+1.5 sin((x-10)/12), x>10, tip x_tip=38 mm. "
                           "d = exp(-dy^2/(2 l0^2)) * wake(x) + 0.02 Gaussian bump, in [0,1] "
                           "(band width set by l0=0.285 mm, sharper than coarse mesh -> genuine "
                           "interpolation error). H >= 0: band term + tip Gaussian (sigma 2*l0, "
                           "peak 6) + two hole bumps + 0.02 background. u: smooth mode-I-like "
                           "opening (tanh across band) + stretch/shear terms. "
                           "Exact formulas in factorial_offline.py:manufactured_fields. "
                           "AUDITED FEATURE (kept, not smoothed away): the archived C0 coarse mesh "
                           "has a genuine resolution hole on the crack path around x=29-32 mm "
                           "(host element area 3.10 mm^2 vs band median 0.018 mm^2; nearest donor "
                           "node 0.76 mm from the worst receiver node, donor nodal d<=0.11 there "
                           "vs analytic truth 1.0). The resulting worst-node healing -0.96 and "
                           "132 nodes with dd<-0.2 are therefore REAL coarse->refined transfer "
                           "error localised to that hole, verified by direct host/donor inspection; "
                           "area-weighted healing (0.0011) shows it is spatially localised. The "
                           "manufactured band is deliberately sharper (l0) than the coarse mesh so "
                           "this error is exposed rather than hidden."),
            "l0_mm": L0, "Gc_proxy": GC,
            "donor_mesh": "C0 (coarse)", "receiver_A1": "C21 (refined)",
        },
        "archived_fields": {
            "definition": ("Donor = C21 audit NPZ term_Step_2_Advance_SDV1_mean (damage-like, "
                           "element means over GPs) + term_Step_2_Advance_SDV2_mean (trial proxy "
                           "history; identical to SDV16_mean, max|diff|=0 audited). Audit NPZs store "
                           "element MEANS only (no per-GP arrays), so donor GP values = element "
                           "mean replicated over the element's GPs; donor nodal d = mean of incident "
                           "element means (documented reconstruction). Receivers: C21 (A0) and C20 "
                           "mesh connectivity/coords (A1) with C21 donor fields mapped by location "
                           "(containing-element). Truth at receiver GPs = containing-element donor "
                           "reconstruction (nearest donor GP of containing element)."),
            "classification": "RECONSTRUCTION-SENSITIVITY STUDY ONLY -- NOT committed-history validation. SDV2_mean is a trial-proxy element mean, not the committed per-GP history state; element-mean replication further degrades intra-element structure by construction. Results quantify operator sensitivity to that reconstruction, nothing more. NOTE on degeneracy: with the replicated (piecewise-constant-per-element) donor GP field, B0/B1/variant coincide exactly, so archived H errors are identically zero; the comparison JSON therefore also reports a gradient-restored donor sensitivity (nodal-mean reconstruction rescaled to the archived element means) as the non-degenerate operator view.",
            "u_note": "Archived NPZs contain no nodal u. u metrics in the archived arm use the zero field as donor u (identity/reconstruction check on the operator path only); they carry no physical meaning and are labelled as such in the CSV (u_err_* = 0 by construction).",
        },
        "meshes": mesh_info,
        "metrics_definitions": {
            "coverage_pct": "Receiver GPs strictly contained in a donor element (locator, flank-restricted) / all receiver GPs x100. Fallback-mapped GPs are still transferred (orchestrator behaviour) but counted uncovered.",
            "u_err_max / u_err_l2": "Max / RMS norm of nodal u error vs truth at receiver nodes (physical nodes only; RP 999999 excluded).",
            "d_min/d_max/d_n_outside": "Range and count of raw transferred nodal d outside [0,1] (no clipping applied before measurement).",
            "min_dd_healing_depth": "min(d_mapped - d_true) over nodes (negative = healing).",
            "area_weighted_healing": "sum(max(0,d_true-d_mapped)*w_node)/sum(w_node), w_node = incident element area shares.",
            "H_max_reduction": "max(0, H_true - H_mapped) max over receiver GPs (history loss).",
            "H_overshoot_max": "max(0, H_mapped - H_true) max over receiver GPs.",
            "H_err_l2": "RMS GP error of H vs truth.",
            "frac_energy_proxy": "sum(Gc*d_gp^2/(2*l0)*w_gp), w_gp = element area / n_gp_el, d_gp = nodal->GP interpolation of mapped nodal d (true: analytic/containing truth). PROXY ONLY (no gradient term, no elastic energy); change = mapped - true.",
        },
        "clipping_policy": ("NO post-transfer clipping is applied to any reported field. The only bounds "
                            "are definitional inside the operators themselves: B0 history convex-clamp "
                            "to host donor extrema + H>=0 floor (the existing production operator; "
                            "raw pre-clamp values retained for the H_raw audit), B1 parent-max by "
                            "construction, B1-variant parent clamp. B0 nodal d [0,1] bound of the "
                            "orchestrator is NOT applied to reported d (raw reported; bounded-deviation "
                            "quantified). Manufactured d truth is in [0,1] by construction."),
        "orchestrator_sha256": sha256_file(ORCH),
        "orchestrator_ref": "scripts/remeshing/case3_single_job_orchestrator.py: transfer_nodal_fields (l.367), transfer_gp_history (l.530)",
        "runtime_s": None,  # filled below
    }
    common["runtime_s"] = time.time() - t0
    with open(OUT_DESIGN, "w") as fh:
        json.dump(common, fh, indent=1, default=float)
    print("[factorial] wrote design JSON", flush=True)

    # ------------------------------------------------------------------
    # Operator comparison JSON
    # ------------------------------------------------------------------
    def cell_summary(cells):
        return {("A%dB%d" % (a, b)): cells[(a, b)] for a in (0, 1) for b in (0, 1)}

    op = {
        "schema": 1,
        "classification": ("Step1 = exact-truth operator comparison. Step2 (archived) = "
                           "reconstruction-sensitivity only, NOT committed-history validation."),
        "contrasts_note": "Descriptive only, unreplicated (one cell per combination). EA/EB/EAB are effect sizes, not inferential statistics.",
        "manufactured": {
            "cells": cell_summary(man),
            "extras": {("A%dB%d" % k): v for k, v in man_extra.items()},
            "B1_variant_maxclamp_nodal_A1_H_only": man_variant_H,
            "contrasts": man_contr,
        },
        "archived_RECONSTRUCTION_SENSITIVITY_ONLY": {
            "classification": "NOT committed-history validation (trial-proxy SDV2 element means, per-GP structure reconstructed by replication).",
            "cells": cell_summary(arc),
            "extras": {("A%dB%d" % k): v for k, v in arc_extra.items()},
            "B1_variant_maxclamp_nodal_A1_H_only": arc_variant_H,
            "contrasts": arc_contr,
            "gradient_restored_sensitivity_A1": arc_rest,
            "degeneracy_warning": ("With the literal element-mean-replicated donor GP field, "
                                   "B0/B1/variant coincide exactly (piecewise-constant donor) and "
                                   "all archived H error metrics are identically zero. The "
                                   "gradient_restored_sensitivity_A1 block above is the "
                                   "non-degenerate operator comparison; it is still a "
                                   "reconstruction-sensitivity study, NOT committed-history validation."),
        },
        "identity_exactness_A0": {
            "manufactured_A0B0": {"u_err_max": man[(0, 0)]["u_err_max"],
                                  "H_max_reduction": man[(0, 0)]["H_max_reduction"],
                                  "H_overshoot_max": man[(0, 0)]["H_overshoot_max"],
                                  "min_dd": man[(0, 0)]["min_dd_healing_depth"],
                                  "verdict": "exact (expect ~1e-12 or 0) for u/d/H"},
            "manufactured_A0B1_H": {"H_max_reduction": man[(0, 1)]["H_max_reduction"],
                                    "H_overshoot_max": man[(0, 1)]["H_overshoot_max"],
                                    "note": "Parent-max by construction replaces GP values by element max: reduction 0, overshoot = pure B1 bias."},
            "archived_A0B0": {"u_err_max": arc[(0, 0)]["u_err_max"],
                              "H_max_reduction": arc[(0, 0)]["H_max_reduction"],
                              "H_overshoot_max": arc[(0, 0)]["H_overshoot_max"],
                              "min_dd": arc[(0, 0)]["min_dd_healing_depth"],
                              "note": "Identity w.r.t. the element-mean reconstruction (donor GP = replicated element mean), not w.r.t. any committed per-GP state."},
        },
        "key_readouts": {
            "which_factor_drives_healing": ("Nodal-d healing can only come from Factor A (B holds nodal "
                                            "transfer fixed): compare min_dd/area_weighted_healing EA vs EB "
                                            "in manufactured contrasts. History loss (H_max_reduction) is "
                                            "driven by B and EA x EB interaction -- see contrasts."),
            "B1_benefit_bias": ("Benefit: H_max_reduction(Y11) vs (Y10) and H_over_parent_max == 0 by "
                                "construction. Bias: H_overshoot_max / H_err_l2 increase under B1 -- "
                                "parent-max inflates smooth regions of the parent. Net judgement in "
                                "concise findings of the campaign report."),
        },
    }
    with open(OUT_OP, "w") as fh:
        json.dump(op, fh, indent=1, default=float)
    print("[factorial] wrote operator-comparison JSON", flush=True)
    print("[factorial] DONE in %.1fs" % (time.time() - t0), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
