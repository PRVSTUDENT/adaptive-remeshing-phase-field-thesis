#!/usr/bin/env python3
"""Offline verification of EXP_V5_R2 (C1 Regime B), Case 2 V4 packages, and isolated 4-file controller candidate."""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import py_compile
import re
import subprocess
import tempfile

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[4]
CTRL_DIR = REPO_ROOT / "results/validation/adaptive_increment_controller_v1"
CAND_DIR = CTRL_DIR / "controller_exp_v5_r2_c2_dc_candidate"
SUMMARY_PATH = CAND_DIR / "CANDIDATE_SUMMARY.json"
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"

SRC_R1_FOR = PKG_BASE / "P0_case1_c00_exp5_r1_donor_v6_entryq/solve/f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
EXP_V5_R1_SHA = "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120"
FROZEN_UEL_PATH = REPO_ROOT / "models/pandey_kumar_mode1/155_c5_candidate_mesh/f42_mixed_uel.for"
FROZEN_UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
EXP_V5_R2_UEL = "f42_mixed_uel_committed_obstacle_exp_v5_r2.for"

RHO_L = 1.0e8
RHO_U = 1.0e8
EPS_REG = 1.0e-7
ENF_TOL = 3.0e-8


def _sha_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ienforce_eval(
    ul: np.ndarray,
    rl_in: np.ndarray,
    al_in: np.ndarray,
    d_lb: np.ndarray,
    d_ub: np.ndarray,
    act_l: np.ndarray,
    act_u: np.ndarray,
    mode: str,
) -> tuple[np.ndarray, np.ndarray]:
    """Exact mirror of SUBROUTINE IENFORCE for EXP_V5_R1 ('r1') vs EXP_V5_R2 ('r2')."""
    nloc = len(ul)
    rl = rl_in.copy()
    al = al_in.copy()
    cfix = np.zeros(nloc, dtype=int)
    fixv = np.zeros(nloc, dtype=float)
    for i in range(nloc):
        if act_l[i] == 1:
            cfix[i] = 1
            fixv[i] = d_lb[i]
        elif act_u[i] == 1:
            cfix[i] = 1
            fixv[i] = d_ub[i]

    # Regime (B)
    for i in range(nloc):
        if cfix[i] == 0:
            c_v = d_lb[i] - ul[i]
            if c_v > 0.0:
                if mode == "r1":
                    rl[i] += RHO_L * c_v
                    al[i, i] += RHO_L
                elif mode == "r2":
                    if c_v < EPS_REG:
                        p_v = 0.5 * (RHO_L / EPS_REG) * (c_v ** 2)
                        dp_v = (RHO_L / EPS_REG) * c_v
                    else:
                        p_v = RHO_L * (c_v - 0.5 * EPS_REG)
                        dp_v = RHO_L
                    rl[i] += p_v
                    al[i, i] += dp_v
                else:
                    raise ValueError(mode)
            c_u = ul[i] - d_ub[i]
            if c_u > 0.0:
                if mode == "r1":
                    rl[i] -= RHO_U * c_u
                    al[i, i] += RHO_U
                else:
                    if c_u < EPS_REG:
                        p_u = 0.5 * (RHO_U / EPS_REG) * (c_u ** 2)
                        dp_u = (RHO_U / EPS_REG) * c_u
                    else:
                        p_u = RHO_U * (c_u - 0.5 * EPS_REG)
                        dp_u = RHO_U
                    rl[i] -= p_u
                    al[i, i] += dp_u

    # Regime (A): exact equality row/column elimination
    for i in range(nloc):
        if cfix[i] == 0:
            for k in range(nloc):
                if cfix[k] == 1:
                    rl[i] -= al[i, k] * (fixv[k] - ul[k])
    for i in range(nloc):
        if cfix[i] == 1:
            rl[i] = fixv[i] - ul[i]
            for j in range(nloc):
                al[i, j] = 0.0
                al[j, i] = 0.0
            al[i, i] = 1.0
    return rl, al


