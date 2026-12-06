#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Offline audit of Method C pointwise damage/history transfer, damage irreversibility,
and cross-cycle energy continuity from authentic repository and extracted HPC artifacts.

No new solver jobs, no invented fields, and no invented thresholds.
All existing acceptance thresholds are preserved:
  - Step-1 boundary force continuity: |Delta RF2| <= 5.0%
  - Global zero-healing proxy: d_max_next >= d_max_prev - 1e-4
  - Energy continuity reference band: |Delta E| <= 5.0% (where comparable authentic CSVs exist)
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy.spatial import cKDTree

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "models" / "pandey_kumar_mode1" / "290_method_c_case3"))

import case3_single_job_orchestrator as c3_orch  # noqa: E402

CASE3_ODB_GZ_DEFAULT = Path(
    r"C:\Users\pruth\.gemini\antigravity-cli\brain\d88ecaeb-b136-418d-8457-b755a4321a47\scratch\case3_odb_comparison_data.json.gz"
)

DAMAGE_REGEN_DIR = REPO_ROOT / "results" / "validation" / "damage_odb_regen"
CASE3_DIR = REPO_ROOT / "models" / "pandey_kumar_mode1" / "290_method_c_case3"
OUT_JSON = REPO_ROOT / "results" / "validation" / "method_c_transfer_irreversibility_energy_audit.json"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def parse_inp_with_ic(inp_path: Path) -> Dict[str, Any]:
    """Parse physical mesh (nodes, quads, tris) and *INITIAL CONDITIONS, TYPE=SOLUTION if present."""
    nodes: Dict[int, Tuple[float, float]] = {}
    quads: Dict[int, List[int]] = {}
    tris: Dict[int, List[int]] = {}
    ic_svars: Dict[int, List[float]] = {}

    sec = None
    cur_ic_eid: Optional[int] = None
    cur_ic_vals: List[float] = []

    with open(inp_path, "r", encoding="utf-8", errors="replace") as f:
        for raw in f:
            s = raw.strip()
            if not s or s.startswith("**"):
                continue
            if s.startswith("*"):
                if cur_ic_eid is not None:
                    ic_svars[cur_ic_eid] = cur_ic_vals
                    cur_ic_eid = None
                    cur_ic_vals = []
                u = s.upper()
                if u.startswith("*NODE"):
                    sec = "node"
                elif u.startswith("*ELEMENT"):
                    if ("DISP_" in u or "TYPE=U2" in u or "TYPE=U4" in u):
                        sec = None
                    elif ("U1" in u or "PHASE_QUAD" in u or ("CPE4" in u and "UMATELEM" not in u)) and not quads:
                        sec = "quad"
                    elif ("U3" in u or "PHASE_TRI" in u or ("CPE3" in u and "UMATELEM" not in u)) and not tris:
                        sec = "tri"
                    else:
                        sec = None
                elif u.startswith("*INITIAL CONDITIONS"):
                    sec = "ic"
                else:
                    sec = None
                continue

            parts = [p.strip() for p in s.split(",") if p.strip()]
            if sec == "node" and len(parts) >= 3:
                nid = int(parts[0])
                if nid != 999999:
                    nodes[nid] = (float(parts[1]), float(parts[2]))
            elif sec == "quad" and len(parts) >= 5:
                eid = int(parts[0])
                quads[eid] = [int(x) for x in parts[1:5]]
            elif sec == "tri" and len(parts) >= 4:
                eid = int(parts[0])
                tris[eid] = [int(x) for x in parts[1:4]]
            elif sec == "ic":
                if cur_ic_eid is None or len(cur_ic_vals) >= 18:
                    if cur_ic_eid is not None:
                        ic_svars[cur_ic_eid] = cur_ic_vals
                    try:
                        cur_ic_eid = int(parts[0])
                        cur_ic_vals = [float(x) for x in parts[1:]]
                    except ValueError:
                        cur_ic_eid = None
                        cur_ic_vals = []
                else:
                    cur_ic_vals.extend(float(x) for x in parts)

    if cur_ic_eid is not None:
        ic_svars[cur_ic_eid] = cur_ic_vals

    return {"nodes": nodes, "quads": quads, "tris": tris, "ic_svars": ic_svars}


