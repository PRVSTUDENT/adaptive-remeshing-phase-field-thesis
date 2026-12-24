#!/usr/bin/env python3
"""Render separate mesh-only/damage-only C3 R4 frames for accepted cycles 50-51 and update manifest."""
import hashlib, json, time
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Circle

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
EV_R4 = HERE / "autonomous_driver_v1_evidence/case3_real_v21disc4l0_r4"
HIST_R4 = EV_R4 / "full_history.json"
OUTDIR = HERE / "separate_frames_20261223/C3_all_cycles"
MANIFEST = HERE / "C3_V21DISC4L0_R4_all_cycles_separate_frames_20261224.json"
BOUNDS = (0.0, 65.0, 0.0, 120.0)
HOLES = [(36.5, 51.0, 10.0), (20.0, 20.0, 5.0), (20.0, 100.0, 5.0)]


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def render_cycle(cyc, row, polys, dvals, tip):
    label = f"C3 R4 cycle {cyc:02d} ({row['attempt_id']}, {row.get('status','')})"
    fig, ax = plt.subplots(figsize=(5.4, 9.2), dpi=130)
    ax.add_collection(PolyCollection(polys, facecolors="white", edgecolors="#1f1f1f", linewidths=0.12, antialiased=True))
    for hx, hy, hr in HOLES:
        ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="none", zorder=4))
    ax.set_xlim(BOUNDS[0], BOUNDS[1]); ax.set_ylim(BOUNDS[2], BOUNDS[3]); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{label} — mesh-only ({len(polys)} elems)", fontsize=8.2)
    fig.tight_layout()
    mp = OUTDIR / f"C3_cycle{cyc:02d}_mesh_only.png"
    fig.savefig(mp, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.4, 9.2), dpi=130)
    pc = PolyCollection(polys, array=np.asarray(dvals, dtype=float), cmap="viridis",
                        norm=Normalize(0.0, 1.0), edgecolors="none", linewidths=0.0, antialiased=False)
    ax.add_collection(pc)
    for hx, hy, hr in HOLES:
        ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="none", zorder=4))
    if tip[0] is not None:
        ax.plot(float(tip[0]), float(tip[1]), marker="*", color="#ff2d2d", markersize=10, zorder=6)
    ax.set_xlim(BOUNDS[0], BOUNDS[1]); ax.set_ylim(BOUNDS[2], BOUNDS[3]); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{label} — damage-only (no mesh edges)", fontsize=8.2)
    cb = fig.colorbar(pc, ax=ax, fraction=0.046, pad=0.03, label="damage d")
    cb.ax.tick_params(labelsize=6)
    fig.tight_layout()
    dp = OUTDIR / f"C3_cycle{cyc:02d}_damage_only.png"
    fig.savefig(dp, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return mp, dp


def main():
    t0 = time.time()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    rows = json.loads(HIST_R4.read_text(encoding="utf-8"))["rows"]
    acc = {int(r["cycle"]): r for r in rows if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True}
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    by_cyc = {int(f["cycle"]): f for f in manifest["frames"]}
    for cyc in (50, 51):
        r = acc[cyc]
        att = str(r["attempt_id"])
        sp = EV_R4 / "attempts" / att / "mesh_damage_snapshot.json"
        s = json.loads(sp.read_text(encoding="utf-8"))
        nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
        dn = {int(x[0]): float(x[1]) for x in s["d_node"]}
        polys, dvals = [], []
        for q in s["quads"]:
            ids = [int(x) for x in q[1:]]
            polys.append([nodes[i] for i in ids])
            dvals.append(sum(dn.get(i, 0.0) for i in ids) / len(ids))
        for tr in s["tris"]:
            ids = [int(x) for x in tr[1:]]
            polys.append([nodes[i] for i in ids])
            dvals.append(sum(dn.get(i, 0.0) for i in ids) / len(ids))
        tip = s.get("tip_xy_mm") or [None, None]
        mp, dp = render_cycle(cyc, r, polys, dvals, tip)
        by_cyc[cyc] = {
            "cycle": cyc, "attempt_id": att, "status": r.get("status"), "accepted": True,
            "rf2_end_kN": r.get("rf2_end_kN"), "rf2_pct_of_peak": r.get("rf2_pct_of_peak"),
            "rf2_hold_end_jump_pct": r.get("rf2_hold_end_jump_pct"), "elems": r.get("elems"),
            "u2_end_mm": r.get("u2_end_mm"), "d_max": round(float(max(dvals)), 4),
            "snapshot_path": str(sp.relative_to(ROOT)).replace("\\", "/"), "snapshot_sha256": sha(sp),
            "mesh_only_path": str(mp.relative_to(ROOT)).replace("\\", "/"), "mesh_only_sha256": sha(mp),
            "damage_only_path": str(dp.relative_to(ROOT)).replace("\\", "/"), "damage_only_sha256": sha(dp),
            "mesh_only_bytes": mp.stat().st_size, "damage_only_bytes": dp.stat().st_size,
        }
        print(f"rendered cycle {cyc} ({att}) elems={r.get('elems')} dmax={max(dvals):.4f}", flush=True)
    frames = [by_cyc[k] for k in sorted(by_cyc)]
    manifest.update({
        "status": "FAILED_EXIT1_DONOR_H_GUARD_CYCLE52",
        "latest_accepted_cycle": int(frames[-1]["cycle"]),
        "cycles": [int(f["cycle"]) for f in frames],
        "cycles_count": len(frames),
        "frames_count": len(frames),
        "files_count": len(frames) * 2,
        "updated_elapsed_sec": round(time.time() - t0, 2),
        "frames": frames,
    })
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"cycles": len(frames), "files": len(frames) * 2, "latest": frames[-1]["cycle"]}))


if __name__ == "__main__":
    main()
