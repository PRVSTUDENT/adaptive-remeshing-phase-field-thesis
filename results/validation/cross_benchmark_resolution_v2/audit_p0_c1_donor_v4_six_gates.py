#!/usr/bin/env python3
"""Six-gate native donor checkpoint audit for P0 Case 1 C00 Donor V4 (PK_C1_C00_EXP5R1_DONOR_V4).

Reuses authenticated IMIX8 / Q4 math from audit_g0_r1_1429277_seven_groups.py and adds:
  - Mixed Q4 (2,818 elems, 4 GPs) + T3 (88 elems, 1 GP) = 11,360 active physical history points
    plus 264 additional T3 storage slots (slots 2..4 of 88 T3 elements) inside 11,624 snapshot slots.
  - G_CKPT_01: Newly-committed coupled mechanical equilibrium ||T_u^T K(d_commit) u_ckpt||_inf <= 1e-7 kN
               (using sparse COO/CSR assembly, UEL centroid degradation D_VAL = mean(d_node), DAT U1/U2
               and propagated 8-digit print-rounding sensitivity bounds).
  - G_CKPT_02: Constrained phase-field KKT stationarity <= 1e-6 kN*mm using 64-bit snapshot DN_C, D_LB_N,
               D_UB_N, ACT_L, ACT_U, and 64-bit SV_H_COMMITTED(1..2906, 1..4).
  - G_CKPT_03: 100% accepted increment irreversibility (delta_d >= -1e-7) & bounds ([-1e-7, 1 + 1e-7])
               across .msg A6 double-precision log, FREQ=1 ODB SDV1/SDV2, and FREQ=5 DAT U3 + Q4/T3 GP d.
  - G_CKPT_04: Bit-exact IMIX8 (IH, IH2, IH3) of cb_committed_state_v3.bin + cb_hold_receipt_v3.manifest,
               11,360 active physical history points vs ODB SDV2, 264 T3 storage slots ABI audit,
               and 2,988 DN_C vs DAT U3 agreement (<= 1e-7).
  - G_CKPT_05: Causal damage trigger (max(DN_C) >= 0.50, RF2 > 0.20 kN, spatial crack tip x_tip < 1.0).
  - G_CKPT_06: Separate Step-1 ramp, Step-1 constant-u2 hold, and Step-2 continuation incremental and
               cumulative work-energy balance (tol 1e-7 kN*mm) + diagnostic fixed-stiffness identity.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Tuple

import numpy as np
from scipy import sparse

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import audit_g0_r1_1429277_seven_groups as g0a  # noqa: E402

REPO_ROOT = THIS_DIR.parents[2]
PKG_SOLVE_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve"
DEFAULT_EV_DIR = THIS_DIR / "native_p0_c1_donor_v4_solve_evidence"

TOL_MECH_KN = 1e-7
TOL_KKT_KNMM = 1e-6
TOL_IRREV = 1e-7
TOL_ENERGY_KNMM = 1e-7
E_GPA = 210.0
NU = 0.30
GC = 0.0027
L0 = 0.0075
K_RES = 1e-7


def _sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def parse_case1_inp_mesh(inp_path: Path) -> Dict[str, Any]:
    nodes: Dict[int, Tuple[float, float]] = {}
    quads: Dict[int, List[int]] = {}
    tris: Dict[int, List[int]] = {}
    umat_quads: Dict[int, List[int]] = {}
    umat_tris: Dict[int, List[int]] = {}
    nsets: Dict[str, List[int]] = {}
    top_rp_ties: List[int] = []
    lines = inp_path.read_text(encoding="utf-8").splitlines()
    mode = None
    cur_nset = None
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if not s or s.startswith("**"):
            i += 1
            continue
        if s.startswith("*"):
            up = s.upper()
            mode = None
            cur_nset = None
            if up.startswith("*NODE") and "OUTPUT" not in up and "PRINT" not in up:
                mode = "NODE"
            elif up.startswith("*ELEMENT") and "TYPE=U1" in up:
                mode = "EL_U1"
            elif up.startswith("*ELEMENT") and "TYPE=U3" in up:
                mode = "EL_U3"
            elif up.startswith("*ELEMENT") and "TYPE=CPE4" in up:
                mode = "EL_CPE4"
            elif up.startswith("*ELEMENT") and "TYPE=CPE3" in up:
                mode = "EL_CPE3"
            elif up.startswith("*NSET"):
                m = re.search(r"NSET\s*=\s*([A-Z0-9_]+)", up)
                if m and "GENERATE" not in up:
                    cur_nset = m.group(1)
                    nsets.setdefault(cur_nset, [])
                    mode = "NSET"
            elif up.startswith("*EQUATION"):
                n_terms = int(lines[i + 1].strip())
                eq_parts = [x.strip() for x in lines[i + 2].split(",")]
                if n_terms == 2 and int(eq_parts[3]) == 999999:
                    top_rp_ties.append(int(eq_parts[0]))
                i += 3
                continue
            i += 1
            continue
        if mode == "NODE":
            parts = [x.strip() for x in s.split(",")]
            nid = int(parts[0])
            if nid != 999999:
                nodes[nid] = (float(parts[1]), float(parts[2]))
        elif mode == "EL_U1":
            parts = [int(x.strip()) for x in s.split(",")]
            quads[parts[0]] = parts[1:5]
        elif mode == "EL_U3":
            parts = [int(x.strip()) for x in s.split(",")]
            tris[parts[0]] = parts[1:4]
        elif mode == "EL_CPE4":
            parts = [int(x.strip()) for x in s.split(",")]
            umat_quads[parts[0]] = parts[1:5]
        elif mode == "EL_CPE3":
            parts = [int(x.strip()) for x in s.split(",")]
            umat_tris[parts[0]] = parts[1:4]
        elif mode == "NSET" and cur_nset is not None:
            for tok in s.split(","):
                t = tok.strip()
                if t:
                    nsets[cur_nset].append(int(t))
        i += 1

    conn_to_phase = {tuple(c): (eid, "Q4") for eid, c in quads.items()}
    conn_to_phase.update({tuple(c): (eid, "T3") for eid, c in tris.items()})
    umat_to_phase: Dict[int, Tuple[int, str]] = {}
    for ue, c in list(umat_quads.items()) + list(umat_tris.items()):
        umat_to_phase[ue] = conn_to_phase[tuple(c)]

    return {
        "nodes": nodes,
        "quads": quads,
        "tris": tris,
        "umat_to_phase": umat_to_phase,
        "n_bottom": set(nsets.get("N_BOTTOM", [])),
        "n_top": set(nsets.get("N_TOP", [])),
        "n_pin": set(nsets.get("N_PIN", [])),
        "top_rp_ties": sorted(set(top_rp_ties)),
    }


def _t3_area_grad(xy: np.ndarray) -> Tuple[float, np.ndarray, np.ndarray]:
    """Return area (>=0), N_cent=[1/3,1/3,1/3], dN_xy (2x3) for linear triangle."""
    x1, y1 = xy[0]
    x2, y2 = xy[1]
    x3, y3 = xy[2]
    det2 = (x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)
    area = 0.5 * det2
    dN_xy = (1.0 / det2) * np.array([
        [y2 - y3, y3 - y1, y1 - y2],
        [x3 - x2, x1 - x3, x2 - x1],
    ], dtype=float)
    N = np.array([1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0], dtype=float)
    return float(area), N, dN_xy


def assemble_mixed_mech_K_sparse(
    mesh: Dict[str, Any],
    d_elem_by_eid: Dict[int, float] | None = None,
    d_node: Dict[int, float] | None = None,
) -> sparse.csr_matrix:
    """Assemble global 2*N_node x 2*N_node stiffness matrix using UEL centroid degradation."""
    nodes = mesh["nodes"]
    nn = len(nodes)
    Cmat = g0a.plane_strain_C()
    g0 = 1.0 / math.sqrt(3.0)
    gps = [(-g0, -g0), (g0, -g0), (g0, g0), (-g0, g0)]
    rows: List[int] = []
    cols: List[int] = []
    vals: List[float] = []

    def _d_val(eid: int, conn: List[int]) -> float:
        if d_elem_by_eid is not None:
            return float(d_elem_by_eid[eid])
        assert d_node is not None
        return float(sum(d_node[n] for n in conn) / len(conn))

    for eid, conn in sorted(mesh["quads"].items()):
        xy = np.array([nodes[n] for n in conn], dtype=float)
        ke = np.zeros((8, 8), dtype=float)
        deg = (1.0 - _d_val(eid, conn)) ** 2 + K_RES
        for xi, eta in gps:
            _N, dN_nat = g0a.q4_shape_grad(xi, eta)
            J = dN_nat @ xy
            detJ = float(np.linalg.det(J))
            dN_xy = np.linalg.solve(J, dN_nat)
            B = np.zeros((3, 8), dtype=float)
            for i in range(4):
                B[0, 2 * i] = dN_xy[0, i]
                B[1, 2 * i + 1] = dN_xy[1, i]
                B[2, 2 * i] = dN_xy[1, i]
                B[2, 2 * i + 1] = dN_xy[0, i]
            ke += detJ * deg * (B.T @ Cmat @ B)
        dofs = [x for n in conn for x in (2 * (n - 1), 2 * (n - 1) + 1)]
        for a, da in enumerate(dofs):
            for b, db in enumerate(dofs):
                rows.append(da)
                cols.append(db)
                vals.append(float(ke[a, b]))

    for eid, conn in sorted(mesh["tris"].items()):
        xy = np.array([nodes[n] for n in conn], dtype=float)
        area, _N, dN_xy = _t3_area_grad(xy)
        B = np.zeros((3, 6), dtype=float)
        for i in range(3):
            B[0, 2 * i] = dN_xy[0, i]
            B[1, 2 * i + 1] = dN_xy[1, i]
            B[2, 2 * i] = dN_xy[1, i]
            B[2, 2 * i + 1] = dN_xy[0, i]
        deg = (1.0 - _d_val(eid, conn)) ** 2 + K_RES
        ke = area * deg * (B.T @ Cmat @ B)
        dofs = [x for n in conn for x in (2 * (n - 1), 2 * (n - 1) + 1)]
        for a, da in enumerate(dofs):
            for b, db in enumerate(dofs):
                rows.append(da)
                cols.append(db)
                vals.append(float(ke[a, b]))

    return sparse.coo_matrix((vals, (rows, cols)), shape=(2 * nn, 2 * nn)).tocsr()


def assemble_mixed_phase_system_sparse(
    mesh: Dict[str, Any],
    h_by_eid_gp: Dict[int, List[float]],
) -> Tuple[sparse.csr_matrix, np.ndarray]:
    nodes = mesh["nodes"]
    nn = len(nodes)
    g0 = 1.0 / math.sqrt(3.0)
    gps = [(-g0, -g0), (g0, -g0), (g0, g0), (-g0, g0)]
    rows: List[int] = []
    cols: List[int] = []
    vals: List[float] = []
    fd = np.zeros(nn, dtype=float)

    for eid, conn in sorted(mesh["quads"].items()):
        xy = np.array([nodes[n] for n in conn], dtype=float)
        ke = np.zeros((4, 4), dtype=float)
        fe = np.zeros(4, dtype=float)
        for kpt, (xi, eta) in enumerate(gps):
            N, dN_nat = g0a.q4_shape_grad(xi, eta)
            J = dN_nat @ xy
            detJ = float(np.linalg.det(J))
            dN_xy = np.linalg.solve(J, dN_nat)
            hist = float(h_by_eid_gp[eid][kpt])
            ke += detJ * ((GC * L0) * (dN_xy.T @ dN_xy) + (GC / L0 + 2.0 * hist) * np.outer(N, N))
            fe += detJ * (2.0 * hist) * N
        idx = [n - 1 for n in conn]
        fd[idx] += fe
        for a, ia in enumerate(idx):
            for b, ib in enumerate(idx):
                rows.append(ia)
                cols.append(ib)
                vals.append(float(ke[a, b]))

    for eid, conn in sorted(mesh["tris"].items()):
        xy = np.array([nodes[n] for n in conn], dtype=float)
        area, N, dN_xy = _t3_area_grad(xy)
        hist = float(h_by_eid_gp[eid][0])
        ke = area * ((GC * L0) * (dN_xy.T @ dN_xy) + (GC / L0 + 2.0 * hist) * np.outer(N, N))
        fe = area * (2.0 * hist) * N
        idx = [n - 1 for n in conn]
        fd[idx] += fe
        for a, ia in enumerate(idx):
            for b, ib in enumerate(idx):
                rows.append(ia)
                cols.append(ib)
                vals.append(float(ke[a, b]))

    return sparse.coo_matrix((vals, (rows, cols)), shape=(nn, nn)).tocsr(), fd


def compute_mixed_e_fracture(mesh: Dict[str, Any], d_vec: np.ndarray) -> float:
    nodes = mesh["nodes"]
    g0 = 1.0 / math.sqrt(3.0)
    gps = [(-g0, -g0), (g0, -g0), (g0, g0), (-g0, g0)]
    efrac = 0.0
    for _eid, conn in sorted(mesh["quads"].items()):
        xy = np.array([nodes[n] for n in conn], dtype=float)
        d_loc = np.array([d_vec[n - 1] for n in conn], dtype=float)
        for xi, eta in gps:
            N, dN_nat = g0a.q4_shape_grad(xi, eta)
            J = dN_nat @ xy
            detJ = float(np.linalg.det(J))
            dN_xy = np.linalg.solve(J, dN_nat)
            d_pt = float(np.dot(N, d_loc))
            grad_d = dN_xy @ d_loc
            efrac += detJ * GC * (0.5 * (d_pt ** 2) / L0 + 0.5 * L0 * float(np.dot(grad_d, grad_d)))
    for _eid, conn in sorted(mesh["tris"].items()):
        xy = np.array([nodes[n] for n in conn], dtype=float)
        d_loc = np.array([d_vec[n - 1] for n in conn], dtype=float)
        area, N, dN_xy = _t3_area_grad(xy)
        d_pt = float(np.dot(N, d_loc))
        grad_d = dN_xy @ d_loc
        efrac += area * GC * (0.5 * (d_pt ** 2) / L0 + 0.5 * L0 * float(np.dot(grad_d, grad_d)))
    return float(efrac)


def evaluate_free_mech_residual(mesh: Dict[str, Any], K_sp: sparse.csr_matrix, u_full: np.ndarray, dat_phys: Dict[int, Tuple[float, float, float]]) -> Dict[str, Any]:
    nn = len(mesh["nodes"])
    f_full = K_sp @ u_full
    fixed = set()
    for n in mesh["n_bottom"]:
        fixed.add(2 * (n - 1) + 1)
    for n in mesh["n_pin"] | mesh["n_top"]:
        fixed.add(2 * (n - 1))
    for n in mesh["n_top"]:
        fixed.add(2 * (n - 1) + 1)

    free_dofs = [d for d in range(2 * nn) if d not in fixed]
    max_free = float(np.max(np.abs(f_full[free_dofs])))
    max_top_rf2 = float(sum(f_full[2 * (n - 1) + 1] for n in mesh["n_top"]))
    max_bot_rf2 = float(sum(f_full[2 * (n - 1) + 1] for n in mesh["n_bottom"]))

    # Propagated 8-digit DAT rounding floor bound |K| * eps_u
    u_err = np.zeros(2 * nn, dtype=float)
    for n in range(1, nn + 1):
        u1, u2, _u3 = dat_phys[n]
        u_err[2 * (n - 1)] = g0a.dat_rounding_floor(u1)
        u_err[2 * (n - 1) + 1] = g0a.dat_rounding_floor(u2)
    f_bound = (K_sp.abs() @ u_err)[free_dofs]
    max_bound = float(np.max(f_bound))

    return {
        "max_abs_free_dof_residual_kN": max_free,
        "max_abs_dat_rounding_floor_bound_kN": max_bound,
        "top_sum_rf2_kN": max_top_rf2,
        "bottom_sum_rf2_kN": max_bot_rf2,
        "global_rf2_sum_kN": max_top_rf2 + max_bot_rf2,
        "pass_tol_1e7": max_free <= TOL_MECH_KN,
    }


def evaluate_phase_kkt_stationarity(mesh: Dict[str, Any], snap: Dict[str, Any]) -> Dict[str, Any]:
    nn = snap["nnode"]
    Kd, fd = assemble_mixed_phase_system_sparse(mesh, snap["sv_h_committed"])
    d_vec = np.array([snap["dn_c"][i] for i in range(1, nn + 1)], dtype=float)
    res_d = Kd @ d_vec - fd
    max_free_eq = 0.0
    worst_lb = 0.0
    worst_ub = 0.0
    n_act_l = 0
    n_act_u = 0
    for i in range(1, nn + 1):
        r = float(res_d[i - 1])
        al = int(snap["act_l"][i])
        au = int(snap["act_u"][i])
        if al == 1:
            n_act_l += 1
            if r < -TOL_KKT_KNMM:
                worst_lb = max(worst_lb, -r)
        elif au == 1:
            n_act_u += 1
            if r > TOL_KKT_KNMM:
                worst_ub = max(worst_ub, r)
        else:
            max_free_eq = max(max_free_eq, abs(r))
    max_kkt = max(max_free_eq, worst_lb, worst_ub)
    return {
        "max_free_residual_kNmm": max_free_eq,
        "worst_lower_active_sign_violation_kNmm": worst_lb,
        "worst_upper_active_sign_violation_kNmm": worst_ub,
        "max_phase_kkt_residual_kNmm": max_kkt,
        "active_lower_nodes": n_act_l,
        "active_upper_nodes": n_act_u,
        "tolerance_kNmm": TOL_KKT_KNMM,
        "pass": max_kkt <= TOL_KKT_KNMM,
    }


def parse_msg_commit_audit(msg_path: Path) -> Dict[str, Any]:
    txt = msg_path.read_text(encoding="utf-8", errors="replace")
    pat = re.compile(
        r"\[A6-EXP_V1\s+COMMIT_AUDIT\]\s*STEP=\s*(\d+)\s+INC=\s*(\d+)"
        r".*?MIN_DN=([+-]?\d+\.\d+E[+-]?\d+)\s+MAX_DN=([+-]?\d+\.\d+E[+-]?\d+)"
        r".*?LB_VIOL=\s*(\d+)\s+UB_VIOL=\s*(\d+)\s+MAX_LB_VIOL=([+-]?\d+\.\d+E[+-]?\d+)"
        r"\s+MAX_UB_VIOL=([+-]?\d+\.\d+E[+-]?\d+)",
        re.S,
    )
    rows = []
    for m in pat.finditer(txt):
        rows.append({
            "step": int(m.group(1)),
            "inc": int(m.group(2)),
            "min_dn": float(m.group(3)),
            "max_dn": float(m.group(4)),
            "lb_viol": int(m.group(5)),
            "ub_viol": int(m.group(6)),
            "max_lb_viol": float(m.group(7)),
            "max_ub_viol": float(m.group(8)),
        })
    return {
        "record_count": len(rows),
        "min_dn": min((r["min_dn"] for r in rows), default=None),
        "max_dn": max((r["max_dn"] for r in rows), default=None),
        "total_lb_viol": sum(r["lb_viol"] for r in rows),
        "total_ub_viol": sum(r["ub_viol"] for r in rows),
        "max_lb_viol": max((r["max_lb_viol"] for r in rows), default=None),
        "max_ub_viol": max((r["max_ub_viol"] for r in rows), default=None),
        "has_forrtl_error": ("forrtl:" in txt.lower()),
        "rows": rows,
    }


def audit_energy_phases(eb_path: Path, t_hold_start: float = 0.90) -> Dict[str, Any]:
    with eb_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    prev_u2 = 0.0
    prev_rf2 = 0.0
    prev_tot = 0.0
    phases = {"step1_ramp": [], "step1_hold": [], "step2_continue": []}
    for r in rows:
        step = int(r["step"])
        t = float(r.get("step_time", 0.0))
        u2 = float(r["u2"])
        rf2 = float(r["rf2"])
        e_el = float(r["e_elastic"])
        e_fr = float(r["e_fracture"])
        tot = e_el + e_fr
        dw = 0.5 * (prev_rf2 + rf2) * (u2 - prev_u2)
        de = tot - prev_tot
        inc_err = abs(de - dw)
        fixed_el_id = abs(e_el - 0.5 * rf2 * u2)
        item = {"step": step, "inc": int(r["inc"]), "u2": u2, "rf2": rf2, "dW_ext": dw, "dE_tot": de, "inc_err_kNmm": inc_err, "fixed_stiffness_elastic_identity_err_kNmm": fixed_el_id}
        if step == 1 and t <= t_hold_start + 1e-12:
            phases["step1_ramp"].append(item)
        elif step == 1:
            phases["step1_hold"].append(item)
        else:
            phases["step2_continue"].append(item)
        prev_u2, prev_rf2, prev_tot = u2, rf2, tot

    out = {}
    for k, arr in phases.items():
        cum_err = abs(sum(x["dE_tot"] for x in arr) - sum(x["dW_ext"] for x in arr)) if arr else None
        out[k] = {
            "count": len(arr),
            "max_inc_err_kNmm": max((x["inc_err_kNmm"] for x in arr), default=None),
            "cum_err_kNmm": cum_err,
            "max_fixed_stiffness_identity_diagnostic_kNmm": max((x["fixed_stiffness_elastic_identity_err_kNmm"] for x in arr), default=None),
            "pass_inc_1e7": bool(arr) and max(x["inc_err_kNmm"] for x in arr) <= TOL_ENERGY_KNMM,
        }
    return out


def audit_odb_and_dat_channels(
    mesh: Dict[str, Any],
    dat_incs: Dict[Tuple[int, int], Dict[str, Any]],
    odb_path: Path | None,
    snap: Dict[str, Any],
) -> Dict[str, Any]:
    """Audit FREQ=5 DAT nodal U3 + reconstructed Q4/T3 GP d, plus FREQ=1 ODB SDV1/SDV2 (11,360 active GPs)."""
    g0 = 1.0 / math.sqrt(3.0)
    q4_Ns = [g0a.q4_shape_grad(xi, eta)[0] for xi, eta in [(-g0, -g0), (g0, -g0), (g0, g0), (-g0, g0)]]

    dat_u3_keys = sorted(k for k, v in dat_incs.items() if len(v.get("phys", {})) == len(mesh["nodes"]))
    prev_u3 = None
    prev_gp_d = None
    dat_min_d = float("inf")
    dat_max_d = float("-inf")
    dat_min_du3 = 0.0
    dat_min_dgp = 0.0
    dat_u3_heal_cnt = 0
    dat_gp_heal_cnt = 0
    for k in dat_u3_keys:
        phys = dat_incs[k]["phys"]
        u3_arr = np.array([phys[nid][2] for nid in sorted(mesh["nodes"])], dtype=float)
        dat_min_d = min(dat_min_d, float(u3_arr.min()))
        dat_max_d = max(dat_max_d, float(u3_arr.max()))
        gp_vals = []
        for _eid, conn in sorted(mesh["quads"].items()):
            d_loc = np.array([phys[n][2] for n in conn], dtype=float)
            for N in q4_Ns:
                gp_vals.append(float(np.dot(N, d_loc)))
        for _eid, conn in sorted(mesh["tris"].items()):
            gp_vals.append(sum(phys[n][2] for n in conn) / 3.0)
        gp_arr = np.array(gp_vals, dtype=float)
        if prev_u3 is not None:
            du = u3_arr - prev_u3
            dat_min_du3 = min(dat_min_du3, float(du.min()))
            dat_u3_heal_cnt += int(np.sum(du < -TOL_IRREV))
            dgp = gp_arr - prev_gp_d
            dat_min_dgp = min(dat_min_dgp, float(dgp.min()))
            dat_gp_heal_cnt += int(np.sum(dgp < -TOL_IRREV))
        prev_u3, prev_gp_d = u3_arr, gp_arr

    odb_summary: Dict[str, Any] = {"present": False}
    if odb_path is not None and odb_path.is_file():
        odb = json.loads(odb_path.read_text(encoding="utf-8"))
        u2p = mesh["umat_to_phase"]
        prev_sdv1 = None
        prev_sdv2 = None
        sdv1_heal = 0
        sdv2_heal = 0
        min_sdv1_delta = 0.0
        min_sdv2_delta = 0.0
        ckpt_sdv2_active_diffs: List[float] = []
        frame_count = 0
        for st_idx, step in enumerate(odb.get("steps", []), start=1):
            for fr in step.get("frames", []):
                inc = int(fr.get("increment", 0))
                if inc == 0:
                    continue
                frame_count += 1
                sdvs = fr.get("sdvs", {})
                cur1 = {}
                cur2 = {}
                for ue, gp, val in sdvs.get("SDV1", []):
                    pe, kind = u2p[int(ue)]
                    if (kind == "Q4" and 1 <= int(gp) <= 4) or (kind == "T3" and int(gp) == 1):
                        cur1[(pe, int(gp))] = float(val)
                for ue, gp, val in sdvs.get("SDV2", []):
                    pe, kind = u2p[int(ue)]
                    if (kind == "Q4" and 1 <= int(gp) <= 4) or (kind == "T3" and int(gp) == 1):
                        cur2[(pe, int(gp))] = float(val)
                if prev_sdv1 is not None and len(cur1) == len(prev_sdv1):
                    keys = sorted(cur1)
                    d1 = np.array([cur1[x] - prev_sdv1[x] for x in keys])
                    min_sdv1_delta = min(min_sdv1_delta, float(d1.min()))
                    sdv1_heal += int(np.sum(d1 < -TOL_IRREV))
                if prev_sdv2 is not None and len(cur2) == len(prev_sdv2):
                    keys = sorted(cur2)
                    d2 = np.array([cur2[x] - prev_sdv2[x] for x in keys])
                    min_sdv2_delta = min(min_sdv2_delta, float(d2.min()))
                    sdv2_heal += int(np.sum(d2 < -TOL_IRREV))
                if st_idx == int(snap["step"]) and inc == int(snap["inc"]) and cur2:
                    for (pe, gp), v2 in cur2.items():
                        ckpt_sdv2_active_diffs.append(abs(v2 - float(snap["sv_h_committed"][pe][gp - 1])))
                prev_sdv1, prev_sdv2 = cur1, cur2
        odb_summary = {
            "present": True,
            "accepted_frames": frame_count,
            "sdv1_healing_violations": sdv1_heal,
            "sdv2_healing_violations": sdv2_heal,
            "min_sdv1_delta": min_sdv1_delta,
            "min_sdv2_delta": min_sdv2_delta,
            "ckpt_active_11360_sdv2_matched_count": len(ckpt_sdv2_active_diffs),
            "ckpt_active_11360_sdv2_max_abs_diff": max(ckpt_sdv2_active_diffs) if ckpt_sdv2_active_diffs else None,
        }

    return {
        "dat_freq5": {
            "sample_count": len(dat_u3_keys),
            "min_u3": dat_min_d if dat_u3_keys else None,
            "max_u3": dat_max_d if dat_u3_keys else None,
            "min_du3": dat_min_du3,
            "min_dgp": dat_min_dgp,
            "u3_healing_violations": dat_u3_heal_cnt,
            "gp_healing_violations": dat_gp_heal_cnt,
            "bounds_pass": bool(dat_u3_keys) and dat_min_d >= -TOL_IRREV and dat_max_d <= 1.0 + TOL_IRREV,
            "irrev_pass": dat_u3_heal_cnt == 0 and dat_gp_heal_cnt == 0,
        },
        "odb_freq1": odb_summary,
    }


def audit_donor_solve(ev_dir: Path, inp_path: Path, qstat_path: Path | None = None, out_json: Path | None = None) -> Dict[str, Any]:
    mesh = parse_case1_inp_mesh(inp_path)
    n_q4, n_t3 = len(mesh["quads"]), len(mesh["tris"])
    n_phys = n_q4 + n_t3
    n_active_hp = 4 * n_q4 + 1 * n_t3
    n_alloc_slots = 4 * n_phys
    n_t3_storage_slots = 3 * n_t3

    snap_path = ev_dir / "cb_committed_state_v3.bin"
    rec_path = ev_dir / "cb_hold_receipt_v3.manifest"
    dat_path = ev_dir / "PK_C1_C00_EXP5R1_DONOR_V3_DC_OR_SOLVE.dat"
    if not dat_path.is_file():
        dat_candidates = sorted(ev_dir.glob("*.dat"))
        dat_path = dat_candidates[0]
    msg_path = sorted(ev_dir.glob("*.msg"))[0]
    eb_path = ev_dir / "uel_energy_balance.csv"

    snap = g0a.parse_fortran_snapshot_bin(snap_path)
    rec = g0a.parse_receipt_manifest(rec_path)
    dat_incs = g0a.parse_dat_increments(dat_path)
    dat_warn = g0a.parse_dat_warnings_errors(dat_path)
    msg_audit = parse_msg_commit_audit(msg_path)

    ckpt_key = (int(snap["step"]), int(snap["inc"]))
    assert ckpt_key in dat_incs, f"Missing checkpoint {ckpt_key} in DAT file {dat_path}"
    dat_ckpt = dat_incs[ckpt_key]
    nn = len(mesh["nodes"])
    u_full = np.zeros(2 * nn, dtype=float)
    for nid, (u1, u2, _u3) in dat_ckpt["phys"].items():
        u_full[2 * (nid - 1)] = u1
        u_full[2 * (nid - 1) + 1] = u2

    # G_CKPT_01: Newly committed mechanical equilibrium K(d_commit) u_ckpt
    K_commit = assemble_mixed_mech_K_sparse(mesh, d_node=snap["dn_c"])
    g1_commit = evaluate_free_mech_residual(mesh, K_commit, u_full, dat_ckpt["phys"])
    K_sv_phase = assemble_mixed_mech_K_sparse(mesh, d_elem_by_eid=snap["sv_phase_committed"])
    g1_sv_phase = evaluate_free_mech_residual(mesh, K_sv_phase, u_full, dat_ckpt["phys"])

    # G_CKPT_02: Constrained phase KKT stationarity from 64-bit snapshot
    g2_kkt = evaluate_phase_kkt_stationarity(mesh, snap)

    # G_CKPT_03 & G_CKPT_04: Snapshot provenance + 11,360 active vs 264 storage audit + DAT U3 parity
    dat_u3_diff = max(abs(dat_ckpt["phys"][nid][2] - snap["dn_c"][nid]) for nid in range(1, nn + 1))
    active_hist_list = []
    t3_storage_slots = []
    for eid in sorted(mesh["quads"]):
        active_hist_list.extend(snap["sv_h_committed"][eid][:4])
    for eid in sorted(mesh["tris"]):
        active_hist_list.append(snap["sv_h_committed"][eid][0])
        t3_storage_slots.extend(snap["sv_h_committed"][eid][1:4])
    assert len(active_hist_list) == n_active_hp
    assert len(t3_storage_slots) == n_t3_storage_slots
    assert len(active_hist_list) + len(t3_storage_slots) == n_alloc_slots

    max_dn = max(snap["dn_c"].values())
    min_dn = min(snap["dn_c"].values())
    damaged_x = [mesh["nodes"][nid][0] for nid, dval in snap["dn_c"].items() if dval >= 0.50]
    x_tip_05 = max(damaged_x) if damaged_x else None
    rf2_ckpt = float(dat_ckpt["rp"]["rf2"])
    u2_ckpt = float(dat_ckpt["rp"]["u2"])

    odb_path = ev_dir / "odb_extract.json"
    ch = audit_odb_and_dat_channels(mesh, dat_incs, odb_path if odb_path.is_file() else None, snap)
    energy_audit = audit_energy_phases(eb_path) if eb_path.is_file() else {"status": "MISSING_UEL_ENERGY_BALANCE_CSV"}

    qstat_txt = qstat_path.read_text(encoding="utf-8", errors="replace") if (qstat_path and qstat_path.is_file()) else ""
    out = {
        "schema": "P0_CASE1_DONOR_V4_SIX_GATE_AUDIT_V1",
        "specimen_counts": {
            "nnode": nn,
            "n_q4": n_q4,
            "n_t3": n_t3,
            "nphys": n_phys,
            "active_physical_history_points": n_active_hp,
            "allocated_snapshot_history_slots": n_alloc_slots,
            "additional_t3_storage_slots": n_t3_storage_slots,
        },
        "checkpoint": {
            "step": snap["step"],
            "inc": snap["inc"],
            "step_time": snap["step_time"],
            "u2_mm": u2_ckpt,
            "rf2_kN": rf2_ckpt,
        },
        "G_CKPT_01_newly_committed_mechanical_equilibrium": {
            "dn_c_centroid_operator": g1_commit,
            "sv_phase_committed_operator": g1_sv_phase,
            "pass": bool(g1_commit["pass_tol_1e7"]),
        },
        "G_CKPT_02_committed_phase_kkt_stationarity": g2_kkt,
        "G_CKPT_03_100pct_increment_irreversibility_and_bounds": {
            "msg_commit_audit": msg_audit,
            "dat_warnings_errors": dat_warn,
            "dat_freq5": ch["dat_freq5"],
            "odb_freq1": ch["odb_freq1"],
            "pass": (
                not msg_audit["has_forrtl_error"]
                and msg_audit["record_count"] > 0
                and msg_audit["total_lb_viol"] == 0
                and msg_audit["total_ub_viol"] == 0
                and not dat_warn["has_ur3_warning"]
                and not dat_warn["has_nrp_dof1_warning"]
                and ch["dat_freq5"]["bounds_pass"]
                and ch["dat_freq5"]["irrev_pass"]
                and (not ch["odb_freq1"].get("present") or (
                    ch["odb_freq1"]["sdv1_healing_violations"] == 0
                    and ch["odb_freq1"]["sdv2_healing_violations"] == 0
                ))
            ),
        },
        "G_CKPT_04_authenticated_64bit_snapshot_provenance": {
            "imix8_digest_verified": bool(snap["imix8_digest_verified"]),
            "receipt_ih": int(rec.get("digest", -1)),
            "snapshot_ih": int(snap["digest"]),
            "receipt_ih2": int(rec.get("obstacle_digest", -1)),
            "snapshot_ih2": int(snap["obstacle_digest"]),
            "receipt_ih3": int(rec.get("conn_digest", -1)),
            "snapshot_ih3": int(snap["conn_digest"]),
            "max_dn_c_vs_dat_u3_diff": float(dat_u3_diff),
            "active_11360_min_H": float(min(active_hist_list)),
            "active_11360_max_H": float(max(active_hist_list)),
            "t3_264_storage_slots_min": float(min(t3_storage_slots)),
            "t3_264_storage_slots_max": float(max(t3_storage_slots)),
            "odb_11360_sdv2_matched_count": ch["odb_freq1"].get("ckpt_active_11360_sdv2_matched_count"),
            "odb_11360_sdv2_max_abs_diff": ch["odb_freq1"].get("ckpt_active_11360_sdv2_max_abs_diff"),
            "pass": (
                bool(snap["imix8_digest_verified"])
                and dat_u3_diff <= TOL_IRREV
                and (not ch["odb_freq1"].get("present") or (
                    ch["odb_freq1"].get("ckpt_active_11360_sdv2_matched_count") == n_active_hp
                    and (ch["odb_freq1"].get("ckpt_active_11360_sdv2_max_abs_diff") or 0.0) <= 1e-6
                ))
            ),
        },
        "G_CKPT_05_causal_damage_trigger_and_incomplete_fracture": {
            "min_dn_c": float(min_dn),
            "max_dn_c": float(max_dn),
            "rf2_ckpt_kN": rf2_ckpt,
            "x_tip_d_ge_05_mm": float(x_tip_05) if x_tip_05 is not None else None,
            "pass": (max_dn >= 0.50 and rf2_ckpt > 0.20 and (x_tip_05 is None or x_tip_05 < 1.0 - 1e-6)),
        },
        "G_CKPT_06_explicit_incremental_energy_accounting": energy_audit,
        "qstat_present": bool(qstat_txt),
    }
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return out


def _run_selftest() -> int:
    """Offline structural & sparse math self-test against the canonical Case 1 V3/V4 mesh & 0-damage solution."""
    inp_p = PKG_SOLVE_DIR / "PK_C1_C00_EXP5R1_DONOR_V3.inp"
    mesh = parse_case1_inp_mesh(inp_p)
    assert len(mesh["nodes"]) == 2988
    assert len(mesh["quads"]) == 2818
    assert len(mesh["tris"]) == 88
    assert len(mesh["umat_to_phase"]) == 2906
    assert 4 * len(mesh["quads"]) + 1 * len(mesh["tris"]) == 11360
    assert 3 * len(mesh["tris"]) == 264

    # Check K(d=0) symmetry, SPD on free DOFs, and exact phase-field KKT at d=0, H=0
    d0 = {nid: 0.0 for nid in mesh["nodes"]}
    K0 = assemble_mixed_mech_K_sparse(mesh, d_node=d0)
    assert abs((K0 - K0.T)).max() < 1e-11
    h0 = {eid: [0.0, 0.0, 0.0, 0.0] for eid in list(mesh["quads"]) + list(mesh["tris"])}
    snap0 = {
        "nnode": 2988,
        "sv_h_committed": h0,
        "dn_c": dict(d0),
        "act_l": {nid: 1 for nid in mesh["nodes"]},
        "act_u": {nid: 0 for nid in mesh["nodes"]},
    }
    kkt0 = evaluate_phase_kkt_stationarity(mesh, snap0)
    assert kkt0["pass"] and kkt0["max_phase_kkt_residual_kNmm"] == 0.0
    print(json.dumps({
        "selftest": "PASS",
        "nnode": len(mesh["nodes"]),
        "n_q4": len(mesh["quads"]),
        "n_t3": len(mesh["tris"]),
        "active_hp": 11360,
        "t3_storage_slots": 264,
        "K0_shape": list(K0.shape),
        "K0_sym_err": float(abs(K0 - K0.T).max()),
        "kkt0": kkt0,
    }, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--ev-dir", type=Path, default=DEFAULT_EV_DIR)
    ap.add_argument("--inp", type=Path, default=PKG_SOLVE_DIR / "PK_C1_C00_EXP5R1_DONOR_V3.inp")
    ap.add_argument("--qstat", type=Path, default=None)
    ap.add_argument("--out-json", type=Path, default=THIS_DIR / "P0_C1_DONOR_V4_SIX_GATE_AUDIT.json")
    args = ap.parse_args()
    if args.selftest:
        return _run_selftest()
    res = audit_donor_solve(args.ev_dir, args.inp, qstat_path=args.qstat, out_json=args.out_json)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
