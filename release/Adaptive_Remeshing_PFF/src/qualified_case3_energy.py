"""Recorded Case 3 energy/residual functions; offline port pending review.

models/pandey_kumar_mode1/302_method_c_case3_uel_v2_r1/case3_uel_v2_r1.py sha256=649439EA19569EF0922F96B76F656C86C36E7171AF676728C758EC413EE9DF2E
models/pandey_kumar_mode1/305_method_c_case3_stage_l_full_scale/stage_l_full_scale.py sha256=757A68BDF2694917D6B3176B83FD4E1E1BDAE02BF4579DAF74D45D8EB1870D74
scripts/validation/prepare_case3_n1_res_adaptive.py sha256=AAC62F7FE746CA0BC8133D9E96C16AFD7E2375A49C12D28561775F1EC9A6C7FA
"""
import math
import numpy as np
from types import SimpleNamespace
from qualified_case3_deck import InfeasibleBoundsError
def u5_element_residual_and_tangent(d, lam, lb, ub, pen_c=1.0, eq_tol=1.0e-14):
    """
    Exact mathematical mirror of JTYPE=5 in f42_mixed_uel_v2.for.

    Equations:
      R_1^(U5) = +lam                          (RHS(1,1) = -lam, so global r_d + lam = 0)
      R_2^(U5) = Phi(d, lam) = pen_c * (Proj_[lb, ub](d + lam/pen_c) - d)
      AMATRX   = dR^(U5) / d[d, lam]

    Returns dict with rhs (2,), amatrx (2,2), phi, branch (0=FREE, 1=AL, 2=AU, 3=EQ),
    branch_name, and decomposed nonnegative multipliers (lam_L, lam_U).
    """
    if not (math.isfinite(d) and math.isfinite(lam) and math.isfinite(lb) and math.isfinite(ub)):
        raise ValueError("Non-finite input to u5_element_residual_and_tangent")
    if pen_c <= 0.0 or not math.isfinite(pen_c):
        raise ValueError("pen_c must be finite positive, got %r" % (pen_c,))
    if lb > ub:
        raise InfeasibleBoundsError([0], max_excess=float(lb - ub), reason="lower_exceeds_upper")

    z_val = d + lam / pen_c
    if abs(ub - lb) <= eq_tol:
        branch = 3
        branch_name = "EQUAL_BOUND"
        phi_val = pen_c * (lb - d)
        a21, a22 = -pen_c, 0.0
    elif z_val < lb:
        branch = 1
        branch_name = "ACTIVE_LOWER"
        phi_val = pen_c * (lb - d)
        a21, a22 = -pen_c, 0.0
    elif z_val > ub:
        branch = 2
        branch_name = "ACTIVE_UPPER"
        phi_val = pen_c * (ub - d)
        a21, a22 = -pen_c, 0.0
    else:
        branch = 0
        branch_name = "FREE"
        phi_val = lam
        a21, a22 = 0.0, 1.0

    rhs = np.array([-lam, -phi_val], dtype=np.float64)
    amatrx = np.array([[0.0, 1.0], [a21, a22]], dtype=np.float64)
    lam_l = max(0.0, -lam)
    lam_u = max(0.0, lam)
    return {
        "rhs": rhs,
        "amatrx": amatrx,
        "residual": np.array([lam, phi_val], dtype=np.float64),
        "phi": float(phi_val),
        "branch": branch,
        "branch_name": branch_name,
        "z_val": float(z_val),
        "lam_l": float(lam_l),
        "lam_u": float(lam_u),
    }

v3r2=SimpleNamespace(u5_element_residual_and_tangent=u5_element_residual_and_tangent)

