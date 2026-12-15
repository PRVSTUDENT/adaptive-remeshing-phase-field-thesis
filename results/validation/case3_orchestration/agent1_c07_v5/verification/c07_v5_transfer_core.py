# -*- coding: utf-8 -*-
"""Generalized operative-damage transfer / projection / certification core for
C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5.

Offline only.  No Abaqus, no SSH, no PBS, no solver execution.

This module is intentionally cycle-agnostic: the same implementation is used
for the C07 fixed-mesh audits, the bounded adaptive constraint generation,
the distortion comparison, the conditional local-refinement mesh candidate
and the three manufactured remesh-transfer reuse cycles.  Its source SHA-256
is the implementation identity recorded in the V5 reuse-verification artifact.
"""

import hashlib
import math
from collections import defaultdict

import numpy as np
from scipy import sparse
from scipy.optimize import linprog, minimize

TOL = 1.0e-7
TOL_HIST = 1.0e-12
WAKE = 0.05
K_RES = 1.0e-7
SLIT_Y = 70.0
SLIT_A0 = 10.0
L0_DEFAULT = 0.2850
GC_DEFAULT = 0.002280
GP4 = [(-1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0)),
       (1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0)),
       (1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0)),
       (-1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0))]
SUB3 = (-0.6, 0.0, 0.6)
BARY4 = [(0.6, 0.2, 0.2), (0.2, 0.6, 0.2), (0.2, 0.2, 0.6), (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest().upper()


def q_shape(xi, eta):
    return np.array([0.25 * (1 - xi) * (1 - eta),
                     0.25 * (1 + xi) * (1 - eta),
                     0.25 * (1 + xi) * (1 + eta),
                     0.25 * (1 - xi) * (1 + eta)], dtype=float)


def q_shape_list(xi, eta):
    return [0.25 * (1 - xi) * (1 - eta),
            0.25 * (1 + xi) * (1 - eta),
            0.25 * (1 + xi) * (1 + eta),
            0.25 * (1 - xi) * (1 + eta)]


def inv_quad(coords, px, py, max_iter=30, tol=1e-12):
    """Inverse isoparametric bilinear map with convergence + Jacobian check.

    coords: (4,2) array.  Returns (xi, eta, conv, resid, detj).
    """
    c = np.asarray(coords, dtype=float)
    x = c[:, 0]
    y = c[:, 1]
    xi = 0.0
    eta = 0.0
    rx = 1.0
    ry = 1.0
    det = 0.0
    for _ in range(max_iter):
        a = 0.25 * (1 - xi) * (1 - eta)
        b = 0.25 * (1 + xi) * (1 - eta)
        cc = 0.25 * (1 + xi) * (1 + eta)
        e = 0.25 * (1 - xi) * (1 + eta)
        rx = a * x[0] + b * x[1] + cc * x[2] + e * x[3] - px
        ry = a * y[0] + b * y[1] + cc * y[2] + e * y[3] - py
        if abs(rx) < tol and abs(ry) < tol:
            break
        d0 = -0.25 * (1 - eta)
        d1 = 0.25 * (1 - eta)
        d2 = 0.25 * (1 + eta)
        d3 = -0.25 * (1 + eta)
        e0 = -0.25 * (1 - xi)
        e1 = -0.25 * (1 + xi)
        e2 = 0.25 * (1 + xi)
        e3 = 0.25 * (1 - xi)
        j00 = d0 * x[0] + d1 * x[1] + d2 * x[2] + d3 * x[3]
        j01 = e0 * x[0] + e1 * x[1] + e2 * x[2] + e3 * x[3]
        j10 = d0 * y[0] + d1 * y[1] + d2 * y[2] + d3 * y[3]
        j11 = e0 * y[0] + e1 * y[1] + e2 * y[2] + e3 * y[3]
        det = j00 * j11 - j01 * j10
        if abs(det) < 1e-18:
            return 0.0, 0.0, False, float("inf"), 0.0
        xi -= (j11 * rx - j01 * ry) / det
        eta -= (-j10 * rx + j00 * ry) / det
    a = 0.25 * (1 - xi) * (1 - eta)
    b = 0.25 * (1 + xi) * (1 - eta)
    cc = 0.25 * (1 + xi) * (1 + eta)
    e = 0.25 * (1 - xi) * (1 + eta)
    rx = a * x[0] + b * x[1] + cc * x[2] + e * x[3] - px
    ry = a * y[0] + b * y[1] + cc * y[2] + e * y[3] - py
    resid = max(abs(rx), abs(ry))
    conv = resid < 1e-8 and det > 0.0
    return xi, eta, conv, resid, det


def tri_weights(coords, px, py):
    """Linear triangle barycentric weights, returns (l0,l1,l2,inside,det)."""
    (x0, y0), (x1, y1), (x2, y2) = coords
    det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if abs(det) < 1e-18:
        return 0.0, 0.0, 0.0, False, 0.0
    l1 = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / det
    l2 = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / det
    l0 = 1.0 - l1 - l2
    inside = min(l0, l1, l2) >= -1e-6
    return l0, l1, l2, inside, det


def polygon_area(p):
    x = p[:, 0]
    y = p[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def ensure_ccw(p):
    return p if polygon_area(p) > 0.0 else p[::-1].copy()


def clip_polygon(subject, clip):
    """Sutherland-Hodgman intersection of two convex polygons (clip CCW)."""
    out = [tuple(p) for p in subject]
    m = len(clip)
    for i in range(m):
        if not out:
            return []
        ax, ay = clip[i]
        bx, by = clip[(i + 1) % m]
        ex = bx - ax
        ey = by - ay
        new = []
        for j in range(len(out)):
            px, py = out[j]
            qx, qy = out[(j + 1) % len(out)]
            sp = ex * (py - ay) - ey * (px - ax)
            sq = ex * (qy - ay) - ey * (qx - ax)
            pin = sp >= -1e-12
            qin = sq >= -1e-12
            if pin:
                new.append((px, py))
            if pin != qin:
                den = (px - qx) * ey - (py - qy) * ex
                if abs(den) > 1e-18:
                    tt = ((px - ax) * ey - (py - ay) * ex) / den
                    new.append((px + tt * (qx - px), py + tt * (qy - py)))
        out = new
    return out


class FEField(object):
    """Robust continuous Q4/T3 nodal FE field evaluator.

    Semantics: 1 mm spatial bins with bbox margin 1e-6, Q4 Newton inverse map
    accepted only when converged (residual < 1e-8), |xi|,|eta| <= 1+1e-5 and
    detJ > 0; T3 barycentric accepted when min lambda >= -1e-6.  Candidate
    order is nearest-centroid first; non-converged / non-containing candidates
    are rejected (fixes the v3 FEField false-accept defect).
    """

    def __init__(self, mesh, d_by_nid, bin_size=1.0):
        self.mesh = mesh
        self.bin_size = bin_size
        self.nodes = mesh["nodes"]
        qids = sorted(mesh["quads"].keys())
        tids = sorted(mesh["tris"].keys())
        self.qids = qids
        self.tids = tids
        self.nq = len(qids)
        self.nt = len(tids)
        self.qconn = np.array([[n for n in mesh["quads"][e]] for e in qids], dtype=np.int64) if qids else np.zeros((0, 4), dtype=np.int64)
        self.tconn = np.array([[n for n in mesh["tris"][e]] for e in tids], dtype=np.int64) if tids else np.zeros((0, 3), dtype=np.int64)
        # Local arrays indexed by sorted mesh node id (dense for vectorisation)
        self.nids = sorted(self.nodes.keys())
        self.nid_to_i = {n: i for i, n in enumerate(self.nids)}
        self.X = np.array([self.nodes[n][0] for n in self.nids], dtype=float)
        self.Y = np.array([self.nodes[n][1] for n in self.nids], dtype=float)
        self.d = np.array([float(d_by_nid.get(n, 0.0)) for n in self.nids], dtype=float)
        self.qc = np.array([[self.nid_to_i[n] for n in conn] for conn in self.qconn], dtype=np.int64) if self.nq else np.zeros((0, 4), dtype=np.int64)
        self.tc = np.array([[self.nid_to_i[n] for n in conn] for conn in self.tconn], dtype=np.int64) if self.nt else np.zeros((0, 3), dtype=np.int64)
        self.qx = self.X[self.qc] if self.nq else np.zeros((0, 4))
        self.qy = self.Y[self.qc] if self.nq else np.zeros((0, 4))
        self.tx = self.X[self.tc] if self.nt else np.zeros((0, 3))
        self.ty = self.Y[self.tc] if self.nt else np.zeros((0, 3))
        self.qcx = self.qx.mean(axis=1) if self.nq else np.zeros(0)
        self.qcy = self.qy.mean(axis=1) if self.nq else np.zeros(0)
        self.tcx = self.tx.mean(axis=1) if self.nt else np.zeros(0)
        self.tcy = self.ty.mean(axis=1) if self.nt else np.zeros(0)
        self.qxmin = self.qx.min(axis=1) if self.nq else np.zeros(0)
        self.qxmax = self.qx.max(axis=1) if self.nq else np.zeros(0)
        self.qymin = self.qy.min(axis=1) if self.nq else np.zeros(0)
        self.qymax = self.qy.max(axis=1) if self.nq else np.zeros(0)
        self.txmin = self.tx.min(axis=1) if self.nt else np.zeros(0)
        self.txmax = self.tx.max(axis=1) if self.nt else np.zeros(0)
        self.tymin = self.ty.min(axis=1) if self.nt else np.zeros(0)
        self.tymax = self.ty.max(axis=1) if self.nt else np.zeros(0)
        bs = self.bin_size
        self.bins = defaultdict(list)
        for i in range(self.nq):
            for ix in range(int(math.floor(self.qxmin[i] / bs)), int(math.floor(self.qxmax[i] / bs)) + 1):
                for iy in range(int(math.floor(self.qymin[i] / bs)), int(math.floor(self.qymax[i] / bs)) + 1):
                    self.bins[(ix, iy)].append(i)
        for j in range(self.nt):
            i = self.nq + j
            for ix in range(int(math.floor(self.txmin[j] / bs)), int(math.floor(self.txmax[j] / bs)) + 1):
                for iy in range(int(math.floor(self.tymin[j] / bs)), int(math.floor(self.tymax[j] / bs)) + 1):
                    self.bins[(ix, iy)].append(i)

    def eval_points(self, px, py, margin=1e-6):
        px = np.asarray(px, dtype=float)
        py = np.asarray(py, dtype=float)
        n = len(px)
        bs = self.bin_size
        prim = np.full(n, -1, dtype=np.int64)
        alt = [[] for _ in range(n)]
        bx = np.floor(px / bs).astype(int)
        by = np.floor(py / bs).astype(int)
        for k in range(n):
            cands = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    cands.extend(self.bins.get((int(bx[k]) + dx, int(by[k]) + dy), ()))
            if not cands:
                continue
            x = px[k]
            y = py[k]
            good = []
            for i in cands:
                if i < self.nq:
                    if (x < self.qxmin[i] - margin or x > self.qxmax[i] + margin
                            or y < self.qymin[i] - margin or y > self.qymax[i] + margin):
                        continue
                    d2 = (x - self.qcx[i]) ** 2 + (y - self.qcy[i]) ** 2
                else:
                    j = i - self.nq
                    if (x < self.txmin[j] - margin or x > self.txmax[j] + margin
                            or y < self.tymin[j] - margin or y > self.tymax[j] + margin):
                        continue
                    d2 = (x - self.tcx[j]) ** 2 + (y - self.tcy[j]) ** 2
                good.append((d2, i))
            if not good:
                continue
            good.sort()
            prim[k] = good[0][1]
            alt[k] = [i for _, i in good[1:]]

        def test(eids, ks):
            out_w = np.zeros((len(ks), 4))
            out_in = np.zeros(len(ks), dtype=bool)
            qmask = eids < self.nq
            qi = np.where(qmask)[0]
            if len(qi):
                es = eids[qi]
                x0 = self.X[self.qc[es, 0]]; y0 = self.Y[self.qc[es, 0]]
                x1 = self.X[self.qc[es, 1]]; y1 = self.Y[self.qc[es, 1]]
                x2 = self.X[self.qc[es, 2]]; y2 = self.Y[self.qc[es, 2]]
                x3 = self.X[self.qc[es, 3]]; y3 = self.Y[self.qc[es, 3]]
                ex = px[ks[qi]]
                ey = py[ks[qi]]
                xi = np.zeros(len(qi))
                eta = np.zeros(len(qi))
                rx = np.ones(len(qi))
                ry = np.ones(len(qi))
                det = np.ones(len(qi))
                for _ in range(30):
                    a = 0.25 * (1 - xi) * (1 - eta)
                    b = 0.25 * (1 + xi) * (1 - eta)
                    cc = 0.25 * (1 + xi) * (1 + eta)
                    e = 0.25 * (1 - xi) * (1 + eta)
                    rx = a * x0 + b * x1 + cc * x2 + e * x3 - ex
                    ry = a * y0 + b * y1 + cc * y2 + e * y3 - ey
                    if np.max(np.abs(rx)) < 1e-12 and np.max(np.abs(ry)) < 1e-12:
                        break
                    d0 = -0.25 * (1 - eta)
                    d1 = 0.25 * (1 - eta)
                    d2 = 0.25 * (1 + eta)
                    d3 = -0.25 * (1 + eta)
                    e0 = -0.25 * (1 - xi)
                    e1 = -0.25 * (1 + xi)
                    e2 = 0.25 * (1 + xi)
                    e3 = 0.25 * (1 - xi)
                    j00 = d0 * x0 + d1 * x1 + d2 * x2 + d3 * x3
                    j01 = e0 * x0 + e1 * x1 + e2 * x2 + e3 * x3
                    j10 = d0 * y0 + d1 * y1 + d2 * y2 + d3 * y3
                    j11 = e0 * y0 + e1 * y1 + e2 * y2 + e3 * y3
                    det = j00 * j11 - j01 * j10
                    det = np.where(np.abs(det) < 1e-18, 1e-18, det)
                    xi -= (j11 * rx - j01 * ry) / det
                    eta -= (-j10 * rx + j00 * ry) / det
                a = 0.25 * (1 - xi) * (1 - eta)
                b = 0.25 * (1 + xi) * (1 - eta)
                cc = 0.25 * (1 + xi) * (1 + eta)
                e = 0.25 * (1 - xi) * (1 + eta)
                rx = a * x0 + b * x1 + cc * x2 + e * x3 - ex
                ry = a * y0 + b * y1 + cc * y2 + e * y3 - ey
                resid = np.maximum(np.abs(rx), np.abs(ry))
                inside = (resid < 1e-8) & (np.abs(xi) <= 1.0 + 1e-5) & (np.abs(eta) <= 1.0 + 1e-5) & (det > 0.0)
                w = np.stack([a, b, cc, e], axis=1)
                out_w[qi] = w
                out_in[qi] = inside
            ti = np.where(~qmask)[0]
            if len(ti):
                es = eids[ti] - self.nq
                x0 = self.X[self.tc[es, 0]]; y0 = self.Y[self.tc[es, 0]]
                x1 = self.X[self.tc[es, 1]]; y1 = self.Y[self.tc[es, 1]]
                x2 = self.X[self.tc[es, 2]]; y2 = self.Y[self.tc[es, 2]]
                ex = px[ks[ti]]
                ey = py[ks[ti]]
                det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
                det = np.where(np.abs(det) < 1e-18, 1e-18, det)
                l1 = ((ex - x0) * (y2 - y0) - (x2 - x0) * (ey - y0)) / det
                l2 = ((x1 - x0) * (ey - y0) - (ex - x0) * (y1 - y0)) / det
                l0 = 1.0 - l1 - l2
                inside = (np.minimum(np.minimum(l0, l1), l2) >= -1e-6)
                out_w[ti, 0] = l0
                out_w[ti, 1] = l1
                out_w[ti, 2] = l2
                out_in[ti] = inside
            return out_w, out_in

        idx_all = np.where(prim >= 0)[0]
        W = np.zeros((n, 4))
        inside = np.zeros(n, dtype=bool)
        eid = np.full(n, -1, dtype=np.int64)
        if len(idx_all):
            w, ins = test(prim[idx_all], idx_all)
            W[idx_all] = w
            inside[idx_all] = ins
            eid[idx_all] = prim[idx_all]
        bad = np.where((prim >= 0) & (~inside))[0]
        for k in bad:
            for i in alt[k]:
                w1, ins1 = test(np.array([i]), np.array([k]))
                if ins1[0]:
                    eid[k] = i
                    W[k] = w1[0]
                    inside[k] = True
                    break
        return eid, W, inside

    def eval_values(self, px, py):
        eid, W, inside = self.eval_points(px, py)
        val = np.full(len(inside), np.nan)
        qm = inside & (eid < self.nq) & (eid >= 0)
        if qm.any():
            val[qm] = np.sum(W[qm] * self.d[self.qc[eid[qm]]], axis=1)
        tm = inside & (eid >= self.nq)
        if tm.any():
            val[tm] = np.sum(W[tm, :3] * self.d[self.tc[eid[tm] - self.nq]], axis=1)
        return val, inside

    def weights_conn(self, eid, W):
        C = np.zeros((len(eid), 4), dtype=np.int64)
        W4 = np.zeros((len(eid), 4))
        qm = (eid < self.nq) & (eid >= 0)
        C[qm] = self.qc[eid[qm]]
        W4[qm] = W[qm]
        tm = eid >= self.nq
        C[tm, :3] = self.tc[eid[tm] - self.nq]
        W4[tm, :3] = W[tm, :3]
        return C, W4


def mesh_arrays(mesh):
    nodes = mesh["nodes"]
    nids = sorted(nodes.keys())
    nid_to_i = {n: i for i, n in enumerate(nids)}
    X = np.array([nodes[n][0] for n in nids], dtype=float)
    Y = np.array([nodes[n][1] for n in nids], dtype=float)
    qids = sorted(mesh["quads"].keys())
    tids = sorted(mesh["tris"].keys())
    qconn = np.array([[nid_to_i[n] for n in mesh["quads"][e]] for e in qids], dtype=np.int64) if qids else np.zeros((0, 4), dtype=np.int64)
    tconn = np.array([[nid_to_i[n] for n in mesh["tris"][e]] for e in tids], dtype=np.int64) if tids else np.zeros((0, 3), dtype=np.int64)
    return nids, nid_to_i, X, Y, qids, tids, qconn, tconn


def quad_areas(X, Y, qconn):
    if len(qconn) == 0:
        return np.zeros(0)
    x = X[qconn]
    y = Y[qconn]
    return 0.5 * np.abs(np.sum(x * np.roll(y, -1, axis=1) - np.roll(x, -1, axis=1) * y, axis=1))


def tri_areas(X, Y, tconn):
    if len(tconn) == 0:
        return np.zeros(0)
    return 0.5 * np.abs((X[tconn[:, 1]] - X[tconn[:, 0]]) * (Y[tconn[:, 2]] - Y[tconn[:, 0]])
                        - (X[tconn[:, 2]] - X[tconn[:, 0]]) * (Y[tconn[:, 1]] - Y[tconn[:, 0]]))


def nodal_area_weights(X, Y, qconn, tconn):
    qa = quad_areas(X, Y, qconn)
    ta = tri_areas(X, Y, tconn)
    area = np.zeros(len(X))
    for q in range(len(qconn)):
        area[qconn[q]] += qa[q] / 4.0
    for t in range(len(tconn)):
        area[tconn[t]] += ta[t] / 3.0
    return qa, ta, area, float(qa.sum() + ta.sum())


def fracture_energy(X, Y, qconn, tconn, d, l0=L0_DEFAULT, gc=GC_DEFAULT):
    """Frozen-UEL phase-field fracture functional (Q4 2x2, T3 1-point)."""
    Ed = 0.0
    Eg = 0.0
    for q in range(len(qconn)):
        c = qconn[q]
        co = np.stack([X[c], Y[c]], axis=1)
        dc = d[c]
        for xi, eta in GP4:
            N = q_shape(xi, eta)
            dN = np.array([[-0.25 * (1 - eta), 0.25 * (1 - eta), 0.25 * (1 + eta), -0.25 * (1 + eta)],
                           [-0.25 * (1 - xi), -0.25 * (1 + xi), 0.25 * (1 + xi), 0.25 * (1 - xi)]])
            J = dN @ co
            detJ = J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]
            if detJ <= 0:
                continue
            invJ = np.array([[J[1, 1], -J[0, 1]], [-J[1, 0], J[0, 0]]]) / detJ
            grad = invJ @ (dN @ dc)
            dg = float(N @ dc)
            Ed += detJ * gc * 0.5 * dg * dg / l0
            Eg += detJ * gc * 0.5 * l0 * float(grad @ grad)
    for t in range(len(tconn)):
        c = tconn[t]
        co = np.stack([X[c], Y[c]], axis=1)
        dc = d[c]
        dN = np.array([[1.0, 0.0, -1.0], [0.0, 1.0, -1.0]])
        J = dN @ co
        detJ = J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]
        if detJ <= 0:
            continue
        invJ = np.array([[J[1, 1], -J[0, 1]], [-J[1, 0], J[0, 0]]]) / detJ
        grad = invJ @ (dN @ dc)
        dg = float(dc.mean())
        # frozen UEL applies W3=0.5 with detJ=2*area -> detJ*0.5 = area
        Ed += detJ * 0.5 * gc * 0.5 * dg * dg / l0
        Eg += detJ * 0.5 * gc * 0.5 * l0 * float(grad @ grad)
    return Ed + Eg, Ed, Eg


def build_canonical_sets(mesh, donor_field, baseline_d=None):
    """Build the registered canonical audit sample sets M1..M7 on `mesh`.

    `donor_field` is an FEField on the donor mesh with donor nodal damage in
    `.d`; it returns receiver shape weights and donor FE values.  `baseline_d`
    (receiver nodal array aligned with sorted receiver node ids) is used only
    for the registered wake-interior selection (max nodal d > 0.05).
    """
    nids, nid_to_i, X, Y, qids, tids, qconn, tconn = mesh_arrays(mesh)
    N = len(nids)
    # Receiver field evaluator for weights only
    rfield = FEField(mesh, {n: 0.0 for n in nids}, bin_size=1.0)

    def donor_eval(px, py):
        return donor_field.eval_values(px, py)

    sets = {}

    # donor phase nodes coordinate list: donor field own nodes
    dX = donor_field.X
    dY = donor_field.Y
    dnod = donor_field.d.copy()
    # M1: donor phase nodes.
    reid, rW, rins = rfield.eval_points(dX, dY)
    assert rins.all(), "M1 donor nodes not all inside receiver mesh"
    C1, W1 = rfield.weights_conn(reid, rW)
    sets["M1_donor_phase_nodes"] = {"C": C1, "W": W1, "pts": np.stack([dX, dY], 1),
                                    "donor": dnod.copy(), "weight": np.zeros(len(dX))}
    # M2: receiver phase nodes
    dv2, ins2 = donor_eval(X, Y)
    assert ins2.all(), "M2 receiver nodes not all inside donor mesh"
    C2 = np.zeros((N, 4), dtype=np.int64)
    W2 = np.zeros((N, 4))
    C2[:, 0] = np.arange(N)
    W2[:, 0] = 1.0
    sets["M2_receiver_phase_nodes"] = {"C": C2, "W": W2, "pts": np.stack([X, Y], 1),
                                       "donor": dv2.copy(), "weight": np.zeros(N)}
    # M3: receiver quad Gauss points
    nq = len(qconn)
    m3pts = []
    C3 = np.zeros((nq * 4, 4), dtype=np.int64)
    W3 = np.zeros((nq * 4, 4))
    k = 0
    for q in range(nq):
        c = qconn[q]
        co = np.stack([X[c], Y[c]], 1)
        for xi, eta in GP4:
            w = q_shape(xi, eta)
            m3pts.append(w @ co)
            C3[k] = c
            W3[k] = w
            k += 1
    m3pts = np.array(m3pts)
    dv3, ins3 = donor_eval(m3pts[:, 0], m3pts[:, 1])
    assert ins3.all(), "M3 not all inside donor mesh"
    sets["M3_receiver_quad_gauss_points"] = {"C": C3, "W": W3, "pts": m3pts,
                                             "donor": dv3.copy(), "weight": np.zeros(len(m3pts))}
    # M4: receiver tri integration points
    nt = len(tconn)
    if nt:
        m4pts = np.array([[X[tconn[t]].mean(), Y[tconn[t]].mean()] for t in range(nt)], dtype=float)
        C4 = np.zeros((nt, 4), dtype=np.int64)
        W4 = np.zeros((nt, 4))
        C4[:, :3] = tconn
        W4[:, :3] = 1.0 / 3.0
        dv4, ins4 = donor_eval(m4pts[:, 0], m4pts[:, 1])
        assert ins4.all(), "M4 not all inside donor mesh"
        sets["M4_receiver_tri_integration_points"] = {"C": C4, "W": W4, "pts": m4pts,
                                                      "donor": dv4.copy(), "weight": np.zeros(len(m4pts))}
    else:
        sets["M4_receiver_tri_integration_points"] = {"C": np.zeros((0, 4), dtype=np.int64),
                                                      "W": np.zeros((0, 4)), "pts": np.zeros((0, 2)),
                                                      "donor": np.zeros(0), "weight": np.zeros(0)}
    # Baseline receiver nodal damage used only for the registered wake sample selection.
    if baseline_d is None:
        base_d = np.array([donor_field.eval_values(np.array([X[i]]), np.array([Y[i]]))[0][0] for i in range(N)])
    else:
        base_d = np.asarray(baseline_d, dtype=float)
    # M5: wake interior quad samples
    qa = quad_areas(X, Y, qconn)
    wake_q = [q for q in range(nq) if base_d[qconn[q]].max() > WAKE]
    n5 = len(wake_q) * 9
    C5 = np.zeros((n5, 4), dtype=np.int64)
    W5 = np.zeros((n5, 4))
    pts5 = []
    k = 0
    for q in wake_q:
        c = qconn[q]
        co = np.stack([X[c], Y[c]], 1)
        for xi in SUB3:
            for eta in SUB3:
                w = q_shape(xi, eta)
                pts5.append(w @ co)
                C5[k] = c
                W5[k] = w
                k += 1
    pts5 = np.array(pts5) if pts5 else np.zeros((0, 2))
    if len(pts5):
        dv5, ins5 = donor_eval(pts5[:, 0], pts5[:, 1])
        assert ins5.all(), "M5 not all inside donor mesh"
        w5 = np.repeat(qa[wake_q] / 9.0, 9)
    else:
        dv5 = np.zeros(0)
        w5 = np.zeros(0)
    sets["M5_wake_interior_quad_samples"] = {"C": C5, "W": W5, "pts": pts5,
                                             "donor": dv5.copy(), "weight": w5}
    # M6: wake interior tri samples
    ta = tri_areas(X, Y, tconn)
    wake_t = [t for t in range(nt) if base_d[tconn[t]].max() > WAKE]
    n6 = len(wake_t) * 4
    C6 = np.zeros((n6, 4), dtype=np.int64)
    W6 = np.zeros((n6, 4))
    pts6 = []
    k = 0
    for t in wake_t:
        c = tconn[t]
        co = np.stack([X[c], Y[c]], 1)
        for b in BARY4:
            w = np.array(b)
            pts6.append(w @ co)
            C6[k, :3] = c
            W6[k, :3] = w
            k += 1
    pts6 = np.array(pts6) if pts6 else np.zeros((0, 2))
    if len(pts6):
        dv6, ins6 = donor_eval(pts6[:, 0], pts6[:, 1])
        assert ins6.all(), "M6 not all inside donor mesh"
        w6 = np.repeat(ta[wake_t] / 4.0, 4)
    else:
        dv6 = np.zeros(0)
        w6 = np.zeros(0)
    sets["M6_wake_interior_tri_samples"] = {"C": C6, "W": W6, "pts": pts6,
                                            "donor": dv6.copy(), "weight": w6}
    # M7: receiver element centroids
    p7q = np.array([[X[qconn[q]].mean(), Y[qconn[q]].mean()] for q in range(nq)])
    p7t = np.array([[X[tconn[t]].mean(), Y[tconn[t]].mean()] for t in range(nt)]) if nt else np.zeros((0, 2))
    pts7 = np.vstack([p7q, p7t]) if len(p7t) else p7q
    C7 = np.zeros((len(pts7), 4), dtype=np.int64)
    W7 = np.zeros((len(pts7), 4))
    C7[:nq] = qconn
    W7[:nq] = 0.25
    if nt:
        C7[nq:, :3] = tconn
        W7[nq:, :3] = 1.0 / 3.0
    dv7, ins7 = donor_eval(pts7[:, 0], pts7[:, 1])
    assert ins7.all(), "M7 not all inside donor mesh"
    sets["M7_receiver_element_centroids"] = {"C": C7, "W": W7, "pts": pts7,
                                             "donor": dv7.copy(), "weight": np.zeros(len(pts7))}
    return sets, base_d


def eval_set(s, d):
    return np.sum(s["W"] * d[s["C"]], axis=1)


def audit_set(s, d, tol=TOL, name=""):
    vals = eval_set(s, d)
    delta = vals - s["donor"]
    ok = np.isfinite(delta)
    n = int(len(delta))
    nin = int(ok.sum())
    if nin == 0:
        return {"name": name, "n_samples": n, "n_in_domain": 0, "min_delta": None,
                "max_delta": None, "violations": 0, "passes_gate": False}
    dmin = float(np.min(delta[ok]))
    dmax = float(np.max(delta[ok]))
    # deterministic sum using math.fsum over sorted finite values
    dfin = delta[ok]
    dsum = math.fsum(float(v) for v in dfin)
    viol_mask = ok & (delta < -tol)
    nv = int(viol_mask.sum())
    worst_idx = np.argsort(delta)[:10]
    worst = []
    for i in worst_idx:
        if not ok[i]:
            continue
        pt = s["pts"][i]
        worst.append({"delta": float(delta[i]), "x": float(pt[0]), "y": float(pt[1]),
                      "d_receiver_FE": float(vals[i]), "d_donor_FE": float(s["donor"][i])})
    return {
        "name": name,
        "n_samples": n,
        "n_in_domain": nin,
        "n_out_of_domain": n - nin,
        "min_delta": dmin,
        "max_delta": dmax,
        "mean_delta_fsum": dsum / nin,
        "violations": nv,
        "max_healing_violation_mag": max(0.0, -dmin),
        "passes_gate": bool(dmin >= -tol),
        "worst_points": worst,
        "affected_area_mm2": float(s["weight"][viol_mask].sum()) if ("weight" in s and len(s["weight"]) == n) else None,
    }


def sparse_rows_from_CW(C, W, n_nodes):
    ri = []
    ci = []
    va = []
    for j in range(4):
        wj = W[:, j]
        m = wj != 0.0
        rr = np.where(m)[0]
        if len(rr):
            ri.append(rr)
            ci.append(C[rr, j])
            va.append(wj[rr])
    if not ri:
        return sparse.csc_matrix((0, n_nodes))
    return sparse.coo_matrix((np.concatenate(va),
                              (np.concatenate(ri), np.concatenate(ci))),
                             shape=(len(C), n_nodes)).tocsc()


def build_constraint_system(sets, dense_grids=None, extra_C=None, extra_W=None, extra_b=None, n_nodes=None):
    """Assemble A,b for canonical M1..M7 plus optional dense violating rows and extra rows."""
    mats = []
    bs = []
    for key in ["M1_donor_phase_nodes", "M2_receiver_phase_nodes", "M3_receiver_quad_gauss_points",
                "M4_receiver_tri_integration_points", "M5_wake_interior_quad_samples",
                "M6_wake_interior_tri_samples", "M7_receiver_element_centroids"]:
        s = sets[key]
        if len(s["C"]) == 0:
            continue
        mats.append(sparse_rows_from_CW(s["C"], s["W"], n_nodes))
        bs.append(s["donor"])
    for g in (dense_grids or []):
        if len(g["C_sel"]) == 0:
            continue
        mats.append(sparse_rows_from_CW(g["C_sel"], g["W_sel"], n_nodes))
        bs.append(g["donor_sel"])
    if extra_C is not None and len(extra_C):
        extra_C = np.asarray(extra_C, dtype=np.int64)
        extra_W = np.asarray(extra_W, dtype=float)
        extra_b = np.asarray(extra_b, dtype=float)
        mats.append(sparse_rows_from_CW(extra_C, extra_W, n_nodes))
        bs.append(extra_b)
    A = sparse.vstack(mats).tocsc() if mats else sparse.csc_matrix((0, n_nodes))
    b = np.concatenate(bs) if bs else np.zeros(0)
    return A, b


def dense_grid_rows(receiver_mesh, dense_npz, X, Y, qconn, tconn, donor_field):
    """Given a cached/per-built dense grid npz with pts/donor/etype/eidx/w,
    return only baseline-violating rows (delta < 0) and their donor values.
    The cached donor values are reused; if `donor` is missing recompute.
    """
    g = np.load(dense_npz)
    et = g["etype"]
    ei = g["eidx"]
    w = g["w"]
    donor = g["donor"] if "donor" in g.files else None
    n = len(ei)
    C = np.zeros((n, 4), dtype=np.int64)
    W = np.zeros((n, 4))
    qm = et == 0
    C[qm] = qconn[ei[qm]]
    W[qm] = w[qm]
    tm = ~qm
    C[tm, :3] = tconn[ei[tm]]
    W[tm, :3] = w[tm, :3]
    return {"C": C, "W": W, "donor": donor, "etype": et, "eidx": ei, "pts": g["pts"]}


def select_dense_constraint_rows(grid, d_baseline):
    delta = np.sum(grid["W"] * d_baseline[grid["C"]], axis=1) - grid["donor"]
    sel = np.where(delta < 0.0)[0]
    return {"C_sel": grid["C"][sel], "W_sel": grid["W"][sel],
            "donor_sel": grid["donor"][sel], "sel": sel, "n_total": len(delta)}


def solve_linf(A, b, dlow):
    n = len(dlow)
    A1 = sparse.hstack([-A, sparse.csc_matrix((A.shape[0], 1))]).tocsr()
    rows2 = sparse.hstack([sparse.eye(n, format="csc"), sparse.csc_matrix(-np.ones((n, 1)))])
    A_ub = sparse.vstack([A1, rows2]).tocsr()
    b_ub = np.concatenate([-b, dlow])
    bounds = [(float(dlow[i]), 1.0) for i in range(n)] + [(0.0, 1.0)]
    c = np.zeros(n + 1)
    c[-1] = 1.0
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs",
                  options={"primal_feasibility_tolerance": 1e-10,
                           "dual_feasibility_tolerance": 1e-10})
    return (res.x[:n] if res.success else None), res


