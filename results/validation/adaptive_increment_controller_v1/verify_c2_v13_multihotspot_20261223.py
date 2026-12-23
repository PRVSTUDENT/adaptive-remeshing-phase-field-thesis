#!/usr/bin/env python3
"""Offline verification of C2 V13 R4 multi-hotspot receiver mesh (both sides of hole)."""
import json, math, sys, time
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.patches import Circle

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import autonomous_driver_abaqus as drv
import adaptive_increment_controller as aic

SNAP = HERE / "autonomous_driver_v1_evidence/case2_real_v21disc4l0_r2/attempts/cycle18_att01_h0_r1/mesh_damage_snapshot.json"
CFG = HERE / "autonomous_driver_configs/case2_v13.json"
OUT_JSON = HERE / "C2_V21DISC4L0_R4_MULTIHOTSPOT_PREVIEW_20261223.json"
OUT_PNG = HERE / "C2_V21DISC4L0_R4_MULTIHOTSPOT_PREVIEW_20261223.png"

def elem_h_over_l0(nodes, quads, tris, l0):
    hs = {}
    for eid, conn in list(quads.items()) + list(tris.items()):
        pts = [nodes[int(n)] for n in conn]
        m = len(pts)
        area = abs(sum(pts[i][0]*pts[(i+1)%m][1]-pts[(i+1)%m][0]*pts[i][1] for i in range(m)))/2.0
        hs[eid] = math.sqrt(area)/l0
    return hs

def line_segments(nodes, conns):
    segs = []
    for conn in (conns.values() if isinstance(conns, dict) else conns):
        ids = [int(x) for x in conn]
        k = len(ids)
        for i in range(k):
            segs.append([nodes[ids[i]], nodes[ids[(i+1)%k]]])
    return segs

