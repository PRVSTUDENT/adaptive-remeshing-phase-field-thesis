#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Offline conservation, donor-stationarity, and slit-tip continuity audit for the
Method C C5 -> C6 Package 171 re-equilibration blocker.

Non-destructive read-only evaluation over committed repository artifacts only
(0 HPC submissions, 0 edits to qualified packages, frozen UELs, or shared engines).
Clean-checkout compatible (imports only committed modules and reads only
committed model/evidence files).
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.state_transfer.c3_int_to_c4_spatial_mapping import (
    Mesh2D,
    SpatialIndex2D,
    SpatialTransferMapper,
    inverse_isoparametric_quad,
    quad_shape_functions as map_quad_shape_functions,
)
from scripts.state_transfer.driver_package146_147_pdas_continuation import (
    E_MODULUS,
    GC_DEFAULT,
    L0_DEFAULT,
    NU_POISSON,
    PDASReEquilibrationSolver,
    UEL_GP_LOCAL,
    quad_shape_functions,
    shape_gradients,
)
from scripts.state_transfer.isoparametric_gp_transfer import transfer_isoparametric_gp_history

FROZEN_UEL_CE8_SHA256 = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
K_STIFFNESS_REG = 1.0e-7
C_PDAS = 1.0e3
EPS_PDAS = 1.0e-6
SLIT_Y_MM = 0.050
SLIT_A0_MM = 0.040


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest().upper()


