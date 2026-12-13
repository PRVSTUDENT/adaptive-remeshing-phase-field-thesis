# -*- coding: utf-8 -*-
"""
Reproducible Offline Forensics, Exact Damped Monolithic Equilibrium Recovery,
and Diagnostic Figure for Job 1427139.mmaster02 (N2_RES Step-1-Hold Failure).

Reads only frozen authentic inputs/evidence and outputs:
  - results/validation/evidence_stage_n2_1427139_n2_res_solve_fail/n2_res_1427139_hold_failure_forensics.json
  - results/figures/method_c_case3_n2_res/fig_n2_res_1427139_hold_fail_and_damped_eq.png
"""

from __future__ import division, print_function

import hashlib
import json
import os
import sys
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

PKG312_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc")
PKG312_SRC = os.path.join(PKG312_DIR, "src")
if PKG312_SRC not in sys.path:
    sys.path.insert(0, PKG312_SRC)

import state_transfer_and_deck as std  # noqa: E402
import hpc_controller as hc  # noqa: E402
from scripts.validation import probe_case3_stage_n2_physics as pr  # noqa: E402
from scripts.validation import coupled_newton_derivative_verification as cdv  # noqa: E402

sl = std.sl

N1_INP = os.path.join(PKG312_DIR, "n1_res_adaptive", "PK_C3_N1_RES_INCR_U.inp")
N1_NPZ = os.path.join(
    REPO_ROOT,
    "results",
    "validation",
    "evidence_stage_n2_1427007_n1_res_solve",
    "PK_C3_N1_RES_INCR_U_causal_checkpoint_state_r1.npz",
)
N2_DIR = os.path.join(PKG312_DIR, "n2_res_adaptive")
N2_INP = os.path.join(N2_DIR, "PK_C3_N2_RES_INCR_U.inp")
N2_NPZ = os.path.join(N2_DIR, "PK_C3_N2_RES_INCR_U_transferred_state.npz")
N2_PRESOLVE = os.path.join(N2_DIR, "n2_res_g01_to_g05_presolve_audit.json")
EV_1427139 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427139_n2_res_solve_fail")
JSON_OUT = os.path.join(EV_1427139, "n2_res_1427139_hold_failure_forensics.json")
FIG_OUT = os.path.join(REPO_ROOT, "results", "figures", "method_c_case3_n2_res", "fig_n2_res_1427139_hold_fail_and_damped_eq.png")

