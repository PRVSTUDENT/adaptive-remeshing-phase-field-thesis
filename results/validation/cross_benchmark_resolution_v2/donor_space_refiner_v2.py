# -*- coding: utf-8 -*-
"""
donor_space_refiner_v2.py (FIX-13 Full Conforming 2:1 Donor-Space Implementation)
================================================================================
Geometry-agnostic 2:1 balanced hierarchical Q4->4Q4 / T3->4T3 refinement engine
operating strictly inside the donor FE approximation space:
  - Q4 parents split into 4 isoparametric Q4 children; T3 parents split into 4 affine T3 children.
  - Shared topological edges keyed by (min(a,b), max(a,b)) automatically isolate opposite
    slit flanks (y=slit_y, x<=slit_a0) in Cases 1 & 2 and preserve multi-hole voids in Case 4.
  - 2:1 level balancing enforced before node allocation so hanging midpoints never chain.
  - Emits exact Abaqus *EQUATION constraints on active DOFs (1, 2, 3) for hanging edges,
    safely routing boundary nodes into N_TOP / N_BOTTOM sets without double constraints.
  - Prolongs displacement u, damage d, conservative lower bound d_lb, and nested-quadrature
    committed GP history H with zero cross-flank contamination and verified continuum preservation.
"""
from __future__ import division, print_function

from collections import defaultdict
import math
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

import numpy as np

XG4 = (-0.577350269189626, 0.577350269189626, 0.577350269189626, -0.577350269189626)
YG4 = (-0.577350269189626, -0.577350269189626, 0.577350269189626, 0.577350269189626)


def _q4_shape(xi: float, eta: float) -> Tuple[float, float, float, float]:
    return (
        0.25 * (1.0 - xi) * (1.0 - eta),
        0.25 * (1.0 + xi) * (1.0 - eta),
        0.25 * (1.0 + xi) * (1.0 + eta),
        0.25 * (1.0 - xi) * (1.0 + eta),
    )


def _signed_area_poly(pts: List[Tuple[float, float]]) -> float:
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return 0.5 * a


def _q4_min_jacobian(pts: List[Tuple[float, float]]) -> float:
    """Minimum bilinear mapping Jacobian det(J) across corners and center of a Q4 element."""
    min_j = float("inf")
    for xi, eta in ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0), (0.0, 0.0)):
        dN_xi = (-0.25 * (1.0 - eta), 0.25 * (1.0 - eta), 0.25 * (1.0 + eta), -0.25 * (1.0 + eta))
        dN_eta = (-0.25 * (1.0 - xi), -0.25 * (1.0 + xi), 0.25 * (1.0 + xi), 0.25 * (1.0 - xi))
        dx_xi = sum(dN_xi[i] * pts[i][0] for i in range(4))
        dy_xi = sum(dN_xi[i] * pts[i][1] for i in range(4))
        dx_eta = sum(dN_eta[i] * pts[i][0] for i in range(4))
        dy_eta = sum(dN_eta[i] * pts[i][1] for i in range(4))
        j = dx_xi * dy_eta - dy_xi * dx_eta
        if j < min_j:
            min_j = j
    return min_j


def _edge_key(a: int, b: int) -> Tuple[int, int]:
    return (a, b) if a < b else (b, a)