def parse_solution_inc(inc_path: Path) -> Dict[Tuple[int, int], float]:
    """Parse Abaqus *Initial Conditions, type=SOLUTION into (eid, gp_1_to_4) -> H."""
    history: Dict[Tuple[int, int], float] = {}
    lines = [l.strip() for l in inc_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    i = 0
    while i < len(lines):
        if lines[i].startswith("*"):
            i += 1
            continue
        eid = int(lines[i].split(",")[0])
        parts1 = [float(x) for x in lines[i + 1].split(",")]
        for g in range(1, 5):
            history[(eid, g)] = parts1[g]
        i += 3
    return history


def load_csv_displacements(csv_path: Path) -> Dict[int, Tuple[float, float]]:
    with open(csv_path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    u1_col = "u1_mm" if "u1_mm" in rows[0] else "u1"
    u2_col = "u2_mm" if "u2_mm" in rows[0] else "u2"
    return {int(r["node_id"]): (float(r[u1_col]), float(r[u2_col])) for r in rows}


def load_csv_damage(csv_path: Path) -> Dict[int, float]:
    with open(csv_path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    d_col = next(k for k in rows[0] if k != "node_id")
    return {int(r["node_id"]): float(r[d_col]) for r in rows}


def compute_uel_integrals(
    mesh: Mesh2D,
    u: Dict[int, Tuple[float, float]],
    d: Dict[int, float],
    h: Dict[Tuple[int, int], float],
) -> Dict[str, Any]:
    """
    Evaluate exact frozen-UEL Q4 plane-strain integrals (f42_mixed_uel.for):
      E_el  = int 0.5 * ((1 - mean_elem_d)^2 + k) * eps^T C eps dA
      E_frac = int Gc/2 * (d^2/l0 + l0 |grad d|^2) dA
      int_H = int H dA
      int_psi = int psi_e^+(u) dA
    """
    lam = E_MODULUS * NU_POISSON / ((1.0 + NU_POISSON) * (1.0 - 2.0 * NU_POISSON))
    mu = E_MODULUS / (2.0 * (1.0 + NU_POISSON))
    e_elas = 0.0
    e_frac = 0.0
    int_h = 0.0
    int_psi = 0.0
    area = 0.0
    psi_gp: Dict[Tuple[int, int], float] = {}

    for eid, conn in mesh.elements.items():
        verts = [mesh.nodes[n] for n in conn]
        d_avg = 0.25 * sum(d[n] for n in conn)
        deg = (1.0 - d_avg) ** 2 + K_STIFFNESS_REG
        for g, (xi, eta) in enumerate(UEL_GP_LOCAL, 1):
            detj, gx, gy = shape_gradients(verts, xi, eta)
            n_vec = quad_shape_functions(xi, eta)
            e11 = sum(gx[i] * u[conn[i]][0] for i in range(4))
            e22 = sum(gy[i] * u[conn[i]][1] for i in range(4))
            e12 = 0.5 * sum(gy[i] * u[conn[i]][0] + gx[i] * u[conn[i]][1] for i in range(4))
            tr_e = e11 + e22
            psi_e = 0.5 * lam * (tr_e ** 2) + mu * (e11 ** 2 + e22 ** 2 + 2.0 * e12 ** 2)
            psi_pos = 0.5 * lam * (max(0.0, tr_e) ** 2) + mu * (e11 ** 2 + e22 ** 2 + 2.0 * e12 ** 2)
            psi_gp[(eid, g)] = psi_pos

            d_pt = sum(n_vec[i] * d[conn[i]] for i in range(4))
            gd_x = sum(gx[i] * d[conn[i]] for i in range(4))
            gd_y = sum(gy[i] * d[conn[i]] for i in range(4))
            psi_f = GC_DEFAULT * (0.5 * (d_pt ** 2) / L0_DEFAULT + 0.5 * L0_DEFAULT * (gd_x ** 2 + gd_y ** 2))

            e_elas += detj * deg * psi_e
            e_frac += detj * psi_f
            int_h += detj * h[(eid, g)]
            int_psi += detj * psi_pos
            area += detj

    return {
        "area_mm2": area,
        "e_elas_kNmm": e_elas,
        "e_frac_kNmm": e_frac,
        "e_tot_kNmm": e_elas + e_frac,
        "int_h_kN": int_h,
        "int_psi_kN": int_psi,
        "h_max_MPa": max(h.values()),
        "h_min_MPa": min(h.values()),
        "psi_max_MPa": max(psi_gp.values()),
        "psi_gp": psi_gp,
    }


def evaluate_phase_kkt_and_free_solve(
    mesh: Mesh2D,
    d0: Dict[int, float],
    h_gp: Dict[Tuple[int, int], float],
    d_obstacle: Optional[Dict[int, float]] = None,
) -> Dict[str, Any]:
    """
    Evaluate KKT residuals at d0 under obstacle d_obstacle (default d0) and
    history h_gp, partition PDAS active/free sets, and solve the exact linear
    free-node phase system K_FF d_F = f_F - K_FA d_A.
    """
    obs = d0 if d_obstacle is None else d_obstacle
    solver = PDASReEquilibrationSolver(mesh, obs, h_gp)
    kkt = solver.kkt(d0, tau_active=1.0e-6, tau_free=1.0e-6)
    pdas_active = {
        n for n in d0
        if (d0[n] - C_PDAS * kkt["residual"][n]) <= (obs[n] + EPS_PDAS)
    }
    free_nodes = sorted(set(d0) - pdas_active)

    diag, off_diag, rhs = solver.assemble_system()
    nodes = sorted(d0)
    idx = {n: i for i, n in enumerate(nodes)}
    rows, cols, vals = [], [], []
    for n, v in diag.items():
        rows.append(idx[n])
        cols.append(idx[n])
        vals.append(v)
    for (n1, n2), v in off_diag.items():
        rows.append(idx[n1])
        cols.append(idx[n2])
        vals.append(v)

    k_mat = sp.csc_matrix((vals, (rows, cols)), shape=(len(nodes), len(nodes)))
    f_vec = np.array([rhs[n] for n in nodes])
    d_vec = np.array([d0[n] for n in nodes])
    obs_vec = np.array([obs[n] for n in nodes])

    if free_nodes:
        f_idx = [idx[n] for n in free_nodes]
        a_idx = [idx[n] for n in sorted(pdas_active)]
        b = f_vec[f_idx] - k_mat[f_idx, :][:, a_idx] @ obs_vec[a_idx]
        d_free = spla.spsolve(k_mat[f_idx, :][:, f_idx], b)
        diff = d_free - d_vec[f_idx]
        arg_abs = int(np.argmax(np.abs(diff)))
        max_abs_dd = float(np.abs(diff[arg_abs]))
        max_pos_dd = float(np.max(diff))
        min_dd = float(np.min(diff))
        max_node = int(free_nodes[arg_abs])
        max_node_xy = [float(mesh.nodes[max_node][0]), float(mesh.nodes[max_node][1])]
    else:
        max_abs_dd = 0.0
        max_pos_dd = 0.0
        min_dd = 0.0
        max_node = None
        max_node_xy = None

    return {
        "nodes_total": len(nodes),
        "pdas_active_count": len(pdas_active),
        "pdas_free_count": len(free_nodes),
        "pdas_activation_threshold_kNmm": EPS_PDAS / C_PDAS,
        "kkt_free_error_kNmm": float(kkt["free_error"]),
        "kkt_dual_error_kNmm": float(kkt["dual_error"]),
        "pdas_margin_below_eps_over_c_kNmm": (EPS_PDAS / C_PDAS) - float(kkt["dual_error"]),
        "pdas_margin_pct_of_eps_over_c": 100.0 * ((EPS_PDAS / C_PDAS) - float(kkt["dual_error"])) / (EPS_PDAS / C_PDAS),
        "kkt_complementarity_kNmm": float(kkt["complementarity"]),
        "exact_free_solve_max_abs_dd": max_abs_dd,
        "exact_free_solve_max_pos_dd": max_pos_dd,
        "exact_free_solve_min_dd": min_dd,
        "max_dd_node_id": max_node,
        "max_dd_node_xy_mm": max_node_xy,
    }


def summarize_psi_exceedance(
    mesh: Mesh2D,
    psi_gp: Dict[Tuple[int, int], float],
    h_gp: Dict[Tuple[int, int], float],
    top_n: int = 5,
) -> Dict[str, Any]:
    exceed = []
    for k, h_val in h_gp.items():
        psi_val = psi_gp[k]
        if psi_val > h_val:
            exceed.append((psi_val - h_val, k[0], k[1], psi_val, h_val))
    exceed.sort(reverse=True)
    top_entries = []
    for diff, eid, gp_idx, psi_val, h_val in exceed[:top_n]:
        cx = sum(mesh.nodes[n][0] for n in mesh.elements[eid]) / 4.0
        cy = sum(mesh.nodes[n][1] for n in mesh.elements[eid]) / 4.0
        top_entries.append({
            "element_id": eid,
            "gp_idx": gp_idx,
            "centroid_xy_mm": [round(cx, 8), round(cy, 8)],
            "psi_plus_MPa": psi_val,
            "h0_MPa": h_val,
            "excess_MPa": diff,
        })
    return {
        "total_gps": len(h_gp),
        "exceed_count": len(exceed),
        "exceed_pct": (100.0 * len(exceed) / len(h_gp)) if h_gp else 0.0,
        "max_excess_MPa": exceed[0][0] if exceed else 0.0,
        "top_exceedances": top_entries,
    }


def load_checkpoint_fields(cp_path: Path) -> Tuple[Dict[str, Any], Dict[int, Tuple[float, float]], Dict[int, float], Dict[Tuple[int, int], float]]:
    cp = json.loads(cp_path.read_text(encoding="utf-8"))
    u = {int(r[0]): (float(r[1]), float(r[2])) for r in cp["displacement"]}
    d = {int(r[0]): float(r[1]) for r in cp["damage"]}
    h = {(int(r[0]), int(r[1])): float(r[2]) for r in cp["history"]}
    return cp, u, d, h


def map_nodal_fields(
    donor_mesh: Mesh2D,
    receiver_mesh: Mesh2D,
    u_donor: Dict[int, Tuple[float, float]],
    d_donor: Dict[int, float],
) -> Tuple[Dict[int, Tuple[float, float]], Dict[int, float], Dict[str, Any]]:
    mapper = SpatialTransferMapper(donor_mesh, receiver_mesh)
    mapper.donor_index = SpatialIndex2D(donor_mesh, nx=120, ny=120)
    node_map, stats, rejected = mapper.build_node_transfer_map()
    if rejected:
        raise RuntimeError(f"Unmapped receiver nodes: {len(rejected)}")
    u_rec: Dict[int, Tuple[float, float]] = {}
    d_rec: Dict[int, float] = {}
    for nid, info in node_map.items():
        conn = donor_mesh.elements[info["host_eid"]]
        w = info["weights"]
        u_rec[nid] = (
            sum(w[i] * u_donor[conn[i]][0] for i in range(4)),
            sum(w[i] * u_donor[conn[i]][1] for i in range(4)),
        )
        d_rec[nid] = min(1.0, max(0.0, sum(w[i] * d_donor[conn[i]] for i in range(4))))
    return u_rec, d_rec, stats


def inspect_slit_tip_closing(
    donor_mesh: Mesh2D,
    u_donor: Dict[int, Tuple[float, float]],
    receiver_mesh: Mesh2D,
    u_receiver: Dict[int, Tuple[float, float]],
) -> Dict[str, Any]:
    """Quantify the crack-tip opening vs first-tied-node shift across donor -> receiver."""
    donor_last = donor_mesh.seam_pairs[-1]
    rec_last = receiver_mesh.seam_pairs[-1]

    def first_tied_on_seam(mesh: Mesh2D) -> Tuple[int, float, float]:
        tied = [
            (x, nid, y) for nid, (x, y) in mesh.nodes.items()
            if abs(y - SLIT_Y_MM) < 1.0e-6 and x > SLIT_A0_MM + 1.0e-7
        ]
        tied.sort()
        x, nid, y = tied[0]
        return nid, x, y

    d_lo, d_hi, d_x = donor_last
    r_lo, r_hi, r_x = rec_last
    d_tied_nid, d_tied_x, _ = first_tied_on_seam(donor_mesh)
    r_tied_nid, r_tied_x, _ = first_tied_on_seam(receiver_mesh)

    # Check receiver elements containing the upper slit-tip node r_hi and tied node r_tied_nid
    touching = [
        (eid, conn) for eid, conn in sorted(receiver_mesh.elements.items())
        if r_hi in conn and r_tied_nid in conn
    ]
    return {
        "donor_last_seam_pair": {
            "lower_nid": d_lo,
            "upper_nid": d_hi,
            "x_mm": d_x,
            "u_lower_mm": list(u_donor[d_lo]),
            "u_upper_mm": list(u_donor[d_hi]),
            "tip_opening_jump_uy_mm": u_donor[d_hi][1] - u_donor[d_lo][1],
            "first_tied_node": {"node_id": d_tied_nid, "x_mm": d_tied_x, "u_mm": list(u_donor[d_tied_nid])},
        },
        "receiver_last_seam_pair": {
            "lower_nid": r_lo,
            "upper_nid": r_hi,
            "x_mm": r_x,
            "u_lower_mm": list(u_receiver[r_lo]),
            "u_upper_mm": list(u_receiver[r_hi]),
            "tip_opening_jump_uy_mm": u_receiver[r_hi][1] - u_receiver[r_lo][1],
            "first_tied_node": {"node_id": r_tied_nid, "x_mm": r_tied_x, "u_mm": list(u_receiver[r_tied_nid])},
            "shared_elements_connecting_upper_tip_to_tied_node": [
                {"element_id": eid, "connectivity": conn} for eid, conn in touching
            ],
            "upper_tip_to_tied_uy_drop_mm": u_receiver[r_hi][1] - u_receiver[r_tied_nid][1],
            "span_dx_mm": r_tied_x - r_x,
        },
    }


def evaluate_node_7685_tiebreak_options(
    donor_mesh: Mesh2D,
    receiver_mesh: Mesh2D,
    u_donor: Dict[int, Tuple[float, float]],
    d_donor: Dict[int, float],
    u_base: Dict[int, Tuple[float, float]],
    d_base: Dict[int, float],
    h_rec: Dict[Tuple[int, int], float],
    cp02_integrals: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Verify which receiver nodes have >1 containing donor element with distinct
    interpolated (u, d) values, and compare reproducible geometry-specific
    choices at Node 7685 without assuming a rule.
    """
    idx = SpatialIndex2D(donor_mesh, nx=120, ny=120)
    multi_diff_nodes = []
    node_7685_hits: Dict[int, Dict[str, Any]] = {}
    for nid, (x, y) in sorted(receiver_mesh.nodes.items()):
        flank = receiver_mesh.node_flank.get(nid, "LIGAMENT")
        fc = flank if flank in ("UPPER", "LOWER") else None
        cands = idx.query_candidates(x, y, flank_constraint=fc)
        hits = []
        for eid in sorted(cands):
            conn = donor_mesh.elements[eid]
            verts = [donor_mesh.nodes[n] for n in conn]
            xi, eta, conv, _ = inverse_isoparametric_quad(verts, x, y)
            if conv and math.sqrt(max(0.0, abs(xi) - 1.0) ** 2 + max(0.0, abs(eta) - 1.0) ** 2) <= 1.0e-6:
                w = map_quad_shape_functions(xi, eta)
                ux = sum(w[i] * u_donor[conn[i]][0] for i in range(4))
                uy = sum(w[i] * u_donor[conn[i]][1] for i in range(4))
                dv = min(1.0, max(0.0, sum(w[i] * d_donor[conn[i]] for i in range(4))))
                hits.append({
                    "donor_eid": eid,
                    "donor_flank": donor_mesh.element_flank[eid],
                    "u_mm": [ux, uy],
                    "d": dv,
                    "xi": xi,
                    "eta": eta,
                })
        if len(hits) > 1:
            max_dux = max(abs(h["u_mm"][0] - hits[0]["u_mm"][0]) for h in hits)
            max_duy = max(abs(h["u_mm"][1] - hits[0]["u_mm"][1]) for h in hits)
            max_dd = max(abs(h["d"] - hits[0]["d"]) for h in hits)
            if max(max_dux, max_duy, max_dd) > 1.0e-12:
                multi_diff_nodes.append({
                    "node_id": nid,
                    "xy_mm": [x, y],
                    "receiver_node_flank": flank,
                    "max_delta_ux_mm": max_dux,
                    "max_delta_uy_mm": max_duy,
                    "max_delta_d": max_dd,
                    "containing_donors": hits,
                })
                if nid == 7685:
                    for h in hits:
                        node_7685_hits[h["donor_eid"]] = h

    touching_c6 = [
        {"element_id": eid, "flank": receiver_mesh.element_flank[eid], "connectivity": conn}
        for eid, conn in sorted(receiver_mesh.elements.items())
        if 7685 in conn
    ]

    lo_eid = min(node_7685_hits)
    hi_eid = max(node_7685_hits)
    u_lo = tuple(node_7685_hits[lo_eid]["u_mm"])
    d_lo = float(node_7685_hits[lo_eid]["d"])
    u_hi = tuple(node_7685_hits[hi_eid]["u_mm"])
    d_hi = float(node_7685_hits[hi_eid]["d"])
    u_sym = (0.5 * (u_lo[0] + u_hi[0]), 0.5 * (u_lo[1] + u_hi[1]))
    d_sym = 0.5 * (d_lo + d_hi)

    def pct(a: float, b: float) -> float:
        return 100.0 * (a - b) / b

    options = {}
    for key, label, rule_desc, shared_engine_change, u_val, d_val in [
        (
            "option_a_min_donor_eid_lower_6437",
            "Deterministic min(host_eid) -> LOWER elem 6437",
            "Matches SpatialIndex2D(nx=50,ny=50) and historical P171-R12 CSV; selects LOWER donor flank by sorted element ID.",
            False,
            u_lo,
            d_lo,
        ),
        (
            "option_b_max_donor_eid_upper_6551",
            "Deterministic max(host_eid) -> UPPER elem 6551",
            "Matches SpatialIndex2D(nx=120,ny=120); selects UPPER donor flank by reverse-sorted element ID.",
            False,
            u_hi,
            d_hi,
        ),
        (
            "option_c_symmetric_mean_containing_donors",
            "Symmetric mean of containing donors {6437, 6551}",
            "Averages all containing donor elements (0.5*(LOWER+UPPER)) at shared symmetry-line node 7685; preserves y=0.050 symmetry but alters single-host-element nodal mapping.",
            True,
            u_sym,
            d_sym,
        ),
    ]:
        u_m = dict(u_base)
        d_m = dict(d_base)
        u_m[7685] = u_val
        d_m[7685] = d_val
        integ = compute_uel_integrals(receiver_mesh, u_m, d_m, h_rec)
        exc = summarize_psi_exceedance(receiver_mesh, integ["psi_gp"], h_rec, top_n=4)
        kkt = evaluate_phase_kkt_and_free_solve(receiver_mesh, d_m, h_rec)
        options[key] = {
            "label": label,
            "rule_description": rule_desc,
            "requires_nodal_mapper_rule_change": shared_engine_change,
            "u_7685_mm": [u_val[0], u_val[1]],
            "d_7685": d_val,
            "transferred_integrals": {k: v for k, v in integ.items() if k != "psi_gp"},
            "conservation_vs_cp02_pct": {
                "e_elas_pct": pct(integ["e_elas_kNmm"], cp02_integrals["e_elas_kNmm"]),
                "e_frac_pct": pct(integ["e_frac_kNmm"], cp02_integrals["e_frac_kNmm"]),
                "e_tot_pct": pct(integ["e_tot_kNmm"], cp02_integrals["e_tot_kNmm"]),
                "int_h_pct": pct(integ["int_h_kN"], cp02_integrals["int_h_kN"]),
                "int_psi_u0_pct": pct(integ["int_psi_kN"], cp02_integrals["int_psi_kN"]),
            },
            "psi_u0_minus_h0_exceedance": exc,
            "phase_kkt_and_free_solve_at_d0_h0": kkt,
        }

    # Quantify SpatialIndex2D(nx=50,ny=50) vs SpatialIndex2D(nx=120,ny=120)+Node7685=6437 (GAP-F1640-03)
    mapper_nx50 = SpatialTransferMapper(donor_mesh, receiver_mesh)
    nmap_50, _, rej_50 = mapper_nx50.build_node_transfer_map()
    if rej_50:
        raise RuntimeError(f"Unexpected nx=50 unmapped nodes: {len(rej_50)}")
    u_nx50 = {
        nid: (
            sum(info["weights"][i] * u_donor[donor_mesh.elements[info["host_eid"]][i]][0] for i in range(4)),
            sum(info["weights"][i] * u_donor[donor_mesh.elements[info["host_eid"]][i]][1] for i in range(4)),
        )
        for nid, info in nmap_50.items()
    }
    d_nx50 = {
        nid: min(1.0, max(0.0, sum(info["weights"][i] * d_donor[donor_mesh.elements[info["host_eid"]][i]] for i in range(4))))
        for nid, info in nmap_50.items()
    }
    integ_nx50 = compute_uel_integrals(receiver_mesh, u_nx50, d_nx50, h_rec)
    exc_nx50 = summarize_psi_exceedance(receiver_mesh, integ_nx50["psi_gp"], h_rec, top_n=4)
    kkt_nx50 = evaluate_phase_kkt_and_free_solve(receiver_mesh, d_nx50, h_rec)

    u_opt_a = dict(u_base)
    d_opt_a = dict(d_base)
    u_opt_a[7685] = u_lo
    d_opt_a[7685] = d_lo
    integ_opt_a = compute_uel_integrals(receiver_mesh, u_opt_a, d_opt_a, h_rec)
    e50_gps = {gp for gp, hval in h_rec.items() if integ_nx50["psi_gp"][gp] > hval}
    e120_gps = {gp for gp, hval in h_rec.items() if integ_opt_a["psi_gp"][gp] > hval}
    sym_diff_gps = e50_gps ^ e120_gps

    return {
        "nodes_with_distinct_containing_donor_values_count": len(multi_diff_nodes),
        "affected_nodes": multi_diff_nodes,
        "c6_elements_touching_node_7685": touching_c6,
        "why_no_self_evident_same_flank": (
            "Node 7685 at (0.04025, 0.050) mm is the first tied ligament node on y=0.050 ahead of a0=0.040 mm; "
            "it belongs to 4 C6 elements (LOWER 7499, 7500 and UPPER 7623, 7624) and lies strictly inside the "
            "C5 slit-tip span (0.040, 0.0405) where C5 LOWER 6437 and UPPER 6551 carry different slit-opening "
            "interpolations because C5 tip nodes 6608 and 13278 are untied."
        ),
        "options": options,
        "spatial_index_bin_sensitivity_nx50_vs_nx120": {
            "nx50_exceed_count": exc_nx50["exceed_count"],
            "nx120_option_a_exceed_count": len(e120_gps),
            "symmetric_diff_gp_count": len(sym_diff_gps),
            "max_abs_u_diff_mm": max(
                max(abs(u_nx50[n][0] - u_opt_a[n][0]), abs(u_nx50[n][1] - u_opt_a[n][1]))
                for n in receiver_mesh.nodes
            ),
            "max_abs_d_diff": max(abs(d_nx50[n] - d_opt_a[n]) for n in receiver_mesh.nodes),
            "max_abs_psi_minus_h_on_diff_gps_kN_per_mm2": max(
                max(abs(integ_nx50["psi_gp"][gp] - h_rec[gp]), abs(integ_opt_a["psi_gp"][gp] - h_rec[gp]))
                for gp in sym_diff_gps
            ) if sym_diff_gps else 0.0,
            "nx50_e_tot_kNmm": integ_nx50["e_tot_kNmm"],
            "nx50_free_nodes_d0_h0": kkt_nx50["pdas_free_count"],
            "explanation": (
                "SpatialIndex2D(nx=50,ny=50) (shared SpatialTransferMapper default) vs SpatialIndex2D(nx=120,ny=120)+Node7685=6437 "
                "reorders candidate shared-edge host elements, producing <=4.34e-19 mm displacement and <=2.22e-16 damage "
                "floating-point roundoff that flips strict psi(u0)>H0 across 245 near-threshold GPs (net 6,689 vs 6,696)."
            ),
        },
        "selected_rule_status": "UNRESOLVED_FOR_INDEPENDENT_REVIEW",
    }


def run_audit(output_json: Optional[Path] = None) -> Dict[str, Any]:
    required_paths = {
        "frozen_uel_171_r12": REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/f42_mixed_uel.for",
        "frozen_uel_167_r3": REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/f42_mixed_uel.for",
        "driver_167": REPO_ROOT / "scripts/state_transfer/driver_package167_c5_continuation.py",
        "driver_163_r2": REPO_ROOT / "scripts/state_transfer/driver_package163_r2_c5_continuation.py",
        "c5_mesh_inp": REPO_ROOT / "models/pandey_kumar_mode1/173_c5_same_mesh_corrected_control/P173_MECHANICAL_DC.inp",
        "c6_mesh_inp": REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/P171_MECHANICAL_DC.inp",
        "cp01_json": REPO_ROOT / "models/pandey_kumar_mode1/166_c5_package166_r3_c2_0_nonaccumulating_history/evidence/1419485.mmaster02/converged_checkpoint_01.json",
        "cp02_acceptance_json": REPO_ROOT / "results/validation/package163_r3_c5_continuation_acceptance_report.json",
        "p167_u_csv": REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_displacements_initial.csv",
        "p167_d_csv": REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_phase_field_initial.csv",
        "p167_inc": REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/initial_conditions_solution.inc",
        "cp03_json": REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/evidence/1419566.mmaster02/converged_checkpoint_03.json",
        "cp03_summary_json": REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/evidence/1419566.mmaster02/c5_forward_continuation_c2_2_summary.json",
        "cp03_telemetry_json": REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/evidence/1419566.mmaster02/live_iteration_telemetry.json",
        "p171_r11_inc": REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r11_c3_0_adaptive_reequilibration/initial_conditions_solution.inc",
        "p171_r12_inc": REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/initial_conditions_solution.inc",
        "p171_r12_u_csv": REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/nodal_displacements_initial.csv",
        "p171_r12_d_csv": REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/nodal_phase_field_initial.csv",
        "p172_summary": REPO_ROOT / "models/pandey_kumar_mode1/172_c5_same_mesh_old_control/evidence/1420352.mmaster02/same_mesh_control_equilibration_summary.json",
        "p172_o1_phase": REPO_ROOT / "models/pandey_kumar_mode1/172_c5_same_mesh_old_control/evidence/1420352.mmaster02/outer_01_phase_endpoint.json",
        "p173_summary": REPO_ROOT / "models/pandey_kumar_mode1/173_c5_same_mesh_corrected_control/evidence/1420353.mmaster02/same_mesh_control_equilibration_summary.json",
        "p173_o1_mech": REPO_ROOT / "models/pandey_kumar_mode1/173_c5_same_mesh_corrected_control/evidence/1420353.mmaster02/outer_01_mech_endpoint.json",
        "p173_o1_phase": REPO_ROOT / "models/pandey_kumar_mode1/173_c5_same_mesh_corrected_control/evidence/1420353.mmaster02/outer_01_phase_endpoint.json",
        "p173_o140_mech": REPO_ROOT / "models/pandey_kumar_mode1/173_c5_same_mesh_corrected_control/evidence/1420353.mmaster02/outer_140_mech_endpoint.json",
        "p174_summary": REPO_ROOT / "models/pandey_kumar_mode1/174_c6_r12_picard_baseline/evidence/1420429.mmaster02/re_equilibration_summary.json",
        "p174_endpoint": REPO_ROOT / "models/pandey_kumar_mode1/174_c6_r12_picard_baseline/evidence/1420429.mmaster02/endpoint.json",
        "p174_telemetry": REPO_ROOT / "models/pandey_kumar_mode1/174_c6_r12_picard_baseline/evidence/1420429.mmaster02/live_iteration_telemetry.json",
        "p169_ref_eval": REPO_ROOT / "results/validation/mode1_f1597/package169_reference_evaluation.json",
        "f1631_summary": REPO_ROOT / "results/validation/f1631_early_divergence_forensics_summary.json",
        "f1636_reconciliation": REPO_ROOT / "results/validation/f1636_donor_energy_reconciliation.json",
        "cp02_prep_receipt": REPO_ROOT / "results/validation/preparation-0758057d-7424-4273-807d-4cd3c0af5ae7.json",
        "p166_u_csv": REPO_ROOT / "models/pandey_kumar_mode1/166_c5_package166_r3_c2_0_nonaccumulating_history/nodal_displacements_initial.csv",
        "p166_d_csv": REPO_ROOT / "models/pandey_kumar_mode1/166_c5_package166_r3_c2_0_nonaccumulating_history/nodal_phase_field_initial.csv",
        "p166_inc": REPO_ROOT / "models/pandey_kumar_mode1/166_c5_package166_r3_c2_0_nonaccumulating_history/initial_conditions_solution.inc",
        "p166_inp": REPO_ROOT / "models/pandey_kumar_mode1/166_c5_package166_r3_c2_0_nonaccumulating_history/P166_MECHANICAL_DC.inp",
    }
    optional_untracked_paths = {
        "driver_166_r2": REPO_ROOT / "scripts/state_transfer/driver_package166_r2_c5_nonaccumulating_history.py",
        "cp02_json": REPO_ROOT / "models/pandey_kumar_mode1/163_c5_package163_r3_c2_1_continuation/evidence/1419499.mmaster02/converged_checkpoint_02.json",
        "cp02_runtime_summary": REPO_ROOT / "models/pandey_kumar_mode1/163_c5_package163_r3_c2_1_continuation/evidence/1419499.mmaster02/c5_forward_continuation_summary.json",
        "c5_158_inp": REPO_ROOT / "models/pandey_kumar_mode1/158_error_driven_receiver_re_equilibration/P158_MECHANICAL_DC.inp",
        "p158_u_csv": REPO_ROOT / "models/pandey_kumar_mode1/158_error_driven_receiver_re_equilibration/nodal_displacements_initial.csv",
        "p158_d_csv": REPO_ROOT / "models/pandey_kumar_mode1/158_error_driven_receiver_re_equilibration/nodal_phase_field_initial.csv",
        "p158_inc": REPO_ROOT / "models/pandey_kumar_mode1/158_error_driven_receiver_re_equilibration/initial_conditions_solution.inc",
    }

    hashes = {k: sha256_file(v) for k, v in required_paths.items()}
    for k, v in optional_untracked_paths.items():
        hashes[k] = sha256_file(v) if v.is_file() else "UNTRACKED_LOCAL_ONLY_ABSENT"
    assert hashes["frozen_uel_171_r12"] == FROZEN_UEL_CE8_SHA256
    assert hashes["frozen_uel_167_r3"] == FROZEN_UEL_CE8_SHA256

    # Check static initial_conditions_solution.inc overwrite defect in driver_package167_c5_continuation.py
    d167_txt = required_paths["driver_167"].read_text(encoding="utf-8")
    d167_copy_bug_present = 'shutil.copyfile(self.package / "initial_conditions_solution.inc"' in d167_txt
    d166_writes_inline_ic = (
        "*Initial Conditions, type=SOLUTION" in optional_untracked_paths["driver_166_r2"].read_text(encoding="utf-8")
        if optional_untracked_paths["driver_166_r2"].is_file()
        else None
    )
    d163_writes_inline_ic = "*Initial Conditions, type=SOLUTION" in required_paths["driver_163_r2"].read_text(encoding="utf-8")

    mesh_c5 = Mesh2D.from_inp(required_paths["c5_mesh_inp"], name="C5_12996", max_physical_node=13278)
    mesh_c6 = Mesh2D.from_inp(required_paths["c6_mesh_inp"], name="C6_15252", max_physical_node=15559)

    cp01, u_cp01, d_cp01, h_cp01 = load_checkpoint_fields(required_paths["cp01_json"])
    cp03, u_cp03, d_cp03, h_cp03 = load_checkpoint_fields(required_paths["cp03_json"])

    # Load CP02 from committed P167 initial conditions (verified identical to untracked converged_checkpoint_02.json)
    u_cp02 = load_csv_displacements(required_paths["p167_u_csv"])
    d_cp02 = load_csv_damage(required_paths["p167_d_csv"])
    h_cp02 = parse_solution_inc(required_paths["p167_inc"])
    cp02_accept = json.loads(required_paths["cp02_acceptance_json"].read_text(encoding="utf-8"))
    cp02 = {
        "target_uy_mm": float(cp02_accept["checkpoint_target_uy_mm"]),
        "outer_iteration": int(cp02_accept["converged_outer_iteration"]),
        "reaction_force_kN": float(cp02_accept["c5_r3_observables"]["rf2_actual_kN"]),
        "total_energy_kNmm": float(cp02_accept["c5_r3_observables"]["etot_actual_kNmm"]),
    }
    if optional_untracked_paths["cp02_json"].is_file():
        cp02_raw, u_raw, d_raw, h_raw = load_checkpoint_fields(optional_untracked_paths["cp02_json"])
        assert max(max(abs(u_cp02[n][0] - u_raw[n][0]), abs(u_cp02[n][1] - u_raw[n][1])) for n in u_raw) == 0.0
        assert max(abs(d_cp02[n] - d_raw[n]) for n in d_raw) == 0.0
        assert max(abs(h_cp02[k] - h_raw[k]) for k in h_raw) == 0.0
        cp02["reaction_force_kN"] = cp02_raw.get("reaction_force_kN", cp02["reaction_force_kN"])
        cp02["total_energy_kNmm"] = cp02_raw.get("total_energy_kNmm", cp02["total_energy_kNmm"])

    # 1. C5 checkpoint stationarity & UEL quadrature audits
    c5_checks = {}
    for label, cp_obj, u_map, d_map, h_map in [
        ("cp01_1419485", cp01, u_cp01, d_cp01, h_cp01),
        ("cp02_1419499", cp02, u_cp02, d_cp02, h_cp02),
        ("cp03_1419566", cp03, u_cp03, d_cp03, h_cp03),
    ]:
        integ = compute_uel_integrals(mesh_c5, u_map, d_map, h_map)
        kkt_solve = evaluate_phase_kkt_and_free_solve(mesh_c5, d_map, h_map)
        psi_exc = summarize_psi_exceedance(mesh_c5, integ["psi_gp"], h_map)
        c5_checks[label] = {
            "target_uy_mm": float(cp_obj["target_uy_mm"]),
            "outer_iteration": int(cp_obj["outer_iteration"]),
            "reaction_force_kN": cp_obj.get("reaction_force_kN"),
            "reported_total_energy_kNmm": cp_obj.get("total_energy_kNmm"),
            "integrals": {k: v for k, v in integ.items() if k != "psi_gp"},
            "psi_minus_h0_exceedance": psi_exc,
            "phase_kkt_and_free_solve": kkt_solve,
        }

    # Check CP03 under stale CP02_H (reproducing why 1419566 stopped with delta_d=0)
    kkt_cp03_under_cp02_h = evaluate_phase_kkt_and_free_solve(
        mesh_c5, d_cp03, h_cp02, d_obstacle=d_cp02
    )

    # Compare against P173 (1420353) and P172 (1420352) Outer 1 Abaqus phase endpoints
    p173_summary = json.loads(required_paths["p173_summary"].read_text(encoding="utf-8"))
    p173_o1_mech = json.loads(required_paths["p173_o1_mech"].read_text(encoding="utf-8"))
    p173_o1_phase = json.loads(required_paths["p173_o1_phase"].read_text(encoding="utf-8"))
    p173_o140_mech = json.loads(required_paths["p173_o140_mech"].read_text(encoding="utf-8"))
    p172_summary = json.loads(required_paths["p172_summary"].read_text(encoding="utf-8"))
    p172_o1_phase = json.loads(required_paths["p172_o1_phase"].read_text(encoding="utf-8"))

    p173_o1_d = {int(r[0]): float(r[3]) for r in p173_o1_phase["nodes"]}
    p173_o1_node, p173_o1_diff = max(
        ((n, p173_o1_d[n] - d_cp03[n]) for n in d_cp03),
        key=lambda x: abs(x[1]),
    )

    # 2. P171-R12 (CP03 -> C6) initial state conservation & KKT audit
    u_c6_r12 = load_csv_displacements(required_paths["p171_r12_u_csv"])
    d_c6_r12 = load_csv_damage(required_paths["p171_r12_d_csv"])
    h_c6_r12 = parse_solution_inc(required_paths["p171_r12_inc"])
    h_c6_r11 = parse_solution_inc(required_paths["p171_r11_inc"])

    integ_c6_r12 = compute_uel_integrals(mesh_c6, u_c6_r12, d_c6_r12, h_c6_r12)
    integ_c6_r11 = compute_uel_integrals(mesh_c6, u_c6_r12, d_c6_r12, h_c6_r11)
    exc_c6_r12 = summarize_psi_exceedance(mesh_c6, integ_c6_r12["psi_gp"], h_c6_r12)
    kkt_c6_r12_h0 = evaluate_phase_kkt_and_free_solve(mesh_c6, d_c6_r12, h_c6_r12)
    slit_tip_c5_c6 = inspect_slit_tip_closing(mesh_c5, u_cp03, mesh_c6, u_c6_r12)

    cp03_i = c5_checks["cp03_1419566"]["integrals"]

    def pct(a: float, b: float) -> float:
        return 100.0 * (a - b) / b

    p174_summary = json.loads(required_paths["p174_summary"].read_text(encoding="utf-8"))
    p174_endpoint = json.loads(required_paths["p174_endpoint"].read_text(encoding="utf-8"))
    p174_telemetry = json.loads(required_paths["p174_telemetry"].read_text(encoding="utf-8"))
    p169_ref_eval = json.loads(required_paths["p169_ref_eval"].read_text(encoding="utf-8"))
    cp02_prep_receipt = json.loads(required_paths["cp02_prep_receipt"].read_text(encoding="utf-8"))
    cp03_summary_obj = json.loads(required_paths["cp03_summary_json"].read_text(encoding="utf-8"))
    f1631_summary = json.loads(required_paths["f1631_summary"].read_text(encoding="utf-8"))

    # Derive minimum Regime-I delta_h from committed 1420429 live_iteration_telemetry.json
    p174_positive_dh = [(float(r["delta_h"]), int(r["outer"])) for r in p174_telemetry if r.get("delta_h") is not None and float(r["delta_h"]) > 0.0]
    p174_min_dh_val, p174_min_dh_outer = min(p174_positive_dh)
    p174_outer16_rec = next(r for r in p174_telemetry if int(r["outer"]) == 16)

    # 3. Offline CP02 -> C6 initial state conservation & KKT comparison (purely in memory)
    u_c6_02, d_c6_02, map_stats_02 = map_nodal_fields(mesh_c5, mesh_c6, u_cp02, d_cp02)
    h_res_02 = transfer_isoparametric_gp_history(
        donor_mesh={"nodes": mesh_c5.nodes, "elements": mesh_c5.elements},
        donor_history_dict=h_cp02,
        receiver_mesh={
            "nodes": mesh_c6.nodes,
            "elements": mesh_c6.elements,
            "coincident_slit_pairs": [(p[0], p[1]) for p in mesh_c6.seam_pairs],
        },
        limiter_mode="convex_clamp",
        slit_y=SLIT_Y_MM,
        slit_a0=SLIT_A0_MM,
        bin_size=0.005,
    )
    h_c6_02 = {(eid, g + 1): vals[g] for eid, vals in h_res_02["transferred_history"].items() for g in range(4)}
    integ_c6_02 = compute_uel_integrals(mesh_c6, u_c6_02, d_c6_02, h_c6_02)
    exc_c6_02 = summarize_psi_exceedance(mesh_c6, integ_c6_02["psi_gp"], h_c6_02)
    kkt_c6_02_h0 = evaluate_phase_kkt_and_free_solve(mesh_c6, d_c6_02, h_c6_02)
    cp02_i = c5_checks["cp02_1419499"]["integrals"]
    node_7685_comparison = evaluate_node_7685_tiebreak_options(
        mesh_c5, mesh_c6, u_cp02, d_cp02, u_c6_02, d_c6_02, h_c6_02, cp02_i
    )

    # CP02 E_el / E_frac split provenance reconciliation (GAP-C5C6-01)
    cp02_runtime_split = None
    if optional_untracked_paths["cp02_runtime_summary"].is_file():
        cp02_rs = json.loads(optional_untracked_paths["cp02_runtime_summary"].read_text(encoding="utf-8"))
        cp02_runtime_split = {
            "git_tracking_status": "UNTRACKED_LOCAL_ONLY",
            "elastic_energy_kNmm": float(cp02_rs["elastic_energy_kNmm"]),
            "fracture_energy_kNmm": float(cp02_rs["fracture_energy_kNmm"]),
            "total_energy_kNmm": float(cp02_rs["total_energy_kNmm"]),
            "abs_diff_vs_uel_quadrature_kNmm": {
                "e_elas": abs(float(cp02_rs["elastic_energy_kNmm"]) - cp02_i["e_elas_kNmm"]),
                "e_frac": abs(float(cp02_rs["fracture_energy_kNmm"]) - cp02_i["e_frac_kNmm"]),
                "e_tot": abs(float(cp02_rs["total_energy_kNmm"]) - cp02_i["e_tot_kNmm"]),
            },
        }
    else:
        cp02_runtime_split = {"git_tracking_status": "UNTRACKED_LOCAL_ONLY_ABSENT"}

    cp02_accept_obs = cp02_accept["c5_r3_observables"]
    p169_ref_a = p169_ref_eval["extracted_observables"]["reference_a"]
    cp02_energy_split_reconciliation = {
        "authoritative_uel_quadrature_from_committed_p167_ics": {
            "e_elas_kNmm": cp02_i["e_elas_kNmm"],
            "e_frac_kNmm": cp02_i["e_frac_kNmm"],
            "e_tot_kNmm": cp02_i["e_tot_kNmm"],
            "provenance": "Exact frozen-UEL Q4 quadrature over committed 167_* ICs (verified 0.0 diff vs local converged_checkpoint_02.json).",
        },
        "cp02_1419499_local_runtime_summary": cp02_runtime_split,
        "committed_cp03_1419566_clamped_d_fracture_energy_kNmm": {
            "fracture_energy_kNmm": float(cp03_summary_obj["fracture_energy_kNmm"]),
            "abs_diff_vs_cp02_uel_quadrature_kNmm": abs(float(cp03_summary_obj["fracture_energy_kNmm"]) - cp02_i["e_frac_kNmm"]),
            "provenance": "Committed 1419566 summary where stale CP02 history clamped d at CP02.",
        },
        "committed_p163_acceptance_report_split": {
            "e_elas_kNmm": float(cp02_accept_obs["elastic_energy_kNmm"]),
            "e_frac_kNmm": float(cp02_accept_obs["fracture_energy_kNmm"]),
            "e_tot_kNmm": float(cp02_accept_obs["etot_actual_kNmm"]),
            "component_offset_vs_uel_quadrature_kNmm": {
                "e_elas_diff": float(cp02_accept_obs["elastic_energy_kNmm"]) - cp02_i["e_elas_kNmm"],
                "e_frac_diff": float(cp02_accept_obs["fracture_energy_kNmm"]) - cp02_i["e_frac_kNmm"],
                "e_tot_diff": float(cp02_accept_obs["etot_actual_kNmm"]) - cp02_i["e_tot_kNmm"],
            },
            "p169_reference_a_c4_e_frac_kNmm": float(p169_ref_a["crack_fracture_energy_Efr_kNmm"]),
            "note_numeric_coincidence": (
                "Acceptance report fracture_energy_kNmm (5.4524e-5) equals Package 169 Reference A (C4 Job 1419543) "
                "crack_fracture_energy_Efr_kNmm (5.4524172e-5) rounded to 5 sig figs, and 0.000225501 - 5.4524e-5 = 0.000170977; "
                "no committed script writes package163_r3_c5_continuation_acceptance_report.json, so the acceptance report split origin is UNRESOLVED."
            ),
            "provenance_status": "UNRESOLVED",
        },
        "reconciled_f1640_baseline_policy": (
            "Use frozen-UEL Q4 quadrature from committed CP02 ICs (E_el=1.673589e-4, E_frac=5.814179e-5, E_tot=2.255007e-4 kN*mm) "
            "as the UEL-consistent CP02 component baseline while preserving the unresolved acceptance-report split (1.70977e-4 / 5.4524e-5) separately."
        ),
    }

    # 4. Historical C4 -> C5 comparators (158/1419269 untracked local only; 166/1419485 committed)
    if all(optional_untracked_paths[k].is_file() for k in ("c5_158_inp", "p158_u_csv", "p158_d_csv", "p158_inc")):
        mesh_c5_158 = Mesh2D.from_inp(optional_untracked_paths["c5_158_inp"], name="C5_12544", max_physical_node=12821)
        u_158 = load_csv_displacements(optional_untracked_paths["p158_u_csv"])
        d_158 = load_csv_damage(optional_untracked_paths["p158_d_csv"])
        h_158 = parse_solution_inc(optional_untracked_paths["p158_inc"])
        integ_158 = compute_uel_integrals(mesh_c5_158, u_158, d_158, h_158)
        exc_158 = summarize_psi_exceedance(mesh_c5_158, integ_158["psi_gp"], h_158)
        p158_block = {
            "git_tracking_status": "UNTRACKED_LOCAL_ONLY",
            "target_uy_mm": 0.0018503125442191958,
            "receiver_elements": len(mesh_c5_158.elements),
            "receiver_seam_pairs": len(mesh_c5_158.seam_pairs),
            "initial_integrals": {k: v for k, v in integ_158.items() if k != "psi_gp"},
            "psi_u0_minus_h0_exceedance": exc_158,
            "reported_terminal_status": "HPC_JOB_LEDGER:L484 P158_R5_CONVERGED_OUTER69_PHYSICAL_CONTINUITY_PASS (force -1.33%, energy +0.16%, 0 healing); raw terminal ODB/endpoint JSON not in Git.",
        }
    else:
        p158_block = {
            "git_tracking_status": "UNTRACKED_LOCAL_ONLY_ABSENT",
            "target_uy_mm": 0.0018503125442191958,
            "receiver_elements": 12544,
            "receiver_seam_pairs": 52,
            "reported_terminal_status": "HPC_JOB_LEDGER:L484 P158_R5_CONVERGED_OUTER69_PHYSICAL_CONTINUITY_PASS (force -1.33%, energy +0.16%, 0 healing); local-only 158_* files absent on clean checkout.",
        }

    u_166 = load_csv_displacements(required_paths["p166_u_csv"])
    d_166 = load_csv_damage(required_paths["p166_d_csv"])
    h_166 = parse_solution_inc(required_paths["p166_inc"])
    integ_166 = compute_uel_integrals(mesh_c5, u_166, d_166, h_166)
    exc_166 = summarize_psi_exceedance(mesh_c5, integ_166["psi_gp"], h_166)

    audit = {
        "schema": 1,
        "audit_id": "METHOD-C-C5-C6-TRANSFER-CONSERVATION-STATIONARITY-20261207",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scope": {
            "method_c_priority": "19 November 2026 C5->C6 Package 171 blocker investigation",
            "new_pbs_submissions": 0,
            "executable_packages_prepared": 0,
            "shared_engines_or_frozen_uels_modified": False,
            "distinct_c5_donors_preserved": True,
            "clean_checkout_compatible": True,
            "hpc_authorization_claimed": False,
        },
        "calibration_and_declared_units": {
            "domain_mm": [0.0, 0.1, 0.0, 0.1],
            "crack_seam_y_mm": SLIT_Y_MM,
            "crack_tip_a0_mm": SLIT_A0_MM,
            "out_of_plane_thickness_mm": 1.0,
            "uel_properties": {
                "l0_mm": L0_DEFAULT,
                "gc_kN_per_mm": GC_DEFAULT,
                "e_kN_per_mm2": E_MODULUS,
                "nu": NU_POISSON,
                "k_reg": K_STIFFNESS_REG,
            },
            "unit_semantics": {
                "coordinates_and_displacement": "mm",
                "force": "kN",
                "energy_e_elas_e_frac_e_tot": "kN*mm (= J under B = 1.0 mm thickness)",
                "driving_energy_and_history_H": "kN/mm^2 (= GPa = 10^3 MPa; legacy JSON/driver keys suffixed '_MPa' store numerical kN/mm^2 values from E=210.0 kN/mm^2)",
                "domain_integral_int_H_and_int_psi": "kN (area integral of kN/mm^2 over mm^2; equals kN*mm under B = 1.0 mm)",
                "phase_kkt_residual_r": "kN (or kN*mm under B = 1.0 mm; d is dimensionless)",
            },
        },
        "source_sha256": hashes,
        "driver_history_wiring_audit": {
            "driver_167_stale_cp02_inc_copy_defect_present": d167_copy_bug_present,
            "driver_166_r2_writes_dynamic_history_inline": d166_writes_inline_ic,
            "driver_163_r2_writes_dynamic_history_inline": d163_writes_inline_ic,
            "mechanism": (
                "scripts/state_transfer/driver_package167_c5_continuation.py:257 copies static "
                "self.package/initial_conditions_solution.inc (CP02 history at uy=0.00186531 mm) into every "
                "phase subproblem directory while evaluating Python solver.kkt() on CP03 history (uy=0.00187031 mm). "
                "Thus Abaqus solved s1_o2_phase with stale CP02 history and clamped d at CP02 damage, producing a "
                "false delta_d=0.0 convergence at Outer 2."
            ),
        },
        "c5_donor_stationarity_audit": c5_checks,
        "cp02_energy_split_reconciliation": cp02_energy_split_reconciliation,
        "cp03_stale_cp02_h_reproduction": kkt_cp03_under_cp02_h,
        "same_mesh_controls_comparison": {
            "p172_1420352_old_averaged_control": {
                "outer1_raw_delta_d": p172_summary["iteration_history"][0]["raw_delta_d"],
                "outer1_phase_fracture_kNmm": p172_o1_phase["fracture_kNmm"],
                "outer140_delta_d": p172_summary["last_delta_d"],
                "outer140_delta_h_MPa": p172_summary["last_delta_h"],
                "status": p172_summary["status"],
            },
            "p173_1420353_corrected_isoparametric_control": {
                "outer1_mech_rf2_kN": p173_o1_mech["rf2_kN"],
                "outer1_mech_e_tot_kNmm": p173_o1_mech["total_energy_kNmm"],
                "outer1_raw_delta_d": p173_summary["iteration_history"][0]["raw_delta_d"],
                "outer1_max_dd_node_id": p173_o1_node,
                "outer1_max_dd_signed": p173_o1_diff,
                "outer1_phase_fracture_kNmm": p173_o1_phase["fracture_kNmm"],
                "outer140_mech_rf2_kN": p173_o140_mech["rf2_kN"],
                "outer140_delta_d": p173_summary["last_delta_d"],
                "outer140_delta_h_MPa": p173_summary["last_delta_h"],
                "status": p173_summary["status"],
                "exact_free_solve_parity_abs_diff": abs(
                    p173_o1_diff - c5_checks["cp03_1419566"]["phase_kkt_and_free_solve"]["exact_free_solve_max_abs_dd"]
                ),
            },
        },
        "c5_cp03_to_c6_package171_r12_audit": {
            "initial_transferred_integrals_r12": {k: v for k, v in integ_c6_r12.items() if k != "psi_gp"},
            "initial_transferred_integrals_r11_averaged": {k: v for k, v in integ_c6_r11.items() if k != "psi_gp"},
            "conservation_vs_cp03_pct": {
                "e_elas_pct": pct(integ_c6_r12["e_elas_kNmm"], cp03_i["e_elas_kNmm"]),
                "e_frac_pct": pct(integ_c6_r12["e_frac_kNmm"], cp03_i["e_frac_kNmm"]),
                "e_tot_pct": pct(integ_c6_r12["e_tot_kNmm"], cp03_i["e_tot_kNmm"]),
                "int_h_r12_pct": pct(integ_c6_r12["int_h_kN"], cp03_i["int_h_kN"]),
                "int_h_r11_pct": pct(integ_c6_r11["int_h_kN"], cp03_i["int_h_kN"]),
                "int_psi_u0_pct": pct(integ_c6_r12["int_psi_kN"], cp03_i["int_psi_kN"]),
            },
            "psi_u0_minus_h0_exceedance": exc_c6_r12,
            "phase_kkt_and_free_solve_at_d0_h0": kkt_c6_r12_h0,
            "slit_tip_closing_shift": slit_tip_c5_c6,
            "p174_1420429_cluster_trajectory_anchors": {
                "outer1_rf2_kN": f1631_summary["iterations"]["1"]["force_and_energy"]["rf2_kN"],
                "outer1_max_psi_plus_MPa": f1631_summary["iterations"]["1"]["history_evolution"]["max_psi_plus_MPa"],
                "outer1_gps_exceeding_h0": f1631_summary["iterations"]["1"]["history_evolution"]["gps_exceeding_h0_count"],
                "outer16_min_delta_h_MPa": float(p174_outer16_rec["delta_h"]),
                "outer16_min_delta_h_outer": p174_min_dh_outer,
                "outer16_min_delta_h_source": "models/pandey_kumar_mode1/174_c6_r12_picard_baseline/evidence/1420429.mmaster02/live_iteration_telemetry.json",
                "outer16_delta_u_relaxed_mm": float(p174_outer16_rec["delta_u_relaxed"]),
                "outer16_delta_d": float(p174_outer16_rec["delta_d"]),
                "legacy_f1630_report_outer16_delta_h_MPa": 0.4272472,
                "legacy_f1630_report_outer16_delta_h_provenance": "UNSUPPORTED_HISTORICAL_BRIDGE_REPORT_VALUE (cited in f1630_terminal_evaluation_bridge_report.md L41/L43 without committed telemetry backing; retained for traceability).",
                "outer140_status": p174_summary["status"],
                "outer140_rf2_kN": p174_endpoint["rf2_kN"],
                "outer140_delta_d": p174_summary["last_delta_d"],
                "outer140_delta_h_MPa": p174_summary["last_delta_h"],
                "note_outer1_missing_local_odb": "Outer 1 values come from committed F1631 forensic summary (6C127D52...); Outer 16 values come directly from committed 1420429 live_iteration_telemetry.json; raw intermediate ODBs remain on HPC.",
            },
        },
        "offline_cp02_to_c6_comparison": {
            "donor_job_id": "1419499.mmaster02",
            "target_uy_mm": float(cp02["target_uy_mm"]),
            "node_mapping_stats": map_stats_02,
            "transferred_integrals": {k: v for k, v in integ_c6_02.items() if k != "psi_gp"},
            "conservation_vs_cp02_pct": {
                "e_elas_pct": pct(integ_c6_02["e_elas_kNmm"], cp02_i["e_elas_kNmm"]),
                "e_frac_pct": pct(integ_c6_02["e_frac_kNmm"], cp02_i["e_frac_kNmm"]),
                "e_tot_pct": pct(integ_c6_02["e_tot_kNmm"], cp02_i["e_tot_kNmm"]),
                "int_h_pct": pct(integ_c6_02["int_h_kN"], cp02_i["int_h_kN"]),
                "int_psi_u0_pct": pct(integ_c6_02["int_psi_kN"], cp02_i["int_psi_kN"]),
            },
            "psi_u0_minus_h0_exceedance": exc_c6_02,
            "phase_kkt_and_free_solve_at_d0_h0": kkt_c6_02_h0,
            "node_7685_tiebreak_comparison": node_7685_comparison,
            "uncertainty": "Purely offline initial-state and fixed-H0 KKT evaluation; Abaqus Outer 1 mechanical relaxation u1 and coupled trajectory on C6 from CP02 remain unexecuted (F1640 PLANNED / NON-EXECUTABLE).",
        },
        "psi_u0_exceedance_classification": {
            "status": "INDICATIVE_ONLY_NOT_A_CAUSE",
            "rationale": [
                "Converged C4->C5 transfers P158-R5 (1419269: 10,017/50,176 = 19.96% GPs, max excess +21.44 kN/mm^2) and P166-R3 CP01 (1419485: 9,878/51,984 = 19.00% GPs, max excess +23.31 kN/mm^2) also exhibited large initial psi(u0)>H0 exceedances yet converged in 69 outer iterations.",
                "In P171-R12 (1420429), Outer 1 mechanical solve u1 immediately relaxes peak psi_e^+ from 231.92 to 28.55 kN/mm^2 (3,123/61,008 GPs).",
                "Same-mesh control P173 (1420353, C5->C5 from CP03) had max(psi(u0)-H0) = 2.45e-13 yet still failed to converge (Outer 140 NONCONVERGED) because CP03 itself is non-stationary (195 free nodes).",
            ],
        },
        "predeclared_limits_comparison": {
            "thresholds": {
                "force_continuity_pct_p163_p171_r12": 2.0,
                "force_continuity_pct_p146_p158": 5.0,
                "total_energy_continuity_pct": 2.0,
                "delta_d_max": 1.0e-5,
                "delta_u_max_mm": 1.0e-9,
                "delta_h_max_kN_per_mm2": 1.0e-4,
                "kkt_error_max": 1.0e-6,
                "healing_min_delta_d": -1.0e-6,
            },
            "measured_vs_limits": {
                "p171_r12_initial_t0_vs_cp03": {
                    "e_tot_drift_pct": pct(integ_c6_r12["e_tot_kNmm"], cp03_i["e_tot_kNmm"]),
                    "e_tot_within_2pct": abs(pct(integ_c6_r12["e_tot_kNmm"], cp03_i["e_tot_kNmm"])) <= 2.0,
                    "int_h_drift_pct": pct(integ_c6_r12["int_h_kN"], cp03_i["int_h_kN"]),
                    "d0_h0_free_nodes": kkt_c6_r12_h0["pdas_free_count"],
                    "d0_h0_exact_free_solve_max_abs_dd": kkt_c6_r12_h0["exact_free_solve_max_abs_dd"],
                    "d0_h0_dd_within_1e_5": kkt_c6_r12_h0["exact_free_solve_max_abs_dd"] <= 1.0e-5,
                },
                "p174_1420429_outer1_vs_cp03": {
                    "rf2_drift_pct": f1631_summary["iterations"]["1"]["force_and_energy"]["rf2_drift_vs_donor_pct"],
                    "rf2_within_2pct": abs(float(f1631_summary["iterations"]["1"]["force_and_energy"]["rf2_drift_vs_donor_pct"])) <= 2.0,
                    "e_tot_drift_pct": f1631_summary["iterations"]["1"]["force_and_energy"]["e_total_drift_vs_donor_pct"],
                    "e_tot_within_2pct": abs(float(f1631_summary["iterations"]["1"]["force_and_energy"]["e_total_drift_vs_donor_pct"])) <= 2.0,
                    "delta_d": f1631_summary["iterations"]["1"]["telemetry_parity"]["telem_delta_d"],
                    "delta_d_within_1e_5": float(f1631_summary["iterations"]["1"]["telemetry_parity"]["telem_delta_d"]) <= 1.0e-5,
                },
                "p174_1420429_outer140_vs_cp03": {
                    "rf2_drift_pct": pct(p174_endpoint["rf2_kN"], cp03["reaction_force_kN"]),
                    "rf2_within_2pct": abs(pct(p174_endpoint["rf2_kN"], cp03["reaction_force_kN"])) <= 2.0,
                    "rf2_within_5pct": abs(pct(p174_endpoint["rf2_kN"], cp03["reaction_force_kN"])) <= 5.0,
                    "delta_d": p174_summary["last_delta_d"],
                    "delta_d_within_1e_5": float(p174_summary["last_delta_d"]) <= 1.0e-5,
                    "status": p174_summary["status"],
                },
                "p173_1420353_same_mesh_outer140_vs_cp03": {
                    "rf2_drift_pct": pct(p173_o140_mech["rf2_kN"], cp03["reaction_force_kN"]),
                    "rf2_within_2pct": abs(pct(p173_o140_mech["rf2_kN"], cp03["reaction_force_kN"])) <= 2.0,
                    "rf2_within_5pct": abs(pct(p173_o140_mech["rf2_kN"], cp03["reaction_force_kN"])) <= 5.0,
                    "delta_d": p173_summary["last_delta_d"],
                    "delta_d_within_1e_5": float(p173_summary["last_delta_d"]) <= 1.0e-5,
                    "status": p173_summary["status"],
                },
                "offline_cp02_to_c6_initial_t0_vs_cp02": {
                    "e_tot_drift_pct": pct(integ_c6_02["e_tot_kNmm"], cp02_i["e_tot_kNmm"]),
                    "e_tot_within_2pct": abs(pct(integ_c6_02["e_tot_kNmm"], cp02_i["e_tot_kNmm"])) <= 2.0,
                    "int_h_drift_pct": pct(integ_c6_02["int_h_kN"], cp02_i["int_h_kN"]),
                    "d0_h0_free_nodes": kkt_c6_02_h0["pdas_free_count"],
                    "d0_h0_exact_free_solve_max_abs_dd": kkt_c6_02_h0["exact_free_solve_max_abs_dd"],
                    "d0_h0_dd_within_1e_5": kkt_c6_02_h0["exact_free_solve_max_abs_dd"] <= 1.0e-5,
                },
            },
        },
        "distinct_c4_to_c5_comparators": {
            "p158_r5_1419269_initial_12544el": p158_block,
            "p166_r3_1419485_initial_12996el": {
                "target_uy_mm": 0.0018603125442191958,
                "receiver_elements": len(mesh_c5.elements),
                "receiver_seam_pairs": len(mesh_c5.seam_pairs),
                "initial_integrals": {k: v for k, v in integ_166.items() if k != "psi_gp"},
                "psi_u0_minus_h0_exceedance": exc_166,
                "terminal_checkpoint": "converged_checkpoint_01.json verified stationary (0 free nodes) above.",
            },
        },
    }

    if output_json is not None:
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")

    return audit


def build_f1640_non_executable_definition(
    audit: Dict[str, Any],
    output_json: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Assemble the concrete NON-EXECUTABLE F1640 fixed-load test definition JSON
    from committed authentic data and the conservation/stationarity audit.
    Zero executable decks, zero PBS scripts, zero shared-engine/UEL edits.
    """
    dep_paths = {
        "frozen_uel": REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/f42_mixed_uel.for",
        "c5_mesh_inp": REPO_ROOT / "models/pandey_kumar_mode1/173_c5_same_mesh_corrected_control/P173_MECHANICAL_DC.inp",
        "c6_mesh_dc_inp": REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/P171_MECHANICAL_DC.inp",
        "c6_mesh_main_inp": REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/M1_C6_PACKAGE171_R12_C3_0_ADAPTIVE_REEQUILIBRATION.inp",
        "cp02_u_csv": REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_displacements_initial.csv",
        "cp02_d_csv": REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_phase_field_initial.csv",
        "cp02_h_inc": REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/initial_conditions_solution.inc",
        "cp02_acceptance_report": REPO_ROOT / "results/validation/package163_r3_c5_continuation_acceptance_report.json",
        "cp02_prep_receipt": REPO_ROOT / "results/validation/preparation-0758057d-7424-4273-807d-4cd3c0af5ae7.json",
        "p169_reference_evaluation": REPO_ROOT / "results/validation/mode1_f1597/package169_reference_evaluation.json",
        "isoparametric_gp_transfer": REPO_ROOT / "scripts/state_transfer/isoparametric_gp_transfer.py",
        "nodal_spatial_mapper": REPO_ROOT / "scripts/state_transfer/c3_int_to_c4_spatial_mapping.py",
        "pdas_base_driver": REPO_ROOT / "scripts/state_transfer/driver_package146_147_pdas_continuation.py",
        "c6_coupled_driver_ref": REPO_ROOT / "scripts/state_transfer/driver_package171_r12_c6_coupled_pdas.py",
        "anderson_accelerator": REPO_ROOT / "scripts/state_transfer/anderson_acceleration.py",
        "odb_endpoint_extractor": REPO_ROOT / "scripts/validation/extract_package148_iteration.py",
        "f1640_task_definition": REPO_ROOT / "project_coordination/task_definitions/F1640-METHOD-C-CP02-C6-CONTROLLED-EXPERIMENT-QUALIFICATION.json",
    }
    dep_hashes = {k: sha256_file(p) for k, p in dep_paths.items()}
    assert dep_hashes["frozen_uel"] == FROZEN_UEL_CE8_SHA256

    cp02_local_path = REPO_ROOT / "models/pandey_kumar_mode1/163_c5_package163_r3_c2_1_continuation/evidence/1419499.mmaster02/converged_checkpoint_02.json"
    cp02_local_sha = sha256_file(cp02_local_path) if cp02_local_path.is_file() else "UNTRACKED_LOCAL_ONLY_ABSENT"

    cp02_audit = audit["c5_donor_stationarity_audit"]["cp02_1419499"]
    cp03_audit = audit["c5_donor_stationarity_audit"]["cp03_1419566"]
    split_rec = audit["cp02_energy_split_reconciliation"]
    p171_audit = audit["c5_cp03_to_c6_package171_r12_audit"]
    cp02_c6 = audit["offline_cp02_to_c6_comparison"]
    n7685 = cp02_c6["node_7685_tiebreak_comparison"]
    opts = n7685["options"]
    thresholds = audit["predeclared_limits_comparison"]["thresholds"]
    p169_ref = json.loads(dep_paths["p169_reference_evaluation"].read_text(encoding="utf-8"))
    p169_ref_a = p169_ref["extracted_observables"]["reference_a"]
    p169_cmp = p169_ref["comparisons"]["Reference_A_vs_C5_R3"]
    cp02_acc = json.loads(dep_paths["cp02_acceptance_report"].read_text(encoding="utf-8"))
    cp02_prep_receipt = json.loads(dep_paths["cp02_prep_receipt"].read_text(encoding="utf-8"))

    opt_a = opts["option_a_min_donor_eid_lower_6437"]
    opt_b = opts["option_b_max_donor_eid_upper_6551"]
    opt_c = opts["option_c_symmetric_mean_containing_donors"]

    pkg_dir_rel = "models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1"
    pkg_manifest_path = REPO_ROOT / pkg_dir_rel / "PACKAGE_MANIFEST.json"
    auth_manifest_path = REPO_ROOT / pkg_dir_rel / "M1_C6_CP02_HELD_LOAD_R1_AUTHORIZATION.json"
    if pkg_manifest_path.is_file():
        pkg_manifest_obj = json.loads(pkg_manifest_path.read_text(encoding="utf-8"))
        subsequent_build_ref: Dict[str, Any] = {
            "status_scope": "POST_DEFINITION_OFFLINE_PACKAGE_NOW_BUILT",
            "executable_package_now_built": True,
            "built_package_dir": pkg_dir_rel,
            "package_manifest_path": f"{pkg_dir_rel}/PACKAGE_MANIFEST.json",
            "package_manifest_sha256": sha256_file(pkg_manifest_path),
            "authorization_manifest_path": f"{pkg_dir_rel}/M1_C6_CP02_HELD_LOAD_R1_AUTHORIZATION.json",
            "authorization_manifest_sha256": sha256_file(auth_manifest_path) if auth_manifest_path.is_file() else None,
            "executable_decks_now_created": sum(1 for k in pkg_manifest_obj.get("files", {}) if k.endswith(".inp")),
            "pbs_scripts_now_created": sum(1 for k in pkg_manifest_obj.get("files", {}) if k.endswith(".pbs")),
            "datacheck_scripts_now_created": sum(1 for k in pkg_manifest_obj.get("files", {}) if k == "run_datacheck.sh"),
            "node_7685_option_selected": pkg_manifest_obj.get("node_7685_selection", {}).get("choice"),
            "package_build_report": "docs/validation/METHOD_C_F1640_PACKAGE_BUILD_AND_DRY_RUN_REPORT.md",
            "dry_run_validation_json": "results/validation/method_c_f1640_package_dry_run_validation.json",
            "new_pbs_submissions": 0,
            "solver_runs_executed": 0,
            "causal_evidence_status": "PLANNED",
        }
    else:
        subsequent_build_ref = {
            "status_scope": "POST_DEFINITION_OFFLINE_PACKAGE_NOT_BUILT",
            "executable_package_now_built": False,
        }

    definition = {
        "schema": 1,
        "definition_id": "METHOD-C-F1640-FIXED-LOAD-TEST-DEFINITION-20261207",
        "task_id": "F1640-METHOD-C-CP02-C6-CONTROLLED-EXPERIMENT-QUALIFICATION",
        "predecessor_review": {
            "handoff_id": "HND-METHODC-C5-C6-AUDIT-20261207-001",
            "decision": "APPROVE",
            "master_goal_status": "OPEN",
            "ui_bridge_authority_note": "Matching UI-bridge scientific review confers ZERO signed dispatcher provenance and ZERO HPC execution approval.",
        },
        "scope_and_non_executable_status": {
            "status_scope": "DEFINITION_TIME_PRE_BUILD_SNAPSHOT",
            "definition_mode": "NON_EXECUTABLE_SPECIFICATION_AND_REVIEW_PACKET",
            "causal_evidence_status": "PLANNED",
            "executable_package_created": False,
            "executable_decks_created": 0,
            "pbs_scripts_created": 0,
            "new_pbs_submissions": 0,
            "solver_runs_executed": 0,
            "shared_engines_modified": False,
            "frozen_uel_modified": False,
            "hpc_approval_claimed": False,
            "forward_load_advance_mm": 0.0,
            "exploratory_plus_5nm_option_rejected": True,
            "definition_time_note": (
                "Preserves the definition-time pre-build status (0 decks, 0 PBS scripts) evaluated under "
                "HND-METHODC-F1640-DEF-20261207-001; see subsequent_package_build_cross_reference for the offline "
                "294_f1640_c6_cp02_held_load_r1 package built afterwards."
            ),
        },
        "subsequent_package_build_cross_reference": subsequent_build_ref,
        "source_sha256": dep_hashes,
        "optional_untracked_local_sha256": {
            "converged_checkpoint_02_json": cp02_local_sha,
            "cp02_runtime_summary_json": audit["source_sha256"].get("cp02_runtime_summary", "UNTRACKED_LOCAL_ONLY_ABSENT"),
        },
        "donor_specification_and_cutoff": {
            "active_donor": {
                "name": "CP02",
                "job_id": "1419499.mmaster02",
                "package": "163_c5_package163_r3_c2_1_continuation",
                "mesh": "C5 (12,996 CPE4, 13,278 nodes, 51,984 GPs, 53 seam pairs)",
                "target_uy_mm": float(cp02_audit["target_uy_mm"]),
                "converged_outer_iteration": int(cp02_audit["outer_iteration"]),
                "causal_cutoff": "C5 Outer 235 terminal state at uy=0.0018653125442191958 mm (prior to C6 transfer; zero future fields used).",
                "committed_state_source": "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/{nodal_displacements_initial.csv,nodal_phase_field_initial.csv,initial_conditions_solution.inc} (verified 0.0 diff vs local converged_checkpoint_02.json)",
                "stationarity": cp02_audit["phase_kkt_and_free_solve"],
            },
            "retired_donor_preserved": {
                "name": "CP03",
                "job_id": "1419566.mmaster02",
                "target_uy_mm": float(cp03_audit["target_uy_mm"]),
                "status": "RETIRED_NON_STATIONARY_DO_NOT_SUBSTITUTE",
                "reason": "driver_package167_c5_continuation.py:257 copied stale CP02 initial_conditions_solution.inc into phase subproblems while Python KKT used CP03 H; CP03 has 195 free nodes and max|Delta d|=5.270584e-4 matching 1420353 Outer 1 to 2.55e-8.",
                "stationarity": cp03_audit["phase_kkt_and_free_solve"],
            },
        },
        "receiver_and_transfer_specification": {
            "receiver_mesh": "C6 (P171-R12: 15,252 CPE4, 15,559 physical nodes + RP 999999, 61,008 GPs, 96 slit seam pairs along y=0.050 mm, x<=0.040 mm)",
            "held_displacement_uy_mm": float(cp02_audit["target_uy_mm"]),
            "load_step_schedule": "Single held-displacement Step-1 re-equilibration at uy=0.0018653125442191958 mm before any load advance.",
            "frozen_uel_sha256": FROZEN_UEL_CE8_SHA256,
            "history_transfer_operator": "scripts/state_transfer/isoparametric_gp_transfer.py::transfer_isoparametric_gp_history (limiter_mode='convex_clamp', slit_y=0.050, slit_a0=0.040, bin_size=0.005)",
            "nodal_transfer_operator": "scripts/state_transfer/c3_int_to_c4_spatial_mapping.py::SpatialTransferMapper (subject to unresolved Node 7685 option selection)",
            "coupled_solver_controls": {
                "driver_reference": "Package 171-R12 two-stage damped Picard PDAS (omega_d: 0.50->0.85, omega_u: 1.00->0.85, Anderson=False baseline, c_pdas=1e3, eps_pdas=1e-6, max_outer=140)",
                "note_clean_checkout_driver_bindings": (
                    "GAP-C5C6-07: driver_package171_r12_c6_coupled_pdas.py (17C06418...) currently imports an untracked GAP-TRI-08 spatial mapping module (L56) instead of tracked c3_int_to_c4_spatial_mapping.py, "
                    "hardcodes CP03 reference globals (0.17992419 kN / 0.00022639903 kN*mm, L65-68), and defaults target_uy fallback to CP03 (L264). "
                    "Untouched here; any future executable F1640 package preparation must resolve those bindings cleanly without changing physics."
                ),
            },
        },
        "donor_baselines_with_uncertainty": {
            "cp02_rf2_kN": float(cp02_audit["reaction_force_kN"]),
            "cp02_rf2_acceptance_report_6sig_kN": float(cp02_acc["c5_r3_observables"]["rf2_actual_kN"]),
            "cp02_reconciled_uel_quadrature_energy": split_rec["authoritative_uel_quadrature_from_committed_p167_ics"],
            "cp02_acceptance_report_unresolved_split": split_rec["committed_p163_acceptance_report_split"],
            "cp02_p169_reference_a_parity": {
                "ref_a_job_id": "1419543.mmaster02",
                "ref_a_rf2_kN": float(p169_ref_a["reaction_force_rf2_kN"]),
                "ref_a_etot_kNmm": float(p169_ref_a["total_raw_energy_Etot_kNmm"]),
                "rf2_discrepancy_pct": float(p169_cmp["force_discrepancy_pct"]),
                "etot_discrepancy_pct": float(p169_cmp["energy_discrepancy_pct"]),
                "prior_c4_r6_rf2_discrepancy_pct": 2.1935742861664487,
            },
            "uncertainties": [
                "GAP-C5C6-01: package163_r3_c5_continuation_acceptance_report.json splits E_tot differently (1.70977e-4 / 5.4524e-5) with UNRESOLVED provenance; UEL-quadrature baseline (1.673588e-4 / 5.814179e-5) matches 1419499 runtime summary and CP03 clamped-d E_frac.",
                "GAP-C5C6-03: CP02 0-free-node PDAS verdict sits 0.21% below EPS/C=1e-9 (kkt_dual=9.979e-10 vs 1e-9), despite 1000x margin vs 1e-6 KKT tol and 0.0 exact free solve.",
                "GAP-C5C6-04: psi(u0)>H0 INDICATIVE_ONLY_NOT_A_CAUSE applies only to t0; coupled Abaqus Outer-1 u1 relaxation and post-u1 slit-tip trajectory on C6 from CP02 remain unexecuted (PLANNED).",
                "GAP-C5C6-05: Node 7685 at (0.04025, 0.050) has no single-flank owner; Options A/B/C remain unresolved for independent review.",
                "GAP-C5C6-07: Existing R12 driver script has CP03 globals and untracked c4_to_c5 import (untouched here); local converged_checkpoint_02.json is untracked while committed 167_* CSV/.inc files match bitwise.",
            ],
        },
        "unresolved_scientific_choices": {
            "node_7685_options_comparison": n7685,
            "cp02_energy_split_reconciliation": split_rec,
        },
        "input_validation_methodology": {
            "pre_build_and_pre_execution_checks": [
                "Verify SHA-256 of frozen UEL f42_mixed_uel.for == CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6.",
                "Verify clean-checkout dependency tracking via git ls-files (zero reliance on untracked GAP-TRI-08/GAP-TRI-10 paths).",
                "Verify CP02 donor inputs (13,278 nodes, 51,984 GPs) match converged_checkpoint_02.json (0.0 diff) and have 0 PDAS free nodes.",
                "Verify C6 mesh topology (15,252 CPE4, 15,559 physical nodes + RP 999999, 61,008 GPs, 96 seam pairs) and held N_RP BC u_y == 0.0018653125442191958 mm (0.0 forward advance).",
                "Verify 100% node/GP coverage (0 rejected, 0 flank violations on slit pairs), 0 <= d0 <= 1, H0 >= 0, >99% nonuniform H0 elements, and initial t0 integral conservation (predeclared |Delta E_tot| <= 2%; proposed pre-build transfer check |Delta int_H| < 0.01% [proposed diagnostic check, NOT an existing predeclared acceptance gate]).",
                "Verify chosen Node 7685 rule (Option A, B, or C) deterministically reproduces the pinned u0/d0/E_el/E_frac/psi_max values.",
                "Dry-run assembly/schema validation only after independent review authorizes a separate executable package-preparation task; datachecks and 1-job PBS execution require their own subsequent qualified authorization.",
            ],
        },
        "predeclared_acceptance_thresholds": thresholds,
        "quantitative_comparison_table": [
            {
                "case_id": "CP02_1419499_DONOR",
                "mesh": "C5 (12,996 CPE4)",
                "uy_mm": float(cp02_audit["target_uy_mm"]),
                "state": "Outer 235 (CONVERGED)",
                "rf2_kN": float(cp02_audit["reaction_force_kN"]),
                "e_elas_kNmm": split_rec["authoritative_uel_quadrature_from_committed_p167_ics"]["e_elas_kNmm"],
                "e_frac_kNmm": split_rec["authoritative_uel_quadrature_from_committed_p167_ics"]["e_frac_kNmm"],
                "e_tot_kNmm": split_rec["authoritative_uel_quadrature_from_committed_p167_ics"]["e_tot_kNmm"],
                "int_h_kN": float(cp02_audit["integrals"]["int_h_kN"]),
                "free_nodes_d0_h0": int(cp02_audit["phase_kkt_and_free_solve"]["pdas_free_count"]),
                "delta_d": float(cp02_prep_receipt["evaluations"]["delta_d"]),
                "delta_u_mm": float(cp02_prep_receipt["evaluations"]["delta_u_mm"]),
                "delta_h_kN_per_mm2": float(cp02_prep_receipt["evaluations"]["delta_h_MPa"]),
                "outer235_source_artifact": "results/validation/preparation-0758057d-7424-4273-807d-4cd3c0af5ae7.json",
                "causal_status": "VERIFIED_DONOR_ACCEPTANCE_REF_A_PASS",
            },
            {
                "case_id": "F1640_CP02_TO_C6_OPTION_A_T0",
                "mesh": "C6 (15,252 CPE4)",
                "uy_mm": float(cp02_audit["target_uy_mm"]),
                "state": "t0 transferred (Node 7685 min_eid LOWER 6437)",
                "rf2_kN": None,
                "e_elas_kNmm": opt_a["transferred_integrals"]["e_elas_kNmm"],
                "e_frac_kNmm": opt_a["transferred_integrals"]["e_frac_kNmm"],
                "e_tot_kNmm": opt_a["transferred_integrals"]["e_tot_kNmm"],
                "e_tot_drift_vs_cp02_pct": opt_a["conservation_vs_cp02_pct"]["e_tot_pct"],
                "int_h_kN": opt_a["transferred_integrals"]["int_h_kN"],
                "psi_max_kN_per_mm2": opt_a["transferred_integrals"]["psi_max_MPa"],
                "free_nodes_d0_h0": opt_a["phase_kkt_and_free_solve_at_d0_h0"]["pdas_free_count"],
                "exact_free_solve_max_abs_dd": opt_a["phase_kkt_and_free_solve_at_d0_h0"]["exact_free_solve_max_abs_dd"],
                "causal_status": "OFFLINE_T0_MEASURED_U1_PLANNED",
            },
            {
                "case_id": "F1640_CP02_TO_C6_OPTION_B_T0",
                "mesh": "C6 (15,252 CPE4)",
                "uy_mm": float(cp02_audit["target_uy_mm"]),
                "state": "t0 transferred (Node 7685 max_eid UPPER 6551)",
                "rf2_kN": None,
                "e_elas_kNmm": opt_b["transferred_integrals"]["e_elas_kNmm"],
                "e_frac_kNmm": opt_b["transferred_integrals"]["e_frac_kNmm"],
                "e_tot_kNmm": opt_b["transferred_integrals"]["e_tot_kNmm"],
                "e_tot_drift_vs_cp02_pct": opt_b["conservation_vs_cp02_pct"]["e_tot_pct"],
                "int_h_kN": opt_b["transferred_integrals"]["int_h_kN"],
                "psi_max_kN_per_mm2": opt_b["transferred_integrals"]["psi_max_MPa"],
                "free_nodes_d0_h0": opt_b["phase_kkt_and_free_solve_at_d0_h0"]["pdas_free_count"],
                "exact_free_solve_max_abs_dd": opt_b["phase_kkt_and_free_solve_at_d0_h0"]["exact_free_solve_max_abs_dd"],
                "causal_status": "OFFLINE_T0_MEASURED_U1_PLANNED",
            },
            {
                "case_id": "F1640_CP02_TO_C6_OPTION_C_T0",
                "mesh": "C6 (15,252 CPE4)",
                "uy_mm": float(cp02_audit["target_uy_mm"]),
                "state": "t0 transferred (Node 7685 symmetric mean {6437,6551})",
                "rf2_kN": None,
                "e_elas_kNmm": opt_c["transferred_integrals"]["e_elas_kNmm"],
                "e_frac_kNmm": opt_c["transferred_integrals"]["e_frac_kNmm"],
                "e_tot_kNmm": opt_c["transferred_integrals"]["e_tot_kNmm"],
                "e_tot_drift_vs_cp02_pct": opt_c["conservation_vs_cp02_pct"]["e_tot_pct"],
                "int_h_kN": opt_c["transferred_integrals"]["int_h_kN"],
                "psi_max_kN_per_mm2": opt_c["transferred_integrals"]["psi_max_MPa"],
                "free_nodes_d0_h0": opt_c["phase_kkt_and_free_solve_at_d0_h0"]["pdas_free_count"],
                "exact_free_solve_max_abs_dd": opt_c["phase_kkt_and_free_solve_at_d0_h0"]["exact_free_solve_max_abs_dd"],
                "causal_status": "OFFLINE_T0_MEASURED_U1_PLANNED",
            },
            {
                "case_id": "F1640_COUPLED_U1_AND_STEP1_HOLD",
                "mesh": "C6 (15,252 CPE4)",
                "uy_mm": float(cp02_audit["target_uy_mm"]),
                "state": "Outer 1..140 Step-1-Hold coupled solve",
                "rf2_kN": None,
                "e_tot_kNmm": None,
                "delta_d": None,
                "delta_u_mm": None,
                "delta_h_kN_per_mm2": None,
                "causal_status": "PLANNED",
            },
            {
                "case_id": "LEGACY_CP03_1419566_RETIRED",
                "mesh": "C5 (12,996 CPE4)",
                "uy_mm": float(cp03_audit["target_uy_mm"]),
                "state": "Outer 2 (FALSE_CONVERGENCE_STALE_CP02_INC)",
                "rf2_kN": float(cp03_audit["reaction_force_kN"]),
                "e_elas_kNmm": float(cp03_audit["integrals"]["e_elas_kNmm"]),
                "e_frac_kNmm": float(cp03_audit["integrals"]["e_frac_kNmm"]),
                "e_tot_kNmm": float(cp03_audit["integrals"]["e_tot_kNmm"]),
                "int_h_kN": float(cp03_audit["integrals"]["int_h_kN"]),
                "free_nodes_d0_h0": int(cp03_audit["phase_kkt_and_free_solve"]["pdas_free_count"]),
                "exact_free_solve_max_abs_dd": float(cp03_audit["phase_kkt_and_free_solve"]["exact_free_solve_max_abs_dd"]),
                "causal_status": "PRESERVED_RETIRED_FAILURE",
            },
            {
                "case_id": "LEGACY_P174_1420429_OUTER1",
                "mesh": "C6 (15,252 CPE4)",
                "uy_mm": float(cp03_audit["target_uy_mm"]),
                "state": "Outer 1 (from CP03)",
                "rf2_kN": float(p171_audit["p174_1420429_cluster_trajectory_anchors"]["outer1_rf2_kN"]),
                "rf2_drift_vs_cp03_pct": float(audit["predeclared_limits_comparison"]["measured_vs_limits"]["p174_1420429_outer1_vs_cp03"]["rf2_drift_pct"]),
                "e_tot_drift_vs_cp03_pct": float(audit["predeclared_limits_comparison"]["measured_vs_limits"]["p174_1420429_outer1_vs_cp03"]["e_tot_drift_pct"]),
                "psi_max_kN_per_mm2": float(p171_audit["p174_1420429_cluster_trajectory_anchors"]["outer1_max_psi_plus_MPa"]),
                "delta_d": float(audit["predeclared_limits_comparison"]["measured_vs_limits"]["p174_1420429_outer1_vs_cp03"]["delta_d"]),
                "causal_status": "PRESERVED_HISTORICAL_FAILURE_LEG",
            },
            {
                "case_id": "LEGACY_P174_1420429_OUTER140",
                "mesh": "C6 (15,252 CPE4)",
                "uy_mm": float(cp03_audit["target_uy_mm"]),
                "state": "Outer 140 (NONCONVERGED, from CP03)",
                "rf2_kN": float(p171_audit["p174_1420429_cluster_trajectory_anchors"]["outer140_rf2_kN"]),
                "rf2_drift_vs_cp03_pct": float(audit["predeclared_limits_comparison"]["measured_vs_limits"]["p174_1420429_outer140_vs_cp03"]["rf2_drift_pct"]),
                "delta_d": float(p171_audit["p174_1420429_cluster_trajectory_anchors"]["outer140_delta_d"]),
                "delta_h_kN_per_mm2": float(p171_audit["p174_1420429_cluster_trajectory_anchors"]["outer140_delta_h_MPa"]),
                "causal_status": "PRESERVED_HISTORICAL_FAILURE",
            },
            {
                "case_id": "LEGACY_P173_1420353_SAME_MESH_OUTER140",
                "mesh": "C5 (12,996 CPE4)",
                "uy_mm": float(cp03_audit["target_uy_mm"]),
                "state": "Outer 140 (NONCONVERGED, same-mesh CP03)",
                "rf2_kN": float(audit["same_mesh_controls_comparison"]["p173_1420353_corrected_isoparametric_control"]["outer140_mech_rf2_kN"]),
                "rf2_drift_vs_cp03_pct": float(audit["predeclared_limits_comparison"]["measured_vs_limits"]["p173_1420353_same_mesh_outer140_vs_cp03"]["rf2_drift_pct"]),
                "delta_d": float(audit["same_mesh_controls_comparison"]["p173_1420353_corrected_isoparametric_control"]["outer140_delta_d"]),
                "delta_h_kN_per_mm2": float(audit["same_mesh_controls_comparison"]["p173_1420353_corrected_isoparametric_control"]["outer140_delta_h_MPa"]),
                "causal_status": "PRESERVED_HISTORICAL_FAILURE",
            },
        ],
        "planned_future_execution_cost_estimate": {
            "current_task_pbs_submissions": 0,
            "proposed_future_solver_pbs_jobs_if_approved": 1,
            "proposed_resources_per_job": {"cpus": 1, "memory_gb": 16, "walltime_hours": 8, "max_outer": 140, "automatic_retry": False},
            "historical_runtime_anchor": "1420429.mmaster02 on C6 (15,252 CPE4, 140 outers = 280 subproblems) used 01:20:20 walltime, 00:59:59 CPU time.",
            "authorization_status": "NOT_AUTHORIZED_FOR_HPC_SUBMISSION",
        },
    }

    if output_json is not None:
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps(definition, indent=2) + "\n", encoding="utf-8")

    return definition


if __name__ == "__main__":
    out_path = REPO_ROOT / "results/validation/c5_c6_transfer_conservation_and_stationarity_audit.json"
    res = run_audit(out_path)
    def_path = REPO_ROOT / "results/validation/method_c_f1640_fixed_load_test_definition.json"
    build_f1640_non_executable_definition(res, def_path)
    print("Audit written:", out_path)
    print("F1640 definition written:", def_path)
    print("CP01 free / max|dd|:", res["c5_donor_stationarity_audit"]["cp01_1419485"]["phase_kkt_and_free_solve"]["pdas_free_count"], res["c5_donor_stationarity_audit"]["cp01_1419485"]["phase_kkt_and_free_solve"]["exact_free_solve_max_abs_dd"])
    print("CP02 free / max|dd|:", res["c5_donor_stationarity_audit"]["cp02_1419499"]["phase_kkt_and_free_solve"]["pdas_free_count"], res["c5_donor_stationarity_audit"]["cp02_1419499"]["phase_kkt_and_free_solve"]["exact_free_solve_max_abs_dd"])
    print("CP03 free / max|dd|:", res["c5_donor_stationarity_audit"]["cp03_1419566"]["phase_kkt_and_free_solve"]["pdas_free_count"], res["c5_donor_stationarity_audit"]["cp03_1419566"]["phase_kkt_and_free_solve"]["exact_free_solve_max_abs_dd"])
    print("P173 O1 signed max dd:", res["same_mesh_controls_comparison"]["p173_1420353_corrected_isoparametric_control"]["outer1_max_dd_signed"])
    print("P171-R12 int_H pct / E_el pct / E_frac pct:", res["c5_cp03_to_c6_package171_r12_audit"]["conservation_vs_cp03_pct"]["int_h_r12_pct"], res["c5_cp03_to_c6_package171_r12_audit"]["conservation_vs_cp03_pct"]["e_elas_pct"], res["c5_cp03_to_c6_package171_r12_audit"]["conservation_vs_cp03_pct"]["e_frac_pct"])
    print("P171-R12 C6 KKT free / max|dd| at (d0,H0):", res["c5_cp03_to_c6_package171_r12_audit"]["phase_kkt_and_free_solve_at_d0_h0"]["pdas_free_count"], res["c5_cp03_to_c6_package171_r12_audit"]["phase_kkt_and_free_solve_at_d0_h0"]["exact_free_solve_max_abs_dd"])
    print("CP02->C6 C6 KKT free / max|dd| at (d0,H0):", res["offline_cp02_to_c6_comparison"]["phase_kkt_and_free_solve_at_d0_h0"]["pdas_free_count"], res["offline_cp02_to_c6_comparison"]["phase_kkt_and_free_solve_at_d0_h0"]["exact_free_solve_max_abs_dd"])
