#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Offline audit of Method C pointwise damage/history transfer, damage irreversibility,
and cross-cycle energy continuity from authentic repository and extracted HPC artifacts.

No new solver jobs, no invented fields, and no invented acceptance gates.
Preserved cycle screening checks (Eq. ch4-gates / orchestrator):
  - Step-1 boundary force continuity: |Delta RF2| <= 5.0%
  - Global zero-healing proxy: d_max_next >= d_max_prev - 1e-4

Energy continuity conventions:
  - No universal supervisor-approved 5% acceptance gate exists for E_tot or E_frac.
  - +/-5% and +/-1% bands are reported as descriptive comparisons (with Case 3
    JOB3..JOB5 receipts recording a nominal 5% E_frac check where JOB5 was flagged
    DISCLOSED_PARAMETER_DEVIATION due to a deliberate Gc change 0.00270 -> 0.00228,
    and FINAL_THESIS_TOLERANCE_POLICY.md listing <= 1% pending supervisor review).
"""

from __future__ import annotations

import argparse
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
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import case3_single_job_orchestrator as c3_orch  # noqa: E402
from scripts.state_transfer.isoparametric_gp_transfer import (  # noqa: E402
    transfer_isoparametric_gp_history,
)

CASE3_ODB_GZ_DEFAULT = Path(
    r"C:\Users\pruth\.gemini\antigravity-cli\brain\d88ecaeb-b136-418d-8457-b755a4321a47\scratch\case3_odb_comparison_data.json.gz"
)

DAMAGE_REGEN_DIR = REPO_ROOT / "results" / "validation" / "damage_odb_regen"
CASE3_DIR = REPO_ROOT / "models" / "pandey_kumar_mode1" / "290_method_c_case3"
OUT_JSON_V1 = REPO_ROOT / "results" / "validation" / "method_c_transfer_irreversibility_energy_audit.json"
OUT_JSON = REPO_ROOT / "results" / "validation" / "method_c_transfer_irreversibility_energy_audit_v2.json"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def parse_inp_with_ic(inp_path: Path) -> Dict[str, Any]:
    """Parse physical mesh (nodes, quads, tris), *UEL PROPERTY, and *INITIAL CONDITIONS, TYPE=SOLUTION."""
    nodes: Dict[int, Tuple[float, float]] = {}
    quads: Dict[int, List[int]] = {}
    tris: Dict[int, List[int]] = {}
    ic_svars: Dict[int, List[float]] = {}
    uel_prop_blocks: Dict[str, List[float]] = {}

    sec = None
    cur_ic_eid: Optional[int] = None
    cur_ic_vals: List[float] = []
    cur_uel_elset: Optional[str] = None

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
                elif u.startswith("*UEL PROPERTY"):
                    sec = "uel_prop"
                    cur_uel_elset = u
                    for tok in u.split(","):
                        tok_s = tok.strip()
                        if tok_s.startswith("ELSET="):
                            cur_uel_elset = tok_s.split("=", 1)[1].strip()
                    uel_prop_blocks.setdefault(cur_uel_elset, [])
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
            elif sec == "uel_prop" and cur_uel_elset is not None:
                uel_prop_blocks[cur_uel_elset].extend(float(x) for x in parts)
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

    uel_props: Optional[Dict[str, float]] = None
    for vals in uel_prop_blocks.values():
        if len(vals) >= 5:
            uel_props = {
                "l0": float(vals[0]),
                "gc": float(vals[1]),
                "E": float(vals[2]),
                "nu": float(vals[3]),
                "k": float(vals[4]),
            }
            break

    return {
        "nodes": nodes,
        "quads": quads,
        "tris": tris,
        "ic_svars": ic_svars,
        "uel_props": uel_props,
    }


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


def normalize_donor_fields(
    donor_d_nodal: Dict[Any, Any],
    donor_h_gp: Dict[Any, Any],
) -> Tuple[Dict[int, float], Dict[Tuple[int, int], float]]:
    """Normalize donor nodal damage and GP history keys to (int) and (int, int) without defaulting missing keys."""
    d_nodal_norm = {int(k): float(v) for k, v in donor_d_nodal.items()}
    h_gp_norm: Dict[Tuple[int, int], float] = {}
    for k, v in donor_h_gp.items():
        if isinstance(k, str):
            if "_" in k:
                a, b = k.split("_", 1)
                h_gp_norm[(int(a), int(b))] = float(v)
            elif "," in k:
                a, b = k.split(",", 1)
                h_gp_norm[(int(a), int(b))] = float(v)
        elif isinstance(k, tuple) and len(k) >= 2:
            h_gp_norm[(int(k[0]), int(k[1]))] = float(v)
    return d_nodal_norm, h_gp_norm


def validate_donor_fields_completeness(
    donor_mesh: Dict[str, Any],
    donor_d_nodal: Dict[Any, Any],
    donor_h_gp: Dict[Any, Any],
) -> Dict[str, Any]:
    """Explicitly audit donor nodal d and GP H completeness and finiteness across all donor nodes and elements."""
    d_nodal_norm, h_gp_norm = normalize_donor_fields(donor_d_nodal, donor_h_gp)
    d_nodes = donor_mesh["nodes"]
    d_quads = donor_mesh["quads"]
    d_tris = donor_mesh["tris"]

    missing_nodal_d: List[int] = []
    nonfinite_nodal_d: List[int] = []
    for nid in d_nodes.keys():
        if nid not in d_nodal_norm:
            missing_nodal_d.append(int(nid))
        elif not math.isfinite(d_nodal_norm[nid]):
            nonfinite_nodal_d.append(int(nid))

    missing_quad_gp_h: List[Tuple[int, int]] = []
    invalid_gp_h: List[Tuple[int, int]] = []
    for eid in d_quads.keys():
        for k in range(1, 5):
            key = (int(eid), k)
            if key not in h_gp_norm:
                missing_quad_gp_h.append(key)
            else:
                val = h_gp_norm[key]
                if not math.isfinite(val) or val < 0.0:
                    invalid_gp_h.append(key)

    missing_tri_gp_h: List[Tuple[int, int]] = []
    for eid in d_tris.keys():
        k1 = (int(eid), 1)
        k0 = (int(eid), 0)
        key = k1 if k1 in h_gp_norm else (k0 if k0 in h_gp_norm else None)
        if key is None:
            missing_tri_gp_h.append(k1)
        else:
            val = h_gp_norm[key]
            if not math.isfinite(val) or val < 0.0:
                invalid_gp_h.append(key)

    complete = (
        len(missing_nodal_d) == 0
        and len(missing_quad_gp_h) == 0
        and len(missing_tri_gp_h) == 0
        and len(nonfinite_nodal_d) == 0
        and len(invalid_gp_h) == 0
    )
    return {
        "complete": complete,
        "donor_nodes_checked": len(d_nodes),
        "donor_quads_checked": len(d_quads),
        "donor_tris_checked": len(d_tris),
        "missing_nodal_d_count": len(missing_nodal_d),
        "missing_quad_gp_h_count": len(missing_quad_gp_h),
        "missing_tri_gp_h_count": len(missing_tri_gp_h),
        "nonfinite_nodal_d_count": len(nonfinite_nodal_d),
        "invalid_gp_h_count": len(invalid_gp_h),
        "sample_missing_nodal_d": missing_nodal_d[:5],
        "sample_missing_quad_gp_h": missing_quad_gp_h[:5],
        "sample_missing_tri_gp_h": missing_tri_gp_h[:5],
    }


def eval_donor_d_and_h_at_points_with_audit(
    donor_mesh: Dict[str, Any],
    donor_d_nodal: Dict[Any, float],
    donor_h_gp: Dict[Any, float],
    query_points: List[Tuple[float, float]],
    slit_y: float = 70.0,
    slit_a0: float = 10.0,
    bin_size: float = 0.35,
    strict_completeness: bool = True,
    fail_on_unmatched: bool = True,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, Dict[str, Any]]:
    """
    Evaluate donor nodal damage d_h(x) (exact shape functions inside containing donor cell)
    and donor GP history H(x) (exact isoparametric GP reconstruction inside containing quad,
    cell-constant 1-GP value for triangle) at arbitrary physical query points.

    Validates donor field completeness and exposes containment, fallback, and unmatched counts.
    """
    completeness = validate_donor_fields_completeness(donor_mesh, donor_d_nodal, donor_h_gp)
    if strict_completeness and not completeness["complete"]:
        raise KeyError(
            f"Incomplete or invalid donor fields: "
            f"missing_d={completeness['missing_nodal_d_count']}, "
            f"missing_quad_h={completeness['missing_quad_gp_h_count']}, "
            f"missing_tri_h={completeness['missing_tri_gp_h_count']}, "
            f"nonfinite_d={completeness['nonfinite_nodal_d_count']}, "
            f"invalid_h={completeness['invalid_gp_h_count']}"
        )

    d_nodes = donor_mesh["nodes"]
    d_quads = donor_mesh["quads"]
    d_tris = donor_mesh["tris"]
    d_nodal_norm, h_gp_norm = normalize_donor_fields(donor_d_nodal, donor_h_gp)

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

    def _eval_candidates(cand_list, px, py, require_contained: bool = True):
        best_eid = None
        best_conn = None
        best_xi = 0.0
        best_eta = 0.0
        best_l = (0.0, 0.0, 0.0)
        best_cd = float("inf")
        best_c2 = float("inf")
        for deid, xmin, xmax, ymin, ymax, cx, cy, conn in cand_list:
            if require_contained and not (xmin - 1e-5 <= px <= xmax + 1e-5 and ymin - 1e-5 <= py <= ymax + 1e-5):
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
            if require_contained and cd > 1e-5:
                continue
            c2 = (px - cx) ** 2 + (py - cy) ** 2
            if (cd < best_cd - 1e-12) or (abs(cd - best_cd) <= 1e-12 and c2 < best_c2):
                best_cd = cd
                best_c2 = c2
                best_eid = deid
                best_conn = conn
                best_xi = xi
                best_eta = eta
                best_l = l_tup
                if require_contained and cd < 1e-10:
                    break
        return best_eid, best_conn, best_xi, best_eta, best_l, best_cd

    n_q = len(query_points)
    out_d = np.full(n_q, np.nan, dtype=np.float64)
    out_h = np.full(n_q, np.nan, dtype=np.float64)
    out_cdist = np.full(n_q, float("inf"), dtype=np.float64)

    direct_bin_hits = 0
    ring_bin_hits = 0
    kdtree_fallback_hits = 0
    full_fallback_hits = 0
    unmatched_indices: List[int] = []
    missing_d_lookups = 0
    missing_h_lookups = 0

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
        best_eid, best_conn, best_xi, best_eta, best_l, best_cd = _eval_candidates(
            direct_cand, px, py, require_contained=True
        )
        if best_eid is not None:
            direct_bin_hits += 1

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
            best_eid, best_conn, best_xi, best_eta, best_l, best_cd = _eval_candidates(
                cand, px, py, require_contained=True
            )
            if best_eid is not None:
                ring_bin_hits += 1

        # Bounded cKDTree fallback (k=32 nearest donor centroids) with full scan safety fallback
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
                fb_cand = [fb_items[int(idx)] for idx in idxs]
                best_eid, best_conn, best_xi, best_eta, best_l, best_cd = _eval_candidates(
                    fb_cand, px, py, require_contained=False
                )
                if best_eid is not None:
                    kdtree_fallback_hits += 1
                elif len(fb_items) > k:
                    best_eid, best_conn, best_xi, best_eta, best_l, best_cd = _eval_candidates(
                        fb_items, px, py, require_contained=False
                    )
                    if best_eid is not None:
                        full_fallback_hits += 1

        if best_eid is not None:
            if len(best_conn) == 4:
                cxi = max(-1.0, min(1.0, best_xi))
                ceta = max(-1.0, min(1.0, best_eta))
                N = c3_orch.quad_nodal_shape_functions(cxi, ceta)
                d_vals_cell = []
                for nid in best_conn:
                    if nid not in d_nodal_norm:
                        missing_d_lookups += 1
                        if strict_completeness:
                            raise KeyError(f"Missing donor nodal d for node {nid}")
                        d_vals_cell.append(0.0)
                    else:
                        d_vals_cell.append(d_nodal_norm[nid])
                d_val = sum(N[i] * d_vals_cell[i] for i in range(4))

                gp_h = []
                for k in range(1, 5):
                    gkey = (best_eid, k)
                    if gkey not in h_gp_norm:
                        missing_h_lookups += 1
                        if strict_completeness:
                            raise KeyError(f"Missing donor GP H for {gkey}")
                        gp_h.append(0.0)
                    else:
                        gp_h.append(h_gp_norm[gkey])
                h_interp = 0.0
                for k, (xik, etak) in enumerate(c3_orch.QUAD_GP_LOCAL):
                    Mk = 0.25 * (1.0 + 3.0 * xik * cxi) * (1.0 + 3.0 * etak * ceta)
                    h_interp += Mk * gp_h[k]
                h_val = max(0.0, max(min(gp_h), min(max(gp_h), h_interp)))
            else:
                lt = best_l[0] + best_l[1] + best_l[2]
                ws = [x / lt if lt > 0 else 1.0 / 3.0 for x in best_l]
                d_vals_cell = []
                for nid in best_conn:
                    if nid not in d_nodal_norm:
                        missing_d_lookups += 1
                        if strict_completeness:
                            raise KeyError(f"Missing donor nodal d for node {nid}")
                        d_vals_cell.append(0.0)
                    else:
                        d_vals_cell.append(d_nodal_norm[nid])
                d_val = sum(ws[i] * d_vals_cell[i] for i in range(3))

                tkey = (best_eid, 1) if (best_eid, 1) in h_gp_norm else ((best_eid, 0) if (best_eid, 0) in h_gp_norm else None)
                if tkey is None:
                    missing_h_lookups += 1
                    if strict_completeness:
                        raise KeyError(f"Missing donor tri GP H for element {best_eid}")
                    h_val = 0.0
                else:
                    h_val = max(0.0, h_gp_norm[tkey])
            out_d[qi] = max(0.0, min(1.0, d_val))
            out_h[qi] = h_val
            out_cdist[qi] = best_cd
        else:
            unmatched_indices.append(qi)
            if fail_on_unmatched:
                raise ValueError(f"Unmatched query point at index {qi}: ({px}, {py})")

    matched_mask = np.isfinite(out_cdist)
    contained_count = int(np.sum(matched_mask & (out_cdist <= 1e-5)))
    uncontained_count = int(np.sum(~matched_mask | (out_cdist > 1e-5)))
    unmatched_count = len(unmatched_indices)
    max_cdist = float(np.max(out_cdist[matched_mask])) if np.any(matched_mask) else float("inf")
    audit_meta = {
        "n_queries": n_q,
        "completeness": completeness,
        "direct_bin_hits": direct_bin_hits,
        "ring_bin_hits": ring_bin_hits,
        "kdtree_fallback_hits": kdtree_fallback_hits,
        "full_fallback_hits": full_fallback_hits,
        "fallback_total_count": kdtree_fallback_hits + full_fallback_hits,
        "contained_count": contained_count,
        "uncontained_count": uncontained_count,
        "unmatched_count": unmatched_count,
        "coverage_pct": (100.0 * contained_count / n_q) if n_q > 0 else 100.0,
        "matched_pct": (100.0 * (n_q - unmatched_count) / n_q) if n_q > 0 else 100.0,
        "max_cdist": max_cdist if unmatched_count == 0 else float("inf"),
        "missing_donor_d_lookups": missing_d_lookups,
        "missing_donor_h_lookups": missing_h_lookups,
    }
    return out_d, out_h, out_cdist, audit_meta


def eval_donor_d_and_h_at_points(
    donor_mesh: Dict[str, Any],
    donor_d_nodal: Dict[Any, float],
    donor_h_gp: Dict[Any, float],
    query_points: List[Tuple[float, float]],
    slit_y: float = 70.0,
    slit_a0: float = 10.0,
    bin_size: float = 0.35,
    strict_completeness: bool = True,
    fail_on_unmatched: bool = True,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compatibility wrapper returning (d_vals, h_vals, c_dists) with strict completeness/unmatched guards."""
    out_d, out_h, out_cdist, _ = eval_donor_d_and_h_at_points_with_audit(
        donor_mesh=donor_mesh,
        donor_d_nodal=donor_d_nodal,
        donor_h_gp=donor_h_gp,
        query_points=query_points,
        slit_y=slit_y,
        slit_a0=slit_a0,
        bin_size=bin_size,
        strict_completeness=strict_completeness,
        fail_on_unmatched=fail_on_unmatched,
    )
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
    """Compute pointwise excursion stats with consistent active-mask numerators and explicit all-point counts."""
    diff = next_arr - prev_arr
    active_mask = (prev_arr >= active_thresh) | (next_arr >= active_thresh)
    n_points = int(len(diff))
    n_active = int(np.sum(active_mask))
    min_diff = float(np.min(diff)) if diff.size else 0.0
    max_diff = float(np.max(diff)) if diff.size else 0.0
    worst_idx = int(np.argmin(diff)) if diff.size else 0

    all_neg_1e4 = int(np.sum(diff < -1e-4))
    all_neg_5e4 = int(np.sum(diff < -5e-4))
    all_neg_1e3 = int(np.sum(diff < -1e-3))
    all_neg_1e2 = int(np.sum(diff < -1e-2))

    # Active-mask numerators and Mean L1 / L2 over active mask
    if n_active > 0:
        adiff = diff[active_mask]
        mae_active = float(np.mean(np.abs(adiff)))
        rmse_active = float(np.sqrt(np.mean(adiff ** 2)))
        act_neg_1e4 = int(np.sum(adiff < -1e-4))
        act_neg_5e4 = int(np.sum(adiff < -5e-4))
        act_neg_1e3 = int(np.sum(adiff < -1e-3))
        act_neg_1e2 = int(np.sum(adiff < -1e-2))
    else:
        mae_active = 0.0
        rmse_active = 0.0
        act_neg_1e4 = 0
        act_neg_5e4 = 0
        act_neg_1e3 = 0
        act_neg_1e2 = 0

    res = {
        "n_points": n_points,
        "n_active_ge_0p01": n_active,
        "min_delta": round(min_diff, 6),
        "max_delta": round(max_diff, 6),
        "min_delta_unrounded": min_diff,
        "max_delta_unrounded": max_diff,
        "mae_active": round(mae_active, 6),
        "rmse_active": round(rmse_active, 6),
        "mae_active_unrounded": mae_active,
        "rmse_active_unrounded": rmse_active,
        # Active-mask numerators matching pct_active denominator n_active
        "count_lt_neg1e4": act_neg_1e4,
        "pct_active_lt_neg1e4": round(100.0 * act_neg_1e4 / max(1, n_active), 4),
        "count_lt_neg5e4": act_neg_5e4,
        "count_lt_neg1e3": act_neg_1e3,
        "pct_active_lt_neg1e3": round(100.0 * act_neg_1e3 / max(1, n_active), 4),
        "count_lt_neg1e2": act_neg_1e2,
        # Explicit all-point and inactive-point counts for transparency vs v1
        "all_count_lt_neg1e4": all_neg_1e4,
        "all_count_lt_neg5e4": all_neg_5e4,
        "all_count_lt_neg1e3": all_neg_1e3,
        "all_count_lt_neg1e2": all_neg_1e2,
        "inactive_count_lt_neg1e4": all_neg_1e4 - act_neg_1e4,
        "inactive_count_lt_neg5e4": all_neg_5e4 - act_neg_5e4,
        "inactive_count_lt_neg1e3": all_neg_1e3 - act_neg_1e3,
        "inactive_count_lt_neg1e2": all_neg_1e2 - act_neg_1e2,
        "pct_all_lt_neg1e4": round(100.0 * all_neg_1e4 / max(1, n_points), 4),
        "pct_all_lt_neg1e3": round(100.0 * all_neg_1e3 / max(1, n_points), 4),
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

        d_props = d_mesh.get("uel_props")
        r_props = r_mesh.get("uel_props")
        if not d_props or not r_props:
            raise ValueError(f"Missing *UEL PROPERTY in {tr['name']}: donor={d_props}, recv={r_props}")
        donor_gc = float(d_props["gc"])
        donor_l0 = float(d_props["l0"])
        recv_gc = float(r_props["gc"])
        recv_l0 = float(r_props["l0"])
        gc_changed = abs(recv_gc - donor_gc) > 1e-12

        d_nodes = d_mesh["nodes"]
        r_nodes = r_mesh["nodes"]
        r_ic = r_mesh["ic_svars"]

        # Explicit receiver *INITIAL CONDITIONS completeness check
        missing_recv_ic = []
        short_recv_ic = []
        for eid in list(r_mesh["quads"].keys()) + list(r_mesh["tris"].keys()):
            if eid not in r_ic:
                missing_recv_ic.append(eid)
            elif len(r_ic[eid]) < 18:
                short_recv_ic.append(eid)
        if missing_recv_ic or short_recv_ic:
            raise KeyError(
                f"Incomplete receiver IC in {tr['name']}: missing={len(missing_recv_ic)}, short={len(short_recv_ic)}"
            )

        # 1. Exact energy comparison from authentic uel_energy_balance.csv with Step-1 row/endpoint checks
        d_erows = read_energy_csv(tr["donor_energy_csv"])
        r_erows = read_energy_csv(tr["recv_energy_csv"])
        if tr["donor_energy_filter"][0] == "step":
            s_num = tr["donor_energy_filter"][1]
            d_s_rows = [r for r in d_erows if r["step"] == s_num]
            if not d_s_rows:
                raise ValueError(f"No donor energy CSV rows for step {s_num} in {tr['name']}")
            d_e_ref = d_s_rows[-1]
            if abs(d_e_ref["step_time"] - 1.0) > 1e-6:
                raise ValueError(f"Donor Step {s_num} energy CSV endpoint step_time={d_e_ref['step_time']} != 1.0")
        else:
            if not d_erows:
                raise ValueError(f"Empty donor energy CSV in {tr['name']}")
            d_e_ref = d_erows[-1]

        r_s1_rows = [r for r in r_erows if r["step"] == 1]
        if not r_s1_rows:
            raise ValueError(f"No receiver Step 1 energy CSV rows in {tr['name']}")
        r_e_s1 = r_s1_rows[-1]
        if abs(r_e_s1["step_time"] - 1.0) > 1e-6:
            raise ValueError(f"Receiver Step 1 energy CSV endpoint step_time={r_e_s1['step_time']} != 1.0")
        recv_step1_first_eq_last = (r_s1_rows[0] == r_s1_rows[-1])

        # Check within-cycle Step-2 fracture energy monotonicity on receiver
        r_s2_rows = [r for r in r_erows if r["step"] == 2]
        min_step2_de_frac = 0.0
        for j in range(1, len(r_s2_rows)):
            min_step2_de_frac = min(min_step2_de_frac, r_s2_rows[j]["e_frac"] - r_s2_rows[j - 1]["e_frac"])

        # RF2 continuity from .dat with Step-1 row/endpoint check
        d_rp = parse_dat_rp_rows(tr["donor_dat"])
        r_rp = parse_dat_rp_rows(tr["recv_dat"])
        if tr["donor_energy_filter"][0] == "step":
            s_num = tr["donor_energy_filter"][1]
            d_rp_s = [r for r in d_rp if r[0] == s_num]
            if not d_rp_s:
                raise ValueError(f"No donor .dat RP rows for step {s_num} in {tr['name']}")
            d_rf_row = d_rp_s[-1]
        else:
            d_rf_row = d_rp[-1]
        r_rp_s1 = [r for r in r_rp if r[0] == 1]
        if not r_rp_s1:
            raise ValueError(f"No receiver .dat RP rows for step 1 in {tr['name']}")
        r_rf_s1_row = r_rp_s1[-1]
        recv_dat_s1_first_eq_last = (r_rp_s1[0] == r_rp_s1[-1])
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

        donor_d_at_rc, _, cdist_elem, elem_audit_meta = eval_donor_d_and_h_at_points_with_audit(
            d_mesh, d_st["d_nodal"], d_st["h_gp"], r_elem_centroids,
            strict_completeness=True, fail_on_unmatched=True,
        )
        _, donor_h_at_rgp, cdist_gp, gp_audit_meta = eval_donor_d_and_h_at_points_with_audit(
            d_mesh, d_st["d_nodal"], d_st["h_gp"], r_gp_pts,
            strict_completeness=True, fail_on_unmatched=True,
        )

        d_elem_stats = compute_excursion_stats(
            donor_d_at_rc, r_seed_d_arr,
            cx=np.asarray([p[0] for p in r_elem_centroids]),
            cy=np.asarray([p[1] for p in r_elem_centroids]),
        )
        h_diff = r_seed_h_arr - donor_h_at_rgp
        active_h = (donor_h_at_rgp >= 1e-4) | (r_seed_h_arr >= 1e-4)
        worst_h_idx = int(np.argmin(h_diff))
        max_abs_h_idx = int(np.argmax(np.abs(h_diff)))
        mae_h_active_raw = float(np.mean(np.abs(h_diff[active_h]))) if np.any(active_h) else 0.0
        rmse_h_active_raw = float(np.sqrt(np.mean(h_diff[active_h] ** 2))) if np.any(active_h) else 0.0
        max_abs_h_raw = float(np.max(np.abs(h_diff))) if h_diff.size else 0.0
        min_dh_raw = float(np.min(h_diff)) if h_diff.size else 0.0
        max_dh_raw = float(np.max(h_diff)) if h_diff.size else 0.0

        print(
            f"  [job1-5] {tr['name']} done ({len(r_gp_pts)} GPs, "
            f"uncontained_elem={elem_audit_meta['uncontained_count']}, "
            f"uncontained_gp={gp_audit_meta['uncontained_count']}, "
            f"max|dH|={max_abs_h_raw:.3e})",
            flush=True,
        )

        # Area integrals on donor mesh vs receiver mesh (strict key lookups, validated above)
        d_nodal_norm, h_gp_norm = normalize_donor_fields(d_st["d_nodal"], d_st["h_gp"])

        donor_int_d = 0.0
        donor_int_d2 = 0.0
        donor_int_h = 0.0
        donor_area_tot = 0.0
        for eid, conn in d_mesh["quads"].items():
            area = poly_area([d_nodes[n] for n in conn])
            d_avg = sum(d_nodal_norm[n] for n in conn) / 4.0
            h_avg = sum(h_gp_norm[(eid, k)] for k in range(1, 5)) / 4.0
            donor_area_tot += area
            donor_int_d += area * d_avg
            donor_int_d2 += area * (d_avg ** 2)
            donor_int_h += area * h_avg
        for eid, conn in d_mesh["tris"].items():
            area = poly_area([d_nodes[n] for n in conn])
            d_avg = sum(d_nodal_norm[n] for n in conn) / 3.0
            tkey = (eid, 1) if (eid, 1) in h_gp_norm else (eid, 0)
            h_avg = h_gp_norm[tkey]
            donor_area_tot += area
            donor_int_d += area * d_avg
            donor_int_d2 += area * (d_avg ** 2)
            donor_int_h += area * h_avg

        recv_int_d = float(np.sum(r_areas_arr * r_seed_d_arr))
        recv_int_d2 = float(np.sum(r_areas_arr * (r_seed_d_arr ** 2)))
        recv_int_h = float(np.sum(r_gp_w_arr * r_seed_h_arr))
        recv_area_tot = float(np.sum(r_areas_arr))

        # Local bulk AT2 term (Gc/(2*l0)) * int d^2 dA using ACTUAL per-deck Gc and l0 (excluding gradient term)
        donor_efrac_local_only = (donor_gc / (2.0 * donor_l0)) * donor_int_d2
        recv_efrac_local_only = (recv_gc / (2.0 * recv_l0)) * recv_int_d2

        de_el_pct = ((r_e_s1["e_el"] - d_e_ref["e_el"]) / d_e_ref["e_el"]) * 100.0
        de_frac_pct = ((r_e_s1["e_frac"] - d_e_ref["e_frac"]) / d_e_ref["e_frac"]) * 100.0
        de_tot_pct = ((r_e_s1["e_tot"] - d_e_ref["e_tot"]) / d_e_ref["e_tot"]) * 100.0

        donor_gamma = d_e_ref["e_frac"] / donor_gc
        recv_gamma = r_e_s1["e_frac"] / recv_gc
        d_gamma_pct = ((recv_gamma - donor_gamma) / donor_gamma) * 100.0 if donor_gamma else 0.0

        if gc_changed:
            nominal_e_frac_status = (
                "PASS" if abs(de_frac_pct) <= 5.0 else "GC_CHANGED_DISCLOSED_PARAMETER_DEVIATION"
            )
        else:
            nominal_e_frac_status = "PASS" if abs(de_frac_pct) <= 5.0 else "EXCEEDS_5PCT_SAME_GC"

        out_transitions.append({
            "transition": tr["name"],
            "hold_u2_mm": tr["hold_u2_mm"],
            "donor_inp_sha256": file_sha256(tr["donor_inp"]),
            "donor_state_sha256": file_sha256(tr["donor_state"]),
            "recv_inp_sha256": file_sha256(tr["recv_inp"]),
            "donor_step_cutoff": f"{d_st.get('step_name')} frame {d_st.get('frame_idx')} step_time={d_st.get('step_time')}",
            "donor_elements": len(d_mesh["quads"]) + len(d_mesh["tris"]),
            "receiver_elements": len(r_mesh["quads"]) + len(r_mesh["tris"]),
            "donor_gc_kn_per_mm": donor_gc,
            "recv_gc_kn_per_mm": recv_gc,
            "donor_l0_mm": donor_l0,
            "recv_l0_mm": recv_l0,
            "gc_changed_between_donor_and_recv": gc_changed,
            "csv_and_dat_endpoint_checks": {
                "donor_energy_csv_step": d_e_ref["step"],
                "donor_energy_csv_inc": d_e_ref["inc"],
                "donor_energy_csv_step_time": d_e_ref["step_time"],
                "recv_step1_energy_csv_row_count": len(r_s1_rows),
                "recv_step1_energy_csv_first_eq_last": recv_step1_first_eq_last,
                "recv_step1_energy_csv_step_time": r_e_s1["step_time"],
                "recv_step1_dat_rp_row_count": len(r_rp_s1),
                "recv_step1_dat_rp_first_eq_last": recv_dat_s1_first_eq_last,
            },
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
                "donor_gamma_mm2": round(donor_gamma, 6),
                "recv_gamma_mm2": round(recv_gamma, 6),
                "delta_gamma_pct": round(d_gamma_pct, 4),
                "donor_e_tot_knmm": d_e_ref["e_tot"],
                "recv_step1_e_tot_knmm": r_e_s1["e_tot"],
                "delta_e_tot_pct": round(de_tot_pct, 4),
                "descriptive_within_5pct_e_tot": abs(de_tot_pct) <= 5.0,
                "descriptive_within_5pct_e_frac": abs(de_frac_pct) <= 5.0,
                "descriptive_within_1pct_e_tot": abs(de_tot_pct) <= 1.0,
                "descriptive_within_1pct_e_frac": abs(de_frac_pct) <= 1.0,
                "descriptive_within_5pct_gamma": abs(d_gamma_pct) <= 5.0,
                "nominal_case3_receipt_5pct_e_frac_status": nominal_e_frac_status,
                "within_cycle_step2_min_de_frac_knmm": min_step2_de_frac,
                "within_cycle_step2_e_frac_monotone": min_step2_de_frac >= -1e-12,
            },
            "seeded_element_damage_vs_donor_at_same_coords": {
                **d_elem_stats,
                "donor_completeness": elem_audit_meta["completeness"],
                "contained_centroids_count": elem_audit_meta["contained_count"],
                "uncontained_centroids_count": elem_audit_meta["uncontained_count"],
                "unmatched_centroids_count": elem_audit_meta["unmatched_count"],
                "fallback_centroids_count": elem_audit_meta["fallback_total_count"],
                "direct_bin_centroids_hits": elem_audit_meta["direct_bin_hits"],
                "ring_bin_centroids_hits": elem_audit_meta["ring_bin_hits"],
                "centroid_coverage_pct": elem_audit_meta["coverage_pct"],
                "max_cdist_elem": elem_audit_meta["max_cdist"],
            },
            "seeded_gp_history_vs_donor_at_same_coords": {
                "n_gps": len(r_gp_pts),
                "n_active_ge_1e4": int(np.sum(active_h)),
                "donor_completeness": gp_audit_meta["completeness"],
                "contained_gps_count": gp_audit_meta["contained_count"],
                "uncontained_gps_count": gp_audit_meta["uncontained_count"],
                "unmatched_gps_count": gp_audit_meta["unmatched_count"],
                "fallback_gps_count": gp_audit_meta["fallback_total_count"],
                "direct_bin_gps_hits": gp_audit_meta["direct_bin_hits"],
                "ring_bin_gps_hits": gp_audit_meta["ring_bin_hits"],
                "gp_coverage_pct": gp_audit_meta["coverage_pct"],
                "max_cdist_gp": gp_audit_meta["max_cdist"],
                "donor_h_max_mpa": float(max(donor_h_at_rgp)),
                "recv_seed_h_max_mpa": float(np.max(r_seed_h_arr)),
                "min_delta_h_mpa": min_dh_raw,
                "max_delta_h_mpa": max_dh_raw,
                "max_abs_delta_h_mpa": max_abs_h_raw,
                "mae_active_mpa": mae_h_active_raw,
                "rmse_active_mpa": rmse_h_active_raw,
                "worst_abs_xy_mm": [round(r_gp_pts[max_abs_h_idx][0], 4), round(r_gp_pts[max_abs_h_idx][1], 4)],
                "worst_drop_xy_mm": [round(r_gp_pts[worst_h_idx][0], 4), round(r_gp_pts[worst_h_idx][1], 4)],
                "worst_drop_donor_h_mpa": float(donor_h_at_rgp[worst_h_idx]),
                "worst_drop_seed_h_mpa": float(r_seed_h_arr[worst_h_idx]),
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
                "donor_local_d2_gamma_mm2": round((1.0 / (2.0 * donor_l0)) * donor_int_d2, 6),
                "recv_local_d2_gamma_mm2": round((1.0 / (2.0 * recv_l0)) * recv_int_d2, 6),
            },
        })

    return {
        "lineage": "Case 3 early 5-job HPC sequence (COARSE_JOB1 1424711 -> JOB2 1424772 -> JOB3 1424778 -> JOB4 1424780 -> JOB5 1424783) plus CYCLE1",
        "limitation": "Early broad-corridor series terminated at Step-2 dt_min cutback (u2=0.0500..0.0576 mm) rather than severance; JOB3 and JOB4 used Gc=0.00270 kN/mm whereas JOB1, JOB2, CYCLE1_ALT, and JOB5 used Gc=0.00228 kN/mm, confounding raw Delta E_frac across JOB2->JOB3 and JOB4->JOB5.",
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

        # Validate donor and receiver field completeness before calling operators
        d_comp = validate_donor_fields_completeness(d_mesh, d_st["d_nodal"], d_st["h_gp"])
        r_comp = validate_donor_fields_completeness(r_mesh, r_st["d_nodal"], r_st["h_gp"])
        if not d_comp["complete"] or not r_comp["complete"]:
            raise KeyError(f"Incomplete phase1b fields in C{dc}->C{rc}: donor={d_comp}, recv={r_comp}")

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
        _, r_h_gp_norm = normalize_donor_fields(r_st["d_nodal"], r_st["h_gp"])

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
            tkey = (eid, 1) if (eid, 1) in r_h_gp_norm else (eid, 0)
            r_h_term.append(r_h_gp_norm[tkey])
            r_gp_keys.append((eid, 1))

        r_h_map_arr = np.asarray(r_h_mapped, dtype=np.float64)
        r_h_term_arr = np.asarray(r_h_term, dtype=np.float64)
        r_gp_w_arr = np.asarray(r_gp_w, dtype=np.float64)
        h_diff = r_h_term_arr - r_h_map_arr
        worst_h_idx = int(np.argmin(h_diff))

        # Donor integral vs mapped integral (strict lookups, validated above)
        d_d_norm, d_h_norm = normalize_donor_fields(d_st["d_nodal"], d_st["h_gp"])

        donor_int_d = 0.0
        donor_int_h = 0.0
        for eid, conn in d_mesh["quads"].items():
            area = poly_area([d_nodes[n] for n in conn])
            donor_int_d += area * (sum(d_d_norm[n] for n in conn) / 4.0)
            donor_int_h += area * (sum(d_h_norm[(eid, k)] for k in range(1, 5)) / 4.0)
        for eid, conn in d_mesh["tris"].items():
            area = poly_area([d_nodes[n] for n in conn])
            donor_int_d += area * (sum(d_d_norm[n] for n in conn) / 3.0)
            tkey = (eid, 1) if (eid, 1) in d_h_norm else (eid, 0)
            donor_int_h += area * d_h_norm[tkey]

        mapped_int_d = 0.0
        for eid, conn in r_mesh["quads"].items():
            area = poly_area([r_nodes[n] for n in conn])
            mapped_int_d += area * (sum(recip_d_map[n] for n in conn) / 4.0)
        for eid, conn in r_mesh["tris"].items():
            area = poly_area([r_nodes[n] for n in conn])
            mapped_int_d += area * (sum(recip_d_map[n] for n in conn) / 3.0)
        mapped_int_h = float(np.sum(r_gp_w_arr * r_h_map_arr))

        donor_h_max = float(max(d_h_norm.values()))
        mapped_h_max = float(np.max(r_h_map_arr))
        min_dh_raw = float(np.min(h_diff))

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
            "donor_completeness": d_comp,
            "recv_completeness": r_comp,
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
                "min_delta_h_mpa": min_dh_raw,
                "max_delta_h_mpa": float(np.max(h_diff)),
                "count_h_drop_gt_0_mpa": int(np.sum(h_diff < 0.0)),
                "count_h_drop_gt_1e5_mpa": int(np.sum(h_diff < -1e-5)),
                "count_h_drop_gt_1e2_mpa": int(np.sum(h_diff < -1e-2)),
                "count_h_drop_gt_1_mpa": int(np.sum(h_diff < -1.0)),
                "strict_monotonicity_claimed": False,
                "measured_lower_bound_note": (
                    f"Measured min_delta_h={min_dh_raw:.3e} MPa (< 0; consistent with possible JSON/serialization precision limits, cause not isolated); "
                    "not claimed as strict mathematical monotonicity."
                ),
                "worst_h_drop_xy_mm": [round(r_gp_pts[worst_h_idx][0], 4), round(r_gp_pts[worst_h_idx][1], 4)],
                "worst_h_mapped_mpa": float(r_h_map_arr[worst_h_idx]),
                "worst_h_term_mpa": float(r_h_term_arr[worst_h_idx]),
            },
        })

    return {
        "lineage": "Case 3 C48 (local_windows_full_run + phase1d mesh) -> C49..C52 (phase1b_wake_preserving_validation)",
        "limitation": (
            "phase1b saved Step-2-Advance terminal states without Step-1-Hold ODB snapshots or uel_energy_balance.csv; "
            "comparisons evaluate transfer-operator conservation and net cross-cycle (Step-1 + Step-2) pointwise irreversibility. "
            "Note: c3_orch.transfer_gp_history divides 1-GP donor triangle H by 3 (range(1,4)) and uses unweighted 4-GP mean for receiver triangles inside donor quads (see operator_equivalence_audit)."
        ),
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


def compare_eval_with_production_operators() -> Dict[str, Any]:
    """
    Compare eval_donor_d_and_h_at_points (bin_size=0.35, direct-bin + k=32 cKDTree + full safety fallback)
    against both original production operators (bin_size=2.5, 3x3 + full scan):
      1. scripts/state_transfer/isoparametric_gp_transfer.py (used in JOB1..JOB5)
      2. c3_orch.transfer_nodal_fields and c3_orch.transfer_gp_history (used in phase1b / 1425070)
    on representative JOB3->JOB4 boundary, slit, hole, pin, tip, and triangle samples plus synthetic fallback cases.
    """
    dm = parse_inp_with_ic(CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE2_REFINED_JOB3.inp")
    rm = parse_inp_with_ic(CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4.inp")
    st = json.loads((CASE3_DIR / "donor_case3_cycle2_state.json").read_text(encoding="utf-8"))
    _, h_norm = normalize_donor_fields(st["d_nodal"], st["h_gp"])
    r_nodes = rm["nodes"]

    slit_pts = [(nid, xy) for nid, xy in r_nodes.items() if xy[0] <= 10.1 and abs(xy[1] - 70.0) <= 1.0][:150]
    hole_pts = [(nid, xy) for nid, xy in r_nodes.items() if abs(math.hypot(xy[0] - 36.5, xy[1] - 51.0) - 10.0) <= 0.5][:150]
    pin_pts = [
        (nid, xy) for nid, xy in r_nodes.items()
        if abs(math.hypot(xy[0] - 20.0, xy[1] - 20.0) - 5.0) <= 0.3
        or abs(math.hypot(xy[0] - 20.0, xy[1] - 100.0) - 5.0) <= 0.3
    ][:150]
    edge_pts = [
        (nid, xy) for nid, xy in r_nodes.items()
        if xy[0] <= 0.01 or xy[0] >= 64.99 or xy[1] <= 0.01 or xy[1] >= 119.99
    ][:150]
    tip_pts = [(nid, xy) for nid, xy in r_nodes.items() if 10.0 <= xy[0] <= 15.0 and 68.5 <= xy[1] <= 71.5][:200]
    sub_nodes = dict(slit_pts + hole_pts + pin_pts + edge_pts + tip_pts)
    sub_rmesh_d = {"nodes": sub_nodes, "quads": {}, "tris": {}}
    dummy_u = {k: (0.0, 0.0) for k in st["d_nodal"].keys()}
    _, prod_d = c3_orch.transfer_nodal_fields(dm, dummy_u, st["d_nodal"], sub_rmesh_d, bin_size=2.5)
    nids_ord = sorted(sub_nodes.keys())
    pts_ord = [sub_nodes[n] for n in nids_ord]
    eval_d, _, _, eval_d_meta = eval_donor_d_and_h_at_points_with_audit(
        dm, st["d_nodal"], st["h_gp"], pts_ord, strict_completeness=True, fail_on_unmatched=True
    )
    prod_d_arr = np.asarray([prod_d[n] for n in nids_ord], dtype=np.float64)
    dd = np.abs(eval_d - prod_d_arr)

    sub_rquads = {}
    for eid, conn in rm["quads"].items():
        cx = sum(r_nodes[n][0] for n in conn) / 4.0
        cy = sum(r_nodes[n][1] for n in conn) / 4.0
        if (
            (10.0 <= cx <= 15.0 and 68.5 <= cy <= 71.5)
            or (cx <= 10.2 and abs(cy - 70.0) <= 1.0)
            or abs(math.hypot(cx - 36.5, cy - 51.0) - 10.0) <= 0.5
            or cx <= 0.3 or cx >= 64.7 or cy <= 0.3 or cy >= 119.7
        ):
            sub_rquads[eid] = conn
            if len(sub_rquads) >= 250:
                break
    sub_rtris = dict(list(rm["tris"].items())[:250])
    sub_rmesh_gp = {"nodes": r_nodes, "quads": sub_rquads, "tris": sub_rtris}

    iso_res = transfer_isoparametric_gp_history(
        dm, h_norm, sub_rmesh_gp, limiter_mode="convex_clamp", slit_y=70.0, slit_a0=10.0, bin_size=2.5
    )
    iso_h_dict = iso_res["transferred_history_dict"]
    orch_h_dict = c3_orch.transfer_gp_history(dm, st["h_gp"], sub_rmesh_gp, bin_size=2.5)

    gp_pts = []
    iso_h_list = []
    orch_h_list = []
    for eid in sorted(sub_rquads.keys()):
        coords = [r_nodes[n] for n in sub_rquads[eid]]
        for gi, (xi, eta) in enumerate(c3_orch.QUAD_GP_LOCAL, start=1):
            N = c3_orch.quad_nodal_shape_functions(xi, eta)
            gp_pts.append((sum(N[k] * coords[k][0] for k in range(4)), sum(N[k] * coords[k][1] for k in range(4))))
            iso_h_list.append(iso_h_dict[(eid, gi)])
            orch_h_list.append(orch_h_dict[(eid, gi)])
    for eid in sorted(sub_rtris.keys()):
        coords = [r_nodes[n] for n in sub_rtris[eid]]
        gp_pts.append(elem_centroid(coords))
        iso_h_list.append(iso_h_dict[(eid, 1)])
        orch_h_list.append(orch_h_dict[(eid, 1)])

    _, eval_h, _, eval_h_meta = eval_donor_d_and_h_at_points_with_audit(
        dm, st["d_nodal"], st["h_gp"], gp_pts, strict_completeness=True, fail_on_unmatched=True
    )
    dh_iso = np.abs(eval_h - np.asarray(iso_h_list, dtype=np.float64))
    dh_orch = np.abs(eval_h - np.asarray(orch_h_list, dtype=np.float64))

    # Synthetic fallback case: query point slightly outside mesh (>1e-5 outside bbox)
    syn_mesh = {
        "nodes": {1: (0.0, 70.0), 2: (1.0, 70.0), 3: (1.0, 71.0), 4: (0.0, 71.0)},
        "quads": {1: [1, 2, 3, 4]},
        "tris": {},
    }
    syn_d = {1: 0.4, 2: 0.6, 3: 0.8, 4: 0.2}
    syn_h = {(1, 1): 1.0, (1, 2): 2.0, (1, 3): 4.0, (1, 4): 3.0}
    syn_rmesh = {"nodes": {10: (1.02, 70.5)}, "quads": {}, "tris": {}}
    _, syn_prod_d = c3_orch.transfer_nodal_fields(syn_mesh, {1: (0, 0), 2: (0, 0), 3: (0, 0), 4: (0, 0)}, syn_d, syn_rmesh, bin_size=2.5)
    syn_eval_d, syn_eval_h, syn_cd, syn_meta = eval_donor_d_and_h_at_points_with_audit(
        syn_mesh, syn_d, syn_h, [(1.02, 70.5)], slit_y=70.0, slit_a0=0.5, bin_size=0.35
    )
    syn_rmesh_gp = {"nodes": {10: (1.02, 70.2), 11: (1.05, 70.2), 12: (1.05, 70.8), 13: (1.02, 70.8)}, "quads": {1: [10, 11, 12, 13]}, "tris": {}}
    syn_orch_h = c3_orch.transfer_gp_history(syn_mesh, syn_h, syn_rmesh_gp, slit_y=70.0, slit_a0=0.5, bin_size=2.5)

    return {
        "job3_to_job4_representative_sample": {
            "nodal_d_vs_c3_orch_transfer_nodal_fields": {
                "n_points": len(pts_ord),
                "max_abs_diff": float(np.max(dd)),
                "count_gt_1e12": int(np.sum(dd > 1e-12)),
                "eval_audit_meta": eval_d_meta,
            },
            "gp_h_vs_isoparametric_gp_transfer": {
                "n_gps": len(gp_pts),
                "max_abs_diff_mpa": float(np.max(dh_iso)),
                "count_gt_1e12": int(np.sum(dh_iso > 1e-12)),
                "count_gt_1e9": int(np.sum(dh_iso > 1e-9)),
                "eval_audit_meta": eval_h_meta,
                "discrepancy_note": "Any ~1e-11 differences occur at shared element edges/nodes due to direct-bin cd<1e-10 early break vs center_dist tie-break.",
            },
            "gp_h_vs_c3_orch_transfer_gp_history": {
                "n_gps": len(gp_pts),
                "max_abs_diff_mpa": float(np.max(dh_orch)),
                "count_gt_1e12": int(np.sum(dh_orch > 1e-12)),
                "discrepancy_note": (
                    "Substantial discrepancy (up to 3x on donor triangles and unweighted-mean differences on receiver triangles inside donor quads) "
                    "because c3_orch.transfer_gp_history queries range(1,4) on 1-GP donor triangles (missing GPs 2,3 default to 0.0 -> H1/3) "
                    "and uses unweighted 4-GP mean for receiver triangles inside donor quads."
                ),
            },
        },
        "synthetic_outside_bbox_fallback_comparison": {
            "query_point": [1.02, 70.5],
            "eval_d": float(syn_eval_d[0]),
            "c3_orch_transfer_nodal_fields_d": float(syn_prod_d[10]),
            "eval_h": float(syn_eval_h[0]),
            "c3_orch_transfer_gp_history_outside_bbox_returns_zero": float(syn_orch_h[(1, 1)]),
            "eval_fallback_hits": syn_meta["fallback_total_count"],
            "eval_uncontained_count": syn_meta["uncontained_count"],
            "eval_cdist": float(syn_cd[0]),
            "discrepancy_note": (
                "For points >1e-5 outside all donor bboxes, c3_orch.transfer_gp_history fallback retains the bbox filter and returns 0.0, "
                "whereas c3_orch.transfer_nodal_fields and eval_donor_d_and_h_at_points fall back to the nearest donor element (with clamped xi,eta)."
            ),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Offline Method C transfer, irreversibility, and energy audit (v2)")
    parser.add_argument("--output", type=Path, default=OUT_JSON, help="Output JSON path (defaults to v2 path, preserving v1)")
    parser.add_argument("--skip-1425070", action="store_true", help="Skip scratch 1425070 ODB section")
    args = parser.parse_args()

    print("Starting cases125_regen_odb_audit...", flush=True)
    r_125 = audit_cases125_regen_odbs()
    print("Completed cases125_regen_odb_audit.", flush=True)
    r_j15 = audit_case3_job1_to_job5()
    print("Completed case3_early_5job_energy_and_ic_audit.", flush=True)
    r_p1b = audit_case3_phase1b_c48_to_c52()
    print("Completed case3_phase1b_c48_to_c52_audit.", flush=True)
    r_op = compare_eval_with_production_operators()
    print("Completed operator_equivalence_audit.", flush=True)
    r_1425070 = {"status": "SKIPPED_BY_FLAG"} if args.skip_1425070 else audit_case3_hpc_1425070_odb()
    print("Completed case3_hpc_1425070_odb_audit.", flush=True)

    report = {
        "audit_id": "METHOD-C-TRANSFER-IRREVERSIBILITY-ENERGY-OFFLINE-AUDIT-V2-20261206",
        "supersedes_v1_audit": str(OUT_JSON_V1.relative_to(REPO_ROOT)).replace("\\", "/"),
        "v1_preserved_sha256": file_sha256(OUT_JSON_V1) if OUT_JSON_V1.exists() else None,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "uel_sha256_root": file_sha256(REPO_ROOT / "models" / "pandey_kumar_mode1" / "f42_mixed_uel.for"),
        "uel_sha256_case3_frozen": file_sha256(CASE3_DIR / "f42_mixed_uel.for"),
        "thresholds_and_conventions": {
            "step1_rf2_continuity_pct": 5.0,
            "global_dmax_zero_healing_tol": 1e-4,
            "pointwise_sdv1_quantization_note": "1e-4 rounding and 0.01 sparse floor in damage_odb_regen extracts",
            "energy_descriptive_bands_pct": [1.0, 5.0],
            "energy_threshold_provenance_note": (
                "No universal supervisor-approved 5% acceptance gate exists for E_tot or E_frac. "
                "Case 3 JOB3..JOB5 receipts record a nominal 5% E_frac check (with JOB5 classified DISCLOSED_PARAMETER_DEVIATION due to Gc 0.00270->0.00228), "
                "and FINAL_THESIS_TOLERANCE_POLICY.md lists <=1% reconstructed-energy discontinuity pending supervisor review."
            ),
        },
        "cases125_regen_odb_audit": r_125,
        "case3_early_5job_energy_and_ic_audit": r_j15,
        "case3_phase1b_c48_to_c52_audit": r_p1b,
        "operator_equivalence_audit": r_op,
        "case3_hpc_1425070_odb_audit": r_1425070,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)),
        encoding="utf-8",
    )
    print(f"Wrote {args.output} ({args.output.stat().st_size} bytes)", flush=True)


if __name__ == "__main__":
    main()
