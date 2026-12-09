# -*- coding: utf-8 -*-
"""
conformal_f1852_remesher.py (Package 312)
=========================================
Causal F1852_MEASURED_DRIVER (METHOD_C_DRIVER) 2D conformal Q4/T3 adaptive mesh
refiner for Case 3 (and general 2D Q4/T3 Method C meshes).

Reuses:
  - scripts.remeshing.generalized_2d_adaptive_framework_driver_selection_f1852.select_driver
  - scripts.remeshing.generalized_2d_adaptive_framework_damage_envelope_f1849.AdvancingDamageEnvelopeBuilder.analytical_damage_sizing
  - models.pandey_kumar_mode1.307_method_c_case3_stage_n_full_scale.stage_n3_orchestrator_hardened
    (audit_mesh_identity_and_quality_m3, extract_and_validate_manifold_boundary_loops)

Properties:
  - Purely causal marking from verified donor terminal phase field d (no future corridor).
  - Conformal 2D subdivision with zero hanging nodes, strictly positive element Jacobians,
    preserved specimen outer boundary, holes, blunt notch / slit-flank topology, and
    preserved/updated N_LOWER_HOLE, N_UPPER_HOLE, N_RP, and *EQUATION ties.
  - Analytical transition-centroid irreversibility guard on T3 transition elements
    covering bilinear Q4 parents: lb(c) = min(1.0, max(0.0, d_c + |g|)) where
    g = 0.25 * (d0 - d1 + d2 - d3), guaranteeing d_T3(x, y) >= d_Q4(x, y) everywhere.
"""

from __future__ import division, print_function

import collections
import importlib.util
import math
import os
import sys

