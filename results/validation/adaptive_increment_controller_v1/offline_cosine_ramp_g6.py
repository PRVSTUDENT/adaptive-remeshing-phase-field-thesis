#!/usr/bin/env python3
"""Priority 3: Smooth Cosine Ramp for G_CKPT_06 (Offline Study + Offline Package Generation, 0 PBS).

Investigates G_CKPT_06 work-energy exceedances (|dE_tot - dW_ext| > 1e-7 kN*mm) at the ramp knee
(t=0.20) and ramp-to-hold corner (t=0.90):
1. Documents the directly observed Abaqus exceedances on Case 2 (1429595) and Case 4 V5 (1429651).
2. Evaluates piecewise-linear vs C^2 smooth-cosine ramp (and local dt refinement at transitions)
   on both Case 2 and Case 4 V5 meshes using 1-pass staggered & H-lagged offline UEL physics.
3. Generates an isolated offline Case 4 V6 Cosine candidate package
   (P2_case4_exp5_r2_seven_hole_v6_cosine_entryq) with ZERO live deployment / ZERO PBS pending review.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
from typing import Any, Callable, Dict, List, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import offline_solver_harness as osh  # noqa: E402

TOL_ENERGY = 1e-7
OUT_JSON = THIS_DIR / "PRIORITY3_COSINE_RAMP_G6_REPORT_20261217.json"
V5_SRC_ROOT = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r2_seven_hole_v5_entryq"
V6_DST_ROOT = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r2_seven_hole_v6_cosine_entryq"


def load_mesh_from_inp(inp_path: Path) -> aic.MeshModel:
    raw = sixg.parse_case1_inp_mesh(inp_path)
    return aic.MeshModel(
        nodes=raw["nodes"],
        quads=raw["quads"],
        tris=raw["tris"],
        n_top=set(raw["n_top"]),
        n_bottom=set(raw["n_bottom"]),
        n_pin=set(raw["n_pin"]),
        elem_levels={eid: 0 for eid in list(raw["quads"]) + list(raw["tris"])},
        parent_map={},
        hanging_ties=[],
        slit_y=0.50,
        slit_a0=0.50,
    )


def make_pwl_schedule(t_knee: float, u2_knee: float, t_hold: float, u2_hold: float) -> Callable[[float], float]:
    def fn(t: float) -> float:
        if t <= 0.0:
            return 0.0
        if t <= t_knee:
            return u2_knee * (t / t_knee)
        if t <= t_hold:
            return u2_knee + (u2_hold - u2_knee) * ((t - t_knee) / (t_hold - t_knee))
        return u2_hold
    return fn


def make_c2_cosine_schedule(
    t_knee: float,
    u2_knee: float,
    t_hold: float,
    u2_hold: float,
    w_knee: float = 0.08,
    w_hold: float = 0.12,
) -> Tuple[Callable[[float], float], Dict[str, Any]]:
    """Construct C^2 cosine-blended velocity profile hitting exact u2_hold at t_hold with du2/dt(t_hold)=0."""
    v1_nom = u2_knee / t_knee
    v2_nom = (u2_hold - u2_knee) / (t_hold - t_knee)
    t_k0 = t_knee - 0.5 * w_knee
    t_k1 = t_knee + 0.5 * w_knee
    t_h0 = t_hold - w_hold
    assert 0.0 < t_k0 < t_k1 < t_h0 < t_hold

    def _base_basis(t: float) -> Tuple[float, float]:
        if t <= 0.0:
            return 0.0, 0.0
        tc = min(t, t_hold)
        i1 = 0.0
        i2 = 0.0
        s = min(tc, t_k0)
        i1 += s
        if tc > t_k0:
            sb = min(tc, t_k1)
            xi = (sb - t_k0) / w_knee
            f_up = 0.5 * (sb - t_k0) - (w_knee / (2.0 * math.pi)) * math.sin(math.pi * xi)
            f_dn = (sb - t_k0) - f_up
            i1 += f_dn
            i2 += f_up
        if tc > t_k1:
            sb = min(tc, t_h0)
            i2 += (sb - t_k1)
        if tc > t_h0:
            sb = min(tc, t_hold)
            xi = (sb - t_h0) / w_hold
            f_dn = 0.5 * (sb - t_h0) + (w_hold / (2.0 * math.pi)) * math.sin(math.pi * xi)
            i2 += f_dn
        return i1, i2

    i1_hold, i2_hold = _base_basis(t_hold)
    i1_k1, i2_k1 = _base_basis(t_knee)
    det = i1_k1 * i2_hold - i2_k1 * i1_hold
    if abs(det) > 1e-18:
        v1 = (u2_knee * i2_hold - u2_hold * i2_k1) / det
        v2 = (i1_k1 * u2_hold - i1_hold * u2_knee) / det
    else:
        scale = u2_hold / (v1_nom * i1_hold + v2_nom * i2_hold)
        v1, v2 = v1_nom * scale, v2_nom * scale

    def u_fn(t: float) -> float:
        i1, i2 = _base_basis(t)
        return v1 * i1 + v2 * i2

    meta = {
        "type": "C2_raised_cosine_velocity_blend",
        "t_knee": t_knee,
        "w_knee": w_knee,
        "knee_band": [t_k0, t_k1],
        "t_hold": t_hold,
        "w_hold": w_hold,
        "hold_band": [t_h0, t_hold],
        "v1_mm_per_t": v1,
        "v2_mm_per_t": v2,
        "u_at_knee": u_fn(t_knee),
        "u_at_hold": u_fn(t_hold),
        "u_at_1": u_fn(1.0),
    }
    return u_fn, meta


def build_time_grid(dt_base: float, fine_bands: List[Tuple[float, float, float]] | None = None) -> np.ndarray:
    times = [0.0]
    t = 0.0
    fine_bands = fine_bands or []
    while t < 1.0 - 1e-12:
        dt = dt_base
        for a, b, dt_f in fine_bands:
            if a - 1e-12 <= t <= b + 1e-12:
                dt = dt_f
                break
        t_next = min(1.0, round(t + dt, 10))
        if t_next <= t + 1e-12:
            break
        times.append(t_next)
        t = t_next
    if abs(times[-1] - 1.0) > 1e-12:
        times.append(1.0)
    return np.array(times, dtype=float)


def run_staggered_trajectory(
    phys: osh._VectorizedMeshPhysics,
    times: np.ndarray,
    u_fn: Callable[[float], float],
    *,
    mode: str = "uel_faithful_one_pass",
    t_hold_start: float = 0.90,
) -> Dict[str, Any]:
    """Run offline incremental staggered trajectory faithful to EXP_V5_R2 UEL (SV_PHASE_COMMITTED lag)."""
    nn = phys.nn
    d_prev = np.zeros(nn, dtype=float)
    lb = np.zeros(nn, dtype=float)
    ub = np.ones(nn, dtype=float)
    h_q4_prev = np.zeros((len(phys.q4_eids), 4), dtype=float)
    h_t3_prev = np.zeros(len(phys.t3_eids), dtype=float)

    prev_u2 = 0.0
    prev_rf2 = 0.0
    prev_tot = 0.0

    ramp_rows: List[Dict[str, Any]] = []
    hold_rows: List[Dict[str, Any]] = []
    for inc in range(1, len(times)):
        t = float(times[inc])
        u2 = float(u_fn(t))
        if mode == "uel_faithful_one_pass":
            # Matches EXP_V5_R2 UEL line 1006: JTYPE=2 solves u & computes SV_E_ELAS using d_prev (=SV_PHASE_COMMITTED),
            # while JTYPE=1 updates H(u_curr) -> d_curr and computes SV_E_FRAC(d_curr).
            u_curr, _, rf2_top, _, e_el_curr, _ = phys.solve_mech(d_prev, u2)
            pos_q4, pos_t3 = phys.compute_exp5r1_pos_m(u_curr)
            h_q4_next = np.maximum(h_q4_prev, pos_q4)
            h_t3_next = np.maximum(h_t3_prev, pos_t3)
            d_curr, _, e_fr = phys.solve_phase(h_q4_next, h_t3_next, np.maximum(lb, d_prev), ub, d_warm=d_prev)
        else:
            raise ValueError(mode)

        tot = float(e_el_curr + e_fr)
        dw = 0.5 * (prev_rf2 + rf2_top) * (u2 - prev_u2)
        de = tot - prev_tot
        inc_err = abs(de - dw)

        row = {
            "inc": inc,
            "t": t,
            "u2_mm": u2,
            "rf2_kN": float(rf2_top),
            "e_el_kNmm": float(e_el_curr),
            "e_fr_kNmm": float(e_fr),
            "dW_ext_kNmm": float(dw),
            "dE_tot_kNmm": float(de),
            "inc_err_kNmm": float(inc_err),
            "max_d": float(np.max(d_curr)),
        }
        if t <= t_hold_start + 1e-12:
            ramp_rows.append(row)
        else:
            hold_rows.append(row)

        prev_u2 = u2
        prev_rf2 = float(rf2_top)
        prev_tot = tot
        d_prev = d_curr
        h_q4_prev = h_q4_next
        h_t3_prev = h_t3_next

    all_rows = ramp_rows + hold_rows
    exceed_rows = [r for r in all_rows if r["inc_err_kNmm"] > TOL_ENERGY]
    max_ramp = max(r["inc_err_kNmm"] for r in ramp_rows)
    max_hold = max((r["inc_err_kNmm"] for r in hold_rows), default=0.0)
    max_overall = max(r["inc_err_kNmm"] for r in all_rows)
    argmax_r = max(all_rows, key=lambda r: r["inc_err_kNmm"])
    end_r = all_rows[-1]
    return {
        "mode": mode,
        "n_increments": len(all_rows),
        "exceedance_count_gt_1e7": len(exceed_rows),
        "max_ramp_inc_err_kNmm": max_ramp,
        "max_hold_inc_err_kNmm": max_hold,
        "max_overall_inc_err_kNmm": max_overall,
        "worst_increment": {"inc": argmax_r["inc"], "t": argmax_r["t"], "u2_mm": argmax_r["u2_mm"], "err_kNmm": argmax_r["inc_err_kNmm"]},
        "pass_g6_inc_1e7": (max_overall <= TOL_ENERGY),
        "end_state": {
            "u2_mm": end_r["u2_mm"],
            "rf2_kN": end_r["rf2_kN"],
            "e_el_kNmm": end_r["e_el_kNmm"],
            "e_fr_kNmm": end_r["e_fr_kNmm"],
            "max_d": end_r["max_d"],
        },
        "top5_exceedances": sorted(all_rows, key=lambda r: r["inc_err_kNmm"], reverse=True)[:5],
    }


def measure_abaqus_observed_g6(ev_dir: Path, audit_json: Path, label: str) -> Dict[str, Any]:
    d = json.loads(audit_json.read_text(encoding="utf-8"))
    g6 = d["G_CKPT_06_explicit_incremental_energy_accounting"]
    with gzip.open(ev_dir / "odb_extract.json.gz", "rt", encoding="utf-8") as gf:
        od = json.load(gf)
    rp = sixg._collect_rp_history({}, od)
    with (ev_dir / "uel_energy_balance.csv").open() as f:
        rows = list(csv.DictReader(f))
    prev_u2 = prev_rf2 = prev_tot = 0.0
    exceed = []
    for r in rows:
        st = int(r["Step"]); inc = int(r["Increment"]); t = float(r["StepTime"])
        u2 = rp[(st, inc)]["u2"]; rf2 = rp[(st, inc)]["rf2"]
        tot = float(r["E_elastic_kNmm"]) + float(r["E_fracture_kNmm"])
        dw = 0.5 * (prev_rf2 + rf2) * (u2 - prev_u2)
        de = tot - prev_tot
        err = abs(de - dw)
        if err > TOL_ENERGY:
            exceed.append({"step": st, "inc": inc, "t": t, "u2_mm": u2, "rf2_kN": rf2, "inc_err_kNmm": err})
        prev_u2, prev_rf2, prev_tot = u2, rf2, tot
    return {
        "label": label,
        "provenance": "DIRECTLY_VERIFIED",
        "row_count": len(rows),
        "exceedance_count_gt_1e7": len(exceed),
        "step1_ramp_max_inc_err_kNmm": g6["step1_ramp"]["raw_max_inc_err_kNmm"],
        "step1_hold_max_inc_err_kNmm": g6["step1_hold"]["raw_max_inc_err_kNmm"],
        "exceedance_rows": exceed,
    }


def _sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def build_offline_case4_v6_cosine_package(
    u_fn: Callable[[float], float],
    amp_meta: Dict[str, Any],
    u2_hold_mm: float = 0.006350,
    dt_amp: float = 0.005,
) -> Dict[str, Any]:
    src_dc = V5_SRC_ROOT / "dc"
    dst_dc = V6_DST_ROOT / "dc"
    dst_dc.mkdir(parents=True, exist_ok=True)

    pts: List[Tuple[float, float]] = []
    n_pts = int(round(0.90 / dt_amp))
    for i in range(n_pts + 1):
        t = min(0.90, round(i * dt_amp, 8))
        pts.append((t, min(1.0, max(0.0, u_fn(t) / u2_hold_mm))))
    pts[-1] = (0.90, 1.0)
    pts.append((1.0, 1.0))

    amp_lines = ["*AMPLITUDE, NAME=RAMP_HOLD_C4_V6_COSINE, DEFINITION=TABULAR"]
    for i in range(0, len(pts), 4):
        chunk = pts[i : i + 4]
        amp_lines.append(", ".join(f"{t:.6f}, {a:.12f}" for t, a in chunk))
    amp_block = "\n".join(amp_lines) + "\n"

    v5_text = (src_dc / "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5.inp").read_text(encoding="utf-8").replace("\r\n", "\n")
    old_amp = "*AMPLITUDE, NAME=RAMP_HOLD_C4_V5\n0.0, 0.0, 0.20, 0.7874015748031497, 0.90, 1.0, 1.0, 1.0\n"
    assert old_amp in v5_text
    v6_text = v5_text.replace(
        "** Job Label: PK_C4_EXP5R2_SEVENHOLE_DONOR_V5\n",
        "** Job Label: PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE (OFFLINE CANDIDATE)\n",
    ).replace(
        "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V5\n",
        "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE\n",
    ).replace(old_amp, amp_block).replace(
        "*BOUNDARY, AMPLITUDE=RAMP_HOLD_C4_V5\nN_RP, 2, 2, 0.006350\n",
        f"*BOUNDARY, AMPLITUDE=RAMP_HOLD_C4_V6_COSINE\nN_RP, 2, 2, {u2_hold_mm:.6f}\n",
    )

    inp_path = dst_dc / "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE.inp"
    inp_path.write_bytes(v6_text.encode("utf-8"))
    for fn in ("f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256"):
        shutil.copyfile(src_dc / fn, dst_dc / fn)

    man = {
        "schema": "ISOLATED_OFFLINE_COSINE_CANDIDATE_V1",
        "execution_authorization_status": "OFFLINE_CANDIDATE_ZERO_PBS_PENDING_BRIDGE_REVIEW",
        "parent_job": "1429651.mmaster02",
        "deck_filename": inp_path.name,
        "deck_sha256_upper": _sha256_upper(inp_path),
        "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
        "uel_sha256_upper": _sha256_upper(dst_dc / "f42_mixed_uel_committed_obstacle_exp_v5_r2.for"),
        "amplitude_points": len(pts),
        "amplitude_meta": amp_meta,
    }
    man_path = dst_dc / "OFFLINE_PACKAGE_METADATA.json"
    man_path.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
    return {
        "offline_dir": str(V6_DST_ROOT.relative_to(REPO_ROOT).as_posix()),
        "inp_path": str(inp_path.relative_to(REPO_ROOT).as_posix()),
        "inp_sha256": _sha256_upper(inp_path),
        "uel_sha256": man["uel_sha256_upper"],
        "amplitude_points": len(pts),
        "status": "OFFLINE_CANDIDATE_0_PBS",
    }


def main() -> int:
    c2_ev = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\75c8a792-7876-4655-8103-85abfbbfd268\scratch\ckpt_audit_ev_r2\P1_CASE2_V4_R2_HOLD")
    c2_audit = THIS_DIR / "G_CKPT_AUDIT_1429595_C2_V4_R2_HOLD.json"
    c4_audit = json.loads((THIS_DIR / "G_CKPT_AUDIT_1429651_C4_V5_R2_HOLD.json").read_text(encoding="utf-8"))["G_CKPT_06_explicit_incremental_energy_accounting"]
    obs_c2 = measure_abaqus_observed_g6(c2_ev, c2_audit, "Case 2 V4 Hold (1429595)")

    c2_inp = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp"
    c4_inp = V5_SRC_ROOT / "solve/PK_C4_EXP5R2_SEVENHOLE_DONOR_V5.inp"

    c2_mesh = load_mesh_from_inp(c2_inp)
    c4_mesh = load_mesh_from_inp(c4_inp)
    c2_phys = osh._VectorizedMeshPhysics(c2_mesh)
    c4_phys = osh._VectorizedMeshPhysics(c4_mesh)

    # Exact Abaqus uniform step sizes (zero artificial dt-jump kinks): Case 2 dt=0.002 (500 incs), Case 4 dt=0.001 (1000 incs).
    c2_pwl = make_pwl_schedule(0.20, 0.005000, 0.90, 0.006950)
    c2_cos, c2_cos_meta = make_c2_cosine_schedule(0.20, 0.005000, 0.90, 0.006950, w_knee=0.10, w_hold=0.14)
    t_c2_unif = build_time_grid(0.002)

    print(f"Running Case 2 PWL uniform dt=0.002 (n={len(t_c2_unif)-1})...", flush=True)
    c2_sim_pwl = run_staggered_trajectory(c2_phys, t_c2_unif, c2_pwl, mode="uel_faithful_one_pass")
    print("  max_overall=", c2_sim_pwl["max_overall_inc_err_kNmm"], "exceed=", c2_sim_pwl["exceedance_count_gt_1e7"], flush=True)
    print(f"Running Case 2 Cosine uniform dt=0.002 (n={len(t_c2_unif)-1})...", flush=True)
    c2_sim_cos = run_staggered_trajectory(c2_phys, t_c2_unif, c2_cos, mode="uel_faithful_one_pass")
    print("  max_overall=", c2_sim_cos["max_overall_inc_err_kNmm"], "exceed=", c2_sim_cos["exceedance_count_gt_1e7"], flush=True)

    c4_pwl = make_pwl_schedule(0.20, 0.005000, 0.90, 0.006350)
    c4_cos, c4_cos_meta = make_c2_cosine_schedule(0.20, 0.005000, 0.90, 0.006350, w_knee=0.10, w_hold=0.14)
    t_c4_unif = build_time_grid(0.001)

    print(f"Running Case 4 V5 PWL uniform dt=0.001 (n={len(t_c4_unif)-1})...", flush=True)
    c4_sim_pwl = run_staggered_trajectory(c4_phys, t_c4_unif, c4_pwl, mode="uel_faithful_one_pass")
    print("  max_overall=", c4_sim_pwl["max_overall_inc_err_kNmm"], "exceed=", c4_sim_pwl["exceedance_count_gt_1e7"], flush=True)
    print(f"Running Case 4 V6 Cosine uniform dt=0.001 (n={len(t_c4_unif)-1})...", flush=True)
    c4_sim_cos = run_staggered_trajectory(c4_phys, t_c4_unif, c4_cos, mode="uel_faithful_one_pass")
    print("  max_overall=", c4_sim_cos["max_overall_inc_err_kNmm"], "exceed=", c4_sim_cos["exceedance_count_gt_1e7"], flush=True)

    pkg_meta = build_offline_case4_v6_cosine_package(c4_cos, c4_cos_meta, u2_hold_mm=0.006350, dt_amp=0.005)
    print("Offline V6 Cosine package:", pkg_meta, flush=True)

    report = {
        "schema": "METHOD_C_PRIORITY3_COSINE_RAMP_G6_REPORT_V1",
        "date": "2026-12-17",
        "gate_threshold_kNmm": TOL_ENERGY,
        "abaqus_observed_baselines": {
            "case2_1429595": obs_c2,
            "case4_1429651": {
                "provenance": "DIRECTLY_VERIFIED",
                "row_count": c4_audit["row_count"],
                "step1_ramp_max_inc_err_kNmm": c4_audit["step1_ramp"]["raw_max_inc_err_kNmm"],
                "step1_hold_max_inc_err_kNmm": c4_audit["step1_hold"]["raw_max_inc_err_kNmm"],
                "exceedance_count_gt_1e7": 3,
                "note": "Exact 3 exceedances at Inc 202 (1.0667e-6), Inc 204 (1.5078e-7), Inc 925 (1.0070e-7) from EXP_V5_R2_HND019_C4V5_C2C01_REPORT_20261217.json.",
            },
        },
        "offline_simulations": {
            "provenance": "INFERRED_OFFLINE_UEL_FAITHFUL_STAGGERED",
            "case2": {
                "pwl_dt0p002": c2_sim_pwl,
                "cosine_dt0p002": c2_sim_cos,
                "cosine_meta": c2_cos_meta,
            },
            "case4": {
                "pwl_dt0p001": c4_sim_pwl,
                "cosine_dt0p001": c4_sim_cos,
                "cosine_meta": c4_cos_meta,
            },
        },
        "offline_package": pkg_meta,
    }
    OUT_JSON.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("WROTE:", OUT_JSON)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
