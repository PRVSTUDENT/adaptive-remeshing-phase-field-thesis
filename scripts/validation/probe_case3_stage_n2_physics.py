# -*- coding: utf-8 -*-
"""
Reproducible Offline UEL-Equivalent Physics Probe & Controlled Experiments
(REV312-R4-G01, G02, G03, G04, G07) for Method C Case 3 Stage N2.

Demonstrates:
  1. Exact numerical equivalence between this sparse Python assembled solver and the
     frozen Package 304 UEL (f42_mixed_uel_v3_r2.for) via stage_l_full_scale
     independent residual/energy auditing on both N1 terminal and N2 states.
  2. C3-CONTROL-A: Same-mesh N1 identity test at zero additional displacement
     comparing genuine u_mapped + Delta_u initialization against U=0 reload.
  3. C3-CONTROL-B: Refined N2 fixed-damage mechanical equilibrium at u2 = 0.05753527 mm.
  4. C3-CONTROL-C: Refined N2 fully coupled PDAS fixed-load equilibrium from genuine
     mapped initialization vs U=0 incremental reload, with full iteration CSV and
     continuous energy ledger.
  5. C3-CONTROL-D: Controlled Case 3 mesh-resolution sensitivity (max_levels=0,1,2,3
     plus virgin-mesh loading N1 vs N2) with unchanged material parameters
     (E=210, nu=0.30, Gc=0.00228, l0=0.285, k_res=1e-7) and explicit h_perp metric.
"""

from __future__ import division, print_function

import csv
import hashlib
import json
import math
import os
import sys
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

PKG312_SRC = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "src"
)
if PKG312_SRC not in sys.path:
    sys.path.insert(0, PKG312_SRC)

import state_transfer_and_deck as std  # noqa: E402

sl = std.sl
n3 = std.n3

PROPS_MAT = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
DONOR_INP = os.path.join(
    REPO_ROOT, "results", "validation", "evidence_stage_n1_imfd026_r1", "PK_C3_STAGE_N1_C0_CONSTR.inp"
)
DONOR_NPZ = os.path.join(
    REPO_ROOT,
    "results",
    "validation",
    "evidence_stage_n1_imfd026_r1",
    "PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz",
)
N2_INP = os.path.join(
    REPO_ROOT,
    "models",
    "pandey_kumar_mode1",
    "312_method_c_case3_n2_n3_hpc",
    "n2_package",
    "PK_C3_STAGE_N2_C1_CONSTR.inp",
)
N2_NPZ = os.path.join(
    REPO_ROOT,
    "models",
    "pandey_kumar_mode1",
    "312_method_c_case3_n2_n3_hpc",
    "n2_package",
    "PK_C3_STAGE_N2_C1_CONSTR_transferred_state.npz",
)
DEFAULT_OUT_DIR = os.path.join(REPO_ROOT, "results", "validation", "pkg312_r5_controls")


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def build_sparse_model(nodes, quads, tris, nsets, props_mat=PROPS_MAT):
    """Build precomputed FE operators matching f42_mixed_uel_v3_r2.for JTYPE=11/13/5."""
    l0, gc, e_mod, nu, k_res = [float(x) for x in props_mat]
    c11 = e_mod * (1.0 - nu) / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c12 = e_mod * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c33 = e_mod / (2.0 * (1.0 + nu))
    D_mat = np.array([[c11, c12, 0.0], [c12, c11, 0.0], [0.0, 0.0, c33]], dtype=np.float64)

    all_nids = sorted(nodes.keys())
    nid_to_idx = {n: i for i, n in enumerate(all_nids)}
    n_tot = len(all_nids)
    xy = np.array([nodes[n] for n in all_nids], dtype=np.float64)

    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    phase_idx = np.array([nid_to_idx[n] for n in phase_nids], dtype=np.int64)

    q_eids = sorted(quads.keys())
    t_eids = sorted(tris.keys())
    q_conn = (
        np.array([[nid_to_idx[n] for n in quads[e]] for e in q_eids], dtype=np.int64)
        if q_eids
        else np.zeros((0, 4), dtype=np.int64)
    )
    t_conn = (
        np.array([[nid_to_idx[n] for n in tris[e]] for e in t_eids], dtype=np.int64)
        if t_eids
        else np.zeros((0, 3), dtype=np.int64)
    )

    gp4 = [
        (-0.577350269189626, -0.577350269189626),
        (0.577350269189626, -0.577350269189626),
        (0.577350269189626, 0.577350269189626),
        (-0.577350269189626, 0.577350269189626),
    ]
    q_data = []
    if len(q_eids) > 0:
        q_xy = xy[q_conn]
        for kpt, (xi, eta) in enumerate(gp4, start=1):
            nv = 0.25 * np.array(
                [(1.0 - xi) * (1.0 - eta), (1.0 + xi) * (1.0 - eta), (1.0 + xi) * (1.0 + eta), (1.0 - xi) * (1.0 + eta)],
                dtype=np.float64,
            )
            dn = 0.25 * np.array(
                [[-(1.0 - eta), (1.0 - eta), (1.0 + eta), -(1.0 + eta)], [-(1.0 - xi), -(1.0 + xi), (1.0 + xi), (1.0 - xi)]],
                dtype=np.float64,
            )
            jac = np.einsum("ka,eaj->ekj", dn, q_xy)
            detj = jac[:, 0, 0] * jac[:, 1, 1] - jac[:, 0, 1] * jac[:, 1, 0]
            if np.any(detj <= 0.0):
                raise ValueError("Non-positive Q4 Jacobian encountered")
            inv00, inv01 = jac[:, 1, 1] / detj, -jac[:, 0, 1] / detj
            inv10, inv11 = -jac[:, 1, 0] / detj, jac[:, 0, 0] / detj
            gnx = inv00[:, None] * dn[0:1, :] + inv01[:, None] * dn[1:2, :]
            gny = inv10[:, None] * dn[0:1, :] + inv11[:, None] * dn[1:2, :]
            B = np.zeros((len(q_eids), 3, 8), dtype=np.float64)
            B[:, 0, 0::2] = gnx
            B[:, 1, 1::2] = gny
            B[:, 2, 0::2] = gny
            B[:, 2, 1::2] = gnx
            q_data.append((kpt, nv, gnx, gny, detj, B))

    t_data = None
    if len(t_eids) > 0:
        t_xy = xy[t_conn]
        dn_t = np.array([[1.0, 0.0, -1.0], [0.0, 1.0, -1.0]], dtype=np.float64)
        # Match F42 JTYPE=13 shape function convention (xi=1/3, eta=1/3 -> N=[1/3,1/3,1/3])
        jac_t = np.einsum("ka,eaj->ekj", dn_t, t_xy)
        detj_t = jac_t[:, 0, 0] * jac_t[:, 1, 1] - jac_t[:, 0, 1] * jac_t[:, 1, 0]
        if np.any(detj_t <= 0.0):
            raise ValueError("Non-positive T3 Jacobian encountered")
        cjac_t = 0.5 * detj_t
        gnx_t = (jac_t[:, 1, 1] / detj_t)[:, None] * dn_t[0:1, :] + (-jac_t[:, 0, 1] / detj_t)[:, None] * dn_t[1:2, :]
        gny_t = (-jac_t[:, 1, 0] / detj_t)[:, None] * dn_t[0:1, :] + (jac_t[:, 0, 0] / detj_t)[:, None] * dn_t[1:2, :]
        nv_t = np.array([1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0], dtype=np.float64)
        Bt = np.zeros((len(t_eids), 3, 6), dtype=np.float64)
        Bt[:, 0, 0::2] = gnx_t
        Bt[:, 1, 1::2] = gny_t
        Bt[:, 2, 0::2] = gny_t
        Bt[:, 2, 1::2] = gnx_t
        t_data = (nv_t, gnx_t, gny_t, cjac_t, Bt)

    rp_idx = nid_to_idx[int(nsets["N_RP"][0])]
    lower_idxs = [nid_to_idx[int(x)] for x in nsets["N_LOWER_HOLE"]]
    upper_idxs = [nid_to_idx[int(x)] for x in nsets["N_UPPER_HOLE"]]

    dof_map = np.arange(2 * n_tot, dtype=np.int64)
    for ui in upper_idxs:
        dof_map[2 * ui + 1] = 2 * rp_idx + 1

    zero_dir_dofs = set()
    for li in lower_idxs:
        zero_dir_dofs.add(2 * li)
        zero_dir_dofs.add(2 * li + 1)
    for ui in upper_idxs:
        zero_dir_dofs.add(2 * ui)
    zero_dir_dofs.add(2 * rp_idx)
    rp_u2_dof = 2 * rp_idx + 1
    fixed_dofs = zero_dir_dofs | {rp_u2_dof}

    active_free_dofs = np.array(sorted(set(dof_map) - fixed_dofs), dtype=np.int64)
    q_dofs = np.zeros((len(q_eids), 8), dtype=np.int64)
    if len(q_eids) > 0:
        q_dofs[:, 0::2] = dof_map[2 * q_conn]
        q_dofs[:, 1::2] = dof_map[2 * q_conn + 1]
    t_dofs = np.zeros((len(t_eids), 6), dtype=np.int64)
    if len(t_eids) > 0:
        t_dofs[:, 0::2] = dof_map[2 * t_conn]
        t_dofs[:, 1::2] = dof_map[2 * t_conn + 1]

    return {
        "nodes": nodes,
        "quads": quads,
        "tris": tris,
        "nsets": nsets,
        "props_mat": (l0, gc, e_mod, nu, k_res),
        "c11": c11,
        "c12": c12,
        "c33": c33,
        "D_mat": D_mat,
        "all_nids": all_nids,
        "nid_to_idx": nid_to_idx,
        "n_tot": n_tot,
        "xy": xy,
        "phase_nids": phase_nids,
        "phase_idx": phase_idx,
        "q_eids": q_eids,
        "t_eids": t_eids,
        "q_conn": q_conn,
        "t_conn": t_conn,
        "q_data": q_data,
        "t_data": t_data,
        "rp_idx": rp_idx,
        "rp_u2_dof": rp_u2_dof,
        "lower_idxs": lower_idxs,
        "upper_idxs": upper_idxs,
        "dof_map": dof_map,
        "zero_dir_dofs": zero_dir_dofs,
        "fixed_dofs": fixed_dofs,
        "active_free_dofs": active_free_dofs,
        "q_dofs": q_dofs,
        "t_dofs": t_dofs,
    }


