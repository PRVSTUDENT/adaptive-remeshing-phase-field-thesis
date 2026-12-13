# -*- coding: utf-8 -*-
"""
scientific_audit.py (Package 311 R1)
====================================
Complete frozen Stage N1 scientific auditor, donor NPZ serializer, LOP2_COMMIT
history verifier, specimen figure generator, and partial-failure diagnostic builder.
Reuses the EXACT frozen `run_case3_stage_n1_c0_constr.py` / `stage_l_full_scale.py` /
`case3_uel_v3_r2.py` extraction interfaces (P311-AUDIT-01..05, P311-FAILURE-01):
  - Accepted increments via v3r2.parse_authoritative_sta_rows();
  - Authentic U1, U2, U3 (=d), U4 (=lam), and RF via sl.parse_ascii_fil_nodal_u_rf()
    keys "step", "increment", "U", "RF", "lpf";
  - Aggregate increment diagnostics via v3r2.parse_energy_csv_strict() and
    v3r2.parse_u5_state_audit_csv();
  - DAT verification via v3r2.parse_all_node_print_blocks_from_dat();
  - Complete LOP2_COMMIT nodal + Gauss-point snapshot verification;
  - Complete terminal donor NPZ serialization (<job>_terminal_donor_state.npz).
"""

from __future__ import division, print_function

import argparse
import csv
import importlib.util
import json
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

from execution_provenance import (
    _read_json,
    resolve_authoritative_state_dir,
    resolve_pkg_paths,
    verify_license_attribution_corroboration,
)
from solver_watchdog import atomic_write_json, compute_sha256, utc_now_iso


def _ensure_frozen_scipy_guard():
    """Allow loading frozen Stage N modules without SciPy; fail closed if spsolve is invoked."""
    try:
        import scipy  # noqa: F401
        return True
    except ImportError:
        def _blocked(*_a, **_kw):
            raise RuntimeError("SciPy is not installed; Python sparse PDAS solve unavailable.")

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
    """Load frozen 307/305/304 Stage N dependencies strictly from required_frozen_dependencies/."""
    scipy_installed = _ensure_frozen_scipy_guard()
    sn_path = os.path.join(
        FROZEN_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale", "stage_n_preflight_and_transfer.py"
    )
    name = "p311r1_audit_frozen_stage_n"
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
    """Extract equation count, peak memory, and equilibrium iteration count from Abaqus .msg."""
    info = {"msg_equations": None, "msg_memory_mb": None, "msg_total_iters": 0}
    if not msg_path or not os.path.isfile(msg_path):
        return info
    txt = open(msg_path, "r", encoding="utf-8", errors="replace").read()
    m_eq = re.search(r"NUMBER OF EQUATIONS\s+(\d+)", txt)
    if m_eq:
        info["msg_equations"] = int(m_eq.group(1))
    m_mem = re.search(r"MEMORY ALLOCATED FOR THE SOLVER\s+([0-9.]+)\s*(Mbytes|Gbytes)", txt, re.I)
    if m_mem:
        val = float(m_mem.group(1))
        info["msg_memory_mb"] = val * 1024.0 if m_mem.group(2).lower().startswith("g") else val
    info["msg_total_iters"] = len(re.findall(r"EQUILIBRIUM ITERATION\s+\d+", txt))
    return info


def extract_crack_tip(d_by_nid, nodes, thresh=0.5, notch_x=10.0, notch_y=70.0):
    """Locate farthest node where d >= thresh."""
    damaged = [(nodes[n][0], nodes[n][1], d_by_nid[n], n) for n in d_by_nid if d_by_nid[n] >= thresh and n in nodes]
    if not damaged:
        return {"max_d_above_thresh": False, "count_nodes_ge_thresh": 0, "tip_x_mm": notch_x, "tip_y_mm": notch_y, "extension_x_mm": 0.0}
    farthest = max(damaged, key=lambda t: t[0])
    return {
        "max_d_above_thresh": True, "count_nodes_ge_thresh": len(damaged),
        "tip_x_mm": float(farthest[0]), "tip_y_mm": float(farthest[1]),
        "tip_node_id": int(farthest[3]), "tip_d": float(farthest[2]),
        "extension_x_mm": float(farthest[0] - notch_x),
    }


def _find_attempt_file(attempt_dir, job_prefix, suffix):
    pref = os.path.join(attempt_dir, "%s_%s" % (job_prefix, suffix))
    if os.path.isfile(pref):
        return pref
    plain = os.path.join(attempt_dir, suffix)
    return plain if os.path.isfile(plain) else None


