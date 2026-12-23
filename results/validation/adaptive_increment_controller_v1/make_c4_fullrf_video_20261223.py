#!/usr/bin/env python3
"""Build Case4 severed 3-column video with RF2-u2 from (0,0) donor inc 0-426 then cycles 1-31."""
import argparse, gzip, hashlib, json, math, os, subprocess, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
HIST = HERE / "autonomous_driver_v1_evidence/case4_real_v21disc4l0_r4/full_history.json"
DONOR_GZ = HERE / "C4_donor_coarse_odb_extract_20261223.json.gz"
OUT_MP4 = HERE / "C4_V21DISC4L0_R4_fullRF_donor_cycles1_31_RFu_mesh_damage_20261223.mp4"
OUT_MANIFEST = HERE / "C4_V21DISC4L0_R4_fullRF_donor_cycles1_31_RFu_mesh_damage_20261223.json"
OUT_SCRIPT = Path(__file__).resolve()
CUTOFF_INC = 426

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()

def find_snapdir():
    base = Path(r"C:\Users\pruth\AppData\Local\Temp\commandcode")
    for p in base.rglob("c4_snaps"):
        if p.is_dir() and (p / "cycle31.json").exists():
            return p
    raise SystemExit("c4_snaps not found")

def load_donor_curve():
    d = json.load(gzip.open(DONOR_GZ, "rt"))
    frames = d["steps"][0]["frames"]
    pts = []
    for f in frames:
        inc = int(f["increment"])
        if inc > CUTOFF_INC:
            continue
        u2 = float(f["rp_u"]["999999"][1])
        rf = float(f["rp_rf"]["999999"][1])
        pts.append((inc, u2, rf))
    assert pts[0][0] == 0 and abs(pts[0][1]) < 1e-15 and abs(pts[0][2]) < 1e-15
    assert pts[-1][0] == CUTOFF_INC, pts[-1]
    return pts