def solve_weighted(A, b, dlow, weights):
    res = linprog(weights, A_ub=(-A).tocsr(), b_ub=-b,
                  bounds=[(float(dlow[i]), 1.0) for i in range(len(dlow))],
                  method="highs", options={"primal_feasibility_tolerance": 1e-10,
                                           "dual_feasibility_tolerance": 1e-10})
    return (res.x if res.success else None), res


def model_metrics(d, d0, area_node, X, Y, qconn, tconn, E0=None, l0=L0_DEFAULT, gc=GC_DEFAULT):
    inc = d - d0
    out = {
        "d_min": float(d.min()),
        "d_max": float(d.max()),
        "bounds_violations_outside_0_1": int(((d < 0.0) | (d > 1.0)).sum()),
        "lower_bound_violations_below_baseline": int((d < d0 - 1e-12).sum()),
        "n_nodes_raised_gt_1e_12": int((inc > 1e-12).sum()),
        "n_nodes_raised_gt_1e_4": int((inc > 1e-4).sum()),
        "n_nodes_raised_gt_1e_3": int((inc > 1e-3).sum()),
        "n_nodes_raised_gt_1e_2": int((inc > 1e-2).sum()),
        "n_nodes_raised_gt_0p05": int((inc > 0.05).sum()),
        "n_nodes_raised_gt_0p1": int((inc > 0.1).sum()),
        "n_nodes_at_1": int((d >= 1.0 - 1e-12).sum()),
        "max_nodal_inflation": float(inc.max()),
        "area_weighted_total_inflation_mm2": float(np.dot(area_node, inc)),
    }
    if E0 is not None:
        E, Ed, Eg = fracture_energy(X, Y, qconn, tconn, d, l0, gc)
        out["E_f_total"] = float(E)
        out["E_f_d2"] = float(Ed)
        out["E_f_grad"] = float(Eg)
        out["delta_E_vs_baseline"] = float(E - E0)
        if E0 != 0:
            out["delta_E_vs_baseline_pct"] = float(100.0 * (E - E0) / E0)
    return out