def _q4_phase_element(h_size: float, H_gp: float, Gc: float = 0.0027, l0: float = 0.0075) -> tuple[np.ndarray, np.ndarray]:
    """2x2 Gauss-integrated Q4 square element phase-field stiffness K and driving RHS f."""
    gp = [-1.0 / np.sqrt(3.0), 1.0 / np.sqrt(3.0)]
    K = np.zeros((4, 4), dtype=float)
    f = np.zeros(4, dtype=float)
    c_grad = Gc * l0
    c_mass = (Gc / l0) + 2.0 * H_gp
    jdet = 0.25 * (h_size ** 2)
    inv_j = 2.0 / h_size
    for xi in gp:
        for eta in gp:
            N = 0.25 * np.array([
                (1.0 - xi) * (1.0 - eta),
                (1.0 + xi) * (1.0 - eta),
                (1.0 + xi) * (1.0 + eta),
                (1.0 - xi) * (1.0 + eta),
            ])
            dN_dx = 0.25 * inv_j * np.array([-(1.0 - eta), (1.0 - eta), (1.0 + eta), -(1.0 + eta)])
            dN_dy = 0.25 * inv_j * np.array([-(1.0 - xi), -(1.0 + xi), (1.0 + xi), (1.0 - xi)])
            K += jdet * (c_grad * (np.outer(dN_dx, dN_dx) + np.outer(dN_dy, dN_dy)) + c_mass * np.outer(N, N))
            f += jdet * (2.0 * H_gp) * N
    return K, f


def _assemble_patch(d_vec: np.ndarray, elems: list[tuple[list[int], np.ndarray, np.ndarray]], d_lb: np.ndarray, d_ub: np.ndarray, act_l: np.ndarray, act_u: np.ndarray, mode: str):
    n = len(d_vec)
    R = np.zeros(n, dtype=float)
    J = np.zeros((n, n), dtype=float)
    R_unc = np.zeros(n, dtype=float)
    for idx, Ke, fe in elems:
        ul = d_vec[idx]
        rl_u = fe - Ke @ ul
        R_unc[idx] += rl_u
        rl, al = _ienforce_eval(ul, rl_u, Ke, d_lb[idx], d_ub[idx], act_l[idx], act_u[idx], mode)
        R[idx] += rl
        for a, ia in enumerate(idx):
            for b, ib in enumerate(idx):
                J[ia, ib] += al[a, b]
    return R, J, R_unc


def _newton_solve(d_init: np.ndarray, elems, d_lb, d_ub, act_l, act_u, mode: str, use_ls: bool, max_iters: int = 30, tol: float = 1.0e-10):
    d = d_init.copy()
    hist_res = []
    for it in range(1, max_iters + 1):
        R, J, R_unc = _assemble_patch(d, elems, d_lb, d_ub, act_l, act_u, mode)
        mr = float(np.max(np.abs(R)))
        hist_res.append(mr)
        if mr <= tol:
            return True, it, d, hist_res, R_unc
        du = np.linalg.solve(J, R)
        alpha = 1.0
        if use_ls:
            for ls_try in range(4):
                R_try, _, _ = _assemble_patch(d + alpha * du, elems, d_lb, d_ub, act_l, act_u, mode)
                if float(np.linalg.norm(R_try)) <= 0.5 * float(np.linalg.norm(R)):
                    break
                alpha = max(1.0e-4, 0.25 * alpha)
        d = d + alpha * du
    R, _, R_unc = _assemble_patch(d, elems, d_lb, d_ub, act_l, act_u, mode)
    hist_res.append(float(np.max(np.abs(R))))
    return False, max_iters, d, hist_res, R_unc