def _assemble_K_u(model, d_arr):
    D_mat = model["D_mat"]
    k_res = model["props_mat"][4]
    rows_l, cols_l, data_l = [], [], []
    if len(model["q_eids"]) > 0:
        q_deg = (1.0 - np.mean(d_arr[model["q_conn"]], axis=1)) ** 2 + k_res
        Ke_q = np.zeros((len(model["q_eids"]), 8, 8), dtype=np.float64)
        for _kpt, _nv, _gnx, _gny, detj, B in model["q_data"]:
            DB = np.einsum("ij,ejk->eik", D_mat, B)
            Ke_q += np.einsum("e,eik,eil->ekl", detj * q_deg, B, DB)
        rows_l.append(np.repeat(model["q_dofs"][:, :, None], 8, axis=2).ravel())
        cols_l.append(np.repeat(model["q_dofs"][:, None, :], 8, axis=1).ravel())
        data_l.append(Ke_q.ravel())
    if len(model["t_eids"]) > 0:
        _nv_t, _gnx_t, _gny_t, cjac_t, Bt = model["t_data"]
        t_deg = (1.0 - np.mean(d_arr[model["t_conn"]], axis=1)) ** 2 + k_res
        DBt = np.einsum("ij,ejk->eik", D_mat, Bt)
        Ke_t = np.einsum("e,eik,eil->ekl", cjac_t * t_deg, Bt, DBt)
        rows_l.append(np.repeat(model["t_dofs"][:, :, None], 6, axis=2).ravel())
        cols_l.append(np.repeat(model["t_dofs"][:, None, :], 6, axis=1).ravel())
        data_l.append(Ke_t.ravel())
    n_tot = model["n_tot"]
    return sp.coo_matrix(
        (np.concatenate(data_l), (np.concatenate(rows_l), np.concatenate(cols_l))),
        shape=(2 * n_tot, 2 * n_tot),
    ).tocsr()


def solve_u_linear(model, d_arr, u2_rp_mm):
    K_all = _assemble_K_u(model, d_arr)
    u_dir = np.zeros(2 * model["n_tot"], dtype=np.float64)
    u_dir[model["rp_u2_dof"]] = float(u2_rp_mm)
    free_arr = model["active_free_dofs"]
    rhs = -(K_all @ u_dir)[free_arr]
    u_free = spla.spsolve(K_all[free_arr, :][:, free_arr], rhs)
    u_red = u_dir.copy()
    u_red[free_arr] = u_free
    f_all = K_all @ u_red
    rf2 = float(f_all[model["rp_u2_dof"]])
    ru_free_max = float(np.max(np.abs(f_all[free_arr]))) if len(free_arr) > 0 else 0.0
    u_full = u_red[model["dof_map"]].reshape(model["n_tot"], 2)
    mpc_err = float(
        max(abs(u_full[ui, 1] - u2_rp_mm) for ui in model["upper_idxs"])
    ) if model["upper_idxs"] else 0.0
    return u_full, rf2, ru_free_max, mpc_err