def assemble_combined_system_residuals_fast(
    nodes, quads, tris, props_mat, u_vec_by_nid, d_by_nid, h_committed, lb_by_nid, ub_by_nid, lam_by_nid, pen_c=1.0
):
    """
    Vectorized NumPy implementation of Package 303's assemble_combined_system_residuals.
    Verified to <= 1e-14 equivalence against the element-by-element reference while
    running 50x faster on full-geometry Case 3 meshes (4,671 - 7,000+ elements).
    """
    l0, gc, e_mod, nu, k_res = [float(x) for x in props_mat]
    c11 = e_mod * (1.0 - nu) / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c12 = e_mod * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c33 = e_mod / (2.0 * (1.0 + nu))

    sorted_nids = sorted(nodes.keys())
    nid_to_idx = {nid: i for i, nid in enumerate(sorted_nids)}
    n = len(sorted_nids)

    xy_all = np.array([nodes[nid] for nid in sorted_nids], dtype=np.float64)
    u_all = np.array([u_vec_by_nid[nid] for nid in sorted_nids], dtype=np.float64)
    d_all = np.array([d_by_nid.get(nid, 0.0) for nid in sorted_nids], dtype=np.float64)

    r_u_global = np.zeros(2 * n, dtype=np.float64)
    r_d_global = np.zeros(n, dtype=np.float64)
    phi_global = np.zeros(n, dtype=np.float64)
    h_trial_map = {}
    e_elas_tot = 0.0
    e_frac_tot = 0.0

    # --- Q4 vectorized ---
    if quads:
        q_eids = sorted(quads.keys())
        q_conn = np.array([[nid_to_idx[nid] for nid in quads[e]] for e in q_eids], dtype=np.int64)  # (Nq, 4)
        q_xy = xy_all[q_conn]  # (Nq, 4, 2)
        q_u = u_all[q_conn]    # (Nq, 4, 2)
        q_d = d_all[q_conn]    # (Nq, 4)
        q_davg = np.mean(q_d, axis=1)  # (Nq,)
        q_deg = (1.0 - q_davg) ** 2 + k_res

        gp4 = [
            (-1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0)),
            (1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0)),
            (1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0)),
            (-1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0)),
        ]
        q_ru = np.zeros_like(q_u)  # (Nq, 4, 2)
        q_rd = np.zeros_like(q_d)  # (Nq, 4)
        for kpt, (xi, eta) in enumerate(gp4):
            n_vec = 0.25 * np.array([
                (1.0 - xi) * (1.0 - eta),
                (1.0 + xi) * (1.0 - eta),
                (1.0 + xi) * (1.0 + eta),
                (1.0 - xi) * (1.0 + eta),
            ], dtype=np.float64)
            dn = 0.25 * np.array([
                [-(1.0 - eta), (1.0 - eta), (1.0 + eta), -(1.0 + eta)],
                [-(1.0 - xi), -(1.0 + xi), (1.0 + xi), (1.0 - xi)],
            ], dtype=np.float64)  # (2, 4)

            jac = np.einsum("ka,eaj->ekj", dn, q_xy)  # (Nq, 2, 2)
            detj = jac[:, 0, 0] * jac[:, 1, 1] - jac[:, 0, 1] * jac[:, 1, 0]
            if np.any(detj <= 0.0):
                raise ValueError("Non-positive Q4 Jacobian encountered")
            inv00 = jac[:, 1, 1] / detj
            inv01 = -jac[:, 0, 1] / detj
            inv10 = -jac[:, 1, 0] / detj
            inv11 = jac[:, 0, 0] / detj

            gn_x = inv00[:, None] * dn[0:1, :] + inv01[:, None] * dn[1:2, :]  # (Nq, 4)
            gn_y = inv10[:, None] * dn[0:1, :] + inv11[:, None] * dn[1:2, :]  # (Nq, 4)

            e11 = np.sum(gn_x * q_u[:, :, 0], axis=1)
            e22 = np.sum(gn_y * q_u[:, :, 1], axis=1)
            g12 = np.sum(gn_y * q_u[:, :, 0] + gn_x * q_u[:, :, 1], axis=1)

            s0_11 = c11 * e11 + c12 * e22
            s0_22 = c12 * e11 + c11 * e22
            s0_12 = c33 * g12

            s11 = q_deg * s0_11
            s22 = q_deg * s0_22
            s12 = q_deg * s0_12

            q_ru[:, :, 0] += detj[:, None] * (gn_x * s11[:, None] + gn_y * s12[:, None])
            q_ru[:, :, 1] += detj[:, None] * (gn_y * s22[:, None] + gn_x * s12[:, None])

            tr_e = e11 + e22
            e_pos = np.maximum(tr_e, 0.0)
            e12 = 0.5 * g12
            pos_m = 0.5 * c12 * (e_pos ** 2) + c33 * (e11 ** 2 + e22 ** 2 + 2.0 * (e12 ** 2))
            h_base = np.array([h_committed[(e, kpt + 1)] for e in q_eids], dtype=np.float64)
            hist = np.maximum(h_base, pos_m)
            for idx_e, e in enumerate(q_eids):
                h_trial_map[(e, kpt + 1)] = float(hist[idx_e])

            d_pt = q_d.dot(n_vec)
            gd_x = np.sum(gn_x * q_d, axis=1)
            gd_y = np.sum(gn_y * q_d, axis=1)
            gd_sq = gd_x ** 2 + gd_y ** 2

            q_rd += detj[:, None] * (
                (gc * l0) * (gn_x * gd_x[:, None] + gn_y * gd_y[:, None])
                + ((gc / l0) * d_pt + 2.0 * hist * (d_pt - 1.0))[:, None] * n_vec[None, :]
            )

            e_elas_tot += float(np.sum(detj * 0.5 * (s11 * e11 + s22 * e22 + s12 * g12)))
            e_frac_tot += float(np.sum(detj * gc * (0.5 * (d_pt ** 2) / l0 + 0.5 * l0 * gd_sq)))

        np.add.at(r_u_global, 2 * q_conn, q_ru[:, :, 0])
        np.add.at(r_u_global, 2 * q_conn + 1, q_ru[:, :, 1])
        np.add.at(r_d_global, q_conn, q_rd)

    # --- T3 vectorized ---
    if tris:
        t_eids = sorted(tris.keys())
        t_conn = np.array([[nid_to_idx[nid] for nid in tris[e]] for e in t_eids], dtype=np.int64)  # (Nt, 3)
        t_xy = xy_all[t_conn]
        t_u = u_all[t_conn]
        t_d = d_all[t_conn]
        t_davg = np.mean(t_d, axis=1)
        t_deg = (1.0 - t_davg) ** 2 + k_res

        n_vec = np.array([1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0], dtype=np.float64)
        dn = np.array([[-1.0, 1.0, 0.0], [-1.0, 0.0, 1.0]], dtype=np.float64)
        jac = np.einsum("ka,eaj->ekj", dn, t_xy)
        detj = jac[:, 0, 0] * jac[:, 1, 1] - jac[:, 0, 1] * jac[:, 1, 0]
        if np.any(detj <= 0.0):
            raise ValueError("Non-positive T3 Jacobian encountered")
        cjac = 0.5 * detj
        inv00 = jac[:, 1, 1] / detj
        inv01 = -jac[:, 0, 1] / detj
        inv10 = -jac[:, 1, 0] / detj
        inv11 = jac[:, 0, 0] / detj

        gn_x = inv00[:, None] * dn[0:1, :] + inv01[:, None] * dn[1:2, :]
        gn_y = inv10[:, None] * dn[0:1, :] + inv11[:, None] * dn[1:2, :]

        e11 = np.sum(gn_x * t_u[:, :, 0], axis=1)
        e22 = np.sum(gn_y * t_u[:, :, 1], axis=1)
        g12 = np.sum(gn_y * t_u[:, :, 0] + gn_x * t_u[:, :, 1], axis=1)

        s11 = t_deg * (c11 * e11 + c12 * e22)
        s22 = t_deg * (c12 * e11 + c11 * e22)
        s12 = t_deg * (c33 * g12)

        t_ru0 = cjac[:, None] * (gn_x * s11[:, None] + gn_y * s12[:, None])
        t_ru1 = cjac[:, None] * (gn_y * s22[:, None] + gn_x * s12[:, None])

        tr_e = e11 + e22
        e_pos = np.maximum(tr_e, 0.0)
        e12 = 0.5 * g12
        pos_m = 0.5 * c12 * (e_pos ** 2) + c33 * (e11 ** 2 + e22 ** 2 + 2.0 * (e12 ** 2))
        h_base = np.array([h_committed[(e, 1)] for e in t_eids], dtype=np.float64)
        hist = np.maximum(h_base, pos_m)
        for idx_e, e in enumerate(t_eids):
            h_trial_map[(e, 1)] = float(hist[idx_e])

        d_pt = t_d.dot(n_vec)
        gd_x = np.sum(gn_x * t_d, axis=1)
        gd_y = np.sum(gn_y * t_d, axis=1)
        gd_sq = gd_x ** 2 + gd_y ** 2

        t_rd = cjac[:, None] * (
            (gc * l0) * (gn_x * gd_x[:, None] + gn_y * gd_y[:, None])
            + ((gc / l0) * d_pt + 2.0 * hist * (d_pt - 1.0))[:, None] * n_vec[None, :]
        )

        e_elas_tot += float(np.sum(cjac * 0.5 * (s11 * e11 + s22 * e22 + s12 * g12)))
        e_frac_tot += float(np.sum(cjac * gc * (0.5 * (d_pt ** 2) / l0 + 0.5 * l0 * gd_sq)))

        np.add.at(r_u_global, 2 * t_conn, t_ru0)
        np.add.at(r_u_global, 2 * t_conn + 1, t_ru1)
        np.add.at(r_d_global, t_conn, t_rd)

    # U5 box-complementarity residuals on physical phase nodes only
    lam_vec = np.zeros(n, dtype=np.float64)
    branches = {}
    for idx, nid in enumerate(sorted_nids):
        if nid not in lb_by_nid:
            continue
        lam_v = float(lam_by_nid[nid])
        lam_vec[idx] = lam_v
        u5 = v3r2.u5_element_residual_and_tangent(
            float(d_by_nid[nid]), lam_v, float(lb_by_nid[nid]), float(ub_by_nid[nid]), pen_c=pen_c
        )
        phi_global[idx] = u5["phi"]
        branches[nid] = u5["branch"]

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

sl=SimpleNamespace(assemble_combined_system_residuals_fast=assemble_combined_system_residuals_fast)

def _compute_energy_direct(nodes, quads, tris, u_by_nid, d_by_nid, lb_by_nid, lam_by_nid, h_gp, props_mat):
    """Compute exact frozen UEL elastic + fracture energy directly via stage_l_full_scale."""
    p_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    ub1 = {n: 1.0 for n in p_nids}
    asm = sl.assemble_combined_system_residuals_fast(
        nodes, quads, tris, props_mat, u_by_nid, d_by_nid, h_gp, lb_by_nid, ub1, lam_by_nid, pen_c=1.0
    )
    ee = float(asm["e_elas_total"])
    ef = float(asm["e_frac_total"])
    return {"e_elastic_kNmm": ee, "e_fracture_kNmm": ef, "e_total_kNmm": ee + ef}
