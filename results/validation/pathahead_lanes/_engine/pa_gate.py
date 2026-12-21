#!/usr/bin/env python3
"""Generalized path-ahead hard gate and causal marking (Cases 1/2/4 lanes).

Baseline semantics are IDENTICAL to the reviewed Case-2 path-ahead gate:
  - Refined zone: h_mean <= h_gate = l0/2.
  - Lookahead ball radius 4*l0 around the damage-derived leading tip.
  - Boundary margin: tip-to-coarse-edge > 2*l0.
  - Hard gate: tip within 2*l0 of coarse boundary OR any intact element (d_elem < 0.45)
    in the 4*l0 lookahead with h_mean > l0/2 OR hole-annulus active (tip within 4*l0
    of a hole rim) with any coarse element in that hole's +/-4*l0 annulus band.
  - Marking: tip ball 6*l0 (=4*l0+2*l0), damage envelope d_elem>=0.20, ZZ one-level
    top fraction, hole annulus (+2*l0 margin), BC collar 10 rings excluded.
  - Multi-hole generalization: `holes=[(cx,cy,r), ...]`; None/empty = no holes (Case 1).
    Annulus applies to holes whose rim is within lookahead of the tip (all 7 Case 4
    holes are tested for proximity).
All rules use only the current causal state (no future frames, no seeded crack path).
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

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
NOTCH_TIP = (0.50, 0.50)
DEFAULT_CASE2_HOLE = (0.65, 0.65, 0.10)


def element_geometry(nodes, quads, tris) -> Dict[int, Dict[str, Any]]:
    geo: Dict[int, Dict[str, Any]] = {}
    for eid, conn in quads.items():
        pts = [nodes[int(n)] for n in conn]
        k = len(pts)
        cx = sum(p[0] for p in pts) / k
        cy = sum(p[1] for p in pts) / k
        edges = [math.hypot(pts[(i + 1) % k][0] - pts[i][0], pts[(i + 1) % k][1] - pts[i][1]) for i in range(k)]
        geo[int(eid)] = {"cx": cx, "cy": cy, "h_mean": sum(edges) / k, "h_max": max(edges),
                         "kind": 4, "conn": [int(n) for n in conn], "pts": pts}
    for eid, conn in tris.items():
        pts = [nodes[int(n)] for n in conn]
        k = len(pts)
        cx = sum(p[0] for p in pts) / k
        cy = sum(p[1] for p in pts) / k
        edges = [math.hypot(pts[(i + 1) % k][0] - pts[i][0], pts[(i + 1) % k][1] - pts[i][1]) for i in range(k)]
        geo[int(eid)] = {"cx": cx, "cy": cy, "h_mean": sum(edges) / k, "h_max": max(edges),
                         "kind": 3, "conn": [int(n) for n in conn], "pts": pts}
    return geo


def dist_point_segment(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 <= 1e-24:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def dist_point_to_poly_edges(px, py, pts) -> float:
    k = len(pts)
    return min(dist_point_segment(px, py, pts[i][0], pts[i][1], pts[(i + 1) % k][0], pts[(i + 1) % k][1]) for i in range(k))


def bc_collar_elements(nodes, quads, tris, bc_nodes, rings) -> Set[int]:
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


def _normalize_holes(holes, hole) -> List[Tuple[float, float, float]]:
    if holes is not None:
        return [(float(h[0]), float(h[1]), float(h[2])) for h in holes]
    if hole is not None:
        return [(float(hole[0]), float(hole[1]), float(hole[2]))]
    return []


def locate_tip(nodes, d_node, *, d_thr: float = D_TIP, anchor=(NOTCH_TIP[0], NOTCH_TIP[1]), holes=None) -> Dict[str, Any]:
    cand = [int(n) for n, d in d_node.items() if float(d) >= d_thr]
    source = f"d>={d_thr:.2f}"
    if not cand:
        n_max = max(d_node, key=lambda n: float(d_node[n]))
        cand = [int(n_max)]
        source = f"max_d_fallback(d={float(d_node[n_max]):.4f})"
    lead = max(cand, key=lambda n: (math.hypot(nodes[n][0] - anchor[0], nodes[n][1] - anchor[1]), float(d_node[n])))
    out = {
        "leading_tip_node": int(lead),
        "leading_tip_xy": [float(nodes[lead][0]), float(nodes[lead][1])],
        "leading_tip_d": float(d_node[lead]),
        "closest_hole_tip_node": None,
        "closest_hole_tip_xy": None,
        "closest_hole_index": None,
        "tip_to_hole_rim_mm": None,
        "n_nodes_ge_thr": len(cand),
        "tip_source": source,
    }
    hl = list(holes or [])
    if hl:
        best = None
        for n in cand:
            for hi, (hcx, hcy, hr) in enumerate(hl):
                rim = math.hypot(nodes[n][0] - hcx, nodes[n][1] - hcy) - hr
                if best is None or rim < best[0]:
                    best = (rim, int(n), hi)
        if best is not None:
            rim, nid, hi = best
            out["closest_hole_tip_node"] = nid
            out["closest_hole_tip_xy"] = [float(nodes[nid][0]), float(nodes[nid][1])]
            out["closest_hole_index"] = int(hi)
            out["tip_to_hole_rim_mm"] = float(rim)
    return out


def evaluate_path_ahead_gate(
    nodes, quads, tris, d_node, *,
    d_elem=None,
    l0_mm: float = L0_MM,
    bc_nodes=None,
    exclude_bc_rings: int = EXCLUDE_BC_RINGS,
    h_gate_ratio: float = H_GATE_RATIO,
    lookahead_l0: float = LOOKAHEAD_L0,
    boundary_l0: float = BOUNDARY_L0,
    d_front: float = D_FRONT,
    d_max_intact: float = D_MAX_INTACT,
    d_tip: float = D_TIP,
    holes=None,
    hole=None,
    tip_xy=None,
    anchor=(NOTCH_TIP[0], NOTCH_TIP[1]),
) -> Dict[str, Any]:
    geo = element_geometry(nodes, quads, tris)
    h_gate = float(h_gate_ratio) * float(l0_mm)
    lookahead_mm = float(lookahead_l0) * float(l0_mm)
    boundary_mm = float(boundary_l0) * float(l0_mm)
    bc_excl = bc_collar_elements(nodes, quads, tris, bc_nodes, exclude_bc_rings)
    hl = _normalize_holes(holes, hole)
    if d_elem is None:
        d_elem = {}
        for eid, g in geo.items():
            d_elem[eid] = sum(float(d_node[n]) for n in g["conn"]) / len(g["conn"])

    tip = locate_tip(nodes, d_node, d_thr=d_tip, anchor=anchor, holes=hl)
    if tip_xy is None:
        tipx, tipy = tip["leading_tip_xy"]
        tip_source = tip["tip_source"]
    else:
        tipx, tipy = float(tip_xy[0]), float(tip_xy[1])
        tip_source = "caller_supplied_tip_xy"
    tip_node = tip["leading_tip_node"]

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

    per_hole_rim = []
    for (hcx, hcy, hr) in hl:
        per_hole_rim.append(round(math.hypot(tipx - hcx, tipy - hcy) - hr, 7))
    tip_to_hole_rim_mm = min(per_hole_rim) if per_hole_rim else None
    active_holes = [hi for hi, rim in enumerate(per_hole_rim) if rim is not None and rim <= lookahead_mm + 1e-12]
    annulus_active = len(active_holes) > 0
    annulus_coarse_set: Set[int] = set()
    annulus_max_h_over_l0 = 0.0
    if annulus_active:
        for eid, g in geo.items():
            if eid in bc_excl:
                continue
            for hi in active_holes:
                hcx, hcy, hr = hl[hi]
                r_cent = math.hypot(g["cx"] - hcx, g["cy"] - hcy)
                if abs(r_cent - hr) <= lookahead_mm + 1e-12:
                    annulus_max_h_over_l0 = max(annulus_max_h_over_l0, g["h_mean"] / l0_mm)
                    if g["h_mean"] > h_gate + 1e-12:
                        annulus_coarse_set.add(eid)
                    break
    annulus_trigger = len(annulus_coarse_set) > 0

    front_eids = [eid for eid in geo if float(d_elem.get(eid, 0.0)) >= d_front]
    front_coarse_intact: Set[int] = set()
    if front_eids:
        cell = max(float(lookahead_mm), 1.0e-9)
        fgrid: Dict[Tuple[int, int], List[Tuple[float, float]]] = {}
        for fe in front_eids:
            fg = geo[fe]
            fx, fy = fg["cx"], fg["cy"]
            fgrid.setdefault((int(math.floor(fx / cell)), int(math.floor(fy / cell))), []).append((fx, fy))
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
        "tip_to_hole_rim_mm": tip_to_hole_rim_mm,
        "per_hole_tip_to_rim_mm": per_hole_rim,
        "active_hole_indices": active_holes,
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
        "annulus_coarse_count": int(len(annulus_coarse_set)),
        "annulus_coarse_eids": sorted(int(e) for e in annulus_coarse_set),
        "max_h_over_l0_annulus": round(annulus_max_h_over_l0, 5),
    }


def select_refinement_marking(
    nodes, quads, tris, d_elem, *,
    tip_xy,
    l0_mm: float = L0_MM,
    h_target_ratio: float = H_TARGET_RATIO,
    bc_nodes=None,
    exclude_bc_rings: int = EXCLUDE_BC_RINGS,
    lookahead_l0: float = LOOKAHEAD_L0,
    mark_radius_l0: Optional[float] = None,
    holes=None,
    hole=None,
    d_damage_mark: float = D_DAMAGE_MARK,
    d_max_intact: float = D_MAX_INTACT,
    zz_err=None,
    zz_top_frac: float = 0.02,
    apply_damage_envelope: bool = True,
    apply_zz: bool = False,
    # improved-mode hooks (baseline defaults = exact Case 2 recipe)
    annulus_sector_deg: Optional[float] = None,
    graded_h: bool = False,
    graded_h_inner_l0: float = 4.0,
    oriented_band: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    geo = element_geometry(nodes, quads, tris)
    h_target = float(h_target_ratio) * float(l0_mm)
    lookahead_mm = float(lookahead_l0) * float(l0_mm)
    mark_mm = float(mark_radius_l0 if mark_radius_l0 is not None else (float(lookahead_l0) + BOUNDARY_L0)) * float(l0_mm)
    annulus_mark_mm = lookahead_mm + float(BOUNDARY_L0) * float(l0_mm)
    bc_excl = bc_collar_elements(nodes, quads, tris, bc_nodes, exclude_bc_rings)
    tipx, tipy = float(tip_xy[0]), float(tip_xy[1])
    hl = _normalize_holes(holes, hole)

    tip_to_rim = None
    active_holes: List[int] = []
    if hl:
        per = [math.hypot(tipx - hcx, tipy - hcy) - hr for (hcx, hcy, hr) in hl]
        tip_to_rim = min(per)
        active_holes = [i for i, rim in enumerate(per) if rim <= lookahead_mm + 1e-12]

    lookahead_mark: Set[int] = set()
    damage_mark: Set[int] = set()
    annulus_mark: Set[int] = set()
    graded_mark: Set[int] = set()

    # improved-mode: narrow oriented band along damage-derived crack direction
    band_info = None
    if oriented_band:
        # tip direction from tip_xy back along damaged elements (PCA/principal axis of d>=d_damage_mark centroids)
        import numpy as _np
        pts = []
        for eid, g in geo.items():
            if eid in bc_excl:
                continue
            if float(d_elem.get(eid, 0.0)) >= max(float(oriented_band.get("d_min", 0.5)), 0.5):
                pts.append((g["cx"], g["cy"]))
        if len(pts) >= 3:
            arr = _np.asarray(pts, float)
            c = arr.mean(axis=0)
            u, s, vt = _np.linalg.svd(arr - c, full_matrices=False)
            dirv = vt[0]
            if (tipx - c[0]) * dirv[0] + (tipy - c[1]) * dirv[1] < 0:
                dirv = -dirv
            norm = float(_np.hypot(dirv[0], dirv[1])) or 1.0
            dirv = dirv / norm
        else:
            dirv = _np.asarray([1.0, 0.0])
        ahead_mm = float(oriented_band.get("ahead_l0", 4.0)) * float(l0_mm)
        side_mm = float(oriented_band.get("side_l0", 3.0)) * float(l0_mm)
        behind_mm = float(oriented_band.get("behind_l0", 0.0)) * float(l0_mm)
        band_info = {"dir": [float(dirv[0]), float(dirv[1])], "ahead_mm": ahead_mm, "side_mm": side_mm, "behind_mm": behind_mm}

    for eid, g in geo.items():
        if eid in bc_excl:
            continue
        dc = min(math.hypot(pt[0] - tipx, pt[1] - tipy) for pt in g["pts"])
        dval = float(d_elem.get(eid, 0.0))
        in_ann = False
        if active_holes:
            for hi in active_holes:
                hcx, hcy, hr = hl[hi]
                dx, dy = g["cx"] - hcx, g["cy"] - hcy
                r_cent = math.hypot(dx, dy)
                if abs(r_cent - hr) <= annulus_mark_mm + 1e-12:
                    if annulus_sector_deg is not None:
                        vx, vy = tipx - hcx, tipy - hcy
                        ang_el = math.degrees(math.atan2(dy, dx))
                        ang_tip = math.degrees(math.atan2(vy, vx))
                        dd = abs((ang_el - ang_tip + 180.0) % 360.0 - 180.0)
                        if dd > 0.5 * float(annulus_sector_deg) + 1e-9:
                            continue
                    in_ann = True
                    break
        # target h at point: baseline h_target everywhere; graded_h increases with distance from tip,
        # EXCEPT active hole-annulus elements which must satisfy the unchanged hard gate h<=l0/2.
        ht = h_target
        if graded_h and not in_ann:
            r_tip = math.hypot(g["cx"] - tipx, g["cy"] - tipy)
            if r_tip <= float(graded_h_inner_l0) * l0_mm:
                ht = 0.5 * l0_mm
            elif r_tip <= 8.0 * l0_mm:
                ht = 1.0 * l0_mm
            else:
                ht = min(2.0 * l0_mm, max(h_target, 1.0 * l0_mm))
        if g["h_mean"] <= ht + 1e-12:
            continue
        if band_info is not None:
            relx, rely = g["cx"] - tipx, g["cy"] - tipy
            along = relx * band_info["dir"][0] + rely * band_info["dir"][1]
            perp = abs(-relx * band_info["dir"][1] + rely * band_info["dir"][0])
            if -band_info["behind_mm"] - 1e-12 <= along <= band_info["ahead_mm"] + 1e-12 and perp <= band_info["side_mm"] + 1e-12:
                lookahead_mark.add(eid)
        elif dc <= mark_mm + 1e-12:
            lookahead_mark.add(eid)
        if apply_damage_envelope and dval >= float(d_damage_mark):
            damage_mark.add(eid)
        if in_ann:
            annulus_mark.add(eid)
        if graded_h and g["h_mean"] > h_target + 1e-12 and dc <= mark_mm + 1e-12:
            graded_mark.add(eid)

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
        "graded_mark_eids": sorted(graded_mark),
        "annulus_active": bool(active_holes),
        "active_hole_indices": active_holes,
        "tip_to_hole_rim_mm": None if tip_to_rim is None else round(tip_to_rim, 7),
        "bc_collar_elems_excluded": int(len(bc_excl)),
        "target_required_eids": sorted(lookahead_mark | damage_mark | annulus_mark),
        "one_level_eids": sorted(zz_mark),
        "band_info": band_info,
    }