import numpy as np

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PKG312_DIR = os.path.abspath(os.path.join(SRC_DIR, ".."))
REPO_ROOT = os.path.abspath(os.path.join(PKG312_DIR, "..", "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from scripts.remeshing.generalized_2d_adaptive_framework_damage_envelope_f1849 import (
    AdvancingDamageEnvelopeBuilder,
)
from scripts.remeshing.generalized_2d_adaptive_framework_driver_selection_f1852 import (
    select_driver,
)


def _load_mod(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


n3 = _load_mod(
    "pkg312_pkg307_n3",
    os.path.join(
        REPO_ROOT,
        "models",
        "pandey_kumar_mode1",
        "307_method_c_case3_stage_n_full_scale",
        "stage_n3_orchestrator_hardened.py",
    ),
)


def element_area(coords):
    """Signed area magnitude for 2D Q4 or T3 element."""
    if len(coords) == 4:
        return 0.5 * abs(
            sum(
                coords[i][0] * coords[(i + 1) % 4][1]
                - coords[(i + 1) % 4][0] * coords[i][1]
                for i in range(4)
            )
        )
    if len(coords) == 3:
        return 0.5 * abs(
            (coords[1][0] - coords[0][0]) * (coords[2][1] - coords[0][1])
            - (coords[2][0] - coords[0][0]) * (coords[1][1] - coords[0][1])
        )
    raise ValueError("Unsupported polygon arity: %d" % len(coords))


def element_signed_area(coords):
    """Signed area (positive for CCW) for 2D Q4 or T3 element."""
    if len(coords) == 4:
        return 0.5 * sum(
            coords[i][0] * coords[(i + 1) % 4][1]
            - coords[(i + 1) % 4][0] * coords[i][1]
            for i in range(4)
        )
    if len(coords) == 3:
        return 0.5 * (
            (coords[1][0] - coords[0][0]) * (coords[2][1] - coords[0][1])
            - (coords[2][0] - coords[0][0]) * (coords[1][1] - coords[0][1])
        )
    raise ValueError("Unsupported polygon arity: %d" % len(coords))


def _ensure_ccw(conn, nodes):
    coords = [nodes[n] for n in conn]
    if element_signed_area(coords) < 0.0:
        return tuple(reversed(conn))
    return tuple(conn)


def compute_element_quality_summary(nodes, quads, tris, l0_mm=0.285):
    """Compute rigorous geometric quality metrics (corner detJ, angles, aspect ratio, h/l0)."""
    min_detj = float("inf")
    min_angle = 180.0
    max_angle = 0.0
    aspect_ratios = []
    h_vals = []

    def _angles_and_edges(pts):
        n = len(pts)
        edges = []
        angs = []
        for i in range(n):
            p_prev = pts[(i - 1) % n]
            p_cur = pts[i]
            p_next = pts[(i + 1) % n]
            v1 = (p_prev[0] - p_cur[0], p_prev[1] - p_cur[1])
            v2 = (p_next[0] - p_cur[0], p_next[1] - p_cur[1])
            l1 = math.hypot(v1[0], v1[1])
            l2 = math.hypot(v2[0], v2[1])
            edges.append(l2)
            if l1 <= 1e-15 or l2 <= 1e-15:
                raise ValueError("Degenerate zero-length edge in element")
            cos_a = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
            angs.append(math.degrees(math.acos(cos_a)))
        return edges, angs

    for eid, conn in quads.items():
        pts = [nodes[n] for n in conn]
        edges, angs = _angles_and_edges(pts)
        min_angle = min(min_angle, min(angs))
        max_angle = max(max_angle, max(angs))
        aspect_ratios.append(max(edges) / min(edges))
        # Check all 4 GP Jacobians for Q4
        q = 1.0 / math.sqrt(3.0)
        for xi, eta in ((-q, -q), (q, -q), (q, q), (-q, q)):
            dxi = [-0.25 * (1 - eta), 0.25 * (1 - eta), 0.25 * (1 + eta), -0.25 * (1 + eta)]
            deta = [-0.25 * (1 - xi), -0.25 * (1 + xi), 0.25 * (1 + xi), 0.25 * (1 - xi)]
            j00 = sum(dxi[i] * pts[i][0] for i in range(4))
            j01 = sum(deta[i] * pts[i][0] for i in range(4))
            j10 = sum(dxi[i] * pts[i][1] for i in range(4))
            j11 = sum(deta[i] * pts[i][1] for i in range(4))
            dj = j00 * j11 - j01 * j10
            if dj <= 0.0:
                raise ValueError("Non-positive Q4 Jacobian detJ=%.3e at elem %d" % (dj, eid))
            min_detj = min(min_detj, dj)
        h_vals.append(math.sqrt(element_area(pts)))

    for eid, conn in tris.items():
        pts = [nodes[n] for n in conn]
        edges, angs = _angles_and_edges(pts)
        min_angle = min(min_angle, min(angs))
        max_angle = max(max_angle, max(angs))
        aspect_ratios.append(max(edges) / min(edges))
        sa = element_signed_area(pts)
        dj = 2.0 * sa
        if dj <= 0.0:
            raise ValueError("Non-positive T3 Jacobian detJ=%.3e at elem %d" % (dj, eid))
        min_detj = min(min_detj, dj)
        h_vals.append(math.sqrt(sa))

    return {
        "n_quads": len(quads),
        "n_tris": len(tris),
        "n_phys_elements": len(quads) + len(tris),
        "quad_fraction_pct": 100.0 * len(quads) / float(len(quads) + len(tris)) if (quads or tris) else 0.0,
        "min_gp_detj": float(min_detj),
        "min_corner_angle_deg": float(min_angle),
        "max_corner_angle_deg": float(max_angle),
        "median_aspect_ratio": float(np.median(aspect_ratios)) if aspect_ratios else 0.0,
        "max_aspect_ratio": float(max(aspect_ratios)) if aspect_ratios else 0.0,
        "h_min_mm": float(min(h_vals)) if h_vals else 0.0,
        "h_median_mm": float(np.median(h_vals)) if h_vals else 0.0,
        "h_max_mm": float(max(h_vals)) if h_vals else 0.0,
        "h_over_l0_min": float(min(h_vals) / l0_mm) if h_vals else 0.0,
        "h_over_l0_median": float(np.median(h_vals) / l0_mm) if h_vals else 0.0,
    }


def evaluate_f1852_marking(
    nodes,
    quads,
    tris,
    d_by_nid,
    l0_mm=0.285,
    h_bg_mm=2.0,
    d_core=0.5,
    d_proc=0.1,
    d_noise=0.01,
    core_factor=2.5,
    process_factor=1.2,
    causal_halo_radius_mm=0.0,
    halo_h_target_mm=None,
):
    """
    Evaluate frozen F1852_MEASURED_DRIVER (METHOD_C_DRIVER role) and compute causal
    marked elements using AdvancingDamageEnvelopeBuilder.analytical_damage_sizing.
    When causal_halo_radius_mm > 0, also marks any element whose centroid lies within
    isotropic distance causal_halo_radius_mm of the current measured d >= d_core nodes
    and whose size exceeds halo_h_target_mm (default l0_mm / 2.0), strictly without
    using any future-state or directional corridor information.
    """
    all_elems = {}
    all_elems.update(quads)
    all_elems.update(tris)
    if not all_elems:
        raise ValueError("Empty physical mesh supplied to F1852 indicator evaluation")

    phase_nids = sorted(set(n for c in all_elems.values() for n in c))
    d_vals = [float(d_by_nid[n]) for n in phase_nids]
    max_d = max(d_vals)

    halo_r = float(causal_halo_radius_mm)
    halo_h_lim = float(halo_h_target_mm) if halo_h_target_mm is not None else (0.5 * float(l0_mm))
    core_pts = None
    if halo_r > 0.0:
        c_list = [nodes[n] for n in phase_nids if float(d_by_nid[n]) >= float(d_core)]
        if c_list:
            core_pts = np.array(c_list, dtype=np.float64)

    elem_max_d = {}
    seed_core_eids = []
    marked_eids = []
    halo_marked_eids = []
    elem_h = {}
    elem_h_tgt = {}

    for eid in sorted(all_elems.keys()):
        conn = all_elems[eid]
        pts = [nodes[n] for n in conn]
        h_e = math.sqrt(element_area(pts))
        d_e = max(float(d_by_nid[n]) for n in conn)
        d_e_clamped = max(0.0, min(1.0, d_e))
        h_tgt = AdvancingDamageEnvelopeBuilder.analytical_damage_sizing(
            d_e_clamped,
            l0=l0_mm,
            h_bg=h_bg_mm,
            core_factor=core_factor,
            process_factor=process_factor,
            d_core=d_core,
            d_proc=d_proc,
            d_noise=d_noise,
        )
        elem_max_d[eid] = d_e
        elem_h[eid] = h_e
        elem_h_tgt[eid] = h_tgt
        if d_e >= d_core:
            seed_core_eids.append(eid)
        is_marked = (d_e >= d_noise and h_e > h_tgt)
        if not is_marked and core_pts is not None and h_e > halo_h_lim:
            cx = sum(p[0] for p in pts) / float(len(pts))
            cy = sum(p[1] for p in pts) / float(len(pts))
            d2 = np.min((core_pts[:, 0] - cx) ** 2 + (core_pts[:, 1] - cy) ** 2)
            if d2 <= halo_r * halo_r:
                is_marked = True
                halo_marked_eids.append(eid)
        if is_marked:
            marked_eids.append(eid)

    signal = {
        "max_damage": max_d,
        "d_core": float(d_core),
        "elements_ge_core": len(seed_core_eids),
        "element_count": len(all_elems),
        "fraction_ge_core": float(len(seed_core_eids)) / float(len(all_elems)),
        "causal_halo_radius_mm": halo_r,
        "halo_marked_count": len(halo_marked_eids),
    }
    driver = select_driver(signal, native_gate={}, d_core=d_core)

    return {
        "indicator_type": "F1852_MEASURED_DRIVER",
        "indicator_role": "METHOD_C_DRIVER",
        "selected_driver": driver,
        "signal": signal,
        "seed_core_elements_ge_05": seed_core_eids,
        "marked_elements": marked_eids,
        "halo_marked_elements": halo_marked_eids,
        "elem_max_d": elem_max_d,
        "elem_h": elem_h,
        "elem_h_tgt": elem_h_tgt,
    }


def _canonical_edge(a, b):
    return (a, b) if a < b else (b, a)


def refine_mesh_conformal_once(
    nodes,
    quads,
    tris,
    marked_eids,
    d_by_nid,
    u_by_nid=None,
    lb_by_nid=None,
    nsets=None,
    equations=None,
    rp_nid=999999,
):
    """
    Perform one conformal 2D adaptive subdivision step on a mixed Q4/T3 mesh:
      - Zero hanging nodes;
      - Upgrades Q4 elements with >=3 split edges to full 4-edge red (1->4 Q4) split;
      - Q4 with 2 opposite split edges -> 2 Q4s;
      - Q4 with 1 split edge or 2 adjacent split edges -> centroid-split into 5 or 6 T3s
        with analytical transition-centroid irreversibility guard lb[c] = d(c) + |g|;
      - T3 with 0, 1, 2, or 3 split edges -> 1, 2, 3, or 4 T3s conformally;
      - Preserves and updates N_LOWER_HOLE, N_UPPER_HOLE, N_RP, and *EQUATION ties.
    """
    marked_set = set(int(e) for e in marked_eids)
    all_elems = {}
    all_elems.update(quads)
    all_elems.update(tris)

    split_edges = set()
    for eid in marked_set:
        conn = all_elems[eid]
        n = len(conn)
        for i in range(n):
            split_edges.add(_canonical_edge(conn[i], conn[(i + 1) % n]))

    # Balance Q4 elements with >=3 split edges to full 4-edge red split (monotonic & finite)
    changed = True
    while changed:
        changed = False
        for eid, conn in quads.items():
            es = [_canonical_edge(conn[i], conn[(i + 1) % 4]) for i in range(4)]
            cnt = sum(1 for e in es if e in split_edges)
            if cnt >= 3 and cnt < 4:
                for e in es:
                    split_edges.add(e)
                changed = True

    new_nodes = {int(k): (float(v[0]), float(v[1])) for k, v in nodes.items()}
    new_d = {int(k): float(v) for k, v in d_by_nid.items()}
    new_u = {int(k): (float(v[0]), float(v[1])) for k, v in u_by_nid.items()} if u_by_nid is not None else {}
    new_lb = {int(k): float(v) for k, v in lb_by_nid.items()} if lb_by_nid is not None else dict(new_d)

    # Preserve non-physical nodes (e.g., RP 999999) at their IDs; allocate new IDs after max(nodes)
    next_nid = max(new_nodes.keys()) + 1
    edge_mid = {}

    nsets_out = {k: list(v) for k, v in (nsets or {}).items()}
    lower_set = set(nsets_out.get("N_LOWER_HOLE", []))
    upper_set = set(nsets_out.get("N_UPPER_HOLE", []))
    eqs_out = [list(eq) for eq in (equations or [])]

    for e in sorted(split_edges):
        a, b = e
        xa, ya = new_nodes[a]
        xb, yb = new_nodes[b]
        nid = next_nid
        next_nid += 1
        new_nodes[nid] = (0.5 * (xa + xb), 0.5 * (ya + yb))
        new_d[nid] = 0.5 * (new_d[a] + new_d[b])
        new_lb[nid] = 0.5 * (new_lb[a] + new_lb[b])
        if u_by_nid is not None:
            new_u[nid] = (0.5 * (new_u[a][0] + new_u[b][0]), 0.5 * (new_u[a][1] + new_u[b][1]))
        edge_mid[e] = nid
        if a in lower_set and b in lower_set:
            nsets_out.setdefault("N_LOWER_HOLE", []).append(nid)
            lower_set.add(nid)
        if a in upper_set and b in upper_set:
            nsets_out.setdefault("N_UPPER_HOLE", []).append(nid)
            upper_set.add(nid)
            eqs_out.append([(nid, 2, 1.0), (int(rp_nid), 2, -1.0)])

    new_quads = {}
    new_tris = {}
    next_eid = 1
    parent_map = {}
    transition_centroid_guards = []

    for eid in sorted(quads.keys()):
        conn = _ensure_ccw(quads[eid], new_nodes)
        v0, v1, v2, v3 = conn
        es = [_canonical_edge(conn[i], conn[(i + 1) % 4]) for i in range(4)]
        mids = [edge_mid.get(e) for e in es]
        split_idx = [i for i, m in enumerate(mids) if m is not None]
        k = len(split_idx)

        if k == 0:
            new_quads[next_eid] = conn
            parent_map[next_eid] = eid
            next_eid += 1
        elif k == 2 and (split_idx[1] - split_idx[0] == 2):
            # Opposite edges split -> 2 Q4s
            rot = split_idx[0]
            rv = [conn[(rot + i) % 4] for i in range(4)]
            rm0 = mids[rot]
            rm2 = mids[(rot + 2) % 4]
            c1 = _ensure_ccw((rv[0], rm0, rm2, rv[3]), new_nodes)
            c2 = _ensure_ccw((rm0, rv[1], rv[2], rm2), new_nodes)
            new_quads[next_eid] = c1; parent_map[next_eid] = eid; next_eid += 1
            new_quads[next_eid] = c2; parent_map[next_eid] = eid; next_eid += 1
        elif k == 4:
            # 1 -> 4 Q4s via centroid
            cid = next_nid; next_nid += 1
            new_nodes[cid] = (
                0.25 * sum(new_nodes[v][0] for v in conn),
                0.25 * sum(new_nodes[v][1] for v in conn),
            )
            new_d[cid] = 0.25 * sum(new_d[v] for v in conn)
            new_lb[cid] = 0.25 * sum(new_lb[v] for v in conn)
            if u_by_nid is not None:
                new_u[cid] = (
                    0.25 * sum(new_u[v][0] for v in conn),
                    0.25 * sum(new_u[v][1] for v in conn),
                )
            m0, m1, m2, m3 = mids
            for sub in (
                (v0, m0, cid, m3),
                (m0, v1, m1, cid),
                (cid, m1, v2, m2),
                (m3, cid, m2, v3),
            ):
                new_quads[next_eid] = _ensure_ccw(sub, new_nodes)
                parent_map[next_eid] = eid
                next_eid += 1
        else:
            # k == 1 or k == 2 (adjacent): centroid-split into 5 or 6 T3s with analytical lb guard
            # Evaluate exact donor bilinear d_Q4(xi, eta) on parent Q4 at child T3 interior samples
            # to cover both bilinear cross-term g_cross and non-affine Jacobian curvature.
            cid = next_nid; next_nid += 1
            cx_q = 0.25 * sum(new_nodes[v][0] for v in conn)
            cy_q = 0.25 * sum(new_nodes[v][1] for v in conn)
            new_nodes[cid] = (cx_q, cy_q)
            d_c = 0.25 * sum(new_d[v] for v in conn)
            lb_c = 0.25 * sum(new_lb[v] for v in conn)
            g_cross = 0.25 * abs(new_lb[v0] - new_lb[v1] + new_lb[v2] - new_lb[v3])
            lb_guarded = min(1.0, max(0.0, lb_c + g_cross))
            if u_by_nid is not None:
                new_u[cid] = (
                    0.25 * sum(new_u[v][0] for v in conn),
                    0.25 * sum(new_u[v][1] for v in conn),
                )
            ring = []
            for i in range(4):
                ring.append(conn[i])
                if mids[i] is not None:
                    ring.append(mids[i])
            child_tris = []
            for i in range(len(ring)):
                sub = _ensure_ccw((ring[i], ring[(i + 1) % len(ring)], cid), new_nodes)
                child_tris.append(sub)

            # Exact sample-point verification inside parent Q4 against donor bilinear field:
            # lift private centroid lb[cid] if non-affine skewness causes any sub-point deficit.
            p_xy = np.array([new_nodes[v] for v in conn], dtype=np.float64)
            p_lb = np.array([new_lb[v] for v in conn], dtype=np.float64)
            q_g = 1.0 / math.sqrt(3.0)
            sample_pts = []
            # Parent 2x2 GPs
            for pxi, peta in ((-q_g, -q_g), (q_g, -q_g), (q_g, q_g), (-q_g, q_g)):
                nv = 0.25 * np.array([(1 - pxi) * (1 - peta), (1 + pxi) * (1 - peta), (1 + pxi) * (1 + peta), (1 - pxi) * (1 + peta)])
                sample_pts.append((nv.dot(p_xy), float(nv.dot(p_lb))))
            # Child T3 centroids and 3x3 sub-samples
            for sub in child_tris:
                s_xy = np.array([new_nodes[v] for v in sub], dtype=np.float64)
                for b0, b1, b2 in ((1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0), (0.6, 0.2, 0.2), (0.2, 0.6, 0.2), (0.2, 0.2, 0.6)):
                    pt = b0 * s_xy[0] + b1 * s_xy[1] + b2 * s_xy[2]
                    # Inverse-map pt inside parent Q4
                    xi, eta = 0.0, 0.0
                    for _ in range(15):
                        nv = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
                        rx = float(nv.dot(p_xy[:, 0]) - pt[0])
                        ry = float(nv.dot(p_xy[:, 1]) - pt[1])
                        if abs(rx) < 1e-12 and abs(ry) < 1e-12:
                            break
                        dn_xi = 0.25 * np.array([-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)])
                        dn_et = 0.25 * np.array([-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)])
                        j00, j01 = float(dn_xi.dot(p_xy[:, 0])), float(dn_et.dot(p_xy[:, 0]))
                        j10, j11 = float(dn_xi.dot(p_xy[:, 1])), float(dn_et.dot(p_xy[:, 1]))
                        det = j00 * j11 - j01 * j10
                        if abs(det) < 1e-18:
                            break
                        xi -= (j11 * rx - j01 * ry) / det
                        eta -= (-j10 * rx + j00 * ry) / det
                    nv = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
                    sample_pts.append((pt, float(nv.dot(p_lb))))

            # Compute required lb_guarded so every sample inside every child T3 satisfies d_T3 >= d_parent_Q4
            for pt, d_parent in sample_pts:
                for sub in child_tris:
                    s_xy = [new_nodes[v] for v in sub]
                    x0, y0 = s_xy[0]; x1, y1 = s_xy[1]; x2, y2 = s_xy[2]
                    det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
                    if abs(det) < 1e-18:
                        continue
                    l1 = ((pt[0] - x0) * (y2 - y0) - (x2 - x0) * (pt[1] - y0)) / det
                    l2 = ((x1 - x0) * (pt[1] - y0) - (pt[0] - x0) * (y1 - y0)) / det
                    l0 = 1.0 - l1 - l2
                    if min(l0, l1, l2) >= -1e-6:
                        # Weight on centroid cid is whichever vertex index equals cid
                        w_by_v = {sub[0]: l0, sub[1]: l1, sub[2]: l2}
                        w_c = w_by_v.get(cid, 0.0)
                        if w_c > 1e-6:
                            edge_contrib = sum(w_by_v[v] * new_lb[v] for v in sub if v != cid)
                            req_lb_c = (d_parent + 1.0e-11 - edge_contrib) / w_c
                            if req_lb_c > lb_guarded:
                                lb_guarded = min(1.0, req_lb_c)

            new_d[cid] = d_c
            new_lb[cid] = lb_guarded
            if lb_guarded > lb_c:
                transition_centroid_guards.append({"parent_eid": eid, "centroid_nid": cid, "g_cross": g_cross, "lb_lift": lb_guarded - lb_c})
            for sub in child_tris:
                new_tris[next_eid] = sub
                parent_map[next_eid] = eid
                next_eid += 1

    for eid in sorted(tris.keys()):
        conn = _ensure_ccw(tris[eid], new_nodes)
        es = [_canonical_edge(conn[i], conn[(i + 1) % 3]) for i in range(3)]
        mids = [edge_mid.get(e) for e in es]
        split_idx = [i for i, m in enumerate(mids) if m is not None]
        k = len(split_idx)

        if k == 0:
            new_tris[next_eid] = conn
            parent_map[next_eid] = eid
            next_eid += 1
        elif k == 1:
            rot = split_idx[0]
            rv = [conn[(rot + i) % 3] for i in range(3)]
            rm = mids[rot]
            for sub in ((rv[0], rm, rv[2]), (rm, rv[1], rv[2])):
                new_tris[next_eid] = _ensure_ccw(sub, new_nodes)
                parent_map[next_eid] = eid
                next_eid += 1
        elif k == 2:
            # Rotate so unsplit edge is edge 2 (v2 -> v0), i.e., edges 0 and 1 split
            unsplit = next(i for i in range(3) if mids[i] is None)
            rot = (unsplit + 1) % 3
            rv = [conn[(rot + i) % 3] for i in range(3)]
            ma = mids[rot]
            mb = mids[(rot + 1) % 3]
            # Corner tri (ma, rv[1], mb) + remaining quad (rv[0], ma, mb, rv[2]) split along shorter diagonal
            d_diag1 = math.hypot(new_nodes[rv[0]][0] - new_nodes[mb][0], new_nodes[rv[0]][1] - new_nodes[mb][1])
            d_diag2 = math.hypot(new_nodes[ma][0] - new_nodes[rv[2]][0], new_nodes[ma][1] - new_nodes[rv[2]][1])
            if d_diag1 <= d_diag2:
                subs = ((ma, rv[1], mb), (rv[0], ma, mb), (rv[0], mb, rv[2]))
            else:
                subs = ((ma, rv[1], mb), (rv[0], ma, rv[2]), (ma, mb, rv[2]))
            for sub in subs:
                new_tris[next_eid] = _ensure_ccw(sub, new_nodes)
                parent_map[next_eid] = eid
                next_eid += 1
        else:
            m0, m1, m2 = mids
            for sub in (
                (conn[0], m0, m2),
                (m0, conn[1], m1),
                (m2, m1, conn[2]),
                (m0, m1, m2),
            ):
                new_tris[next_eid] = _ensure_ccw(sub, new_nodes)
                parent_map[next_eid] = eid
                next_eid += 1

    # Validate closed 2-regular manifold boundary loops (M3-CONNECTIVITY-03)
    n3.extract_and_validate_manifold_boundary_loops(new_nodes, new_quads, new_tris)

    return {
        "nodes": new_nodes,
        "quads": new_quads,
        "tris": new_tris,
        "d_by_nid": new_d,
        "u_by_nid": new_u if u_by_nid is not None else None,
        "lb_by_nid": new_lb,
        "nsets": nsets_out,
        "equations": eqs_out,
        "parent_map": parent_map,
        "split_edges_count": len(split_edges),
        "transition_centroid_guards": transition_centroid_guards,
    }