def _build_3x2_crack_tip_patch():
    """6-element (12-node) Q4 Mode-I crack-tip mesh with real Gc/l0 parameters."""
    # Node grid: 4 cols x 3 rows = 12 nodes, h = 0.002 mm (typical fine Case 2 zone)
    elems = []
    h = 0.002
    H_vals = [0.25, 0.48, 0.12, 0.22, 0.45, 0.11]  # non-uniform fracture driving H (kN/mm^2)
    e_conn = [
        [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6],
        [4, 5, 9, 8], [5, 6, 10, 9], [6, 7, 11, 10],
    ]
    for idx, H in zip(e_conn, H_vals):
        Ke, fe = _q4_phase_element(h, H)
        elems.append((idx, Ke, fe))
    return 12, elems


def test_c1_continuity_and_consistent_tangent_finite_diff() -> None:
    rng = np.random.default_rng(20261217)
    Ke = np.diag([4.2, 4.2, 4.2, 4.2]) - 0.3 * np.ones((4, 4))
    fe = np.array([1.1, 1.2, 0.9, 1.0])
    d_lb = np.full(4, 0.60)
    d_ub = np.full(4, 1.00)
    act_l = np.zeros(4, dtype=int)
    act_u = np.zeros(4, dtype=int)

    # Check exact C0 residual & C1 tangent continuity across c_v = 0 and c_v = EPS_REG
    for c_mid in (0.0, EPS_REG):
        ul0 = np.full(4, d_lb[0] - c_mid)
        c0_act = float(d_lb[0] - ul0[0])
        rl0, al0 = _ienforce_eval(ul0, fe - Ke @ ul0, Ke, d_lb, d_ub, act_l, act_u, "r2")
        for sign in (-1.0e-12, 1.0e-12):
            ul = np.full(4, d_lb[0] - (c_mid + sign))
            c_act = float(d_lb[0] - ul[0])
            rl, al = _ienforce_eval(ul, fe - Ke @ ul, Ke, d_lb, d_ub, act_l, act_u, "r2")
            dp_act = (RHO_L / EPS_REG) * c_act if 0.0 < c_act < EPS_REG else (RHO_L if c_act >= EPS_REG else 0.0)
            dp_mid = (RHO_L / EPS_REG) * c0_act if 0.0 < c0_act < EPS_REG else (RHO_L if c0_act >= EPS_REG else 0.0)
            assert np.max(np.abs(rl - rl0)) < 1.1e-4
            assert abs((al[0, 0] - al0[0, 0]) - (dp_act - dp_mid)) < 1.0e-9
    # Contrast: R1 has a full 1.0e8 tangent jump across c_v = 0
    r1_m, a1_m = _ienforce_eval(np.full(4, d_lb[0] + 1.0e-12), fe - Ke @ np.full(4, d_lb[0] + 1.0e-12), Ke, d_lb, d_ub, act_l, act_u, "r1")
    r1_p, a1_p = _ienforce_eval(np.full(4, d_lb[0] - 1.0e-12), fe - Ke @ np.full(4, d_lb[0] - 1.0e-12), Ke, d_lb, d_ub, act_l, act_u, "r1")
    assert abs((a1_p[0, 0] - a1_m[0, 0]) - RHO_L) < 1.0e-3

    # Check consistent tangent: -dRL/dUL == AL to 1e-4 across interior of each piece (avoids 1-ULP kink straddle)
    h_fd = 1.0e-10
    for cv in (-1.0e-5, 2.0e-9, 5.0e-8, 0.95e-7, 1.05e-7, 5.0e-6):
        ul = np.full(4, d_lb[0] - cv) + rng.normal(0.0, 1.0e-12, size=4)
        rl, al = _ienforce_eval(ul, fe - Ke @ ul, Ke, d_lb, d_ub, act_l, act_u, "r2")
        J_fd = np.zeros((4, 4), dtype=float)
        for j in range(4):
            up = ul.copy()
            um = ul.copy()
            up[j] += h_fd
            um[j] -= h_fd
            rp, _ = _ienforce_eval(up, fe - Ke @ up, Ke, d_lb, d_ub, act_l, act_u, "r2")
            rm, _ = _ienforce_eval(um, fe - Ke @ um, Ke, d_lb, d_ub, act_l, act_u, "r2")
            J_fd[:, j] = -(rp - rm) / (2.0 * h_fd)
        rel_err = float(np.max(np.abs(al - J_fd))) / max(1.0, float(np.max(np.abs(al))))
        assert rel_err < 1.0e-6, f"Tangent relative mismatch at c_v={cv}: rel={rel_err}"