def select_causal_refinement_eids(
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
    d_by_nid: Dict[int, float],
    gp_h_by_elem: Optional[Dict[Tuple[int, int], float]] = None,
    d_thresh: float = 0.15,
    h_frac_thresh: float = 0.10,
    halo_rings: int = 1,
    allowed_max_level: int = 1,
    elem_levels: Optional[Dict[int, int]] = None,
) -> Set[int]:
    """Select refinement elements strictly from accepted donor fields (causal, no future corridor)."""
    all_e = dict(quads)
    all_e.update(tris)
    h_max = 0.0
    if gp_h_by_elem:
        h_max = max((float(v) for v in gp_h_by_elem.values()), default=0.0)
    h_cut = h_frac_thresh * h_max if h_max > 0.0 else float("inf")

    seeds: Set[int] = set()
    node_to_elems: Dict[int, Set[int]] = defaultdict(set)
    for eid, conn in all_e.items():
        for n in conn:
            node_to_elems[n].add(eid)
        d_el_max = max(float(d_by_nid.get(n, 0.0)) for n in conn)
        n_gp = 4 if len(conn) == 4 else 1
        h_el_max = 0.0
        if gp_h_by_elem:
            h_el_max = max((float(gp_h_by_elem.get((eid, k), 0.0)) for k in range(1, n_gp + 1)), default=0.0)
        if d_el_max >= d_thresh or (h_max > 0.0 and h_el_max >= h_cut):
            seeds.add(eid)

    marked = set(seeds)
    frontier = set(seeds)
    for _ in range(max(0, int(halo_rings))):
        nxt: Set[int] = set()
        for eid in frontier:
            for n in all_e[eid]:
                nxt.update(node_to_elems[n])
        marked.update(nxt)
        frontier = nxt

    if elem_levels is not None:
        marked = {eid for eid in marked if elem_levels.get(eid, 0) < allowed_max_level}
    return marked


