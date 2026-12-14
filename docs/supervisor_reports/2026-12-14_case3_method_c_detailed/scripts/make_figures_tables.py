"""Generate report figures (PDF+PNG) and CSV tables from archived evidence only.

Sources (read-only): cost_analysis_extended metrics JSON, C21/C22 NPZs + decks,
factorial V1/V2/V3 results JSONs, T2/F1852/V3/F02/F04/F06 JSONs, S01 SDV/U extracts,
local coarse/C1 remote decks for Issue-1 mesh panels. No new simulations.
Outputs -> ../figures/, ../tables/. Every figure records extrema in caption text in LaTeX.
"""
import csv
import json
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.collections import PolyCollection
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(BASE, "..", "..", ".."))
FIG = os.path.join(BASE, "figures")
TAB = os.path.join(BASE, "tables")
os.makedirs(FIG, exist_ok=True)
os.makedirs(TAB, exist_ok=True)
INV = os.path.join(ROOT, "results", "validation", "case3_c22_parallel_investigation")
NET = "#1f4e79"
plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.25,
                     "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, name + ".pdf"))
    fig.savefig(os.path.join(FIG, name + ".png"), dpi=300)
    plt.close(fig)
    print("fig", name)


def parse_nodes(deck):
    nodes = {}
    mode = None
    for line in open(deck, errors="replace"):
        s = line.strip()
        if s.startswith("*"):
            mode = "node" if s.upper().startswith("*NODE") else mode
            if s.upper().startswith("*ELEMENT"):
                mode = None
            continue
        if mode == "node":
            p = [x.strip() for x in s.split(",")]
            if len(p) >= 3 and p[0].isdigit():
                nodes[int(p[0])] = (float(p[1]), float(p[2]))
    return nodes


def parse_elems(deck, want_q, want_t):
    q, t, mode = {}, {}, None
    for line in open(deck, errors="replace"):
        s = line.strip()
        if s.startswith("*"):
            u = s.upper()
            if u.startswith("*ELEMENT"):
                mode = "q" if want_q in u else ("t" if want_t in u else None)
            else:
                mode = None
            continue
        if mode:
            p = [x.strip() for x in s.split(",")]
            if p and p[0].lstrip("-").isdigit():
                conn = [int(x) for x in p[1:] if x]
                (q if mode == "q" else t)[int(p[0])] = conn
    return q, t


def polys(nodes, conn):
    return [[nodes[n] for n in c] for c in conn.values() if all(n in nodes for n in c)]


def draw_mesh(ax, nodes, q, t, title, lw=0.15):
    for coll, fc, ec in ((polys(nodes, q), "none", "#888888"), (polys(nodes, t), "none", "#b0503c")):
        ax.add_collection(PolyCollection(coll, closed=True, facecolor=fc, edgecolor=ec, linewidths=lw))
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("y [mm]")