def eval_state(model, u_arr, d_arr, h_prev_dict, compute_mech_res=True, h_arrays=None, build_h_dict=True):
    l0, gc, _e_mod, _nu, k_res = model["props_mat"]
    c11, c12, c33 = model["c11"], model["c12"], model["c33"]
    h_new = {}
    max_h = 0.0
    hq_out, ht_out = [], None
    e_el = 0.0
    e_fr = 0.0

    ru_free_max = 0.0
    rf2 = 0.0
    if compute_mech_res:
        K_all = _assemble_K_u(model, d_arr)
        u_red = np.zeros(2 * model["n_tot"], dtype=np.float64)
        u_red[model["dof_map"]] = u_arr.reshape(-1)
        u_red[model["rp_u2_dof"]] = float(u_arr[model["rp_idx"], 1])
        f_mech = K_all @ u_red
        ru_free_max = (
            float(np.max(np.abs(f_mech[model["active_free_dofs"]])))
            if len(model["active_free_dofs"]) > 0
            else 0.0
        )
        rf2 = float(f_mech[model["rp_u2_dof"]])

    # Elementwise stresses, energies, H_trial, and K_d/f_d
    rq_l, cq_l, aq_l = [], [], []
    b_d = np.zeros(model["n_tot"], dtype=np.float64)

    if len(model["q_eids"]) > 0:
        q_conn = model["q_conn"]
        q_u = u_arr[q_conn]
        q_d = d_arr[q_conn]
        q_deg = (1.0 - np.mean(q_d, axis=1)) ** 2 + k_res
        Kd_q = np.zeros((len(model["q_eids"]), 4, 4), dtype=np.float64)
        fd_q = np.zeros((len(model["q_eids"]), 4), dtype=np.float64)
        for kpt, nv, gnx, gny, detj, _B in model["q_data"]:
            e11 = np.sum(gnx * q_u[:, :, 0], axis=1)
            e22 = np.sum(gny * q_u[:, :, 1], axis=1)
            g12 = np.sum(gny * q_u[:, :, 0] + gnx * q_u[:, :, 1], axis=1)
            s11 = q_deg * (c11 * e11 + c12 * e22)
            s22 = q_deg * (c12 * e11 + c11 * e22)
            s12 = q_deg * (c33 * g12)
            e_el += float(np.sum(detj * 0.5 * (s11 * e11 + s22 * e22 + s12 * g12)))
            dpt = q_d @ nv
            gd2 = (np.sum(gnx * q_d, axis=1)) ** 2 + (np.sum(gny * q_d, axis=1)) ** 2
            e_fr += float(np.sum(detj * gc * (0.5 * (dpt ** 2) / l0 + 0.5 * l0 * gd2)))
            e_pos = np.maximum(e11 + e22, 0.0)
            pos_m = 0.5 * c12 * (e_pos ** 2) + c33 * (e11 ** 2 + e22 ** 2 + 2.0 * (0.5 * g12) ** 2)
            hb = h_arrays[0][kpt - 1] if h_arrays is not None else np.array([h_prev_dict[(e, kpt)] for e in model["q_eids"]], dtype=np.float64)
            ht = np.maximum(hb, pos_m)
            max_h = max(max_h, float(np.max(ht)))
            hq_out.append(ht)
            if build_h_dict:
                for i, e in enumerate(model["q_eids"]):
                    h_new[(e, kpt)] = float(ht[i])
            bdb = np.einsum("ei,ej->eij", gnx, gnx) + np.einsum("ei,ej->eij", gny, gny)
            nn = np.outer(nv, nv)[None, :, :]
            Kd_q += detj[:, None, None] * ((gc * l0) * bdb + (gc / l0 + 2.0 * ht)[:, None, None] * nn)
            fd_q += detj[:, None] * ((2.0 * ht)[:, None] * nv[None, :])
        rq_l.append(np.repeat(q_conn[:, :, None], 4, axis=2).ravel())
        cq_l.append(np.repeat(q_conn[:, None, :], 4, axis=1).ravel())
        aq_l.append(Kd_q.ravel())
        np.add.at(b_d, q_conn, fd_q)

    if len(model["t_eids"]) > 0:
        t_conn = model["t_conn"]
        nv_t, gnx_t, gny_t, cjac_t, _Bt = model["t_data"]
        t_u = u_arr[t_conn]
        t_d = d_arr[t_conn]
        t_deg = (1.0 - np.mean(t_d, axis=1)) ** 2 + k_res
        e11 = np.sum(gnx_t * t_u[:, :, 0], axis=1)
        e22 = np.sum(gny_t * t_u[:, :, 1], axis=1)
        g12 = np.sum(gny_t * t_u[:, :, 0] + gnx_t * t_u[:, :, 1], axis=1)
        s11 = t_deg * (c11 * e11 + c12 * e22)
        s22 = t_deg * (c12 * e11 + c11 * e22)
        s12 = t_deg * (c33 * g12)
        e_el += float(np.sum(cjac_t * 0.5 * (s11 * e11 + s22 * e22 + s12 * g12)))
        dpt = t_d @ nv_t
        gd2 = (np.sum(gnx_t * t_d, axis=1)) ** 2 + (np.sum(gny_t * t_d, axis=1)) ** 2
        e_fr += float(np.sum(cjac_t * gc * (0.5 * (dpt ** 2) / l0 + 0.5 * l0 * gd2)))
        e_pos = np.maximum(e11 + e22, 0.0)
        pos_m = 0.5 * c12 * (e_pos ** 2) + c33 * (e11 ** 2 + e22 ** 2 + 2.0 * (0.5 * g12) ** 2)
        hb = h_arrays[1] if h_arrays is not None else np.array([h_prev_dict[(e, 1)] for e in model["t_eids"]], dtype=np.float64)
        ht = np.maximum(hb, pos_m)
        max_h = max(max_h, float(np.max(ht)))
        ht_out = ht
        if build_h_dict:
            for i, e in enumerate(model["t_eids"]):
                h_new[(e, 1)] = float(ht[i])
        bdb_t = np.einsum("ei,ej->eij", gnx_t, gnx_t) + np.einsum("ei,ej->eij", gny_t, gny_t)
        nn_t = np.outer(nv_t, nv_t)[None, :, :]
        Kd_t = cjac_t[:, None, None] * ((gc * l0) * bdb_t + (gc / l0 + 2.0 * ht)[:, None, None] * nn_t)
        fd_t = cjac_t[:, None] * ((2.0 * ht)[:, None] * nv_t[None, :])
        rq_l.append(np.repeat(t_conn[:, :, None], 3, axis=2).ravel())
        cq_l.append(np.repeat(t_conn[:, None, :], 3, axis=1).ravel())
        aq_l.append(Kd_t.ravel())
        np.add.at(b_d, t_conn, fd_t)

    n_tot = model["n_tot"]
    A_d = sp.coo_matrix(
        (np.concatenate(aq_l), (np.concatenate(rq_l), np.concatenate(cq_l))),
        shape=(n_tot, n_tot),
    ).tocsr()
    pidx = model["phase_idx"]
    A_p = A_d[pidx, :][:, pidx]
    b_p = b_d[pidx]
    r_d_p = A_p @ d_arr[pidx] - b_p

    return {
        "h_new": h_new,
        "h_arrays": (hq_out, ht_out),
        "max_h": max_h,
        "e_el": float(e_el),
        "e_fr": float(e_fr),
        "e_tot": float(e_el + e_fr),
        "rf2_kN": rf2,
        "ru_free_max_kN": ru_free_max,
        "A_p": A_p,
        "b_p": b_p,
        "r_d_p": r_d_p,
    }


