#!/usr/bin/env python3
"""Figures for the Case 2 R125 NOLS smaller-step sequence (C01-C07) and C06 hole-rim breach.

Outputs:
- figures/fig_c2_r125_nols_sequence.png/.pdf       : tip-to-rim, RF2_end, element count, hold continuity
- figures/fig_c2_r125_nols_crack_meshes.png/.pdf   : authentic element-damage contours + mesh at C03/C04/C05C/C06
"""
from __future__ import annotations

import gzip
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
import numpy as np
from matplotlib.patches import Circle

THIS = Path(__file__).resolve().parent
ROOT = THIS.parents[2]
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
for p in (str(ROOT), str(THIS), str(V2)):
    if p not in sys.path:
        sys.path.insert(0, p)
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402

FIG = THIS / "figures"
FIG.mkdir(parents=True, exist_ok=True)
METRICS = THIS / "C2_R125_NOLS_CYCLE_METRICS.json"
PKG_BASE = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"

CYCLE_INP = {
    "C03_R125_NOLS": PKG_BASE / "P1_case2_c03_exp5_r2_r125_nols_u0058_entryq/solve/PK_C2_C03_R125_NOLS_U0058.inp",
    "C04_R125_NOLS": PKG_BASE / "P1_case2_c04_exp5_r2_r125_nols_u0061_entryq/solve/PK_C2_C04_R125_NOLS_U0061.inp",
    "C05C_R125_NOLS_HOLD_DIAGNOSTIC": PKG_BASE / "P1_case2_c05c_exp5_r2_r125_nols_u0064_entryq/solve/PK_C2_C05C_R125_NOLS_U0064.inp",
    "C06_R125_NOLS_HOLD_DIAGNOSTIC": PKG_BASE / "P1_case2_c06_exp5_r2_r125_nols_u0067_entryq/solve/PK_C2_C06_R125_NOLS_U0067.inp",
}


def load_terminal_damage(ev_dir: Path, inp: Path):
    mesh = sixg.parse_case1_inp_mesh(inp)
    dat = next(ev_dir.glob("*.dat"))
    incs = sixg.g0a.parse_dat_increments(dat)
    odb = json.loads(gzip.decompress((ev_dir / "odb_extract.json.gz").read_bytes()))
    fr = odb["steps"][1]["frames"][-1]
    inc = int(fr["increment"])
    rec = incs[(2, inc)]
    dn = {int(n): float(v[2]) for n, v in rec["phys"].items()}
    nphys = len(mesh["quads"]) + len(mesh["tris"]); dummy = 2 * nphys
    gpv = {}
    for r in fr["sdvs"]["SDV1"]:
        eid = int(r[0]) - dummy
        if eid in mesh["quads"] or eid in mesh["tris"]:
            gpv[eid] = max(gpv.get(eid, 0.0), float(r[2]))
    return mesh, dn, gpv, float(rec["rp"]["u2"]), float(rec["rp"]["rf2"])


def panel_sequence(cycles):
    names = ["C00"] + [c["label"].split("_")[0] for c in cycles]
    rim = [0.112132] + [float(c["tip_to_hole_rim_mm"]) for c in cycles]
    rf2 = [0.5900127863060287] + [float(c["rf2_end_kN"]) for c in cycles]
    elems = [2906] + [int(c["elems"]) for c in cycles]
    rf2j = [None] + [float(c["rf2_hold_end_jump_pct"]) for c in cycles]
    x = np.arange(len(names))

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.2), dpi=200)
    ax = axes[0, 0]
    ax.plot(x, rim, "o-", color="#1f77b4")
    for xi, v in zip(x, rim):
        ax.annotate(f"{v:.4f}", (xi, v), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=7.5)
    ax.axhline(0.0, color="gray", ls="--", lw=0.8)
    ax.set_title("Tip-to-hole-rim distance (node d>=0.5 nearest hole)")
    ax.set_xticks(x); ax.set_xticklabels(names, rotation=30, fontsize=8)
    ax.set_ylabel("distance (mm)"); ax.grid(alpha=0.25)

    ax = axes[0, 1]
    ax.plot(x, rf2, "s-", color="#d62728")
    for xi, v in zip(x, rf2):
        ax.annotate(f"{v:.3f}", (xi, v), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=7.5)
    ax.set_title("Step-2 terminal reaction force RF2 (kN)")
    ax.set_xticks(x); ax.set_xticklabels(names, rotation=30, fontsize=8)
    ax.set_ylabel("RF2 (kN)"); ax.grid(alpha=0.25)

    ax = axes[1, 0]
    ax.bar(x, elems, color="#2ca02c", alpha=0.85)
    ax.set_title("Receiver mesh element count (Q4+T3, 0 hanging ties)")
    ax.set_xticks(x); ax.set_xticklabels(names, rotation=30, fontsize=8)
    ax.set_ylabel("elements"); ax.grid(alpha=0.25, axis="y")

    ax = axes[1, 1]
    xs = np.arange(1, len(names))
    vals = [v for v in rf2j[1:]]
    cols = ["#1f77b4" if abs(v) <= 5.0 else "#d62728" for v in vals]
    ax.bar(xs, vals, color=cols, alpha=0.88)
    ax.axhspan(-5, 5, color="green", alpha=0.08)
    ax.axhline(0, color="k", lw=0.8)
    for xi, v in zip(xs, vals):
        ax.annotate(f"{v:+.2f}", (xi, v), textcoords="offset points", xytext=(0, 5 if v >= 0 else -11),
                    ha="center", fontsize=7.5)
    ax.set_title("Step-1 Hold-end RF2 continuity vs donor (%) [red: |.|>5%]")
    ax.set_xticks(xs); ax.set_xticklabels(names[1:], rotation=30, fontsize=8)
    ax.set_ylabel("RF2 jump (%)"); ax.grid(alpha=0.25, axis="y")

    fig.suptitle("Method C Case 2 - EXP_V5_R2 R125 NOLS smaller-step sequence C00->C07 (HND-020 continuation, 2026-12-17)",
                 fontsize=11.5)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig_c2_r125_nols_sequence.{ext}", bbox_inches="tight")
    plt.close(fig)


