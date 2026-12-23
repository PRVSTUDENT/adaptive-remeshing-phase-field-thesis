#!/usr/bin/env python3
"""Audit C3 cycle15 h/l0 around central hole all directions + ahead of tip."""
import json, math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Circle

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
here = ROOT / "results/validation/adaptive_increment_controller_v1"
snap_p = here / "autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/attempts/cycle15_att01_h0/mesh_damage_snapshot.json"
cfg = json.loads((here / "autonomous_driver_configs/case3_v11.json").read_text())
l0 = float(cfg["l0_mm"])
hc = next(v for v in cfg["geometry"]["voids"] if v["name"] == "central_hole")
hx, hy, rr = float(hc["x"]), float(hc["y"]), float(hc["r"])
s = json.loads(snap_p.read_text())
nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
quads = {int(q[0]): [int(x) for x in q[1:]] for q in s["quads"]}
tris = {int(t[0]): [int(x) for x in t[1:]] for t in s["tris"]}
dn = {int(r[0]): float(r[1]) for r in s["d_node"]}
tip = s.get("tip_xy_mm") or [0.0, 0.0]
tip_ang = math.degrees(math.atan2(float(tip[1]) - hy, float(tip[0]) - hx)) % 360.0
# 8 compass sectors centered on compass directions
SECTORS = [("E", -22.5, 22.5), ("NE", 22.5, 67.5), ("N", 67.5, 112.5), ("NW", 112.5, 157.5),
           ("W", 157.5, 202.5), ("SW", 202.5, 247.5), ("S", 247.5, 292.5), ("SE", 292.5, 337.5)]

def ang_in(a, lo, hi):
    a = a % 360.0
    if lo < 0:
        return ang_in(a, lo + 360.0, hi + 360.0) if a < hi + 360.0 else False
    if hi > 360.0:
        return (lo <= a < 360.0) or (0.0 <= a < hi - 360.0)
    return lo <= a < hi

def hval(conn):
    pts = [nodes[int(k)] for k in conn]; m = len(pts)
    area = abs(sum(pts[i][0] * pts[(i + 1) % m][1] - pts[(i + 1) % m][0] * pts[i][1]
                   for i in range(m))) / 2.0
    return math.sqrt(area) / l0

els = []
for eid, conn in list(quads.items()) + list(tris.items()):
    pts = [nodes[int(k)] for k in conn]
    cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
    r = math.hypot(cx - hx, cy - hy)
    ang = math.degrees(math.atan2(cy - hy, cx - hx)) % 360.0
    mx = max(dn[int(k)] for k in conn); mean_d = sum(dn[int(k)] for k in conn) / len(conn)
    els.append({"eid": eid, "conn": conn, "cx": cx, "cy": cy, "r": r, "ang": ang,
                "h": hval(conn), "max_d": mx, "mean_d": mean_d,
                "pts": pts, "n_nodes": len(conn)})
