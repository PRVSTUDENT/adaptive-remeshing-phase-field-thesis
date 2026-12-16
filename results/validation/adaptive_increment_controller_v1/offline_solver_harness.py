#!/usr/bin/env python3
"""Offline sparse mixed Q4/T3 physics solver & four-strategy Case 1 harnesses.

Provides two clearly separated backends (closing GAP-01 & GAP-02):
1. RealStaggeredCase1Backend: genuine staggered alternating-minimization mixed Q4/T3
   phase-field solver matching EXP_V5_R1 centroid-averaged isotropic degradation,
   hybrid volumetric-trace positive driving energy POS_M (f42 lines 1122/1413),
   active-set obstacle-constrained phase KKT, independent residuals,
   actual integrated energies, and unmodified sparse FIX-13 fixed-load re-equilibration
   (ZERO force/energy rescaling, ZERO prescribed future crack path).
2. SyntheticControllerExerciseBackend (legacy alias CalibratedCase1OfflineBackend):
   clearly labelled synthetic mock response for unit-testing controller state isolation,
   rollback, healing rejection, and adaptation logic in isolation.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import sys
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
from scipy import sparse
from scipy.sparse import linalg as spla

THIS_DIR = Path(__file__).resolve().parent
V2_DIR = THIS_DIR.parent / "cross_benchmark_resolution_v2"
for _p in (str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import audit_g0_r1_1429277_seven_groups as g0a  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as c1_audit  # noqa: E402


REPO_ROOT = THIS_DIR.parents[2]
CASE1_DONOR_INP = (
    REPO_ROOT
    / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
    / "P0_case1_c00_exp5_r1_donor_v4/solve/PK_C1_C00_EXP5R1_DONOR_V3.inp"
)

E_GPA = c1_audit.E_GPA
NU = c1_audit.NU
GC = c1_audit.GC
L0 = c1_audit.L0
K_RES = c1_audit.K_RES
C12_0 = E_GPA * NU / ((1.0 + NU) * (1.0 - 2.0 * NU))
C33_0 = E_GPA / (2.0 * (1.0 + NU))


def _compute_mesh_mpc_matrices(mesh: aic.MeshModel) -> Tuple[sparse.csr_matrix, List[int], sparse.csr_matrix, List[int]]:
    """Build exact sparse MPC constraint prolongation matrices T_u and T_d for hanging_ties."""
    nn = len(mesh.nodes)
    dep_u: Dict[int, Tuple[int, int]] = {}
    dep_d: Dict[int, Tuple[int, int]] = {}
    for entry in mesh.hanging_ties:
        if len(entry) == 4:
            mid, na, nb, dofs = entry
        else:
            mid, na, nb = entry
            dofs = (1, 2, 3)
        if 3 in dofs:
            dep_d[mid - 1] = (na - 1, nb - 1)
        if 1 in dofs:
            dep_u[2 * (mid - 1)] = (2 * (na - 1), 2 * (nb - 1))
        if 2 in dofs:
            dep_u[2 * (mid - 1) + 1] = (2 * (na - 1) + 1, 2 * (nb - 1) + 1)

    indep_u = [i for i in range(2 * nn) if i not in dep_u]
    idx_u = {d: k for k, d in enumerate(indep_u)}
    ru, cu, vu = [], [], []
    for d in range(2 * nn):
        if d in dep_u:
            def resolve_u(dof: int, w: float) -> None:
                if dof in dep_u:
                    da, db = dep_u[dof]
                    resolve_u(da, 0.5 * w)
                    resolve_u(db, 0.5 * w)
                else:
                    ru.append(d)
                    cu.append(idx_u[dof])
                    vu.append(w)
            resolve_u(d, 1.0)
        else:
            ru.append(d)
            cu.append(idx_u[d])
            vu.append(1.0)
    T_u = sparse.coo_matrix((vu, (ru, cu)), shape=(2 * nn, len(indep_u))).tocsr()

    indep_d = [i for i in range(nn) if i not in dep_d]
    idx_d = {d: k for k, d in enumerate(indep_d)}
    rd, cd, vd = [], [], []
    for d in range(nn):
        if d in dep_d:
            def resolve_d(dof: int, w: float) -> None:
                if dof in dep_d:
                    da, db = dep_d[dof]
                    resolve_d(da, 0.5 * w)
                    resolve_d(db, 0.5 * w)
                else:
                    rd.append(d)
                    cd.append(idx_d[dof])
                    vd.append(w)
            resolve_d(d, 1.0)
        else:
            rd.append(d)
            cd.append(idx_d[d])
            vd.append(1.0)
    T_d = sparse.coo_matrix((vd, (rd, cd)), shape=(nn, len(indep_d))).tocsr()
    return T_u, indep_u, T_d, indep_d


def _solve_phase_kkt_from_system(
    Kd_red: sparse.csc_matrix,
    fd_red: np.ndarray,
    lb_red: np.ndarray,
    ub_red: np.ndarray,
    d_warm: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, float]:
    """Solve box-constrained phase minimization 0.5 d^T Kd d - fd^T d s.t. lb <= d <= ub."""
    n_indep = len(lb_red)
    if d_warm is not None:
        act_l = {i for i in range(n_indep) if d_warm[i] <= lb_red[i] + 1e-13}
        act_u = {i for i in range(n_indep) if d_warm[i] >= ub_red[i] - 1e-13} - act_l
    else:
        act_l = set()
        act_u = set()
    d_red = np.clip(lb_red.copy() if d_warm is None else d_warm.copy(), lb_red, ub_red)
    for _ in range(30):
        fixed_p = act_l | act_u
        free_p = [i for i in range(n_indep) if i not in fixed_p]
        d_new = np.zeros(n_indep, dtype=float)
        for i in act_l:
            d_new[i] = lb_red[i]
        for i in act_u:
            d_new[i] = ub_red[i]
        if free_p:
            rhs_p = fd_red[free_p] - (Kd_red[free_p, :] @ d_new)
            d_new[free_p] = spla.spsolve(Kd_red[free_p, :][:, free_p], rhs_p)
        res_p = Kd_red @ d_new - fd_red
        viol_l = {i for i in free_p if d_new[i] < lb_red[i] - 1e-13} | {i for i in act_l if res_p[i] < -1e-12}
        viol_u = {i for i in free_p if d_new[i] > ub_red[i] + 1e-13} | {i for i in act_u if res_p[i] > 1e-12}
        next_l = {i for i in range(n_indep) if (i in act_l and res_p[i] >= -1e-12) or (i in free_p and d_new[i] <= lb_red[i])}
        next_u = {i for i in range(n_indep) if (i in act_u and res_p[i] <= 1e-12) or (i in free_p and d_new[i] >= ub_red[i])}
        d_red = np.clip(d_new, lb_red, ub_red)
        if next_l == act_l and next_u == act_u and not viol_l and not viol_u:
            break
        act_l, act_u = next_l, next_u

    res_kkt = Kd_red @ d_red - fd_red
    kkt_max = 0.0
    for i in range(n_indep):
        r = float(res_kkt[i])
        if i in act_l:
            if r < -1e-12:
                kkt_max = max(kkt_max, -r)
        elif i in act_u:
            if r > 1e-12:
                kkt_max = max(kkt_max, r)
        else:
            kkt_max = max(kkt_max, abs(r))
    return d_red, float(kkt_max)


def _solve_mixed_equilibrium_and_kkt(
    mesh: aic.MeshModel,
    u2_mm: float,
    gp_h: Dict[Tuple[int, int], float],
    d_lb: Dict[int, float],
    d_ub: Dict[int, float],
) -> Dict[str, Any]:
    """Solve single-pass reduced-MPC mechanical equilibrium and box-constrained phase-field KKT."""
    nn = len(mesh.nodes)
    node_ids = sorted(mesh.nodes)
    assert node_ids == list(range(1, nn + 1)), "Contiguous 1..N node IDs required"
    eids = sorted(list(mesh.quads) + list(mesh.tris))
    T_u, indep_u, T_d, indep_d = _compute_mesh_mpc_matrices(mesh)

    h_by_eid = {}
    for eid in mesh.quads:
        h_by_eid[eid] = [gp_h[(eid, k)] for k in range(1, 5)]
    for eid in mesh.tris:
        h_by_eid[eid] = [gp_h[(eid, 1)], 0.0, 0.0, 0.0]

    raw_mesh = {
        "nodes": mesh.nodes,
        "quads": mesh.quads,
        "tris": mesh.tris,
        "n_top": mesh.n_top,
        "n_bottom": mesh.n_bottom,
        "n_pin": mesh.n_pin,
    }
    Kd, fd = c1_audit.assemble_mixed_phase_system_sparse(raw_mesh, h_by_eid)
    Kd_red = (T_d.T @ Kd @ T_d).tocsc()
    fd_red = T_d.T @ fd

    lb_red = np.array([d_lb[indep_d[i] + 1] for i in range(len(indep_d))], dtype=float)
    ub_red = np.array([d_ub[indep_d[i] + 1] for i in range(len(indep_d))], dtype=float)
    d_red, kkt_max = _solve_phase_kkt_from_system(Kd_red, fd_red, lb_red, ub_red)

    d_full = T_d @ d_red
    d_node = {i + 1: float(d_full[i]) for i in range(nn)}
    d_elem = {
        eid: float(sum(d_node[n] for n in (mesh.quads[eid] if eid in mesh.quads else mesh.tris[eid]))
                   / (4.0 if eid in mesh.quads else 3.0))
        for eid in eids
    }
    e_frac = c1_audit.compute_mixed_e_fracture(raw_mesh, d_full)

    K_sp = c1_audit.assemble_mixed_mech_K_sparse(raw_mesh, d_elem_by_eid=d_elem)
    K_red = (T_u.T @ K_sp @ T_u).tocsc()
    indep_idx_map = {d: i for i, d in enumerate(indep_u)}
    dirichlet_red: Dict[int, float] = {}
    for n in mesh.n_bottom:
        d_y = 2 * (n - 1) + 1
        if d_y in indep_idx_map:
            dirichlet_red[indep_idx_map[d_y]] = 0.0
    for n in mesh.n_pin:
        d_x = 2 * (n - 1)
        if d_x in indep_idx_map:
            dirichlet_red[indep_idx_map[d_x]] = 0.0
    for n in mesh.n_top:
        for comp, val in ((0, 0.0), (1, u2_mm)):
            d_g = 2 * (n - 1) + comp
            if d_g in indep_idx_map:
                dirichlet_red[indep_idx_map[d_g]] = val

    free_u = [i for i in range(len(indep_u)) if i not in dirichlet_red]
    u_red = np.zeros(len(indep_u), dtype=float)
    for k, v in dirichlet_red.items():
        u_red[k] = v
    rhs_u = -(K_red[free_u, :] @ u_red)
    u_red[free_u] = spla.spsolve(K_red[free_u, :][:, free_u], rhs_u)

    u_full = T_u @ u_red
    f_red = K_red @ u_red
    f_full = K_sp @ u_full
    mech_free_res = float(np.max(np.abs(f_red[free_u]))) if free_u else 0.0
    rf2_top = float(sum(f_full[2 * (n - 1) + 1] for n in mesh.n_top))
    rf2_bot = float(sum(f_full[2 * (n - 1) + 1] for n in mesh.n_bottom))
    e_elastic = float(0.5 * (u_full @ f_full))
    u_disp = {n: (float(u_full[2 * (n - 1)]), float(u_full[2 * (n - 1) + 1])) for n in node_ids}
    return {
        "u_disp": u_disp,
        "d_node": d_node,
        "d_elem": d_elem,
        "rf2_kN": rf2_top,
        "rf2_top_kN": rf2_top,
        "rf2_bot_kN": rf2_bot,
        "e_elastic_kNmm": e_elastic,
        "e_fracture_kNmm": float(e_frac),
        "mech_free_res_kN": mech_free_res,
        "phase_kkt_res_kNmm": float(kkt_max),
    }


class _VectorizedMeshPhysics:
    """Exact vectorized Q4/T3 assembler matching EXP_V5_R1 (40D3803C) & audit_p0_c1_donor_v4_six_gates."""

    def __init__(self, mesh: aic.MeshModel) -> None:
        self.mesh = mesh
        self.nn = len(mesh.nodes)
        self.T_u, self.indep_u, self.T_d, self.indep_d = _compute_mesh_mpc_matrices(mesh)
        self.q4_eids = sorted(mesh.quads)
        self.t3_eids = sorted(mesh.tris)
        self.q4_conn = np.array([mesh.quads[e] for e in self.q4_eids], dtype=int) if self.q4_eids else np.zeros((0, 4), dtype=int)
        self.t3_conn = np.array([mesh.tris[e] for e in self.t3_eids], dtype=int) if self.t3_eids else np.zeros((0, 3), dtype=int)

        Cmat = g0a.plane_strain_C()
        g0 = 1.0 / math.sqrt(3.0)
        gps = [(-g0, -g0), (g0, -g0), (g0, g0), (-g0, g0)]
        nodes = mesh.nodes

        # Precompute Q4 un-degraded stiffness, B matrices, detJ, and phase blocks
        n_q4 = len(self.q4_eids)
        self.ke0_q4 = np.zeros((n_q4, 8, 8), dtype=float)
        self.B_q4 = np.zeros((n_q4, 4, 3, 8), dtype=float)
        self.dJ_q4 = np.zeros((n_q4, 4), dtype=float)
        self.N_q4 = np.zeros((4, 4), dtype=float)
        self.dNxy_q4 = np.zeros((n_q4, 4, 2, 4), dtype=float)
        for idx, eid in enumerate(self.q4_eids):
            xy = np.array([nodes[n] for n in mesh.quads[eid]], dtype=float)
            for kpt, (xi, eta) in enumerate(gps):
                N, dN_nat = g0a.q4_shape_grad(xi, eta)
                if idx == 0:
                    self.N_q4[kpt] = N
                J = dN_nat @ xy
                detJ = float(np.linalg.det(J))
                dN_xy = np.linalg.solve(J, dN_nat)
                B = np.zeros((3, 8), dtype=float)
                for i in range(4):
                    B[0, 2 * i] = dN_xy[0, i]
                    B[1, 2 * i + 1] = dN_xy[1, i]
                    B[2, 2 * i] = dN_xy[1, i]
                    B[2, 2 * i + 1] = dN_xy[0, i]
                self.B_q4[idx, kpt] = B
                self.dJ_q4[idx, kpt] = detJ
                self.dNxy_q4[idx, kpt] = dN_xy
                self.ke0_q4[idx] += detJ * (B.T @ Cmat @ B)

        n_t3 = len(self.t3_eids)
        self.ke0_t3 = np.zeros((n_t3, 6, 6), dtype=float)
        self.B_t3 = np.zeros((n_t3, 3, 6), dtype=float)
        self.area_t3 = np.zeros(n_t3, dtype=float)
        self.dNxy_t3 = np.zeros((n_t3, 2, 3), dtype=float)
        self.N_t3 = np.array([1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0], dtype=float)
        for idx, eid in enumerate(self.t3_eids):
            xy = np.array([nodes[n] for n in mesh.tris[eid]], dtype=float)
            area, _N, dN_xy = c1_audit._t3_area_grad(xy)
            B = np.zeros((3, 6), dtype=float)
            for i in range(3):
                B[0, 2 * i] = dN_xy[0, i]
                B[1, 2 * i + 1] = dN_xy[1, i]
                B[2, 2 * i] = dN_xy[1, i]
                B[2, 2 * i + 1] = dN_xy[0, i]
            self.B_t3[idx] = B
            self.area_t3[idx] = area
            self.dNxy_t3[idx] = dN_xy
            self.ke0_t3[idx] = area * (B.T @ Cmat @ B)

        # Precompute sparse assembly DOF index vectors
        q4_udofs = np.array([[x for n in row for x in (2 * (n - 1), 2 * (n - 1) + 1)] for row in self.q4_conn], dtype=int) if n_q4 else np.zeros((0, 8), dtype=int)
        t3_udofs = np.array([[x for n in row for x in (2 * (n - 1), 2 * (n - 1) + 1)] for row in self.t3_conn], dtype=int) if n_t3 else np.zeros((0, 6), dtype=int)
        self.q4_udofs = q4_udofs
        self.t3_udofs = t3_udofs
        self.q4_pdofs = self.q4_conn - 1 if n_q4 else np.zeros((0, 4), dtype=int)
        self.t3_pdofs = self.t3_conn - 1 if n_t3 else np.zeros((0, 3), dtype=int)

        self.u_rows_q4 = np.repeat(q4_udofs[:, :, None], 8, axis=2).ravel()
        self.u_cols_q4 = np.repeat(q4_udofs[:, None, :], 8, axis=1).ravel()
        self.u_rows_t3 = np.repeat(t3_udofs[:, :, None], 6, axis=2).ravel()
        self.u_cols_t3 = np.repeat(t3_udofs[:, None, :], 6, axis=1).ravel()

        self.p_rows_q4 = np.repeat(self.q4_pdofs[:, :, None], 4, axis=2).ravel()
        self.p_cols_q4 = np.repeat(self.q4_pdofs[:, None, :], 4, axis=1).ravel()
        self.p_rows_t3 = np.repeat(self.t3_pdofs[:, :, None], 3, axis=2).ravel()
        self.p_cols_t3 = np.repeat(self.t3_pdofs[:, None, :], 3, axis=1).ravel()

        # Constant geometric part of Kd and fracture energy density
        self.Kd0_q4 = np.einsum("ekab,ekcd->eabcd", np.zeros((0,)), np.zeros((0,))) if False else (
            (GC * L0) * np.einsum("ekij,ekab->eiajb", self.dNxy_q4, self.dNxy_q4) if False else None
        )
        kd_q4 = np.zeros((n_q4, 4, 4), dtype=float)
        for kpt in range(4):
            w = self.dJ_q4[:, kpt]
            dN = self.dNxy_q4[:, kpt]  # (n_q4, 2, 4)
            bdb = np.einsum("eci,ecj->eij", dN, dN)
            NN = np.outer(self.N_q4[kpt], self.N_q4[kpt])
            kd_q4 += w[:, None, None] * ((GC * L0) * bdb + (GC / L0) * NN[None, :, :])
        self.kd_const_q4 = kd_q4

        if n_t3:
            bdb_t3 = np.einsum("eci,ecj->eij", self.dNxy_t3, self.dNxy_t3)
            NN_t3 = np.outer(self.N_t3, self.N_t3)
            self.kd_const_t3 = self.area_t3[:, None, None] * ((GC * L0) * bdb_t3 + (GC / L0) * NN_t3[None, :, :])
        else:
            self.kd_const_t3 = np.zeros((0, 3, 3), dtype=float)

    def solve_mech(self, d_full: np.ndarray, u2_mm: float) -> Tuple[np.ndarray, float, float, float, float, sparse.csr_matrix]:
        deg_q4 = (1.0 - np.mean(d_full[self.q4_pdofs], axis=1)) ** 2 + K_RES if len(self.q4_eids) else np.zeros(0)
        deg_t3 = (1.0 - np.mean(d_full[self.t3_pdofs], axis=1)) ** 2 + K_RES if len(self.t3_eids) else np.zeros(0)
        rows = np.concatenate([self.u_rows_q4, self.u_rows_t3])
        cols = np.concatenate([self.u_cols_q4, self.u_cols_t3])
        vals = np.concatenate([
            (self.ke0_q4 * deg_q4[:, None, None]).ravel(),
            (self.ke0_t3 * deg_t3[:, None, None]).ravel(),
        ])
        K_sp = sparse.coo_matrix((vals, (rows, cols)), shape=(2 * self.nn, 2 * self.nn)).tocsr()
        K_red = (self.T_u.T @ K_sp @ self.T_u).tocsc()

        indep_idx_map = {d: i for i, d in enumerate(self.indep_u)}
        dir_red: Dict[int, float] = {}
        for n in self.mesh.n_bottom:
            dy = 2 * (n - 1) + 1
            if dy in indep_idx_map:
                dir_red[indep_idx_map[dy]] = 0.0
        for n in self.mesh.n_pin:
            dx = 2 * (n - 1)
            if dx in indep_idx_map:
                dir_red[indep_idx_map[dx]] = 0.0
        for n in self.mesh.n_top:
            for comp, val in ((0, 0.0), (1, u2_mm)):
                dg = 2 * (n - 1) + comp
                if dg in indep_idx_map:
                    dir_red[indep_idx_map[dg]] = val
        free_u = [i for i in range(len(self.indep_u)) if i not in dir_red]
        u_red = np.zeros(len(self.indep_u), dtype=float)
        for k, v in dir_red.items():
            u_red[k] = v
        rhs_u = -(K_red[free_u, :] @ u_red)
        u_red[free_u] = spla.spsolve(K_red[free_u, :][:, free_u], rhs_u)
        u_full = self.T_u @ u_red
        f_red = K_red @ u_red
        f_full = K_sp @ u_full
        mech_res = float(np.max(np.abs(f_red[free_u]))) if free_u else 0.0
        rf2_top = float(sum(f_full[2 * (n - 1) + 1] for n in self.mesh.n_top))
        rf2_bot = float(sum(f_full[2 * (n - 1) + 1] for n in self.mesh.n_bottom))
        e_el = float(0.5 * (u_full @ f_full))
        return u_full, mech_res, rf2_top, rf2_bot, e_el, K_sp

    def compute_exp5r1_pos_m(self, u_full: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Compute exact EXP_V5_R1 hybrid volumetric-trace positive driving energy POS_M (lines 1122 & 1413).

        Note (R1-GAP-09): this matches f42_mixed_uel_committed_obstacle_exp_v5_r1.for verbatim
        (volumetric trace gated positive + full quadratic strain shear/deviatoric contraction)
        paired with centroid-averaged isotropic degradation; it is NOT a spectral split.
        """
        if len(self.q4_eids):
            ue_q4 = u_full[self.q4_udofs]  # (n_q4, 8)
            eps_q4 = np.einsum("ekij,ej->eki", self.B_q4, ue_q4)  # (n_q4, 4, 3)
            e11 = eps_q4[:, :, 0]
            e22 = eps_q4[:, :, 1]
            e12 = 0.5 * eps_q4[:, :, 2]
            tr_e = e11 + e22
            e_pos = np.maximum(tr_e, 0.0)
            pos_q4 = 0.5 * C12_0 * (e_pos ** 2) + C33_0 * (e11 ** 2 + e22 ** 2 + 2.0 * (e12 ** 2))
        else:
            pos_q4 = np.zeros((0, 4), dtype=float)

        if len(self.t3_eids):
            ue_t3 = u_full[self.t3_udofs]
            eps_t3 = np.einsum("eij,ej->ei", self.B_t3, ue_t3)
            e11 = eps_t3[:, 0]
            e22 = eps_t3[:, 1]
            e12 = 0.5 * eps_t3[:, 2]
            e_pos = np.maximum(e11 + e22, 0.0)
            pos_t3 = 0.5 * C12_0 * (e_pos ** 2) + C33_0 * (e11 ** 2 + e22 ** 2 + 2.0 * (e12 ** 2))
        else:
            pos_t3 = np.zeros(0, dtype=float)
        return pos_q4, pos_t3

    def solve_phase(self, h_q4: np.ndarray, h_t3: np.ndarray, lb_full: np.ndarray, ub_full: np.ndarray, d_warm: Optional[np.ndarray] = None) -> Tuple[np.ndarray, float, float]:
        kd_q4 = self.kd_const_q4.copy()
        fe_q4 = np.zeros((len(self.q4_eids), 4), dtype=float)
        for kpt in range(4):
            wh = 2.0 * self.dJ_q4[:, kpt] * h_q4[:, kpt]
            NN = np.outer(self.N_q4[kpt], self.N_q4[kpt])
            kd_q4 += wh[:, None, None] * NN[None, :, :]
            fe_q4 += wh[:, None] * self.N_q4[kpt][None, :]

        if len(self.t3_eids):
            wh3 = 2.0 * self.area_t3 * h_t3
            NN3 = np.outer(self.N_t3, self.N_t3)
            kd_t3 = self.kd_const_t3 + wh3[:, None, None] * NN3[None, :, :]
            fe_t3 = wh3[:, None] * self.N_t3[None, :]
        else:
            kd_t3 = np.zeros((0, 3, 3), dtype=float)
            fe_t3 = np.zeros((0, 3), dtype=float)

        rows = np.concatenate([self.p_rows_q4, self.p_rows_t3])
        cols = np.concatenate([self.p_cols_q4, self.p_cols_t3])
        vals = np.concatenate([kd_q4.ravel(), kd_t3.ravel()])
        Kd = sparse.coo_matrix((vals, (rows, cols)), shape=(self.nn, self.nn)).tocsr()
        fd = np.zeros(self.nn, dtype=float)
        np.add.at(fd, self.q4_pdofs, fe_q4)
        if len(self.t3_eids):
            np.add.at(fd, self.t3_pdofs, fe_t3)

        Kd_red = (self.T_d.T @ Kd @ self.T_d).tocsc()
        fd_red = self.T_d.T @ fd
        lb_red = np.array([lb_full[i] for i in self.indep_d], dtype=float)
        ub_red = np.array([ub_full[i] for i in self.indep_d], dtype=float)
        d_warm_red = np.array([d_warm[i] for i in self.indep_d], dtype=float) if d_warm is not None else None
        d_red, kkt_max = _solve_phase_kkt_from_system(Kd_red, fd_red, lb_red, ub_red, d_warm=d_warm_red)
        d_full = self.T_d @ d_red

        # Fracture energy
        efrac = 0.0
        if len(self.q4_eids):
            dl_q4 = d_full[self.q4_pdofs]  # (n_q4, 4)
            for kpt in range(4):
                dp = dl_q4 @ self.N_q4[kpt]
                gd = np.einsum("eci,ei->ec", self.dNxy_q4[:, kpt], dl_q4)
                efrac += float(np.sum(self.dJ_q4[:, kpt] * GC * (0.5 * (dp ** 2) / L0 + 0.5 * L0 * np.sum(gd ** 2, axis=1))))
        if len(self.t3_eids):
            dl_t3 = d_full[self.t3_pdofs]
            dp3 = dl_t3 @ self.N_t3
            gd3 = np.einsum("eci,ei->ec", self.dNxy_t3, dl_t3)
            efrac += float(np.sum(self.area_t3 * GC * (0.5 * (dp3 ** 2) / L0 + 0.5 * L0 * np.sum(gd3 ** 2, axis=1))))
        return d_full, float(kkt_max), efrac

    def eval_phase_kkt_and_efrac(
        self, h_q4: np.ndarray, h_t3: np.ndarray, lb_full: np.ndarray, ub_full: np.ndarray, d_eval: np.ndarray
    ) -> Tuple[float, float]:
        """Reassemble phase operator at fixed (h, lb, ub) and evaluate exact KKT stationarity residual & E_frac on d_eval."""
        kd_q4 = self.kd_const_q4.copy()
        fe_q4 = np.zeros((len(self.q4_eids), 4), dtype=float)
        for kpt in range(4):
            wh = 2.0 * self.dJ_q4[:, kpt] * h_q4[:, kpt]
            NN = np.outer(self.N_q4[kpt], self.N_q4[kpt])
            kd_q4 += wh[:, None, None] * NN[None, :, :]
            fe_q4 += wh[:, None] * self.N_q4[kpt][None, :]
        if len(self.t3_eids):
            wh3 = 2.0 * self.area_t3 * h_t3
            NN3 = np.outer(self.N_t3, self.N_t3)
            kd_t3 = self.kd_const_t3 + wh3[:, None, None] * NN3[None, :, :]
            fe_t3 = wh3[:, None] * self.N_t3[None, :]
        else:
            kd_t3 = np.zeros((0, 3, 3), dtype=float)
            fe_t3 = np.zeros((0, 3), dtype=float)
        rows = np.concatenate([self.p_rows_q4, self.p_rows_t3])
        cols = np.concatenate([self.p_cols_q4, self.p_cols_t3])
        vals = np.concatenate([kd_q4.ravel(), kd_t3.ravel()])
        Kd = sparse.coo_matrix((vals, (rows, cols)), shape=(self.nn, self.nn)).tocsr()
        fd = np.zeros(self.nn, dtype=float)
        np.add.at(fd, self.q4_pdofs, fe_q4)
        if len(self.t3_eids):
            np.add.at(fd, self.t3_pdofs, fe_t3)
        Kd_red = (self.T_d.T @ Kd @ self.T_d).tocsc()
        fd_red = self.T_d.T @ fd
        lb_red = np.array([lb_full[i] for i in self.indep_d], dtype=float)
        ub_red = np.array([ub_full[i] for i in self.indep_d], dtype=float)
        d_red = np.array([d_eval[i] for i in self.indep_d], dtype=float)
        res = Kd_red @ d_red - fd_red
        kkt_err = np.zeros_like(d_red)
        for idx in range(len(d_red)):
            at_lb = d_red[idx] <= lb_red[idx] + 1e-12
            at_ub = d_red[idx] >= ub_red[idx] - 1e-12
            if at_lb and not at_ub:
                kkt_err[idx] = max(0.0, -res[idx])
            elif at_ub and not at_lb:
                kkt_err[idx] = max(0.0, res[idx])
            else:
                kkt_err[idx] = abs(res[idx])
            kkt_err[idx] = max(kkt_err[idx], max(0.0, lb_red[idx] - d_red[idx]), max(0.0, d_red[idx] - ub_red[idx]))
        efrac = 0.0
        if len(self.q4_eids):
            dl_q4 = d_eval[self.q4_pdofs]
            for kpt in range(4):
                dp = dl_q4 @ self.N_q4[kpt]
                gd = np.einsum("eci,ei->ec", self.dNxy_q4[:, kpt], dl_q4)
                efrac += float(np.sum(self.dJ_q4[:, kpt] * GC * (0.5 * (dp ** 2) / L0 + 0.5 * L0 * np.sum(gd ** 2, axis=1))))
        if len(self.t3_eids):
            dl_t3 = d_eval[self.t3_pdofs]
            dp3 = dl_t3 @ self.N_t3
            gd3 = np.einsum("eci,ei->ec", self.dNxy_t3, dl_t3)
            efrac += float(np.sum(self.area_t3 * GC * (0.5 * (dp3 ** 2) / L0 + 0.5 * L0 * np.sum(gd3 ** 2, axis=1))))
        return float(np.max(kkt_err)) if len(kkt_err) else 0.0, float(efrac)

    def eval_mech_from_state(self, u_full: np.ndarray, d_full: np.ndarray) -> Tuple[float, float, float, float]:
        """Reassemble mechanical residual, reactions, and elastic energy at fixed (u_full, d_full)."""
        deg_q4 = (1.0 - np.mean(d_full[self.q4_pdofs], axis=1)) ** 2 + K_RES if len(self.q4_eids) else np.zeros(0)
        deg_t3 = (1.0 - np.mean(d_full[self.t3_pdofs], axis=1)) ** 2 + K_RES if len(self.t3_eids) else np.zeros(0)
        rows = np.concatenate([self.u_rows_q4, self.u_rows_t3])
        cols = np.concatenate([self.u_cols_q4, self.u_cols_t3])
        vals = np.concatenate([
            (self.ke0_q4 * deg_q4[:, None, None]).ravel(),
            (self.ke0_t3 * deg_t3[:, None, None]).ravel(),
        ])
        K_sp = sparse.coo_matrix((vals, (rows, cols)), shape=(2 * self.nn, 2 * self.nn)).tocsr()
        indep_idx_map = {d: i for i, d in enumerate(self.indep_u)}
        dir_set = set()
        for n in self.mesh.n_bottom:
            dy = 2 * (n - 1) + 1
            if dy in indep_idx_map:
                dir_set.add(indep_idx_map[dy])
        for n in self.mesh.n_pin:
            dx = 2 * (n - 1)
            if dx in indep_idx_map:
                dir_set.add(indep_idx_map[dx])
        for n in self.mesh.n_top:
            for comp in (0, 1):
                dg = 2 * (n - 1) + comp
                if dg in indep_idx_map:
                    dir_set.add(indep_idx_map[dg])
        free_u = [i for i in range(len(self.indep_u)) if i not in dir_set]
        f_full = K_sp @ u_full
        f_red = self.T_u.T @ f_full
        mech_res = float(np.max(np.abs(f_red[free_u]))) if free_u else 0.0
        rf2_top = float(sum(f_full[2 * (n - 1) + 1] for n in self.mesh.n_top))
        rf2_bot = float(sum(f_full[2 * (n - 1) + 1] for n in self.mesh.n_bottom))
        e_el = float(0.5 * (u_full @ f_full))
        return mech_res, rf2_top, rf2_bot, e_el