# ---------- Fig: geometry + holes/notch (coarse deck nodes + analytic hole circles) ----------
def fig_geometry():
    deck = os.path.join(ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_COARSE_JOB1.inp")
    nodes = parse_nodes(deck)
    fig, ax = plt.subplots(figsize=(7.2, 6.4))
    xs = [p[0] for p in nodes.values()]; ys = [p[1] for p in nodes.values()]
    ax.scatter(xs, ys, s=1.5, color="#999999", linewidths=0)
    for (cx, cy, r, lab) in [(36.5, 51.0, 10.0, "central hole r=10"), (20, 20, 5, "lower pin r=5"), (20, 100, 5, "upper pin r=5")]:
        ax.add_patch(plt.Circle((cx, cy), r, fill=False, ec=NET, lw=1.6))
        ax.annotate(lab, (cx + r * 0.72, cy + r * 0.72), fontsize=9, color=NET)
    ax.plot([0, 10], [70, 70], color="#c0392b", lw=3, solid_capstyle="butt")
    ax.annotate("initial edge notch\na=10 mm, tip (10,70)", (10.5, 72), fontsize=9, color="#c0392b")
    ax.annotate("u2 prescribed at RP (20,100);\nupper hole tied by 16 x EQUATION", (27, 108), fontsize=9, color="#333333")
    ax.set_xlim(-2, 67); ax.set_ylim(-2, 122); ax.set_aspect("equal")
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    ax.set_title("Case 3 specimen: 65 x 120 mm plate, three holes, edge notch (coarse-mesh nodes)")
    save(fig, "fig_geometry")


# ---------- Metrics-driven figures ----------
def load_metrics():
    p = os.path.join(ROOT, "results", "validation", "cost_analysis_extended", "case3_method_c_metrics.json")
    return json.load(open(p))


def fig_rfu():
    m = load_metrics()
    pc = m["per_cycle_metrics"]
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    u = [r["terminal_u2_mm"] for r in pc]; f = [r["terminal_rf2_kn"] for r in pc]
    ax.plot(u, f, "o-", ms=3.5, lw=1.2, color=NET, label="Cycle terminal (RF2, u2), job 1425070")
    ax.annotate("peak 4.332 kN\nCycle 0 @0.0561", (0.0561, 4.332), textcoords="offset points", xytext=(10, -34), fontsize=9,
                arrowprops=dict(arrowstyle="->", color="#333333"))
    c22 = [r for r in pc if r["cycle"] == 22][0]
    ax.annotate(f"Cycle 22 terminal {c22['terminal_rf2_kn']:.4f} kN\n@ {c22['terminal_u2_mm']:.4f} mm", (c22["terminal_u2_mm"], c22["terminal_rf2_kn"]),
                textcoords="offset points", xytext=(-150, 30), fontsize=9, arrowprops=dict(arrowstyle="->", color="#c0392b"))
    ax.set_xlabel("terminal applied displacement u$_2$ [mm]")
    ax.set_ylabel("reaction force RF$_2$ [kN]")
    ax.set_title("Historical run 1425070: cycle-terminal RF2 vs u2 (Cycles 0-60)", fontsize=11)
    ax.legend(fontsize=9)
    save(fig, "fig_rfu_full")


def fig_gates_elements():
    m = load_metrics()
    g = m["per_transfer_gates"]
    cyc = [r["cycle"] for r in g]; pct = [r["delta_pct"] for r in g]
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 5.6), sharex=True)
    axes[0].axhspan(-5, 5, color="#2e7d32", alpha=0.12)
    axes[0].axhline(0, color="#333333", lw=0.8)
    for c, p in zip(cyc, pct):
        axes[0].plot([c], [p], "o", ms=4, color="#c0392b" if abs(p) > 5 else NET)
    axes[0].plot(cyc, pct, "-", color="#666666", lw=0.7)
    axes[0].annotate("Cycle 1: -11.33% (mixed-load, see text)", (1, -11.33), xytext=(8, -18), textcoords="offset points", fontsize=9,
                     arrowprops=dict(arrowstyle="->", color="#c0392b"))
    axes[0].annotate("Cycle 22: -92.03%", (22, -92.03), xytext=(8, 6), textcoords="offset points", fontsize=9,
                     arrowprops=dict(arrowstyle="->", color="#c0392b"))
    axes[0].set_ylabel("signed gate\nDeltaF [%]")
    axes[0].set_ylim(-105, 45)
    axes[0].set_title("Recorded (mixed-load) transfer gates and element counts, job 1425070")
    pc = {r["cycle"]: r for r in m["per_cycle_metrics"]}
    cs = sorted(pc)
    axes[1].plot(cs, [pc[c]["physical_elements"] for c in cs], "o-", ms=3, color=NET, lw=1.1)
    axes[1].set_ylabel("elements")
    axes[1].set_xlabel("cycle")
    axes[1].annotate("26,611 from Cycle 21 on", (21, 26611), xytext=(10, -14), textcoords="offset points", fontsize=9)
    save(fig, "fig_gates_elements")


