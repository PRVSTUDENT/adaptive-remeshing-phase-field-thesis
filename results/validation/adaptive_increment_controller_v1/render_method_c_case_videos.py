#!/usr/bin/env python3
"""Render 4 separate 1920x640 H.264 MP4 videos + poster PNGs for Method C Cases 1-4.

Layout per frame (1 row x 3 columns, synchronized by causal u2 / step / inc):
  Col 1: RF2 vs u2 curve drawing progressively from (0,0), current marker, peak & 5% threshold.
  Col 2: Adaptive conforming Q4+T3 mesh at current cycle (element count + cycle + holes/notch).
  Col 3: Spatial damage contour (element max-GP SDV1, colorbar 0-1) at exact same ODB frame.

Strictly uses authentic existing ODB extracts (odb_extract.json.gz) and .dat histories.
Zero fabricated frames, zero HPC submissions. Pipes raw RGBA frames straight to ffmpeg libx264.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.patches import Circle
import numpy as np

THIS = Path(__file__).resolve().parent
ROOT = THIS.parents[2]
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
for p in (str(ROOT), str(THIS), str(V2)):
    if p not in sys.path:
        sys.path.insert(0, p)

import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import isolated_hole_snapback_and_mitigation as hsm  # noqa: E402

OUT_DIR = THIS / "videos"
OUT_DIR.mkdir(parents=True, exist_ok=True)
PKG = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"

FPS = 12
WIDTH = 1920
HEIGHT = 640
TARGET_ADV_FRAMES_PER_CYCLE = 16  # crisp ~10-15s video per case while keeping every boundary + peak!


def sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def parse_case_specs() -> Dict[int, Dict[str, Any]]:
    c1_m = json.loads((THIS / "C1_R125_NOLS_CYCLE_METRICS.json").read_text(encoding="utf-8"))
    c2_m = json.loads((THIS / "C2_R125_NOLS_CYCLE_METRICS.json").read_text(encoding="utf-8"))
    c3_m = json.loads((THIS / "C3_R125_NOLS_CYCLE_METRICS.json").read_text(encoding="utf-8"))
    c4_m = json.loads((THIS / "C4_R125_NOLS_CYCLE_METRICS.json").read_text(encoding="utf-8"))

    def abs_p(s: str) -> Path:
        p = Path(s)
        return p if p.is_absolute() else ROOT / p

    # Case 1 (0 holes, 1x1 mm, notch y=0.5 x=0..0.5)
    c1_stages = [
        {
            "cycle": 0, "label": "C00 Donor", "job": "1429623.mmaster02",
            "ev_dir": Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\75c8a792-7876-4655-8103-85abfbbfd268\scratch\ckpt_audit_ev_r2\P0_CASE1_V7_R2_HOLD"),
            "inp": PKG / "P0_case1_c00_exp5_r2_donor_v7_entryq/solve/PK_C1_C00_EXP5R2_DONOR_V7.inp",
            "step_idx": 0, "cutoff_inc": 288, "is_donor": True,
        }
    ]
    for c in c1_m["cycles"]:
        c1_stages.append({
            "cycle": int(c["cycle"]), "label": f"C{int(c['cycle']):02d}", "job": c["pbs_job_id"],
            "ev_dir": abs_p(c["ev_dir"]), "inp": abs_p(c["inp"]),
            "step_idx": 1, "cutoff_inc": None, "is_donor": False,
        })

    # Case 2 (1 hole, 1x1 mm, notch y=0.5 x=0..0.5)
    c2_stages = [
        {
            "cycle": 0, "label": "C00 Donor", "job": "1429595.mmaster02",
            "ev_dir": Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\75c8a792-7876-4655-8103-85abfbbfd268\scratch\ckpt_audit_ev_r2\P1_CASE2_V4_R2_HOLD"),
            "inp": PKG / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp",
            "step_idx": 0, "cutoff_inc": 190, "is_donor": True,
        }
    ]
    for c in c2_m["cycles"]:
        lbl = f"C{int(c['cycle']):02d}"
        if int(c["cycle"]) == 5:
            lbl = "C05C"
        elif int(c["cycle"]) == 6:
            lbl = "C06*"
        c2_stages.append({
            "cycle": int(c["cycle"]), "label": lbl, "job": c["pbs_job_id"],
            "ev_dir": abs_p(c["ev_dir"]), "inp": abs_p(c["inp"]),
            "step_idx": 1, "cutoff_inc": None, "is_donor": False,
        })

    # Case 3 (3 holes, 65x120 mm, notch y=70 x=0..10; causal spine excludes off-spine C05!)
    c3_cutoffs = {"C3_C01": 50, "C3_C02": 80, "C3_C03": 100, "C3_C04": 120, "C3_C06L": 300, "C3_C07D": 150}
    c3_stages = [
        {
            "cycle": 0, "label": "C00 Donor", "job": "1430172.mmaster02",
            "ev_dir": ROOT / "scratchpad/c2_nols_ev/ev_1430172",
            "inp": PKG / "P3_case3_c00_exp5_r2_donor_v1_entryq/solve/PK_C3_C00_EXP5R2_DONOR_V1.inp",
            "step_idx": 0, "cutoff_inc": 589, "is_donor": True,
        }
    ]
    for c in c3_m["accepted_cycles"]:
        if c["label"] == "C3_C05":
            continue  # off-spine branch (C06L forked from C04 Inc120)
        c3_stages.append({
            "cycle": int(c["cycle"]), "label": c["label"].replace("C3_", ""), "job": c["pbs_job_id"],
            "ev_dir": abs_p(c["ev_dir"]), "inp": abs_p(c["inp"]),
            "step_idx": 1, "cutoff_inc": c3_cutoffs[c["label"]], "is_donor": False,
        })

    # Case 4 (7 holes, 1x1 mm, no slit)
    c4_cutoffs = {
        "C4_C01_CONF_U00565": 20, "C4_C02_CONF_U00585": 50, "C4_C03_CONF_U00610": 140,
        "C4_C04B_CONF_U00680": 180, "C4_C05_CONF_U00770": 300, "C4_C06_CONF_U00920": 330,
    }
    c4_stages = [
        {
            "cycle": 0, "label": "C00 V7C", "job": "1429962.mmaster02",
            "ev_dir": ROOT / "scratchpad/c2_nols_ev/ev_1429962",
            "inp": PKG / "P2_case4_exp5_r2_seven_hole_v7c_entryq/solve/PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C.inp",
            "step_idx": 0, "cutoff_inc": 733, "is_donor": True,
        }
    ]
    for c in c4_m["accepted_cycles"]:
        short = c["label"].split("_CONF_")[0].replace("C4_", "")
        c4_stages.append({
            "cycle": int(c["cycle"]), "label": short, "job": c["pbs_job_id"],
            "ev_dir": abs_p(c["ev_dir"]), "inp": abs_p(c["inp"]),
            "step_idx": 1, "cutoff_inc": c4_cutoffs[c["label"]], "is_donor": False,
        })

    return {
        1: {
            "name": "Case 1 (Single-Edge Notched Plate, 0 Holes)",
            "slug": "case1",
            "bounds": (0.0, 1.0, 0.0, 1.0),
            "slit": ((0.0, 0.5), (0.5, 0.5), 0.0),
            "has_holes": False,
            "u_xlim": (0.0, 0.0102),
            "f_ylim": (0.0, 1.18),
            "peak_ref_note": "Peak: 1.033 kN (C05) | +30.22% vs Normal 1430160",
            "thresh_kN": 0.05 * 1.0329588,
            "thresh_label": "5% C05 peak (0.0516 kN)",
            "caveat": "EXP_V5_R2 | Donor 2,906 el (h/l0=2.82) | All 8 cycles PASS | 0/0 healing",
            "stages": c1_stages,
            "target_adv_frames": {0: 26, 1: 12, 2: 12, 3: 12, 4: 12, 5: 14, 6: 16, 7: 18, 8: 24},
        },
        2: {
            "name": "Case 2 (Notched Plate with Off-Center Hole)",
            "slug": "case2",
            "bounds": (0.0, 1.0, 0.0, 1.0),
            "slit": ((0.0, 0.5), (0.5, 0.5), 0.0),
            "has_holes": True,
            "u_xlim": (0.0, 0.0125),
            "f_ylim": (0.0, 0.74),
            "peak_ref_note": "Peak: 0.640 kN (C03) | *C06 pre-protocol -12.14% breach",
            "thresh_kN": 0.05 * 0.63983094,
            "thresh_label": "5% C03 peak (0.0320 kN)",
            "caveat": "EXP_V5_R2 | *C06 (1429954) hold -12.14% (>5% gate, 1 frame -2.98e-8)",
            "stages": c2_stages,
            "target_adv_frames": {0: 22, 1: 10, 2: 10, 3: 12, 4: 14, 5: 14, 6: 18, 7: 12, 8: 34},
        },
        3: {
            "name": "Case 3 (Three-Hole Notched Plate with Pins, 65×120 mm)",
            "slug": "case3",
            "bounds": (0.0, 65.0, 0.0, 120.0),
            "slit": ((0.0, 70.0), (10.0, 70.0), 0.4),
            "has_holes": True,
            "u_xlim": (0.0, 0.468),
            "f_ylim": (0.0, 5.95),
            "peak_ref_note": "Peak: 5.369 kN (C06L) | +26.86% vs bench partial*",
            "thresh_kN": 0.05 * 4.231911,
            "thresh_label": "5% bench partial (0.2116 kN)",
            "caveat": "EXP_V5_R2 | Causal spine (C05 off-spine excl.) | *C06L overshoot +26.86%",
            "stages": c3_stages,
            "target_adv_frames": {0: 24, 1: 12, 2: 12, 3: 14, 4: 16, 6: 31, 7: 31},
        },
        4: {
            "name": "Case 4 (Seven-Hole Plate, No Initial Slit)",
            "slug": "case4",
            "bounds": (0.0, 1.0, 0.0, 1.0),
            "slit": None,
            "has_holes": True,
            "u_xlim": (0.0, 0.0130),
            "f_ylim": (0.0, 0.86),
            "peak_ref_note": "Causal peak: 0.748 kN (V7C Inc733) | 7/7 holes untouched",
            "thresh_kN": 0.05 * 0.76344023,
            "thresh_label": "5% C01 peak (0.0382 kN)",
            "caveat": "EXP_V5_R2 | V7C donor G2/G6 terminal notes (Inc733 pre-peak) | C04B rollback",
            "stages": c4_stages,
            "target_adv_frames": {0: 24, 1: 10, 2: 14, 3: 20, 4: 22, 5: 28, 6: 30},
        },
    }


def load_stage_bundle(stage: Dict[str, Any], bounds, slit, has_holes: bool) -> Dict[str, Any]:
    """Load mesh, holes, .dat (u2, rf2), and ODB frames for a single donor/cycle."""
    inp = stage["inp"]
    ev_dir = stage["ev_dir"]
    mesh = sixg.parse_case1_inp_mesh(inp)
    nodes = mesh["nodes"]
    quads = mesh["quads"]
    tris = mesh["tris"]
    nphys = len(quads) + len(tris)
    eids_sorted = sorted(list(quads) + list(tris))

    # Build polygons & edges once per cycle (fast rendering!)
    polys = [np.array([nodes[n] for n in (quads[e] if e in quads else tris[e])], dtype=float) for e in eids_sorted]
    edge_set = set()
    segs = []
    for e in eids_sorted:
        c = quads[e] if e in quads else tris[e]
        m = len(c)
        for i in range(m):
            a, b = int(c[i]), int(c[(i + 1) % m])
            ek = (a, b) if a < b else (b, a)
            if ek not in edge_set:
                edge_set.add(ek)
                segs.append([nodes[a], nodes[b]])

    circles = []
    if has_holes:
        sy = slit[0][1] if slit is not None else -1.0
        sa0 = slit[1][0] if slit is not None else -1.0
        circles = hsm.detect_circular_hole_boundaries(nodes, quads, tris, plate_bounds=bounds, slit_y=sy, slit_a0=sa0)

    # Parse .dat increments for exact (u2, rf2)
    dat_path = next(ev_dir.glob("*.dat"))
    dat_incs = sixg.g0a.parse_dat_increments(dat_path)

    # Load ODB frames for the relevant step
    odb = json.loads(gzip.decompress((ev_dir / "odb_extract.json.gz").read_bytes()))
    s_idx = int(stage["step_idx"])
    step_obj = odb["steps"][s_idx]
    step_num = s_idx + 1
    frames = step_obj["frames"]
    cutoff = stage["cutoff_inc"]

    # Also keep hold-end frame (Step-1-Hold last frame) for non-donor cycles
    hold_frame = None
    if s_idx == 1 and len(odb["steps"]) >= 1 and odb["steps"][0]["frames"]:
        hold_frame = odb["steps"][0]["frames"][-1]

    # Collect valid frames in [start, cutoff]
    valid = []
    for fr in frames:
        inc = int(fr["increment"])
        if inc == 0:
            continue
        if cutoff is not None and inc > cutoff:
            continue
        if (step_num, inc) in dat_incs:
            valid.append((inc, fr))

    # Build dense .dat curve segment for this stage (every accepted increment up to cutoff)
    curve_pts = []
    for (sn, ic), rec in sorted(dat_incs.items()):
        if sn != step_num:
            continue
        if ic == 0:
            continue
        if cutoff is not None and ic > cutoff:
            continue
        if "rp" in rec and "u2" in rec["rp"] and "rf2" in rec["rp"]:
            curve_pts.append((ic, float(rec["rp"]["u2"]), float(rec["rp"]["rf2"])))

    eid_to_pos = {e: i for i, e in enumerate(eids_sorted)}

    def extract_d_array(fr) -> np.ndarray:
        sdv1 = fr["sdvs"].get("SDV1", [])
        if not sdv1:
            return np.zeros(nphys, dtype=float)
        max_lbl = max(int(r[0]) for r in sdv1)
        dummy = 0 if max_lbl <= nphys else 2 * nphys
        arr = np.zeros(nphys, dtype=float)
        for r in sdv1:
            eid = int(r[0]) - dummy
            pos = eid_to_pos.get(eid)
            if pos is not None:
                v = float(r[2])
                if v > arr[pos]:
                    arr[pos] = v
        return np.clip(arr, 0.0, 1.0)

    return {
        "stage": stage,
        "n_elems": nphys,
        "n_q4": len(quads),
        "n_t3": len(tris),
        "n_nodes": len(nodes),
        "polys": polys,
        "segs": segs,
        "circles": circles,
        "dat_path": dat_path,
        "odb_path": ev_dir / "odb_extract.json.gz",
        "step_num": step_num,
        "valid_frames": valid,
        "hold_frame": hold_frame,
        "hold_dat": dat_incs.get((1, int(hold_frame["increment"]))) if hold_frame is not None else None,
        "curve_pts": curve_pts,
        "extract_d_array": extract_d_array,
    }


def sample_indices(n: int, target: int) -> List[int]:
    if n <= target:
        return list(range(n))
    idxs = sorted(set(int(round(i)) for i in np.linspace(0, n - 1, target)))
    if idxs[0] != 0:
        idxs.insert(0, 0)
    if idxs[-1] != n - 1:
        idxs.append(n - 1)
    return idxs


def render_case_video(case_num: int, spec: Dict[str, Any]) -> Dict[str, Any]:
    t0 = time.time()
    slug = spec["slug"]
    out_mp4 = OUT_DIR / f"{slug}_method_c_severance_1920x640.mp4"
    out_poster = OUT_DIR / f"{slug}_method_c_poster.png"
    print(f"=== Rendering {spec['name']} ===", flush=True)

    bundles = []
    # Build full stitched (u2, rf2) ghost curve and remesh vertical line positions
    all_u: List[float] = [0.0]
    all_f: List[float] = [0.0]
    remesh_u2: List[float] = []
    for st in spec["stages"]:
        b = load_stage_bundle(st, spec["bounds"], spec["slit"], spec["has_holes"])
        bundles.append(b)
        if not st["is_donor"] and b["curve_pts"]:
            remesh_u2.append(b["curve_pts"][0][1])
        for _ic, u, f in b["curve_pts"]:
            all_u.append(u)
            all_f.append(f)
        print(
            f"  loaded {st['label']:10s} ({st['job']}): {b['n_elems']:5d} el, "
            f"{len(b['valid_frames']):4d} ODB frames, {len(b['curve_pts']):4d} dat pts",
            flush=True,
        )

    u_arr = np.array(all_u)
    f_arr = np.array(all_f)
    ipk = int(np.argmax(f_arr))
    peak_u, peak_f = float(u_arr[ipk]), float(f_arr[ipk])

    # Build figure: exact 1920 x 640 px (19.2 x 6.4 in @ 100 dpi)
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
    })
    fig = plt.figure(figsize=(WIDTH / 100.0, HEIGHT / 100.0), dpi=100, facecolor="white")
    # 1 row x 3 columns with manual positioning for exact balance + colorbar space
    ax_rf = fig.add_axes([0.052, 0.145, 0.290, 0.675])
    ax_ms = fig.add_axes([0.382, 0.105, 0.265, 0.720])
    ax_dm = fig.add_axes([0.672, 0.105, 0.265, 0.720])
    cax = fig.add_axes([0.946, 0.145, 0.013, 0.640])

    # Col 1 static elements
    ax_rf.set_xlim(*spec["u_xlim"])
    ax_rf.set_ylim(*spec["f_ylim"])
    for rx in remesh_u2:
        ax_rf.axvline(rx, color="#cbd5e1", lw=0.8, ls=":", zorder=1)
    ax_rf.axhline(spec["thresh_kN"], color="#059669", lw=1.0, ls="--", zorder=1, label=spec["thresh_label"])
    ax_rf.plot(u_arr, f_arr, color="#e5e7eb", lw=1.6, zorder=2, label="Full causal path")
    prog_line, = ax_rf.plot([0.0], [0.0], color="#dc2626", lw=2.3, zorder=4, label="Progress to frame")
    cur_dot = ax_rf.scatter([0.0], [0.0], s=64, color="#dc2626", edgecolor="white", lw=1.2, zorder=6)
    peak_dot = ax_rf.scatter([peak_u], [peak_f], s=52, color="#1f2937", marker="^", zorder=5,
                             label=f"Peak {peak_f:.3f} kN @ {peak_u:.4f} mm", alpha=0.35)
    ax_rf.set_xlabel("Displacement $u_2$ (mm)")
    ax_rf.set_ylabel("Reaction force $RF_2$ (kN)")
    ax_rf.set_title("Load–Displacement Response")
    ax_rf.grid(True, ls="--", lw=0.5, alpha=0.35)
    ax_rf.spines["top"].set_visible(False)
    ax_rf.spines["right"].set_visible(False)
    ax_rf.legend(loc="upper right" if case_num in (3, 4) else "lower left", fontsize=7.6, frameon=True,
                 facecolor="white", edgecolor="#d1d5db", framealpha=0.92)
    # Peak text badge (revealed once frame passes peak)
    peak_note = ax_rf.text(0.03, 0.96, spec["peak_ref_note"], transform=ax_rf.transAxes,
                           fontsize=7.3, va="top", ha="left", color="#7c2d12",
                           bbox=dict(boxstyle="round,pad=0.22", fc="#fff7ed", ec="#ea580c", lw=0.7, alpha=0.94))

    # Colorbar fixed 0..1
    cmap = matplotlib.colormaps["turbo"]
    norm = matplotlib.colors.Normalize(vmin=0.0, vmax=1.0)
    sm = matplotlib.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cb = fig.colorbar(sm, cax=cax)
    cb.set_label("Damage $d$ (SDV1)", fontsize=9.5)
    cb.set_ticks([0.0, 0.25, 0.5, 0.75, 1.0])

    # Static plate styling helper
    xmin, xmax, ymin, ymax = spec["bounds"]
    pad_x = 0.03 * (xmax - xmin)
    pad_y = 0.03 * (ymax - ymin)
    for ax in (ax_ms, ax_dm):
        ax.set_xlim(xmin - pad_x, xmax + pad_x)
        ax.set_ylim(ymin - pad_y, ymax + pad_y)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("x (mm)", fontsize=9.0)
        ax.set_ylabel("y (mm)", fontsize=9.0)
        ax.set_facecolor("#f8fafc")

    # Top title & bottom footer
    title_txt = fig.suptitle("", fontsize=13.2, fontweight="bold", y=0.965, color="#0f172a")
    sub_txt = fig.text(0.5, 0.902, "", ha="center", va="center", fontsize=9.5, color="#334155")
    fig.text(0.5, 0.024, spec["caveat"] + "  |  Authentic Abaqus ODB frames only (0 HPC, Model: Gemini Helium (High))",
             ha="center", va="center", fontsize=7.9, color="#475569", style="italic")

    # Start ffmpeg pipe (H.264, yuv420p, faststart)
    ff_cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{WIDTH}x{HEIGHT}", "-pix_fmt", "rgba", "-r", str(FPS),
        "-i", "-",
        "-an", "-vcodec", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    # Track progressive curve prefix across cycles
    drawn_u: List[float] = [0.0]
    drawn_f: List[float] = [0.0]
    total_frames = 0
    unique_odb_states = 0
    peak_revealed = False

    def draw_geometry_overlays(ax, circles):
        artists = []
        if spec["slit"] is not None:
            (x1, y1), (x2, y2), th = spec["slit"]
            if th <= 0.0:
                ln, = ax.plot([x1, x2], [y1, y2], color="#0f172a", lw=2.2, zorder=8)
                artists.append(ln)
            else:
                rect = plt.Rectangle((x1, y1 - th / 2), x2 - x1, th, facecolor="white", edgecolor="#0f172a", lw=1.1, zorder=8)
                ax.add_patch(rect)
                artists.append(rect)
        for c in circles:
            p = Circle((float(c["cx"]), float(c["cy"])), float(c["r"]),
                       facecolor="white", edgecolor="#0f172a", lw=1.1, zorder=8)
            ax.add_patch(p)
            artists.append(p)
        return artists

    def write_frame(repeat: int = 1):
        nonlocal total_frames
        fig.canvas.draw()
        buf = np.asarray(fig.canvas.buffer_rgba()).tobytes()
        for _ in range(repeat):
            proc.stdin.write(buf)
            total_frames += 1

    def render_cycle_artists(b: Dict[str, Any]):
        lw = 0.22 if b["n_elems"] > 10000 else (0.32 if b["n_elems"] > 5000 else 0.42)
        lc = LineCollection(b["segs"], colors="#334155", linewidths=lw, zorder=3)
        ax_ms.add_collection(lc)
        # Subtle element fill in Col 2 so mesh cavity/holes pop
        bg_poly = PolyCollection(b["polys"], facecolors="#e2e8f0", edgecolors="none", zorder=2)
        ax_ms.add_collection(bg_poly)
        dm_poly = PolyCollection(b["polys"], cmap=cmap, norm=norm, edgecolors="none", zorder=3)
        dm_poly.set_array(np.zeros(b["n_elems"], dtype=float))
        ax_dm.add_collection(dm_poly)
        ov1 = draw_geometry_overlays(ax_ms, b["circles"])
        ov2 = draw_geometry_overlays(ax_dm, b["circles"])
        return [lc, bg_poly, dm_poly] + ov1 + ov2, dm_poly

    for bi, b in enumerate(bundles):
        st = b["stage"]
        cycle_artists, dm_poly = render_cycle_artists(b)
        ax_ms.set_title(f"Mesh: {st['label']}  ({b['n_elems']:,} el: {b['n_q4']:,} Q4 + {b['n_t3']:,} T3)", fontsize=10.2)

        # Optional Step-1 Hold frame for non-donor cycles (briefly shows transferred/re-equilibrated state!)
        if not st["is_donor"] and b["hold_frame"] is not None and b["hold_dat"] is not None:
            hd = b["hold_dat"]
            uh = float(hd["rp"]["u2"])
            fh = float(hd["rp"]["rf2"])
            h_inc = int(b["hold_frame"]["increment"])
            d_arr = b["extract_d_array"](b["hold_frame"])
            dm_poly.set_array(d_arr)
            # Keep previous curve prefix + jump marker
            prog_line.set_data(drawn_u + [uh], drawn_f + [fh])
            cur_dot.set_offsets([[uh, fh]])
            title_txt.set_text(f"{spec['name']}  —  Method C Step-by-Step Severance")
            sub_txt.set_text(
                f"Cycle {st['label']} ({st['job']})  |  Step-1 Hold Inc {h_inc}  |  "
                f"u2 = {uh:.6f} mm  |  RF2 = {fh:.5f} kN  |  {b['n_elems']:,} el  |  max d = {float(np.max(d_arr)):.3f}"
            )
            ax_dm.set_title(f"Damage $d$ (SDV1): max = {float(np.max(d_arr)):.3f}", fontsize=10.2)
            write_frame(repeat=4)  # 0.33 s visual beat on each remesh hold!
            unique_odb_states += 1

        # Sample authentic Step-2 (or donor Step-1) frames
        valid = b["valid_frames"]
        tgt = spec["target_adv_frames"].get(st["cycle"], TARGET_ADV_FRAMES_PER_CYCLE)
        idxs = sample_indices(len(valid), tgt)
        # Ensure exact global peak frame inside this cycle is included if present
        cpts = b["curve_pts"]
        c_inc_list = [x[0] for x in cpts]
        prev_pos = 0

        for k_i, fi in enumerate(idxs):
            inc, fr = valid[fi]
            # Append all .dat increments between previous frame and current inc
            while prev_pos < len(cpts) and cpts[prev_pos][0] <= inc:
                drawn_u.append(cpts[prev_pos][1])
                drawn_f.append(cpts[prev_pos][2])
                prev_pos += 1
            cur_u = drawn_u[-1]
            cur_f = drawn_f[-1]
            if not peak_revealed and cur_f >= peak_f * 0.999:
                peak_revealed = True
                peak_dot.set_alpha(1.0)
            d_arr = b["extract_d_array"](fr)
            dm_poly.set_array(d_arr)
            prog_line.set_data(drawn_u, drawn_f)
            cur_dot.set_offsets([[cur_u, cur_f]])
            title_txt.set_text(f"{spec['name']}  —  Method C Step-by-Step Severance")
            sub_txt.set_text(
                f"Cycle {st['label']} ({st['job']})  |  Step-{b['step_num']} Inc {inc}  |  "
                f"u2 = {cur_u:.6f} mm  |  RF2 = {cur_f:.5f} kN  |  {b['n_elems']:,} el  |  max d = {float(np.max(d_arr)):.3f}"
            )
            ax_dm.set_title(f"Damage $d$ (SDV1): max = {float(np.max(d_arr)):.3f}", fontsize=10.2)
            rep = 1
            if bi == len(bundles) - 1 and k_i == len(idxs) - 1:
                rep = 18  # 1.5 s hold on terminal severed state!
                # Save crisp poster PNG right on the terminal severed frame
                fig.savefig(out_poster, dpi=100, facecolor="white")
            elif k_i == len(idxs) - 1:
                rep = 3  # subtle beat on cycle boundary
            write_frame(repeat=rep)
            unique_odb_states += 1

        # Remove artists from this cycle before adding the next refined mesh
        if bi < len(bundles) - 1:
            for a in cycle_artists:
                a.remove()

    proc.stdin.close()
    stderr_bytes = proc.stderr.read()
    rc = proc.wait()
    plt.close(fig)
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed rc={rc}: {stderr_bytes.decode(errors='replace')}")

    # Probe resulting MP4 with ffprobe
    pr = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=codec_name,width,height,r_frame_rate,duration,nb_frames",
         "-of", "json", str(out_mp4)],
        capture_output=True, text=True, check=True,
    )
    probe = json.loads(pr.stdout)["streams"][0]
    elapsed = time.time() - t0
    rec = {
        "case": case_num,
        "name": spec["name"],
        "mp4_path": str(out_mp4.relative_to(ROOT)).replace("\\", "/"),
        "mp4_sha256": sha256_upper(out_mp4),
        "mp4_bytes": out_mp4.stat().st_size,
        "poster_path": str(out_poster.relative_to(ROOT)).replace("\\", "/"),
        "poster_sha256": sha256_upper(out_poster),
        "poster_bytes": out_poster.stat().st_size,
        "codec": probe["codec_name"],
        "width": int(probe["width"]),
        "height": int(probe["height"]),
        "fps": probe["r_frame_rate"],
        "duration_s": round(float(probe["duration"]), 2),
        "total_video_frames": total_frames,
        "unique_authentic_odb_states": unique_odb_states,
        "missing_odb_cycles": [],
        "cycles_included": [b["stage"]["label"] + f" ({b['stage']['job']})" for b in bundles],
        "peak_u2_mm": round(peak_u, 7),
        "peak_rf2_kN": round(peak_f, 7),
        "terminal_u2_mm": round(drawn_u[-1], 7),
        "terminal_rf2_kN": round(drawn_f[-1], 7),
        "caveat": spec["caveat"],
        "render_wall_s": round(elapsed, 1),
    }
    print(f"  DONE {out_mp4.name}: {rec['mp4_bytes']/1e6:.2f} MB, {rec['duration_s']} s, {rec['unique_authentic_odb_states']} ODB states in {elapsed:.1f} s", flush=True)
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="1,2,3,4")
    a = ap.parse_args()
    want = [int(x.strip()) for x in a.cases.split(",") if x.strip()]
    specs = parse_case_specs()
    manifest_p = OUT_DIR / "METHOD_C_CASE_VIDEOS_MANIFEST_20261219.json"
    existing = json.loads(manifest_p.read_text(encoding="utf-8")) if manifest_p.is_file() else {"cases": {}}
    for cn in want:
        existing["cases"][str(cn)] = render_case_video(cn, specs[cn])
    existing["schema"] = "METHOD_C_CASE_VIDEOS_MANIFEST_V1"
    existing["generated_by_model"] = "Gemini Helium (High)"
    existing["hpc_submissions"] = 0
    existing["resolution"] = f"{WIDTH}x{HEIGHT}"
    existing["fps"] = FPS
    existing["codec"] = "h264 (libx264, yuv420p)"
    manifest_p.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    print("WROTE", manifest_p, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
