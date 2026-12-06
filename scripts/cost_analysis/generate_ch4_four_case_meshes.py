#!/usr/bin/env python3
"""Generate Chapter 4 Fig 4.3 (four-case mesh comparison) without trigger boundary lines."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.patches import Rectangle

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10.0,
    "axes.labelsize": 10.5,
    "axes.titlesize": 11.2,
    "xtick.labelsize": 9.0,
    "ytick.labelsize": 9.0,
    "legend.fontsize": 8.4,
    "grid.alpha": 0.32,
})

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
OUT_DIR = ROOT / "docs" / "overleaf-thesis" / "figures"
B1 = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\33741928-f5d2-4760-9a10-3a07ae7aab8c\scratch\band_bundles\case1_band")
B2 = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\33741928-f5d2-4760-9a10-3a07ae7aab8c\scratch\band_bundles\case2_band")


def _load_inp_layer1_polys(inp_path, state_json=None):
    d_nodal = None
    if state_json is not None:
        st = json.loads(Path(state_json).read_text(encoding="utf-8"))
        d_nodal = {int(k): float(v) for k, v in st["d_nodal"].items()}
    nodes = {}
    polys = []
    elem_d = []
    mode = None
    in_elem = False
    with open(inp_path, "r", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("**"):
                continue
            if s.startswith("*"):
                u = s.upper()
                if u.startswith("*NODE"):
                    mode = "NODE"
                    in_elem = False
                elif u.startswith("*ELEMENT"):
                    mode = "ELEM"
                    if "PHYS" in inp_path.name.upper():
                        in_elem = True
                    else:
                        in_elem = any(k in u for k in ("ELSET=PHASE_QUAD", "ELSET=PHASE_TRI", "TYPE=U1", "TYPE=U3"))
                else:
                    mode = None
                    in_elem = False
                continue
            parts = [p.strip() for p in s.split(",") if p.strip()]
            if mode == "NODE" and len(parts) >= 3:
                nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
            elif mode == "ELEM" and in_elem and len(parts) >= 4:
                cids = [int(nid) for nid in parts[1:]]
                polys.append([nodes[nid] for nid in cids])
                if d_nodal is not None:
                    elem_d.append(sum(d_nodal.get(nid, 0.0) for nid in cids) / float(len(cids)))
    if d_nodal is not None:
        return np.array(polys, dtype=object), np.array(elem_d)
    return np.array(polys, dtype=object)


def _load_json_mesh_polys(json_path):
    d = json.loads(Path(json_path).read_text(encoding="utf-8"))
    nodes = {int(k): v for k, v in d["node_coords"].items()}
    d_nodal = {int(k): float(v) for k, v in d["d_nodal"].items()}
    polys = [np.array([nodes[int(nid)] for nid in el]) for el in d["elements"]]
    elem_d = [float(np.mean([d_nodal.get(int(nid), 0.0) for nid in el])) for el in d["elements"]]
    return polys, np.array(elem_d)


def _poly_areas(polys):
    areas = []
    for p in polys:
        xs = [pt[0] for pt in p]
        ys = [pt[1] for pt in p]
        n = len(p)
        a = 0.5 * abs(sum(xs[i] * ys[(i + 1) % n] - xs[(i + 1) % n] * ys[i] for i in range(n)))
        areas.append(a)
    return areas


def build_four_case_meshes():
    c1_n = _load_inp_layer1_polys(ROOT / "models/computational_cost_analysis/case1/normal/PK_COST_CASE1_NORMAL.inp")
    c1_m, c1_d = _load_inp_layer1_polys(
        B1 / "PK_METHOD_C_CASE1_CYCLE4_PHYS.inp",
        B1 / "PK_METHOD_C_CASE1_CYCLE4_damage_field.json",
    )
    c2_n = _load_inp_layer1_polys(ROOT / "models/computational_cost_analysis/case2/normal/PK_COST_CASE2_NORMAL.inp")
    c2_m, c2_d = _load_inp_layer1_polys(
        B2 / "PK_METHOD_C_CASE2_CYCLE4_PHYS.inp",
        B2 / "PK_METHOD_C_CASE2_CYCLE4_damage_field.json",
    )
    c3_n = _load_inp_layer1_polys(ROOT / "models/computational_cost_analysis/case3/normal/PK_COST_CASE3_NORMAL.inp")
    c3_m, c3_d = _load_inp_layer1_polys(
        Path(r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_CYCLE53.inp"),
        ROOT / "models/pandey_kumar_mode1/290_method_c_case3/local_windows_full_run/PK_METHOD_C_CASE3_CYCLE53_state.json",
    )
    c5_n = _load_inp_layer1_polys(ROOT / "models/computational_cost_analysis/case5/normal/PK_COST_CASE5_NORMAL.inp")
    c5_m, c5_d = _load_json_mesh_polys(ROOT / "docs/meetings/2026-12-02/extracted_data/case5_cycle5.json")

    assert len(c1_m) == 9721, f"Expected 9721 for Case 1 Cycle 4 band, got {len(c1_m)}"
    assert len(c2_m) == 11990, f"Expected 11990 for Case 2 Cycle 4 band, got {len(c2_m)}"

    fig, axes = plt.subplots(
        4, 2, figsize=(13.2, 20.0), dpi=200, facecolor="white",
        gridspec_kw={"height_ratios": [1.0, 1.0, 1.55, 1.0], "hspace": 0.34, "wspace": 0.18},
    )

    def plot_norm(ax, polys, title, edge_lw, area_thresh, xlim=(-0.02, 1.02), ylim=(-0.02, 1.02)):
        areas = _poly_areas(polys)
        fcs = ["#bbdefb" if a < area_thresh else "#f5f5f5" for a in areas]
        ax.add_collection(PolyCollection(polys, facecolors=fcs, edgecolors="#263238", linewidths=edge_lw, antialiaseds=True))
        ax.set_xlim(*xlim); ax.set_ylim(*ylim); ax.set_aspect("equal")
        ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
        ax.set_title(title, fontsize=10.3, weight="bold", pad=7)

    def plot_inc(ax, polys, elem_d, title, edge_lw, area_thresh, xlim=(-0.02, 1.02), ylim=(-0.02, 1.02)):
        areas = _poly_areas(polys)
        fcs = ["#d32f2f" if dv >= 0.5 else ("#ffe0b2" if a < area_thresh else "#f5f5f5") for a, dv in zip(areas, elem_d)]
        ax.add_collection(PolyCollection(polys, facecolors=fcs, edgecolors="#263238", linewidths=edge_lw, antialiaseds=True))
        ax.set_xlim(*xlim); ax.set_ylim(*ylim); ax.set_aspect("equal")
        ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
        ax.set_title(title, fontsize=10.3, weight="bold", pad=7)

    plot_norm(axes[0, 0], c1_n, "(a) Case 1 Area-Refined Fixed Mesh (30,056 el)", 0.18, 3.0e-5)
    plot_inc(axes[0, 1], c1_m, c1_d, "(b) Case 1 Final-Stage Band Mesh (9,721 el, Job 1425914)", 0.18, 3.0e-5)
    plot_norm(axes[1, 0], c2_n, "(c) Case 2 Area-Refined Fixed Mesh (33,085 el)", 0.18, 5.0e-5)
    plot_inc(axes[1, 1], c2_m, c2_d, "(d) Case 2 Final-Stage Band Mesh (11,990 el, Job 1425915)", 0.18, 5.0e-5)
    plot_norm(axes[2, 0], c3_n, "(e) Case 3 Area-Refined Fixed Mesh (146,747 el)", 0.08, 0.06, xlim=(-1.5, 66.5), ylim=(-2.0, 122.0))
    plot_inc(axes[2, 1], c3_m, c3_d, "(f) Case 3 Incremental Narrow-Band Mesh (28,697 el; 26,611 HPC)", 0.16, 0.06, xlim=(-1.5, 66.5), ylim=(-2.0, 122.0))
    plot_norm(axes[3, 0], c5_n, "(g) Case 5 Area-Refined Fixed Mesh (155,054 el)", 0.08, 3.0e-5)
    plot_inc(axes[3, 1], c5_m, c5_d, "(h) Case 5 Incremental Corridor Mesh (15,708 el)", 0.18, 3.0e-5)

    handles = [
        Rectangle((0, 0), 1, 1, facecolor="#f5f5f5", edgecolor="#263238", label="Coarse Background Mesh"),
        Rectangle((0, 0), 1, 1, facecolor="#bbdefb", edgecolor="#263238", label=r"Area-Refined Fixed Zone ($h \leq l_0/2$)"),
        Rectangle((0, 0), 1, 1, facecolor="#ffe0b2", edgecolor="#263238", label=r"Adaptive Refined Region ($h \leq l_0/2$)"),
        Rectangle((0, 0), 1, 1, facecolor="#d32f2f", edgecolor="#263238", label=r"Active Crack Path ($d \geq 0.5$)"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=4, fontsize=9.2, frameon=True, bbox_to_anchor=(0.5, 0.005))

    out = OUT_DIR / "fig_ch4_four_case_meshes.png"
    fig.savefig(out, dpi=200, facecolor="white", bbox_inches="tight", pad_inches=0.16)
    plt.close(fig)
    print("Saved:", out)


if __name__ == "__main__":
    build_four_case_meshes()