def poly_area(coords: List[Tuple[float, float]]) -> float:
    n = len(coords)
    area = 0.0
    for i in range(n):
        x1, y1 = coords[i]
        x2, y2 = coords[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return 0.5 * abs(area)


def elem_centroid(coords: List[Tuple[float, float]]) -> Tuple[float, float]:
    n = float(len(coords))
    return (sum(c[0] for c in coords) / n, sum(c[1] for c in coords) / n)


def eval_donor_d_and_h_at_points(
    donor_mesh: Dict[str, Any],
    donor_d_nodal: Dict[Any, float],
    donor_h_gp: Dict[Any, float],
    query_points: List[Tuple[float, float]],
    slit_y: float = 70.0,
    slit_a0: float = 10.0,
    bin_size: float = 0.35,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Evaluate donor nodal damage d_h(x) (exact shape functions inside containing donor cell)
    and donor GP history H(x) (exact isoparametric GP reconstruction inside containing quad,
    cell-constant/mean for triangle) at arbitrary physical query points.
    Returns (d_vals, h_vals, c_dists) where c_dists == 0 indicates strict containment.
    """
    d_nodes = donor_mesh["nodes"]
    d_quads = donor_mesh["quads"]
    d_tris = donor_mesh["tris"]

    d_nodal_norm = {int(k): float(v) for k, v in donor_d_nodal.items()}
    h_gp_norm: Dict[Tuple[int, int], float] = {}
    for k, v in donor_h_gp.items():
        if isinstance(k, str) and "_" in k:
            a, b = k.split("_", 1)
            h_gp_norm[(int(a), int(b))] = float(v)
        elif isinstance(k, tuple):
            h_gp_norm[(int(k[0]), int(k[1]))] = float(v)

    all_elems = {}
    all_elems.update(d_quads)
    all_elems.update(d_tris)

    upper_items = []
    lower_items = []
    bins_upper = defaultdict(list)
    bins_lower = defaultdict(list)

    for eid, conn in all_elems.items():
        pts = [d_nodes[n] for n in conn]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        cx = sum(xs) / len(pts)
        cy = sum(ys) / len(pts)
        item = (eid, min(xs), max(xs), min(ys), max(ys), cx, cy, conn)
        is_up = cy >= slit_y - 1e-7
        target_list = upper_items if is_up else lower_items
        target_bins = bins_upper if is_up else bins_lower
        target_list.append(item)
        bx0 = max(0, int(item[1] / bin_size))
        bx1 = int(math.ceil(item[2] / bin_size))
        by0 = max(0, int(item[3] / bin_size))
        by1 = int(math.ceil(item[4] / bin_size))
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                target_bins[(bx, by)].append(item)

    tree_upper = cKDTree(np.asarray([(it[5], it[6]) for it in upper_items], dtype=np.float64)) if upper_items else None
    tree_lower = cKDTree(np.asarray([(it[5], it[6]) for it in lower_items], dtype=np.float64)) if lower_items else None
    all_items = upper_items + lower_items
    tree_all = cKDTree(np.asarray([(it[5], it[6]) for it in all_items], dtype=np.float64)) if all_items else None

    def _eval_candidates(cand_list, px, py):
        best_eid = None
        best_conn = None
        best_xi = 0.0
        best_eta = 0.0
        best_l = (0.0, 0.0, 0.0)
        best_cd = float("inf")
        best_c2 = float("inf")
        for deid, xmin, xmax, ymin, ymax, cx, cy, conn in cand_list:
            if not (xmin - 1e-5 <= px <= xmax + 1e-5 and ymin - 1e-5 <= py <= ymax + 1e-5):
                continue
            verts = [d_nodes[n] for n in conn]
            if len(conn) == 4:
                xi, eta, conv = c3_orch.inverse_isoparametric_quad(verts, px, py)
                if not conv:
                    continue
                cd = max(0.0, abs(xi) - 1.0, abs(eta) - 1.0)
                l_tup = (0.0, 0.0, 0.0)
            else:
                l1, l2, l3, cd = c3_orch.point_in_triangle(verts, px, py)
                xi, eta = 0.0, 0.0
                l_tup = (l1, l2, l3)
            c2 = (px - cx) ** 2 + (py - cy) ** 2
            if cd <= 1e-5 and (cd < best_cd - 1e-12 or (abs(cd - best_cd) <= 1e-12 and c2 < best_c2)):
                best_cd = cd
                best_c2 = c2
                best_eid = deid
                best_conn = conn
                best_xi = xi
                best_eta = eta
                best_l = l_tup
                if cd < 1e-10:
                    break
        return best_eid, best_conn, best_xi, best_eta, best_l, best_cd

    n_q = len(query_points)
    out_d = np.zeros(n_q, dtype=np.float64)
    out_h = np.zeros(n_q, dtype=np.float64)
    out_cdist = np.zeros(n_q, dtype=np.float64)

    for qi, (px, py) in enumerate(query_points):
        in_slit = px <= slit_a0 + 1e-5
        if in_slit:
            is_up = py >= slit_y - 1e-7
            t_bins_list = [bins_upper if is_up else bins_lower]
        else:
            t_bins_list = [bins_upper, bins_lower]

        bx = max(0, int(px / bin_size))
        by = max(0, int(py / bin_size))

        # Fast path: direct bin (bx, by)
        direct_cand = []
        for tb in t_bins_list:
            lst = tb.get((bx, by))
            if lst:
                direct_cand.extend(lst)
        best_eid, best_conn, best_xi, best_eta, best_l, best_cd = _eval_candidates(direct_cand, px, py)

        # Ring path: 3x3 neighbor bins if needed
        if best_eid is None:
            cand = []
            seen = set()
            for tb in t_bins_list:
                for dbx in (-1, 0, 1):
                    for dby in (-1, 0, 1):
                        if dbx == 0 and dby == 0:
                            continue
                        for item in tb.get((bx + dbx, by + dby), []):
                            if item[0] not in seen:
                                seen.add(item[0])
                                cand.append(item)
            best_eid, best_conn, best_xi, best_eta, best_l, best_cd = _eval_candidates(cand, px, py)

        # Bounded cKDTree fallback (k=32 nearest donor centroids) instead of O(N) brute-force scan
        if best_eid is None:
            if in_slit:
                fb_items = upper_items if (py >= slit_y - 1e-7) else lower_items
                fb_tree = tree_upper if (py >= slit_y - 1e-7) else tree_lower
            else:
                fb_items = all_items
                fb_tree = tree_all
            if fb_tree is not None and fb_items:
                k = min(32, len(fb_items))
                _, idxs = fb_tree.query([px, py], k=k)
                if np.isscalar(idxs):
                    idxs = [int(idxs)]
                for idx in idxs:
                    deid, xmin, xmax, ymin, ymax, cx, cy, conn = fb_items[int(idx)]
                    verts = [d_nodes[n] for n in conn]
                    if len(conn) == 4:
                        xi, eta, conv = c3_orch.inverse_isoparametric_quad(verts, px, py)
                        if not conv:
                            continue
                        cd = max(0.0, abs(xi) - 1.0, abs(eta) - 1.0)
                        l_tup = (0.0, 0.0, 0.0)
                    else:
                        l1, l2, l3, cd = c3_orch.point_in_triangle(verts, px, py)
                        xi, eta = 0.0, 0.0
                        l_tup = (l1, l2, l3)
                    if cd < best_cd:
                        best_cd = cd
                        best_eid = deid
                        best_conn = conn
                        best_xi = xi
                        best_eta = eta
                        best_l = l_tup

        if best_eid is not None:
            if len(best_conn) == 4:
                cxi = max(-1.0, min(1.0, best_xi))
                ceta = max(-1.0, min(1.0, best_eta))
                N = c3_orch.quad_nodal_shape_functions(cxi, ceta)
                d_val = sum(N[i] * d_nodal_norm.get(best_conn[i], 0.0) for i in range(4))
                gp_h = [h_gp_norm.get((best_eid, k), 0.0) for k in range(1, 5)]
                h_interp = 0.0
                for k, (xik, etak) in enumerate(c3_orch.QUAD_GP_LOCAL):
                    Mk = 0.25 * (1.0 + 3.0 * xik * cxi) * (1.0 + 3.0 * etak * ceta)
                    h_interp += Mk * gp_h[k]
                h_val = max(0.0, max(min(gp_h), min(max(gp_h), h_interp)))
            else:
                lt = best_l[0] + best_l[1] + best_l[2]
                ws = [x / lt if lt > 0 else 1.0 / 3.0 for x in best_l]
                d_val = sum(ws[i] * d_nodal_norm.get(best_conn[i], 0.0) for i in range(3))
                h_val = max(0.0, h_gp_norm.get((best_eid, 1), 0.0))
            out_d[qi] = max(0.0, min(1.0, d_val))
            out_h[qi] = h_val
            out_cdist[qi] = best_cd
        else:
            out_cdist[qi] = float("inf")

    return out_d, out_h, out_cdist


def dense_sdv1(frame: Dict[str, Any], n_elem: int) -> np.ndarray:
    arr = np.zeros(n_elem, dtype=np.float64)
    idx = frame.get("idx", [])
    dv = frame.get("d", [])
    if idx:
        arr[np.asarray(idx, dtype=np.int64)] = np.asarray(dv, dtype=np.float64)
    return arr


def slit_guarded_nearest_map(
    donor_cx: np.ndarray,
    donor_cy: np.ndarray,
    donor_vals: np.ndarray,
    recv_cx: np.ndarray,
    recv_cy: np.ndarray,
    slit_y: Optional[float],
    slit_a0: Optional[float],
) -> Tuple[np.ndarray, np.ndarray]:
    """Map donor centroids onto receiver centroids using nearest centroid, respecting slit if present."""
    n_r = len(recv_cx)
    mapped = np.zeros(n_r, dtype=np.float64)
    dists = np.zeros(n_r, dtype=np.float64)

    if slit_y is not None and slit_a0 is not None:
        up_d = donor_cy >= slit_y
        dn_d = ~up_d
        in_slit_r = recv_cx <= slit_a0 + 1e-7
        up_r = in_slit_r & (recv_cy >= slit_y)
        dn_r = in_slit_r & (recv_cy < slit_y)
        bulk_r = ~in_slit_r
        groups = [
            (up_r, up_d),
            (dn_r, dn_d),
            (bulk_r, np.ones(len(donor_cx), dtype=bool)),
        ]
    else:
        groups = [(np.ones(n_r, dtype=bool), np.ones(len(donor_cx), dtype=bool))]

    for r_mask, d_mask in groups:
        r_idx = np.where(r_mask)[0]
        d_idx = np.where(d_mask)[0]
        if len(r_idx) == 0 or len(d_idx) == 0:
            continue
        d_pts = np.column_stack((donor_cx[d_idx], donor_cy[d_idx]))
        r_pts = np.column_stack((recv_cx[r_idx], recv_cy[r_idx]))
        tree = cKDTree(d_pts)
        d_near, nn = tree.query(r_pts, k=1)
        mapped[r_idx] = donor_vals[d_idx[nn]]
        dists[r_idx] = d_near
    return mapped, dists


def compute_excursion_stats(
    prev_arr: np.ndarray,
    next_arr: np.ndarray,
    cx: Optional[np.ndarray] = None,
    cy: Optional[np.ndarray] = None,
    active_thresh: float = 0.01,
) -> Dict[str, Any]:
    diff = next_arr - prev_arr
    active_mask = (prev_arr >= active_thresh) | (next_arr >= active_thresh)
    n_active = int(np.sum(active_mask))
    min_diff = float(np.min(diff)) if diff.size else 0.0
    max_diff = float(np.max(diff)) if diff.size else 0.0
    worst_idx = int(np.argmin(diff)) if diff.size else 0

    neg_1e4 = int(np.sum(diff < -1e-4))
    neg_5e4 = int(np.sum(diff < -5e-4))
    neg_1e3 = int(np.sum(diff < -1e-3))
    neg_1e2 = int(np.sum(diff < -1e-2))

    # Mean L1 / L2 over active mask
    if n_active > 0:
        adiff = diff[active_mask]
        mae_active = float(np.mean(np.abs(adiff)))
        rmse_active = float(np.sqrt(np.mean(adiff ** 2)))
    else:
        mae_active = 0.0
        rmse_active = 0.0

    res = {
        "n_points": int(len(diff)),
        "n_active_ge_0p01": n_active,
        "min_delta": round(min_diff, 6),
        "max_delta": round(max_diff, 6),
        "mae_active": round(mae_active, 6),
        "rmse_active": round(rmse_active, 6),
        "count_lt_neg1e4": neg_1e4,
        "pct_active_lt_neg1e4": round(100.0 * neg_1e4 / max(1, n_active), 4),
        "count_lt_neg5e4": neg_5e4,
        "count_lt_neg1e3": neg_1e3,
        "pct_active_lt_neg1e3": round(100.0 * neg_1e3 / max(1, n_active), 4),
        "count_lt_neg1e2": neg_1e2,
        "worst_prev_val": round(float(prev_arr[worst_idx]), 6) if diff.size else 0.0,
        "worst_next_val": round(float(next_arr[worst_idx]), 6) if diff.size else 0.0,
    }
    if cx is not None and cy is not None and diff.size:
        res["worst_xy_mm"] = [round(float(cx[worst_idx]), 5), round(float(cy[worst_idx]), 5)]
    return res


def audit_cases125_regen_odbs() -> Dict[str, Any]:
    specs = [
        ("case1", "Case 1 (Edge Notch)", DAMAGE_REGEN_DIR / "case1_odb_damage_data.json.gz", 0.5, 0.5),
        ("case2", "Case 2 (Off-Axis Hole)", DAMAGE_REGEN_DIR / "case2_odb_damage_data.json.gz", 0.5, 0.5),
        ("case4_repo_case5", "Case 4 / Repo Case 5 (Seven Holes)", DAMAGE_REGEN_DIR / "case5_odb_damage_data.json.gz", None, None),
    ]
    results: Dict[str, Any] = {}

    for key, label, gz_path, slit_y, slit_a0 in specs:
        with gzip.open(gz_path, "rt", encoding="utf-8") as f:
            data = json.load(f)

        n_cx = np.asarray(data["normal_mesh"]["cx"], dtype=np.float64)
        n_cy = np.asarray(data["normal_mesh"]["cy"], dtype=np.float64)
        n_el = int(data["normal_mesh"]["num_phys_elements"])
        n_frames = data["normal_frames"]

        # 1. Normal baseline within-run irreversibility across consecutive saved frames
        norm_pair_stats = []
        norm_worst_drop = 0.0
        norm_any_lt_1e4 = 0
        norm_any_lt_5e4 = 0
        norm_any_lt_1e3 = 0
        for i in range(1, len(n_frames)):
            f_prev = n_frames[i - 1]
            f_cur = n_frames[i]
            d_prev = dense_sdv1(f_prev, n_el)
            d_cur = dense_sdv1(f_cur, n_el)
            st = compute_excursion_stats(d_prev, d_cur, n_cx, n_cy)
            st["transition"] = f"{f_prev.get('label')} -> {f_cur.get('label')}"
            st["u2_prev_mm"] = f_prev.get("u2")
            st["u2_cur_mm"] = f_cur.get("u2")
            st["max_d_prev"] = f_prev.get("max_d")
            st["max_d_cur"] = f_cur.get("max_d")
            norm_worst_drop = min(norm_worst_drop, st["min_delta"])
            norm_any_lt_1e4 += st["count_lt_neg1e4"]
            norm_any_lt_5e4 += st["count_lt_neg5e4"]
            norm_any_lt_1e3 += st["count_lt_neg1e3"]
            if st["count_lt_neg5e4"] > 0 or i in (1, len(n_frames) - 1):
                norm_pair_stats.append(st)

        # 2. Method C cross-cycle same-load Step-1-Hold AND within-cycle Step-2 increments
        mc_cycles = data["mc_cycles"]
        cross_cycle_transitions = []
        within_cycle_step2 = []

        for idx_c, cyc in enumerate(mc_cycles):
            c_num = int(cyc["cycle"])
            c_el = int(cyc["num_phys_elements"])
            c_cx = np.asarray(cyc["cx"], dtype=np.float64)
            c_cy = np.asarray(cyc["cy"], dtype=np.float64)
            frames = cyc["frames"]

            # Within-cycle Step-2 increments
            step2_frames = [fr for fr in frames if "Step-2" in str(fr.get("step", ""))]
            worst_s2_drop = 0.0
            s2_lt_1e4 = 0
            s2_lt_1e3 = 0
            s2_worst_detail = None
            for j in range(1, len(step2_frames)):
                fp, fc = step2_frames[j - 1], step2_frames[j]
                dp = dense_sdv1(fp, c_el)
                dc = dense_sdv1(fc, c_el)
                st = compute_excursion_stats(dp, dc, c_cx, c_cy)
                s2_lt_1e4 += st["count_lt_neg1e4"]
                s2_lt_1e3 += st["count_lt_neg1e3"]
                if st["min_delta"] < worst_s2_drop:
                    worst_s2_drop = st["min_delta"]
                    s2_worst_detail = {
                        "transition": f"{fp.get('label')} -> {fc.get('label')}",
                        "u2_prev": fp.get("u2"),
                        "u2_cur": fc.get("u2"),
                        **st,
                    }
            within_cycle_step2.append({
                "cycle": c_num,
                "num_phys_elements": c_el,
                "step2_frame_pairs": max(0, len(step2_frames) - 1),
                "total_excursions_lt_neg1e4": s2_lt_1e4,
                "total_excursions_lt_neg1e3": s2_lt_1e3,
                "worst_min_delta": round(worst_s2_drop, 6),
                "worst_pair": s2_worst_detail,
            })

            # Cross-cycle Donor Terminal -> Receiver Step-1-Hold
            if idx_c > 0:
                prev_cyc = mc_cycles[idx_c - 1]
                p_el = int(prev_cyc["num_phys_elements"])
                p_cx = np.asarray(prev_cyc["cx"], dtype=np.float64)
                p_cy = np.asarray(prev_cyc["cy"], dtype=np.float64)
                donor_term = prev_cyc["frames"][-1]
                recv_hold = frames[0]
                recv_term = frames[-1]

                d_donor = dense_sdv1(donor_term, p_el)
                d_recv_hold = dense_sdv1(recv_hold, c_el)
                d_recv_term = dense_sdv1(recv_term, c_el)

                identical_mesh = bool(
                    p_el == c_el
                    and np.max(np.abs(p_cx - c_cx)) < 1e-9
                    and np.max(np.abs(p_cy - c_cy)) < 1e-9
                )
                if identical_mesh:
                    d_mapped = d_donor
                    max_map_dist = 0.0
                    mean_map_dist = 0.0
                    mapping_kind = "IDENTICAL_MESH_1TO1_CENTROID"
                else:
                    d_mapped, map_dists = slit_guarded_nearest_map(
                        p_cx, p_cy, d_donor, c_cx, c_cy, slit_y=slit_y, slit_a0=slit_a0
                    )
                    max_map_dist = float(np.max(map_dists))
                    mean_map_dist = float(np.mean(map_dists))
                    mapping_kind = "NONMATCHING_SLIT_GUARDED_NEAREST_CENTROID" if slit_y is not None else "NONMATCHING_NEAREST_CENTROID"

                hold_stats = compute_excursion_stats(d_mapped, d_recv_hold, c_cx, c_cy)
                term_stats = compute_excursion_stats(d_mapped, d_recv_term, c_cx, c_cy)

                rf_donor = float(donor_term["rf2"])
                rf_hold = float(recv_hold["rf2"])
                rf_jump_pct = ((rf_hold - rf_donor) / rf_donor) * 100.0 if rf_donor else 0.0
                dmax_donor = float(donor_term["max_d"])
                dmax_hold = float(recv_hold["max_d"])
                dmax_term = float(recv_term["max_d"])

                cross_cycle_transitions.append({
                    "transition": f"C{prev_cyc['cycle']} -> C{c_num}",
                    "donor_elements": p_el,
                    "receiver_elements": c_el,
                    "identical_mesh": identical_mesh,
                    "mapping_kind": mapping_kind,
                    "max_centroid_map_dist_mm": round(max_map_dist, 6),
                    "mean_centroid_map_dist_mm": round(mean_map_dist, 6),
                    "hold_u2_mm": recv_hold["u2"],
                    "donor_u2_mm": donor_term["u2"],
                    "donor_rf2_kn": rf_donor,
                    "hold_rf2_kn": rf_hold,
                    "hold_rf2_jump_pct": round(rf_jump_pct, 4),
                    "global_d_max_donor": dmax_donor,
                    "global_d_max_step1_hold": dmax_hold,
                    "global_d_max_step1_delta": round(dmax_hold - dmax_donor, 6),
                    "global_d_max_step1_gate_pass": dmax_hold >= dmax_donor - 1e-4,
                    "global_d_max_cycle_terminal": dmax_term,
                    "global_d_max_cycle_terminal_gate_pass": dmax_term >= dmax_donor - 1e-4,
                    "pointwise_step1_hold_vs_donor": hold_stats,
                    "pointwise_cycle_terminal_vs_donor": term_stats,
                })

        # 3. Direct comparison: Method C terminal vs Standard Normal at nearest available u2
        # Map Method C terminal SDV1 onto standard normal centroids for common-location correlation
        mc_term_cyc = mc_cycles[-1]
        mc_term_fr = mc_term_cyc["frames"][-1]
        mc_term_u2 = float(mc_term_fr["u2"])
        norm_nearest_fr = min(n_frames, key=lambda fr: abs(float(fr["u2"]) - mc_term_u2))
        d_norm_near = dense_sdv1(norm_nearest_fr, n_el)
        d_mc_term = dense_sdv1(mc_term_fr, int(mc_term_cyc["num_phys_elements"]))
        d_mc_on_norm, _ = slit_guarded_nearest_map(
            np.asarray(mc_term_cyc["cx"], dtype=np.float64),
            np.asarray(mc_term_cyc["cy"], dtype=np.float64),
            d_mc_term,
            n_cx,
            n_cy,
            slit_y=slit_y,
            slit_a0=slit_a0,
        )
        both_active = (d_norm_near >= 0.01) | (d_mc_on_norm >= 0.01)
        l2_diff = float(np.sqrt(np.mean((d_norm_near[both_active] - d_mc_on_norm[both_active]) ** 2))) if np.any(both_active) else 0.0
        mae_diff = float(np.mean(np.abs(d_norm_near[both_active] - d_mc_on_norm[both_active]))) if np.any(both_active) else 0.0

        results[key] = {
            "label": label,
            "source_file": str(gz_path.relative_to(REPO_ROOT)).replace("\\", "/"),
            "source_sha256": file_sha256(gz_path),
            "normal_job": data["normal_job"],
            "normal_type": data["normal_type"],
            "normal_phys_elements": n_el,
            "mc_job": data["mc_job"],
            "mc_type": data["mc_type"],
            "sparse_export_limitation": "Element-averaged SDV1 exported for elements >= 0.01 only, rounded to 1e-4 and clamped to [0,1]; nodal d and GP H not stored in .json.gz.",
            "normal_baseline_irreversibility": {
                "frame_pairs_checked": max(0, len(n_frames) - 1),
                "worst_min_delta": round(norm_worst_drop, 6),
                "total_excursions_lt_neg1e4": norm_any_lt_1e4,
                "total_excursions_lt_neg5e4": norm_any_lt_5e4,
                "total_excursions_lt_neg1e3": norm_any_lt_1e3,
                "sampled_pair_details": norm_pair_stats,
            },
            "mc_cross_cycle_step1_hold_and_transfer": cross_cycle_transitions,
            "mc_within_cycle_step2_irreversibility": within_cycle_step2,
            "mc_vs_normal_matched_u2_damage_comparison": {
                "mc_terminal_u2_mm": mc_term_u2,
                "mc_terminal_rf2_kn": mc_term_fr["rf2"],
                "normal_matched_label": norm_nearest_fr.get("label"),
                "normal_matched_u2_mm": norm_nearest_fr.get("u2"),
                "normal_matched_rf2_kn": norm_nearest_fr.get("rf2"),
                "active_union_elements_on_normal_mesh": int(np.sum(both_active)),
                "mae_on_active_union": round(mae_diff, 6),
                "rmse_on_active_union": round(l2_diff, 6),
            },
        }
    return results


def read_energy_csv(csv_path: Path) -> List[Dict[str, Any]]:
    rows = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append({
                "step": int(r["Step"]),
                "inc": int(r["Increment"]),
                "total_time": float(r["TotalTime"]),
                "step_time": float(r["StepTime"]),
                "e_el": float(r["E_elastic_kNmm"]),
                "e_frac": float(r["E_fracture_kNmm"]),
                "e_tot": float(r["E_total_kNmm"]),
            })
    return rows


def audit_case3_job1_to_job5() -> Dict[str, Any]:
    """
    Audit authentic Case 3 multi-job HPC lineage:
      COARSE_JOB1 (1424711) -> JOB2 (1424772) -> JOB3 (1424778) -> JOB4 (1424780) -> JOB5 (1424783)
    plus PK_METHOD_C_CASE3_CYCLE1 (local/early test from COARSE_JOB1 Step-1).
    """
    transitions = [
        {
            "name": "JOB1_Step1 -> JOB2 (1424772)",
            "donor_inp": CASE3_DIR / "PK_METHOD_C_CASE3_COARSE_JOB1.inp",
            "donor_state": CASE3_DIR / "donor_case3_step1_state.json",
            "donor_energy_csv": CASE3_DIR / "uel_energy_balance.csv",
            "donor_energy_filter": ("step", 1),  # Step-1 end (u2=0.0500 mm)
            "recv_inp": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp",
            "recv_energy_csv": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2_uel_energy_balance.csv",
            "donor_dat": CASE3_DIR / "PK_METHOD_C_CASE3_COARSE_JOB1.dat",
            "recv_dat": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.dat",
            "hold_u2_mm": 0.0500,
        },
        {
            "name": "JOB1_Step1 -> CYCLE1_ALT",
            "donor_inp": CASE3_DIR / "PK_METHOD_C_CASE3_COARSE_JOB1.inp",
            "donor_state": CASE3_DIR / "donor_case3_step1_state.json",
            "donor_energy_csv": CASE3_DIR / "uel_energy_balance.csv",
            "donor_energy_filter": ("step", 1),
            "recv_inp": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE1.inp",
            "recv_energy_csv": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE1_uel_energy_balance.csv",
            "donor_dat": CASE3_DIR / "PK_METHOD_C_CASE3_COARSE_JOB1.dat",
            "recv_dat": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE1.dat",
            "hold_u2_mm": 0.0500,
        },
        {
            "name": "JOB2 (1424772) -> JOB3 (1424778)",
            "donor_inp": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp",
            "donor_state": CASE3_DIR / "donor_case3_cycle1_state.json",
            "donor_energy_csv": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2_uel_energy_balance.csv",
            "donor_energy_filter": ("last", None),
            "recv_inp": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE2_REFINED_JOB3.inp",
            "recv_energy_csv": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE2_REFINED_JOB3_uel_energy_balance.csv",
            "donor_dat": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.dat",
            "recv_dat": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE2_REFINED_JOB3.dat",
            "hold_u2_mm": 0.052451,
        },
        {
            "name": "JOB3 (1424778) -> JOB4 (1424780)",
            "donor_inp": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE2_REFINED_JOB3.inp",
            "donor_state": CASE3_DIR / "donor_case3_cycle2_state.json",
            "donor_energy_csv": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE2_REFINED_JOB3_uel_energy_balance.csv",
            "donor_energy_filter": ("last", None),
            "recv_inp": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4.inp",
            "recv_energy_csv": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4_uel_energy_balance.csv",
            "donor_dat": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE2_REFINED_JOB3.dat",
            "recv_dat": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4.dat",
            "hold_u2_mm": 0.056073,
        },
        {
            "name": "JOB4 (1424780) -> JOB5 (1424783)",
            "donor_inp": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4.inp",
            "donor_state": CASE3_DIR / "donor_case3_cycle3_state.json",
            "donor_energy_csv": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4_uel_energy_balance.csv",
            "donor_energy_filter": ("last", None),
            "recv_inp": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE4_REFINED_JOB5.inp",
            "recv_energy_csv": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE4_REFINED_JOB5_uel_energy_balance.csv",
            "donor_dat": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4.dat",
            "recv_dat": CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE4_REFINED_JOB5.dat",
            "hold_u2_mm": 0.056835,
        },
    ]

    mesh_cache: Dict[Path, Dict[str, Any]] = {}
    state_cache: Dict[Path, Dict[str, Any]] = {}
    gc = 0.00228
    l0 = 0.285

    def get_mesh(p: Path) -> Dict[str, Any]:
        if p not in mesh_cache:
            mesh_cache[p] = parse_inp_with_ic(p)
        return mesh_cache[p]

    def get_state(p: Path) -> Dict[str, Any]:
        if p not in state_cache:
            with open(p, "r", encoding="utf-8") as f:
                state_cache[p] = json.load(f)
        return state_cache[p]

    def parse_dat_rp_rows(dat_path: Path) -> List[Tuple[int, int, float, float]]:
        import re
        step_inc_re = re.compile(r"STEP\s+(\d+)\s+INCREMENT\s+(\d+)")
        inc_sum_re = re.compile(r"INCREMENT\s+(\d+)\s+SUMMARY")
        cur_step = 1
        cur_inc = 0
        out = []
        with open(dat_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                m1 = step_inc_re.search(line)
                if m1:
                    cur_step, cur_inc = int(m1.group(1)), int(m1.group(2))
                    continue
                m2 = inc_sum_re.search(line)
                if m2:
                    cur_inc = int(m2.group(1))
                    continue
                s = line.strip().split()
                if len(s) >= 3 and s[0] == "999999":
                    try:
                        out.append((cur_step, cur_inc, abs(float(s[1])), abs(float(s[2]))))
                    except ValueError:
                        pass
        return out

    out_transitions = []
    for tr in transitions:
        d_mesh = get_mesh(tr["donor_inp"])
        r_mesh = get_mesh(tr["recv_inp"])
        d_st = get_state(tr["donor_state"])

        d_nodes = d_mesh["nodes"]
        r_nodes = r_mesh["nodes"]
        r_ic = r_mesh["ic_svars"]

        # 1. Exact energy comparison from authentic uel_energy_balance.csv
        d_erows = read_energy_csv(tr["donor_energy_csv"])
        r_erows = read_energy_csv(tr["recv_energy_csv"])
        if tr["donor_energy_filter"][0] == "step":
            s_num = tr["donor_energy_filter"][1]
            d_e_ref = [r for r in d_erows if r["step"] == s_num][-1]
        else:
            d_e_ref = d_erows[-1]
        r_e_s1 = [r for r in r_erows if r["step"] == 1][0]

        # Check within-cycle Step-2 fracture energy monotonicity on receiver
        r_s2_rows = [r for r in r_erows if r["step"] == 2]
        min_step2_de_frac = 0.0
        for j in range(1, len(r_s2_rows)):
            min_step2_de_frac = min(min_step2_de_frac, r_s2_rows[j]["e_frac"] - r_s2_rows[j - 1]["e_frac"])

        # RF2 continuity from .dat
        d_rp = parse_dat_rp_rows(tr["donor_dat"])
        r_rp = parse_dat_rp_rows(tr["recv_dat"])
        if tr["donor_energy_filter"][0] == "step":
            s_num = tr["donor_energy_filter"][1]
            d_rf_row = [r for r in d_rp if r[0] == s_num][-1]
        else:
            d_rf_row = d_rp[-1]
        r_rf_s1_row = [r for r in r_rp if r[0] == 1][0]
        rf_jump_pct = ((r_rf_s1_row[3] - d_rf_row[3]) / d_rf_row[3]) * 100.0

        # 2. Pointwise comparison of ACTUAL *INITIAL CONDITIONS, TYPE=SOLUTION seeded in receiver .inp
        # against donor state evaluated at the exact same physical coordinates!
        r_elem_centroids = []
        r_elem_areas = []
        r_seed_d_avg = []
        for eid in sorted(r_mesh["quads"].keys()):
            coords = [r_nodes[n] for n in r_mesh["quads"][eid]]
            r_elem_centroids.append(elem_centroid(coords))
            r_elem_areas.append(poly_area(coords))
            r_seed_d_avg.append(r_ic[eid][12])  # SVARS(13) = D_AVG
        for eid in sorted(r_mesh["tris"].keys()):
            coords = [r_nodes[n] for n in r_mesh["tris"][eid]]
            r_elem_centroids.append(elem_centroid(coords))
            r_elem_areas.append(poly_area(coords))
            r_seed_d_avg.append(r_ic[eid][12])

        r_areas_arr = np.asarray(r_elem_areas, dtype=np.float64)
        r_seed_d_arr = np.asarray(r_seed_d_avg, dtype=np.float64)

        # Receiver GP coordinates and actual seeded SVARS H
        r_gp_pts = []
        r_gp_weights = []
        r_seed_h = []
        for eid in sorted(r_mesh["quads"].keys()):
            coords = [r_nodes[n] for n in r_mesh["quads"][eid]]
            area = poly_area(coords)
            sv = r_ic[eid]
            # SVARS(9..12) = H1..H4 (0-indexed 8..11)
            for gp_i, (xi, eta) in enumerate(c3_orch.QUAD_GP_LOCAL):
                N = c3_orch.quad_nodal_shape_functions(xi, eta)
                gx = sum(N[k] * coords[k][0] for k in range(4))
                gy = sum(N[k] * coords[k][1] for k in range(4))
                r_gp_pts.append((gx, gy))
                r_gp_weights.append(0.25 * area)
                r_seed_h.append(sv[8 + gp_i])
        for eid in sorted(r_mesh["tris"].keys()):
            coords = [r_nodes[n] for n in r_mesh["tris"][eid]]
            area = poly_area(coords)
            sv = r_ic[eid]
            r_gp_pts.append(elem_centroid(coords))
            r_gp_weights.append(area)
            r_seed_h.append(sv[6])  # SVARS(7) for 1-GP triangle

        r_gp_w_arr = np.asarray(r_gp_weights, dtype=np.float64)
        r_seed_h_arr = np.asarray(r_seed_h, dtype=np.float64)
        n_rc = len(r_elem_centroids)
        comb_d, comb_h, comb_cd = eval_donor_d_and_h_at_points(
            d_mesh, d_st["d_nodal"], d_st["h_gp"], r_elem_centroids + r_gp_pts
        )
        donor_d_at_rc = comb_d[:n_rc]
        cdist_elem = comb_cd[:n_rc]
        donor_h_at_rgp = comb_h[n_rc:]
        cdist_gp = comb_cd[n_rc:]

        d_elem_stats = compute_excursion_stats(
            donor_d_at_rc, r_seed_d_arr,
            cx=np.asarray([p[0] for p in r_elem_centroids]),
            cy=np.asarray([p[1] for p in r_elem_centroids]),
        )
        h_diff = r_seed_h_arr - donor_h_at_rgp
        active_h = (donor_h_at_rgp >= 1e-4) | (r_seed_h_arr >= 1e-4)
        worst_h_idx = int(np.argmin(h_diff))
        print(f"  [job1-5] {tr['name']} done ({len(r_gp_pts)} GPs, uncontained_elem={int(np.sum(cdist_elem > 1e-5))}, uncontained_gp={int(np.sum(cdist_gp > 1e-5))})", flush=True)

        # Area integrals on donor mesh vs receiver mesh
        d_nodal_norm = {int(k): float(v) for k, v in d_st["d_nodal"].items()}
        h_gp_norm = {}
        for k, v in d_st["h_gp"].items():
            a, b = k.split("_", 1)
            h_gp_norm[(int(a), int(b))] = float(v)

        donor_int_d = 0.0
        donor_int_d2 = 0.0
        donor_int_h = 0.0
        donor_area_tot = 0.0
        for eid, conn in d_mesh["quads"].items():
            area = poly_area([d_nodes[n] for n in conn])
            d_avg = sum(d_nodal_norm.get(n, 0.0) for n in conn) / 4.0
            h_avg = sum(h_gp_norm.get((eid, k), 0.0) for k in range(1, 5)) / 4.0
            donor_area_tot += area
            donor_int_d += area * d_avg
            donor_int_d2 += area * (d_avg ** 2)
            donor_int_h += area * h_avg
        for eid, conn in d_mesh["tris"].items():
            area = poly_area([d_nodes[n] for n in conn])
            d_avg = sum(d_nodal_norm.get(n, 0.0) for n in conn) / 3.0
            h_avg = h_gp_norm.get((eid, 1), 0.0)
            donor_area_tot += area
            donor_int_d += area * d_avg
            donor_int_d2 += area * (d_avg ** 2)
            donor_int_h += area * h_avg

        recv_int_d = float(np.sum(r_areas_arr * r_seed_d_arr))
        recv_int_d2 = float(np.sum(r_areas_arr * (r_seed_d_arr ** 2)))
        recv_int_h = float(np.sum(r_gp_w_arr * r_seed_h_arr))
        recv_area_tot = float(np.sum(r_areas_arr))

        # Local bulk AT2 term (Gc/(2*l0)) * int d^2 dA (excluding gradient term)
        donor_efrac_local_only = (gc / (2.0 * l0)) * donor_int_d2
        recv_efrac_local_only = (gc / (2.0 * l0)) * recv_int_d2

        de_el_pct = ((r_e_s1["e_el"] - d_e_ref["e_el"]) / d_e_ref["e_el"]) * 100.0
        de_frac_pct = ((r_e_s1["e_frac"] - d_e_ref["e_frac"]) / d_e_ref["e_frac"]) * 100.0
        de_tot_pct = ((r_e_s1["e_tot"] - d_e_ref["e_tot"]) / d_e_ref["e_tot"]) * 100.0

        out_transitions.append({
            "transition": tr["name"],
            "hold_u2_mm": tr["hold_u2_mm"],
            "donor_inp_sha256": file_sha256(tr["donor_inp"]),
            "donor_state_sha256": file_sha256(tr["donor_state"]),
            "recv_inp_sha256": file_sha256(tr["recv_inp"]),
            "donor_step_cutoff": f"{d_st.get('step_name')} frame {d_st.get('frame_idx')} step_time={d_st.get('step_time')}",
            "donor_elements": len(d_mesh["quads"]) + len(d_mesh["tris"]),
            "receiver_elements": len(r_mesh["quads"]) + len(r_mesh["tris"]),
            "step1_rf2_continuity": {
                "donor_rf2_kn": round(d_rf_row[3], 6),
                "recv_step1_rf2_kn": round(r_rf_s1_row[3], 6),
                "delta_pct": round(rf_jump_pct, 4),
                "gate_5pct_pass": abs(rf_jump_pct) <= 5.0,
            },
            "step1_energy_continuity": {
                "donor_e_el_knmm": d_e_ref["e_el"],
                "recv_step1_e_el_knmm": r_e_s1["e_el"],
                "delta_e_el_pct": round(de_el_pct, 4),
                "donor_e_frac_knmm": d_e_ref["e_frac"],
                "recv_step1_e_frac_knmm": r_e_s1["e_frac"],
                "delta_e_frac_pct": round(de_frac_pct, 4),
                "donor_gamma_mm": round(d_e_ref["e_frac"] / gc, 6),
                "recv_gamma_mm": round(r_e_s1["e_frac"] / gc, 6),
                "donor_e_tot_knmm": d_e_ref["e_tot"],
                "recv_step1_e_tot_knmm": r_e_s1["e_tot"],
                "delta_e_tot_pct": round(de_tot_pct, 4),
                "within_5pct_band_e_tot": abs(de_tot_pct) <= 5.0,
                "within_5pct_band_e_frac": abs(de_frac_pct) <= 5.0,
                "within_cycle_step2_min_de_frac_knmm": round(min_step2_de_frac, 10),
                "within_cycle_step2_e_frac_monotone": min_step2_de_frac >= -1e-12,
            },
            "seeded_element_damage_vs_donor_at_same_coords": {
                **d_elem_stats,
                "uncontained_centroids_count": int(np.sum(cdist_elem > 1e-5)),
            },
            "seeded_gp_history_vs_donor_at_same_coords": {
                "n_gps": len(r_gp_pts),
                "n_active_ge_1e4": int(np.sum(active_h)),
                "donor_h_max_mpa": round(float(max(donor_h_at_rgp)), 6),
                "recv_seed_h_max_mpa": round(float(np.max(r_seed_h_arr)), 6),
                "min_delta_h_mpa": round(float(np.min(h_diff)), 6),
                "max_delta_h_mpa": round(float(np.max(h_diff)), 6),
                "mae_active_mpa": round(float(np.mean(np.abs(h_diff[active_h]))), 6) if np.any(active_h) else 0.0,
                "rmse_active_mpa": round(float(np.sqrt(np.mean(h_diff[active_h] ** 2))), 6) if np.any(active_h) else 0.0,
                "worst_drop_xy_mm": [round(r_gp_pts[worst_h_idx][0], 4), round(r_gp_pts[worst_h_idx][1], 4)],
                "worst_drop_donor_h_mpa": round(float(donor_h_at_rgp[worst_h_idx]), 6),
                "worst_drop_seed_h_mpa": round(float(r_seed_h_arr[worst_h_idx]), 6),
            },
            "domain_area_integrals": {
                "donor_area_mm2": round(donor_area_tot, 4),
                "recv_area_mm2": round(recv_area_tot, 4),
                "donor_int_d_mm2": round(donor_int_d, 6),
                "recv_int_d_mm2": round(recv_int_d, 6),
                "delta_int_d_pct": round(((recv_int_d - donor_int_d) / donor_int_d) * 100.0, 4) if donor_int_d else 0.0,
                "donor_int_h_kN": round(donor_int_h, 6),
                "recv_int_h_kN": round(recv_int_h, 6),
                "delta_int_h_pct": round(((recv_int_h - donor_int_h) / donor_int_h) * 100.0, 4) if donor_int_h else 0.0,
                "donor_local_d2_efrac_knmm": round(donor_efrac_local_only, 6),
                "recv_local_d2_efrac_knmm": round(recv_efrac_local_only, 6),
                "delta_local_d2_efrac_pct": round(((recv_efrac_local_only - donor_efrac_local_only) / donor_efrac_local_only) * 100.0, 4) if donor_efrac_local_only else 0.0,
            },
        })

    return {
        "lineage": "Case 3 early 5-job HPC sequence (COARSE_JOB1 1424711 -> JOB2 1424772 -> JOB3 1424778 -> JOB4 1424780 -> JOB5 1424783) plus CYCLE1",
        "limitation": "Early broad-corridor series terminated at Step-2 dt_min cutback (u2=0.0500..0.0576 mm) rather than severance; provides complete donor/receiver decks, *INITIAL CONDITIONS, TYPE=SOLUTION, and uel_energy_balance.csv across 4 sequential remesh cycles.",
        "transitions": out_transitions,
    }


def audit_case3_phase1b_c48_to_c52() -> Dict[str, Any]:
    """
    Audit exact production Case 3 transfer operators (transfer_nodal_fields, transfer_gp_history)
    and net cross-cycle irreversibility across C48 -> C49 -> C50 -> C51 -> C52 using full
    donor/receiver meshes and full nodal/GP states.
    """
    p1b = CASE3_DIR / "phase1b_wake_preserving_validation"
    p1d = CASE3_DIR / "phase1d_hold_force_investigation"
    full = CASE3_DIR / "local_windows_full_run"

    cycles = [
        (48, p1d / "PK_METHOD_C_CASE3_CYCLE48_PHYS.inp", full / "PK_METHOD_C_CASE3_CYCLE48_state.json"),
        (49, p1b / "PK_METHOD_C_CASE3_CYCLE49_PHYS.inp", p1b / "PK_METHOD_C_CASE3_CYCLE49_state.json"),
        (50, p1b / "PK_METHOD_C_CASE3_CYCLE50_PHYS.inp", p1b / "PK_METHOD_C_CASE3_CYCLE50_state.json"),
        (51, p1b / "PK_METHOD_C_CASE3_CYCLE51_PHYS.inp", p1b / "PK_METHOD_C_CASE3_CYCLE51_state.json"),
        (52, p1b / "PK_METHOD_C_CASE3_CYCLE52_PHYS.inp", p1b / "PK_METHOD_C_CASE3_CYCLE52_state.json"),
    ]

    parsed = [(c, inp_p, st_p, parse_inp_with_ic(inp_p), json.loads(st_p.read_text(encoding="utf-8"))) for c, inp_p, st_p in cycles]

    transitions = []
    for i in range(1, len(parsed)):
        dc, d_inp, d_stp, d_mesh, d_st = parsed[i - 1]
        rc, r_inp, r_stp, r_mesh, r_st = parsed[i]

        d_nodes = d_mesh["nodes"]
        r_nodes = r_mesh["nodes"]

        # Run exact production transfer operators (smaller spatial bin_size=0.4 mm preserves exact results at higher speed)
        _, recip_d_map = c3_orch.transfer_nodal_fields(d_mesh, d_st["u_nodal"], d_st["d_nodal"], r_mesh, bin_size=0.4)
        recip_h_map = c3_orch.transfer_gp_history(d_mesh, d_st["h_gp"], r_mesh, bin_size=0.4)
        print(f"  [phase1b] C{dc} -> C{rc} done", flush=True)

        # Compare operator output against actual receiver Step-2 terminal state at exact receiver nodes/GPs
        r_nids = sorted(r_nodes.keys())
        r_xy = [r_nodes[n] for n in r_nids]
        r_d_mapped = np.asarray([recip_d_map[n] for n in r_nids], dtype=np.float64)
        r_d_term = np.asarray([float(r_st["d_nodal"][str(n)]) for n in r_nids], dtype=np.float64)

        nodal_irrev = compute_excursion_stats(
            r_d_mapped, r_d_term,
            cx=np.asarray([p[0] for p in r_xy]),
            cy=np.asarray([p[1] for p in r_xy]),
        )

        # Also check GP history operator preservation & cycle net irreversibility
        r_gp_keys = []
        r_gp_pts = []
        r_gp_w = []
        r_h_mapped = []
        r_h_term = []
        r_h_gp_norm = {}
        for k, v in r_st["h_gp"].items():
            a, b = k.split("_", 1)
            r_h_gp_norm[(int(a), int(b))] = float(v)

        for eid in sorted(r_mesh["quads"].keys()):
            coords = [r_nodes[n] for n in r_mesh["quads"][eid]]
            area = poly_area(coords)
            for gp_i, (xi, eta) in enumerate(c3_orch.QUAD_GP_LOCAL, start=1):
                N = c3_orch.quad_nodal_shape_functions(xi, eta)
                r_gp_pts.append((sum(N[k] * coords[k][0] for k in range(4)), sum(N[k] * coords[k][1] for k in range(4))))
                r_gp_w.append(0.25 * area)
                r_h_mapped.append(recip_h_map[(eid, gp_i)])
                r_h_term.append(r_h_gp_norm[(eid, gp_i)])
                r_gp_keys.append((eid, gp_i))
        for eid in sorted(r_mesh["tris"].keys()):
            coords = [r_nodes[n] for n in r_mesh["tris"][eid]]
            area = poly_area(coords)
            r_gp_pts.append(elem_centroid(coords))
            r_gp_w.append(area)
            r_h_mapped.append(recip_h_map[(eid, 1)])
            r_h_term.append(r_h_gp_norm[(eid, 1)])
            r_gp_keys.append((eid, 1))

        r_h_map_arr = np.asarray(r_h_mapped, dtype=np.float64)
        r_h_term_arr = np.asarray(r_h_term, dtype=np.float64)
        r_gp_w_arr = np.asarray(r_gp_w, dtype=np.float64)
        h_diff = r_h_term_arr - r_h_map_arr
        worst_h_idx = int(np.argmin(h_diff))

        # Donor integral vs mapped integral
        d_d_norm = {int(k): float(v) for k, v in d_st["d_nodal"].items()}
        d_h_norm = {}
        for k, v in d_st["h_gp"].items():
            a, b = k.split("_", 1)
            d_h_norm[(int(a), int(b))] = float(v)

        donor_int_d = 0.0
        donor_int_h = 0.0
        for eid, conn in d_mesh["quads"].items():
            area = poly_area([d_nodes[n] for n in conn])
            donor_int_d += area * (sum(d_d_norm.get(n, 0.0) for n in conn) / 4.0)
            donor_int_h += area * (sum(d_h_norm.get((eid, k), 0.0) for k in range(1, 5)) / 4.0)
        for eid, conn in d_mesh["tris"].items():
            area = poly_area([d_nodes[n] for n in conn])
            donor_int_d += area * (sum(d_d_norm.get(n, 0.0) for n in conn) / 3.0)
            donor_int_h += area * d_h_norm.get((eid, 1), 0.0)

        mapped_int_d = 0.0
        for eid, conn in r_mesh["quads"].items():
            area = poly_area([r_nodes[n] for n in conn])
            mapped_int_d += area * (sum(recip_d_map.get(n, 0.0) for n in conn) / 4.0)
        for eid, conn in r_mesh["tris"].items():
            area = poly_area([r_nodes[n] for n in conn])
            mapped_int_d += area * (sum(recip_d_map.get(n, 0.0) for n in conn) / 3.0)
        mapped_int_h = float(np.sum(r_gp_w_arr * r_h_map_arr))

        donor_h_max = float(max(d_h_norm.values()))
        mapped_h_max = float(np.max(r_h_map_arr))

        transitions.append({
            "transition": f"C{dc} -> C{rc}",
            "donor_u2_mm": d_st.get("terminal_u2"),
            "recv_terminal_u2_mm": r_st.get("terminal_u2"),
            "donor_inp_sha256": file_sha256(d_inp),
            "donor_state_sha256": file_sha256(d_stp),
            "recv_inp_sha256": file_sha256(r_inp),
            "recv_state_sha256": file_sha256(r_stp),
            "donor_nodes": len(d_nodes),
            "receiver_nodes": len(r_nodes),
            "operator_integral_conservation": {
                "donor_int_d_mm2": round(donor_int_d, 6),
                "mapped_int_d_mm2": round(mapped_int_d, 6),
                "delta_int_d_pct": round(((mapped_int_d - donor_int_d) / donor_int_d) * 100.0, 4),
                "donor_int_h_kN": round(donor_int_h, 4),
                "mapped_int_h_kN": round(mapped_int_h, 4),
                "delta_int_h_pct": round(((mapped_int_h - donor_int_h) / donor_int_h) * 100.0, 4),
                "donor_h_max_mpa": round(donor_h_max, 4),
                "mapped_h_max_mpa": round(mapped_h_max, 4),
                "h_max_ratio": round(mapped_h_max / donor_h_max, 6) if donor_h_max else 1.0,
            },
            "cycle_net_nodal_d_vs_mapped_donor": nodal_irrev,
            "cycle_net_gp_h_vs_mapped_donor": {
                "n_gps": len(r_gp_pts),
                "min_delta_h_mpa": round(float(np.min(h_diff)), 6),
                "max_delta_h_mpa": round(float(np.max(h_diff)), 6),
                "count_h_drop_gt_1e2_mpa": int(np.sum(h_diff < -1e-2)),
                "count_h_drop_gt_1_mpa": int(np.sum(h_diff < -1.0)),
                "worst_h_drop_xy_mm": [round(r_gp_pts[worst_h_idx][0], 4), round(r_gp_pts[worst_h_idx][1], 4)],
                "worst_h_mapped_mpa": round(float(r_h_map_arr[worst_h_idx]), 6),
                "worst_h_term_mpa": round(float(r_h_term_arr[worst_h_idx]), 6),
            },
        })

    return {
        "lineage": "Case 3 C48 (local_windows_full_run + phase1d mesh) -> C49..C52 (phase1b_wake_preserving_validation)",
        "limitation": "phase1b saved Step-2-Advance terminal states without Step-1-Hold ODB snapshots or uel_energy_balance.csv; comparisons evaluate transfer-operator conservation and net cross-cycle (Step-1 + Step-2) pointwise irreversibility.",
        "transitions": transitions,
    }


def audit_case3_hpc_1425070_odb() -> Dict[str, Any]:
    if not CASE3_ODB_GZ_DEFAULT.exists():
        return {"status": "MISSING", "expected_path": str(CASE3_ODB_GZ_DEFAULT)}
    with gzip.open(CASE3_ODB_GZ_DEFAULT, "rt", encoding="utf-8") as f:
        d3 = json.load(f)

    cycs = sorted(d3["mc_cycles"], key=lambda x: x["cycle"])
    consecutive = []
    for i in range(1, len(cycs)):
        p = cycs[i - 1]
        c = cycs[i]
        is_adjacent = (c["cycle"] == p["cycle"] + 1)
        p_fr = p["frames"][-1]
        c_fr = c["frames"][-1]
        p_cx = np.asarray(p["cx"], dtype=np.float64)
        p_cy = np.asarray(p["cy"], dtype=np.float64)
        c_cx = np.asarray(c["cx"], dtype=np.float64)
        c_cy = np.asarray(c["cy"], dtype=np.float64)
        dp = dense_sdv1(p_fr, int(p["num_phys_elements"]))
        dc = dense_sdv1(c_fr, int(c["num_phys_elements"]))

        same = bool(len(p_cx) == len(c_cx) and np.max(np.abs(p_cx - c_cx)) < 1e-9 and np.max(np.abs(p_cy - c_cy)) < 1e-9)
        if same:
            d_map = dp
        else:
            d_map, _ = slit_guarded_nearest_map(p_cx, p_cy, dp, c_cx, c_cy, slit_y=70.0, slit_a0=10.0)
        st = compute_excursion_stats(d_map, dc, c_cx, c_cy)
        consecutive.append({
            "transition": f"C{p['cycle']} -> C{c['cycle']}",
            "adjacent_cycles": is_adjacent,
            "same_mesh": same,
            "donor_u2_mm": p_fr["u2"],
            "recv_u2_mm": c_fr["u2"],
            **st,
        })

    return {
        "source_file": str(CASE3_ODB_GZ_DEFAULT),
        "source_sha256": file_sha256(CASE3_ODB_GZ_DEFAULT),
        "mc_job": d3.get("mc_job"),
        "normal_job": d3.get("normal_job"),
        "saved_cycles": [c["cycle"] for c in cycs],
        "limitation": "Extracted subset of 18 cycles (missing cycles 7,9,11,13,15,17,23..59); no Step-1-Hold frames and no uel_energy_balance.csv stored for 1425070.",
        "cycle_transitions": consecutive,
    }


def main() -> None:
    print("Starting cases125_regen_odb_audit...", flush=True)
    r_125 = audit_cases125_regen_odbs()
    print("Completed cases125_regen_odb_audit.", flush=True)
    r_j15 = audit_case3_job1_to_job5()
    print("Completed case3_early_5job_energy_and_ic_audit.", flush=True)
    r_p1b = audit_case3_phase1b_c48_to_c52()
    print("Completed case3_phase1b_c48_to_c52_audit.", flush=True)
    r_1425070 = audit_case3_hpc_1425070_odb()
    print("Completed case3_hpc_1425070_odb_audit.", flush=True)
    report = {
        "audit_id": "METHOD-C-TRANSFER-IRREVERSIBILITY-ENERGY-OFFLINE-AUDIT-20261206",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "uel_sha256_root": file_sha256(REPO_ROOT / "models" / "pandey_kumar_mode1" / "f42_mixed_uel.for"),
        "uel_sha256_case3_frozen": file_sha256(CASE3_DIR / "f42_mixed_uel.for"),
        "thresholds_used": {
            "step1_rf2_continuity_pct": 5.0,
            "global_dmax_zero_healing_tol": 1e-4,
            "pointwise_sdv1_quantization_note": "1e-4 rounding and 0.01 sparse floor in damage_odb_regen extracts",
            "energy_continuity_reference_pct": 5.0,
        },
        "cases125_regen_odb_audit": r_125,
        "case3_early_5job_energy_and_ic_audit": r_j15,
        "case3_phase1b_c48_to_c52_audit": r_p1b,
        "case3_hpc_1425070_odb_audit": r_1425070,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(
        json.dumps(report, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)),
        encoding="utf-8",
    )
    print(f"Wrote {OUT_JSON} ({OUT_JSON.stat().st_size} bytes)", flush=True)


if __name__ == "__main__":
    main()
