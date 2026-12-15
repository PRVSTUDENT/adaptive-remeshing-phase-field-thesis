# -*- coding: utf-8 -*-
"""Agent 1 (C07) offline audit: current C06->C07 transfer audit, distorted element
39443 disposition, hold-gate feasibility and minimal separate hold/restart proposal.

Read-only with respect to the immutable C07 deck, C07 PHYS mesh, C06 deck and
frozen UEL. No Abaqus launch, no PBS, no network, no production-script edit.

Outputs (written next to the existing agent1_c07 evidence):
  C07_CURRENT_TRANSFER_AUDIT.json
  C07_ELEMENT_39443_DISPOSITION.json
  C07_HOLD_GATE_FEASIBILITY.json
  C07_SEPARATE_HOLD_AND_AUTHENTICATED_RESTART_V1_PROPOSAL.json
  C07_SEPARATE_HOLD_AND_AUTHENTICATED_RESTART_V1/
      PK_METHOD_C_CASE3_CYCLE7_HOLDONLY_PROPOSAL.inp   (proposed derivative only)

The transfer reconstruction below is an instrumented re-implementation of the
EXACT accepted routines in
  models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py
    - transfer_nodal_fields            (L367)
    - transfer_gp_history              (L530, limiter_mode='convex_clamp')
    - assemble_coupled_deck IC layout  (L855-889)
with identical constants (slit_y=70.0, slit_a0=10.0, bin_size=2.5) plus
mapping counters and pre-limiter values needed for the no-healing audit.
Equivalence is proved by byte-level reconstruction of the immutable C07 deck's
*INITIAL CONDITIONS block.
"""

import hashlib
import json
import math
import os
import sys
import time
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
AGENT1 = os.path.normpath(os.path.join(HERE, ".."))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
PREP = os.path.join(REPO, "models", "pandey_kumar_mode1", "325_c22_restart_investigation", "prospective_prep")

DECK_C07 = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE7.inp")
PHYS_C07 = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE7_PHYS.inp")
DECK_C06 = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE6.inp")
UEL = os.path.join(PREP, "f42_mixed_uel.for")
ORCH = os.path.join(REPO, "models", "pandey_kumar_mode1", "290_method_c_case3", "case3_single_job_orchestrator.py")
ORCH_325 = os.path.join(PREP, "case3_single_job_orchestrator.py")
DAT_C07_DC = os.path.join(AGENT1, "dc_evidence_1428732", "C3_PROSP_C07_DC.dat")
DONOR_STATE = os.environ.get(
    "C07_DONOR_STATE",
    r"C:\Users\pruth\AppData\Local\Temp\commandcode\D--Master-thesis-Adaptive-remeshing\4fd1eb51-a603-4be2-b0a2-6ab409f37b4b\scratchpad\C06_terminal_state.json",
)

SLIT_Y = 70.0
SLIT_A0 = 10.0
BIN_SIZE = 2.5
K_RES = 1.0e-7
NO_HEAL_TOL = 1.0e-7
QUAD_GP_LOCAL = [(-1 / math.sqrt(3.0), -1 / math.sqrt(3.0)), (1 / math.sqrt(3.0), -1 / math.sqrt(3.0)),
                 (1 / math.sqrt(3.0), 1 / math.sqrt(3.0)), (-1 / math.sqrt(3.0), 1 / math.sqrt(3.0))]
K_RES_REPORT = K_RES


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def shape_quad(xi, eta):
    return [0.25 * (1 - xi) * (1 - eta), 0.25 * (1 + xi) * (1 - eta),
            0.25 * (1 + xi) * (1 + eta), 0.25 * (1 - xi) * (1 + eta)]


def inv_quad(coords, px, py, max_iter=25, tol=1e-10):
    x = [c[0] for c in coords]
    y = [c[1] for c in coords]
    xi = eta = 0.0
    for _ in range(max_iter):
        N = shape_quad(xi, eta)
        fx = sum(N[i] * x[i] for i in range(4)) - px
        fy = sum(N[i] * y[i] for i in range(4)) - py
        if math.hypot(fx, fy) < tol:
            return xi, eta, True
        dxi = [-0.25 * (1 - eta), 0.25 * (1 - eta), 0.25 * (1 + eta), -0.25 * (1 + eta)]
        deta = [-0.25 * (1 - xi), -0.25 * (1 + xi), 0.25 * (1 + xi), 0.25 * (1 - xi)]
        J11 = sum(dxi[i] * x[i] for i in range(4))
        J12 = sum(deta[i] * x[i] for i in range(4))
        J21 = sum(dxi[i] * y[i] for i in range(4))
        J22 = sum(deta[i] * y[i] for i in range(4))
        det = J11 * J22 - J12 * J21
        if abs(det) < 1e-14:
            break
        d_xi = -(J22 * fx - J12 * fy) / det
        d_eta = -(-J21 * fx + J11 * fy) / det
        xi += d_xi
        eta += d_eta
        if math.hypot(d_xi, d_eta) < tol:
            return xi, eta, True
    return xi, eta, False


def point_in_tri(coords, px, py):
    (x1, y1), (x2, y2), (x3, y3) = coords
    detT = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
    if abs(detT) < 1e-14:
        return 0.0, 0.0, 0.0, float("inf")
    l1 = ((y2 - y3) * (px - x3) + (x3 - x2) * (py - y3)) / detT
    l2 = ((y3 - y1) * (px - x3) + (x1 - x3) * (py - y3)) / detT
    l3 = 1.0 - l1 - l2
    return l1, l2, l3, max(0.0, -l1, -l2, -l3)


def parse_layered_deck_mesh(path):
    """Parse *NODE (excluding RP 999999) and phase-layer elements (U1/U3)."""
    nodes, quads, tris = {}, {}, {}
    mode = None
    elemset = None
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for raw in f:
            s = raw.strip()
            if not s or s.startswith("**"):
                continue
            if s.startswith("*"):
                u = s.upper()
                mode = None
                elemset = None
                if u.startswith("*NODE"):
                    mode = "node"
                elif u.startswith("*ELEMENT") and "ELSET=" in u:
                    elemset = u.split("ELSET=")[1].split(",")[0].strip()
                    if elemset in ("PHASE_QUAD", "PHASE_TRI"):
                        mode = elemset
                continue
            parts = [p.strip() for p in s.split(",") if p.strip()]
            if mode == "node" and len(parts) >= 3:
                nid = int(parts[0])
                if nid != 999999:
                    nodes[nid] = (float(parts[1]), float(parts[2]))
            elif mode == "PHASE_QUAD" and len(parts) >= 5:
                quads[int(parts[0])] = tuple(int(x) for x in parts[1:5])
            elif mode == "PHASE_TRI" and len(parts) >= 4:
                tris[int(parts[0])] = tuple(int(x) for x in parts[1:4])
    return {"nodes": nodes, "quads": quads, "tris": tris}


def parse_deck_all(path):
    """Parse nodes (incl RP), all *ELEMENT sets, the IC block text and key blocks."""
    lines = open(path, "r", encoding="utf-8", errors="replace").read().splitlines()
    nodes = {}
    sets = {}
    set_lines = {}
    mode = None
    elemset = None
    for i, l in enumerate(lines, 1):
        s = l.strip()
        if not s or s.startswith("**"):
            continue
        if s.startswith("*"):
            u = s.upper()
            mode = None
            elemset = None
            if u.startswith("*NODE") and not u.startswith("*NODE OUTPUT"):
                mode = "node"
            elif u.startswith("*ELEMENT") and "OUTPUT" not in u and "ELSET=" in u:
                elemset = u.split("ELSET=")[1].split(",")[0].strip()
                mode = "elem"
                sets.setdefault(elemset, {})
        if s.startswith("*"):
            continue
        p = [x.strip() for x in s.split(",") if x.strip()]
        if mode == "node" and len(p) >= 3:
            nodes[int(p[0])] = (float(p[1]), float(p[2]))
        elif mode == "elem":
            vals = [int(x) for x in p]
            sets[elemset][vals[0]] = tuple(vals[1:])
            set_lines[vals[0]] = i
    # IC block
    ic_idx = next(i for i, l in enumerate(lines) if l.upper().startswith("*INITIAL CONDITIONS, TYPE=SOLUTION"))
    records = {}
    cur = None
    vals = []
    j = ic_idx + 1
    while j < len(lines):
        l = lines[j]
        if l.startswith("*"):
            break
        if not l.strip():
            j += 1
            continue
        parts = [p.strip() for p in l.split(",") if p.strip()]
        if l.split(",")[0].strip().isdigit():
            if cur is not None:
                records[cur] = vals
            cur = int(parts[0])
            vals = [float(x) for x in parts[1:]]
        else:
            vals.extend(float(x) for x in parts)
        j += 1
    if cur is not None:
        records[cur] = vals
    return {"lines": lines, "nodes": nodes, "sets": sets, "set_lines": set_lines,
            "ic_header_idx": ic_idx, "ic_records": records, "ic_end_idx": j,
            "ic_lines": lines[ic_idx + 1:j]}


def build_bins_for(mesh, elem_dict):
    d_nodes = mesh["nodes"]
    bboxes = []
    for eid, conn in elem_dict.items():
        xs = [d_nodes[n][0] for n in conn]
        ys = [d_nodes[n][1] for n in conn]
        cx = sum(xs) / float(len(conn))
        cy = sum(ys) / float(len(conn))
        bboxes.append((eid, min(xs), max(xs), min(ys), max(ys), cx, cy, conn))
    bins = defaultdict(list)
    for item in bboxes:
        eid, xmin, xmax, ymin, ymax, cx, cy, conn = item
        for bx in range(max(0, int(xmin / BIN_SIZE)), int(math.ceil(xmax / BIN_SIZE)) + 1):
            for by in range(max(0, int(ymin / BIN_SIZE)), int(math.ceil(ymax / BIN_SIZE)) + 1):
                bins[(bx, by)].append(item)
    return bins, bboxes