def build_intersection_cases(receiver_mesh, donor_mesh, donor_d, receiver_d_for_sel=None,
                             bin_size=1.0, verbose=False):
    """Precompute all receiver-donor element-pair intersections and their level-1
    samples (polygon vertices + edge midpoints + centroid) with exact receiver
    and donor shape-function weights.

    Returns a dictionary of arrays + list of polygon vertex arrays.
    """
    rnids, rnid_to_i, rX, rY, rqids, rtids, rq, rt = mesh_arrays(receiver_mesh)
    dnids, dnid_to_i, dX, dY, dqids, dtids, dq, dt = mesh_arrays(donor_mesh)
    dnod = np.array([float(donor_d[n]) for n in dnids])
    dq_x = dX[dq]
    dq_y = dY[dq]
    dt_x = dX[dt]
    dt_y = dY[dt]
    dqxmin = dq_x.min(1); dqxmax = dq_x.max(1); dqymin = dq_y.min(1); dqymax = dq_y.max(1)
    dtxmin = dt_x.min(1); dtxmax = dt_x.max(1); dtymin = dt_y.min(1); dtymax = dt_y.max(1)
    dbins = defaultdict(list)
    bs = bin_size
    for i in range(len(dq)):
        for ix in range(int(math.floor(dqxmin[i] / bs)), int(math.floor(dqxmax[i] / bs)) + 1):
            for iy in range(int(math.floor(dqymin[i] / bs)), int(math.floor(dqymax[i] / bs)) + 1):
                dbins[(ix, iy)].append(i)
    for j in range(len(dt)):
        i = len(dq) + j
        for ix in range(int(math.floor(dtxmin[j] / bs)), int(math.floor(dtxmax[j] / bs)) + 1):
            for iy in range(int(math.floor(dtymin[j] / bs)), int(math.floor(dtymax[j] / bs)) + 1):
                dbins[(ix, iy)].append(i)
    # receiver polygons
    rpolys = []
    for q in range(len(rq)):
        p = ensure_ccw(np.stack([rX[rq[q]], rY[rq[q]]], axis=1))
        rpolys.append((0, q, p))
    for t in range(len(rt)):
        p = ensure_ccw(np.stack([rX[rt[t]], rY[rt[t]]], axis=1))
        rpolys.append((1, t, p))
    case_rkind = []
    case_ridx = []
    case_dkind = []
    case_didx = []
    case_area = []
    case_poly = []
    S_Crec = []; S_Wrec = []; S_Cdon = []; S_Wdon = []; S_case = []; S_xy = []
    sample_starts = []
    sample_ends = []
    cur_sample = 0

    def add_pair_samples(rkind, ridx, dkind, didx, poly_pts, rcoords, dcoords, pair_id):
        nonlocal cur_sample
        # poly_pts: list of (x,y) sample points (vertices + midpoints + centroid)
        for (px, py) in poly_pts:
            # receiver local weights
            if rkind == 0:
                xi, eta, conv, resid, det = inv_quad(rcoords, px, py)
                if not (conv and abs(xi) <= 1 + 1e-5 and abs(eta) <= 1 + 1e-5):
                    # fall back: no constraint row if mapping numerically marginal
                    continue
                w = q_shape(min(1.0, max(-1.0, xi)), min(1.0, max(-1.0, eta)))
                Crec = rq[ridx]
            else:
                l0, l1, l2, inside, det = tri_weights(rcoords, px, py)
                if not inside:
                    continue
                w = np.array([l0, l1, l2, 0.0])
                Crec = np.array([rt[ridx][0], rt[ridx][1], rt[ridx][2], rt[ridx][0]])
            if dkind == 0:
                xid, etad, convd, residd, detd = inv_quad(dcoords, px, py)
                if not (convd and abs(xid) <= 1 + 1e-5 and abs(etad) <= 1 + 1e-5):
                    continue
                wd = q_shape(min(1.0, max(-1.0, xid)), min(1.0, max(-1.0, etad)))
                Cdon = dq[didx]
            else:
                l0, l1, l2, inside, det = tri_weights(dcoords, px, py)
                if not inside:
                    continue
                wd = np.array([l0, l1, l2, 0.0])
                Cdon = np.array([dt[didx][0], dt[didx][1], dt[didx][2], dt[didx][0]])
            S_Crec.append(Crec)
            S_Wrec.append(w)
            S_Cdon.append(Cdon)
            S_Wdon.append(wd)
            S_case.append(pair_id)
            S_xy.append((px, py))
            cur_sample += 1

    for (rkind, ridx, poly) in rpolys:
        xmin, xmax = poly[:, 0].min(), poly[:, 0].max()
        ymin, ymax = poly[:, 1].min(), poly[:, 1].max()
        cands = set()
        for ix in range(int(math.floor(xmin / bs)), int(math.floor(xmax / bs)) + 1):
            for iy in range(int(math.floor(ymin / bs)), int(math.floor(ymax / bs)) + 1):
                cands.update(dbins.get((ix, iy), ()))
        for di in cands:
            if di < len(dq):
                if dqxmax[di] < xmin - 1e-12 or dqxmin[di] > xmax + 1e-12 or dqymax[di] < ymin - 1e-12 or dqymin[di] > ymax + 1e-12:
                    continue
                cp = ensure_ccw(np.stack([dq_x[di], dq_y[di]], axis=1))
                dkind = 0; didx = di; dcoords = np.stack([dq_x[di], dq_y[di]], axis=1)
            else:
                j = di - len(dq)
                if dtxmax[j] < xmin - 1e-12 or dtxmin[j] > xmax + 1e-12 or dtymax[j] < ymin - 1e-12 or dtymin[j] > ymax + 1e-12:
                    continue
                cp = ensure_ccw(np.stack([dt_x[j], dt_y[j]], axis=1))
                dkind = 1; didx = j; dcoords = np.stack([dt_x[j], dt_y[j]], axis=1)
            ip = clip_polygon(poly, cp)
            if len(ip) < 3:
                continue
            ipa = ensure_ccw(np.array(ip, dtype=float))
            ar = abs(polygon_area(ipa))
            if ar < 1e-12:
                continue
            pair_id = len(case_poly)
            case_rkind.append(rkind)
            case_ridx.append(ridx)
            case_dkind.append(dkind)
            case_didx.append(didx)
            case_area.append(ar)
            case_poly.append(ipa)
            # level-1 samples: vertices, edge midpoints, centroid
            samples = [tuple(p) for p in ipa]
            for k in range(len(ipa)):
                a = ipa[k]
                b = ipa[(k + 1) % len(ipa)]
                samples.append(((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0))
            samples.append((float(ipa[:, 0].mean()), float(ipa[:, 1].mean())))
            sample_starts.append(cur_sample)
            if rkind == 0:
                rcoords = np.stack([rX[rq[ridx]], rY[rq[ridx]]], axis=1)
            else:
                rcoords = np.array([[rX[rt[ridx][0]], rY[rt[ridx][0]]],
                                    [rX[rt[ridx][1]], rY[rt[ridx][1]]],
                                    [rX[rt[ridx][2]], rY[rt[ridx][2]]]])
            add_pair_samples(rkind, ridx, dkind, didx, samples, rcoords, dcoords, pair_id)
            sample_ends.append(cur_sample)
    out = {
        "receiver_mesh_arrays": {"nids": rnids, "X": rX, "Y": rY, "qids": rqids, "tids": rtids,
                                  "qconn": rq, "tconn": rt, "nq": len(rq), "nt": len(rt)},
        "donor_mesh_arrays": {"nids": dnids, "X": dX, "Y": dY, "qids": dqids, "tids": dtids,
                               "qconn": dq, "tconn": dt, "nq": len(dq), "nt": len(dt)},
        "donor_nodal_d": dnod,
        "case_rkind": np.array(case_rkind, dtype=np.int8),
        "case_ridx": np.array(case_ridx, dtype=np.int64),
        "case_dkind": np.array(case_dkind, dtype=np.int8),
        "case_didx": np.array(case_didx, dtype=np.int64),
        "case_area": np.array(case_area, dtype=float),
        "case_poly": case_poly,
        "sample_starts": np.array(sample_starts, dtype=np.int64),
        "sample_ends": np.array(sample_ends, dtype=np.int64),
        "sample_Crec": np.array(S_Crec, dtype=np.int64) if S_Crec else np.zeros((0, 4), dtype=np.int64),
        "sample_Wrec": np.array(S_Wrec, dtype=float) if S_Wrec else np.zeros((0, 4)),
        "sample_Cdon": np.array(S_Cdon, dtype=np.int64) if S_Cdon else np.zeros((0, 4), dtype=np.int64),
        "sample_Wdon": np.array(S_Wdon, dtype=float) if S_Wdon else np.zeros((0, 4)),
        "sample_case": np.array(S_case, dtype=np.int64),
        "sample_xy": np.array(S_xy, dtype=float) if S_xy else np.zeros((0, 2)),
        "n_samples": cur_sample,
    }
    if verbose:
        print("[core] intersections: cases=%d samples=%d" % (len(case_poly), cur_sample), flush=True)
    return out


def pair_sample_delta(cases, d_rec, d_don):
    Crec = cases["sample_Crec"]; Wrec = cases["sample_Wrec"]
    Cdon = cases["sample_Cdon"]; Wdon = cases["sample_Wdon"]
    rec = np.sum(Wrec * d_rec[Crec], axis=1)
    don = np.sum(Wdon * d_don[Cdon], axis=1)
    return rec - don


def pair_min_delta(cases, delta):
    n = len(cases["case_area"])
    mins = np.full(n, np.inf)
    if len(delta) == 0:
        return mins
    # sample_starts/ends may be equal for skipped samples; use min.at
    for pid in range(n):
        a = cases["sample_starts"][pid]
        b = cases["sample_ends"][pid]
        if b > a:
            mins[pid] = float(np.min(delta[a:b]))
    return mins


def polygon_lattice(poly, level):
    """Barycentric lattice samples over a fan triangulation of a convex polygon
    from its centroid.  level=1 returns vertices + centroid; level=2 adds edge
    and radial midpoints, etc.  Returns unique points."""
    c = poly.mean(axis=0)
    pts = []
    seen = set()
    n = len(poly)
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        for ii in range(level + 1):
            for jj in range(level + 1 - ii):
                l1 = ii / float(level)
                l2 = jj / float(level)
                l3 = 1.0 - l1 - l2
                p = l1 * a + l2 * b + l3 * c
                key = (round(float(p[0]), 11), round(float(p[1]), 11))
                if key not in seen:
                    seen.add(key)
                    pts.append(p)
    return np.array(pts)


def refine_case_samples(cases, case_ids, level, d_rec, d_don, receiver_mesh, donor_mesh):
    """Generate additional lattice sample points for selected element pairs and
    evaluate delta using the same generalized geometry.  Returns Crec,Wrec,Cdon,Wdon,xy,delta,pair_id."""
    rarr = cases["receiver_mesh_arrays"]
    darr = cases["donor_mesh_arrays"]
    rX, rY = rarr["X"], rarr["Y"]
    dX, dY = darr["X"], darr["Y"]
    rq, rt = rarr["qconn"], rarr["tconn"]
    dq, dt = darr["qconn"], darr["tconn"]
    out_Cr = []; out_Wr = []; out_Cd = []; out_Wd = []; out_xy = []; out_pid = []; out_delta = []
    for pid in case_ids:
        poly = cases["case_poly"][pid]
        rkind = int(cases["case_rkind"][pid]); ridx = int(cases["case_ridx"][pid])
        dkind = int(cases["case_dkind"][pid]); didx = int(cases["case_didx"][pid])
        if rkind == 0:
            rc = np.stack([rX[rq[ridx]], rY[rq[ridx]]], axis=1)
            rc_nodes = rq[ridx]
        else:
            rc = np.array([[rX[rt[ridx][0]], rY[rt[ridx][0]]],
                           [rX[rt[ridx][1]], rY[rt[ridx][1]]],
                           [rX[rt[ridx][2]], rY[rt[ridx][2]]]])
            rc_nodes = rt[ridx]
        if dkind == 0:
            dc = np.stack([dX[dq[didx]], dY[dq[didx]]], axis=1)
            dc_nodes = dq[didx]
        else:
            dc = np.array([[dX[dt[didx][0]], dY[dt[didx][0]]],
                           [dX[dt[didx][1]], dY[dt[didx][1]]],
                           [dX[dt[didx][2]], dY[dt[didx][2]]]])
            dc_nodes = dt[didx]
        pts = polygon_lattice(poly, level)
        for p in pts:
            px, py = float(p[0]), float(p[1])
            if rkind == 0:
                xi, eta, conv, resid, det = inv_quad(rc, px, py)
                if not (conv and abs(xi) <= 1 + 1e-5 and abs(eta) <= 1 + 1e-5):
                    continue
                wr = q_shape(min(1.0, max(-1.0, xi)), min(1.0, max(-1.0, eta)))
                Cr = np.array([rc_nodes[0], rc_nodes[1], rc_nodes[2], rc_nodes[3]])
                vr = float(wr @ d_rec[Cr])
            else:
                l0, l1, l2, inside, det = tri_weights(rc, px, py)
                if not inside:
                    continue
                wr = np.array([l0, l1, l2, 0.0])
                Cr = np.array([rc_nodes[0], rc_nodes[1], rc_nodes[2], rc_nodes[0]])
                vr = float(wr @ d_rec[Cr])
            if dkind == 0:
                xid, etad, convd, residd, detd = inv_quad(dc, px, py)
                if not (convd and abs(xid) <= 1 + 1e-5 and abs(etad) <= 1 + 1e-5):
                    continue
                wd = q_shape(min(1.0, max(-1.0, xid)), min(1.0, max(-1.0, etad)))
                Cd = np.array([dc_nodes[0], dc_nodes[1], dc_nodes[2], dc_nodes[3]])
                vd = float(wd @ d_don[Cd])
            else:
                l0, l1, l2, inside, det = tri_weights(dc, px, py)
                if not inside:
                    continue
                wd = np.array([l0, l1, l2, 0.0])
                Cd = np.array([dc_nodes[0], dc_nodes[1], dc_nodes[2], dc_nodes[0]])
                vd = float(wd @ d_don[Cd])
            out_Cr.append(Cr); out_Wr.append(wr); out_Cd.append(Cd); out_Wd.append(wd)
            out_xy.append((px, py)); out_pid.append(pid); out_delta.append(vr - vd)
    if not out_Cr:
        return {"Crec": np.zeros((0, 4), dtype=np.int64), "Wrec": np.zeros((0, 4)),
                "Cdon": np.zeros((0, 4), dtype=np.int64), "Wdon": np.zeros((0, 4)),
                "xy": np.zeros((0, 2)), "delta": np.zeros(0), "pair_id": np.zeros(0, dtype=np.int64)}
    return {"Crec": np.array(out_Cr, dtype=np.int64), "Wrec": np.array(out_Wr),
            "Cdon": np.array(out_Cd, dtype=np.int64), "Wdon": np.array(out_Wd),
            "xy": np.array(out_xy), "delta": np.array(out_delta),
            "pair_id": np.array(out_pid, dtype=np.int64)}


def eval_pair_field_at_xy(cases, pid, px, py, d_rec, d_don):
    """Evaluate delta at arbitrary physical point for one element-pair (no bounds check)."""
    rarr = cases["receiver_mesh_arrays"]; darr = cases["donor_mesh_arrays"]
    rX, rY = rarr["X"], rarr["Y"]; dX, dY = darr["X"], darr["Y"]
    rq, rt = rarr["qconn"], rarr["tconn"]; dq, dt = darr["qconn"], darr["tconn"]
    rkind = int(cases["case_rkind"][pid]); ridx = int(cases["case_ridx"][pid])
    dkind = int(cases["case_dkind"][pid]); didx = int(cases["case_didx"][pid])
    if rkind == 0:
        rc = np.stack([rX[rq[ridx]], rY[rq[ridx]]], axis=1)
        xi, eta, conv, resid, det = inv_quad(rc, px, py)
        if not (conv and abs(xi) <= 1 + 1e-5 and abs(eta) <= 1 + 1e-5):
            return None
        wr = q_shape(min(1.0, max(-1.0, xi)), min(1.0, max(-1.0, eta)))
        Cr = rq[ridx]
        vr = float(wr @ d_rec[Cr])
    else:
        rc = np.array([[rX[rt[ridx][0]], rY[rt[ridx][0]]],
                       [rX[rt[ridx][1]], rY[rt[ridx][1]]],
                       [rX[rt[ridx][2]], rY[rt[ridx][2]]]])
        l0, l1, l2, inside, det = tri_weights(rc, px, py)
        if not inside:
            return None
        vr = l0 * d_rec[rt[ridx][0]] + l1 * d_rec[rt[ridx][1]] + l2 * d_rec[rt[ridx][2]]
    if dkind == 0:
        dc = np.stack([dX[dq[didx]], dY[dq[didx]]], axis=1)
        xid, etad, convd, residd, detd = inv_quad(dc, px, py)
        if not (convd and abs(xid) <= 1 + 1e-5 and abs(etad) <= 1 + 1e-5):
            return None
        wd = q_shape(min(1.0, max(-1.0, xid)), min(1.0, max(-1.0, etad)))
        Cd = dq[didx]
        vd = float(wd @ d_don[Cd])
    else:
        dc = np.array([[dX[dt[didx][0]], dY[dt[didx][0]]],
                       [dX[dt[didx][1]], dY[dt[didx][1]]],
                       [dX[dt[didx][2]], dY[dt[didx][2]]]])
        l0, l1, l2, inside, det = tri_weights(dc, px, py)
        if not inside:
            return None
        vd = l0 * d_don[dt[didx][0]] + l1 * d_don[dt[didx][1]] + l2 * d_don[dt[didx][2]]
    return vr - vd


def local_minimize_pair(cases, pid, start_xy, d_rec, d_don, maxiter=60):
    """Local minimization of the FE field difference on one element pair using
    Nelder-Mead in physical coordinates with inside-pair penalty."""
    def obj(xy):
        v = eval_pair_field_at_xy(cases, pid, float(xy[0]), float(xy[1]), d_rec, d_don)
        if v is None:
            return 1.0e6
        return v
    try:
        r = minimize(obj, np.array(start_xy, dtype=float), method="Nelder-Mead",
                     options={"xatol": 1e-10, "fatol": 1e-14, "maxiter": maxiter})
        xy = r.x
        v = obj(xy)
        if v >= 1.0e6:
            return None
        return {"x": float(xy[0]), "y": float(xy[1]), "delta": float(v), "success": bool(r.success),
                "nit": int(r.nit)}
    except Exception:
        return None


def pair_weights_at_xy(cases, pid, px, py):
    """Return (Crec,Wrec,Cdon,Wdon) for a physical point if it maps inside both
    elements of the pair; else None."""
    rarr = cases["receiver_mesh_arrays"]; darr = cases["donor_mesh_arrays"]
    rX, rY = rarr["X"], rarr["Y"]; dX, dY = darr["X"], darr["Y"]
    rq, rt = rarr["qconn"], rarr["tconn"]; dq, dt = darr["qconn"], darr["tconn"]
    rkind = int(cases["case_rkind"][pid]); ridx = int(cases["case_ridx"][pid])
    dkind = int(cases["case_dkind"][pid]); didx = int(cases["case_didx"][pid])
    if rkind == 0:
        rc = np.stack([rX[rq[ridx]], rY[rq[ridx]]], axis=1)
        xi, eta, conv, resid, det = inv_quad(rc, px, py)
        if not (conv and abs(xi) <= 1 + 1e-5 and abs(eta) <= 1 + 1e-5):
            return None
        Wrec = q_shape(min(1.0, max(-1.0, xi)), min(1.0, max(-1.0, eta)))
        Crec = rq[ridx]
    else:
        rc = np.array([[rX[rt[ridx][0]], rY[rt[ridx][0]]],
                       [rX[rt[ridx][1]], rY[rt[ridx][1]]],
                       [rX[rt[ridx][2]], rY[rt[ridx][2]]]])
        l0, l1, l2, inside, det = tri_weights(rc, px, py)
        if not inside:
            return None
        Wrec = np.array([l0, l1, l2, 0.0])
        Crec = np.array([rt[ridx][0], rt[ridx][1], rt[ridx][2], rt[ridx][0]])
    if dkind == 0:
        dc = np.stack([dX[dq[didx]], dY[dq[didx]]], axis=1)
        xid, etad, convd, residd, detd = inv_quad(dc, px, py)
        if not (convd and abs(xid) <= 1 + 1e-5 and abs(etad) <= 1 + 1e-5):
            return None
        Wdon = q_shape(min(1.0, max(-1.0, xid)), min(1.0, max(-1.0, etad)))
        Cdon = dq[didx]
    else:
        dc = np.array([[dX[dt[didx][0]], dY[dt[didx][0]]],
                       [dX[dt[didx][1]], dY[dt[didx][1]]],
                       [dX[dt[didx][2]], dY[dt[didx][2]]]])
        l0, l1, l2, inside, det = tri_weights(dc, px, py)
        if not inside:
            return None
        Wdon = np.array([l0, l1, l2, 0.0])
        Cdon = np.array([dt[didx][0], dt[didx][1], dt[didx][2], dt[didx][0]])
    return Crec, Wrec, Cdon, Wdon


def build_dense_grid_generic(mesh, donor_field, kind):
    """Build a dense sample grid (dense5 or dense9) on a generic mesh."""
    nids, nid_to_i, X, Y, qids, tids, qconn, tconn = mesh_arrays(mesh)
    pts = []; et = []; ei = []; Wl = []
    if kind == "dense5":
        grid = np.linspace(-1.0, 1.0, 5); nb = 6
    else:
        grid = np.linspace(-1.0, 1.0, 9); nb = 8
    for q in range(len(qconn)):
        c = qconn[q]
        co = np.stack([X[c], Y[c]], axis=1)
        for xi in grid:
            for eta in grid:
                w = q_shape(xi, eta)
                pts.append(w @ co); et.append(0); ei.append(q); Wl.append(w)
    for t in range(len(tconn)):
        c = tconn[t]
        co = np.stack([X[c], Y[c]], axis=1)
        for ii in range(nb + 1):
            for jj in range(nb + 1 - ii):
                l1 = ii / float(nb); l2 = jj / float(nb); l0 = 1.0 - l1 - l2
                w = np.array([l0, l1, l2])
                pts.append(w @ co); et.append(1); ei.append(t); Wl.append(np.append(w, 0.0))
    pts = np.array(pts) if pts else np.zeros((0, 2))
    Wl = np.array(Wl) if Wl else np.zeros((0, 4))
    dv, ins = donor_field.eval_values(pts[:, 0], pts[:, 1]) if len(pts) else (np.zeros(0), np.zeros(0, dtype=bool))
    if len(pts) and not ins.all():
        raise RuntimeError("dense grid point outside donor mesh")
    et = np.array(et, dtype=np.int8); ei = np.array(ei, dtype=np.int64)
    n = len(ei)
    C = np.zeros((n, 4), dtype=np.int64); W = np.zeros((n, 4))
    qm = et == 0
    C[qm] = qconn[ei[qm]]; W[qm] = Wl[qm]
    tm = ~qm
    C[tm, :3] = tconn[ei[tm]]; W[tm, :3] = Wl[tm, :3]
    return {"C": C, "W": W, "donor": dv, "etype": et, "eidx": ei, "pts": pts}


def transfer_gp_history_generalized(donor_mesh, donor_h, receiver_mesh,
                                    slit_y=SLIT_Y, slit_a0=SLIT_A0, bin_size=2.5):
    """Generalized slit-aware GP history transfer with convex_clamp.

    donor_h: dict keyed by (donor_global_eid, gp_index_1based) values in MPa.
    Receiver output: dict keyed by (receiver_global_eid, gp_index) with the
    same convex-clamp bilinear rule for donor quads and donor-element GP mean
    for donor triangles.  A receiver GP with no containing donor element is
    reported in the returned `missing` set (never silently zeroed).
    """
    dn = donor_mesh["nodes"]
    dquads = donor_mesh["quads"]; dtris = donor_mesh["tris"]
    d_all = {}; d_all.update(dquads); d_all.update(dtris)
    upper = {}; lower = {}
    for eid, conn in d_all.items():
        cy = sum(dn[n][1] for n in conn) / float(len(conn))
        cx = sum(dn[n][0] for n in conn) / float(len(conn))
        if cx <= slit_a0 + 1e-9:
            (upper if cy >= slit_y - 1e-7 else lower)[eid] = conn
        else:
            upper[eid] = conn; lower[eid] = conn
    # Map local element connectivity with original node ids -> FEField requires mesh nodes dict
    def make_field(elem_dict):
        qs = {e: c for e, c in elem_dict.items() if len(c) == 4}
        ts = {e: c for e, c in elem_dict.items() if len(c) == 3}
        return {"nodes": dn, "quads": qs, "tris": ts}
    f_up_mesh = make_field(upper); f_lo_mesh = make_field(lower)
    f_up = FEField(f_up_mesh, {n: 0.0 for n in dn}, bin_size=bin_size)
    f_lo = FEField(f_lo_mesh, {n: 0.0 for n in dn}, bin_size=bin_size)
    out = {}
    missing = []
    rnodes = receiver_mesh["nodes"]
    # iterate receiver elements
    for eid, conn in sorted(receiver_mesh["quads"].items()):
        coords = [rnodes[n] for n in conn]
        for gp_idx, (xi, eta) in enumerate(GP4, 1):
            N = q_shape_list(xi, eta)
            px = sum(N[i] * coords[i][0] for i in range(4))
            py = sum(N[i] * coords[i][1] for i in range(4))
            res = locate_donor_gp(f_up, f_lo, upper, lower, px, py, slit_y, slit_a0,
                                  donor_mesh, donor_h, N, xi, eta, is_tri=False)
            if res is None:
                missing.append((int(eid), gp_idx))
                out[(int(eid), gp_idx)] = None
            else:
                out[(int(eid), gp_idx)] = float(max(0.0, res))
    for eid, conn in sorted(receiver_mesh["tris"].items()):
        coords = [rnodes[n] for n in conn]
        px = (coords[0][0] + coords[1][0] + coords[2][0]) / 3.0
        py = (coords[0][1] + coords[1][1] + coords[2][1]) / 3.0
        res = locate_donor_gp(f_up, f_lo, upper, lower, px, py, slit_y, slit_a0,
                              donor_mesh, donor_h, [1.0 / 3.0] * 3, 1.0 / 3.0, 1.0 / 3.0, is_tri=True)
        if res is None:
            missing.append((int(eid), 1))
            out[(int(eid), 1)] = None
        else:
            out[(int(eid), 1)] = float(max(0.0, res))
    return out, missing


def locate_donor_gp(f_up, f_lo, upper, lower, px, py, slit_y, slit_a0,
                    donor_mesh, donor_h, N, xi, eta, is_tri=False):
    """Helper for generalized GP history transfer (internal)."""
    if px <= slit_a0 + 1e-5:
        fields = [f_up if py >= slit_y - 1e-7 else f_lo]
        elem_sets = [upper if py >= slit_y - 1e-7 else lower]
    else:
        fields = [f_up, f_lo]
        elem_sets = [upper, lower]
    for field, eset in zip(fields, elem_sets):
        eid_idx, W, inside = field.eval_points(np.array([px]), np.array([py]))
        if inside[0]:
            e = int(eid_idx[0])
            # map local field element index to original donor eid: field nodes same but
            # FEField ordered qids/tids from its mesh; reconstruct original id via order
            # Use field element type index and its own qids/tids list
            if e < field.nq:
                deid = field.qids[e]
                # donor quad: convex clamp of bilinear GP interpolation
                Hlist = [donor_h.get((int(deid), k)) for k in range(1, 5)]
                if any(v is None for v in Hlist):
                    return None  # never silently recreate a missing history with zero
                H = np.array([float(v) for v in Hlist])
                hraw = 0.0
                for k, (xik, etak) in enumerate(GP4):
                    Mk = 0.25 * (1.0 + 3.0 * xik * xi) * (1.0 + 3.0 * etak * eta) if not is_tri else 0.0
                    hraw += Mk * H[k]
                if is_tri:
                    hraw = float(H.mean())
                hmin, hmax = float(H.min()), float(H.max())
                hcl = max(hmin, min(hmax, hraw))
                return max(0.0, hcl)
            else:
                dtid = field.tids[e - field.nq]
                Hlist = [donor_h.get((int(dtid), k)) for k in range(1, 5)]
                Hlist = [v for v in Hlist if v is not None]
                if not Hlist:
                    return None
                H = np.array([float(v) for v in Hlist])
                hraw = float(H.mean())
                hmin, hmax = float(H.min()), float(H.max())
                hcl = max(hmin, min(hmax, hraw))
                return max(0.0, hcl)
    return None


def energy_gradient_weights(X, Y, qconn, tconn, d, l0=L0_DEFAULT, gc=GC_DEFAULT):
    """Nodal gradient of the frozen-UEL fracture functional E_f(d) evaluated at d."""
    w = np.zeros(len(X))
    for q in range(len(qconn)):
        c = qconn[q]
        co = np.stack([X[c], Y[c]], axis=1)
        dc = d[c]
        for xi, eta in GP4:
            N = q_shape(xi, eta)
            dN = np.array([[-0.25 * (1 - eta), 0.25 * (1 - eta), 0.25 * (1 + eta), -0.25 * (1 + eta)],
                           [-0.25 * (1 - xi), -0.25 * (1 + xi), 0.25 * (1 + xi), 0.25 * (1 - xi)]])
            J = dN @ co
            detJ = J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]
            if detJ <= 0:
                continue
            invJ = np.array([[J[1, 1], -J[0, 1]], [-J[1, 0], J[0, 0]]]) / detJ
            grad = invJ @ (dN @ dc)
            dg = float(N @ dc)
            # derivative of detJ*gc*(0.5 dg^2/l0 + 0.5 l0 |grad|^2)
            factor = detJ * gc
            w[c] += factor * ((dg / l0) * N + l0 * (dN.T @ (invJ.T @ grad)))
    for t in range(len(tconn)):
        c = tconn[t]
        co = np.stack([X[c], Y[c]], axis=1)
        dc = d[c]
        dN = np.array([[1.0, 0.0, -1.0], [0.0, 1.0, -1.0]])
        J = dN @ co
        detJ = J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]
        if detJ <= 0:
            continue
        invJ = np.array([[J[1, 1], -J[0, 1]], [-J[1, 0], J[0, 0]]]) / detJ
        grad = invJ @ (dN @ dc)
        dg = float(dc.mean())
        factor = detJ * 0.5 * gc
        Nbar = np.array([1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0])
        w[c] += factor * ((dg / l0) * Nbar + l0 * (dN.T @ (invJ.T @ grad)))
    return w


