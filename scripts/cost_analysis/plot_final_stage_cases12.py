# -*- coding: utf-8 -*-
"""
Generates final-stage mesh + damage frames and RF2-u2 load-displacement comparison figures
for Task 1 (Cases 1 and 2 with final-stage full remaining-area refinement).
Reads lightweight downloaded files:
  - METHOD_C_CASE{1,2}_FULL_RUN_SUMMARY.json
  - PK_METHOD_C_CASE{1,2}_CYCLE{k}_PHYS.inp
  - PK_METHOD_C_CASE{1,2}_CYCLE{k}_damage_field.json
  - PK_METHOD_C_CASE{1,2}_CYCLE*.dat
"""
import os
import sys
import json
import pathlib
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.patches import Circle, Rectangle
from matplotlib.colors import Normalize


def parse_phys_inp(path):
    nodes = {}
    elems = []
    mode = None
    with open(path, "r") as f:
        for line in f:
            l = line.strip()
            if not l or l.startswith("**"):
                continue
            if l.startswith("*"):
                u = l.upper()
                if u.startswith("*NODE"):
                    mode = "NODE"
                elif u.startswith("*ELEMENT"):
                    mode = "ELEM"
                else:
                    mode = None
                continue
            parts = [p.strip() for p in l.split(",") if p.strip()]
            if mode == "NODE" and len(parts) >= 3:
                nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
            elif mode == "ELEM" and len(parts) >= 4:
                elems.append([int(p) for p in parts[1:]])
    return nodes, elems


def parse_dat_rf(dat_path):
    pts = []
    if not os.path.isfile(dat_path):
        return pts
    with open(dat_path, "r", errors="replace") as f:
        for line in f:
            s = line.strip().split()
            if len(s) >= 3 and s[0] == "999999":
                try:
                    pts.append((abs(float(s[1])), abs(float(s[2]))))
                except ValueError:
                    pass
    return pts


