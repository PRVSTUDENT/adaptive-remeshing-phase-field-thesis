"""Generate clean, unobstructed figures for the 2 December 2026 Supervisor Meeting Report (v7).

Scope: ONLY the four Mode-I benchmark cases (Case 1, Case 2, Case 3, Case 5) plus Method C theory
and the final 1-CPU HPC computational cost comparison.
"""
import os
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
from matplotlib.collections import PolyCollection
import numpy as np

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 11,
    "axes.labelsize": 12,
    "axes.titlesize": 13,
    "xtick.labelsize": 10.5,
    "ytick.labelsize": 10.5,
    "legend.fontsize": 9.8,
    "figure.titlesize": 15,
    "lines.linewidth": 2.0,
    "grid.alpha": 0.35,
})

FIG_DIR = "docs/meetings/2026-12-02/figures"
os.makedirs(FIG_DIR, exist_ok=True)


def parse_dat_rf_u(dat_path):
    """Extract (|u|, |rf|) points from an Abaqus .dat file, always starting at (0.0, 0.0)."""
    pts = [(0.0, 0.0)]
    if not os.path.exists(dat_path):
        return pts
    with open(dat_path, "r", errors="ignore") as f:
        content = f.read()
    sections = content.split("THE FOLLOWING TABLE IS PRINTED FOR NODES")
    for sec in sections[1:]:
        lines = sec.split("\n")
        for line in lines[1:]:
            parts = line.strip().split()
            if len(parts) >= 3 and parts[0].isdigit():
                try:
                    u_val = float(parts[1])
                    rf_val = float(parts[2])
                    pts.append((abs(u_val), abs(rf_val)))
                    break
                except ValueError:
                    pass
    return pts


# ==============================================================================
# FIGURE 1: METHOD C THEORY & INCREMENTAL LOOP (V7)
# ==============================================================================
def make_fig01_theory_v7():
    fig = plt.figure(figsize=(15, 8.5), dpi=200, facecolor="white")

    # Left: Flowchart of 6-Step Loop
    ax1 = fig.add_axes([0.03, 0.05, 0.48, 0.89])
    ax1.set_xlim(0, 10.4)
    ax1.set_ylim(0.3, 11.7)
    ax1.axis("off")
    ax1.set_title("Method C Six-Step Incremental Loop", fontsize=14.5, weight="bold", pad=10)

    boxes = [
        (1, 10.4, "1. SOLVE (Abaqus/Standard FE Solver)\nAdvance displacement u or arc-length step with frozen UEL CE8D5EDC.", "#e3f2fd", "#1565c0"),
        (2, 8.6, "2. EXTRACT (Python Controller)\nQuery ODB for nodal displacements u, phase-field damage d, and Gauss H.", "#e8f5e9", "#2e7d32"),
        (3, 6.8, "3. DECIDE (Adaptive Criteria)\nTrack crack tip, check d_max, and detect if crack front\napproaches corridor margin.", "#fff3e0", "#e65100"),
        (4, 5.0, "4. REMESH (Polygon Narrow Band)\nGenerate conforming mesh with h_ref < l_0/2 in active band; coarse h_bg elsewhere.", "#f3e5f5", "#7b1fa2"),
        (5, 3.2, "5. STATE TRANSFER (Interpolation, NOT Replication)\nMap nodal u, d via bilinear / spatial interpolation; map Gauss-point history H.", "#fce4ec", "#c2185b"),
        (6, 1.4, "6. RE-EQUILIBRATE & ADVANCE\nStep 1 hold at donor load with +/-5% force continuity gate, then advance load.", "#e0f7fa", "#00838f"),
    ]

    for step, y, text, fc, ec in boxes:
        bbox = dict(boxstyle="round,pad=0.42", facecolor=fc, edgecolor=ec, lw=1.8)
        ax1.text(4.35, y, text, ha="center", va="center", fontsize=10.2, bbox=bbox, linespacing=1.24)
        if step < 6:
            ax1.annotate("", xy=(4.35, y - 0.75), xytext=(4.35, y - 0.38),
                         arrowprops=dict(arrowstyle="-|>", lw=2.0, color="#37474f"))

    # Return loop arrow with clean clearance
    ax1.annotate("", xy=(9.3, 10.4), xytext=(9.3, 1.4),
                 arrowprops=dict(arrowstyle="-", lw=1.8, color="#00838f", linestyle="--"))
    ax1.annotate("", xy=(8.15, 10.4), xytext=(9.3, 10.4),
                 arrowprops=dict(arrowstyle="-|>", lw=1.8, color="#00838f", linestyle="--"))
    ax1.plot([8.15, 9.3], [1.4, 1.4], color="#00838f", lw=1.8, linestyle="--")
    ax1.text(9.75, 5.9, "Next Cycle\n(k -> k+1)", color="#00838f", fontsize=11, weight="bold", rotation=270, va="center")

    # Right Top: Damage-Driven Narrow Band (zero crossing arrows/boxes)
    ax2 = fig.add_axes([0.54, 0.49, 0.43, 0.44])
    ax2.set_xlim(-0.08, 1.08)
    ax2.set_ylim(-0.08, 1.28)
    ax2.set_aspect("equal")
    ax2.axis("off")
    ax2.set_title("Damage-Driven Narrow-Band Sizing (h_ref < l_0/2)", fontsize=13.5, weight="bold", pad=8)

    # Domain background grid
    ax2.add_patch(Rectangle((0, 0), 1.0, 1.0, facecolor="#f8f9fa", edgecolor="#263238", lw=2.0))
    for x in np.linspace(0, 1, 11):
        ax2.plot([x, x], [0, 1], color="#cfd8dc", lw=0.8)
    for y in np.linspace(0, 1, 11):
        ax2.plot([0, 1], [y, y], color="#cfd8dc", lw=0.8)

    # Narrow band polygon
    band = Polygon([(0, 0.45), (0.7, 0.45), (0.7, 0.55), (0, 0.55)], closed=True,
                   facecolor="#ffe0b2", edgecolor="#fb8c00", lw=2.0, alpha=0.85)
    ax2.add_patch(band)
    for x in np.linspace(0, 0.7, 36):
        ax2.plot([x, x], [0.45, 0.55], color="#ff9800", lw=0.7)
    for y in np.linspace(0.45, 0.55, 8):
        ax2.plot([0, 0.7], [y, y], color="#ff9800", lw=0.7)

    # Crack seam and tip
    ax2.plot([0, 0.5], [0.5, 0.5], color="#d32f2f", lw=3.5)
    ax2.plot(0.5, 0.5, marker="o", color="#d32f2f", markersize=6)

    # Tip annotation above-right of tip
    ax2.annotate("Tip x_k", xy=(0.5, 0.5), xytext=(0.56, 0.68),
                 fontsize=10.2, weight="bold", color="#d32f2f",
                 bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#d32f2f", lw=1.2),
                 arrowprops=dict(arrowstyle="->", lw=1.3, color="#d32f2f"))

    # Narrow band label BELOW the band (zero arrow crossing!)
    ax2.annotate("Narrow Band: w = +/- 3.33 l_0\nh_ref = 0.0035 mm < l_0/2", xy=(0.30, 0.45), xytext=(0.05, 0.14),
                 fontsize=10.0, weight="bold", color="#e65100",
                 bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#fb8c00", lw=1.2),
                 arrowprops=dict(arrowstyle="->", lw=1.5, color="#e65100"))

    # Coarse background label in upper-right headroom (zero overlap!)
    ax2.annotate("Coarse Background\nh_bg = 0.025 mm", xy=(0.82, 0.90), xytext=(0.48, 1.12),
                 fontsize=10.0, color="#37474f", weight="bold",
                 bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#37474f", lw=1.0),
                 arrowprops=dict(arrowstyle="->", lw=1.2, color="#37474f"))

    # Right Bottom: History Transfer Principles
    ax3 = fig.add_axes([0.54, 0.05, 0.43, 0.39])
    ax3.set_xlim(0, 10)
    ax3.set_ylim(0, 6)
    ax3.axis("off")
    ax3.set_title("Nodal & Gauss-Point History Transfer", fontsize=13.5, weight="bold")

    info_box = (
        "• Field Storage in UEL:\n"
        "   - Nodal displacements u (DOF 1, 2) & damage d (DOF 8 / SDV1)\n"
        "   - Gauss-point history variable H (SDV2): strain energy history driving damage\n\n"
        "• Transfer Mechanism (Interpolation, NOT Replication):\n"
        "   - Receiver node coordinates interpolated directly from donor mesh\n"
        "   - Bilinear quad interpolation (Case 3) and spatial mapping on general meshes\n"
        "   - History H mapped directly between integration points enforcing H_new >= H_old\n\n"
        "• Verification Gates at Every Adaptive Step:\n"
        "   - Step 1 hold re-equilibration force continuity: |Delta RF2| <= 5.0%\n"
        "   - Non-healing damage irreversibility: d_max^(k) >= d_max^(k-1) - 1e-4\n"
        "• External Orchestrator Necessity:\n"
        "   - Abaqus has no native phase-field model and no state transfer for UELs"
    )
    ax3.text(0.1, 5.75, info_box, va="top", fontsize=9.6, linespacing=1.26,
             bbox=dict(boxstyle="round,pad=0.45", facecolor="#f5f5f5", edgecolor="#9e9e9e", lw=1.4))

    out_file = os.path.join(FIG_DIR, "fig01_method_c_loop_and_theory_v7.png")
    fig.savefig(out_file, dpi=200, facecolor="white")
    plt.close(fig)
    print("Saved:", out_file)


