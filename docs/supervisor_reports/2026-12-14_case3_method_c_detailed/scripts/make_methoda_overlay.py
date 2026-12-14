import csv, json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(BASE, "..", "..", ".."))
FIG = os.path.join(BASE, "figures")
DATA = os.path.join(BASE, "data")
NET = "#1f4e79"
plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.25,
                     "axes.spines.top": False, "axes.spines.right": False})

def load_rfu(path):
    rows = list(csv.reader(open(path)))
    hdr = [h.strip() for h in rows[0]]
    ui = next(i for i, h in enumerate(hdr) if "u2" in h.lower() or h.lower() == "u")
    fi = next(i for i, h in enumerate(hdr) if "rf" in h.lower())
    u, f = [], []
    for r in rows[1:]:
        try:
            u.append(float(r[ui])); f.append(float(r[fi]))
        except Exception:
            pass
    return np.array(u), np.array(f)

def main():
    hist = {r["cycle"]: r for r in json.load(open(os.path.join(DATA, "rp_history_all_cycles.json")))}
    # Method C donor+receiver stitched terminals are in metrics; use frame-level donor C0 + C1 for early range
    mets = json.load(open(os.path.join(ROOT, "results", "validation", "cost_analysis_extended", "case3_method_c_metrics.json")))
    mc_u = [r["terminal_u2_mm"] for r in mets["per_cycle_metrics"]]
    mc_f = [r["terminal_rf2_kn"] for r in mets["per_cycle_metrics"]]
    a_u, a_f = load_rfu(os.path.join(ROOT, "models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case3/PK_F1859_J2_C3_rf_u.csv"))
    r_u, r_f = load_rfu(os.path.join(ROOT, "models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/ref_solve_case3/PK_F1859_REF_C3_rf_u.csv"))
    fig, ax = plt.subplots(figsize=(8.2, 5.0))
    ax.plot(mc_u, mc_f, "o-", ms=3, color=NET, label="Method C 1425070 cycle terminals (60 cycles to severance)")
    ax.plot(a_u, a_f, "-", color="#b0503c", lw=1.4, label="Method A F1859_J2_C3 (45,009 el., job 1424426, Exit 1 at u2=0.056)")
    ax.plot(r_u, r_f, "--", color="#777777", lw=1.2, label="Fixed ref F1859_REF_C3 (12,110 el., job 1424422, Exit 1)")
    ax.plot([0.27179256081581116], [0.4573776125907898], "*", ms=13, color=NET, mec="k")
    ax.annotate("C21 terminal\n0.457378 kN", (0.271793, 0.457378), xytext=(0.19, 0.9), fontsize=9,
                arrowprops=dict(arrowstyle="->", color=NET))
    ax.set_xlabel("RP displacement u2 [mm]")
    ax.set_ylabel("RF2 [kN]")
    ax.set_title("Method A / fixed-mesh stall at initiation vs Method C severance (early range inset by markers)")
    ax.legend(fontsize=8.5)
    ax.set_ylim(-0.2, 4.8)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig_methoda_overlay.pdf"))
    fig.savefig(os.path.join(FIG, "fig_methoda_overlay.png"), dpi=300)
    print("overlay done rows A=%d R=%d" % (len(a_u), len(r_u)))

if __name__ == "__main__":
    main()
