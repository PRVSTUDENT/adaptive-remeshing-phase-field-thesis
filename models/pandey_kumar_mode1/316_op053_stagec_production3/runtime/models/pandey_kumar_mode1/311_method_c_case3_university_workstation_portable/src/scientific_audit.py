# -*- coding: utf-8 -*-
"""
scientific_audit.py (Package 311)
=================================
Complete Stage N1 scientific audit, matched K2 comparison, specimen figure generator,
failure-diagnostic writer, and N1_INDEPENDENT_REVIEW_HANDOFF.json builder using
frozen Stage H-N modules under src/required_frozen_dependencies/ without modification.
"""

from __future__ import division, print_function

import argparse
import csv
import importlib.util
import json
import math
import os
import re
import sys
import types

import numpy as np

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PKG_DIR_DEFAULT = os.path.abspath(os.path.join(SRC_DIR, ".."))
FROZEN_ROOT = os.path.join(SRC_DIR, "required_frozen_dependencies")

if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from execution_provenance import resolve_pkg_paths, verify_license_attribution_corroboration
from solver_watchdog import atomic_write_json, compute_sha256, parse_unique_accepted_sta_increments, utc_now_iso


def _ensure_frozen_scipy_guard():
    """
    Package 301's pdas_phase_field.py imports scipy.sparse at module import time even
    though Stage N1 full-geometry residual auditing uses pure NumPy. If SciPy is absent
    on the workstation, provide a fail-closed stub that raises if ever called.
    """
    try:
        import scipy  # noqa: F401
        return True
    except ImportError:
        def _blocked(*_a, **_kw):
            raise RuntimeError("SciPy is not installed in python3; Python sparse PDAS solve unavailable (not needed for N1 audit).")

        scipy_mod = types.ModuleType("scipy")
        sparse_mod = types.ModuleType("scipy.sparse")
        linalg_mod = types.ModuleType("scipy.sparse.linalg")
        linalg_mod.spsolve = _blocked
        sparse_mod.linalg = linalg_mod
        scipy_mod.sparse = sparse_mod
        sys.modules["scipy"] = scipy_mod
        sys.modules["scipy.sparse"] = sparse_mod
        sys.modules["scipy.sparse.linalg"] = linalg_mod
        return False


