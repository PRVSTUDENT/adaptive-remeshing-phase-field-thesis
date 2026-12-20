"""Plot the terminal Method A Case 3 longq curve (1430273) from the committed CSV."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
CURVE = ROOT / "project_coordination/NORMAL_BASELINES_METHOD_A_C3_1430273_CURVE_20261218.csv"
META = ROOT / "project_coordination/NORMAL_BASELINES_METHOD_A_C3_1430273_CURVE_20261218.json"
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
    ratio = 100.0 * terminal["rf2"] / peak["rf2"]

    OUT.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    ax.plot(u2, rf2, lw=1.2, color="#1f4e79")
    ax.plot([peak["u2"]], [peak["rf2"]], "o", ms=5, color="#c00000")
    ax.annotate(
        f"peak RF2={peak['rf2']:.4f} kN\nu2={peak['u2']:.6f} mm",
        (peak["u2"], peak["rf2"]),
        textcoords="offset points",
        xytext=(10, 6),
        fontsize=8,
        color="#c00000",
    )
    ax.plot([terminal["u2"]], [terminal["rf2"]], "s", ms=4, color="#404040")
    ax.annotate(
        f"terminal RF2={terminal['rf2']:.4f} kN ({ratio:.3f}% of peak)\nu2={terminal['u2']:.6f} mm",
        (terminal["u2"], terminal["rf2"]),
        textcoords="offset points",
        xytext=(-150, 26),
        fontsize=8,
        color="#404040",
    )
    ax.set_xlabel("u2 [mm]")
    ax.set_ylabel("RF2 [kN]")
    ax.set_title(
        "Method A Case 3 1430273 (longq, Exit 0, 09:50:29)\n"
        f"accepted increments, severed {ratio:.3f}% of peak"
    )
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"fig_method_a_case3_1430273_curve.{ext}", dpi=200)
    plt.close(fig)
    print(json.dumps({"peak": peak, "terminal": terminal, "terminal_pct_of_peak": ratio}, indent=2))


if __name__ == "__main__":
    main()
