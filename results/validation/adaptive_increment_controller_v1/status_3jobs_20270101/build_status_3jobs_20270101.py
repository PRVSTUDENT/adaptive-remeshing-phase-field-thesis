import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from matplotlib.figure import Figure
from matplotlib.patches import Circle
from PIL import Image

REPO = Path(r"D:\Master thesis\autonomous-driver-v1")
OUT = REPO / "results/validation/adaptive_increment_controller_v1/status_3jobs_20270101"
OUT.mkdir(parents=True, exist_ok=True)
SC = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\c0c3a603-f785-469f-995b-853b1a1c5952\scratch")


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def render_snap(
    snap: dict,
    bounds: list,
    holes: list,
    prefix: str,
    title: str,
    sub1: str,
    sub2: str,
    color_hex: str = "#0b5c2b",
    dpi: int = 130,
    overlay_pts: list | None = None,
    overlay_label: str | None = None,
    outside_pts: list | None = None,
    outside_label: str | None = None,
):
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in snap["nodes"]}
    quads = {int(q[0]): [int(x) for x in q[1:]] for q in snap["quads"]}
    tris = {int(t[0]): [int(x) for x in t[1:]] for t in snap["tris"]}
    de = {int(e[0]): max(0.0, min(1.0, float(e[1]))) for e in snap["d_elem"]}

    xmin, xmax, ymin, ymax = [float(v) for v in bounds]
    # Filter to elements touching viewport for crisp/fast zoom rendering
    def in_box(cc):
        xs = [nodes[n][0] for n in cc]
        ys = [nodes[n][1] for n in cc]
        return not (max(xs) < xmin or min(xs) > xmax or max(ys) < ymin or min(ys) > ymax)

    all_e = [(eid, cc) for eid, cc in list(quads.items()) + list(tris.items()) if in_box(cc)]
    edges = set()
    for _, cc in all_e:
        m = len(cc)
        for k in range(m):
            a, b = cc[k], cc[(k + 1) % m]
            edges.add((a, b) if a < b else (b, a))
    polys = [[nodes[n] for n in cc] for _, cc in all_e]
    dvals = np.asarray([de.get(eid, 0.0) for eid, _ in all_e], dtype=float)

    aspect = (xmax - xmin) / max(1e-12, (ymax - ymin))
    if aspect < 0.75:
        fig_w, fig_h = 10.6, 12.6
        axrect = [0.14, 0.08, 0.64, 0.80]
        caxrect = [0.81, 0.08, 0.020, 0.80]
    else:
        fig_w, fig_h = 13.8, 11.4
        axrect = [0.12, 0.09, 0.68, 0.78]
        caxrect = [0.83, 0.09, 0.018, 0.78]

    imgs = []
    for kind in ("mesh_only", "damage_only"):
        fig = Figure(figsize=(fig_w, fig_h), dpi=dpi, facecolor="white")
        canvas = FigureCanvasAgg(fig)
        l1 = f"{title} — {'MESH ONLY' if kind == 'mesh_only' else 'DAMAGE ONLY'}"
        fig.text(0.5, 0.968, l1, ha="center", va="center", fontsize=12.0, fontweight="bold", color=color_hex)
        fig.text(0.5, 0.938, sub1, ha="center", va="center", fontsize=8.8, color="#222222")
        fig.text(0.5, 0.912, sub2, ha="center", va="center", fontsize=8.2, color=color_hex, fontweight="bold")
        ax = fig.add_axes(axrect)
        ax.set_xlim(xmin, xmax)
        ax.set_ylim(ymin, ymax)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("x (mm)")
        ax.set_ylabel("y (mm)")
        ax.set_title("MESH ONLY" if kind == "mesh_only" else "DAMAGE ONLY (inferno 0–1)", fontsize=11.0, color=color_hex)

        if kind == "mesh_only":
            lw = 0.25 if (xmax - xmin) < 20 and aspect >= 0.75 else 0.10
            if (xmax - xmin) <= 1.2:
                lw = 0.12
            ax.add_collection(LineCollection([[nodes[a], nodes[b]] for a, b in edges], colors="#222222", linewidths=lw, antialiased=False))
            for hx, hy, hr in holes:
                ax.add_patch(Circle((hx, hy), hr, fill=False, edgecolor="#1f77b4", linewidth=1.2, ls="--"))
        else:
            pc = PolyCollection(polys, array=dvals, cmap="inferno", norm=Normalize(0.0, 1.0), edgecolors="none", linewidths=0, antialiased=False)
            ax.add_collection(pc)
            for hx, hy, hr in holes:
                ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="#cccccc", linewidth=0.5))
            cax = fig.add_axes(caxrect)
            cb = fig.colorbar(pc, cax=cax)
            cb.set_ticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
            cb.set_label("Phase-field damage d (inferno 0–1)")

        if overlay_pts:
            ox = [p[0] for p in overlay_pts]
            oy = [p[1] for p in overlay_pts]
            ax.scatter(ox, oy, s=42, facecolors="none", edgecolors="#00b4d8", linewidths=1.3, zorder=6, label=overlay_label)
        if outside_pts:
            ux = [p[0] for p in outside_pts]
            uy = [p[1] for p in outside_pts]
            ax.scatter(ux, uy, s=55, marker="x", c="#ff2a2a", linewidths=1.6, zorder=7, label=outside_label)
        if overlay_pts or outside_pts:
            ax.legend(loc="upper right", fontsize=8.0, framealpha=0.92)

        outp = OUT / f"{prefix}_{kind}.png"
        canvas.draw()
        Image.fromarray(np.asarray(canvas.buffer_rgba())[:, :, :3]).save(outp)
        imgs.append({"kind": kind, "path": str(outp.relative_to(REPO)).replace("\\", "/"), "sha256": sha256(outp), "bytes": outp.stat().st_size})
        print("WROTE", outp.name, outp.stat().st_size)
    return imgs


