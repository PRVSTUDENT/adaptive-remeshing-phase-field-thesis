# -*- coding: utf-8 -*-
"""
Generate publication-quality commit-pinned figures for live Abaqus 2023 Control-A
INCR_U solve 1426917.mmaster02 (301 accepted increments, 0 cutbacks):
  1. results/figures/method_c_case3_ctrl_a/fig_ctrl_a_1426917_hold_identity_and_riks_advance.png
  2. results/figures/method_c_case3_ctrl_a/fig_ctrl_a_1426917_damage_propagation.png
"""
import csv
import hashlib
import json
import os
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from mpl_toolkits.axes_grid1.inset_locator import inset_axes

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "src"))
import state_transfer_and_deck as std

EV_N1 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n1_imfd026_r1")
EV_1426917 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1426917_ctrl_a_solve")
FIG_DIR = os.path.join(REPO_ROOT, "results", "figures", "method_c_case3_ctrl_a")
os.makedirs(FIG_DIR, exist_ok=True)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for ch in iter(lambda: fh.read(65536), b""):
            h.update(ch)
    return h.hexdigest().upper()


def load_n1_curve():
    p = os.path.join(EV_N1, "PK_C3_STAGE_N1_C0_CONSTR_chronological_audit.csv")
    u2, rf2, ee, ef = [], [], [], []
    with open(p, "r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            u2.append(float(r["u2_rp_mm"]))
            rf2.append(float(r["rf2_rp_kN"]))
            ee.append(float(r["e_elas_kNmm"]))
            ef.append(float(r["e_frac_kNmm"]))
    return np.array(u2), np.array(rf2), np.array(ee), np.array(ef)


def load_1426917_curve():
    p = os.path.join(EV_1426917, "ctrl_a_1426917_chronological_curve.csv")
    rows = []
    with open(p, "r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rows.append({k: (int(v) if k in ("step", "increment") else float(v)) for k, v in r.items()})
    return rows


def load_1426917_energies():
    p = os.path.join(EV_1426917, "uel_energy_balance.csv")
    ee, ef, et = [], [], []
    with open(p, "r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            ee.append(float(r["E_elastic_kNmm"]))
            ef.append(float(r["E_fracture_kNmm"]))
            et.append(float(r["E_total_kNmm"]))
    return np.array(ee), np.array(ef), np.array(et)


def make_figure_1():
    u2_n1, rf2_n1, ee_n1, ef_n1 = load_n1_curve()
    rows = load_1426917_curve()
    ee_c, ef_c, et_c = load_1426917_energies()
    with open(os.path.join(EV_1426917, "ctrl_a_1426917_scientific_audit.json"), "r", encoding="utf-8") as fh:
        aud = json.load(fh)

    steps = np.array([r["step"] for r in rows])
    u2_c = np.array([r["u2_rp_mm"] for r in rows])
    rf2_c = np.array([r["rf2_rp_kN"] for r in rows])
    inc_idx = np.arange(1, len(rows) + 1)

    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.2), dpi=220)
    plt.rcParams.update({"font.size": 9.5})

    # Panel A: RF2 vs u2 with zoomed inset on Hold + RIKS snap-back
    ax = axes[0]
    ax.plot(u2_n1, rf2_n1, color="#1f4e79", lw=2.0, label="N1 Donor (imfd026, 234 incs)")
    ax.plot(u2_c[1:], rf2_c[1:], color="#d95f02", lw=2.1, label="1426917 Step-2 RIKS (300 incs, 0 cutbacks)")
    ax.scatter([u2_c[0]], [rf2_c[0]], color="#1b9e77", s=70, zorder=6, edgecolor="black", lw=0.8,
               label=f"Step-1 Hold (1 iter, dRF={aud['hold_force_diff_pct']:.2e}%)")
    ax.set_xlabel("Pin Displacement $u_2$ (mm)", fontweight="bold")
    ax.set_ylabel("Reaction Force $RF_2$ (kN)", fontweight="bold")
    ax.set_title("(a) Exact Hold Identity & Smooth RIKS Continuation", fontweight="bold")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="lower right", fontsize=8.0, framealpha=0.95)

    axins = inset_axes(ax, width="48%", height="42%", loc="upper left", borderpad=1.6)
    axins.plot(u2_n1[-25:], rf2_n1[-25:], color="#1f4e79", lw=1.6)
    axins.plot(u2_c[1:], rf2_c[1:], color="#d95f02", lw=1.8)
    axins.scatter([u2_c[0]], [rf2_c[0]], color="#1b9e77", s=45, zorder=6, edgecolor="black", lw=0.7)
    axins.set_xlim(0.0568, 0.0610)
    axins.set_ylim(4.14, 4.28)
    axins.set_title("Zoom: Hold + Snap-Back", fontsize=7.8)
    axins.tick_params(labelsize=7.2)
    axins.grid(True, alpha=0.3)

    # Panel B: CASE3-ENERGY-01 chronological decomposition across 1426917
    ax = axes[1]
    w_cum = np.cumsum([r["dw_ext_signed_kNmm"] for r in rows]) + (et_c[0])
    gap_cum = np.array([r["cum_signed_gap_kNmm"] for r in rows])
    ax.plot(inc_idx, w_cum, color="#2b2b2b", lw=2.0, ls="--", label="$E_{0} + W_{\\mathrm{ext,signed}}$")
    ax.plot(inc_idx, et_c, color="#1f4e79", lw=2.0, label="$E_{\\mathrm{total}} = E_{\\mathrm{el}} + E_{\\mathrm{frac}}$")
    ax.plot(inc_idx, ee_c, color="#3182bd", lw=1.6, label="$E_{\\mathrm{elastic}}$")
    ax.plot(inc_idx, ef_c, color="#d95f02", lw=1.8, label="$E_{\\mathrm{fracture}}$ (+45.7%)")
    ax.set_xlabel("Accepted Increment Index (1=Hold, 2..301=RIKS)", fontweight="bold")
    ax.set_ylabel("Energy / External Work (kNmm)", fontweight="bold")
    ax.set_title("(b) CASE3-ENERGY-01 (OPEN) Chronological Budget", fontweight="bold")
    ax.grid(True, alpha=0.3)
    ax2 = ax.twinx()
    ax2.plot(inc_idx, gap_cum * 1e3, color="#e7298a", lw=1.5, alpha=0.85, label="Cum. gap ($\\times 10^{-3}$ kNmm)")
    ax2.set_ylabel("Cum. Signed Gap ($10^{-3}$ kNmm)", color="#e7298a", fontsize=8.8)
    ax2.tick_params(axis="y", labelcolor="#e7298a", labelsize=8.2)
    l1, lb1 = ax.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax.legend(l1 + l2, lb1 + lb2, loc="center left", fontsize=7.6, framealpha=0.92)

    # Panel C: Frozen Residual Audit across all 301 increments
    ax = axes[2]
    f_mech = np.maximum([r["max_free_mech_kN"] for r in rows], 1e-18)
    stat_r = np.maximum([r["stationarity_kNmm"] for r in rows], 1e-18)
    phi_r = np.maximum([r["phi_inf_kNmm"] for r in rows], 1e-18)
    rp_r = np.maximum([r["rp_coupling_kN"] for r in rows], 1e-18)
    ax.semilogy(inc_idx, f_mech, color="#1f4e79", lw=1.5, label="Free mech. residual (kN)")
    ax.semilogy(inc_idx, stat_r, color="#d95f02", lw=1.5, label="Phase stationarity (kNmm)")
    ax.semilogy(inc_idx, phi_r, color="#1b9e77", lw=1.3, alpha=0.85, label="PDAS projection $\\Phi$ (kNmm)")
    ax.semilogy(inc_idx, rp_r, color="#7570b3", lw=1.2, alpha=0.8, label="RP coupling residual (kN)")
    ax.axhline(1e-7, color="#c0392b", ls="--", lw=1.3, label="Mech / Feas Gate ($10^{-7}$)")
    ax.axhline(1e-6, color="#8e44ad", ls=":", lw=1.3, label="Phase Gate ($10^{-6}$)")
    ax.set_ylim(1e-18, 1e-5)
    ax.set_xlabel("Accepted Increment Index (1..301)", fontweight="bold")
    ax.set_ylabel("Infinity-Norm Residual (log scale)", fontweight="bold")
    ax.set_title("(c) Frozen Residual Audit (All 301 Increments PASS)", fontweight="bold")
    ax.grid(True, which="both", alpha=0.25)
    ax.legend(loc="lower right", fontsize=7.5, framealpha=0.92)

    fig.suptitle(
        "Live Abaqus 2023 Control-A Same-Mesh INCR_U Verification (Job 1426917.mmaster02 | UEL 244B5A2C | 301 Incs, 0 Cutbacks)",
        fontsize=11.5, fontweight="bold", y=0.99,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    out1 = os.path.join(FIG_DIR, "fig_ctrl_a_1426917_hold_identity_and_riks_advance.png")
    fig.savefig(out1, dpi=220)
    plt.close(fig)
    return out1


def make_figure_2():
    inp_p = os.path.join(
        REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc",
        "n2_r5_incr_u_candidates", "c3_control_a_same_mesh", "PK_C3_CTRL_A_SAME_MESH_INCR_U.inp"
    )
    mesh = std.sl.parse_case3_mesh_and_sets_from_inp(inp_p)
    nodes, quads, tris = mesh["nodes"], mesh["quads"], mesh["tris"]
    z = np.load(os.path.join(EV_1426917, "ctrl_a_1426917_hold_and_terminal_fields.npz"))
    p_nids = [int(x) for x in z["phase_nids"]]
    d_hold = {n: float(v) for n, v in zip(p_nids, z["d_hold"])}
    d_term = {n: float(v) for n, v in zip(p_nids, z["d_term"])}
    with open(os.path.join(EV_1426917, "ctrl_a_1426917_scientific_audit.json"), "r", encoding="utf-8") as fh:
        aud = json.load(fh)
    scf = aud["spatial_crack_front"]

    all_elems = {}
    all_elems.update(quads)
    all_elems.update(tris)
    polys = [[nodes[n] for n in conn] for conn in all_elems.values()]
    val_hold = np.array([np.mean([d_hold[n] for n in conn]) for conn in all_elems.values()])
    val_term = np.array([np.mean([d_term[n] for n in conn]) for conn in all_elems.values()])
    val_diff = np.maximum(val_term - val_hold, 0.0)

    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.4), dpi=220)
    titles = [
        f"(a) Step-1 Hold ($u_2=0.05754$ mm)\nConnected Tip $x={scf['hold_connected_tip_x_mm']:.3f}$ mm ({scf['hold_connected_elem_count']} elems $d\\geq 0.5$)",
        f"(b) Step-2 Terminal Inc 300 ($u_2=0.06066$ mm)\nConnected Tip $x={scf['terminal_connected_tip_x_mm']:.3f}$ mm ({scf['terminal_connected_elem_count']} elems, +{scf['delta_connected_tip_x_mm']:.3f} mm)",
        f"(c) Forward Damage Increment $\\Delta d = d_{{\\mathrm{{Inc300}}}} - d_{{\\mathrm{{Hold}}}}$\nMin $\\Delta d = -1.73\\times 10^{{-17}}$ (Zero Healing; +{scf['new_connected_d_ge_05_elems_count']} Broken Elems)",
    ]
    data_list = [val_hold, val_term, val_diff]
    cmaps = ["inferno", "inferno", "viridis"]
    vmaxs = [1.0, 1.0, float(max(0.5, np.max(val_diff)))]
    clabs = ["Element Mean Damage $d$", "Element Mean Damage $d$", "Positive Damage Growth $\\Delta d$"]

    for ax, vals, title, cm, vm, clab in zip(axes, data_list, titles, cmaps, vmaxs, clabs):
        pc = PolyCollection(polys, array=vals, cmap=cm, edgecolors=(0.3, 0.3, 0.3, 0.12), linewidths=0.18)
        pc.set_clim(0.0, vm)
        ax.add_collection(pc)
        ax.set_xlim(8.0, 26.0)
        ax.set_ylim(61.0, 79.0)
        ax.set_aspect("equal")
        ax.axvline(scf["hold_connected_tip_x_mm"], color="#00e5ff", ls="--", lw=1.1, label="Hold tip (12.317 mm)")
        ax.axvline(scf["terminal_connected_tip_x_mm"], color="#76ff03", ls="-", lw=1.1, label="Inc-300 tip (13.260 mm)")
        ax.set_xlabel("$x$ (mm)", fontweight="bold")
        ax.set_ylabel("$y$ (mm)", fontweight="bold")
        ax.set_title(title, fontsize=9.4, fontweight="bold")
        ax.legend(loc="lower right", fontsize=7.6, framealpha=0.9)
        cb = plt.colorbar(pc, ax=ax, fraction=0.046, pad=0.03)
        cb.set_label(clab, fontsize=8.5)

    fig.suptitle(
        "Live Control-A INCR_U (Job 1426917.mmaster02): Verified Irreversible Spatial Crack-Front Propagation (+0.943 mm)",
        fontsize=11.5, fontweight="bold", y=0.99,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out2 = os.path.join(FIG_DIR, "fig_ctrl_a_1426917_damage_propagation.png")
    fig.savefig(out2, dpi=220)
    plt.close(fig)
    return out2


if __name__ == "__main__":
    p1 = make_figure_1()
    p2 = make_figure_2()
    print("FIG1:", p1, sha256_file(p1))
    print("FIG2:", p2, sha256_file(p2))
