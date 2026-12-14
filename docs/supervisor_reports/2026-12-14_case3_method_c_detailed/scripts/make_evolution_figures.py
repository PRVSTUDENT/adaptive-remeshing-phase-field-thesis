"""Evolution + corrected gate/RF figures from audited NPZs and RP histories (read-only inputs).

Outputs (PDF+PNG) in ../figures/:
  fig_evolution_panels.pdf   - terminal element-mean SDV1 contours for selected cycles
  fig_gates_corrected.pdf    - recorded mixed-load vs matched-load gates, element counts
  fig_issue1_curves.pdf      - donor/receiver RF-U curves around Cycle 1 with the 3 states
  fig_cycle22_complete_rfu.pdf - full terminals + C19-C23 zoom (verified values)
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PolyCollection

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.abspath(os.path.join(HERE, ".."))
DATA = os.path.join(BASE, "data")
FIG = os.path.join(BASE, "figures")
TAB = os.path.join(BASE, "tables")
ROOT = os.path.abspath(os.path.join(BASE, "..", "..", ".."))
NET = "#1f4e79"
plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.25,
                     "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, name + ".pdf"))
    fig.savefig(os.path.join(FIG, name + ".png"), dpi=300)
    plt.close(fig)
    print("fig", name)


def load_state(c):
    z = np.load(os.path.join(DATA, "cycle%02d_audit.npz" % c), allow_pickle=False)
    nlabels = [int(x) for x in z["nlabels"]]
    npos = {l: i for i, l in enumerate(nlabels)}
    coords = z["ncoords"]
    conn = {}
    for lab, typ, row in zip([int(x) for x in z["econ_labels"]],
                             [str(x) for x in z["econ_types"]], z["econ_conn"]):
        n = 3 if typ == "CPE3" else 4
        conn[lab] = [int(x) for x in row[:n] if int(x) in npos]
    keys = [k for k in z.files if k.startswith("term_") and k.endswith("_SDV1_mean")]
    # last step by step number
    def stepnum(k):
        s = k[len("term_"):-len("_SDV1_mean")]
        dig = "".join(ch for ch in s if ch.isdigit())
        return int(dig[0]) if dig else 99
    keys.sort(key=stepnum)
    tag = keys[-1][len("term_"):-len("_SDV1_mean")]
    labs = [int(x) for x in z["term_%s_SDV1_labels" % tag]]
    vals = z["term_%s_SDV1_mean" % tag]
    dmean = {l: float(v) for l, v in zip(labs, vals)}
    return coords, npos, conn, dmean, tag


def fig_evolution():
    cycles = [0, 2, 5, 10, 15, 18, 19, 20, 21, 22]
    fig, axes = plt.subplots(2, 5, figsize=(15, 7.2), squeeze=False)
    for ax, c in zip(axes.ravel(), cycles):
        coords, npos, conn, dmean, tag = load_state(c)
        polys = []
        vals = []
        for eid, ns in conn.items():
            if eid in dmean and len(ns) >= 3:
                polys.append([coords[npos[n]] for n in ns])
                vals.append(dmean[eid])
        pc = PolyCollection(polys, closed=True, cmap="inferno")
        pc.set_clim(0.0, 1.0)
        pc.set_array(np.array(vals))
        pc.set_edgecolor("none")
        pc.set_linewidths(0.05)
        ax.add_collection(pc)
        ax.set_xlim(0, 65)
        ax.set_ylim(0, 120)
        ax.set_aspect("equal")
        ax.set_title("C%d (%s), %d el." % (c, tag, len(conn)), fontsize=9)
        ax.set_xlabel("x [mm]", fontsize=8)
        ax.set_ylabel("y [mm]", fontsize=8)
    cax = fig.add_axes([0.925, 0.18, 0.015, 0.64])
    fig.colorbar(pc, cax=cax, label="Element-mean SDV1 damage (0-1; >1 saturates)")
    fig.suptitle("Historical crack evolution (job 1425070): authentic element-mean SDV1, undeformed mesh", fontsize=12)
    save(fig, "fig_evolution_panels")


def fig_gates_corrected():
    rows = list(csv_rows())
    ks = [r["gate_cycle"] for r in rows]
    mixed = [r["recorded_mixed_pct"] for r in rows]
    matched = [r["matched_pct"] if r["matched_pct"] is not None else np.nan for r in rows]
    classes = [r["class"] for r in rows]
    fig, axes = plt.subplots(2, 1, figsize=(11, 6.4), sharex=True)
    ax = axes[0]
    ax.axhspan(-5, 5, color="#cfe8cf", alpha=0.7, label="+-5% band")
    ax.plot(ks, mixed, "o-", ms=3.5, lw=1.1, color="#888888", label="Recorded (mixed-load) gate")
    mp = np.array(matched, dtype=float)
    ok = np.array([c == "PASS" for c in classes])
    nz = np.array([c.startswith("NEAR_ZERO") for c in classes])
    fl = np.array([c == "FAIL" for c in classes])
    ax.plot(np.array(ks)[ok], mp[ok], "s", ms=6, color="#1a7a1a", label="Matched-load PASS (21)")
    ax.plot(np.array(ks)[fl], mp[fl], "X", ms=9, color="#c0392b", label="Matched-load FAIL (1: C22)")
    ax.plot(np.array(ks)[nz], mp[nz], "^", ms=5, color="#7a5ea8", label="Near-zero force, relative gate N/A (38)")
    ax.set_ylabel("Delta F [%]")
    ax.set_title("Corrected 60-cycle audit: recorded mixed-load vs matched-load force gates (donor at receiver hold displacement)")
    ax.legend(fontsize=8, ncol=2)
    ax.set_ylim(-100, 30)
    ax2 = axes[1]
    import csv as _csv
    mets = json.load(open(os.path.join(ROOT, "results", "validation", "cost_analysis_extended", "case3_method_c_metrics.json")))
    els = [r["physical_elements"] for r in mets["per_cycle_metrics"]]
    ax2.plot([r["cycle"] for r in mets["per_cycle_metrics"]], els, "o-", ms=3, color=NET)
    ax2.set_ylabel("Elements")
    ax2.set_xlabel("Cycle")
    ax2.set_title("Physical element count per cycle (4,671 -> 26,611; unchanged from C21 onward)")
    save(fig, "fig_gates_corrected")


def csv_rows():
    import csv
    with open(os.path.join(TAB, "gate_audit_60cycle.csv")) as f:
        for r in csv.DictReader(f):
            r["gate_cycle"] = int(r["gate_cycle"])
            r["recorded_mixed_pct"] = float(r["recorded_mixed_pct"])
            r["matched_pct"] = float(r["matched_pct"]) if r["matched_pct"] not in ("", "None") else None
            yield r


def fig_issue1_curves():
    hist = {r["cycle"]: r for r in json.load(open(os.path.join(DATA, "rp_history_all_cycles.json")))}
    def series(c):
        rows = []
        for sname, sdata in hist[c]["steps"].items():
            for fr in sdata["frames"]:
                u, f = fr.get("U_RP"), fr.get("RF_RP")
                if u and f:
                    rows.append((float(u[1]), float(f[1])))
        return sorted(rows)
    fig, ax = plt.subplots(figsize=(8.2, 5.0))
    for c, lab, col in ((0, "Donor coarse (4,671 el.), job 1425070 Cycle 0", NET),
                        (1, "Receiver Cycle 1 (6,825 el.)", "#b0503c")):
        s = series(c)
        ax.plot([r[0] for r in s], [r[1] for r in s], "o-", ms=3.5, lw=1.3, color=col, label=lab)
    ax.plot([0.05611011013388634], [4.241979122161865], "*", ms=16, color=NET, mec="k")
    ax.annotate("Donor terminal\n0.05611 mm, 4.241979 kN", (0.05611, 4.242), xytext=(0.052, 4.32), fontsize=9,
                arrowprops=dict(arrowstyle="->", color=NET))
    ax.plot([0.05000000074505806], [3.928812265396118], "s", ms=8, color=NET, mec="k")
    ax.annotate("Donor matched load\n0.05000 mm, 3.928812 kN", (0.05, 3.929), xytext=(0.030, 4.15), fontsize=9,
                arrowprops=dict(arrowstyle="->", color=NET))
    ax.plot([0.05000000074505806], [3.7614338397979736], "X", ms=9, color="#b0503c", mec="k")
    ax.annotate("Receiver hold\n0.05000 mm, 3.761434 kN", (0.05, 3.761), xytext=(0.030, 3.30), fontsize=9,
                arrowprops=dict(arrowstyle="->", color="#b0503c"))
    ax.axhline(3.928812265396118 * 0.95, color="gray", ls="--", lw=0.8)
    ax.axhline(3.928812265396118 * 1.05, color="gray", ls="--", lw=0.8)
    ax.text(0.001, 3.928812265396118 * 1.05 + 0.03, "+-5% of matched donor (dashed)", fontsize=8, color="gray")
    ax.set_xlabel("RP displacement u2 [mm]")
    ax.set_ylabel("RF2 [kN]")
    ax.set_title("Issue 1 decomposition: mixed-load (-11.33%) vs matched-load (-4.26%)")
    ax.legend(fontsize=9)
    ax.set_xlim(0, 0.064)
    save(fig, "fig_issue1_curves")


def fig_c22_rfu():
    mets = json.load(open(os.path.join(ROOT, "results", "validation", "cost_analysis_extended", "case3_method_c_metrics.json")))
    pc = mets["per_cycle_metrics"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), gridspec_kw={"width_ratios": [1.5, 1]})
    ax = axes[0]
    ax.plot([r["terminal_u2_mm"] for r in pc], [r["terminal_rf2_kn"] for r in pc], "o-", ms=3, color=NET)
    ax.set_xlabel("Terminal u2 [mm]")
    ax.set_ylabel("Terminal RF2 [kN]")
    ax.set_title("All cycle terminals (job 1425070)")
    ax2 = axes[1]
    sel = [r for r in pc if 17 <= r["cycle"] <= 25]
    ax2.plot([r["terminal_u2_mm"] for r in sel], [r["terminal_rf2_kn"] for r in sel], "o-", ms=5, color=NET, label="Cycle terminals")
    ax2.plot([0.27179256081581116], [0.4573776125907898], "*", ms=14, color=NET, mec="k")
    ax2.annotate("C21 terminal\n0.271793, 0.457378", (0.271793, 0.457378), xytext=(0.2720, 0.52), fontsize=8,
                 arrowprops=dict(arrowstyle="->", color=NET))
    ax2.plot([0.2718000113964081], [0.036442842334508896], "X", ms=9, color="#c0392b", mec="k")
    ax2.annotate("C22 hold inc1\n0.271800, 0.036443", (0.271800, 0.036443), xytext=(0.2720, 0.16), fontsize=8,
                 arrowprops=dict(arrowstyle="->", color="#c0392b"))
    ax2.plot([0.27179256081581116], [0.0049088086], "+", ms=11, color="darkorange", mew=2)
    ax2.annotate("S01 diagnostic\n0.004909 (different exp.)", (0.271793, 0.004909), xytext=(0.2685, 0.10), fontsize=8,
                 arrowprops=dict(arrowstyle="->", color="darkorange"))
    ax2.set_xlabel("u2 [mm]")
    ax2.set_ylabel("RF2 [kN]")
    ax2.set_title("Zoom: Cycles 17-25 + S01 marker")
    ax2.legend(fontsize=8)
    save(fig, "fig_cycle22_complete_rfu")


if __name__ == "__main__":
    fig_evolution()
    fig_gates_corrected()
    fig_issue1_curves()
    fig_c22_rfu()
    print("figures done")