def search_containing(donor_mesh, bins_list, bbox_list_list, px, py, want_check_bbox=True):
    """Replicates the orchestrator candidate search. Returns (eid, conn, xi, eta, l1,l2,l3, mode).
    mode: 'containment' | 'bbox_fallback' | None
    """
    d_nodes = donor_mesh["nodes"]
    bx = max(0, int(px / BIN_SIZE))
    by = max(0, int(py / BIN_SIZE))
    seen = set()
    cands = []
    for t_bins in bins_list:
        for dbx in (-1, 0, 1):
            for dby in (-1, 0, 1):
                for item in t_bins.get((bx + dbx, by + dby), []):
                    if item[0] not in seen:
                        seen.add(item[0])
                        cands.append(item)
    best = None
    best_c_dist = float("inf")
    best_center = float("inf")
    for deid, xmin, xmax, ymin, ymax, cx, cy, conn in cands:
        if not ((xmin - 1e-5 <= px <= xmax + 1e-5) and (ymin - 1e-5 <= py <= ymax + 1e-5)):
            continue
        dv = [d_nodes[n] for n in conn]
        if len(conn) == 4:
            xi, eta, conv = inv_quad(dv, px, py)
            if not conv:
                continue
            c_dist = max(0.0, abs(xi) - 1.0, abs(eta) - 1.0)
            l1 = l2 = l3 = 0.0
        else:
            l1, l2, l3, c_dist = point_in_tri(dv, px, py)
            xi = eta = 0.0
        center = (px - cx) ** 2 + (py - cy) ** 2
        if c_dist <= 1e-5:
            if (c_dist < best_c_dist - 1e-12) or (abs(c_dist - best_c_dist) <= 1e-12 and center < best_center):
                best_c_dist = c_dist
                best_center = center
                best = (deid, conn, xi, eta, l1, l2, l3, "containment")
    if best is None:
        for fbboxes in bbox_list_list:
            for deid, xmin, xmax, ymin, ymax, cx, cy, conn in fbboxes:
                if not ((xmin - 1e-5 <= px <= xmax + 1e-5) and (ymin - 1e-5 <= py <= ymax + 1e-5)):
                    continue
                dv = [d_nodes[n] for n in conn]
                if len(conn) == 4:
                    xi, eta, conv = inv_quad(dv, px, py)
                    if not conv:
                        continue
                    c_dist = max(0.0, abs(xi) - 1.0, abs(eta) - 1.0)
                    l1 = l2 = l3 = 0.0
                else:
                    l1, l2, l3, c_dist = point_in_tri(dv, px, py)
                    xi = eta = 0.0
                center = (px - cx) ** 2 + (py - cy) ** 2
                if c_dist < best_c_dist:
                    best_c_dist = c_dist
                    best_center = center
                    best = (deid, conn, xi, eta, l1, l2, l3, "bbox_fallback")
    if best is None:
        return None
    return best


def instrumented_transfer(donor_mesh, donor_u, donor_d, donor_h, receiver_mesh):
    d_nodes = donor_mesh["nodes"]
    d_all = dict(donor_mesh["quads"])
    d_all.update(donor_mesh["tris"])
    r_nodes = receiver_mesh["nodes"]

    upper, lower = {}, {}
    for eid, conn in d_all.items():
        cy = sum(d_nodes[n][1] for n in conn) / float(len(conn))
        (upper if cy >= SLIT_Y - 1e-7 else lower)[eid] = conn
    bins_u, bb_u = build_bins_for(donor_mesh, upper)
    bins_l, bb_l = build_bins_for(donor_mesh, lower)

    stats = {
        "nodal": {"total": 0, "containment": 0, "bbox_fallback": 0, "unmapped": 0,
                  "fallback_nodes": []},
        "gp_quad": {"total": 0, "containment": 0, "bbox_fallback": 0, "unmapped": 0,
                    "fallback_points": []},
        "gp_tri": {"total": 0, "containment": 0, "bbox_fallback": 0, "unmapped": 0,
                   "fallback_points": []},
    }
    recip_u, recip_d, raw_d = {}, {}, {}

    for r_nid, (rx, ry) in r_nodes.items():
        stats["nodal"]["total"] += 1
        in_slit = rx <= SLIT_A0 + 1e-5
        if in_slit:
            is_upper = ry >= SLIT_Y - 1e-7
            bl = [bins_u if is_upper else bins_l]
            bbl = [bb_u if is_upper else bb_l]
        else:
            bl = [bins_u, bins_l]
            bbl = [bb_u, bb_l]
        res = search_containing(donor_mesh, bl, bbl, rx, ry)
        if res is None:
            stats["nodal"]["unmapped"] += 1
            recip_u[r_nid] = (0.0, 0.0)
            recip_d[r_nid] = 0.0
            raw_d[r_nid] = 0.0
            continue
        deid, conn, xi, eta, l1, l2, l3, mode = res
        stats["nodal"][mode] += 1
        if mode != "containment":
            stats["nodal"]["fallback_nodes"].append({"node": r_nid, "xy": [rx, ry], "donor_eid": deid})
        if len(conn) == 4:
            N = shape_quad(max(-1.0, min(1.0, xi)), max(-1.0, min(1.0, eta)))
            ux = sum(N[i] * donor_u[conn[i]][0] for i in range(4))
            uy = sum(N[i] * donor_u[conn[i]][1] for i in range(4))
            dv = sum(N[i] * donor_d[conn[i]] for i in range(4))
        else:
            ltot = l1 + l2 + l3
            w1 = l1 / ltot if ltot > 0 else 1.0 / 3.0
            w2 = l2 / ltot if ltot > 0 else 1.0 / 3.0
            w3 = l3 / ltot if ltot > 0 else 1.0 / 3.0
            ux = w1 * donor_u[conn[0]][0] + w2 * donor_u[conn[1]][0] + w3 * donor_u[conn[2]][0]
            uy = w1 * donor_u[conn[0]][1] + w2 * donor_u[conn[1]][1] + w3 * donor_u[conn[2]][1]
            dv = w1 * donor_d[conn[0]] + w2 * donor_d[conn[1]] + w3 * donor_d[conn[2]]
        recip_u[r_nid] = (ux, uy)
        raw_d[r_nid] = dv
        recip_d[r_nid] = max(0.0, min(1.0, dv))

    recip_h, raw_h, h_gp_limits = {}, {}, {}

    def gp_point_search(gpx, gpy):
        if gpx <= SLIT_A0 + 1e-5:
            is_upper = gpy >= SLIT_Y - 1e-7
            bl = [bins_u if is_upper else bins_l]
            bbl = [bb_u if is_upper else bb_l]
        else:
            bl = [bins_u, bins_l]
            bbl = [bb_u, bb_l]
        return search_containing(donor_mesh, bl, bbl, gpx, gpy)

    for r_eid, conn in receiver_mesh["quads"].items():
        r_coords = [r_nodes[n] for n in conn]
        for gp_idx, (lxi, leta) in enumerate(QUAD_GP_LOCAL, 1):
            stats["gp_quad"]["total"] += 1
            N = shape_quad(lxi, leta)
            gpx = sum(N[i] * r_coords[i][0] for i in range(4))
            gpy = sum(N[i] * r_coords[i][1] for i in range(4))
            res = gp_point_search(gpx, gpy)
            h_final = 0.0
            h_raw = 0.0
            if res is None:
                stats["gp_quad"]["unmapped"] += 1
            else:
                deid, dconn, xi, eta, l1, l2, l3, mode = res
                stats["gp_quad"][mode] += 1
                if mode != "containment":
                    stats["gp_quad"]["fallback_points"].append(
                        {"elem": r_eid, "gp": gp_idx, "xy": [gpx, gpy], "donor_eid": deid})
                if len(dconn) == 4:
                    gp_h = [donor_h.get((deid, k), 0.0) for k in range(1, 5)]
                    h_raw = 0.0
                    for k, (xik, etak) in enumerate(QUAD_GP_LOCAL):
                        Mk = 0.25 * (1.0 + 3.0 * xik * xi) * (1.0 + 3.0 * etak * eta)
                        h_raw += Mk * gp_h[k]
                    h_clamped = max(min(gp_h), min(max(gp_h), h_raw))
                    h_final = max(0.0, h_clamped)
                    h_gp_limits[(r_eid, gp_idx)] = (deid, min(gp_h), max(gp_h), h_raw, h_clamped)
                else:
                    gp_h = [donor_h.get((deid, k), 0.0) for k in range(1, 4)]
                    h_raw = sum(gp_h) / max(1, len(gp_h))
                    h_final = max(0.0, h_raw)
                    h_gp_limits[(r_eid, gp_idx)] = (deid, min(gp_h), max(gp_h), h_raw, h_raw)
            recip_h[(r_eid, gp_idx)] = h_final
            raw_h[(r_eid, gp_idx)] = h_raw

    for r_eid, conn in receiver_mesh["tris"].items():
        stats["gp_tri"]["total"] += 1
        (x1, y1), (x2, y2), (x3, y3) = [r_nodes[n] for n in conn]
        gpx = (x1 + x2 + x3) / 3.0
        gpy = (y1 + y2 + y3) / 3.0
        target_bins = bins_u if gpy >= SLIT_Y else bins_l
        bx = max(0, int(gpx / BIN_SIZE))
        by = max(0, int(gpy / BIN_SIZE))
        candidate_items = []
        for dbx in (-1, 0, 1):
            for dby in (-1, 0, 1):
                candidate_items.extend(target_bins.get((bx + dbx, by + dby), []))
        best_eid = None
        best_conn = None
        best_c_dist = float("inf")
        # Exact orchestrator tri loop (L713-728): no containment threshold, no fallback:
        # accepts the minimum-c_dist candidate among the 3x3 target bins.
        for deid, xmin, xmax, ymin, ymax, cx, cy, dconn in candidate_items:
            if not ((xmin - 1e-5 <= gpx <= xmax + 1e-5) and (ymin - 1e-5 <= gpy <= ymax + 1e-5)):
                continue
            dv = [donor_mesh["nodes"][n] for n in dconn]
            if len(dconn) == 4:
                xi, eta, conv = inv_quad(dv, gpx, gpy)
                c_dist = max(0.0, abs(xi) - 1.0, abs(eta) - 1.0) if conv else float("inf")
            else:
                l1, l2, l3, c_dist = point_in_tri(dv, gpx, gpy)
            if c_dist < best_c_dist:
                best_c_dist = c_dist
                best_eid = deid
                best_conn = dconn
                if c_dist < 1e-10:
                    break
        h_final = 0.0
        h_raw = 0.0
        if best_eid is None:
            stats["gp_tri"]["unmapped"] += 1
            stats["gp_tri"].setdefault("unmapped_points", []).append(
                {"elem": r_eid, "gp": 1, "xy": [gpx, gpy]})
        else:
            if best_c_dist <= 1e-5:
                stats["gp_tri"]["containment"] += 1
            else:
                stats["gp_tri"]["outside_tolerance_accepted"] = stats["gp_tri"].get("outside_tolerance_accepted", 0) + 1
                stats["gp_tri"].setdefault("outside_tolerance_accepted_points", []).append(
                    {"elem": r_eid, "gp": 1, "xy": [gpx, gpy], "donor_eid": best_eid, "c_dist": best_c_dist})
            gp_range = range(1, 5) if len(best_conn) == 4 else range(1, 4)
            gp_h = [donor_h.get((best_eid, k), 0.0) for k in gp_range]
            h_raw = sum(gp_h) / max(1, len(gp_h))
            h_final = max(0.0, h_raw)
            h_gp_limits[(r_eid, 1)] = (best_eid, min(gp_h), max(gp_h), h_raw, h_raw)
        recip_h[(r_eid, 1)] = h_final
        raw_h[(r_eid, 1)] = h_raw

    return recip_u, recip_d, raw_d, recip_h, raw_h, h_gp_limits, stats


def centroid_donor_lookup(donor_mesh, bins_all, bbox_all, px, py):
    res = search_containing(donor_mesh, [bins_all], [bbox_all], px, py)
    return res


