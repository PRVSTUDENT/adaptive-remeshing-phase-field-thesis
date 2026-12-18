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
import gzip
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
TOL_SDV2_FLOAT32 = 1e-6
TOL_TIME_U2 = 1e-9
DEFAULT_CKPT_STEP = 1
DEFAULT_CKPT_STEP_TIME = 1.0
DEFAULT_CKPT_U2_MM = 0.008850
E_GPA = 210.0
NU = 0.30
GC = 0.0027
L0 = 0.0075
K_RES = 1e-7


def _sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def _to_signed_i64(val: int) -> int:
    val &= (1 << 64) - 1
    return val - (1 << 64) if (val & (1 << 63)) else val


def ihash_str(h: int, s: str) -> int:
    """Exact Fortran IHASH_STR(H, S): trim trailing spaces then mix each ASCII byte via IMIX8."""
    trimmed = s.rstrip(" ")
    for ch in trimmed:
        h = g0a.imix8(h, ord(ch))
    return h


def verify_receipt_manifest_digest(rec_path: Path) -> Tuple[bool, int | None, int | None]:
    """Recompute Fortran IWRITE_RECEIPT / IREAD_RECEIPT manifest_digest across all lines before manifest_digest=."""
    lines = rec_path.read_text(encoding="utf-8", errors="replace").splitlines()
    ih = 0
    recorded: int | None = None
    for line in lines:
        s = line.strip()
        if s.startswith("manifest_digest="):
            try:
                recorded = int(s.split("=", 1)[1].strip())
            except ValueError:
                return False, ih, None
            break
        if s == "ENDOFRECEIPT":
            break
        ih = ihash_str(ih, line)
    if recorded is None:
        return False, ih, None
    return ih == recorded, ih, recorded