def test_smooth_state_regression_parity_vs_r1() -> None:
    """R2 is bit-identical to R1 on all active nodes and unconstrained smooth states (d >= d_lb, d <= d_ub)."""
    rng = np.random.default_rng(42)
    Ke, fe = _q4_phase_element(0.002, 0.35)
    d_lb = np.array([0.45, 0.62, 0.58, 0.30])
    d_ub = np.ones(4)
    for act_l, act_u in [
        (np.array([0, 0, 0, 0]), np.array([0, 0, 0, 0])),
        (np.array([1, 0, 1, 0]), np.array([0, 0, 0, 0])),
        (np.array([0, 1, 0, 0]), np.array([0, 0, 0, 1])),
    ]:
        for _ in range(10):
            ul = d_lb + rng.uniform(0.0, 0.2, size=4)
            ul = np.minimum(ul, d_ub)
            rl_in = fe - Ke @ ul
            rl1, al1 = _ienforce_eval(ul, rl_in, Ke, d_lb, d_ub, act_l, act_u, "r1")
            rl2, al2 = _ienforce_eval(ul, rl_in, Ke, d_lb, d_ub, act_l, act_u, "r2")
            assert np.max(np.abs(rl1 - rl2)) == 0.0
            assert np.max(np.abs(al1 - al2)) == 0.0


def test_reproduces_r1_period2_chatter_and_proves_r2_resolution() -> None:
    """Reproduce exact R1 period-2 chatter / LS stall near d_lb and prove R2 C1 resolution across hold steps."""
    nn, elems = _build_3x2_crack_tip_patch()
    act_l = np.zeros(nn, dtype=int)
    act_u = np.zeros(nn, dtype=int)
    d_ub = np.ones(nn)
    # Unconstrained solution at current H establishes realistic crack-tip profile; raise d_lb by tiny hold gap
    _, elems_t0 = _build_3x2_crack_tip_patch()
    ok0, _, d_eq0, _, _ = _newton_solve(np.full(nn, 0.5), elems_t0, np.zeros(nn), d_ub, act_l, act_u, "r1", use_ls=False)
    assert ok0

    # Slight hold H relaxation on crack-tip elements produces trial violation ~2e-8..5e-7 at inactive nodes (Case 2 Inc 456)
    elems_hold = [(idx, Ke, 0.99 * fe) for idx, Ke, fe in elems]
    d_lb = d_eq0.copy()
    d_init = d_lb.copy()

    # R1 must reproduce persistent period-2 chatter / non-convergence for both full Newton and line search
    ok_r1_nols, _, _, h_r1_nols, _ = _newton_solve(d_init, elems_hold, d_lb, d_ub, act_l, act_u, "r1", use_ls=False, max_iters=25)
    assert not ok_r1_nols, f"Expected R1 NOLS period-2 chatter, got {h_r1_nols}"
    assert h_r1_nols[-1] > 1.0e-3 and h_r1_nols[-3] > 1.0e-3
    assert abs(h_r1_nols[-1] - h_r1_nols[-3]) < 1.0e-4  # exact period-2 orbit

    ok_r1_ls, _, _, h_r1_ls, _ = _newton_solve(d_init, elems_hold, d_lb, d_ub, act_l, act_u, "r1", use_ls=True, max_iters=25)
    assert not ok_r1_ls and h_r1_ls[-1] > 1.0e-4

    # R2 (EPS_REG=1e-7) must resolve cleanly for both use_ls=False and use_ls=True over 3 consecutive hold steps
    for ls_flag in (False, True):
        dc = d_init.copy()
        dlb_cur = d_lb.copy()
        al_cur = act_l.copy()
        for factor in (0.99, 0.985, 0.98):
            elems_step = [(idx, Ke, factor * fe) for idx, Ke, fe in elems]
            ok_r2, it_r2, dc_new, hist_r2, r_unc = _newton_solve(dc, elems_step, dlb_cur, d_ub, al_cur, act_u, "r2", use_ls=ls_flag, max_iters=25)
            assert ok_r2, f"R2 failed (LS={ls_flag}, factor={factor}): {hist_r2}"
            assert it_r2 <= 25
            # Verify obstacle tolerance (gap >= -ENF_TOL) and Phase-KKT stationarity <= 1e-6
            min_gap = float(np.min(dc_new - dlb_cur))
            assert min_gap >= -ENF_TOL, f"Violation {min_gap} exceeded ENF_TOL"
            # Complementarity: at committed/violating nodes r_unc <= 0 (restoring force against d_lb)
            for i in range(nn):
                if dc_new[i] > dlb_cur[i] + ENF_TOL:
                    assert abs(r_unc[i]) <= 1.0e-6
                else:
                    assert r_unc[i] <= 1.0e-6
            # Simulate end-of-increment ICOMMIT_NODES commit + monotone d_lb update
            for i in range(nn):
                if dlb_cur[i] - dc_new[i] > ENF_TOL or (al_cur[i] == 0 and r_unc[i] <= 0.0 and dc_new[i] <= dlb_cur[i] + 1.0e-12):
                    al_cur[i] = 1
                dlb_cur[i] = max(dlb_cur[i], min(1.0, dc_new[i]))
            dc = np.maximum(dc_new, dlb_cur)


