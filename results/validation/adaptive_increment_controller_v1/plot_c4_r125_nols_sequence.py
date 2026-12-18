#!/usr/bin/env python3
"""Figures for the Case 4 (Seven-Hole) conforming multi-cycle sequence (C01+)."""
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
from matplotlib.patches import Circle
import numpy as np

THIS = Path(__file__).resolve().parent
ROOT = THIS.parents[2]
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
for p in (str(ROOT), str(THIS), str(V2)):
    if p not in sys.path:
        sys.path.insert(0, p)
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import isolated_hole_snapback_and_mitigation as hsm  # noqa: E402

FIG = THIS / "figures"
FIG.mkdir(parents=True, exist_ok=True)


def load_c4_cycles():
    paths = sorted(glob.glob(str(THIS / "C4_C*_CYCLE_METRICS.json")))
    cycles = [json.loads(Path(p).read_text(encoding="utf-8")) for p in paths]
    cycles.sort(key=lambda c: int(c["cycle"]))
    return cycles


def load_terminal_damage(ev_dir: Path, inp: Path):
    if not ev_dir.is_absolute():
        ev_dir = ROOT / ev_dir
    if not inp.is_absolute():
        inp = ROOT / inp
    mesh = sixg.parse_case1_inp_mesh(inp)
    circles = hsm.detect_circular_hole_boundaries(mesh["nodes"], mesh["quads"], mesh["tris"], slit_y=0.50, slit_a0=0.50)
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
    return mesh, circles, dn, gpv, float(rec["rp"]["u2"]), float(rec["rp"]["rf2"])


def panel_sequence(cycles):
    accepted = [c for c in cycles if c.get("gate") == "PASS"]
    names = ["V7C(733)"] + [f"C{int(c['cycle']):02d}" for c in accepted]
    rf2 = [0.74828] + [float(c["rf2_end_kN"]) for c in accepted]
    max_d = [0.3001] + [float(c["max_d_end"]) for c in accepted]
    elems = [2566] + [int(c["elems"]) for c in accepted]
    rf2j = [None] + [float(c["rf2_hold_end_jump_pct"]) for c in accepted]
    x = np.arange(len(names))

    fig, axes = plt.subplots(2, 2, figsize=(12.0, 7.8), dpi=200)
    ax = axes[0, 0]
    ax.plot(x, max_d, "o-", color="#1f77b4")
    for xi, v in zip(x, max_d):
        ax.annotate(f"{v:.4f}", (xi, v), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8)
    ax.axhline(0.5, color="gray", ls="--", lw=0.8)
    ax.set_title("Terminal nodal max_d (damage envelope >= 0.50)")
    ax.set_xticks(x); ax.set_xticklabels(names, fontsize=8.5)
    ax.set_ylabel("max_d"); ax.grid(alpha=0.25)

    ax = axes[0, 1]
    ax.plot(x, rf2, "s-", color="#d62728")
    for xi, v in zip(x, rf2):
        ax.annotate(f"{v:.4f}", (xi, v), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8)
    ax.set_title("Step-2 terminal reaction force RF2 (kN)")
    ax.set_xticks(x); ax.set_xticklabels(names, fontsize=8.5)
    ax.set_ylabel("RF2 (kN)"); ax.grid(alpha=0.25)

    ax = axes[1, 0]
    ax.bar(x, elems, color="#2ca02c", alpha=0.85)
    for xi, v in zip(x, elems):
        ax.annotate(f"{v}", (xi, v), textcoords="offset points", xytext=(0, 4), ha="center", fontsize=8)
    ax.set_title("Receiver mesh element count (Q4+T3, 0 ties, 7/7 holes OK)")
    ax.set_xticks(x); ax.set_xticklabels(names, fontsize=8.5)
    ax.set_ylabel("elements"); ax.grid(alpha=0.25, axis="y")

    ax = axes[1, 1]
    xs = np.arange(1, len(names))
    vals = [v for v in rf2j[1:]]
    cols = ["#1f77b4" if abs(v) <= 5.0 else "#d62728" for v in vals]
    ax.bar(xs, vals, color=cols, alpha=0.88)
    ax.axhspan(-5, 5, color="green", alpha=0.08)
    ax.axhline(0, color="k", lw=0.8)
    for xi, v in zip(xs, vals):
        ax.annotate(f"{v:+.2f}%", (xi, v), textcoords="offset points", xytext=(0, 5 if v >= 0 else -11),
                    ha="center", fontsize=8)
    ax.set_title("Step-1 Hold-end RF2 continuity vs donor (%) [gate +-5%]")
    ax.set_xticks(xs); ax.set_xticklabels(names[1:], fontsize=8.5)
    ax.set_ylabel("RF2 jump (%)"); ax.grid(alpha=0.25, axis="y")

    fig.suptitle(f"Method C Case 4 (Seven-Hole) - Conforming NOLS sequence -> {names[-1]}", fontsize=11.5)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig_c4_r125_nols_sequence.{ext}", bbox_inches="tight")
    plt.close(fig)