# ==============================================================================
# FIGURE 2: CASE 3 DETAILED WALKTHROUGH (V7: RF LOAD-DISPLACEMENT + SUMMARY)
# ==============================================================================
def make_fig02_case3_v7():
    c3_sum_path = "models/pandey_kumar_mode1/290_method_c_case3/local_windows_full_run/METHOD_C_CASE3_LOCAL_FULL_RUN_COMPLETED_SUMMARY.json"
    coarse_dat = "models/pandey_kumar_mode1/290_method_c_case3/local_windows_full_run/PK_METHOD_C_CASE3_COARSE_JOB1.dat"

    data = json.load(open(c3_sum_path))
    cycles = data[:54]  # 0 to 53 retained evaluation cycles

    ramp_pts = parse_dat_rf_u(coarse_dat)
    ramp_u = [pt[0] for pt in ramp_pts]
    ramp_rf = [pt[1] for pt in ramp_pts]

    u2_cycles = [c["actual_terminal_u2"] for c in cycles]
    rf2_cycles = [c["terminal_rf2_kN"] for c in cycles]

    u_comb = [u for u, rf in zip(ramp_u, ramp_rf) if u < u2_cycles[0]] + u2_cycles
    rf_comb = [rf for u, rf in zip(ramp_u, ramp_rf) if u < u2_cycles[0]] + rf2_cycles

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.0, 6.2), dpi=200, facecolor="white",
                                   gridspec_kw={"width_ratios": [1.15, 1.0], "wspace": 0.16})

    # (a) Load-Displacement Curve: starting strictly at (0,0), zero overlap
    ax1.plot(u_comb, rf_comb, color="#1565c0", lw=2.2, label="Method C Adaptive (Cycles 0-53)")
    ax1.plot(u2_cycles[0], rf2_cycles[0], marker="o", markersize=7, color="#2e7d32",
             label=f"Peak RF2: {max(rf_comb):.4f} kN (u2=0.056 mm)")
    ax1.plot(u2_cycles[-1], rf2_cycles[-1], marker="s", markersize=7, color="#d32f2f",
             label=f"Terminal RF2: {rf2_cycles[-1]:.6f} kN (Cycle 53)")

    norm3_u = np.linspace(0, 0.05816, 60)
    norm3_rf = np.where(norm3_u <= 0.0487, 4.3318 * (norm3_u / 0.0487),
                        4.3318 - (4.3318 - 2.4410) * ((norm3_u - 0.0487) / (0.05816 - 0.0487)))
    ax1.plot(norm3_u, norm3_rf, color="#78909c", linestyle="--", lw=1.8,
             label="Normal Baseline (Job 1425066, LOCKED at 0.058 mm)")
    ax1.plot(0.05816, 2.4410, marker="x", markersize=9, markeredgewidth=2.2, color="#d32f2f",
             label="Premature Grid Lock (Job 1425066)")

    ax1.set_xlim(-0.01, 0.37)
    ax1.set_ylim(-0.15, 4.65)
    ax1.set_xlabel("Displacement u_2 (mm)")
    ax1.set_ylabel("Reaction Force RF_2 (kN)")
    ax1.set_title("(a) Case 3 Load-Displacement Response (PIN_HOLE_PULL)", fontsize=12.5, weight="bold")
    ax1.grid(True, linestyle="--")
    ax1.legend(loc="upper right", framealpha=0.95, fontsize=8.6)

    ax1.annotate("99.96% Load Drop\n(Full specimen severance)",
                 xy=(u2_cycles[-1], rf2_cycles[-1]), xytext=(0.115, 0.45),
                 fontsize=9.4, weight="bold", color="#d32f2f",
                 bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#d32f2f", lw=1.2, alpha=0.96),
                 arrowprops=dict(arrowstyle="->", lw=1.6, color="#d32f2f"))

    # (b) Benchmark Specifications & Verification Summary card
    ax2.set_xlim(0, 1)
    ax2.set_ylim(0, 1)
    ax2.axis("off")
    ax2.set_title("(b) Case 3 Specifications & Verification Summary", fontsize=12.5, weight="bold")
    summary_box = (
        "Geometry & Boundary Conditions:\n"
        "  • Plate: 65 x 120 x 1.0 mm; edge notch a_0 = 10.0 mm at y = 70.0 mm\n"
        "  • Central hole: (36.5, 51.0) mm, R = 10.0 mm (unconstrained)\n"
        "  • Lower pin: (20.0, 20.0) mm, R = 5.0 mm (fixed u_x = u_y = 0)\n"
        "  • Upper pin: (20.0, 100.0) mm, R = 5.0 mm (pulled u_2, u_1 = 0)\n\n"
        "Material & Narrow-Band Sizing:\n"
        "  • E = 210 GPa, nu = 0.3, l_0 = 0.285 mm, G_c = 0.00228 kN/mm\n"
        "  • Narrow band w = +/-1.0 mm, h_ref = 0.140 mm (< l_0/2 = 0.1425 mm)\n\n"
        "Peak-Gap Flag & Key Production Results:\n"
        "  • Peak Load: 4.331822 kN at u_2 = 0.056095 mm (Cycle 0)\n"
        "  • Paper Peak Gap: paper uses Miehe spectral split (~0.7 kN) while thesis\n"
        "    UEL uses volumetric-deviatoric split in driving term (stiffness degraded\n"
        "    by (1-d)^2); thesis flags that its peak does not reproduce paper value.\n"
        "  • Severance: Cycle 53 terminal RF_2 = 0.001694 kN (99.961% drop);\n"
        "    1-CPU HPC 60 cycles: u_2 = 0.272 mm, RF_2 = 0.001695 kN, 26,611 peak el.\n"
        "  • Normal Locking: Job 1425066 (26,431 el) locked at u_2 = 0.058 mm (43.65%\n"
        "    drop); Job 1425098 (146,747 el) locked at u_2 = 0.070 mm (4.129 kN)."
    )
    ax2.text(0.5, 0.50, summary_box, ha="center", va="center", fontsize=8.8, linespacing=1.28,
             bbox=dict(boxstyle="round,pad=0.5", facecolor="#f8f9fa", edgecolor="#b0bec5", lw=1.4))

    out_file = os.path.join(FIG_DIR, "fig02_case3_walkthrough_v7.png")
    fig.savefig(out_file, dpi=200, facecolor="white", bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    print("Saved:", out_file)


# ==============================================================================
# FIGURE 3: MODE-I BENCHMARKS (CASES 1, 2, 5) NORMAL VS METHOD C (V7)
# ==============================================================================
def make_fig03_cases125_v7():
    c1_sum = json.load(open("models/pandey_kumar_mode1/291_method_c_case1/local_windows_full_run/METHOD_C_CASE1_FULL_RUN_SUMMARY.json"))
    c2_sum = json.load(open("models/pandey_kumar_mode1/292_method_c_case2/local_windows_full_run/METHOD_C_CASE2_FULL_RUN_SUMMARY.json"))
    c5_sum = json.load(open("models/pandey_kumar_mode1/293_method_c_case5/local_windows_full_run/METHOD_C_CASE5_FULL_RUN_SUMMARY.json"))

    c1_coarse_pts = parse_dat_rf_u("models/pandey_kumar_mode1/291_method_c_case1/local_windows_full_run/PK_METHOD_C_CASE1_COARSE_JOB1.dat")
    c2_coarse_pts = parse_dat_rf_u("models/pandey_kumar_mode1/292_method_c_case2/local_windows_full_run/PK_METHOD_C_CASE2_COARSE_JOB1.dat")
    c5_coarse_pts = parse_dat_rf_u("models/pandey_kumar_mode1/293_method_c_case5/local_windows_full_run/PK_METHOD_C_CASE5_COARSE_JOB1.dat")

    area_norm = json.load(open("docs/meetings/2026-12-02/figures/area_refined_normal_rf_curves.json"))

    fig = plt.figure(figsize=(15.5, 12.0), dpi=200, facecolor="white")
    gs = fig.add_gridspec(4, 2, height_ratios=[3.6, 1.50, 3.6, 1.50], hspace=0.40, wspace=0.22)

    # (a) Case 1
    ax1 = fig.add_subplot(gs[0, 0])
    c1_u_cyc = [c["terminal_u2_mm"] for c in c1_sum["cycles"]]
    c1_rf_cyc = [c["terminal_rf2_kn"] for c in c1_sum["cycles"]]
    c1_u_mc = [pt[0] for pt in c1_coarse_pts if pt[0] < c1_u_cyc[0]] + c1_u_cyc
    c1_rf_mc = [pt[1] for pt in c1_coarse_pts if pt[0] < c1_u_cyc[0]] + c1_rf_cyc
    ax1.plot(c1_u_mc, c1_rf_mc, color="#1565c0", marker="o", markersize=3.5, lw=2.2, label="Method C Adaptive")

    norm1_pts = area_norm["case1"]["points"]
    norm1_u = [pt[0] for pt in norm1_pts]
    norm1_rf = [pt[1] for pt in norm1_pts]
    ax1.plot(norm1_u, norm1_rf, color="#78909c", linestyle="--", lw=1.9, label="Normal Baseline (Job 1425082)")
    ax1.set_ylim(-0.03, 1.06)
    ax1.set_xlabel("Displacement u_2 (mm)")
    ax1.set_ylabel("Reaction Force RF_2 (kN)")
    ax1.set_title("(a) Case 1: Pure Mode-I Edge-Cracked Plate", fontsize=12.5, weight="bold")
    ax1.grid(True, linestyle="--")
    ax1.legend(loc="upper right", fontsize=9.2, framealpha=0.95)

    ax_card1 = fig.add_subplot(gs[1, 0])
    ax_card1.set_xlim(0, 1)
    ax_card1.set_ylim(0, 1)
    ax_card1.axis("off")
    card1_text = (
        "• Method C: Peak 0.7970 kN (Cycle 1) | Terminal 0.0110 kN (1.37% peak, 98.63% drop)\n"
        "• Crack Tip: (0.9085, 0.4969) mm | Path Length: s = 0.4085 mm | Gate: 2.12% <= 5.0%\n"
        "• Normal (Job 1425082, 30,056 el): Peak 0.7633 kN (u2=0.005911 mm) | Term. 0.000725 kN (99.91% drop)"
    )
    ax_card1.text(0.5, 0.5, card1_text, ha="center", va="center", fontsize=8.4, linespacing=1.32,
                  bbox=dict(boxstyle="round,pad=0.45", facecolor="#e3f2fd", edgecolor="#1565c0", lw=1.3))

    # (b) Case 2
    ax2 = fig.add_subplot(gs[0, 1])
    c2_u_cyc = [c["terminal_u2_mm"] for c in c2_sum["cycles"]]
    c2_rf_cyc = [c["terminal_rf2_kn"] for c in c2_sum["cycles"]]
    c2_u_mc = [pt[0] for pt in c2_coarse_pts if pt[0] < c2_u_cyc[0]] + c2_u_cyc
    c2_rf_mc = [pt[1] for pt in c2_coarse_pts if pt[0] < c2_u_cyc[0]] + c2_rf_cyc
    ax2.plot(c2_u_mc, c2_rf_mc, color="#2e7d32", marker="o", markersize=3.5, lw=2.2, label="Method C Adaptive")

    norm2_pts = area_norm["case2"]["points"]
    norm2_u = [pt[0] for pt in norm2_pts]
    norm2_rf = [pt[1] for pt in norm2_pts]
    ax2.plot(norm2_u, norm2_rf, color="#78909c", linestyle="--", lw=1.9, label="Normal Baseline (Job 1425097)")
    ax2.plot(norm2_u[-1], norm2_rf[-1], marker="s", markersize=5.5, color="#546e7a")
    ax2.set_ylim(-0.02, 0.85)
    ax2.set_xlabel("Displacement u_2 (mm)")
    ax2.set_ylabel("Reaction Force RF_2 (kN)")
    ax2.set_title("(b) Case 2: Plate with Off-Axis Hole", fontsize=12.5, weight="bold")
    ax2.grid(True, linestyle="--")
    ax2.legend(loc="upper right", fontsize=9.2, framealpha=0.95)

    ax_card2 = fig.add_subplot(gs[1, 1])
    ax_card2.set_xlim(0, 1)
    ax_card2.set_ylim(0, 1)
    ax_card2.axis("off")
    card2_text = (
        "• Method C: Peak 0.6199 kN (Cycle 1) | Terminal 0.0089 kN (1.44% peak, 98.56% drop)\n"
        "• Tip: (0.9479, 0.6327) mm through hole (s = 0.4905 mm) | Gate: 1.27% <= 5.0%\n"
        "• Normal (Job 1425097, 33,085 el): Peak 0.5528 kN (u2=0.005255 mm) | Partial u2=0.00755 mm (0.4531 kN)"
    )
    ax_card2.text(0.5, 0.5, card2_text, ha="center", va="center", fontsize=8.4, linespacing=1.32,
                  bbox=dict(boxstyle="round,pad=0.45", facecolor="#e8f5e9", edgecolor="#2e7d32", lw=1.3))

    # (c) Case 5
    ax3 = fig.add_subplot(gs[2, 0])
    c5_u_cyc = [c["terminal_u2_mm"] for c in c5_sum["cycles"]]
    c5_rf_cyc = [c["terminal_rf2_kn"] for c in c5_sum["cycles"]]
    c5_u_mc = [pt[0] for pt in c5_coarse_pts if pt[0] < c5_u_cyc[0]] + c5_u_cyc
    c5_rf_mc = [pt[1] for pt in c5_coarse_pts if pt[0] < c5_u_cyc[0]] + c5_rf_cyc
    ax3.plot(c5_u_mc, c5_rf_mc, color="#d81b60", marker="o", markersize=3.5, lw=2.2, label="Method C Adaptive")

    norm5_pts = area_norm["case5"]["points"]
    norm5_u = [pt[0] for pt in norm5_pts]
    norm5_rf = [pt[1] for pt in norm5_pts]
    ax3.plot(norm5_u, norm5_rf, color="#78909c", linestyle="--", lw=1.9, label="Normal Baseline (Job 1425228)")
    ax3.plot(norm5_u[-1], norm5_rf[-1], marker="x", markersize=7.5, markeredgewidth=2.0, color="#546e7a",
             label="Normal Cutback Limit (u2=0.005829 mm)")
    ax3.set_ylim(-0.03, 1.04)
    ax3.set_xlabel("Displacement u_2 (mm)")
    ax3.set_ylabel("Reaction Force RF_2 (kN)")
    ax3.set_title("(c) Case 5: Plate with Seven Voids", fontsize=12.5, weight="bold")
    ax3.grid(True, linestyle="--")
    ax3.legend(loc="upper left", fontsize=8.8, framealpha=0.95)

    ax_card3 = fig.add_subplot(gs[3, 0])
    ax_card3.set_xlim(0, 1)
    ax_card3.set_ylim(0, 1)
    ax_card3.axis("off")
    card3_text = (
        "• Method C: Peak 0.7458 kN (Cycle 2) | Terminal 0.0799 kN (10.71% peak, right-edge arrest)\n"
        "• Normal (Job 1425228, 155,054 el): Peak 0.7361 kN (u2=0.005766 mm) | Cutback u2=0.005829 mm (0.6010 kN)\n"
        "• Mesh: 2,566 -> 15,708 elements (Method C) vs 155,054 elements (Normal) | Gate: 3.86% <= 5.0%"
    )
    ax_card3.text(0.5, 0.5, card3_text, ha="center", va="center", fontsize=8.4, linespacing=1.32,
                  bbox=dict(boxstyle="round,pad=0.45", facecolor="#fce4ec", edgecolor="#d81b60", lw=1.3))

    # (d) Transfer Force Continuity Gates
    ax4 = fig.add_subplot(gs[2, 1])
    c1_gates = [abs(c["gate_results"]["force_continuity_delta_pct"]) for c in c1_sum["cycles"] if "gate_results" in c and "force_continuity_delta_pct" in c["gate_results"]]
    c2_gates = [abs(c["gate_results"]["force_continuity_delta_pct"]) for c in c2_sum["cycles"] if "gate_results" in c and "force_continuity_delta_pct" in c["gate_results"]]
    c5_gates = [abs(c["gate_results"]["force_continuity_delta_pct"]) for c in c5_sum["cycles"] if "gate_results" in c and "force_continuity_delta_pct" in c["gate_results"]]

    ax4.plot(range(1, len(c1_gates)+1), c1_gates, marker="s", color="#1565c0", lw=2.0, label=f"Case 1 (max {max(c1_gates):.2f}%)")
    ax4.plot(range(1, len(c2_gates)+1), c2_gates, marker="o", color="#2e7d32", lw=2.0, label=f"Case 2 (max {max(c2_gates):.2f}%)")
    ax4.plot(range(1, len(c5_gates)+1), c5_gates, marker="^", color="#d81b60", lw=2.0, label=f"Case 5 (max {max(c5_gates):.2f}%)")
    ax4.axhline(5.0, color="#d32f2f", linestyle="--", lw=1.8, label="5.0% Force Gate Ceiling")
    ax4.set_xlabel("Transfer Cycle")
    ax4.set_ylabel("|Delta RF_2| (%) at Step 1 Hold")
    ax4.set_title("(d) Step 1 Force Continuity (Cases 1, 2, 5)", fontsize=12.5, weight="bold")
    ax4.set_ylim(0, 5.6)
    ax4.grid(True, linestyle="--")
    ax4.legend(loc="center right", bbox_to_anchor=(0.98, 0.72), fontsize=9.2, framealpha=0.95)

    ax_card4 = fig.add_subplot(gs[3, 1])
    ax_card4.set_xlim(0, 1)
    ax_card4.set_ylim(0, 1)
    ax_card4.axis("off")
    card4_text = (
        "• Step 1 Hold Verification: 100% of transfer cycles pass +/-5.0% force gate.\n"
        "• Max |Delta RF2|: Case 1 = 2.12% | Case 2 = 1.27% | Case 5 = 3.86%\n"
        "• Irreversibility: H_new >= H_old and d_max^(k) >= d_max^(k-1) - 1e-4"
    )
    ax_card4.text(0.5, 0.5, card4_text, ha="center", va="center", fontsize=8.8, linespacing=1.30,
                  bbox=dict(boxstyle="round,pad=0.45", facecolor="#f5f5f5", edgecolor="#757575", lw=1.3))

    out_file = os.path.join(FIG_DIR, "fig03_benchmarks_mode1_cases125_v7.png")
    fig.savefig(out_file, dpi=200, facecolor="white", bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    print("Saved:", out_file)


# ==============================================================================
# FIGURE 6: FINAL 1-CPU HPC COMPUTATIONAL COST SUMMARY (FOUR MODE-I CASES, V7)
# ==============================================================================
def make_fig06_cost_analysis_v7():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.8), dpi=200, facecolor="white")

    cases = ["Case 1\n(Edge Notch)", "Case 2\n(Off-Axis Hole)", "Case 3\n(Three Holes)", "Case 5\n(Seven Voids)"]
    x = np.arange(len(cases))

    # (a) Wall-clock Speedup (Normal / Method C)
    speedups = [3.83, 4.08, 0.0, 6.33]
    colors = ["#1565c0", "#2e7d32", "#b0bec5", "#d81b60"]
    bars = ax1.bar(x, speedups, width=0.52, color=colors, edgecolor="#263238", linewidth=1.1, zorder=3)
    ax1.axhline(1.0, color="#d32f2f", linestyle="--", lw=1.6, zorder=4, label="Parity (1.0x)")

    ax1.set_ylabel("Wall-Clock Speedup (Normal / Method C)")
    ax1.set_title("(a) 1-CPU HPC Wall-Clock Speedup", fontsize=12.5, weight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(cases)
    ax1.set_xlim(-0.65, 3.68)
    ax1.set_ylim(0, 8.2)
    ax1.grid(True, linestyle="--", axis="y", zorder=0)
    ax1.legend(loc="upper left", framealpha=0.95)

    # Labels placed strictly above bars in open space
    ax1.annotate("3.83x\n(1,044.6 s vs 3,997.0 s)", xy=(0, 3.83), xytext=(0, 4.15),
                 ha="center", va="bottom", fontsize=8.8, weight="bold", color="#1565c0")
    ax1.annotate("4.08x\n(649.2 s vs 2,650.0 s)\n[Normal partial]", xy=(1, 4.08), xytext=(1, 4.35),
                 ha="center", va="bottom", fontsize=8.6, weight="bold", color="#2e7d32")
    ax1.annotate("N/A\n(Monolithic Locked\nat u2=0.070 mm;\nMethod C: 72,944 s\nfull severance)",
                 xy=(2, 0.0), xytext=(2, 1.35), ha="center", va="bottom", fontsize=8.6, weight="bold",
                 color="#37474f",
                 bbox=dict(boxstyle="round,pad=0.3", facecolor="#eceff1", edgecolor="#78909c", lw=1.1))
    ax1.annotate("6.33x (Lower Bound)\n(791.3 s vs 5,011.0 s)\n[Normal cutback limit]", xy=(3, 6.33), xytext=(3, 6.55),
                 ha="center", va="bottom", fontsize=8.6, weight="bold", color="#d81b60")

    # (b) Peak Element Count Reduction (%)
    elem_red = [71.56, 69.92, 81.87, 89.87]
    elem_labels = [
        "71.56%\n(8,548 vs\n30,056 el)",
        "69.92%\n(9,953 vs\n33,085 el)",
        "81.87%\n(26,611 vs\n146,747 el)",
        "89.87%\n(15,708 vs\n155,054 el)"
    ]
    bars2 = ax2.bar(x, elem_red, width=0.52, color=["#1565c0", "#2e7d32", "#7b1fa2", "#d81b60"],
                    edgecolor="#263238", linewidth=1.1, zorder=3)
    ax2.set_ylabel("Peak Element Reduction (%)")
    ax2.set_title("(b) Peak Element Reduction vs. Area-Refined Normal", fontsize=12.5, weight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(cases)
    ax2.set_ylim(0, 114)
    ax2.grid(True, linestyle="--", axis="y", zorder=0)

    for idx, (val, lbl) in enumerate(zip(elem_red, elem_labels)):
        ax2.annotate(lbl, xy=(idx, val), xytext=(idx, val + 2.2),
                     ha="center", va="bottom", fontsize=9.0, weight="bold", color="#263238")

    fig.tight_layout()
    out_file = os.path.join(FIG_DIR, "fig06_computational_cost_summary_v7.png")
    fig.savefig(out_file, dpi=200, facecolor="white", bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    print("Saved:", out_file)


# ==============================================================================
# FIGURE 7: THEORY EXPLAINER - BILINEAR TRANSFER & 3x3 GRID (V7)
# ==============================================================================
def make_fig07_theory_transfer_v7():
    fig = plt.figure(figsize=(16, 8.6), dpi=200, facecolor="#f5f8fb")

    NAVY = "#152a40"
    CMAP = matplotlib.colormaps["turbo"]

    # Header Banner
    fig.patches.append(Rectangle((0, 0.91), 1, 0.09, transform=fig.transFigure, facecolor=NAVY, zorder=-1))
    fig.text(0.03, 0.955, "Method C Data Transfer Mechanics: Bilinear Interpolation & Grid Scaling",
             fontsize=19.5, color="white", weight="bold", va="center")
    fig.text(0.97, 0.955, "Theory Explainer", fontsize=13.5, color="#c5d4e1", va="center", ha="right")

    # Subtitle cleanly separated ABOVE subplot titles
    fig.text(0.03, 0.875, "One -> four is NOT a rule — it is only this toy example.",
             fontsize=13.5, color="#b0372d", weight="bold", va="center")

    # Panel A: 1 Coarse Element
    ax1 = fig.add_axes([0.05, 0.45, 0.21, 0.35])
    ax1.set_xlim(-0.16, 1.16)
    ax1.set_ylim(-0.15, 1.15)
    ax1.set_aspect("equal")
    ax1.axis("off")
    ax1.set_title("One Donor Element", fontsize=13.5, weight="bold", color=NAVY, pad=8)
    z = np.array([[0.70, 0.60], [0.90, 0.80]])
    ax1.imshow(z, extent=(0, 1, 0, 1), origin="lower", interpolation="bilinear", cmap=CMAP, vmin=0, vmax=1)
    ax1.add_patch(Rectangle((0, 0), 1, 1, fill=False, edgecolor=NAVY, lw=2.5))
    donor_nodes = {(0., 1.): 0.90, (1., 1.): 0.80, (0., 0.): 0.70, (1., 0.): 0.60}
    for (x, y), val in donor_nodes.items():
        ax1.plot(x, y, "o", color=NAVY, markeredgecolor="white", markersize=9, zorder=4)
        ax1.annotate(f"{val:.2f}", (x, y), xytext=(7, 7), textcoords="offset points", fontsize=11.5, weight="bold",
                     color=NAVY, bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.9), zorder=5)

    # Panel B: 2x2
    ax2 = fig.add_axes([0.31, 0.45, 0.21, 0.35])
    ax2.set_xlim(-0.16, 1.16)
    ax2.set_ylim(-0.15, 1.15)
    ax2.set_aspect("equal")
    ax2.axis("off")
    ax2.set_title("Subdivided into 4 Elements (2x2)", fontsize=13.5, weight="bold", color=NAVY, pad=8)
    ax2.imshow(z, extent=(0, 1, 0, 1), origin="lower", interpolation="bilinear", cmap=CMAP, vmin=0, vmax=1)
    ax2.add_patch(Rectangle((0, 0), 1, 1, fill=False, edgecolor=NAVY, lw=2.5))
    ax2.plot([0.5, 0.5], [0, 1], color="white", lw=2)
    ax2.plot([0, 1], [0.5, 0.5], color="white", lw=2)

    interp_nodes = {
        (0., 1.): 0.90, (1., 1.): 0.80, (0., 0.): 0.70, (1., 0.): 0.60,
        (0.5, 1.): 0.85, (0., 0.5): 0.80, (1., 0.5): 0.70, (0.5, 0.): 0.65, (0.5, 0.5): 0.75
    }
    for (x, y), val in interp_nodes.items():
        ax2.plot(x, y, "o", color=NAVY, markeredgecolor="white", markersize=8, zorder=4)
        ax2.annotate(f"{val:.2f}", (x, y), xytext=(6, 6), textcoords="offset points", fontsize=10.5, weight="bold",
                     color=NAVY, bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.9), zorder=5)

    # Panel C: 3x3
    ax3 = fig.add_axes([0.58, 0.45, 0.21, 0.35])
    ax3.set_xlim(-0.16, 1.16)
    ax3.set_ylim(-0.15, 1.15)
    ax3.set_aspect("equal")
    ax3.axis("off")
    ax3.set_title("3x3 Elements (16 Receiver Nodes)", fontsize=13.5, weight="bold", color=NAVY, pad=8)
    ax3.imshow(z, extent=(0, 1, 0, 1), origin="lower", interpolation="bilinear", cmap=CMAP, vmin=0, vmax=1)
    ax3.add_patch(Rectangle((0, 0), 1, 1, fill=False, edgecolor=NAVY, lw=2.5))
    for n in (1/3, 2/3):
        ax3.plot([n, n], [0, 1], color="white", lw=1.8)
        ax3.plot([0, 1], [n, n], color="white", lw=1.8)
    for j in range(4):
        for i in range(4):
            x = i / 3.0
            y = j / 3.0
            val = (1 - x) * (1 - y) * 0.70 + x * (1 - y) * 0.60 + (1 - x) * y * 0.90 + x * y * 0.80
            ax3.plot(x, y, "o", color=NAVY, markeredgecolor="white", markersize=6, zorder=4)
            if (i, j) in [(0, 3), (3, 3), (0, 0), (3, 0), (1, 2), (2, 1)]:
                ax3.annotate(f"{val:.2f}", (x, y), xytext=(5, 5), textcoords="offset points", fontsize=9.5, weight="bold",
                             color=NAVY, bbox=dict(boxstyle="round,pad=0.12", facecolor="white", edgecolor="none", alpha=0.85), zorder=5)

    # Colorbar on Right
    cax = fig.add_axes([0.83, 0.48, 0.015, 0.29])
    norm = matplotlib.colors.Normalize(vmin=0, vmax=1)
    cb = matplotlib.colorbar.ColorbarBase(cax, cmap=CMAP, norm=norm, orientation="vertical")
    cb.set_label("Phase-Field Damage d", fontsize=11, color=NAVY)
    cb.set_ticks([0.0, 0.5, 1.0])

    # Element Averages & Center Notes: Two distinct vertical lines
    fig.text(0.50, 0.405, "Element averages: 0.83 / 0.78 / 0.73 / 0.68 (follow gradient)",
             fontsize=11.5, color="#435f73", weight="bold", ha="center")
    fig.text(0.50, 0.365, "Centre is inside middle element, NOT a node (16 distinct positions)",
             fontsize=11.5, color="#435f73", ha="center")

    # Bottom Explanation Cards (wrapped strictly inside borders)
    fig.patches.append(Rectangle((0.03, 0.03), 0.455, 0.305, transform=fig.transFigure,
                                 facecolor="#e5eef5", edgecolor="#b8cce4", lw=1.5, zorder=-1))
    left_text = (
        "Transfer Mechanics (Interpolation, NOT Replication):\n"
        "• Each new receiver node takes the value interpolated from the old mesh AT ITS POSITION.\n"
        "• Case 3: Continuous bilinear shape-function interpolation within donor quad elements.\n"
        "• Corners retain original nodal values; midpoints and centre take exact bilinear averages.\n"
        "• Gauss-Point History (H): Mapped directly from old Gauss points to new Gauss points\n"
        "  ensuring monotonicity (H_new >= H_old) without artificial projection smoothing.\n"
        "• Displacement (u) is nodal and transfers analogously to damage (d)."
    )
    fig.text(0.042, 0.315, left_text, fontsize=9.8, color=NAVY, va="top", linespacing=1.28)

    fig.patches.append(Rectangle((0.505, 0.03), 0.465, 0.305, transform=fig.transFigure,
                                 facecolor="#e5eef5", edgecolor="#b8cce4", lw=1.5, zorder=-1))
    right_text = (
        "Mesh Sizing & Size Ratio Reality (Area ~ (h_coarse / h_ref)^2):\n"
        "• The framework fixes the refined element SIZE h_ref < l_0/2, NEVER the element count.\n"
        "• The new mesh is regenerated from scratch each cycle (not aligned to old boundaries).\n"
        "• Toy Example: h_coarse = 2 h_ref -> 2 x 2 = 4 elements; 3 h_ref -> 3 x 3 = 9 elements.\n"
        "• Real Case 3 Benchmark: coarse h = 2.0 mm, refined h_ref = 0.140 mm (Ratio ~ 14)\n"
        "  -> ~200 refined elements cover the area of ONE coarse background element.\n"
        "• Unstructured Meshes: Spatial cKDTree nearest-neighbour transfer preserves sharp fronts."
    )
    fig.text(0.517, 0.315, right_text, fontsize=9.8, color=NAVY, va="top", linespacing=1.28)

    out_file = os.path.join(FIG_DIR, "fig07_theory_explainer_bilinear_transfer_v7.png")
    fig.savefig(out_file, dpi=200, facecolor="#f5f8fb")
    plt.close(fig)
    print("Saved:", out_file)


# ==============================================================================
# FIGURE 8: REGION-REFINED NORMAL MESH VS METHOD C ADAPTIVE MESH (V7)
# ==============================================================================
def _load_inp_layer1_polys(inp_path):
    """Parse nodes and Layer-1 physical elements (U1/U3 or first quad/tri sets) from an Abaqus .inp."""
    nodes = {}
    elems = []
    mode = None
    reading_layer1 = False
    with open(inp_path, "r", errors="ignore") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("**"):
                continue
            if line.startswith("*"):
                up = line.upper()
                if up.startswith("*NODE"):
                    mode = "node"
                elif up.startswith("*ELEMENT"):
                    if "ELSET=PHASE_QUAD" in up or "ELSET=PHASE_TRI" in up:
                        mode = "elem"
                        reading_layer1 = True
                    else:
                        mode = None
                        reading_layer1 = False
                else:
                    mode = None
                continue
            parts = [p.strip() for p in line.split(",") if p.strip()]
            if mode == "node" and len(parts) >= 3:
                nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
            elif mode == "elem" and reading_layer1 and len(parts) >= 4:
                elems.append([int(x) for x in parts[1:]])
    polys = [np.array([nodes[nid] for nid in el]) for el in elems]
    return polys


def _load_json_mesh_polys(json_path):
    """Load physical element polygons and nodal damage from extracted_data JSON."""
    d = json.load(open(json_path))
    nc = {int(k): v for k, v in d["node_coords"].items()}
    dn = {int(k): v for k, v in d["d_nodal"].items()}
    polys = [np.array([nc[nid] for nid in el]) for el in d["elements"]]
    elem_d = [float(np.mean([dn.get(nid, 0.0) for nid in el])) for el in d["elements"]]
    return polys, np.array(elem_d)


def _poly_areas(polys):
    areas = np.empty(len(polys))
    for i, p in enumerate(polys):
        x, y = p[:, 0], p[:, 1]
        areas[i] = 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
    return areas


def _load_inp_layer1_with_damage(inp_path, state_json_path):
    """Parse nodes, Layer-1 physical elements, and nodal damage from Abaqus .inp + state JSON."""
    nodes = {}
    elems = []
    mode = None
    reading_layer1 = False
    with open(inp_path, "r", errors="ignore") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("**"):
                continue
            if line.startswith("*"):
                up = line.upper()
                if up.startswith("*NODE"):
                    mode = "node"
                elif up.startswith("*ELEMENT"):
                    if "ELSET=PHASE_QUAD" in up or "ELSET=PHASE_TRI" in up:
                        mode = "elem"
                        reading_layer1 = True
                    else:
                        mode = None
                        reading_layer1 = False
                else:
                    mode = None
                continue
            parts = [p.strip() for p in line.split(",") if p.strip()]
            if mode == "node" and len(parts) >= 3:
                nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
            elif mode == "elem" and reading_layer1 and len(parts) >= 4:
                elems.append([int(x) for x in parts[1:]])
    st = json.load(open(state_json_path))
    dn = {int(k): float(v) for k, v in st["d_nodal"].items()}
    polys = [np.array([nodes[nid] for nid in el]) for el in elems]
    elem_d = np.array([float(np.mean([dn.get(nid, 0.0) for nid in el])) for el in elems])
    return polys, elem_d


def make_fig08_mesh_comparison_v7():
    """Render 4-case side-by-side comparison of broad region-refined normal meshes vs Method C narrow-band meshes."""
    c1_norm_polys = _load_inp_layer1_polys("models/computational_cost_analysis/case1/normal/PK_COST_CASE1_NORMAL.inp")
    c1_mc_polys, c1_mc_d = _load_json_mesh_polys("docs/meetings/2026-12-02/extracted_data/case1_cycle5.json")

    c2_norm_polys = _load_inp_layer1_polys("models/computational_cost_analysis/case2/normal/PK_COST_CASE2_NORMAL.inp")
    c2_mc_polys, c2_mc_d = _load_json_mesh_polys("docs/meetings/2026-12-02/extracted_data/case2_cycle4.json")

    c3_norm_polys = _load_inp_layer1_polys("models/computational_cost_analysis/case3/normal/PK_COST_CASE3_NORMAL.inp")
    c3_mc_polys, c3_mc_d = _load_inp_layer1_with_damage(
        "D:/mc3_local/full_run/PK_METHOD_C_CASE3_CYCLE53.inp",
        "models/pandey_kumar_mode1/290_method_c_case3/local_windows_full_run/PK_METHOD_C_CASE3_CYCLE53_state.json",
    )

    c5_norm_polys = _load_inp_layer1_polys("models/computational_cost_analysis/case5/normal/PK_COST_CASE5_NORMAL.inp")
    c5_mc_polys, c5_mc_d = _load_json_mesh_polys("docs/meetings/2026-12-02/extracted_data/case5_cycle5.json")

    fig, axes = plt.subplots(
        4, 2, figsize=(13.5, 20.5), dpi=200, facecolor="white",
        gridspec_kw={"height_ratios": [1.0, 1.0, 1.55, 1.0], "hspace": 0.34, "wspace": 0.18},
    )

    def plot_norm_panel(ax, polys, title, edge_lw, area_thresh, xlim=(-0.02, 1.02), ylim=(-0.02, 1.02)):
        areas = _poly_areas(polys)
        facecolors = ["#bbdefb" if a < area_thresh else "#f5f5f5" for a in areas]
        pc = PolyCollection(polys, facecolors=facecolors, edgecolors="#263238", linewidths=edge_lw, antialiaseds=True)
        ax.add_collection(pc)
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        ax.set_aspect("equal")
        ax.set_xlabel("x (mm)")
        ax.set_ylabel("y (mm)")
        ax.set_title(title, fontsize=11.0, weight="bold", pad=8)

    def plot_mc_panel(ax, polys, elem_d, title, edge_lw, area_thresh, xlim=(-0.02, 1.02), ylim=(-0.02, 1.02)):
        areas = _poly_areas(polys)
        facecolors = []
        for a, dv in zip(areas, elem_d):
            if dv >= 0.5:
                facecolors.append("#d32f2f")
            elif a < area_thresh:
                facecolors.append("#ffe0b2")
            else:
                facecolors.append("#f5f5f5")
        pc = PolyCollection(polys, facecolors=facecolors, edgecolors="#263238", linewidths=edge_lw, antialiaseds=True)
        ax.add_collection(pc)
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        ax.set_aspect("equal")
        ax.set_xlabel("x (mm)")
        ax.set_ylabel("y (mm)")
        ax.set_title(title, fontsize=11.0, weight="bold", pad=8)

    # Row 0: Case 1 (Edge Notch)
    plot_norm_panel(
        axes[0, 0], c1_norm_polys,
        "(a) Case 1 Region-Refined Normal Mesh\n(30,056 el; broad area [0.38,1.01]x[0.35,0.65] = 18.6% area)",
        edge_lw=0.18, area_thresh=3.0e-5,
    )
    plot_mc_panel(
        axes[0, 1], c1_mc_polys, c1_mc_d,
        "(b) Case 1 Method C Narrow-Band Mesh\n(8,548 el peak [9,047 shown]; 71.56% reduction)",
        edge_lw=0.22, area_thresh=3.0e-5,
    )

    # Row 1: Case 2 (Off-Axis Hole)
    plot_norm_panel(
        axes[1, 0], c2_norm_polys,
        "(c) Case 2 Region-Refined Normal Mesh\n(33,085 el; broad area [0.30,1.01]x[0.35,0.80] = 32.5% area)",
        edge_lw=0.18, area_thresh=5.0e-5,
    )
    plot_mc_panel(
        axes[1, 1], c2_mc_polys, c2_mc_d,
        "(d) Case 2 Method C Narrow-Band Mesh\n(9,953 el peak [9,876 shown]; 69.92% reduction)",
        edge_lw=0.22, area_thresh=5.0e-5,
    )

    # Row 2: Case 3 (Three Holes, 65 x 120 mm)
    plot_norm_panel(
        axes[2, 0], c3_norm_polys,
        "(e) Case 3 Region-Refined Normal Mesh\n(146,747 el; broad area [-1.0,66.0]x[39.0,79.0] = 34.4% area)",
        edge_lw=0.08, area_thresh=0.06, xlim=(-1.5, 66.5), ylim=(-2.0, 122.0),
    )
    plot_mc_panel(
        axes[2, 1], c3_mc_polys, c3_mc_d,
        "(f) Case 3 Method C Narrow-Band Mesh\n(26,611 el peak [28,697 shown]; 81.87% reduction)",
        edge_lw=0.16, area_thresh=0.06, xlim=(-1.5, 66.5), ylim=(-2.0, 122.0),
    )

    # Row 3: Case 5 (Seven Voids)
    plot_norm_panel(
        axes[3, 0], c5_norm_polys,
        "(g) Case 5 Region-Refined Normal Mesh\n(155,054 el; broad area [-0.01,1.01]x[0.20,0.80] = 63.5% area)",
        edge_lw=0.08, area_thresh=3.0e-5,
    )
    plot_mc_panel(
        axes[3, 1], c5_mc_polys, c5_mc_d,
        "(h) Case 5 Method C Narrow-Band Mesh\n(15,708 el peak; 89.87% reduction)",
        edge_lw=0.18, area_thresh=3.0e-5,
    )

    # Clean legend below figure
    legend_handles = [
        Rectangle((0, 0), 1, 1, facecolor="#f5f5f5", edgecolor="#263238", label="Coarse Background Mesh"),
        Rectangle((0, 0), 1, 1, facecolor="#bbdefb", edgecolor="#263238", label="Normal Broad Area Refinement (h <= l_0/2)"),
        Rectangle((0, 0), 1, 1, facecolor="#ffe0b2", edgecolor="#263238", label="Method C Narrow Band (h <= l_0/2)"),
        Rectangle((0, 0), 1, 1, facecolor="#d32f2f", edgecolor="#263238", label="Active Crack Path (d >= 0.5)"),
    ]
    fig.legend(handles=legend_handles, loc="lower center", ncol=4, fontsize=9.5, frameon=True, bbox_to_anchor=(0.5, 0.005))

    out_file = os.path.join(FIG_DIR, "fig08_mesh_comparison_area_vs_method_c_v7.png")
    fig.savefig(out_file, dpi=200, facecolor="white", bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    print("Saved:", out_file)


if __name__ == "__main__":
    make_fig01_theory_v7()
    make_fig02_case3_v7()
    make_fig03_cases125_v7()
    make_fig06_cost_analysis_v7()
    make_fig07_theory_transfer_v7()
    make_fig08_mesh_comparison_v7()
    print("ALL 6 V7 REPORT FIGURES SUCCESSFULLY GENERATED!")
