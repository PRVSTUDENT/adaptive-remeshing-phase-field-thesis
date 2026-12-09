"""Recorded Case 3 sampled common-point audit; offline port pending review.

Source: models/pandey_kumar_mode1/305_method_c_case3_stage_l_full_scale/stage_l_full_scale.py
SHA-256: 757A68BDF2694917D6B3176B83FD4E1E1BDAE02BF4579DAF74D45D8EB1870D74
Functions below are extracted without numerical changes.
"""
import math
import numpy as np

def _eval_fe_field_at_points(nodes, quads, tris, d_by_nid, pts_xy, bin_size=1.0):
    """
    Evaluate continuous finite-element nodal field d(x, y) at arbitrary physical points
    using exact isoparametric Q4 inverse mapping and T3 barycentric coordinates.
    """
    bins = {}
    elem_meta = {}

    def _add_elem(eid, etype, conn):
        xy = np.array([nodes[n] for n in conn], dtype=np.float64)
        dloc = np.array([float(d_by_nid[n]) for n in conn], dtype=np.float64)
        xmin, ymin = float(np.min(xy[:, 0])), float(np.min(xy[:, 1]))
        xmax, ymax = float(np.max(xy[:, 0])), float(np.max(xy[:, 1]))
        elem_meta[eid] = (etype, xy, dloc, xmin, xmax, ymin, ymax)
        ix0, ix1 = int(math.floor(xmin / bin_size)), int(math.floor(xmax / bin_size))
        iy0, iy1 = int(math.floor(ymin / bin_size)), int(math.floor(ymax / bin_size))
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                bins.setdefault((ix, iy), []).append(eid)

    for eid, conn in quads.items():
        _add_elem(eid, "Q4", conn)
    for eid, conn in tris.items():
        _add_elem(eid, "T3", conn)

    def _eval_one(px, py):
        bx, by = int(math.floor(px / bin_size)), int(math.floor(py / bin_size))
        cands = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                cands.extend(bins.get((bx + dx, by + dy), ()))
        best_val = None
        best_dist = float("inf")
        seen = set()
        for eid in cands:
            if eid in seen:
                continue
            seen.add(eid)
            etype, xy, dloc, xmin, xmax, ymin, ymax = elem_meta[eid]
            if px < xmin - 1e-6 or px > xmax + 1e-6 or py < ymin - 1e-6 or py > ymax + 1e-6:
                continue
            if etype == "T3":
                x0, y0 = xy[0]
                x1, y1 = xy[1]
                x2, y2 = xy[2]
                det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
                if abs(det) < 1e-18:
                    continue
                l1 = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / det
                l2 = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / det
                l0 = 1.0 - l1 - l2
                min_l = min(l0, l1, l2)
                if min_l >= -1e-6:
                    return float(l0 * dloc[0] + l1 * dloc[1] + l2 * dloc[2]), True
                dist = -min_l
                if dist < best_dist:
                    best_dist = dist
                    best_val = float(max(0.0, l0) * dloc[0] + max(0.0, l1) * dloc[1] + max(0.0, l2) * dloc[2])
            else:
                xi, eta = 0.0, 0.0
                for _ in range(15):
                    n_v = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
                    rx = float(n_v.dot(xy[:, 0]) - px)
                    ry = float(n_v.dot(xy[:, 1]) - py)
                    if abs(rx) < 1e-11 and abs(ry) < 1e-11:
                        break
                    dn_xi = 0.25 * np.array([-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)])
                    dn_et = 0.25 * np.array([-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)])
                    j00, j01 = float(dn_xi.dot(xy[:, 0])), float(dn_et.dot(xy[:, 0]))
                    j10, j11 = float(dn_xi.dot(xy[:, 1])), float(dn_et.dot(xy[:, 1]))
                    det = j00 * j11 - j01 * j10
                    if abs(det) < 1e-18:
                        break
                    xi -= (j11 * rx - j01 * ry) / det
                    eta -= (-j10 * rx + j00 * ry) / det
                out = max(abs(xi) - 1.0, abs(eta) - 1.0)
                if out <= 1e-5:
                    n_v = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
                    return float(n_v.dot(dloc)), True
                if out < best_dist:
                    best_dist = out
                    xi_c, et_c = max(-1.0, min(1.0, xi)), max(-1.0, min(1.0, eta))
                    n_v = 0.25 * np.array([(1 - xi_c) * (1 - et_c), (1 + xi_c) * (1 - et_c), (1 + xi_c) * (1 + et_c), (1 - xi_c) * (1 + et_c)])
                    best_val = float(n_v.dot(dloc))
        return (best_val if best_val is not None else float("nan")), False

    vals = np.empty(len(pts_xy), dtype=np.float64)
    in_domain = np.zeros(len(pts_xy), dtype=bool)
    for i, (px, py) in enumerate(pts_xy):
        v, ok = _eval_one(float(px), float(py))
        vals[i] = v
        in_domain[i] = ok
    return vals, in_domain