def parse_sta_increments(sta_path: Path) -> Dict[str, Any]:
    """Parse Abaqus .sta file into accepted (step, inc) sequence, unconverged attempts, and banners."""
    if not sta_path.is_file():
        return {"present": False, "accepted_pairs": [], "rows": []}
    txt = sta_path.read_text(encoding="utf-8", errors="replace")
    accepted_rows: List[Dict[str, Any]] = []
    unconverged_rows: List[Dict[str, Any]] = []
    row_pat = re.compile(
        r"^\s*(\d+)\s+(\d+)\s+(\d+)(U?)\s+(\d+)\s+(\d+)\s+(\d+)\s+(.*)$"
    )
    float_pat = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[Ee][+-]?\d+)?")
    for line in txt.splitlines():
        m = row_pat.match(line)
        if not m:
            continue
        step = int(m.group(1))
        inc = int(m.group(2))
        att = int(m.group(3))
        is_unconv = m.group(4) == "U"
        severe = int(m.group(5))
        equil = int(m.group(6))
        tot_iters = int(m.group(7))
        nums = [float(x) for x in float_pat.findall(m.group(8))]
        if len(nums) >= 3:
            total_time, step_time, inc_time = nums[0], nums[1], nums[2]
        elif len(nums) == 2:
            total_time, step_time, inc_time = None, nums[0], nums[1]
        else:
            total_time, step_time, inc_time = None, None, None
        entry = {
            "step": step,
            "inc": inc,
            "attempt": att,
            "unconverged": is_unconv,
            "severe_discon_iters": severe,
            "equil_iters": equil,
            "total_iters": tot_iters,
            "total_time": total_time,
            "step_time": step_time,
            "inc_time": inc_time,
        }
        if is_unconv:
            unconverged_rows.append(entry)
        else:
            accepted_rows.append(entry)

    accepted_pairs = [(r["step"], r["inc"]) for r in accepted_rows]
    cutback_increments = [(r["step"], r["inc"]) for r in accepted_rows if r["attempt"] > 1]
    return {
        "present": True,
        "accepted_count": len(accepted_rows),
        "accepted_pairs": accepted_pairs,
        "unique_accepted_count": len(set(accepted_pairs)),
        "duplicate_accepted_pairs": len(accepted_pairs) != len(set(accepted_pairs)),
        "unconverged_attempt_count": len(unconverged_rows),
        "cutback_increment_count": len(cutback_increments),
        "cutback_increments": cutback_increments,
        "completed_successfully": ("THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in txt),
        "not_completed_banner": ("HAS NOT BEEN COMPLETED" in txt),
        "rows": accepted_rows,
        "unconverged_rows": unconverged_rows,
    }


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
        "n_lower_hole": set(nsets.get("N_LOWER_HOLE", [])),
        "n_upper_hole": set(nsets.get("N_UPPER_HOLE", [])),
        "nsets": nsets,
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


def evaluate_free_mech_residual(
    mesh: Dict[str, Any],
    K_sp: sparse.csr_matrix,
    u_full: np.ndarray,
    dat_phys: Dict[int, Tuple[float, float, float]],
    dat_rp_rf2: float | None = None,
) -> Dict[str, Any]:
    """Evaluate free-DOF residual, top/bottom global RF2 balance, and DAT 1PE14.7 rounding bounds."""
    nn = len(mesh["nodes"])
    if not np.all(np.isfinite(u_full)) or not np.all(np.isfinite(K_sp.data)):
        return {
            "finite": False,
            "max_abs_free_dof_residual_kN": None,
            "max_abs_dat_rounding_floor_bound_kN": None,
            "top_sum_rf2_kN": None,
            "bottom_sum_rf2_kN": None,
            "global_rf2_sum_kN": None,
            "global_rf2_dat_rounding_floor_bound_kN": None,
            "top_sum_rf2_vs_dat_rp_diff_kN": None,
            "pass_tol_1e7": False,
            "disposition": "FAIL",
        }

    f_full = K_sp @ u_full
    if not np.all(np.isfinite(f_full)):
        return {
            "finite": False,
            "max_abs_free_dof_residual_kN": None,
            "max_abs_dat_rounding_floor_bound_kN": None,
            "top_sum_rf2_kN": None,
            "bottom_sum_rf2_kN": None,
            "global_rf2_sum_kN": None,
            "global_rf2_dat_rounding_floor_bound_kN": None,
            "top_sum_rf2_vs_dat_rp_diff_kN": None,
            "pass_tol_1e7": False,
            "disposition": "FAIL",
        }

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
    global_rf2 = max_top_rf2 + max_bot_rf2

    # Propagated 8-digit DAT rounding floor bound |K| * eps_u
    u_err = np.zeros(2 * nn, dtype=float)
    for n in range(1, nn + 1):
        u1, u2, _u3 = dat_phys[n]
        u_err[2 * (n - 1)] = g0a.dat_1pe14_7_half_ulp(u1)
        u_err[2 * (n - 1) + 1] = g0a.dat_1pe14_7_half_ulp(u2)
    f_bound_all = abs(K_sp) @ u_err
    max_bound = float(np.max(f_bound_all[free_dofs]))
    rf_bound = float(sum(f_bound_all[2 * (n - 1) + 1] for n in (mesh["n_top"] | mesh["n_bottom"])))

    within_free_tol = max_free <= TOL_MECH_KN
    within_rf_tol = abs(global_rf2) <= TOL_MECH_KN
    pass_strict = within_free_tol and within_rf_tol
    free_explained_by_rounding = within_free_tol or (max_bound > TOL_MECH_KN and max_free <= max_bound)
    rf_explained_by_rounding = within_rf_tol or (rf_bound > TOL_MECH_KN and abs(global_rf2) <= rf_bound)
    if pass_strict:
        disposition = "PASS"
    elif free_explained_by_rounding and rf_explained_by_rounding:
        disposition = "UNVERIFIED"
    else:
        disposition = "FAIL"

    top_vs_rp = abs(max_top_rf2 - float(dat_rp_rf2)) if dat_rp_rf2 is not None else None
    return {
        "finite": True,
        "max_abs_free_dof_residual_kN": max_free,
        "max_abs_dat_rounding_floor_bound_kN": max_bound,
        "top_sum_rf2_kN": max_top_rf2,
        "bottom_sum_rf2_kN": max_bot_rf2,
        "global_rf2_sum_kN": global_rf2,
        "global_rf2_dat_rounding_floor_bound_kN": rf_bound,
        "top_sum_rf2_vs_dat_rp_diff_kN": top_vs_rp,
        "within_free_tol_1e7": within_free_tol,
        "within_global_rf2_tol_1e7": within_rf_tol,
        "pass_tol_1e7": pass_strict,
        "disposition": disposition,
    }


def evaluate_phase_kkt_stationarity(mesh: Dict[str, Any], snap: Dict[str, Any]) -> Dict[str, Any]:
    nn = snap["nnode"]
    d_list = [snap["dn_c"][i] for i in range(1, nn + 1)]
    h_vals = [v for eid in sorted(snap["sv_h_committed"]) for v in snap["sv_h_committed"][eid]]
    if not all(math.isfinite(x) for x in d_list) or not all(math.isfinite(x) for x in h_vals):
        return {
            "finite": False,
            "max_free_residual_kNmm": None,
            "worst_lower_active_sign_violation_kNmm": None,
            "worst_upper_active_sign_violation_kNmm": None,
            "max_phase_kkt_residual_kNmm": None,
            "active_lower_nodes": None,
            "active_upper_nodes": None,
            "tolerance_kNmm": TOL_KKT_KNMM,
            "pass": False,
            "disposition": "FAIL",
        }
    Kd, fd = assemble_mixed_phase_system_sparse(mesh, snap["sv_h_committed"])
    d_vec = np.array(d_list, dtype=float)
    res_d = Kd @ d_vec - fd
    if not np.all(np.isfinite(res_d)):
        return {
            "finite": False,
            "max_free_residual_kNmm": None,
            "worst_lower_active_sign_violation_kNmm": None,
            "worst_upper_active_sign_violation_kNmm": None,
            "max_phase_kkt_residual_kNmm": None,
            "active_lower_nodes": None,
            "active_upper_nodes": None,
            "tolerance_kNmm": TOL_KKT_KNMM,
            "pass": False,
            "disposition": "FAIL",
        }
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
    passed = max_kkt <= TOL_KKT_KNMM
    return {
        "finite": True,
        "max_free_residual_kNmm": max_free_eq,
        "worst_lower_active_sign_violation_kNmm": worst_lb,
        "worst_upper_active_sign_violation_kNmm": worst_ub,
        "max_phase_kkt_residual_kNmm": max_kkt,
        "active_lower_nodes": n_act_l,
        "active_upper_nodes": n_act_u,
        "tolerance_kNmm": TOL_KKT_KNMM,
        "pass": passed,
        "disposition": "PASS" if passed else "FAIL",
    }


def parse_msg_commit_audit(msg_path: Path) -> Dict[str, Any]:
    """Parse native EXP_V5_R1/EXP_V1 'A6-EXP_V1: accepted increment committed' telemetry from .msg."""
    if not msg_path.is_file():
        return {"present": False, "record_count": 0, "has_forrtl_error": False, "has_a6_fatal": False, "rows": []}
    txt = msg_path.read_text(encoding="utf-8", errors="replace")
    pat = re.compile(
        r"A6-EXP_V1:\s*accepted increment committed,\s*step=\s*(\d+)\s+inc=\s*(\d+)\s+"
        r"nnode=\s*(\d+)\s+nelem=\s*(\d+)\s+"
        r"d_lb_viol=\s*([+-]?(?:\d+\.\d+E[+-]?\d+|nan|NaN|inf|Inf))\s+"
        r"d_ub_viol=\s*([+-]?(?:\d+\.\d+E[+-]?\d+|nan|NaN|inf|Inf))",
    )
    rows = []
    for m in pat.finditer(txt):
        rows.append({
            "step": int(m.group(1)),
            "inc": int(m.group(2)),
            "nnode": int(m.group(3)),
            "nelem": int(m.group(4)),
            "d_lb_viol": float(m.group(5)),
            "d_ub_viol": float(m.group(6)),
        })
    pairs = [(r["step"], r["inc"]) for r in rows]
    all_finite = bool(rows) and all(
        math.isfinite(r["d_lb_viol"]) and math.isfinite(r["d_ub_viol"])
        for r in rows
    )
    return {
        "present": True,
        "record_count": len(rows),
        "unique_pairs": len(set(pairs)),
        "duplicate_pair_count": len(pairs) - len(set(pairs)),
        "all_finite": all_finite,
        "nnode_set": sorted({r["nnode"] for r in rows}),
        "nelem_set": sorted({r["nelem"] for r in rows}),
        "max_lb_viol": max((r["d_lb_viol"] for r in rows), default=None),
        "max_ub_viol": max((r["d_ub_viol"] for r in rows), default=None),
        "count_lb_viol_gt_1e7": sum(1 for r in rows if not math.isfinite(r["d_lb_viol"]) or r["d_lb_viol"] > TOL_IRREV),
        "count_ub_viol_gt_1e7": sum(1 for r in rows if not math.isfinite(r["d_ub_viol"]) or r["d_ub_viol"] > TOL_IRREV),
        "has_forrtl_error": ("forrtl:" in txt.lower()),
        "has_a6_fatal": ("a6-fatal:" in txt.lower()),
        "pairs": pairs,
        "rows": rows,
    }


def _collect_rp_history(
    dat_incs: Dict[Tuple[int, int], Dict[str, Any]],
    odb_data: Dict[str, Any] | None,
) -> Dict[Tuple[int, int], Dict[str, float]]:
    """Collect (step, inc) -> {u2, rf2, step_time} preferring FREQ=1 ODB N_RP (rp_u/rp_rf or rp) and DAT."""
    out: Dict[Tuple[int, int], Dict[str, float]] = {}
    for k, v in dat_incs.items():
        rp = v.get("rp") or {}
        if "u2" in rp and "rf2" in rp:
            out[k] = {"u2": float(rp["u2"]), "rf2": float(rp["rf2"]), "source": "dat"}
    if odb_data:
        for st_idx, step in enumerate(odb_data.get("steps", []), start=1):
            for fr in step.get("frames", []):
                inc = int(fr.get("increment", 0))
                if inc == 0:
                    continue
                rp = fr.get("rp") or {}
                rp_u = fr.get("rp_u") or {}
                rp_rf = fr.get("rp_rf") or {}
                if "u2" in rp and "rf2" in rp:
                    u2_val, rf2_val = float(rp["u2"]), float(rp["rf2"])
                elif rp_u and rp_rf:
                    key = "999999" if "999999" in rp_u else next(iter(rp_u))
                    u2_val = float(rp_u[key][1])
                    rf2_val = float(rp_rf[key][1])
                else:
                    continue
                out[(st_idx, inc)] = {
                    "u2": u2_val,
                    "rf2": rf2_val,
                    "step_time": float(fr.get("frame_value", 0.0)),
                    "source": "odb",
                }
    return out


def audit_energy_phases(
    eb_path: Path,
    sta_info: Dict[str, Any],
    rp_history: Dict[Tuple[int, int], Dict[str, float]],
    t_hold_start: float = 0.90,
    expected_hold_u2_mm: float = DEFAULT_CKPT_U2_MM,
    require_step2: bool = False,
    odb_present: bool = True,
) -> Dict[str, Any]:
    """Audit incremental & cumulative work-energy balance across Step-1 ramp, hold, and Step-2 continuation."""
    if not eb_path.is_file():
        return {
            "present": False,
            "disposition": "MISSING",
            "pass": False,
            "diagnostic_only_not_work_energy_balance": True,
        }

    with eb_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return {
            "present": True,
            "row_count": 0,
            "disposition": "FAIL",
            "pass": False,
            "reason": "EMPTY_ENERGY_CSV",
        }

    parsed_rows: List[Dict[str, Any]] = []
    missing_rp: List[Tuple[int, int]] = []
    prev_pair: Tuple[int, int] | None = None
    prev_step_t: float | None = None
    chronological_ok = True
    finite_ok = True
    seen_pairs: set[Tuple[int, int]] = set()
    duplicate_pairs = False

    for r in rows:
        try:
            step = int((r.get("Step") or r.get("step") or "").strip())
            inc = int((r.get("Increment") or r.get("inc") or "").strip())
            t_step = float((r.get("StepTime") or r.get("step_time") or "nan").strip())
            e_el = float((r.get("E_elastic_kNmm") or r.get("e_elastic") or "nan").strip())
            e_fr = float((r.get("E_fracture_kNmm") or r.get("e_fracture") or "nan").strip())
            e_tot_col = r.get("E_total_kNmm") or r.get("e_total")
            e_tot = float(e_tot_col.strip()) if e_tot_col is not None and e_tot_col.strip() else (e_el + e_fr)
            if "u2" in r and "rf2" in r and r["u2"].strip() and r["rf2"].strip():
                u2 = float(r["u2"].strip())
                rf2 = float(r["rf2"].strip())
                if not all(math.isfinite(x) for x in (u2, rf2)):
                    finite_ok = False
            elif (step, inc) in rp_history:
                u2 = float(rp_history[(step, inc)]["u2"])
                rf2 = float(rp_history[(step, inc)]["rf2"])
                if not all(math.isfinite(x) for x in (u2, rf2)):
                    finite_ok = False
            else:
                missing_rp.append((step, inc))
                u2, rf2 = float("nan"), float("nan")
        except ValueError:
            return {"present": True, "finite": False, "disposition": "FAIL", "pass": False, "reason": "PARSE_ERROR"}

        if not all(math.isfinite(x) for x in (t_step, e_el, e_fr, e_tot)):
            finite_ok = False
        pair = (step, inc)
        if pair in seen_pairs:
            duplicate_pairs = True
        seen_pairs.add(pair)
        if prev_pair is not None:
            if pair <= prev_pair:
                chronological_ok = False
            if step == prev_pair[0] and prev_step_t is not None and t_step < prev_step_t - 1e-12:
                chronological_ok = False
        prev_pair = pair
        prev_step_t = t_step
        parsed_rows.append({
            "step": step,
            "inc": inc,
            "step_time": t_step,
            "u2": u2,
            "rf2": rf2,
            "e_el": e_el,
            "e_fr": e_fr,
            "e_tot": e_tot,
        })

    sta_pairs = sta_info.get("accepted_pairs", [])
    csv_pairs = [(r["step"], r["inc"]) for r in parsed_rows]
    exact_sta_coverage = bool(sta_pairs) and (csv_pairs == sta_pairs)
    initial_state_justified = bool(parsed_rows) and parsed_rows[0]["step"] == 1 and parsed_rows[0]["inc"] == 1

    if not finite_ok or missing_rp or not chronological_ok or duplicate_pairs or not exact_sta_coverage or not initial_state_justified:
        if not sta_info.get("present") or (finite_ok and missing_rp and not odb_present and chronological_ok and not duplicate_pairs and exact_sta_coverage and initial_state_justified):
            disp = "MISSING"
        elif finite_ok and missing_rp and sta_info.get("present") and chronological_ok and not duplicate_pairs and exact_sta_coverage and initial_state_justified:
            disp = "UNVERIFIED"
        else:
            disp = "FAIL"
        return {
            "present": True,
            "row_count": len(parsed_rows),
            "finite": finite_ok,
            "chronological_ok": chronological_ok,
            "duplicate_pairs": duplicate_pairs,
            "exact_sta_coverage": exact_sta_coverage,
            "initial_state_justified": initial_state_justified,
            "missing_rp_pairs_count": len(missing_rp),
            "missing_rp_pairs_sample": missing_rp[:10],
            "disposition": disp,
            "pass": False,
        }

    # Initial unstressed undamaged state reference: u2=0, rf2=0, E_el=0, E_frac=0
    prev_u2 = 0.0
    prev_rf2 = 0.0
    prev_tot = 0.0
    phases: Dict[str, List[Dict[str, Any]]] = {"step1_ramp": [], "step1_hold": [], "step2_continue": []}
    for r in parsed_rows:
        step = r["step"]
        t = r["step_time"]
        u2 = r["u2"]
        rf2 = r["rf2"]
        e_el = r["e_el"]
        e_fr = r["e_fr"]
        tot = e_el + e_fr
        dw = 0.5 * (prev_rf2 + rf2) * (u2 - prev_u2)
        de = tot - prev_tot
        inc_signed_diff = de - dw
        inc_err = abs(inc_signed_diff)
        fixed_el_id = abs(e_el - 0.5 * rf2 * u2)
        item = {
            "step": step,
            "inc": r["inc"],
            "step_time": t,
            "u2": u2,
            "rf2": rf2,
            "e_el": e_el,
            "e_fr": e_fr,
            "dW_ext": dw,
            "dE_tot": de,
            "inc_signed_diff_kNmm": inc_signed_diff,
            "inc_err_kNmm": inc_err,
            "fixed_stiffness_elastic_identity_err_kNmm": fixed_el_id,
        }
        if step == 1 and t <= t_hold_start + 1e-12:
            phases["step1_ramp"].append(item)
        elif step == 1:
            phases["step1_hold"].append(item)
        else:
            phases["step2_continue"].append(item)
        prev_u2, prev_rf2, prev_tot = u2, rf2, tot

    out: Dict[str, Any] = {
        "present": True,
        "row_count": len(parsed_rows),
        "finite": True,
        "chronological_ok": True,
        "duplicate_pairs": False,
        "exact_sta_coverage": True,
        "initial_state_justified": True,
        "initial_reference": {"u2_mm": 0.0, "rf2_kN": 0.0, "e_el_kNmm": 0.0, "e_frac_kNmm": 0.0},
        "diagnostic_only_fixed_stiffness_note": "abs(E_el - 0.5*RF2*u2) is reported separately as diagnostic only, NOT a work-energy balance.",
    }
    all_required_pass = True
    has_step2_in_sta = any(st >= 2 for st, _ in sta_pairs)
    for k, arr in phases.items():
        if arr:
            cum_signed = sum(x["dE_tot"] for x in arr) - sum(x["dW_ext"] for x in arr)
            cum_err = abs(cum_signed)
            max_inc = max(x["inc_err_kNmm"] for x in arr)
            p_inc = max_inc <= TOL_ENERGY_KNMM
            p_cum = cum_err <= TOL_ENERGY_KNMM
            extra: Dict[str, Any] = {}
            if k == "step1_hold":
                hold_u2_dev = max(abs(x["u2"] - expected_hold_u2_mm) for x in arr)
                extra["max_hold_u2_deviation_mm"] = hold_u2_dev
                extra["hold_u2_constant_pass"] = hold_u2_dev <= 1e-6
                extra["hold_last_inc_abs_dE_el_kNmm"] = abs(arr[-1]["e_el"] - (phases["step1_hold"][-2]["e_el"] if len(arr) >= 2 else phases["step1_ramp"][-1]["e_el"]))
                extra["hold_last_inc_abs_dE_frac_kNmm"] = abs(arr[-1]["e_fr"] - (phases["step1_hold"][-2]["e_fr"] if len(arr) >= 2 else phases["step1_ramp"][-1]["e_fr"]))
            phase_pass = p_inc and p_cum and extra.get("hold_u2_constant_pass", True)
            out[k] = {
                "count": len(arr),
                "raw_max_inc_err_kNmm": max_inc,
                "raw_cum_signed_diff_kNmm": cum_signed,
                "raw_cum_err_kNmm": cum_err,
                "diagnostic_max_fixed_stiffness_identity_kNmm": max(x["fixed_stiffness_elastic_identity_err_kNmm"] for x in arr),
                "pass_inc_1e7": p_inc,
                "pass_cum_1e7": p_cum,
                "pass": phase_pass,
                **extra,
            }
            if not phase_pass:
                all_required_pass = False
        else:
            required = (k != "step2_continue") or require_step2 or has_step2_in_sta
            out[k] = {
                "count": 0,
                "raw_max_inc_err_kNmm": None,
                "raw_cum_signed_diff_kNmm": None,
                "raw_cum_err_kNmm": None,
                "pass_inc_1e7": False if required else True,
                "pass_cum_1e7": False if required else True,
                "pass": False if required else True,
                "required": required,
            }
            if required:
                all_required_pass = False

    out["pass"] = all_required_pass
    out["disposition"] = "PASS" if all_required_pass else "FAIL"
    return out


def audit_odb_and_dat_channels(
    mesh: Dict[str, Any],
    sta_info: Dict[str, Any],
    dat_incs: Dict[Tuple[int, int], Dict[str, Any]],
    odb_path: Path | None,
    snap: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[Tuple[int, int], Dict[str, float]]]:
    """Audit FREQ=5 DAT nodal U3 + reconstructed Q4/T3 GP d, plus FREQ=1 ODB SDV1/SDV2 (11,360 active GPs)."""
    g0 = 1.0 / math.sqrt(3.0)
    q4_Ns = [g0a.q4_shape_grad(xi, eta)[0] for xi, eta in [(-g0, -g0), (g0, -g0), (g0, g0), (-g0, g0)]]
    sta_pairs = sta_info.get("accepted_pairs", [])
    n_active_expected = 4 * len(mesh["quads"]) + len(mesh["tris"])
    n_nodes_expected = len(mesh["nodes"])

    # Determine expected DAT FREQ=5 + terminal increment of each step
    expected_dat_keys: set[Tuple[int, int]] = set()
    by_step: Dict[int, List[int]] = {}
    for st, inc in sta_pairs:
        by_step.setdefault(st, []).append(inc)
        if inc % 5 == 0:
            expected_dat_keys.add((st, inc))
    for st, incs in by_step.items():
        if incs:
            expected_dat_keys.add((st, max(incs)))

    dat_u3_keys = sorted(k for k, v in dat_incs.items() if len(v.get("phys", {})) == n_nodes_expected)
    missing_expected_dat = sorted(expected_dat_keys - set(dat_u3_keys)) if sta_pairs else []
    prev_u3 = None
    prev_gp_d = None
    dat_min_d = float("inf")
    dat_max_d = float("-inf")
    dat_min_du3 = 0.0
    dat_min_dgp = 0.0
    dat_u3_heal_cnt = 0
    dat_gp_heal_cnt = 0
    dat_finite = bool(dat_u3_keys)
    for k in dat_u3_keys:
        phys = dat_incs[k]["phys"]
        u3_arr = np.array([phys[nid][2] for nid in sorted(mesh["nodes"])], dtype=float)
        if not np.all(np.isfinite(u3_arr)):
            dat_finite = False
            continue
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

    odb_data: Dict[str, Any] | None = None
    odb_summary: Dict[str, Any] = {"present": False, "disposition": "MISSING", "pass": False}
    if odb_path is not None and odb_path.is_file():
        if odb_path.name.endswith(".gz"):
            odb_data = json.loads(gzip.decompress(odb_path.read_bytes()).decode("utf-8"))
        else:
            odb_data = json.loads(odb_path.read_text(encoding="utf-8"))
        u2p = mesh["umat_to_phase"]
        prev_sdv1 = None
        prev_sdv2 = None
        sdv1_heal = 0
        sdv2_heal = 0
        min_sdv1_delta = 0.0
        min_sdv2_delta = 0.0
        min_sdv1_val = float("inf")
        max_sdv1_val = float("-inf")
        min_sdv2_val = float("inf")
        ckpt_sdv2_active_diffs: List[float] = []
        odb_pairs: List[Tuple[int, int]] = []
        odb_finite = True
        active_point_counts_ok = True
        for st_idx, step in enumerate(odb_data.get("steps", []), start=1):
            for fr in step.get("frames", []):
                inc = int(fr.get("increment", 0))
                if inc == 0:
                    continue
                odb_pairs.append((st_idx, inc))
                sdvs = fr.get("sdvs", {})
                cur1: Dict[Tuple[int, int], float] = {}
                cur2: Dict[Tuple[int, int], float] = {}
                for ue, gp, val in sdvs.get("SDV1", []):
                    pe, kind = u2p[int(ue)]
                    if (kind == "Q4" and 1 <= int(gp) <= 4) or (kind == "T3" and int(gp) == 1):
                        fv = float(val)
                        if not math.isfinite(fv):
                            odb_finite = False
                        cur1[(pe, int(gp))] = fv
                for ue, gp, val in sdvs.get("SDV2", []):
                    pe, kind = u2p[int(ue)]
                    if (kind == "Q4" and 1 <= int(gp) <= 4) or (kind == "T3" and int(gp) == 1):
                        fv = float(val)
                        if not math.isfinite(fv):
                            odb_finite = False
                        cur2[(pe, int(gp))] = fv
                if len(cur1) != n_active_expected or len(cur2) != n_active_expected:
                    active_point_counts_ok = False
                if cur1:
                    vals1 = list(cur1.values())
                    min_sdv1_val = min(min_sdv1_val, min(vals1))
                    max_sdv1_val = max(max_sdv1_val, max(vals1))
                if cur2:
                    min_sdv2_val = min(min_sdv2_val, min(cur2.values()))
                if prev_sdv1 is not None and len(cur1) == len(prev_sdv1) and odb_finite:
                    keys = sorted(cur1)
                    d1 = np.array([cur1[x] - prev_sdv1[x] for x in keys])
                    min_sdv1_delta = min(min_sdv1_delta, float(d1.min()))
                    sdv1_heal += int(np.sum(d1 < -TOL_IRREV))
                if prev_sdv2 is not None and len(cur2) == len(prev_sdv2) and odb_finite:
                    keys = sorted(cur2)
                    d2 = np.array([cur2[x] - prev_sdv2[x] for x in keys])
                    min_sdv2_delta = min(min_sdv2_delta, float(d2.min()))
                    sdv2_heal += int(np.sum(d2 < -TOL_IRREV))
                if st_idx == int(snap["step"]) and inc == int(snap["inc"]) and cur2:
                    for (pe, gp), v2 in cur2.items():
                        ckpt_sdv2_active_diffs.append(abs(v2 - float(snap["sv_h_committed"][pe][gp - 1])))
                prev_sdv1, prev_sdv2 = cur1, cur2

        odb_coverage_ok = bool(sta_pairs) and (odb_pairs == sta_pairs)
        sdv1_bounds_ok = bool(odb_pairs) and min_sdv1_val >= -TOL_IRREV and max_sdv1_val <= 1.0 + TOL_IRREV
        sdv2_bounds_ok = bool(odb_pairs) and min_sdv2_val >= -TOL_IRREV
        odb_pass = (
            odb_finite
            and odb_coverage_ok
            and active_point_counts_ok
            and sdv1_bounds_ok
            and sdv2_bounds_ok
            and sdv1_heal == 0
            and sdv2_heal == 0
        )
        odb_summary = {
            "present": True,
            "finite": odb_finite,
            "accepted_frames": len(odb_pairs),
            "exact_sta_coverage": odb_coverage_ok,
            "active_point_counts_ok": active_point_counts_ok,
            "min_sdv1": min_sdv1_val if odb_pairs else None,
            "max_sdv1": max_sdv1_val if odb_pairs else None,
            "min_sdv2": min_sdv2_val if odb_pairs else None,
            "sdv1_bounds_pass": sdv1_bounds_ok,
            "sdv2_bounds_pass": sdv2_bounds_ok,
            "sdv1_healing_violations": sdv1_heal,
            "sdv2_healing_violations": sdv2_heal,
            "min_sdv1_delta": min_sdv1_delta,
            "min_sdv2_delta": min_sdv2_delta,
            "ckpt_active_11360_sdv2_matched_count": len(ckpt_sdv2_active_diffs),
            "ckpt_active_11360_sdv2_max_abs_diff": max(ckpt_sdv2_active_diffs) if ckpt_sdv2_active_diffs else None,
            "disposition": "PASS" if odb_pass else "FAIL",
            "pass": odb_pass,
        }

    dat_bounds_ok = dat_finite and bool(dat_u3_keys) and dat_min_d >= -TOL_IRREV and dat_max_d <= 1.0 + TOL_IRREV
    dat_irrev_ok = dat_finite and bool(dat_u3_keys) and dat_u3_heal_cnt == 0 and dat_gp_heal_cnt == 0
    dat_cov_ok = bool(dat_u3_keys) and not missing_expected_dat
    dat_summary = {
        "present": bool(dat_u3_keys),
        "finite": dat_finite,
        "sample_count": len(dat_u3_keys),
        "expected_sample_count": len(expected_dat_keys),
        "missing_expected_pairs": missing_expected_dat,
        "expected_coverage_pass": dat_cov_ok,
        "min_u3": dat_min_d if dat_u3_keys and dat_finite else None,
        "max_u3": dat_max_d if dat_u3_keys and dat_finite else None,
        "min_du3": dat_min_du3,
        "min_dgp": dat_min_dgp,
        "u3_healing_violations": dat_u3_heal_cnt,
        "gp_healing_violations": dat_gp_heal_cnt,
        "bounds_pass": dat_bounds_ok,
        "irrev_pass": dat_irrev_ok,
        "pass": dat_cov_ok and dat_bounds_ok and dat_irrev_ok,
    }
    rp_history = _collect_rp_history(dat_incs, odb_data)
    return {"dat_freq5": dat_summary, "odb_freq1": odb_summary}, rp_history


def _aggregate_disposition(dispositions: List[str]) -> str:
    if all(d == "PASS" for d in dispositions):
        return "PASS"
    if any(d == "FAIL" for d in dispositions):
        return "FAIL"
    if any(d == "UNVERIFIED" for d in dispositions):
        return "UNVERIFIED"
    return "MISSING"


def audit_donor_solve(
    ev_dir: Path,
    inp_path: Path,
    qstat_path: Path | None = None,
    out_json: Path | None = None,
    obs_path: Path | None = None,
    expected_step: int = DEFAULT_CKPT_STEP,
    expected_step_time: float = DEFAULT_CKPT_STEP_TIME,
    expected_u2_mm: float = DEFAULT_CKPT_U2_MM,
    require_step2: bool = False,
) -> Dict[str, Any]:
    mesh = parse_case1_inp_mesh(inp_path)
    n_q4, n_t3 = len(mesh["quads"]), len(mesh["tris"])
    n_phys = n_q4 + n_t3
    n_active_hp = 4 * n_q4 + 1 * n_t3
    n_alloc_slots = 4 * n_phys
    n_t3_storage_slots = 3 * n_t3
    nn = len(mesh["nodes"])

    snap_path = ev_dir / "cb_committed_state_v3.bin"
    rec_path = ev_dir / "cb_hold_receipt_v3.manifest"
    dat_path = ev_dir / "PK_C1_C00_EXP5R1_DONOR_V3_DC_OR_SOLVE.dat"
    if not dat_path.is_file():
        dat_candidates = sorted(ev_dir.glob("*.dat"))
        dat_path = dat_candidates[0] if dat_candidates else dat_path
    msg_candidates = sorted(ev_dir.glob("*.msg"))
    msg_path = msg_candidates[0] if msg_candidates else (ev_dir / "missing.msg")
    sta_candidates = sorted(ev_dir.glob("*.sta"))
    sta_path = sta_candidates[0] if sta_candidates else (ev_dir / "missing.sta")
    eb_path = ev_dir / "uel_energy_balance.csv"
    odb_path = ev_dir / "odb_extract.json"
    if not odb_path.is_file() and (ev_dir / "odb_extract.json.gz").is_file():
        odb_path = ev_dir / "odb_extract.json.gz"
    if obs_path is None and (ev_dir / "cb_obstacle_v1.txt").is_file():
        obs_path = ev_dir / "cb_obstacle_v1.txt"

    required_missing = [
        name for name, path in [
            ("cb_committed_state_v3.bin", snap_path),
            ("cb_hold_receipt_v3.manifest", rec_path),
            ("dat", dat_path),
            ("msg", msg_path),
            ("sta", sta_path),
        ]
        if not path.is_file()
    ]
    if required_missing:
        out = {
            "schema": "P0_CASE1_DONOR_V4_SIX_GATE_AUDIT_V2",
            "cli_exit_does_not_imply_scientific_acceptance": True,
            "missing_mandatory_artifacts": required_missing,
            "overall_scientific_disposition": "MISSING",
            "overall_pass": False,
        }
        if out_json is not None:
            out_json.parent.mkdir(parents=True, exist_ok=True)
            out_json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
        return out

    snap = g0a.parse_fortran_snapshot_bin(snap_path)
    rec = g0a.parse_receipt_manifest(rec_path)
    rcpt_digest_ok, rcpt_recomp_dig, rcpt_rec_dig = verify_receipt_manifest_digest(rec_path)
    sta_info = parse_sta_increments(sta_path)
    dat_incs = g0a.parse_dat_increments(dat_path)
    dat_warn = g0a.parse_dat_warnings_errors(dat_path)
    msg_audit = parse_msg_commit_audit(msg_path)

    ckpt_key = (int(snap["step"]), int(snap["inc"]))
    if ckpt_key not in dat_incs:
        out = {
            "schema": "P0_CASE1_DONOR_V4_SIX_GATE_AUDIT_V2",
            "cli_exit_does_not_imply_scientific_acceptance": True,
            "missing_checkpoint_in_dat": list(ckpt_key),
            "overall_scientific_disposition": "FAIL",
            "overall_pass": False,
        }
        if out_json is not None:
            out_json.parent.mkdir(parents=True, exist_ok=True)
            out_json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
        return out

    dat_ckpt = dat_incs[ckpt_key]
    u_full = np.zeros(2 * nn, dtype=float)
    for nid, (u1, u2, _u3) in dat_ckpt["phys"].items():
        u_full[2 * (nid - 1)] = u1
        u_full[2 * (nid - 1) + 1] = u2
    rf2_ckpt = float(dat_ckpt["rp"]["rf2"])
    u2_ckpt = float(dat_ckpt["rp"]["u2"])

    # G_CKPT_01: Governed by contract-required newly committed SV_PHASE_COMMITTED operator + global RF2 balance
    all_elems = {**mesh["quads"], **mesh["tris"]}
    sv_phase_finite = all(math.isfinite(snap["sv_phase_committed"][eid]) for eid in all_elems)
    dn_c_finite = all(math.isfinite(snap["dn_c"][nid]) for nid in range(1, nn + 1))
    sv_phase_vs_dn_c_diff = max(
        abs(snap["sv_phase_committed"][eid] - (sum(snap["dn_c"][n] for n in conn) / len(conn)))
        for eid, conn in all_elems.items()
    )
    K_sv_phase = assemble_mixed_mech_K_sparse(mesh, d_elem_by_eid=snap["sv_phase_committed"])
    g1_sv_phase = evaluate_free_mech_residual(mesh, K_sv_phase, u_full, dat_ckpt["phys"], dat_rp_rf2=rf2_ckpt)
    K_commit = assemble_mixed_mech_K_sparse(mesh, d_node=snap["dn_c"])
    g1_commit = evaluate_free_mech_residual(mesh, K_commit, u_full, dat_ckpt["phys"], dat_rp_rf2=rf2_ckpt)
    g1_disp = g1_sv_phase["disposition"] if sv_phase_finite else "FAIL"
    g1_pass = (g1_disp == "PASS")

    # G_CKPT_02: Constrained phase KKT stationarity from 64-bit snapshot
    g2_kkt = evaluate_phase_kkt_stationarity(mesh, snap)

    # G_CKPT_03: 100% accepted increment irreversibility & bounds across STA / MSG / FREQ=1 ODB / FREQ=5 DAT
    ch, rp_history = audit_odb_and_dat_channels(mesh, sta_info, dat_incs, odb_path if odb_path.is_file() else None, snap)
    sta_pairs = sta_info["accepted_pairs"]
    sta_set = set(sta_pairs)
    msg_set = set(msg_audit.get("pairs", []))
    missing_in_msg = sorted(sta_set - msg_set)
    extra_in_msg = sorted(msg_set - sta_set)
    msg_reconciles_sta = (
        bool(sta_pairs)
        and not sta_info["duplicate_accepted_pairs"]
        and msg_audit["duplicate_pair_count"] == 0
        and not missing_in_msg
        and not extra_in_msg
    )
    msg_bounds_ok = (
        msg_audit["all_finite"]
        and msg_audit.get("nnode_set") == [nn]
        and msg_audit.get("nelem_set") == [n_phys]
        and msg_audit["count_lb_viol_gt_1e7"] == 0
        and msg_audit["count_ub_viol_gt_1e7"] == 0
        and (msg_audit["max_lb_viol"] is not None and msg_audit["max_lb_viol"] <= TOL_IRREV)
        and (msg_audit["max_ub_viol"] is not None and msg_audit["max_ub_viol"] <= TOL_IRREV)
    )
    g3_sub_disps = [
        "PASS" if (sta_info["present"] and bool(sta_pairs) and not sta_info["duplicate_accepted_pairs"]) else "FAIL",
        "PASS" if (not msg_audit["has_forrtl_error"] and not msg_audit.get("has_a6_fatal") and msg_reconciles_sta and msg_bounds_ok) else "FAIL",
        "PASS" if (not dat_warn["has_ur3_warning"] and not dat_warn["has_nrp_dof1_warning"] and dat_warn["error_count"] == 0 and ch["dat_freq5"]["pass"]) else "FAIL",
        ch["odb_freq1"]["disposition"],
    ]
    g3_disp = _aggregate_disposition(g3_sub_disps)
    g3_pass = (g3_disp == "PASS")

    # G_CKPT_04: Snapshot provenance + IMIX8 + receipt equality + 11,360 active vs 264 storage ABI + ODB parity
    dat_u3_vals = [dat_ckpt["phys"][nid][2] for nid in range(1, nn + 1)]
    dat_u3_finite = all(math.isfinite(x) for x in dat_u3_vals)
    dat_u3_diff = max(abs(dat_ckpt["phys"][nid][2] - snap["dn_c"][nid]) for nid in range(1, nn + 1)) if (dat_u3_finite and dn_c_finite) else float("nan")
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

    active_hp_finite = all(math.isfinite(x) for x in active_hist_list)
    t3_slots_finite = all(math.isfinite(x) for x in t3_storage_slots)
    t3_slots_zero = t3_slots_finite and all(x == 0.0 for x in t3_storage_slots)

    rec_ih = int(rec.get("digest", -1)) if "digest" in rec else None
    rec_ih2 = int(rec.get("obstacle_digest", -1)) if "obstacle_digest" in rec else None
    rec_ih_art = int(rec.get("obstacle_artifact_digest", -1)) if "obstacle_artifact_digest" in rec else None
    rec_step = int(rec.get("step", -1)) if "step" in rec else None
    rec_inc = int(rec.get("inc", -1)) if "inc" in rec else None
    rec_matches_snap = (
        rcpt_digest_ok
        and rec_ih == int(snap["digest"])
        and rec_ih2 == int(snap["obstacle_digest"])
        and rec_ih_art == int(snap["obstacle_artifact_digest"])
        and rec_step == int(snap["step"])
        and rec_inc == int(snap["inc"])
    )

    obs_conn_match = True
    obs_art_match = True
    expected_conn_i64 = None
    expected_art_i64 = None
    if obs_path is not None and obs_path.is_file():
        obs_hdr = g0a.parse_receipt_manifest(obs_path)
        if "conn_digest" in obs_hdr:
            expected_conn_i64 = _to_signed_i64(int(obs_hdr["conn_digest"], 16))
            obs_conn_match = (int(snap["conn_digest"]) == expected_conn_i64)
        expected_art_i64 = ihash_str(0, _sha256_upper(obs_path))
        obs_art_match = (int(snap["obstacle_artifact_digest"]) == expected_art_i64)

    step1_incs = [inc for st, inc in sta_pairs if st == expected_step]
    is_step1_terminal_inc = bool(step1_incs) and int(snap["inc"]) == max(step1_incs)
    ckpt_identity_ok = (
        int(snap["step"]) == expected_step
        and is_step1_terminal_inc
        and math.isfinite(float(snap["step_time"]))
        and abs(float(snap["step_time"]) - expected_step_time) <= TOL_TIME_U2
        and math.isfinite(u2_ckpt)
        and abs(u2_ckpt - expected_u2_mm) <= TOL_TIME_U2
    )
    odb_parity_ok = (
        ch["odb_freq1"]["present"]
        and ch["odb_freq1"].get("ckpt_active_11360_sdv2_matched_count") == n_active_hp
        and ch["odb_freq1"].get("ckpt_active_11360_sdv2_max_abs_diff") is not None
        and math.isfinite(ch["odb_freq1"]["ckpt_active_11360_sdv2_max_abs_diff"])
        and ch["odb_freq1"]["ckpt_active_11360_sdv2_max_abs_diff"] <= TOL_SDV2_FLOAT32
    )
    g4_checks_finite_nonmissing = (
        bool(snap["imix8_digest_verified"])
        and rec_matches_snap
        and int(snap["conn_digest"]) != 0
        and obs_conn_match
        and obs_art_match
        and ckpt_identity_ok
        and dn_c_finite
        and dat_u3_finite
        and math.isfinite(dat_u3_diff)
        and dat_u3_diff <= TOL_IRREV
        and active_hp_finite
        and t3_slots_zero
    )
    if not ch["odb_freq1"]["present"]:
        g4_disp = "MISSING" if g4_checks_finite_nonmissing else "FAIL"
    elif g4_checks_finite_nonmissing and odb_parity_ok:
        g4_disp = "PASS"
    else:
        g4_disp = "FAIL"
    g4_pass = (g4_disp == "PASS")

    # G_CKPT_05: Causal damage trigger & incomplete fracture
    max_dn = max(snap["dn_c"].values())
    min_dn = min(snap["dn_c"].values())
    damaged_x = [mesh["nodes"][nid][0] for nid, dval in snap["dn_c"].items() if dval >= 0.50]
    x_tip_05 = max(damaged_x) if damaged_x else None
    g5_finite = dn_c_finite and math.isfinite(rf2_ckpt) and math.isfinite(u2_ckpt)
    g5_pass = (
        g5_finite
        and min_dn >= -TOL_IRREV
        and max_dn <= 1.0 + TOL_IRREV
        and max_dn >= 0.50
        and rf2_ckpt > 0.20
        and x_tip_05 is not None
        and x_tip_05 < 1.0 - 1e-6
    )
    g5_disp = "PASS" if g5_pass else "FAIL"

    # G_CKPT_06: Explicit incremental & cumulative work-energy accounting
    energy_audit = audit_energy_phases(
        eb_path,
        sta_info=sta_info,
        rp_history=rp_history,
        expected_hold_u2_mm=expected_u2_mm,
        require_step2=require_step2,
        odb_present=bool(ch["odb_freq1"]["present"]),
    )
    g6_disp = str(energy_audit.get("disposition", "MISSING"))
    g6_pass = bool(energy_audit.get("pass", False)) and g6_disp == "PASS"

    gate_dispositions = [g1_disp, g2_kkt["disposition"], g3_disp, g4_disp, g5_disp, g6_disp]
    overall_disp = _aggregate_disposition(gate_dispositions)

    qstat_txt = qstat_path.read_text(encoding="utf-8", errors="replace") if (qstat_path and qstat_path.is_file()) else ""
    out = {
        "schema": "P0_CASE1_DONOR_V4_SIX_GATE_AUDIT_V2",
        "cli_exit_does_not_imply_scientific_acceptance": True,
        "overall_scientific_disposition": overall_disp,
        "overall_pass": (overall_disp == "PASS"),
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
            "expected_step": expected_step,
            "expected_step_time": expected_step_time,
            "expected_u2_mm": expected_u2_mm,
            "is_step1_terminal_sta_inc": is_step1_terminal_inc,
            "identity_pass": ckpt_identity_ok,
        },
        "G_CKPT_01_newly_committed_mechanical_equilibrium": {
            "governing_operator": "SV_PHASE_COMMITTED",
            "sv_phase_committed_finite": sv_phase_finite,
            "sv_phase_vs_dn_c_centroid_max_abs_diff": float(sv_phase_vs_dn_c_diff),
            "sv_phase_matches_dn_c_centroid_1e12": sv_phase_vs_dn_c_diff <= 1e-12,
            "sv_phase_committed_operator": g1_sv_phase,
            "dn_c_centroid_operator": g1_commit,
            "disposition": g1_disp,
            "pass": g1_pass,
        },
        "G_CKPT_02_committed_phase_kkt_stationarity": g2_kkt,
        "G_CKPT_03_100pct_accepted_increment_irreversibility_and_bounds": {
            "sta_summary": sta_info,
            "msg_commit_audit": {k: v for k, v in msg_audit.items() if k != "rows"},
            "sta_vs_msg_reconciliation": {
                "exact_100pct_coverage": msg_reconciles_sta,
                "missing_in_msg": missing_in_msg,
                "extra_in_msg": extra_in_msg,
                "bounds_pass": msg_bounds_ok,
            },
            "dat_warnings_errors": dat_warn,
            "dat_freq5": ch["dat_freq5"],
            "odb_freq1": ch["odb_freq1"],
            "disposition": g3_disp,
            "pass": g3_pass,
        },
        "G_CKPT_04_authenticated_64bit_snapshot_provenance": {
            "imix8_digest_verified": bool(snap["imix8_digest_verified"]),
            "receipt_manifest_digest_verified": rcpt_digest_ok,
            "receipt_computed_manifest_digest": rcpt_recomp_dig,
            "receipt_recorded_manifest_digest": rcpt_rec_dig,
            "receipt_ih": rec_ih,
            "snapshot_ih": int(snap["digest"]),
            "receipt_ih2": rec_ih2,
            "snapshot_ih2": int(snap["obstacle_digest"]),
            "receipt_ih_art": rec_ih_art,
            "snapshot_ih_art": int(snap["obstacle_artifact_digest"]),
            "snapshot_ih3_conn": int(snap["conn_digest"]),
            "expected_obstacle_conn_digest": expected_conn_i64,
            "expected_obstacle_artifact_digest": expected_art_i64,
            "receipt_matches_snapshot": rec_matches_snap,
            "obstacle_conn_digest_match": obs_conn_match,
            "obstacle_artifact_digest_match": obs_art_match,
            "checkpoint_identity_pass": ckpt_identity_ok,
            "max_dn_c_vs_dat_u3_diff": float(dat_u3_diff) if math.isfinite(dat_u3_diff) else None,
            "active_11360_finite": active_hp_finite,
            "active_11360_min_H": float(min(active_hist_list)) if active_hp_finite else None,
            "active_11360_max_H": float(max(active_hist_list)) if active_hp_finite else None,
            "t3_264_storage_slots_finite": t3_slots_finite,
            "t3_264_storage_slots_strict_zero": t3_slots_zero,
            "t3_264_storage_slots_min": float(min(t3_storage_slots)) if t3_slots_finite else None,
            "t3_264_storage_slots_max": float(max(t3_storage_slots)) if t3_slots_finite else None,
            "odb_present": ch["odb_freq1"]["present"],
            "odb_11360_sdv2_matched_count": ch["odb_freq1"].get("ckpt_active_11360_sdv2_matched_count"),
            "odb_11360_sdv2_max_abs_diff": ch["odb_freq1"].get("ckpt_active_11360_sdv2_max_abs_diff"),
            "odb_parity_pass": odb_parity_ok,
            "disposition": g4_disp,
            "pass": g4_pass,
        },
        "G_CKPT_05_causal_damage_trigger_and_incomplete_fracture": {
            "finite": g5_finite,
            "min_dn_c": float(min_dn) if dn_c_finite else None,
            "max_dn_c": float(max_dn) if dn_c_finite else None,
            "rf2_ckpt_kN": rf2_ckpt if math.isfinite(rf2_ckpt) else None,
            "x_tip_d_ge_05_mm": float(x_tip_05) if x_tip_05 is not None else None,
            "disposition": g5_disp,
            "pass": g5_pass,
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
    ap.add_argument("--obs", type=Path, default=PKG_SOLVE_DIR / "cb_obstacle_v1.txt")
    ap.add_argument("--qstat", type=Path, default=None)
    ap.add_argument("--out-json", type=Path, default=THIS_DIR / "P0_C1_DONOR_V4_SIX_GATE_AUDIT.json")
    ap.add_argument("--require-step2", action="store_true")
    ap.add_argument("--strict-gate", action="store_true", help="Exit non-zero (2) unless overall_scientific_disposition == PASS.")
    args = ap.parse_args()
    if args.selftest:
        return _run_selftest()
    res = audit_donor_solve(
        args.ev_dir,
        args.inp,
        qstat_path=args.qstat,
        out_json=args.out_json,
        obs_path=args.obs,
        require_step2=args.require_step2,
    )
    print(json.dumps(res, indent=2))
    if args.strict_gate and res.get("overall_scientific_disposition") != "PASS":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