def generate_f1852_conformal_receiver_mesh(
    donor_nodes,
    donor_quads,
    donor_tris,
    donor_d_by_nid,
    donor_u_by_nid=None,
    donor_lb_by_nid=None,
    nsets=None,
    equations=None,
    l0_mm=0.285,
    h_bg_mm=2.0,
    max_levels=2,
    causal_halo_radius_mm=0.0,
    halo_h_target_mm=None,
):
    """
    Generate a causal F1852_MEASURED_DRIVER conformal receiver mesh from an accepted donor.
    Runs Pass 1 over all elements failing AdvancingDamageEnvelopeBuilder sizing (d >= 0.01)
    plus optional isotropic causal front-halo elements (when causal_halo_radius_mm > 0),
    then subsequent passes up to max_levels on any remaining core/halo elements exceeding
    the target size.
    """
    ind0 = evaluate_f1852_marking(
        donor_nodes,
        donor_quads,
        donor_tris,
        donor_d_by_nid,
        l0_mm=l0_mm,
        h_bg_mm=h_bg_mm,
        causal_halo_radius_mm=causal_halo_radius_mm,
        halo_h_target_mm=halo_h_target_mm,
    )
    if not ind0["marked_elements"]:
        raise RuntimeError("F1852 indicator marked zero elements; refusing unchanged mesh")

    res = refine_mesh_conformal_once(
        donor_nodes,
        donor_quads,
        donor_tris,
        ind0["marked_elements"],
        donor_d_by_nid,
        u_by_nid=donor_u_by_nid,
        lb_by_nid=donor_lb_by_nid or donor_d_by_nid,
        nsets=nsets,
        equations=equations,
    )
    all_guards = list(res["transition_centroid_guards"])
    pass_records = [
        {
            "pass_idx": 1,
            "marked_elements_count": len(ind0["marked_elements"]),
            "halo_marked_elements_count": len(ind0.get("halo_marked_elements", [])),
            "split_edges_count": res["split_edges_count"],
            "resulting_elements": len(res["quads"]) + len(res["tris"]),
            "transition_centroid_guards": len(res["transition_centroid_guards"]),
        }
    ]

    for p_idx in range(2, int(max_levels) + 1):
        ind_p = evaluate_f1852_marking(
            res["nodes"],
            res["quads"],
            res["tris"],
            res["d_by_nid"],
            l0_mm=l0_mm,
            h_bg_mm=h_bg_mm,
            causal_halo_radius_mm=causal_halo_radius_mm,
            halo_h_target_mm=halo_h_target_mm,
        )
        # In Pass >= 2, refine remaining core elements (d >= 0.5) exceeding h_tgt
        # and (when causal_halo_radius_mm > 0) remaining halo elements exceeding halo_h_target_mm
        core_refine = [
            eid
            for eid in ind_p["seed_core_elements_ge_05"]
            if ind_p["elem_h"][eid] > ind_p["elem_h_tgt"][eid]
        ]
        halo_refine = list(ind_p.get("halo_marked_elements", [])) if float(causal_halo_radius_mm) > 0.0 else []
        pass_marked = sorted(set(core_refine) | set(halo_refine))
        if not pass_marked:
            break
        res = refine_mesh_conformal_once(
            res["nodes"],
            res["quads"],
            res["tris"],
            pass_marked,
            res["d_by_nid"],
            u_by_nid=res["u_by_nid"],
            lb_by_nid=res["lb_by_nid"],
            nsets=res["nsets"],
            equations=res["equations"],
        )
        all_guards.extend(res["transition_centroid_guards"])
        pass_records.append(
            {
                "pass_idx": p_idx,
                "marked_elements_count": len(pass_marked),
                "halo_marked_elements_count": len(halo_refine),
                "split_edges_count": res["split_edges_count"],
                "resulting_elements": len(res["quads"]) + len(res["tris"]),
                "transition_centroid_guards": len(res["transition_centroid_guards"]),
            }
        )

    qual = compute_element_quality_summary(res["nodes"], res["quads"], res["tris"], l0_mm=l0_mm)
    # Check post-refinement core element size (d >= 0.5)
    ind_final = evaluate_f1852_marking(
        res["nodes"], res["quads"], res["tris"], res["d_by_nid"], l0_mm=l0_mm, h_bg_mm=h_bg_mm
    )
    core_hs = [ind_final["elem_h"][e] for e in ind_final["seed_core_elements_ge_05"]]

    return {
        "nodes": res["nodes"],
        "quads": res["quads"],
        "tris": res["tris"],
        "d_by_nid": res["d_by_nid"],
        "u_by_nid": res["u_by_nid"],
        "lb_by_nid": res["lb_by_nid"],
        "nsets": res["nsets"],
        "equations": res["equations"],
        "f1852_initial_indicator": ind0,
        "pass_records": pass_records,
        "quality_summary": qual,
        "core_elements_ge_05_count": len(core_hs),
        "core_h_max_mm": float(max(core_hs)) if core_hs else 0.0,
        "core_h_median_mm": float(np.median(core_hs)) if core_hs else 0.0,
        "transition_centroid_guards_total": len(all_guards),
        "transition_centroid_max_g_cross": float(max((g["g_cross"] for g in all_guards), default=0.0)),
    }
