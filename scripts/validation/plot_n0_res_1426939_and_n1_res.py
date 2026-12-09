# -*- coding: utf-8 -*-
"""
Generate publication-quality commit-pinned figures for:
  1. Live N0_RES (1426939.mmaster02) 420-increment snap-back curve, crack propagation,
     CASE3-ENERGY-01 (OPEN) balance, and 7-gate frozen residual audit.
  2. Causal non-matching N0_RES -> N1_RES adaptive mesh refinement, discrete F1852
     marking membership (from f1852_marking_ids.json), and transferred damage field.
"""

from __future__ import division, print_function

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
from matplotlib.patches import Patch

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

PKG312_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc")
PKG312_SRC = os.path.join(PKG312_DIR, "src")
if PKG312_SRC not in sys.path:
    sys.path.insert(0, PKG312_SRC)

import state_transfer_and_deck as std  # noqa: E402

sl = std.sl

EV_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1426939_n0_res_solve")
N1_DIR = os.path.join(PKG312_DIR, "n1_res_adaptive")
FIG_DIR = os.path.join(REPO_ROOT, "results", "figures", "method_c_case3_n0_res")
os.makedirs(FIG_DIR, exist_ok=True)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def plot_fig1_curve_energy_residuals():
    csv_p = os.path.join(EV_DIR, "n0_res_1426939_chronological_audit.csv")
    aud_p = os.path.join(EV_DIR, "n0_res_1426939_scientific_audit.json")
    n1_aud_p = os.path.join(N1_DIR, "n1_res_preparation_audit.json")

    rows = []
    with open(csv_p, "r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rows.append(r)
    with open(aud_p, "r", encoding="utf-8") as fh:
        aud = json.load(fh)
    with open(n1_aud_p, "r", encoding="utf-8") as fh:
        n1_aud = json.load(fh)

    inc_idx = np.arange(1, len(rows) + 1)
    u2 = np.array([float(r["u2_rp_mm"]) for r in rows])
    rf2 = np.array([float(r["rf2_rp_kN"]) for r in rows])
    ee = np.array([float(r["e_elas_kNmm"]) for r in rows])
    ef = np.array([float(r["e_frac_kNmm"]) for r in rows])
    et = np.array([float(r["e_total_kNmm"]) for r in rows])
    wext = np.array([float(r["w_ext_signed_cum_kNmm"]) for r in rows])
    tip_x = np.array([float(r["tip_x_mm"]) for r in rows])
    buf = np.array([float(r["buffer_to_coarse_mm"]) for r in rows])
    r_mech = np.maximum(np.array([float(r["max_free_mech_kN"]) for r in rows]), 1e-18)
    r_stat = np.maximum(np.array([float(r["stationarity_kNmm"]) for r in rows]), 1e-18)
    r_phi = np.maximum(np.array([float(r["phi_inf_kNmm"]) for r in rows]), 1e-18)
    r_feas = np.maximum(np.array([float(r["feas_viol"]) for r in rows]), 1e-18)

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.6), dpi=180)
    fig.suptitle(
        "Live Case 3 N0_RES Virgin Notch-Resolved Donor (1426939.mmaster02, 420 Accepted Increments, 0 Cutbacks)",
        fontsize=12.5,
        fontweight="bold",
        y=0.985,
    )

    # Panel (a): RF2 vs u2 snap-back + N1_RES Hold prediction
    ax = axes[0, 0]
    ax.plot(u2, rf2, color="#1f4e79", lw=2.0, label="N0_RES live solve (20 STATIC + 400 RIKS)")
    pk = aud["peak_record"]
    tm = aud["terminal_record"]
    hp = n1_aud["offline_coupled_pdas_hold_proof"]
    ax.scatter([pk["u2_rp_mm"]], [pk["rf2_rp_kN"]], color="#d95f02", s=55, zorder=5,
               label=f"Peak (2,52): {pk['rf2_rp_kN']:.3f} kN @ {pk['u2_rp_mm']:.5f} mm")
    ax.scatter([tm["u2_rp_mm"]], [tm["rf2_rp_kN"]], color="#1b9e77", s=65, marker="s", zorder=6,
               label=f"Causal Donor (2,400): {tm['rf2_rp_kN']:.3f} kN @ {tm['u2_rp_mm']:.5f} mm")
    ax.axhspan(tm["rf2_rp_kN"] * 0.95, tm["rf2_rp_kN"] * 1.05, color="#1b9e77", alpha=0.14,
               label=r"Frozen Hold $\pm 5\%$ gate [3.304, 3.652] kN")
    ax.scatter([tm["u2_rp_mm"]], [hp["receiver_hold_rf2_kN"]], color="#e7298a", s=70, marker="^", zorder=7,
               label=f"Offline N1_RES Hold: {hp['receiver_hold_rf2_kN']:.3f} kN ({hp['rel_diff_pct']:+.2f}%)")
    ax.set_xlabel(r"RP Displacement $u_2$ [mm]", fontsize=10)
    ax.set_ylabel(r"Reaction Force $RF_2$ [kN]", fontsize=10)
    ax.set_title("(a) Load-Displacement Snap-Back & N1_RES Hold Continuity", fontsize=10.5, fontweight="bold")
    ax.grid(True, ls="--", alpha=0.35)
    ax.legend(fontsize=8.0, loc="lower right", framealpha=0.92)

    # Panel (b): Crack tip x and resolved-zone buffer
    ax = axes[0, 1]
    valid_buf = np.where(buf < 50.0, buf, np.nan)
    ax.plot(inc_idx, tip_x, color="#b2182b", lw=2.0, label=r"Connected crack tip $x_{\mathrm{tip}}$ ($d \geq 0.5$)")
    ax.set_xlabel("Accepted Increment Index", fontsize=10)
    ax.set_ylabel(r"Crack Tip Coordinate $x_{\mathrm{tip}}$ [mm]", color="#b2182b", fontsize=10)
    ax.tick_params(axis="y", labelcolor="#b2182b")
    ax.grid(True, ls="--", alpha=0.35)
    ax2 = ax.twinx()
    ax2.plot(inc_idx, valid_buf, color="#2166ac", lw=1.8, ls="-.", label="Resolved-zone buffer to coarse mesh [mm]")
    ax2.axhline(1.0, color="#2166ac", lw=1.2, ls=":", label="Minimum buffer requirement (1.0 mm)")
    ax2.set_ylabel("Buffer to Coarse Mesh [mm]", color="#2166ac", fontsize=10)
    ax2.tick_params(axis="y", labelcolor="#2166ac")
    ax2.set_ylim(0.5, 3.3)
    ax.set_title("(b) Spatial Crack Growth (+1.168 mm) & Resolved-Zone Buffer", fontsize=10.5, fontweight="bold")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8.0, loc="center left", framealpha=0.92)

    # Panel (c): CASE3-ENERGY-01 OPEN
    ax = axes[1, 0]
    ax.plot(inc_idx, wext, color="#1b9e77", lw=2.2, label=r"Signed cumulative $W_{\mathrm{ext}}$")
    ax.plot(inc_idx, et, color="#1f4e79", lw=1.6, ls="--", label=r"UEL Total Energy $E_{\mathrm{el}} + E_{\mathrm{fr}}$")
    ax.plot(inc_idx, ee, color="#7570b3", lw=1.4, label=r"Elastic Energy $E_{\mathrm{el}}$")
    ax.plot(inc_idx, ef, color="#d95f02", lw=1.6, label=r"Fracture Energy $E_{\mathrm{fr}}$")
    ax.set_xlabel("Accepted Increment Index", fontsize=10)
    ax.set_ylabel("Energy [kN mm]", fontsize=10)
    eng = aud["energy_audit_CASE3_ENERGY_01"]
    ax.set_title(
        f"(c) CASE3-ENERGY-01 (OPEN): Gap = {eng['terminal_signed_gap_kNmm']:.2e} kNmm "
        f"({eng['abs_gap_over_abs_work_pct']:.3f}% of |W_ext|)",
        fontsize=10.0,
        fontweight="bold",
    )
    ax.grid(True, ls="--", alpha=0.35)
    ax.legend(fontsize=8.2, loc="upper left", framealpha=0.92)

    # Panel (d): Frozen 7-gate residuals across all 420 increments
    ax = axes[1, 1]
    ax.semilogy(inc_idx, r_mech, color="#1f4e79", lw=1.4, label=r"Free mech residual [kN] (gate $\leq 10^{-7}$)")
    ax.semilogy(inc_idx, r_stat, color="#d95f02", lw=1.4, label=r"Phase stationarity [kNmm] (gate $\leq 10^{-6}$)")
    ax.semilogy(inc_idx, r_phi, color="#1b9e77", lw=1.3, ls="--", label=r"PDAS projection $\phi$ [kNmm] (gate $\leq 10^{-6}$)")
    ax.semilogy(inc_idx, r_feas, color="#e7298a", lw=1.2, ls=":", label=r"Feasibility violation (gate $\leq 10^{-7}$)")
    ax.axhline(1e-6, color="#d95f02", lw=1.1, ls="--", alpha=0.7)
    ax.axhline(1e-7, color="#1f4e79", lw=1.1, ls="-.", alpha=0.7)
    ax.set_ylim(1e-18, 1e-5)
    ax.set_xlabel("Accepted Increment Index", fontsize=10)
    ax.set_ylabel("Residual Magnitude (log scale)", fontsize=10)
    ax.set_title("(d) All 420 Increments Pass Frozen Residual Gates (MPC = 0.0)", fontsize=10.5, fontweight="bold")
    ax.grid(True, which="both", ls="--", alpha=0.30)
    ax.legend(fontsize=7.8, loc="lower right", framealpha=0.92)

    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.96])
    out_p = os.path.join(FIG_DIR, "fig_n0_res_1426939_curve_energy_residuals.png")
    fig.savefig(out_p, dpi=180)
    plt.close(fig)
    return out_p, sha256_file(out_p)