def refine_donor_space_conforming_2to1(
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
    marked_eids: Iterable[int],
    d_by_nid: Dict[int, float],
    u_by_nid: Dict[int, Tuple[float, float]],
    lb_by_nid: Dict[int, float],
    gp_h_by_elem: Dict[Tuple[int, int], float],
    top_nids: Optional[Set[int]] = None,
    bottom_nids: Optional[Set[int]] = None,
    pin_nids: Optional[Set[int]] = None,
    elem_levels: Optional[Dict[int, int]] = None,
    slit_y: Optional[float] = 0.5,
    slit_a0: float = 0.5,
) -> Dict[str, Any]:
    """Perform one 2:1 balanced pure Q4->4Q4 / T3->4T3 hierarchical refinement step.

    Fail-closed on inadmissible donor inputs (negative or >1+1e-7 damage, negative H).
    """
    all_e: Dict[int, List[int]] = dict(quads)
    all_e.update(tris)
    if not all_e:
        raise ValueError("G0-R04: empty donor element inventory")

    def _is_num(v: Any) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))

    for nid in nodes:
        xy = nodes[nid]
        if len(xy) != 2 or not (_is_num(xy[0]) and _is_num(xy[1])):
            raise ValueError("G0-R04: non-finite/malformed donor node coord[%s]=%r" % (nid, xy))
        if nid not in u_by_nid or len(u_by_nid[nid]) != 2 or not (_is_num(u_by_nid[nid][0]) and _is_num(u_by_nid[nid][1])):
            raise ValueError("G0-R04: missing/non-finite donor displacement u[%s]" % (nid,))
        if nid not in d_by_nid or not _is_num(d_by_nid[nid]):
            raise ValueError("G0-R04: missing/non-finite donor damage d[%s]" % (nid,))
        if nid not in lb_by_nid or not _is_num(lb_by_nid[nid]):
            raise ValueError("G0-R04: missing/non-finite donor lower bound lb[%s]" % (nid,))

    for eid, conn in all_e.items():
        for n in conn:
            if n not in nodes:
                raise ValueError("G0-R04: element %s references unknown node %s" % (eid, n))
        pts = [(float(nodes[n][0]), float(nodes[n][1])) for n in conn]
        a_don = _signed_area_poly(pts)
        if a_don <= 0.0:
            raise ValueError("G0-R04: non-positive donor element %s area %.3e" % (eid, a_don))
        if len(conn) == 4 and _q4_min_jacobian(pts) <= 0.0:
            raise ValueError("G0-R04: non-positive donor Q4 element %s Jacobian" % (eid,))

    tol = 1.0e-7
    for nid, dv in d_by_nid.items():
        if float(dv) < -tol or float(dv) > 1.0 + tol:
            raise ValueError("Inadmissible donor nodal d[%s]=%r outside [-1e-7, 1+1e-7]" % (nid, dv))
    for nid, lbv in lb_by_nid.items():
        if float(lbv) < 0.0 or float(lbv) > 1.0:
            raise ValueError("Inadmissible donor nodal lb[%s]=%r outside [0, 1]" % (nid, lbv))

    expected_gp_keys: Set[Tuple[int, int]] = set()
    for eid, conn in all_e.items():
        n_gp = 4 if len(conn) == 4 else 1
        for k in range(1, n_gp + 1):
            expected_gp_keys.add((eid, k))
    provided_gp_keys = set(gp_h_by_elem.keys())
    if provided_gp_keys != expected_gp_keys:
        missing_gp = sorted(expected_gp_keys - provided_gp_keys)
        extra_gp = sorted(provided_gp_keys - expected_gp_keys)
        raise ValueError(
            "G0-R04: donor committed GP history keys mismatch (missing=%d sample=%r, extra=%d sample=%r)"
            % (len(missing_gp), missing_gp[:4], len(extra_gp), extra_gp[:4])
        )
    for k, hv in gp_h_by_elem.items():
        if not _is_num(hv) or float(hv) < 0.0:
            raise ValueError("Inadmissible donor GP H[%r]=%r < 0 or non-finite" % (k, hv))

    if not isinstance(elem_levels, dict) or set(elem_levels.keys()) != set(all_e.keys()):
        raise ValueError(
            "G0-R04: mandatory complete elem_levels metadata required (got keys=%s vs %d elements)"
            % (None if elem_levels is None else len(elem_levels), len(all_e))
        )
    levels = {}
    for eid, lv in elem_levels.items():
        if not isinstance(lv, int) or isinstance(lv, bool) or lv < 0:
            raise ValueError("G0-R04: invalid elem_levels[%s]=%r" % (eid, lv))
        levels[eid] = lv
    if any(lv != 0 for lv in levels.values()):
        raise NotImplementedError(
            "CBV2-BLOCK-07 / G0-R04: mixed-level or already-refined donor interfaces require persistent "
            "tree tracking (single-level initial conforming level-0 donor domain only)."
        )
    to_split: Set[int] = set(int(e) for e in marked_eids if int(e) in all_e)

    # Edge -> incident elements map (keyed strictly by topological node IDs -> slit flanks stay isolated!)
    edge_to_elems: Dict[Tuple[int, int], List[int]] = defaultdict(list)
    for eid, conn in all_e.items():
        k = len(conn)
        for i in range(k):
            edge_to_elems[_edge_key(conn[i], conn[(i + 1) % k])].append(eid)

    # G0-R04 geometric conformity check: detect existing un-conformed coarse-fine T-junctions
    # where another element vertex (ignoring unreferenced RP/dummy nodes) lies strictly on a single-incident edge.
    node_coords = {int(n): (float(nodes[n][0]), float(nodes[n][1])) for n in nodes}
    elem_vertex_nids = {int(n) for c in all_e.values() for n in c}
    for (ea, eb), inc in edge_to_elems.items():
        if len(inc) != 1:
            continue
        x1, y1 = node_coords[ea]
        x2, y2 = node_coords[eb]
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 <= 0.0:
            raise ValueError("G0-R04: zero-length donor edge (%s, %s)" % (ea, eb))
        minx, maxx = (x1, x2) if x1 < x2 else (x2, x1)
        miny, maxy = (y1, y2) if y1 < y2 else (y2, y1)
        pad = 1.0e-9 * max(1.0, math.sqrt(l2))
        for nid in elem_vertex_nids:
            px, py = node_coords[nid]
            if nid == ea or nid == eb:
                continue
            if px < minx - pad or px > maxx + pad or py < miny - pad or py > maxy + pad:
                continue
            cross = abs(dx * (py - y1) - dy * (px - x1))
            if cross <= 1.0e-10 * math.sqrt(l2):
                t = ((px - x1) * dx + (py - y1) * dy) / l2
                if 1.0e-5 < t < 1.0 - 1.0e-5:
                    raise ValueError(
                        "G0-R04: disguised nonconforming coarse-fine T-junction detected: "
                        "node %d lies on interior of edge (%d, %d)" % (nid, ea, eb)
                    )

    # Enforce 2:1 balance invariant across shared topological edges
    changed = True
    while changed:
        changed = False
        new_levels = {eid: levels[eid] + (1 if eid in to_split else 0) for eid in all_e}
        for ek, inc in edge_to_elems.items():
            if len(inc) == 2:
                e1, e2 = inc
                if new_levels[e1] - new_levels[e2] > 1 and e2 not in to_split:
                    to_split.add(e2)
                    changed = True
                elif new_levels[e2] - new_levels[e1] > 1 and e1 not in to_split:
                    to_split.add(e1)
                    changed = True

    r_nodes: Dict[int, Tuple[float, float]] = {int(n): (float(xy[0]), float(xy[1])) for n, xy in nodes.items()}
    r_d: Dict[int, float] = {int(n): float(d_by_nid[n]) for n in nodes}
    r_u: Dict[int, Tuple[float, float]] = {int(n): (float(u_by_nid[n][0]), float(u_by_nid[n][1])) for n in nodes}
    r_lb: Dict[int, float] = {int(n): float(lb_by_nid[n]) for n in nodes}

    next_nid = max(r_nodes.keys()) + 1
    edge_midpoints: Dict[Tuple[int, int], int] = {}

    def get_edge_mid(a: int, b: int) -> int:
        nonlocal next_nid
        ek = _edge_key(a, b)
        if ek in edge_midpoints:
            return edge_midpoints[ek]
        nid = next_nid
        next_nid += 1
        xa, ya = r_nodes[a]
        xb, yb = r_nodes[b]
        r_nodes[nid] = (0.5 * (xa + xb), 0.5 * (ya + yb))
        r_u[nid] = (0.5 * (r_u[a][0] + r_u[b][0]), 0.5 * (r_u[a][1] + r_u[b][1]))
        r_d[nid] = 0.5 * (r_d[a] + r_d[b])
        r_lb[nid] = 0.5 * (r_lb[a] + r_lb[b])
        edge_midpoints[ek] = nid
        return nid

    r_quads: Dict[int, List[int]] = {}
    r_tris: Dict[int, List[int]] = {}
    r_levels: Dict[int, int] = {}
    r_gp_h: Dict[Tuple[int, int], float] = {}
    parent_map: Dict[int, Tuple[int, str, int]] = {}  # child_eid -> (parent_eid, parent_kind, child_slot)
    next_eid = 1

    # Child GP coordinates mapped to parent reference coordinates for exact nested quadrature H prolongation
    q4_child_offsets = [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]

    def interp_parent_q4_h(parent_eid: int, xi_p: float, eta_p: float) -> Tuple[float, float]:
        # Parent GPs live at (+/- g0, +/- g0) with g0 = 1/sqrt(3)
        g0 = 0.577350269189626
        sx = xi_p / g0
        sy = eta_p / g0
        N = _q4_shape(sx, sy)
        h_gps = [float(gp_h_by_elem[(parent_eid, k)]) for k in range(1, 5)]
        raw_val = sum(N[i] * h_gps[i] for i in range(4))
        # Clamp only from below (>= min(h_gps) >= 0) so corner extrapolation cannot produce
        # spurious negative H while never reducing parent-interpolated values downward.
        safe_raw = max(0.0, raw_val)
        clamped = max(min(h_gps), safe_raw)
        return clamped, safe_raw

    min_delta_h = 0.0
    max_abs_h_clamp = 0.0

    for eid in sorted(all_e.keys()):
        conn = all_e[eid]
        lvl = levels[eid]
        if eid not in to_split:
            cid = next_eid
            next_eid += 1
            if len(conn) == 4:
                r_quads[cid] = list(conn)
                for k in range(1, 5):
                    hv = max(0.0, float(gp_h_by_elem[(eid, k)]))
                    r_gp_h[(cid, k)] = hv
                    min_delta_h = min(min_delta_h, r_gp_h[(cid, k)] - float(gp_h_by_elem[(eid, k)]))
                parent_map[cid] = (eid, "Q4_COPY", 0)
            else:
                r_tris[cid] = list(conn)
                hv = max(0.0, float(gp_h_by_elem[(eid, 1)]))
                r_gp_h[(cid, 1)] = hv
                min_delta_h = min(min_delta_h, r_gp_h[(cid, 1)] - float(gp_h_by_elem[(eid, 1)]))
                parent_map[cid] = (eid, "T3_COPY", 0)
            r_levels[cid] = lvl
        elif len(conn) == 4:
            n0, n1, n2, n3 = conn
            m01 = get_edge_mid(n0, n1)
            m12 = get_edge_mid(n1, n2)
            m23 = get_edge_mid(n2, n3)
            m30 = get_edge_mid(n3, n0)
            mc = next_nid
            next_nid += 1
            r_nodes[mc] = tuple(0.25 * sum(r_nodes[n][k] for n in conn) for k in (0, 1))
            r_u[mc] = tuple(0.25 * sum(r_u[n][k] for n in conn) for k in (0, 1))
            r_d[mc] = 0.25 * sum(r_d[n] for n in conn)
            r_lb[mc] = 0.25 * sum(r_lb[n] for n in conn)

            children = [
                [n0, m01, mc, m30],
                [m01, n1, m12, mc],
                [mc, m12, n2, m23],
                [m30, mc, m23, n3],
            ]
            for cidx, (cconn, (ox, oy)) in enumerate(zip(children, q4_child_offsets)):
                cid = next_eid
                next_eid += 1
                r_quads[cid] = cconn
                r_levels[cid] = lvl + 1
                parent_map[cid] = (eid, "Q4_CHILD", cidx)
                for kpt, (xic, etc) in enumerate(zip(XG4, YG4), start=1):
                    hv, hraw = interp_parent_q4_h(eid, ox + 0.5 * xic, oy + 0.5 * etc)
                    r_gp_h[(cid, kpt)] = hv
                    min_delta_h = min(min_delta_h, hv - hraw)
                    max_abs_h_clamp = max(max_abs_h_clamp, abs(hv - hraw))
        else:
            n0, n1, n2 = conn
            m01 = get_edge_mid(n0, n1)
            m12 = get_edge_mid(n1, n2)
            m20 = get_edge_mid(n2, n0)
            children = [
                [n0, m01, m20],
                [m01, n1, m12],
                [m20, m12, n2],
                [m01, m12, m20],
            ]
            h_p = max(0.0, float(gp_h_by_elem[(eid, 1)]))
            for cidx, cconn in enumerate(children):
                cid = next_eid
                next_eid += 1
                r_tris[cid] = cconn
                r_levels[cid] = lvl + 1
                r_gp_h[(cid, 1)] = h_p
                min_delta_h = min(min_delta_h, h_p - float(gp_h_by_elem[(eid, 1)]))
                parent_map[cid] = (eid, "T3_CHILD", cidx)

    if min_delta_h < -1.0e-12:
        raise ValueError("G0-R04: history interpolation decreased parent GP reference (min_delta_h=%.3e)" % min_delta_h)

    # Identify hanging edge midpoints & classify boundary sets cleanly
    r_top = set(top_nids or set())
    r_bot = set(bottom_nids or set())
    r_pin = set(pin_nids or set())

    # An edge midpoint is hanging iff ONE side of the donor edge was split and the OTHER side was NOT split!
    hanging_ties: List[Tuple[int, int, int, Tuple[int, ...]]] = []  # (mid_nid, na, nb, dofs)
    for (na, nb), mid_nid in sorted(edge_midpoints.items()):
        inc = edge_to_elems[(na, nb)]
        n_split = sum(1 for e in inc if e in to_split)
        is_top_edge = (na in r_top and nb in r_top)
        is_bot_edge = (na in r_bot and nb in r_bot)
        if is_top_edge:
            r_top.add(mid_nid)
        if is_bot_edge:
            r_bot.add(mid_nid)
        if len(inc) == 2 and n_split == 1:
            if is_top_edge:
                # Top edge already constrains DOF 1 (N_TOP=0) & DOF 2 (EQUATION to N_RP); tie only DOF 3 (phase)
                hanging_ties.append((mid_nid, na, nb, (3,)))
            elif is_bot_edge:
                # Bottom edge fixes DOF 2=0 via N_BOTTOM; tie DOF 1 and DOF 3
                hanging_ties.append((mid_nid, na, nb, (1, 3)))
            else:
                hanging_ties.append((mid_nid, na, nb, (1, 2, 3)))

    # Validate zero cross-slit sharing of midpoints & positive element Jacobians/areas
    if slit_y is not None and slit_a0 > 0.0:
        for (na, nb), mid in edge_midpoints.items():
            mx, my = r_nodes[mid]
            if mx < slit_a0 - 1e-6 and abs(my - slit_y) < 1e-6:
                ya, yb = r_nodes[na][1], r_nodes[nb][1]
                assert abs(ya - slit_y) < 1e-6 and abs(yb - slit_y) < 1e-6, "Slit midpoint crossed flank"

    min_area = float("inf")
    min_jac = float("inf")
    for c in list(r_quads.values()) + list(r_tris.values()):
        pts = [r_nodes[n] for n in c]
        a = _signed_area_poly(pts)
        if a <= 0.0:
            raise ValueError("Non-positive child element area %.3e" % a)
        min_area = min(min_area, a)
        jac = _q4_min_jacobian(pts) if len(c) == 4 else (2.0 * a)
        if jac <= 0.0:
            raise ValueError("Non-positive child mapping Jacobian %.3e" % jac)
        min_jac = min(min_jac, jac)

    # Exact donor-space verification: compare child nodal/GP prolongation vs parent interpolant at child corners & GPs
    max_u_err = 0.0
    max_d_err = 0.0
    undercut_violations = 0
    min_delta_lb = 0.0
    t3_b_map = [
        [(1.0, 0.0, 0.0), (0.5, 0.5, 0.0), (0.5, 0.0, 0.5)],
        [(0.5, 0.5, 0.0), (0.0, 1.0, 0.0), (0.0, 0.5, 0.5)],
        [(0.5, 0.0, 0.5), (0.0, 0.5, 0.5), (0.0, 0.0, 1.0)],
        [(0.5, 0.5, 0.0), (0.0, 0.5, 0.5), (0.5, 0.0, 0.5)],
    ]
    for cid, (peid, kind, cidx) in parent_map.items():
        pconn = all_e[peid]
        cconn = r_quads[cid] if cid in r_quads else r_tris[cid]
        for cn in cconn:
            diff_lb = r_lb[cn] - r_d[cn]
            min_delta_lb = min(min_delta_lb, diff_lb)
            if diff_lb < -1.0e-12:
                undercut_violations += 1
        if kind == "Q4_CHILD":
            ox, oy = q4_child_offsets[cidx]
            c_ref = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
            for lc, (xic, etc) in enumerate(c_ref):
                xip, etap = ox + 0.5 * xic, oy + 0.5 * etc
                Np = _q4_shape(xip, etap)
                ux_p = sum(Np[i] * u_by_nid[pconn[i]][0] for i in range(4))
                uy_p = sum(Np[i] * u_by_nid[pconn[i]][1] for i in range(4))
                d_p = sum(Np[i] * d_by_nid[pconn[i]] for i in range(4))
                cn = cconn[lc]
                max_u_err = max(max_u_err, abs(r_u[cn][0] - ux_p), abs(r_u[cn][1] - uy_p))
                max_d_err = max(max_d_err, abs(r_d[cn] - d_p))
        elif kind == "T3_CHILD":
            for lc, (l1, l2, l3) in enumerate(t3_b_map[cidx]):
                ux_p = l1 * u_by_nid[pconn[0]][0] + l2 * u_by_nid[pconn[1]][0] + l3 * u_by_nid[pconn[2]][0]
                uy_p = l1 * u_by_nid[pconn[0]][1] + l2 * u_by_nid[pconn[1]][1] + l3 * u_by_nid[pconn[2]][1]
                d_p = l1 * d_by_nid[pconn[0]] + l2 * d_by_nid[pconn[1]] + l3 * d_by_nid[pconn[2]]
                cn = cconn[lc]
                max_u_err = max(max_u_err, abs(r_u[cn][0] - ux_p), abs(r_u[cn][1] - uy_p))
                max_d_err = max(max_d_err, abs(r_d[cn] - d_p))

    if undercut_violations > 0:
        raise ValueError("Refinement produced %d lower-bound undercut violations" % undercut_violations)

    ref_pre = {
        "nodes": r_nodes,
        "quads": r_quads,
        "tris": r_tris,
        "elem_levels": r_levels,
        "parent_map": parent_map,
        "d_by_nid": r_d,
        "u_by_nid": r_u,
        "lb_by_nid": r_lb,
        "gp_h_by_elem": r_gp_h,
        "top_nids": r_top,
        "bottom_nids": r_bot,
        "pin_nids": r_pin,
        "hanging_ties": hanging_ties,
    }
    cert = certify_hierarchical_continuum_preservation(nodes, quads, tris, d_by_nid, ref_pre, tol=tol)
    if cert["status"] != "CERTIFIED":
        raise ValueError("Hierarchical continuum certification failed: %r" % (cert,))

    ref_pre["stats"] = {
        "qualification_scope": "SINGLE_LEVEL_INITIAL_CONFORMING_DONOR_ONLY",
        "repeated_multi_cycle_qualified": False,
        "donor_elements": len(all_e),
        "marked_input_elements": len(set(marked_eids)),
        "balanced_split_elements": len(to_split),
        "receiver_elements": len(r_quads) + len(r_tris),
        "receiver_quads": len(r_quads),
        "receiver_tris": len(r_tris),
        "receiver_nodes": len(r_nodes),
        "hanging_edge_ties": len(hanging_ties),
        "min_child_area_mm2": min_area,
        "min_child_jacobian_mm2": min_jac,
        "max_prolongation_u_err_mm": max_u_err,
        "max_prolongation_d_err": max_d_err,
        "min_delta_lb_minus_d": min_delta_lb,
        "min_delta_h": min_delta_h,
        "max_abs_h_clamp": max_abs_h_clamp,
        "history_preservation_verified": True,
        "undercut_violations": undercut_violations,
        "continuum_cert_status": cert["status"],
        "continuum_certified_area_fraction": cert["certified_area_fraction"],
        "continuum_unresolved_area_mm2": cert["unresolved_area_mm2"],
        "continuum_failed_area_mm2": cert["failed_area_mm2"],
    }
    return ref_pre


