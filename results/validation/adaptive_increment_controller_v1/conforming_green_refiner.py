#!/usr/bin/env python3
"""Priority-1 Conforming Red-Green (Q4 + T3) Adaptive Refiner for Method C.

Eliminates all hanging-node *EQUATION constraints (0 DOF-1/2/3 ties) by:
1. Enforcing 2:1 level balance across shared edges on a persistent M0 quadtree/tri-tree,
2. Promoting any unsplit element touching >= 2 split edges (Red-Green >=2 rule) so every
   remaining unsplit boundary element has at most 1 hanging edge,
3. Closing 1-hanging-edge Q4 -> 3 CCW T3s and T3 -> 2 CCW T3s (all natively supported
   by EXP_V5_R2 JTYPE=1/2/3/4),
4. Snapping newly created circular-hole boundary midpoints back onto exact circular arcs
   (with positivity check on all incident Q4 Jacobians and T3 areas).
"""
from __future__ import annotations

from collections import defaultdict
import math
from pathlib import Path
import sys
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import donor_space_refiner_v2 as ref2  # noqa: E402
import isolated_hole_snapback_and_mitigation as hsm  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402
import adaptive_increment_controller as aic  # noqa: E402


D_SATURATED_TOL = 1.0e-9


def saturated_damage_nodes(
    d_node: Dict[int, float],
    d_lb: Optional[Dict[int, float]] = None,
    *,
    exclude: Iterable[int] = (),
    tol: float = D_SATURATED_TOL,
) -> List[int]:
    """Nodes already at the damage upper bound (d=1) whose obstacle interval collapses.

    Irreversibility (d >= d_lb) plus the registered bound d <= 1 forces u3 = 1 exactly at
    these nodes.  They are pinned as Dirichlet DOF3=1 in the cycle deck instead of being
    left to the semismooth obstacle penalty, which has a tangent kink at the bounds.
    """
    excluded = {int(n) for n in exclude}
    lb = d_lb or {}
    out: List[int] = []
    for n in sorted(d_node):
        ni = int(n)
        if ni in excluded:
            continue
        if float(d_node[n]) >= 1.0 - tol or float(lb.get(ni, 0.0)) >= 1.0 - tol:
            out.append(ni)
    return out


