"""Plot the accepted Case 2 normal-baseline terminal curve for 1430228."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
CURVE = ROOT / "project_coordination/NORMAL_BASELINES_R3_CASE2_1430228_CURVE_20261218.csv"
META = ROOT / "project_coordination/NORMAL_BASELINES_R3_CASE2_1430228_CURVE_20261218.json"
OUT = ROOT / "figures/normal_baseline_r3"


def main() -> None:
    u2, rf2 = [], []
    with CURVE.open(newline="") as handle:
        for row in csv.DictReader(handle):
            u2.append(float(row["u2_mm"]))
            rf2.append(float(row["rf2_kn"]))
    meta = json.loads(META.read_text())
    peak = meta["peak"]
    terminal = meta["terminal"]

    OUT.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    ax.plot(u2, rf2, lw=1.2, color="#1f4e79")
    ax.plot([peak["u2"]], [peak["rf2"]], "o", ms=5, color="#c00000")
    ax.annotate(
        f"peak RF2={peak['rf2']:.4f} kN\nu2={peak['u2']:.6f} mm",
        (peak["u2"], peak["rf2"]),
        textcoords="offset points",
        xytext=(12, 6),
        fontsize=8,
        color="#c00000",
    )
    ax.plot([terminal["u2"]], [terminal["rf2"]], "s", ms=4, color="#404040")
    ax.annotate(
        f"terminal u2={terminal['u2']:.6f} mm\nRF2={terminal['rf2']:.4f} kN",
        (terminal["u2"], terminal["rf2"]),
        textcoords="offset points",
        xytext=(-96, 12),
        fontsize=8,
        color="#404040",
    )
    ax.set_xlabel("u2 [mm]")
    ax.set_ylabel("RF2 [kN]")
    ax.set_title("Case 2 normal baseline 1430228 (36 h wall, PBS 247)\naccepted increments only")
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"fig_case2_normal_1430228_curve.{ext}", dpi=200)
    plt.close(fig)
    print(json.dumps({"png": str(OUT / "fig_case2_normal_1430228_curve.png"),
                      "peak": peak, "terminal": terminal}, indent=2))


if __name__ == "__main__":
    main()