def _load_frozen_stage_n():
    """Import frozen 307/305 Stage N modules from src/required_frozen_dependencies/."""
    scipy_installed = _ensure_frozen_scipy_guard()
    sn_path = os.path.join(
        FROZEN_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale", "stage_n_preflight_and_transfer.py"
    )
    name = "p311_frozen_stage_n"
    if name in sys.modules:
        return sys.modules[name], scipy_installed
    spec = importlib.util.spec_from_file_location(name, sn_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod, scipy_installed


def parse_abq_dat_metrics(dat_path):
    """Extract DOF count, CPU/wall timings, and estimated memory from Abaqus .dat."""
    info = {"total_variables_in_model": None, "abq_cpu_s": None, "abq_wall_s": None, "memory_mb_est": None}
    if not dat_path or not os.path.isfile(dat_path):
        return info
    txt = open(dat_path, "r", encoding="utf-8", errors="replace").read()
    m_var = re.search(r"TOTAL NUMBER OF VARIABLES IN THE MODEL\s+(\d+)", txt)
    if m_var:
        info["total_variables_in_model"] = int(m_var.group(1))
    m_cpu = re.search(r"TOTAL CPU TIME \(SEC\)\s*=\s*([0-9.eE+-]+)", txt)
    if m_cpu:
        info["abq_cpu_s"] = float(m_cpu.group(1))
    m_wall = re.search(r"WALLCLOCK TIME \(SEC\)\s*=\s*([0-9.eE+-]+)", txt)
    if m_wall:
        info["abq_wall_s"] = float(m_wall.group(1))
    m_mem = re.search(r"MEMORY TO MINIMIZE I/O\s+([0-9.]+)\s*(Mbytes|Gbytes)", txt, re.I)
    if m_mem:
        val = float(m_mem.group(1))
        info["memory_mb_est"] = val * 1024.0 if m_mem.group(2).lower().startswith("g") else val
    return info


def parse_msg_solver_stats(msg_path):
    """Extract equation count, peak memory, and iteration count from Abaqus .msg."""
    info = {"msg_equations": None, "msg_memory_mb": None, "msg_total_iters": 0}
    if not msg_path or not os.path.isfile(msg_path):
        return info
    txt = open(msg_path, "r", encoding="utf-8", errors="replace").read()
    m_eq = re.search(r"NUMBER OF EQUATIONS\s+(\d+)", txt)
    if m_eq:
        info["msg_equations"] = int(m_eq.group(1))
    m_mem = re.findall(r"CHECK POINT\s+.*?(\d+)\s+MB", txt)
    if m_mem:
        info["msg_memory_mb"] = max(int(x) for x in m_mem)
    iters = re.findall(r"ITERATION SUMMARY FOR THE INCREMENT", txt)
    if iters:
        info["msg_total_iters"] = len(iters)
    return info


def parse_sta_summary(sta_path):
    """Parse Abaqus .sta file for completion banner and accepted/unsuccessful increment rows."""
    if not sta_path or not os.path.isfile(sta_path):
        return {"exists": False, "completed_successfully": False, "accepted_rows": 0, "unique_accepted": 0, "unsuccessful_attempts": []}
    txt = open(sta_path, "r", encoding="utf-8", errors="replace").read()
    completed = "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in txt.upper()
    accepted_rows = 0
    unsuccessful = []
    for raw in txt.splitlines():
        toks = raw.strip().split()
        if len(toks) < 6 or not (toks[0].isdigit() and toks[1].isdigit()):
            continue
        step_i, inc_i = int(toks[0]), int(toks[1])
        att = toks[2].upper()
        if att.endswith("U"):
            unsuccessful.append({"step": step_i, "inc": inc_i, "attempt": att})
        elif att.isdigit():
            accepted_rows += 1
    uniq = parse_unique_accepted_sta_increments(sta_path)
    return {
        "exists": True,
        "completed_successfully": completed,
        "accepted_rows": accepted_rows,
        "unique_accepted": len(uniq),
        "unsuccessful_attempts": unsuccessful,
    }


def extract_crack_tip(nodes, d_by_nid, thr):
    """Return max x-coordinate and count of phase nodes reaching d >= thr."""
    pts = [nodes[nid][0] for nid, dv in d_by_nid.items() if dv >= thr and nid in nodes]
    return {"count": len(pts), "x_max_mm": max(pts) if pts else None}


def _interp_rf2_at_u2(u2_arr, rf2_arr, target_u2):
    """Linearly interpolate first forward crossing RF2 at target_u2 along chronological curve."""
    for i in range(1, len(u2_arr)):
        u0, u1 = u2_arr[i - 1], u2_arr[i]
        if (u0 <= target_u2 <= u1) or (u1 <= target_u2 <= u0):
            if abs(u1 - u0) < 1.0e-15:
                return float(rf2_arr[i])
            w = (target_u2 - u0) / (u1 - u0)
            return float(rf2_arr[i - 1] + w * (rf2_arr[i] - rf2_arr[i - 1]))
    return None


def _load_csv_rows(path):
    with open(path, "r", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _generate_specimen_figures(
    out_dir, nodes, quads, tris, chron_rows, per_inc_audits, terminal_d_by_nid, k2_csv_path, job_prefix
):
    """Generate publication-quality Case 3 specimen figures (300 DPI PNG) from authentic data."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection

    generated = {}
    if not chron_rows:
        return generated

    u2 = np.array([r["u2_rp_mm"] for r in chron_rows], dtype=np.float64)
    rf2 = np.array([r["rf2_rp_kN"] for r in chron_rows], dtype=np.float64)
    w_ext = np.array([r["w_ext_signed_kNmm"] for r in chron_rows], dtype=np.float64)
    e_elas = np.array([r["e_elas_kNmm"] for r in chron_rows], dtype=np.float64)
    e_frac = np.array([r["e_frac_kNmm"] for r in chron_rows], dtype=np.float64)
    e_tot = e_elas + e_frac
    d_max = np.array([r["raw_max_d"] for r in chron_rows], dtype=np.float64)

    # Figure 1: Load-displacement vs K2 reference
    fig1_p = os.path.join(out_dir, "fig_n1_load_displacement_vs_k2.png")
    fig, ax = plt.subplots(figsize=(7.5, 4.8), dpi=300)
    if k2_csv_path and os.path.isfile(k2_csv_path):
        k2_rows = _load_csv_rows(k2_csv_path)
        k2_u2 = [float(r.get("u2_rp_mm") or r.get("u2_mm")) for r in k2_rows]
        k2_rf2 = [float(r.get("rf2_rp_kN") or r.get("rf2_kN")) for r in k2_rows]
        ax.plot(k2_u2, k2_rf2, "--", color="#555555", lw=1.6, label="Historical K2 baseline (4,671 elems)")
    ax.plot(u2, rf2, "-o", color="#1b5e91", lw=2.0, ms=2.8, label="Stage N1 Workstation (%s)" % job_prefix)
    ax.axvline(0.0500, color="#888888", ls=":", lw=1.0, label="Step-1/Step-2 boundary (0.0500 mm)")
    ax.axvline(0.0575, color="#b22222", ls=":", lw=1.1, label="Prescribed RIKS target (0.0575 mm)")
    ax.set_xlabel("Reference point vertical displacement $u_2$ [mm]")
    ax.set_ylabel("Reaction force $RF_2$ [kN] (thickness = 1.0 mm)")
    ax.set_title("Case 3 Stage N1: Force-Displacement Response vs Historical K2 Donor")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8.5, frameon=True)
    fig.tight_layout()
    fig.savefig(fig1_p, dpi=300)
    plt.close(fig)
    generated["load_displacement_vs_k2"] = {"path": fig1_p, "sha256": compute_sha256(fig1_p)}

    # Figure 2: Energy accounting trajectory
    fig2_p = os.path.join(out_dir, "fig_n1_energy_decomposition.png")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.3), dpi=300)
    ax1.plot(u2, w_ext, "-k", lw=2.0, label="Signed external work $W_{ext}$")
    ax1.plot(u2, e_tot, "--", color="#d95f02", lw=1.8, label="Total internal energy $E_{elas}+E_{frac}$")
    ax1.plot(u2, e_elas, "-", color="#1b9e77", lw=1.4, label="Elastic energy $E_{elas}$")
    ax1.plot(u2, e_frac, "-", color="#7570b3", lw=1.4, label="Fracture energy $E_{frac}$")
    ax1.set_xlabel("$u_2$ [mm]")
    ax1.set_ylabel("Energy [kN mm] (thickness = 1.0 mm)")
    ax1.set_title("Work and Stored/Fracture Energies")
    ax1.grid(True, alpha=0.3)
    ax1.legend(fontsize=8.0)

    ax2.plot(u2, w_ext - e_tot, "-o", color="#b22222", lw=1.6, ms=2.5, label="$W_{ext} - (E_{elas}+E_{frac})$")
    ax2.axhline(0.0, color="black", lw=0.8)
    ax2.set_xlabel("$u_2$ [mm]")
    ax2.set_ylabel("Cumulative discrepancy [kN mm]")
    ax2.set_title("Chronological Work-Energy Gap")
    ax2.grid(True, alpha=0.3)
    ax2.legend(fontsize=8.5)
    fig.tight_layout()
    fig.savefig(fig2_p, dpi=300)
    plt.close(fig)
    generated["energy_decomposition"] = {"path": fig2_p, "sha256": compute_sha256(fig2_p)}

    # Figure 3: Terminal damage field & numerical residuals
    fig3_p = os.path.join(out_dir, "fig_n1_damage_and_residuals.png")
    fig, (ax_m, ax_r) = plt.subplots(1, 2, figsize=(10.8, 4.4), dpi=300)
    if terminal_d_by_nid:
        polys = []
        vals = []
        for conn in list(quads.values()) + list(tris.values()):
            polys.append([nodes[nid] for nid in conn])
            vals.append(float(np.mean([terminal_d_by_nid.get(nid, 0.0) for nid in conn])))
        pc = PolyCollection(polys, array=np.array(vals), cmap="inferno", edgecolors="none")
        pc.set_clim(0.0, 1.0)
        ax_m.add_collection(pc)
        ax_m.autoscale_view()
        ax_m.set_aspect("equal")
        fig.colorbar(pc, ax=ax_m, label="Element mean phase field $d$")
        ax_m.set_title("Terminal Phase-Field Damage ($max\\,d = %.4f$)" % max(terminal_d_by_nid.values()))
        ax_m.set_xlabel("x [mm]")
        ax_m.set_ylabel("y [mm]")

    if per_inc_audits:
        idx_x = np.arange(1, len(per_inc_audits) + 1)
        stat_vals = np.maximum(np.array([a["stationarity_inf_kNmm"] for a in per_inc_audits], dtype=np.float64), 1.0e-18)
        mech_vals = np.maximum(np.array([a["max_free_mech_residual_kN"] for a in per_inc_audits], dtype=np.float64), 1.0e-18)
        ax_r.semilogy(idx_x, stat_vals, "-o", ms=2.5, label="Max phase stationarity [kN mm]")
        ax_r.semilogy(idx_x, mech_vals, "-s", ms=2.5, label="Max free mech residual [kN]")
        ax_r.axhline(1.0e-6, color="#d95f02", ls="--", lw=1.0, label="Phase stationarity threshold (1e-6)")
        ax_r.axhline(1.0e-7, color="#1b9e77", ls=":", lw=1.0, label="Mechanical threshold (1e-7)")
        ax_r.set_xlabel("Accepted increment index")
        ax_r.set_ylabel("Infinity norm residual (log scale)")
        ax_r.set_title("Per-Increment Coupled Equilibrium Verification")
        ax_r.grid(True, which="both", alpha=0.3)
        ax_r.legend(fontsize=7.8)
    else:
        ax_r.plot(u2, d_max, "-o", color="#b22222")
        ax_r.set_xlabel("$u_2$ [mm]")
        ax_r.set_ylabel("$\\max d$")
    fig.tight_layout()
    fig.savefig(fig3_p, dpi=300)
    plt.close(fig)
    generated["damage_and_residuals"] = {"path": fig3_p, "sha256": compute_sha256(fig3_p)}
    return generated


def audit_completed_stage_n1(pkg_dir, attempt_dir, job_prefix="PK_C3_STAGE_N1_C0_CONSTR", out_dir=None, odb_summary=None):
    """Run full frozen Stage N scientific acceptance audit on workstation attempt outputs."""
    sn, scipy_installed = _load_frozen_stage_n()
    sl = sn.sl
    p = resolve_pkg_paths(pkg_dir)
    crit = json.load(open(p["acceptance_criteria"], "r", encoding="utf-8"))
    lim = json.load(open(p["execution_limits"], "r", encoding="utf-8"))
    attempt_abs = os.path.abspath(attempt_dir)
    out_abs = os.path.abspath(out_dir or os.path.join(pkg_dir, "results"))
    os.makedirs(out_abs, exist_ok=True)

    inp_path = os.path.join(attempt_abs, job_prefix + ".inp")
    if not os.path.isfile(inp_path):
        inp_path = p["inp_path"]
    sta_path = os.path.join(attempt_abs, job_prefix + ".sta")
    dat_path = os.path.join(attempt_abs, job_prefix + ".dat")
    msg_path = os.path.join(attempt_abs, job_prefix + ".msg")
    fil_path = os.path.join(attempt_abs, job_prefix + ".fil")
    stdout_path = os.path.join(attempt_abs, job_prefix + "_stdout.log")
    energy_csv = os.path.join(attempt_abs, job_prefix + "_uel_energy_balance.csv")
    if not os.path.isfile(energy_csv):
        energy_csv = os.path.join(attempt_abs, "uel_energy_balance.csv")
    u5_csv = os.path.join(attempt_abs, job_prefix + "_uel_u5_state_audit.csv")
    if not os.path.isfile(u5_csv):
        u5_csv = os.path.join(attempt_abs, "uel_u5_state_audit.csv")
    rollback_csv = os.path.join(attempt_abs, job_prefix + "_uel_rollback_snapshots.csv")
    if not os.path.isfile(rollback_csv):
        rollback_csv = os.path.join(attempt_abs, "uel_rollback_snapshots.csv")

    sta_info = parse_sta_summary(sta_path)
    dat_info = parse_abq_dat_metrics(dat_path)
    msg_info = parse_msg_solver_stats(msg_path)
    lic_info = verify_license_attribution_corroboration(msg_path, stdout_path if os.path.isfile(stdout_path) else None)

    mesh = sl.parse_case3_mesh_and_sets_from_inp(inp_path)
    nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    props_mat = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)

    # Parse UEL energy & U5 CSVs
    u5_by_si = {}
    if os.path.isfile(u5_csv):
        for row in _load_csv_rows(u5_csv):
            si = (int(float(row["step"])), int(float(row["inc"])))
            u5_by_si.setdefault(si, []).append(row)

    energy_by_si = {}
    if os.path.isfile(energy_csv):
        for row in _load_csv_rows(energy_csv):
            si = (int(float(row["step"])), int(float(row["inc"])))
            energy_by_si[si] = row

    fil_incs = sl.parse_ascii_fil_nodal_u_rf(fil_path) if os.path.isfile(fil_path) else []

    h_cur = {(e, g): 0.0 for e in quads for g in range(1, 5)}
    h_cur.update({(e, 1): 0.0 for e in tris})
    lb_cur = {n: 0.0 for n in phase_nids}
    ub_all = {n: 1.0 for n in phase_nids}
    d_prev = None
    rp_nid = int(nsets["N_RP"][0])

    chron_rows = []
    per_inc_audits = []
    step2_u2_list = []
    w_ext_cum = 0.0
    prev_u2 = 0.0
    prev_rf2 = 0.0
    last_d_map = None

    for inc in fil_incs:
        si = (int(inc["step"]), int(inc["inc"]))
        u5_rows = u5_by_si.get(si, [])
        if not u5_rows or len(u5_rows) != len(phase_nids):
            continue
        d_map = {int(float(r["nid"])): float(r["d"]) for r in u5_rows}
        lam_map = {int(float(r["nid"])): float(r["lam"]) for r in u5_rows}
        aud = sl.audit_full_geometry_case3_increment(
            nodes, quads, tris, nsets, props_mat,
            inc["u"], inc["rf"], d_map, lam_map,
            h_cur, lb_cur, ub_all, d_prev_by_nid=d_prev,
        )
        u2_rp = float(inc["u"][rp_nid][1])
        rf2_rp = float(inc["rf"][rp_nid][1])
        w_ext_cum += 0.5 * (rf2_rp + prev_rf2) * (u2_rp - prev_u2)
        prev_u2 = u2_rp
        prev_rf2 = rf2_rp

        erow = energy_by_si.get(si, {})
        uel_ee = float(erow["e_elas_tot"]) if erow.get("e_elas_tot") else aud["e_elas_kNmm"]
        uel_ef = float(erow["e_frac_tot"]) if erow.get("e_frac_tot") else aud["e_frac_kNmm"]
        tip_5 = extract_crack_tip(nodes, d_map, 0.50)
        tip_9 = extract_crack_tip(nodes, d_map, 0.90)

        aud_summary = {k: v for k, v in aud.items() if k not in ("h_trial", "next_lb_by_nid", "branches")}
        aud_summary["step"] = si[0]
        aud_summary["inc"] = si[1]
        per_inc_audits.append(aud_summary)

        chron_rows.append({
            "step": si[0],
            "inc": si[1],
            "total_time": float(inc.get("total_time", 0.0)),
            "u2_rp_mm": u2_rp,
            "rf2_rp_kN": rf2_rp,
            "w_ext_signed_kNmm": w_ext_cum,
            "e_elas_kNmm": aud["e_elas_kNmm"],
            "e_frac_kNmm": aud["e_frac_kNmm"],
            "uel_e_elas_kNmm": uel_ee,
            "uel_e_frac_kNmm": uel_ef,
            "raw_min_d": aud["raw_min_d"],
            "raw_max_d": aud["raw_max_d"],
            "crack_tip_d05_x_mm": tip_5["x_max_mm"],
            "crack_tip_d09_x_mm": tip_9["x_max_mm"],
            "audit_pass": bool(aud["pass"]),
        })
        if si[0] == 2:
            step2_u2_list.append(u2_rp)

        h_cur = aud["h_trial"]
        lb_cur = aud["next_lb_by_nid"]
        d_prev = d_map
        last_d_map = d_map

    all_pass = bool(per_inc_audits) and all(a["pass"] for a in per_inc_audits)
    raw_min_term = float(per_inc_audits[-1]["raw_min_d"]) if per_inc_audits else 0.0
    raw_max_term = float(per_inc_audits[-1]["raw_max_d"]) if per_inc_audits else 0.0

    elig = sn.evaluate_n1_donor_eligibility(
        completed_successfully=bool(sta_info["completed_successfully"] and lic_info["corroborating_attribution_pass"]),
        all_increments_pass_strict_gates=all_pass,
        chron_u2_step2=step2_u2_list,
        raw_term_min_d=raw_min_term,
        raw_term_max_d=raw_max_term,
        step2_max_inc_limit=int(lim["step2_max_inc_limit"]),
        target_u2_mm=float(lim["prescribed_riks_stopping_target_mm"]),
        endpoint_tol_mm=float(lim["endpoint_tolerance_mm"]),
        feas_tol=float(crit["N1_constrained_coarse_donor"]["acceptance_thresholds"]["damage_feasibility_tolerance"]),
        min_damage_for_driver=float(crit["N1_constrained_coarse_donor"]["acceptance_thresholds"]["maximum_damage_required_for_damage_driver"]),
    )

    k2_csv_path = os.path.join(p["pkg_dir"], "input", "required_initial_state_files", "PK_C3_STAGE_K2_C0_AUTH_U3_chronological_rf_u2.csv")
    k2_json_path = os.path.join(p["pkg_dir"], "input", "required_initial_state_files", "case3_stage_k2_c0_donor_reproduction.json")
    u2_arr = [r["u2_rp_mm"] for r in chron_rows]
    rf2_arr = [r["rf2_rp_kN"] for r in chron_rows]
    matched_k2 = {
        "n1_rf2_at_0p0500_kN": _interp_rf2_at_u2(u2_arr, rf2_arr, 0.0500),
        "n1_peak_rf2_kN": float(max(rf2_arr)) if rf2_arr else None,
        "n1_peak_u2_mm": float(u2_arr[int(np.argmax(rf2_arr))]) if rf2_arr else None,
        "n1_rf2_at_0p05611_kN": _interp_rf2_at_u2(u2_arr, rf2_arr, 0.05611011),
        "k2_baseline": json.load(open(k2_json_path, "r", encoding="utf-8")).get("historical_reproduction_parity") if os.path.isfile(k2_json_path) else None,
    }

    chron_csv_out = os.path.join(out_abs, "%s_chronological_rf_u2.csv" % job_prefix)
    with open(chron_csv_out, "w", encoding="utf-8", newline="\n") as cf:
        fields = [
            "step", "inc", "total_time", "u2_rp_mm", "rf2_rp_kN", "w_ext_signed_kNmm",
            "e_elas_kNmm", "e_frac_kNmm", "uel_e_elas_kNmm", "uel_e_frac_kNmm",
            "raw_min_d", "raw_max_d", "crack_tip_d05_x_mm", "crack_tip_d09_x_mm", "audit_pass",
        ]
        w = csv.DictWriter(cf, fieldnames=fields)
        w.writeheader()
        for row in chron_rows:
            w.writerow(row)

    figs = _generate_specimen_figures(out_abs, nodes, quads, tris, chron_rows, per_inc_audits, last_d_map, k2_csv_path, job_prefix)

    rb_info = {"checked": False}
    if os.path.isfile(rollback_csv):
        ev_rows = _load_csv_rows(rollback_csv)
        rb_info = sl.verify_attempt_level_rollback_snapshots(
            ev_rows, len(phase_nids), 4 * len(quads) + len(tris), sta_info["unsuccessful_attempts"]
        )
        rb_info["checked"] = True

    audit_report = {
        "schema": "P311_STAGE_N1_SCIENTIFIC_AUDIT_V1",
        "audited_at_utc": utc_now_iso(),
        "scipy_installed_in_python": scipy_installed,
        "attempt_dir": attempt_abs,
        "job_prefix": job_prefix,
        "sta_summary": sta_info,
        "dat_metrics": dat_info,
        "msg_stats": msg_info,
        "license_corroboration_N0_LICENSE_01": lic_info,
        "rollback_verification": rb_info,
        "odb_extraction_summary": odb_summary,
        "accepted_increments_audited": len(per_inc_audits),
        "all_increments_pass_strict_gates": all_pass,
        "max_residuals_across_run": {
            "max_stationarity_inf_kNmm": max((a["stationarity_inf_kNmm"] for a in per_inc_audits), default=None),
            "max_phi_inf_kNmm": max((a["phi_inf_kNmm"] for a in per_inc_audits), default=None),
            "max_free_mech_residual_kN": max((a["max_free_mech_residual_kN"] for a in per_inc_audits), default=None),
            "max_rp_coupling_residual_kN": max((a["rp_coupling_residual_kN"] for a in per_inc_audits), default=None),
            "max_mpc_kinematic_err_mm": max((a["mpc_kinematic_err_mm"] for a in per_inc_audits), default=None),
        },
        "terminal_state": per_inc_audits[-1] if per_inc_audits else None,
        "energy_balance_terminal": {
            "w_ext_signed_kNmm": w_ext_cum,
            "e_elas_kNmm": per_inc_audits[-1]["e_elas_kNmm"] if per_inc_audits else None,
            "e_frac_kNmm": per_inc_audits[-1]["e_frac_kNmm"] if per_inc_audits else None,
            "e_total_kNmm": per_inc_audits[-1]["e_total_kNmm"] if per_inc_audits else None,
            "signed_gap_kNmm": (w_ext_cum - per_inc_audits[-1]["e_total_kNmm"]) if per_inc_audits else None,
        },
        "n1_donor_eligibility_N1_ENDPOINT_01_RAW_BOUNDS_01": elig,
        "matched_displacement_comparison_vs_k2": matched_k2,
        "chronological_csv": {"path": chron_csv_out, "sha256": compute_sha256(chron_csv_out)},
        "specimen_figures": figs,
        "stop_before_n2_enforced": True,
    }
    audit_json_out = os.path.join(out_abs, "%s_scientific_audit.json" % job_prefix)
    atomic_write_json(audit_json_out, audit_report)

    handoff = {
        "schema": "STAGE_N1_INDEPENDENT_REVIEW_HANDOFF_V1",
        "generated_at_utc": utc_now_iso(),
        "master_goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "package_id": "311_method_c_case3_university_workstation_portable",
        "job_prefix": job_prefix,
        "n1_coupled_pass": elig["n1_coupled_pass"],
        "n2_authorized_exact_raw": elig["n2_authorized_exact_raw"],
        "hold_reasons": elig["hold_reasons"],
        "scientific_audit_json": {"path": audit_json_out, "sha256": compute_sha256(audit_json_out)},
        "chronological_csv": audit_report["chronological_csv"],
        "specimen_figures": figs,
        "next_required_gate": "INDEPENDENT_MUSE_N1_REVIEW_BEFORE_ANY_N2_AUTHORIZATION",
    }
    handoff_out = os.path.join(out_abs, "N1_INDEPENDENT_REVIEW_HANDOFF.json")
    atomic_write_json(handoff_out, handoff)

    if not elig["n1_coupled_pass"] or not elig["n2_authorized_exact_raw"]:
        diag_p = os.path.join(out_abs, "N1_DIAGNOSTIC_REPORT.md")
        with open(diag_p, "w", encoding="utf-8", newline="\n") as df:
            df.write("# Stage N1 Workstation Diagnostic Summary\n\n")
            df.write("- **Job**: `%s`\n" % job_prefix)
            df.write("- **Attempt Dir**: `%s`\n" % attempt_abs)
            df.write("- **N1 Coupled Pass**: `%s`\n" % elig["n1_coupled_pass"])
            df.write("- **N2 Exact Raw [0, 1] Eligible**: `%s`\n" % elig["n2_authorized_exact_raw"])
            df.write("- **Hold / Failure Reasons**:\n")
            for hr in (elig["hold_reasons"] or ["None recorded"]):
                df.write("  - %s\n" % hr)

    return audit_report


def main(argv=None):
    ap = argparse.ArgumentParser(description="Package 311 Stage N1 scientific auditor")
    ap.add_argument("--pkg-dir", default=PKG_DIR_DEFAULT)
    ap.add_argument("--attempt-dir", default=None)
    ap.add_argument("--job-prefix", default="PK_C3_STAGE_N1_C0_CONSTR")
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args(argv)

    attempt_dir = args.attempt_dir
    if not attempt_dir:
        ptr_p = os.path.join(args.pkg_dir, "workstation_state", "n1_latest_solve_attempt.json")
        if os.path.isfile(ptr_p):
            attempt_dir = json.load(open(ptr_p, "r", encoding="utf-8")).get("attempt_dir")
    if not attempt_dir:
        raise RuntimeError("No solve attempt directory provided or recorded")

    odb_sum = None
    odb_sum_p = os.path.join(args.out_dir or os.path.join(args.pkg_dir, "results"), "%s_odb_extracted_summary.json" % args.job_prefix)
    if os.path.isfile(odb_sum_p):
        odb_sum = json.load(open(odb_sum_p, "r", encoding="utf-8"))

    res = audit_completed_stage_n1(args.pkg_dir, attempt_dir, job_prefix=args.job_prefix, out_dir=args.out_dir, odb_summary=odb_sum)
    print(json.dumps({
        "n1_coupled_pass": res["n1_donor_eligibility_N1_ENDPOINT_01_RAW_BOUNDS_01"]["n1_coupled_pass"],
        "n2_authorized_exact_raw": res["n1_donor_eligibility_N1_ENDPOINT_01_RAW_BOUNDS_01"]["n2_authorized_exact_raw"],
        "accepted_increments_audited": res["accepted_increments_audited"],
        "hold_reasons": res["n1_donor_eligibility_N1_ENDPOINT_01_RAW_BOUNDS_01"]["hold_reasons"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