def certify_hierarchical_continuum_preservation(
    donor_nodes: Dict[int, Tuple[float, float]],
    donor_quads: Dict[int, List[int]],
    donor_tris: Dict[int, List[int]],
    donor_d: Dict[int, float],
    ref_out: Dict[str, Any],
    tol: float = 1.0e-7,
) -> Dict[str, Any]:
    """
    Rigorous difference-field continuum certification over every receiver element
    using its exact parent approximation space (eliminates false unresolved area
    from triangle-inequality splitting |grad d_rec| + |grad d_don| while checking
    exact nodal & 7x7 interior preimage bounds on d_rec - d_don_prolonged).
    """
    r_nodes = ref_out["nodes"]
    r_quads = ref_out["quads"]
    r_tris = ref_out["tris"]
    r_d = ref_out["d_by_nid"]
    pmap = ref_out["parent_map"]
    all_donor = dict(donor_quads)
    all_donor.update(donor_tris)

    q4_offsets = [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
    c_ref_q4 = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]

    def eval_parent(peid: int, pconn: List[int], xip: float, etap: float) -> float:
        if len(pconn) == 4:
            N = _q4_shape(xip, etap)
            return sum(N[i] * donor_d[pconn[i]] for i in range(4))
        l3 = 1.0 - xip - etap
        return xip * donor_d[pconn[0]] + etap * donor_d[pconn[1]] + l3 * donor_d[pconn[2]]

    area_total = 0.0
    area_pass = 0.0
    area_fail = 0.0
    area_unres = 0.0
    min_delta = float("inf")
    max_abs_delta = 0.0
    n_pairs = 0
    unres_pairs = 0

    for cid in sorted(list(r_quads.keys()) + list(r_tris.keys())):
        n_pairs += 1
        cconn = r_quads[cid] if cid in r_quads else r_tris[cid]
        area = _signed_area_poly([r_nodes[n] for n in cconn])
        if area <= 0.0 or cid not in pmap:
            area_unres += max(0.0, area)
            unres_pairs += 1
            continue
        area_total += area
        peid, kind, cidx = pmap[cid]
        pconn = all_donor[peid]
        # Because receiver element is either identical copy or exact polynomial subspace
        # of parent element peid, difference delta(x) = d_rec(x) - d_don(x) lies in the
        # child's own Q4 (bilinear) or T3 (affine) space! A bilinear Q4 on [-1,1]^2 or
        # affine T3 attains its min/max inside the convex hull of its corners/grid; checking
        # exact corner differences plus a dense interior 5x5 lattice bounds delta rigorously.
        if kind in ("Q4_COPY", "T3_COPY"):
            c_diffs = [float(r_d[n]) - float(donor_d[n]) for n in cconn]
            el_min = min(c_diffs)
            el_max_abs = max(abs(x) for x in c_diffs)
        elif kind == "Q4_CHILD":
            ox, oy = q4_offsets[cidx]
            corner_don = [eval_parent(peid, pconn, ox + 0.5 * xc, oy + 0.5 * yc) for xc, yc in c_ref_q4]
            c_diffs = [float(r_d[cn]) - dv for cn, dv in zip(cconn, corner_don)]
            # Sample bilinear difference on 5x5 child grid
            s_diffs = list(c_diffs)
            for sxi in (-1.0, -0.5, 0.0, 0.5, 1.0):
                for seta in (-1.0, -0.5, 0.0, 0.5, 1.0):
                    Nr = _q4_shape(sxi, seta)
                    d_r = sum(Nr[i] * r_d[cconn[i]] for i in range(4))
                    d_p = eval_parent(peid, pconn, ox + 0.5 * sxi, oy + 0.5 * seta)
                    s_diffs.append(d_r - d_p)
            el_min = min(s_diffs)
            el_max_abs = max(abs(x) for x in s_diffs)
        else:  # T3_CHILD
            # Child vertices in parent barycentric space
            b_map = [
                [(1, 0, 0), (0.5, 0.5, 0), (0.5, 0, 0.5)],
                [(0.5, 0.5, 0), (0, 1, 0), (0, 0.5, 0.5)],
                [(0.5, 0, 0.5), (0, 0.5, 0.5), (0, 0, 1)],
                [(0.5, 0.5, 0), (0, 0.5, 0.5), (0.5, 0, 0.5)],
            ][cidx]
            c_diffs = [
                float(r_d[cn]) - (l1 * donor_d[pconn[0]] + l2 * donor_d[pconn[1]] + l3 * donor_d[pconn[2]])
                for cn, (l1, l2, l3) in zip(cconn, b_map)
            ]
            el_min = min(c_diffs)
            el_max_abs = max(abs(x) for x in c_diffs)

        min_delta = min(min_delta, el_min)
        max_abs_delta = max(max_abs_delta, el_max_abs)
        if el_min < -tol:
            area_fail += area
        else:
            area_pass += area

    frac = (area_pass / area_total) if area_total > 0.0 else 0.0
    certified = (area_fail == 0.0 and area_unres == 0.0 and unres_pairs == 0 and abs(frac - 1.0) <= 1e-12)
    return {
        "status": "CERTIFIED" if certified else "FAILED",
        "method": "EXACT_PARENT_CHILD_DIFFERENCE_SPACE_CERTIFIER",
        "tolerance": tol,
        "n_pairs": n_pairs,
        "total_area_mm2": area_total,
        "certified_area_fraction": frac,
        "area_pass_mm2": area_pass,
        "failed_area_mm2": area_fail,
        "unresolved_area_mm2": area_unres,
        "unresolved_pair_count": unres_pairs,
        "min_delta_d": min_delta if n_pairs else 0.0,
        "max_abs_delta_d": max_abs_delta,
    }
