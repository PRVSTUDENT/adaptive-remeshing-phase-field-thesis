"""Unified meeting video generator for all Method C benchmarks.
Renders 1920x1080 H.264 MP4 videos with:
1. Geometry & boundary conditions schematic (3s @ 10fps = 30 frames)
2. Transition to coarse mesh (Cycle 0) with side-by-side spatial damage contour (2s @ 10fps = 20 frames)
3. Transition to all adaptive remesh steps side-by-side (2s per cycle @ 10fps = 20 frames)
Title bar on every frame displays exact committed metrics (cycle, u, RF, d_max, elements).
"""
import os
import sys
import json
import pathlib
import subprocess
import tempfile
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Rectangle, Circle, Polygon
from matplotlib.tri import Triangulation
import numpy as np
from PIL import Image

def base_figure(title, subtitle):
    fig = plt.figure(figsize=(19.2, 10.8), dpi=100, facecolor="#f6f8fb")
    fig.text(0.035, 0.955, title, fontsize=26, weight="bold", color="#14283c", va="top")
    fig.text(0.035, 0.905, subtitle, fontsize=16, color="#445c72", va="top")
    return fig

def assemble_mp4(frame_paths, out_mp4, fps=10):
    cmd = [
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", "1920x1080", "-r", str(fps), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4)
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i, p in enumerate(frame_paths):
        raw = Image.open(p).convert("RGB").tobytes()
        count = 30 if i == 0 else 20
        for _ in range(count):
            proc.stdin.write(raw)
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("ffmpeg encoding failed for " + str(out_mp4))
    print("SUCCESS: Generated %s (size: %d bytes)" % (out_mp4, os.path.getsize(out_mp4)))

# ==============================================================================
# CASE 1
# ==============================================================================
def render_case1(out_dir, videos_dir):
    tmp = out_dir / "case1_frames"
    tmp.mkdir(parents=True, exist_ok=True)
    frames = []

    # 1. Schematic
    p_sch = tmp / "frame_00_schematic.png"
    fig = base_figure("Method C Case 1 | Geometry and Boundary Conditions",
                      "Mode-I Pure Tension • 1.0 × 1.0 mm Plate with 0.5 mm Edge Crack")
    ax = fig.add_axes([0.28, 0.12, 0.48, 0.72])
    ax.set_aspect("equal"); ax.set_xlim(-0.15, 1.15); ax.set_ylim(-0.15, 1.15); ax.axis("off")
    ax.add_patch(Rectangle((0, 0), 1.0, 1.0, facecolor="white", edgecolor="#25384c", lw=2.5))
    ax.plot([0, 0.5], [0.5, 0.5], color="#bd3845", lw=4.5)
    ax.plot(0.5, 0.5, marker="o", color="#bd3845", markersize=7)
    for x in np.linspace(0.1, 0.9, 9):
        ax.plot([x-0.02, x+0.02], [-0.02, -0.02], color="#25384c", lw=1.5)
        ax.plot(x, -0.01, marker="o", color="#187ba1", markersize=4)
    ax.annotate("Bottom edge restrained: u_y = 0", (0.5, 0.0), (0.5, -0.10),
                fontsize=15, ha="center", arrowprops=dict(arrowstyle="->", color="#187ba1", lw=2))
    ax.plot(0.5, 0.0, marker="^", color="#25384c", markersize=10)
    ax.annotate("Midpoint pinned: u_x = 0", (0.5, 0.0), (0.1, -0.10),
                fontsize=14, arrowprops=dict(arrowstyle="->", color="#25384c"))
    for x in np.linspace(0.1, 0.9, 9):
        ax.annotate("", (x, 1.08), (x, 1.01), arrowprops=dict(arrowstyle="-|>", color="#bd3845", lw=2.5))
    ax.annotate("Top edge vertical displacement: u_y (EDGE_PULL), u_x = 0", (0.5, 1.0), (0.5, 1.12),
                fontsize=15, ha="center", weight="bold", color="#bd3845")
    ax.annotate("Initial crack a_0 = 0.5 mm\nat y = 0.5 mm", (0.25, 0.5), (0.05, 0.65),
                fontsize=15, arrowprops=dict(arrowstyle="->", lw=2))
    fig.text(0.06, 0.15,
             "Material & Phase-Field Properties:\n"
             "E = 210.0 GPa\nnu = 0.30\n"
             "l_0 = 0.0075 mm (7.5 um)\n"
             "G_c = 0.0027 kN/mm (2.7 N/mm)\n"
             "k_res = 1.0e-7\n"
             "h_ref = 0.0035 mm (< l_0/2)\n"
             "Narrow band: w = +/-0.025 mm\n"
             "Step 1 Re-equilibration: <= 5.0% Gate",
             fontsize=15, color="#25384c", linespacing=1.6,
             bbox=dict(boxstyle="round,pad=0.6", facecolor="white", edgecolor="#b0c4de", lw=1.5))
    fig.savefig(p_sch, dpi=100, facecolor=fig.get_facecolor()); plt.close(fig)
    frames.append(p_sch)

    # 2. Cycles 0 to 5
    sum_data = json.load(open("models/pandey_kumar_mode1/291_method_c_case1/local_windows_full_run/METHOD_C_CASE1_FULL_RUN_SUMMARY.json"))
    cycles_summary = {c["cycle"]: c for c in sum_data["cycles"]}

    for c in range(6):
        d_data = json.load(open("docs/meetings/2026-12-02/extracted_data/case1_cycle%d.json" % c))
        p_frame = tmp / ("frame_cycle%d.png" % c)
        render_mesh_damage_frame(d_data, cycles_summary[c], c, p_frame, "Method C Case 1 (Single Edge Notch)",
                                 xlim=(-0.02, 1.02), ylim=(-0.02, 1.02), u_key="terminal_u2_mm", rf_key="terminal_rf2_kn")
        frames.append(p_frame)

    out_mp4 = videos_dir / "video_case1_geometry_bc_adaptive_remesh.mp4"
    assemble_mp4(frames, out_mp4)

# ==============================================================================
# CASE 2
# ==============================================================================
def render_case2(out_dir, videos_dir):
    tmp = out_dir / "case2_frames"
    tmp.mkdir(parents=True, exist_ok=True)
    frames = []

    # 1. Schematic
    p_sch = tmp / "frame_00_schematic.png"
    fig = base_figure("Method C Case 2 | Geometry and Boundary Conditions",
                      "Mode-I Plate with Off-Axis Circular Hole • 1.0 × 1.0 mm Plate")
    ax = fig.add_axes([0.28, 0.12, 0.48, 0.72])
    ax.set_aspect("equal"); ax.set_xlim(-0.15, 1.15); ax.set_ylim(-0.15, 1.15); ax.axis("off")
    ax.add_patch(Rectangle((0, 0), 1.0, 1.0, facecolor="white", edgecolor="#25384c", lw=2.5))
    ax.plot([0, 0.5], [0.5, 0.5], color="#bd3845", lw=4.5)
    ax.plot(0.5, 0.5, marker="o", color="#bd3845", markersize=7)
    # Hole at (0.65, 0.65) R=0.10
    ax.add_patch(Circle((0.65, 0.65), 0.10, facecolor="#f6f8fb", edgecolor="#25384c", lw=2.2))
    ax.annotate("Circular Hole\n(0.65, 0.65) mm\nR = 0.10 mm", (0.65, 0.65), (0.75, 0.85),
                fontsize=14, arrowprops=dict(arrowstyle="->", lw=1.8))
    # BCs
    for x in np.linspace(0.1, 0.9, 9):
        ax.plot([x-0.02, x+0.02], [-0.02, -0.02], color="#25384c", lw=1.5)
        ax.plot(x, -0.01, marker="o", color="#187ba1", markersize=4)
    ax.annotate("Bottom edge restrained: u_y = 0", (0.5, 0.0), (0.5, -0.10),
                fontsize=15, ha="center", arrowprops=dict(arrowstyle="->", color="#187ba1", lw=2))
    ax.plot(0.5, 0.0, marker="^", color="#25384c", markersize=10)
    for x in np.linspace(0.1, 0.9, 9):
        ax.annotate("", (x, 1.08), (x, 1.01), arrowprops=dict(arrowstyle="-|>", color="#bd3845", lw=2.5))
    ax.annotate("Top edge vertical displacement: u_y (EDGE_PULL), u_x = 0", (0.5, 1.0), (0.5, 1.12),
                fontsize=15, ha="center", weight="bold", color="#bd3845")
    ax.annotate("Notch a_0 = 0.5 mm\nat y = 0.5 mm", (0.25, 0.5), (0.05, 0.65),
                fontsize=15, arrowprops=dict(arrowstyle="->", lw=2))
    fig.text(0.06, 0.15,
             "Material & Phase-Field Properties:\n"
             "E = 210.0 GPa\nnu = 0.30\n"
             "l_0 = 0.0075 mm (7.5 um)\n"
             "G_c = 0.0027 kN/mm (2.7 N/mm)\n"
             "k_res = 1.0e-7\n"
             "h_ref = 0.0035 mm (< l_0/2)\n"
             "Corridors: Notch-to-hole & Hole-to-edge\n"
             "Step 1 Re-equilibration: <= 5.0% Gate",
             fontsize=15, color="#25384c", linespacing=1.6,
             bbox=dict(boxstyle="round,pad=0.6", facecolor="white", edgecolor="#b0c4de", lw=1.5))
    fig.savefig(p_sch, dpi=100, facecolor=fig.get_facecolor()); plt.close(fig)
    frames.append(p_sch)

    # 2. Cycles 0 to 4
    sum_data = json.load(open("models/pandey_kumar_mode1/292_method_c_case2/local_windows_full_run/METHOD_C_CASE2_FULL_RUN_SUMMARY.json"))
    cycles_summary = {c["cycle"]: c for c in sum_data["cycles"]}

    for c in range(5):
        d_data = json.load(open("docs/meetings/2026-12-02/extracted_data/case2_cycle%d.json" % c))
        p_frame = tmp / ("frame_cycle%d.png" % c)
        render_mesh_damage_frame(d_data, cycles_summary[c], c, p_frame, "Method C Case 2 (Off-Axis Hole)",
                                 xlim=(-0.02, 1.02), ylim=(-0.02, 1.02), u_key="terminal_u2_mm", rf_key="terminal_rf2_kn")
        frames.append(p_frame)

    out_mp4 = videos_dir / "video_case2_geometry_bc_adaptive_remesh.mp4"
    assemble_mp4(frames, out_mp4)

# ==============================================================================
# CASE 5
# ==============================================================================
def render_case5(out_dir, videos_dir):
    tmp = out_dir / "case5_frames"
    tmp.mkdir(parents=True, exist_ok=True)
    frames = []

    # 1. Schematic
    p_sch = tmp / "frame_00_schematic.png"
    fig = base_figure("Method C Case 5 | Geometry and Boundary Conditions",
                      "Mode-I Plate with Seven Circular Voids • 1.0 × 1.0 mm Plate")
    ax = fig.add_axes([0.28, 0.12, 0.48, 0.72])
    ax.set_aspect("equal"); ax.set_xlim(-0.15, 1.15); ax.set_ylim(-0.15, 1.15); ax.axis("off")
    ax.add_patch(Rectangle((0, 0), 1.0, 1.0, facecolor="white", edgecolor="#25384c", lw=2.5))
    ax.plot([0, 0.5], [0.5, 0.5], color="#bd3845", lw=4.5)
    ax.plot(0.5, 0.5, marker="o", color="#bd3845", markersize=7)
    # 7 holes
    holes = [
        (0.15, 0.40, 0.10), (0.50, 0.55, 0.10), (0.85, 0.50, 0.10),
        (0.30, 0.60, 0.05), (0.70, 0.60, 0.05), (0.40, 0.35, 0.05), (0.65, 0.35, 0.05)
    ]
    for hx, hy, hr in holes:
        ax.add_patch(Circle((hx, hy), hr, facecolor="#f6f8fb", edgecolor="#25384c", lw=1.8))
    ax.annotate("7 Circular Voids\nR = 0.10 and 0.05 mm", (0.50, 0.55), (0.65, 0.85),
                fontsize=14, arrowprops=dict(arrowstyle="->", lw=1.8))
    # BCs
    for x in np.linspace(0.1, 0.9, 9):
        ax.plot([x-0.02, x+0.02], [-0.02, -0.02], color="#25384c", lw=1.5)
        ax.plot(x, -0.01, marker="o", color="#187ba1", markersize=4)
    ax.annotate("Bottom edge restrained: u_y = 0", (0.5, 0.0), (0.5, -0.10),
                fontsize=15, ha="center", arrowprops=dict(arrowstyle="->", color="#187ba1", lw=2))
    ax.plot(0.5, 0.0, marker="^", color="#25384c", markersize=10)
    for x in np.linspace(0.1, 0.9, 9):
        ax.annotate("", (x, 1.08), (x, 1.01), arrowprops=dict(arrowstyle="-|>", color="#bd3845", lw=2.5))
    ax.annotate("Top edge vertical displacement: u_y (EDGE_PULL), u_x = 0", (0.5, 1.0), (0.5, 1.12),
                fontsize=15, ha="center", weight="bold", color="#bd3845")
    ax.annotate("Notch a_0 = 0.5 mm\nat y = 0.5 mm", (0.25, 0.5), (0.05, 0.65),
                fontsize=15, arrowprops=dict(arrowstyle="->", lw=2))
    fig.text(0.06, 0.15,
             "Material & Phase-Field Properties:\n"
             "E = 210.0 GPa\nnu = 0.30\n"
             "l_0 = 0.0080 mm (8.0 um)\n"
             "G_c = 0.0027 kN/mm (2.7 N/mm)\n"
             "k_res = 1.0e-7\n"
             "h_ref = 0.0035 mm (< l_0/2)\n"
             "Corridors: Multi-void ligament tracking\n"
             "Step 1 Re-equilibration: <= 5.0% Gate",
             fontsize=15, color="#25384c", linespacing=1.6,
             bbox=dict(boxstyle="round,pad=0.6", facecolor="white", edgecolor="#b0c4de", lw=1.5))
    fig.savefig(p_sch, dpi=100, facecolor=fig.get_facecolor()); plt.close(fig)
    frames.append(p_sch)

    # 2. Cycles 0 to 10
    sum_data = json.load(open("models/pandey_kumar_mode1/293_method_c_case5/local_windows_full_run/METHOD_C_CASE5_FULL_RUN_SUMMARY.json"))
    cycles_summary = {c["cycle"]: c for c in sum_data["cycles"]}

    for c in range(11):
        d_data = json.load(open("docs/meetings/2026-12-02/extracted_data/case5_cycle%d.json" % c))
        p_frame = tmp / ("frame_cycle%d.png" % c)
        render_mesh_damage_frame(d_data, cycles_summary[c], c, p_frame, "Method C Case 5 (Seven Voids)",
                                 xlim=(-0.02, 1.02), ylim=(-0.02, 1.02), u_key="terminal_u2_mm", rf_key="terminal_rf2_kn")
        frames.append(p_frame)

    out_mp4 = videos_dir / "video_case5_geometry_bc_adaptive_remesh.mp4"
    assemble_mp4(frames, out_mp4)

# ==============================================================================
# MODE-II SHEAR
# ==============================================================================
def render_mode2(out_dir, videos_dir):
    tmp = out_dir / "mode2_frames"
    tmp.mkdir(parents=True, exist_ok=True)
    frames = []

    # 1. Schematic
    p_sch = tmp / "frame_00_schematic.png"
    fig = base_figure("Method C Mode-II Shear Demonstration | Geometry and Boundary Conditions",
                      "Pure Shear Loading • 1.0 × 1.0 mm Plate with 0.5 mm Horizontal Notch • Vol-Dev Split")
    ax = fig.add_axes([0.28, 0.12, 0.48, 0.72])
    ax.set_aspect("equal"); ax.set_xlim(-0.15, 1.15); ax.set_ylim(-0.15, 1.15); ax.axis("off")
    ax.add_patch(Rectangle((0, 0), 1.0, 1.0, facecolor="white", edgecolor="#25384c", lw=2.5))
    ax.plot([0, 0.5], [0.5, 0.5], color="#bd3845", lw=4.5)
    ax.plot(0.5, 0.5, marker="o", color="#bd3845", markersize=7)
    # Bottom edge fixed (ux=uy=0)
    for x in np.linspace(0.1, 0.9, 9):
        ax.plot(x, -0.01, marker="^", color="#25384c", markersize=8)
    ax.annotate("Bottom edge fully clamped: u_x = u_y = 0", (0.5, 0.0), (0.5, -0.10),
                fontsize=15, ha="center", weight="bold", color="#25384c")
    # Top edge shear pull (ux pull, uy=0)
    for x in np.linspace(0.1, 0.9, 9):
        ax.annotate("", (x + 0.07, 1.03), (x, 1.03), arrowprops=dict(arrowstyle="-|>", color="#bd3845", lw=2.5))
    ax.annotate("Top edge horizontal shear displacement: u_1 (SHEAR_PULL), u_2 = 0", (0.5, 1.0), (0.5, 1.12),
                fontsize=15, ha="center", weight="bold", color="#bd3845")
    ax.annotate("Notch a_0 = 0.5 mm\nat y = 0.5 mm", (0.25, 0.5), (0.05, 0.65),
                fontsize=15, arrowprops=dict(arrowstyle="->", lw=2))
    fig.text(0.06, 0.15,
             "Material & Phase-Field Properties:\n"
             "E = 210.0 GPa\nnu = 0.30\n"
             "l_0 = 0.0075 mm (7.5 um)\n"
             "G_c = 0.0027 kN/mm (2.7 N/mm)\n"
             "k_res = 1.0e-7\n"
             "h_ref = 0.0035 mm (< l_0/2)\n"
             "Formulation Note:\n"
             "Frozen UEL uses Vol-Dev split;\n"
             "shearing demonstration only\n"
             "(not Miehe spectral split).",
             fontsize=15, color="#25384c", linespacing=1.6,
             bbox=dict(boxstyle="round,pad=0.6", facecolor="white", edgecolor="#b0c4de", lw=1.5))
    fig.savefig(p_sch, dpi=100, facecolor=fig.get_facecolor()); plt.close(fig)
    frames.append(p_sch)

    # 2. Cycles 0 to 3 using committed mesh_damage images
    mode2_dir = pathlib.Path("models/pandey_kumar_mode2/294_method_c_mode2/local_windows_full_run")
    cycle_files = [
        (0, "PK_METHOD_C_MODE2_COARSE_JOB1_SUMMARY.json", "PK_METHOD_C_MODE2_COARSE_JOB1_mesh_damage.png"),
        (1, "PK_METHOD_C_MODE2_CYCLE1_SUMMARY.json", "PK_METHOD_C_MODE2_CYCLE1_mesh_damage.png"),
        (2, "PK_METHOD_C_MODE2_CYCLE2_SUMMARY.json", "PK_METHOD_C_MODE2_CYCLE2_mesh_damage.png"),
        (3, "PK_METHOD_C_MODE2_CYCLE3_SUMMARY.json", "PK_METHOD_C_MODE2_CYCLE3_mesh_damage.png"),
    ]
    for c, s_file, img_file in cycle_files:
        summary = json.load(open(mode2_dir / s_file))
        p_frame = tmp / ("frame_cycle%d.png" % c)
        composite_mesh_damage_image(mode2_dir / img_file, summary, c, p_frame,
                                    "Method C Mode-II Shear Demonstration", u_key="terminal_u1_mm", rf_key="terminal_rf1_kn")
        frames.append(p_frame)

    out_mp4 = videos_dir / "video_mode2_geometry_bc_adaptive_remesh.mp4"
    assemble_mp4(frames, out_mp4)

# ==============================================================================
# L-PANEL
# ==============================================================================
def render_lpanel(out_dir, videos_dir):
    tmp = out_dir / "lpanel_frames"
    tmp.mkdir(parents=True, exist_ok=True)
    frames = []

    # 1. Schematic
    p_sch = tmp / "frame_00_schematic.png"
    fig = base_figure("Method C L-Shaped Panel Benchmark | Geometry and Boundary Conditions",
                      "Mixed-Mode Fracture • 500 × 500 mm Panel with 250 × 250 mm Re-entrant Corner Cutout")
    ax = fig.add_axes([0.30, 0.12, 0.44, 0.72])
    ax.set_aspect("equal"); ax.set_xlim(-50, 550); ax.set_ylim(-50, 550); ax.axis("off")
    # L-polygon vertices: (0,0) -> (250,0) -> (250,250) -> (500,250) -> (500,500) -> (0,500)
    l_poly = [(0, 0), (250, 0), (250, 250), (500, 250), (500, 500), (0, 500)]
    ax.add_patch(Polygon(l_poly, closed=True, facecolor="white", edgecolor="#25384c", lw=2.5))
    ax.plot(250, 250, marker="o", color="#bd3845", markersize=8)
    ax.annotate("Re-entrant corner (250, 250) mm\nStress concentration & crack origin", (250, 250), (120, 290),
                fontsize=14, weight="bold", color="#bd3845", arrowprops=dict(arrowstyle="->", color="#bd3845", lw=2))
    # Clamped base: y=0, x in [0, 250]
    for x in np.linspace(20, 230, 8):
        ax.plot(x, -5, marker="^", color="#25384c", markersize=7)
    ax.annotate("Base fully clamped: u_x = u_y = 0", (125, 0), (125, -35),
                fontsize=14, ha="center", weight="bold", color="#25384c")
    # Upward load at x=470, y=250
    ax.annotate("", (470, 310), (470, 255), arrowprops=dict(arrowstyle="-|>", color="#187ba1", lw=3.5))
    ax.annotate("Point loading u_y\nat (470, 250) mm", (470, 250), (380, 200),
                fontsize=14, weight="bold", color="#187ba1", arrowprops=dict(arrowstyle="->", color="#187ba1", lw=2))
    fig.text(0.06, 0.15,
             "Material & Phase-Field Properties:\n"
             "E = 25.85 GPa (25,850 N/mm2)\nnu = 0.18\n"
             "l_0 = 5.0 mm\n"
             "G_c = 0.000095 kN/mm (0.095 N/mm)\n"
             "k_res = 1.0e-7\n"
             "h_ref = 2.0 mm (< l_0/2 = 2.5 mm)\n"
             "Dynamic adaptive corridor tracking\n"
             "Step 1 Re-equilibration: <= 5.0% Gate\n"
             "Cycle 11: Cohesive snap-through limit",
             fontsize=15, color="#25384c", linespacing=1.6,
             bbox=dict(boxstyle="round,pad=0.6", facecolor="white", edgecolor="#b0c4de", lw=1.5))
    fig.savefig(p_sch, dpi=100, facecolor=fig.get_facecolor()); plt.close(fig)
    frames.append(p_sch)

    # 2. Cycles 0 to 10 using committed mesh_damage images
    lpanel_dir = pathlib.Path("models/mode_II_or_l_panel/295_method_c_lpanel/local_windows_adaptive_run")
    cycle_files = [(0, "PK_METHOD_C_LPANEL_COARSE_JOB1_SUMMARY.json", "PK_METHOD_C_LPANEL_COARSE_JOB1_mesh_damage.png")] + [
        (c, "PK_METHOD_C_LPANEL_CYCLE%d_SUMMARY.json" % c, "PK_METHOD_C_LPANEL_CYCLE%d_mesh_damage.png" % c) for c in range(1, 11)
    ]
    for c, s_file, img_file in cycle_files:
        summary = json.load(open(lpanel_dir / s_file))
        p_frame = tmp / ("frame_cycle%d.png" % c)
        composite_mesh_damage_image(lpanel_dir / img_file, summary, c, p_frame,
                                    "Method C L-Panel Dynamic Adaptive Corridor", u_key="terminal_uy_mm", rf_key="terminal_rf2_kn")
        frames.append(p_frame)

    out_mp4 = videos_dir / "video_lpanel_geometry_bc_adaptive_remesh.mp4"
    assemble_mp4(frames, out_mp4)

# ==============================================================================
# NOVEL INCLINED NOTCH + HOLE (NARROW BAND)
# ==============================================================================
def render_novel_narrow_band(out_dir, videos_dir):
    tmp = out_dir / "novel_frames"
    tmp.mkdir(parents=True, exist_ok=True)
    frames = []

    # 1. Schematic
    p_sch = tmp / "frame_00_schematic.png"
    fig = base_figure("Method C Novel Benchmark | Geometry and Boundary Conditions",
                      "Mixed-Mode Curved Crack Attracted to Void • 1.0 × 1.0 mm Plate with +45° Inclined Notch & Hole")
    ax = fig.add_axes([0.28, 0.12, 0.48, 0.72])
    ax.set_aspect("equal"); ax.set_xlim(-0.15, 1.15); ax.set_ylim(-0.15, 1.15); ax.axis("off")
    ax.add_patch(Rectangle((0, 0), 1.0, 1.0, facecolor="white", edgecolor="#25384c", lw=2.5))
    # +45 deg notch from (0, 0.5) to (0.3536, 0.8536)
    ax.plot([0, 0.3536], [0.5, 0.8536], color="#bd3845", lw=4.5)
    ax.plot(0.3536, 0.8536, marker="o", color="#bd3845", markersize=7)
    # Hole at (0.65, 0.65) R=0.10
    ax.add_patch(Circle((0.65, 0.65), 0.10, facecolor="#f6f8fb", edgecolor="#25384c", lw=2.2))
    ax.annotate("Circular Hole\n(0.65, 0.65) mm\nR = 0.10 mm", (0.65, 0.65), (0.75, 0.85),
                fontsize=14, arrowprops=dict(arrowstyle="->", lw=1.8))
    # BCs
    for x in np.linspace(0.1, 0.9, 9):
        ax.plot([x-0.02, x+0.02], [-0.02, -0.02], color="#25384c", lw=1.5)
        ax.plot(x, -0.01, marker="o", color="#187ba1", markersize=4)
    ax.annotate("Bottom edge restrained: u_y = 0, u_x = 0", (0.5, 0.0), (0.5, -0.10),
                fontsize=15, ha="center", arrowprops=dict(arrowstyle="->", color="#187ba1", lw=2))
    for x in np.linspace(0.1, 0.9, 9):
        ax.annotate("", (x, 1.08), (x, 1.01), arrowprops=dict(arrowstyle="-|>", color="#bd3845", lw=2.5))
    ax.annotate("Top edge vertical displacement: u_y (EDGE_PULL), u_x = 0", (0.5, 1.0), (0.5, 1.12),
                fontsize=15, ha="center", weight="bold", color="#bd3845")
    ax.annotate("Inclined notch root (0.3536, 0.8536) mm\nKinks & curves toward hole", (0.3536, 0.8536), (0.05, 0.95),
                fontsize=14, weight="bold", color="#bd3845", arrowprops=dict(arrowstyle="->", color="#bd3845", lw=2))
    fig.text(0.06, 0.15,
             "Material & Phase-Field Properties:\n"
             "E = 210.0 GPa\nnu = 0.30\n"
             "l_0 = 0.0075 mm (7.5 um)\n"
             "G_c = 0.0027 kN/mm (2.7 N/mm)\n"
             "k_res = 1.0e-7\n"
             "h_ref = 0.0035 mm (< l_0/2)\n"
             "Narrow damage-following band\n"
             "(w = 0.025 mm, area < 2.0%)\n"
             "68.9% element reduction vs bbox\n"
             "Step 1 Re-equilibration: <= 5.0% Gate",
             fontsize=15, color="#25384c", linespacing=1.6,
             bbox=dict(boxstyle="round,pad=0.6", facecolor="white", edgecolor="#b0c4de", lw=1.5))
    fig.savefig(p_sch, dpi=100, facecolor=fig.get_facecolor()); plt.close(fig)
    frames.append(p_sch)

    # 2. Cycles 0 to 9 using committed narrow band images
    novel_dir = pathlib.Path("models/novel_inclined_notch_hole/campaign_results_narrow_band")
    cycle_files = [(0, "PK_METHOD_C_NOVEL_COARSE_JOB1_SUMMARY.json", "PK_METHOD_C_NOVEL_COARSE_JOB1_mesh_damage.png")] + [
        (c, "PK_METHOD_C_NOVEL_CYCLE%d_SUMMARY.json" % c, "PK_METHOD_C_NOVEL_CYCLE%d_mesh_damage.png" % c) for c in range(1, 10)
    ]
    for c, s_file, img_file in cycle_files:
        summary = json.load(open(novel_dir / s_file))
        p_frame = tmp / ("frame_cycle%d.png" % c)
        composite_mesh_damage_image(novel_dir / img_file, summary, c, p_frame,
                                    "Method C Novel Inclined Notch + Hole (Narrow Band)", u_key="terminal_uy_mm", rf_key="terminal_rf2_kn")
        frames.append(p_frame)

    out_mp4 = videos_dir / "video_novel_narrow_band_geometry_bc_adaptive_remesh.mp4"
    assemble_mp4(frames, out_mp4)

# ==============================================================================
# HELPER RENDERING FUNCTIONS
# ==============================================================================
def render_mesh_damage_frame(data, summary, cycle_idx, path, benchmark_title, xlim, ylim, u_key="terminal_u2_mm", rf_key="terminal_rf2_kn"):
    nodes = {int(k): v for k, v in data["node_coords"].items()}
    elements = data["elements"]
    damage = {int(k): float(v) for k, v in data["d_nodal"].items()}

    node_ids = sorted(nodes.keys())
    ix = {n: i for i, n in enumerate(node_ids)}
    xy = np.array([nodes[n] for n in node_ids])
    d = np.array([damage.get(n, 0.0) for n in node_ids])

    triangles = []
    edges = set()
    for conn in elements:
        for a, b in zip(conn, conn[1:] + conn[:1]):
            edges.add(tuple(sorted((a, b))))
        triangles.append([ix[n] for n in conn[:3]])
        if len(conn) == 4:
            triangles.append([ix[conn[j]] for j in (0, 2, 3)])
    segments = [[nodes[a], nodes[b]] for a, b in edges]

    title = "Coarse (Cycle 0)" if cycle_idx == 0 else f"Adaptive Cycle {cycle_idx}"
    u_val = summary.get(u_key, 0.0)
    rf_val = summary.get(rf_key, 0.0)
    d_max = summary.get("max_damage", max(d) if len(d) > 0 else 0.0)
    n_elems = len(elements)

    u_label = "u_1" if "u1" in u_key else "u_y"
    rf_label = "RF_1" if "rf1" in rf_key else "RF_2"

    sub = f"{n_elems:,} physical elements     {u_label} = {u_val:.4f} mm     {rf_label} = {rf_val:.4f} kN     d_max = {d_max:.4f}"
    fig = base_figure(f"{benchmark_title} | {title}", sub)

    status = summary.get("status", "CONVERGED")
    fig.text(0.70, 0.905, f"STATUS: {status}", fontsize=15, weight="bold", color="#126988", va="top")

    left = fig.add_axes([0.08, 0.11, 0.38, 0.73])
    right = fig.add_axes([0.53, 0.11, 0.38, 0.73])

    for ax in (left, right):
        ax.set_aspect("equal")
        ax.set_xlim(xlim)
        ax.set_ylim(ylim)
        ax.set_xlabel("x (mm)", fontsize=14)
        ax.set_ylabel("y (mm)", fontsize=14)
        ax.tick_params(labelsize=12)

    left.add_collection(LineCollection(segments, colors="#435568", linewidths=0.20))
    left.set_title("Physical Mesh", fontsize=18, weight="bold", pad=10)

    tri = Triangulation(xy[:, 0], xy[:, 1], np.array(triangles))
    contour = right.tripcolor(tri, d, shading="gouraud", cmap="turbo", vmin=0, vmax=1, rasterized=True)
    right.set_facecolor("white")
    right.set_title("Spatial Phase-Field Damage", fontsize=18, weight="bold", pad=10)

    bar = fig.colorbar(contour, ax=right, fraction=0.046, pad=0.03)
    bar.set_label("Phase-field damage d", fontsize=14)
    bar.ax.tick_params(labelsize=12)

    fig.savefig(path, dpi=100, facecolor=fig.get_facecolor())
    plt.close(fig)

def composite_mesh_damage_image(src_img_path, summary, cycle_idx, out_path, benchmark_title, u_key="terminal_uy_mm", rf_key="terminal_rf2_kn"):
    src_img = Image.open(src_img_path).convert("RGB")
    title = "Coarse (Cycle 0)" if cycle_idx == 0 else f"Adaptive Cycle {cycle_idx}"
    u_val = summary.get(u_key, summary.get("terminal_u2_mm", summary.get("terminal_u1_mm", 0.0)))
    rf_val = summary.get(rf_key, summary.get("terminal_rf2_kn", summary.get("terminal_rf1_kn", 0.0)))
    d_max = summary.get("max_damage", 0.0)
    n_elems = summary.get("mesh_elements", 0)

    u_label = "u_1" if "u1" in u_key else "u_y"
    rf_label = "RF_1" if "rf1" in rf_key else "RF_2"

    sub = f"{n_elems:,} physical elements     {u_label} = {u_val:.4f} mm     {rf_label} = {rf_val:.4f} kN     d_max = {d_max:.4f}"
    fig = base_figure(f"{benchmark_title} | {title}", sub)

    status = summary.get("status", "CONVERGED")
    fig.text(0.70, 0.905, f"STATUS: {status}", fontsize=15, weight="bold", color="#126988", va="top")

    ax = fig.add_axes([0.05, 0.06, 0.90, 0.81])
    ax.imshow(src_img)
    ax.axis("off")

    fig.savefig(out_path, dpi=100, facecolor=fig.get_facecolor())
    plt.close(fig)

if __name__ == "__main__":
    out_dir = pathlib.Path("docs/meetings/2026-12-02/extracted_data")
    videos_dir = pathlib.Path("docs/meetings/2026-12-02/videos")
    videos_dir.mkdir(parents=True, exist_ok=True)

    print("--- Rendering Case 1 Video ---")
    render_case1(out_dir, videos_dir)

    print("--- Rendering Case 2 Video ---")
    render_case2(out_dir, videos_dir)

    print("--- Rendering Case 5 Video ---")
    render_case5(out_dir, videos_dir)

    print("--- Rendering Mode-II Video ---")
    render_mode2(out_dir, videos_dir)

    print("--- Rendering L-Panel Video ---")
    render_lpanel(out_dir, videos_dir)

    print("--- Rendering Novel Narrow Band Video ---")
    render_novel_narrow_band(out_dir, videos_dir)

    print("ALL 6 VIDEOS GENERATED SUCCESSFULLY")