def panel_meshes(cycles):
    accepted = [c for c in cycles if c.get("gate") == "PASS"]
    sel = accepted[-4:] if len(accepted) > 4 else accepted
    n = len(sel)
    ncols = 2 if n > 1 else 1
    nrows = (n + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(6.2 * ncols, 5.4 * nrows), dpi=200, squeeze=False)
    im = None
    for ax, c in zip(axes.ravel(), sel):
        mesh, circles, dn, gpv, u2, rf2 = load_terminal_damage(Path(c["ev_dir"]), Path(c["inp"]))
        nodes = mesh["nodes"]; quads = mesh["quads"]; tris = mesh["tris"]
        pts = []; nid_to_idx = {}
        for nid, xy in nodes.items():
            nid_to_idx[nid] = len(pts); pts.append(xy)
        tri_idx = []; vals = []
        for eid, conn in quads.items():
            a, b, cc, d = (nid_to_idx[k] for k in conn)
            tri_idx.append([a, b, cc]); vals.append(gpv.get(eid, 0.0))
            tri_idx.append([a, cc, d]); vals.append(gpv.get(eid, 0.0))
        for eid, conn in tris.items():
            a, b, cc = (nid_to_idx[k] for k in conn)
            tri_idx.append([a, b, cc]); vals.append(gpv.get(eid, 0.0))
        pts_a = np.array(pts, dtype=float)
        tri = mtri.Triangulation(pts_a[:, 0], pts_a[:, 1], np.array(tri_idx, dtype=int))
        im = ax.tripcolor(tri, facecolors=np.array(vals), cmap="inferno", vmin=0.0, vmax=1.0, shading="flat", linewidth=0.0)
        ax.triplot(tri, color="white", lw=0.12, alpha=0.30)
        for ci in circles:
            ax.add_patch(Circle((ci["cx"], ci["cy"]), ci["r"], fill=False, edgecolor="cyan", lw=1.1))
        tx, ty = c["tip_xy_mm"]
        ax.plot([tx], [ty], marker="*", ms=12, color="#00ff88", mec="k", mew=0.6)
        ax.set_xlim(0.0, 1.0); ax.set_ylim(0.0, 1.0); ax.set_aspect("equal")
        ax.set_title(f"C{int(c['cycle']):02d}  elems={c['elems']}  u2={u2:.4f}  RF2={rf2:.3f} kN\n"
                     f"max_d={c['max_d_end']:.4f}  hold={c['rf2_hold_end_jump_pct']:+.2f}%  heal={c['d_healing_count']}",
                     fontsize=8.8)
        ax.set_xlabel("x (mm)", fontsize=8); ax.set_ylabel("y (mm)", fontsize=8)
    for ax in axes.ravel()[n:]:
        ax.axis("off")
    if im is not None:
        fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.80, label="element damage (max GP SDV1, authentic)")
    fig.suptitle("Case 4 (Seven-Hole) Conforming Q4+T3: authentic terminal element-damage contours", fontsize=11)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig_c4_r125_nols_crack_meshes.{ext}", bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    cycles = load_c4_cycles()
    panel_sequence(cycles)
    panel_meshes(cycles)
    print("WROTE Case 4 figures for", len(cycles), "cycles")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