def fig_cycle22_zoom():
    m = load_metrics()
    pc = {r["cycle"]: r for r in m["per_cycle_metrics"]}
    gates = {r["cycle"]: r for r in m["per_transfer_gates"]}
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    cs = list(range(17, 26))
    us = [pc[c]["terminal_u2_mm"] for c in cs]
    ax.plot(us, [pc[c]["terminal_rf2_kn"] for c in cs], "o-", color=NET, lw=1.3, label="cycle terminal RF2")
    ax.plot(us, [pc[c]["peak_rf2_kn"] for c in cs], "s--", ms=4, color="#7a7a7a", label="cycle peak RF2 (= Step-1 hold RF2)")
    for c in (21, 22):
        ax.annotate(f"C{c}", (pc[c]["terminal_u2_mm"], pc[c]["terminal_rf2_kn"]), fontsize=10,
                    xytext=(6, 8), textcoords="offset points")
    ax.annotate("S01 diag. (not historical)", (0.271793, 0.00491),
                xytext=(-150, 42), textcoords="offset points", fontsize=9, color="#c0392b",
                arrowprops=dict(arrowstyle="->", color="#c0392b"))
    ax.plot([0.271793], [0.00490881], "x", ms=11, mew=2.2, color="#c0392b")
    ax.set_xlabel("u$_2$ [mm]")
    ax.set_ylabel("RF$_2$ [kN]")
    ax.set_title("Cycle 22 collapse region, Cycles 17-25 (S01 diagnostic marked x)", fontsize=11)
    ax.legend(fontsize=9)
    save(fig, "fig_cycle22_zoom")


# ---------- Damage contour figures from NPZ ----------
def load_damage():
    a = np.load(os.path.join(INV, "case3_cycle21_authenticated_donor.npz"))
    b = np.load(os.path.join(INV, "case3_cycle22_donor_probe.npz"))
    deck21 = os.path.join(INV, "PK_METHOD_C_CASE3_CYCLE21.inp")
    nodes = parse_nodes(deck21)
    q, t = parse_elems(deck21, "TYPE=U1", "TYPE=U3")

    def cmap(ids, vals):
        return {int(e): float(v) for e, v in zip(ids, vals)}

    d21 = {}
    d21.update(cmap(a["q_eids"], a["dmean_q"]))
    d21.update(cmap(a["t_eids"], a["dmean_t"]))
    d22 = {}
    for e, gp in zip(b["q_eids"], b["d_gp_quad"]):
        d22[int(e) - 53222] = float(np.mean(gp))
    for e, v in zip(b["t_eids"], b["d_gp_tri"]):
        d22[int(e) - 53222] = float(v)
    return nodes, q, t, d21, d22


def contour_panel(ax, nodes, q, t, dmap, title, vmax=1.0, vmin=0.0, cmap="inferno"):
    polys_, vals = [], []
    for conn in (q, t):
        for eid, c in conn.items():
            if eid in dmap and all(n in nodes for n in c):
                polys_.append([nodes[n] for n in c])
                vals.append(dmap[eid])
    pc = PolyCollection(polys_, closed=True, cmap=cmap, edgecolor="none", linewidths=0)
    pc.set_array(np.array(vals))
    pc.set_clim(vmin, vmax)
    ax.add_collection(pc)
    ax.set_xlim(-1, 66); ax.set_ylim(-1, 121); ax.set_aspect("equal")
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    return pc