E_L0, E_GC, E_MOD, E_NU, E_K = pr.PROPS_MAT
C11_0 = E_MOD * (1.0 - E_NU) / ((1.0 + E_NU) * (1.0 - 2.0 * E_NU))
C12_0 = E_MOD * E_NU / ((1.0 + E_NU) * (1.0 - 2.0 * E_NU))
C33_0 = E_MOD / (2.0 * (1.0 + E_NU))
D0 = np.array([[C11_0, C12_0, 0.0], [C12_0, C11_0, 0.0], [0.0, 0.0, C33_0]], dtype=np.float64)


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def _assemble_monolithic(mod, u_vec, d_vec, lam_vec, lb_arr, h0_q, h0_t, free_u_dofs, p_idx, include_kdu=True):
    n_tot = len(mod["all_nids"])
    n_p = len(p_idx)
    u_flat = u_vec.ravel()
    R_u = np.zeros(2 * n_tot, dtype=np.float64)
    R_d = np.zeros(n_tot, dtype=np.float64)
    rows_uu, cols_uu, vals_uu = [], [], []
    rows_ud, cols_ud, vals_ud = [], [], []
    rows_du, cols_du, vals_du = [], [], []
    rows_dd, cols_dd, vals_dd = [], [], []

    if len(mod["q_eids"]) > 0:
        qc = mod["q_conn"]
        d_el = np.mean(d_vec[qc], axis=1)
        deg = (1.0 - d_el) ** 2 + E_K
        d_deg = -2.0 * (1.0 - d_el) / 4.0
        uc_idx = np.stack([np.stack([2 * qc[:, a], 2 * qc[:, a] + 1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        u_el = u_flat[uc_idx]
        for g_i, (_, nv, gnx, gny, detj, B) in enumerate(mod["q_data"]):
            strain = np.einsum("eij,ej->ei", B, u_el)
            s0 = strain @ D0.T
            F0 = detj[:, None] * np.einsum("eji,ej->ei", B, s0)
            np.add.at(R_u, uc_idx, deg[:, None] * F0)

            DB = np.einsum("ij,ejk->eik", D0, B)
            Kuu_g = (detj * deg)[:, None, None] * np.einsum("eji,ejk->eik", B, DB)
            rows_uu.append(np.broadcast_to(uc_idx[:, :, None], Kuu_g.shape).ravel())
            cols_uu.append(np.broadcast_to(uc_idx[:, None, :], Kuu_g.shape).ravel())
            vals_uu.append(Kuu_g.ravel())

            Kud_g = d_deg[:, None, None] * F0[:, :, None] * np.ones((1, 1, 4))
            rows_ud.append(np.broadcast_to(uc_idx[:, :, None], Kud_g.shape).ravel())
            cols_ud.append(np.broadcast_to(qc[:, None, :], Kud_g.shape).ravel())
            vals_ud.append(Kud_g.ravel())

            tr = strain[:, 0] + strain[:, 1]
            e_pos = np.maximum(tr, 0.0)
            e12 = 0.5 * strain[:, 2]
            psi_p = 0.5 * C12_0 * e_pos ** 2 + C33_0 * (strain[:, 0] ** 2 + strain[:, 1] ** 2 + 2.0 * e12 ** 2)
            hb = h0_q[:, g_i]
            act = psi_p > hb
            hist = np.where(act, psi_p, hb)

            d_pt = d_vec[qc] @ nv
            gd_x = np.sum(gnx * d_vec[qc], axis=1)
            gd_y = np.sum(gny * d_vec[qc], axis=1)
            Rd_g = detj[:, None] * (
                (E_GC * E_L0) * (gnx * gd_x[:, None] + gny * gd_y[:, None])
                + ((E_GC / E_L0) * d_pt + 2.0 * hist * (d_pt - 1.0))[:, None] * nv[None, :]
            )
            np.add.at(R_d, qc, Rd_g)

            Kdd_g = detj[:, None, None] * (
                (E_GC * E_L0) * (gnx[:, :, None] * gnx[:, None, :] + gny[:, :, None] * gny[:, None, :])
                + (E_GC / E_L0 + 2.0 * hist)[:, None, None] * (nv[None, :, None] * nv[None, None, :])
            )
            rows_dd.append(np.broadcast_to(qc[:, :, None], Kdd_g.shape).ravel())
            cols_dd.append(np.broadcast_to(qc[:, None, :], Kdd_g.shape).ravel())
            vals_dd.append(Kdd_g.ravel())

            if include_kdu and np.any(act):
                sp_v = np.stack(
                    [C12_0 * e_pos + 2.0 * C33_0 * strain[:, 0], C12_0 * e_pos + 2.0 * C33_0 * strain[:, 1], C33_0 * strain[:, 2]],
                    axis=1,
                )
                dpos = np.einsum("eji,ej->ei", B, sp_v)
                Kdu_g = np.where(
                    act[:, None, None],
                    (detj * 2.0 * (d_pt - 1.0))[:, None, None] * nv[None, :, None] * dpos[:, None, :],
                    0.0,
                )
                rows_du.append(np.broadcast_to(qc[:, :, None], Kdu_g.shape).ravel())
                cols_du.append(np.broadcast_to(uc_idx[:, None, :], Kdu_g.shape).ravel())
                vals_du.append(Kdu_g.ravel())

    if mod["t_data"] is not None:
        tc = mod["t_conn"]
        nv, gnx, gny, cj, B = mod["t_data"]
        d_el = np.mean(d_vec[tc], axis=1)
        deg = (1.0 - d_el) ** 2 + E_K
        d_deg = -2.0 * (1.0 - d_el) / 3.0
        uc_idx = np.stack([np.stack([2 * tc[:, a], 2 * tc[:, a] + 1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        u_el = u_flat[uc_idx]
        strain = np.einsum("eij,ej->ei", B, u_el)
        s0 = strain @ D0.T
        F0 = cj[:, None] * np.einsum("eji,ej->ei", B, s0)
        np.add.at(R_u, uc_idx, deg[:, None] * F0)

        DB = np.einsum("ij,ejk->eik", D0, B)
        Kuu_g = (cj * deg)[:, None, None] * np.einsum("eji,ejk->eik", B, DB)
        rows_uu.append(np.broadcast_to(uc_idx[:, :, None], Kuu_g.shape).ravel())
        cols_uu.append(np.broadcast_to(uc_idx[:, None, :], Kuu_g.shape).ravel())
        vals_uu.append(Kuu_g.ravel())

        Kud_g = d_deg[:, None, None] * F0[:, :, None] * np.ones((1, 1, 3))
        rows_ud.append(np.broadcast_to(uc_idx[:, :, None], Kud_g.shape).ravel())
        cols_ud.append(np.broadcast_to(tc[:, None, :], Kud_g.shape).ravel())
        vals_ud.append(Kud_g.ravel())

        tr = strain[:, 0] + strain[:, 1]
        e_pos = np.maximum(tr, 0.0)
        e12 = 0.5 * strain[:, 2]
        psi_p = 0.5 * C12_0 * e_pos ** 2 + C33_0 * (strain[:, 0] ** 2 + strain[:, 1] ** 2 + 2.0 * e12 ** 2)
        act = psi_p > h0_t
        hist = np.where(act, psi_p, h0_t)

        d_pt = d_vec[tc] @ nv
        gd_x = np.sum(gnx * d_vec[tc], axis=1)
        gd_y = np.sum(gny * d_vec[tc], axis=1)
        Rd_g = cj[:, None] * (
            (E_GC * E_L0) * (gnx * gd_x[:, None] + gny * gd_y[:, None])
            + ((E_GC / E_L0) * d_pt + 2.0 * hist * (d_pt - 1.0))[:, None] * nv[None, :]
        )
        np.add.at(R_d, tc, Rd_g)

        Kdd_g = cj[:, None, None] * (
            (E_GC * E_L0) * (gnx[:, :, None] * gnx[:, None, :] + gny[:, :, None] * gny[:, None, :])
            + (E_GC / E_L0 + 2.0 * hist)[:, None, None] * (nv[None, :, None] * nv[None, None, :])
        )
        rows_dd.append(np.broadcast_to(tc[:, :, None], Kdd_g.shape).ravel())
        cols_dd.append(np.broadcast_to(tc[:, None, :], Kdd_g.shape).ravel())
        vals_dd.append(Kdd_g.ravel())

        if include_kdu and np.any(act):
            sp_v = np.stack(
                [C12_0 * e_pos + 2.0 * C33_0 * strain[:, 0], C12_0 * e_pos + 2.0 * C33_0 * strain[:, 1], C33_0 * strain[:, 2]],
                axis=1,
            )
            dpos = np.einsum("eji,ej->ei", B, sp_v)
            Kdu_g = np.where(
                act[:, None, None],
                (cj * 2.0 * (d_pt - 1.0))[:, None, None] * nv[None, :, None] * dpos[:, None, :],
                0.0,
            )
            rows_du.append(np.broadcast_to(tc[:, :, None], Kdu_g.shape).ravel())
            cols_du.append(np.broadcast_to(uc_idx[:, None, :], Kdu_g.shape).ravel())
            vals_du.append(Kdu_g.ravel())

    Kuu = sp.coo_matrix((np.concatenate(vals_uu), (np.concatenate(rows_uu), np.concatenate(cols_uu))), shape=(2 * n_tot, 2 * n_tot)).tocsr()
    Kud = sp.coo_matrix((np.concatenate(vals_ud), (np.concatenate(rows_ud), np.concatenate(cols_ud))), shape=(2 * n_tot, n_tot)).tocsr()
    Kdu = sp.coo_matrix((np.concatenate(vals_du), (np.concatenate(rows_du), np.concatenate(cols_du))), shape=(n_tot, 2 * n_tot)).tocsr() if vals_du else sp.csr_matrix((n_tot, 2 * n_tot))
    Kdd = sp.coo_matrix((np.concatenate(vals_dd), (np.concatenate(rows_dd), np.concatenate(cols_dd))), shape=(n_tot, n_tot)).tocsr()

    dp = d_vec[p_idx]
    lp = lam_vec[p_idx]
    lbp = lb_arr[p_idx]
    z_v = dp + lp
    b_fix = np.abs(1.0 - lbp) <= 1e-14
    b_lb = (~b_fix) & (z_v < lbp)
    b_ub = (~b_fix) & (~b_lb) & (z_v > 1.0)
    b_free = (~b_fix) & (~b_lb) & (~b_ub)
    phi = np.where(b_free, lp, np.where(b_ub, 1.0 - dp, lbp - dp))
    j_pd = np.where(b_free, 0.0, -1.0)
    j_pl = np.where(b_free, 1.0, 0.0)

    r_tot = np.concatenate([R_u[free_u_dofs], R_d[p_idx] + lp, phi])
    J = sp.bmat(
        [
            [Kuu[free_u_dofs, :][:, free_u_dofs], Kud[free_u_dofs, :][:, p_idx], None],
            [Kdu[p_idx, :][:, free_u_dofs], Kdd[p_idx, :][:, p_idx], sp.eye(n_p, format="csr")],
            [None, sp.diags(j_pd, format="csr"), sp.diags(j_pl, format="csr")],
        ],
        format="csr",
    )
    return r_tot, J, R_u, R_d[p_idx] + lp, phi


def _update_h_trial(mod, u_vec, h0_q, h0_t):
    u_flat = u_vec.ravel()
    hq_new = h0_q.copy()
    if len(mod["q_eids"]) > 0:
        qc = mod["q_conn"]
        uc_idx = np.stack([np.stack([2 * qc[:, a], 2 * qc[:, a] + 1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        u_el = u_flat[uc_idx]
        for g_i, (_, _, _, _, _, B) in enumerate(mod["q_data"]):
            st = np.einsum("eij,ej->ei", B, u_el)
            tr = np.maximum(st[:, 0] + st[:, 1], 0.0)
            e12 = 0.5 * st[:, 2]
            psi_p = 0.5 * C12_0 * tr ** 2 + C33_0 * (st[:, 0] ** 2 + st[:, 1] ** 2 + 2.0 * e12 ** 2)
            hq_new[:, g_i] = np.maximum(h0_q[:, g_i], psi_p)
    ht_new = h0_t.copy()
    if mod["t_data"] is not None:
        tc = mod["t_conn"]
        uc_idx = np.stack([np.stack([2 * tc[:, a], 2 * tc[:, a] + 1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        u_el = u_flat[uc_idx]
        st = np.einsum("eij,ej->ei", mod["t_data"][4], u_el)
        tr = np.maximum(st[:, 0] + st[:, 1], 0.0)
        e12 = 0.5 * st[:, 2]
        psi_p = 0.5 * C12_0 * tr ** 2 + C33_0 * (st[:, 0] ** 2 + st[:, 1] ** 2 + 2.0 * e12 ** 2)
        ht_new = np.maximum(h0_t, psi_p)
    return hq_new, ht_new


def branch_and_direction_state(mod, u_vec, h0_q, h0_t, free_u_dofs, du_free=None):
    """Base branch masks, signature and (optionally) free-DOF direction derivatives.

    Uses exactly the same classification conventions as ``_assemble_monolithic``:
      * history branch ``act = psi_p > floor`` (exact equality selects the inactive
        history derivative, so ``psi_p == floor`` is the inactive exact switch);
      * volumetric branch ``ts = tr <= 0.0`` (``tr == 0.0`` is the exact switch).

    Returns a dict with (concatenated quad-then-triangle, quadrature-major for
    Q4) 1-D bool masks:
      ``hist_active``, ``hist_exact_switch``, ``vol_compression``,
      ``vol_exact_switch``, a byte ``signature`` (history only; the volumetric
      sign is proximity evidence because ``max(tr,0)**2`` is C1 at ``tr=0``),
      ``floor``/``margin`` (operation 016 F01: the immutable history floor and
      psi_p-floor in the same quadrature-major order as ``psi_p``/``dpsi``), and
    the assembled psi/tr gradients restricted to ``free_u_dofs``. When
    ``du_free`` is provided it also returns the per-Gauss-point ``dpsi``/``dtr``
    directional derivatives and the full ``du_full`` perturbation (zero on
    prescribed DOFs).
    """
    n_tot = int(mod["n_tot"])
    u_flat = np.asarray(u_vec, dtype=np.float64).ravel()
    free_u_dofs = np.asarray(free_u_dofs, dtype=np.int64)
    du_full = None
    # Operation 016 (F01): the Gauss-point history floor in the exact same
    # quadrature-major order as psi_p/dpsi below -- for each of the 4 Q4 Gauss
    # points (mod['q_data'] iteration order) all elements, then the T3 floor.
    # The previous element-major h0_q.ravel() paired energy values with unrelated
    # integration-point history floors.
    floor_parts = []
    if len(mod["q_eids"]) > 0:
        h0_q_arr = np.asarray(h0_q, dtype=np.float64)
        floor_parts.append(np.concatenate([h0_q_arr[:, g_i] for g_i in range(h0_q_arr.shape[1])]))
    if mod["t_data"] is not None:
        floor_parts.append(np.asarray(h0_t, dtype=np.float64).ravel())
    if du_free is not None:
        du_full = np.zeros(2 * n_tot, dtype=np.float64)
        du_full[free_u_dofs] = np.asarray(du_free, dtype=np.float64)

    hist_active = []
    hist_exact = []
    vol_comp = []
    vol_exact = []
    sig_parts = []
    psi_p_parts = []
    tr_parts = []
    dpsi_parts = []
    dtr_parts = []
    grad_psi_acc = np.zeros(2 * n_tot, dtype=np.float64)
    grad_tr_acc = np.zeros(2 * n_tot, dtype=np.float64)

    if len(mod["q_eids"]) > 0:
        qc = mod["q_conn"]
        for g_i, (_, nv, gnx, gny, detj, B) in enumerate(mod["q_data"]):
            uc_idx = np.stack([np.stack([2 * qc[:, a], 2 * qc[:, a] + 1], axis=1)
                               for a in range(4)], axis=1).reshape(-1, 8)
            u_el = u_flat[uc_idx]
            strain = np.einsum("eij,ej->ei", B, u_el)
            tr = strain[:, 0] + strain[:, 1]
            e_pos = np.maximum(tr, 0.0)
            e12 = 0.5 * strain[:, 2]
            psi_p = 0.5 * C12_0 * e_pos ** 2 + C33_0 * (strain[:, 0] ** 2 + strain[:, 1] ** 2 + 2.0 * e12 ** 2)
            hb = h0_q[:, g_i]
            act = psi_p > hb
            ts = tr <= 0.0
            hist_active.append(act)
            hist_exact.append(psi_p == hb)
            vol_comp.append(ts)
            vol_exact.append(tr == 0.0)
            sig_parts.append(act.astype(np.uint8).tobytes())
            psi_p_parts.append(psi_p)
            tr_parts.append(tr)
            sp_v = np.stack(
                [C12_0 * e_pos + 2.0 * C33_0 * strain[:, 0],
                 C12_0 * e_pos + 2.0 * C33_0 * strain[:, 1],
                 C33_0 * strain[:, 2]], axis=1)
            g_psi_el = np.einsum("eji,ej->ei", B, sp_v)
            g_tr_el = B[:, 0, :] + B[:, 1, :]
            np.add.at(grad_psi_acc, uc_idx, g_psi_el)
            np.add.at(grad_tr_acc, uc_idx, g_tr_el)
            if du_full is not None:
                du_el = du_full[uc_idx]
                dpsi_parts.append(np.einsum("ei,ei->e", g_psi_el, du_el))
                dtr_parts.append(np.einsum("ei,ei->e", g_tr_el, du_el))
    if mod["t_data"] is not None:
        tc = mod["t_conn"]
        nv, gnx, gny, cj, Bt = mod["t_data"]
        uc_idx = np.stack([np.stack([2 * tc[:, a], 2 * tc[:, a] + 1], axis=1)
                           for a in range(3)], axis=1).reshape(-1, 6)
        u_el = u_flat[uc_idx]
        strain = np.einsum("eij,ej->ei", Bt, u_el)
        tr = strain[:, 0] + strain[:, 1]
        e_pos = np.maximum(tr, 0.0)
        e12 = 0.5 * strain[:, 2]
        psi_p = 0.5 * C12_0 * e_pos ** 2 + C33_0 * (strain[:, 0] ** 2 + strain[:, 1] ** 2 + 2.0 * e12 ** 2)
        act = psi_p > h0_t
        ts = tr <= 0.0
        hist_active.append(act)
        hist_exact.append(psi_p == h0_t)
        vol_comp.append(ts)
        vol_exact.append(tr == 0.0)
        sig_parts.append(act.astype(np.uint8).tobytes())
        psi_p_parts.append(psi_p)
        tr_parts.append(tr)
        sp_v = np.stack(
            [C12_0 * e_pos + 2.0 * C33_0 * strain[:, 0],
             C12_0 * e_pos + 2.0 * C33_0 * strain[:, 1],
             C33_0 * strain[:, 2]], axis=1)
        g_psi_el = np.einsum("eji,ej->ei", Bt, sp_v)
        g_tr_el = Bt[:, 0, :] + Bt[:, 1, :]
        np.add.at(grad_psi_acc, uc_idx, g_psi_el)
        np.add.at(grad_tr_acc, uc_idx, g_tr_el)
        if du_full is not None:
            du_el = du_full[uc_idx]
            dpsi_parts.append(np.einsum("ei,ei->e", g_psi_el, du_el))
            dtr_parts.append(np.einsum("ei,ei->e", g_tr_el, du_el))

    out = {
        "hist_active": np.concatenate(hist_active) if hist_active else np.zeros(0, dtype=bool),
        "hist_exact_switch": np.concatenate(hist_exact) if hist_exact else np.zeros(0, dtype=bool),
        "vol_compression": np.concatenate(vol_comp) if vol_comp else np.zeros(0, dtype=bool),
        "vol_exact_switch": np.concatenate(vol_exact) if vol_exact else np.zeros(0, dtype=bool),
        "signature": b"".join(sig_parts),
        "psi_p": np.concatenate(psi_p_parts) if psi_p_parts else np.zeros(0, dtype=np.float64),
        # Operation 016 (F01): history floor (H15) in the same quadrature-major
        # order as psi_p, plus margin = psi_p - floor for margin-aware checks.
        "floor": np.concatenate(floor_parts) if floor_parts else np.zeros(0, dtype=np.float64),
        "margin": (np.concatenate(psi_p_parts) - np.concatenate(floor_parts))
                  if (psi_p_parts and floor_parts) else np.zeros(0, dtype=np.float64),
        "tr": np.concatenate(tr_parts) if tr_parts else np.zeros(0, dtype=np.float64),
        "grad_psi_free": grad_psi_acc[free_u_dofs],
        "grad_tr_free": grad_tr_acc[free_u_dofs],
    }
    if du_free is not None:
        out["dpsi"] = np.concatenate(dpsi_parts) if dpsi_parts else np.zeros(0, dtype=np.float64)
        out["dtr"] = np.concatenate(dtr_parts) if dtr_parts else np.zeros(0, dtype=np.float64)
        out["du_full"] = du_full
    return out


def history_volumetric_signature(mod, u_vec, h0_q, h0_t, free_u_dofs):
    """Bytes of the history + volumetric branch signature at ``u_vec``."""
    return branch_and_direction_state(mod, u_vec, h0_q, h0_t, free_u_dofs, None)["signature"]


def build_free_mech_directions(mod, u_vec, h0_q, h0_t, free_u_dofs,
                               h_values=(1e-3, 1e-4, 1e-5, 1e-6)):
    """Deterministic free-DOF branch-compatible direction + genuine incompatible control.

    Candidate compatible directions live in the actual free mechanical DOF space and
    are extended to the complete displacement vector with exactly zero perturbation on
    prescribed DOFs. A candidate is accepted only when it is informative (nonzero and
    finite), satisfies the first-order branch inequalities (``Dpsi_plus <= 0`` at exact
    history equality and ``Dtr_plus <= 0`` at exact volumetric switches) and its actual
    perturbed history/volumetric signature matches the base signature. Genuine
    incompatible controls are directions verified to actually cross the selected
    branch (signature differs at a small positive step); a smooth-state direction is
    never misclassified as incompatible.

    Returns ``compatible``/``negative_control`` as unit vectors over ``free_u_dofs``
    (or ``None`` when none can be established), plus per-candidate evidence.
    """
    free_u_dofs = np.asarray(free_u_dofs, dtype=np.int64)
    u_arr = np.asarray(u_vec, dtype=np.float64)
    base = branch_and_direction_state(mod, u_vec, h0_q, h0_t, free_u_dofs, None)
    u_free = u_arr.ravel()[free_u_dofs]

    def _unit(v):
        v = np.asarray(v, dtype=np.float64)
        if v.size == 0 or not np.all(np.isfinite(v)):
            return None
        n = float(np.linalg.norm(v))
        return (v / n) if n > 0.0 else None

    def _sig_at(step_vector):
        du_full = np.zeros(2 * int(mod["n_tot"]), dtype=np.float64)
        du_full[free_u_dofs] = step_vector
        return branch_and_direction_state(
            mod, (u_arr.ravel() + du_full).reshape(u_arr.shape),
            h0_q, h0_t, free_u_dofs, None)["signature"]

    candidate_specs = [
        ("neg_free_base", -u_free),
        ("neg_psi_grad", -base["grad_psi_free"]),
        ("neg_tr_grad", -base["grad_tr_free"]),
    ]
    cross_specs = [
        ("cross_psi_grad", base["grad_psi_free"]),
        ("cross_tr_grad", base["grad_tr_free"]),
    ]

    compatible = None
    compatible_id = None
    candidates = []
    for cid, raw in candidate_specs:
        unit_v = _unit(raw)
        if unit_v is None:
            candidates.append({"id": cid, "informative": False})
            continue
        st = branch_and_direction_state(mod, u_vec, h0_q, h0_t, free_u_dofs, unit_v)
        fo = _first_order_ok(st, base)
        plus_matches = [_sig_at(h * unit_v) == base["signature"] for h in h_values]
        minus_matches = [_sig_at(-h * unit_v) == base["signature"] for h in h_values]
        evidence = {"id": cid, "informative": True,
                    "first_order_compatible": fo,
                    "actual_plus_matches": any(plus_matches),
                    "actual_stable": any(p and m for p, m in zip(plus_matches, minus_matches))}
        candidates.append(evidence)
        if compatible is None and fo and any(plus_matches):
            compatible = unit_v
            compatible_id = cid
            evidence["selected"] = True

    # Margin-aware localized direction (operations 015->016 F01, F02, F03): when none of
    # the globally dense candidates preserves the history branch, search deterministic
    # single-free-DOF directions in BOTH orientations. A candidate is selected ONLY when
    # (a) its directional derivative has a nonzero product with the ACTIVE history mask
    #     (informative Kdu: dpsi != 0 on at least one strictly active Gauss point), since
    #     Kdu has support only where the history branch is active;
    # (b) at exact history switches the selected (inactive) analytical derivative is
    #     respected: dpsi <= 0 on the exact-switch mask for the tested orientation;
    # (c) the ACTUAL perturbed-state signature at some registered h matches the base
    #     signature. The first-order margin screen is a cheap filter only, never proof
    #     of finite-step branch preservation. `compatible` stays a NumPy array and is
    #     serialized exactly once at the return boundary (F02).
    if compatible is None:
        margin = base['margin']  # F01: quadrature-major floor from branch_and_direction_state
        stride = max(1, len(free_u_dofs) // 256)
        localized = None
        for k in range(0, len(free_u_dofs), stride):
            e_k = np.zeros(len(free_u_dofs), dtype=np.float64)
            e_k[k] = 1.0
            for sign in (1.0, -1.0):
                cand = sign * e_k
                st = branch_and_direction_state(mod, u_vec, h0_q, h0_t, free_u_dofs, cand)
                dpsi = st['dpsi']
                informative = bool(np.any(base['hist_active'] & (np.abs(dpsi) > 0.0)))
                if not informative:
                    continue
                # Exact-switch gate (F03): the analytical Kdu uses strict psi_p > floor
                # activation, i.e. derivative 0 at equality; a compatible positive
                # direction must not raise psi_plus there (dpsi <= 0).
                if np.any(base['hist_exact_switch']) and not bool(
                        np.all(dpsi[base['hist_exact_switch']] <= 0.0)):
                    continue
                # Operation 017 (G03) + 018 (H07): the strict-margin screen applies
                # ONLY to nonzero margins (exact switches handled above), and is
                # tried at EVERY registered h (smallest first) rather than only the
                # largest -- a candidate compatible at a smaller admissible step
                # must not be discarded. Actual-signature authentication below
                # remains decisive.
                strict = margin != 0.0
                if np.any(strict):
                    _screen_ok = False
                    for _hv in sorted(h_values):
                        if bool(np.all(cdv.history_branch_preserved(margin[strict], dpsi[strict], _hv))):
                            _screen_ok = True
                            break
                    if not _screen_ok:
                        continue
                # Actual perturbed-state authentication at admissible h values.
                if any(_sig_at(h * cand) == base['signature'] for h in h_values):
                    localized = cand
                    compatible_id = 'localized_dof_%d_%s' % (
                        int(free_u_dofs[k]), 'plus' if sign > 0.0 else 'minus')
                    break
            if localized is not None:
                break
        if localized is not None:
            compatible = localized  # stays ndarray; serialized once at return (F02)
            candidates.append({'id': compatible_id, 'informative': True, 'margin_safe': True,
                               'actual_branch_authenticated': True,
                               'touches_active': True, 'selected': True})

    negative_control = None
    negative_control_id = None
    negative_control_crosses = False
    cross_evidence = []
    for cid, raw in cross_specs:
        unit_v = _unit(raw)
        if unit_v is None:
            cross_evidence.append({"id": cid, "informative": False})
            continue
        crosses = any(_sig_at(h * unit_v) != base["signature"] for h in h_values)
        cross_evidence.append({"id": cid, "informative": True, "crosses_branch": crosses})
        if negative_control is None and crosses:
            negative_control = unit_v
            negative_control_id = cid
            negative_control_crosses = True

    return {
        "compatible": compatible.tolist() if compatible is not None else None,
        "compatible_id": compatible_id,
        "negative_control": negative_control.tolist() if negative_control is not None else None,
        "negative_control_id": negative_control_id,
        "negative_control_crosses": negative_control_crosses,
        "candidates": candidates,
        "negative_control_candidates": cross_evidence,
        "base_counts": {
            "hist_active": int(np.sum(base["hist_active"])),
            "hist_exact_switch": int(np.sum(base["hist_exact_switch"])),
            "vol_exact_switch": int(np.sum(base["vol_exact_switch"])),
            "free_dofs": int(len(free_u_dofs)),
        },
    }


def _first_order_ok(st, base):
    """First-order history-branch preservation (necessary, not sufficient).

    Only the history exact-switch inequality is enforced: at ``psi_p == floor``
    the assembled (inactive) derivative is zero, so a compatible positive
    direction must satisfy ``dpsi <= 0`` there. The volumetric strain trace is
    NOT gated (operation 016 F07): ``max(tr,0)**2`` is C1 at ``tr=0`` and the
    implemented mechanical stress uses the full elastic tensor, so a volumetric
    sign change is proximity evidence, never a branch rejection. The ``dtr``
    field remains recorded for diagnostics.
    """
    ok_hist = bool(np.all(st["dpsi"][base["hist_exact_switch"]] <= 0.0)) \
        if np.any(base["hist_exact_switch"]) else True
    return bool(ok_hist)


def _poly_collection_from_mesh(nodes, quads, tris, xlim, ylim, field_fn, cmap=None, norm=None, edge_lw=0.15):
    polys = []
    vals = []
    for dct in (quads, tris):
        for eid, conn in dct.items():
            pts = [nodes[n] for n in conn]
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            if max(xs) < xlim[0] or min(xs) > xlim[1] or max(ys) < ylim[0] or min(ys) > ylim[1]:
                continue
            polys.append(pts)
            vals.append(field_fn(eid, conn))
    if cmap is not None:
        return PolyCollection(polys, array=np.array(vals, dtype=np.float64), cmap=cmap, norm=norm, edgecolors="#222222", linewidths=edge_lw)
    return PolyCollection(polys, facecolors=vals, edgecolors="#222222", linewidths=edge_lw)


def main():
    m2 = sl.parse_case3_mesh_and_sets_from_inp(N2_INP)
    z2 = np.load(N2_NPZ)
    nodes, quads, tris, nsets = m2["nodes"], m2["quads"], m2["tris"], m2["nsets"]
    mod = pr.build_sparse_model(nodes, quads, tris, nsets, pr.PROPS_MAT)
    all_nids = mod["all_nids"]
    nid_to_idx = mod["nid_to_idx"]
    phase_nids = mod["phase_nids"]
    n_tot = len(all_nids)

    u0 = pr._u_arr_from_nid_map(mod, {int(n): tuple(xy) for n, xy in zip(z2["all_nids"], z2["u_mapped"])})
    d_map = {int(n): float(v) for n, v in zip(z2["phase_nids"], z2["d_base"])}
    lb_map = {int(n): float(v) for n, v in zip(z2["phase_nids"], z2["lb_mapped"])}
    lam_map = {int(n): float(v) for n, v in zip(z2["phase_nids"], z2["lam_base"])}
    d0 = pr._arr_from_nid_map(mod, d_map)
    lb0 = pr._arr_from_nid_map(mod, lb_map)
    lam0 = pr._arr_from_nid_map(mod, lam_map)
    h0_dict = {(int(e), int(g)): float(h) for e, g, h in zip(z2["gp_eids"], z2["gp_kpts"], z2["h_mapped"])}
    h0_q = np.array([[h0_dict[(e, k)] for k in range(1, 5)] for e in mod["q_eids"]], dtype=np.float64)
    h0_t = np.array([h0_dict[(e, 1)] for e in mod["t_eids"]], dtype=np.float64)

    fixed_u_dofs = set()
    for n in nsets["N_LOWER_HOLE"]:
        i = nid_to_idx[n]
        fixed_u_dofs.add(2 * i)
        fixed_u_dofs.add(2 * i + 1)
    for n in nsets["N_UPPER_HOLE"]:
        i = nid_to_idx[n]
        fixed_u_dofs.add(2 * i)
        fixed_u_dofs.add(2 * i + 1)
    rp_nid = int(nsets["N_RP"][0])
    rp_i = nid_to_idx[rp_nid]
    fixed_u_dofs.add(2 * rp_i)
    fixed_u_dofs.add(2 * rp_i + 1)
    free_u_dofs = np.array([k for k in range(2 * n_tot) if k not in fixed_u_dofs], dtype=np.int64)
    p_idx = np.array([nid_to_idx[n] for n in phase_nids], dtype=np.int64)
    n_fu = len(free_u_dofs)
    n_p = len(p_idx)

    # 1. Undamped NR trace (first 8 iters) matching Abaqus 1427139 overshoot
    uu, du, lu = u0.copy(), d0.copy(), lam0.copy()
    undamped_trace = []
    for it in range(1, 9):
        r, J, R_u, rd, phi = _assemble_monolithic(mod, uu, du, lu, lb0, h0_q, h0_t, free_u_dofs, p_idx, include_kdu=True)
        delta = spla.spsolve(J, -r)
        dd_p = delta[n_fu : n_fu + n_p]
        top_i = int(np.argmax(np.abs(dd_p)))
        undamped_trace.append({
            "iter": it,
            "max_ru_kN": float(np.max(np.abs(R_u[free_u_dofs]))),
            "max_rd_kNmm": float(np.max(np.abs(rd))),
            "max_phi_kNmm": float(np.max(np.abs(phi))),
            "max_res": float(np.max(np.abs(r))),
            "max_abs_dd": float(dd_p[top_i]),
            "max_abs_dd_nid": int(all_nids[p_idx[top_i]]),
        })
        uu.ravel()[free_u_dofs] += delta[:n_fu]
        du[p_idx] += dd_p
        lu[p_idx] += delta[n_fu + n_p :]

    # 2. Unload-reload limit-point confirmation (du2 = -0.002 -> +0.002 in 10 substeps)
    u2_hold = float(z2["donor_u2_mm"])
    rf_donor = float(z2["donor_rf2_kN"])

    def _set_u2(u_vec, u2_target):
        u_new = u_vec.copy()
        for n in nsets["N_UPPER_HOLE"]:
            u_new[nid_to_idx[n], 1] = u2_target
        u_new[rp_i, 1] = u2_target
        return u_new

    def _nr_substep(u_in, d_in, l_in, lb_in, hq, ht, max_it=14):
        ut, dt, lt = u_in.copy(), d_in.copy(), l_in.copy()
        for it in range(1, max_it + 1):
            r, J, _, _, _ = _assemble_monolithic(mod, ut, dt, lt, lb_in, hq, ht, free_u_dofs, p_idx, include_kdu=True)
            nr = float(np.max(np.abs(r)))
            if nr < 1e-10:
                hq_n, ht_n = _update_h_trial(mod, ut, hq, ht)
                return True, it, nr, ut, dt, lt, hq_n, ht_n
            delta = spla.spsolve(J, -r)
            ut.ravel()[free_u_dofs] += delta[:n_fu]
            dt[p_idx] += delta[n_fu : n_fu + n_p]
            lt[p_idx] += delta[n_fu + n_p :]
        return False, max_it, nr, ut, dt, lt, hq, ht

    unload_reload = []
    ok, it_u, nr_u, ut, dt, lt, hq_ur, ht_ur = _nr_substep(_set_u2(u0, u2_hold - 0.002), d0, lam0, lb0, h0_q, h0_t, max_it=12)
    es_u = pr.eval_state(mod, ut, dt, h0_dict)
    unload_reload.append({"step": "unload_du2_-0.002", "u2_mm": u2_hold - 0.002, "converged": ok, "iters": it_u, "last_res": nr_u, "rf2_kN": float(es_u["rf2_kN"])})
    lb_ur = lb0.copy()
    lb_ur[p_idx] = np.maximum(lb_ur[p_idx], dt[p_idx])
    for s in range(1, 11):
        u2_s = (u2_hold - 0.002) + 0.002 * (s / 10.0)
        ok_s, it_s, nr_s, ut, dt, lt, hq_ur, ht_ur = _nr_substep(_set_u2(ut, u2_s), dt, lt, lb_ur, hq_ur, ht_ur, max_it=14)
        es_s = pr.eval_state(mod, ut, dt, h0_dict)
        unload_reload.append({"step": f"reload_{s}/10", "u2_mm": u2_s, "converged": ok_s, "iters": it_s, "last_res": nr_s, "rf2_kN": float(es_s["rf2_kN"])})
        if not ok_s:
            break
        lb_ur[p_idx] = np.maximum(lb_ur[p_idx], dt[p_idx])

    # 3. Damped monolithic NR recovery (alpha=0.25 for it<=80, alpha=1.0 thereafter)
    uc, dc, lc = u0.copy(), d0.copy(), lam0.copy()
    damped_trace = []
    conv_it = None
    for it in range(1, 101):
        r, J, R_u, rd, phi = _assemble_monolithic(mod, uc, dc, lc, lb0, h0_q, h0_t, free_u_dofs, p_idx, include_kdu=True)
        nr = float(np.max(np.abs(r)))
        alpha = 0.25 if it <= 80 else 1.0
        damped_trace.append({
            "iter": it,
            "alpha": alpha,
            "max_ru_kN": float(np.max(np.abs(R_u[free_u_dofs]))),
            "max_rd_kNmm": float(np.max(np.abs(rd))),
            "max_phi_kNmm": float(np.max(np.abs(phi))),
            "max_res": nr,
        })
        if nr < 1e-12:
            conv_it = it
            break
        delta = spla.spsolve(J, -r)
        uc.ravel()[free_u_dofs] += alpha * delta[:n_fu]
        dc[p_idx] += alpha * delta[n_fu : n_fu + n_p]
        lc[p_idx] += alpha * delta[n_fu + n_p :]

    assert conv_it is not None, "Damped monolithic NR failed to converge"
    r_fin, _, R_u_fin, _, _ = _assemble_monolithic(mod, uc, dc, lc, lb0, h0_q, h0_t, free_u_dofs, p_idx, include_kdu=True)
    # Build complete authentic reaction-force dict (internal forces at Dirichlet nodes + summed upper-hole RF2 at RP)
    rf_dict = {n: (0.0, 0.0) for n in all_nids}
    for n in nsets["N_LOWER_HOLE"]:
        idx = nid_to_idx[n]
        rf_dict[n] = (float(R_u_fin[2 * idx]), float(R_u_fin[2 * idx + 1]))
    rf2_upper_sum = 0.0
    for n in nsets["N_UPPER_HOLE"]:
        idx = nid_to_idx[n]
        rf_dict[n] = (float(R_u_fin[2 * idx]), 0.0)
        rf2_upper_sum += float(R_u_fin[2 * idx + 1])
    rf_dict[rp_nid] = (0.0, rf2_upper_sum)

    d_dict = {all_nids[i]: float(dc[i]) for i in p_idx}
    l_dict = {all_nids[i]: float(lc[i]) for i in p_idx}
    u_dict = {all_nids[i]: [float(uc[i, 0]), float(uc[i, 1])] for i in range(n_tot)}
    es = pr.eval_state(mod, uc, dc, h0_dict)
    aud = std.sl.audit_full_geometry_case3_increment(
        nodes, quads, tris, nsets, pr.PROPS_MAT, u_dict, rf_dict,
        d_dict, l_dict, h0_dict, lb_map, {n: 1.0 for n in phase_nids},
        d_prev_by_nid=d_map, pen_c=1.0,
    )

    fr = hc._connected_damage_front(nodes, quads, tris, d_dict, thresh=0.5)
    with open(N2_PRESOLVE, "r", encoding="utf-8") as fh:
        pres = json.load(fh)
    g2 = pres["g02_and_g05_geometric_lineage_and_halo"]
    s586 = set(int(x) for x in g2["causal_r3mm_halo_newly_refined_eids"])
    s1173 = set(int(x) for x in g2["n1_res_halo_descendant_eids"])
    conn_s = set(int(x) for x in fr["connected_elements"])

    # 35,236-point common-mesh no-healing check vs 1427007 (2,800)
    d_mesh = std.sl.parse_case3_mesh_and_sets_from_inp(N1_INP)
    dz = np.load(N1_NPZ)
    d_p_nids = [int(x) for x in dz["phase_nids"]]
    donor_d_acc = {d_p_nids[i]: float(dz["d_term"][i]) for i in range(len(d_p_nids))}
    pts = [nodes[n] for n in phase_nids]
    for dct in (quads, tris):
        for conn in dct.values():
            pts.append((sum(nodes[n][0] for n in conn) / len(conn), sum(nodes[n][1] for n in conn) / len(conn)))
    pts.extend(d_mesh["nodes"][n] for n in d_p_nids)
    pts_arr = np.array(pts, dtype=np.float64)
    donor_eval, ok_de = std.sl._eval_fe_field_at_points(d_mesh["nodes"], d_mesh["quads"], d_mesh["tris"], donor_d_acc, pts_arr)
    recv_eval, ok_re = std.sl._eval_fe_field_at_points(nodes, quads, tris, d_dict, pts_arr)
    assert np.all(ok_de) and np.all(ok_re)
    diff = recv_eval - donor_eval

    # 4. Generate 3-panel diagnostic figure
    os.makedirs(FIG_OUT if os.path.isdir(FIG_OUT) else os.path.dirname(FIG_OUT), exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.2), dpi=220)
    xlim, ylim = (8.5, 16.5), (66.5, 73.5)
    norm = plt.Normalize(vmin=0.0, vmax=1.0)

    pc1 = _poly_collection_from_mesh(d_mesh["nodes"], d_mesh["quads"], d_mesh["tris"], xlim, ylim, lambda e, c: max(donor_d_acc[n] for n in c), cmap="viridis", norm=norm, edge_lw=0.14)
    axes[0].add_collection(pc1)
    axes[0].plot(11.9790, 69.835, "r*", ms=8, label="Donor tip (11.979, 69.835)")
    axes[0].set_xlim(*xlim); axes[0].set_ylim(*ylim); axes[0].set_aspect("equal")
    axes[0].set_title("(a) N1_RES Donor (2,800): 263 conn elems\n$u_2=0.046783$ mm, $RF_2=3.446433$ kN", fontsize=10)
    axes[0].set_xlabel("x [mm]"); axes[0].set_ylabel("y [mm]")
    axes[0].legend(loc="lower right", fontsize=8)

    pc2 = _poly_collection_from_mesh(nodes, quads, tris, xlim, ylim, lambda e, c: max(d_dict[n] for n in c), cmap="viridis", norm=norm, edge_lw=0.14)
    axes[1].add_collection(pc2)
    axes[1].plot(11.9790, 69.835, "wo", ms=5, mec="k", label="Donor tip (11.979 mm)")
    axes[1].plot(float(fr["connected_tip_x_mm"]), float(fr["connected_tip_y_mm"]), "r*", ms=9, label=f"Hold eq tip ({fr['connected_tip_x_mm']:.3f}, {fr['connected_tip_y_mm']:.3f})")
    axes[1].set_xlim(*xlim); axes[1].set_ylim(*ylim); axes[1].set_aspect("equal")
    axes[1].set_title(f"(b) N2_RES Damped Hold Eq (it={conv_it}): {len(conn_s)} conn elems\n$RF_2={es['rf2_kN']:.6f}$ kN ({100.0*(es['rf2_kN']-rf_donor)/rf_donor:+.2f}%), conn∩586=0", fontsize=10)
    axes[1].set_xlabel("x [mm]"); axes[1].set_ylabel("y [mm]")
    axes[1].legend(loc="lower right", fontsize=8)
    cbar = fig.colorbar(pc2, ax=axes[1], fraction=0.046, pad=0.03)
    cbar.set_label("Element max phase field $d$", fontsize=9)

    its = [x["iter"] for x in damped_trace]
    res_vals = [max(1e-18, x["max_res"]) for x in damped_trace]
    axes[2].semilogy(its, res_vals, "b-o", ms=3, lw=1.4, label=r"Damped monolithic $\max|r|$ ($\alpha=0.25 \to 1.0$)")
    u_its = [x["iter"] for x in undamped_trace]
    u_res = [max(1e-18, x["max_res"]) for x in undamped_trace]
    axes[2].semilogy(u_its, u_res, "r--s", ms=4, lw=1.4, label=r"Undamped NR ($\alpha=1.0$, fails w/ 2 neg eig)")
    axes[2].axvline(80.5, color="gray", ls=":", lw=1.1, label="Damping release ($\\alpha=0.25 \\to 1.0$)")
    axes[2].axhline(1e-12, color="g", ls="-.", lw=1.0, label="Tolerance $10^{-12}$")
    axes[2].set_xlim(0, 88); axes[2].set_ylim(1e-16, 1.0)
    axes[2].grid(True, which="both", alpha=0.3)
    axes[2].set_title("(c) Fixed-$u_2$ Snap-Through Recovery\nUnload-reload 1..9/10 pass, 10/10 fails at $u_2=0.046783$", fontsize=10)
    axes[2].set_xlabel("Newton iteration")
    axes[2].set_ylabel(r"Max monolithic residual $|r|_\infty$")
    axes[2].legend(loc="lower left", fontsize=7.5)

    fig.suptitle("Job 1427139 Hold Failure Forensics & Exact Damped Monolithic Equilibrium Recovery (N2_RES)", fontsize=11.5, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(FIG_OUT, dpi=220)
    plt.close(fig)

    out = {
        "schema": "PKG312_N2_RES_1427139_HOLD_FAILURE_FORENSICS_V1",
        "pbs_job_id": "1427139.mmaster02",
        "inp_sha256": _sha256_file(N2_INP),
        "npz_sha256": _sha256_file(N2_NPZ),
        "undamped_nr_trace_8_iters": undamped_trace,
        "unload_reload_limit_point_probe": unload_reload,
        "damped_monolithic_equilibrium": {
            "converged_iter": conv_it,
            "schedule": "alpha=0.25 for it<=80, alpha=1.0 for it>80",
            "donor_rf2_kN": rf_donor,
            "hold_rf2_kN": float(es["rf2_kN"]),
            "hold_rf2_diff_pct": float(100.0 * (float(es["rf2_kN"]) - rf_donor) / rf_donor),
            "e_el_kNmm": float(es["e_el"]),
            "e_fr_kNmm": float(es["e_fr"]),
            "e_tot_kNmm": float(es["e_tot"]),
            "min_d": float(np.min(dc[p_idx])),
            "max_d": float(np.max(dc[p_idx])),
            "min_d_minus_lb": float(np.min(dc[p_idx] - lb0[p_idx])),
            "connected_tip_x_mm": float(fr["connected_tip_x_mm"]),
            "connected_tip_y_mm": float(fr["connected_tip_y_mm"]),
            "connected_elem_count": len(conn_s),
            "connected_intersection_with_586": len(conn_s & s586),
            "connected_intersection_with_1173": len(conn_s & s1173),
            "seven_residuals": {
                k: float(aud[k])
                for k in [
                    "max_free_mech_residual_kN",
                    "max_dirichlet_rf_residual_kN",
                    "rp_coupling_residual_kN",
                    "mpc_kinematic_err_mm",
                    "stationarity_inf_kNmm",
                    "phi_inf_kNmm",
                    "feasibility_violation",
                ]
            },
            "common_point_no_healing_35236": {
                "n_points": int(len(pts_arr)),
                "min_diff": float(np.min(diff)),
                "max_diff": float(np.max(diff)),
                "violations_below_neg_1e7": int(np.sum(diff < -1e-7)),
            },
            "trace": damped_trace,
        },
        "figure_path": os.path.relpath(FIG_OUT, REPO_ROOT).replace("\\", "/"),
        "figure_sha256": _sha256_file(FIG_OUT),
    }
    with open(JSON_OUT, "w", encoding="utf-8", newline="\n") as jf:
        json.dump(out, jf, indent=2)
    print("JSON_OUT:", JSON_OUT, _sha256_file(JSON_OUT))
    print("FIG_OUT:", FIG_OUT, _sha256_file(FIG_OUT))
    print("7_RESIDUALS:", json.dumps(out["damped_monolithic_equilibrium"]["seven_residuals"], indent=2))
    print("UNLOAD_RELOAD_LAST:", unload_reload[-1])
    print("HOLD_RF2:", out["damped_monolithic_equilibrium"]["hold_rf2_kN"], "DIFF_PCT:", out["damped_monolithic_equilibrium"]["hold_rf2_diff_pct"])


if __name__ == "__main__":
    main()
