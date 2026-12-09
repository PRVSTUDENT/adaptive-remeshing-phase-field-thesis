"""Selected Package 297 R2 fail-closed history transfer functions.

Source: models/pandey_kumar_mode1/297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/case3_stage_c_orchestrator_patched_r2.py
SHA-256: A92B4AA85FE6E491774586FBF6C2854B91DDC8C1F67FF20AF5481484B0ED5FA5
Only the shared-engine import path is adapted to the standalone package.
"""
import math
from collections import defaultdict
def _detect_coincident_slit_pairs_local(mesh, slit_y=70.0, slit_a0=10.0):
    """Detect coincident lower/upper crack-seam node pairs on y=slit_y, x<=slit_a0."""
    nodes = mesh["nodes"]
    quads = mesh.get("quads", {})
    tris = mesh.get("tris", {})
    if not quads and not tris:
        elems = mesh.get("elements", {})
        quads = {e: c for e, c in elems.items() if len(c) == 4}
        tris = {e: c for e, c in elems.items() if len(c) == 3}
    upper_nodes = set()
    for elem_dict in (quads, tris):
        for conn in elem_dict.values():
            cy = sum(nodes[n][1] for n in conn) / float(len(conn))
            if cy >= slit_y - 1e-7:
                upper_nodes.update(conn)

    by_x = defaultdict(list)
    for nid, (x, y) in nodes.items():
        if abs(y - slit_y) < 1e-5 and x <= slit_a0 + 1e-5:
            by_x[round(x, 6)].append(nid)

    pairs = []
    for _, nids in sorted(by_x.items()):
        if len(nids) == 2:
            n_low = min(nids, key=lambda n: n in upper_nodes)
            n_up = max(nids, key=lambda n: n in upper_nodes)
            if n_low != n_up:
                pairs.append((n_low, n_up))
    return pairs

def _parse_int_key_component_strict(val, raw_key):
    if isinstance(val, bool):
        raise KeyError("Fail-closed: Boolean key component is forbidden: %r" % (raw_key,))
    if isinstance(val, int):
        return int(val)
    if isinstance(val, str):
        s = val.strip()
        if not s:
            raise KeyError("Fail-closed: Empty key component in %r" % (raw_key,))
        try:
            return int(s)
        except ValueError:
            raise KeyError("Fail-closed: Non-integer key component %r in %r" % (val, raw_key))
    raise KeyError("Fail-closed: Unsupported key component type %r in %r" % (type(val).__name__, raw_key))

def _normalize_and_validate_donor_history_fail_closed(donor_mesh, donor_history_dict):
    """
    Fail-closed normalization, duplicate/conflict detection, and completeness validation
    of donor GP history for Package 297 (R2).

    Closes:
      1. Silent 0.0 fallback for missing triangle keys in unmodified
         scripts/state_transfer/isoparametric_gp_transfer.py (L619-624).
      2. Silent overwrite of conflicting duplicate normalized keys (e.g., (1, 1) vs "1_1",
         "1,1" vs "1_1", ("1", "1") vs (1, 1)) and conflicting donor triangle (eid, 1) vs
         (eid, 0) aliases.
      3. Malformed tuple/string arity or boolean key components.
    """
    donor_h_norm = {}
    seen_raw_keys = {}
    for k, v in donor_history_dict.items():
        if isinstance(k, tuple):
            if len(k) != 2:
                raise KeyError("Fail-closed: Donor history tuple key must have length 2, got %r" % (k,))
            nk = (
                _parse_int_key_component_strict(k[0], k),
                _parse_int_key_component_strict(k[1], k),
            )
        elif isinstance(k, str):
            has_u = "_" in k
            has_c = "," in k
            if has_u and has_c:
                raise KeyError("Fail-closed: Ambiguous mixed-delimiter donor history key: %r" % (k,))
            elif has_u:
                parts = k.split("_")
            elif has_c:
                parts = k.split(",")
            else:
                raise KeyError("Fail-closed: Ambiguous donor history key format: %r" % (k,))
            if len(parts) != 2:
                raise KeyError("Fail-closed: Donor history string key must have 2 fields, got %r" % (k,))
            nk = (
                _parse_int_key_component_strict(parts[0], k),
                _parse_int_key_component_strict(parts[1], k),
            )
        else:
            raise KeyError("Fail-closed: Unsupported donor history key type: %r" % (k,))

        if isinstance(v, bool):
            raise ValueError("Fail-closed: Boolean donor history value %r at %r" % (v, nk))
        val = float(v)
        if not math.isfinite(val) or val < 0.0:
            raise ValueError("Fail-closed: Invalid non-finite or negative donor history %r at %r" % (v, nk))

        if nk in donor_h_norm:
            prev_val = donor_h_norm[nk]
            if val != prev_val:
                raise ValueError(
                    "Fail-closed: Conflicting duplicate normalized donor history key %r "
                    "(raw keys %r=%.17g vs %r=%.17g)"
                    % (nk, seen_raw_keys[nk], prev_val, k, val)
                )
        else:
            donor_h_norm[nk] = val
            seen_raw_keys[nk] = k

    d_quads = donor_mesh.get("quads", {})
    d_tris = donor_mesh.get("tris", {})
    if not d_quads and not d_tris:
        elems = donor_mesh.get("elements", {})
        d_quads = {e: c for e, c in elems.items() if len(c) == 4}
        d_tris = {e: c for e, c in elems.items() if len(c) == 3}

    missing_quad = []
    for eid in sorted(d_quads.keys()):
        for gp_i in range(1, 5):
            if (eid, gp_i) not in donor_h_norm:
                missing_quad.append((eid, gp_i))

    missing_tri = []
    for eid in sorted(d_tris.keys()):
        has_1 = (eid, 1) in donor_h_norm
        has_0 = (eid, 0) in donor_h_norm
        if has_1 and has_0 and donor_h_norm[(eid, 1)] != donor_h_norm[(eid, 0)]:
            raise ValueError(
                "Fail-closed: Conflicting donor triangle history aliases for element %d: "
                "(eid,1)=%.17g vs (eid,0)=%.17g"
                % (eid, donor_h_norm[(eid, 1)], donor_h_norm[(eid, 0)])
            )
        if not has_1 and not has_0:
            missing_tri.append((eid, 1))

    if missing_quad or missing_tri:
        raise KeyError(
            "Fail-closed: Incomplete donor GP history: missing_quad=%d (e.g. %s), missing_tri=%d (e.g. %s)"
            % (len(missing_quad), missing_quad[:3], len(missing_tri), missing_tri[:3])
        )
    return donor_h_norm

