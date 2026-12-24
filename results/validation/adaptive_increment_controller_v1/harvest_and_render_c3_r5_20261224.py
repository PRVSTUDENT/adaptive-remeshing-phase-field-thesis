#!/usr/bin/env python3
"""Harvest C3 R5 1431436 (COMPLETED_SEVERANCE), render separate c52-c54 frames, write RF-u CSV from (0,0) and harvest JSON."""
import csv
import gzip
import hashlib
import json
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Circle

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
EV_R5 = HERE / "autonomous_driver_v1_evidence/case3_real_v21disc4l0_r5"
HIST_R5 = EV_R5 / "full_history.json"
SUMMARY_R5 = EV_R5 / "run_summary.json"
COST_CSV = EV_R5 / "cycle_cost_breakdown.csv"
GZ = HERE / "C3_donor_coarse_odb_extract_20261223.json.gz"
PRIOR_MANIFEST = HERE / "C3_V21DISC4L0_R4_all_cycles_separate_frames_20261224.json"
OUT_MANIFEST = HERE / "C3_V21DISC4L0_R5_all_cycles_separate_frames_20261224.json"
OUT_CSV = HERE / "C3_V21DISC4L0_R5_RF_u_from_zero_20261224.csv"
OUT_HARVEST = HERE / "C3_V21DISC4L0_R5_HARVEST_20261224.json"
OUTDIR = HERE / "separate_frames_20261223/C3_all_cycles"

