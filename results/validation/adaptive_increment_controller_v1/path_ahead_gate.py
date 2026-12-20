#!/usr/bin/env python3
"""CASE2_PATHAHEAD_RERUN_V1 path-ahead hard gate and causal marking rule (Case 2).

Definitions (approved HND-C22R-ADAPTINC-C2PA-DESIGN-20261219-035 Q1-Q5):
  - Refined zone: elements with h_mean <= h_gate = (l0/2) = 0.00375 mm.
  - Lookahead: isotropic ball of radius 4*l0 = 0.030 mm around the leading crack tip.
  - Boundary margin: tip-to-nearest coarse-element-boundary distance must stay > 2*l0 = 0.015 mm.
  - Hard gate triggers when tip within 2*l0 of the refined-zone (coarse) boundary OR any
    intact element (d_elem < 0.45) in the 4*l0 lookahead has h_mean > l0/2.
  - Refinement target is h_target = (l0/2)/1.25 = 0.0030 mm (1.25x safety factor below the gate).
  - BC-collar guard excludes elements within 10 node rings of Dirichlet BC nodes.
  - Hole-annulus extension: when tip is within 4*l0 of the circular hole rim, the entire
    hole annulus within 4*l0 of the circle is part of the required refined zone; the
    causal marking band carries the same +2*l0 boundary hand-off margin as the tip ball
    (4*l0 + 2*l0 = 6*l0), so green-closure transition elements cannot leak into the
    4*l0 gate band.
All rules use only the current causal state (no future frames, no seeded future crack path).
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

L0_MM = 0.0075
H_GATE_RATIO = 0.50
H_TARGET_RATIO = 0.40
LOOKAHEAD_L0 = 4.0
BOUNDARY_L0 = 2.0
D_FRONT = 0.20
D_MAX_INTACT = 0.45
D_TIP = 0.50
D_DAMAGE_MARK = 0.20
EXCLUDE_BC_RINGS = 10
HOLE_CX, HOLE_CY, HOLE_R = 0.65, 0.65, 0.10
NOTCH_TIP = (0.50, 0.50)


def element_geometry(
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
) -> Dict[int, Dict[str, Any]]:
    geo: Dict[int, Dict[str, Any]] = {}
    for eid, conn in quads.items():
        pts = [nodes[int(n)] for n in conn]
        k = len(pts)
        cx = sum(p[0] for p in pts) / k
        cy = sum(p[1] for p in pts) / k
        edges = [math.hypot(pts[(i + 1) % k][0] - pts[i][0], pts[(i + 1) % k][1] - pts[i][1]) for i in range(k)]
        geo[int(eid)] = {
            "cx": cx, "cy": cy, "h_mean": sum(edges) / k, "h_max": max(edges),
            "kind": 4, "conn": [int(n) for n in conn], "pts": pts,
        }
    for eid, conn in tris.items():
        pts = [nodes[int(n)] for n in conn]
        k = len(pts)
        cx = sum(p[0] for p in pts) / k
        cy = sum(p[1] for p in pts) / k
        edges = [math.hypot(pts[(i + 1) % k][0] - pts[i][0], pts[(i + 1) % k][1] - pts[i][1]) for i in range(k)]
        geo[int(eid)] = {
            "cx": cx, "cy": cy, "h_mean": sum(edges) / k, "h_max": max(edges),
            "kind": 3, "conn": [int(n) for n in conn], "pts": pts,
        }
    return geo


def dist_point_segment(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 <= 1e-24:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def dist_point_to_poly_edges(px: float, py: float, pts: List[Tuple[float, float]]) -> float:
    k = len(pts)
    return min(
        dist_point_segment(px, py, pts[i][0], pts[i][1], pts[(i + 1) % k][0], pts[(i + 1) % k][1])
        for i in range(k)
    )


def bc_collar_elements(
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
    bc_nodes: Optional[Set[int]],
    rings: int,
) -> Set[int]:
    if rings <= 0 or not bc_nodes:
        return set()
    n2e: Dict[int, List[int]] = defaultdict(list)
    all_e: Dict[int, List[int]] = {}
    all_e.update({int(k): [int(x) for x in v] for k, v in quads.items()})
    all_e.update({int(k): [int(x) for x in v] for k, v in tris.items()})
    for eid, conn in all_e.items():
        for n in conn:
            n2e[int(n)].append(eid)
    excl_nodes: Set[int] = {int(n) for n in bc_nodes}
    excl_elems: Set[int] = set()
    for _ in range(int(rings)):
        new_e: Set[int] = set()
        for n in excl_nodes:
            new_e.update(n2e.get(int(n), ()))
        excl_elems |= new_e
        for e in new_e:
            excl_nodes.update(int(x) for x in all_e[e])
    return excl_elems


def locate_tip(
    nodes: Dict[int, Tuple[float, float]],
    d_node: Dict[int, float],
    *,
    d_thr: float = D_TIP,
    anchor: Tuple[float, float] = NOTCH_TIP,
    hole: Tuple[float, float, float] = (HOLE_CX, HOLE_CY, HOLE_R),
) -> Dict[str, Any]:
    cand = [int(n) for n, d in d_node.items() if float(d) >= d_thr]
    source = f"d>={d_thr:.2f}"
    if not cand:
        n_max = max(d_node, key=lambda n: float(d_node[n]))
        cand = [int(n_max)]
        source = f"max_d_fallback(d={float(d_node[n_max]):.4f})"
    lead = max(cand, key=lambda n: (math.hypot(nodes[n][0] - anchor[0], nodes[n][1] - anchor[1]), float(d_node[n])))
    closest = min(cand, key=lambda n: math.hypot(nodes[n][0] - hole[0], nodes[n][1] - hole[1]))
    return {
        "leading_tip_node": int(lead),
        "leading_tip_xy": [float(nodes[lead][0]), float(nodes[lead][1])],
        "leading_tip_d": float(d_node[lead]),
        "closest_hole_tip_node": int(closest),
        "closest_hole_tip_xy": [float(nodes[closest][0]), float(nodes[closest][1])],
        "n_nodes_ge_thr": len(cand),
        "tip_source": source,
    }


def evaluate_path_ahead_gate(
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
    d_node: Dict[int, float],
    *,
    d_elem: Optional[Dict[int, float]] = None,
    l0_mm: float = L0_MM,
    bc_nodes: Optional[Set[int]] = None,
    exclude_bc_rings: int = EXCLUDE_BC_RINGS,
    h_gate_ratio: float = H_GATE_RATIO,
    lookahead_l0: float = LOOKAHEAD_L0,
    boundary_l0: float = BOUNDARY_L0,
    d_front: float = D_FRONT,
    d_max_intact: float = D_MAX_INTACT,
    d_tip: float = D_TIP,
    hole: Optional[Tuple[float, float, float]] = (HOLE_CX, HOLE_CY, HOLE_R),
    tip_xy: Optional[Tuple[float, float]] = None,
) -> Dict[str, Any]:
    geo = element_geometry(nodes, quads, tris)
    h_gate = float(h_gate_ratio) * float(l0_mm)
    lookahead_mm = float(lookahead_l0) * float(l0_mm)
    boundary_mm = float(boundary_l0) * float(l0_mm)
    bc_excl = bc_collar_elements(nodes, quads, tris, bc_nodes, exclude_bc_rings)

    if d_elem is None:
        d_elem = {}
        for eid, g in geo.items():
            conn = g["conn"]
            d_elem[eid] = sum(float(d_node[n]) for n in conn) / len(conn)

    if tip_xy is None:
        tip = locate_tip(nodes, d_node, d_thr=d_tip, hole=(hole if hole else (HOLE_CX, HOLE_CY, HOLE_R)))
        tipx, tipy = tip["leading_tip_xy"]
        tip_node = tip["leading_tip_node"]
        tip_source = tip["tip_source"]
    else:
        tipx, tipy = float(tip_xy[0]), float(tip_xy[1])
        tip = locate_tip(nodes, d_node, d_thr=d_tip, hole=(hole if hole else (HOLE_CX, HOLE_CY, HOLE_R)))
        tip_node = tip["leading_tip_node"]
        tip_source = "caller_supplied_tip_xy"

    coarse_eids: List[int] = []
    refined_count = 0
    for eid, g in geo.items():
        if eid in bc_excl:
            continue
        if g["h_mean"] > h_gate + 1e-12:
            coarse_eids.append(eid)
        else:
            refined_count += 1

    dist_edge = float("inf")
    dist_cent = float("inf")
    nearest_coarse_eid = None
    for eid in coarse_eids:
        g = geo[eid]
        de = dist_point_to_poly_edges(tipx, tipy, g["pts"])
        if de < dist_edge:
            dist_edge = de
            nearest_coarse_eid = eid
        dc = math.hypot(g["cx"] - tipx, g["cy"] - tipy)
        if dc < dist_cent:
            dist_cent = dc

    boundary_trigger = bool(dist_edge <= boundary_mm + 1e-12)

    lookahead_intact: List[int] = []
    lookahead_coarse_intact: List[int] = []
    lookahead_all_count = 0
    max_h_over_l0_la_intact = 0.0
    max_h_over_l0_la_all = 0.0
    for eid, g in geo.items():
        if eid in bc_excl:
            continue
        dc = math.hypot(g["cx"] - tipx, g["cy"] - tipy)
        if dc <= lookahead_mm + 1e-12:
            lookahead_all_count += 1
            max_h_over_l0_la_all = max(max_h_over_l0_la_all, g["h_mean"] / l0_mm)
            if float(d_elem.get(eid, 0.0)) < d_max_intact:
                lookahead_intact.append(eid)
                max_h_over_l0_la_intact = max(max_h_over_l0_la_intact, g["h_mean"] / l0_mm)
                if g["h_mean"] > h_gate + 1e-12:
                    lookahead_coarse_intact.append(eid)
    lookahead_h_trigger = len(lookahead_coarse_intact) > 0

    annulus_active = False
    annulus_coarse: List[int] = []
    annulus_max_h_over_l0 = 0.0
    tip_to_hole_rim_mm: Optional[float] = None
    if hole is not None:
        hcx, hcy, hr = hole
        tip_to_hole_rim_mm = math.hypot(tipx - hcx, tipy - hcy) - hr
        annulus_active = bool(tip_to_hole_rim_mm <= lookahead_mm + 1e-12)
        if annulus_active:
            for eid, g in geo.items():
                if eid in bc_excl:
                    continue
                r_cent = math.hypot(g["cx"] - hcx, g["cy"] - hcy)
                if abs(r_cent - hr) <= lookahead_mm + 1e-12:
                    annulus_max_h_over_l0 = max(annulus_max_h_over_l0, g["h_mean"] / l0_mm)
                    if g["h_mean"] > h_gate + 1e-12:
                        annulus_coarse.append(eid)
    annulus_trigger = len(annulus_coarse) > 0

    front_eids = [eid for eid in geo if float(d_elem.get(eid, 0.0)) >= d_front]
    front_coarse_intact: Set[int] = set()
    if front_eids:
        cell = max(lookahead_mm + 1e-11, 1e-12)
        fgrid: Dict[Tuple[int, int], List[Tuple[float, float]]] = defaultdict(list)
        for fe in front_eids:
            fg = geo[fe]
            fx, fy = fg["cx"], fg["cy"]
            fgrid[(int(math.floor(fx / cell)), int(math.floor(fy / cell)))].append((fx, fy))
        r_lim = lookahead_mm + 1e-12
        for eid in coarse_eids:
            if float(d_elem.get(eid, 0.0)) >= d_max_intact:
                continue
            g = geo[eid]
            gx, gy = g["cx"], g["cy"]
            ix, iy = int(math.floor(gx / cell)), int(math.floor(gy / cell))
            found = False
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    bucket = fgrid.get((ix + dx, iy + dy))
                    if not bucket:
                        continue
                    for fx, fy in bucket:
                        if math.hypot(gx - fx, gy - fy) <= r_lim:
                            front_coarse_intact.add(eid)
                            found = True
                            break
                    if found:
                        break
                if found:
                    break

    return {
        "trigger": bool(boundary_trigger or lookahead_h_trigger or annulus_trigger),
        "boundary_trigger": boundary_trigger,
        "lookahead_h_trigger": lookahead_h_trigger,
        "annulus_trigger": annulus_trigger,
        "l0_mm": float(l0_mm),
        "h_gate_mm": round(h_gate, 7),
        "h_gate_over_l0": float(h_gate_ratio),
        "lookahead_mm": round(lookahead_mm, 7),
        "boundary_mm": round(boundary_mm, 7),
        "tip_xy": [round(tipx, 7), round(tipy, 7)],
        "tip_node": int(tip_node),
        "tip_source": tip_source,
        "tip_max_d": float(max(float(v) for v in d_node.values())),
        "tip_to_coarse_edge_mm": None if dist_edge == float("inf") else round(dist_edge, 7),
        "tip_to_coarse_centroid_mm": None if dist_cent == float("inf") else round(dist_cent, 7),
        "nearest_coarse_eid": nearest_coarse_eid,
        "tip_to_hole_rim_mm": None if tip_to_hole_rim_mm is None else round(tip_to_hole_rim_mm, 7),
        "refined_zone_elem_count": int(refined_count),
        "coarse_elem_count": int(len(coarse_eids)),
        "bc_collar_elems_excluded": int(len(bc_excl)),
        "lookahead_ball_elem_count": int(lookahead_all_count),
        "lookahead_intact_elem_count": int(len(lookahead_intact)),
        "lookahead_coarse_intact_count": int(len(lookahead_coarse_intact)),
        "lookahead_coarse_intact_eids": sorted(int(e) for e in lookahead_coarse_intact),
        "max_h_over_l0_lookahead_intact": round(max_h_over_l0_la_intact, 5),
        "max_h_over_l0_lookahead_all": round(max_h_over_l0_la_all, 5),
        "active_front_elem_count": int(len(front_eids)),
        "front_coarse_intact_count": int(len(front_coarse_intact)),
        "annulus_active": annulus_active,
        "annulus_coarse_count": int(len(annulus_coarse)),
        "annulus_coarse_eids": sorted(int(e) for e in annulus_coarse),
        "max_h_over_l0_annulus": round(annulus_max_h_over_l0, 5),
    }


def select_refinement_marking(
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
    d_elem: Dict[int, float],
    *,
    tip_xy: Tuple[float, float],
    l0_mm: float = L0_MM,
    h_target_ratio: float = H_TARGET_RATIO,
    bc_nodes: Optional[Set[int]] = None,
    exclude_bc_rings: int = EXCLUDE_BC_RINGS,
    lookahead_l0: float = LOOKAHEAD_L0,
    mark_radius_l0: Optional[float] = None,
    hole: Optional[Tuple[float, float, float]] = (HOLE_CX, HOLE_CY, HOLE_R),
    d_damage_mark: float = D_DAMAGE_MARK,
    d_max_intact: float = D_MAX_INTACT,
    zz_err: Optional[Dict[int, float]] = None,
    zz_top_frac: float = 0.02,
    apply_damage_envelope: bool = True,
    apply_zz: bool = False,
) -> Dict[str, Any]:
    geo = element_geometry(nodes, quads, tris)
    h_target = float(h_target_ratio) * float(l0_mm)
    lookahead_mm = float(lookahead_l0) * float(l0_mm)
    mark_mm = float(mark_radius_l0 if mark_radius_l0 is not None else (float(lookahead_l0) + BOUNDARY_L0)) * float(l0_mm)
    annulus_mark_mm = lookahead_mm + float(BOUNDARY_L0) * float(l0_mm)
    bc_excl = bc_collar_elements(nodes, quads, tris, bc_nodes, exclude_bc_rings)
    tipx, tipy = float(tip_xy[0]), float(tip_xy[1])

    lookahead_mark: Set[int] = set()
    damage_mark: Set[int] = set()
    annulus_mark: Set[int] = set()
    annulus_active = False
    tip_to_rim = None
    if hole is not None:
        hcx, hcy, hr = hole
        tip_to_rim = math.hypot(tipx - hcx, tipy - hcy) - hr
        annulus_active = bool(tip_to_rim <= lookahead_mm + 1e-12)

    for eid, g in geo.items():
        if eid in bc_excl:
            continue
        if g["h_mean"] <= h_target + 1e-12:
            continue
        dc = min(math.hypot(pt[0] - tipx, pt[1] - tipy) for pt in g["pts"])
        if dc <= mark_mm + 1e-12:
            lookahead_mark.add(eid)
        if apply_damage_envelope and float(d_elem.get(eid, 0.0)) >= float(d_damage_mark):
            damage_mark.add(eid)
        if annulus_active and hole is not None:
            r_cent = math.hypot(g["cx"] - hole[0], g["cy"] - hole[1])
            if abs(r_cent - hole[2]) <= annulus_mark_mm + 1e-12:
                annulus_mark.add(eid)

    zz_mark: Set[int] = set()
    if apply_zz and zz_err and zz_top_frac > 0.0:
        k = max(20, int(round(float(zz_top_frac) * len(zz_err))))
        ranked = sorted(zz_err, key=lambda e: float(zz_err[e]), reverse=True)[:k]
        for e in ranked:
            eid = int(e)
            if eid in bc_excl or eid not in geo:
                continue
            if float(d_elem.get(eid, 0.0)) >= d_max_intact:
                continue
            if geo[eid]["h_mean"] <= h_target + 1e-12:
                continue
            if eid in lookahead_mark or eid in damage_mark or eid in annulus_mark:
                continue
            zz_mark.add(eid)

    return {
        "h_target_mm": round(h_target, 7),
        "mark_radius_mm": round(mark_mm, 7),
        "annulus_mark_band_mm": round(annulus_mark_mm, 7),
        "lookahead_mark_eids": sorted(lookahead_mark),
        "damage_mark_eids": sorted(damage_mark),
        "annulus_mark_eids": sorted(annulus_mark),
        "zz_mark_eids": sorted(zz_mark),
        "annulus_active": annulus_active,
        "tip_to_hole_rim_mm": None if tip_to_rim is None else round(tip_to_rim, 7),
        "bc_collar_elems_excluded": int(len(bc_excl)),
        "target_required_eids": sorted(lookahead_mark | damage_mark | annulus_mark),
        "one_level_eids": sorted(zz_mark),
    }
