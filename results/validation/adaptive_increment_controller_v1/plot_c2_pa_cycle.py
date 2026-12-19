#!/usr/bin/env python3
"""Render per-cycle CASE2_PATHAHEAD_RERUN_V1 figures:
  1) mesh-only black-and-white rendering (element edges, no field colours), full domain + tip zoom;
  2) authentic Abaqus ODB SDV1 damage contour on original element connectivity, full domain + zoom.
Provenance is printed on the figures; raw unclipped SDV1 extrema are reported.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable
from matplotlib.patches import Circle
from matplotlib.lines import Line2D
import numpy as np

THIS_DIR = Path(__file__).resolve().parent
ROOT = THIS_DIR.parents[2]
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
FIG_DIR = THIS_DIR / "figures"
for _p in (str(ROOT), str(THIS_DIR), str(V2)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import case2_pathahead_common as c2  # noqa: E402
import path_ahead_gate as pag  # noqa: E402


def _unique_edges(quads, tris) -> List[List[Tuple[float, float]]]:
    return []


def _frame_damage(ev: Path, inp: Path, step: int, inc: int) -> Dict[str, Any]:
    mesh = c2.parse_case2_mesh(inp)
    nphys = len(mesh["quads"]) + len(mesh["tris"])
    odb = json.loads(gzip.decompress((ev / "odb_extract.json.gz").read_bytes()))
    fr = None
    for f in odb["steps"][int(step) - 1]["frames"]:
        if int(f["increment"]) == int(inc):
            fr = f
            break
    if fr is None:
        raise RuntimeError(f"Frame step={step} inc={inc} not in ODB")
    dat = sixg.g0a.parse_dat_increments(next(ev.glob("*.dat")))
    if (int(step), int(inc)) not in dat:
        raise RuntimeError(f"Frame step={step} inc={inc} not in DAT")
    rec = dat[(int(step), int(inc))]
    d_node = {int(n): max(0.0, min(1.0, float(rec["phys"][n][2]))) for n in mesh["nodes"]}
    sdv1_rows = fr.get("sdvs", {}).get("SDV1", [])
    labels = [int(r[0]) for r in sdv1_rows] or [0]
    dummy_offset = 0 if max(labels) <= nphys else 2 * nphys
    dmg: Dict[int, float] = {}
    for row in sdv1_rows:
        eid = int(row[0]) - dummy_offset
        val = float(row[2])
        if eid not in mesh["quads"] and eid not in mesh["tris"]:
            continue
        if eid not in dmg or val > dmg[eid]:
            dmg[eid] = val
    for eid in list(mesh["quads"]) + list(mesh["tris"]):
        dmg.setdefault(int(eid), 0.0)
    tip = pag.locate_tip(mesh["nodes"], d_node, d_thr=0.5, hole=(c2.HOLE_CX, c2.HOLE_CY, c2.HOLE_R))
    return {
        "mesh": mesh,
        "nphys": nphys,
        "elem_damage": dmg,
        "u2_mm": float(rec["rp"]["u2"]),
        "rf2_kN": float(rec["rp"]["rf2"]),
        "max_d_nodal": float(max(d_node.values())),
        "max_sdv1_raw": float(max(dmg.values())) if dmg else 0.0,
        "min_sdv1_raw": float(min(dmg.values())) if dmg else 0.0,
        "tip_xy": [float(tip["leading_tip_xy"][0]), float(tip["leading_tip_xy"][1])],
        "frame_value": float(fr.get("frame_value", 0.0)),
        "dummy_offset": dummy_offset,
    }


def _edge_segments(nodes, quads, tris) -> np.ndarray:
    segs = []
    for conn in list(quads.values()) + list(tris.values()):
        k = len(conn)
        for i in range(k):
            a = nodes[int(conn[i])]
            b = nodes[int(conn[(i + 1) % k])]
            segs.append(((float(a[0]), float(a[1])), (float(b[0]), float(b[1]))))
    return np.asarray(segs, dtype=float)


def _draw_mesh(ax, nodes, quads, tris, *, lw: float, color: str = "black") -> None:
    segs = _edge_segments(nodes, quads, tris)
    ax.add_collection(LineCollection(segs, colors=color, linewidths=lw, alpha=0.95))


def plot_mesh_only(fd: Dict[str, Any], *, label: str, step: int, inc: int, out_prefix: Path, zoom_half: float = 0.05) -> Tuple[Path, Path]:
    mesh = fd["mesh"]
    nodes, quads, tris = mesh["nodes"], mesh["quads"], mesh["tris"]
    nphys = fd["nphys"]
    tipx, tipy = fd["tip_xy"]
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 5.2), gridspec_kw={"width_ratios": [1.0, 1.0]})
    for ax in axes:
        ax.set_aspect("equal")
        ax.set_facecolor("white")
    _draw_mesh(axes[0], nodes, quads, tris, lw=0.18)
    axes[0].add_patch(Circle((c2.HOLE_CX, c2.HOLE_CY), c2.HOLE_R, fill=False, ec="black", lw=1.0))
    axes[0].set_xlim(0, 1)
    axes[0].set_ylim(0, 1)
    axes[0].set_xlabel("x [mm]")
    axes[0].set_ylabel("y [mm]")
    axes[0].set_title(f"{label}: Q4+T3 mesh ({len(quads)+len(tris)} elems: {len(quads)} Q4, {len(tris)} T3; 0 ties)\nStep {step} Inc {inc}, u2={fd['u2_mm']:.6f} mm, RF2={fd['rf2_kN']:.5f} kN")

    _draw_mesh(axes[1], nodes, quads, tris, lw=0.35)
    axes[1].set_xlim(tipx - zoom_half, tipx + zoom_half)
    axes[1].set_ylim(tipy - zoom_half, tipy + zoom_half)
    axes[1].add_patch(Circle((c2.HOLE_CX, c2.HOLE_CY), c2.HOLE_R, fill=False, ec="black", lw=1.2))
    axes[1].plot([tipx], [tipy], marker="+", color="black", ms=10, mew=1.5)
    axes[1].annotate(f"tip ({tipx:.4f}, {tipy:.4f})", xy=(tipx, tipy), xytext=(8, 8), textcoords="offset points",
                     fontsize=8, color="black")
    axes[1].set_xlabel("x [mm]")
    axes[1].set_ylabel("y [mm]")
    axes[1].set_title(f"Notch-tip zoom (+/-{zoom_half:.3f} mm), mesh-only (no field colour)")
    fig.suptitle(f"Method C Case 2 path-ahead rerun - {label} mesh-only (authentic conforming connectivity; black/white edges)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    png = out_prefix.with_name(out_prefix.name + "_mesh.png")
    pdf = out_prefix.with_name(out_prefix.name + "_mesh.pdf")
    fig.savefig(png, dpi=220)
    fig.savefig(pdf)
    plt.close(fig)
    return png, pdf


def plot_damage(fd: Dict[str, Any], *, label: str, step: int, inc: int, out_prefix: Path, zoom_half: float = 0.05) -> Tuple[Path, Path]:
    mesh = fd["mesh"]
    nodes, quads, tris = mesh["nodes"], mesh["quads"], mesh["tris"]
    dmg = fd["elem_damage"]
    all_e = {**quads, **tris}
    eids = sorted(all_e)
    polys = [[(float(nodes[int(n)][0]), float(nodes[int(n)][1])) for n in all_e[e]] for e in eids]
    vals = np.array([float(dmg.get(e, 0.0)) for e in eids], dtype=float)
    vmax = max(1.0, float(vals.max())) if len(vals) else 1.0
    vmin = 0.0
    cmap = matplotlib.colormaps["inferno"]
    norm = Normalize(vmin=vmin, vmax=vmax)
    tipx, tipy = fd["tip_xy"]
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 5.2))
    for ax, is_zoom in zip(axes, (False, True)):
        ax.set_aspect("equal")
        pc = PolyCollection(polys, cmap=cmap, norm=norm, edgecolors=(0, 0, 0, 0.15), linewidths=0.05)
        pc.set_array(vals)
        ax.add_collection(pc)
        ax.add_patch(Circle((c2.HOLE_CX, c2.HOLE_CY), c2.HOLE_R, fill=False, ec="cyan", lw=1.0))
        ax.plot([tipx], [tipy], marker="*", ms=10, color="#00ff88", mec="black", mew=0.5)
        if is_zoom:
            ax.set_xlim(tipx - zoom_half, tipx + zoom_half)
            ax.set_ylim(tipy - zoom_half, tipy + zoom_half)
            ax.set_title(f"Notch-tip zoom (+/-{zoom_half:.3f} mm)")
        else:
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1)
            ax.set_title(f"Full domain ({len(eids)} elems)")
        ax.set_xlabel("x [mm]")
        ax.set_ylabel("y [mm]")
    sm = ScalarMappable(norm=norm, cmap=cmap)
    sm.set_array([])
    fig.subplots_adjust(left=0.06, right=0.86, top=0.80, bottom=0.12, wspace=0.25)
    cax = fig.add_axes([0.875, 0.16, 0.022, 0.62])
    cb = fig.colorbar(sm, cax=cax)
    cb.set_label("element SDV1 = max over GP of authentic Abaqus ODB SDV1 (raw, unclipped)", fontsize=9)
    fig.suptitle(
        f"Method C Case 2 path-ahead rerun - {label} damage contour (authentic ODB GP SDV1, original connectivity)\n"
        f"Step {step} Inc {inc}, u2={fd['u2_mm']:.6f} mm, RF2={fd['rf2_kN']:.5f} kN; "
        f"raw SDV1 range [{fd['min_sdv1_raw']:.6g}, {fd['max_sdv1_raw']:.6g}]; nodal max_d={fd['max_d_nodal']:.5f}",
        fontsize=10, y=0.97,
    )
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    png = out_prefix.with_name(out_prefix.name + "_damage.png")
    pdf = out_prefix.with_name(out_prefix.name + "_damage.pdf")
    fig.savefig(png, dpi=220)
    fig.savefig(pdf)
    plt.close(fig)
    return png, pdf


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ev-dir", required=True)
    ap.add_argument("--inp", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--metrics-json", default="")
    ap.add_argument("--step", type=int, default=0)
    ap.add_argument("--inc", type=int, default=0)
    ap.add_argument("--out-prefix", required=True)
    ap.add_argument("--zoom-half", type=float, default=0.05)
    a = ap.parse_args()
    ev = Path(a.ev_dir)
    if not ev.is_absolute():
        ev = ROOT / ev
    inp = Path(a.inp)
    if not inp.is_absolute():
        inp = ROOT / inp
    step, inc = a.step, a.inc
    if step <= 0 or inc <= 0:
        if not a.metrics_json:
            raise SystemExit("provide --step/--inc or --metrics-json")
        mj = Path(a.metrics_json)
        if not mj.is_absolute():
            mj = ROOT / mj
        m = json.loads(mj.read_text(encoding="utf-8"))
        cf = m["path_ahead_gate_audit"]["cutoff_frame"]
        step, inc = int(cf["step"]), int(cf["inc"])
    fd = _frame_damage(ev, inp, step, inc)
    out_prefix = Path(a.out_prefix)
    if not out_prefix.is_absolute():
        out_prefix = ROOT / out_prefix
    png_m, pdf_m = plot_mesh_only(fd, label=a.label, step=step, inc=inc, out_prefix=out_prefix, zoom_half=a.zoom_half)
    png_d, pdf_d = plot_damage(fd, label=a.label, step=step, inc=inc, out_prefix=out_prefix, zoom_half=a.zoom_half)
    print("WROTE", json.dumps({
        "mesh_png": str(png_m), "mesh_pdf": str(pdf_m),
        "damage_png": str(png_d), "damage_pdf": str(pdf_d),
        "step": step, "inc": inc, "u2_mm": fd["u2_mm"], "rf2_kN": fd["rf2_kN"],
        "max_d_nodal": fd["max_d_nodal"], "max_sdv1_raw": fd["max_sdv1_raw"], "tip_xy": fd["tip_xy"],
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