def repair_distorted_elements(
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
    *,
    circles: List[Dict[str, Any]],
    slit_y: float,
    slit_a0: float,
    top_nids: Set[int],
    bottom_nids: Set[int],
    pin_nids: Set[int],
    plate_bounds: Tuple[float, float, float, float],
    min_angle_deg: float = 15.0,
    max_sweeps: int = 8,
) -> Dict[str, Any]:
    """Repair distorted interior elements by constrained Laplacian smoothing.

    Only interior free nodes move; plate/slit/circle/BC nodes stay fixed.
    Moves are accepted only when every incident element keeps positive area and
    the worst incident minimum angle strictly improves.
    """
    import math as _math

    x0b, x1b, y0b, y1b = plate_bounds

    def _tri_angles(pts):
        ang = []
        for i in range(3):
            a = pts[i]
            b = pts[(i + 1) % 3]
            c = pts[(i + 2) % 3]
            ux, uy = b[0] - a[0], b[1] - a[1]
            vx, vy = c[0] - a[0], c[1] - a[1]
            nu = _math.hypot(ux, uy)
            nv = _math.hypot(vx, vy)
            if nu <= 1e-15 or nv <= 1e-15:
                ang.append(0.0)
                continue
            cs = max(-1.0, min(1.0, (ux * vx + uy * vy) / (nu * nv)))
            ang.append(_math.degrees(_math.acos(cs)))
        return ang

    def _elem_min_angle(conn, pts_by_id):
        if len(conn) == 3:
            return min(_tri_angles([pts_by_id[n] for n in conn]))
        # Q4: approximate with both triangles from node 0 and corner angles
        pts = [pts_by_id[n] for n in conn]
        return min(
            min(_tri_angles([pts[0], pts[1], pts[2]])),
            min(_tri_angles([pts[0], pts[2], pts[3]])),
        )

    fixed: Set[int] = set(top_nids) | set(bottom_nids) | set(pin_nids)
    for n, (x, y) in nodes.items():
        if abs(x - x0b) <= 1e-9 or abs(x - x1b) <= 1e-9 or abs(y - y0b) <= 1e-9 or abs(y - y1b) <= 1e-9:
            fixed.add(n)
        if abs(y - slit_y) <= 2e-3 and x <= slit_a0 + 2e-3:
            fixed.add(n)
        for c in circles:
            if abs(_math.hypot(x - c["cx"], y - c["cy"]) - c["r"]) <= 5e-5:
                fixed.add(n)

    nbrs: Dict[int, Set[int]] = defaultdict(set)
    incident: Dict[int, List[Tuple[str, int, List[int]]]] = defaultdict(list)
    for eid, conn in quads.items():
        for n in conn:
            incident[n].append(("q", eid, conn))
        for i in range(4):
            a, b = conn[i], conn[(i + 1) % 4]
            nbrs[a].add(b)
            nbrs[b].add(a)
    for eid, conn in tris.items():
        for n in conn:
            incident[n].append(("t", eid, conn))
        for i in range(3):
            a, b = conn[i], conn[(i + 1) % 3]
            nbrs[a].add(b)
            nbrs[b].add(a)

    def _is_distorted(conn, pts):
        if len(conn) == 3:
            a = _signed_area([pts[n] for n in conn])
            return a <= 0.0 or _elem_min_angle(conn, pts) < min_angle_deg
        return _min_jac(pts, conn) <= 0.0 or _elem_min_angle(conn, pts) < min_angle_deg

    repaired_nodes = 0
    sweeps_used = 0
    for _ in range(max_sweeps):
        sweeps_used += 1
        moved = 0
        bad_nodes = set()
        for conn in list(quads.values()) + list(tris.values()):
            if _is_distorted(conn, nodes):
                bad_nodes.update(n for n in conn if n not in fixed)
        for n in sorted(bad_nodes):
            if n not in nbrs or not nbrs[n]:
                continue
            inc = incident[n]
            old_min = min(_elem_min_angle(c, nodes) for _, _, c in inc)
            old_bad = sum(1 for _, _, c in inc if _is_distorted(c, nodes))
            xs = [nodes[m][0] for m in nbrs[n]]
            ys = [nodes[m][1] for m in nbrs[n]]
            cand = (sum(xs) / len(xs), sum(ys) / len(ys))
            if _math.hypot(cand[0] - nodes[n][0], cand[1] - nodes[n][1]) <= 1e-12:
                continue
            old_xy = nodes[n]

            def _incident_max_edge_len(pts):
                mx = 0.0
                for _, _, c in inc:
                    k = len(c)
                    for ii in range(k):
                        a = c[ii]
                        b = c[(ii + 1) % k]
                        mx = max(mx, _math.hypot(pts[a][0] - pts[b][0], pts[a][1] - pts[b][1]))
                return mx

            def _incident_max_area(pts):
                mx = 0.0
                for _, _, c in inc:
                    pts_c = [pts[k] for k in c]
                    a = _signed_area(pts_c) if len(c) == 3 else abs(_signed_area(pts_c))
                    mx = max(mx, a)
                return mx

            old_max_edge = _incident_max_edge_len(nodes)
            old_areas = [abs(_signed_area([nodes[k] for k in c])) for _, _, c in inc]
            nodes[n] = cand
            new_min = min(_elem_min_angle(c, nodes) for _, _, c in inc)
            new_bad = sum(1 for _, _, c in inc if _is_distorted(c, nodes))
            positive = all(
                (_signed_area([nodes[k] for k in c]) > 0.0 if len(c) == 3 else _min_jac(nodes, c) > 0.0)
                for _, _, c in inc
            )
            new_max_edge = _incident_max_edge_len(nodes)
            new_areas = [abs(_signed_area([nodes[k] for k in c])) for _, _, c in inc]
            if positive and new_max_edge <= old_max_edge * 1.03 + 1e-12 and all(
                na <= oa * 1.03 + 1e-12 for na, oa in zip(new_areas, old_areas)
            ) and (
                new_bad < old_bad or (new_bad == old_bad and new_min > old_min + 1e-6)
            ):
                moved += 1
                repaired_nodes += 1
            else:
                nodes[n] = old_xy
        if moved == 0:
            break

    distorted_after = sum(1 for c in list(quads.values()) + list(tris.values()) if _is_distorted(c, nodes))
    return {"sweeps_used": sweeps_used, "nodes_moved": repaired_nodes, "distorted_after": distorted_after}