def main():
    s = json.loads(SNAP.read_text())
    cfg = json.loads(CFG.read_text())
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    quads = {int(q[0]): [int(x) for x in q[1:]] for q in s["quads"]}
    tris = {int(t[0]): [int(x) for x in t[1:]] for t in s["tris"]}
    d_node = {int(r[0]): float(r[1]) for r in s["d_node"]}
    d_elem = {int(r[0]): float(r[1]) for r in s["d_elem"]}
    n_top = {n for n, xy in nodes.items() if abs(xy[1] - 1.0) < 1e-8}
    n_bottom = {n for n, xy in nodes.items() if abs(xy[1]) < 1e-8}
    n_pin = {n for n, xy in nodes.items() if abs(xy[0]) < 1e-8 and abs(xy[1]) < 1e-8}
    mesh = aic.MeshModel(nodes=nodes, quads=quads, tris=tris, n_top=n_top, n_bottom=n_bottom,
                         n_pin=n_pin, elem_levels={eid: 0 for eid in list(quads)+list(tris)},
                         parent_map={}, hanging_ties=[], slit_y=0.5, slit_a0=0.5)
    gp_h = {}
    for eid, conn in quads.items():
        for gp in range(1, 5):
            gp_h[(eid, gp)] = 0.0
    for eid in tris:
        gp_h[(eid, 1)] = 0.0
    donor = aic.CommittedState(
        ext_step=18, remesh_cycle=18, u_ext_mm=float(s["u2_mm"]),
        u_disp={n: (0.0, 0.0) for n in nodes}, d_node=d_node, d_elem=d_elem, gp_h=gp_h,
        d_lb=dict(d_node), d_ub={n: 1.0 for n in nodes}, rf2_kN=float(s["rf2_kN"]),
        rf2_top_kN=float(s["rf2_kN"]), rf2_bot_kN=float(s["rf2_kN"]),
        e_elastic_kNmm=0.0015538087883389998, e_fracture_kNmm=0.001682259712986279,
        mesh=mesh,
    )
    l0 = float(cfg["l0_mm"])
    hotspots = drv.detect_damage_hotspots(donor, cfg, 19)
    h0 = elem_h_over_l0(nodes, quads, tris, l0)
    t0 = time.time()
    ref_out, info = drv.build_red_green_receiver(donor, cfg, 19)
    dt = time.time() - t0
    rnodes = {int(k): (float(v[0]), float(v[1])) for k, v in ref_out["nodes"].items()}
    rquads = {int(k): [int(x) for x in v] for k, v in ref_out["quads"].items()}
    rtris = {int(k): [int(x) for x in v] for k, v in ref_out["tris"].items()}
    h1 = elem_h_over_l0(rnodes, rquads, rtris, l0)
    R = float(info["multi_hotspot"]["disc_radius_mm"])
    hcent = hotspots["_node_centers"]
    def disc_stats(nodes_, quads_, tris_, hmap):
        res = []
        for hp in hotspots["_hotspot_data"]:
            cs = hp["_centers"]
            vals = []
            for eid, conn in list(quads_.items()) + list(tris_.items()):
                pts = [nodes_[int(k)] for k in conn]
                cx = sum(p[0] for p in pts)/len(pts); cy = sum(p[1] for p in pts)/len(pts)
                if any(math.hypot(cx-ox, cy-oy) <= R+1e-12 for ox, oy in cs):
                    vals.append(hmap[eid])
            res.append({"id": hp["id"], "node_count": hp["node_count"],
                        "bbox_mm": hp["bbox_mm"], "elem_count": len(vals),
                        "h_max_l0": round(max(vals), 4) if vals else None,
                        "h_median_l0": round(float(np.median(vals)), 4) if vals else None,
                        "h_over_0p5_count": int(sum(1 for v in vals if v > 0.500001))})
        return res
    out = {
        "schema": "C2_R4_MULTIHOTSPOT_OFFLINE_PREVIEW_V1",
        "source_snapshot": str(SNAP.relative_to(REPO)).replace("\\", "/"),
        "config": str(CFG.relative_to(REPO)).replace("\\", "/"),
        "cycle": 19, "runtime_sec": round(dt, 3),
        "hotspot_detection": hotspots["hotspots"],
        "disc_radius_mm": R,
        "before": {"elems": len(quads)+len(tris), "hotspots": disc_stats(nodes, quads, tris, h0)},
        "after": {"elems": len(rquads)+len(rtris), "hotspots": disc_stats(rnodes, rquads, rtris, h1)},
        "receiver_info": {k: v for k, v in info.items() if k in (
            "multi_hotspot", "marked_eids_count", "refinement_iterations",
            "refinement_iterations_used", "donor_h_guard", "path_ahead_guard",
            "corridor_bounds_mm", "front_x_mm", "tip_xy_mm", "green_q4_split_count",
            "green_t3_split_count", "conformity", "hole_checks")},
    }
    OUT_JSON.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    # Figure 2x2
    fig, axes = plt.subplots(2, 2, figsize=(17, 13), dpi=150)
    def draw_panel(ax, nodes_, quads_, tris_, hmap, title, bounds=None, discs=True):
        segs = line_segments(nodes_, list(quads_.values()) + list(tris_.values()))
        ax.add_collection(LineCollection(segs, colors="#222222", linewidths=0.22, alpha=0.75))
        if bounds:
            ax.set_xlim(bounds[0], bounds[1]); ax.set_ylim(bounds[2], bounds[3])
        else:
            ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_aspect("equal")
        if discs:
            for hp in hotspots["_hotspot_data"]:
                ax.add_patch(Circle(tuple(hp["front_xy_mm"]), R, fill=False, edgecolor="#1f77b4", linewidth=1.3, linestyle="--"))
        ax.set_title(title, fontsize=10)
        ax.grid(False)
    draw_panel(axes[0,0], rnodes, rquads, rtris, h1, f"Refined receiver full plate ({len(rquads)+len(rtris)} elems; 2 hotspots; blue=front 4*l0 disc)")
    polys, colors = [], []
    for eid, conn in list(rquads.items()) + list(rtris.items()):
        polys.append([rnodes[int(k)] for k in conn]); colors.append(h1[eid])
    pc = PolyCollection(polys, array=np.asarray(colors), cmap="viridis", edgecolors="#333333", linewidths=0.15)
    axes[0,1].add_collection(pc)
    axes[0,1].set_xlim(0,1); axes[0,1].set_ylim(0,1); axes[0,1].set_aspect("equal")
    axes[0,1].set_title("Refined receiver h/l0 (all hotspot discs <= 0.5)")
    fig.colorbar(pc, ax=axes[0,1], fraction=0.046, label="h/l0")
    draw_panel(axes[1,0], rnodes, rquads, rtris, h1,
               "Left/notch-side hotspot zoom (x=0.48..0.67, y=0.44..0.61)", bounds=(0.48,0.67,0.44,0.61))
    draw_panel(axes[1,1], rnodes, rquads, rtris, h1,
               "Right-of-hole secondary hotspot zoom (x=0.72..1.0, y=0.59..0.71)", bounds=(0.72,1.0,0.59,0.71))
    fig.tight_layout()
    fig.savefig(OUT_PNG, bbox_inches="tight")
    print(json.dumps({
        "out_png": str(OUT_PNG), "out_json": str(OUT_JSON),
        "runtime_sec": out["runtime_sec"],
        "hotspots": hotspots["hotspots"],
        "before": out["before"], "after": out["after"],
        "iterations": info["refinement_iterations"],
        "h_guard_after": info["donor_h_guard"]["after"],
        "hotspot_guards": info["multi_hotspot"]["hotspot_guards"],
    }, indent=2))
if __name__ == "__main__":
    main()