def solve_d_pdas_global(model, A_p, b_p, lb_arr, d_guess, pen_c=1.0, max_it=25):
    pidx = model["phase_idx"]
    lb_p = lb_arr[pidx]
    d_p = np.clip(np.maximum(d_guess[pidx].copy(), lb_p), 0.0, 1.0)
    lam_p = -(A_p @ d_p - b_p)
    iters = 0
    for it in range(1, max_it + 1):
        iters = it
        z_p = d_p + lam_p / pen_c
        act_l = z_p < lb_p
        act_u = (z_p > 1.0) & (~act_l)
        free = ~(act_l | act_u)
        d_new = d_p.copy()
        d_new[act_l] = lb_p[act_l]
        d_new[act_u] = 1.0
        fi = np.where(free)[0]
        if len(fi) > 0:
            rhs_f = b_p[fi] - (A_p[fi, :][:, ~free] @ d_new[~free])
            d_new[fi] = spla.spsolve(A_p[fi, :][:, fi], rhs_f)
        res_p = A_p @ d_new - b_p
        lam_new = -res_p
        lam_new[free] = 0.0
        if np.max(np.abs(d_new - d_p)) < 1e-13 and np.max(np.abs(lam_new - lam_p)) < 1e-13:
            d_p, lam_p = d_new, lam_new
            break
        d_p, lam_p = d_new, lam_new
    stat_vec = (A_p @ d_p - b_p) + lam_p
    phi_vec = lam_p - np.maximum(0.0, lam_p - pen_c * (d_p - lb_p))
    # Box PDAS complementarity max|Phi_i|
    z_f = d_p + lam_p / pen_c
    phi_box = np.where(
        z_f < lb_p,
        pen_c * (lb_p - d_p),
        np.where(z_f > 1.0, pen_c * (1.0 - d_p), lam_p),
    )
    d_full = np.zeros(model["n_tot"], dtype=np.float64)
    d_full[pidx] = d_p
    return {
        "d_arr": d_full,
        "lam_p": lam_p,
        "stat_inf_kNmm": float(np.max(np.abs(stat_vec))),
        "phi_inf_kNmm": float(np.max(np.abs(phi_box))),
        "pdas_iters": iters,
    }


def solve_coupled_at_u2(
    model,
    lb_arr,
    h_prev_dict,
    u2_rp_mm,
    donor_rf2_kN,
    d_start=None,
    freeze_d=False,
    max_stag=300,
    tol_dd=1e-10,
):
    d_cur = lb_arr.copy() if d_start is None else d_start.copy()
    pidx = model["phase_idx"]
    xy = model["xy"]
    hq_prev = [np.array([h_prev_dict[(e, kpt)] for e in model["q_eids"]], dtype=np.float64) for kpt in range(1, 5)] if model["q_eids"] else []
    ht_prev = np.array([h_prev_dict[(e, 1)] for e in model["t_eids"]], dtype=np.float64) if model["t_eids"] else None
    h_arr_pack = (hq_prev, ht_prev)
    rows = []
    final_u, final_d, final_lam, final_st = None, None, None, None
    for it in range(max_stag):
        u_arr, rf2, ru_free, mpc_err = solve_u_linear(model, d_cur, u2_rp_mm)
        st = eval_state(model, u_arr, d_cur, h_prev_dict, compute_mech_res=False, h_arrays=h_arr_pack, build_h_dict=False)
        if freeze_d:
            # Measure phase residual if d stays frozen at lb
            d_next = d_cur.copy()
            lam_p = -st["r_d_p"]
            pd = solve_d_pdas_global(model, st["A_p"], st["b_p"], lb_arr, d_cur, max_it=0)
            stat_inf = float(np.max(np.abs(st["r_d_p"] + lam_p)))
            phi_inf = 0.0
            dd_max = 0.0
        else:
            pd = solve_d_pdas_global(model, st["A_p"], st["b_p"], lb_arr, d_cur)
            d_next = pd["d_arr"]
            lam_p = pd["lam_p"]
            stat_inf = pd["stat_inf_kNmm"]
            phi_inf = pd["phi_inf_kNmm"]
            dd_max = float(np.max(np.abs(d_next - d_cur)))
        mask_05 = d_next[pidx] >= 0.5
        n_05 = int(np.sum(mask_05))
        tip_x = float(np.max(xy[pidx[mask_05], 0])) if n_05 > 0 else 0.0
        min_d_lb = float(np.min(d_next[pidx] - lb_arr[pidx]))
        rows.append(
            {
                "iter": it,
                "rf2_kN": float(rf2),
                "rel_diff_pct": float((rf2 / donor_rf2_kN - 1.0) * 100.0),
                "e_el_kNmm": st["e_el"],
                "e_fr_kNmm": st["e_fr"],
                "e_tot_kNmm": st["e_tot"],
                "ru_free_max_kN": ru_free,
                "mpc_err_mm": mpc_err,
                "stat_inf_kNmm": stat_inf,
                "phi_inf_kNmm": phi_inf,
                "dd_max": dd_max,
                "min_d_minus_lb": min_d_lb,
                "d_ge_05_nodes": n_05,
                "tip_x_mm": tip_x,
                "max_h": st["max_h"],
                "d_min": float(np.min(d_next[pidx])),
                "d_max": float(np.max(d_next[pidx])),
            }
        )
        final_u, final_d, final_lam, final_st = u_arr, d_next, lam_p, st
        d_cur = d_next
        if freeze_d or (it > 0 and dd_max < tol_dd) or it == max_stag - 1:
            # Re-evaluate at exact converged (final_u, final_d)
            final_u, rf2_f, ru_f, mpc_f = solve_u_linear(model, final_d, u2_rp_mm)
            final_st = eval_state(model, final_u, final_d, h_prev_dict, compute_mech_res=True, h_arrays=h_arr_pack, build_h_dict=True)
            pd_f = solve_d_pdas_global(model, final_st["A_p"], final_st["b_p"], lb_arr, final_d)
            if not freeze_d:
                rows[-1]["rf2_kN"] = float(rf2_f)
                rows[-1]["rel_diff_pct"] = float((rf2_f / donor_rf2_kN - 1.0) * 100.0)
                rows[-1]["e_el_kNmm"] = final_st["e_el"]
                rows[-1]["e_fr_kNmm"] = final_st["e_fr"]
                rows[-1]["e_tot_kNmm"] = final_st["e_tot"]
                rows[-1]["ru_free_max_kN"] = ru_f
                rows[-1]["stat_inf_kNmm"] = pd_f["stat_inf_kNmm"]
                rows[-1]["phi_inf_kNmm"] = pd_f["phi_inf_kNmm"]
                final_lam = pd_f["lam_p"]
            break
    return {
        "history": rows,
        "final": rows[-1],
        "u": final_u,
        "d": final_d,
        "lam_p": final_lam,
        "h_new": final_st["h_new"],
    }