# ring audit: r in [hole_r, hole_r + 6*l0] (4*l0 disc + 2*l0 guard margin)
ring_lo = rr - 1e-9
ring_hi = rr + 6.0 * l0 + 1e-9
ring = [e for e in els if ring_lo <= e["r"] <= ring_hi]
audit = {
    "schema": "C3_CYCLE15_CENTRAL_HOLE_AUDIT_V1",
    "snapshot": str(snap_p.relative_to(ROOT)).replace("\\", "/"),
    "cycle": int(s["cycle"]), "attempt_id": s.get("attempt_id"), "u2_mm": s.get("u2_mm"),
    "rf2_kN": s.get("rf2_kN"), "l0_mm": l0,
    "central_hole_center_mm": [hx, hy], "central_hole_radius_mm": rr,
    "tip_xy_mm": [float(tip[0]), float(tip[1])],
    "tip_angle_deg": round(tip_ang, 3),
    "ring_definition": {"r_min_mm": rr, "r_max_mm": round(rr + 6.0 * l0, 4),
                        "note": "hole rim to 4*l0 hotspot disc + 2*l0 guard margin"},
    "ring_elements": len(ring),
    "sectors": {},
}
for name, lo, hi in SECTORS:
    sub = [e for e in ring if ang_in(e["ang"], lo, hi)]
    dmg = [e for e in sub if e["max_d"] >= 0.3]
    coarse = [e for e in sub if e["h"] > 0.5001]
    coarse_dmg = [e for e in dmg if e["h"] > 0.5001]
    audit["sectors"][name] = {
        "angle_range_deg": [lo, hi],
        "contains_tip": ang_in(tip_ang, lo, hi),
        "elem_count": len(sub),
        "h_max_l0": round(max((e["h"] for e in sub), default=0.0), 4),
        "h_median_l0": round(float(np.median([e["h"] for e in sub])), 4) if sub else None,
        "h_le_0p5_frac": round(sum(1 for e in sub if e["h"] <= 0.5001) / len(sub), 4) if sub else None,
        "coarse_gt_0p5_count": len(coarse),
        "damage_elem_count_maxd_ge_0p3": len(dmg),
        "damage_h_max_l0": round(max((e["h"] for e in dmg), default=0.0), 4),
        "coarse_damage_count": len(coarse_dmg),
        "max_node_d_in_sector": round(max((e["max_d"] for e in sub), default=0.0), 4),
    }
audit["ring_totals"] = {
    "damage_elem_count_maxd_ge_0p3": sum(1 for e in ring if e["max_d"] >= 0.3),
    "coarse_damage_count": sum(1 for e in ring if e["max_d"] >= 0.3 and e["h"] > 0.5001),
    "coarse_elem_count": sum(1 for e in ring if e["h"] > 0.5001),
    "h_max_l0": round(max((e["h"] for e in ring), default=0.0), 4),
}
# ahead sectors: tip sector and adjacent sectors
tip_sector = next((n for n, lo, hi in SECTORS if ang_in(tip_ang, lo, hi)), None)
audit["ahead_tip"] = {
    "tip_sector": tip_sector,
    "tip_sector_coarse_damage_count": audit["sectors"].get(tip_sector, {}).get("coarse_damage_count", 0),
    "neighbor_sectors": [SECTORS[(i - 1) % 8][0] for i, (n, _, _) in enumerate(SECTORS) if n == tip_sector]
                        + [SECTORS[(i + 1) % 8][0] for i, (n, _, _) in enumerate(SECTORS) if n == tip_sector],
}
audit["coarse_damage_elements"] = sorted(
    [{"eid": e["eid"], "cx_mm": round(e["cx"], 4), "cy_mm": round(e["cy"], 4),
      "r_from_hole_center_mm": round(e["r"], 4), "angle_deg": round(e["ang"], 2),
      "h_over_l0": round(e["h"], 4), "max_node_d": round(e["max_d"], 4)}
     for e in ring if e["max_d"] >= 0.3 and e["h"] > 0.5001],
    key=lambda d: (-d["h_over_l0"], d["eid"]),
)
out_json = here / "C3_V21DISC4L0_R2_CYCLE15_HOLE_AUDIT_20261223.json"
out_json.write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8")
# Figure 2x2
fig, axs = plt.subplots(2, 2, figsize=(17, 14), dpi=150)
zoom = (hx - 20, hx + 22, hy - 18, hy + 24)
def draw_field(ax, field, cmap, norm, title, bounds, show_coarse=True, edges=True):
    polys = [e["pts"] for e in els if bounds[0] <= e["cx"] <= bounds[1] and bounds[2] <= e["cy"] <= bounds[3]]
    vals = [field(e) for e in els if bounds[0] <= e["cx"] <= bounds[1] and bounds[2] <= e["cy"] <= bounds[3]]
    pc = PolyCollection(polys, array=np.asarray(vals, dtype=float), cmap=cmap, norm=norm,
                        edgecolors=("#555555" if edges else "none"), linewidths=0.18)
    ax.add_collection(pc)
    ax.add_patch(Circle((hx, hy), rr, fill=True, facecolor="white", edgecolor="#222222", linewidth=1.4, zorder=5))
    ax.plot(float(tip[0]), float(tip[1]), marker="*", color="#ff2d2d", markersize=18, zorder=8)
    for sname, lo, hi in SECTORS:
        mid = math.radians((lo + hi) / 2.0)
        ax.plot([hx + (rr - 1.0) * math.cos(mid), hx + (rr + 8.0 * l0) * math.cos(mid)],
                [hy + (rr - 1.0) * math.sin(mid), hy + (rr + 8.0 * l0) * math.sin(mid)],
                color="#666666", linewidth=0.8, linestyle=":", zorder=6)
        ax.text(hx + (rr + 9.5 * l0) * math.cos(mid), hy + (rr + 9.5 * l0) * math.sin(mid), sname,
                fontsize=8, ha="center", va="center", zorder=9)
    if show_coarse:
        for e in ring:
            if e["max_d"] >= 0.3 and e["h"] > 0.5001:
                ax.add_patch(plt.Polygon(e["pts"], closed=True, fill=False, edgecolor="#d62728", linewidth=1.3, zorder=7))
    ax.set_xlim(bounds[0], bounds[1]); ax.set_ylim(bounds[2], bounds[3]); ax.set_aspect("equal")
    ax.set_title(title, fontsize=10); ax.grid(False)
    return pc
