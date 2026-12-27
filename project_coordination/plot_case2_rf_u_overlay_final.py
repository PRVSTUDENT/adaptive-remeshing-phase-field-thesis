import csv
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

autodrv = r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1"


def col(path, ucol, fcol):
    rows = list(csv.reader(open(path, encoding="utf-8", errors="ignore")))
    h = [x.strip() for x in rows[0]]
    ui = h.index(ucol)
    fi = h.index(fcol)
    us, fs = [], []
    for r in rows[1:]:
        try:
            us.append(float(r[ui]))
            fs.append(float(r[fi]))
        except Exception:
            continue
    return us, fs


new_u, new_f = col(r"project_coordination/logs/c2r3_final_rf_u.csv", "u2_mm", "rf2_kn")
orig_u, orig_f = col(r"results/validation/normal_baseline_20261218/rf_u_export_20261224/normal_case2_1430228_rf_u.csv", "u2_mm", "rf2_kn")
fresh_u, fresh_f = col(os.path.join(autodrv, "C2_FRESH_V21DISC4L0_RFu_donor_cycles1_23_20261223.csv"), "u2_mm", "rf2_kN")
imp_u, imp_f = col(os.path.join(autodrv, "c2_failed_1431571_harvest_20261226", "C2_V21DISC6L0_FAILED1431571_RF_u_FROM_ZERO_20261226.csv"), "u2_mm", "rf2_kN")

hist = list(csv.DictReader(open(os.path.join(autodrv, "autonomous_driver_v1_evidence", "case2_real_v21", "full_history.csv"), encoding="utf-8", errors="ignore")))
rows = []
for r in hist:
    try:
        u = float(r.get("u2_end_mm") or "")
        f = float(r.get("rf2_end_kN") or "")
    except Exception:
        continue
    rows.append((r.get("seq"), r.get("status"), r.get("kind"), u, f))
rows.sort(key=lambda x: int(x[0]) if x[0] and x[0].isdigit() else 0)
acc = [(u, f) for _, st, kind, u, f in rows if st == "ACCEPTED"]
inc_u = [0.0] + [u for u, f in acc]
inc_f = [0.0] + [f for u, f in acc]
allmax = max(rows, key=lambda x: x[4])
print("thesis history rows", len(rows), "accepted", len(acc), "max_all", allmax, "max_accepted", max(acc, key=lambda x: x[1]))
for name, u, f in (("new_fixed", new_u, new_f), ("orig_fixed", orig_u, orig_f), ("fresh_incremental", fresh_u, fresh_f), ("improved_autodrive", imp_u, imp_f), ("thesis_incremental", inc_u, inc_f)):
    i = max(range(len(f)), key=lambda k: f[k])
    print(name, "n", len(u), "peak", (u[i], f[i]), "end", (u[-1], f[-1]))

fig, ax = plt.subplots(figsize=(9.8, 6.5), dpi=220)
ax.plot(new_u, new_f, color="#1f4e9c", linewidth=2.0, label="Case 2 fixed 1431472 (clean, Exit 0): max 0.544716 kN")
ax.plot(orig_u, orig_f, color="#7f7f7f", linewidth=1.2, linestyle="--", label="Original Case 2 fixed 1430228 (36 h truncated): max 0.544716 kN")
ax.plot(inc_u, inc_f, color="#d95f02", linewidth=1.5, marker="o", markersize=2.5, label="Current thesis incremental Case 2 (V21): max 0.640172 kN")
ax.plot(fresh_u, fresh_f, color="#1b9e77", linewidth=1.5, linestyle=":", label="Case 2 fresh V21DISC4L0 backup (severed): max 0.542082 kN")
ax.plot(imp_u, imp_f, color="#7570b3", linewidth=1.4, linestyle="-.", label="Case 2 improved autodrive progress (1431571, failed c2): max 0.520693 kN")
ax.set_xlabel("u2 (mm)")
ax.set_ylabel("RF2 (kN)")
ax.set_xlim(left=0)
ax.set_ylim(bottom=0)
ax.grid(True, alpha=0.25)
ax.legend(fontsize=7.6, loc="upper right")
fig.tight_layout()
out = r"figures/normal_baseline_r3/case2_rf_u_overlay_r3final_vs_original_thesisincremental_autodrive_20261227.png"
fig.savefig(out, bbox_inches="tight")
fig.savefig(out.replace(".png", ".pdf"), bbox_inches="tight")
plt.close(fig)
print("saved", out)