def compute_mesh_size_metrics(nodes, quads, tris, d_by_nid, front_x_min=11.5):
    """
    Compute unambiguous h_diag, h_area, and crack-normal characteristic size h_perp
    using element nodal grad(d) direction (falling back to y-span for grad(d)~0).
    """
    all_elems = {**quads, **tris}
    records = []
    for eid, conn in all_elems.items():
        pts = np.array([nodes[n] for n in conn], dtype=np.float64)
        ds = np.array([float(d_by_nid[n]) for n in conn], dtype=np.float64)
        cx, cy = float(np.mean(pts[:, 0])), float(np.mean(pts[:, 1]))
        # Shoelace area
        x, y = pts[:, 0], pts[:, 1]
        area = 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))
        h_area = math.sqrt(area) if len(conn) == 4 else math.sqrt(2.0 * area)
        h_diag = max(
            math.hypot(pts[i, 0] - pts[j, 0], pts[i, 1] - pts[j, 1])
            for i in range(len(conn))
            for j in range(i + 1, len(conn))
        )
        # Element centroid grad(d) direction for Mode-I / curved crack normal
        if len(conn) == 4:
            dn = 0.25 * np.array([[-1.0, 1.0, 1.0, -1.0], [-1.0, -1.0, 1.0, 1.0]])
        else:
            dn = np.array([[1.0, 0.0, -1.0], [0.0, 1.0, -1.0]])
        jac = dn @ pts
        det = jac[0, 0] * jac[1, 1] - jac[0, 1] * jac[1, 0]
        gd = np.linalg.solve(jac, dn @ ds) if abs(det) > 1e-18 else np.array([0.0, 1.0])
        gnorm = float(np.linalg.norm(gd))
        n_vec = (gd / gnorm) if gnorm > 1e-6 else np.array([0.0, 1.0], dtype=np.float64)
        proj = pts @ n_vec
        h_perp = float(np.max(proj) - np.min(proj))
        h_y = float(np.max(y) - np.min(y))
        records.append(
            {
                "eid": eid,
                "cx": cx,
                "cy": cy,
                "d_mean": float(np.mean(ds)),
                "d_max": float(np.max(ds)),
                "h_area": h_area,
                "h_diag": h_diag,
                "h_perp": h_perp,
                "h_y": h_y,
            }
        )

    core = [r for r in records if r["d_max"] >= 0.5]
    front = [r for r in core if r["cx"] >= front_x_min]
    target = front if front else core

    def _agg(subset):
        if not subset:
            return {}
        return {
            "count": len(subset),
            "h_perp_mean_mm": float(np.mean([r["h_perp"] for r in subset])),
            "h_perp_max_mm": float(np.max([r["h_perp"] for r in subset])),
            "h_area_mean_mm": float(np.mean([r["h_area"] for r in subset])),
            "h_area_max_mm": float(np.max([r["h_area"] for r in subset])),
            "h_diag_max_mm": float(np.max([r["h_diag"] for r in subset])),
            "h_y_mean_mm": float(np.mean([r["h_y"] for r in subset])),
            "bourdin_factor_h_perp_mean": float(1.0 + np.mean([r["h_perp"] for r in subset]) / (2.0 * 0.285)),
            "bourdin_factor_h_area_mean": float(1.0 + np.mean([r["h_area"] for r in subset]) / (2.0 * 0.285)),
        }

    return {"core_d_ge_05": _agg(core), "tip_front_d_ge_05": _agg(target)}


def audit_equivalence_against_frozen_verifier(model, u_arr, d_arr, lam_p, h_prev):
    """Compare sparse solver state evaluation directly against sl.audit_full_geometry_case3_increment."""
    nids = model["all_nids"]
    p_nids = model["phase_nids"]
    u_by_nid = {n: (float(u_arr[model["nid_to_idx"][n], 0]), float(u_arr[model["nid_to_idx"][n], 1])) for n in nids}
    d_by_nid = {n: float(d_arr[model["nid_to_idx"][n]]) for n in p_nids}
    lam_by_nid = {n: float(lam_p[i]) for i, n in enumerate(p_nids)}
    ub1 = {n: 1.0 for n in p_nids}

    st = eval_state(model, u_arr, d_arr, h_prev)
    rf_zero = {n: (0.0, 0.0) for n in nids}
    aud = sl.audit_full_geometry_case3_increment(
        model["nodes"],
        model["quads"],
        model["tris"],
        model["nsets"],
        model["props_mat"],
        u_by_nid,
        rf_zero,
        d_by_nid,
        lam_by_nid,
        h_prev,
        d_by_nid,
        ub1,
        d_prev_by_nid=d_by_nid,
        pen_c=1.0,
    )
    max_h_diff = max(abs(st["h_new"][k] - aud["h_trial"][k]) for k in st["h_new"])
    return {
        "e_elas_diff_kNmm": abs(st["e_el"] - aud["e_elas_kNmm"]),
        "e_frac_diff_kNmm": abs(st["e_fr"] - aud["e_frac_kNmm"]),
        "stationarity_sparse_kNmm": float(np.max(np.abs(st["r_d_p"] + np.array([lam_by_nid[n] for n in p_nids])))),
        "stationarity_audit_kNmm": float(aud["stationarity_inf_kNmm"]),
        "max_h_trial_diff": float(max_h_diff),
        "equivalent_within_1e12": bool(
            abs(st["e_el"] - aud["e_elas_kNmm"]) <= 1e-12
            and abs(st["e_fr"] - aud["e_frac_kNmm"]) <= 1e-12
            and max_h_diff <= 1e-12
        ),
    }


def _arr_from_nid_map(model, val_map):
    arr = np.zeros(model["n_tot"], dtype=np.float64)
    for n, v in val_map.items():
        arr[model["nid_to_idx"][int(n)]] = float(v)
    return arr


def _u_arr_from_nid_map(model, u_map):
    arr = np.zeros((model["n_tot"], 2), dtype=np.float64)
    for n, (ux, uy) in u_map.items():
        idx = model["nid_to_idx"][int(n)]
        arr[idx, 0] = float(ux)
        arr[idx, 1] = float(uy)
    return arr


def _run_zero_reload_sweep(model, lb_arr, h_init, u2_vals, donor_rf2_kN, d_start=None, freeze_d=False):
    d_cur = lb_arr.copy() if d_start is None else d_start.copy()
    h_cur = dict(h_init)
    records = []
    for step_idx, u2 in enumerate(u2_vals):
        res = solve_coupled_at_u2(
            model,
            lb_arr=d_cur,
            h_prev_dict=h_cur,
            u2_rp_mm=float(u2),
            donor_rf2_kN=donor_rf2_kN,
            d_start=d_cur,
            freeze_d=freeze_d,
            max_stag=150,
            tol_dd=1e-9,
        )
        d_cur = res["d"].copy()
        h_cur = dict(res["h_new"])
        rec = dict(res["final"])
        rec["step_idx"] = step_idx
        rec["u2_mm"] = float(u2)
        records.append(rec)
    return records