pc1 = draw_field(axs[0, 0], lambda e: e["h"], "viridis", Normalize(0.0, 1.6),
                 "C3 cycle15 central-hole ring mesh h/l0 (red=coarse damage elems, star=tip)", zoom)
fig.colorbar(pc1, ax=axs[0, 0], fraction=0.046, label="h/l0")
pc2 = draw_field(axs[0, 1], lambda e: e["mean_d"], "magma", Normalize(0.0, 1.0),
                 "C3 cycle15 central-hole damage (element mean d)", zoom)
fig.colorbar(pc2, ax=axs[0, 1], fraction=0.046, label="damage d")
ahead = (hx - 12, hx + 14, hy + 4, hy + 24)
pc3 = draw_field(axs[1, 0], lambda e: e["h"], "viridis", Normalize(0.0, 2.5),
                 "C3 cycle15 ahead-tip/N-rim close-up h/l0 (red=coarse damage elems)", ahead)
fig.colorbar(pc3, ax=axs[1, 0], fraction=0.046, label="h/l0")
names = [n for n, _, _ in SECTORS]
hmax_dmg = [audit["sectors"][n]["damage_h_max_l0"] for n in names]
cd = [audit["sectors"][n]["coarse_damage_count"] for n in names]
x = np.arange(len(names))
bars = axs[1, 1].bar(x, hmax_dmg, color=["#d62728" if c > 0 else "#4c72b0" for c in cd])
axs[1, 1].axhline(0.5, color="black", linestyle="--", linewidth=1.0, label="h = l0/2")
axs[1, 1].set_xticks(x); axs[1, 1].set_xticklabels(names)
axs[1, 1].set_ylabel("max h/l0 of damage-bearing ring elems")
axs[1, 1].set_title("C3 cycle15 hole-ring directional audit (bar labels = coarse-damage elems)")
for b, c in zip(bars, cd):
    axs[1, 1].text(b.get_x() + b.get_width() / 2, b.get_height() + 0.03, str(c), ha="center", fontsize=9)
axs[1, 1].legend()
fig.tight_layout()
out_png = here / "C3_V21DISC4L0_R2_CYCLE15_HOLE_AUDIT_20261223.png"
fig.savefig(out_png, bbox_inches="tight")
print(json.dumps({
    "out_json": str(out_json), "out_png": str(out_png), "tip_xy_mm": tip, "tip_angle_deg": round(tip_ang, 2),
    "ring_totals": audit["ring_totals"], "ahead_tip": audit["ahead_tip"],
    "sectors": audit["sectors"],
    "coarse_damage_elements": audit["coarse_damage_elements"][:30],
}, indent=2))
