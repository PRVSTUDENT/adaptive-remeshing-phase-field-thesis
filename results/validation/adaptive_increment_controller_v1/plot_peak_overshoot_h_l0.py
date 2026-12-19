#!/usr/bin/env python3
"""Generate publication-quality diagnostic figure for the thesis peak-overshoot discussion:
  (a) Spatial profile of h/l0 along the Case 3 curved crack path (Normal 1430156 vs Method A 1430217
      vs Method C C00 donor & C06L peak-cycle mesh).
  (b) Cross-case observed peak deviation (%) vs first-order BFM effective-toughness scaling proxy
      sqrt((1 + h_C/(2*l0)) / (1 + h_ref/(2*l0))) - 1 across Cases 1-4.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OUT_PNG = HERE / "figures/fig_peak_overshoot_h_l0_mechanism.png"
OUT_PDF = HERE / "figures/fig_peak_overshoot_h_l0_mechanism.pdf"
OUT_JSON = HERE / "PEAK_OVERSHOOT_COMBINED_METRICS_20261219.json"


def main() -> int:
    # Verified directly from local .inp decks (analyze_peak_overshoot_h_l0.py + measure_path_and_refs_hl0.py)
    # and remote .inp decks (scratchpad/remote_hl0_refs.json).
    c3_path = json.loads((ROOT / "scratchpad/c3_path_hl0.json").read_text(encoding="utf-8"))
    rem = json.loads((ROOT / "scratchpad/remote_hl0_refs.json").read_text(encoding="utf-8"))
    hl0 = json.loads((HERE / "PEAK_OVERSHOOT_H_L0_ANALYSIS_20261219.json").read_text(encoding="utf-8"))

    # Panel (a): Case 3 path stations (mm along x from notch tip x=10 to central-hole breach x=32)
    stations = [
        ("notch_tip_10_70", 10.0, "Notch tip\n(10, 70)"),
        ("c04_tip_11_70", 11.0, "C04 tip\n(11, 69.9)"),
        ("c05_tip_12p5_69p8", 12.55, "C05 tip\n(12.5, 69.8)"),
        ("mid_path_18_68", 18.0, "Mid-path\n(18, 68)"),
        ("mid_path_25_65", 25.0, "Distal path\n(25, 65)"),
        ("hole_breach_32_60", 32.0, "Hole rim\n(32, 60)"),
    ]
    xs_don, ys_don = [], []
    xs_c06, ys_c06 = [], []
    for key, x, _ in stations:
        d_bm = c3_path["donor_c00"][key].get("bfm_at_median_h")
        if d_bm:
            xs_don.append(x)
            ys_don.append(d_bm["h_over_l0"])
        c_bm = c3_path["c06l"][key].get("bfm_at_median_h")
        if c_bm:
            xs_c06.append(x)
            ys_c06.append(c_bm["h_over_l0"])

    # Normal 1430156 & Method A 1430217 verified at (10,70) and (20,68)
    xs_n = [10.0, 20.0]
    ys_n = [rem["C3_Normal_1430156"]["h_over_l0"], rem["C3_Normal_1430156_mid20_68"]["h_over_l0"]]
    xs_a = [10.0, 20.0]
    ys_a = [rem["C3_MethodA_1430217"]["h_over_l0"], rem["C3_MethodA_1430217_mid20_68"]["h_over_l0"]]

    # Panel (b): Observed peak difference vs relative BFM sqrt((1 + h_C/2l0)/(1 + h_ref/2l0)) - 1
    def rel_bfm_pct(h_l0_c: float, h_l0_ref: float) -> float:
        return (math.sqrt((1.0 + 0.5 * h_l0_c) / (1.0 + 0.5 * h_l0_ref)) - 1.0) * 100.0

    bars = [
        ("Case 1\n(notch, donor\nvs Normal)", 30.22, rel_bfm_pct(2.8208, 0.4000), "Complete Normal\n(1430160)"),
        ("Case 1\n(notch, C05\nvs Normal)", 30.22, rel_bfm_pct(0.6499, 0.4000), "After donor lock-in"),
        ("Case 2\n(notch, C03\nvs Method A)", 5.18, rel_bfm_pct(1.1252, 0.4830), "vs Method A 1430215\n(Normal pending)"),
        ("Case 3\n(notch tip,\nC06L vs N*)", 26.86, rel_bfm_pct(0.1314, 0.4048), "Fine notch tip only\n(insufficient alone!)"),
        ("Case 3\n(mid-path 18,68,\nC06L vs N*)", 26.86, rel_bfm_pct(2.0889, 0.4070), "Unremeshed path\nahead of tip!"),
        ("Case 4\n(no slit, donor\nvs N*)", 1.04, rel_bfm_pct(2.4084, 0.2500), "Smooth-hole\nnucleation regime"),
    ]

    # Save combined metrics JSON for reproducibility
    combined = {
        "schema": "PEAK_OVERSHOOT_COMBINED_METRICS_V1",
        "generated_by_model": "Gemini Helium (High)",
        "hpc_submissions": 0,
        "remote_normal_method_a_hl0": rem,
        "case3_path_hl0_summary": {
            m: {
                k: {
                    "n_elems": v.get("n_elems_in_roi", 0),
                    "h_median_mm": v.get("h_median_mm"),
                    "h_over_l0": v.get("bfm_at_median_h", {}).get("h_over_l0"),
                    "bfm_gc_eff_mult": v.get("bfm_at_median_h", {}).get("gc_eff_multiplier"),
                    "bfm_sqrt_pct": v.get("bfm_at_median_h", {}).get("sqrt_peak_overshoot_pct"),
                }
                for k, v in md.items()
            }
            for m, md in c3_path.items()
        },
        "panel_b_comparisons": [
            {"label": b[0].replace("\n", " "), "observed_peak_diff_pct": b[1], "rel_bfm_sqrt_pct": round(b[2], 2), "note": b[3].replace("\n", " ")}
            for b in bars
        ],
    }
    OUT_JSON.write_text(json.dumps(combined, indent=2) + "\n", encoding="utf-8")

    # ---- Plotting ----
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.3,
        "axes.titlesize": 10.3,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.8,
        "legend.fontsize": 7.9,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.8), gridspec_kw={"width_ratios": [1.08, 1.18]})
    fig.subplots_adjust(left=0.06, right=0.985, top=0.805, bottom=0.225, wspace=0.23)

    # Panel (a)
    ax1.axhline(0.5, color="#059669", lw=1.0, ls="--", zorder=1, label=r"Standard target $h / l_0 = 0.5$")
    ax1.plot(xs_don, ys_don, color="#f97316", lw=1.9, ls="--", marker="s", ms=5.5, zorder=4,
             label=r"Method C donor C00 (4,671 el)")
    ax1.plot(xs_c06, ys_c06, color="#dc2626", lw=2.1, marker="^", ms=6.2, zorder=5,
             label=r"Method C peak-cycle C06L (17,288 el)")
    ax1.plot(xs_a, ys_a, color="#2563eb", lw=1.9, ls="-.", marker="D", ms=5.4, zorder=3,
             label=r"Method A 1430217 (45,009 el; measured at $x=10,20$)")
    ax1.plot(xs_n, ys_n, color="#1f2937", lw=2.0, marker="o", ms=5.6, zorder=4,
             label=r"Normal 1430156 (220,566 el; measured at $x=10,20$)")

    ax1.annotate("Ultra-fine pocket\n($h/l_0 = 0.13$)", xy=(10.0, 0.1314), xytext=(10.2, 2.25),
                 fontsize=7.3, color="#dc2626",
                 arrowprops=dict(arrowstyle="->", color="#dc2626", lw=0.85),
                 bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#dc2626", alpha=0.92, lw=0.5))
    ax1.annotate("Coarse unremeshed\npath ahead of tip\n($h/l_0 = 2.09$–$2.64$)",
                 xy=(25.0, 2.6415), xytext=(28.1, 3.90),
                 fontsize=7.4, color="#991b1b", fontweight="bold", ha="center",
                 arrowprops=dict(arrowstyle="->", color="#991b1b", lw=0.9),
                 bbox=dict(boxstyle="round,pad=0.22", fc="#fef2f2", ec="#dc2626", lw=0.6))
    ax1.annotate("Donor C00 distal\n($h/l_0 = 5.94$)", xy=(25.0, 5.9366), xytext=(18.6, 5.55),
                 fontsize=7.2, color="#c2410c", ha="center",
                 arrowprops=dict(arrowstyle="->", color="#c2410c", lw=0.85))

    ax1.set_xlim(9.2, 33.2)
    ax1.set_ylim(0.0, 6.45)
    ax1.set_xlabel("Horizontal coordinate $x$ along Case 3 crack path (mm)")
    ax1.set_ylabel(r"Local median element ratio $h / l_0$ ($l_0 = 0.285$ mm)")
    ax1.set_title("(a) Case 3 Spatial Mesh Resolution Along Propagating Path")
    ax1.grid(True, ls="--", lw=0.5, alpha=0.4)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.50, -0.17), ncol=2, frameon=True,
               facecolor="white", edgecolor="#d1d5db", fontsize=7.2)

    # Panel (b)
    idx = np.arange(len(bars))
    w = 0.36
    obs = [b[1] for b in bars]
    bfm = [b[2] for b in bars]
    labels = [b[0] for b in bars]

    r1 = ax2.bar(idx - w / 2, obs, width=w, color="#dc2626", alpha=0.90, edgecolor="#7f1d1d", lw=0.6,
                 label=r"Observed peak diff. vs reference (%)")
    r2 = ax2.bar(idx + w / 2, bfm, width=w, color="#3b82f6", alpha=0.85, edgecolor="#1e3a8a", lw=0.6,
                 label=r"Relative BFM proxy $\sqrt{(1+h_C/2l_0)/(1+h_{\mathrm{ref}}/2l_0)}-1$ (%)")

    ax2.axhline(0.0, color="#374151", lw=0.9)
    for bar in r1:
        hv = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width() / 2, hv + 1.0, f"{hv:+.1f}%",
                 ha="center", va="bottom", fontsize=6.7, color="#991b1b", fontweight="bold")
    for bar in r2:
        hv = bar.get_height()
        y = hv + 1.0 if hv >= 0 else hv - 1.2
        va = "bottom" if hv >= 0 else "top"
        ax2.text(bar.get_x() + bar.get_width() / 2, y, f"{hv:+.1f}%",
                 ha="center", va=va, fontsize=6.7, color="#1e3a8a", fontweight="bold")

    ax2.set_xticks(idx)
    ax2.set_xticklabels(labels, fontsize=7.3)
    ax2.set_ylim(-11.0, 51.0)
    ax2.set_ylabel("Peak force deviation / scaling proxy (%)")
    ax2.set_title(r"(b) Observed Peak Deviation vs. First-Order BFM $G_c^{\mathrm{eff}}$ Scaling")
    ax2.grid(True, axis="y", ls="--", lw=0.5, alpha=0.4)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.50, -0.19), ncol=1, frameon=True,
               facecolor="white", edgecolor="#d1d5db", fontsize=7.3)

    fig.suptitle(
        r"Peak-Force Overshoot Diagnostic: Local $h/l_0$ & Effective-Toughness Factor $G_c^{\mathrm{eff}} = G_c(1 + h/2l_0)$",
        fontsize=12.0, fontweight="bold", y=0.955,
    )
    fig.text(
        0.5, 0.875,
        "*Normal references for Cases 2 (1429992), 3 (1430156), and 4 (1429968) are partial peaks pending 36 h completions; "
        "Case 1 Normal (1430160) & Method A (1430211/1430215/1430218) are complete.",
        ha="center", va="center", fontsize=8.1, color="#374151", style="italic",
    )

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PNG, dpi=220)
    fig.savefig(OUT_PDF)
    plt.close(fig)
    print(f"WROTE {OUT_PNG.name} ({OUT_PNG.stat().st_size} bytes), {OUT_PDF.name}, {OUT_JSON.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
