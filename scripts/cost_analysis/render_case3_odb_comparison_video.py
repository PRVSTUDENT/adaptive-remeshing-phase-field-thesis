# -*- coding: utf-8 -*-
"""
Renders 1920x1080 H.264 MP4 side-by-side damage comparison video for Case 3 from authentic /scratchtemp ODBs:
  - Left:  Method C Adaptive (Job 1425070, 60 cycles, 4,671 -> 26,611 phys elems, reaches full 2-ligament severance)
  - Right: Narrow-Band Pre-Refined Normal (Job 1425269, 26,431 fixed phys elems, h_ref=0.140 mm; locks at u2=0.0582 mm)
Explicitly discloses that Area-Refined Normal Job 1425098 (146,747 el) ODB was purged and is missing.
"""
import os
import sys
import json
import gzip
import hashlib
import pathlib
import subprocess
import tempfile
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
from matplotlib.colors import Normalize
from PIL import Image

FFMPEG_EXE = r"C:\Users\pruth\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.1-full_build\bin\ffmpeg.exe"
DATA_GZ = pathlib.Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\d88ecaeb-b136-418d-8457-b755a4321a47\scratch\case3_odb_comparison_data.json.gz")
OUT_MP4 = pathlib.Path(r"D:\Master thesis\Adaptive remeshing\docs\meetings\2026-12-02\videos\video_case3_adaptive_vs_narrow_normal_odb_comparison.mp4")
OUT_PNG_KEY = pathlib.Path(r"D:\Master thesis\Adaptive remeshing\results\figures\fig_case3_odb_comparison_adaptive_vs_narrow_normal.png")


def draw_case3_geometry(ax):
    ax.add_patch(Rectangle((0.0, 0.0), 65.0, 120.0, facecolor="#eef3f8", edgecolor="#1e3142", lw=2.0, zorder=0))
    # Initial notch a0=10 mm at y=70 mm
    ax.plot([0.0, 10.0], [70.0, 70.0], color="#111111", lw=2.8, zorder=6)
    # Holes: lower pin (20,20) r=5, upper pin (20,100) r=5, central void (36.5,51) r=10
    for (hx, hy, hr) in [(20.0, 20.0, 5.0), (20.0, 100.0, 5.0), (36.5, 51.0, 10.0)]:
        ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="#1e3142", lw=1.6, zorder=5))
    ax.set_xlim(-2.0, 67.0)
    ax.set_ylim(-2.0, 122.0)
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)", fontsize=12)
    ax.set_ylabel("y (mm)", fontsize=12)
    ax.tick_params(labelsize=10)


def plot_damage_scatter(ax, cx, cy, frame_data, cmap, norm):
    # Background intact mesh points (light blue-grey)
    ax.scatter(cx, cy, c="#d7e2ec", s=1.0, marker="s", linewidths=0, rasterized=True, zorder=1)
    idx = frame_data["idx"]
    dvals = frame_data["d"]
    if idx:
        dx = [cx[i] for i in idx]
        dy = [cy[i] for i in idx]
        # Sort so high damage plots on top
        order = np.argsort(dvals)
        dx = np.array(dx)[order]
        dy = np.array(dy)[order]
        dv = np.array(dvals)[order]
        ax.scatter(dx, dy, c=dv, cmap=cmap, norm=norm, s=5.0, marker="s", linewidths=0, rasterized=True, zorder=3)


