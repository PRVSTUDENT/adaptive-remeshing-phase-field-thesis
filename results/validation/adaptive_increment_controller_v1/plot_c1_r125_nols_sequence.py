#!/usr/bin/env python3
"""Figures for the Case 1 R125 NOLS multi-cycle sequence (C01-C08+) toward severance.

Outputs:
- figures/fig_c1_r125_nols_sequence.png/.pdf      : RF2_end, tip x, element count, hold RF2 continuity
- figures/fig_c1_r125_nols_crack_meshes.png/.pdf  : authentic element-damage contours + conforming Q4+T3 meshes
"""
from __future__ import annotations

import glob
import gzip
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
import numpy as np

THIS = Path(__file__).resolve().parent
ROOT = THIS.parents[2]
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
for p in (str(ROOT), str(THIS), str(V2)):
    if p not in sys.path:
        sys.path.insert(0, p)
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402

FIG = THIS / "figures"
FIG.mkdir(parents=True, exist_ok=True)


def load_c1_cycles():
    paths = sorted(glob.glob(str(THIS / "C1_C*_CYCLE_METRICS.json")))
    cycles = [json.loads(Path(p).read_text(encoding="utf-8")) for p in paths]
    cycles.sort(key=lambda c: int(c["cycle"]))
    return cycles


def load_terminal_damage(ev_dir: Path, inp: Path):
    if not ev_dir.is_absolute():
        ev_dir = ROOT / ev_dir
    if not inp.is_absolute():
        inp = ROOT / inp
    mesh = sixg.parse_case1_inp_mesh(inp)
    dat = next(ev_dir.glob("*.dat"))
    incs = sixg.g0a.parse_dat_increments(dat)
    odb = json.loads(gzip.decompress((ev_dir / "odb_extract.json.gz").read_bytes()))
    fr = odb["steps"][1]["frames"][-1]
    inc = int(fr["increment"])
    rec = incs[(2, inc)]
    dn = {int(n): float(v[2]) for n, v in rec["phys"].items()}
    nphys = len(mesh["quads"]) + len(mesh["tris"])
    dummy = 2 * nphys
    gpv = {}
    for r in fr["sdvs"]["SDV1"]:
        eid = int(r[0]) - dummy
        if eid in mesh["quads"] or eid in mesh["tris"]:
            gpv[eid] = max(gpv.get(eid, 0.0), float(r[2]))
    return mesh, dn, gpv, float(rec["rp"]["u2"]), float(rec["rp"]["rf2"])


def panel_sequence(cycles):
    accepted = [c for c in cycles if c.get("gate") == "PASS"]
    names = ["C00"] + [f"C{int(c['cycle']):02d}" for c in accepted]
    rf2 = [0.89275] + [float(c["rf2_end_kN"]) for c in accepted]
    tip_x = [0.5000] + [float(c["tip_xy_mm"][0]) for c in accepted]
    elems = [2906] + [int(c["elems"]) for c in accepted]
    rf2j = [None] + [float(c["rf2_hold_end_jump_pct"]) for c in accepted]
    x = np.arange(len(names))

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.2), dpi=200)
    ax = axes[0, 0]
    ax.plot(x, tip_x, "o-", color="#1f77b4")
    for xi, v in zip(x, tip_x):
        ax.annotate(f"{v:.3f}", (xi, v), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=7.5)
    ax.axhline(1.0, color="gray", ls="--", lw=0.8)
    ax.set_title("Crack-tip x (d>=0.5 max x; C00-C02 max-d node)")
    ax.set_xticks(x); ax.set_xticklabels(names, rotation=30, fontsize=8)
    ax.set_ylabel("x (mm)"); ax.grid(alpha=0.25)

    ax = axes[0, 1]
    ax.plot(x, rf2, "s-", color="#d62728")
    for xi, v in zip(x, rf2):
        ax.annotate(f"{v:.3f}", (xi, v), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=7.5)
    ax.set_title("Step-2 terminal reaction force RF2 (kN)")
    ax.set_xticks(x); ax.set_xticklabels(names, rotation=30, fontsize=8)
    ax.set_ylabel("RF2 (kN)"); ax.grid(alpha=0.25)

    ax = axes[1, 0]
    ax.bar(x, elems, color="#2ca02c", alpha=0.85)
    for xi, v in zip(x, elems):
        ax.annotate(f"{v}", (xi, v), textcoords="offset points", xytext=(0, 4), ha="center", fontsize=7.0)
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
    ax.set_title("Step-1 Hold-end RF2 continuity vs donor (%) [gate +-5%]")
    ax.set_xticks(xs); ax.set_xticklabels(names[1:], rotation=30, fontsize=8)
    ax.set_ylabel("RF2 jump (%)"); ax.grid(alpha=0.25, axis="y")

    fig.suptitle(f"Method C Case 1 - EXP_V5_R2 R125 NOLS sequence C00->{names[-1]}", fontsize=11.5)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig_c1_r125_nols_sequence.{ext}", bbox_inches="tight")
    plt.close(fig)


def panel_meshes(cycles):
    accepted = [c for c in cycles if c.get("gate") == "PASS"]
    # Pick up to 4 representative cycles spanning early -> mid -> late -> terminal
    if len(accepted) <= 4:
        sel = accepted
    else:
        idxs = sorted({0, len(accepted) // 3, (2 * len(accepted)) // 3, len(accepted) - 1})
        while len(idxs) < 4:
            for k in range(len(accepted)):
                if k not in idxs:
                    idxs.append(k)
                    if len(idxs) == 4:
                        break
        sel = [accepted[i] for i in sorted(idxs)]

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 9.0), dpi=200)
    im = None
    for ax, c in zip(axes.ravel(), sel):
        mesh, dn, gpv, u2, rf2 = load_terminal_damage(Path(c["ev_dir"]), Path(c["inp"]))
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
        ax.triplot(tri, color="k", lw=0.08, alpha=0.25)
        tx, ty = c["tip_xy_mm"]
        ax.plot([tx], [ty], marker="*", ms=12, color="#00ff88", mec="k", mew=0.6)
        ax.set_xlim(0.45, 1.00); ax.set_ylim(0.38, 0.62)
        ax.set_aspect("equal")
        ax.set_title(f"C{int(c['cycle']):02d}  elems={c['elems']}  u2={u2:.4f}  RF2={rf2:.3f} kN\n"
                     f"max_d={c['max_d_end']:.4f}  tip_x={tx:.4f}  hold={c['rf2_hold_end_jump_pct']:+.2f}%  heal={c['d_healing_count']}",
                     fontsize=8.6)
        ax.set_xlabel("x (mm)", fontsize=8); ax.set_ylabel("y (mm)", fontsize=8)
        ax.tick_params(labelsize=7)
    if im is not None:
        fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.75, label="element damage (max GP SDV1, authentic)")
    fig.suptitle("Case 1 R125 NOLS: authentic terminal element-damage contours on conforming Q4+T3 meshes", fontsize=11)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig_c1_r125_nols_crack_meshes.{ext}", bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    cycles = load_c1_cycles()
    panel_sequence(cycles)
    panel_meshes(cycles)
    print("WROTE Case 1 figures for", len(cycles), "cycles")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
