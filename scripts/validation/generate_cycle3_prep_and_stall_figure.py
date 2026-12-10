# -*- coding: utf-8 -*-
"""Generate state-specific publication figure for 1427313 QA/Inc-213 diagnosis & N3_RES blocked Cycle 3 candidate."""

from __future__ import division, print_function

import hashlib
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

PKG312_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc")
PKG312_SRC = os.path.join(PKG312_DIR, "src")
if PKG312_SRC not in sys.path:
    sys.path.insert(0, PKG312_SRC)

import state_transfer_and_deck as std  # noqa: E402
from scripts.validation import generate_1427139_forensics_and_figure as g139  # noqa: E402
from scripts.validation import analyze_1427313_r3_solve as a313  # noqa: E402

EV313 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427313_n2_res_r3_solve")
EV145 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427145_n1_ctrl_solve_pass")
R3_INP = os.path.join(PKG312_DIR, "n2_res_r3_adaptive", "PK_C3_N2_RES_R3_INCR_U.inp")
N1_CTRL_INP = os.path.join(PKG312_DIR, "n1_res_ctrl_same_mesh", "PK_C3_N1_CTRL_INCR_U.inp")
N3_DIR = os.path.join(PKG312_DIR, "n3_res_adaptive")
N3_INP = os.path.join(N3_DIR, "PK_C3_N3_RES_INCR_U.inp")
N3_EQ_NPZ = os.path.join(N3_DIR, "PK_C3_N3_RES_damped_equilibrium_state.npz")
N3_AUDIT = os.path.join(N3_DIR, "n3_res_preparation_audit.json")
DONOR_NPZ = os.path.join(EV313, "PK_C3_N2_RES_R3_donor_inc212_state.npz")
QA_AUDIT = os.path.join(EV313, "n2_res_r3_1427313_complete_qa_and_donor212_audit.json")
FIG_OUT = os.path.join(
    REPO_ROOT,
    "results",
    "figures",
    "method_c_case3_n3_res",
    "fig_n2_res_to_n3_res_causal_prep_and_diag.png",
)