def classify_pairs(cases, d_rec, d_don, tol=TOL):
    """Classify every element-pair intersection region PASS/FAIL/UNRESOLVED.

    * T3-T3 pairs: both FE fields are affine in physical coordinates, hence
      f = d_rec - d_don is affine on the convex intersection polygon; the exact
      minimum is attained at a polygon vertex.  Certified PASS/FAIL.
    * Any Q4 involved: bilinear fields are not affine in physical coordinates.
      A conservative first-order Lipschitz lower bound is used:
        L = |grad d_rec|_bound + |grad d_don|_bound
      with rigorous element-level derivative/inverse-map bounds, and a covering
      triangulation using the stored level-1 samples (vertices, edge midpoints,
      centroid).  Lower_bound = min_sample f - L * max_subtriangle_diam.
      PASS if lower_bound >= -tol; FAIL if any sample < -tol; else UNRESOLVED.
    """
    rarr = cases["receiver_mesh_arrays"]
    darr = cases["donor_mesh_arrays"]
    rX, rY = rarr["X"], rarr["Y"]
    dX, dY = darr["X"], darr["Y"]
    rq, rt = rarr["qconn"], rarr["tconn"]
    dq, dt = darr["qconn"], darr["tconn"]

    def elem_grad_bound(kind, conn, X, Y, dvec):
        co = np.stack([X[conn], Y[conn]], axis=1)
        dmax = float(np.max(np.abs(dvec[conn])))
        if kind == 0:
            # J entries linear in one local coord -> extrema at corners
            corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            maxj = 0.0
            dets = []
            for xi, eta in corners:
                dN = np.array([[-0.25 * (1 - eta), 0.25 * (1 - eta), 0.25 * (1 + eta), -0.25 * (1 + eta)],
                               [-0.25 * (1 - xi), -0.25 * (1 + xi), 0.25 * (1 + xi), 0.25 * (1 - xi)]])
                J = dN @ co
                maxj = max(maxj, float(np.max(np.abs(J))))
                dets.append(float(J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]))
            mindet = min(dets)
            if mindet <= 0:
                return None
            inv_bound = 2.0 * maxj / mindet
            local_deriv_bound = 1.0 * dmax
            return inv_bound * math.sqrt(2.0) * local_deriv_bound * 1.000001
        else:
            dN = np.array([[1.0, 0.0, -1.0], [0.0, 1.0, -1.0]])
            J = dN @ co
            det = float(J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0])
            if det <= 0:
                return None
            maxj = float(np.max(np.abs(J)))
            inv_bound = 2.0 * maxj / det
            local_deriv_bound = 2.0 * dmax
            return inv_bound * math.sqrt(2.0) * local_deriv_bound * 1.000001

    # delta at stored samples
    delta = pair_sample_delta(cases, d_rec, d_don)
    n = len(cases["case_area"])
    cls = np.full(n, -1, dtype=np.int8)  # 0 PASS, 1 FAIL, 2 UNRESOLVED
    lower_bounds = np.full(n, np.nan)
    min_samples = np.full(n, np.nan)
    class_names = {0: "CERTIFIED_PASS", 1: "CERTIFIED_FAIL", 2: "UNRESOLVED"}
    for pid in range(n):
        a = cases["sample_starts"][pid]
        b = cases["sample_ends"][pid]
        if b <= a:
            cls[pid] = 2
            continue
        dseg = delta[a:b]
        ms = float(np.min(dseg))
        min_samples[pid] = ms
        rkind = int(cases["case_rkind"][pid]); ridx = int(cases["case_ridx"][pid])
        dkind = int(cases["case_dkind"][pid]); didx = int(cases["case_didx"][pid])
        if rkind == 1 and dkind == 1:
            # affine T3-T3: exact minimum at polygon vertices = first len(poly) samples
            npoly = len(cases["case_poly"][pid])
            mv = float(np.min(dseg[:npoly]))
            lower_bounds[pid] = mv
            if mv < -tol:
                cls[pid] = 1
            else:
                cls[pid] = 0
            continue
        rconn = rq[ridx] if rkind == 0 else rt[ridx]
        dconn = dq[didx] if dkind == 0 else dt[didx]
        gr = elem_grad_bound(rkind, rconn, rX, rY, d_rec)
        gd = elem_grad_bound(dkind, dconn, dX, dY, d_don)
        if gr is None or gd is None:
            cls[pid] = 2
            continue
        L = gr + gd
        # covering radius of fan triangulation (centroid + boundary vertices/midpoints)
        poly = cases["case_poly"][pid]
        c = poly.mean(axis=0)
        boundary = []
        for k in range(len(poly)):
            p0 = poly[k]; p1 = poly[(k + 1) % len(poly)]
            boundary.append(p0)
            boundary.append((p0 + p1) / 2.0)
        # samples stored order: vertices then edge midpoints then centroid
        # corresponding boundary list is vertices + edge midpoints in same order
        max_diam = 0.0
        nb = len(boundary)
        for k in range(nb):
            p0 = boundary[k]; p1 = boundary[(k + 1) % nb]
            # sub-triangle (c,p0,p1)
            d1 = float(np.linalg.norm(p0 - c))
            d2 = float(np.linalg.norm(p1 - c))
            d3 = float(np.linalg.norm(p1 - p0))
            max_diam = max(max_diam, d1, d2, d3)
        lb = ms - L * max_diam
        lower_bounds[pid] = lb
        if ms < -tol:
            cls[pid] = 1
        elif lb >= -tol:
            cls[pid] = 0
        else:
            cls[pid] = 2
    areas = cases["case_area"]
    summary = {
        "n_pairs": int(n),
        "total_intersection_area_mm2": float(areas.sum()),
        "by_class": {
            "CERTIFIED_PASS": {"pairs": int((cls == 0).sum()), "area_mm2": float(areas[cls == 0].sum())},
            "CERTIFIED_FAIL": {"pairs": int((cls == 1).sum()), "area_mm2": float(areas[cls == 1].sum())},
            "UNRESOLVED": {"pairs": int((cls == 2).sum()), "area_mm2": float(areas[cls == 2].sum())},
        },
        "min_sample_delta_overall": float(np.nanmin(min_samples)) if np.any(np.isfinite(min_samples)) else None,
        "min_lower_bound_overall": float(np.nanmin(lower_bounds)) if np.any(np.isfinite(lower_bounds)) else None,
        "by_type_pair": {},
    }
    # group by receiver/donor types
    type_names = {(0, 0): "Q4-Q4", (0, 1): "Q4-T3", (1, 0): "T3-Q4", (1, 1): "T3-T3"}
    for (rk, dk), nm in type_names.items():
        m = (cases["case_rkind"] == rk) & (cases["case_dkind"] == dk)
        if not m.any():
            continue
        summary["by_type_pair"][nm] = {
            "pairs": int(m.sum()),
            "area_mm2": float(areas[m].sum()),
            "CERTIFIED_PASS": int(((cls == 0) & m).sum()),
            "CERTIFIED_FAIL": int(((cls == 1) & m).sum()),
            "UNRESOLVED": int(((cls == 2) & m).sum()),
            "pass_area_mm2": float(areas[(cls == 0) & m].sum()),
            "fail_area_mm2": float(areas[(cls == 1) & m].sum()),
            "unresolved_area_mm2": float(areas[(cls == 2) & m].sum()),
            "min_sample_delta": float(np.nanmin(min_samples[m])) if np.any(np.isfinite(min_samples[m])) else None,
        }
    return cls, min_samples, lower_bounds, summary


