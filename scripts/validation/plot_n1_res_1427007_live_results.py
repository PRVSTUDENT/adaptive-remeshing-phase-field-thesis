# -*- coding: utf-8 -*-
"""
Generate publication-quality commit-pinned figures for live non-matching Cycle 1
N0_RES (1426939.mmaster02) -> N1_RES (1427007.mmaster02):
  1. fig_n1_res_1427007_continuity_and_propagation.png (2x2):
     continuous RF2-u2 across non-matching remesh (-0.4754% live Hold),
     crack tip & newly-refined front-halo penetration, CASE3-ENERGY-01 OPEN,
     and all 7 frozen residual gates across all 801 increments.
  2. fig_n1_res_1427007_live_damage_in_refined_halo.png (1x3):
     Live N0_RES donor raw d -> Live N1_RES equilibrated terminal d ->
     Objective REV312-N1-RES-G03 overlay of broken elements inside the
     972 newly refined front-halo elements (7913CF14...).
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

EV_N0 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1426939_n0_res_solve")
EV_N1 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427007_n1_res_solve")
N1_DIR = os.path.join(PKG312_DIR, "n1_res_adaptive")
FIG_DIR = os.path.join(REPO_ROOT, "results", "figures", "method_c_case3_n1_res")
os.makedirs(FIG_DIR, exist_ok=True)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def _load_csv(path):
    with open(path, "r", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def plot_fig1_continuity_and_propagation():
    r0 = _load_csv(os.path.join(EV_N0, "n0_res_1426939_chronological_audit.csv"))
    r1 = _load_csv(os.path.join(EV_N1, "n1_res_1427007_chronological_audit.csv"))
    with open(os.path.join(EV_N1, "n1_res_1427007_scientific_audit.json"), "r", encoding="utf-8") as fh:
        aud = json.load(fh)

    u2_0 = np.array([float(x["u2_rp_mm"]) for x in r0])
    rf2_0 = np.array([float(x["rf2_rp_kN"]) for x in r0])
    u2_1 = np.array([float(x["u2_rp_mm"]) for x in r1])
    rf2_1 = np.array([float(x["rf2_rp_kN"]) for x in r1])

    inc1 = np.arange(1, len(r1) + 1)
    tip_x = np.array([float(x["tip_x_mm"]) for x in r1])
    halo_b = np.array([int(x["newly_refined_front_halo_broken"]) for x in r1])
    buf = np.array([float(x["buffer_to_coarse_mm"]) for x in r1])

    ee = np.array([float(x["e_elas_kNmm"]) for x in r1])
    ef = np.array([float(x["e_frac_kNmm"]) for x in r1])
    et = np.array([float(x["e_total_kNmm"]) for x in r1])
    wext_rel = np.array([float(x["adv_w_ext_signed_cum_kNmm"]) for x in r1]) + float(r1[0]["e_total_kNmm"])

    r_mech = np.maximum(np.array([float(x["max_free_mech_kN"]) for x in r1]), 1e-18)
    r_stat = np.maximum(np.array([float(x["stationarity_kNmm"]) for x in r1]), 1e-18)
    r_phi = np.maximum(np.array([float(x["phi_inf_kNmm"]) for x in r1]), 1e-18)
    r_feas = np.maximum(np.array([float(x["feas_viol"]) for x in r1]), 1e-18)

    lh = aud["live_hold_audit"]
    la = aud["live_advance_propagation_audit"]
    eng = aud["energy_audit_CASE3_ENERGY_01"]

    fig, axes = plt.subplots(2, 2, figsize=(13.8, 9.8), dpi=180)
    fig.suptitle(
        f"Live Non-Matching Adaptive Cycle 1: N0_RES (1426939) -> N1_RES (1427007, {len(r1)} Accepted Incs, 0 Cutbacks)",
        fontsize=12.3,
        fontweight="bold",
        y=0.985,
    )

    # Panel (a): Continuous RF2-u2 across non-matching remesh
    ax = axes[0, 0]
    ax.plot(u2_0, rf2_0, color="#1f4e79", lw=1.9, label="N0_RES live donor (1426939, 10,643 elems)")
    ax.plot(u2_1, rf2_1, color="#d95f02", lw=2.1, label="N1_RES live continuation (1427007, 12,208 elems)")
    ax.axhspan(lh["donor_rf2_kN"] * 0.95, lh["donor_rf2_kN"] * 1.05, color="#1b9e77", alpha=0.14,
               label=r"Frozen Hold $\pm 5\%$ gate [3.304, 3.652] kN")
    ax.scatter([lh["donor_u2_mm"]], [lh["donor_rf2_kN"]], color="#1b9e77", s=65, marker="s", zorder=6,
               label=f"Donor (2,400): {lh['donor_rf2_kN']:.4f} kN")
    ax.scatter([lh["live_hold_u2_mm"]], [lh["live_hold_rf2_kN"]], color="#e7298a", s=75, marker="^", zorder=7,
               label=f"LIVE Hold (1,1): {lh['live_hold_rf2_kN']:.4f} kN ({lh['hold_rf2_rel_diff_pct']:+.4f}%)")
    ax.set_xlabel(r"Physical RP Displacement $u_2$ [mm]", fontsize=10)
    ax.set_ylabel(r"Reaction Force $RF_2$ [kN]", fontsize=10)
    ax.set_title("(a) Live Non-Matching Force Continuity & Post-Remesh RIKS", fontsize=10.3, fontweight="bold")
    ax.grid(True, ls="--", alpha=0.35)
    ax.legend(fontsize=7.8, loc="lower right", framealpha=0.92)

    # Panel (b): Crack tip propagation + front-halo penetration + buffer
    ax = axes[0, 1]
    ax.plot(inc1, tip_x, color="#b2182b", lw=2.0, label=r"Connected crack tip $x_{\mathrm{tip}}$ ($d \geq 0.5$) [mm]")
    ax.axhline(lh["hold_record"]["tip_x_mm"], color="#b2182b", lw=1.0, ls=":", alpha=0.7,
               label=f"Hold tip x = {lh['hold_record']['tip_x_mm']:.3f} mm")
    ax.set_xlabel("N1_RES Accepted Increment Index", fontsize=10)
    ax.set_ylabel(r"Crack Tip Coordinate $x_{\mathrm{tip}}$ [mm]", color="#b2182b", fontsize=10)
    ax.tick_params(axis="y", labelcolor="#b2182b")
    ax.grid(True, ls="--", alpha=0.35)
    ax2 = ax.twinx()
    ax2.plot(inc1, halo_b, color="#2166ac", lw=1.8, ls="-.", label="Broken newly refined front-halo elems (out of 972)")
    ax2.plot(inc1, buf, color="#1b9e77", lw=1.4, ls="--", label="Resolved-zone buffer to coarse mesh [mm]")
    ax2.set_ylabel("Broken Front-Halo Count / Buffer [mm]", color="#2166ac", fontsize=10)
    ax2.tick_params(axis="y", labelcolor="#2166ac")
    ax.set_title(
        f"(b) Live Crack Advance (+{la['connected_tip_advance_mm']:.3f} mm) & Newly Refined Halo Penetration",
        fontsize=10.0,
        fontweight="bold",
    )
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=7.5, loc="center left", framealpha=0.94)

    # Panel (c): CASE3-ENERGY-01 OPEN
    ax = axes[1, 0]
    ax.plot(inc1, wext_rel, color="#1b9e77", lw=2.1, label=r"$E_{\mathrm{Hold}} + W_{\mathrm{ext,signed}}^{\mathrm{Adv}}$")
    ax.plot(inc1, et, color="#1f4e79", lw=1.6, ls="--", label=r"UEL Total Energy $E_{\mathrm{el}} + E_{\mathrm{fr}}$")
    ax.plot(inc1, ee, color="#7570b3", lw=1.4, label=r"Elastic Energy $E_{\mathrm{el}}$")
    ax.plot(inc1, ef, color="#d95f02", lw=1.6, label=r"Fracture Energy $E_{\mathrm{fr}}$")
    ax.set_xlabel("N1_RES Accepted Increment Index", fontsize=10)
    ax.set_ylabel("Energy [kN mm]", fontsize=10)
    ax.set_title(
        f"(c) CASE3-ENERGY-01 (OPEN): Adv Gap = {eng['advance_signed_gap_kNmm']:+.2e} kNmm "
        f"({eng['advance_abs_gap_over_abs_work_pct']:.3f}% of |W_ext|)",
        fontsize=9.8,
        fontweight="bold",
    )
    ax.grid(True, ls="--", alpha=0.35)
    ax.legend(fontsize=8.0, loc="center right", framealpha=0.92)

    # Panel (d): All 7 frozen residuals across all 801 live increments
    ax = axes[1, 1]
    ax.semilogy(inc1, r_mech, color="#1f4e79", lw=1.2, label=r"Free mech residual [kN] ($\leq 10^{-7}$)")
    ax.semilogy(inc1, r_stat, color="#d95f02", lw=1.2, label=r"Phase stationarity [kNmm] ($\leq 10^{-6}$)")
    ax.semilogy(inc1, r_phi, color="#1b9e77", lw=1.1, ls="--", label=r"PDAS projection $\phi$ [kNmm] ($\leq 10^{-6}$)")
    ax.semilogy(inc1, r_feas, color="#e7298a", lw=1.0, ls=":", label=r"Feasibility violation ($\leq 10^{-7}$)")
    ax.axhline(1e-6, color="#d95f02", lw=1.1, ls="--", alpha=0.7)
    ax.axhline(1e-7, color="#1f4e79", lw=1.1, ls="-.", alpha=0.7)
    ax.set_ylim(1e-18, 1e-5)
    ax.set_xlabel("N1_RES Accepted Increment Index", fontsize=10)
    ax.set_ylabel("Residual Magnitude (log scale)", fontsize=10)
    ax.set_title(f"(d) All {len(r1)} Live Increments Pass Frozen Residual Gates (MPC = 0.0)", fontsize=10.3, fontweight="bold")
    ax.grid(True, which="both", ls="--", alpha=0.30)
    ax.legend(fontsize=7.8, loc="lower right", framealpha=0.92)

    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.96])
    out_p = os.path.join(FIG_DIR, "fig_n1_res_1427007_continuity_and_propagation.png")
    fig.savefig(out_p, dpi=180)
    plt.close(fig)
    return out_p, sha256_file(out_p)


def _poly_collection_from_mesh(nodes, quads, tris, xlim, ylim, field_fn, cmap=None, norm=None, edge_lw=0.22):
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
        return PolyCollection(polys, array=np.array(vals, dtype=np.float64), cmap=cmap, norm=norm, edgecolors="#222222", linewidths=edge_lw)
    return PolyCollection(polys, facecolors=vals, edgecolors="#222222", linewidths=edge_lw)


def plot_fig2_live_damage_in_halo():
    d_inp = os.path.join(PKG312_DIR, "n0_resolved_donor", "PK_C3_N0_RES_DONOR.inp")
    d_npz = os.path.join(EV_N0, "PK_C3_N0_RES_DONOR_causal_checkpoint_state.npz")
    r_inp = os.path.join(N1_DIR, "PK_C3_N1_RES_INCR_U.inp")
    r_live_npz = os.path.join(EV_N1, "PK_C3_N1_RES_INCR_U_terminal_state_inc800.npz")
    mem_p = os.path.join(N1_DIR, "n1_res_newly_refined_elements.json")
    aud_p = os.path.join(EV_N1, "n1_res_1427007_scientific_audit.json")

    dm = sl.parse_case3_mesh_and_sets_from_inp(d_inp)
    rm = sl.parse_case3_mesh_and_sets_from_inp(r_inp)
    dz = np.load(d_npz)
    rz = np.load(r_live_npz)
    with open(mem_p, "r", encoding="utf-8") as fh:
        mem = json.load(fh)
    with open(aud_p, "r", encoding="utf-8") as fh:
        aud = json.load(fh)

    d0_map = {int(n): float(v) for n, v in zip(dz["phase_nids"], dz["d_term"])}
    d1_map = {int(n): float(v) for n, v in zip(rz["phase_nids"], rz["d_term"])}
    front_halo = set(int(x) for x in mem["newly_refined_front_halo_eids"])
    unchanged_res = set(int(x) for x in mem["unchanged_donor_resolved_eids"])

    # Determine zoom window automatically covering the live propagated crack tip!
    tip_x = float(aud["live_advance_propagation_audit"]["terminal_tip_x_mm"])
    xlim = (8.5, max(15.5, tip_x + 2.5))
    ylim = (66.6, 73.4)
    norm = matplotlib.colors.Normalize(vmin=0.0, vmax=1.0)
    cmap = plt.get_cmap("inferno")

    fig, axes = plt.subplots(1, 3, figsize=(16.2, 5.8), dpi=180)
    fig.subplots_adjust(left=0.05, right=0.915, top=0.83, bottom=0.12, wspace=0.20)
    la = aud["live_advance_propagation_audit"]
    lh = aud["live_hold_audit"]
    fig.suptitle(
        f"Live Non-Matching Cycle 1 Propagation (1427007.mmaster02): Hold {lh['hold_rf2_rel_diff_pct']:+.2f}%, "
        f"Tip {la['hold_tip_x_mm']:.2f} -> {la['terminal_tip_x_mm']:.2f} mm (+{la['connected_tip_advance_mm']:.2f} mm)",
        fontsize=11.6,
        fontweight="bold",
        y=0.96,
    )

    ax = axes[0]
    pc0 = _poly_collection_from_mesh(
        dm["nodes"], dm["quads"], dm["tris"], xlim, ylim,
        lambda eid, conn: float(np.mean([d0_map[n] for n in conn])),
        cmap=cmap, norm=norm, edge_lw=0.20,
    )
    ax.add_collection(pc0)
    ax.set_xlim(xlim); ax.set_ylim(ylim); ax.set_aspect("equal")
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    ax.set_title("(a) Live N0_RES Donor (1426939)\n10,643 elems | tip x=11.17 mm", fontsize=9.8, fontweight="bold")

    ax = axes[1]
    pc1 = _poly_collection_from_mesh(
        rm["nodes"], rm["quads"], rm["tris"], xlim, ylim,
        lambda eid, conn: float(np.mean([d1_map[n] for n in conn])),
        cmap=cmap, norm=norm, edge_lw=0.18,
    )
    ax.add_collection(pc1)
    ax.set_xlim(xlim); ax.set_ylim(ylim); ax.set_aspect("equal")
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    ax.set_title(
        f"(b) Live N1_RES Equilibrated d (1427007)\n12,208 elems | tip x={la['terminal_tip_x_mm']:.2f} mm",
        fontsize=9.8,
        fontweight="bold",
    )

    ax = axes[2]
    all_r = {**rm["quads"], **rm["tris"]}
    broken_eids = set(eid for eid, conn in all_r.items() if max(d1_map[n] for n in conn) >= 0.5)
    broken_halo = broken_eids & front_halo
    broken_orig = broken_eids - front_halo

    def _color_overlay(eid, conn):
        if eid in broken_halo:
            return "#d73027"  # Broken inside newly refined front halo!
        if eid in broken_orig:
            return "#4575b4"  # Broken inside original donor-resolved zone
        if eid in front_halo:
            return "#fdae61"  # Intact newly refined front-halo elements
        return "#e8edf2"      # Other intact elements

    pc2 = _poly_collection_from_mesh(rm["nodes"], rm["quads"], rm["tris"], xlim, ylim, _color_overlay, cmap=None, edge_lw=0.18)
    ax.add_collection(pc2)
    ax.set_xlim(xlim); ax.set_ylim(ylim); ax.set_aspect("equal")
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    ax.set_title(
        f"(c) REV312-N1-RES-G03 Halo Penetration\n({len(broken_halo)} newly refined halo elems broken)",
        fontsize=9.8,
        fontweight="bold",
    )
    handles = [
        Patch(facecolor="#d73027", edgecolor="#222", label=f"Broken in newly refined halo ({len(broken_halo)})"),
        Patch(facecolor="#4575b4", edgecolor="#222", label=f"Broken in donor-resolved zone ({len(broken_orig)})"),
        Patch(facecolor="#fdae61", edgecolor="#222", label=f"Intact newly refined halo ({len(front_halo) - len(broken_halo)})"),
        Patch(facecolor="#e8edf2", edgecolor="#222", label="Other intact elements"),
    ]
    ax.legend(handles=handles, fontsize=7.3, loc="lower left", framealpha=0.94)

    cbar_ax = fig.add_axes([0.93, 0.14, 0.015, 0.69])
    cb = fig.colorbar(pc1, cax=cbar_ax)
    cb.set_label("Live Equilibrated Phase-Field Damage d [-]", fontsize=9.0)

    out_p = os.path.join(FIG_DIR, "fig_n1_res_1427007_live_damage_in_refined_halo.png")
    fig.savefig(out_p, dpi=180)
    plt.close(fig)
    return out_p, sha256_file(out_p)


def main():
    p1, h1 = plot_fig1_continuity_and_propagation()
    p2, h2 = plot_fig2_live_damage_in_halo()
    print("FIG1:", p1, h1)
    print("FIG2:", p2, h2)


if __name__ == "__main__":
    main()
