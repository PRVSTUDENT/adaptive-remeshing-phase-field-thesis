#!/usr/bin/env python3
"""Render per-cycle mesh-only (black/white edges) and authentic ODB SDV1 damage contour for any lane/case."""
from __future__ import annotations

import argparse
import gzip
import json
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
import numpy as np

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
V1 = ROOT / "results/validation/adaptive_increment_controller_v1"
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
ENG = ROOT / "results/validation/pathahead_lanes/_engine"
for _p in (str(ROOT), str(V1), str(V2), str(ENG)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import pa_common as pc  # noqa: E402
import pa_gate as pag  # noqa: E402


def _frame_damage(profile, ev: Path, inp: Path, step: int, inc: int) -> Dict[str, Any]:
    mesh = pc.parse_mesh(inp)
    nphys = len(mesh["quads"]) + len(mesh["tris"])
    odb = json.loads(gzip.decompress((ev / "odb_extract.json.gz").read_bytes()))
    fr = next((f for f in odb["steps"][int(step) - 1]["frames"] if int(f["increment"]) == int(inc)), None)
    if fr is None:
        raise RuntimeError(f"Frame step={step} inc={inc} not in ODB")
    dat = sixg.g0a.parse_dat_increments(next(ev.glob("*.dat")))
    if (int(step), int(inc)) not in dat:
        raise RuntimeError(f"Frame step={step} inc={inc} not in DAT")
    rec = dat[(int(step), int(inc))]
    d_node = {int(n): max(0.0, min(1.0, float(rec["phys"][n][2]))) for n in mesh["nodes"]}
    sdv1 = fr.get("sdvs", {}).get("SDV1", [])
    labels = [int(r[0]) for r in sdv1] or [0]
    dummy_offset = 0 if max(labels) <= nphys else 2 * nphys
    dmg: Dict[int, float] = {}
    for row in sdv1:
        eid = int(row[0]) - dummy_offset
        val = float(row[2])
        if eid not in mesh["quads"] and eid not in mesh["tris"]:
            continue
        if eid not in dmg or val > dmg[eid]:
            dmg[eid] = val
    for eid in list(mesh["quads"]) + list(mesh["tris"]):
        dmg.setdefault(int(eid), 0.0)
    tip = pag.locate_tip(mesh["nodes"], d_node, d_thr=0.5, anchor=profile.anchor, holes=profile.holes)
    return {"mesh": mesh, "nphys": nphys, "elem_damage": dmg,
            "u2_mm": float(rec["rp"]["u2"]), "rf2_kN": float(rec["rp"]["rf2"]),
            "max_d_nodal": float(max(d_node.values())),
            "max_sdv1_raw": float(max(dmg.values())) if dmg else 0.0,
            "min_sdv1_raw": float(min(dmg.values())) if dmg else 0.0,
            "tip_xy": [float(tip["leading_tip_xy"][0]), float(tip["leading_tip_xy"][1])],
            "frame_value": float(fr.get("frame_value", 0.0)), "dummy_offset": dummy_offset}


def _edge_segments(nodes, quads, tris) -> np.ndarray:
    segs = []
    for conn in list(quads.values()) + list(tris.values()):
        k = len(conn)
        for i in range(k):
            a = nodes[int(conn[i])]; b = nodes[int(conn[(i + 1) % k])]
            segs.append(((float(a[0]), float(a[1])), (float(b[0]), float(b[1]))))
    return np.asarray(segs, dtype=float)


def _draw_mesh(ax, nodes, quads, tris, *, lw: float) -> None:
    ax.add_collection(LineCollection(_edge_segments(nodes, quads, tris), colors="black", linewidths=lw, alpha=0.95))


def _draw_holes(ax, profile, *, color: str, lw: float) -> None:
    for (cx, cy, r) in profile.holes:
        ax.add_patch(Circle((cx, cy), r, fill=False, ec=color, lw=lw))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", required=True)
    ap.add_argument("--case", default="")
    ap.add_argument("--ev-dir", required=True)
    ap.add_argument("--inp", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--metrics-json", default="")
    ap.add_argument("--step", type=int, default=0)
    ap.add_argument("--inc", type=int, default=0)
    ap.add_argument("--out-prefix", required=True)
    ap.add_argument("--zoom-half", type=float, default=0.05)
    a = ap.parse_args()
    lane_case = {"A1": "case1", "A2": "case4", "B1": "case1", "B2": "case2", "B3": "case4"}
    profile = pc.get_profile(a.case or lane_case[a.lane])
    ev = Path(a.ev_dir); ev = ev if ev.is_absolute() else ROOT / ev
    inp = Path(a.inp); inp = inp if inp.is_absolute() else ROOT / inp
    step, inc = a.step, a.inc
    if step <= 0 or inc <= 0:
        if not a.metrics_json:
            raise SystemExit("provide --step/--inc or --metrics-json")
        mj = Path(a.metrics_json); mj = mj if mj.is_absolute() else ROOT / mj
        m = json.loads(mj.read_text(encoding="utf-8"))
        cf = m["path_ahead_gate_audit"]["cutoff_frame"]
        step, inc = int(cf["step"]), int(cf["inc"])
    fd = _frame_damage(profile, ev, inp, step, inc)
    out_prefix = Path(a.out_prefix); out_prefix = out_prefix if out_prefix.is_absolute() else ROOT / out_prefix
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    mesh = fd["mesh"]; nodes, quads, tris = mesh["nodes"], mesh["quads"], mesh["tris"]
    tipx, tipy = fd["tip_xy"]
    zoom = a.zoom_half
    # mesh-only
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 5.2))
    for ax in axes:
        ax.set_aspect("equal"); ax.set_facecolor("white")
    _draw_mesh(axes[0], nodes, quads, tris, lw=0.18); _draw_holes(axes[0], profile, color="black", lw=1.0)
    axes[0].set_xlim(0, 1); axes[0].set_ylim(0, 1)
    axes[0].set_xlabel("x [mm]"); axes[0].set_ylabel("y [mm]")
    axes[0].set_title(f"{a.label}: {len(quads)+len(tris)} elems ({len(quads)} Q4, {len(tris)} T3; 0 ties)\n"
                      f"Step {step} Inc {inc}, u2={fd['u2_mm']:.6f} mm, RF2={fd['rf2_kN']:.5f} kN")
    _draw_mesh(axes[1], nodes, quads, tris, lw=0.35); _draw_holes(axes[1], profile, color="black", lw=1.2)
    axes[1].set_xlim(tipx - zoom, tipx + zoom); axes[1].set_ylim(tipy - zoom, tipy + zoom)
    axes[1].plot([tipx], [tipy], marker="+", color="black", ms=10, mew=1.5)
    axes[1].set_xlabel("x [mm]"); axes[1].set_ylabel("y [mm]")
    axes[1].set_title(f"Tip zoom (+/-{zoom:.3f} mm), mesh-only (no field colour)")
    fig.suptitle(f"Method C path-ahead {a.lane} ({profile.case}) - {a.label} mesh-only (authentic conforming connectivity)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    png_m = out_prefix.with_name(out_prefix.name + "_mesh.png"); pdf_m = out_prefix.with_name(out_prefix.name + "_mesh.pdf")
    fig.savefig(png_m, dpi=220); fig.savefig(pdf_m); plt.close(fig)
    # damage
    dmg = fd["elem_damage"]; all_e = {**quads, **tris}; eids = sorted(all_e)
    polys = [[(float(nodes[int(n)][0]), float(nodes[int(n)][1])) for n in all_e[e]] for e in eids]
    vals = np.array([float(dmg.get(e, 0.0)) for e in eids], dtype=float)
    vmax = max(1.0, float(vals.max())) if len(vals) else 1.0
    cmap = matplotlib.colormaps["inferno"]; norm = Normalize(vmin=0.0, vmax=vmax)
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 5.2))
    for ax, is_zoom in zip(axes, (False, True)):
        ax.set_aspect("equal")
        pcoll = PolyCollection(polys, cmap=cmap, norm=norm, edgecolors=(0, 0, 0, 0.15), linewidths=0.05)
        pcoll.set_array(vals); ax.add_collection(pcoll)
        _draw_holes(ax, profile, color="cyan", lw=1.0)
        ax.plot([tipx], [tipy], marker="*", ms=10, color="#00ff88", mec="black", mew=0.5)
        if is_zoom:
            ax.set_xlim(tipx - zoom, tipx + zoom); ax.set_ylim(tipy - zoom, tipy + zoom)
            ax.set_title(f"Tip zoom (+/-{zoom:.3f} mm)")
        else:
            ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_title(f"Full domain ({len(eids)} elems)")
        ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    sm = ScalarMappable(norm=norm, cmap=cmap); sm.set_array([])
    fig.subplots_adjust(left=0.06, right=0.86, top=0.80, bottom=0.12, wspace=0.25)
    cb = fig.colorbar(sm, cax=fig.add_axes([0.875, 0.16, 0.022, 0.62]))
    cb.set_label("element SDV1 = max over GP of authentic Abaqus ODB SDV1 (raw, unclipped)", fontsize=9)
    fig.suptitle(
        f"Method C path-ahead {a.lane} ({profile.case}) - {a.label} damage contour (authentic ODB GP SDV1, original connectivity)\n"
        f"Step {step} Inc {inc}, u2={fd['u2_mm']:.6f} mm, RF2={fd['rf2_kN']:.5f} kN; "
        f"raw SDV1 range [{fd['min_sdv1_raw']:.6g}, {fd['max_sdv1_raw']:.6g}]; nodal max_d={fd['max_d_nodal']:.5f}",
        fontsize=10, y=0.97)
    png_d = out_prefix.with_name(out_prefix.name + "_damage.png"); pdf_d = out_prefix.with_name(out_prefix.name + "_damage.pdf")
    fig.savefig(png_d, dpi=220); fig.savefig(pdf_d); plt.close(fig)
    print("WROTE", json.dumps({"mesh_png": str(png_m), "mesh_pdf": str(pdf_m),
                               "damage_png": str(png_d), "damage_pdf": str(pdf_d),
                               "step": step, "inc": inc, "u2_mm": fd["u2_mm"], "rf2_kN": fd["rf2_kN"],
                               "max_d_nodal": fd["max_d_nodal"], "max_sdv1_raw": fd["max_sdv1_raw"],
                               "tip_xy": fd["tip_xy"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