def _ek(a: int, b: int) -> Tuple[int, int]:
    return (a, b) if a < b else (b, a)


def _signed_area(pts: List[Tuple[float, float]]) -> float:
    return ref2._signed_area_poly(pts)


def _min_jac(nodes: Dict[int, Tuple[float, float]], conn: List[int]) -> float:
    pts = [nodes[n] for n in conn]
    a = _signed_area(pts)
    if a <= 0.0:
        return a
    if len(conn) == 4:
        return min(a, ref2._q4_min_jacobian(pts))
    return 2.0 * a


def verify_mesh_strictly_conforming(
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
    *,
    plate_bounds: Tuple[float, float, float, float] = (0.0, 1.0, 0.0, 1.0),
    slit_y: float = 0.50,
    slit_a0: float = 0.50,
    slit_thickness: float = 0.0,
    circles: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Fail-closed topological check: 0 hanging nodes, 0 non-manifold edges, all J>0."""
    edge_to_elems: Dict[Tuple[int, int], List[int]] = defaultdict(list)
    node_elems: Dict[int, Set[int]] = defaultdict(set)
    all_e: Dict[int, List[int]] = {}
    min_q4_jac = float("inf")
    min_t3_area = float("inf")
    for eid, c in quads.items():
        all_e[eid] = c
        for n in c:
            node_elems[n].add(eid)
        j = _min_jac(nodes, c)
        min_q4_jac = min(min_q4_jac, j)
        if j <= 0.0:
            raise ValueError(f"Conforming check: Q4 {eid} non-positive Jacobian {j:.3e}")
        for i in range(4):
            edge_to_elems[_ek(c[i], c[(i + 1) % 4])].append(eid)
    for eid, c in tris.items():
        all_e[eid] = c
        for n in c:
            node_elems[n].add(eid)
        a = _signed_area([nodes[n] for n in c])
        min_t3_area = min(min_t3_area, a)
        if a <= 0.0:
            raise ValueError(f"Conforming check: T3 {eid} non-positive area {a:.3e}")
        for i in range(3):
            edge_to_elems[_ek(c[i], c[(i + 1) % 3])].append(eid)

    nonmanifold = sum(1 for inc in edge_to_elems.values() if len(inc) > 2)
    if nonmanifold > 0:
        raise ValueError(f"Conforming check: {nonmanifold} non-manifold edges (deg > 2)")

    # Every degree-1 edge must lie on outer plate boundary, slit flank, or detected circular hole.
    # Also check no vertex lies strictly in the interior of any degree-1 edge (no disguised T-junctions).
    xmin, xmax, ymin, ymax = plate_bounds
    verts = sorted({n for c in all_e.values() for n in c})
    deg1_edges = [ek for ek, inc in edge_to_elems.items() if len(inc) == 1]
    tjunc = 0
    for ea, eb in deg1_edges:
        x1, y1 = nodes[ea]
        x2, y2 = nodes[eb]
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        lx = math.sqrt(l2)
        minx, maxx = (x1, x2) if x1 < x2 else (x2, x1)
        miny, maxy = (y1, y2) if y1 < y2 else (y2, y1)
        pad = 1.0e-8 * max(1.0, lx)
        edge_on_zero_thickness_slit = (
            slit_thickness <= 1.0e-12
            and abs(y1 - slit_y) <= 2.0e-3
            and abs(y2 - slit_y) <= 2.0e-3
            and max(x1, x2) <= slit_a0 + 1.0e-4
        )
        edge_end_elems = node_elems[ea] | node_elems[eb]
        for nid in verts:
            if nid == ea or nid == eb:
                continue
            px, py = nodes[nid]
            if px < minx - pad or px > maxx + pad or py < miny - pad or py > maxy + pad:
                continue
            cross = abs(dx * (py - y1) - dy * (px - x1))
            if cross <= 1.0e-9 * lx:
                t = ((px - x1) * dx + (py - y1) * dy) / l2
                if 1.0e-4 < t < 1.0 - 1.0e-4:
                    if (
                        edge_on_zero_thickness_slit
                        and abs(py - slit_y) <= 2.0e-3
                        and px <= slit_a0 + 1.0e-4
                        and not (node_elems[nid] & edge_end_elems)
                    ):
                        continue
                    tjunc += 1
    if tjunc > 0:
        raise ValueError(f"Conforming check: {tjunc} T-junction vertices on degree-1 edges")

    # Classify degree-1 edges off outer boundary / slit / holes -> any leftover deg-1 interior edge is a crack/crack-hole
    interior_unexpected = 0
    circs = circles or []
    for ea, eb in deg1_edges:
        x1, y1 = nodes[ea]; x2, y2 = nodes[eb]
        on_outer = (
            (abs(x1 - xmin) < 1e-6 and abs(x2 - xmin) < 1e-6)
            or (abs(x1 - xmax) < 1e-6 and abs(x2 - xmax) < 1e-6)
            or (abs(y1 - ymin) < 1e-6 and abs(y2 - ymin) < 1e-6)
            or (abs(y1 - ymax) < 1e-6 and abs(y2 - ymax) < 1e-6)
        )
        half_t = 0.5 * float(slit_thickness)
        on_slit_flank = (
            abs(y1 - slit_y) <= half_t + 2.0e-3
            and abs(y2 - slit_y) <= half_t + 2.0e-3
            and max(x1, x2) <= slit_a0 + 1.0e-4
        )
        on_slit_end = (
            half_t > 0.0
            and abs(x1 - slit_a0) <= 2.0e-3
            and abs(x2 - slit_a0) <= 2.0e-3
            and min(y1, y2) >= slit_y - half_t - 2.0e-3
            and max(y1, y2) <= slit_y + half_t + 2.0e-3
        )
        on_slit = on_slit_flank or on_slit_end
        on_hole = any(
            abs(math.hypot(x1 - c["cx"], y1 - c["cy"]) - c["r"]) < 2.5e-4
            and abs(math.hypot(x2 - c["cx"], y2 - c["cy"]) - c["r"]) < 2.5e-4
            for c in circs
        )
        if not (on_outer or on_slit or on_hole):
            interior_unexpected += 1
    if interior_unexpected > 0:
        raise ValueError(f"Conforming check: {interior_unexpected} unexpected interior deg-1 edges")

    return {
        "conforming_q4_t3": True,
        "hanging_ties": 0,
        "t_junctions": 0,
        "unexpected_interior_deg1": 0,
        "min_q4_jacobian": min_q4_jac if quads else None,
        "min_t3_area": min_t3_area if tris else None,
        "n_nodes": len(nodes),
        "n_quads": len(quads),
        "n_tris": len(tris),
    }


def refine_multilevel_red_green_from_base(
    base_nodes: Dict[int, Tuple[float, float]],
    base_quads: Dict[int, List[int]],
    base_tris: Dict[int, List[int]],
    *,
    bottom_nids: Iterable[int],
    top_nids: Iterable[int],
    pin_nids: Iterable[int],
    marked_eids_by_level: List[Set[int]] = (),
    level_predicates: Optional[List[Callable[[float, float], bool]]] = None,
    slit_y: float = 0.50,
    slit_a0: float = 0.50,
    plate_bounds: Tuple[float, float, float, float] = (0.0, 1.0, 0.0, 1.0),
    slit_thickness: float = 0.0,
    hole_interior_tol_mm: float = 1.0e-7,
) -> Dict[str, Any]:
    """Perform multi-level Red-Green conforming refinement starting from conforming M0.

    Supports either:
    - level_predicates=[pred_lvl0_to_1, pred_lvl1_to_2, ...]: predicates (cx, cy) -> bool evaluated on active
      elements at level l (or explicit marked_eids_by_level[0] for level 0->1 plus predicates for higher levels).
    Enforces 2:1 balance, >=2 split-edge Red promotion across levels, and circular arc snap-back on
    every hole edge BEFORE building green closure triangles.
    """
    circles_m0 = hsm.detect_circular_hole_boundaries(
        base_nodes, base_quads, base_tris, plate_bounds=plate_bounds, slit_y=slit_y, slit_a0=slit_a0
    )
    hole_edge_circle: Dict[Tuple[int, int], Dict[str, Any]] = {}
    base_ec: Dict[Tuple[int, int], int] = defaultdict(int)
    for conn in list(base_quads.values()) + list(base_tris.values()):
        k = len(conn)
        for i in range(k):
            base_ec[_ek(conn[i], conn[(i + 1) % k])] += 1
    bn_map: Dict[int, Dict[str, Any]] = {}
    for c in circles_m0:
        for bn in c["boundary_nids"]:
            bn_map[bn] = c
    for (ea, eb), cnt in base_ec.items():
        if cnt == 1 and ea in bn_map and eb in bn_map and bn_map[ea] is bn_map[eb]:
            hole_edge_circle[_ek(ea, eb)] = bn_map[ea]

    nodes: Dict[int, Tuple[float, float]] = {int(k): (float(v[0]), float(v[1])) for k, v in base_nodes.items()}
    r_top: Set[int] = set(int(x) for x in top_nids)
    r_bot: Set[int] = set(int(x) for x in bottom_nids)
    r_pin: Set[int] = set(int(x) for x in pin_nids)

    active_quads: Dict[int, List[int]] = {int(e): list(c) for e, c in base_quads.items()}
    active_tris: Dict[int, List[int]] = {int(e): list(c) for e, c in base_tris.items()}
    levels: Dict[int, int] = {e: 0 for e in list(active_quads) + list(active_tris)}
    next_nid = max(nodes) + 1
    next_eid = max(levels) + 1

    # Edge -> midpoint (for currently split edges) and edge -> circle propagation
    edge_mid: Dict[Tuple[int, int], int] = {}

    def _split_edge_midpoint(a: int, b: int) -> int:
        nonlocal next_nid
        ek = _ek(a, b)
        if ek in edge_mid:
            return edge_mid[ek]
        nid = next_nid
        next_nid += 1
        xa, ya = nodes[a]
        xb, yb = nodes[b]
        mx, my = 0.5 * (xa + xb), 0.5 * (ya + yb)
        if ek in hole_edge_circle:
            c = hole_edge_circle[ek]
            dx, dy = mx - c["cx"], my - c["cy"]
            dist = math.hypot(dx, dy)
            if dist > 1e-12:
                mx = c["cx"] + c["r"] * (dx / dist)
                my = c["cy"] + c["r"] * (dy / dist)
            # Child sub-edges remain on the same circular hole arc
            hole_edge_circle[_ek(a, nid)] = c
            hole_edge_circle[_ek(b, nid)] = c
        nodes[nid] = (mx, my)
        if a in r_top and b in r_top:
            r_top.add(nid)
        if a in r_bot and b in r_bot:
            r_bot.add(nid)
        edge_mid[ek] = nid
        return nid

    def _active_all() -> Dict[int, List[int]]:
        d = dict(active_quads)
        d.update(active_tris)
        return d

    def _split_one_elem_red(eid: int) -> List[int]:
        nonlocal next_eid, next_nid
        lvl = levels.pop(eid)
        children: List[int] = []
        if eid in active_quads:
            n0, n1, n2, n3 = active_quads.pop(eid)
            m01 = _split_edge_midpoint(n0, n1)
            m12 = _split_edge_midpoint(n1, n2)
            m23 = _split_edge_midpoint(n2, n3)
            m30 = _split_edge_midpoint(n3, n0)
            mc = next_nid
            next_nid += 1
            nodes[mc] = (
                0.25 * (nodes[n0][0] + nodes[n1][0] + nodes[n2][0] + nodes[n3][0]),
                0.25 * (nodes[n0][1] + nodes[n1][1] + nodes[n2][1] + nodes[n3][1]),
            )
            for cconn in (
                [n0, m01, mc, m30],
                [m01, n1, m12, mc],
                [mc, m12, n2, m23],
                [m30, mc, m23, n3],
            ):
                cid = next_eid
                next_eid += 1
                active_quads[cid] = cconn
                levels[cid] = lvl + 1
                children.append(cid)
        else:
            n0, n1, n2 = active_tris.pop(eid)
            m01 = _split_edge_midpoint(n0, n1)
            m12 = _split_edge_midpoint(n1, n2)
            m20 = _split_edge_midpoint(n2, n0)
            for cconn in (
                [n0, m01, m20],
                [m01, n1, m12],
                [m20, m12, n2],
                [m01, m12, m20],
            ):
                cid = next_eid
                next_eid += 1
                active_tris[cid] = cconn
                levels[cid] = lvl + 1
                children.append(cid)
        return children

    def _run_red_pass(initial_mark: Set[int], max_lvl: int) -> None:
        # Maintain invariant across active elements:
        # 1) No unsplit edge can hold nested split (2:1 level constraint): before splitting an element e
        #    at level L along edge (a,b) whose midpoint m_ab DOES NOT exist yet only if a coarse neighbor exists;
        #    if (a,b) is ALREADY split only by a coarser neighbor? No, a coarse neighbor at level L-1 shares edge (A,B)
        #    where a or b is mid(A,B)! So find any unsplit active element whose edge (A,B) has midpoint a or b -> split it first!
        # Let's build edge->elem map and parent-edge check cleanly:
        # An element e at level L CANNOT split edge (u, v) if either u or v is an edge midpoint of an edge (A, B) belonging
        # to a still-active coarser element (level L-1)! We must split that coarse element FIRST!
        mid_to_parent_edge: Dict[int, Tuple[int, int]] = {m: ek for ek, m in edge_mid.items()}

        pending: Set[int] = {e for e in initial_mark if e in levels and levels[e] < max_lvl}
        while pending:
            # First split coarsest level pending elements (guarantees 2:1!)
            min_l = min(levels[e] for e in pending)
            batch = sorted(e for e in pending if levels[e] == min_l)
            pending.difference_update(batch)

            all_e = _active_all()
            edge_elems: Dict[Tuple[int, int], List[int]] = defaultdict(list)
            for ae, conn in all_e.items():
                k = len(conn)
                for i in range(k):
                    edge_elems[_ek(conn[i], conn[(i + 1) % k])].append(ae)

            # Check if any batch element touches an active coarser neighbor sharing a parent edge
            blocked = False
            mid_to_parent_edge = {m: ek for ek, m in edge_mid.items()}
            for e in batch:
                if e not in levels:
                    continue
                conn = all_e[e]
                for i in range(len(conn)):
                    u, v = conn[i], conn[(i + 1) % len(conn)]
                    for endp in (u, v):
                        if endp in mid_to_parent_edge:
                            pek = mid_to_parent_edge[endp]
                            for nb in edge_elems.get(pek, []):
                                if nb != e and levels.get(nb, 999) < levels[e]:
                                    pending.add(nb)
                                    pending.add(e)
                                    blocked = True
            if blocked:
                continue

            for e in batch:
                if e in levels and levels[e] < max_lvl:
                    _split_one_elem_red(e)

            # Red-Green >= 2 rule: ANY remaining active element that has >= 2 split edges MUST be split RED!
            all_e2 = _active_all()
            for ae, conn in all_e2.items():
                k = len(conn)
                split_cnt = sum(1 for i in range(k) if _ek(conn[i], conn[(i + 1) % k]) in edge_mid)
                if split_cnt >= 2:
                    pending.add(ae)

    n_passes = max(len(marked_eids_by_level), len(level_predicates or []))
    for l_idx in range(n_passes):
        seeds: Set[int] = set()
        if l_idx < len(marked_eids_by_level):
            seeds.update(int(e) for e in marked_eids_by_level[l_idx])
        if level_predicates and l_idx < len(level_predicates) and level_predicates[l_idx] is not None:
            pred = level_predicates[l_idx]
            for eid, conn in _active_all().items():
                if levels[eid] == l_idx:
                    cx = sum(nodes[n][0] for n in conn) / len(conn)
                    cy = sum(nodes[n][1] for n in conn) / len(conn)
                    if pred(cx, cy):
                        seeds.add(eid)
        _run_red_pass(seeds, max_lvl=l_idx + 1)

    # Final Red-Green check & Green T3 closure on 1-hanging-edge elements
    final_quads: Dict[int, List[int]] = {}
    final_tris: Dict[int, List[int]] = {}
    green_q4_count = 0
    green_t3_count = 0
    out_eid = 1

    for eid in sorted(active_quads):
        conn = active_quads[eid]
        split_edges = [i for i in range(4) if _ek(conn[i], conn[(i + 1) % 4]) in edge_mid]
        if len(split_edges) == 0:
            final_quads[out_eid] = list(conn)
            out_eid += 1
        elif len(split_edges) == 1:
            s = split_edges[0]
            rot = conn[s:] + conn[:s]
            n0, n1, n2, n3 = rot
            m = edge_mid[_ek(n0, n1)]
            # 3 CCW green T3s filling [n0, n1, n2, n3] with split edge (n0, n1)
            for tri_conn in ([n0, m, n3], [m, n2, n3], [m, n1, n2]):
                assert _signed_area([nodes[n] for n in tri_conn]) > 0.0, f"Bad green Q4->T3 {tri_conn}"
                final_tris[out_eid] = tri_conn
                out_eid += 1
            green_q4_count += 1
        else:
            raise RuntimeError(f"Unexpected Q4 {eid} with {len(split_edges)} split edges after RED closure")

    for eid in sorted(active_tris):
        conn = active_tris[eid]
        split_edges = [i for i in range(3) if _ek(conn[i], conn[(i + 1) % 3]) in edge_mid]
        if len(split_edges) == 0:
            final_tris[out_eid] = list(conn)
            out_eid += 1
        elif len(split_edges) == 1:
            s = split_edges[0]
            rot = conn[s:] + conn[:s]
            n0, n1, n2 = rot
            m = edge_mid[_ek(n0, n1)]
            for tri_conn in ([n0, m, n2], [m, n1, n2]):
                assert _signed_area([nodes[n] for n in tri_conn]) > 0.0, f"Bad green T3->T3 {tri_conn}"
                final_tris[out_eid] = tri_conn
                out_eid += 1
            green_t3_count += 1
        else:
            raise RuntimeError(f"Unexpected T3 {eid} with {len(split_edges)} split edges after RED closure")

    # Compact contiguous node re-numbering 1..nn (safety guard for Abaqus / A6OBSTACLE)
    used_nids = sorted({n for c in list(final_quads.values()) + list(final_tris.values()) for n in c})
    if used_nids != list(range(1, len(used_nids) + 1)):
        nmap = {old: idx + 1 for idx, old in enumerate(used_nids)}
        nodes = {nmap[old]: nodes[old] for old in used_nids}
        final_quads = {eid: [nmap[n] for n in c] for eid, c in final_quads.items()}
        final_tris = {eid: [nmap[n] for n in c] for eid, c in final_tris.items()}
        r_top = {nmap[n] for n in r_top if n in nmap}
        r_bot = {nmap[n] for n in r_bot if n in nmap}
        r_pin = {nmap[n] for n in r_pin if n in nmap}

    # Constrained repair of distorted interior elements before verification.
    repair_info = repair_distorted_elements(
        nodes, final_quads, final_tris, circles=circles_m0, slit_y=slit_y, slit_a0=slit_a0,
        top_nids=r_top, bottom_nids=r_bot, pin_nids=r_pin, plate_bounds=plate_bounds,
    )

    # Verify strict conformity + intact hole interiors
    conf_cert = verify_mesh_strictly_conforming(
        nodes, final_quads, final_tris, plate_bounds=plate_bounds, slit_y=slit_y, slit_a0=slit_a0,
        slit_thickness=slit_thickness, circles=circles_m0
    )
    hole_checks = []
    for c in circles_m0:
        min_r = min(math.hypot(nodes[n][0] - c["cx"], nodes[n][1] - c["cy"]) for n in nodes)
        hole_checks.append({
            "cx": c["cx"], "cy": c["cy"], "r": c["r"],
            "min_node_radius_mm": min_r,
            "hole_interior_untouched": min_r >= c["r"] - float(hole_interior_tol_mm),
        })
        if not hole_checks[-1]["hole_interior_untouched"]:
            raise ValueError(f"Hole interior violated after green closure: min_r={min_r:.8f} < {c['r']:.6f}")

    return {
        "nodes": nodes,
        "quads": final_quads,
        "tris": final_tris,
        "top_nids": r_top,
        "bottom_nids": r_bot,
        "pin_nids": r_pin,
        "hanging_ties": [],
        "elem_levels": {},  # Mixed green-closed conforming mesh; subsequent cycles re-mark from M0 predicates!
        "parent_map": {},
        "conformity": conf_cert,
        "green_q4_split_count": green_q4_count,
        "green_t3_split_count": green_t3_count,
        "hole_checks": hole_checks,
        "distorted_repair": repair_info,
        "max_level_reached": max(levels.values()) if levels else 0,
    }


def transfer_donor_state_to_conforming_mesh(
    donor: aic.CommittedState,
    ref_out: Dict[str, Any],
    *,
    slit_y: float = 0.50,
    slit_a0: float = 0.50,
    energy_consistent_h_projection: bool = False,
    l0_mm: Optional[float] = None,
    max_preserving: bool = False,
) -> Tuple[aic.CommittedState, Dict[str, Any]]:
    """Interpolate (u, d, d_lb) onto a conforming Q4+T3 receiver mesh and apply GAP-TG-06 + POS_M lift.

    If energy_consistent_h_projection is True, the baseline POS_M-lift history is replaced by the
    Priority-5 constrained adjoint-KKT H projection (experimental, off by default).
    """
    import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402

    r_nodes = ref_out["nodes"]
    r_quads = ref_out["quads"]
    r_tris = ref_out["tris"]
    u_init, d_init, lb_init = pilot._interpolate_nodal_state_nonmatching(
        donor.mesh,
        r_nodes,
        r_quads,
        r_tris,
        donor.u_disp,
        donor.d_node,
        donor.d_lb,
        slit_y=slit_y,
        slit_a0=slit_a0,
        max_preserving=max_preserving,
    )
    donor_dict = itd2._mesh_to_transfer_dict(donor.mesh)

    r_mesh = aic.MeshModel(
        nodes=r_nodes,
        quads=r_quads,
        tris=r_tris,
        n_top=set(ref_out["top_nids"]),
        n_bottom=set(ref_out["bottom_nids"]),
        n_pin=set(ref_out["pin_nids"]),
        elem_levels={},
        parent_map={},
        hanging_ties=[],
        slit_y=slit_y,
        slit_a0=slit_a0,
    )
    tr_mech = cand.transfer_and_project_receiver_state(
        donor_mesh=donor_dict,
        donor_history_dict=donor.gp_h,
        receiver_mesh=itd2._mesh_to_transfer_dict(r_mesh),
        receiver_u_nodal=u_init,
        receiver_d_nodal=d_init,
        limiter_mode="convex_clamp",
        slit_y=slit_y,
        slit_a0=slit_a0,
        bin_size=0.01,
        E_GPa=osh.E_GPA,
        nu=osh.NU,
        Gc=osh.GC,
        l0=(osh.L0 if l0_mm is None else float(l0_mm)),
        k_res=osh.K_RES,
        max_preserving=max_preserving,
    )
    d_init = {int(n): float(v) for n, v in d_init.items()}
    lb_init = {int(n): max(float(v), d_init.get(int(n), 0.0)) for n, v in lb_init.items()}
    if max_preserving:
        tr_mech = dict(tr_mech)
        tr_mech["transfer_max_preserving"] = True

    tr = aic.CommittedState(
        ext_step=donor.ext_step,
        remesh_cycle=donor.remesh_cycle + 1,
        u_ext_mm=donor.u_ext_mm,
        u_disp=u_init,
        d_node=d_init,
        d_elem={
            eid: sum(d_init[n] for n in (r_quads.get(eid) or r_tris[eid])) / (4.0 if eid in r_quads else 3.0)
            for eid in list(r_quads) + list(r_tris)
        },
        gp_h=dict(tr_mech["consistent_history_dict"]),
        d_lb=lb_init,
        d_ub={nid: 1.0 for nid in r_nodes},
        rf2_kN=donor.rf2_kN,
        rf2_top_kN=donor.rf2_top_kN,
        rf2_bot_kN=donor.rf2_bot_kN,
        e_elastic_kNmm=donor.e_elastic_kNmm,
        e_fracture_kNmm=donor.e_fracture_kNmm,
        mesh=r_mesh,
        cumulative_internal_incs=donor.cumulative_internal_incs,
        cumulative_internal_iters=donor.cumulative_internal_iters,
        cumulative_internal_cutbacks=donor.cumulative_internal_cutbacks,
    )
    if energy_consistent_h_projection:
        import energy_consistent_h_projection as echp  # noqa: E402

        gp_h_opt, info = echp.project_energy_consistent_gp_h(donor, tr, tr_mech)
        tr.gp_h = dict(gp_h_opt)
        tr_mech = dict(tr_mech)
        tr_mech["consistent_history_dict"] = dict(gp_h_opt)
        tr_mech["energy_consistent_h_projection_info"] = info
    return tr, tr_mech
