#!/usr/bin/env python3
"""Render C4 R5 TAIL c55 separate mesh/damage PNGs, export RF-u CSV, build full-RF donor+cycles1-55 video, and write harvest JSON."""
import csv, gzip, hashlib, json, subprocess, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
import matplotlib.pyplot as plt

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
EV = HERE / "autonomous_driver_v1_evidence/case4_real_v21disc4l0_r5_tail"
SNAPDIR_1_31 = Path(r"C:\Users\pruth\AppData\Local\Temp\commandcode\D--Master-thesis-autonomous-driver-v1\34317b3e-d9fe-4c30-9f22-16fc675d1b9e\scratchpad\c4_snaps")
DONOR_GZ = HERE / "C4_donor_coarse_odb_extract_20261223.json.gz"
OUTDIR = HERE / "separate_frames_20261223/C4_R5_TAIL"
OUTDIR.mkdir(parents=True, exist_ok=True)
OUT_MP4 = HERE / "C4_V21DISC4L0_R5_TAIL_fullRF_donor_cycles1_55_RFu_mesh_damage_20261224.mp4"
OUT_VJSON = HERE / "C4_V21DISC4L0_R5_TAIL_fullRF_donor_cycles1_55_RFu_mesh_damage_20261224.json"
CUTOFF_INC = 426


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def load_donor_curve():
    d = json.load(gzip.open(DONOR_GZ, "rt", encoding="utf-8"))
    pts = []
    for f in d["steps"][0]["frames"]:
        inc = int(f["increment"])
        if inc > CUTOFF_INC:
            continue
        pts.append((inc, float(f["rp_u"]["999999"][1]), float(f["rp_rf"]["999999"][1])))
    return pts


def load_snapshot_arrays(path: Path):
    s = json.loads(path.read_text(encoding="utf-8"))
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    dmap = {int(r[0]): float(r[1]) for r in s["d_node"]}
    polys, dvals, segs = [], [], []
    for q in s["quads"]:
        ids = [int(x) for x in q[1:]]
        polys.append([nodes[i] for i in ids])
        dvals.append(sum(dmap.get(i, 0.0) for i in ids) / len(ids))
        for k in range(len(ids)):
            segs.append([nodes[ids[k]], nodes[ids[(k + 1) % len(ids)]]])
    for t in s["tris"]:
        ids = [int(x) for x in t[1:]]
        polys.append([nodes[i] for i in ids])
        dvals.append(sum(dmap.get(i, 0.0) for i in ids) / len(ids))
        for k in range(len(ids)):
            segs.append([nodes[ids[k]], nodes[ids[(k + 1) % len(ids)]]])
    return s, polys, np.asarray(dvals, dtype=float), segs


