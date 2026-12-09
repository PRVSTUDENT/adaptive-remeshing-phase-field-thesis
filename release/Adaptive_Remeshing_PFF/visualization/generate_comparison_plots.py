#!/usr/bin/env python3
"""generate_comparison_plots.py: Cost comparison & element-count evolution plots."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_cost_bar(cost_json, out_png, title, dpi=180):
    wt = cost_json.get("metrics", {}).get("wall_time_s", {})
    labels, vals = [], []
    for k, v in wt.items():
        if isinstance(v, (int, float)) and "speedup" not in k and "pct" not in k and "failed" not in k:
            labels.append(k.replace("_", " "))
            vals.append(float(v))
    if not vals:
        return None
    fig, ax = plt.subplots(figsize=(7.4, 4.3), dpi=dpi)
    bars = ax.bar(range(len(vals)), vals, color=["#1f4e79", "#d95f02", "#1b9e77", "#7570b3"][:len(vals)])
    ax.set_xticks(range(len(vals)))
    ax.set_xticklabels(labels, rotation=14, ha="right", fontsize=8.5)
    ax.set_ylabel("Walltime (s)")
    ax.set_title(title)
    ax.grid(True, axis="y", alpha=0.3)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2.0, v * 1.01, f"{v:.1f}s", ha="center", va="bottom", fontsize=8.5)
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png


def plot_element_count_evolution(cycle_stats, out_png, title, dpi=180):
    if len(cycle_stats) < 2:
        return None
    cycs = [int(c["cycle"]) for c in cycle_stats]
    nels = [int(c["n_elems"]) for c in cycle_stats]
    fig, ax = plt.subplots(figsize=(6.8, 4.1), dpi=dpi)
    ax.plot(cycs, nels, marker="o", color="#1f4e79", lw=2.0)
    ax.set_xlabel("Adaptive Remeshing Cycle")
    ax.set_ylabel("Physical Element Count")
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png


def plot_load_displacement(rows, out_png, title, dpi=180):
    """Plot ordered solver samples without sorting, smoothing or changing signs."""
    if not rows:
        raise ValueError("Load-displacement data are empty")
    u, force = [], []
    for index, row in enumerate(rows):
        try:
            x, y = float(row["u2_rp_mm"]), float(row["rf2_rp_kN"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Invalid load-displacement row %d" % (index + 1)) from exc
        if not (np.isfinite(x) and np.isfinite(y)):
            raise ValueError("Non-finite load-displacement value at row %d" % (index + 1))
        u.append(x); force.append(y)
    fig, ax = plt.subplots(figsize=(6.8, 4.3), dpi=dpi)
    ax.plot(u, force, linewidth=1.2)
    ax.set_xlabel("Reference-point displacement u2 (mm)")
    ax.set_ylabel("Reference-point reaction RF2 (kN; signed)")
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png