def fig_damage():
    nodes, q, t, d21, d22 = load_damage()
    # S01 receiver element-mean SDV1 from forensic extract
    s01 = {}
    spath = os.path.join(INV, "forensics_v3", "S01_SDV.csv.txt")
    dd = {e: d22[e] - d21[e] for e in d21 if e in d22}
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 5.2))
    pc = contour_panel(axes[0], nodes, q, t, d21, "C21 end (Step-2 inc7)\nelement-mean SDV1, d=D_AVG")
    contour_panel(axes[1], nodes, q, t, d22, "C22 historical hold inc1\n(element-mean SDV1)")
    pc3 = contour_panel(axes[2], nodes, q, t, dd, "Delta d = C22H - C21\nrange [-0.061, +0.345]",
                        vmax=0.35, vmin=-0.07, cmap="RdBu_r")
    fig.subplots_adjust(left=0.05, right=0.82, wspace=0.40)
    cax = fig.add_axes([0.885, 0.20, 0.013, 0.58])
    fig.colorbar(pc, cax=cax, label="element-mean damage (left/centre)")
    cax2 = fig.add_axes([0.835, 0.20, 0.013, 0.58])
    fig.colorbar(pc3, cax=cax2, label="Delta d (right)")
    save(fig, "fig_damage_c21_c22")


def fig_ligament():
    nodes, q, t, d21, d22 = load_damage()
    dd = {e: d22[e] - d21[e] for e in d21 if e in d22}
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.6))
    for ax, dm, ttl in ((axes[0], d21, "C21 end: element-mean d"), (axes[1], dd, "Delta d (C22H-C21)")):
        polys_, vals = [], []
        for conn in (q, t):
            for eid, c in conn.items():
                if eid in dm and all(n in nodes for n in c):
                    cen = np.mean([nodes[n] for n in c], axis=0)
                    if 43 <= cen[0] <= 66 and 36 <= cen[1] <= 66:
                        polys_.append([nodes[n] for n in c]); vals.append(dm[eid])
        cmap_name = "inferno" if dm is d21 else "RdBu_r"
        pc = PolyCollection(polys_, closed=True, cmap=cmap_name, edgecolor="none", linewidths=0)
        pc.set_array(np.array(vals))
        if dm is d21:
            pc.set_clim(0, 1)
        else:
            pc.set_clim(-0.07, 0.35)
        ax.add_collection(pc)
        ax.set_xlim(43, 66); ax.set_ylim(36, 66); ax.set_aspect("equal")
        ax.set_title(ttl, fontsize=10); ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    fig.colorbar(pc, ax=axes, fraction=0.03, pad=0.02, label="value")
    save(fig, "fig_ligament_zoom")


def fig_issue1_meshes():
    coarse = os.path.join(ROOT, "results", "validation", "case3_cycle1_exact_replay_prep", "PK_METHOD_C_CASE3_COARSE_JOB1.remote.inp")
    c1 = os.path.join(ROOT, "results", "validation", "case3_cycle1_exact_replay_prep", "PK_METHOD_C_CASE3_CYCLE1.remote.inp")
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 5.0))
    for ax, deck, ttl in ((axes[0], coarse, "Historical donor C0: 4,671 el"), (axes[1], c1, "Historical receiver C1: 6,825 el")):
        nodes = parse_nodes(deck)
        q, t = parse_elems(deck, "TYPE=U1", "TYPE=U3")
        if not q:
            q, t = parse_elems(deck, "TYPE=CPE4", "TYPE=CPE3")
        draw_mesh(ax, nodes, q, t, ttl, lw=0.25)
        ax.set_xlim(-1, 66); ax.set_ylim(-1, 121)
    save(fig, "fig_issue1_meshes")


