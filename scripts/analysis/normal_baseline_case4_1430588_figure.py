"""Curve figure for the completed Case 4 Normal longq run 1430588."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
COORD = ROOT / "project_coordination"
CSV = COORD / "NORMAL_BASELINES_R3_CASE4_1430588_CURVE_20261218.csv"
META = COORD / "NORMAL_BASELINES_R3_CASE4_1430588_CURVE_20261218.json"
METHODA = COORD / "NORMAL_BASELINES_METHOD_A_C4_1430218_CURVE_20261218.csv"
OUT = ROOT / "figures/normal_baseline_r3/fig_case4_normal_1430588_curve"


def load(path):
    u, r = [], []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            u.append(float(row["u2_mm"]))
            r.append(float(row["rf2_kn"]))
    return u, r


def main():
    u, r = load(CSV)
    meta = json.loads(META.read_text())
    peak, term = meta["peak"], meta["terminal"]
    pct = 100.0 * term["rf2"] / peak["rf2"]

    fig, ax = plt.subplots(figsize=(7.6, 4.8))
    ax.plot(u, r, lw=1.2, color="#1f4e79", label="Normal longq 1430588")
    if METHODA.exists():
        ua, ra = load(METHODA)
        ax.plot(ua, ra, lw=1.0, color="#c00000", alpha=0.85, label="Method A 1430218")
    ax.plot([peak["u2"]], [peak["rf2"]], "o", ms=5, color="#1f4e79")
    ax.annotate(f"peak RF2={peak['rf2']:.4f} kN\nu2={peak['u2']:.6f} mm",
                (peak["u2"], peak["rf2"]), textcoords="offset points", xytext=(10, 4), fontsize=8)
    ax.plot([term["u2"]], [term["rf2"]], "s", ms=4, color="#404040")
    ax.annotate(f"terminal RF2={term['rf2']:.4f} kN ({pct:.3f}% of peak)\nu2={term['u2']:.6f} mm",
                (term["u2"], term["rf2"]), textcoords="offset points", xytext=(-150, 18), fontsize=8)
    ax.set_xlabel("u2 [mm]")
    ax.set_ylabel("RF2 [kN]")
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper right", fontsize=8)
    ax.set_title("Case 4 Normal longq 1430588 (Exit 0, 32:38:42, severed 0.110% of peak)\n"
                 "accepted increments from (0,0); Method A 1430218 overlaid", fontsize=9)
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT.with_suffix(".png"), dpi=200)
    fig.savefig(OUT.with_suffix(".pdf"))
    print("terminal_pct", pct)


if __name__ == "__main__":
    main()