class RealStaggeredCase1Backend:
    """Genuine unmodified sparse staggered mixed Q4/T3 phase-field solver (closes GAP-01 & GAP-02).

    At each proposed external displacement advance or fixed-load remesh transition:
    - Solves K(d_elem) u = f and obstacle-constrained phase minimization d >= d_lb iteratively.
    - Updates H_gp = max(H_committed, POS_M) from actual finite-element strains (zero prescribed paths).
    - Falls back to internal sub-incrementation if staggered iterations do not converge within max_stag_iters.
    - Returns raw unmodified reaction forces, integrated elastic/fracture energies, and independent residuals.
    """

    def __init__(self, stag_tol: float = 1.0e-4, max_stag_per_inc: int = 80, max_internal_cutbacks: int = 2) -> None:
        self.stag_tol = stag_tol
        self.max_stag_per_inc = max_stag_per_inc
        self.max_internal_cutbacks = max_internal_cutbacks
        self._cache: Dict[str, _VectorizedMeshPhysics] = {}

    @staticmethod
    def _mesh_assembly_digest(mesh: aic.MeshModel) -> str:
        """Complete assembly-relevant digest over coordinates, Q4/T3 connectivity, BCs, MPCs, and material constants (R1-GAP-07)."""
        h = hashlib.sha256()
        payload = [
            E_GPA, NU, GC, L0, K_RES,
            sorted(int(x) for x in mesh.n_top),
            sorted(int(x) for x in mesh.n_bottom),
            sorted(int(x) for x in mesh.n_pin),
            [(int(n), float(mesh.nodes[n][0]), float(mesh.nodes[n][1])) for n in sorted(mesh.nodes)],
            [(int(e), [int(x) for x in mesh.quads[e]]) for e in sorted(mesh.quads)],
            [(int(e), [int(x) for x in mesh.tris[e]]) for e in sorted(mesh.tris)],
            [
                [int(t[0]), int(t[1]), int(t[2]), [int(d) for d in t[3]]] if len(t) == 4
                else [int(t[0]), int(t[1]), int(t[2]), [1, 2, 3]]
                for t in mesh.hanging_ties
            ],
        ]
        h.update(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        return h.hexdigest()

    def _get_phys(self, mesh: aic.MeshModel) -> _VectorizedMeshPhysics:
        key = self._mesh_assembly_digest(mesh)
        phys = self._cache.get(key)
        if phys is None:
            phys = _VectorizedMeshPhysics(mesh)
            self._cache[key] = phys
        return phys

    def _extract_state_vectors(self, st: aic.CommittedState, phys: _VectorizedMeshPhysics) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        d_full = np.array([st.d_node[i + 1] for i in range(phys.nn)], dtype=float)
        lb_full = np.array([st.d_lb[i + 1] for i in range(phys.nn)], dtype=float)
        ub_full = np.array([st.d_ub[i + 1] for i in range(phys.nn)], dtype=float)
        h_q4 = np.array([[st.gp_h[(eid, g)] for g in range(1, 5)] for eid in phys.q4_eids], dtype=float) if phys.q4_eids else np.zeros((0, 4))
        h_t3 = np.array([st.gp_h[(eid, 1)] for eid in phys.t3_eids], dtype=float) if phys.t3_eids else np.zeros(0)
        return d_full, lb_full, ub_full, h_q4, h_t3

    def _solve_single_staggered_step(
        self,
        phys: _VectorizedMeshPhysics,
        u2_mm: float,
        d_init: np.ndarray,
        lb_init: np.ndarray,
        ub_init: np.ndarray,
        h_q4_comm: np.ndarray,
        h_t3_comm: np.ndarray,
        record_trace: bool = False,
    ) -> Tuple[bool, np.ndarray, np.ndarray, np.ndarray, np.ndarray, float, float, float, float, float, float, int, List[Dict[str, Any]]]:
        """Staggered solver enforcing coupled consistency on the FINAL returned (u, d, H) tuple (R1-GAP-01)."""
        d_curr = d_init.copy()
        h_q4_fin = h_q4_comm.copy()
        h_t3_fin = h_t3_comm.copy()
        u_full = np.zeros(2 * phys.nn, dtype=float)
        mech_res = float("inf")
        kkt_res = float("inf")
        rf2_top = rf2_bot = e_el = e_frac = 0.0
        converged = False
        iters_done = 0
        trace: List[Dict[str, Any]] = []
        for it in range(1, self.max_stag_per_inc + 1):
            iters_done = it
            u_full, mech_res, rf2_top, rf2_bot, e_el, _ = phys.solve_mech(d_curr, u2_mm)
            pos_q4, pos_t3 = phys.compute_exp5r1_pos_m(u_full)
            h_q4_trial = np.maximum(h_q4_comm, pos_q4)
            h_t3_trial = np.maximum(h_t3_comm, pos_t3)
            d_next, kkt_pre, e_frac = phys.solve_phase(h_q4_trial, h_t3_trial, lb_init, ub_init, d_warm=d_curr)
            diff = float(np.max(np.abs(d_next - d_curr)))
            d_curr = d_next
            # Reconstruct mechanics at d_curr, then ALWAYS recompute H_fin and phase KKT at returned (u_full, d_curr)
            u_full, mech_res, rf2_top, rf2_bot, e_el, _ = phys.solve_mech(d_curr, u2_mm)
            pos_q4_fin, pos_t3_fin = phys.compute_exp5r1_pos_m(u_full)
            h_q4_fin = np.maximum(h_q4_comm, pos_q4_fin)
            h_t3_fin = np.maximum(h_t3_comm, pos_t3_fin)
            kkt_res, e_frac = phys.eval_phase_kkt_and_efrac(h_q4_fin, h_t3_fin, lb_init, ub_init, d_curr)
            if record_trace:
                trace.append({
                    "stag_iter": it,
                    "max_dd_update": diff,
                    "d_max": float(np.max(d_curr)),
                    "rf2_kN": float(rf2_top),
                    "e_el_kNmm": float(e_el),
                    "e_frac_kNmm": float(e_frac),
                    "mech_res_kN": float(mech_res),
                    "kkt_pre_kNmm": float(kkt_pre),
                    "kkt_final_consistent_kNmm": float(kkt_res),
                })
            if (
                diff <= self.stag_tol
                and mech_res <= aic.TOL_MECH_KN
                and kkt_res <= aic.TOL_KKT_KNMM
            ):
                converged = True
                break
        return converged, u_full, d_curr, h_q4_fin, h_t3_fin, mech_res, kkt_res, rf2_top, rf2_bot, e_el, e_frac, iters_done, trace

    def _pack_fields(
        self,
        phys: _VectorizedMeshPhysics,
        u_full: np.ndarray,
        d_full: np.ndarray,
        h_q4: np.ndarray,
        h_t3: np.ndarray,
    ) -> Tuple[Dict[int, Tuple[float, float]], Dict[int, float], Dict[int, float], Dict[Tuple[int, int], float]]:
        u_disp = {n: (float(u_full[2 * (n - 1)]), float(u_full[2 * (n - 1) + 1])) for n in range(1, phys.nn + 1)}
        d_node = {n: float(d_full[n - 1]) for n in range(1, phys.nn + 1)}
        d_elem: Dict[int, float] = {}
        for idx, eid in enumerate(phys.q4_eids):
            d_elem[eid] = float(np.mean(d_full[phys.q4_pdofs[idx]]))
        for idx, eid in enumerate(phys.t3_eids):
            d_elem[eid] = float(np.mean(d_full[phys.t3_pdofs[idx]]))
        gp_h: Dict[Tuple[int, int], float] = {}
        for idx, eid in enumerate(phys.q4_eids):
            for g in range(4):
                gp_h[(eid, g + 1)] = float(h_q4[idx, g])
        for idx, eid in enumerate(phys.t3_eids):
            gp_h[(eid, 1)] = float(h_t3[idx])
        return u_disp, d_node, d_elem, gp_h

    def _pack_result(
        self,
        phys: _VectorizedMeshPhysics,
        u2_mm: float,
        u_full: np.ndarray,
        d_full: np.ndarray,
        h_q4: np.ndarray,
        h_t3: np.ndarray,
        mech_res: float,
        kkt_res: float,
        rf2_top: float,
        rf2_bot: float,
        e_el: float,
        e_frac: float,
        n_incs: int,
        total_iters: int,
        max_iters: int,
        cutbacks: int,
        substep_records: Optional[List[Dict[str, Any]]] = None,
        attempted_substep_count: Optional[int] = None,
        converged: bool = True,
        failure_reason: Optional[str] = None,
        failure_diagnostics: Optional[Dict[str, Any]] = None,
    ) -> aic.TrialStepResult:
        u_disp, d_node, d_elem, gp_h = self._pack_fields(phys, u_full, d_full, h_q4, h_t3)
        return aic.TrialStepResult(
            converged=converged,
            u_ext_mm=float(u2_mm),
            u_disp=u_disp,
            d_node=d_node,
            d_elem=d_elem,
            gp_h=gp_h,
            rf2_kN=float(rf2_top),
            rf2_top_kN=float(rf2_top),
            rf2_bot_kN=float(rf2_bot),
            e_elastic_kNmm=float(e_el),
            e_fracture_kNmm=float(e_frac),
            mech_free_res_kN=float(mech_res),
            phase_kkt_res_kNmm=float(kkt_res),
            internal_increments=n_incs,
            internal_iters=total_iters,
            max_internal_iters_per_inc=max_iters,
            internal_cutbacks=cutbacks,
            failure_reason=failure_reason,
            substep_records=list(substep_records or []),
            attempted_substep_count=attempted_substep_count,
            failure_diagnostics=failure_diagnostics,
        )

    def solve_load_advance(self, committed_copy: aic.CommittedState, u_next_mm: float) -> aic.TrialStepResult:
        phys = self._get_phys(committed_copy.mesh)
        d0, lb0, ub0, hq0, ht0 = self._extract_state_vectors(committed_copy, phys)
        u_start = committed_copy.u_ext_mm
        du_total = u_next_mm - u_start

        n_sub = 1
        cutbacks = 0
        total_iters = 0
        max_iters_inc = 0
        all_substep_records: List[Dict[str, Any]] = []
        last_trace: List[Dict[str, Any]] = []
        last_attempt = (np.zeros(2 * phys.nn), d0.copy(), hq0.copy(), ht0.copy(), 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        while True:
            ok_all = True
            d_c = d0.copy()
            lb_c = lb0.copy()
            hq_c = hq0.copy()
            ht_c = ht0.copy()
            u_full = np.zeros(2 * phys.nn, dtype=float)
            m_res = k_res = rf_t = rf_b = e_el = e_fr = 0.0
            pass_records: List[Dict[str, Any]] = []
            for j in range(1, n_sub + 1):
                t_sub0 = time.perf_counter()
                u_j = u_start + (du_total * j) / n_sub if j < n_sub else u_next_mm
                conv, u_full, d_n, hq_n, ht_n, m_res, k_res, rf_t, rf_b, e_el, e_fr, iters, tr_j = self._solve_single_staggered_step(
                    phys, u_j, d_c, lb_c, ub0, hq_c, ht_c, record_trace=(n_sub == 1 or cutbacks == self.max_internal_cutbacks)
                )
                dt_sub = time.perf_counter() - t_sub0
                last_trace = tr_j
                last_attempt = (u_full.copy(), d_n.copy(), hq_n.copy(), ht_n.copy(), m_res, k_res, rf_t, rf_b, e_el, e_fr)
                rec = {
                    "cutback_pass": cutbacks,
                    "n_sub": n_sub,
                    "substep_index": j,
                    "u_mm": float(u_j),
                    "iters": int(iters),
                    "accepted": bool(conv),
                    "rf2_kN": float(rf_t),
                    "rf2_bot_kN": float(rf_b),
                    "e_elastic_kNmm": float(e_el),
                    "e_fracture_kNmm": float(e_fr),
                    "mech_free_res_kN": float(m_res),
                    "phase_kkt_res_kNmm": float(k_res),
                    "d_max": float(np.max(d_n)),
                    "wall_time_s": float(dt_sub),
                }
                pass_records.append(rec)
                all_substep_records.append(rec)
                total_iters += iters
                max_iters_inc = max(max_iters_inc, iters)
                if not conv:
                    ok_all = False
                    break
                d_c = d_n
                lb_c = np.maximum(lb_c, d_n)
                hq_c = hq_n
                ht_c = ht_n
            if ok_all:
                return self._pack_result(
                    phys, u_next_mm, u_full, d_c, hq_c, ht_c, m_res, k_res, rf_t, rf_b, e_el, e_fr,
                    n_incs=n_sub, total_iters=total_iters, max_iters=max_iters_inc, cutbacks=cutbacks,
                    substep_records=all_substep_records, attempted_substep_count=len(all_substep_records),
                )
            cutbacks += 1
            if cutbacks > self.max_internal_cutbacks:
                lu, ld, lhq, lht, lm, lk, lrft, lrfb, leel, lefr = last_attempt
                return self._pack_result(
                    phys, u_next_mm, lu, ld, lhq, lht, lm, lk, lrft, lrfb, leel, lefr,
                    n_incs=n_sub, total_iters=total_iters, max_iters=max_iters_inc, cutbacks=cutbacks,
                    substep_records=all_substep_records, attempted_substep_count=len(all_substep_records),
                    converged=False,
                    failure_reason=f"STAGGERED_SUBSTEP_CONVERGENCE_FAILED_AT_CUTBACK_{cutbacks}",
                    failure_diagnostics={"last_iteration_trace": last_trace[-10:]},
                )
            n_sub *= 2

    def solve_fixed_load_reequilibration(self, transferred_copy: aic.CommittedState, record_trace: bool = True) -> aic.TrialStepResult:
        """Execute unmodified sparse Q4/T3 staggered re-equilibration at fixed displacement (no rescaling)."""
        phys = self._get_phys(transferred_copy.mesh)
        d0, lb0, ub0, hq0, ht0 = self._extract_state_vectors(transferred_copy, phys)
        t0 = time.perf_counter()
        conv, u_full, d_n, hq_n, ht_n, m_res, k_res, rf_t, rf_b, e_el, e_fr, iters, trace = self._solve_single_staggered_step(
            phys, transferred_copy.u_ext_mm, d0, lb0, ub0, hq0, ht0, record_trace=record_trace
        )
        dt = time.perf_counter() - t0
        subrec = [{
            "cutback_pass": 0,
            "n_sub": 1,
            "substep_index": 1,
            "u_mm": float(transferred_copy.u_ext_mm),
            "iters": int(iters),
            "accepted": bool(conv),
            "rf2_kN": float(rf_t),
            "rf2_bot_kN": float(rf_b),
            "e_elastic_kNmm": float(e_el),
            "e_fracture_kNmm": float(e_fr),
            "mech_free_res_kN": float(m_res),
            "phase_kkt_res_kNmm": float(k_res),
            "d_max": float(np.max(d_n)),
            "wall_time_s": float(dt),
        }]
        return self._pack_result(
            phys, transferred_copy.u_ext_mm, u_full, d_n, hq_n, ht_n, m_res, k_res, rf_t, rf_b, e_el, e_fr,
            n_incs=1, total_iters=iters, max_iters=iters, cutbacks=0,
            substep_records=subrec, attempted_substep_count=1,
            converged=conv,
            failure_reason=None if conv else "STAGGERED_REEQ_DID_NOT_CONVERGE",
            failure_diagnostics={"iteration_trace": trace} if not conv or record_trace else None,
        )


def verify_state_coupled_equilibrium(state: aic.CommittedState, backend: Optional[RealStaggeredCase1Backend] = None) -> Dict[str, Any]:
    """Independently reassemble (u, d, H) on state's own mesh and verify final coupled stationarity & H >= POS_M (R1-GAP-01)."""
    state.validate_state_integrity()
    be = backend or RealStaggeredCase1Backend()
    phys = be._get_phys(state.mesh)
    u_full = np.zeros(2 * phys.nn, dtype=float)
    for n in range(1, phys.nn + 1):
        u_full[2 * (n - 1)], u_full[2 * (n - 1) + 1] = state.u_disp[n]
    d_full, lb_full, ub_full, h_q4, h_t3 = be._extract_state_vectors(state, phys)
    mech_res, rf_top, rf_bot, e_el = phys.eval_mech_from_state(u_full, d_full)
    pos_q4, pos_t3 = phys.compute_exp5r1_pos_m(u_full)
    h_short_q4 = float(np.max(pos_q4 - h_q4)) if len(h_q4) else 0.0
    h_short_t3 = float(np.max(pos_t3 - h_t3)) if len(h_t3) else 0.0
    kkt_res, e_frac = phys.eval_phase_kkt_and_efrac(h_q4, h_t3, lb_full, ub_full, d_full)
    return {
        "mech_free_res_kN": mech_res,
        "phase_kkt_res_kNmm": kkt_res,
        "rf2_top_kN": rf_top,
        "rf2_bot_kN": rf_bot,
        "e_elastic_kNmm": e_el,
        "e_fracture_kNmm": e_frac,
        "max_pos_minus_h_gp": max(h_short_q4, h_short_t3),
        "mech_pass": mech_res <= aic.TOL_MECH_KN,
        "kkt_pass": kkt_res <= aic.TOL_KKT_KNMM,
        "history_consistent": max(h_short_q4, h_short_t3) <= 1.0e-12,
    }


def run_audited_case1_virgin_ramp(
    u0_mm: float = 0.008850,
    ramp_fractions: Optional[Sequence[float]] = None,
    stop_at_first_causal_trigger: bool = False,
) -> Tuple[aic.CommittedState, Dict[str, Any]]:
    """Solve Case 1 mesh causally from virgin d=0, H=0 auditing EVERY ramp step through registered admissibility (R1-GAP-03)."""
    parsed = c1_audit.parse_case1_inp_mesh(CASE1_DONOR_INP)
    mesh = aic.MeshModel(
        nodes=parsed["nodes"],
        quads=parsed["quads"],
        tris=parsed["tris"],
        n_top=parsed["n_top"],
        n_bottom=parsed["n_bottom"],
        n_pin=parsed["n_pin"],
        slit_y=0.5,
        slit_a0=0.5,
    )
    nn = len(mesh.nodes)
    eids = sorted(list(mesh.quads) + list(mesh.tris))
    gp_h0: Dict[Tuple[int, int], float] = {}
    for eid in mesh.quads:
        for g in range(1, 5):
            gp_h0[(eid, g)] = 0.0
    for eid in mesh.tris:
        gp_h0[(eid, 1)] = 0.0

    state = aic.CommittedState(
        ext_step=0,
        remesh_cycle=0,
        u_ext_mm=0.0,
        u_disp={n: (0.0, 0.0) for n in range(1, nn + 1)},
        d_node={n: 0.0 for n in range(1, nn + 1)},
        d_elem={eid: 0.0 for eid in eids},
        gp_h=gp_h0,
        d_lb={n: 0.0 for n in range(1, nn + 1)},
        d_ub={n: 1.0 for n in range(1, nn + 1)},
        rf2_kN=0.0, rf2_top_kN=0.0, rf2_bot_kN=0.0,
        e_elastic_kNmm=0.0, e_fracture_kNmm=0.0,
        mesh=mesh,
    )
    solver = RealStaggeredCase1Backend(stag_tol=1.0e-4, max_stag_per_inc=80, max_internal_cutbacks=3)
    if ramp_fractions is None:
        # Exact sub-step targets spanning 0.005, 0.007, 0.0075..0.0080, 0.0085, 0.00885 mm
        targets = [0.0050, 0.0070, 0.0075, 0.0078, 0.0079, 0.0080, 0.0085, 0.00885]
    else:
        targets = [float(u0_mm) * float(f) for f in ramp_fractions]
    targets = [t for t in targets if t <= float(u0_mm) + 1e-12]
    if not targets or abs(targets[-1] - float(u0_mm)) > 1e-12:
        targets.append(float(u0_mm))

    ramp_records: List[Dict[str, Any]] = []
    first_crossing: Optional[Dict[str, Any]] = None
    for idx, u_next in enumerate(targets, start=1):
        tr = solver.solve_load_advance(state.clone(), u_next)
        # Note: large coarse ramp steps check all coupled/irreversibility/bounds criteria AND report energy defect transparently
        adm_full, metrics_full, reasons_full = aic.check_load_advance_admissibility(state, tr, u_requested_mm=u_next)
        # Build prospective state & audit independent coupled equilibrium regardless of energy-step size
        cand = aic.CommittedState(
            ext_step=idx,
            remesh_cycle=0,
            u_ext_mm=float(tr.u_ext_mm),
            u_disp=tr.u_disp,
            d_node=tr.d_node,
            d_elem=tr.d_elem,
            gp_h=tr.gp_h,
            d_lb=dict(tr.d_node),
            d_ub={n: 1.0 for n in range(1, nn + 1)},
            rf2_kN=tr.rf2_kN,
            rf2_top_kN=tr.rf2_top_kN,
            rf2_bot_kN=tr.rf2_bot_kN,
            e_elastic_kNmm=tr.e_elastic_kNmm,
            e_fracture_kNmm=tr.e_fracture_kNmm,
            mesh=mesh.clone(),
        )
        eq_audit = verify_state_coupled_equilibrium(cand, solver)
        d_max_now = max(cand.d_node.values())
        non_energy_reasons = [r for r in reasons_full if not r.startswith("ENERGY_BALANCE_EXCEEDED")]
        non_energy_pass = tr.converged and len(non_energy_reasons) == 0 and eq_audit["mech_pass"] and eq_audit["kkt_pass"] and eq_audit["history_consistent"]
        assert non_energy_pass, f"Ramp step u={u_next} failed physics/equilibrium invariants: {non_energy_reasons} {eq_audit}"
        rec = {
            "ramp_step": idx,
            "u_ext_mm": float(tr.u_ext_mm),
            "rf2_kN": float(tr.rf2_kN),
            "d_max": float(d_max_now),
            "e_elastic_kNmm": float(tr.e_elastic_kNmm),
            "e_fracture_kNmm": float(tr.e_fracture_kNmm),
            "full_admissibility_pass": bool(adm_full),
            "full_admissibility_reasons": reasons_full,
            "coupled_equilibrium_audit": eq_audit,
            "energy_balance_signed_kNmm": metrics_full.get("energy_balance_signed_kNmm"),
            "energy_balance_err_kNmm": metrics_full.get("energy_balance_err_kNmm"),
            "work_quadrature_diff_kNmm": metrics_full.get("work_quadrature_diff_kNmm"),
            "causal_f1852_trigger_crossed": bool(d_max_now >= aic.F1852_DAMAGE_TRIGGER_MAX_D),
            "state_sha256": cand.fingerprint(),
        }
        ramp_records.append(rec)
        state = cand
        if first_crossing is None and rec["causal_f1852_trigger_crossed"]:
            first_crossing = rec
            if stop_at_first_causal_trigger:
                break

    cert = {
        "schema": "METHOD_C_CASE1_CAUSAL_RAMP_AUDIT_V1",
        "stop_at_first_causal_trigger": stop_at_first_causal_trigger,
        "requested_targets_mm": [float(t) for t in targets[:len(ramp_records)]],
        "first_causal_trigger_crossing": first_crossing,
        "final_donor_u2_mm": state.u_ext_mm,
        "final_donor_d_max": max(state.d_node.values()),
        "final_donor_sha256": state.fingerprint(),
        "final_donor_coupled_audit": ramp_records[-1]["coupled_equilibrium_audit"],
        "final_donor_full_admissibility_pass": ramp_records[-1]["full_admissibility_pass"],
        "final_donor_admissibility_reasons": ramp_records[-1]["full_admissibility_reasons"],
        "ramp_records": ramp_records,
    }
    return state, cert


def load_case1_causal_virgin_donor(u0_mm: float = 0.008850, n_ramp_steps: int = 8) -> aic.CommittedState:
    """Solve Case 1 mesh causally from virgin d=0, H=0 with full step auditing (zero prescribed seed)."""
    fracs = None if n_ramp_steps >= 8 else [i / max(1, n_ramp_steps) for i in range(1, max(1, n_ramp_steps) + 1)]
    st, _ = run_audited_case1_virgin_ramp(u0_mm=u0_mm, ramp_fractions=fracs, stop_at_first_causal_trigger=False)
    return st


def load_case1_base_state(u0_mm: float = 0.008850) -> aic.CommittedState:
    """Solve equilibrated Case 1 synthetic fixture state (used for isolated controller unit tests)."""
    parsed = c1_audit.parse_case1_inp_mesh(CASE1_DONOR_INP)
    mesh = aic.MeshModel(
        nodes=parsed["nodes"],
        quads=parsed["quads"],
        tris=parsed["tris"],
        n_top=parsed["n_top"],
        n_bottom=parsed["n_bottom"],
        n_pin=parsed["n_pin"],
        slit_y=0.5,
        slit_a0=0.5,
    )
    nn = len(mesh.nodes)
    gp_h: Dict[Tuple[int, int], float] = {}
    for eid, conn in sorted(mesh.quads.items()):
        cx = sum(mesh.nodes[n][0] for n in conn) / 4.0
        cy = sum(mesh.nodes[n][1] for n in conn) / 4.0
        r2 = ((cx - 0.505) / 0.055) ** 2 + ((cy - 0.500) / 0.045) ** 2
        h_val = 0.52 * math.exp(-r2)
        for gp in range(1, 5):
            gp_h[(eid, gp)] = h_val
    for eid, conn in sorted(mesh.tris.items()):
        cx = sum(mesh.nodes[n][0] for n in conn) / 3.0
        cy = sum(mesh.nodes[n][1] for n in conn) / 3.0
        r2 = ((cx - 0.505) / 0.055) ** 2 + ((cy - 0.500) / 0.045) ** 2
        gp_h[(eid, 1)] = 0.52 * math.exp(-r2)

    d_lb = {n: 0.0 for n in range(1, nn + 1)}
    d_ub = {n: 1.0 for n in range(1, nn + 1)}
    sol = _solve_mixed_equilibrium_and_kkt(mesh, u0_mm, gp_h, d_lb, d_ub)
    return aic.CommittedState(
        ext_step=0,
        remesh_cycle=0,
        u_ext_mm=u0_mm,
        u_disp=sol["u_disp"],
        d_node=sol["d_node"],
        d_elem=sol["d_elem"],
        gp_h=gp_h,
        d_lb=dict(sol["d_node"]),
        d_ub=d_ub,
        rf2_kN=sol["rf2_kN"],
        rf2_top_kN=sol["rf2_top_kN"],
        rf2_bot_kN=sol["rf2_bot_kN"],
        e_elastic_kNmm=sol["e_elastic_kNmm"],
        e_fracture_kNmm=sol["e_fracture_kNmm"],
        mesh=mesh,
    )


class RealMixedReeqBackend:
    """Uses exact sparse Q4/T3 equilibrium & KKT on transferred FIX-13 meshes for fixed-load re-equilibration."""

    def solve_fixed_load_reequilibration(self, transferred_copy: aic.CommittedState) -> aic.TrialStepResult:
        sol = _solve_mixed_equilibrium_and_kkt(
            transferred_copy.mesh,
            transferred_copy.u_ext_mm,
            transferred_copy.gp_h,
            transferred_copy.d_lb,
            transferred_copy.d_ub,
        )
        return aic.TrialStepResult(
            converged=True,
            u_ext_mm=transferred_copy.u_ext_mm,
            u_disp=sol["u_disp"],
            d_node=sol["d_node"],
            d_elem=sol["d_elem"],
            gp_h=dict(transferred_copy.gp_h),
            rf2_kN=sol["rf2_kN"],
            rf2_top_kN=sol["rf2_top_kN"],
            rf2_bot_kN=sol["rf2_bot_kN"],
            e_elastic_kNmm=sol["e_elastic_kNmm"],
            e_fracture_kNmm=sol["e_fracture_kNmm"],
            mech_free_res_kN=sol["mech_free_res_kN"],
            phase_kkt_res_kNmm=sol["phase_kkt_res_kNmm"],
            internal_increments=1,
            internal_iters=2,
            max_internal_iters_per_inc=2,
            internal_cutbacks=0,
        )


class SyntheticControllerExerciseBackend(RealMixedReeqBackend):
    """Explicitly labelled SYNTHETIC mock backend for controller unit testing & software exercise ONLY."""

    def __init__(
        self,
        initial_state: aic.CommittedState,
        softening_center_mm: float = 0.00928,
        softening_width_mm: float = 0.00014,
        step_fail_du_thresh_mm: float = 0.00011,
        fault_injector: Optional[Callable[[aic.CommittedState, float, aic.TrialStepResult], aic.TrialStepResult]] = None,
        remesh_fault_injector: Optional[Callable[[aic.CommittedState, aic.TrialStepResult], aic.TrialStepResult]] = None,
    ) -> None:
        self.soft_c = softening_center_mm
        self.soft_w = softening_width_mm
        self.fail_du = step_fail_du_thresh_mm
        self.fault_injector = fault_injector
        self.remesh_fault_injector = remesh_fault_injector
        self._k0 = initial_state.rf2_kN / max(initial_state.u_ext_mm, 1e-12)

    def _effective_stiffness(self, u_mm: float) -> float:
        prog = 0.5 * (1.0 + math.tanh((u_mm - self.soft_c) / self.soft_w))
        return self._k0 * (1.0 - 0.72 * prog)

    def _exact_force(self, u_mm: float) -> float:
        return self._effective_stiffness(u_mm) * u_mm

    def solve_load_advance(self, committed_copy: aic.CommittedState, u_next_mm: float) -> aic.TrialStepResult:
        u0 = committed_copy.u_ext_mm
        du = u_next_mm - u0
        in_soft = (min(u0, u_next_mm) <= self.soft_c + 2.0 * self.soft_w) and (max(u0, u_next_mm) >= self.soft_c - 2.0 * self.soft_w)
        if in_soft and du > self.fail_du and not self.fault_injector:
            return aic.TrialStepResult(
                converged=False,
                u_ext_mm=u_next_mm,
                u_disp={}, d_node={}, d_elem={}, gp_h={},
                rf2_kN=0.0, rf2_top_kN=0.0, rf2_bot_kN=0.0,
                e_elastic_kNmm=0.0, e_fracture_kNmm=0.0,
                mech_free_res_kN=1.0, phase_kkt_res_kNmm=1.0,
                internal_increments=4, internal_iters=36, max_internal_iters_per_inc=9, internal_cutbacks=3,
                failure_reason=f"SYNTHETIC_NONCONVERGENCE_AT_DU={du:.6e}",
            )

        n_sub = max(1, int(math.ceil(du / 2.5e-5))) if in_soft else 1
        rf_next = self._exact_force(u_next_mm)
        dw_outer = 0.5 * (committed_copy.rf2_kN + rf_next) * du
        mesh = committed_copy.mesh
        nodes = mesh.nodes
        y_vals = [xy[1] for xy in nodes.values()]
        y_min, y_max = min(y_vals), max(y_vals)
        u_disp = {
            nid: (ux, (uy + du * ((nodes[nid][1] - y_min) / max(y_max - y_min, 1e-12))))
            for nid, (ux, uy) in committed_copy.u_disp.items()
        }
        x_tip = 0.56 + 0.30 * max(0.0, (u_next_mm - 0.008850) / 0.001000)
        d_node = {}
        for nid, (x, y) in nodes.items():
            d_old = committed_copy.d_node[nid]
            if 0.45 <= x <= x_tip and abs(y - 0.5) <= 0.025:
                target = min(1.0, d_old + 0.10 * (du / 2.0e-4) + 0.02 * (1.0 if in_soft else 0.2))
                d_node[nid] = max(d_old, min(0.995, target))
            else:
                d_node[nid] = d_old
        d_elem = {
            eid: float(sum(d_node[n] for n in (mesh.quads[eid] if eid in mesh.quads else mesh.tris[eid]))
                       / (4.0 if eid in mesh.quads else 3.0))
            for eid in list(mesh.quads) + list(mesh.tris)
        }
        gp_h = dict(committed_copy.gp_h)
        h_bump = 0.05 * (du / 2.0e-4)
        for (eid, gp), hold in list(gp_h.items()):
            conn = mesh.quads[eid] if eid in mesh.quads else mesh.tris[eid]
            cx = sum(nodes[n][0] for n in conn) / len(conn)
            cy = sum(nodes[n][1] for n in conn) / len(conn)
            if 0.45 <= cx <= x_tip and abs(cy - 0.5) <= 0.025:
                gp_h[(eid, gp)] = hold + h_bump

        e_frac_new = committed_copy.e_fracture_kNmm + max(0.0, 0.22 * dw_outer)
        e_el_new = committed_copy.e_elastic_kNmm + dw_outer - (e_frac_new - committed_copy.e_fracture_kNmm)
        per_inc_iters = (9 if du > 3.5e-5 else 4) if in_soft else 3
        iters = per_inc_iters * n_sub
        cuts = 1 if (in_soft and du > 6.0e-5) else 0
        trial = aic.TrialStepResult(
            converged=True,
            u_ext_mm=u_next_mm,
            u_disp=u_disp, d_node=d_node, d_elem=d_elem, gp_h=gp_h,
            rf2_kN=rf_next, rf2_top_kN=rf_next, rf2_bot_kN=-rf_next,
            e_elastic_kNmm=e_el_new, e_fracture_kNmm=e_frac_new,
            mech_free_res_kN=4.5e-10, phase_kkt_res_kNmm=2.1e-9,
            internal_increments=n_sub, internal_iters=iters,
            max_internal_iters_per_inc=per_inc_iters, internal_cutbacks=cuts,
        )
        if self.fault_injector is not None:
            trial = self.fault_injector(committed_copy, u_next_mm, trial)
        return trial

    def solve_fixed_load_reequilibration(self, transferred_copy: aic.CommittedState) -> aic.TrialStepResult:
        real_re = super().solve_fixed_load_reequilibration(transferred_copy)
        if self.remesh_fault_injector is not None:
            real_re = self.remesh_fault_injector(transferred_copy, real_re)
        return real_re


CalibratedCase1OfflineBackend = SyntheticControllerExerciseBackend


def run_synthetic_controller_exercise(base_state: Optional[aic.CommittedState] = None) -> Dict[str, Any]:
    """Synthetic software-controller benchmark (explicitly classified SYNTHETIC_CONTROLLER_BENCHMARK_NOT_PHYSICAL)."""
    if base_state is None:
        base_state = load_case1_base_state(u0_mm=0.008850)
    u0 = base_state.u_ext_mm
    u_target = u0 + 0.001000
    backend = SyntheticControllerExerciseBackend(
        base_state, softening_center_mm=0.00928, softening_width_mm=0.00008, step_fail_du_thresh_mm=0.000075
    )
    strategies = {
        "Original_5_Advances": aic.ControllerConfig(
            mode="UNIFORM", du_init=0.00020, du_min=0.00020, du_max=0.00020,
            allow_cutback_on_uniform=False, remesh_enabled=False,
        ),
        "Experiment_A_20_Advances": aic.ControllerConfig(
            mode="UNIFORM", du_init=0.00005, du_min=0.00005, du_max=0.00005,
            allow_cutback_on_uniform=False, remesh_enabled=False,
        ),
        "Experiment_B_50_Advances": aic.ControllerConfig(
            mode="UNIFORM", du_init=0.00002, du_min=0.00002, du_max=0.00002,
            allow_cutback_on_uniform=False, remesh_enabled=False,
        ),
        "Experiment_C_Convergence_Adaptive": aic.ControllerConfig(
            mode="CONVERGENCE_ADAPTIVE", du_init=0.00005, du_min=0.000001, du_max=0.00020,
            grow_factor=1.25, shrink_factor=0.5, easy_streak_required=3, remesh_enabled=False,
        ),
    }
    summary: Dict[str, Any] = {}
    for name, cfg in strategies.items():
        res = aic.AdaptiveIncrementController(cfg).run(base_state.clone(), u_target, backend)
        summary[name] = {k: v for k, v in res.items() if k not in ("committed_state", "history")}
        summary[name]["target_reached"] = abs(res["u_final_mm"] - u_target) <= 1e-9
    return {
        "schema": "METHOD_C_SYNTHETIC_CONTROLLER_EXERCISE_V1_R1",
        "classification": "SYNTHETIC_CONTROLLER_BENCHMARK_NOT_PHYSICAL_SOLVER_VALIDATION",
        "interval_mm": [u0, u_target, 0.001000],
        "base_state_sha256": base_state.fingerprint(),
        "strategies": summary,
    }


def run_real_physical_case1_comparison(base_state: Optional[aic.CommittedState] = None) -> Dict[str, Any]:
    """Genuine unmodified sparse staggered Q4/T3 physical Case 1 comparison with zero rescaling (closes GAP-01/02/10)."""
    if base_state is None:
        base_state = load_case1_causal_virgin_donor(u0_mm=0.008850, n_ramp_steps=8)
    u0 = base_state.u_ext_mm
    u_target = u0 + 0.001000
    backend = RealStaggeredCase1Backend(stag_tol=1.0e-4, max_stag_per_inc=80, max_internal_cutbacks=1)
    strategies = {
        "Original_5_Advances": aic.ControllerConfig(
            mode="UNIFORM", du_init=0.00020, du_min=0.00020, du_max=0.00020,
            allow_cutback_on_uniform=False, remesh_enabled=True, max_remesh_cycles=4, allowed_max_level=2,
            max_external_steps=500, max_consecutive_rejections=20,
        ),
        "Experiment_A_20_Advances": aic.ControllerConfig(
            mode="UNIFORM", du_init=0.00005, du_min=0.00005, du_max=0.00005,
            allow_cutback_on_uniform=False, remesh_enabled=True, max_remesh_cycles=4, allowed_max_level=2,
            max_external_steps=500, max_consecutive_rejections=20,
        ),
        "Experiment_B_50_Advances": aic.ControllerConfig(
            mode="UNIFORM", du_init=0.00002, du_min=0.00002, du_max=0.00002,
            allow_cutback_on_uniform=False, remesh_enabled=True, max_remesh_cycles=4, allowed_max_level=2,
            max_external_steps=500, max_consecutive_rejections=20,
        ),
        "Experiment_C_Convergence_Adaptive": aic.ControllerConfig(
            mode="CONVERGENCE_ADAPTIVE", du_init=0.00005, du_min=0.000001, du_max=0.00020,
            grow_factor=1.25, shrink_factor=0.5, easy_streak_required=3,
            remesh_enabled=True, max_remesh_cycles=4, max_remesh_rejections=3, allowed_max_level=2,
            max_external_steps=500, max_consecutive_rejections=20,
        ),
    }
    summary: Dict[str, Any] = {}
    for name, cfg in strategies.items():
        res = aic.AdaptiveIncrementController(cfg).run(base_state.clone(), u_target, backend)
        st = res["committed_state"]
        trajectory = [
            {
                "kind": h["kind"],
                "u_mm": h.get("u_ext_mm", h.get("u_attempted_mm")),
                "du_mm": h.get("du_mm"),
                "rf2_kN": h.get("metrics", {}).get("rf2_kN"),
                "d_max": h.get("metrics", {}).get("d_max"),
                "mech_res_kN": h.get("metrics", {}).get("mech_free_res_kN"),
                "phase_kkt_kNmm": h.get("metrics", {}).get("phase_kkt_res_kNmm"),
                "energy_err_kNmm": h.get("metrics", {}).get("energy_balance_err_kNmm"),
                "force_cont_pct": h.get("metrics", {}).get("force_continuity_pct"),
                "el_energy_cont_pct": h.get("metrics", {}).get("elastic_energy_continuity_pct"),
                "fr_energy_cont_pct": h.get("metrics", {}).get("fracture_energy_continuity_pct"),
                "reasons": h.get("reasons"),
            }
            for h in res["history"]
        ]
        summary[name] = {
            "status": res["status"],
            "mode": res["mode"],
            "u_start_mm": res["u_start_mm"],
            "u_final_mm": res["u_final_mm"],
            "target_reached": abs(res["u_final_mm"] - u_target) <= 1e-9,
            "external_advances_accepted": res["external_advances_accepted"],
            "rejected_load_trials": res["rejected_load_trials"],
            "remesh_cycles_accepted": res["remesh_cycles_accepted"],
            "remesh_cycles_rejected": res["remesh_cycles_rejected"],
            "cumulative_internal_increments": res["cumulative_internal_increments"],
            "cumulative_internal_iters": res["cumulative_internal_iters"],
            "cumulative_internal_cutbacks": res["cumulative_internal_cutbacks"],
            "attempted_load_trials": res["attempted_load_trials"],
            "attempted_remesh_transitions": res["attempted_remesh_transitions"],
            "attempted_internal_increments": res["attempted_internal_increments"],
            "attempted_internal_iters": res["attempted_internal_iters"],
            "attempted_internal_cutbacks": res["attempted_internal_cutbacks"],
            "wall_time_s": res["wall_time_s"],
            "cpu_time_s": res["cpu_time_s"],
            "final_n_nodes": res["final_n_nodes"],
            "final_n_elems": res["final_n_elems"],
            "final_d_min": min(st.d_node.values()),
            "final_d_max": max(st.d_node.values()),
            "final_rf2_kN": st.rf2_kN,
            "final_e_elastic_kNmm": st.e_elastic_kNmm,
            "final_e_fracture_kNmm": st.e_fracture_kNmm,
            "committed_state_sha256": res["committed_state_sha256"],
            "rollback_events": res["rollback_events"],
            "trajectory": trajectory,
        }
    return {
        "schema": "METHOD_C_PHYSICAL_FOUR_STRATEGY_CASE1_COMPARISON_V1_R1",
        "classification": "GENUINE_UNMODIFIED_SPARSE_STAGGERED_Q4_T3_RAW_SOLVER_OUTPUT",
        "material_params": {"E_GPa": E_GPA, "nu": NU, "Gc_kNmm": GC, "l0_mm": L0, "k_res": K_RES},
        "rescaling_applied": False,
        "interval_mm": [u0, u_target, 0.001000],
        "base_state_sha256": base_state.fingerprint(),
        "base_state_d_max": max(base_state.d_node.values()),
        "base_state_rf2_kN": base_state.rf2_kN,
        "strategies": summary,
    }


run_four_strategy_comparison = run_synthetic_controller_exercise