def fig_residuals():
    def load(p):
        return json.load(open(os.path.join(ROOT, "results", "validation", p)))
    v3 = load("case3_f1852_forward_v3.json")
    f02 = load("case3_f1852_factorial_f02.json")
    f04 = load("case3_f1852_factorial_f04.json")
    f06 = load("case3_f1852_factorial_f06.json")
    print("V3 keys:", list(v3.keys())[:25])
    print("F02 keys:", [k for k in f02.keys() if "sweep" in k.lower() or "hist" in k.lower() or "iter" in k.lower()][:15])
    print("F06 keys:", [k for k in f06.keys() if "iter" in k.lower() or "hist" in k.lower()][:15])

    def extract(obj):
        s = obj.get("sweeps") or obj.get("history") or []
        mech = [r.get("mechanical_inf") for r in s]
        phase = [r.get("phase_stationarity_inf") for r in s]
        return mech, phase

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2))
    for name, obj, color in (("V3 @0.05025 (accepted, 15 sweeps)", v3, "#2e7d32"), ("F02 staggered @0.050375", f02, NET),
                             ("F04 staggered+equil. pred. @0.050375", f04, "#7a4e1f"), ("F06 coupled TR @0.050375", f06, "#c0392b")):
        mech, phase = extract(obj)
        ph = np.array([x if x is not None else np.nan for x in phase], dtype=float)
        axes[0].semilogy(np.arange(1, len(ph) + 1), ph, ".", ms=3.5, color=color, label=name)
        me = np.array([x if x is not None else np.nan for x in mech], dtype=float)
        axes[1].semilogy(np.arange(1, len(me) + 1), me, ".", ms=3.5, color=color, label=name)
    axes[0].axhline(1e-6, color="#c0392b", ls="--", lw=1.2)
    axes[1].axhline(1e-10, color="#c0392b", ls="--", lw=1.2)
    for ax, ylab, ttl in ((axes[0], "phase stationarity ||R$_d$+lambda||$_{\\infty}$ [kN mm]", "Constrained phase residual"),
                          (axes[1], "mechanical residual ||R$_u$||$_{\\infty}$ [kN]", "Mechanical residual")):
        ax.set_xlabel("sweep / iteration")
        ax.set_ylabel(ylab)
        ax.set_title(ttl, fontsize=10)
        ax.legend(fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2)
    fig.suptitle("Issue 3 continuation residuals (archived histories; all points shown)", fontsize=11)
    save(fig, "fig_residuals_issue3")
    print("V3 phase len:", len(extract(v3)[1]), "F02:", len(extract(f02)[1]))


def write_tables():
    m = load_metrics()
    with open(os.path.join(TAB, "table_historical_cycles.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cycle", "elements", "peak_RF2_kN", "terminal_RF2_kN", "terminal_u2_mm", "increments", "iterations"])
        for r in m["per_cycle_metrics"]:
            w.writerow([r["cycle"], r["physical_elements"], r["peak_rf2_kn"], r["terminal_rf2_kn"], r["terminal_u2_mm"], r["increments"], r["iterations"]])
    with open(os.path.join(TAB, "table_transfer_gates.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["gate_cycle", "donor_terminal_RF2_mixedload_basis_kN", "receiver_step1_RF2_kN", "delta_pct_recorded", "passed_recorded",
                    "matched_load_note"])
        for r in m["per_transfer_gates"]:
            note = ("Cycle1 matched-load value -4.2603% (donor @0.050mm RF2=3.928812 kN); recorded -11.3283% is mixed-load"
                    if r["cycle"] == 1 else
                    ("matched-load recomputation NOT available locally (remote ODBs retained on cluster)" if r["cycle"] != 23 else
                     "near-zero-force regime; absolute-force qualifier required"))
            w.writerow([r["cycle"], r["donor_term_rf2_kn"], r["step1_reequilibration_rf2_kn"], r["delta_pct"], r["passed"], note])
    # Factorial tables
    def fact(fname, rows_out):
        d = json.load(open(os.path.join(INV, fname)))
        return d
    v1 = fact("FACTORIAL_RESULTS_V1.json", None)
    v2 = fact("FACTORIAL_V2_RESULTS.json", None)
    v3 = fact("FACTORIAL_V3_RESULTS.json", None)
    print("V1 keys:", list(v1.keys()))
    print("V3 keys:", list(v3.keys()))
    with open(os.path.join(TAB, "factorial_results.json"), "w") as f:
        json.dump({"V1": v1, "V2": v2, "V3": v3}, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    fig_geometry()
    fig_rfu()
    fig_gates_elements()
    fig_cycle22_zoom()
    fig_damage()
    fig_ligament()
    fig_issue1_meshes()
    fig_residuals()
    write_tables()
    print("ALL DONE")