def transfer_gp_history(donor_mesh, donor_history_dict, receiver_mesh, limiter_mode="convex_clamp",
                        slit_y=70.0, slit_a0=10.0, bin_size=0.4, return_audit=False,
                        bypass_same_mesh_shortcut=False, containment_tol=1e-5):
    """
    PACKAGE-LOCAL PATCHED Stage C history transfer operator (R2: 297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2).

    Wraps unmodified scripts/state_transfer/isoparametric_gp_transfer.py
    (SHA-256 6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1) with:
      - Fail-closed donor history normalization, conflicting-alias rejection, and completeness checks.
      - Exact shared-engine-parity receiver host locator (using the shared engine's exact
        inverse_isoparametric_quad, point_in_triangle, quad_nodal_shape_functions, QUAD_GP_LOCAL,
        full-candidate centroid tie-breaking with NO early break, flat strict-< fallback selection,
        and quad same-mesh shortcut parity) for fail-closed receiver-triangle guarding and host audit.
    """
    from isoparametric_gp_transfer import (
        QUAD_GP_LOCAL as _shared_QUAD_GP_LOCAL,
        inverse_isoparametric_quad as _shared_inverse_isoparametric_quad,
        point_in_triangle as _shared_point_in_triangle,
        quad_nodal_shape_functions as _shared_quad_nodal_shape_functions,
        transfer_isoparametric_gp_history as _shared_transfer_isoparametric_gp_history,
    )

    donor_h_norm = _normalize_and_validate_donor_history_fail_closed(donor_mesh, donor_history_dict)

    d_mesh_in = dict(donor_mesh)
    r_mesh_in = dict(receiver_mesh)
    if "coincident_slit_pairs" not in d_mesh_in:
        d_mesh_in["coincident_slit_pairs"] = _detect_coincident_slit_pairs_local(d_mesh_in, slit_y, slit_a0)
    if "coincident_slit_pairs" not in r_mesh_in:
        r_mesh_in["coincident_slit_pairs"] = _detect_coincident_slit_pairs_local(r_mesh_in, slit_y, slit_a0)

    res = _shared_transfer_isoparametric_gp_history(
        donor_mesh=d_mesh_in,
        donor_history_dict=donor_h_norm,
        receiver_mesh=r_mesh_in,
        limiter_mode=limiter_mode,
        slit_y=slit_y,
        slit_a0=slit_a0,
        bin_size=bin_size,
        bypass_same_mesh_shortcut=bypass_same_mesh_shortcut,
        containment_tol=containment_tol,
    )

    # Exact shared-engine-parity host locator for receiver-tri fail-closed guard and host attribution
    d_nodes = d_mesh_in["nodes"]
    d_quads = d_mesh_in.get("quads", {})
    d_tris = d_mesh_in.get("tris", {})
    if not d_quads and not d_tris:
        d_elems = d_mesh_in.get("elements", {})
        d_quads = {e: c for e, c in d_elems.items() if len(c) == 4}
        d_tris = {e: c for e, c in d_elems.items() if len(c) == 3}
    d_all = {}
    d_all.update(d_quads)
    d_all.update(d_tris)
    if not d_all:
        raise ValueError("Fail-closed: Donor mesh contains zero elements.")

    r_nodes = r_mesh_in["nodes"]
    r_quads = r_mesh_in.get("quads", {})
    r_tris = r_mesh_in.get("tris", {})
    if not r_quads and not r_tris:
        r_elems = r_mesh_in.get("elements", {})
        r_quads = {e: c for e, c in r_elems.items() if len(c) == 4}
        r_tris = {e: c for e, c in r_elems.items() if len(c) == 3}
    upper_slit_nids = set(p[1] for p in r_mesh_in.get("coincident_slit_pairs", []))

    upper_elems = {}
    lower_elems = {}
    for eid, conn in d_all.items():
        cy = sum(d_nodes[n][1] for n in conn) / float(len(conn))
        if cy >= slit_y - 1e-7:
            upper_elems[eid] = conn
        else:
            lower_elems[eid] = conn

    def _build_bins_exact(elem_dict):
        bboxes = []
        for eid, conn in elem_dict.items():
            xs = [d_nodes[n][0] for n in conn]
            ys = [d_nodes[n][1] for n in conn]
            cx = sum(xs) / float(len(conn))
            cy = sum(ys) / float(len(conn))
            bboxes.append((eid, min(xs), max(xs), min(ys), max(ys), cx, cy, conn))
        bins = defaultdict(list)
        for item in bboxes:
            _, xmin, xmax, ymin, ymax, _, _, _ = item
            bx0 = max(0, int(xmin / bin_size))
            bx1 = int(math.ceil(xmax / bin_size))
            by0 = max(0, int(ymin / bin_size))
            by1 = int(math.ceil(ymax / bin_size))
            for bx in range(bx0, bx1 + 1):
                for by in range(by0, by1 + 1):
                    bins[(bx, by)].append(item)
        return bins, bboxes

    bins_upper, bboxes_upper = _build_bins_exact(upper_elems)
    bins_lower, bboxes_lower = _build_bins_exact(lower_elems)

    def _locate_host_exact_parity(px, py, r_conn):
        bx = max(0, int(px / bin_size))
        by = max(0, int(py / bin_size))
        is_in_slit = px <= slit_a0 + 1e-5
        if is_in_slit:
            is_up = (py >= slit_y - 1e-7) or any(n in upper_slit_nids for n in r_conn)
            t_bins_list = [bins_upper if is_up else bins_lower]
            t_fb_list = [bboxes_upper if is_up else bboxes_lower]
        else:
            t_bins_list = [bins_upper, bins_lower]
            t_fb_list = [bboxes_upper, bboxes_lower]

        cands = []
        seen = set()
        for tb in t_bins_list:
            for dbx in (-1, 0, 1):
                for dby in (-1, 0, 1):
                    for it in tb.get((bx + dbx, by + dby), []):
                        if it[0] not in seen:
                            seen.add(it[0])
                            cands.append(it)

        # Primary containment pass: exact match to isoparametric_gp_transfer.py (NO early break!)
        best_eid = None
        best_conn = None
        best_c_dist = float("inf")
        best_center_dist = float("inf")
        for deid, xmin, xmax, ymin, ymax, cx, cy, conn in cands:
            if not ((xmin - 1e-5 <= px <= xmax + 1e-5) and (ymin - 1e-5 <= py <= ymax + 1e-5)):
                continue
            verts = [d_nodes[n] for n in conn]
            if len(conn) == 4:
                xi_c, eta_c, conv = _shared_inverse_isoparametric_quad(verts, px, py)
                if not conv:
                    continue
                c_dist = max(0.0, abs(xi_c) - 1.0, abs(eta_c) - 1.0)
            else:
                _, _, _, c_dist = _shared_point_in_triangle(verts, px, py)
            center_dist = (px - cx) ** 2 + (py - cy) ** 2
            if c_dist <= containment_tol:
                if (c_dist < best_c_dist - 1e-12) or (
                    abs(c_dist - best_c_dist) <= 1e-12 and center_dist < best_center_dist
                ):
                    best_c_dist = c_dist
                    best_center_dist = center_dist
                    best_eid = deid
                    best_conn = conn

        if best_eid is not None:
            return best_eid, best_conn, False, float(best_c_dist)

        # Fallback pass: exact flat strict-< match to isoparametric_gp_transfer.py
        for fb in t_fb_list:
            for deid, xmin, xmax, ymin, ymax, cx, cy, conn in fb:
                verts = [d_nodes[n] for n in conn]
                if len(conn) == 4:
                    xi_c, eta_c, conv = _shared_inverse_isoparametric_quad(verts, px, py)
                    if not conv:
                        continue
                    c_dist = max(0.0, abs(xi_c) - 1.0, abs(eta_c) - 1.0)
                else:
                    _, _, _, c_dist = _shared_point_in_triangle(verts, px, py)
                if c_dist < best_c_dist:
                    best_c_dist = c_dist
                    best_eid = deid
                    best_conn = conn
        return best_eid, best_conn, True, float(best_c_dist)

    tri_unmatched = []
    tri_fallback_count = 0
    tri_host_types = {}
    tri_host_eids = {}
    for r_eid in sorted(r_tris.keys()):
        r_conn = r_tris[r_eid]
        r_coords = [r_nodes[n] for n in r_conn]
        gx = sum(c[0] for c in r_coords) / 3.0
        gy = sum(c[1] for c in r_coords) / 3.0
        beid, bconn, used_fb, bcd = _locate_host_exact_parity(gx, gy, r_conn)
        if beid is None or bconn is None:
            tri_unmatched.append(r_eid)
        else:
            tri_host_eids[r_eid] = beid
            tri_host_types[r_eid] = len(bconn)
            if used_fb:
                tri_fallback_count += 1
                if bcd > 0.05:
                    raise ValueError(
                        "Fail-closed: Receiver tri %d centroid (%.6f, %.6f) far outside donor domain (cd=%.6e)"
                        % (r_eid, gx, gy, bcd)
                    )

    if tri_unmatched:
        raise ValueError("Fail-closed: Unmatched receiver triangles: %s" % (tri_unmatched[:5],))

    quad_host_types = {}
    quad_host_eids = {}
    if return_audit:
        for r_eid in sorted(r_quads.keys()):
            r_conn = r_quads[r_eid]
            r_coords = [r_nodes[n] for n in r_conn]
            same_mesh_ok = False
            if not bypass_same_mesh_shortcut and (r_eid in d_quads and r_conn == d_quads[r_eid]):
                same_mesh_ok = all(
                    abs(r_nodes[n][0] - d_nodes[n][0]) < 1e-12 and abs(r_nodes[n][1] - d_nodes[n][1]) < 1e-12
                    for n in r_conn
                )
            for gp_idx, (r_xi, r_eta) in enumerate(_shared_QUAD_GP_LOCAL, start=1):
                if same_mesh_ok and (r_eid, gp_idx) in donor_h_norm:
                    quad_host_eids[(r_eid, gp_idx)] = r_eid
                    quad_host_types[(r_eid, gp_idx)] = 4
                    continue
                N_r = _shared_quad_nodal_shape_functions(r_xi, r_eta)
                gx = sum(N_r[i] * r_coords[i][0] for i in range(4))
                gy = sum(N_r[i] * r_coords[i][1] for i in range(4))
                beid, bconn, _, _ = _locate_host_exact_parity(gx, gy, r_conn)
                quad_host_eids[(r_eid, gp_idx)] = beid
                quad_host_types[(r_eid, gp_idx)] = len(bconn) if bconn is not None else 0

    transferred = res["transferred_history_dict"]
    if return_audit:
        n_quad_gps = 4 * len(r_quads)
        n_tri_gps = len(r_tris)
        n_total_gps = n_quad_gps + n_tri_gps
        quad_fb = int(res["exceptional_mapping_count"])
        total_fb = quad_fb + tri_fallback_count
        audit = {
            "operator": "package_local_fail_closed_isoparametric_gp_transfer_r2",
            "shared_engine_path": "scripts/state_transfer/isoparametric_gp_transfer.py",
            "host_locator_parity_mode": "exact_shared_engine_primitives_and_tie_break",
            "n_quad_gps": n_quad_gps,
            "n_tri_gps": n_tri_gps,
            "n_total_gps": n_total_gps,
            "quad_fallback_count": quad_fb,
            "tri_fallback_count": tri_fallback_count,
            "fallback_total_count": total_fb,
            "gp_coverage_pct": (100.0 * (n_total_gps - total_fb) / n_total_gps) if n_total_gps else 100.0,
            "extrapolation_count": int(res["extrapolation_count"]),
            "clamped_count": int(res["clamped_count"]),
            "negative_prevented_count": int(res["negative_prevented_count"]),
            "max_extrapolation_distance": float(res["max_extrapolation_distance"]),
            "quad_host_eids": quad_host_eids,
            "tri_host_eids": tri_host_eids,
            "quad_host_types": quad_host_types,
            "tri_host_types": tri_host_types,
        }
        return transferred, audit

    return transferred
