#!/usr/bin/env python3
"""Render C1 TAIL c40 separate mesh/damage PNGs, export RF-u CSV, and write harvest JSON."""
import csv, hashlib, json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
EV = HERE / "autonomous_driver_v1_evidence/case1_real_v21disc4l0_tail"
OUTDIR = HERE / "separate_frames_20261223/C1_TAIL"
OUTDIR.mkdir(parents=True, exist_ok=True)


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def main():
    hist = json.loads((EV / "full_history.json").read_text(encoding="utf-8"))["rows"]
    summary = json.loads((EV / "run_summary.json").read_text(encoding="utf-8"))
    csv_path = HERE / "C1_V21DISC4L0_TAIL_RF_u_20261224.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["cycle", "attempt_id", "status", "u2_end_mm", "rf2_end_kN", "rf2_pct_of_peak",
                    "elems", "rf2_hold_end_jump_pct", "d_healing_count", "h_healing_count", "severance_reached"])
        for r in hist:
            if r.get("accepted") is True:
                w.writerow([
                    r.get("cycle"), r.get("attempt_id"), r.get("status"),
                    r.get("u2_end_mm"), r.get("rf2_end_kN"), r.get("rf2_pct_of_peak"),
                    r.get("elems"), r.get("rf2_hold_end_jump_pct"),
                    r.get("d_healing_count"), r.get("h_healing_count"), r.get("severance_reached"),
                ])

    last = [r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True][-1]
    sp = EV / "attempts" / str(last["attempt_id"]) / "mesh_damage_snapshot.json"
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
    label = f"C1 TAIL cycle 40 ({last['attempt_id']}, RF2={last['rf2_end_kN']:.6f} kN = {last['rf2_pct_of_peak']}% peak)"

    fig, ax = plt.subplots(figsize=(6.0, 6.0), dpi=130)
    ax.add_collection(PolyCollection(polys, facecolors="white", edgecolors="#1f1f1f", linewidths=0.12, antialiased=True))
    ax.set_xlim(0.0, 1.0); ax.set_ylim(0.0, 1.0); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{label}\nmesh-only ({len(polys)} elems)", fontsize=8.5)
    fig.tight_layout()
    mp = OUTDIR / "C1_TAIL_cycle40_mesh_only.png"
    fig.savefig(mp, bbox_inches="tight", facecolor="white"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.0, 6.0), dpi=130)
    pc = PolyCollection(polys, array=np.asarray(dvals, dtype=float), cmap="viridis",
                        norm=Normalize(0.0, 1.0), edgecolors="none", linewidths=0.0, antialiased=False)
    ax.add_collection(pc)
    if tip[0] is not None:
        ax.plot(float(tip[0]), float(tip[1]), marker="*", color="#ff2d2d", markersize=10, zorder=6)
    ax.set_xlim(0.0, 1.0); ax.set_ylim(0.0, 1.0); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{label}\ndamage-only (no mesh edges)", fontsize=8.5)
    cb = fig.colorbar(pc, ax=ax, fraction=0.046, pad=0.03, label="damage d"); cb.ax.tick_params(labelsize=6)
    fig.tight_layout()
    dp = OUTDIR / "C1_TAIL_cycle40_damage_only.png"
    fig.savefig(dp, bbox_inches="tight", facecolor="white"); plt.close(fig)

    max_d_heal = max((int(r.get("d_healing_count") or 0) for r in hist if r.get("accepted")), default=0)
    max_h_heal = max((int(r.get("h_healing_count") or 0) for r in hist if r.get("accepted")), default=0)
    harvest = {
        "schema": "C1_V21DISC4L0_TAIL_HARVEST_V1",
        "job_id": "1431429.mmaster02",
        "pbs_state": "F",
        "exit_status": 0,
        "walltime": "02:49:18",
        "cput": "02:43:54",
        "status": summary["status"],
        "termination_reason": summary["termination_reason"],
        "canonical_severance_already_reached": summary["canonical_severance_already_reached"],
        "accepted_cycles": summary["accepted_cycles"],
        "rejected_attempts": summary["rejected_attempts_count"],
        "peak_rf2_kN": summary["peak_rf2_kN"],
        "baseline_c21_rf2_kN": 0.00387053,
        "baseline_c21_pct_peak": 0.514,
        "final_c40_u2_mm": last["u2_end_mm"],
        "final_c40_rf2_kN": last["rf2_end_kN"],
        "final_c40_pct_peak": last["rf2_pct_of_peak"],
        "final_c40_elems": last["elems"],
        "max_d_healing_accepted": max_d_heal,
        "max_h_healing_accepted": max_h_heal,
        "normal_c1_comparison": {"rf2_kN": 0.0019597322, "pct_peak": 0.2471, "u2_mm": 0.009734},
        "tail_extension_target_pct_peak": summary.get("rf_tail_extension_target_pct_of_peak"),
        "rf_u_csv": str(csv_path.relative_to(ROOT)).replace("\\", "/"),
        "rf_u_csv_sha256": sha(csv_path),
        "mesh_only_png": str(mp.relative_to(ROOT)).replace("\\", "/"),
        "mesh_only_sha256": sha(mp),
        "damage_only_png": str(dp.relative_to(ROOT)).replace("\\", "/"),
        "damage_only_sha256": sha(dp),
    }
    hp = HERE / "C1_V21DISC4L0_TAIL_HARVEST_20261224.json"
    hp.write_text(json.dumps(harvest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(harvest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
