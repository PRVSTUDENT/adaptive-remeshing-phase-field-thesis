#!/usr/bin/env python3
"""Publication figures for Case 3 (Three-Hole Plate) conforming Method C sequence through C07D severance."""
from __future__ import annotations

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

import case3_common as c3  # noqa: E402

FIG = THIS / "figures"
FIG.mkdir(parents=True, exist_ok=True)


def load_frame_damage(ev_dir: Path, inp: Path, step_idx_0: int, frame_idx: int = -1):
    if not ev_dir.is_absolute():
        ev_dir = ROOT / ev_dir
    if not inp.is_absolute():
        inp = ROOT / inp
    mesh = c3.parse_c3_mesh(inp)
    circles = c3.detect_c3_circles(mesh["nodes"], mesh["quads"], mesh["tris"])
    dat = next(ev_dir.glob("*.dat"))
    incs = c3.sixg.g0a.parse_dat_increments(dat)
    odb = json.loads(gzip.decompress((ev_dir / "odb_extract.json.gz").read_bytes()))
    fr = odb["steps"][step_idx_0]["frames"][frame_idx]
    inc = int(fr["increment"])
    rec = incs[(step_idx_0 + 1, inc)]
    nphys = len(mesh["quads"]) + len(mesh["tris"])
    labels = [int(r[0]) for r in fr["sdvs"]["SDV1"]] or [0]
    dummy = 0 if max(labels) <= nphys else 2 * nphys
    gpv = {}
    for r in fr["sdvs"]["SDV1"]:
        eid = int(r[0]) - dummy
        if eid in mesh["quads"] or eid in mesh["tris"]:
            gpv[eid] = max(gpv.get(eid, 0.0), float(r[2]))
    return mesh, circles, gpv, float(rec["rp"]["u2"]), float(rec["rp"]["rf2"]), inc


def panel_sequence(summary: dict):
    acc = summary["accepted_cycles"]
    names = ["C00\n(589)", "C01", "C02", "C03", "C04", "C05*", "C06L", "C07D"]
    max_d = [summary["donor"]["max_d"]] + [float(c["max_d_end"]) for c in acc]
    rf2 = [summary["donor"]["rf2_dat_kN"]] + [float(c["rf2_end_kN"]) for c in acc]
    elems = [summary["donor"]["elems"]] + [int(c["elems"]) for c in acc]
    rf2j = [None] + [float(c["rf2_hold_end_jump_pct"]) for c in acc]
    x = np.arange(len(names))

    fig, axes = plt.subplots(2, 2, figsize=(12.6, 8.0), dpi=200)
    ax = axes[0, 0]
    ax.plot(x, max_d, "o-", color="#1f77b4", lw=1.8)
    for xi, v in zip(x, max_d):
        ax.annotate(f"{v:.3f}", (xi, v), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8)
    ax.axhline(0.5, color="gray", ls="--", lw=0.8, label="d = 0.50 branch")
    ax.set_ylim(0.25, 1.14)
    ax.set_title("Terminal nodal max_d across accepted cycles")
    ax.set_xticks(x); ax.set_xticklabels(names, fontsize=8.5)
    ax.set_ylabel("max_d (-)"); ax.grid(alpha=0.25); ax.legend(loc="lower right", fontsize=8)

    ax = axes[0, 1]
    ax.plot(x, rf2, "s-", color="#d62728", lw=1.8)
    for xi, v in zip(x, rf2):
        ax.annotate(f"{v:.3f}", (xi, v), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8)
    ax.axhline(c3.C3_SEVERANCE_THRESHOLD_KN, color="k", ls="--", lw=0.9, label="5% peak (0.2116 kN)")
    ax.set_ylim(0.0, 4.95)
    ax.set_title("Step-2 terminal reaction force RF2 (kN)")
    ax.set_xticks(x); ax.set_xticklabels(names, fontsize=8.5)
    ax.set_ylabel("RF2 (kN)"); ax.grid(alpha=0.25); ax.legend(loc="upper right", fontsize=8)

    ax = axes[1, 0]
    ax.bar(x, elems, color="#2ca02c", alpha=0.85)
    for xi, v in zip(x, elems):
        ax.annotate(f"{v:,}", (xi, v), textcoords="offset points", xytext=(0, 4), ha="center", fontsize=7.8)
    ax.set_ylim(0, 24000)
    ax.set_title("Conforming mesh element count (Q4+T3, 0 ties, 3/3 holes OK)")
    ax.set_xticks(x); ax.set_xticklabels(names, fontsize=8.5)
    ax.set_ylabel("Physical elements"); ax.grid(alpha=0.25, axis="y")

    ax = axes[1, 1]
    xs = np.arange(1, len(names))
    vals = rf2j[1:]
    cols = ["#1f77b4" if abs(v) <= 5.0 else "#d62728" for v in vals]
    ax.bar(xs, vals, color=cols, alpha=0.88)
    ax.axhspan(-5.0, 5.0, color="green", alpha=0.08, label="+-5% hold gate")
    ax.axhline(0, color="k", lw=0.8)
    for xi, v in zip(xs, vals):
        ax.annotate(f"{v:+.2f}%", (xi, v), textcoords="offset points",
                    xytext=(0, 5 if v >= 0 else -12), ha="center", fontsize=8)
    ax.set_ylim(-5.8, 2.2)
    ax.set_title("Step-1 Hold-end RF2 continuity vs donor (%) [all 7 PASS, 0/0 healing]")
    ax.set_xticks(xs); ax.set_xticklabels(names[1:], fontsize=8.5)
    ax.set_ylabel("RF2 jump (%)"); ax.grid(alpha=0.25, axis="y"); ax.legend(loc="lower left", fontsize=8)

    fig.suptitle("Method C Case 3 (Three-Hole Plate): Conforming Q4+T3 Multi-Cycle Sequence -> C07D Severance (*C05 pre-fork branch)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig_c3_r125_nols_sequence.{ext}", bbox_inches="tight")
    plt.close(fig)