def transfer_nodal_generalized(donor_mesh, donor_d, receiver_mesh, slit_y=SLIT_Y, slit_a0=SLIT_A0,
                               bin_size=2.5):
    """Generalized slit-aware nodal damage transfer.

    Each receiver node takes the donor FE value at that coordinate, using a
    half-mesh restriction on the slit flank (x <= a0): upper (y >= slit_y-1e-7)
    and lower (y < slit_y-1e-7) donor element sets are searched separately so
    no cross-slit mapping is possible.  For x > a0 both sides are searched
    (material continuous).  This is a generalized re-implementation of the
    accepted orchestrator transfer rule; no cycle-specific exception.
    """
    dn = donor_mesh["nodes"]
    dquads = donor_mesh["quads"]; dtris = donor_mesh["tris"]
    d_all = {}
    d_all.update(dquads); d_all.update(dtris)
    upper = {}; lower = {}
    for eid, conn in d_all.items():
        cy = sum(dn[n][1] for n in conn) / float(len(conn))
        # classify by centroid y; slit flank at y=slit_y for x<=a0
        cy_x = sum(dn[n][0] for n in conn) / float(len(conn))
        if cy_x <= slit_a0 + 1e-9:
            (upper if cy >= slit_y - 1e-7 else lower)[eid] = conn
        else:
            # intact material: put in both side sets (single material domain)
            upper[eid] = conn
            lower[eid] = conn
    donor_field_upper = FEField({"nodes": dn, "quads": {e: dquads[e] for e in upper if e in dquads},
                                 "tris": {e: dtris[e] for e in upper if e in dtris}},
                                {n: float(donor_d[n]) for n in dn}, bin_size=bin_size)
    donor_field_lower = FEField({"nodes": dn, "quads": {e: dquads[e] for e in lower if e in dquads},
                                 "tris": {e: dtris[e] for e in lower if e in dtris}},
                                {n: float(donor_d[n]) for n in dn}, bin_size=bin_size)
    out = {}
    for nid, (rx, ry) in receiver_mesh["nodes"].items():
        if rx <= slit_a0 + 1e-5:
            f = donor_field_upper if (ry >= slit_y - 1e-7) else donor_field_lower
        else:
            # search upper first then lower; use containing element; value is continuous
            f = donor_field_upper
        val, ins = f.eval_values(np.array([rx]), np.array([ry]))
        if not ins[0]:
            f2 = donor_field_lower if f is donor_field_upper else donor_field_upper
            val2, ins2 = f2.eval_values(np.array([rx]), np.array([ry]))
            if ins2[0]:
                val, ins = val2, ins2
        out[nid] = max(0.0, min(1.0, float(val[0]))) if ins[0] else 0.0
    return out