def render_case_figure(case_num, run_dir, prev_rf_pts, out_png, hole=None):
    run_dir = pathlib.Path(run_dir)
    summary = json.loads((run_dir / ("METHOD_C_CASE%d_FULL_RUN_SUMMARY.json" % case_num)).read_text())
    cycles = summary["cycles"]
    last_cyc = cycles[-1]
    job_name = last_cyc["job_name"]
    rem_x_min = last_cyc.get("final_stage_x_min_mm")

    phys_inp = run_dir / (job_name + "_PHYS.inp")
    dmg_json = run_dir / (job_name + "_damage_field.json")
    nodes, elems = parse_phys_inp(str(phys_inp))
    dmg_data = json.loads(dmg_json.read_text())
    d_nodal = {int(k): float(v) for k, v in dmg_data["d_nodal"].items()}

    # Build polygons and element-averaged damage
    polys = []
    edvals = []
    for conn in elems:
        pts = [nodes[n] for n in conn if n in nodes]
        if len(pts) >= 3:
            polys.append(pts)
            edvals.append(sum(d_nodal.get(n, 0.0) for n in conn) / float(len(conn)))
    edvals = np.array(edvals)

    # Collect full RF curve across all cycles
    new_rf_all = [(0.0, 0.0)]
    final_cyc_rf = []
    for c in cycles:
        pts = parse_dat_rf(str(run_dir / (c["job_name"] + ".dat")))
        new_rf_all.extend(pts)
        if c["cycle"] == last_cyc["cycle"]:
            final_cyc_rf = pts
    new_rf_all = np.array(new_rf_all)
    final_cyc_rf = np.array(final_cyc_rf) if final_cyc_rf else np.zeros((0, 2))

    # Pre-final-stage narrow-band attempt RF (if rollback triggered)
    pre_dat = run_dir / (job_name + "_pre_final_stage.dat")
    pre_rf = np.array(parse_dat_rf(str(pre_dat))) if pre_dat.is_file() else np.zeros((0, 2))

    fig = plt.figure(figsize=(18.5, 6.4), dpi=180, facecolor="white")
    fig.suptitle(
        "Case %d Final-Stage Full Remaining-Area Refinement (Cycle %d: %d phys elems, full-area x >= %s mm)" % (
            case_num, last_cyc["cycle"], last_cyc["mesh_elements"],
            ("%.4f" % rem_x_min) if rem_x_min is not None else "N/A"
        ),
        fontsize=14.5, weight="bold", color="#14283c", y=0.975
    )

    # Panel 1: Final Mesh showing full remaining-area refinement
    ax1 = fig.add_axes([0.042, 0.12, 0.265, 0.75])
    pc_mesh = PolyCollection(polys, facecolors="#f2f6fa", edgecolors="#2b4c7e", linewidths=0.16, rasterized=True)
    ax1.add_collection(pc_mesh)
    ax1.plot([0.0, 0.5], [0.5, 0.5], color="#c0392b", lw=2.0, zorder=5)
    if rem_x_min is not None:
        ax1.axvline(rem_x_min, color="#d35400", ls="--", lw=1.6, label="Full-area x = %.3f mm" % rem_x_min)
        ax1.legend(loc="lower left", fontsize=8.5, framealpha=0.92)
    if hole:
        ax1.add_patch(Circle((hole[0], hole[1]), hole[2], facecolor="white", edgecolor="#1e3142", lw=1.2, zorder=6))
    ax1.set_xlim(-0.02, 1.02)
    ax1.set_ylim(-0.02, 1.02)
    ax1.set_aspect("equal")
    ax1.set_xlabel("x (mm)", fontsize=10.5, weight="bold")
    ax1.set_ylabel("y (mm)", fontsize=10.5, weight="bold")
    ax1.set_title("(a) Final-Stage Mesh (%d elems)" % last_cyc["mesh_elements"], fontsize=11.5, weight="bold")

    # Panel 2: Final Damage Contour on Refined Final Region
    ax2 = fig.add_axes([0.348, 0.12, 0.265, 0.75])
    cmap = plt.get_cmap("turbo")
    norm = Normalize(vmin=0.0, vmax=1.0)
    pc_dmg = PolyCollection(polys, array=edvals, cmap=cmap, norm=norm, edgecolors="none", rasterized=True)
    ax2.add_collection(pc_dmg)
    ax2.plot([0.0, 0.5], [0.5, 0.5], color="white", lw=1.6, zorder=5)
    if rem_x_min is not None:
        ax2.axvline(rem_x_min, color="white", ls="--", lw=1.2, alpha=0.85)
    if hole:
        ax2.add_patch(Circle((hole[0], hole[1]), hole[2], facecolor="white", edgecolor="#1e3142", lw=1.2, zorder=6))
    ax2.set_xlim(-0.02, 1.02)
    ax2.set_ylim(-0.02, 1.02)
    ax2.set_aspect("equal")
    ax2.set_xlabel("x (mm)", fontsize=10.5, weight="bold")
    ax2.set_ylabel("y (mm)", fontsize=10.5, weight="bold")
    ax2.set_title("(b) Terminal Damage d (tip: %.4f, %.4f)" % (summary["terminal_tip_x_mm"], summary["terminal_tip_y_mm"]),
                  fontsize=11.0, weight="bold")
    cax = fig.add_axes([0.620, 0.14, 0.012, 0.71])
    cb = fig.colorbar(pc_dmg, cax=cax)
    cb.set_label("Damage d (SDV1)", fontsize=10, weight="bold")

    # Panel 3: RF2 vs u2 curve highlighting resolved final stage
    ax3 = fig.add_axes([0.695, 0.14, 0.285, 0.71])
    ax3.plot(new_rf_all[:, 0], new_rf_all[:, 1], color="#0f4c81", lw=1.9, label="Method C (Cycles 0-%d)" % last_cyc["cycle"])
    if len(pre_rf) > 0:
        ax3.plot(pre_rf[:, 0], pre_rf[:, 1], color="#e67e22", lw=1.6, ls="--",
                 label="Narrow-band Cycle %d (coarse tail)" % last_cyc["cycle"])
    if len(final_cyc_rf) > 0:
        ax3.plot(final_cyc_rf[:, 0], final_cyc_rf[:, 1], color="#c0392b", lw=2.3,
                 marker="o", markersize=2.2,
                 label="Full-area Cycle %d (%d pts)" % (last_cyc["cycle"], len(final_cyc_rf)))
    ax3.set_xlabel("Displacement u2 (mm)", fontsize=10.5, weight="bold")
    ax3.set_ylabel("Reaction Force RF2 (kN)", fontsize=10.5, weight="bold")
    ax3.set_title("(c) Load-Displacement & Resolved Final Stage", fontsize=11.5, weight="bold")
    ax3.grid(True, alpha=0.35)
    ax3.legend(loc="upper left", fontsize=8.2, framealpha=0.92)
    ax3.annotate(
        "Peak: %.4f kN\nTerminal: %.6f kN\n@ u2 = %.6f mm" % (
            summary["peak_rf2_kn"], summary["terminal_rf2_kn"], last_cyc["terminal_u2_mm"]
        ),
        xy=(0.03, 0.62), xycoords="axes fraction",
        fontsize=8.3, bbox=dict(boxstyle="round,pad=0.35", fc="#f8f9fa", ec="#7f8c8d", alpha=0.94)
    )

    out_png = pathlib.Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=180)
    plt.close(fig)
    print("WROTE FIGURE:", out_png)


if __name__ == "__main__":
    case_num = int(sys.argv[1])
    run_dir = sys.argv[2]
    out_png = sys.argv[3]
    hole = (0.65, 0.65, 0.10) if case_num == 2 else None
    render_case_figure(case_num, run_dir, None, out_png, hole=hole)