def audit_case(sub: str):
    d = SC / sub
    ckpt = json.loads((d / "checkpoint.json").read_text(encoding="utf-8"))
    cost = json.loads((d / "cost_accounting.json").read_text(encoding="utf-8"))
    cb = list(csv.DictReader((d / "cycle_cost_breakdown.csv").open(encoding="utf-8")))
    hist = list(csv.DictReader((d / "full_history.csv").open(encoding="utf-8")))
    by_status = {}
    for r in cb:
        st = r.get("status") or ""
        e = by_status.setdefault(st, {"count": 0, "sol_s": 0.0, "tot_s": 0.0})
        e["count"] += 1
        e["sol_s"] += float(r.get("abaqus_solve_sec") or 0)
        e["tot_s"] += float(r.get("total_cycle_sec") or 0)
    min_dds = [float(r["min_dd"]) for r in hist if r.get("min_dd") not in (None, "")]
    min_dhs = [float(r["min_dh"]) for r in hist if r.get("min_dh") not in (None, "")]
    d_heal = sum(int(float(r["d_healing_count"])) for r in hist if r.get("d_healing_count") not in (None, ""))
    h_heal = sum(int(float(r["h_healing_count"])) for r in hist if r.get("h_healing_count") not in (None, ""))
    rej_drv = sum(float(r.get("total_cycle_sec") or 0) for r in cb if "REJECTED" in (r.get("status") or ""))
    tot_drv = float(cost["totals"]["total_driver_wall_sec"])
    rej_sol = float(cost["totals"]["rejected_solver_wall_sec"])
    tot_sol = float(cost["totals"]["total_solver_wall_sec_incl_rejected"])
    snaps = [
        {"attempt_id": r["attempt_id"], "status": r["status"], "rf2_hold_end_jump_pct": float(r["rf2_hold_end_jump_pct"] or 0)}
        for r in cb if "SNAP" in (r.get("status") or "")
    ]
    return {
        "checkpoint": ckpt,
        "cost_totals": cost["totals"],
        "by_status": by_status,
        "rej_drv_sec": round(rej_drv, 3),
        "rej_drv_pct": round(rej_drv / tot_drv * 100, 2) if tot_drv else 0.0,
        "rej_sol_pct": round(rej_sol / tot_sol * 100, 2) if tot_sol else 0.0,
        "d_healing_sum": d_heal,
        "h_healing_sum": h_heal,
        "min_dd": min(min_dds) if min_dds else None,
        "min_dh": min(min_dhs) if min_dhs else None,
        "snaps": snaps,
        "history_rows": len(hist),
    }


