#!/usr/bin/env python3
"""Energy-consistent H transfer projection (Priority 5) — reusable flag helper.

Replicates the constrained adjoint-KKT H projection prototype
(offline_energy_consistent_transfer.evaluate_energy_consistent_projection) as a reusable
function that operates on an already-built conforming receiver state (tr_state, tr_mech).

Intended to be enabled only via conforming_green_refiner.transfer_donor_state_to_conforming_mesh
with energy_consistent_h_projection=True. Default transfer path is unchanged when the flag is off.

Formula (same as the prototype):
  H(mu) = clip(H_interp - mu * s / w, max(POS_M, 0.85 H_interp), max(h_lb, 1.02 H_POS_M))
  bisect mu in [-5, +5] so the phase-field E_fr(d(H(mu))) matches the donor e_fracture_kNmm.
"""
from __future__ import annotations

from typing import Any, Dict, Tuple

import numpy as np

import offline_solver_harness as osh
import offline_energy_consistent_transfer as p5


def project_energy_consistent_gp_h(
    donor_state: Any,
    tr_state: Any,
    tr_mech: Dict[str, Any],
    *,
    n_bisect: int = 28,
    mu_bound: float = 5.0,
) -> Tuple[Dict[Tuple[int, int], float], Dict[str, Any]]:
    tr_mesh = tr_state.mesh
    phys = osh._VectorizedMeshPhysics(tr_mesh)
    nq4 = len(phys.q4_eids)
    nt3 = len(phys.t3_eids)
    h_interp_dict = tr_mech["transferred_history_raw_dict"]
    pos_dict = tr_mech["pos_m_dict"]

    hq4_interp = (
        np.array([[float(h_interp_dict[(e, g)]) for g in range(1, 5)] for e in phys.q4_eids], dtype=float)
        if nq4 else np.zeros((0, 4))
    )
    ht3_interp = np.array([float(h_interp_dict[(e, 1)]) for e in phys.t3_eids], dtype=float) if nt3 else np.zeros(0)
    pos_q4 = (
        np.array([[float(pos_dict[(e, g)]) for g in range(1, 5)] for e in phys.q4_eids], dtype=float)
        if nq4 else np.zeros((0, 4))
    )
    pos_t3 = np.array([float(pos_dict[(e, 1)]) for e in phys.t3_eids], dtype=float) if nt3 else np.zeros(0)

    hq4_posm = np.maximum(hq4_interp, pos_q4)
    ht3_posm = np.maximum(ht3_interp, pos_t3) if nt3 else np.zeros(0)

    d_init = np.array([tr_state.d_node[i + 1] for i in range(phys.nn)], dtype=float)
    lb0 = np.array([tr_state.d_lb[i + 1] for i in range(phys.nn)], dtype=float)
    ub0 = np.ones(phys.nn, dtype=float)

    tr_posm = tr_state.clone()
    tr_posm.gp_h = dict(tr_mech["consistent_history_dict"])
    sp_posm = osh.RealMixedReeqBackend().solve_fixed_load_reequilibration(tr_posm.clone())
    d_vec_ref = np.array([sp_posm.d_node[i + 1] for i in range(phys.nn)], dtype=float)

    w_q4, w_t3, s_q4, s_t3 = p5._compute_gp_weights_and_sens(phys, hq4_posm, ht3_posm, d_vec_ref)

    w_all = np.concatenate([w_q4.ravel(), w_t3.ravel()])
    s_all = np.concatenate([s_q4.ravel(), s_t3.ravel()])
    h_int_all = np.concatenate([hq4_interp.ravel(), ht3_interp.ravel()])
    pos_all = np.concatenate([pos_q4.ravel(), pos_t3.ravel()])
    h_posm_all = np.concatenate([hq4_posm.ravel(), ht3_posm.ravel()])

    h_lb_strict = np.maximum(pos_all, 0.85 * h_int_all)
    h_ub_strict = np.maximum(h_lb_strict, 1.02 * h_posm_all)
    target_efr = float(donor_state.e_fracture_kNmm)
    n_q4_gp = 4 * nq4

    def eval_efr_for_mu(mu: float) -> Tuple[float, np.ndarray]:
        h_vec = np.clip(h_int_all - mu * (s_all / np.maximum(w_all, 1e-18)), h_lb_strict, h_ub_strict)
        hq = h_vec[:n_q4_gp].reshape(nq4, 4) if nq4 else np.zeros((0, 4))
        ht = h_vec[n_q4_gp:] if nt3 else np.zeros(0)
        _, _, efr = phys.solve_phase(hq, ht, lb0, ub0, d_warm=d_init)
        return float(efr), h_vec

    efr_hi_mu, _ = eval_efr_for_mu(-mu_bound)
    efr_lo_mu, _ = eval_efr_for_mu(+mu_bound)
    lo_m, hi_m = -mu_bound, mu_bound
    for _ in range(n_bisect):
        mid = 0.5 * (lo_m + hi_m)
        efr_m, _ = eval_efr_for_mu(mid)
        if efr_m > target_efr:
            lo_m = mid
        else:
            hi_m = mid
    mu_star = 0.5 * (lo_m + hi_m)
    efr_opt, h_opt = eval_efr_for_mu(mu_star)

    gp_h_opt: Dict[Tuple[int, int], float] = {}
    pos = 0
    for eid in phys.q4_eids:
        for g in range(1, 5):
            gp_h_opt[(eid, g)] = float(h_opt[pos])
            pos += 1
    for eid in phys.t3_eids:
        gp_h_opt[(eid, 1)] = float(h_opt[pos])
        pos += 1

    rel_h_shift = float(np.linalg.norm(h_opt - h_int_all) / max(1e-18, np.linalg.norm(h_int_all)))
    info = {
        "mu_star": float(mu_star),
        "donor_e_fr_kNmm": target_efr,
        "achieved_e_fr_kNmm": float(efr_opt),
        "achievable_band_kNmm": [efr_hi_mu, efr_lo_mu],
        "rel_h_l2_change": rel_h_shift,
        "pos_m_satisfied_all_gps": bool(np.all(h_opt >= pos_all - 1e-12)),
        "lower_bound_satisfied_all_gps": bool(np.all(h_opt >= h_lb_strict - 1e-12)),
        "n_gps": int(h_opt.size),
    }
    return gp_h_opt, info