def _generate_specimen_figures(out_dir, nodes, quads, tris, chron_rows, terminal_d_by_nid, k2_csv_path, job_prefix):
    """Generate 300 DPI publication-quality PNG figures from chronological N1 results."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection

    generated = {}
    if not chron_rows:
        return generated

    u2 = np.array([r["u2_rp_mm"] for r in chron_rows], dtype=np.float64)
    rf2 = np.array([r["rf2_rp_kN"] for r in chron_rows], dtype=np.float64)
    w_ext = np.array([r["w_ext_cum_kNmm"] for r in chron_rows], dtype=np.float64)
    e_elas = np.array([r["e_elas_kNmm"] for r in chron_rows], dtype=np.float64)
    e_frac = np.array([r["e_frac_kNmm"] for r in chron_rows], dtype=np.float64)
    e_tot = e_elas + e_frac

    fig1_p = os.path.join(out_dir, "fig_n1_load_displacement_vs_k2.png")
    fig, ax = plt.subplots(figsize=(7.5, 4.8), dpi=300)
    if k2_csv_path and os.path.isfile(k2_csv_path):
        with open(k2_csv_path, "r", encoding="utf-8") as kf:
            k2_rows = list(csv.DictReader(kf))
        ax.plot([float(r.get("u2_rp_mm") or r["u2_mm"]) for r in k2_rows], [float(r.get("rf2_rp_kN") or r["rf2_kN"]) for r in k2_rows], "--", color="#555555", lw=1.6, label="Historical K2 baseline")
    ax.plot(u2, rf2, "-o", color="#1b5e91", lw=2.0, ms=2.8, label="Stage N1 Workstation (%s)" % job_prefix)
    ax.axvline(0.0500, color="#888888", ls=":", lw=1.0, label="Step-1/Step-2 boundary (0.0500 mm)")
    ax.axvline(0.0575, color="#b22222", ls=":", lw=1.1, label="Prescribed RIKS target (0.0575 mm)")
    ax.set_xlabel("Reference point vertical displacement $u_2$ [mm]")
    ax.set_ylabel("Reaction force $RF_2$ [kN] (thickness = 1.0 mm)")
    ax.set_title("Case 3 Stage N1: Load-Displacement Response vs Historical K2")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8.5)
    fig.tight_layout()
    fig.savefig(fig1_p, dpi=300)
    plt.close(fig)
    generated["load_displacement_vs_k2"] = {"path": fig1_p, "sha256": compute_sha256(fig1_p)}

    fig2_p = os.path.join(out_dir, "fig_n1_energy_decomposition.png")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.3), dpi=300)
    ax1.plot(u2, w_ext, "-k", lw=2.0, label="Signed external work $W_{ext}$")
    ax1.plot(u2, e_tot, "--", color="#d95f02", lw=1.8, label="$E_{elas}+E_{frac}$")
    ax1.plot(u2, e_elas, "-", color="#1b9e77", lw=1.4, label="$E_{elas}$")
    ax1.plot(u2, e_frac, "-", color="#7570b3", lw=1.4, label="$E_{frac}$")
    ax1.set_xlabel("$u_2$ [mm]")
    ax1.set_ylabel("Energy [kN mm]")
    ax1.set_title("Chronological Work and Energy")
    ax1.grid(True, alpha=0.3)
    ax1.legend(fontsize=8.0)
    ax2.plot(u2, w_ext - e_tot, "-o", color="#b22222", lw=1.6, ms=2.5, label="$W_{ext} - (E_{elas}+E_{frac})$")
    ax2.axhline(0.0, color="black", lw=0.8)
    ax2.set_xlabel("$u_2$ [mm]")
    ax2.set_ylabel("Cumulative gap [kN mm]")
    ax2.set_title("Work-Energy Gap")
    ax2.grid(True, alpha=0.3)
    ax2.legend(fontsize=8.5)
    fig.tight_layout()
    fig.savefig(fig2_p, dpi=300)
    plt.close(fig)
    generated["energy_decomposition"] = {"path": fig2_p, "sha256": compute_sha256(fig2_p)}

    fig3_p = os.path.join(out_dir, "fig_n1_damage_and_residuals.png")
    fig, (ax_m, ax_r) = plt.subplots(1, 2, figsize=(10.8, 4.4), dpi=300)
    if terminal_d_by_nid:
        polys = [[nodes[nid] for nid in conn] for conn in list(quads.values()) + list(tris.values())]
        vals = [float(np.mean([terminal_d_by_nid.get(nid, 0.0) for nid in conn])) for conn in list(quads.values()) + list(tris.values())]
        pc = PolyCollection(polys, array=np.array(vals), cmap="inferno", edgecolors="none")
        pc.set_clim(0.0, 1.0)
        ax_m.add_collection(pc)
        ax_m.autoscale_view()
        ax_m.set_aspect("equal")
        fig.colorbar(pc, ax=ax_m, label="Phase field $d$")
        ax_m.set_title("Terminal Phase Field ($max\\,d = %.4f$)" % max(terminal_d_by_nid.values()))
        ax_m.set_xlabel("x [mm]")
        ax_m.set_ylabel("y [mm]")
    idx_x = np.arange(1, len(chron_rows) + 1)
    ax_r.semilogy(idx_x, np.maximum([r["stationarity_inf_kNmm"] for r in chron_rows], 1.0e-18), "-o", ms=2.5, label="Max stationarity [kN mm]")
    ax_r.semilogy(idx_x, np.maximum([r["max_free_mech_residual_kN"] for r in chron_rows], 1.0e-18), "-s", ms=2.5, label="Max free mech [kN]")
    ax_r.axhline(1.0e-6, color="#d95f02", ls="--", lw=1.0, label="1e-6 threshold")
    ax_r.axhline(1.0e-7, color="#1b9e77", ls=":", lw=1.0, label="1e-7 threshold")
    ax_r.set_xlabel("Accepted increment index")
    ax_r.set_ylabel("Infinity norm residual")
    ax_r.set_title("Per-Increment Coupled Residuals")
    ax_r.grid(True, which="both", alpha=0.3)
    ax_r.legend(fontsize=7.8)
    fig.tight_layout()
    fig.savefig(fig3_p, dpi=300)
    plt.close(fig)
    generated["damage_and_residuals"] = {"path": fig3_p, "sha256": compute_sha256(fig3_p)}
    return generated


def write_diagnostic_failure_report(out_abs, attempt_abs, job_prefix, hold_reasons, partial_details):
    """P311-FAILURE-01: Write explicit diagnostic report on failed/incomplete runs."""
    diag_p = os.path.join(out_abs, "N1_DIAGNOSTIC_REPORT.md")
    with open(diag_p, "w", encoding="utf-8", newline="\n") as df:
        df.write("# Stage N1 Workstation Diagnostic Summary\n\n")
        df.write("- **Job**: `%s`\n" % job_prefix)
        df.write("- **Attempt Dir**: `%s`\n" % attempt_abs)
        df.write("- **Hold / Failure Reasons**:\n")
        for hr in (hold_reasons or ["Incomplete/failed run"]):
            df.write("  - %s\n" % hr)
        df.write("\n## Partial Details\n```json\n%s\n```\n" % json.dumps(partial_details, indent=2))
    return diag_p


def audit_completed_stage_n1(
    pkg_dir,
    attempt_dir,
    job_prefix="PK_C3_STAGE_N1_C0_CONSTR",
    out_dir=None,
    odb_summary=None,
    allow_partial_diagnostic=False,
    target_u2_mm=None,
    step2_max_inc_limit=None,
):
    """
    Execute the complete frozen Stage N1 scientific audit on workstation outputs.
    Raises RuntimeError on missing accepted .fil states, missing U3/U4 components, or
    missing constrained RF unless allow_partial_diagnostic=True for failed-run diagnosis.
    """
    sn, scipy_installed = _load_frozen_stage_n()
    sl = sn.sl
    v3r2 = sl.v3r2
    p = resolve_pkg_paths(pkg_dir)
    crit_all = _read_json(p["acceptance_criteria"])
    crit = crit_all["N1_constrained_coarse_donor"]
    acc = crit["acceptance_thresholds"]
    end_rule = crit["endpoint_acceptance_rule_N1_ENDPOINT_01"]

    attempt_abs = os.path.abspath(attempt_dir)
    out_abs = os.path.abspath(out_dir or os.path.join(pkg_dir, "results"))
    os.makedirs(out_abs, exist_ok=True)

    inp_path = os.path.join(attempt_abs, job_prefix + ".inp")
    if not os.path.isfile(inp_path):
        inp_path = p["inp_path"]
    sta_p = os.path.join(attempt_abs, job_prefix + ".sta")
    dat_p = os.path.join(attempt_abs, job_prefix + ".dat")
    msg_p = os.path.join(attempt_abs, job_prefix + ".msg")
    fil_p = os.path.join(attempt_abs, job_prefix + ".fil")
    odb_p = os.path.join(attempt_abs, job_prefix + ".odb")
    stdout_p = os.path.join(attempt_abs, job_prefix + "_stdout.log")
    eng_p = _find_attempt_file(attempt_abs, job_prefix, "uel_energy_balance.csv")
    u5_csv_p = _find_attempt_file(attempt_abs, job_prefix, "uel_u5_state_audit.csv")
    snap_p = _find_attempt_file(attempt_abs, job_prefix, "uel_rollback_snapshots.csv")

    dat_stats = parse_abq_dat_metrics(dat_p)
    msg_stats = parse_msg_solver_stats(msg_p)
    lic_info = verify_license_attribution_corroboration(msg_p, stdout_p if os.path.isfile(stdout_p) else None)

    sta_info = v3r2.parse_authoritative_sta_rows(sta_p) if os.path.isfile(sta_p) else {
        "completed_successfully": False, "rows": [], "all_attempts": []
    }
    accepted_sta = sta_info["rows"]
    rejected_sta = [r for r in sta_info["all_attempts"] if r.get("rejected_attempt")]

    if (not accepted_sta or not os.path.isfile(fil_p)) and allow_partial_diagnostic:
        hold_reasons = ["Missing/empty STA accepted increments or ASCII FIL in partial/failed run"]
        if not lic_info["corroborating_attribution_pass"]:
            hold_reasons.extend(lic_info["reasons"])
        diag_p = write_diagnostic_failure_report(out_abs, attempt_abs, job_prefix, hold_reasons, {"sta_exists": os.path.isfile(sta_p), "fil_exists": os.path.isfile(fil_p), "dat_stats": dat_stats, "msg_stats": msg_stats})
        partial_rep = {
            "schema": "P311_R1_STAGE_N1_SCIENTIFIC_AUDIT_V1",
            "audited_at_utc": utc_now_iso(),
            "classification": "PARTIAL_OR_FAILED_RUN_DIAGNOSTIC_HOLD_N2",
            "n1_donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS": {"n1_coupled_pass": False, "n2_authorized_exact_raw": False, "hold_reasons": hold_reasons},
            "diagnostic_report": diag_p,
        }
        atomic_write_json(os.path.join(out_abs, "%s_scientific_audit.json" % job_prefix), partial_rep)
        atomic_write_json(os.path.join(out_abs, "N1_INDEPENDENT_REVIEW_HANDOFF.json"), {"schema": "STAGE_N1_INDEPENDENT_REVIEW_HANDOFF_V1", "n1_coupled_pass": False, "n2_authorized_exact_raw": False, "hold_reasons": hold_reasons, "diagnostic_report": diag_p})
        return partial_rep

    mesh = sl.parse_case3_mesh_and_sets_from_inp(inp_path)
    nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    expected_gp_keys = set((e, g) for e in quads for g in range(1, 5)) | set((e, 1) for e in tris)
    props_mat = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
    h_zero = {gk: 0.0 for gk in expected_gp_keys}
    lb0 = {n: 0.0 for n in phase_nids}
    ub1 = {n: 1.0 for n in phase_nids}

    eng_rows = v3r2.parse_energy_csv_strict(eng_p) if eng_p else {}
    u5_rows = {(int(r["step"]), int(r["increment"])): r for r in v3r2.parse_u5_state_audit_csv(u5_csv_p)} if u5_csv_p else {}
    dat_rp_blocks = {(b["step"], b["increment"]): b["values"] for b in v3r2.parse_all_node_print_blocks_from_dat(dat_p, ("U1", "U2", "RF1", "RF2"))} if os.path.isfile(dat_p) else {}

    fil_incs = sl.parse_ascii_fil_nodal_u_rf(fil_p)
    fil_by_key = {}
    for inc in fil_incs:
        if inc.get("step") is None:
            continue
        k = (int(inc["step"]), int(inc["increment"]))
        if k in fil_by_key:
            raise RuntimeError("L0-FIL-01 fail-closed: duplicate (step, increment) %s in ASCII .fil" % (k,))
        fil_by_key[k] = inc

    snap_commits_by_key = {}
    if snap_p and os.path.isfile(snap_p):
        with open(snap_p, "r", encoding="utf-8") as sf:
            for row in csv.DictReader(sf):
                if row["Event"].strip() != "LOP2_COMMIT":
                    continue
                k = (int(row["Step"]), int(row["Increment"]))
                blk = snap_commits_by_key.setdefault(k, {"d_comm": {}, "lb_comm": {}, "lam_comm": {}, "h_comm": {}})
                kind = row["Kind"].strip()
                if kind == "NODE":
                    nid = int(row["Idx2"])
                    blk["d_comm"][nid] = float(row["Val2"])
                    blk["lb_comm"][nid] = float(row["Val3"])
                    blk["lam_comm"][nid] = float(row["Val6"])
                elif kind == "GP":
                    blk["h_comm"][(int(row["Idx1"]), int(row["Idx2"]))] = float(row["Val2"])

    rp_nid = int(nsets["N_RP"][0])
    lower_set = set(int(x) for x in nsets["N_LOWER_HOLE"])
    upper_set = set(int(x) for x in nsets["N_UPPER_HOLE"])
    h_prev, lb_cur, d_prev = dict(h_zero), dict(lb0), dict(lb0)

    chron_records = []
    w_ext_cum, prev_u2, prev_rf2 = 0.0, 0.0, 0.0
    max_fil_vs_snap_d, max_fil_vs_snap_lam, max_h_audit_vs_snap = 0.0, 0.0, 0.0
    max_fil_vs_dat_rp_u2, max_fil_vs_dat_rp_rf2 = 0.0, 0.0
    last_d_by_nid = None
    snapshot_coverage_issues = []

    for sta_r in accepted_sta:
        key = (int(sta_r["step"]), int(sta_r["increment"]))
        if key not in fil_by_key:
            raise RuntimeError("L0-FIL-01 fail-closed: accepted STA increment %s missing from .fil" % (key,))
        finc = fil_by_key[key]
        u_by_nid, rf_by_nid, d_by_nid, lam_by_nid = {}, {}, {}, {}
        for nid in nodes:
            if nid not in finc["U"] or len(finc["U"][nid]) < 2:
                raise RuntimeError("L0-FIL-01 fail-closed: missing U record for node %d at %s" % (nid, key))
            uvals = finc["U"][nid]
            u_by_nid[nid] = [float(uvals[0]), float(uvals[1])]
            if nid in lb_cur:
                if len(uvals) < 4:
                    raise RuntimeError("L0-FIL-01 fail-closed: missing phase/lam component (len=%d < 4) for node %d at %s" % (len(uvals), nid, key))
                d_by_nid[nid] = float(uvals[2])
                lam_by_nid[nid] = float(uvals[3])
            if nid in finc["RF"]:
                rf_by_nid[nid] = (float(finc["RF"][nid][0]), float(finc["RF"][nid][1]))
            else:
                if nid == rp_nid or nid in lower_set or nid in upper_set:
                    raise RuntimeError("L0-FIL-01 fail-closed: constrained node %d missing RF at %s" % (nid, key))
                rf_by_nid[nid] = (0.0, 0.0)

        if key in dat_rp_blocks and rp_nid in dat_rp_blocks[key]:
            max_fil_vs_dat_rp_u2 = max(max_fil_vs_dat_rp_u2, abs(u_by_nid[rp_nid][1] - dat_rp_blocks[key][rp_nid]["U2"]))
            max_fil_vs_dat_rp_rf2 = max(max_fil_vs_dat_rp_rf2, abs(rf_by_nid[rp_nid][1] - dat_rp_blocks[key][rp_nid]["RF2"]))

        aud = sl.audit_full_geometry_case3_increment(
            nodes, quads, tris, nsets, props_mat, u_by_nid, rf_by_nid, d_by_nid, lam_by_nid, h_prev, lb_cur, ub1,
            d_prev_by_nid=d_prev, pen_c=1.0,
            stat_tol=acc["phase_stationarity_inf_max_kNmm"], phi_tol=acc["projection_residual_inf_max_kNmm"],
            feas_tol=acc["damage_feasibility_tolerance"], mech_tol=acc["mechanical_free_dof_inf_max_kN"],
        )

        if key in snap_commits_by_key:
            sb = snap_commits_by_key[key]
            if set(sb["d_comm"].keys()) != set(phase_nids) or set(sb["lam_comm"].keys()) != set(phase_nids):
                snapshot_coverage_issues.append("Incomplete LOP2_COMMIT nodal coverage at %s (%d != %d)" % (key, len(sb["d_comm"]), len(phase_nids)))
            elif set(sb["h_comm"].keys()) != expected_gp_keys:
                snapshot_coverage_issues.append("Incomplete LOP2_COMMIT GP coverage at %s (%d != %d)" % (key, len(sb["h_comm"]), len(expected_gp_keys)))
            else:
                max_fil_vs_snap_d = max(max_fil_vs_snap_d, max(abs(d_by_nid[n] - sb["d_comm"][n]) for n in phase_nids))
                max_fil_vs_snap_lam = max(max_fil_vs_snap_lam, max(abs(lam_by_nid[n] - sb["lam_comm"][n]) for n in phase_nids))
                max_h_audit_vs_snap = max(max_h_audit_vs_snap, max(abs(aud["h_trial"][gk] - sb["h_comm"][gk]) for gk in expected_gp_keys))

        u2_cur, rf2_cur = aud["u2_rp_mm"], aud["rf2_rp_kN"]
        w_ext_cum += 0.5 * (prev_rf2 + rf2_cur) * (u2_cur - prev_u2)
        prev_u2, prev_rf2 = u2_cur, rf2_cur

        u5_r = u5_rows.get(key, {})
        eng_r = eng_rows.get(key, {})
        tip_info = extract_crack_tip(d_by_nid, nodes, thresh=0.5)
        chron_records.append({
            "step": key[0], "increment": key[1], "sta_step_time": sta_r["step_time"], "sta_total_time": sta_r["total_time"],
            "sta_lpf": sta_r["lpf"], "fil_lpf": finc["lpf"], "u2_rp_mm": u2_cur, "rf2_rp_kN": rf2_cur,
            "w_ext_cum_kNmm": w_ext_cum, "e_elas_kNmm": aud["e_elas_kNmm"], "e_frac_kNmm": aud["e_frac_kNmm"],
            "e_total_kNmm": aud["e_total_kNmm"], "energy_gap_w_minus_etot_kNmm": w_ext_cum - aud["e_total_kNmm"],
            "uel_e_total_kNmm": eng_r.get("e_total_kNmm"),
            "max_free_mech_residual_kN": aud["max_free_mech_residual_kN"], "max_dirichlet_rf_residual_kN": aud["max_dirichlet_rf_residual_kN"],
            "rp_coupling_residual_kN": aud["rp_coupling_residual_kN"], "mpc_kinematic_err_mm": aud["mpc_kinematic_err_mm"],
            "stationarity_inf_kNmm": aud["stationarity_inf_kNmm"], "phi_inf_kNmm": aud["phi_inf_kNmm"],
            "feasibility_violation": aud["feasibility_violation"], "raw_min_d": aud["raw_min_d"], "raw_max_d": aud["raw_max_d"],
            "count_d_below_0": aud["count_d_below_0"], "count_d_above_1": aud["count_d_above_1"], "min_dd_vs_prev": aud["min_dd_vs_prev"],
            "tip_x_mm": tip_info["tip_x_mm"], "tip_y_mm": tip_info["tip_y_mm"], "count_nodes_d_ge_05": tip_info["count_nodes_ge_thresh"],
            "uel_max_rd": u5_r.get("max_assembled_rd_abs"), "uel_max_phi": u5_r.get("max_phi_abs"), "pass": aud["pass"],
        })
        h_prev, lb_cur, d_prev = aud["h_trial"], aud["next_lb_by_nid"], d_by_nid
        last_d_by_nid = d_by_nid

    if len(snap_commits_by_key) == 0:
        snapshot_coverage_issues.append("No LOP2_COMMIT snapshot events found in uel_rollback_snapshots.csv")
    if max(max_fil_vs_snap_d, max_fil_vs_snap_lam, max_h_audit_vs_snap) > 1.0e-6:
        snapshot_coverage_issues.append("Committed LOP2_COMMIT snapshot discrepancy > 1e-6 (d=%.3e, lam=%.3e, H=%.3e)" % (max_fil_vs_snap_d, max_fil_vs_snap_lam, max_h_audit_vs_snap))

    term_rec = chron_records[-1]
    term_fil = fil_by_key[(term_rec["step"], term_rec["increment"])]
    sorted_all_nids = sorted(nodes.keys())
    out_npz = os.path.join(out_abs, "%s_terminal_donor_state.npz" % job_prefix)
    gp_keys_sorted = sorted(h_prev.keys())
    np.savez(
        out_npz,
        all_nids=np.array(sorted_all_nids, dtype=np.int64),
        phase_nids=np.array(phase_nids, dtype=np.int64),
        u_term=np.array([[term_fil["U"][n][0], term_fil["U"][n][1]] for n in sorted_all_nids], dtype=np.float64),
        d_term=np.array([term_fil["U"][n][2] for n in phase_nids], dtype=np.float64),
        lam_term=np.array([term_fil["U"][n][3] for n in phase_nids], dtype=np.float64),
        lb_term=np.array([lb_cur[n] for n in phase_nids], dtype=np.float64),
        gp_eids=np.array([k[0] for k in gp_keys_sorted], dtype=np.int64),
        gp_kpts=np.array([k[1] for k in gp_keys_sorted], dtype=np.int64),
        h_term=np.array([h_prev[k] for k in gp_keys_sorted], dtype=np.float64),
        terminal_step=np.int64(term_rec["step"]),
        terminal_increment=np.int64(term_rec["increment"]),
        terminal_u2_mm=np.float64(term_rec["u2_rp_mm"]),
        terminal_rf2_kN=np.float64(term_rec["rf2_rp_kN"]),
    )
    donor_state_sha256 = compute_sha256(out_npz)

    step2_recs = [r for r in chron_records if r["step"] == 2]
    all_passed = all(r["pass"] for r in chron_records)
    elig = sn.evaluate_n1_donor_eligibility(
        completed_successfully=bool(sta_info["completed_successfully"] and lic_info["corroborating_attribution_pass"]),
        all_increments_pass_strict_gates=all_passed,
        chron_u2_step2=[r["u2_rp_mm"] for r in step2_recs],
        raw_term_min_d=float(term_rec["raw_min_d"]),
        raw_term_max_d=float(term_rec["raw_max_d"]),
        step2_max_inc_limit=int(step2_max_inc_limit or 250),
        target_u2_mm=float(target_u2_mm if target_u2_mm is not None else end_rule["target_u2_mm"]),
        endpoint_tol_mm=float(end_rule["tolerance_mm"]),
        feas_tol=float(acc["damage_feasibility_tolerance"]),
        min_damage_for_driver=float(acc["maximum_damage_required_for_damage_driver"]),
    )
    # P311-AUDIT-04: Committed history snapshot verification blocks N2 if missing/incomplete/inconsistent
    committed_history_verified = (len(snapshot_coverage_issues) == 0)
    if not committed_history_verified:
        elig["n2_authorized_exact_raw"] = False
        elig["hold_reasons"].extend(snapshot_coverage_issues)

    chron_csv_p = os.path.join(out_abs, "%s_chronological_audit.csv" % job_prefix)
    with open(chron_csv_p, "w", encoding="utf-8", newline="\n") as cf:
        w = csv.DictWriter(cf, fieldnames=list(chron_records[0].keys()))
        w.writeheader()
        w.writerows(chron_records)

    k2_csv_p = os.path.join(p["pkg_dir"], "input", "required_initial_state_files", "PK_C3_STAGE_K2_C0_AUTH_U3_chronological_rf_u2.csv")
    k2_json_p = os.path.join(p["pkg_dir"], "input", "required_initial_state_files", "case3_stage_k2_c0_donor_reproduction.json")
    figs = _generate_specimen_figures(out_abs, nodes, quads, tris, chron_records, last_d_by_nid, k2_csv_p, job_prefix)

    k2_term = _read_json(k2_json_p).get("historical_reproduction_parity", {}) if os.path.isfile(k2_json_p) else {}
    rec_005 = min(chron_records, key=lambda r: abs(r["u2_rp_mm"] - 0.05))
    peak_rec = max(chron_records, key=lambda r: r["rf2_rp_kN"])

    audit_report = {
        "schema": "P311_R1_STAGE_N1_SCIENTIFIC_AUDIT_V1",
        "audited_at_utc": utc_now_iso(),
        "scipy_installed_in_python": scipy_installed,
        "attempt_dir": attempt_abs,
        "job_prefix": job_prefix,
        "classification": "PASS_N2_ELIGIBLE" if elig["n2_authorized_exact_raw"] else ("PASS_COUPLED_HOLD_N2_RAW_BOUNDS_OR_SNAPSHOT" if elig["n1_coupled_pass"] else "FAIL_HOLD_N2"),
        "provenance": {
            "terminal_donor_state_npz": out_npz,
            "terminal_donor_state_sha256": donor_state_sha256,
            "sta_sha256": compute_sha256(sta_p),
            "fil_sha256": compute_sha256(fil_p),
            "odb_sha256": compute_sha256(odb_p) if os.path.isfile(odb_p) else None,
        },
        "solver_resources_and_timing": {
            "abq_solve_cpu_s": dat_stats["abq_cpu_s"], "abq_solve_wall_s": dat_stats["abq_wall_s"],
            "msg_equations": msg_stats["msg_equations"], "msg_memory_mb": msg_stats["msg_memory_mb"],
            "msg_total_equil_iters": msg_stats["msg_total_iters"],
            "accepted_increments_total": len(chron_records), "step2_riks_increments": len(step2_recs),
            "sta_unsuccessful_attempts_count": len(rejected_sta),
        },
        "license_corroboration_N0_LICENSE_01": lic_info,
        "fil_and_committed_snapshot_verification_P311_AUDIT_04": {
            "lop2_commit_increments_present": len(snap_commits_by_key),
            "expected_phase_nodes": len(phase_nids),
            "expected_gauss_points": len(expected_gp_keys),
            "committed_history_verified": committed_history_verified,
            "snapshot_issues": snapshot_coverage_issues,
            "max_fil_vs_dat_rp_u2_diff_mm": max_fil_vs_dat_rp_u2,
            "max_fil_vs_dat_rp_rf2_diff_kN": max_fil_vs_dat_rp_rf2,
            "max_fil_vs_snapshot_d_diff": max_fil_vs_snap_d,
            "max_fil_vs_snapshot_lam_diff": max_fil_vs_snap_lam,
            "max_audit_vs_snapshot_h_diff": max_h_audit_vs_snap,
        },
        "odb_extraction_summary": odb_summary,
        "n1_donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS": elig,
        "matched_state_comparison_vs_k2": {
            "common_u2_00500mm_rf2_N1_kN": rec_005["rf2_rp_kN"],
            "peak_rf2_N1_kN": peak_rec["rf2_rp_kN"],
            "k2_baseline": k2_term,
        },
        "terminal_summary": term_rec,
        "chronological_csv": {"path": chron_csv_p, "sha256": compute_sha256(chron_csv_p)},
        "specimen_figures": figs,
        "stop_before_n2_enforced": True,
    }
    audit_json_out = os.path.join(out_abs, "%s_scientific_audit.json" % job_prefix)
    atomic_write_json(audit_json_out, audit_report)

    handoff = {
        "schema": "STAGE_N1_INDEPENDENT_REVIEW_HANDOFF_V1",
        "generated_at_utc": utc_now_iso(),
        "master_goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "package_id": "311_r1_method_c_case3_university_workstation_portable",
        "job_prefix": job_prefix,
        "n1_coupled_pass": elig["n1_coupled_pass"],
        "n2_authorized_exact_raw": elig["n2_authorized_exact_raw"],
        "committed_history_verified": committed_history_verified,
        "hold_reasons": elig["hold_reasons"],
        "terminal_donor_state_npz": {"path": out_npz, "sha256": donor_state_sha256},
        "scientific_audit_json": {"path": audit_json_out, "sha256": compute_sha256(audit_json_out)},
        "chronological_csv": audit_report["chronological_csv"],
        "specimen_figures": figs,
        "next_required_gate": "INDEPENDENT_MUSE_N1_REVIEW_BEFORE_ANY_N2_AUTHORIZATION",
    }
    atomic_write_json(os.path.join(out_abs, "N1_INDEPENDENT_REVIEW_HANDOFF.json"), handoff)

    if not elig["n1_coupled_pass"] or not elig["n2_authorized_exact_raw"]:
        write_diagnostic_failure_report(out_abs, attempt_abs, job_prefix, elig["hold_reasons"], {"terminal_summary": term_rec})
    return audit_report


def main(argv=None):
    ap = argparse.ArgumentParser(description="Package 311 R1 Stage N1 scientific auditor")
    ap.add_argument("--pkg-dir", default=PKG_DIR_DEFAULT)
    ap.add_argument("--state-dir", default=None)
    ap.add_argument("--attempt-dir", default=None)
    ap.add_argument("--job-prefix", default="PK_C3_STAGE_N1_C0_CONSTR")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--diagnostic-partial", action="store_true")
    args = ap.parse_args(argv)

    attempt_dir = args.attempt_dir
    if not attempt_dir:
        ptr_p = os.path.join(resolve_authoritative_state_dir(args.pkg_dir, args.state_dir), "n1_latest_solve_attempt.json")
        if os.path.isfile(ptr_p):
            attempt_dir = _read_json(ptr_p).get("attempt_dir")
    if not attempt_dir:
        dc_p = os.path.join(resolve_authoritative_state_dir(args.pkg_dir, args.state_dir), "n1_latest_dc_attempt.json")
        if os.path.isfile(dc_p):
            attempt_dir = _read_json(dc_p).get("attempt_dir")
    if not attempt_dir:
        raise RuntimeError("No solve or datacheck attempt directory recorded for audit")

    odb_sum = None
    odb_sum_p = os.path.join(args.out_dir or os.path.join(args.pkg_dir, "results"), "%s_odb_extracted_summary.json" % args.job_prefix)
    if os.path.isfile(odb_sum_p):
        odb_sum = _read_json(odb_sum_p)

    res = audit_completed_stage_n1(
        args.pkg_dir, attempt_dir, job_prefix=args.job_prefix, out_dir=args.out_dir,
        odb_summary=odb_sum, allow_partial_diagnostic=args.diagnostic_partial,
    )
    print(json.dumps({
        "n1_coupled_pass": res["n1_donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS"]["n1_coupled_pass"],
        "n2_authorized_exact_raw": res["n1_donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS"]["n2_authorized_exact_raw"],
        "hold_reasons": res["n1_donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS"]["hold_reasons"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