def test_exp_v5_r2_fortran_minimal_diff_physics_abi_and_gfortran() -> None:
    assert FROZEN_UEL_PATH.is_file() and _sha_upper(FROZEN_UEL_PATH) == FROZEN_UEL_SHA
    assert SRC_R1_FOR.is_file() and _sha_upper(SRC_R1_FOR) == EXP_V5_R1_SHA

    r2_dc_for = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/dc" / EXP_V5_R2_UEL
    r2_sv_for = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve" / EXP_V5_R2_UEL
    assert _sha_upper(r2_dc_for) == _sha_upper(r2_sv_for)

    r1_txt = SRC_R1_FOR.read_text(encoding="utf-8").replace("\r\n", "\n")
    r2_txt = r2_dc_for.read_text(encoding="utf-8").replace("\r\n", "\n")

    # Minimal diff check: changed lines strictly within IENFORCE + IA6_ANCHOR
    diff_lines = [
        ln for ln in difflib.unified_diff(r1_txt.splitlines(), r2_txt.splitlines(), lineterm="", n=0)
        if ln.startswith(("+", "-")) and not ln.startswith(("+++", "---"))
    ]
    assert len(diff_lines) <= 45, f"Unexpectedly large Fortran diff ({len(diff_lines)} lines)"
    joined_diff = "\n".join(diff_lines)
    assert "EPS_REG=1.0D-7" in joined_diff
    assert "0.5D0*(RHO_L/EPS_REG)*C_V*C_V" in joined_diff
    assert "(RHO_L/EPS_REG)*C_V" in joined_diff

    # Ensure ABI, monotone enforcement, and all other subroutines untouched byte-for-byte
    assert "A6CBSTATE_v3" in r2_txt and "ENF_TOL" in r2_txt and "3.0D-8" in r2_txt
    assert r1_txt.split("SUBROUTINE IENFORCE")[0] == r2_txt.split("SUBROUTINE IENFORCE")[0]
    assert (
        r1_txt.split("SUBROUTINE ICOMMIT_NODES")[1].split("SUBROUTINE IA6_ANCHOR")[0]
        == r2_txt.split("SUBROUTINE ICOMMIT_NODES")[1].split("SUBROUTINE IA6_ANCHOR")[0]
    )

    # Self-anchor digest verification
    b_mod = _load_mod("build_exp_v5_r2_c2_pilot", CTRL_DIR / "build_exp_v5_r2_c2_pilot.py")
    recomputed_anchor = b_mod.compute_ia6_anchor_sha(r2_txt)
    assert recomputed_anchor in r2_txt.replace("'//\n     1      '", "")
    # Direct match on 32+32 split lines
    assert f"'{recomputed_anchor[:32]}'" in r2_txt and f"'{recomputed_anchor[32:]}'" in r2_txt

    # Case 2 V4 physics preserved in .inp (Gc=0.0027, l0=0.0075, E=210, nu=0.3, k=1e-7, LINE SEARCH=4)
    c2_v3_inp = PKG_BASE / "P1_case2_c00_exp5_r1_donor_v3_entryq/dc/PK_C2_C00_EXP5R1_DONOR_V3.inp"
    c2_v4_inp = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/dc/PK_C2_C00_EXP5R2_DONOR_V4.inp"
    c2_v4_sv_inp = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp"
    assert _sha_upper(c2_v4_inp) == _sha_upper(c2_v4_sv_inp)
    inp_diff = [
        ln for ln in difflib.unified_diff(c2_v3_inp.read_text().splitlines(), c2_v4_inp.read_text().splitlines(), lineterm="", n=0)
        if ln.startswith(("+", "-")) and not ln.startswith(("+++", "---"))
    ]
    assert len(inp_diff) == 6  # strictly 3 header/label/heading lines replaced
    c2_v4_txt = c2_v4_inp.read_text(encoding="utf-8")
    assert "0.0027" in c2_v4_txt and "0.0075" in c2_v4_txt and "210." in c2_v4_txt and "*CONTROLS, PARAMETERS=LINE SEARCH\n4\n" in c2_v4_txt

    # Compiler check via mingw gfortran -c
    b_mod.compile_check_fortran(r2_dc_for)


