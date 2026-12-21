#!/usr/bin/env python3
"""Priority 2: Gradual Refinement Ratio Sweep (2.0 vs 1.5 vs 1.25) Offline Study (0 PBS).

Fixed donor state: 1429595.mmaster02 Step-1 Inc-190 (t=0.3800, u2=0.00550143 mm, max_d=0.3045).
Compares controlled conformal cavity refinement ratios r in {1.0 (T3 control), 1.25, 1.5, 2.0}
plus Red-Green Q4+T3 (2.0) on identical crack-tip cavity geometry, measuring:
- element counts, min Jacobian / min triangle area
- coupled staggered re-equilibration convergence & iteration count
- RF2 / E_el / E_fr continuity % vs discrete donor
- max_d before/after re-equilibration & healing count (d, H).
"""
from __future__ import annotations

from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any, Dict, List, Set, Tuple

import numpy as np
from scipy.spatial import Delaunay

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import conforming_green_refiner as cgr  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402
import isolated_hole_snapback_and_mitigation as hsm  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402


def _ek(a: int, b: int) -> Tuple[int, int]:
    return (a, b) if a < b else (b, a)


def _point_in_poly(px: float, py: float, poly: List[Tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if ((y1 > py) != (y2 > py)) and (px < (x2 - x1) * (py - y1) / ((y2 - y1) if abs(y2 - y1) > 1e-18 else 1e-18) + x1):
            inside = not inside
    return inside


def _dist_point_seg(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 <= 1e-24:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def build_ratio_cavity_mesh(donor_state: aic.CommittedState, cav_eids: Set[int], ratio: float) -> Dict[str, Any]:
    """Replace tip cavity cav_eids with conforming T3 triangulation at spacing h_0 / ratio."""
    m0 = donor_state.mesh
    nodes: Dict[int, Tuple[float, float]] = {int(k): (float(v[0]), float(v[1])) for k, v in m0.nodes.items()}
    kept_quads: Dict[int, List[int]] = {}
    kept_tris: Dict[int, List[int]] = {}

    cav_ec: Dict[Tuple[int, int], int] = defaultdict(int)
    cav_areas: List[float] = []
    cav_pts_all: List[Tuple[float, float]] = []
    for eid, c in m0.quads.items():
        if eid in cav_eids:
            pts = [nodes[n] for n in c]
            cav_areas.append(cgr._signed_area(pts))
            cav_pts_all.extend(pts)
            for i in range(4):
                cav_ec[_ek(c[i], c[(i + 1) % 4])] += 1
        else:
            kept_quads[eid] = list(c)
    for eid, c in m0.tris.items():
        if eid in cav_eids:
            pts = [nodes[n] for n in c]
            cav_areas.append(cgr._signed_area(pts))
            cav_pts_all.extend(pts)
            for i in range(3):
                cav_ec[_ek(c[i], c[(i + 1) % 3])] += 1
        else:
            kept_tris[eid] = list(c)

    h0 = math.sqrt(float(np.mean(cav_areas)))
    h_target = h0 / float(ratio)

    # Boundary of cavity (edges belonging to exactly 1 cavity element)
    bnd_edges = [ek for ek, cnt in cav_ec.items() if cnt == 1]
    adj: Dict[int, List[int]] = defaultdict(list)
    for a, b in bnd_edges:
        adj[a].append(b); adj[b].append(a)
    start = min(adj)
    loop_nids = [start]
    prev = None
    cur = start
    while True:
        nbs = [n for n in adj[cur] if n != prev]
        nxt = nbs[0]
        if nxt == start:
            break
        loop_nids.append(nxt)
        prev, cur = cur, nxt
    poly = [nodes[n] for n in loop_nids]

    # Sample interior points strictly inside cavity polygon and clear of boundary by >= 0.55 * h_target
    xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    interior_pts: List[Tuple[float, float]] = []
    # Hexagonal lattice at spacing h_target
    dx = h_target
    dy = h_target * math.sqrt(3.0) / 2.0
    row = 0
    y = ymin + 0.5 * dy
    while y < ymax:
        x = xmin + (0.5 * dx if (row % 2 == 1) else 0.0)
        while x < xmax:
            if _point_in_poly(x, y, poly):
                min_d = min(
                    _dist_point_seg(x, y, poly[i][0], poly[i][1], poly[(i + 1) % len(poly)][0], poly[(i + 1) % len(poly)][1])
                    for i in range(len(poly))
                )
                if min_d >= 0.50 * h_target:
                    interior_pts.append((x, y))
            x += dx
        y += dy
        row += 1

    # Combined point list: boundary loop vertices + interior points
    next_nid = max(nodes) + 1
    bnd_nid_idx = {nid: idx for idx, nid in enumerate(loop_nids)}
    all_pts = list(poly) + interior_pts
    all_nids = list(loop_nids) + list(range(next_nid, next_nid + len(interior_pts)))
    for nid, xy in zip(all_nids[len(loop_nids):], interior_pts):
        nodes[nid] = xy

    # Delaunay over a non-convex cavity polygon can omit boundary edges (concave corners),
    # leaving unmatched degree-1 edges on kept elements. Use a constrained boundary-respecting
    # triangulation instead: ear-clip the simple polygon, then insert each interior lattice point
    # by triangle splitting so every original cavity boundary edge remains present.
    def _cross2(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def _in_triangle(p: Tuple[float, float], a: Tuple[float, float], b: Tuple[float, float],
                     c: Tuple[float, float], eps: float = 1.0e-12) -> bool:
        d1 = _cross2(a, b, p); d2 = _cross2(b, c, p); d3 = _cross2(c, a, p)
        return d1 >= -eps and d2 >= -eps and d3 >= -eps

    order = list(range(len(poly)))
    if sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
           for i in range(len(poly))) < 0.0:
        order.reverse()
    ear_tris: List[Tuple[int, int, int]] = []
    while len(order) > 3:
        found = None
        m = len(order)
        for k in range(m):
            i0, i1, i2 = order[k - 1], order[k], order[(k + 1) % m]
            a, b, c = poly[i0], poly[i1], poly[i2]
            if _cross2(a, b, c) <= 1.0e-14:
                continue
            if any(_in_triangle(poly[j], a, b, c) for j in order if j not in (i0, i1, i2)):
                continue
            found = (k, i0, i1, i2)
            break
        if found is None:
            raise RuntimeError("ratio cavity boundary cannot be ear-clipped (non-simple polygon)")
        k, i0, i1, i2 = found
        ear_tris.append((i0, i1, i2))
        del order[k]
    if len(order) == 3:
        ear_tris.append((order[0], order[1], order[2]))

    cav_tris_local: List[List[int]] = []
    for i0, i1, i2 in ear_tris:
        na, nb, nc = loop_nids[i0], loop_nids[i1], loop_nids[i2]
        p0, p1, p2 = nodes[na], nodes[nb], nodes[nc]
        if _cross2(p0, p1, p2) < 0.0:
            nb, nc = nc, nb
        cav_tris_local.append([na, nb, nc])

    for nid, (px, py) in zip(all_nids[len(loop_nids):], interior_pts):
        if not _point_in_poly(px, py, poly):
            continue
        split_i = None
        for ti, (a, b, c) in enumerate(cav_tris_local):
            pa, pb, pc = nodes[a], nodes[b], nodes[c]
            if _cross2(pa, pb, (px, py)) > 1.0e-14 and _cross2(pb, pc, (px, py)) > 1.0e-14 and _cross2(pc, pa, (px, py)) > 1.0e-14:
                split_i = ti
                break
        if split_i is None:
            continue
        a, b, c = cav_tris_local[split_i]
        cav_tris_local[split_i:split_i + 1] = [[a, b, nid], [b, c, nid], [c, a, nid]]

    # Lloyd/Laplacian smooth ONLY interior vertices 4 passes preserving CCW area > 0
    int_nid_set = set(all_nids[len(loop_nids):])
    int_nbrs: Dict[int, Set[int]] = defaultdict(set)
    for t in cav_tris_local:
        for k in range(3):
            u, v = t[k], t[(k + 1) % 3]
            if u in int_nid_set: int_nbrs[u].add(v)
            if v in int_nid_set: int_nbrs[v].add(u)
    for _ in range(4):
        for nid in sorted(int_nid_set):
            nbs = sorted(int_nbrs[nid])
            if not nbs: continue
            nx = float(np.mean([nodes[b][0] for b in nbs]))
            ny = float(np.mean([nodes[b][1] for b in nbs]))
            if _point_in_poly(nx, ny, poly):
                old = nodes[nid]; nodes[nid] = (nx, ny)
                if any(cgr._signed_area([nodes[v] for v in t]) <= 1e-14 for t in cav_tris_local if nid in t):
                    nodes[nid] = old

    # Renumber remaining + new elements and compact unused nodes
    final_quads: Dict[int, List[int]] = {}
    final_tris: Dict[int, List[int]] = {}
    oe = 1
    for eid in sorted(kept_quads):
        final_quads[oe] = kept_quads[eid]; oe += 1
    for eid in sorted(kept_tris):
        final_tris[oe] = kept_tris[eid]; oe += 1
    for t in cav_tris_local:
        final_tris[oe] = t; oe += 1

    used = sorted({n for c in list(final_quads.values()) + list(final_tris.values()) for n in c})
    nmap = {old: i + 1 for i, old in enumerate(used)}
    c_nodes = {nmap[old]: nodes[old] for old in used}
    c_quads = {eid: [nmap[n] for n in c] for eid, c in final_quads.items()}
    c_tris = {eid: [nmap[n] for n in c] for eid, c in final_tris.items()}
    r_top = {nmap[n] for n in m0.n_top if n in nmap}
    r_bot = {nmap[n] for n in m0.n_bottom if n in nmap}
    r_pin = {nmap[n] for n in m0.n_pin if n in nmap}

    circles_m0 = hsm.detect_circular_hole_boundaries(m0.nodes, m0.quads, m0.tris, slit_y=0.50, slit_a0=0.50)
    conf = cgr.verify_mesh_strictly_conforming(c_nodes, c_quads, c_tris, circles=circles_m0)
    cav_t_edges = []
    for t in cav_tris_local:
        ts = [nodes[n] for n in t]
        cav_t_edges.extend([math.hypot(ts[i][0]-ts[(i+1)%3][0], ts[i][1]-ts[(i+1)%3][1]) for i in range(3)])
    return {
        "nodes": c_nodes, "quads": c_quads, "tris": c_tris,
        "top_nids": r_top, "bottom_nids": r_bot, "pin_nids": r_pin,
        "hanging_ties": [], "conformity": conf,
        "h0_mm": h0, "h_target_mm": h_target, "mean_cav_tri_edge_mm": float(np.mean(cav_t_edges)),
        "min_cav_tri_edge_mm": float(np.min(cav_t_edges)),
        "n_cav_tris": len(cav_tris_local),
    }


def eval_variant(name: str, donor_state: aic.CommittedState, ref_out: Dict[str, Any], be: osh.RealStaggeredCase1Backend) -> Dict[str, Any]:
    tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(donor_state, ref_out)
    acct = tr_mech["energy_and_consistency_accounting"]
    rf2_d = donor_state.rf2_top_kN
    eel_d = donor_state.e_elastic_kNmm
    efr_d = donor_state.e_fracture_kNmm

    def _summarize(res: aic.TrialStepResult, tr_ref: aic.CommittedState) -> Dict[str, Any]:
        d_heal = sum(1 for n in tr_ref.d_node if res.d_node[n] < tr_ref.d_node[n] - 1e-7)
        h_heal = sum(1 for k in tr_ref.gp_h if res.gp_h[k] < tr_ref.gp_h[k] - 1e-10)
        rf_pct = 100.0 * (res.rf2_top_kN - rf2_d) / rf2_d
        el_pct = 100.0 * (res.e_elastic_kNmm - eel_d) / eel_d
        fr_pct = 100.0 * (res.e_fracture_kNmm - efr_d) / efr_d
        adm = bool(res.converged and d_heal == 0 and h_heal == 0 and abs(rf_pct) <= 5.0 and abs(el_pct) <= 5.0 and abs(fr_pct) <= 5.0)
        return {
            "converged": bool(res.converged),
            "iters": int(res.internal_iters),
            "admissible": adm,
            "rf2_kN": float(res.rf2_top_kN),
            "rf2_jump_pct": float(rf_pct),
            "e_el_jump_pct": float(el_pct),
            "e_fr_jump_pct": float(fr_pct),
            "max_d_after": float(max(res.d_node.values())),
            "max_d_change": float(max(res.d_node.values())) - float(max(donor_state.d_node.values())),
            "d_healing": int(d_heal),
            "h_healing": int(h_heal),
            "mech_res_kN": float(res.mech_free_res_kN),
            "kkt_res_kNmm": float(res.phase_kkt_res_kNmm),
        }

    sp_res = osh.RealMixedReeqBackend().solve_fixed_load_reequilibration(tr_state.clone())
    cp_res = be.solve_fixed_load_reequilibration(tr_state.clone())
    return {
        "variant": name,
        "n_nodes": len(ref_out["nodes"]),
        "n_quads": len(ref_out["quads"]),
        "n_tris": len(ref_out["tris"]),
        "n_elems": len(ref_out["quads"]) + len(ref_out["tris"]),
        "posm_lifted_gps": int(acct["num_gps_activated_by_posm"]),
        "single_pass": _summarize(sp_res, tr_state),
        "coupled": _summarize(cp_res, tr_state),
    }


def main() -> int:
    donor_state, donor_meta = pilot.load_causal_1429595_inc190(
        pilot.C2_V4_SOLVE_DIR / "PK_C2_C00_EXP5R2_DONOR_V4.inp", pilot.EV_1429595_DIR
    )
    # Build connected tip cavity ahead of notch tip x in [0.50, 0.58], y in [0.45, 0.55] (cleanly away from hole)
    m0 = donor_state.mesh
    cav_eids: Set[int] = set()
    for eid, conn in list(m0.quads.items()) + list(m0.tris.items()):
        cx = sum(m0.nodes[n][0] for n in conn) / len(conn)
        cy = sum(m0.nodes[n][1] for n in conn) / len(conn)
        if 0.50 <= cx <= 0.58 and 0.45 <= cy <= 0.55:
            cav_eids.add(eid)
    print(f"Donor 1429595 Inc190 (u2={donor_state.u_ext_mm:.6f} mm, max_d={max(donor_state.d_node.values()):.4f}, cavity_eids={len(cav_eids)})")

    be = osh.RealStaggeredCase1Backend(max_stag_per_inc=80)
    results = []
    # Ratio = 1.0 (T3 cavity control) -> 1.25 -> 1.5 -> 2.0 (T3 cavity) + 2.0 (Red-Green Q4+T3 on same cavity)
    for ratio in (1.0, 1.25, 1.5, 2.0):
        ref_cav = build_ratio_cavity_mesh(donor_state, cav_eids, ratio)
        res = eval_variant(f"T3_cavity_ratio_{ratio:.2f}", donor_state, ref_cav, be)
        res["h0_mm"] = ref_cav["h0_mm"]; res["h_target_mm"] = ref_cav["h_target_mm"]
        res["mean_cav_tri_edge_mm"] = ref_cav["mean_cav_tri_edge_mm"]
        results.append(res)
        print(json.dumps(res), flush=True)

    ref_rg = cgr.refine_multilevel_red_green_from_base(
        m0.nodes, m0.quads, m0.tris,
        bottom_nids=m0.n_bottom, top_nids=m0.n_top, pin_nids=m0.n_pin,
        marked_eids_by_level=[cav_eids],
    )
    res_rg = eval_variant("RedGreen_Q4T3_ratio_2.00", donor_state, ref_rg, be)
    results.append(res_rg)
    print(json.dumps(res_rg), flush=True)

    out_p = THIS_DIR / "PRIORITY2_RATIO_SWEEP_REPORT_20261217.json"
    out = {
        "schema": "PRIORITY2_RATIO_SWEEP_V1",
        "donor_job": "1429595.mmaster02",
        "donor_step": 1, "donor_inc": 190,
        "u2_mm": donor_state.u_ext_mm,
        "donor_max_d": float(max(donor_state.d_node.values())),
        "donor_rf2_kN": donor_state.rf2_top_kN,
        "donor_e_el_kNmm": donor_state.e_elastic_kNmm,
        "donor_e_fr_kNmm": donor_state.e_fracture_kNmm,
        "cavity_elems": len(cav_eids),
        "results": results,
    }
    out_p.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print("SAVED PRIORITY 2 REPORT:", out_p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
