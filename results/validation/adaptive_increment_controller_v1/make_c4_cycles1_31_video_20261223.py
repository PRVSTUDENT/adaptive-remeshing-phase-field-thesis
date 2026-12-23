#!/usr/bin/env python3
"""Build Case4 severed 3-column video (RF2-u2 | mesh-only | damage-only) cycles 1-31."""
import argparse, hashlib, json, math, subprocess, tempfile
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
HIST = HERE / "autonomous_driver_v1_evidence/case4_real_v21disc4l0_r4/full_history.json"
OUT_MP4 = HERE / "C4_V21DISC4L0_R4_cycles1_31_RFu_mesh_damage_20261223.mp4"
OUT_MANIFEST = HERE / "C4_V21DISC4L0_R4_cycles1_31_RFu_mesh_damage_20261223.json"
OUT_SCRIPT = Path(__file__).resolve()


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def load_snapshot_arrays(path):
    s = json.loads(Path(path).read_text())
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    dmap = {int(r[0]): float(r[1]) for r in s["d_node"]}
    polys, dvals, segs = [], [], []
    for q in s["quads"]:
        ids = [int(x) for x in q[1:]]
        pts = [nodes[i] for i in ids]
        polys.append(pts)
        dvals.append(sum(dmap.get(i, 0.0) for i in ids) / len(ids))
        for k in range(len(ids)):
            segs.append([nodes[ids[k]], nodes[ids[(k + 1) % len(ids)]]])
    for t in s["tris"]:
        ids = [int(x) for x in t[1:]]
        pts = [nodes[i] for i in ids]
        polys.append(pts)
        dvals.append(sum(dmap.get(i, 0.0) for i in ids) / len(ids))
        for k in range(len(ids)):
            segs.append([nodes[ids[k]], nodes[ids[(k + 1) % len(ids)]]])
    return s, polys, np.asarray(dvals, dtype=float), segs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snap-dir", required=True)
    ap.add_argument("--fps", type=int, default=2)
    args = ap.parse_args()
    snapdir = Path(args.snap_dir)
    hist = json.loads(HIST.read_text())["rows"]
    accepted = [r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True]
    accepted.sort(key=lambda r: int(r["cycle"]))
    assert [int(r["cycle"]) for r in accepted] == list(range(1, 32)), [r["cycle"] for r in accepted]
    peak = float(accepted[-1]["peak_rf2_kN"])
    sev_thr = peak * 0.05
    us = [float(r["u2_end_mm"]) for r in accepted]
    rfs = [float(r["rf2_end_kN"]) for r in accepted]
    frames_dir = Path(tempfile.mkdtemp(prefix="c4_video_frames_"))
    frame_paths = []
    recs = []
    for idx, row in enumerate(accepted):
        cyc = int(row["cycle"])
        sp = snapdir / f"cycle{cyc:02d}.json"
        s, polys, dvals, segs = load_snapshot_arrays(sp)
        assert int(s.get("cycle", -1)) == cyc, (cyc, s.get("cycle"))
        att = str(row["attempt_id"])
        status = str(row.get("status"))
        rf = float(row["rf2_end_kN"]); pct = float(row["rf2_pct_of_peak"]); hold = float(row.get("rf2_hold_end_jump_pct") or 0.0)
        elems = int(row["elems"]); u2 = float(row["u2_end_mm"])
        tip = s.get("tip_xy_mm") or [None, None]
        fig = Figure(figsize=(18, 6.2), dpi=110, facecolor="white")
        canvas = FigureCanvasAgg(fig)
        gs = fig.add_gridspec(1, 3, wspace=0.10, left=0.05, right=0.98, bottom=0.10, top=0.86)
        ax_rf = fig.add_subplot(gs[0, 0])
        ax_mesh = fig.add_subplot(gs[0, 1])
        ax_dmg = fig.add_subplot(gs[0, 2])
        # Column 1: RF2-u2
        ax_rf.plot(us, rfs, color="#c8c8c8", linewidth=1.0, zorder=1)
        ax_rf.plot(us[: idx + 1], rfs[: idx + 1], color="#1f4e9c", linewidth=1.6, marker="o", markersize=2.8, zorder=2)
        ax_rf.plot([u2], [rf], marker="o", color="#d62728", markersize=8, zorder=4)
        ax_rf.axhline(peak, color="#999999", linestyle=":", linewidth=0.8)
        ax_rf.axhline(sev_thr, color="#d62728", linestyle="--", linewidth=0.8, alpha=0.7)
        ax_rf.set_xlim(min(us) - 0.0001, max(us) + 0.0001)
        ax_rf.set_ylim(0.0, peak * 1.08)
        ax_rf.set_xlabel("u2 (mm)", fontsize=9)
        ax_rf.set_ylabel("RF2 (kN)", fontsize=9)
        ax_rf.set_title("RF2–u2 accepted path (cycles 1–31)", fontsize=10)
        ax_rf.grid(True, linestyle=":", linewidth=0.4, alpha=0.5)
        ax_rf.tick_params(labelsize=8)
        ax_rf.text(0.03, 0.97, f"cycle {cyc}\nRF2 = {rf:.6f} kN\n{pct:.3f}% peak\nhold {hold:+.3f}%",
                   transform=ax_rf.transAxes, va="top", ha="left", fontsize=8.5,
                   bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#cccccc", alpha=0.95))
        # Column 2: mesh-only
        lc = LineCollection(segs, colors="#222222", linewidths=0.16, alpha=0.9)
        ax_mesh.add_collection(lc)
        ax_mesh.set_xlim(0.0, 1.0); ax_mesh.set_ylim(0.0, 1.0); ax_mesh.set_aspect("equal")
        ax_mesh.set_title(f"Cycle {cyc:02d} mesh-only ({elems} elems)", fontsize=10)
        ax_mesh.set_xticks([0, 0.5, 1]); ax_mesh.set_yticks([0, 0.5, 1])
        ax_mesh.tick_params(labelsize=7)
        # Column 3: damage-only contour, no mesh edges
        pc = PolyCollection(polys, array=dvals, cmap="viridis", norm=Normalize(0.0, 1.0),
                            edgecolors="none", linewidths=0.0, antialiased=False)
        ax_dmg.add_collection(pc)
        if tip[0] is not None:
            ax_dmg.plot(float(tip[0]), float(tip[1]), marker="*", color="#ff2d2d", markersize=11, zorder=6)
        ax_dmg.set_xlim(0.0, 1.0); ax_dmg.set_ylim(0.0, 1.0); ax_dmg.set_aspect("equal")
        ax_dmg.set_title(f"Cycle {cyc:02d} damage-only contour (no mesh edges)", fontsize=10)
        ax_dmg.set_xticks([0, 0.5, 1]); ax_dmg.set_yticks([0, 0.5, 1])
        ax_dmg.tick_params(labelsize=7)
        cb = fig.colorbar(pc, ax=ax_dmg, fraction=0.046, pad=0.02)
        cb.set_label("damage d", fontsize=8); cb.ax.tick_params(labelsize=7)
        snap_status = status + (" [SNAP EXCEPTION]" if "SNAP" in status else "")
        fig.suptitle(f"Case 4 V21DISC4L0 R4 — accepted cycle {cyc}/31 ({att}, {snap_status}) | peak {peak:.8f} kN | terminal {pct:.4f}% peak",
                     fontsize=12, y=0.97)
        out_frame = frames_dir / f"frame_{cyc:02d}.png"
        canvas.draw()
        Image.fromarray(np.asarray(canvas.buffer_rgba())[:, :, :3]).save(out_frame)
        frame_paths.append(out_frame)
        recs.append({
            "cycle": cyc, "attempt_id": att, "status": status,
            "rf2_end_kN": rf, "rf2_pct_of_peak": pct, "rf2_hold_end_jump_pct": hold,
            "u2_end_mm": u2, "elems": elems,
            "snapshot_path": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_annuli_entryq/attempts/" + att + "/mesh_damage_snapshot.json",
            "snapshot_sha256": sha256(sp),
        })
        print(f"frame {cyc}/31 {att} elems={elems} dmax={float(dvals.max()):.3f}", flush=True)
    ffmpeg = subprocess.run([
        "ffmpeg", "-y", "-framerate", str(args.fps), "-i", str(frames_dir / "frame_%02d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
        "-movflags", "+faststart", str(OUT_MP4),
    ], capture_output=True, text=True)
    if ffmpeg.returncode != 0:
        print(ffmpeg.stderr[-4000:]); raise SystemExit(ffmpeg.returncode)
    manifest = {
        "schema": "C4_V21DISC4L0_R4_CYCLES1_31_VIDEO_MANIFEST_V1",
        "case_id": "case4", "job_id": "1431301.mmaster02", "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R4",
        "status": "COMPLETED_SEVERANCE", "cycles": [1, 31], "fps": args.fps,
        "frames": len(frame_paths), "mp4_path": str(OUT_MP4.relative_to(ROOT)).replace("\\", "/"),
        "mp4_sha256": sha256(OUT_MP4), "mp4_bytes": OUT_MP4.stat().st_size,
        "script": str(OUT_SCRIPT.relative_to(ROOT)).replace("\\", "/"), "script_sha256": sha256(OUT_SCRIPT),
        "peak_rf2_kN": peak, "terminal_rf2_kN": float(accepted[-1]["rf2_end_kN"]),
        "terminal_pct_of_peak": float(accepted[-1]["rf2_pct_of_peak"]),
        "columns": ["RF2-u2 accepted path with current marker", "mesh-only snapshot", "damage-only contour no mesh edges"],
        "source_snapshots": recs,
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"mp4": str(OUT_MP4), "bytes": OUT_MP4.stat().st_size, "sha256": manifest["mp4_sha256"], "frames": len(frame_paths)}))


if __name__ == "__main__":
    main()