def test_case2_v4_packages_candidate_and_stage2_roundtrip(tmp_path: Path) -> None:
    s = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    assert s["live_controller_modified"] is False
    assert s["new_pbs_submitted"] == 0
    assert s["queue"] == "entryq"
    assert s["uel_r2"]["base_uel_sha256"] == EXP_V5_R1_SHA
    assert s["uel_r2"]["frozen_uel_preserved_sha256"] == FROZEN_UEL_SHA

    # 1. Live controller untouched & 4 candidate files exact + valid syntax
    for name, info in s["candidate_files"].items():
        live_p = REPO_ROOT / info["live_relpath"]
        cand_p = REPO_ROOT / info["candidate_relpath"]
        assert _sha_upper(live_p) == info["live_before_sha256"], f"Live {name} modified unexpectedly"
        assert _sha_upper(cand_p) == info["candidate_after_sha256"]
        assert "PK_C2_C00_EXP5R2_DONOR_V4" not in live_p.read_text(encoding="utf-8")
        if name.endswith(".py"):
            py_compile.compile(str(cand_p), doraise=True)
        else:
            subprocess.run(
                [
                    "powershell", "-NoProfile", "-Command",
                    f"$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{cand_p}',[ref]$t,[ref]$e);if($e.Count -ne 0){{exit 1}}",
                ],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                check=True,
            )

    cand_trust = _load_mod("cand_r2_trust", CAND_DIR / "exp_v5_g0_patch_trust_root.py")
    cand_pre = _load_mod("cand_r2_pre", CAND_DIR / "preflight_package49_authorization.py")

    ch = s["dc_then_solve_chain_plan"][0]
    dc = ch["stage1_dc"]
    sv = ch["offline_stage2_solve"]
    for rec in (dc, sv):
        mpath = REPO_ROOT / rec["manifest_rel"]
        assert _sha_upper(mpath) == rec["manifest_sha256"]
        man = json.loads(mpath.read_text(encoding="utf-8"))
        pkg_dir = mpath.parent
        for fname, hex_low in man["files"].items():
            assert _sha_upper(pkg_dir / fname).lower() == hex_low, fname
        assert man["files"][EXP_V5_R2_UEL].upper() == s["uel_r2"]["sha256"]
        assert f"uel_anchor={s['uel_r2']['anchor_sha256']}\n" in (pkg_dir / "cb_obstacle_v1.txt").read_text(encoding="ascii")
        pbs_txt = (pkg_dir / rec["pbs"]).read_text(encoding="utf-8")
        assert "#PBS -q entryq\n" in pbs_txt
        assert f"#PBS -l walltime=0{rec['walltime_hours']}:00:00\n" in pbs_txt
        assert f'user="{EXP_V5_R2_UEL}"' in pbs_txt

    # Stage-1 DC passes candidate validation & Submit-Mode1Batch whitelist
    dc_mpath = REPO_ROOT / dc["manifest_rel"]
    dc_batch = json.loads(dc_mpath.read_text(encoding="utf-8"))
    prof = cand_trust.validate_g0_manifest(dc_batch, dc_batch["files"], dc_batch["jobs"][0], dc_mpath)
    assert prof["stage"] == 1 and prof["job"] == dc["job_id"]
    pin = cand_pre.G0_EXP5_PREFLIGHT_PROFILES[dc["contract_id"]]
    assert pin["uel_sha"] == s["uel_r2"]["sha256"] and pin["manifest_sha"] == dc["manifest_sha256"]

    # Check candidate Submit-Mode1Batch recognizes EXP_V5_R2 SHA and Invoke-GuardedSsh allows DC only
    assert s["uel_r2"]["sha256"] in (CAND_DIR / "Submit-Mode1Batch.ps1").read_text(encoding="utf-8")
    ssh_txt = (CAND_DIR / "Invoke-GuardedSsh.ps1").read_text(encoding="utf-8")
    assert "PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC\\.pbs" in ssh_txt
    assert "PK_C2_C00_EXP5R2_DONOR_V4_EQ\\.pbs" not in ssh_txt

    # Stage-2 must remain unregistered in Stage-1 candidate
    assert sv["contract_id"] not in cand_trust.G0_PROFILES
    assert sv["contract_id"] not in cand_pre.G0_EXP5_PREFLIGHT_PROFILES

    # Offline Stage-2 promoter roundtrip with mock receipt
    s2_mod = _load_mod("build_exp_v5_r2_c2_stage2_candidate", CTRL_DIR / "build_exp_v5_r2_c2_stage2_candidate.py")
    rcpt_p = tmp_path / "p1_c2_v4_r2_eq_stage1_terminal_receipt.json"
    rcpt_p.write_text(json.dumps({
        "contract_id": dc["contract_id"],
        "pbs_job_id": "1499998.mmaster02",
        "exit_status": 0,
        "datacheck_complete": True,
        "receipt_sha256": "B" * 64,
    }), encoding="utf-8")
    rec_s2 = s2_mod.build_stage2_record(rcpt_p)
    out_dir = tmp_path / "s2_cand"
    s2_mod.build_stage2_from_sources(
        (CAND_DIR / "exp_v5_g0_patch_trust_root.py").read_text(encoding="utf-8"),
        (CAND_DIR / "preflight_package49_authorization.py").read_text(encoding="utf-8"),
        (CAND_DIR / "Invoke-GuardedSsh.ps1").read_text(encoding="utf-8"),
        rec_s2,
        out_dir,
    )
    s2_trust = _load_mod("cand_r2_s2_trust", out_dir / "exp_v5_g0_patch_trust_root.py")
    s2_pre = _load_mod("cand_r2_s2_pre", out_dir / "preflight_package49_authorization.py")
    sv_mpath = REPO_ROOT / sv["manifest_rel"]
    sv_batch = json.loads(sv_mpath.read_text(encoding="utf-8"))
    prof2 = s2_trust.validate_g0_manifest(sv_batch, sv_batch["files"], sv_batch["jobs"][0], sv_mpath)
    assert prof2["stage"] == 2 and prof2["job"] == sv["job_id"]
    assert s2_pre.G0_EXP5_PREFLIGHT_PROFILES[sv["contract_id"]]["manifest_sha"] == sv["manifest_sha256"]