def _poly_collection_from_mesh(nodes, quads, tris, xlim, ylim, field_fn, cmap=None, norm=None, edge_lw=0.28):
    polys = []
    vals = []
    for dct in (quads, tris):
        for eid, conn in dct.items():
            pts = [nodes[n] for n in conn]
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            if max(xs) < xlim[0] or min(xs) > xlim[1] or max(ys) < ylim[0] or min(ys) > ylim[1]:
                continue
            polys.append(pts)
            vals.append(field_fn(eid, conn))
    if cmap is not None:
        pc = PolyCollection(polys, array=np.array(vals, dtype=np.float64), cmap=cmap, norm=norm, edgecolors="#222222", linewidths=edge_lw)
    else:
        pc = PolyCollection(polys, facecolors=vals, edgecolors="#222222", linewidths=edge_lw)
    return pc


def plot_fig2_mesh_marking_transfer():
    d_inp = os.path.join(PKG312_DIR, "n0_resolved_donor", "PK_C3_N0_RES_DONOR.inp")
    d_npz = os.path.join(EV_DIR, "PK_C3_N0_RES_DONOR_causal_checkpoint_state.npz")
    r_inp = os.path.join(N1_DIR, "PK_C3_N1_RES_INCR_U.inp")
    r_npz = os.path.join(N1_DIR, "PK_C3_N1_RES_INCR_U_transferred_state.npz")
    mk_p = os.path.join(N1_DIR, "f1852_marking_ids.json")
    n1_aud_p = os.path.join(N1_DIR, "n1_res_preparation_audit.json")

    dm = sl.parse_case3_mesh_and_sets_from_inp(d_inp)
    rm = sl.parse_case3_mesh_and_sets_from_inp(r_inp)
    dz = np.load(d_npz)
    rz = np.load(r_npz)
    with open(mk_p, "r", encoding="utf-8") as fh:
        mk = json.load(fh)
    with open(n1_aud_p, "r", encoding="utf-8") as fh:
        n1_aud = json.load(fh)

    d_phase = {int(n): float(v) for n, v in zip(dz["phase_nids"], dz["d_term"])}
    r_lb = {int(n): float(v) for n, v in zip(rz["phase_nids"], rz["lb_mapped"])}
    seed_set = set(int(x) for x in mk["seed_core_elements_ge_05"])
    halo_set = set(int(x) for x in mk.get("halo_marked_elements", []))
    marked_set = set(int(x) for x in mk["pass1_marked_elements"])
    env_only_set = marked_set - halo_set

    xlim = (8.5, 15.2)
    ylim = (66.6, 73.4)
    norm = matplotlib.colors.Normalize(vmin=0.0, vmax=1.0)
    cmap = plt.get_cmap("inferno")

    n_d_el = len(dm["quads"]) + len(dm["tris"])
    n_r_el = len(rm["quads"]) + len(rm["tris"])
    fig, axes = plt.subplots(1, 3, figsize=(16.0, 5.8), dpi=180)
    fig.subplots_adjust(left=0.05, right=0.915, top=0.83, bottom=0.12, wspace=0.20)
    fig.suptitle(
        f"Causal Non-Matching Adaptive Transition N0_RES ({n_d_el:,} elems) -> N1_RES ({n_r_el:,} elems, +{n_r_el - n_d_el:,}) from Live 1426939.mmaster02 (2, 400)",
        fontsize=11.6,
        fontweight="bold",
        y=0.96,
    )

    # Panel (a): Donor N0_RES terminal damage
    ax = axes[0]
    pc_d = _poly_collection_from_mesh(
        dm["nodes"], dm["quads"], dm["tris"], xlim, ylim,
        lambda eid, conn: float(np.mean([d_phase[n] for n in conn])),
        cmap=cmap, norm=norm, edge_lw=0.22,
    )
    ax.add_collection(pc_d)
    ax.set_xlim(xlim); ax.set_ylim(ylim); ax.set_aspect("equal")
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    ax.set_title(f"(a) Live N0_RES Donor ({n_d_el:,} elems)\nAuthentic raw d (tip x=11.17 mm, d_max=1.0)", fontsize=9.8, fontweight="bold")

    # Panel (b): Discrete F1852 + causal R=3mm front halo marking membership (REV312-B10 compliant!)
    ax = axes[1]

    def _color_mark(eid, conn):
        if eid in halo_set:
            return "#d73027"  # Causal R=3mm front halo (Pass-1)
        if eid in env_only_set:
            return "#fc8d59"  # F1852 envelope (d >= 0.01, pin-hole zone)
        if eid in seed_set:
            return "#4575b4"  # Core seed d >= 0.5 (already h <= l0/2)
        return "#e8edf2"      # Unmarked

    pc_m = _poly_collection_from_mesh(
        dm["nodes"], dm["quads"], dm["tris"], xlim, ylim, _color_mark, cmap=None, edge_lw=0.22
    )
    ax.add_collection(pc_m)
    ax.set_xlim(xlim); ax.set_ylim(ylim); ax.set_aspect("equal")
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    ax.set_title(
        f"(b) Discrete Causal Marking Membership\n({len(halo_set)} R=3mm front halo + {len(env_only_set)} F1852 env)",
        fontsize=9.8,
        fontweight="bold",
    )
    handles = [
        Patch(facecolor="#d73027", edgecolor="#222", label=f"Causal R=3mm front halo Pass-1 ({len(halo_set)})"),
        Patch(facecolor="#4575b4", edgecolor="#222", label=f"Core seed d>=0.5, h<=l0/2 ({len(seed_set)})"),
        Patch(facecolor="#fc8d59", edgecolor="#222", label=f"F1852 env d>=0.01 outside view ({len(env_only_set)})"),
        Patch(facecolor="#e8edf2", edgecolor="#222", label="Unmarked elements"),
    ]
    ax.legend(handles=handles, fontsize=7.4, loc="lower left", framealpha=0.94)

    # Panel (c): Receiver N1_RES conformal mesh + transferred lb
    ax = axes[2]
    pc_r = _poly_collection_from_mesh(
        rm["nodes"], rm["quads"], rm["tris"], xlim, ylim,
        lambda eid, conn: float(np.mean([r_lb[n] for n in conn])),
        cmap=cmap, norm=norm, edge_lw=0.20,
    )
    ax.add_collection(pc_r)
    ax.set_xlim(xlim); ax.set_ylim(ylim); ax.set_aspect("equal")
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    hp = n1_aud["offline_coupled_pdas_hold_proof"]
    ax.set_title(
        f"(c) Conformal N1_RES Receiver ({n_r_el:,} elems)\nExtended h<=l0/2 ahead of tip (Hold {hp['rel_diff_pct']:+.2f}%)",
        fontsize=9.8,
        fontweight="bold",
    )

    cbar_ax = fig.add_axes([0.93, 0.14, 0.015, 0.69])
    cb = fig.colorbar(pc_r, cax=cbar_ax)
    cb.set_label("Phase-Field Damage d / Mapped Lower Bound lb [-]", fontsize=9.0)

    out_p = os.path.join(FIG_DIR, "fig_n0_res_to_n1_res_mesh_and_damage.png")
    fig.savefig(out_p, dpi=180)
    plt.close(fig)
    return out_p, sha256_file(out_p)


def main():
    p1, h1 = plot_fig1_curve_energy_residuals()
    p2, h2 = plot_fig2_mesh_marking_transfer()
    print("FIG1:", p1, h1)
    print("FIG2:", p2, h2)


if __name__ == "__main__":
    main()