def main():
    c1_a = audit_case("snap_c1_1432671")
    c3_a = audit_case("snap_c3_1432656")

    print("C1_1432671 by_status:", json.dumps(c1_a["by_status"]))
    print("C1_1432671 snaps:", c1_a["snaps"], "heal:", c1_a["d_healing_sum"], c1_a["h_healing_sum"], "min_dd:", c1_a["min_dd"], "min_dh:", c1_a["min_dh"])
    print("C3_1432656 by_status:", json.dumps(c3_a["by_status"]))
    print("C3_1432656 heal:", c3_a["d_healing_sum"], c3_a["h_healing_sum"], "min_dd:", c3_a["min_dd"], "min_dh:", c3_a["min_dh"])

    images = []

    # 1. Case 1 (1432671) latest accepted adaptive remesh step: cycle17_att05_h2
    c1_snap = json.loads((SC / "snap_c1_1432671/attempts/cycle17_att05_h2/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
    c1_ds = [float(x[1]) for x in c1_snap["d_elem"]]
    images += render_snap(
        c1_snap,
        [0.0, 1.0, 0.0, 1.0],
        [],
        "C1_1432671_CYCLE17_ATT05_H2_ACCEPTED",
        "Case 1 Reduced Fresh R1 (1432671) — Accepted Cycle 17 (att05 h2)",
        f"u2 = 0.0073125 mm | RF2 = 0.42807471 kN (55.09% of complete peak 0.7771037 kN) | 8,980 el (5,688 Q4 / 3,292 T3, 7,478 nodes)",
        f"tip = (0.7962, 0.5005) mm | max d_elem = {max(c1_ds):.4f} (d>=0.3: {sum(v>=0.3 for v in c1_ds)}, d>=0.9: {sum(v>=0.9 for v in c1_ds)}) | ACCEPTED_DOCUMENTED_SNAP (hold -5.0062%)",
        color_hex="#0b5c2b",
    )

    # 2. Case 3 (1432656) latest accepted adaptive remesh step: cycle01_att02_h1
    c3_cfg = json.loads((SC / "snap_c3_1432656/config_snapshot.json").read_text(encoding="utf-8"))["config"]
    c3_holes = [(float(v["x"]), float(v["y"]), float(v["r"])) for v in c3_cfg["geometry"]["voids"]]
    c3_c1 = json.loads((SC / "snap_c3_1432656/attempts/cycle01_att02_h1/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
    c3_c1_ds = [float(x[1]) for x in c3_c1["d_elem"]]
    images += render_snap(
        c3_c1,
        [0.0, 65.0, 0.0, 120.0],
        c3_holes,
        "C3_1432656_CYCLE01_ATT02_H1_ACCEPTED",
        "Case 3 V4.2 (1432656) — Latest Accepted Cycle 1 (att02 h1)",
        f"u2 = 0.049128874 mm | RF2 = 3.8581535 kN (99.9995% of complete peak 3.8581715 kN) | 18,453 el (9,280 Q4 / 9,173 T3, 14,848 nodes)",
        f"tip = (10.0, 70.0) mm | max d_elem = {max(c3_c1_ds):.4f} (node 0.5142; d>=0.3: {sum(v>=0.3 for v in c3_c1_ds)}) | Healing 0/0 | Live job in c2_a8 (wedge=3)",
        color_hex="#0b5c2b",
    )

    # 3. Case 3 (1432656) live prepared cycle02_att08_h0_r1 tip zoom showing 9 local-patch centers & recurring outside nodes
    c3_c2 = json.loads((SC / "snap_c3_1432656/attempts/cycle02_att08_h0_r1/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
    patch_centers = c3_a["checkpoint"]["coverage_local_patch"]["centers_mm"]
    outside_c2_a5 = [
        (14.974283, 69.839195),
        (14.891462, 69.380531),
        (14.932873, 69.609863),
        (14.743682, 69.742935),
        (14.689222, 69.531418),
    ]
    images += render_snap(
        c3_c2,
        [9.0, 17.0, 66.0, 74.0],
        c3_holes,
        "C3_1432656_CYCLE02_ATT08_H0_R1_PREPARED_TIP_ZOOM",
        "Case 3 V4.2 (1432656) — Prepared Cycle 2 att08 (wedge=3) Tip Zoom",
        "Transferred donor damage (d_max=0.5024, u2=0.049129 mm) on 19,127 el (9,752 Q4 / 9,375 T3) — identical mesh across wedge=0..3",
        "Blue circles: 9 local-patch centers (r=0.285 mm) | Red X: recurring c2_a5/a6 outside nodes at x=14.69..14.97 (max_d=1.0)",
        color_hex="#b30000",
        overlay_pts=patch_centers,
        overlay_label="9 patch centers (c2_a5..a8)",
        outside_pts=outside_c2_a5,
        outside_label="c2_a5/a6 outside nodes (inc391-392)",
    )

    report = {
        "schema": "STATUS_3JOBS_SNAPSHOT_20270101_V1",
        "captured_cet": "2027-01-01 15:33 CET",
        "jobs": {
            "1432656.mmaster02": {
                "case_id": "case3",
                "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_V4_2_STEPFIX_CONT_C1",
                "pbs_state": "R",
                "walltime": "06:56:06",
                "cput": "07:20:30",
                "mem": "53008028kb",
                "exec_host": "mnode003/4*0",
                "audit": c3_a,
            },
            "1432671.mmaster02": {
                "case_id": "case1",
                "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1",
                "pbs_state": "R",
                "walltime": "02:24:53",
                "cput": "02:18:33",
                "mem": "8589760kb",
                "exec_host": "mnode005/0",
                "audit": c1_a,
            },
            "1432672.mmaster02": {
                "case_id": "case4",
                "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1",
                "pbs_state": "R",
                "walltime": "02:24:56",
                "cput": "02:15:01",
                "mem": "9840204kb",
                "exec_host": "mnode012/0",
                "phase": "coarse_donor",
                "step0_refined_elems": 10228,
                "step0_q4": 6092,
                "step0_t3": 4136,
                "step0_nodes": 8883,
                "live_sta_inc": 1696,
                "live_sta_time": 0.824,
                "adaptive_remesh_snapshot": "NONE_YET_COARSE_DONOR_RUNNING",
            },
        },
        "images": images,
    }
    rp = OUT / "STATUS_3JOBS_REPORT_20270101.json"
    rp.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("WROTE", rp.name, rp.stat().st_size, "sha256=", sha256(rp))


if __name__ == "__main__":
    main()
