#!/usr/bin/env python3
"""Causal path-ahead refinement trigger & element marker for Method C.

Coordinate-free, geometry-agnostic rule addressing Case 3 C06L overshoot
(where notch tip h/l0=0.131 escaped into coarse unremeshed mid-path h/l0=2.09-2.64).

Strictly uses ONLY the donor state at current time t_k (zero future frames,
zero hardcoded crack corridors):
  1. Identify the active damage front: elements with d_elem >= d_front (default 0.20).
  2. Identify coarse elements with characteristic edge length h_mean > h_over_l0_limit * l0.
  3. Build Dirichlet-BC collar exclusion (exclude_bc_rings around n_top | n_bottom).
  4. Trigger fires when ANY coarse intact element (d_elem < d_max_intact, outside BC collar)
     lies within lookahead_l0 * l0 of an active damage-front centroid.
  5. Marks all coarse intact elements within the lookahead distance of the active front
     (plus optionally the high-ZZ-error intact band ahead of the front that also exceeds
     h_over_l0_limit * l0) so that advancing cracks never step into h/l0 > 0.50 elements.
"""
from __future__ import annotations

from collections import defaultdict
import math
from typing import Any, Dict, List, Set, Tuple

import numpy as np


def _elem_centroid_and_h(nodes: Dict[int, Tuple[float, float]], conn: List[int]) -> Tuple[Tuple[float, float], float, float]:
    pts = [nodes[int(n)] for n in conn]
    m = len(pts)
    cx = sum(p[0] for p in pts) / m
    cy = sum(p[1] for p in pts) / m
    edges = [math.hypot(pts[(i + 1) % m][0] - pts[i][0], pts[(i + 1) % m][1] - pts[i][1]) for i in range(m)]
    return (cx, cy), sum(edges) / m, max(edges)


def _bc_collar_elements(
    all_elems: Dict[int, List[int]],
    bc_nodes: Set[int],
    rings: int,
) -> Set[int]:
    if rings <= 0 or not bc_nodes:
        return set()
    n2e: Dict[int, List[int]] = defaultdict(list)
    for eid, conn in all_elems.items():
        for n in conn:
            n2e[int(n)].append(int(eid))
    excl_nodes = {int(n) for n in bc_nodes}
    excl_elems: Set[int] = set()
    for _ in range(int(rings)):
        new_e: Set[int] = set()
        for n in excl_nodes:
            new_e.update(n2e[int(n)])
        excl_elems |= new_e
        for e in new_e:
            excl_nodes.update(int(x) for x in all_elems[e])
    return excl_elems


def check_path_ahead_trigger(
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
    d_elem: Dict[int, float],
    *,
    l0_mm: float,
    bc_nodes: Set[int] | None = None,
    h_over_l0_limit: float = 0.50,
    d_front: float = 0.20,
    d_max_intact: float = 0.45,
    lookahead_l0: float = 4.0,
    exclude_bc_rings: int = 0,
    zz_err: Dict[int, float] | None = None,
    zz_top_frac: float = 0.0,
) -> Dict[str, Any]:
    """Evaluate causal path-ahead trigger and return marked element IDs + diagnostics.

    Uses only current state (nodes, connectivity, d_elem, optional current-state zz_err).
    """
    if l0_mm <= 0.0:
        raise ValueError(f"l0_mm must be positive, got {l0_mm}")
    all_elems: Dict[int, List[int]] = {}
    all_elems.update({int(k): [int(x) for x in v] for k, v in quads.items()})
    all_elems.update({int(k): [int(x) for x in v] for k, v in tris.items()})

    h_limit = float(h_over_l0_limit) * float(l0_mm)
    lookahead_mm = float(lookahead_l0) * float(l0_mm)
    excl_elems = _bc_collar_elements(all_elems, bc_nodes or set(), exclude_bc_rings)

    front_pts: List[Tuple[float, float]] = []
    elem_info: Dict[int, Tuple[Tuple[float, float], float, float, float]] = {}
    for eid, conn in all_elems.items():
        cent, h_mean, h_max = _elem_centroid_and_h(nodes, conn)
        dv = float(d_elem.get(eid, 0.0))
        elem_info[eid] = (cent, h_mean, h_max, dv)
        if dv >= d_front:
            front_pts.append(cent)

    # Fallback if no element has reached d_front yet: use max-damage element as initiation front
    used_fallback_front = False
    if not front_pts and elem_info:
        e_max = max(elem_info.keys(), key=lambda e: elem_info[e][3])
        front_pts.append(elem_info[e_max][0])
        used_fallback_front = True

    front_arr = np.array(front_pts, dtype=float) if front_pts else np.zeros((0, 2), dtype=float)

    # Optional current-state ZZ high-error subset (strictly intact & coarse)
    zz_top_set: Set[int] = set()
    if zz_err and zz_top_frac > 0.0:
        k = max(20, int(round(float(zz_top_frac) * len(zz_err))))
        zz_top_set = {int(e) for e in sorted(zz_err, key=lambda e: zz_err[e], reverse=True)[:k]}

    marked_lookahead: Set[int] = set()
    marked_zz: Set[int] = set()
    max_h_over_l0_in_lookahead = 0.0
    n_in_lookahead = 0

    for eid, (cent, h_mean, _h_max, dv) in elem_info.items():
        if eid in excl_elems or dv >= d_max_intact:
            continue
        in_lookahead = False
        if len(front_arr) > 0:
            dx = front_arr[:, 0] - cent[0]
            dy = front_arr[:, 1] - cent[1]
            dmin = float(np.sqrt(np.min(dx * dx + dy * dy)))
            if dmin <= lookahead_mm:
                in_lookahead = True
                n_in_lookahead += 1
                max_h_over_l0_in_lookahead = max(max_h_over_l0_in_lookahead, h_mean / l0_mm)
                if h_mean > h_limit:
                    marked_lookahead.add(eid)
        if not in_lookahead and eid in zz_top_set and h_mean > h_limit:
            marked_zz.add(eid)

    marked = marked_lookahead | marked_zz
    should_remesh = len(marked_lookahead) > 0
    return {
        "should_remesh": should_remesh,
        "uses_future_frames": False,
        "l0_mm": float(l0_mm),
        "h_over_l0_limit": float(h_over_l0_limit),
        "h_limit_mm": round(h_limit, 6),
        "d_front": float(d_front),
        "d_max_intact": float(d_max_intact),
        "lookahead_l0": float(lookahead_l0),
        "lookahead_mm": round(lookahead_mm, 6),
        "exclude_bc_rings": int(exclude_bc_rings),
        "bc_collar_elems_excluded": len(excl_elems),
        "active_front_elems": len(front_pts),
        "used_fallback_front": used_fallback_front,
        "intact_elems_in_lookahead": n_in_lookahead,
        "max_h_over_l0_in_lookahead": round(max_h_over_l0_in_lookahead, 4),
        "marked_lookahead_count": len(marked_lookahead),
        "marked_zz_coarse_count": len(marked_zz),
        "marked_total_count": len(marked),
        "marked_eids": sorted(marked),
        "marked_lookahead_eids": sorted(marked_lookahead),
        "marked_zz_eids": sorted(marked_zz),
    }