def audit_common_point_transfer_irreversibility(
    donor_nodes, donor_quads, donor_tris, donor_d,
    recv_nodes, recv_quads, recv_tris, recv_d,
    tol=1.0e-7,
    wake_threshold=0.05,
):
    """
    Muse's critical_nonmatching_mesh_irreversibility_requirement:
    Evaluate continuous FE fields d_donor(x) and d_recv(x) at:
      1. All donor phase nodes;
      2. All receiver phase nodes;
      3. All receiver Gauss points (Q4 2x2, T3 1-pt centroid);
      4. Dense 3x3 interior sample points in every wake/crack-tip receiver element (max d > wake_threshold).
    Reports minimum (d_recv - d_donor), violation count (< -tol), affected wake area,
    and maximum violation magnitude.
    """
    donor_phase_nids = sorted(set(n for c in list(donor_quads.values()) + list(donor_tris.values()) for n in c))
    recv_phase_nids = sorted(set(n for c in list(recv_quads.values()) + list(recv_tris.values()) for n in c))

    # 1. Donor nodes
    d_pts = np.array([donor_nodes[n] for n in donor_phase_nids], dtype=np.float64)
    d_at_dn = np.array([float(donor_d[n]) for n in donor_phase_nids], dtype=np.float64)
    r_at_dn, ok_dn = _eval_fe_field_at_points(recv_nodes, recv_quads, recv_tris, recv_d, d_pts)

    # 2. Receiver nodes
    r_pts = np.array([recv_nodes[n] for n in recv_phase_nids], dtype=np.float64)
    r_at_rn = np.array([float(recv_d[n]) for n in recv_phase_nids], dtype=np.float64)
    d_at_rn, ok_rn = _eval_fe_field_at_points(donor_nodes, donor_quads, donor_tris, donor_d, r_pts)

    # 3. Receiver GPs & 4. Wake interior samples
    gp_pts = []
    gp_rvals = []
    gp_weights = []
    wake_pts = []
    wake_rvals = []
    wake_areas = []

    gp4 = [(-1 / math.sqrt(3), -1 / math.sqrt(3)), (1 / math.sqrt(3), -1 / math.sqrt(3)),
           (1 / math.sqrt(3), 1 / math.sqrt(3)), (-1 / math.sqrt(3), 1 / math.sqrt(3))]
    sub3 = (-0.6, 0.0, 0.6)

    for eid, conn in recv_quads.items():
        xy = np.array([recv_nodes[n] for n in conn], dtype=np.float64)
        dl = np.array([float(recv_d[n]) for n in conn], dtype=np.float64)
        area = 0.0
        for xi, eta in gp4:
            nv = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
            dn = 0.25 * np.array([[-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)], [-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)]])
            jac = dn.dot(xy)
            dj = float(jac[0, 0] * jac[1, 1] - jac[0, 1] * jac[1, 0])
            area += dj
            gp_pts.append(nv.dot(xy))
            gp_rvals.append(float(nv.dot(dl)))
            gp_weights.append(dj)
        if float(np.max(dl)) > wake_threshold:
            for xi in sub3:
                for eta in sub3:
                    nv = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
                    wake_pts.append(nv.dot(xy))
                    wake_rvals.append(float(nv.dot(dl)))
                    wake_areas.append(area / 9.0)

    for eid, conn in recv_tris.items():
        xy = np.array([recv_nodes[n] for n in conn], dtype=np.float64)
        dl = np.array([float(recv_d[n]) for n in conn], dtype=np.float64)
        area = 0.5 * abs((xy[1, 0] - xy[0, 0]) * (xy[2, 1] - xy[0, 1]) - (xy[2, 0] - xy[0, 0]) * (xy[1, 1] - xy[0, 1]))
        gp_pts.append(np.mean(xy, axis=0))
        gp_rvals.append(float(np.mean(dl)))
        gp_weights.append(area)
        if float(np.max(dl)) > wake_threshold:
            for b0, b1, b2 in [(0.6, 0.2, 0.2), (0.2, 0.6, 0.2), (0.2, 0.2, 0.6), (1/3, 1/3, 1/3)]:
                wake_pts.append(b0 * xy[0] + b1 * xy[1] + b2 * xy[2])
                wake_rvals.append(float(b0 * dl[0] + b1 * dl[1] + b2 * dl[2]))
                wake_areas.append(area / 4.0)

    gp_pts_arr = np.array(gp_pts, dtype=np.float64)
    gp_rvals_arr = np.array(gp_rvals, dtype=np.float64)
    gp_w_arr = np.array(gp_weights, dtype=np.float64)
    d_at_gp, ok_gp = _eval_fe_field_at_points(donor_nodes, donor_quads, donor_tris, donor_d, gp_pts_arr)

    def _summarize(diff_arr, ok_mask, weights=None):
        valid = ok_mask & np.isfinite(diff_arr)
        dv = diff_arr[valid]
        viol = dv < -tol
        area_viol = float(np.sum(weights[valid][viol])) if weights is not None else None
        return {
            "n_points": int(np.sum(valid)),
            "n_out_of_domain": int(np.sum(~ok_mask)),
            "min_diff_recv_minus_donor": float(np.min(dv)) if len(dv) else 0.0,
            "max_diff_recv_minus_donor": float(np.max(dv)) if len(dv) else 0.0,
            "violation_count_below_neg_tol": int(np.sum(viol)),
            "max_healing_violation_mag": float(max(0.0, -np.min(dv))) if len(dv) else 0.0,
            "affected_area_mm2": area_viol,
        }

    s_dn = _summarize(r_at_dn - d_at_dn, ok_dn)
    s_rn = _summarize(r_at_rn - d_at_rn, ok_rn)
    s_gp = _summarize(gp_rvals_arr - d_at_gp, ok_gp, gp_w_arr)

    if wake_pts:
        wk_pts_arr = np.array(wake_pts, dtype=np.float64)
        wk_rvals_arr = np.array(wake_rvals, dtype=np.float64)
        wk_a_arr = np.array(wake_areas, dtype=np.float64)
        d_at_wk, ok_wk = _eval_fe_field_at_points(donor_nodes, donor_quads, donor_tris, donor_d, wk_pts_arr)
        s_wk = _summarize(wk_rvals_arr - d_at_wk, ok_wk, wk_a_arr)
    else:
        s_wk = {"n_points": 0, "n_out_of_domain": 0, "min_diff_recv_minus_donor": 0.0, "max_diff_recv_minus_donor": 0.0, "violation_count_below_neg_tol": 0, "max_healing_violation_mag": 0.0, "affected_area_mm2": 0.0}

    overall_min = min(
        s_dn["min_diff_recv_minus_donor"],
        s_rn["min_diff_recv_minus_donor"],
        s_gp["min_diff_recv_minus_donor"],
        s_wk["min_diff_recv_minus_donor"],
    )
    overall_viol_cnt = (
        s_dn["violation_count_below_neg_tol"]
        + s_rn["violation_count_below_neg_tol"]
        + s_gp["violation_count_below_neg_tol"]
        + s_wk["violation_count_below_neg_tol"]
    )
    return {
        "tolerance": tol,
        "donor_nodes": s_dn,
        "receiver_nodes": s_rn,
        "receiver_gauss_points": s_gp,
        "wake_interior_samples": s_wk,
        "overall_min_diff_recv_minus_donor": float(overall_min),
        "overall_violation_count": int(overall_viol_cnt),
        "overall_max_healing_mag": float(max(0.0, -overall_min)),
        "common_point_irreversibility_pass": bool(overall_min >= -tol),
    }