def _plot_mesh_damage(ax, mesh, circles, gpv, xlim, ylim, title, tip_xy=None, mesh_lw=0.10, show_ylabel=True):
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
    ax.triplot(tri, color="white", lw=mesh_lw, alpha=0.28)
    for ci in circles:
        ax.add_patch(Circle((ci["cx"], ci["cy"]), ci["r"], fill=False, edgecolor="cyan", lw=1.1))
    if tip_xy is not None:
        ax.plot([tip_xy[0]], [tip_xy[1]], marker="*", ms=11, color="#00ff88", mec="k", mew=0.6)
    ax.set_xlim(*xlim); ax.set_ylim(*ylim); ax.set_aspect("equal")
    ax.set_title(title, fontsize=9.0)
    ax.set_xlabel("x (mm)", fontsize=8.5)
    if show_ylabel:
        ax.set_ylabel("y (mm)", fontsize=8.5)
    return im


def panel_meshes(summary: dict):
    by_lbl = {c["label"]: c for c in summary["accepted_cycles"]}
    c04 = by_lbl["C3_C04"]
    c06l = by_lbl["C3_C06L"]
    c07d = by_lbl["C3_C07D"]

    m04, ci04, g04, u04, r04, _ = load_frame_damage(Path(c04["ev_dir"]), Path(c04["inp"]), 1, -1)
    m06, ci06, g06, u06, r06, _ = load_frame_damage(Path(c06l["ev_dir"]), Path(c06l["inp"]), 1, -1)
    m07, ci07, g07, u07, r07, _ = load_frame_damage(Path(c07d["ev_dir"]), Path(c07d["inp"]), 1, -1)

    fig, axes = plt.subplots(1, 4, figsize=(17.2, 6.2), dpi=200)
    im = _plot_mesh_damage(
        axes[0], m04, ci04, g04, (0, 65), (0, 120),
        f"C04 ({c04['elems']:,} el)\nu2={u04:.4f} mm, RF2={r04:.3f} kN\nNotch initiation (hold -0.05%)",
        tip_xy=c04["tip_xy_mm"], show_ylabel=True,
    )
    _plot_mesh_damage(
        axes[1], m06, ci06, g06, (0, 65), (0, 120),
        f"C06L ({c06l['elems']:,} el)\nu2={u06:.4f} mm, RF2={r06:.3f} kN\nCentral-hole breach & right rim d=0.35",
        tip_xy=(32.24, 60.05), show_ylabel=False,
    )
    _plot_mesh_damage(
        axes[2], m07, ci07, g07, (0, 65), (0, 120),
        f"C07D ({c07d['elems']:,} el)\nu2={u07:.4f} mm, RF2={r07:.4f} kN\nSevered (3.28% peak, hold -1.45%)",
        tip_xy=c07d["tip_xy_mm"], show_ylabel=False,
    )
    _plot_mesh_damage(
        axes[3], m07, ci07, g07, (22, 65), (32, 78),
        f"C07D Zoom: Central Hole -> Right Edge\nRefined right rim (491 ZZ elems)\nTip x={c07d['tip_xy_mm'][0]:.2f} mm, 0/0 healing",
        tip_xy=c07d["tip_xy_mm"], mesh_lw=0.22, show_ylabel=True,
    )
    fig.subplots_adjust(wspace=0.28)
    fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.78, pad=0.02, label="Element damage (max GP SDV1, authentic)")
    fig.suptitle("Method C Case 3 (Three-Hole Plate): Authentic Conforming Q4+T3 Mesh & Damage Evolution to Severance", fontsize=11.5)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig_c3_r125_nols_crack_meshes.{ext}", bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    summary = json.loads((THIS / "C3_R125_NOLS_CYCLE_METRICS.json").read_text(encoding="utf-8"))
    panel_sequence(summary)
    panel_meshes(summary)
    print("WROTE Case 3 sequence and crack_meshes figures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