def load_snapshot_arrays(path):
    s = json.loads(Path(path).read_text())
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--snap-dir", default="")
    ap.add_argument("--fps", type=int, default=2)
    args = ap.parse_args()
    snapdir = Path(args.snap_dir) if args.snap_dir else find_snapdir()
    hist = json.loads(HIST.read_text())["rows"]
    coarse = [r for r in hist if r.get("kind") == "COARSE_DONOR"][0]
    accepted = [r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True]
    accepted.sort(key=lambda r: int(r["cycle"]))
    assert [int(r["cycle"]) for r in accepted] == list(range(1, 32))
    peak = float(accepted[-1]["peak_rf2_kN"])
    sev_thr = peak * 0.05
    donor = load_donor_curve()
    donor_u = [p[1] for p in donor]; donor_rf = [p[2] for p in donor]
    assert abs(donor_u[-1] - float(coarse["u2_end_mm"])) < 5e-9, (donor_u[-1], coarse["u2_end_mm"])
    assert abs(donor_rf[-1] - float(coarse["rf2_end_kN"])) < 5e-4, (donor_rf[-1], coarse["rf2_end_kN"])
    us = [float(r["u2_end_mm"]) for r in accepted]
    rfs = [float(r["rf2_end_kN"]) for r in accepted]
    all_u = donor_u + us
    all_rf = donor_rf + rfs
    xlo = 0.0; xhi = max(all_u) + 0.0001; yhi = max(max(all_rf), peak) * 1.08
    frames_dir = Path(tempfile.mkdtemp(prefix="c4_fullrf_frames_"))
    frame_paths, recs = [], []
    for idx, row in enumerate(accepted):
        cyc = int(row["cycle"]); sp = snapdir / f"cycle{cyc:02d}.json"
        s, polys, dvals, segs = load_snapshot_arrays(sp)
        assert int(s.get("cycle", -1)) == cyc
        att = str(row["attempt_id"]); status = str(row.get("status"))
        rf = float(row["rf2_end_kN"]); pct = float(row["rf2_pct_of_peak"]); hold = float(row.get("rf2_hold_end_jump_pct") or 0.0)
        elems = int(row["elems"]); u2 = float(row["u2_end_mm"]); tip = s.get("tip_xy_mm") or [None, None]
        fig = Figure(figsize=(18, 6.2), dpi=110, facecolor="white")
        canvas = FigureCanvasAgg(fig)
        gs = fig.add_gridspec(1, 3, wspace=0.10, left=0.05, right=0.98, bottom=0.10, top=0.86)
        ax_rf = fig.add_subplot(gs[0, 0]); ax_mesh = fig.add_subplot(gs[0, 1]); ax_dmg = fig.add_subplot(gs[0, 2])
        ax_rf.plot(donor_u, donor_rf, color="#d97706", linewidth=1.5, label=f"donor inc 0-{CUTOFF_INC}", zorder=2)
        ax_rf.plot([donor_u[-1]], [donor_rf[-1]], marker="D", color="#d97706", markersize=4.5, zorder=3)
        ax_rf.plot(us, rfs, color="#c8c8c8", linewidth=1.0, zorder=1)
        ax_rf.plot(us[: idx + 1], rfs[: idx + 1], color="#1f4e9c", linewidth=1.6, marker="o", markersize=2.8, zorder=3)
        ax_rf.plot([u2], [rf], marker="o", color="#d62728", markersize=8, zorder=5)
        ax_rf.axhline(peak, color="#999999", linestyle=":", linewidth=0.8)
        ax_rf.axhline(sev_thr, color="#d62728", linestyle="--", linewidth=0.8, alpha=0.7)
        ax_rf.set_xlim(xlo, xhi); ax_rf.set_ylim(0.0, yhi)
        ax_rf.set_xlabel("u2 (mm)", fontsize=9); ax_rf.set_ylabel("RF2 (kN)", fontsize=9)
        ax_rf.set_title(f"RF2–u2 from (0,0): donor inc 0–{CUTOFF_INC} + cycles 1–31", fontsize=10)
        ax_rf.grid(True, linestyle=":", linewidth=0.4, alpha=0.5); ax_rf.tick_params(labelsize=8)
        ax_rf.legend(loc="lower right", fontsize=7.5, framealpha=0.9)
        ax_rf.text(0.03, 0.97, f"cycle {cyc}\nRF2 = {rf:.6f} kN\n{pct:.3f}% peak\nhold {hold:+.3f}%",
                   transform=ax_rf.transAxes, va="top", ha="left", fontsize=8.5,
                   bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#cccccc", alpha=0.95))
        lc = LineCollection(segs, colors="#222222", linewidths=0.16, alpha=0.9)
        ax_mesh.add_collection(lc)
        ax_mesh.set_xlim(0.0, 1.0); ax_mesh.set_ylim(0.0, 1.0); ax_mesh.set_aspect("equal")
        ax_mesh.set_title(f"Cycle {cyc:02d} mesh-only ({elems} elems)", fontsize=10)
        ax_mesh.set_xticks([0, 0.5, 1]); ax_mesh.set_yticks([0, 0.5, 1]); ax_mesh.tick_params(labelsize=7)
        pc = PolyCollection(polys, array=dvals, cmap="viridis", norm=Normalize(0.0, 1.0),
                            edgecolors="none", linewidths=0.0, antialiased=False)
        ax_dmg.add_collection(pc)
        if tip[0] is not None:
            ax_dmg.plot(float(tip[0]), float(tip[1]), marker="*", color="#ff2d2d", markersize=11, zorder=6)
        ax_dmg.set_xlim(0.0, 1.0); ax_dmg.set_ylim(0.0, 1.0); ax_dmg.set_aspect("equal")
        ax_dmg.set_title(f"Cycle {cyc:02d} damage-only contour (no mesh edges)", fontsize=10)
        ax_dmg.set_xticks([0, 0.5, 1]); ax_dmg.set_yticks([0, 0.5, 1]); ax_dmg.tick_params(labelsize=7)
        cb = fig.colorbar(pc, ax=ax_dmg, fraction=0.046, pad=0.02)
        cb.set_label("damage d", fontsize=8); cb.ax.tick_params(labelsize=7)
        snap_status = status + (" [SNAP EXCEPTION]" if "SNAP" in status else "")
        fig.suptitle(f"Case 4 V21DISC4L0 R4 — accepted cycle {cyc}/31 ({att}, {snap_status}) | donor inc 0–{CUTOFF_INC} → peak {peak:.8f} kN | terminal {pct:.4f}% peak",
                     fontsize=12, y=0.97)
        out_frame = frames_dir / f"frame_{cyc:02d}.png"
        canvas.draw()
        Image.fromarray(np.asarray(canvas.buffer_rgba())[:, :, :3]).save(out_frame)
        frame_paths.append(out_frame)
        recs.append({"cycle": cyc, "attempt_id": att, "status": status,
                     "rf2_end_kN": rf, "rf2_pct_of_peak": pct, "rf2_hold_end_jump_pct": hold,
                     "u2_end_mm": u2, "elems": elems,
                     "snapshot_path": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_annuli_entryq/attempts/" + att + "/mesh_damage_snapshot.json",
                     "snapshot_sha256": sha256(sp)})
        print(f"frame {cyc}/31 {att} elems={elems} dmax={float(dvals.max()):.3f}", flush=True)
    ffmpeg = subprocess.run([
        "ffmpeg", "-y", "-framerate", str(args.fps), "-i", str(frames_dir / "frame_%02d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
        "-movflags", "+faststart", str(OUT_MP4),
    ], capture_output=True, text=True)
    if ffmpeg.returncode != 0:
        print(ffmpeg.stderr[-4000:]); raise SystemExit(ffmpeg.returncode)
    manifest = {
        "schema": "C4_V21DISC4L0_R4_FULLRF_DONOR_CYCLES1_31_VIDEO_MANIFEST_V1",
        "case_id": "case4", "job_id": "1431301.mmaster02", "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R4",
        "status": "COMPLETED_SEVERANCE", "cycles": [1, 31], "fps": args.fps,
        "frames": len(frame_paths), "mp4_path": str(OUT_MP4.relative_to(ROOT)).replace("\\", "/"),
        "mp4_sha256": sha256(OUT_MP4), "mp4_bytes": OUT_MP4.stat().st_size,
        "script": str(OUT_SCRIPT.relative_to(ROOT)).replace("\\", "/"), "script_sha256": sha256(OUT_SCRIPT),
        "peak_rf2_kN": peak, "terminal_rf2_kN": float(accepted[-1]["rf2_end_kN"]),
        "terminal_pct_of_peak": float(accepted[-1]["rf2_pct_of_peak"]),
        "donor_curve": {
            "source_gz": str(DONOR_GZ.relative_to(ROOT)).replace("\\", "/"),
            "source_gz_sha256": sha256(DONOR_GZ),
            "donor_job_id": "1429962.mmaster02", "coarse_donor_mesh_elems": 9847,
            "cutoff_inc": CUTOFF_INC, "increments_plotted": len(donor),
            "start_point": [0.0, 0.0], "endpoint_u2_mm": donor_u[-1], "endpoint_rf2_kN": donor_rf[-1],
            "matched_history_coarse_u2_mm": float(coarse["u2_end_mm"]),
            "matched_history_coarse_rf2_kN": float(coarse["rf2_end_kN"]),
            "max_rf2_kN": max(donor_rf),
        },
        "columns": ["RF2-u2 full curve: donor increments 0->426 from (0,0) then accepted cycles 1-31 with current marker", "mesh-only snapshot", "damage-only contour no mesh edges"],
        "source_snapshots": recs,
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"mp4": str(OUT_MP4), "bytes": OUT_MP4.stat().st_size, "sha256": manifest["mp4_sha256"], "frames": len(frame_paths), "donor_pts": len(donor)}))
    print("SNAP_DIR", snapdir)

if __name__ == "__main__":
    main()