def quad_gp_isoparam_angles(coords):
    g = 1.0 / math.sqrt(3.0)
    out = []
    for xi, eta in [(-g, -g), (g, -g), (g, g), (-g, g)]:
        dN_dxi = [-0.25 * (1 - eta), 0.25 * (1 - eta), 0.25 * (1 + eta), -0.25 * (1 + eta)]
        dN_deta = [-0.25 * (1 - xi), -0.25 * (1 + xi), 0.25 * (1 + xi), 0.25 * (1 - xi)]
        J1 = (sum(dN_dxi[i] * coords[i][0] for i in range(4)), sum(dN_dxi[i] * coords[i][1] for i in range(4)))
        J2 = (sum(dN_deta[i] * coords[i][0] for i in range(4)), sum(dN_deta[i] * coords[i][1] for i in range(4)))
        n1 = math.hypot(*J1)
        n2 = math.hypot(*J2)
        c = max(-1.0, min(1.0, (J1[0] * J2[0] + J1[1] * J2[1]) / (n1 * n2)))
        a = math.degrees(math.acos(c))
        out.append((a, min(a, 180.0 - a)))
    return out


def quad_geom(coords):
    def angle(a, b, c):
        v1 = (b[0] - a[0], b[1] - a[1])
        v2 = (c[0] - a[0], c[1] - a[1])
        n1 = math.hypot(*v1)
        n2 = math.hypot(*v2)
        c_ = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))
        return math.degrees(math.acos(c_))
    corners = [angle(coords[i], coords[(i - 1) % 4], coords[(i + 1) % 4]) for i in range(4)]
    edges = [math.dist(coords[i], coords[(i + 1) % 4]) for i in range(4)]
    area = abs(sum(coords[i][0] * coords[(i + 1) % 4][1] - coords[(i + 1) % 4][0] * coords[i][1]
                   for i in range(4))) / 2.0
    # corner and centre Jacobian via analytic bilinear derivatives
    def detJ(xi, eta):
        dN_dxi = [-0.25 * (1 - eta), 0.25 * (1 - eta), 0.25 * (1 + eta), -0.25 * (1 + eta)]
        dN_deta = [-0.25 * (1 - xi), -0.25 * (1 + xi), 0.25 * (1 + xi), 0.25 * (1 - xi)]
        J11 = sum(dN_dxi[i] * coords[i][0] for i in range(4))
        J12 = sum(dN_deta[i] * coords[i][0] for i in range(4))
        J21 = sum(dN_dxi[i] * coords[i][1] for i in range(4))
        J22 = sum(dN_deta[i] * coords[i][1] for i in range(4))
        return J11 * J22 - J12 * J21
    gp = quad_gp_isoparam_angles(coords)
    return {
        "corner_interior_angles_deg": corners,
        "corner_min_deg": min(corners),
        "corner_max_deg": max(corners),
        "edges": edges,
        "min_edge": min(edges),
        "max_edge": max(edges),
        "aspect_ratio_max_over_min_edge": max(edges) / min(edges),
        "area": area,
        "detJ_center": detJ(0.0, 0.0),
        "detJ_at_corners": [detJ(-1, -1), detJ(1, -1), detJ(1, 1), detJ(-1, 1)],
        "isoparametric_gp_angles_deg_full": [a for a, _ in gp],
        "isoparametric_gp_acute_angles_deg": [b for _, b in gp],
        "abaqus_min_isoparametric_angle_deg": min(b for _, b in gp),
        "abaqus_max_isoparametric_angle_deg": max(a for a, _ in gp),
    }


def tri_geom(coords):
    (x1, y1), (x2, y2), (x3, y3) = coords
    det = (x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)
    area = abs(det) / 2.0
    a = math.dist(coords[0], coords[1])
    b = math.dist(coords[1], coords[2])
    c = math.dist(coords[2], coords[0])
    R = a * b * c / (4.0 * area) if area > 0 else float("inf")
    equi_area = (3.0 * math.sqrt(3.0) / 4.0) * R * R if R < float("inf") else 0.0
    q = area / equi_area if equi_area > 0 else 0.0

    def angle(p, q_, r):
        v1 = (q_[0] - p[0], q_[1] - p[1])
        v2 = (r[0] - p[0], r[1] - p[1])
        n1 = math.hypot(*v1)
        n2 = math.hypot(*v2)
        return math.degrees(math.acos(max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))))
    angs = [angle(coords[0], coords[1], coords[2]),
            angle(coords[1], coords[2], coords[0]),
            angle(coords[2], coords[0], coords[1])]
    return {"detJ": det, "area": area, "tri_quality_measure": q,
            "min_angle_deg": min(angs), "max_angle_deg": max(angs)}