def main():
    with gzip.open(DATA_GZ, "rb") as f:
        data = json.loads(f.read().decode("utf-8"))

    n_cx = data["normal_mesh"]["cx"]
    n_cy = data["normal_mesh"]["cy"]
    n_phys = data["normal_mesh"]["num_phys_elements"]
    n_frames = data["normal_frames"]
    n_rf = np.array(data["normal_rf_curve"]) if data["normal_rf_curve"] else np.zeros((0, 2))
    mc_rf = np.array(data["mc_rf_curve"]) if data["mc_rf_curve"] else np.zeros((0, 2))

    # Flatten MC frames chronologically
    mc_flat = []
    for cyc_obj in data["mc_cycles"]:
        for fr in cyc_obj["frames"]:
            mc_flat.append({
                "cycle": cyc_obj["cycle"],
                "num_phys": cyc_obj["num_phys_elements"],
                "cx": cyc_obj["cx"],
                "cy": cyc_obj["cy"],
                "frame": fr
            })

    # Build timeline of paired states:
    # Phase A: Pre-lock matched comparison (u2 <= 0.0585 mm) using closest normal frame in u2
    # Phase B: Post-lock continuation (MC Cycles 2..22 + 60, Normal frozen at Lock Frame 236)
    lock_frame = n_frames[-1]
    lock_u2 = lock_frame["u2"] if lock_frame["u2"] is not None else 0.058158

    timeline = []
    for m in mc_flat:
        mu2 = m["frame"]["u2"]
        if mu2 is None:
            continue
        if mu2 <= lock_u2 + 0.0005:
            # Find closest normal frame in u2
            best_n = min(n_frames, key=lambda nf: abs((nf["u2"] or 0.0) - mu2))
            is_locked = False
        else:
            best_n = lock_frame
            is_locked = True
        timeline.append((m, best_n, is_locked))

    print("Timeline length:", len(timeline))
    cmap = plt.get_cmap("turbo")
    norm = Normalize(vmin=0.0, vmax=1.0)

    OUT_MP4.parent.mkdir(parents=True, exist_ok=True)
    OUT_PNG_KEY.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = pathlib.Path(tmpdir)
        frame_pngs = []

        for step_i, (mc_item, norm_fr, is_locked) in enumerate(timeline):
            fig = plt.figure(figsize=(19.2, 10.8), dpi=100, facecolor="#f6f8fb")
            fig.text(0.03, 0.965,
                     "Case 3 ODB Damage Comparison: Method C Adaptive (Job 1425070) vs Narrow-Band Fixed Normal (Job 1425269)",
                     fontsize=21, weight="bold", color="#14283c", va="top")
            fig.text(0.03, 0.928,
                     "Authentic SDV1 fields from /scratchtemp ODBs (h_ref = 0.140 mm)  |  Note: Area-refined normal Job 1425098 ODB was purged (missing)",
                     fontsize=13.5, color="#4a6075", va="top")

            # Left panel: Method C Adaptive
            ax_l = fig.add_axes([0.045, 0.10, 0.255, 0.72])
            draw_case3_geometry(ax_l)
            plot_damage_scatter(ax_l, mc_item["cx"], mc_item["cy"], mc_item["frame"], cmap, norm)
            mu2 = mc_item["frame"]["u2"] or 0.0
            mrf = mc_item["frame"]["rf2"] or 0.0
            mdmax = mc_item["frame"]["max_d"] or 0.0
            ax_l.set_title(
                "Method C Adaptive (Job 1425070)\n%s  |  %d phys el\nu2 = %.4f mm  |  RF2 = %.3f kN  |  d_max = %.3f" % (
                    mc_item["frame"]["sublabel"], mc_item["num_phys"], mu2, mrf, mdmax
                ),
                fontsize=10.5, weight="bold", color="#0f4c81", pad=8
            )

            # Middle panel: Narrow-Band Fixed Normal
            ax_r = fig.add_axes([0.345, 0.10, 0.255, 0.72])
            draw_case3_geometry(ax_r)
            plot_damage_scatter(ax_r, n_cx, n_cy, norm_fr, cmap, norm)
            nu2 = norm_fr["u2"] or 0.0
            nrf = norm_fr["rf2"] or 0.0
            ndmax = norm_fr["max_d"] or 0.0
            n_title_color = "#a61c28" if is_locked else "#2c3e50"
            ax_r.set_title(
                "Narrow-Band Fixed Normal (Job 1425269)\n%s  |  %d phys el\nu2 = %.4f mm  |  RF2 = %.3f kN  |  d_max = %.3f" % (
                    norm_fr["label"], n_phys, nu2, nrf, ndmax
                ),
                fontsize=10.5, weight="bold", color=n_title_color, pad=8
            )
            if is_locked:
                ax_r.text(46.0, 106.0, "SOLVER LOCKED\nu2 = 0.0582 mm\nInc 176\nRF2 = 2.445 kN",
                          ha="center", va="center", fontsize=10.0, weight="bold", color="#8b0000",
                          bbox=dict(boxstyle="round,pad=0.35", facecolor="#ffe6e6", edgecolor="#a61c28", lw=1.6), zorder=10)

            # Colorbar (cleanly separated from RF plot)
            cax = fig.add_axes([0.620, 0.14, 0.015, 0.65])
            sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
            sm.set_array([])
            cb = fig.colorbar(sm, cax=cax)
            cb.set_label("Phase-Field Damage d (SDV1)", fontsize=11, weight="bold", labelpad=8)

            # Right panel: Synchronized RF2 vs u2 curve
            ax_rf = fig.add_axes([0.725, 0.24, 0.245, 0.56])
            ax_rf.set_facecolor("white")
            if len(mc_rf) > 0:
                ax_rf.plot(mc_rf[:, 0], mc_rf[:, 1], color="#0f4c81", lw=2.2, label="Method C Adaptive (1425070)")
            if len(n_rf) > 0:
                ax_rf.plot(n_rf[:, 0], n_rf[:, 1], color="#c0392b", lw=2.0, ls="--", label="Narrow-Band Normal (1425269)")
            ax_rf.scatter([mu2], [mrf], color="#0f4c81", s=85, zorder=6, edgecolors="white", lw=1.5)
            ax_rf.scatter([nu2], [nrf], color="#c0392b", s=85, marker="D", zorder=6, edgecolors="white", lw=1.5)
            ax_rf.set_xlim(0.0, 0.29)
            ax_rf.set_ylim(0.0, 4.8)
            ax_rf.set_xlabel("Displacement u2 (mm)", fontsize=11.5, weight="bold")
            ax_rf.set_ylabel("Reaction Force RF2 (kN)", fontsize=11.5, weight="bold")
            ax_rf.set_title("Load-Displacement Response", fontsize=12.5, weight="bold", color="#14283c")
            ax_rf.grid(True, alpha=0.35)
            ax_rf.legend(loc="upper right", fontsize=10.0, framealpha=0.92)

            # Status box below RF plot (wrapped cleanly inside right column)
            phase_txt = (
                "PRE-LOCK WINDOW (u2 <= 0.0582 mm):\n"
                "Both meshes nucleate at the notch and\n"
                "follow the same curved crack path\n"
                "toward the central void."
                if not is_locked else
                "POST-LOCK CONTINUATION (u2 > 0.0582 mm):\n"
                "Fixed normal locked at Inc 176;\n"
                "Method C crosses both ligaments to\n"
                "full severance (RF2 = 0.0017 kN)."
            )
            fig.text(0.725, 0.055, phase_txt, fontsize=10.2, color="#1f3244",
                     bbox=dict(boxstyle="round,pad=0.45", facecolor="#edf2f7", edgecolor="#9fb3c8", lw=1.2))

            p_png = tmp / ("frame_%03d.png" % step_i)
            fig.savefig(p_png, dpi=100)
            # Also save key snapshot at u2 ~ 0.0582 lock match and terminal
            if step_i == len(timeline) - 1:
                fig.savefig(OUT_PNG_KEY, dpi=150)
            plt.close(fig)
            frame_pngs.append(p_png)

        # Assemble 1920x1080 H.264 MP4 at 10 fps (1.5s per frame = 15 raw frames)
        cmd = [
            FFMPEG_EXE, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", "1920x1080", "-r", "10", "-i", "-",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT_MP4)
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for p in frame_pngs:
            raw = Image.open(p).convert("RGB").tobytes()
            for _ in range(15):
                proc.stdin.write(raw)
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError("ffmpeg failed with exit %d" % ret)

    sha = hashlib.sha256(OUT_MP4.read_bytes()).hexdigest().upper()
    print("VIDEO_DONE:", OUT_MP4, "BYTES:", OUT_MP4.stat().st_size, "SHA256:", sha, "KEY_FRAMES:", len(frame_pngs))


if __name__ == "__main__":
    main()