def panel_meshes(cycles):
    want = ["C03_R125_NOLS", "C04_R125_NOLS", "C05C_R125_NOLS_HOLD_DIAGNOSTIC", "C06_R125_NOLS_HOLD_DIAGNOSTIC"]
    by_label = {c["label"]: c for c in cycles}
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 9.0), dpi=200)
    for ax, lab in zip(axes.ravel(), want):
        c = by_label[lab]
        mesh, dn, gpv, u2, rf2 = load_terminal_damage(Path(c["ev_dir"]), CYCLE_INP[lab])
        nodes = mesh["nodes"]; quads = mesh["quads"]; tris = mesh["tris"]
        pts = []
        nid_to_idx = {}
        for nid, xy in nodes.items():
            nid_to_idx[nid] = len(pts); pts.append(xy)
        tri_idx = []; vals = []
        for eid, conn in quads.items():
            a, b, cc, d = (nid_to_idx[n] for n in conn)
            tri_idx.append([a, b, cc]); vals.append(gpv.get(eid, 0.0))
            tri_idx.append([a, cc, d]); vals.append(gpv.get(eid, 0.0))
        for eid, conn in tris.items():
            a, b, cc = (nid_to_idx[n] for n in conn)
            tri_idx.append([a, b, cc]); vals.append(gpv.get(eid, 0.0))
        pts = np.array(pts, dtype=float)
        tri = mtri.Triangulation(pts[:, 0], pts[:, 1], np.array(tri_idx, dtype=int))
        im = ax.tripcolor(tri, facecolors=np.array(vals), cmap="inferno", vmin=0.0, vmax=1.0, shading="flat", linewidth=0.0)
        # mesh edges (thin)
        ax.triplot(tri, color="k", lw=0.08, alpha=0.25)
        ax.add_patch(Circle((0.65, 0.65), 0.10, fill=False, edgecolor="cyan", lw=1.5))
        tx, ty = c["tip_xy_mm"]
        ax.plot([tx], [ty], marker="*", ms=13, color="#00ff88", mec="k", mew=0.6)
        ax.set_xlim(0.42, 0.72); ax.set_ylim(0.40, 0.72)
        ax.set_aspect("equal")
        ax.set_title(f"{lab.split('_')[0]}  elems={c['elems']}  u2={u2:.4f}  RF2={rf2:.3f} kN\n"
                     f"max_d_end={c['max_d_end']:.4f}  rim_dist={c['tip_to_hole_rim_mm']:.4f} mm  heal={c['d_healing_count']}",
                     fontsize=8.8)
        ax.set_xlabel("x (mm)", fontsize=8); ax.set_ylabel("y (mm)", fontsize=8)
        ax.tick_params(labelsize=7)
    fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.75, label="element damage (max GP SDV1, authentic)")
    fig.suptitle("Case 2 R125 NOLS: authentic terminal element-damage contours on conforming Q4+T3 meshes (zoom near notch tip + hole)",
                 fontsize=11)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig_c2_r125_nols_crack_meshes.{ext}", bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    cycles = json.loads(METRICS.read_text(encoding="utf-8"))["cycles"]
    panel_sequence(cycles)
    panel_meshes(cycles)
    print("WROTE figures:", [p.name for p in sorted(FIG.glob("fig_c2_r125_nols_*"))])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