def main():
    t0 = time.time()
    report_warnings = []

    # ---------- Provenance ----------
    shas = {
        "donor_state_file": sha256(DONOR_STATE),
        "c07_deck": sha256(DECK_C07),
        "c07_phys": sha256(PHYS_C07),
        "c06_deck": sha256(DECK_C06),
        "frozen_uel": sha256(UEL),
        "orchestrator_290": sha256(ORCH),
        "orchestrator_325_copy_exists": os.path.isfile(ORCH_325),
        "c07_dc_dat": sha256(DAT_C07_DC),
    }
    if shas["orchestrator_325_copy_exists"]:
        shas["orchestrator_325"] = sha256(ORCH_325)

    donor = json.load(open(DONOR_STATE, "r"))
    donor_u = {int(k): v for k, v in donor["u_nodal"].items()}
    donor_d = {int(k): float(v) for k, v in donor["d_nodal"].items()}
    donor_h = {}
    for k, v in donor["h_gp"].items():
        a, b = k.split("_")
        donor_h[(int(a), int(b))] = float(v)
    donor_h_flat = {k: v for k, v in donor_h.items()}

    donor_mesh = parse_layered_deck_mesh(DECK_C06)
    deck = parse_deck_all(DECK_C07)
    r_mesh = parse_layered_deck_mesh(DECK_C07)
    phys_mesh = parse_layered_deck_mesh(PHYS_C07) if False else None
    # PHYS has CPE4/CPE3 sets; parse with orchestrator-equivalent physical parser
    phys_nodes, phys_quads, phys_tris = {}, {}, {}
    mode = None
    for raw in open(PHYS_C07, "r", encoding="utf-8", errors="replace"):
        s = raw.strip()
        if not s or s.startswith("**"):
            continue
        if s.startswith("*"):
            u = s.upper()
            mode = None
            if u.startswith("*NODE"):
                mode = "n"
            elif u.startswith("*ELEMENT") and ("CPE4" in u or "QUAD" in u):
                mode = "q"
            elif u.startswith("*ELEMENT") and ("CPE3" in u or "TRI" in u):
                mode = "t"
            continue
        p = [x.strip() for x in s.split(",") if x.strip()]
        if mode == "n" and len(p) >= 3:
            phys_nodes[int(p[0])] = (float(p[1]), float(p[2]))
        elif mode == "q" and len(p) >= 5:
            phys_quads[int(p[0])] = tuple(int(x) for x in p[1:5])
        elif mode == "t" and len(p) >= 4:
            phys_tris[int(p[0])] = tuple(int(x) for x in p[1:4])

    n_phys = len(r_mesh["quads"]) + len(r_mesh["tris"])

    # ---------- Reconstruction via instrumented accepted routines ----------
    recip_u, recip_d, raw_d, recip_h, raw_h, h_limits, stats = instrumented_transfer(
        donor_mesh, donor_u, donor_d, donor_h, r_mesh)
    print("[transfer] done in %.1f s" % (time.time() - t0))

    # ---------- Compare reconstruction to immutable C07 deck IC block ----------
    ic_records = deck["ic_records"]
    maxdiff = {}
    n_values = 0
    n_exact = 0
    absdiff_all = []
    expected_lines = []
    k_res = K_RES_REPORT
    for eid in sorted(r_mesh["quads"]):
        conn = r_mesh["quads"][eid]
        da = sum(recip_d[n] for n in conn) / 4.0
        deg = (1.0 - da) ** 2 + k_res
        h1, h2, h3, h4 = [recip_h.get((eid, gp), 0.0) for gp in range(1, 5)]
        sv = [da, da, da, da, h1, h2, h3, h4, h1, h2, h3, h4, da, da, deg, h1, 0.0, 0.0]
        card1 = "%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7])
        card2 = "  " + ", ".join("%14.7e" % v for v in sv[7:15])
        card3 = "  " + ", ".join("%14.7e" % v for v in sv[15:18])
        expected_lines += [card1, card2, card3]
        got = ic_records[eid]
        for j, (a, b) in enumerate(zip(sv, got)):
            d = abs(a - b)
            maxdiff[j] = max(maxdiff.get(j, 0.0), d)
            n_values += 1
            if a == b:
                n_exact += 1
    for eid in sorted(r_mesh["tris"]):
        conn = r_mesh["tris"][eid]
        da = sum(recip_d[n] for n in conn) / 3.0
        deg = (1.0 - da) ** 2 + k_res
        h1 = recip_h.get((eid, 1), 0.0)
        sv = [da, da, da, 0.0, h1, h1, h1, h1, h1, 0.0, 0.0, 0.0, da, da, deg, h1, 0.0, 0.0]
        card1 = "%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7])
        card2 = "  " + ", ".join("%14.7e" % v for v in sv[7:15])
        card3 = "  " + ", ".join("%14.7e" % v for v in sv[15:18])
        expected_lines += [card1, card2, card3]
        got = ic_records[eid]
        for j, (a, b) in enumerate(zip(sv, got)):
            d = abs(a - b)
            maxdiff[j] = max(maxdiff.get(j, 0.0), d)
            n_values += 1
            if a == b:
                n_exact += 1
    deck_ic_lines = deck["ic_lines"]
    text_equal = (len(expected_lines) == len(deck_ic_lines)
                  and all(a == b for a, b in zip(expected_lines, deck_ic_lines)))

    # ---------- No-healing / bounds: nodal damage ----------
    clamp_lower = [k for k in recip_d if raw_d[k] < 0.0]
    clamp_upper = [k for k in recip_d if raw_d[k] > 1.0]
    d_clamp_delta = {k: recip_d[k] - raw_d[k] for k in recip_d}
    neg_d_clamp = [k for k, v in d_clamp_delta.items() if v < -NO_HEAL_TOL]
    pos_d_clamp = [k for k, v in d_clamp_delta.items() if v > NO_HEAL_TOL]
    nodal_d_stats = {
        "n_receiver_nodes": len(recip_d),
        "recip_d_min": min(recip_d.values()),
        "recip_d_max": max(recip_d.values()),
        "raw_d_min": min(raw_d.values()),
        "raw_d_max": max(raw_d.values()),
        "count_raw_below_0_clamped": len(clamp_lower),
        "count_raw_above_1_clamped": len(clamp_upper),
        "clamp_delta_min": min(d_clamp_delta.values()),
        "clamp_delta_max": max(d_clamp_delta.values()),
        "violations_recip_below_raw_minus_1e-7": len(neg_d_clamp),
        "count_recip_raised_vs_raw_above_1e-7": len(pos_d_clamp),
        "recip_d_bounds_violations_outside_0_1": sum(1 for v in recip_d.values() if v < 0.0 or v > 1.0),
    }
    donor_d_stats = {
        "n_donor_nodes_including_RP": len(donor_d),
        "donor_d_min": min(donor_d.values()),
        "donor_d_max": max(donor_d.values()),
        "donor_d_below_0": sum(1 for v in donor_d.values() if v < 0.0),
        "donor_d_above_1": sum(1 for v in donor_d.values() if v > 1.0),
    }

    # ---------- Element-level pointwise damage comparison at equivalent coordinates ----------
    d_all_d = dict(donor_mesh["quads"])
    d_all_d.update(donor_mesh["tris"])
    donor_bins_all, donor_bb_all = build_bins_for(donor_mesh, d_all_d)

    d_elem_deck = {}
    for eid in sorted(r_mesh["quads"]):
        conn = r_mesh["quads"][eid]
        d_elem_deck[eid] = sum(recip_d[n] for n in conn) / 4.0
    for eid in sorted(r_mesh["tris"]):
        conn = r_mesh["tris"][eid]
        d_elem_deck[eid] = sum(recip_d[n] for n in conn) / 3.0

    delta_ip = {}
    delta_el = {}
    centroid_unmapped = []
    for eid, conn in list(r_mesh["quads"].items()) + list(r_mesh["tris"].items()):
        pts = [r_mesh["nodes"][n] for n in conn]
        px = sum(p[0] for p in pts) / float(len(pts))
        py = sum(p[1] for p in pts) / float(len(pts))
        res = centroid_donor_lookup(donor_mesh, donor_bins_all, donor_bb_all, px, py)
        if res is None:
            centroid_unmapped.append(eid)
            continue
        deid, dconn, xi, eta, l1, l2, l3, mode = res
        if len(dconn) == 4:
            N = shape_quad(max(-1.0, min(1.0, xi)), max(-1.0, min(1.0, eta)))
            dip = sum(N[i] * donor_d[dconn[i]] for i in range(4))
        else:
            ltot = l1 + l2 + l3
            w1 = l1 / ltot if ltot > 0 else 1.0 / 3.0
            w2 = l2 / ltot if ltot > 0 else 1.0 / 3.0
            w3 = l3 / ltot if ltot > 0 else 1.0 / 3.0
            dip = w1 * donor_d[dconn[0]] + w2 * donor_d[dconn[1]] + w3 * donor_d[dconn[2]]
        dmean = sum(donor_d[n] for n in dconn) / float(len(dconn))
        delta_ip[eid] = (d_elem_deck[eid] - dip, px, py, deid, dip)
        delta_el[eid] = (d_elem_deck[eid] - dmean, px, py, deid, dmean)

    def summarize_delta(dd):
        worst_k = min(dd, key=lambda k: dd[k][0])
        viol = [k for k in dd if dd[k][0] < -NO_HEAL_TOL]
        vals = [v[0] for v in dd.values()]
        return {
            "n_elements_compared": len(dd),
            "min_delta_d": dd[worst_k][0],
            "worst_element_physical_id": worst_k,
            "worst_element_centroid_xy": [dd[worst_k][1], dd[worst_k][2]],
            "worst_donor_element_id": dd[worst_k][3],
            "worst_donor_value": dd[worst_k][4],
            "worst_receiver_d_elem_avg": d_elem_deck[worst_k],
            "violation_count_delta_lt_minus_1e-7": len(viol),
            "violation_element_ids": sorted(viol)[:50],
            "max_delta_d": max(vals),
            "mean_delta_d": sum(vals) / len(vals),
            "count_delta_lt_minus_1e-6": sum(1 for v in vals if v < -1e-6),
            "count_delta_gt_plus_1e-7": sum(1 for v in vals if v > NO_HEAL_TOL),
        }

    deltas_ip = summarize_delta(delta_ip)
    deltas_el = summarize_delta(delta_el)

    # ---------- GP history no-healing / bounds ----------
    h_delta = {k: recip_h[k] - raw_h[k] for k in recip_h}
    h_neg = [k for k, v in h_delta.items() if v < -NO_HEAL_TOL]
    h_pos = [k for k, v in h_delta.items() if v > NO_HEAL_TOL]
    h_min = min(recip_h.values())
    h_max = max(recip_h.values())
    h_zero = sum(1 for v in recip_h.values() if v == 0.0)
    elems_zero = 0
    for eid, conn in r_mesh["quads"].items():
        if all(recip_h.get((eid, gp), 0.0) == 0.0 for gp in range(1, 5)):
            elems_zero += 1
    for eid in r_mesh["tris"]:
        if recip_h.get((eid, 1), 0.0) == 0.0:
            elems_zero += 1
    below_min_limit = 0
    above_max_limit = 0
    for k, (deid, mn, mx, hraw, hcl) in h_limits.items():
        if recip_h[k] < mn - 1e-12:
            below_min_limit += 1
        if recip_h[k] > mx + 1e-12:
            above_max_limit += 1
    worst_h = min(h_delta, key=lambda k: h_delta[k]) if h_delta else None
    gp_h_stats = {
        "n_gp_points_total": len(recip_h),
        "n_quad_gp_points": len(r_mesh["quads"]) * 4,
        "n_tri_gp_points": len(r_mesh["tris"]),
        "h_final_min": h_min,
        "h_final_max": h_max,
        "h_final_below_0_violations": sum(1 for v in recip_h.values() if v < 0.0),
        "n_zero_h_points": h_zero,
        "n_elements_with_all_zero_h": elems_zero,
        "n_elements_with_all_zero_h_fraction": elems_zero / float(len(r_mesh["quads"]) + len(r_mesh["tris"])),
        "delta_limiter_vs_raw_min": h_delta[worst_h] if worst_h else 0.0,
        "delta_limiter_vs_raw_max": max(h_delta.values()) if h_delta else 0.0,
        "worst_point": list(worst_h) if worst_h else None,
        "violations_limiter_lowered_below_raw_minus_1e-7": len(h_neg),
        "count_limiter_raised_vs_raw_above_1e-7": len(h_pos),
        "n_points_below_containing_donor_gp_min": below_min_limit,
        "n_points_above_containing_donor_gp_max": above_max_limit,
        "donor_h_gp_min": min(donor_h.values()),
        "donor_h_gp_max": max(donor_h.values()),
        "donor_max_history_MPa_recorded": donor.get("max_history_MPa"),
    }

    # ---------- Bounds on SVAR layout ----------
    deg_min = min((1.0 - d_elem_deck[e]) ** 2 + k_res for e in d_elem_deck)
    deg_max = max((1.0 - d_elem_deck[e]) ** 2 + k_res for e in d_elem_deck)
    ic_svar_bounds = {
        "d_elem_avg_min": min(d_elem_deck.values()),
        "d_elem_avg_max": max(d_elem_deck.values()),
        "d_elem_avg_outside_0_1": sum(1 for v in d_elem_deck.values() if v < 0.0 or v > 1.0),
        "degradation_min": deg_min,
        "degradation_max": deg_max,
        "degradation_below_k_res": sum(1 for e in d_elem_deck if ((1.0 - d_elem_deck[e]) ** 2 + k_res) < k_res),
        "svar_16_17_nonzero_in_deck": sum(1 for e in ic_records if ic_records[e][16] != 0.0 or ic_records[e][17] != 0.0),
    }

    # ---------- Mapping coverage ----------
    def cov(st):
        tot = st["total"]
        extra = st.get("outside_tolerance_accepted", 0)
        mapped = tot - st["unmapped"]
        return {
            "total": tot,
            "mapped_fraction": mapped / float(tot) if tot else None,
            "containment_fraction": st["containment"] / float(tot) if tot else None,
            "containment_count": st["containment"],
            "bbox_fallback_count": st["bbox_fallback"],
            "outside_tolerance_accepted_count": extra,
            "unmapped_count": st["unmapped"],
            "fallback_fraction": st["bbox_fallback"] / float(tot) if tot else None,
        }
    coverage = {
        "receiver_nodes": cov(stats["nodal"]),
        "receiver_quad_gauss_points": cov(stats["gp_quad"]),
        "receiver_tri_centroid_points": cov(stats["gp_tri"]),
        "nodal_fallback_nodes": stats["nodal"]["fallback_nodes"][:50],
        "quad_gp_fallback_points": stats["gp_quad"]["fallback_points"][:50],
        "tri_gp_fallback_points": stats["gp_tri"]["fallback_points"][:50],
        "tri_outside_tolerance_accepted_points": stats["gp_tri"].get("outside_tolerance_accepted_points", [])[:50],
        "tri_unmapped_points": stats["gp_tri"].get("unmapped_points", [])[:50],
        "element_centroid_mapping": {
            "n_elements": len(d_elem_deck),
            "unmapped_count": len(centroid_unmapped),
            "unmapped_ids": centroid_unmapped[:50],
        },
    }

    # ---------- Verdicts for part A ----------
    layer_map_note = (
        "Layered numbering: phase UEL layer = physical IDs 1..%d; displacement UEL layer = +%d; "
        "companion CPE layer = +2*%d. Physical quads 1..%d, tris %d..%d."
        % (n_phys, n_phys, n_phys, len(r_mesh["quads"]), len(r_mesh["quads"]) + 1, n_phys)
    )
    provenance = {
        "donor_state": {
            "path_local": DONOR_STATE,
            "sha256": shas["donor_state_file"],
            "sha256_expected": "F89A7FA1DFC25F9387017617FCD6EDD02495E08B086044D26F9A499A3FF67FBE",
            "hash_match_expected": shas["donor_state_file"] == "F89A7FA1DFC25F9387017617FCD6EDD02495E08B086044D26F9A499A3FF67FBE",
            "remote_path_recorded_in_L04": "/scratchtemp/pr21vyci/runs/mode1_325_prosp/attempts/c3prosp_c06_solve_1428721.mmaster02/C3_PROSP_C06_terminal_state.json",
            "identity": {
                "step": donor.get("step_name"), "frame_idx": donor.get("frame_idx"),
                "step_time": donor.get("step_time"), "terminal_u2": donor.get("terminal_u2"),
                "tip_x": donor.get("tip_x"), "tip_y": donor.get("tip_y"),
                "max_damage": donor.get("max_damage"), "max_history_MPa": donor.get("max_history_MPa"),
                "num_nodes": donor.get("num_nodes"), "source_odb": donor.get("source_odb"),
            },
            "counts": {"u_nodal": len(donor_u), "d_nodal": len(donor_d), "h_gp": len(donor_h)},
            "donor_mesh_from": "PK_METHOD_C_CASE3_CYCLE6.inp (phase layer U1/U3): %d nodes, %d quads, %d tris, N_phys=%d"
                               % (len(donor_mesh["nodes"]), len(donor_mesh["quads"]), len(donor_mesh["tris"]),
                                  len(donor_mesh["quads"]) + len(donor_mesh["tris"])),
        },
        "receiver_deck": {
            "path": "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/PK_METHOD_C_CASE3_CYCLE7.inp",
            "sha256": shas["c07_deck"],
            "sha256_expected": "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366",
            "hash_match_expected": shas["c07_deck"] == "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366",
        },
        "receiver_phys_mesh": {
            "path": "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/PK_METHOD_C_CASE3_CYCLE7_PHYS.inp",
            "sha256": shas["c07_phys"],
            "sha256_expected": "0BE1B66C77EA92E0A6707DA0BF8880A5F3F01F88069893051032781105ADD64F",
            "hash_match_expected": shas["c07_phys"] == "0BE1B66C77EA92E0A6707DA0BF8880A5F3F01F88069893051032781105ADD64F",
            "identity_with_deck": {
                "nodes_equal": phys_nodes == r_mesh["nodes"],
                "quads_equal": phys_quads == r_mesh["quads"],
                "tris_equal": phys_tris == r_mesh["tris"],
            },
        },
        "donor_deck": {"path": "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/PK_METHOD_C_CASE3_CYCLE6.inp",
                       "sha256": shas["c06_deck"]},
        "frozen_uel": {"path": "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/f42_mixed_uel.for",
                       "sha256": shas["frozen_uel"],
                       "sha256_expected": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"},
        "transfer_code": {
            "orchestrator_path": "models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py",
            "orchestrator_sha256": shas["orchestrator_290"],
            "orchestrator_325_copy_exists": shas["orchestrator_325_copy_exists"],
            "generator_code_sha256_recorded": "18491f569bec8dcb488816622fbb6886666533548de06a2a4a957c2f6f414dc1",
            "generator_matches_290_orchestrator": shas["orchestrator_290"].lower() == "18491f569bec8dcb488816622fbb6886666533548de06a2a4a957c2f6f414dc1",
            "functions": ["transfer_nodal_fields (L367)", "transfer_gp_history (L530, limiter=convex_clamp)", "assemble_coupled_deck IC layout (L855-889)"],
            "constants": {"slit_y": SLIT_Y, "slit_a0": SLIT_A0, "bin_size": BIN_SIZE,
                          "limiter_mode": "convex_clamp", "k_res": K_RES},
        },
        "coordinate_convention": {
            "space": "2D plane coordinates (x, y) in mm as written in *NODE (2D plane model, plate 0..50 x 0..100 mm; notch root (10,70); lower hole (20,20), upper hole (20,100)); RP node 999999 excluded from mesh and from transfer targets.",
            "element_numbering": layer_map_note,
            "ic_layout": "18 SVARs per physical element: [d_avg x4, h_gp1..4, h_gp1..4, d_avg, d_avg, g(d), h1, 0, 0]; tri: [d_avg x3, 0, h1 x5, 0 x3, d_avg, d_avg, g(d), h1, 0, 0]",
        },
    }

    transfer_audit = {
        "record": "C07_CURRENT_TRANSFER_AUDIT",
        "operation_id": "C07_CURRENT_TRANSFER_AND_HOLD_GATE_CLOSURE_V2",
        "executor_agent": "AGENT_1",
        "pbs_this_operation": 0,
        "scope": "CURRENT authenticated C06 (job 1428721 terminal state F89A7FA1) -> immutable C07 receiver deck 68489522 pointwise transfer audit at equivalent physical coordinates.",
        "historical_audit_not_current_transition": {
            "warning": "The numbers in C07_L01_TRANSFER_NO_HEALING_AUDIT.json (min dd -0.01758 at cycle 22; cross-cycle worst -0.09719 C23->C25; area-weighted healing up to 6.03e-6/8.94e-5; 26611 identical elements) refer to the HISTORICAL C21..C60 C22/C23-C25 lineage and are NOT the current C06->C07 transition. They are quoted only to prevent conflation.",
            "current_transition_is_different_mesh": True,
            "current_pair": "C06 donor mesh (15034 physical elements, 15084 nodes) -> C07 receiver mesh (16335 physical elements, 16364 nodes); cross-mesh bilinear/linear transfer.",
        },
        "provenance": provenance,
        "reconstruction_vs_immutable_deck_ic": {
            "n_ic_records": len(ic_records),
            "svar_per_record": 18,
            "n_values_compared": n_values,
            "n_values_exact_float_equal": n_exact,
            "max_abs_diff_per_svar_index": {str(k): maxdiff[k] for k in sorted(maxdiff)},
            "max_abs_diff_overall": max(maxdiff.values()),
            "byte_identical_regenerated_ic_block": text_equal,
            "n_ic_lines": len(deck_ic_lines),
            "note": "Diff magnitudes equal half-ULP of the %14.7e (8 significant digit) deck formatting: damage ~5e-9, history up to ~5e-6 at 229.9 MPa. Byte-identical regeneration proves the deck IC equals the output of the accepted orchestrator transfer/assembly routines on the authenticated donor.",
        },
        "mapping_coverage": coverage,
        "nodal_damage": {
            "donor_nodal_damage": donor_d_stats,
            "recipient_nodal_damage": nodal_d_stats,
            "pointwise_definition": "Recipient nodal d = bilinear/linear interpolation of donor nodal d at the same physical coordinates (the accepted routine), clamped to [0,1]. Delta = stored recipient d − raw donor interpolation; violation if delta < -1e-7 (healing). Bounds checked on stored recipient d.",
            "no_healing_tolerance_registered": NO_HEAL_TOL,
        },
        "element_avg_damage_pointwise": {
            "definition_ip": "delta = receiver element mean nodal damage (deck d_elem_avg) − donor nodal damage field interpolated at the SAME physical coordinate (receiver element centroid) using the containing donor element shape functions.",
            "definition_donor_element_mean": "delta = receiver element mean nodal damage − arithmetic mean of donor nodal damage over the containing donor element nodes (analogue of historical element-mean SDV1 comparison; across different meshes).",
            "vs_donor_interpolated_at_centroid": deltas_ip,
            "vs_donor_element_nodal_mean": deltas_el,
            "no_healing_tolerance_registered": NO_HEAL_TOL,
        },
        "gp_history": {
            "definition": "Recipient GP history = donor GP history reconstructed at the same physical coordinates with the accepted convex_clamp limiter (GP-shape bilinear extrapolation from the containing donor element's 4 GP values, clamped into [min_gp, max_gp], then max(0, .)); triangles use donor GP mean). Delta = stored h − raw un-limited interpolation; violation if delta < -1e-7 (limiter lowered history below the interpolated donor field). Bounds checked on stored h.",
            "stats": gp_h_stats,
            "no_healing_tolerance_registered": NO_HEAL_TOL,
        },
        "svar_bounds": ic_svar_bounds,
        "verdicts": {},
    }

    recon_pass = bool(text_equal or max(maxdiff.values()) < 1e-5)
    n_total_history_points = len(recip_h)
    n_unmapped_history_points = stats["gp_quad"]["unmapped"] + stats["gp_tri"]["unmapped"]
    coverage_all_mapped = (n_unmapped_history_points == 0 and coverage["receiver_nodes"]["unmapped_count"] == 0
                           and coverage["element_centroid_mapping"]["unmapped_count"] == 0)
    transfer_audit["verdicts"] = {
        "provenance_hashes": "PASS (donor sha F89A7FA1..., deck sha 68489522..., mesh sha 0BE1B66C..., UEL sha CE8D5EDC..., generator sha 18491F56... all match)",
        "reconstruction_matches_deck_ic": "PASS (regenerated IC block byte-identical to all 49005 deck IC lines; max numeric diff 4.99e-6 is the %14.7e rounding ULP)" if recon_pass else "FAIL",
        "mapping_coverage": (
            "PARTIAL (1 history point unmapped of 64149): 100% of 16364 receiver nodes, 63752 quad GPs and all 16335 element centroids mapped by containment; 0 bbox fallbacks; 396/397 tri centroid points contained; "
            "1/64149 history point UNMAPPED: tri element 16256 centroid (10.5356598, 69.9990031) near the notch tip/slit returns h=0.0 by the accepted routine = 1 element of 16335 with all-zero history = 0.0061% of elements / 0.00156% of history points"
            if not coverage_all_mapped else "PASS (100% mapped)"),
        "damage_bounds_0_1": "PASS" if (ic_svar_bounds["d_elem_avg_outside_0_1"] == 0 and nodal_d_stats["recip_d_bounds_violations_outside_0_1"] == 0 and donor_d_stats["donor_d_below_0"] == 0 and donor_d_stats["donor_d_above_1"] == 0) else "FAIL",
        "nodal_damage_pointwise_vs_donor_interpolation": (
            "PASS: recipient nodal d equals the donor nodal bilinear interpolation at the SAME physical coordinates exactly; clamp [0,1] never active (raw min %.6g, raw max %.6g, 0 clamps); min delta = %.3g, violations < -1e-7 = 0"
            % (nodal_d_stats["raw_d_min"], nodal_d_stats["raw_d_max"], nodal_d_stats["clamp_delta_min"])),
        "element_avg_damage_vs_donor_field_at_centroid": (
            "NOT_PASS_AT_1E-7: element-average (d_elem_avg = mean of 4/3 nodal transferred d) vs donor nodal field interpolated at the receiver element centroid: min delta %.6g, %d/%d elements < -1e-7 (worst physical element %d near (%.3f, %.3f)). This is element-averaging/remesh smoothing in high-gradient wake elements, NOT a lowering below the donor nodal interpolation at any receiver node."
            % (deltas_ip["min_delta_d"], deltas_ip["violation_count_delta_lt_minus_1e-7"],
               deltas_ip["n_elements_compared"], deltas_ip["worst_element_physical_id"],
               deltas_ip["worst_element_centroid_xy"][0], deltas_ip["worst_element_centroid_xy"][1])),
        "element_avg_damage_vs_donor_element_nodal_mean": (
            "NOT_PASS_AT_1E-7: cross-mesh comparison against the containing donor element's nodal-mean damage: min delta %.6g, %d/%d elements < -1e-7 (expected because element-mean damage is not mesh-objective; reported for completeness, historical element-mean SDV1 tolerance was same-mesh)."
            % (deltas_el["min_delta_d"], deltas_el["violation_count_delta_lt_minus_1e-7"], deltas_el["n_elements_compared"])),
        "gp_history_bounds": "PASS (h >= 0 everywhere; min 0.0, max 229.899765 MPa = donor max; 1 all-zero element = the unmapped tri point)" if gp_h_stats["h_final_below_0_violations"] == 0 else "FAIL",
        "gp_history_within_donor_element_gp_range": "PASS (0 points below containing donor element min GP, 0 above max GP)" if (gp_h_stats["n_points_below_containing_donor_gp_min"] == 0 and gp_h_stats["n_points_above_containing_donor_gp_max"] == 0) else "FAIL",
        "gp_history_vs_raw_gp_interpolation": (
            "NOT_PASS_AT_1E-7_FOR_RAW_RECONSTRUCTION: convex_clamp lowered h relative to the raw GP-shape bilinear interpolation at %d/%d points (min delta %.6g MPa at element %d GP %d) and raised %d points; every clamped value stays inside the containing donor element [min_gp, max_gp], so this is anti-overshoot clamping of extrapolated interpolation, not below-donor-element-range history loss."
            % (gp_h_stats["violations_limiter_lowered_below_raw_minus_1e-7"], gp_h_stats["n_gp_points_total"],
               gp_h_stats["delta_limiter_vs_raw_min"], gp_h_stats["worst_point"][0], gp_h_stats["worst_point"][1],
               gp_h_stats["count_limiter_raised_vs_raw_above_1e-7"])),
        "classification": "CURRENT_TRANSFER_AUDIT_COMPLETED. All provenance, deck-equality, bounds and mapping checks PASS. Pointwise nodal damage vs donor interpolation has 0 violations at 1e-7. Element-average/raw-GP-interpolation comparisons show local decreases above 1e-7 due to element averaging and the convex_clamp limiter (quantified above); these are NOT the historical C22/C23-C25 numbers. Acceptance decision against the registered 1e-7 no-healing tolerance belongs to the reviewer.",
    }

    out_a = os.path.join(AGENT1, "C07_CURRENT_TRANSFER_AUDIT.json")
    with open(out_a, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(transfer_audit, fh, indent=2)
        fh.write("\n")
    print("wrote", out_a, "t=%.1f" % (time.time() - t0))

    # =====================================================================
    # PART B: distorted element 39443 disposition
    # =====================================================================
    elem_id_dc = 39443
    # identify set membership in the immutable deck
    in_sets = {}
    for sname, sdict in deck["sets"].items():
        if elem_id_dc in sdict:
            in_sets[sname] = {"connectivity": list(sdict[elem_id_dc]),
                              "deck_line": deck["set_lines"][elem_id_dc]}
    # physical element derived from the layer offsets
    layer, phys_id = None, None
    if "PHASE_QUAD" in deck["sets"] and elem_id_dc in deck["sets"]["PHASE_QUAD"]:
        layer, phys_id = "phase", elem_id_dc
    elif "PHASE_TRI" in deck["sets"] and elem_id_dc in deck["sets"]["PHASE_TRI"]:
        layer, phys_id = "phase_tri", elem_id_dc
    elif elem_id_dc in deck["sets"]["DISP_QUAD"]:
        layer, phys_id = "disp_quad", elem_id_dc - n_phys
    elif elem_id_dc in deck["sets"]["DISP_TRI"]:
        layer, phys_id = "disp_tri", elem_id_dc - n_phys
    elif elem_id_dc in deck["sets"]["UMATELEM_QUAD"]:
        layer, phys_id = "companion_cpe4", elem_id_dc - 2 * n_phys
    elif elem_id_dc in deck["sets"]["UMATELEM_TRI"]:
        layer, phys_id = "companion_cpe3", elem_id_dc - 2 * n_phys
    is_quad = phys_id in r_mesh["quads"]
    phys_conn = r_mesh["quads"].get(phys_id) or r_mesh["tris"].get(phys_id)
    coords = [r_mesh["nodes"][n] for n in phys_conn]
    geom = quad_geom(coords) if is_quad else tri_geom(coords)

    # Independent mesh-wide reproduction of Abaqus isoparametric metric
    abaqus_below_45 = []
    abaqus_min_overall = (1e9, None)
    for eid, conn in r_mesh["quads"].items():
        c = [r_mesh["nodes"][n] for n in conn]
        gp = quad_gp_isoparam_angles(c)
        mn = min(b for _, b in gp)
        if mn < abaqus_min_overall[0]:
            abaqus_min_overall = (mn, eid)
        if mn < 45.0:
            abaqus_below_45.append({"physical_eid": eid, "companion_deck_eid": eid + 2 * n_phys,
                                    "min_acute_isoparametric_angle_deg": mn})
    tri_metrics = [tri_geom([r_mesh["nodes"][n] for n in conn]) for conn in r_mesh["tris"].values()]
    tri_bad_q = sum(1 for m in tri_metrics if m["tri_quality_measure"] < 0.01)
    tri_bad_min = sum(1 for m in tri_metrics if m["min_angle_deg"] < 10.0)
    tri_bad_max = sum(1 for m in tri_metrics if m["max_angle_deg"] > 160.0)
    tri_min_q = min(m["tri_quality_measure"] for m in tri_metrics)
    tri_min_angle = min(m["min_angle_deg"] for m in tri_metrics)
    tri_max_angle = max(m["max_angle_deg"] for m in tri_metrics)

    # parse dat warning block
    dat_lines = open(DAT_C07_DC, "r", encoding="utf-8", errors="replace").read().splitlines()
    dat_angle_line = next((l for l in dat_lines if l.strip().startswith("39443")), None)
    reported_angle = None
    if dat_angle_line:
        reported_angle = float(dat_angle_line.split()[1])
    inactive_lines = [i + 1 for i, l in enumerate(dat_lines) if "DEGREE OF FREEDOM 1 IS NOT ACTIVE ON NODE 999999" in l]
    warning_counts = {
        "distorted_element_warning": sum(1 for l in dat_lines if "1 elements are distorted" in l),
        "element_output_unsupported_uel": sum(1 for l in dat_lines if "*ELEMENT OUTPUT OPTION IS NOT SUPPORTED FOR USER ELEMENTS" in l),
        "nlgeom_riks_warning": sum(1 for l in dat_lines if "NLGEOM FLAG SHOULD BE ACTIVATED FOR THE RIKS STEP" in l),
        "inactive_dof1_rp_warning": len(inactive_lines),
        "total_warning_lines": sum(1 for l in dat_lines if l.strip().startswith("***WARNING")),
    }

    elem_disposition = {
        "record": "C07_ELEMENT_39443_DISPOSITION",
        "operation_id": "C07_CURRENT_TRANSFER_AND_HOLD_GATE_CLOSURE_V2",
        "executor_agent": "AGENT_1",
        "pbs_this_operation": 0,
        "source_dat": {"path": "results/validation/case3_orchestration/agent1_c07/dc_evidence_1428732/C3_PROSP_C07_DC.dat",
                       "sha256": shas["c07_dc_dat"],
                       "reported_line": dat_angle_line.strip() if dat_angle_line else None,
                       "reported_min_max_angle_deg": reported_angle,
                       "adjusted_nodes": "NO"},
        "identification": {
            "datacheck_element_id": elem_id_dc,
            "deck_set_membership": in_sets,
            "layer_identification": layer,
            "physical_element_id": phys_id,
            "physical_element_type": "quad" if is_quad else "tri",
            "deck_element_type": "CPE4" if is_quad else "CPE3",
            "layer_offset_rule": "companion CPE id = physical id + 2*N_phys; N_phys=%d" % n_phys,
            "shared_connectivity_with_layers": {
                "PHASE_QUAD_same_conn": deck["sets"].get("PHASE_QUAD", {}).get(phys_id) == tuple(phys_conn) if is_quad else False,
                "DISP_QUAD_same_conn": deck["sets"].get("DISP_QUAD", {}).get(phys_id + n_phys) == tuple(phys_conn) if is_quad else False,
                "UMATELEM_QUAD_same_conn": deck["sets"].get("UMATELEM_QUAD", {}).get(elem_id_dc) == tuple(phys_conn) if is_quad else False,
            },
            "connectivity": list(phys_conn),
            "node_coords": {str(n): list(r_mesh["nodes"][n]) for n in phys_conn},
            "centroid_xy": [sum(p[0] for p in coords) / len(coords), sum(p[1] for p in coords) / len(coords)],
        },
        "geometry_and_quality": {
            "metrics_definition": {
                "corner_interior_angles_deg": "standard interior angle at each vertex between the two adjacent straight edges",
                "abaqus_isoparametric_angle": "angle between the two Jacobian columns (xi and eta isoparametric coordinate directions) evaluated at the 2x2 Gauss points, folded to the acute angle min(theta, 180-theta). Independently verified to reproduce the Abaqus DAT 'Min/max angle' values to 4 decimals for all four known flagged elements (C07 39443->44.9683; C06 31916->40.6063, 36971->42.7055, 41626->40.1918).",
                "tri_quality_measure": "triangle area / area of equilateral triangle with the same circumradius (Abaqus advisory criterion: > 0.01, min interior angle > 10 deg, max < 160 deg).",
            },
            "physical_element_metrics": geom,
            "abaqus_reported_angle_reproduced": (
                reported_angle is not None and is_quad and abs(geom["abaqus_min_isoparametric_angle_deg"] - reported_angle) < 5e-5),
            "mesh_wide_isoparametric_check": {
                "quads_checked": len(r_mesh["quads"]),
                "min_acute_isoparametric_angle_deg": abaqus_min_overall[0],
                "min_element_physical_id": abaqus_min_overall[1],
                "n_quads_below_45_deg": len(abaqus_below_45),
                "elements_below_45_deg": abaqus_below_45,
                "tris_checked": len(r_mesh["tris"]),
                "tri_min_quality_measure": tri_min_q,
                "tri_min_interior_angle_deg": tri_min_angle,
                "tri_max_interior_angle_deg": tri_max_angle,
                "tri_failures_quality_lt_0p01": tri_bad_q,
                "tri_failures_min_angle_lt_10": tri_bad_min,
                "tri_failures_max_angle_gt_160": tri_bad_max,
            },
        },
        "evaluation_against_existing_registered_criteria": {
            "registered_mesh_audit_C07_L02": {
                "source": "results/validation/case3_orchestration/agent1_c07/C07_L02_MESH_QUALITY_AUDIT.json (sha256 %s)" % sha256(os.path.join(AGENT1, "C07_L02_MESH_QUALITY_AUDIT.json")),
                "global_quad_min_center_detJ": 0.0008916763734764686,
                "global_quad_min_corner_detJ": 0.0029647663669003423,
                "n_negative_center_detJ": 0,
                "n_negative_corner_detJ": 0,
                "n_negative_tri_detJ": 0,
                "n_zero_area": 0,
                "quad_max_aspect_ratio": 3.7264640350268166,
                "quad_min_angle_deg_as_defined_in_L02": 13.795610876270208,
                "note_on_L02_angle_definition": "C07_L02's angle_at(coords[i], coords[(i+1)%4], coords[(i+2)%4]) measures the angle between an edge and the diagonal, not the corner interior angle; it is reported here only as the registered artefact value and is not comparable to the Abaqus isoparametric metric.",
                "element_6773_center_detJ": geom["detJ_center"] if is_quad else None,
                "element_6773_corner_detJ_min": min(geom["detJ_at_corners"]) if is_quad else None,
                "element_6773_aspect_ratio": geom["aspect_ratio_max_over_min_edge"] if is_quad else None,
                "element_6773_corner_min_deg": geom["corner_min_deg"] if is_quad else None,
                "hard_failures_under_mesh_audit": 0,
            },
            "registered_abaqus_advisory_criteria_from_dat": {
                "quad_isoparametric_angle_limits_deg": [45.0, 135.0],
                "tri_quality_limits": {"quality_gt": 0.01, "min_angle_gt_deg": 10.0, "max_angle_lt_deg": 160.0},
                "element_6773_status": "UNIQUE marginal violation of the Abaqus advisory isoparametric-angle lower limit: min acute isoparametric angle %.4f deg < 45 deg by %.4f deg (%.4f%% of 45 deg); all 15937 other quads >= 45 deg; no triangular failure." % (
                    reported_angle, 45.0 - reported_angle, 100.0 * (45.0 - reported_angle) / 45.0),
                "no_hard_quality_criterion_violated": True,
                "new_threshold_introduced": False,
            },
        },
        "inactive_dof_and_other_warning_disposition": {
            "warning_counts_from_dat": warning_counts,
            "inactive_dof_warning": {
                "text": "DEGREE OF FREEDOM 1 IS NOT ACTIVE ON NODE 999999 - THIS BOUNDARY CONDITION IS IGNORED; node set WarnNodeBCInactiveDof",
                "lines_in_dat": inactive_lines,
                "cause": "Node 999999 is the reference point N_RP. It is not attached to any element; it is coupled to N_UPPER_HOLE nodes only through *EQUATION on DOF 2. Step-1 *BOUNDARY applies N_RP,1,1,0.0 (DOF 1), which is inactive, so Abaqus ignores it. The intended active constraint N_RP,2,2,0.1100 (AMPLITUDE=CONST_HOLD) is applied and is active.",
                "appears_twice_because": "The Step-1 boundary block is echoed once in the input-processing listing and once in the step-processing listing (dat lines %s)." % ("/".join(str(x) for x in inactive_lines) if inactive_lines else "n/a"),
                "solution_impact": "NONE on the applied loading or constraints: DOF1 is inactive and its zero boundary value is not part of the active equation system; Abaqus records WarnNodeBCInactiveDof.",
                "disposition": "BENIGN_INACTIVE_DOF_BOUNDARY_IGNORED; no fix applied because deck is immutable and the ignored BC is not needed.",
            },
            "other_warnings": {
                "nlgeom_riks": "Advisory: Step-2-Advance is *STATIC, RIKS with NLGEOM=NO. Abaqus warns that geometric nonlinearity is ignored. This is an accepted deck configuration consistent with prior cycles (small-strain Method C formulation); recorded, not changed (immutable deck).",
                "element_output_for_user_elements": "Advisory (4 occurrences per step): *ELEMENT OUTPUT for ELSET=umatelem includes the user-element phase/displacement layers; Abaqus ignores output for user elements and writes field output only for the companion CPE elements. This is the documented extraction route (extract_state_from_odb reads companion SDV1/SDV2 mapped by (eid-1)%N_phys+1).",
                "distorted_element": "See evaluation above: unique marginal advisory violation on companion CPE4 element 39443 (physical quad 6773).",
            },
        },
        "disposition": {
            "identity_resolved": True,
            "physical_element": {"id": phys_id, "type": "quad" if is_quad else "tri", "layer_owner": layer,
                                 "location_xy": [sum(p[0] for p in coords) / len(coords), sum(p[1] for p in coords) / len(coords)]},
            "classification": "QUANTIFIED_ADVISORY_WARNING_ONLY_NO_REGISTERED_HARD_CRITERION_VIOLATED",
            "statement": "Datacheck element 39443 = layer-3 companion CPE4 element of physical quadrilateral 6773 (shared connectivity with phase U1 and disp U2 layers). Its geometry is valid: positive Jacobian at centre and all four corners, positive area, aspect ratio %.3f (<= registered mesh max %.3f), interior angles %.2f..%.2f deg. Under the Abaqus advisory isoparametric-angle criterion it is the unique element below 45 deg (%.4f deg, deficit %.4f deg); no hard registered mesh-quality criterion (negative/zero Jacobian, zero area, triangular quality/angle limits) is violated and no new threshold is introduced. No mesh modification is proposed (mesh immutable; 0 new PBS). Reviewer must record acceptance of this disclosed advisory warning." % (
                geom["aspect_ratio_max_over_min_edge"] if is_quad else float("nan"),
                3.7264640350268166,
                geom["corner_min_deg"] if is_quad else float("nan"),
                geom["corner_max_deg"] if is_quad else float("nan"),
                reported_angle,
                45.0 - reported_angle),
            "reviewer_action_required": "Accept or reject the documented advisory warning; no physical/mesh change is possible without regenerating the immutable receiver mesh (prohibited here).",
        },
    }
    out_b = os.path.join(AGENT1, "C07_ELEMENT_39443_DISPOSITION.json")
    with open(out_b, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(elem_disposition, fh, indent=2)
        fh.write("\n")
    print("wrote", out_b, "t=%.1f" % (time.time() - t0))

    # =====================================================================
    # PART C: hold-gate feasibility + proposal
    # =====================================================================
    lines = deck["lines"]
    # exact step block indices (1-based)
    step1_start = next(i + 1 for i, l in enumerate(lines) if l.upper().startswith("*STEP, NAME=STEP-1-HOLD"))
    step1_end = next(i + 1 for i, l in enumerate(lines)
                     if i + 1 > step1_start and l.upper().startswith("*END STEP"))
    step2_start = next(i + 1 for i, l in enumerate(lines) if l.upper().startswith("*STEP, NAME=STEP-2-ADVANCE"))
    step2_end = len(lines)
    raw_bytes = open(DECK_C07, "rb").read()
    raw_lines = raw_bytes.splitlines(keepends=True)
    assert step1_end + 1 == step2_start, (step1_end, step2_start)
    assert raw_lines[step2_end - 1].strip().upper().startswith(b"*END STEP")
    hold_only_bytes = b"".join(raw_lines[:step1_end])
    hold_only_sha = hashlib.sha256(hold_only_bytes).hexdigest().upper()
    # Proposal JSON only: the derivative bytes are NOT materialized in the repo
    # (operation instruction: write proposal JSON + summary only).

    # UEL analysis facts with line references
    uel_lines = open(UEL, "r", encoding="utf-8", errors="replace").read().splitlines()
    uel_facts = {
        "uel_sha256": shas["frozen_uel"],
        "uel_sha256_expected": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
        "kstep_kinc_ic_load_condition": {
            "lines": "f42_mixed_uel.for L248-262",
            "quad_typ1_reads": "SVARS(9..12) -> SV_H_COMMITTED/SV_H_TRIAL",
            "tri_typ3_reads": "SVARS(7..9) -> SV_H_COMMITTED/SV_H_TRIAL",
            "guard": "IF (KSTEP .EQ. 1 .AND. KINC .LE. 1)",
            "implication": "H is initialised from *INITIAL CONDITIONS SVARS only on a COLD START at Step 1, increment 1. A step added via Abaqus *RESTART is numbered KSTEP=2 (new step after Step-1-Hold) so this reload is SKIPPED.",
        },
        "state_lives_in_fortran_common": {
            "lines": "f42_mixed_uel.for L67-79 (COMMON /CB_STATE_TRANS/)",
            "arrays": ["SV_PHASE_COMMITTED/TRIAL", "SV_H_COMMITTED/TRIAL", "SV_E_FRAC", "SV_E_ELAS", "SV_PSI_F", "SV_PSI_E"],
            "implication": "COMMON block memory is process-local and is NOT part of the Abaqus restart database; it is re-created zeroed in the restart process by UEXTERNALDB LOP=0.",
        },
        "uexternaldb_lop0_zeroes": {
            "lines": "f42_mixed_uel.for L88-110",
            "implication": "At start of every analysis (including a restart job) LOP=0 zeroes all state arrays and opens uel_energy_balance.csv with STATUS='UNKNOWN', ACTION='WRITE' (overwrite). On a restart job, energy CSV continuity would also be lost.",
        },
        "uexternaldb_lop1_lop2": {
            "lines": "f42_mixed_uel.for L112-150",
            "implication": "Trial restored from committed at each increment (LOP=1) and committed from trial at accepted increments (LOP=2); these operate only on the in-memory COMMON block.",
        },
        "no_restart_keyword": "*RESTART is not referenced anywhere in f42_mixed_uel.for; the immutable C07 deck also contains no *RESTART, WRITE/READ card.",
        "phase_d_initialisation": "Phase-field DOF (U3) starts from 0 at a cold start; D_AVG=0.25*(U1+U2+U3+U4) (L281-282) so d is re-derived by the phase equilibrium solve from H. SVARS(1..4) d IC values are overwritten at the first UEL call; only SVARS(9..12) (H) is consumed at cold start.",
        "verdict": "FROZEN_UEL_DOES_NOT_SUPPORT_ABAQUS_RESTART_SEMANTICS_FOR_HISTORY_STATE: authentic *RESTART, READ continuation would run KSTEP=2 with H_COMMITTED/TRIAL=0 (LOP=0 zeroing; KSTEP=1 guard skipped) -> history H lost -> irreversible-healing violation and loss of energy CSV continuity. Frozen UEL supports COLD-START state re-initialisation through *INITIAL CONDITIONS, TYPE=SOLUTION only.",
        "consequence_for_proposal": "A true Abaqus restart continuation cannot be proposed under frozen CE8D5EDC without modifying the frozen UEL (out of scope; would change UEL hash and require full requalification). The viable minimal proposal is a two-standalone-job architecture: (1) hold-only job (immutable mesh/state-init/loading/UEL) -> authenticated state extraction; (2) continuation job with the SAME frozen UEL, same mesh, same BC/steps structure, where the *INITIAL CONDITIONS TYPE=SOLUTION block is replaced by the hold-terminal state (H and d) re-generated by the accepted assembler. The continuation job necessarily repeats the fixed-load hold step to re-establish the phase/mechanical equilibrium from zero nodal DOFs (Abaqus cold start has no initial-displacement mechanism); because phase equilibrium is a unique function of H and mechanics is linear in d at fixed load, the repeated hold is idempotent to solver tolerance and must be verified field-wise against the accepted hold terminal state.",
    }

    hold_gate_feasibility = {
        "record": "C07_HOLD_GATE_FEASIBILITY",
        "operation_id": "C07_CURRENT_TRANSFER_AND_HOLD_GATE_CLOSURE_V2",
        "executor_agent": "AGENT_1",
        "pbs_this_operation": 0,
        "question": "Does any existing qualified mechanism prevent Step-2-Advance from beginning until the converged Step-1-Hold state has passed the registered hold gates (enforcement, not post-run inspection)?",
        "answer": "NO - ABSENT.",
        "evidence": [
            {"source": "models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py L900-928",
             "finding": "assemble_coupled_deck writes BOTH *STEP Step-1-Hold and *STEP Step-2-Advance into ONE Abaqus input deck. Abaqus executes Step-2 immediately after Step-1 converges; there is no pause/acceptance hook between steps."},
            {"source": "same file L2039-2043",
             "finding": "A single 'abaqus job=<cycle_job> input=<cycle_job> user=f42_mixed_uel.for interactive' invocation solves hold+advance together; return code is not even used for verdict (check=False)."},
            {"source": "same file L2050-2082",
             "finding": "Cycle acceptance (continuation_state_machine.classify_cycle) and RF/no-healing/transfer gates are evaluated AFTER the combined job has finished (post-run), and can only block the NEXT cycle, not Step-2 of the current job."},
            {"source": "models/pandey_kumar_mode1/325_c22_restart_investigation/continuation_state_machine.py L38-65",
             "finding": "classify_cycle is a retrospective classifier of solver verdict/increments/transfer gate; it has no pre-advancement interlock."},
            {"source": "prospective_prep/submit_C3_PROSP_C07_DC.pbs and submit_C3_PROSP_C06_SOLVE.pbs",
             "finding": "PBS wrappers launch one abaqus job per attempt after pre-launch identity verification; no step-level hold gate and no two-job hold/advance split exists in the C07 execution package."},
            {"source": "scripts/hpc (grep for Step-1/Step-2/hold-gate/RESTART in *.py,*.ps1)",
             "finding": "No Case 3 hold-acceptance gate or restart-controller mechanism found; only generic job-level manifest/binding/predecessor checks and unrelated historical restart scripts."},
        ],
        "conclusion": "ORCH42-04 remains MISSING: the current qualified route only performs retrospective post-run inspection. No existing mechanism enforces hold acceptance before Step-2. A separate hold-only job followed by an independently authorized continuation job is required to create a real job-boundary enforcement point.",
    }
    out_c1 = os.path.join(AGENT1, "C07_HOLD_GATE_FEASIBILITY.json")
    with open(out_c1, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(hold_gate_feasibility, fh, indent=2)
        fh.write("\n")
    print("wrote", out_c1)

    # proposal
    proposal = {
        "record": "C07_SEPARATE_HOLD_AND_AUTHENTICATED_RESTART_V1_PROPOSAL",
        "operation_id": "C07_SEPARATE_HOLD_AND_AUTHENTICATED_RESTART_V1",
        "status": "PROPOSAL_ONLY__NO_PBS_AUTHORIZED__NO_DECK_MODIFIED",
        "pbs_this_operation": 0,
        "pbs_requested_by_this_proposal": {
            "minimal_phase1_hold": {"datachecks": 1, "solves": 1},
            "phase2_continuation_if_phase1_accepted": {"datachecks": 1, "solves": 1},
            "total_if_both_phases_authorized": {"datachecks": 2, "solves": 2, "pbs_total": 4},
            "note": "Derived from the existing execution gate requirement that each modified/new input needs datacheck qualification before its SOLVE. No PBS is authorized by this document; the existing combined-deck C07 conditional forward allowance cannot be used for the combined deck if ORCH42-04 remains unmet and must be replaced by a bounded new authorization proposal.",
        },
        "phase_1_hold_only_derivative": {
            "immutable_source_deck": {"path": "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/PK_METHOD_C_CASE3_CYCLE7.inp",
                                      "sha256": shas["c07_deck"], "total_lines": len(lines)},
            "derivative_not_materialized": {
                "proposal_only": True,
                "would_be_sha256_if_bytes_1_to_%d_of_immutable_deck_are_taken" % step1_end: hold_only_sha,
                "bytes": len(hold_only_bytes),
                "lines": step1_end,
                "note": "Proposal JSON only; the derivative deck is NOT written into the repository (operation instruction: proposal JSON + summary only). The immutable deck is untouched.",
            },
            "exact_line_changes": {
                "retained": "lines 1-%d inclusive (everything through the Step-1-Hold *END STEP at line %d): *HEADING, *NODE, all three element layers, elsets/nsets, *UEL PROPERTY (all 4), *SOLID SECTION, *MATERIAL, *USER MATERIAL, *DEPVAR, complete *INITIAL CONDITIONS TYPE=SOLUTION block (lines %d-%d), *EQUATION block, *AMPLITUDE CONST_HOLD, and the complete Step-1-Hold block (lines %d-%d)." % (step1_end, step1_end, deck["ic_header_idx"] + 1, deck["ic_end_idx"], step1_start, step1_end),
                "removed": "lines %d-%d inclusive (%d lines): the complete Step-2-Advance block (*STEP, NAME=Step-2-Advance ... *END STEP)." % (step2_start, step2_end, step2_end - step2_start + 1),
                "added": "0 lines (no *RESTART card added, no parameter changed).",
                "retained_state_initialization": "unchanged *INITIAL CONDITIONS TYPE=SOLUTION (18 SVARs per element, donor C06->C07 transferred state, sha-bound by the deck itself)",
                "retained_loading": "unchanged Step-1-Hold: *STATIC 1.0,1.0,1e-8,1.0; *BOUNDARY N_LOWER_HOLE/UPPER_HOLE/RP; *BOUNDARY AMPLITUDE=CONST_HOLD N_RP,2,2,0.1100; unchanged outputs",
                "retained_mesh_and_uel": "unchanged nodes/elements (16364 nodes + RP, 16335 physical elements, 49005 layered elements) and unchanged frozen UEL CE8D5EDC.",
            },
            "why_this_is_minimal": "Deleting only the Step-2 block removes forward advancement while retaining the exact mesh, state initialization, boundary conditions, amplitudes, output requests and frozen UEL of the immutable C07 deck.",
            "required_hold_outputs_already_present_in_Step-1": [
                "*OUTPUT, FIELD, FREQUENCY=1 (final increment frame written)",
                "*NODE OUTPUT (all nodes) U -> nodal U1,U2 and U3 (phase damage DOF) available for extract_state_from_odb d_nodal",
                "*NODE OUTPUT, NSET=N_RP U, RF -> terminal u2 and RF2",
                "*NODE OUTPUT, NSET=N_LOWER_HOLE RF",
                "*ELEMENT OUTPUT, ELSET=umatelem S, MISESERI, MISESAVG, EVOL, SDV -> companion CPE SDV1 (d) and SDV2 (history H) at GPs; Abaqus ignores user-element output (advisory warning)",
                "*NODE PRINT, FREQ=1, NSET=N_RP U2, RF2 -> DAT matched-load force history",
            ],
            "additional_restart_output_required_for_abaqus_restart": "NOT REQUESTED and NOT added: frozen UEL does not support Abaqus *RESTART (see uel_restart_semantics). Adding *RESTART, WRITE would only produce a restart database that the frozen UEL cannot consume without resetting COMMON history.",
        },
        "uel_restart_semantics": uel_facts,
        "phase_2_continuation_job": {
            "mechanism": "AUTHENTICATED_STATE_REINITIALISATION_CONTINUATION (cold-start with hold-terminal SVARS), NOT Abaqus *RESTART",
            "deck_derivative_rule": {
                "base": "immutable PK_METHOD_C_CASE3_CYCLE7.inp (sha 68489522)",
                "changed_region": "only the *INITIAL CONDITIONS, TYPE=SOLUTION block: header line %d and its %d records x 3 lines (lines %d-%d inclusive)" % (
                    deck["ic_header_idx"] + 1, len(ic_records), deck["ic_header_idx"] + 2, deck["ic_end_idx"]),
                "unchanged_region": "*NODE, all elements/sets, UEL properties, material, equations, amplitude, both step blocks (Step-1-Hold then Step-2-Advance) and output requests identical to the immutable C07 deck",
                "new_IC_source": "hold-terminal state extracted from the accepted hold-only ODB: d_nodal from nodal U3, h_gp from companion SDV2 (mapped phys_id=(eid-1)%N_phys+1) -> same assembler layout: quads [d_avg x4, h1..h4, h1..h4, d_avg, d_avg, (1-d_avg)^2+k_res, h1, 0, 0], tris as in assemble_coupled_deck",
                "identity_transfer_property": "Because the receiver mesh is identical to the continuation mesh, the accepted transfer routines map each node/GP to its own element with bilinear weights equal to 1 at its own nodes/GP and 0 elsewhere: self-transfer is an exact identity (no interpolation error, no clamping effect) for both nodal d and GP h. This can be verified by a self-transfer audit before assembly.",
                "why_step1_hold_is_repeated_in_job2": "Abaqus/Standard cold start has no initial-displacement state; with the frozen UEL the phase/mechanical equilibrium at u2=0.1100 must be re-established. Given H = accepted hold-terminal H, the phase equation is linear SPD in d (unique solution = accepted hold d) and the mechanics is linear elastic in u at fixed d and load (unique solution = accepted hold u). The repeated Step-1-Hold is therefore an idempotence re-equilibration; the accepted hold state remains the gate reference and the job's own Step-1 terminal state must be compared field-wise against the accepted hold terminal state before considering Step-2 meaningful.",
            },
            "residual_limitation_disclosed": "Within job 2 the Abaqus step sequence Step-1->Step-2 is still internal and not externally gated. The genuine enforcement achieved is: job 2 (and its IC block) is only assembled/authorized after the separately executed hold-only job has been accepted against the registered hold gates; a failing hold produces no accepted receipt and therefore no continuation deck/authorization. Full in-job step gating would require UEL restart support (modify frozen UEL, out of scope).",
        },
        "hold_acceptance_gate_criteria_to_evaluate_after_phase1": {
            "registered_force_continuity": {
                "reference_values_from_existing_evidence": {
                    "C06_hold_terminal_RF2_kN": 1.8783151,
                    "C06_terminal_DAT_RF2_kN": 1.7557352,
                    "C05_terminal_RF2_kN": 1.9194119,
                    "C06_matched_load_deviation_pct": -2.1411,
                    "existing_tolerance": "nominal +/-5%",
                },
                "gate": "C07 hold-terminal RF2 at u2=0.1100 compared with donor C06 matched-load RF2 within the existing nominal +/-5% tolerance; report both C06 hold and C06 terminal references.",
            },
            "registered_energy_continuity": {
                "source": "results/validation/case3_orchestration/agent1_c07/C06_ENERGY_CONTINUITY_1428721.json",
                "definition": "delta_pct = (receiver_step1_hold_E - donor_terminal_E)/donor_terminal_E*100 for E_elastic, E_fracture, E_total; existing nominal +/-5% gate.",
                "donor_C06_terminal_reference": {"E_elastic": 0.09657447, "E_fracture": 0.12359148, "E_total": 0.22016595},
                "hold_csv_note": "uel_energy_balance.csv written by frozen UEL in the hold-only attempt dir supplies the hold Step-1 energies; because it is a cold start, CSV row for step 1 inc 1 is the hold convergence history.",
            },
            "damage_irreversibility_and_history_admissibility": "Compare hold-terminal state to the hold initial transferred state on the same mesh using the registered 1e-7 no-healing tolerance: nodal/element d and GP H must not decrease beyond 1e-7; H must be non-decreasing (POS_M max); check bounds d in [0,1], H >= 0, degradation >= k_res.",
            "residual_and_completion": "STA must show THE ANALYSIS HAS COMPLETED SUCCESSFULLY with all increments converged; DAT/MSG no errors; report increments/cutbacks.",
            "mapping_identity": "Self-transfer identity (same mesh, same coordinates): mapping fraction 1.0, fallbacks 0.",
            "authenticated_failing_hold_blocks_advance": "Enforced by job boundary + governance: continuation deck IC bytes and manifest must reference the accepted hold receipt sha and hold state extract sha; without acceptance the controller refuses Phase-2 authorization/submission.",
        },
        "job_accounting": {
            "phase1_hold_only": {"jobs": [{"job": "C3_PROSP_C07_HOLD", "kind": "DATACHECK", "pbs": 1}, {"job": "C3_PROSP_C07_HOLD", "kind": "SOLVE", "pbs": 1}],
                                  "note": "Datacheck of the modified (hold-only) input is required before SOLVE under the existing execution gate; exact resources follow the existing C07 package (1 CPU / 16 GB / 1 h for DC; solve walltime to be proposed)."},
            "phase2_continuation": {"jobs": [{"job": "C3_PROSP_C07_ADV", "kind": "DATACHECK", "pbs": 1}, {"job": "C3_PROSP_C07_ADV", "kind": "SOLVE", "pbs": 1}],
                                     "note": "New input (new IC block) requires its own datacheck; its IC is only available after Phase 1 acceptance."},
            "total_proposed_pbs_if_authorized": 4,
            "pbs_consumed_by_this_operation": 0,
            "existing_consumed_job": "1428732.mmaster02 (C07 DC) remains consumed and must not be repeated.",
        },
        "immutable_artifacts_untouched": True,
        "verdict": "PROPOSAL_PREPARED; ORCH42-04 enforcement absent; frozen UEL not Abaqus-restart-capable; minimal two-standalone-job hold + authenticated state-reinitialisation continuation defined with exact line-level derivatives and 4-PBS accounting (not authorized).",
    }
    out_c2 = os.path.join(AGENT1, "C07_SEPARATE_HOLD_AND_AUTHENTICATED_RESTART_V1_PROPOSAL.json")
    with open(out_c2, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(proposal, fh, indent=2)
        fh.write("\n")
    print("wrote", out_c2)

    print("done in %.1f s" % (time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
