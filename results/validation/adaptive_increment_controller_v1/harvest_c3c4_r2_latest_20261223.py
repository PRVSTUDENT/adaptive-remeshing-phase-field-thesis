#!/usr/bin/env python3
"""Harvest/audit latest locally downloaded C3/C4 V21DISC4L0 R2 snapshot frames."""
import json, math, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
here = ROOT / "results/validation/adaptive_increment_controller_v1"
sys.path.insert(0, str(here))
import harvest_autodrv_run as harv

CASES = [
    ("case3", "case3_real_v21disc4l0_r2", "case3_v11.json"),
    ("case4", "case4_real_v21disc4l0_r2", "case4_v18.json"),
]


def latest_snapshot(case_dir: Path):
    best = None
    for p in sorted(case_dir.rglob("mesh_damage_snapshot.json")):
        try:
            d = json.loads(p.read_text())
            cyc = int(d.get("cycle", -1))
        except Exception:
            continue
        key = (cyc, str(d.get("attempt_id", "")), str(p))
        if best is None or key > best[0]:
            best = (key, p, d)
    return best[1], best[2]


def analyze(case, case_dir, cfg_name):
    snap_path, s = latest_snapshot(case_dir)
    cfg = json.loads((here / "autonomous_driver_configs" / cfg_name).read_text())
    l0 = float(cfg["l0_mm"]); R = 4.0 * l0
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    quads = {int(q[0]): [int(x) for x in q[1:]] for q in s["quads"]}
    tris = {int(t[0]): [int(x) for x in t[1:]] for t in s["tris"]}
    dn = {int(r[0]): float(r[1]) for r in s["d_node"]}
    good = {n for n, d in dn.items() if d >= 0.3 and n in nodes}
    adj = defaultdict(set)
    for conn in list(quads.values()) + list(tris.values()):
        ids = [int(x) for x in conn if int(x) in good]
        for a in ids:
            for b in ids:
                if a != b:
                    adj[a].add(b)
    seen = set(); comps = []
    for n in sorted(good):
        if n in seen:
            continue
        st = [n]; seen.add(n); comp = []
        while st:
            u = st.pop(); comp.append(u)
            for v in adj[u]:
                if v not in seen:
                    seen.add(v); st.append(v)
        comps.append(comp)
    comps.sort(key=lambda c: -len(c))

    def hval(conn):
        pts = [nodes[int(x)] for x in conn]; m = len(pts)
        area = abs(sum(pts[i][0] * pts[(i + 1) % m][1] - pts[(i + 1) % m][0] * pts[i][1]
                       for i in range(m))) / 2.0
        return math.sqrt(area) / l0

    elems = list(quads.items()) + list(tris.items())
    coarse_damage = []
    for eid, conn in elems:
        mx = max(dn[int(x)] for x in conn)
        hh = hval(conn)
        if mx >= 0.3 and hh > 0.5001:
            pts = [nodes[int(x)] for x in conn]
            cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
            coarse_damage.append({"eid": int(eid), "cx_mm": round(cx, 4), "cy_mm": round(cy, 4),
                                  "h_over_l0": round(hh, 4), "max_node_d": round(mx, 4)})
    out = {"case": case, "snapshot": str(snap_path.relative_to(ROOT)).replace("\\", "/"),
           "cycle": int(s["cycle"]), "attempt_id": s.get("attempt_id"),
           "u2_mm": s.get("u2_mm"), "rf2_kN": s.get("rf2_kN"), "max_d": s.get("max_d"),
           "l0_mm": l0, "disc_radius_mm": R,
           "damage_ge_0p3_nodes": len(good), "hotspots": [],
           "coarse_damage_elems_d_ge_0p3_h_gt_0p5": len(coarse_damage),
           "coarse_damage_elems": coarse_damage[:40]}
    for ci, comp in enumerate(comps):
        centers = [nodes[k] for k in comp]
        xs = [p[0] for p in centers]; ys = [p[1] for p in centers]
        vals = []
        for eid, conn in elems:
            pts = [nodes[int(k)] for k in conn]
            cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
            if any(math.hypot(cx - ox, cy - oy) <= R + 1e-12 for ox, oy in centers):
                vals.append(hval(conn))
        out["hotspots"].append({
            "id": ci, "node_count": len(comp),
            "bbox_mm": [round(min(xs), 4), round(max(xs), 4), round(min(ys), 4), round(max(ys), 4)],
            "centroid_mm": [round(sum(xs) / len(xs), 4), round(sum(ys) / len(ys), 4)],
            "max_d": round(max(dn[k] for k in comp), 4),
            "elem_count_in_4l0_discs": len(vals),
            "h_max_l0": round(max(vals), 4) if vals else None,
            "h_median_l0": round(float(np.median(vals)), 4) if vals else None,
            "h_over_0p5_count": int(sum(1 for v in vals if v > 0.500001)),
            "h_over_0p5_frac": round(sum(1 for v in vals if v > 0.500001) / len(vals), 4) if vals else None,
        })
    return out


def main():
    res = []
    for case, sub, cfg_name in CASES:
        cdir = here / "autonomous_driver_v1_evidence" / sub
        res.append(analyze(case, cdir, cfg_name))
        print(case, "images", harv.render_per_cycle_mesh_damage_images(cdir))
    out = here / "C3_C4_R2_SECONDARY_HOTSPOT_MONITOR_20261223.json"
    out.write_text(json.dumps(res, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    imgs = []
    for case, sub, _ in CASES:
        cdir = here / "autonomous_driver_v1_evidence" / sub
        r = [x for x in res if x["case"] == case][0]
        p = cdir / "figures/cycle_mesh_damage" / f"cycle_{r['cycle']:02d}_{r['attempt_id']}_mesh_damage.png"
        if p.is_file():
            imgs.append(Image.open(p).convert("RGB"))
    if len(imgs) == 2:
        w = max(i.width for i in imgs); hh = max(i.height for i in imgs)
        canvas = Image.new("RGB", (w * 2, hh), "white")
        canvas.paste(imgs[0], (0, 0)); canvas.paste(imgs[1], (w, 0))
        canvas.save(here / "C3_C4_R2_LATEST_MESH_DAMAGE_20261223.png")
    print(json.dumps(res, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
