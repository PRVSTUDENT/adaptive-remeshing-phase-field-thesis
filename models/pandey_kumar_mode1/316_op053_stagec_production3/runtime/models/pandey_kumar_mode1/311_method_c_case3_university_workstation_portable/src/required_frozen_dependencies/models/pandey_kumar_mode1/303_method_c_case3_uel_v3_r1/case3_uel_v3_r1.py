# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/303_method_c_case3_uel_v3_r1/case3_uel_v3_r1.py
===========================================================================
Isolated Package 303 Stage J implementation for the same-state combined
constrained phase-field UEL research variant (f42_mixed_uel_v3.for).

Reserves and preserves all frozen baselines (CE8D5EDC..., D9C47D11..., 6B421EB1...)
and historical packages (171 R12, 296..302). Fixes:
  - V302-COUPLING-01: same-state combined JTYPE=11 (Q4) and JTYPE=13 (T3) elements
    with DOFs (1,2,3) and full 4-block tangent [K_uu, K_ud; K_du, K_dd];
  - V302-PROPS-01 / V302-COMMIT-01..03 / V302-FINITE-01 / V302-NONMUTATING-01;
  - V302-AUDIT-01: failed increments cannot advance tracked lower bounds;
  - V302-AUDIT-02: missing energy rows fail explicitly instead of defaulting 0.0;
  - V302-RIKS-LPF-01: extract authoritative RIKS LPF from .sta / .dat;
  - V302-UNITS-01: explicit kN / mm / kN*mm (GPa = kN/mm^2) unit convention.