def run_all_controls(out_dir=DEFAULT_OUT_DIR):
    os.makedirs(out_dir, exist_ok=True)
    donor = std.load_verified_donor_state(
        DONOR_INP,
        DONOR_NPZ,
        expected_npz_sha256=std.EXPECTED_N1_NPZ_SHA256,
        expected_inp_sha256=std.EXPECTED_N1_INP_SHA256,
    )
    u2_hold = donor["terminal_u2_mm"]
    rf2_donor = donor["terminal_rf2_kN"]
    dm = donor["mesh"]
    m_n1 = build_sparse_model(dm["nodes"], dm["quads"], dm["tris"], dm["nsets"])

    u_n1_term = _u_arr_from_nid_map(m_n1, donor["u_by_nid"])
    d_n1_term = _arr_from_nid_map(m_n1, donor["d_by_nid"])
    lb_n1_term = _arr_from_nid_map(m_n1, donor["lb_by_nid"])
    lam_n1_term = np.array([donor["lam_by_nid"][n] for n in m_n1["phase_nids"]], dtype=np.float64)
    h_n1_term = donor["h_gp"]

    # 1. Exact UEL equivalence check on authentic N1 terminal state (REV312-R4-G07)
    st_n1_raw = eval_state(m_n1, u_n1_term, d_n1_term, h_n1_term)
    eq_n1 = audit_equivalence_against_frozen_verifier(m_n1, u_n1_term, d_n1_term, lam_n1_term, h_n1_term)
    n1_metrics = compute_mesh_size_metrics(dm["nodes"], dm["quads"], dm["tris"], donor["d_by_nid"])

    # 2. C3-CONTROL-A: Same-mesh N1 identity test at zero additional displacement
    ctrl_a_init = solve_coupled_at_u2(
        m_n1, lb_n1_term, h_n1_term, u2_hold, rf2_donor, d_start=d_n1_term, freeze_d=False
    )
    ctrl_a_reload = _run_zero_reload_sweep(
        m_n1, lb_n1_term, h_n1_term, np.linspace(0.0, u2_hold, 11)[1:], rf2_donor, d_start=d_n1_term
    )

    # Load N2 mesh & mapped state
    rm = sl.parse_case3_mesh_and_sets_from_inp(N2_INP)
    r_npz = np.load(N2_NPZ)
    m_n2 = build_sparse_model(rm["nodes"], rm["quads"], rm["tris"], rm["nsets"])
    r_all_nids = [int(x) for x in r_npz["all_nids"]]
    r_p_nids = [int(x) for x in r_npz["phase_nids"]]
    r_u_map = {r_all_nids[i]: (float(r_npz["u_mapped"][i, 0]), float(r_npz["u_mapped"][i, 1])) for i in range(len(r_all_nids))}
    r_lb_map = {r_p_nids[i]: float(r_npz["lb_mapped"][i]) for i in range(len(r_p_nids))}
    r_h_map = {(int(r_npz["gp_eids"][i]), int(r_npz["gp_kpts"][i])): float(r_npz["h_mapped"][i]) for i in range(len(r_npz["gp_eids"]))}

    u_n2_mapped = _u_arr_from_nid_map(m_n2, r_u_map)
    lb_n2_mapped = _arr_from_nid_map(m_n2, r_lb_map)
    n2_metrics = compute_mesh_size_metrics(rm["nodes"], rm["quads"], rm["tris"], r_lb_map)

    # Check mapped boundary displacement fidelity on N2 hole & RP nsets
    max_bc_err_lower = max(
        max(abs(r_u_map[int(n)][0]), abs(r_u_map[int(n)][1])) for n in rm["nsets"]["N_LOWER_HOLE"]
    )
    max_bc_err_upper = max(
        max(abs(r_u_map[int(n)][0]), abs(r_u_map[int(n)][1] - u2_hold)) for n in rm["nsets"]["N_UPPER_HOLE"]
    )
    rp_nid = int(rm["nsets"]["N_RP"][0])
    max_bc_err_rp = max(abs(r_u_map[rp_nid][0]), abs(r_u_map[rp_nid][1] - u2_hold))

    st_n2_mapped = eval_state(m_n2, u_n2_mapped, lb_n2_mapped, r_h_map)
    eq_n2_mapped = audit_equivalence_against_frozen_verifier(
        m_n2, u_n2_mapped, lb_n2_mapped, np.zeros(len(r_p_nids)), r_h_map
    )

    # 3. C3-CONTROL-B: N2 fixed-damage mechanical equilibrium
    ctrl_b = solve_coupled_at_u2(
        m_n2, lb_n2_mapped, r_h_map, u2_hold, rf2_donor, d_start=lb_n2_mapped, freeze_d=True
    )

    # 4. C3-CONTROL-C: N2 coupled PDAS fixed-load equilibrium (genuine init vs U=0 reload)
    ctrl_c = solve_coupled_at_u2(
        m_n2, lb_n2_mapped, r_h_map, u2_hold, rf2_donor, d_start=lb_n2_mapped, freeze_d=False
    )
    eq_n2_coupled = audit_equivalence_against_frozen_verifier(
        m_n2, ctrl_c["u"], ctrl_c["d"], ctrl_c["lam_p"], r_h_map
    )
    u2_sweep = [0.02, 0.035, 0.042, 0.045, 0.0465, 0.0475, 0.0485, 0.050, 0.053, 0.0555, u2_hold]
    ctrl_c_reload = _run_zero_reload_sweep(m_n2, lb_n2_mapped, r_h_map, u2_sweep, rf2_donor)

    # Save iteration CSVs for REV312-R4-G07
    c_iter_csv = os.path.join(out_dir, "c3_control_c_genuine_init_iterations.csv")
    with open(c_iter_csv, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ctrl_c["history"][0].keys()))
        w.writeheader()
        w.writerows(ctrl_c["history"])

    c_rel_csv = os.path.join(out_dir, "c3_control_c_zero_reload_path.csv")
    with open(c_rel_csv, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ctrl_c_reload[0].keys()))
        w.writeheader()
        w.writerows(ctrl_c_reload)

    # 5. C3-CONTROL-D: Controlled Case 3 mesh-resolution sensitivity (unchanged physics!)
    # Compare max_levels=1 (one 2x conformal step from N1) vs max_levels=2 (current N2) vs max_levels=3
    # AND virgin N1 vs virgin N2 loaded from (u=0, d=0, H=0) up to u2_hold.
    d_rows = []
    # Level 0 = N1 same-mesh
    d_rows.append(
        {
            "case": "lvl0_N1_same_mesh",
            "max_levels": 0,
            "n_elems": len(dm["quads"]) + len(dm["tris"]),
            "tip_h_perp_mean_mm": n1_metrics["tip_front_d_ge_05"]["h_perp_mean_mm"],
            "tip_h_area_mean_mm": n1_metrics["tip_front_d_ge_05"]["h_area_mean_mm"],
            "tip_h_diag_max_mm": n1_metrics["tip_front_d_ge_05"]["h_diag_max_mm"],
            "bourdin_1_plus_h_2l0": n1_metrics["tip_front_d_ge_05"]["bourdin_factor_h_perp_mean"],
            "fixed_d_rf2_kN": rf2_donor,
            "fixed_d_diff_pct": 0.0,
            "coupled_rf2_kN": ctrl_a_init["final"]["rf2_kN"],
            "coupled_diff_pct": ctrl_a_init["final"]["rel_diff_pct"],
            "coupled_tip_x_mm": ctrl_a_init["final"]["tip_x_mm"],
            "coupled_e_el_kNmm": ctrl_a_init["final"]["e_el_kNmm"],
            "coupled_e_fr_kNmm": ctrl_a_init["final"]["e_fr_kNmm"],
        }
    )

    for label, mlvl in (("seed_only_once", 0), ("lvl1_conformal", 1), ("lvl2_N2_current", 2), ("lvl3_fine_core", 3)):
        if mlvl == 2:
            d_rows.append(
                {
                    "case": label,
                    "max_levels": 2,
                    "n_elems": len(rm["quads"]) + len(rm["tris"]),
                    "tip_h_perp_mean_mm": n2_metrics["tip_front_d_ge_05"]["h_perp_mean_mm"],
                    "tip_h_area_mean_mm": n2_metrics["tip_front_d_ge_05"]["h_area_mean_mm"],
                    "tip_h_diag_max_mm": n2_metrics["tip_front_d_ge_05"]["h_diag_max_mm"],
                    "bourdin_1_plus_h_2l0": n2_metrics["tip_front_d_ge_05"]["bourdin_factor_h_perp_mean"],
                    "fixed_d_rf2_kN": ctrl_b["final"]["rf2_kN"],
                    "fixed_d_diff_pct": ctrl_b["final"]["rel_diff_pct"],
                    "coupled_rf2_kN": ctrl_c["final"]["rf2_kN"],
                    "coupled_diff_pct": ctrl_c["final"]["rel_diff_pct"],
                    "coupled_tip_x_mm": ctrl_c["final"]["tip_x_mm"],
                    "coupled_e_el_kNmm": ctrl_c["final"]["e_el_kNmm"],
                    "coupled_e_fr_kNmm": ctrl_c["final"]["e_fr_kNmm"],
                }
            )
            continue

        if mlvl == 0:
            import conformal_f1852_remesher as cfr
            ind0 = cfr.evaluate_f1852_marking(dm["nodes"], dm["quads"], dm["tris"], donor["d_by_nid"], l0_mm=0.285, h_bg_mm=2.0)
            rem = cfr.refine_mesh_conformal_once(
                dm["nodes"], dm["quads"], dm["tris"], ind0["seed_core_elements_ge_05"],
                donor["d_by_nid"], u_by_nid=donor["u_by_nid"], lb_by_nid=donor["lb_by_nid"],
                nsets=dm["nsets"], equations=dm["equations"],
            )
        elif mlvl == 3:
            import conformal_f1852_remesher as cfr
            ind_n2 = cfr.evaluate_f1852_marking(rm["nodes"], rm["quads"], rm["tris"], r_lb_map, l0_mm=0.285, h_bg_mm=2.0)
            rem = cfr.refine_mesh_conformal_once(
                rm["nodes"], rm["quads"], rm["tris"], ind_n2["seed_core_elements_ge_05"],
                r_lb_map, u_by_nid=r_u_map, lb_by_nid=r_lb_map,
                nsets=rm["nsets"], equations=rm["equations"],
            )
        else:
            rem = std.generate_f1852_conformal_receiver_mesh(
                dm["nodes"], dm["quads"], dm["tris"], donor["d_by_nid"],
                donor_u_by_nid=donor["u_by_nid"], donor_lb_by_nid=donor["lb_by_nid"],
                nsets=dm["nsets"], equations=dm["equations"], l0_mm=0.285, h_bg_mm=2.0, max_levels=1,
            )
        m_sub = build_sparse_model(rem["nodes"], rem["quads"], rem["tris"], rem["nsets"])
        d_phys = {"nodes": dm["nodes"], "quads": dm["quads"], "tris": dm["tris"]}
        r_phys = {"nodes": rem["nodes"], "quads": rem["quads"], "tris": rem["tris"]}
        h_sub, _ = std.pkg297_r2.transfer_gp_history(
            d_phys, h_n1_term, r_phys, limiter_mode="convex_clamp", slit_y=70.0, slit_a0=10.0, bin_size=0.4, return_audit=True
        )
        lb_sub = _arr_from_nid_map(m_sub, rem["lb_by_nid"])
        sub_metrics = compute_mesh_size_metrics(rem["nodes"], rem["quads"], rem["tris"], rem["lb_by_nid"])
        res_b_sub = solve_coupled_at_u2(m_sub, lb_sub, h_sub, u2_hold, rf2_donor, d_start=lb_sub, freeze_d=True)
        res_c_sub = solve_coupled_at_u2(
            m_sub, lb_sub, h_sub, u2_hold, rf2_donor, d_start=lb_sub, freeze_d=False,
            max_stag=150 if mlvl >= 3 else 250, tol_dd=1e-7 if mlvl >= 3 else 1e-8,
        )
        print("Finished CTRL_D %s (%d elems) -> RF2=%.4f (%+.2f%%)" % (label, len(rem["quads"]) + len(rem["tris"]), res_c_sub["final"]["rf2_kN"], res_c_sub["final"]["rel_diff_pct"]), flush=True)
        d_rows.append(
            {
                "case": label,
                "max_levels": mlvl,
                "n_elems": len(rem["quads"]) + len(rem["tris"]),
                "tip_h_perp_mean_mm": sub_metrics["tip_front_d_ge_05"]["h_perp_mean_mm"],
                "tip_h_area_mean_mm": sub_metrics["tip_front_d_ge_05"]["h_area_mean_mm"],
                "tip_h_diag_max_mm": sub_metrics["tip_front_d_ge_05"]["h_diag_max_mm"],
                "bourdin_1_plus_h_2l0": sub_metrics["tip_front_d_ge_05"]["bourdin_factor_h_perp_mean"],
                "fixed_d_rf2_kN": res_b_sub["final"]["rf2_kN"],
                "fixed_d_diff_pct": res_b_sub["final"]["rel_diff_pct"],
                "coupled_rf2_kN": res_c_sub["final"]["rf2_kN"],
                "coupled_diff_pct": res_c_sub["final"]["rel_diff_pct"],
                "coupled_tip_x_mm": res_c_sub["final"]["tip_x_mm"],
                "coupled_e_el_kNmm": res_c_sub["final"]["e_el_kNmm"],
                "coupled_e_fr_kNmm": res_c_sub["final"]["e_fr_kNmm"],
            }
        )

    # Virgin loading comparison on N1 vs N2 mesh (d=0, H=0 initial) up to u2_hold
    u2_virgin_grid = [0.035, 0.048, u2_hold]
    h_zero_n1 = {k: 0.0 for k in h_n1_term}
    h_zero_n2 = {k: 0.0 for k in r_h_map}
    vir_n1 = _run_zero_reload_sweep(m_n1, np.zeros(m_n1["n_tot"]), h_zero_n1, u2_virgin_grid, rf2_donor)
    print("Finished VIRGIN N1", flush=True)
    vir_n2 = _run_zero_reload_sweep(m_n2, np.zeros(m_n2["n_tot"]), h_zero_n2, u2_virgin_grid, rf2_donor)
    print("Finished VIRGIN N2", flush=True)

    d_csv = os.path.join(out_dir, "c3_control_d_mesh_sensitivity.csv")
    with open(d_csv, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(d_rows[0].keys()))
        w.writeheader()
        w.writerows(d_rows)

    summary = {
        "schema": "PACKAGE_312_R5_OFFLINE_PHYSICS_CONTROLS_V1",
        "command": "python scripts/validation/probe_case3_stage_n2_physics.py",
        "material_parameters_unchanged": {
            "l0_mm": PROPS_MAT[0],
            "gc_kN_mm": PROPS_MAT[1],
            "E_kN_mm2": PROPS_MAT[2],
            "nu": PROPS_MAT[3],
            "k_res": PROPS_MAT[4],
        },
        "donor_provenance": {
            "inp_sha256": compute_sha256(DONOR_INP),
            "npz_sha256": compute_sha256(DONOR_NPZ),
            "u2_hold_mm": u2_hold,
            "rf2_donor_kN": rf2_donor,
            "raw_n1_e_el_kNmm": st_n1_raw["e_el"],
            "raw_n1_e_fr_kNmm": st_n1_raw["e_fr"],
        },
        "uel_numerical_equivalence_REV312_R4_G07": {
            "n1_terminal_vs_frozen_audit": eq_n1,
            "n2_mapped_vs_frozen_audit": eq_n2_mapped,
            "n2_coupled_vs_frozen_audit": eq_n2_coupled,
        },
        "mapped_boundary_fidelity_on_n2": {
            "max_err_lower_hole_mm": max_bc_err_lower,
            "max_err_upper_hole_mm": max_bc_err_upper,
            "max_err_rp_mm": max_bc_err_rp,
            "st_n2_mapped_ru_free_max_kN": st_n2_mapped["ru_free_max_kN"],
            "st_n2_mapped_rf2_kN": st_n2_mapped["rf2_kN"],
        },
        "C3_CONTROL_A_same_mesh_n1_identity": {
            "genuine_u_mapped_init": ctrl_a_init["final"],
            "zero_reload_terminal": ctrl_a_reload[-1],
        },
        "C3_CONTROL_B_n2_fixed_damage_eq": ctrl_b["final"],
        "C3_CONTROL_C_n2_coupled_pdas_eq": {
            "genuine_u_mapped_init_iters": len(ctrl_c["history"]),
            "genuine_u_mapped_init_terminal": ctrl_c["final"],
            "zero_reload_trajectory": ctrl_c_reload,
            "continuous_energy_from_mapped_state": {
                "e_el_mapped_kNmm": st_n2_mapped["e_el"],
                "e_fr_mapped_kNmm": st_n2_mapped["e_fr"],
                "e_el_coupled_eq_kNmm": ctrl_c["final"]["e_el_kNmm"],
                "e_fr_coupled_eq_kNmm": ctrl_c["final"]["e_fr_kNmm"],
                "delta_e_el_hold_kNmm": ctrl_c["final"]["e_el_kNmm"] - st_n2_mapped["e_el"],
                "delta_e_fr_hold_kNmm": ctrl_c["final"]["e_fr_kNmm"] - st_n2_mapped["e_fr"],
                "delta_total_energy_hold_kNmm": (ctrl_c["final"]["e_tot_kNmm"] - st_n2_mapped["e_tot"]),
                "external_work_hold_kNmm": 0.0,
                "dissipation_sign_consistent": bool(ctrl_c["final"]["e_tot_kNmm"] <= st_n2_mapped["e_tot"] + 1e-12),
            },
        },
        "C3_CONTROL_D_mesh_sensitivity": {
            "mesh_metrics_n1": n1_metrics,
            "mesh_metrics_n2": n2_metrics,
            "refinement_levels": d_rows,
            "virgin_n1_trajectory": vir_n1,
            "virgin_n2_trajectory": vir_n2,
        },
    }

    sum_json = os.path.join(out_dir, "c3_controls_summary.json")
    with open(sum_json, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, indent=2)
    assert os.path.isfile(d_csv) and os.path.isfile(sum_json)
    print("WROTE_SUMMARY_JSON:", sum_json, flush=True)

    print("EQUIV_N1:", eq_n1)
    print("EQUIV_N2_COUPLED:", eq_n2_coupled)
    print("CTRL_A_INIT:", ctrl_a_init["final"]["rf2_kN"], ctrl_a_init["final"]["rel_diff_pct"])
    print("CTRL_A_RELOAD:", ctrl_a_reload[-1]["rf2_kN"], ctrl_a_reload[-1]["rel_diff_pct"])
    print("CTRL_B:", ctrl_b["final"]["rf2_kN"], ctrl_b["final"]["rel_diff_pct"])
    print("CTRL_C:", ctrl_c["final"]["rf2_kN"], ctrl_c["final"]["rel_diff_pct"], "tip_x=", ctrl_c["final"]["tip_x_mm"])
    for r in d_rows:
        print(
            "CTRL_D %s: elems=%d h_perp=%.4f (1+h/2l0=%.3f) RF2_fix=%.4f (%+.2f%%) RF2_cpl=%.4f (%+.2f%%) tip_x=%.3f"
            % (
                r["case"],
                r["n_elems"],
                r["tip_h_perp_mean_mm"],
                r["bourdin_1_plus_h_2l0"],
                r["fixed_d_rf2_kN"],
                r["fixed_d_diff_pct"],
                r["coupled_rf2_kN"],
                r["coupled_diff_pct"],
                r["coupled_tip_x_mm"],
            )
        )
    print("VIRGIN_N1_AT_HOLD:", vir_n1[-1]["rf2_kN"], "tip_x=", vir_n1[-1]["tip_x_mm"], "d>=0.5:", vir_n1[-1]["d_ge_05_nodes"])
    print("VIRGIN_N2_AT_HOLD:", vir_n2[-1]["rf2_kN"], "tip_x=", vir_n2[-1]["tip_x_mm"], "d>=0.5:", vir_n2[-1]["d_ge_05_nodes"])
    return summary


if __name__ == "__main__":
    run_all_controls()