CUTOFF_INC = 451
BOUNDS = (0.0, 65.0, 0.0, 120.0)
HOLES = [(36.5, 51.0, 10.0), (20.0, 20.0, 5.0), (20.0, 100.0, 5.0)]


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def render_cycle(cyc, row, polys, dvals, tip):
    label = f"C3 R5 cycle {cyc:02d} ({row['attempt_id']}, {row.get('status','')})"
    fig, ax = plt.subplots(figsize=(5.4, 9.2), dpi=130)
    ax.add_collection(PolyCollection(polys, facecolors="white", edgecolors="#1f1f1f", linewidths=0.12, antialiased=True))
    for hx, hy, hr in HOLES:
        ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="none", zorder=4))
    ax.set_xlim(BOUNDS[0], BOUNDS[1])
    ax.set_ylim(BOUNDS[2], BOUNDS[3])
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(f"{label} — mesh-only ({len(polys)} elems)", fontsize=8.2)
    fig.tight_layout()
    mp = OUTDIR / f"C3_cycle{cyc:02d}_mesh_only.png"
    fig.savefig(mp, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.4, 9.2), dpi=130)
    pc = PolyCollection(
        polys,
        array=np.asarray(dvals, dtype=float),
        cmap="viridis",
        norm=Normalize(0.0, 1.0),
        edgecolors="none",
        linewidths=0.0,
        antialiased=False,
    )
    ax.add_collection(pc)
    for hx, hy, hr in HOLES:
        ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="none", zorder=4))
    if tip[0] is not None:
        ax.plot(float(tip[0]), float(tip[1]), marker="*", color="#ff2d2d", markersize=10, zorder=6)
    ax.set_xlim(BOUNDS[0], BOUNDS[1])
    ax.set_ylim(BOUNDS[2], BOUNDS[3])
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(f"{label} — damage-only (no mesh edges)", fontsize=8.2)
    cb = fig.colorbar(pc, ax=ax, fraction=0.046, pad=0.03, label="damage d")
    cb.ax.tick_params(labelsize=6)
    fig.tight_layout()
    dp = OUTDIR / f"C3_cycle{cyc:02d}_damage_only.png"
    fig.savefig(dp, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return mp, dp


def load_donor():
    with gzip.open(GZ, "rt", encoding="utf-8") as fh:
        d = json.load(fh)
    frames = d["steps"][0]["frames"]
    pts = []
    for f in frames:
        inc = int(f["increment"])
        if inc > CUTOFF_INC:
            continue
        pts.append((inc, float(f["rp_u"]["999999"][1]), float(f["rp_rf"]["999999"][1])))
    assert pts[0][0] == 0 and abs(pts[0][1]) < 1e-15 and abs(pts[0][2]) < 1e-15
    assert pts[-1][0] == CUTOFF_INC
    return pts


def sum_col(rows, col):
    total = 0.0
    for r in rows:
        try:
            total += float(r.get(col) or 0.0)
        except ValueError:
            pass
    return round(total, 2)


def main():
    t0 = time.time()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    summary = json.loads(SUMMARY_R5.read_text(encoding="utf-8"))
    hist_rows = json.loads(HIST_R5.read_text(encoding="utf-8"))["rows"]
    coarse = [r for r in hist_rows if r.get("kind") == "COARSE_DONOR"][0]
    acc_rows = sorted(
        [r for r in hist_rows if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True],
        key=lambda r: int(r["cycle"]),
    )
    rej_rows = [r for r in hist_rows if r.get("kind") == "CYCLE_ATTEMPT" and not r.get("accepted")]
    assert [int(r["cycle"]) for r in acc_rows] == list(range(1, 55)), f"Unexpected accepted cycles: {len(acc_rows)}"

    acc_by_cyc = {int(r["cycle"]): r for r in acc_rows}
    manifest = json.loads(PRIOR_MANIFEST.read_text(encoding="utf-8"))
    by_cyc = {int(f["cycle"]): f for f in manifest["frames"]}

    # Render cycles 52, 53, 54
    final_mesh_stats = {}
    for cyc in (52, 53, 54):
        r = acc_by_cyc[cyc]
        att = str(r["attempt_id"])
        sp = EV_R5 / "attempts" / att / "mesh_damage_snapshot.json"
        s = json.loads(sp.read_text(encoding="utf-8"))
        nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
        dn = {int(x[0]): float(x[1]) for x in s["d_node"]}
        polys, dvals = [], []
        n_q4 = len(s["quads"])
        n_t3 = len(s["tris"])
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
            "cycle": cyc,
            "attempt_id": att,
            "status": r.get("status"),
            "accepted": True,
            "rf2_end_kN": r.get("rf2_end_kN"),
            "rf2_pct_of_peak": r.get("rf2_pct_of_peak"),
            "rf2_hold_end_jump_pct": r.get("rf2_hold_end_jump_pct"),
            "elems": r.get("elems"),
            "u2_end_mm": r.get("u2_end_mm"),
            "d_max": round(float(max(dvals)), 4),
            "snapshot_path": str(sp.relative_to(ROOT)).replace("\\", "/"),
            "snapshot_sha256": sha(sp),
            "mesh_only_path": str(mp.relative_to(ROOT)).replace("\\", "/"),
            "mesh_only_sha256": sha(mp),
            "damage_only_path": str(dp.relative_to(ROOT)).replace("\\", "/"),
            "damage_only_sha256": sha(dp),
            "mesh_only_bytes": mp.stat().st_size,
            "damage_only_bytes": dp.stat().st_size,
        }
        final_mesh_stats[cyc] = {
            "attempt_id": att,
            "n_nodes": len(nodes),
            "n_quads": n_q4,
            "n_tris": n_t3,
            "total_elems": n_q4 + n_t3,
            "tip_xy_mm": tip,
            "d_max": round(float(max(dvals)), 6),
        }
        print(f"rendered cycle {cyc} ({att}) elems={n_q4+n_t3} (Q4={n_q4}, T3={n_t3}, N={len(nodes)}) dmax={max(dvals):.4f}", flush=True)

    frames = [by_cyc[k] for k in sorted(by_cyc)]
    out_man = {
        "schema": "C3_V21DISC4L0_R5_ALL_CYCLES_SEPARATE_FRAMES_V1",
        "case_id": "case3",
        "job_id": "1431436.mmaster02",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R5_MQ64",
        "status": "COMPLETED_SEVERANCE",
        "latest_accepted_cycle": 54,
        "cycles": [int(f["cycle"]) for f in frames],
        "cycles_count": len(frames),
        "frames_count": len(frames),
        "files_count": len(frames) * 2,
        "bounds_mm": list(BOUNDS),
        "holes_mm": HOLES,
        "prior_manifest": str(PRIOR_MANIFEST.relative_to(ROOT)).replace("\\", "/"),
        "prior_manifest_sha256": sha(PRIOR_MANIFEST),
        "script": str(Path(__file__).resolve().relative_to(ROOT)).replace("\\", "/"),
        "script_sha256": sha(Path(__file__).resolve()),
        "cycles_52_54_provenance": "1431436.mmaster02 (R5 lvl=6 resume from c51)",
        "elapsed_sec": round(time.time() - t0, 2),
        "frames": frames,
    }
    OUT_MANIFEST.write_text(json.dumps(out_man, indent=2) + "\n", encoding="utf-8")

    # Write full RF-u CSV from (0,0) through donor inc 451 + accepted cycles 1..54
    peak = float(summary["peak_rf2_kN"])
    donor_pts = load_donor()
    assert abs(donor_pts[-1][1] - float(coarse["u2_end_mm"])) < 1e-7
    assert abs(donor_pts[-1][2] - float(coarse["rf2_end_kN"])) < 5e-4

    fieldnames = [
        "source",
        "cycle",
        "donor_inc",
        "attempt_id",
        "status",
        "u2_end_mm",
        "rf2_end_kN",
        "rf2_pct_of_peak",
        "elems",
        "rf2_hold_end_jump_pct",
        "d_healing_count",
        "h_healing_count",
        "severance_reached",
    ]
    with OUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        for inc, u2, rf2 in donor_pts:
            w.writerow({
                "source": "coarse_donor",
                "cycle": 0,
                "donor_inc": inc,
                "attempt_id": f"donor_inc{inc:03d}",
                "status": "DONOR",
                "u2_end_mm": f"{u2:.10g}",
                "rf2_end_kN": f"{rf2:.10g}",
                "rf2_pct_of_peak": f"{100.0 * rf2 / peak:.4f}",
                "elems": coarse.get("elems"),
                "rf2_hold_end_jump_pct": "",
                "d_healing_count": "",
                "h_healing_count": "",
                "severance_reached": False,
            })
        for r in acc_rows:
            w.writerow({
                "source": "driver_accepted",
                "cycle": int(r["cycle"]),
                "donor_inc": "",
                "attempt_id": r["attempt_id"],
                "status": r.get("status"),
                "u2_end_mm": f"{float(r['u2_end_mm']):.10g}",
                "rf2_end_kN": f"{float(r['rf2_end_kN']):.10g}",
                "rf2_pct_of_peak": f"{float(r['rf2_pct_of_peak']):.4f}",
                "elems": r.get("elems"),
                "rf2_hold_end_jump_pct": r.get("rf2_hold_end_jump_pct"),
                "d_healing_count": r.get("d_healing_count"),
                "h_healing_count": r.get("h_healing_count"),
                "severance_reached": bool(r.get("severance_reached")),
            })

    # Healing & snaps audit across all 54 accepted cycles
    max_d_heal = max(int(r.get("d_healing_count") or 0) for r in acc_rows)
    max_h_heal = max(int(r.get("h_healing_count") or 0) for r in acc_rows)
    all_holes_untouched = all(r.get("holes_untouched") is True for r in acc_rows if "holes_untouched" in r)
    snaps = [
        {
            "cycle": int(r["cycle"]),
            "attempt_id": r["attempt_id"],
            "status": r.get("status"),
            "rf2_end_kN": r.get("rf2_end_kN"),
            "rf2_pct_of_peak": r.get("rf2_pct_of_peak"),
            "rf2_hold_end_jump_pct": r.get("rf2_hold_end_jump_pct"),
            "e_fr_hold_end_jump_pct": r.get("e_fr_hold_end_jump_pct"),
        }
        for r in acc_rows
        if r.get("status") != "ACCEPTED"
    ]
    rejected_audit = [
        {
            "cycle": int(r["cycle"]),
            "attempt_id": r["attempt_id"],
            "halving_level": r.get("halving_level"),
            "status": r.get("status"),
            "rejection_reasons": r.get("rejection_reasons") or r.get("reasons"),
        }
        for r in rej_rows
    ]
    # Cost breakdown
    cost_rows = list(csv.DictReader(COST_CSV.open(encoding="utf-8")))
    r5_cost_rows = [r for r in cost_rows if str(r.get("attempt_id", "")).endswith("_r3")]
    rej_cost_rows = [r for r in cost_rows if str(r.get("accepted", "")).lower() not in ("true", "1", "yes") and str(r.get("kind", "")) == "CYCLE_ATTEMPT"]
    cost_summary = {
        "all_rows_count": len(cost_rows),
        "all_rows_total_sec": sum_col(cost_rows, "total_cycle_sec"),
        "all_rows_abaqus_sec": sum_col(cost_rows, "abaqus_solve_sec"),
        "all_rows_prep_sec": sum_col(cost_rows, "preprocessing_sec"),
        "all_rows_post_sec": sum_col(cost_rows, "postprocess_sec"),
        "r5_c52_c54_rows_count": len(r5_cost_rows),
        "r5_c52_c54_total_sec": sum_col(r5_cost_rows, "total_cycle_sec"),
        "r5_c52_c54_abaqus_sec": sum_col(r5_cost_rows, "abaqus_solve_sec"),
        "r5_c52_c54_prep_sec": sum_col(r5_cost_rows, "preprocessing_sec"),
        "r5_c52_c54_post_sec": sum_col(r5_cost_rows, "postprocess_sec"),
        "rejected_rows_count": len(rej_cost_rows),
        "rejected_total_sec": sum_col(rej_cost_rows, "total_cycle_sec"),
        "rejected_abaqus_sec": sum_col(rej_cost_rows, "abaqus_solve_sec"),
        "rejected_prep_sec": sum_col(rej_cost_rows, "preprocessing_sec"),
        "rejected_post_sec": sum_col(rej_cost_rows, "postprocess_sec"),
    }

    final_row = acc_rows[-1]
    harvest = {
        "schema": "AUTODRV_C3_R5_SEVERANCE_HARVEST_V1",
        "case_id": "case3",
        "job_id": "1431436.mmaster02",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R5_MQ64",
        "queue": "mediumq",
        "exec_host": "mnode043/0",
        "pbs_state": "F",
        "exit_status": 0,
        "walltime": "03:00:24",
        "walltime_sec": 10824,
        "cput": "02:57:35",
        "mem_kb": 26040340,
        "status": summary["status"],
        "termination_reason": summary["termination_reason"],
        "severance_achieved": summary["severance_achieved"],
        "severance_threshold_kN": summary["severance_threshold_kN"],
        "accepted_cycles": summary["accepted_cycles"],
        "rejected_attempts_count": summary["rejected_attempts_count"],
        "r5_rejected_attempts_count": sum(1 for r in rej_rows if str(r.get("attempt_id", "")).endswith("_r3")),
        "interrupted_attempts_count": summary["interrupted_attempts_count"],
        "peak_rf2_kN": peak,
        "final_cycle": int(final_row["cycle"]),
        "final_attempt_id": final_row["attempt_id"],
        "final_u2_mm": float(final_row["u2_end_mm"]),
        "final_rf2_kN": float(final_row["rf2_end_kN"]),
        "final_rf2_pct_of_peak": float(final_row["rf2_pct_of_peak"]),
        "final_mesh_stats": final_mesh_stats[54],
        "r5_cycles_mesh_stats": final_mesh_stats,
        "holes_untouched_all_checked": all_holes_untouched,
        "max_d_healing_accepted": max_d_heal,
        "max_h_healing_accepted": max_h_heal,
        "accepted_snaps_count": len(snaps),
        "accepted_snaps": snaps,
        "rejected_attempts": rejected_audit,
        "cost_breakdown": cost_summary,
        "rf_u_csv": str(OUT_CSV.relative_to(ROOT)).replace("\\", "/"),
        "rf_u_csv_sha256": sha(OUT_CSV),
        "rf_u_csv_rows_incl_donor": len(donor_pts) + len(acc_rows),
        "donor_curve_points": len(donor_pts),
        "donor_start_point": [donor_pts[0][1], donor_pts[0][2]],
        "donor_end_point": [donor_pts[-1][1], donor_pts[-1][2]],
        "frames_manifest": str(OUT_MANIFEST.relative_to(ROOT)).replace("\\", "/"),
        "frames_count": len(frames),
        "png_files_count": len(frames) * 2,
        "final_mesh_only_png": by_cyc[54]["mesh_only_path"],
        "final_mesh_only_sha256": by_cyc[54]["mesh_only_sha256"],
        "final_damage_only_png": by_cyc[54]["damage_only_path"],
        "final_damage_only_sha256": by_cyc[54]["damage_only_sha256"],
        "r5_fix_summary": "case3_v14.json raised allowed_max_level 4->6, max_refinement_iterations 5->6 (iteration_cap 120, max_cycles 100), keeping DONOR_H_GUARD h<=0.1425, hold +-5%, healing=0, PATH_AHEAD_GUARD unchanged. Resumed from c51; severed in 3 clean cycles (c52->33.64%, c53->25.81%, c54->0.0747% peak) with 0 R5 rejections.",
        "band8_live_status": {
            "job_id": "1431457.mmaster02",
            "job_name": "PK_NORM_R3_CASE3_BAND8_EQ",
            "queue": "longq",
            "state": "R",
            "elapsed": "02:52:19",
            "exec_host": "mnode003/0",
            "mem_kb": 6465312,
            "step2_inc": 94,
            "step2_time": 0.0940,
            "cutbacks": 0,
        },
        "run_summary": summary,
    }
    OUT_HARVEST.write_text(json.dumps(harvest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": harvest["status"],
        "accepted": harvest["accepted_cycles"],
        "rejected": harvest["rejected_attempts_count"],
        "r5_rejected": harvest["r5_rejected_attempts_count"],
        "peak_rf2_kN": peak,
        "final_rf2_kN": harvest["final_rf2_kN"],
        "final_pct": harvest["final_rf2_pct_of_peak"],
        "final_u2": harvest["final_u2_mm"],
        "final_mesh": harvest["final_mesh_stats"],
        "max_d_heal": max_d_heal,
        "max_h_heal": max_h_heal,
        "snaps": len(snaps),
        "cost": cost_summary,
        "csv_rows": harvest["rf_u_csv_rows_incl_donor"],
        "frames_total": len(frames),
    }, indent=2))


if __name__ == "__main__":
    main()
