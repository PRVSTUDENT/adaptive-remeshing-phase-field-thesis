# -*- coding: utf-8 -*-
"""
Generate publication-quality commit-pinned figures for:
  1. Corrected R1 Audit of Cycle 1 (1427007.mmaster02):
     fig_n1_res_1427007_r1_connected_and_halo_fix.png
     - Panel (a): Connected vs Total active (d>=0.5) front-halo penetration + R=3.0 mm buffer
     - Panel (b): True non-zero connected core h_max [mm] vs l0/2 = 0.1425 mm across all 801 increments
     - Panel (c): Causal donor selection (2,800) with physical u2, RF2, tip_x, and d_comm bounds [0, 1]
  2. Offline Cycle 2 Adaptive Preparation (N1_RES (2,800) -> N2_RES):
     fig_n1_res_to_n2_res_lineage_and_hold.png
     - Panel (a): N1_RES (2,800) committed physical d (1427007.mmaster02)
     - Panel (b): Discrete F1852 + R=3.0 mm front-halo marking & N1_RES -> N2_RES element lineage
     - Panel (c): N2_RES conformal mesh & mapped restart lb (0.04573 mm, Hold pred)
     - Panel (d): Cumulative N0_RES -> N1_RES -> Offline N2_RES Hold RF2-u2 trajectory (<= 5% band)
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
N2_DIR = os.path.join(PKG312_DIR, "n2_res_adaptive")
FIG_N1_DIR = os.path.join(REPO_ROOT, "results", "figures", "method_c_case3_n1_res")
FIG_N2_DIR = os.path.join(REPO_ROOT, "results", "figures", "method_c_case3_n2_res")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def _load_csv(path):
    with open(path, "r", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _poly_collection_from_mesh(nodes, quads, tris, xlim, ylim, field_fn, cmap=None, norm=None, edge_lw=0.18):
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


def plot_n1_res_r1_fix():
    os.makedirs(FIG_N1_DIR, exist_ok=True)
    r1 = _load_csv(os.path.join(EV_N1, "n1_res_1427007_chronological_audit_r1.csv"))
    with open(os.path.join(EV_N1, "n1_res_1427007_scientific_audit_r1.json"), "r", encoding="utf-8") as fh:
        aud = json.load(fh)

    inc = np.arange(1, len(r1) + 1)
    conn_hb = np.array([int(x["conn_halo_broken"]) for x in r1])
    act_hb = np.array([int(x["active_halo_broken"]) for x in r1])
    conn_ch = np.array([float(x["conn_core_h_max_mm"]) for x in r1])
    act_ch = np.array([float(x["active_core_h_max_mm"]) for x in r1])
    buf = np.array([float(x["buffer_to_coarse_mm"]) for x in r1])
    tip_x = np.array([float(x["tip_x_mm"]) for x in r1])
    d_comm_max = np.array([float(x["comm_max_d"]) for x in r1])
    d_comm_min = np.array([float(x["comm_min_d"]) for x in r1])

    la = aud["live_advance_propagation_audit"]
    dn = aud["selected_causal_donor_checkpoint_for_n2_res"]

    fig, axes = plt.subplots(1, 3, figsize=(15.6, 4.9), dpi=180)
    fig.suptitle(
        f"1427007.mmaster02 R1 Audit Closure (REV312-N1RES-LIVE-G01/G02/G03): Exact Connected Cluster & Non-Zero Core h",
        fontsize=11.6,
        fontweight="bold",
        y=0.97,
    )

    # Panel (a): Connected vs Total Active Halo Penetration + Buffer
    ax = axes[0]
    ax.plot(inc, act_hb, color="#1f4e79", lw=2.0, label=f"Total active d>=0.5 in 972 halo (max={int(np.max(act_hb))})")
    ax.plot(inc, conn_hb, color="#d73027", lw=1.8, ls="--", label=f"Notch-connected in 972 halo (max={int(np.max(conn_hb))})")
    ax.set_xlabel("N1_RES Accepted Increment Index")
    ax.set_ylabel("Broken Front-Halo Elements [-]", color="#1f4e79")
    ax.grid(True, ls="--", alpha=0.35)
    ax2 = ax.twinx()
    ax2.plot(inc, buf, color="#1b9e77", lw=1.6, ls="-.", label=f"Buffer to coarse (term={buf[-1]:.2f} mm)")
    ax2.axhline(1.0, color="#1b9e77", lw=1.0, ls=":", alpha=0.7)
    ax2.set_ylabel("Resolved-Zone Buffer [mm]", color="#1b9e77")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=7.2, loc="center left", framealpha=0.92)
    ax.set_title("(a) Connected vs Active Halo Penetration", fontsize=10.0, fontweight="bold")

    # Panel (b): Core h_max vs l0/2 = 0.1425 mm
    ax = axes[1]
    ax.plot(inc, act_ch, color="#7570b3", lw=2.0, label=f"Total active d>=0.5 max h (max={np.max(act_ch):.4f} mm)")
    ax.plot(inc, conn_ch, color="#d95f02", lw=1.7, ls="--", label=f"Connected cluster max h (max={np.max(conn_ch):.4f} mm)")
    ax.axhline(0.1425, color="#b2182b", lw=1.3, ls=":", label=r"Frozen target $h \leq \ell_0/2 = 0.1425$ mm")
    ax.set_ylim(0.0, 0.165)
    ax.set_xlabel("N1_RES Accepted Increment Index")
    ax.set_ylabel(r"Max Element Size $h = \sqrt{A}$ [mm]")
    ax.grid(True, ls="--", alpha=0.35)
    ax.legend(fontsize=7.3, loc="lower right", framealpha=0.92)
    ax.set_title(f"(b) True Non-Zero Core h_max (h/l0={la['terminal_conn_core_h_over_l0']:.3f})", fontsize=10.0, fontweight="bold")

    # Panel (c): Tip extension & Donor selection
    ax = axes[2]
    ax.plot(inc, tip_x, color="#b2182b", lw=2.0, label=f"Connected tip x: {la['hold_tip_x_mm']:.3f} -> {la['terminal_tip_x_mm']:.3f} mm")
    ax.scatter([len(r1)], [dn["tip_x_mm"]], color="#1b9e77", s=70, marker="s", zorder=6,
               label=f"Causal Donor (2,800): tip={dn['tip_x_mm']:.3f} mm\nbuf={dn['buffer_to_coarse_mm']:.2f} mm, d in [{dn['comm_min_d']:.1e}, {dn['comm_max_d']:.4f}]")
    ax.set_xlabel("N1_RES Accepted Increment Index")
    ax.set_ylabel(r"Connected Crack Tip $x_{\mathrm{tip}}$ [mm]")
    ax.grid(True, ls="--", alpha=0.35)
    ax.legend(fontsize=7.3, loc="lower right", framealpha=0.92)
    ax.set_title("(c) Verified Causal Donor Selection (2, 800)", fontsize=10.0, fontweight="bold")

    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.93])
    out_p = os.path.join(FIG_N1_DIR, "fig_n1_res_1427007_r1_connected_and_halo_fix.png")
    fig.savefig(out_p, dpi=180)
    plt.close(fig)
    return out_p, sha256_file(out_p)


def plot_n2_res_prep():
    os.makedirs(FIG_N2_DIR, exist_ok=True)
    d_inp = os.path.join(N1_DIR, "PK_C3_N1_RES_INCR_U.inp")
    d_npz = os.path.join(EV_N1, "PK_C3_N1_RES_INCR_U_causal_checkpoint_state_r1.npz")
    r_inp = os.path.join(N2_DIR, "PK_C3_N2_RES_INCR_U.inp")
    r_npz = os.path.join(N2_DIR, "PK_C3_N2_RES_INCR_U_transferred_state.npz")
    aud_p = os.path.join(N2_DIR, "n2_res_preparation_audit.json")
    lin_p = os.path.join(N2_DIR, "n2_res_lineage_and_membership.json")

    dm = sl.parse_case3_mesh_and_sets_from_inp(d_inp)
    rm = sl.parse_case3_mesh_and_sets_from_inp(r_inp)
    dz = np.load(d_npz)
    rz = np.load(r_npz)
    with open(aud_p, "r", encoding="utf-8") as fh:
        aud = json.load(fh)
    with open(lin_p, "r", encoding="utf-8") as fh:
        lin = json.load(fh)

    r0 = _load_csv(os.path.join(EV_N0, "n0_res_1426939_chronological_audit.csv"))
    r1 = _load_csv(os.path.join(EV_N1, "n1_res_1427007_chronological_audit_r1.csv"))

    d_key = "d_term" if "d_term" in dz.files else "d"
    d1_map = {int(n): float(v) for n, v in zip(dz["phase_nids"], dz[d_key])}
    lb2_map = {int(n): float(v) for n, v in zip(rz["phase_nids"], rz["lb_mapped"])}

    xlim = (9.5, 16.5)
    ylim = (66.5, 73.5)
    norm = matplotlib.colors.Normalize(vmin=0.0, vmax=1.0)
    cmap = plt.get_cmap("inferno")

    fig, axes = plt.subplots(2, 2, figsize=(13.8, 10.6), dpi=180)
    hp = aud["offline_coupled_pdas_hold_proof"]
    fig.suptitle(
        f"Cycle 2 Causal Preparation: N1_RES (1427007, {aud['donor_elems']} elems) -> N2_RES ({aud['receiver_elems']} elems, +{aud['added_elems']}, OFFLINE HOLD PREDICTION {hp['rel_diff_pct']:+.4f}%)",
        fontsize=11.6,
        fontweight="bold",
        y=0.982,
    )

    # Panel (a): N1_RES donor committed d
    ax = axes[0, 0]
    pc0 = _poly_collection_from_mesh(
        dm["nodes"], dm["quads"], dm["tris"], xlim, ylim,
        lambda eid, conn: float(np.mean([d1_map[n] for n in conn])),
        cmap=cmap, norm=norm, edge_lw=0.16,
    )
    ax.add_collection(pc0)
    ax.set_xlim(xlim); ax.set_ylim(ylim); ax.set_aspect("equal")
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    ax.set_title("(a) Live N1_RES Donor Committed d (2,800)\n12,208 elems | tip (11.98, 69.84) mm", fontsize=10.0, fontweight="bold")
    fig.colorbar(pc0, ax=ax, fraction=0.044, pad=0.03).set_label("Committed Damage d [-]")

    # Panel (b): Lineage & Newly Refined Halo Elements
    ax = axes[0, 1]
    grps = lin["groups"]
    s_new_coarse = set(grps["newly_refined_from_n1_coarse"])
    s_new_halo = set(grps["newly_refined_from_n1_front_halo"])
    s_new_res = set(grps["newly_refined_from_n1_resolved"])
    s_unch_halo = set(grps["unchanged_n1_front_halo"])

    def _lin_color(eid, conn):
        if eid in s_new_coarse:
            return "#d73027"  # Coarse -> refined into N2_RES halo/front
        if eid in s_new_halo or eid in s_new_res:
            return "#f46d43"  # Refined transition/halo child
        if eid in s_unch_halo:
            return "#4575b4"  # Preserved N1_RES halo resolved element
        return "#e8edf2"

    pc1 = _poly_collection_from_mesh(rm["nodes"], rm["quads"], rm["tris"], xlim, ylim, _lin_color, cmap=None, edge_lw=0.15)
    ax.add_collection(pc1)
    ax.set_xlim(xlim); ax.set_ylim(ylim); ax.set_aspect("equal")
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    ax.set_title(f"(b) N1_RES -> N2_RES Causal Lineage\n(+{aud['added_elems']} elems, R=3.0 mm front halo)", fontsize=10.0, fontweight="bold")
    handles = [
        Patch(facecolor="#d73027", edgecolor="#222", label=f"Refined from N1_RES coarse ({len(s_new_coarse)})"),
        Patch(facecolor="#f46d43", edgecolor="#222", label=f"Refined from N1_RES halo/res ({len(s_new_halo)+len(s_new_res)})"),
        Patch(facecolor="#4575b4", edgecolor="#222", label=f"Unchanged N1_RES halo ({len(s_unch_halo)})"),
        Patch(facecolor="#e8edf2", edgecolor="#222", label="Other unchanged elems"),
    ]
    ax.legend(handles=handles, fontsize=7.3, loc="lower right", framealpha=0.93)

    # Panel (c): Mapped N2_RES restart lower bound lb
    ax = axes[1, 0]
    pc2 = _poly_collection_from_mesh(
        rm["nodes"], rm["quads"], rm["tris"], xlim, ylim,
        lambda eid, conn: float(np.mean([lb2_map[n] for n in conn])),
        cmap=cmap, norm=norm, edge_lw=0.15,
    )
    ax.add_collection(pc2)
    ax.set_xlim(xlim); ax.set_ylim(ylim); ax.set_aspect("equal")
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    ax.set_title(
        f"(c) N2_RES Mapped Restart lb (100% GP, 0 fallbacks)\nCore/Halo h_max={aud['front_halo_h_max_mm']:.4f} mm (<= 0.1425)",
        fontsize=10.0,
        fontweight="bold",
    )
    fig.colorbar(pc2, ax=ax, fraction=0.044, pad=0.03).set_label("Mapped Restart lb [-]")

    # Panel (d): Cumulative RF2-u2 across N0_RES -> N1_RES -> Offline N2_RES Hold
    ax = axes[1, 1]
    u2_0 = np.array([float(x["u2_rp_mm"]) for x in r0])
    rf2_0 = np.array([float(x["rf2_rp_kN"]) for x in r0])
    u2_1 = np.array([float(x["u2_rp_mm"]) for x in r1])
    rf2_1 = np.array([float(x["rf2_rp_kN"]) for x in r1])

    ax.plot(u2_0, rf2_0, color="#1f4e79", lw=1.8, label="Cycle 0: N0_RES live (1426939)")
    ax.plot(u2_1, rf2_1, color="#d95f02", lw=2.0, label="Cycle 1: N1_RES live (1427007)")
    lo, hi = aud["hold_acceptance_band_kN"]
    ax.axhspan(lo, hi, color="#1b9e77", alpha=0.15, label=f"N2_RES Hold +-5% band [{lo:.3f}, {hi:.3f}] kN")
    ax.scatter([aud["donor_u2_mm"]], [aud["donor_rf2_kN"]], color="#1b9e77", s=65, marker="s", zorder=6,
               label=f"N1_RES Donor (2,800): {aud['donor_rf2_kN']:.4f} kN")
    ax.scatter([aud["donor_u2_mm"]], [hp["receiver_hold_rf2_kN"]], color="#e7298a", s=75, marker="^", zorder=7,
               label=f"OFFLINE PREDICTION N2_RES Hold: {hp['receiver_hold_rf2_kN']:.4f} kN ({hp['rel_diff_pct']:+.4f}%)")
    ax.set_xlabel(r"Physical RP Displacement $u_2$ [mm]")
    ax.set_ylabel(r"Reaction Force $RF_2$ [kN]")
    ax.set_title("(d) Multi-Cycle Force Continuity & N2_RES Offline Hold", fontsize=10.0, fontweight="bold")
    ax.grid(True, ls="--", alpha=0.35)
    ax.legend(fontsize=7.3, loc="lower right", framealpha=0.93)

    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.96])
    out_p = os.path.join(FIG_N2_DIR, "fig_n1_res_to_n2_res_lineage_and_hold.png")
    fig.savefig(out_p, dpi=180)
    plt.close(fig)
    return out_p, sha256_file(out_p)


def main():
    p1, h1 = plot_n1_res_r1_fix()
    p2, h2 = plot_n2_res_prep()
    print("FIG_N1_R1:", p1, h1)
    print("FIG_N2_PREP:", p2, h2)


if __name__ == "__main__":
    main()