"""

from __future__ import print_function, division

import csv
import importlib.util
import math
import os
import re
import sys

import numpy as np

PKG303_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(PKG303_DIR, "..", "..", ".."))
PKG302_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "302_method_c_case3_uel_v2_r1")
PKG301_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "301_method_c_case3_defect_resolution_r4")
UEL_V3_PATH = os.path.join(PKG303_DIR, "f42_mixed_uel_v3.for")
CRITERIA_PATH = os.path.join(PKG303_DIR, "PROSPECTIVE_ACCEPTANCE_CRITERIA.json")
UEL_CAPACITY = 150000

PHYSICAL_UNITS = {
    "length": "mm",
    "displacement": "mm",
    "force": "kN",
    "youngs_modulus": "kN/mm^2 (GPa)",
    "fracture_toughness_Gc": "kN/mm",
    "energy_thickness_t1mm": "kN*mm (mJ at thickness=1 mm)",
    "stress": "kN/mm^2 (GPa)",
}


def _load_isolated_module(module_name, file_path):
    """Load module under an explicit unique sys.modules key to avoid package collisions."""
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


_r4 = _load_isolated_module(
    "pkg301_case3_defect_resolution_r4",
    os.path.join(PKG301_DIR, "case3_defect_resolution_r4.py"),
)
_pdas = _load_isolated_module(
    "pkg301_pdas_phase_field",
    os.path.join(PKG301_DIR, "pdas_phase_field.py"),
)
_v2 = _load_isolated_module(
    "pkg302_case3_uel_v2_r1",
    os.path.join(PKG302_DIR, "case3_uel_v2_r1.py"),
)

# Re-export verified helpers cleanly without duplication
FROZEN_UEL_SHA256 = _r4.FROZEN_UEL_SHA256
CAPACITY_UEL_SHA256 = _v2.CAPACITY_UEL_SHA256
GP_ENGINE_SHA256 = _v2.GP_ENGINE_SHA256
compute_sha256 = _r4.compute_sha256
parse_sta_file = _r4.parse_sta_file
parse_node_print_u3_from_dat = _r4.parse_node_print_u3_from_dat
extract_topological_boundary_sets = _r4.extract_topological_boundary_sets
verify_graph_crack_connectivity = _r4.verify_graph_crack_connectivity
transfer_nodal_fields_audited = _r4.transfer_nodal_fields_audited

InfeasibleBoundsError = _pdas.InfeasibleBoundsError
assemble_phase_system = _pdas.assemble_phase_system
validate_or_reject_box_bounds = _pdas.validate_or_reject_box_bounds
compute_kkt_metrics = _pdas.compute_kkt_metrics
solve_box_pdas = _pdas.solve_box_pdas

u5_element_residual_and_tangent = _v2.u5_element_residual_and_tangent
solve_coupled_phase_u5_system = _v2.solve_coupled_phase_u5_system
build_u5_node_mapping = _v2.build_u5_node_mapping
validate_u5_node_mapping = _v2.validate_u5_node_mapping
parse_all_node_print_blocks_from_dat = _v2.parse_all_node_print_blocks_from_dat


def _shape_q4(xi, eta):
    n = np.array([
        0.25 * (1.0 - xi) * (1.0 - eta),
        0.25 * (1.0 + xi) * (1.0 - eta),
        0.25 * (1.0 + xi) * (1.0 + eta),
        0.25 * (1.0 - xi) * (1.0 + eta),
    ], dtype=np.float64)
    dn = np.array([
        [-0.25 * (1.0 - eta), 0.25 * (1.0 - eta), 0.25 * (1.0 + eta), -0.25 * (1.0 + eta)],
        [-0.25 * (1.0 - xi), -0.25 * (1.0 + xi), 0.25 * (1.0 + xi), 0.25 * (1.0 - xi)],
    ], dtype=np.float64)
    return n, dn


def _shape_t3():
    xi = 0.333333333333333
    eta = 0.333333333333333
    n = np.array([xi, eta, 1.0 - xi - eta], dtype=np.float64)
    dn = np.array([
        [1.0, 0.0, -1.0],
        [0.0, 1.0, -1.0],
    ], dtype=np.float64)
    return n, dn


def combined_q4_t3_residual_and_tangent(coords, u_loc, d_loc, h_committed, props_mat):
    """
    Exact Python mathematical mirror of JTYPE=11 (Q4) and JTYPE=13 (T3) in f42_mixed_uel_v3.for.

    Args:
        coords: (nnode, 2) array of nodal coordinates (4x2 for Q4, 3x2 for T3)
        u_loc: (2*nnode,) mechanical displacements [u1x, u1y, ...]
        d_loc: (nnode,) phase damage values [d1, ..., dn]
        h_committed: (ngpt,) committed GP history (4 for Q4, 1 for T3)
        props_mat: (l0, Gc, E, nu, k_res)

    Returns dict with r_u, r_d, k_uu, k_ud, k_du, k_dd, h_trial, e_elas, e_frac, deg.
    """
    coords = np.asarray(coords, dtype=np.float64)
    u_loc = np.asarray(u_loc, dtype=np.float64)
    d_loc = np.asarray(d_loc, dtype=np.float64)
    h_committed = np.asarray(h_committed, dtype=np.float64)
    l0, gc, e_mod, nu, k_res = [float(x) for x in props_mat]

    nnode = coords.shape[0]
    if nnode == 4:
        ngpt = 4
        gp_pts = [
            (-0.577350269189626, -0.577350269189626, 1.0),
            (0.577350269189626, -0.577350269189626, 1.0),
            (0.577350269189626, 0.577350269189626, 1.0),
            (-0.577350269189626, 0.577350269189626, 1.0),
        ]
    elif nnode == 3:
        ngpt = 1
        gp_pts = [(0.333333333333333, 0.333333333333333, 0.5)]
    else:
        raise ValueError("Unsupported nnode=%d (expected 4 or 3)" % nnode)

    if not (np.all(np.isfinite(u_loc)) and np.all(np.isfinite(d_loc)) and np.all(np.isfinite(h_committed))):
        raise ValueError("Non-finite input to combined_q4_t3_residual_and_tangent")

    d_avg = float(np.mean(d_loc))
    deg = (1.0 - d_avg) ** 2 + k_res
    d_deg_dd = -2.0 * (1.0 - d_avg) / float(nnode)

    c11 = e_mod * (1.0 - nu) / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c12 = e_mod * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c22 = c11
    c33 = e_mod / (2.0 * (1.0 + nu))
    c_mat = np.array([[c11, c12, 0.0], [c12, c22, 0.0], [0.0, 0.0, c33]], dtype=np.float64)

    r_u = np.zeros(2 * nnode, dtype=np.float64)
    r_d = np.zeros(nnode, dtype=np.float64)
    k_uu = np.zeros((2 * nnode, 2 * nnode), dtype=np.float64)
    k_ud = np.zeros((2 * nnode, nnode), dtype=np.float64)
    k_du = np.zeros((nnode, 2 * nnode), dtype=np.float64)
    k_dd = np.zeros((nnode, nnode), dtype=np.float64)
    h_trial = np.zeros(ngpt, dtype=np.float64)
    e_elas = 0.0
    e_frac = 0.0

    for kpt in range(ngpt):
        xi, eta, wt = gp_pts[kpt]
        n_vec, dn = _shape_q4(xi, eta) if nnode == 4 else _shape_t3()
        jac = dn.dot(coords)
        detj = float(jac[0, 0] * jac[1, 1] - jac[0, 1] * jac[1, 0])
        if detj <= 0.0:
            raise ValueError("Non-positive Jacobian detJ=%g" % detj)
        cjac = detj * wt
        invj = np.array([[jac[1, 1], -jac[0, 1]], [-jac[1, 0], jac[0, 0]]], dtype=np.float64) / detj
        grad_n = invj.dot(dn)  # (2, nnode)

        b_mech = np.zeros((3, 2 * nnode), dtype=np.float64)
        for ia in range(nnode):
            b_mech[0, 2 * ia] = grad_n[0, ia]
            b_mech[1, 2 * ia + 1] = grad_n[1, ia]
            b_mech[2, 2 * ia] = grad_n[1, ia]
            b_mech[2, 2 * ia + 1] = grad_n[0, ia]

        strain = b_mech.dot(u_loc)
        stress0 = c_mat.dot(strain)
        stress = deg * stress0
        f0_gp = cjac * b_mech.T.dot(stress0)
        r_u += deg * f0_gp
        for ib in range(nnode):
            k_ud[:, ib] += d_deg_dd * f0_gp
        k_uu += cjac * deg * (b_mech.T.dot(c_mat).dot(b_mech))

        e11, e22, e12 = strain[0], strain[1], 0.5 * strain[2]
        tr_e = e11 + e22
        e_pos = tr_e if tr_e > 0.0 else 0.0
        pos_m = 0.5 * c12 * (e_pos ** 2) + c33 * (e11 ** 2 + e22 ** 2 + 2.0 * (e12 ** 2))
        h_base = float(h_committed[kpt])
        is_hist_act = pos_m > h_base
        hist = pos_m if is_hist_act else h_base
        h_trial[kpt] = hist

        d_pt = float(n_vec.dot(d_loc))
        grad_d = grad_n.dot(d_loc)
        grad_d_sq = float(grad_d.dot(grad_d))

        r_d += cjac * (
            (gc * l0) * grad_n.T.dot(grad_d)
            + ((gc / l0) * d_pt + 2.0 * hist * (d_pt - 1.0)) * n_vec
        )
        k_dd += cjac * (
            (gc * l0) * (grad_n.T.dot(grad_n))
            + (gc / l0 + 2.0 * hist) * np.outer(n_vec, n_vec)
        )
        if is_hist_act:
            s_pos = np.array([
                c12 * e_pos + 2.0 * c33 * e11,
                c12 * e_pos + 2.0 * c33 * e22,
                c33 * strain[2],
            ], dtype=np.float64)
            dpos_du = b_mech.T.dot(s_pos)
            k_du += cjac * 2.0 * (d_pt - 1.0) * np.outer(n_vec, dpos_du)

        psi_e = 0.5 * float(stress.dot(strain))
        psi_f = gc * (0.5 * (d_pt ** 2) / l0 + 0.5 * l0 * grad_d_sq)
        e_elas += cjac * psi_e
        e_frac += cjac * psi_f

    return {
        "r_u": r_u,
        "r_d": r_d,
        "k_uu": k_uu,
        "k_ud": k_ud,
        "k_du": k_du,
        "k_dd": k_dd,
        "h_trial": h_trial,
        "e_elas": float(e_elas),
        "e_frac": float(e_frac),
        "deg": float(deg),
    }


def assemble_combined_system_residuals(nodes, quads, tris, props_mat, u_vec_by_nid, d_by_nid, h_committed, lb_by_nid, ub_by_nid, lam_by_nid, pen_c=1.0):
    """
    Assemble global combined mechanical residual R_u and constrained phase residual (r_d + lam, Phi)
    directly from nodal displacement and damage states using the same-state combined operator.
    """
    sorted_nids = sorted(nodes.keys())
    nid_to_idx = {nid: i for i, nid in enumerate(sorted_nids)}
    n = len(sorted_nids)
    r_u_global = np.zeros(2 * n, dtype=np.float64)
    r_d_global = np.zeros(n, dtype=np.float64)
    phi_global = np.zeros(n, dtype=np.float64)
    h_trial_map = {}
    e_elas_tot = 0.0
    e_frac_tot = 0.0

    for eid in sorted(quads.keys()):
        conn = quads[eid]
        coords = np.array([nodes[nid] for nid in conn], dtype=np.float64)
        u_loc = np.array([c for nid in conn for c in u_vec_by_nid[nid]], dtype=np.float64)
        d_loc = np.array([d_by_nid[nid] for nid in conn], dtype=np.float64)
        h_comm = np.array([h_committed[(eid, g)] for g in range(1, 5)], dtype=np.float64)
        res = combined_q4_t3_residual_and_tangent(coords, u_loc, d_loc, h_comm, props_mat)
        for ia, nid in enumerate(conn):
            idx = nid_to_idx[nid]
            r_u_global[2 * idx] += res["r_u"][2 * ia]
            r_u_global[2 * idx + 1] += res["r_u"][2 * ia + 1]
            r_d_global[idx] += res["r_d"][ia]
        for g in range(4):
            h_trial_map[(eid, g + 1)] = float(res["h_trial"][g])
        e_elas_tot += res["e_elas"]
        e_frac_tot += res["e_frac"]

    for eid in sorted(tris.keys()):
        conn = tris[eid]
        coords = np.array([nodes[nid] for nid in conn], dtype=np.float64)
        u_loc = np.array([c for nid in conn for c in u_vec_by_nid[nid]], dtype=np.float64)
        d_loc = np.array([d_by_nid[nid] for nid in conn], dtype=np.float64)
        h_comm = np.array([h_committed[(eid, 1)]], dtype=np.float64)
        res = combined_q4_t3_residual_and_tangent(coords, u_loc, d_loc, h_comm, props_mat)
        for ia, nid in enumerate(conn):
            idx = nid_to_idx[nid]
            r_u_global[2 * idx] += res["r_u"][2 * ia]
            r_u_global[2 * idx + 1] += res["r_u"][2 * ia + 1]
            r_d_global[idx] += res["r_d"][ia]
        h_trial_map[(eid, 1)] = float(res["h_trial"][0])
        e_elas_tot += res["e_elas"]
        e_frac_tot += res["e_frac"]

    lam_vec = np.array([lam_by_nid[nid] for nid in sorted_nids], dtype=np.float64)
    branches = []
    for idx, nid in enumerate(sorted_nids):
        u5 = u5_element_residual_and_tangent(
            d_by_nid[nid], lam_by_nid[nid], lb_by_nid[nid], ub_by_nid[nid], pen_c=pen_c
        )
        phi_global[idx] = u5["phi"]
        branches.append(u5["branch"])

    return {
        "nids": sorted_nids,
        "nid_to_idx": nid_to_idx,
        "r_u_global": r_u_global,
        "r_d_phys": r_d_global,
        "stationarity_vec": r_d_global + lam_vec,
        "phi_vec": phi_global,
        "branches": branches,
        "h_trial": h_trial_map,
        "e_elas_total": float(e_elas_tot),
        "e_frac_total": float(e_frac_tot),
    }


def write_small_uel_v3_probe_deck(
    inp_path,
    nodes,
    quads,
    tris,
    props_mat,
    h_init,
    step_lines,
    lb_vec,
    ub_vec,
    pen_c=1.0,
    commit_stat_tol=1.0e-7,
    node_print_extra=("U1", "U2", "RF1", "RF2"),
):
    """
    Write a Package 303 small-patch Abaqus deck using:
      - JTYPE=11 (Q4) and JTYPE=13 (T3) combined DOFs (1, 2, 3), NPROPS=7 (PROPS(7)=2.0), NSVARS=22;
      - JTYPE=5 (1-node U5) DOFs (3, 4), NPROPS=10, NSVARS=22;
      - CPE4/CPE3 companion elements at 2*N_PHYS + eid;
      - Uniform 22-slot *INITIAL CONDITIONS, TYPE=SOLUTION with SVARS(19..22) carrying
        exact topological U5 slot IDs.
    """
    l0, gc, e_mod, nu, k_res = [float(x) for x in props_mat]
    all_eids = sorted(set(quads.keys()) | set(tris.keys()))
    n_phys = max(all_eids)
    assert all_eids == list(range(1, n_phys + 1)), "Probe requires contiguous 1..N_PHYS elements"

    phase_elems = {**quads, **tris}
    u5_offset = 3 * n_phys
    u5_entries = build_u5_node_mapping(phase_elems, nodes, u5_offset)
    expected_phase_nids = set(nid for conn in phase_elems.values() for nid in conn)
    validate_u5_node_mapping(u5_entries, expected_phase_nids, u5_offset, nodes)
    nid_to_u5_slot = {int(row["nid"]): int(row["slot"]) for row in u5_entries}

    sorted_nids = sorted(nodes.keys())
    nid_to_idx = {nid: i for i, nid in enumerate(sorted_nids)}
    lb_arr, ub_arr, _ = validate_or_reject_box_bounds(
        lb_vec, ub_vec, node_ids=sorted_nids, production_strict=True
    )

    for eid in quads:
        for gpt in range(1, 5):
            hv = h_init[(eid, gpt)]
            if not math.isfinite(hv) or hv < 0.0:
                raise ValueError("Invalid H_init at Q4 elem %d gp %d: %r" % (eid, gpt, hv))
    for eid in tris:
        hv = h_init[(eid, 1)]
        if not math.isfinite(hv) or hv < 0.0:
            raise ValueError("Invalid H_init at T3 elem %d gp 1: %r" % (eid, hv))

    with open(inp_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("*HEADING\nPKG303 UEL-V3 COMBINED SAME-STATE PROBE (CONSTR_MODE=2)\n")
        out.write("*PREPRINT, ECHO=NO, MODEL=NO, HISTORY=NO\n")
        out.write("*NODE\n")
        for nid in sorted_nids:
            out.write("%d, %.10f, %.10f\n" % (nid, nodes[nid][0], nodes[nid][1]))

        if quads:
            out.write("*USER ELEMENT, NODES=4, TYPE=U11, PROPERTIES=7, COORDINATES=2, VARIABLES=22, UNSYMM\n1, 2, 3\n")
            out.write("*ELEMENT, TYPE=U11, ELSET=COMB_QUAD\n")
            for eid in sorted(quads.keys()):
                out.write("%d, %d, %d, %d, %d\n" % ((eid,) + quads[eid]))

        if tris:
            out.write("*USER ELEMENT, NODES=3, TYPE=U13, PROPERTIES=7, COORDINATES=2, VARIABLES=22, UNSYMM\n1, 2, 3\n")
            out.write("*ELEMENT, TYPE=U13, ELSET=COMB_TRI\n")
            for eid in sorted(tris.keys()):
                out.write("%d, %d, %d, %d\n" % ((eid,) + tris[eid]))

        out.write("*USER ELEMENT, NODES=1, TYPE=U5, PROPERTIES=10, COORDINATES=2, VARIABLES=22, UNSYMM\n3, 4\n")
        out.write("*ELEMENT, TYPE=U5, ELSET=CONSTR_U5\n")
        for row in u5_entries:
            out.write("%d, %d\n" % (row["u5_eid"], row["nid"]))

        if quads:
            out.write("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad\n")
            for eid in sorted(quads.keys()):
                out.write("%d, %d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + quads[eid]))
        if tris:
            out.write("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri\n")
            for eid in sorted(tris.keys()):
                out.write("%d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + tris[eid]))

        all_vis = []
        if quads:
            all_vis.append("umatelem_quad")
        if tris:
            all_vis.append("umatelem_tri")
        out.write("*ELSET, ELSET=All_elem\n" + ", ".join(all_vis) + "\n*ELSET, ELSET=umatelem\nAll_elem\n")

        min_y = min(xy[1] for xy in nodes.values())
        max_y = max(xy[1] for xy in nodes.values())
        bot_nids = [n for n in sorted_nids if abs(nodes[n][1] - min_y) < 1.0e-9]
        top_nids = [n for n in sorted_nids if abs(nodes[n][1] - max_y) < 1.0e-9]
        out.write("*NSET, NSET=N_BOT\n" + ", ".join(str(x) for x in bot_nids) + "\n")
        out.write("*NSET, NSET=N_TOP\n" + ", ".join(str(x) for x in top_nids) + "\n")
        out.write("*NSET, NSET=N_SIDES\n" + ", ".join(str(x) for x in sorted_nids) + "\n")

        if quads:
            out.write("*UEL PROPERTY, ELSET=COMB_QUAD\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys)
            ))
        if tris:
            out.write("*UEL PROPERTY, ELSET=COMB_TRI\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys)
            ))
        out.write(
            "*UEL PROPERTY, ELSET=CONSTR_U5\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0, %.1f,\n%.10f, %.6e\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys), float(u5_offset), float(pen_c), float(commit_stat_tol)
            )
        )

        out.write("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n")
        out.write("*MATERIAL, NAME=DUMMY_MAT\n*USER MATERIAL, CONSTANTS=3\n%.6f, %.6f, %.1f\n*DEPVAR\n20\n" % (
            e_mod, nu, float(n_phys)
        ))

        out.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in sorted(quads.keys()):
            h1, h2, h3, h4 = [h_init[(eid, g)] for g in range(1, 5)]
            slots = [float(nid_to_u5_slot[nid]) for nid in quads[eid]]
            sv = [0.0] * 4 + [h1, h2, h3, h4, h1, h2, h3, h4, 0.0, 0.0, 1.0 + k_res, h1, 0.0, 0.0] + slots
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:22]) + "\n")
        for eid in sorted(tris.keys()):
            hv = h_init[(eid, 1)]
            slots = [float(nid_to_u5_slot[nid]) for nid in tris[eid]] + [0.0]
            sv = [0.0, 0.0, 0.0, 0.0, hv, hv, hv, hv, hv, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0 + k_res, hv, 0.0, 0.0] + slots
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:22]) + "\n")
        for row in u5_entries:
            idx = nid_to_idx[row["nid"]]
            sv_u5 = [float(lb_arr[idx]), float(ub_arr[idx]), 0.0, float(row["nid"]), float(row["x"]), float(row["y"])] + [0.0] * 16
            out.write("%8d, " % row["u5_eid"] + ", ".join("%14.7e" % v for v in sv_u5[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv_u5[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv_u5[15:22]) + "\n")

        for sline in step_lines:
            out.write(sline.rstrip("\n") + "\n")

    return {"u5_offset": u5_offset, "u5_entries": u5_entries, "n_phys": n_phys, "nid_to_u5_slot": nid_to_u5_slot}


def parse_authoritative_sta_rows(sta_path):
    """
    Parse every accepted increment row from Abaqus .sta (including RIKS rows where
    TOTAL TIME is blank and RIKS flag 'R' terminates the line). Also preserves all
    rejected attempt tokens in 'all_attempts'.
    """
    if not os.path.isfile(sta_path):
        raise ValueError("Missing .sta file: %s" % sta_path)
    rows = []
    all_attempts = []
    int_re = re.compile(r"^\d+$")
    att_re = re.compile(r"^(\d+)([a-zA-Z]?)$")
    completed = False
    with open(sta_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in line:
                completed = True
            toks = line.split()
            if len(toks) < 8:
                continue
            if not (int_re.match(toks[0]) and int_re.match(toks[1]) and int_re.match(toks[3]) and int_re.match(toks[4]) and int_re.match(toks[5])):
                continue
            am = att_re.match(toks[2])
            if not am:
                continue
            att_num = int(am.group(1))
            att_flag = am.group(2).upper()
            is_riks_row = toks[-1].upper() == "R"
            tail_toks = toks[6:-1] if is_riks_row else toks[6:]
            try:
                floats = [float(x.replace("D", "E").replace("d", "e")) for x in tail_toks]
            except ValueError:
                continue
            rec = {
                "step": int(toks[0]),
                "increment": int(toks[1]),
                "attempt_token": toks[2],
                "attempt": att_num,
                "rejected_attempt": bool(att_flag == "U"),
                "severe_iters": int(toks[3]),
                "equil_iters": int(toks[4]),
                "total_iters": int(toks[5]),
                "is_riks": is_riks_row,
                "total_time": None if is_riks_row else floats[0],
                "step_time": floats[0] if is_riks_row else floats[1],
                "inc_time_or_arc": floats[1] if is_riks_row else floats[2],
                "lpf": floats[0] if is_riks_row else (floats[3] if len(floats) >= 4 else None),
            }
            all_attempts.append(rec)
            if not rec["rejected_attempt"]:
                rows.append(rec)
    return {"completed_successfully": completed, "rows": rows, "all_attempts": all_attempts}


def parse_riks_lpf_from_dat(dat_path):
    """Extract chronological LPF values from Abaqus .dat or .msg increment summaries."""
    if not os.path.isfile(dat_path):
        raise ValueError("Missing file for LPF extraction: %s" % dat_path)
    out = []
    cur_step = 1
    cur_inc = None
    step_re = re.compile(r"^\s*S\s*T\s*E\s*P\s+(\d+)\b", re.I)
    step_msg_re = re.compile(r"^\s*STEP\s+(\d+)\s+INCREMENT\b", re.I)
    inc_re = re.compile(r"^\s*INCREMENT\s+(\d+)\s+SUMMARY", re.I)
    lpf_re = re.compile(
        r"PROPORTIONALITY\s+FACTOR(?:\s*=\s*|\s+IS\s+|\s+)([+-]?(?:\d+\.?\d*|\.\d+)(?:[EeDd][+-]?\d+)?)\b",
        re.I,
    )
    with open(dat_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            ms = step_re.match(line) or step_msg_re.match(line)
            if ms:
                cur_step = int(ms.group(1))
            mi = inc_re.match(line)
            if mi:
                cur_inc = int(mi.group(1))
                continue
            ml = lpf_re.search(line)
            if ml and cur_step is not None and cur_inc is not None:
                out.append({
                    "step": cur_step,
                    "increment": cur_inc,
                    "lpf": float(ml.group(1).replace("D", "E").replace("d", "e")),
                })
    return out


def parse_energy_csv_strict(csv_path, required_keys=None):
    """
    V302-AUDIT-02 strict energy CSV parser.
    Raises ValueError on missing file, non-finite values, or missing requested (step, inc) keys.
    """
    if not os.path.isfile(csv_path):
        raise ValueError("Missing required energy CSV: %s" % csv_path)
    by_key = {}
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            k = (int(row["Step"]), int(row["Increment"]))
            ee = float(row["E_elastic_kNmm"])
            ef = float(row["E_fracture_kNmm"])
            et = float(row["E_total_kNmm"])
            if not (math.isfinite(ee) and math.isfinite(ef) and math.isfinite(et)):
                raise ValueError("Non-finite energy row at %s" % (k,))
            by_key[k] = {
                "e_elastic_kNmm": ee,
                "e_fracture_kNmm": ef,
                "e_total_kNmm": et,
                "total_time": float(row["TotalTime"]),
                "step_time": float(row["StepTime"]),
            }
    if required_keys is not None:
        missing = [k for k in required_keys if k not in by_key]
        if missing:
            raise ValueError("Missing energy rows for accepted increments: %s" % (missing[:5],))
    return by_key


def parse_u5_state_audit_csv(csv_path):
    """Parse uel_u5_state_audit.csv emitted by UEXTERNALDB(LOP=2)."""
    if not os.path.isfile(csv_path):
        raise ValueError("Missing U5 state audit CSV: %s" % csv_path)
    rows = []
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append({
                "step": int(row["Step"]),
                "increment": int(row["Increment"]),
                "total_time": float(row["TotalTime"]),
                "active_lower": int(row["ActiveLower"]),
                "active_upper": int(row["ActiveUpper"]),
                "free_count": int(row["FreeCount"]),
                "eq_bound_count": int(row["EqBoundCount"]),
                "min_d": float(row["MinD"]),
                "max_d": float(row["MaxD"]),
                "min_slack_l": float(row["MinSlackL"]),
                "min_slack_u": float(row["MinSlackU"]),
                "max_phi_abs": float(row["MaxPhiAbs"]),
                "max_assembled_rd_abs": float(row["MaxAssembledRdAbs"]),
                "max_hist_trial": float(row["MaxHistTrial"]),
                "max_hist_committed": float(row["MaxHistCommitted"]),
                "min_delta_d_committed": float(row["MinDeltaDCommitted"]),
                "attempt_count": int(row["AttemptCount"]),
                "rollback_count": int(row["RollbackCount"]),
            })
    return rows


def parse_rollback_audit_csv(csv_path):
    """Parse uel_commit_rollback_audit.csv emitted by UEXTERNALDB(LOP=1/2)."""
    if not os.path.isfile(csv_path):
        raise ValueError("Missing rollback audit CSV: %s" % csv_path)
    rows = []
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append({
                "event": row["Event"].strip(),
                "step": int(row["Step"]),
                "increment": int(row["Increment"]),
                "attempt": int(row["Attempt"]),
                "rollback_count": int(row["RollbackCount"]),
                "min_d_trial": float(row["MinDTrial"]),
                "max_d_trial": float(row["MaxDTrial"]),
                "max_h_trial": float(row["MaxHTrial"]),
                "min_delta_d_from_lb": float(row["MinDeltaDFromLB"]),
            })
    return rows


def audit_chronological_v3_run(
    work_dir,
    job_name,
    nodes,
    quads,
    tris,
    props_mat,
    h_init,
    lb_init,
    ub_init,
    stat_tol=1.0e-7,
    phi_tol=1.0e-7,
    mech_tol=1.0e-7,
    feas_tol=1.0e-9,
    free_mech_dofs_fn=None,
    pen_c=1.0,
    is_riks=False,
    require_completed=True,
    verified_zero_u12_nids_by_key=None,
    verified_zero_rf_nids_by_key=None,
):
    """
    Strict V302-AUDIT-01..02 & V302-RIKS-LPF-01 chronological increment auditor.
    Reconstructs SAME-STATE (u_curr, d_curr, H_trial(u_curr)) physics at every
    accepted increment, verifying:
      - .sta completion & authoritative LPF;
      - UEXTERNALDB LOP=2 U5 state audit + strict energy CSV match;
      - exact global mechanical residual R_u_free <= mech_tol;
      - exact global phase-field stationarity r_d(u,d,H_curr) + lam <= stat_tol;
      - exact projection residual Phi <= phi_tol and primal feasibility >= -feas_tol;
      - halted lower-bound tracking (V302-AUDIT-01): lb_cur only advances for passed,
        chronologically committed increments.
    """
    sta_info = parse_authoritative_sta_rows(os.path.join(work_dir, job_name + ".sta"))
    if require_completed and not sta_info["completed_successfully"]:
        raise RuntimeError("Job %s did not complete successfully" % job_name)

    dat_path = os.path.join(work_dir, job_name + ".dat")
    u3_blocks = parse_all_node_print_blocks_from_dat(dat_path, component_names=("U3", "UR1"))
    u12_blocks = parse_all_node_print_blocks_from_dat(dat_path, component_names=("U1", "U2"))
    rf_blocks = parse_all_node_print_blocks_from_dat(dat_path, component_names=("RF1", "RF2"))
    dat_lpfs = parse_riks_lpf_from_dat(dat_path) if is_riks else []
    msg_path = os.path.join(work_dir, job_name + ".msg")
    msg_lpfs = parse_riks_lpf_from_dat(msg_path) if (is_riks and os.path.isfile(msg_path)) else []

    energy_by_key = parse_energy_csv_strict(
        os.path.join(work_dir, "uel_energy_balance.csv"),
        required_keys=[(r["step"], r["increment"]) for r in sta_info["rows"]],
    )
    u5_rows = parse_u5_state_audit_csv(os.path.join(work_dir, "uel_u5_state_audit.csv"))
    u5_by_key = {(r["step"], r["increment"]): r for r in u5_rows}
    u12_by_key = {(b["step"], b["increment"]): b["values"] for b in u12_blocks}
    u3_by_key = {(b["step"], b["increment"]): b["values"] for b in u3_blocks}
    rf_by_key = {(b["step"], b["increment"]): b["values"] for b in rf_blocks}
    dat_lpf_by_key = {(r["step"], r["increment"]): r["lpf"] for r in dat_lpfs}
    msg_lpf_by_key = {(r["step"], r["increment"]): r["lpf"] for r in msg_lpfs}

    sorted_nids = sorted(nodes.keys())
    lb_cur = {int(nid): float(lb_init[nid]) for nid in sorted_nids}
    ub_cur = {int(nid): float(ub_init[nid]) for nid in sorted_nids}
    h_cur = dict(h_init)

    inc_records = []
    lb_frozen_due_to_fail = False
    for row in sta_info["rows"]:
        key = (row["step"], row["increment"])
        if key not in u3_by_key or key not in u12_by_key or key not in u5_by_key:
            raise ValueError("Missing chronological output for accepted key %s" % (key,))

        z_u12 = (verified_zero_u12_nids_by_key or {}).get(key, set())
        u_vec_by_nid = {}
        for nid in sorted_nids:
            if nid in u12_by_key[key]:
                u_vec_by_nid[nid] = [u12_by_key[key][nid]["U1"], u12_by_key[key][nid]["U2"]]
            elif nid in z_u12:
                u_vec_by_nid[nid] = [0.0, 0.0]
            else:
                raise KeyError("Node %d missing from .dat U1/U2 block at %s without ODB zero verification" % (nid, key))
        d_by_nid = {nid: u3_by_key[key][nid]["U3"] for nid in sorted_nids}
        lam_by_nid = {nid: u3_by_key[key][nid]["UR1"] for nid in sorted_nids}

        asm = assemble_combined_system_residuals(
            nodes, quads, tris, props_mat, u_vec_by_nid, d_by_nid, h_cur, lb_cur, ub_cur, lam_by_nid, pen_c=pen_c
        )
        stat_inf = float(np.max(np.abs(asm["stationarity_vec"])))
        phi_inf = float(np.max(np.abs(asm["phi_vec"])))

        if free_mech_dofs_fn is None:
            mech_inf = float(np.max(np.abs(asm["r_u_global"])))
        else:
            free_mask = free_mech_dofs_fn(sorted_nids, asm["nid_to_idx"])
            mech_inf = float(np.max(np.abs(asm["r_u_global"][free_mask]))) if np.any(free_mask) else 0.0

        min_sl = min(d_by_nid[nid] - lb_cur[nid] for nid in sorted_nids)
        min_su = min(ub_cur[nid] - d_by_nid[nid] for nid in sorted_nids)
        feas_viol = max(0.0, -min_sl, -min_su)

        rf2_top = None
        if key in rf_by_key:
            max_y = max(nodes[nid][1] for nid in sorted_nids)
            top_nids = [nid for nid in sorted_nids if abs(nodes[nid][1] - max_y) < 1.0e-9]
            rf2_top = float(sum(rf_by_key[key][nid]["RF2"] for nid in top_nids if nid in rf_by_key[key]))

        lpf_val = dat_lpf_by_key.get(key, msg_lpf_by_key.get(key, row["lpf"]))
        u5_r = u5_by_key[key]
        en_r = energy_by_key[key]
        el_tol = max(1.0e-7, 1.0e-6 * max(1.0, abs(en_r["e_elastic_kNmm"])))
        fr_tol = max(1.0e-7, 1.0e-6 * max(1.0, abs(en_r["e_fracture_kNmm"])))
        if abs(en_r["e_elastic_kNmm"] - asm["e_elas_total"]) > el_tol or abs(en_r["e_fracture_kNmm"] - asm["e_frac_total"]) > fr_tol:
            raise ValueError("Energy CSV mismatch vs independent assembly at %s: csv=(%s,%s) asm=(%s,%s)" % (
                key, en_r["e_elastic_kNmm"], en_r["e_fracture_kNmm"], asm["e_elas_total"], asm["e_frac_total"]
            ))

        passed = (
            stat_inf <= stat_tol
            and phi_inf <= phi_tol
            and mech_inf <= mech_tol
            and feas_viol <= feas_tol
            and u5_r["max_assembled_rd_abs"] <= stat_tol
            and u5_r["max_phi_abs"] <= phi_tol
        )
        inc_records.append({
            "step": row["step"],
            "increment": row["increment"],
            "total_time": row["total_time"],
            "step_time": row["step_time"],
            "lpf": lpf_val,
            "rf2_top_kN": rf2_top,
            "d_by_nid": d_by_nid,
            "lam_by_nid": lam_by_nid,
            "lb_used": dict(lb_cur),
            "branches": asm["branches"],
            "stationarity_inf": stat_inf,
            "phi_inf": phi_inf,
            "mech_free_inf": mech_inf,
            "feasibility_violation": feas_viol,
            "uel_assembled_rd_inf": u5_r["max_assembled_rd_abs"],
            "uel_phi_inf": u5_r["max_phi_abs"],
            "active_lower": u5_r["active_lower"],
            "active_upper": u5_r["active_upper"],
            "free_count": u5_r["free_count"],
            "eq_bound_count": u5_r["eq_bound_count"],
            "e_elastic_kNmm": en_r["e_elastic_kNmm"],
            "e_fracture_kNmm": en_r["e_fracture_kNmm"],
            "e_total_kNmm": en_r["e_total_kNmm"],
            "max_h": float(max(asm["h_trial"].values())),
            "pass": bool(passed),
            "lb_frozen": bool(lb_frozen_due_to_fail),
        })
        if passed and not lb_frozen_due_to_fail:
            # Advance tracked committed lower bound & H ONLY on accepted passed increments
            for nid in sorted_nids:
                lb_cur[nid] = max(lb_cur[nid], min(ub_cur[nid], d_by_nid[nid]))
            h_cur = asm["h_trial"]
        else:
            # V302-AUDIT-01: never advance lb_cur past an unverified/failed increment
            lb_frozen_due_to_fail = True

    return {
        "job_name": job_name,
        "completed_successfully": sta_info["completed_successfully"],
        "units": PHYSICAL_UNITS,
        "increments": inc_records,
        "all_passed": all(r["pass"] for r in inc_records),
        "final_lb": lb_cur,
        "final_h": h_cur,
    }
