#!/usr/bin/env python3
"""Build Case 3 Variant B R=6*l0 initial donor mesh using the same generic step-0 disc builder,
and render mesh-only / damage-only preview images for author visual approval."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.patches import Circle
from matplotlib.colors import Normalize

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "results/validation/cross_benchmark_resolution_v2"))
import build_disc_donor_meshes_20261222 as bd  # noqa: E402

PKG = REPO / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
OUTDIR = HERE / "disc_donor_approval_20261222"
SPEC = {
    "case": "case3",
    "l0": 0.285,
    "gc": 0.00228,
    "base": PKG / "P3_case3_c00_exp5_r2_donor_v1_entryq/solve/PK_C3_C00_EXP5R2_DONOR_V1.inp",
    "out_dir": PKG / "P3_case3_disc6l0_donor_v21",
    "deck": "PK_C3_DISC6L0_D0.inp",
    "job": "PK_C3_DISC6L0_D0",
    "notch_xy": (10.0, 70.0),
    "plate": (0.0, 65.0, 0.0, 120.0),
    "slit_y": 70.0,
    "slit_a0": 10.0,
    "slit_thickness": 0.4,
    "holes": bd.C3_HOLES,
    "annulus_holes": [],
    "rp": (20.0, 100.0),
    "load_target": None,
    "disc_basis": "geometric open-notch tip (10,70); slit thickness 0.4 mm; Variant B larger initial disc R=6*l0",
    "disc_radius_l0": 6.0,
    "image_name": "C3_disc6l0_preview_mesh_only.png",
}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def render_previews(nodes, quads, tris):
    all_conns = list(quads.values()) + list(tris.values())
    polys = [[nodes[n] for n in c] for c in all_conns]
    l0 = float(SPEC["l0"])
    R = float(SPEC["disc_radius_l0"]) * l0
    tx, ty = SPEC["notch_xy"]
    x0, x1, y0, y1 = SPEC["plate"]
    OUTDIR.mkdir(parents=True, exist_ok=True)

    # mesh-only preview (no title): full plate mesh + requested disc outline annotation
    mp = OUTDIR / "C3_DISC6L0_preview_mesh_only.png"
    fig, ax = plt.subplots(figsize=(7.2, 8.4), dpi=180)
    ax.add_collection(PolyCollection(polys, facecolors="white", edgecolors="#1a1a1a",
                                     linewidths=0.12, antialiased=True))
    for hx, hy, rr in SPEC["holes"]:
        ax.add_patch(Circle((hx, hy), rr, facecolor="white", edgecolor="black", linewidth=0.9, zorder=5))
    ax.add_patch(Circle((tx, ty), R, fill=False, edgecolor="#d62728", linewidth=1.8, linestyle="--", zorder=8))
    ax.plot([tx], [ty], marker="*", color="#d62728", ms=10, zorder=9)
    ax.set_xlim(x0 - 2.0, x1 + 2.0); ax.set_ylim(y0 - 2.0, y1 + 2.0)
    ax.set_aspect("equal"); ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
    ax.grid(False)
    fig.tight_layout(); fig.savefig(mp, bbox_inches="tight", facecolor="white", dpi=180); plt.close(fig)

    # damage-only preview (virgin step-0 donor d=0), inferno fixed 0..1, required label, no title
    dp = OUTDIR / "C3_DISC6L0_preview_damage_only.png"
    fig, ax = plt.subplots(figsize=(7.2, 8.4), dpi=180)
    pc = PolyCollection(polys, array=np.zeros(len(polys), dtype=float), cmap="inferno",
                        norm=Normalize(vmin=0.0, vmax=1.0), edgecolors="none", linewidths=0.0, antialiased=False)
    ax.add_collection(pc)
    for hx, hy, rr in SPEC["holes"]:
        ax.add_patch(Circle((hx, hy), rr, facecolor="white", edgecolor="none", zorder=5))
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    cb = fig.colorbar(pc, ax=ax, fraction=0.046, pad=0.03, label="Phase-field damage, d")
    cb.set_ticks([0.0, 0.25, 0.5, 0.75, 1.0]); cb.ax.tick_params(labelsize=8)
    fig.tight_layout(); fig.savefig(dp, bbox_inches="tight", facecolor="white", dpi=180); plt.close(fig)
    return mp, dp


def main():
    audit, nodes, quads, tris = bd.refine_step0(SPEC)
    mp, dp = render_previews(nodes, quads, tris)
    out_deck = SPEC["out_dir"] / SPEC["deck"]
    result = {
        "schema": "C3_DISC6L0_DONOR_PREVIEW_APPROVAL_V1",
        "date": "2026-12-25",
        "status": "AWAITING_AUTHOR_VISUAL_APPROVAL_BEFORE_VARIANT_B_SUBMISSION",
        "case_id": "case3",
        "variant": "B_fewer_transfers_larger_disc_R6l0",
        "disc_radius_l0": float(SPEC["disc_radius_l0"]),
        "disc_radius_mm": float(SPEC["disc_radius_l0"]) * float(SPEC["l0"]),
        "disc_center_xy_mm": list(SPEC["notch_xy"]),
        "h_allowed_over_l0": 0.5,
        "holes_annuli": "same three holes, no annulus refinement (same as current Case3 disc framework)",
        "base_deck": audit["base_deck"],
        "base_sha256": audit["base_sha256"],
        "donor_deck": str(out_deck.relative_to(REPO)).replace("\\", "/"),
        "donor_sha256": sha(out_deck),
        "nphys": audit["nphys"], "nodes": audit["nodes"], "q4": audit["q4"], "t3": audit["t3"],
        "disc_elems": audit["disc_elems"],
        "disc_h_sqrt_area_over_l0_max": audit["disc_h_sqrt_area_over_l0_max"],
        "disc_h_sqrt_area_over_l0_median": audit["disc_h_sqrt_area_over_l0_median"],
        "disc_h_max_edge_over_l0_max": audit["disc_h_max_edge_over_l0_max"],
        "disc_frac_h_le_0p5": audit["disc_frac_h_le_0p5"],
        "disc_frac_h_edge_le_0p5": audit["disc_frac_h_edge_le_0p5"],
        "annulus_elems": audit["annulus_elems"],
        "hole_checks": audit["hole_checks"],
        "passes": audit["passes"],
        "remesh_routine": audit["remesh_routine"],
        "properties": audit["properties"],
        "preview_mesh_only_png": str(mp.relative_to(REPO)).replace("\\", "/"),
        "preview_mesh_only_sha256": sha(mp),
        "preview_damage_only_png": str(dp.relative_to(REPO)).replace("\\", "/"),
        "preview_damage_only_sha256": sha(dp),
        "notes": "Variant B initial donor built with same generic step-0 disc builder as R=4*l0 donor; only initial disc radius changed from R=4*l0=1.14 mm to R=6*l0=1.71 mm at (10,70 mm). Damage-only preview is virgin step-0 d=0 with inferno d=0-1 and required colorbar label. Do not submit Variant B until author approves these previews.",
    }
    out = HERE / "C3_V21DISC6L0_DONOR_PREVIEW_20261225.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("donor_deck", "donor_sha256", "nphys", "nodes", "disc_elems",
                                             "disc_h_sqrt_area_over_l0_max", "disc_h_max_edge_over_l0_max",
                                             "hole_checks", "preview_mesh_only_png", "preview_damage_only_png")}, indent=2))


if __name__ == "__main__":
    main()