def main():
    hist = json.loads((EV / "full_history.json").read_text(encoding="utf-8"))["rows"]
    summary = json.loads((EV / "run_summary.json").read_text(encoding="utf-8"))
    accepted = [r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True]
    accepted.sort(key=lambda r: int(r["cycle"]))
    assert [int(r["cycle"]) for r in accepted] == list(range(1, 56))

    # 1. RF-u CSV
    csv_path = HERE / "C4_V21DISC4L0_R5_TAIL_RF_u_20261224.csv"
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

    # 2. Separate final mesh-only / damage-only PNGs for c55
    last = accepted[-1]
    sp55 = EV / "attempts" / str(last["attempt_id"]) / "mesh_damage_snapshot.json"
    s55, polys55, dvals55, _ = load_snapshot_arrays(sp55)
    tip55 = s55.get("tip_xy_mm") or [None, None]
    label = f"C4 R5 TAIL cycle 55 ({last['attempt_id']}, RF2={last['rf2_end_kN']:.6f} kN = {last['rf2_pct_of_peak']}% peak)"

    fig, ax = plt.subplots(figsize=(6.0, 6.0), dpi=130)
    ax.add_collection(PolyCollection(polys55, facecolors="white", edgecolors="#1f1f1f", linewidths=0.10, antialiased=True))
    ax.set_xlim(0.0, 1.0); ax.set_ylim(0.0, 1.0); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{label}\nmesh-only ({len(polys55)} elems)", fontsize=8.3)
    fig.tight_layout()
    mp = OUTDIR / "C4_R5_TAIL_cycle55_mesh_only.png"
    fig.savefig(mp, bbox_inches="tight", facecolor="white"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.0, 6.0), dpi=130)
    pc = PolyCollection(polys55, array=dvals55, cmap="viridis", norm=Normalize(0.0, 1.0),
                        edgecolors="none", linewidths=0.0, antialiased=False)
    ax.add_collection(pc)
    if tip55[0] is not None:
        ax.plot(float(tip55[0]), float(tip55[1]), marker="*", color="#ff2d2d", markersize=10, zorder=6)
    ax.set_xlim(0.0, 1.0); ax.set_ylim(0.0, 1.0); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{label}\ndamage-only (no mesh edges)", fontsize=8.3)
    cb = fig.colorbar(pc, ax=ax, fraction=0.046, pad=0.03, label="damage d"); cb.ax.tick_params(labelsize=6)
    fig.tight_layout()
    dp = OUTDIR / "C4_R5_TAIL_cycle55_damage_only.png"
    fig.savefig(dp, bbox_inches="tight", facecolor="white"); plt.close(fig)

    # 3. Full-RF 3-column video (donor inc 0-426 + cycles 1-55)
    donor = load_donor_curve()
    donor_u = [p[1] for p in donor]; donor_rf = [p[2] for p in donor]
    peak = float(summary["peak_rf2_kN"])
    sev_thr = peak * 0.05
    us = [float(r["u2_end_mm"]) for r in accepted]
    rfs = [float(r["rf2_end_kN"]) for r in accepted]
    xlo = 0.0; xhi = max(donor_u + us) + 0.0001; yhi = max(max(donor_rf + rfs), peak) * 1.08

    frames_dir = Path(tempfile.mkdtemp(prefix="c4_r5_tail_frames_"))
    frame_paths = []
    for idx, row in enumerate(accepted):
        cyc = int(row["cycle"]); att = str(row["attempt_id"])
        if cyc <= 31:
            sp = SNAPDIR_1_31 / f"cycle{cyc:02d}.json"
        else:
            sp = EV / "attempts" / att / "mesh_damage_snapshot.json"
        s, polys, dvals, segs = load_snapshot_arrays(sp)
        rf = float(row["rf2_end_kN"]); pct = float(row["rf2_pct_of_peak"]); hold = float(row.get("rf2_hold_end_jump_pct") or 0.0)
        elems = int(row["elems"]); u2 = float(row["u2_end_mm"]); tip = s.get("tip_xy_mm") or [None, None]
        fig = Figure(figsize=(18, 6.2), dpi=100, facecolor="white")
        canvas = FigureCanvasAgg(fig)
        gs = fig.add_gridspec(1, 3, wspace=0.10, left=0.05, right=0.98, bottom=0.10, top=0.86)
        ax_rf = fig.add_subplot(gs[0, 0]); ax_mesh = fig.add_subplot(gs[0, 1]); ax_dmg = fig.add_subplot(gs[0, 2])
        ax_rf.plot(donor_u, donor_rf, color="#d97706", linewidth=1.5, label=f"donor inc 0-{CUTOFF_INC}", zorder=2)
        ax_rf.plot(us, rfs, color="#c8c8c8", linewidth=1.0, zorder=1)
        ax_rf.plot(us[: idx + 1], rfs[: idx + 1], color="#1f4e9c", linewidth=1.6, marker="o", markersize=2.5, zorder=3)
        ax_rf.plot([u2], [rf], marker="o", color="#d62728", markersize=7.5, zorder=5)
        ax_rf.axhline(peak, color="#999999", linestyle=":", linewidth=0.8)
        ax_rf.axhline(sev_thr, color="#d62728", linestyle="--", linewidth=0.8, alpha=0.7)
        ax_rf.set_xlim(xlo, xhi); ax_rf.set_ylim(0.0, yhi)
        ax_rf.set_xlabel("u2 (mm)", fontsize=9); ax_rf.set_ylabel("RF2 (kN)", fontsize=9)
        ax_rf.set_title(f"RF2-u2 from (0,0): donor 0-{CUTOFF_INC} + cycles 1-55", fontsize=10)
        ax_rf.grid(True, linestyle=":", linewidth=0.4, alpha=0.5); ax_rf.legend(loc="lower right", fontsize=7.5)
        ax_rf.text(0.03, 0.97, f"cycle {cyc}\nRF2 = {rf:.6f} kN\n{pct:.4f}% peak\nhold {hold:+.3f}%",
                   transform=ax_rf.transAxes, va="top", ha="left", fontsize=8.3,
                   bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#cccccc", alpha=0.95))
        ax_mesh.add_collection(LineCollection(segs, colors="#222222", linewidths=0.14, alpha=0.9))
        ax_mesh.set_xlim(0.0, 1.0); ax_mesh.set_ylim(0.0, 1.0); ax_mesh.set_aspect("equal")
        ax_mesh.set_title(f"Cycle {cyc:02d} mesh-only ({elems} elems)", fontsize=10)
        pc = PolyCollection(polys, array=dvals, cmap="viridis", norm=Normalize(0.0, 1.0), edgecolors="none", antialiased=False)
        ax_dmg.add_collection(pc)
        if tip[0] is not None:
            ax_dmg.plot(float(tip[0]), float(tip[1]), marker="*", color="#ff2d2d", markersize=10, zorder=6)
        ax_dmg.set_xlim(0.0, 1.0); ax_dmg.set_ylim(0.0, 1.0); ax_dmg.set_aspect("equal")
        ax_dmg.set_title(f"Cycle {cyc:02d} damage-only contour", fontsize=10)
        fig.colorbar(pc, ax=ax_dmg, fraction=0.046, pad=0.02).set_label("damage d", fontsize=8)
        fig.suptitle(f"Case 4 V21DISC4L0 R5 TAIL — cycle {cyc}/55 ({att}) | peak {peak:.6f} kN | final {last['rf2_pct_of_peak']}% peak", fontsize=11.5, y=0.97)
        fp = frames_dir / f"frame_{cyc:02d}.png"
        canvas.draw()
        Image.fromarray(np.asarray(canvas.buffer_rgba())[:, :, :3]).save(fp)
        frame_paths.append(fp)
        if cyc % 10 == 0 or cyc == 55:
            print(f"video frame {cyc}/55 elems={elems}", flush=True)

    ff = subprocess.run([
        "ffmpeg", "-y", "-framerate", "3", "-i", str(frames_dir / "frame_%02d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
        "-movflags", "+faststart", str(OUT_MP4),
    ], capture_output=True, text=True)
    if ff.returncode != 0:
        raise SystemExit(ff.stderr[-3000:])

    vman = {
        "schema": "C4_V21DISC4L0_R5_TAIL_FULLRF_DONOR_CYCLES1_55_VIDEO_MANIFEST_V1",
        "job_id": "1431428.mmaster02", "frames": len(frame_paths), "fps": 3,
        "mp4_path": str(OUT_MP4.relative_to(ROOT)).replace("\\", "/"),
        "mp4_bytes": OUT_MP4.stat().st_size, "mp4_sha256": sha(OUT_MP4),
        "cycles": [1, 55], "donor_cutoff_inc": CUTOFF_INC, "final_rf2_kN": last["rf2_end_kN"],
        "final_pct_peak": last["rf2_pct_of_peak"],
    }
    OUT_VJSON.write_text(json.dumps(vman, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    max_d_heal = max((int(r.get("d_healing_count") or 0) for r in accepted), default=0)
    max_h_heal = max((int(r.get("h_healing_count") or 0) for r in accepted), default=0)
    snaps = [{"cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"), "status": r.get("status"),
              "rf2_hold_end_jump_pct": r.get("rf2_hold_end_jump_pct"), "reasons": r.get("snap_exception_reasons")}
             for r in accepted if "SNAP" in str(r.get("status", "")) or r.get("snap_exception_applied")]
    harvest = {
        "schema": "C4_V21DISC4L0_R5_TAIL_HARVEST_V1",
        "job_id": "1431428.mmaster02", "pbs_state": "F", "exit_status": 0,
        "walltime": "04:56:45", "walltime_sec": 17805, "cput": "04:49:48", "mem_kb": 46096436,
        "status": summary["status"], "termination_reason": summary["termination_reason"],
        "canonical_severance_already_reached": summary["canonical_severance_already_reached"],
        "accepted_cycles": summary["accepted_cycles"],
        "rejected_attempts": summary["rejected_attempts_count"],
        "interrupted_attempts": summary["interrupted_attempts_count"],
        "peak_rf2_kN": summary["peak_rf2_kN"],
        "baseline_c31_rf2_kN": 0.026873496, "baseline_c31_pct_peak": 3.7069,
        "final_c55_u2_mm": last["u2_end_mm"], "final_c55_rf2_kN": last["rf2_end_kN"],
        "final_c55_pct_peak": last["rf2_pct_of_peak"], "final_c55_elems": last["elems"],
        "holes_untouched": last.get("holes_untouched"),
        "max_d_healing_accepted": max_d_heal, "max_h_healing_accepted": max_h_heal,
        "accepted_snaps": snaps,
        "normal_c4_comparison": {"rf2_kN": 0.00081367231, "pct_peak": 0.1099, "u2_mm": 0.010105413},
        "tail_extension_target_pct_peak": summary.get("rf_tail_extension_target_pct_of_peak"),
        "rf_u_csv": str(csv_path.relative_to(ROOT)).replace("\\", "/"), "rf_u_csv_sha256": sha(csv_path),
        "mesh_only_png": str(mp.relative_to(ROOT)).replace("\\", "/"), "mesh_only_sha256": sha(mp),
        "damage_only_png": str(dp.relative_to(ROOT)).replace("\\", "/"), "damage_only_sha256": sha(dp),
        "full_rf_video_mp4": vman["mp4_path"], "full_rf_video_sha256": vman["mp4_sha256"],
        "full_rf_video_bytes": vman["mp4_bytes"],
    }
    hp = HERE / "C4_V21DISC4L0_R5_TAIL_HARVEST_20261224.json"
    hp.write_text(json.dumps(harvest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(harvest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
