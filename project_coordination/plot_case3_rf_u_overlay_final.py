import csv
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

autodrv = r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1"


def col(path, ucol, fcol):
    rows = list(csv.reader(open(path)))
    h = [x.strip() for x in rows[0]]
    ui = h.index(ucol)
    fi = h.index(fcol)
    us, fs = [], []
    for r in rows[1:]:
        try:
            u = float(r[ui])
            f = float(r[fi])
        except Exception:
            continue
        us.append(u)
        fs.append(f)
    return us, fs


band8_u, band8_f = col(r"project_coordination/logs/b8_final_rf_u.csv", "u2_mm", "rf2_kn")
inc_u, inc_f = col(os.path.join(autodrv, "C3_V21DISC4L0_R5_RF_u_from_zero_20261224.csv"), "u2_end_mm", "rf2_end_kN")
a_u, a_f = col(os.path.join(autodrv, "c3_peaka_harvest_20261225", "C3_V21DISC4L0_PEAKA_RF_u_from_zero_20261225.csv"), "u2_mm", "rf2_kN")
b_u, b_f = col(os.path.join(autodrv, "c3_peakb_harvest_20261226", "C3_V21DISC6L0_PEAKB_RF_u_from_zero_20261226.csv"), "u2_mm", "rf2_kN")
for name, u, f in (("band8", band8_u, band8_f), ("incremental", inc_u, inc_f), ("A", a_u, a_f), ("B", b_u, b_f)):
    print(name, len(u), "max_rf", max(f), "u_range", min(u), max(u))

fig, ax = plt.subplots(figsize=(9.5, 6.4), dpi=220)
ax.plot(band8_u, band8_f, color="#1f4e9c", linewidth=1.8, label="BAND8 fixed mesh 1431457 (final, Exit 0): max 4.8207 kN")
ax.plot(inc_u, inc_f, color="#8c8c8c", linewidth=1.4, linestyle="--", marker="o", markersize=2.2, label="Thesis incremental R5: max 4.0532 kN")
ax.plot(a_u, a_f, color="#d95f02", linewidth=1.5, label="Variant A peak diagnostic: max 4.5216 kN")
ax.plot(b_u, b_f, color="#1b9e77", linewidth=1.5, linestyle=":", label="Variant B peak diagnostic: max 4.8718 kN")
ax.set_xlabel("u2 (mm)")
ax.set_ylabel("RF2 (kN)")
ax.set_xlim(left=0)
ax.set_ylim(bottom=0)
ax.grid(True, alpha=0.25)
ax.legend(fontsize=8, loc="upper right")
fig.tight_layout()
out = r"figures/normal_baseline_r3/case3_rf_u_overlay_band8_final_vs_incremental_variantA_variantB_20261226.png"
fig.savefig(out, bbox_inches="tight")
fig.savefig(out.replace(".png", ".pdf"), bbox_inches="tight")
plt.close(fig)
print("saved", out)