def main():
    os.makedirs(os.path.dirname(FIG_OUT), exist_ok=True)
    with open(QA_AUDIT, "r", encoding="utf-8") as fh:
        qa = json.load(fh)
    with open(N3_AUDIT, "r", encoding="utf-8") as fh:
        n3a = json.load(fh)

    m_r3 = std.sl.parse_case3_mesh_and_sets_from_inp(R3_INP)
    zd = np.load(DONOR_NPZ)
    d212 = {int(n): float(v) for n, v in zip(zd["phase_nids"], zd["d_comm"])}

    m_n3 = std.sl.parse_case3_mesh_and_sets_from_inp(N3_INP)
    zn3 = np.load(N3_EQ_NPZ)
    d_n3_eq = {int(n): float(v) for n, v in zip(zn3["phase_nids"], zn3["d_eq"])}
    d_n3_lb = {int(n): float(v) for n, v in zip(zn3["phase_nids"], zn3["lb_mapped_donor"])}

    fig, axes = plt.subplots(2, 2, figsize=(15.5, 11.2), dpi=220)
    xlim, ylim = (8.5, 22.0), (65.0, 75.0)
    norm = plt.Normalize(vmin=0.0, vmax=1.0)

    # Panel (a): 1427313 Donor Inc 212 + Node 1001610 wake stall diagnostic + 60 halo elems
    ax0 = axes[0, 0]
    pc0 = g139._poly_collection_from_mesh(
        m_r3["nodes"], m_r3["quads"], m_r3["tris"], xlim, ylim,
        lambda e, c: sum(d212[n] for n in c) / len(c),
        cmap="viridis", norm=norm, edge_lw=0.14,
    )
    ax0.add_collection(pc0)
    halo60_pts = [r["centroid_mm"] for r in qa["causal_halo_60_activated_elements"]]
    ax0.scatter(
        [p[0] for p in halo60_pts], [p[1] for p in halo60_pts],
        s=14, facecolors="none", edgecolors="cyan", linewidths=0.85,
        label="60 activated Cycle-2 halo elems",
    )
    tx, ty = qa["inc_213_stall_diagnostic"]["coordinates_mm"]
    ax0.plot(tx, ty, "ro", ms=6.5, mec="white", mew=0.9, label="Stall node 1001610 (wake, d=lb=0.965)")
    ax0.plot(15.381025, 70.0, "w*", ms=9, mec="k", mew=0.6, label="Inc 212 SDV1 tip (15.381 mm)")
    ax0.set_xlim(*xlim); ax0.set_ylim(*ylim); ax0.set_aspect("equal")
    ax0.set_xlabel("x [mm]"); ax0.set_ylabel("y [mm]")
    ax0.set_title(
        "(a) Donor 1427313 Step 2 Inc 212 (12,873 elems, SDV1 $D_{avg}$)\n"
        "$u_2=0.051696$ mm, $RF_2=3.2816$ kN, Inc 213 stall in crack wake",
        fontsize=10,
    )
    ax0.legend(loc="lower right", fontsize=7.5, framealpha=0.9)

    # Panel (b): N3_RES coupled Hold equilibrium state showing +3.08 mm relaxation blocker
    ax1 = axes[0, 1]
    pc1 = g139._poly_collection_from_mesh(
        m_n3["nodes"], m_n3["quads"], m_n3["tris"], xlim, ylim,
        lambda e, c: sum(d_n3_eq[n] for n in c) / len(c),
        cmap="viridis", norm=norm, edge_lw=0.12,
    )
    ax1.add_collection(pc1)
    tip_lb = n3a["receiver_connected_front_0p5"]["lb_mapped_nodal_tip_x_mm"]
    tip_eq = n3a["receiver_connected_front_0p5"]["nodal_corner_tip_x_mm"]
    ax1.axvline(tip_lb, color="white", ls="--", lw=1.1, label=f"Mapped donor nodal tip ({tip_lb:.2f} mm)")
    ax1.axvline(tip_eq, color="red", ls="-.", lw=1.2, label=f"Coupled Hold eq tip ({tip_eq:.2f} mm)")
    ax1.set_xlim(*xlim); ax1.set_ylim(*ylim); ax1.set_aspect("equal")
    ax1.set_xlabel("x [mm]"); ax1.set_ylabel("y [mm]")
    rf_pct = n3a["serialized_roundtrip_and_7res_verification"]["hold_rf2_diff_vs_donor_pct"]
    ax1.set_title(
        f"(b) Candidate N3_RES (16,010 elems): Coupled Fixed-$u_2$ Hold Eq\n"
        f"$RF_2={n3a['serialized_roundtrip_and_7res_verification']['hold_rf2_kN']:.4f}$ kN ({rf_pct:+.2f}%, outside $\\pm 5\\%$ band)",
        fontsize=10,
    )
    ax1.legend(loc="lower right", fontsize=7.5, framealpha=0.9)

    # Panel (c): QA06 h/l0 distributions across newly damaged elements & causal halos
    ax2 = axes[1, 0]
    kf_r3 = np.load(os.path.join(EV313, "n2_res_r3_1427313_key_frames.npz"))
    kf_ctrl = np.load(os.path.join(EV145, "n1_ctrl_1427145_key_frames.npz"))
    m_ctrl = std.sl.parse_case3_mesh_and_sets_from_inp(N1_CTRL_INP)
    elems_r3 = {**m_r3["quads"], **m_r3["tris"]}
    elems_ctrl = {**m_ctrl["quads"], **m_ctrl["tris"]}
    h_r3 = {e: a313.elem_sqrt_area(m_r3["nodes"], c) / 0.285 for e, c in elems_r3.items()}
    h_ctrl = {e: a313.elem_sqrt_area(m_ctrl["nodes"], c) / 0.285 for e, c in elems_ctrl.items()}
    r3_h = {int(e): float(v) for e, v in zip(kf_r3["elem_labels"], kf_r3["Step_1_Hold_inc_1__sdv1_dmax"])}
    r3_f = {int(e): float(v) for e, v in zip(kf_r3["elem_labels"], kf_r3["Step_2_Advance_inc_212__sdv1_dmax"])}
    c_h = {int(e): float(v) for e, v in zip(kf_ctrl["elem_labels"], kf_ctrl["Step_1_Hold_inc_1__sdv1_dmax"])}
    c_m = {int(e): float(v) for e, v in zip(kf_ctrl["elem_labels"], kf_ctrl["Step_2_Advance_inc_233__sdv1_dmax"])}
    r3_new_e = set(a313.connected_elem_front_set(m_r3["nodes"], m_r3["quads"], m_r3["tris"], r3_f, 0.5)["connected_elements"]) - set(a313.connected_elem_front_set(m_r3["nodes"], m_r3["quads"], m_r3["tris"], r3_h, 0.5)["connected_elements"])
    c_new_e = set(a313.connected_elem_front_set(m_ctrl["nodes"], m_ctrl["quads"], m_ctrl["tris"], c_m, 0.5)["connected_elements"]) - set(a313.connected_elem_front_set(m_ctrl["nodes"], m_ctrl["quads"], m_ctrl["tris"], c_h, 0.5)["connected_elements"])
    v_r3_new = sorted(h_r3[e] for e in r3_new_e)
    v_halo60 = sorted(r["h_over_l0"] for r in qa["causal_halo_60_activated_elements"])
    v_ctrl_new = sorted(h_ctrl[e] for e in c_new_e)

    def _ecdf(arr):
        return arr, np.linspace(0.0, 100.0, len(arr))

    ax2.plot(*_ecdf(v_halo60), "c-", lw=2.0, label="R3 60 halo elems (0% > 0.5, max 0.41)")
    ax2.plot(*_ecdf(v_r3_new), "b-", lw=1.8, label="R3 all 246 newly damaged (1.6% > 0.5, max 0.84)")
    ax2.plot(*_ecdf(v_ctrl_new), "r--", lw=1.8, label="N1_CTRL 241 newly damaged (11.2% > 0.5, max 4.02)")
    ax2.axvline(0.5, color="k", ls=":", lw=1.2, label="Target criterion $h/l_0 = 0.5$")
    ax2.set_xlim(0.0, 1.5); ax2.set_ylim(0.0, 103.0)
    ax2.grid(True, alpha=0.3)
    ax2.set_xlabel("Local mesh resolution $h / l_0$ [-]")
    ax2.set_ylabel("Cumulative fraction of newly damaged elems [%]")
    ax2.set_title("(c) QA06 Active Crack-Zone Mesh Resolution ($h/l_0$, $l_0=0.285$ mm)", fontsize=10)
    ax2.legend(loc="lower right", fontsize=8)

    # Panel (d): Cycle 3 Force-Continuity Sensitivity & Gate Blocker
    ax3 = axes[1, 1]
    labels = ["Donor 212\n(12,873)", "N3_RES ml=4\nFrozen-$d$", "N3_RES ml=1\nCoupled Eq", "N3_RES ml=2\nCoupled Eq", "N3_RES ml=4\nCoupled Eq"]
    sens = n3a["refinement_depth_sensitivity_same_donor_212"]
    vals_pct = [0.0, sens["ml4_16010"]["frozen_d_pct"], sens["ml1_13721"]["coupled_pct"], sens["ml2_14805"]["coupled_pct"], sens["ml4_16010"]["coupled_pct"]]
    tips = [15.6080, 15.6080, sens["ml1_13721"]["tip_eq_nodal_mm"], sens["ml2_14805"]["tip_eq_nodal_mm"], sens["ml4_16010"]["tip_eq_nodal_mm"]]
    colors = ["#4477aa", "#228833", "#ee6677", "#cc3311", "#aa1122"]
    x_pos = np.arange(len(labels))
    bars = ax3.bar(x_pos, vals_pct, color=colors, edgecolor="k", linewidth=0.7)
    ax3.axhspan(-5.0, 5.0, color="#228833", alpha=0.12, label="Frozen Hold acceptance band ($\\pm 5.0\\%$)")
    ax3.axhline(-5.0, color="#228833", ls="--", lw=1.1)
    ax3.axhline(0.0, color="k", lw=0.8)
    for idx_b, (b, vp, tp) in enumerate(zip(bars, vals_pct, tips)):
        y_txt = vp - 1.15 if vp < 0 else vp + 0.45
        va_txt = "top" if vp < 0 else "bottom"
        ax3.text(b.get_x() + b.get_width() / 2.0, y_txt, f"{vp:+.2f}%\n(tip {tp:.2f} mm)", ha="center", va=va_txt, fontsize=7.8)
    ax3.set_xticks(x_pos); ax3.set_xticklabels(labels, fontsize=8.2)
    ax3.set_ylim(-18.5, 6.2)
    ax3.grid(True, axis="y", alpha=0.3)
    ax3.set_ylabel(r"Fixed-$u_2$ Hold $\Delta RF_2$ vs Donor 212 [%]")
    ax3.set_title("(d) Cycle 3 Fixed-$u_2$ Continuity Gate: Elastic Pass vs Coupled Snap-Through", fontsize=10)
    ax3.legend(loc="upper right", fontsize=8)

    fig.suptitle(
        "Case 3 Cycle 2->3 Audits (QA06/QA07/Donor 212/Inc 213 Stall) & Blocked N3_RES Candidate Gate",
        fontsize=12, fontweight="bold",
    )
    fig.subplots_adjust(left=0.055, right=0.915, top=0.90, bottom=0.07, wspace=0.19, hspace=0.28)
    cax = fig.add_axes([0.928, 0.56, 0.014, 0.33])
    cbar = fig.colorbar(pc1, cax=cax)
    cbar.set_label("Element-average phase field $D_{avg}$", fontsize=9)
    fig.savefig(FIG_OUT, dpi=220)
    plt.close(fig)

    h = hashlib.sha256(open(FIG_OUT, "rb").read()).hexdigest().upper()
    print("FIG_OK", FIG_OUT, h)


if __name__ == "__main__":
    main()
