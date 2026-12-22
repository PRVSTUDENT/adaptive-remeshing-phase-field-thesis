#!/usr/bin/env python3
"""Offline five-lane path-ahead status synthesis (verified artifacts 2026-12-22)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
OUT = ROOT / "results/figures"
OUT.mkdir(parents=True, exist_ok=True)
lanes = ["A1\nCase1 base", "B1\nCase1 impr", "A2\nCase4 base", "B2\nCase2 impr", "B3\nCase4 impr"]
latest = ["C08L7*", "C08L7", "C06 SEVERED", "C15L7", "C07*"]
elems = [59614, 40979, 89621, 29071, 76267]
normal = [0.793233, 0.793233, 0.740600, 0.54471624, 0.740600]
method_a = [0.818335, 0.818335, 0.725900, 0.60830435, 0.725900]
peak = [0.90595569, 0.79525023, 0.73939271, 0.59578681, 0.74121286]
term = [0.11723262, 0.48736071, 0.000525823, 0.43892604, 0.060255758]
term_pct = [100.0 * t / p for t, p in zip(term, peak)]

x = np.arange(len(lanes))
fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.2), dpi=300)
w = 0.26
ax = axes[0]
ax.bar(x - w, normal, width=w, label="Normal partial", color="#7f8c8d")
ax.bar(x, method_a, width=w, label="Method A", color="#2980b9")
ax.bar(x + w, peak, width=w, label="Method C campaign peak", color="#e67e22")
for i, p in enumerate(peak):
    ax.text(i + w, p + 0.01, f"{p:.3f}", ha="center", va="bottom", fontsize=7, rotation=90)
ax.set_xticks(x)
ax.set_xticklabels([f"{l}\n{lat}\n{el:,} el" for l, lat, el in zip(lanes, latest, elems)], fontsize=8)
ax.set_ylabel("Peak RF2 (kN)")
ax.set_title("Campaign peak RF2 vs reference peaks (latest accepted cycle)")
ax.legend(fontsize=7, loc="upper right")
ax.grid(axis="y", alpha=0.3)
ax.set_ylim(0, 1.08)

ax = axes[1]
colors = ["#27ae60" if v <= 5 else "#c0392b" for v in term_pct]
ax.bar(x, [max(v, 0.3) for v in term_pct], color=colors, width=0.55)
ax.axhline(5.0, color="k", ls="--", lw=1.4, label="Severance threshold (5% peak)")
for i, (v, t) in enumerate(zip(term_pct, term)):
    ax.text(i, max(v, 0.3) + 2.0, f"{v:.2f}%\n({t:.6f} kN)" if v < 0.1 else f"{v:.1f}%\n({t:.4f} kN)", ha="center", va="bottom", fontsize=7)
ax.set_xticks(x)
ax.set_xticklabels([f"{l}\n{lat}" for l, lat in zip(lanes, latest)], fontsize=8)
ax.set_ylabel("Latest terminal RF2 (% of campaign peak)")
ax.set_title("Severance proximity vs 5% peak threshold (dashed)")
ax.set_ylim(0, 105)
ax.legend(fontsize=7, loc="upper right")
ax.grid(axis="y", alpha=0.3)
fig.suptitle("Method C path-ahead 5-lane status — 2026-12-22 (master OPEN; A2 SEVERED confirmed; * snap exception disclosed)", fontsize=11)
fig.tight_layout(rect=[0, 0, 1, 0.95])
for ext in ("png", "pdf"):
    fig.savefig(OUT / f"fig_pathahead_5lane_status_20261222.{ext}", dpi=300)
print("WROTE", OUT / "fig_pathahead_5lane_status_20261222.png", "term_pct", [round(v, 3) for v in term_pct])
