# -*- coding: utf-8 -*-
"""
Build & Populate Expanded 4-Benchmark Supervisor Release Package:
  release/Adaptive_Remeshing_PFF/

Implements UPDATED_USER_DIRECTIVE_SUPERVISOR_SOFTWARE_PACKAGE:
  - Case_1 (Internal Case_1): Mode-I Edge-Cracked Plate
  - Case_2 (Internal Case_2): Mode-I Edge-Notched Plate with Off-Axis Hole
  - Case_3 (Internal Case_3): Mode-I Notched Plate with Three Holes
      * historical_successful/ (1425070 narrow-band 54-cycle + 1425369/1425778 expanded-band 60-cycle)
      * improved_incremental/  (Frozen Pkg 304 DF936C9F + R6 INCR_U 244B5A2C + live 1426917)
      * conventional/          (1425066 / 1425269)
  - Case_4_Seven_Holes (Internal Repository ID: Case_5):
      * Pandey & Kumar (2025) Sec. 4.6 Plate with Seven Holes (1.0 x 1.0 mm, 7 circular voids)
  - Automated 7-module visualization/ pipeline (tested offline without Abaqus)
  - Functional run_benchmark.py (no placeholder success)
  - RELEASE_MANIFEST.json with exact SHA-256 provenance and explicit missing-artifact checklist.

Zero PBS submissions are executed here. Zero emailing or external sharing.
"""
from __future__ import division, print_function

import hashlib
import json
import os
import shutil
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REL_ROOT = os.path.join(REPO_ROOT, "release", "Adaptive_Remeshing_PFF")

SUBDIRS_14 = [
    "geometry", "input_files", "initial_mesh", "adaptive_meshes",
    "phase_field_damage", "mesh_damage_overlays", "remesh_before_after",
    "crack_path", "load_displacement", "energy_balance",
    "computational_cost", "animations", "raw_data", "validation",
]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for ch in iter(lambda: fh.read(65536), b""):
            h.update(ch)
    return h.hexdigest().upper()


def safe_copy(src_rel, dst_rel, manifest_entries, missing_list, role):
    src = os.path.join(REPO_ROOT, src_rel)
    dst = os.path.join(REL_ROOT, dst_rel)
    if not os.path.isfile(src):
        missing_list.append({"target": dst_rel, "source": src_rel, "role": role, "reason": "Source artifact not present in local repository"})
        return None
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    h = sha256_file(dst)
    manifest_entries.append({
        "release_path": dst_rel.replace("\\", "/"),
        "source_repo_path": src_rel.replace("\\", "/"),
        "role": role,
        "bytes": os.path.getsize(dst),
        "sha256": h,
    })
    return h


def write_text(rel_path, content, manifest_entries, role):
    dst = os.path.join(REL_ROOT, rel_path)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)
    h = sha256_file(dst)
    manifest_entries.append({
        "release_path": rel_path.replace("\\", "/"),
        "source_repo_path": "generated_by_build_supervisor_release_4cases.py",
        "role": role,
        "bytes": os.path.getsize(dst),
        "sha256": h,
    })
    return h


def build_configs(manifest_entries):
    configs = {
        "config/case1_mode1.json": {
            "release_id": "Case_1",
            "internal_repo_id": "Case_1",
            "title": "Mode-I Single-Edge-Notched Plate (Pandey & Kumar 2025 Sec. 4.1)",
            "geometry_mm": {"width": 1.0, "height": 1.0, "thickness": 1.0, "notch_length": 0.5, "notch_y": 0.5, "holes": []},
            "material": {"E_kN_mm2": 210.0, "nu": 0.30, "Gc_kN_mm": 0.0027, "l0_mm": 0.0075, "k_res": 1.0e-7, "plane_strain": True},
            "implementations": {
                "historical": {"uel": "uel/f42_mixed_uel_historical.for", "orchestrator": "benchmarks/Case_1/case1_single_job_orchestrator.py", "initial_inp": "benchmarks/Case_1/PK_METHOD_C_CASE1_COARSE_JOB1.inp"},
                "conventional": {"uel": "uel/f42_mixed_uel_historical.for", "inp": "models/computational_cost_analysis/case1/normal/PK_COST_CASE1_NORMAL.inp"},
            },
            "reference_results_dir": "reference_results/Case_1",
        },
        "config/case2_off_axis_hole.json": {
            "release_id": "Case_2",
            "internal_repo_id": "Case_2",
            "title": "Mode-I Edge-Notched Plate with Off-Axis Hole (Case 2)",
            "geometry_mm": {"width": 1.0, "height": 1.0, "thickness": 1.0, "notch_length": 0.5, "notch_y": 0.5, "holes": [{"name": "h1", "x": 0.75, "y": 0.50, "r": 0.10}]},
            "material": {"E_kN_mm2": 210.0, "nu": 0.30, "Gc_kN_mm": 0.0027, "l0_mm": 0.0075, "k_res": 1.0e-7, "plane_strain": True},
            "implementations": {
                "historical": {"uel": "uel/f42_mixed_uel_historical.for", "orchestrator": "benchmarks/Case_2/case2_single_job_orchestrator.py", "initial_inp": "benchmarks/Case_2/PK_METHOD_C_CASE2_COARSE_JOB1.inp"},
                "conventional": {"uel": "uel/f42_mixed_uel_historical.for", "inp": "models/computational_cost_analysis/case2/normal/PK_COST_CASE2_NORMAL.inp"},
            },
            "reference_results_dir": "reference_results/Case_2",
        },
        "config/case3_notch_holes.json": {
            "release_id": "Case_3",
            "internal_repo_id": "Case_3",
            "title": "Mode-I Notched Plate with Three Holes (Pandey & Kumar 2025 Sec. 4.3)",
            "geometry_mm": {"width": 65.0, "height": 120.0, "thickness": 1.0, "notch_length": 10.0, "notch_y": 70.0, "holes": [{"name": "upper_pin", "x": 20.0, "y": 100.0, "r": 5.0}, {"name": "center_hole", "x": 37.0, "y": 51.0, "r": 10.0}, {"name": "lower_pin", "x": 20.0, "y": 20.0, "r": 5.0}]},
            "material": {"E_kN_mm2": 210.0, "nu": 0.30, "Gc_kN_mm": 0.00228, "l0_mm": 0.285, "k_res": 1.0e-7, "plane_strain": True},
            "implementations": {
                "historical": {
                    "status": "HISTORICAL_FULL_FRACTURE_COMPLETED_WITH_DOCUMENTED_LIMITATIONS",
                    "uel": "uel/f42_mixed_uel_historical.for",
                    "orchestrator": "benchmarks/Case_3/historical_successful/case3_single_job_orchestrator.py",
                    "campaigns": ["1425070 (narrow-band 54 cycles)", "1425369/1425778 (expanded-band 60 cycles)"],
                },
                "improved": {
                    "status": "CONSTRAINED_PDAS_AND_VERIFIED_INCR_U_CONTROL_A_ACTIVE_DEVELOPMENT",
                    "uel_virgin": "uel/f42_mixed_uel_v3_r2_constrained.for",
                    "uel_incr_u": "uel/f42_mixed_uel_v3_r2_incr_u.for",
                    "evidence_jobs": ["N1 imfd026", "1426917.mmaster02 Control-A (+8.50e-14% Hold)", "1426933.mmaster02 N0_RES DC PASS"],
                },
                "conventional": {"uel": "uel/f42_mixed_uel_historical.for", "reference_jobs": ["1425066", "1425269"]},
            },
            "reference_results_dir": "reference_results/Case_3",
        },
        "config/case4_seven_holes.json": {
            "release_id": "Case_4",
            "release_directory_name": "Case_4_Seven_Holes",
            "internal_repo_id": "Case_5",
            "internal_repo_provenance_note": "Verified from models/computational_cost_analysis/case5/method_c/generate_case5_adaptive_corridor_mesh.py: internal Case_5 is Pandey & Kumar (2025) Plate with Seven Holes (1.0 x 1.0 mm, 7 circular voids, r=0.05 mm). Strictly distinct from 5-hole pilot 207_f1714_five_hole_benchmark.",
            "title": "Plate with Seven Holes under Uniaxial Tension (Case 4; Internal Repo ID: Case 5)",
            "geometry_mm": {"width": 1.0, "height": 1.0, "thickness": 1.0, "hole_count": 7, "hole_radius_mm": 0.05},
            "material": {"E_kN_mm2": 210.0, "nu": 0.30, "Gc_kN_mm": 0.0027, "l0_mm": 0.0075, "k_res": 1.0e-7, "plane_strain": True},
            "implementations": {
                "historical": {"uel": "uel/f42_mixed_uel_historical.for", "orchestrator": "benchmarks/Case_4_Seven_Holes/case5_single_job_orchestrator.py", "mesh_generator": "benchmarks/Case_4_Seven_Holes/generate_case5_adaptive_corridor_mesh.py"},
                "conventional": {"uel": "uel/f42_mixed_uel_historical.for", "reference_jobs": ["1424423", "1425705 (PK_NORM_C5_RIKS, 155,054 elems, 430 incs)"]},
            },
            "reference_results_dir": "reference_results/Case_4_Seven_Holes",
        },
    }
    for rel_p, obj in configs.items():
        write_text(rel_p, json.dumps(obj, indent=2) + "\n", manifest_entries, "benchmark_config")


def build_visualization_suite(manifest_entries):
    extract_py = r'''#!/usr/bin/env python3
"""extract_results.py: Portable extraction of authentic solver CSV/JSON/NPZ outputs into normalized datasets."""
import csv
import json
import os
import numpy as np


def load_case_reference_bundle(case_dir):
    """Load authentic load-displacement, cost, energy, and field datasets from a benchmark reference directory."""
    out = {"case_dir": case_dir, "cost": None, "curves": {}, "energy": None, "fields_npz": None, "missing": []}
    for fn in os.listdir(os.path.join(case_dir, "computational_cost")) if os.path.isdir(os.path.join(case_dir, "computational_cost")) else []:
        if fn.endswith(".json"):
            with open(os.path.join(case_dir, "computational_cost", fn), "r", encoding="utf-8") as fh:
                out["cost"] = json.load(fh)
            break
    raw_dir = os.path.join(case_dir, "raw_data")
    if os.path.isdir(raw_dir):
        for fn in sorted(os.listdir(raw_dir)):
            fp = os.path.join(raw_dir, fn)
            if fn.endswith(".json"):
                with open(fp, "r", encoding="utf-8") as fh:
                    out["curves"][fn] = json.load(fh)
            elif fn.endswith(".npz"):
                out["fields_npz"] = fp
    eng_dir = os.path.join(case_dir, "energy_balance")
    if os.path.isdir(eng_dir):
        for fn in sorted(os.listdir(eng_dir)):
            if fn.endswith(".csv"):
                rows = []
                with open(os.path.join(eng_dir, fn), "r", encoding="utf-8") as fh:
                    for r in csv.DictReader(fh):
                        rows.append({k.strip(): v.strip() for k, v in r.items() if k})
                out["energy"] = {"file": fn, "rows": rows}
                break
    if out["energy"] is None:
        out["missing"].append("energy_balance CSV not present in packaged reference_results")
    return out
'''

    mesh_img_py = r'''#!/usr/bin/env python3
"""generate_mesh_images.py: Generate mesh & element-count / h/l0 visualizations respecting Q4/T3 connectivity."""
import math
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection


def parse_inp_mesh(inp_path):
    nodes, quads, tris = {}, {}, {}
    mode = None
    with open(inp_path, "r", encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            s = ln.strip()
            if not s or s.startswith("**"):
                continue
            su = s.upper()
            if su.startswith("*"):
                mode = None
                if su.startswith("*NODE") and not any(su.startswith(k) for k in ("*NODE OUTPUT", "*NODE PRINT", "*NODE FILE")):
                    mode = "NODE"
                elif su.startswith("*ELEMENT") and any(t in su for t in ("TYPE=U11", "TYPE=U1,", "TYPE=CPE4")):
                    if "UMATELEM" not in su and "OVERLAY" not in su:
                        mode = "Q4"
                elif su.startswith("*ELEMENT") and any(t in su for t in ("TYPE=U13", "TYPE=U3,", "TYPE=CPE3")):
                    if "UMATELEM" not in su and "OVERLAY" not in su:
                        mode = "T3"
                continue
            parts = [p.strip() for p in s.split(",") if p.strip()]
            if mode == "NODE" and len(parts) >= 3:
                nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
            elif mode == "Q4" and len(parts) >= 5:
                quads[int(parts[0])] = tuple(int(p) for p in parts[1:5])
            elif mode == "T3" and len(parts) >= 4:
                tris[int(parts[0])] = tuple(int(p) for p in parts[1:4])
    return nodes, quads, tris


def plot_mesh_h_over_l0(inp_path, l0_mm, out_png, title, dpi=200, zoom=None):
    nodes, quads, tris = parse_inp_mesh(inp_path)
    if not nodes or (not quads and not tris):
        raise ValueError(f"Malformed or empty mesh in {inp_path}")
    polys, vals = [], []
    for dct in (quads, tris):
        for conn in dct.values():
            if any(n not in nodes for n in conn):
                continue
            pts = [nodes[n] for n in conn]
            h = max(math.hypot(pts[(i + 1) % len(pts)][0] - pts[i][0], pts[(i + 1) % len(pts)][1] - pts[i][1]) for i in range(len(pts)))
            polys.append(pts)
            vals.append(h / float(l0_mm))
    vals = np.asarray(vals, dtype=np.float64)
    fig, ax = plt.subplots(figsize=(6.8, 5.8), dpi=dpi)
    pc = PolyCollection(polys, array=np.clip(vals, 0.0, 4.0), cmap="viridis_r", edgecolors=(0.2, 0.2, 0.2, 0.28), linewidths=0.22)
    pc.set_clim(0.0, 4.0)
    ax.add_collection(pc)
    xs = [p[0] for poly in polys for p in poly]
    ys = [p[1] for poly in polys for p in poly]
    ax.set_xlim(*(zoom[0] if zoom else (min(xs), max(xs))))
    ax.set_ylim(*(zoom[1] if zoom else (min(ys), max(ys))))
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(f"{title}\n{len(quads)} Q4 + {len(tris)} T3 ({len(polys)} elems, min h/l0={vals.min():.3f})")
    cb = plt.colorbar(pc, ax=ax, fraction=0.046, pad=0.03)
    cb.set_label("Element size h / l0 (color clipped at 4.0)")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png
'''

    damage_py = r'''#!/usr/bin/env python3
"""generate_damage_contours.py: Generate element-averaged spatial phase-field damage contours d(x,y) in [0,1]."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from generate_mesh_images import parse_inp_mesh


def plot_damage_from_npz(inp_path, npz_path, field_key, out_png, title, dpi=200, mesh_overlay=True, zoom=None):
    nodes, quads, tris = parse_inp_mesh(inp_path)
    z = np.load(npz_path)
    p_nids = [int(n) for n in z["phase_nids"]]
    d_map = {n: float(v) for n, v in zip(p_nids, z[field_key])}
    polys, vals = [], []
    for dct in (quads, tris):
        for conn in dct.values():
            if all(n in d_map and n in nodes for n in conn):
                polys.append([nodes[n] for n in conn])
                vals.append(float(np.mean([d_map[n] for n in conn])))
    vals = np.asarray(vals, dtype=np.float64)
    fig, ax = plt.subplots(figsize=(6.8, 5.8), dpi=dpi)
    ec = (0.3, 0.3, 0.3, 0.16) if mesh_overlay else "none"
    pc = PolyCollection(polys, array=np.clip(vals, 0.0, 1.0), cmap="inferno", edgecolors=ec, linewidths=0.18)
    pc.set_clim(0.0, 1.0)
    ax.add_collection(pc)
    xs = [p[0] for poly in polys for p in poly]
    ys = [p[1] for poly in polys for p in poly]
    ax.set_xlim(*(zoom[0] if zoom else (min(xs), max(xs))))
    ax.set_ylim(*(zoom[1] if zoom else (min(ys), max(ys))))
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(f"{title}\nElement-averaged d(x,y) [raw range: {vals.min():.2e}..{vals.max():.4f}]")
    cb = plt.colorbar(pc, ax=ax, fraction=0.046, pad=0.03)
    cb.set_label("Phase-Field Damage d (0=intact, 1=broken)")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png
'''

    comp_py = r'''#!/usr/bin/env python3
"""generate_comparison_plots.py: Conventional vs Adaptive load-displacement and computational cost charts."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_cost_bar(cost_json, out_png, title, dpi=200):
    m = cost_json.get("metrics", {})
    wt = m.get("wall_time_s", {})
    el = m.get("elements", {})
    labels, vals = [], []
    for k, v in wt.items():
        if isinstance(v, (int, float)) and "speedup" not in k and "pct" not in k and "failed" not in k:
            labels.append(k.replace("_", " "))
            vals.append(float(v))
    if not vals:
        return None
    fig, ax = plt.subplots(figsize=(7.5, 4.4), dpi=dpi)
    bars = ax.bar(range(len(vals)), vals, color=["#1f4e79", "#d95f02", "#1b9e77", "#7570b3"][:len(vals)])
    ax.set_xticks(range(len(vals)))
    ax.set_xticklabels(labels, rotation=15, ha="right", fontsize=8.5)
    ax.set_ylabel("Walltime (s)")
    ax.set_title(title)
    ax.grid(True, axis="y", alpha=0.3)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2.0, v * 1.01, f"{v:.1f}s", ha="center", va="bottom", fontsize=8.5)
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png
'''

    energy_py = r'''#!/usr/bin/env python3
"""generate_energy_balance.py: Chronological energy decomposition (E_el, E_frac, E_tot, W_ext, signed/abs gap)."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_energy_csv(energy_rows, out_png, title, dpi=200, normalize=False):
    if not energy_rows:
        return None
    keys = set(energy_rows[0].keys())
    idx = np.arange(1, len(energy_rows) + 1)
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=dpi)
    if {"e_elas_kNmm", "e_frac_kNmm", "e_total_kNmm"}.issubset(keys) or {"E_elastic_kNmm", "E_fracture_kNmm", "E_total_kNmm"}.issubset(keys):
        ek = "e_elas_kNmm" if "e_elas_kNmm" in keys else "E_elastic_kNmm"
        fk = "e_frac_kNmm" if "e_frac_kNmm" in keys else "E_fracture_kNmm"
        tk = "e_total_kNmm" if "e_total_kNmm" in keys else "E_total_kNmm"
        ee = np.array([float(r[ek]) for r in energy_rows])
        ef = np.array([float(r[fk]) for r in energy_rows])
        et = np.array([float(r[tk]) for r in energy_rows])
        scale = float(np.max(et)) if (normalize and np.max(et) > 0) else 1.0
        axes[0].plot(idx, et / scale, color="#1f4e79", lw=2.0, label="E_total")
        axes[0].plot(idx, ee / scale, color="#3182bd", lw=1.6, label="E_elastic")
        axes[0].plot(idx, ef / scale, color="#d95f02", lw=1.6, label="E_fracture")
        if "w_ext_cum_kNmm" in keys:
            wc = np.array([float(r["w_ext_cum_kNmm"]) for r in energy_rows])
            axes[0].plot(idx, wc / scale, color="#222222", ls="--", lw=1.6, label="W_ext (signed)")
            gap = wc - et
            axes[1].plot(idx, gap, color="#e7298a", lw=1.7, label="Signed gap W_ext - E_tot")
            axes[1].set_ylabel("Signed Energy Residual (kNmm)")
        else:
            axes[1].plot(idx, ef, color="#d95f02", lw=1.7, label="Fracture energy E_frac (W_ext unavailable in CSV)")
            axes[1].set_ylabel("Fracture Energy (kNmm)")
    elif {"dw_ext_signed_kNmm", "cum_signed_gap_kNmm"}.issubset(keys):
        dw = np.cumsum([float(r["dw_ext_signed_kNmm"]) for r in energy_rows])
        de = np.cumsum([float(r["de_total_kNmm"]) for r in energy_rows])
        gap = np.array([float(r["cum_signed_gap_kNmm"]) for r in energy_rows])
        axes[0].plot(idx, dw, color="#222222", ls="--", lw=1.8, label="Cum. Signed dW_ext")
        axes[0].plot(idx, de, color="#1f4e79", lw=1.8, label="Cum. dE_total")
        axes[1].plot(idx, gap, color="#e7298a", lw=1.8, label="Cum. Signed Gap (CASE3-ENERGY-01 OPEN)")
        axes[1].set_ylabel("Cumulative Signed Gap (kNmm)")
    else:
        plt.close(fig)
        return None
    for ax in axes:
        ax.set_xlabel("Chronological Accepted Increment")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8.2)
    axes[0].set_ylabel("Normalized Energy" if normalize else "Energy / Work (kNmm)")
    axes[0].set_title(f"{title} — Stored Energy & Work")
    axes[1].set_title(f"{title} — Residual / Dissipation Diagnostic")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png
'''

    anim_py = r'''#!/usr/bin/env python3
"""generate_animation.py: Assemble chronological PNG frames into portable MP4 (and optional GIF) animations."""
import glob
import os
import shutil
import subprocess


def build_animation_from_pngs(frame_glob, out_mp4, fps=6, out_gif=None):
    frames = sorted(glob.glob(frame_glob))
    if not frames:
        raise FileNotFoundError(f"No animation frames matched {frame_glob}")
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
        # Use concat demuxer so arbitrary sorted frame filenames work portably
        list_file = out_mp4 + ".frames.txt"
        with open(list_file, "w", encoding="utf-8") as fh:
            for fr in frames:
                fh.write(f"file '{os.path.abspath(fr)}'\nduration {1.0/float(fps):.6f}\n")
        cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", list_file, "-vsync", "vfr", "-pix_fmt", "yuv420p", out_mp4]
        p = subprocess.run(cmd, capture_output=True, text=True)
        os.remove(list_file)
        if p.returncode != 0:
            raise RuntimeError(f"ffmpeg failed (rc={p.returncode}): {p.stderr[:300]}")
        return out_mp4
    try:
        import imageio.v2 as imageio
        imgs = [imageio.imread(f) for f in frames]
        os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
        if out_gif:
            imageio.mimsave(out_gif, imgs, fps=fps)
            return out_gif
        imageio.mimsave(out_mp4, imgs, fps=fps)
        return out_mp4
    except Exception as exc:
        raise RuntimeError(f"No video encoder available (ffmpeg missing and imageio failed: {exc})")
'''

    all_vis_py = r'''#!/usr/bin/env python3
"""
generate_all_visualizations.py
==============================
Single-command automated visualization generator for Case_1, Case_2, Case_3, and Case_4 (Seven Holes).
Supports offline generation from packaged reference_results without Abaqus!
"""
import argparse
import json
import os
import sys

VIS_DIR = os.path.dirname(os.path.abspath(__file__))
REL_ROOT = os.path.abspath(os.path.join(VIS_DIR, ".."))
if VIS_DIR not in sys.path:
    sys.path.insert(0, VIS_DIR)

from extract_results import load_case_reference_bundle
from generate_comparison_plots import plot_cost_bar
from generate_energy_balance import plot_energy_csv
from generate_mesh_images import plot_mesh_h_over_l0
from generate_damage_contours import plot_damage_from_npz

CASE_MAP = {
    "Case_1": ("reference_results/Case_1", "config/case1_mode1.json"),
    "Case_2": ("reference_results/Case_2", "config/case2_off_axis_hole.json"),
    "Case_3": ("reference_results/Case_3", "config/case3_notch_holes.json"),
    "Case_4": ("reference_results/Case_4_Seven_Holes", "config/case4_seven_holes.json"),
}


def run_for_case(case_id, source, results_dir, output_dir, dpi, normalize_energy, mesh_overlay):
    ref_rel, cfg_rel = CASE_MAP[case_id]
    cfg = json.load(open(os.path.join(REL_ROOT, cfg_rel), "r", encoding="utf-8"))
    src_dir = os.path.join(REL_ROOT, ref_rel) if source == "reference" else os.path.abspath(results_dir)
    if not os.path.isdir(src_dir):
        raise FileNotFoundError(f"Results directory not found for {case_id}: {src_dir}")
    out_case = os.path.join(os.path.abspath(output_dir), case_id)
    os.makedirs(out_case, exist_ok=True)

    bundle = load_case_reference_bundle(src_dir)
    generated = []
    notes = list(bundle["missing"])

    if bundle["cost"]:
        p = plot_cost_bar(bundle["cost"], os.path.join(out_case, f"{case_id}_computational_cost.png"), f"{case_id}: Computational Cost Comparison", dpi=dpi)
        if p:
            generated.append(p)
    else:
        notes.append(f"{case_id}: no cost JSON found")

    if bundle["energy"] and bundle["energy"]["rows"]:
        p = plot_energy_csv(bundle["energy"]["rows"], os.path.join(out_case, f"{case_id}_energy_balance.png"), f"{case_id}: Energy Balance", dpi=dpi, normalize=normalize_energy)
        if p:
            generated.append(p)
    else:
        notes.append(f"{case_id}: energy CSV unavailable in source directory (explicitly preserved as missing)")

    # Generate initial mesh plot if an .inp is packaged in initial_mesh/ or input_files/
    l0 = float(cfg["material"]["l0_mm"])
    inp_found = None
    for sub in ("initial_mesh", "input_files"):
        sd = os.path.join(src_dir, sub)
        if os.path.isdir(sd):
            inps = sorted(f for f in os.listdir(sd) if f.lower().endswith(".inp"))
            if inps:
                inp_found = os.path.join(sd, inps[0])
                break
    if inp_found:
        p = plot_mesh_h_over_l0(inp_found, l0, os.path.join(out_case, f"{case_id}_initial_mesh_h_over_l0.png"), f"{case_id}: Packaged Mesh", dpi=dpi)
        generated.append(p)
        if bundle["fields_npz"] and os.path.isfile(bundle["fields_npz"]):
            import numpy as np
            z = np.load(bundle["fields_npz"])
            for fk in ("d_hold", "d_term"):
                if fk in z.files:
                    pd = plot_damage_from_npz(inp_found, bundle["fields_npz"], fk, os.path.join(out_case, f"{case_id}_damage_{fk}.png"), f"{case_id}: {fk}", dpi=dpi, mesh_overlay=mesh_overlay)
                    generated.append(pd)

    summary = {"case_id": case_id, "source": src_dir, "generated_files": generated, "missing_or_notes": notes}
    with open(os.path.join(out_case, "visualization_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    return summary


def main():
    ap = argparse.ArgumentParser(description="Automated visualization generator for Adaptive_Remeshing_PFF")
    ap.add_argument("--benchmark", required=True, choices=["Case_1", "Case_2", "Case_3", "Case_4", "all"])
    ap.add_argument("--source", default="reference", choices=["reference", "workdir"])
    ap.add_argument("--results-dir", default=None)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--normalize-energy", action="store_true")
    ap.add_argument("--no-mesh-overlay", action="store_true")
    args = ap.parse_args()

    targets = ["Case_1", "Case_2", "Case_3", "Case_4"] if args.benchmark == "all" else [args.benchmark]
    report = []
    for cid in targets:
        report.append(run_for_case(cid, args.source, args.results_dir, args.output_dir, args.dpi, args.normalize_energy, not args.no_mesh_overlay))
    print(json.dumps({"status": "OK", "benchmarks_processed": len(report), "results": report}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''

    vis_readme = """# Automated Visualization Pipeline (`visualization/`)

Regenerate benchmark meshes, spatial phase-field damage contours, computational cost comparisons, energy-balance diagnostics, and animations from either packaged reference data (`--source reference`, no Abaqus required) or newly executed working directories (`--source workdir`).

## Usage

```bash
python visualization/generate_all_visualizations.py --benchmark all --source reference --output-dir ./outputs_all
python visualization/generate_all_visualizations.py --benchmark Case_3 --source reference --output-dir ./outputs_case3 --dpi 220
```

## Notes
- Respects Q4/T3 connectivity (zero interpolation across holes or notches).
- Preserves raw physical damage ranges independently of `[0, 1]` visualization clipping.
- Explicitly logs any missing historical energy or field arrays rather than fabricating data.
"""

    for name, src in [
        ("visualization/extract_results.py", extract_py),
        ("visualization/generate_mesh_images.py", mesh_img_py),
        ("visualization/generate_damage_contours.py", damage_py),
        ("visualization/generate_comparison_plots.py", comp_py),
        ("visualization/generate_energy_balance.py", energy_py),
        ("visualization/generate_animation.py", anim_py),
        ("visualization/generate_all_visualizations.py", all_vis_py),
        ("visualization/README.md", vis_readme),
    ]:
        write_text(name, src, manifest_entries, "visualization_pipeline")


def build_runner_and_docs(manifest_entries):
    runner = r'''#!/usr/bin/env python3
"""
run_benchmark.py — Portable Functional Entrypoint for Adaptive_Remeshing_PFF
Supports Case_1, Case_2, Case_3 (historical + improved), and Case_4 (Seven Holes; internal Case_5).
Never returns fake success when Abaqus or required inputs are unavailable.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
CFG_MAP = {
    "Case_1": "config/case1_mode1.json",
    "Case_2": "config/case2_off_axis_hole.json",
    "Case_3": "config/case3_notch_holes.json",
    "Case_4": "config/case4_seven_holes.json",
}


def check_env():
    report = {"python": sys.version.split()[0], "packages": {}, "abaqus": shutil.which("abaqus"), "ifort": shutil.which("ifort"), "ffmpeg": shutil.which("ffmpeg")}
    for pkg in ("numpy", "scipy", "matplotlib"):
        try:
            m = __import__(pkg)
            report["packages"][pkg] = getattr(m, "__version__", "installed")
        except ImportError:
            report["packages"][pkg] = "MISSING"
    print(json.dumps(report, indent=2))
    return 0 if all(v != "MISSING" for v in report["packages"].values()) else 2


def verify_offline(benchmark, out_dir):
    vis_script = os.path.join(ROOT, "visualization", "generate_all_visualizations.py")
    cmd = [sys.executable, vis_script, "--benchmark", benchmark, "--source", "reference", "--output-dir", out_dir]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        sys.stderr.write(p.stderr or p.stdout)
        return p.returncode
    print(p.stdout)
    return 0


def run_solver_mode(benchmark, implementation, mode, workdir, cpus):
    cfg = json.load(open(os.path.join(ROOT, CFG_MAP[benchmark]), "r", encoding="utf-8"))
    abq = shutil.which("abaqus")
    if not abq:
        sys.stderr.write(f"ERROR: Abaqus executable not found on PATH. Cannot run {benchmark} ({mode}/{implementation}). Use --mode verify-offline for Abaqus-free verification.\n")
        return 3
    impl_cfg = cfg["implementations"].get(implementation if mode == "adaptive" else "conventional")
    if not impl_cfg:
        sys.stderr.write(f"ERROR: Implementation '{implementation}' not configured for {benchmark} ({mode}).\n")
        return 4
    os.makedirs(workdir, exist_ok=True)
    if mode == "adaptive" and "orchestrator" in impl_cfg:
        orch = os.path.join(ROOT, impl_cfg["orchestrator"])
        if not os.path.isfile(orch):
            sys.stderr.write(f"ERROR: Missing orchestrator script {orch}\n")
            return 5
        cmd = [sys.executable, orch, "--run-dir", os.path.abspath(workdir)]
        return subprocess.run(cmd).returncode
    inp = impl_cfg.get("inp") or impl_cfg.get("initial_inp")
    uel = os.path.join(ROOT, impl_cfg["uel"])
    if not inp or not os.path.isfile(os.path.join(ROOT, inp)):
        sys.stderr.write(f"ERROR: Conventional input deck not bundled locally ({inp}); see RELEASE_MANIFEST.json for provenance.\n")
        return 6
    job_name = f"{benchmark}_{mode}"
    shutil.copy2(os.path.join(ROOT, inp), os.path.join(workdir, job_name + ".inp"))
    shutil.copy2(uel, os.path.join(workdir, os.path.basename(uel)))
    cmd = [abq, f"job={job_name}", f"user={os.path.basename(uel)}", f"cpus={cpus}", "interactive"]
    return subprocess.run(cmd, cwd=workdir).returncode


def main():
    ap = argparse.ArgumentParser(description="Adaptive_Remeshing_PFF Portable Benchmark Runner")
    ap.add_argument("--check-env", action="store_true")
    ap.add_argument("--benchmark", choices=["Case_1", "Case_2", "Case_3", "Case_4", "all"], default="all")
    ap.add_argument("--implementation", choices=["historical", "improved"], default="historical")
    ap.add_argument("--mode", choices=["verify-offline", "conventional", "adaptive"], default="verify-offline")
    ap.add_argument("--workdir", default="./work_output")
    ap.add_argument("--cpus", type=int, default=1)
    args = ap.parse_args()

    if args.check_env:
        return check_env()
    if args.mode == "verify-offline":
        return verify_offline(args.benchmark, args.workdir)
    if args.benchmark == "all":
        sys.stderr.write("ERROR: Specify a single benchmark (Case_1..Case_4) for solver execution.\n")
        return 2
    return run_solver_mode(args.benchmark, args.implementation, args.mode, args.workdir, args.cpus)


if __name__ == "__main__":
    sys.exit(main())
'''
    write_text("run_benchmark.py", runner, manifest_entries, "cli_runner")

    readme = """# Adaptive_Remeshing_PFF — Supervisor Review Candidate (4 Benchmarks)

Portable phase-field fracture adaptive remeshing package prepared for **Prof. Stephan Roth** (TU Bergakademie Freiberg, IMFD).

## Included Benchmarks

| Release ID | Internal Repo ID | Geometry | Variants Included |
|---|---|---|---|
| `Case_1` | `Case_1` | `1.0 x 1.0 mm` Mode-I edge-cracked plate | `historical` adaptive + `conventional` reference |
| `Case_2` | `Case_2` | `1.0 x 1.0 mm` Mode-I plate with off-axis hole | `historical` adaptive + `conventional` reference |
| `Case_3` | `Case_3` | `65 x 120 mm` notched plate with 3 holes | `historical_successful` (`1425070`, `1425369`/`1425778`), `improved_incremental` (Pkg 304 + R6 `INCR_U` `1426917`), `conventional` |
| `Case_4` (`Case_4_Seven_Holes`) | `Case_5` | `1.0 x 1.0 mm` plate with **7 circular holes** (`r=0.05 mm`) | `historical` adaptive + `conventional` reference (`1425705`/`1424423`) |

## Quick Start (Offline Verification — No Abaqus Required)

```bash
python run_benchmark.py --check-env
python run_benchmark.py --benchmark all --mode verify-offline --workdir ./outputs_all
python visualization/generate_all_visualizations.py --benchmark all --source reference --output-dir ./outputs_all
```

See `KNOWN_LIMITATIONS.md`, `CHANGELOG.md`, and `RELEASE_MANIFEST.json` for exact artifact SHA-256 hashes, provenance, and missing-data disclosures.
"""
    write_text("README.md", readme, manifest_entries, "documentation")


def main():
    manifest_entries = []
    missing_list = []

    # 1. Create required 14 subdirectories for all 4 benchmark reference_results
    for cname in ("Case_1", "Case_2", "Case_3", "Case_4_Seven_Holes"):
        for sub in SUBDIRS_14:
            os.makedirs(os.path.join(REL_ROOT, "reference_results", cname, sub), exist_ok=True)
    for bsub in ("Case_1", "Case_2", "Case_3/historical_successful", "Case_3/improved_incremental", "Case_3/conventional", "Case_4_Seven_Holes", "manuals", "tests", "src"):
        os.makedirs(os.path.join(REL_ROOT, "benchmarks" if bsub.startswith("Case_") else bsub), exist_ok=True)

    # 2. Versioned UELs
    safe_copy("models/computational_cost_analysis/case1/method_c/f42_mixed_uel.for", "uel/f42_mixed_uel_historical.for", manifest_entries, missing_list, "uel_historical")
    safe_copy("models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for", "uel/f42_mixed_uel_v3_r2_constrained.for", manifest_entries, missing_list, "uel_constrained_pkg304")
    safe_copy("models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/f42_mixed_uel_v3_r2_incr_u.for", "uel/f42_mixed_uel_v3_r2_incr_u.for", manifest_entries, missing_list, "uel_incr_u_r6")

    # 3. Core portable source modules
    safe_copy("models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/conformal_f1852_remesher.py", "src/conformal_f1852_remesher.py", manifest_entries, missing_list, "core_remesher")
    safe_copy("models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/state_transfer_and_deck.py", "src/state_transfer_and_deck.py", manifest_entries, missing_list, "core_state_transfer")
    safe_copy("scripts/state_transfer/isoparametric_gp_transfer.py", "src/isoparametric_gp_transfer.py", manifest_entries, missing_list, "core_gp_transfer")

    # 4. Benchmark code, inputs, reference results, energy, cost, figures, and animations
    copies = [
        # Case 1
        ("models/computational_cost_analysis/case1/method_c/case1_single_job_orchestrator.py", "benchmarks/Case_1/case1_single_job_orchestrator.py", "case1_orchestrator"),
        ("models/computational_cost_analysis/case1/method_c/generate_case1_adaptive_corridor_mesh.py", "benchmarks/Case_1/generate_case1_adaptive_corridor_mesh.py", "case1_mesh_gen"),
        ("models/computational_cost_analysis/case1/method_c/PK_METHOD_C_CASE1_COARSE_JOB1.inp", "benchmarks/Case_1/PK_METHOD_C_CASE1_COARSE_JOB1.inp", "case1_initial_inp"),
        ("models/computational_cost_analysis/case1/method_c/PK_METHOD_C_CASE1_COARSE_JOB1.inp", "reference_results/Case_1/initial_mesh/PK_METHOD_C_CASE1_COARSE_JOB1.inp", "case1_ref_initial_mesh"),
        ("models/computational_cost_analysis/case1/case1_cost_comparison.json", "reference_results/Case_1/computational_cost/case1_cost_comparison.json", "case1_cost"),
        ("models/computational_cost_analysis/case1/case1_cost_comparison.csv", "reference_results/Case_1/computational_cost/case1_cost_comparison.csv", "case1_cost_csv"),
        ("models/computational_cost_analysis/case1/method_c/METHOD_C_CASE1_FULL_RUN_SUMMARY.json", "reference_results/Case_1/validation/METHOD_C_CASE1_FULL_RUN_SUMMARY.json", "case1_summary"),
        ("models/computational_cost_analysis/case1/normal/uel_energy_balance.csv", "reference_results/Case_1/energy_balance/case1_normal_uel_energy_balance.csv", "case1_energy"),
        ("results/validation/post_meeting_dec2/cases12_rf_curves.json", "reference_results/Case_1/raw_data/cases12_rf_curves.json", "case1_rf_curves"),
        ("docs/meetings/2026-12-02/videos/video_case1_geometry_bc_adaptive_remesh.mp4", "reference_results/Case_1/animations/video_case1_geometry_bc_adaptive_remesh.mp4", "case1_video"),

        # Case 2
        ("models/computational_cost_analysis/case2/method_c/case2_single_job_orchestrator.py", "benchmarks/Case_2/case2_single_job_orchestrator.py", "case2_orchestrator"),
        ("models/computational_cost_analysis/case2/method_c/generate_case2_adaptive_corridor_mesh.py", "benchmarks/Case_2/generate_case2_adaptive_corridor_mesh.py", "case2_mesh_gen"),
        ("models/computational_cost_analysis/case2/method_c/PK_METHOD_C_CASE2_COARSE_JOB1.inp", "benchmarks/Case_2/PK_METHOD_C_CASE2_COARSE_JOB1.inp", "case2_initial_inp"),
        ("models/computational_cost_analysis/case2/method_c/PK_METHOD_C_CASE2_COARSE_JOB1.inp", "reference_results/Case_2/initial_mesh/PK_METHOD_C_CASE2_COARSE_JOB1.inp", "case2_ref_initial_mesh"),
        ("models/computational_cost_analysis/case2/case2_cost_comparison.json", "reference_results/Case_2/computational_cost/case2_cost_comparison.json", "case2_cost"),
        ("models/computational_cost_analysis/case2/case2_cost_comparison.csv", "reference_results/Case_2/computational_cost/case2_cost_comparison.csv", "case2_cost_csv"),
        ("models/computational_cost_analysis/case2/method_c/METHOD_C_CASE2_FULL_RUN_SUMMARY.json", "reference_results/Case_2/validation/METHOD_C_CASE2_FULL_RUN_SUMMARY.json", "case2_summary"),
        ("results/validation/post_meeting_dec2/cases12_rf_curves.json", "reference_results/Case_2/raw_data/cases12_rf_curves.json", "case2_rf_curves"),
        ("docs/meetings/2026-12-02/videos/video_case2_geometry_bc_adaptive_remesh.mp4", "reference_results/Case_2/animations/video_case2_geometry_bc_adaptive_remesh.mp4", "case2_video"),

        # Case 3 (Historical Successful + Improved Incremental + Conventional)
        ("models/computational_cost_analysis/case3/method_c/case3_single_job_orchestrator.py", "benchmarks/Case_3/historical_successful/case3_single_job_orchestrator.py", "case3_hist_orchestrator"),
        ("models/computational_cost_analysis/case3/method_c/generate_case3_adaptive_corridor_mesh.py", "benchmarks/Case_3/historical_successful/generate_case3_adaptive_corridor_mesh.py", "case3_hist_mesh_gen"),
        ("models/computational_cost_analysis/case3/case3_cost_comparison.json", "reference_results/Case_3/computational_cost/case3_cost_comparison.json", "case3_cost"),
        ("models/computational_cost_analysis/case3/case3_cost_comparison.csv", "reference_results/Case_3/computational_cost/case3_cost_comparison.csv", "case3_cost_csv"),
        ("results/validation/post_meeting_dec2/case3_sensitivity_w15_metrics.json", "reference_results/Case_3/validation/case3_historical_w15_metrics.json", "case3_hist_w15_metrics"),
        ("results/validation/evidence_stage_n1_imfd026_r1/PK_C3_STAGE_N1_C0_CONSTR.inp", "reference_results/Case_3/initial_mesh/PK_C3_STAGE_N1_C0_CONSTR.inp", "case3_improved_n1_mesh"),
        ("results/validation/evidence_stage_n2_1426917_ctrl_a_solve/ctrl_a_1426917_scientific_audit.json", "reference_results/Case_3/validation/ctrl_a_1426917_scientific_audit.json", "case3_improved_1426917_audit"),
        ("results/validation/evidence_stage_n2_1426917_ctrl_a_solve/ctrl_a_1426917_chronological_curve.csv", "reference_results/Case_3/energy_balance/ctrl_a_1426917_chronological_curve.csv", "case3_improved_1426917_energy"),
        ("results/validation/evidence_stage_n2_1426917_ctrl_a_solve/ctrl_a_1426917_hold_and_terminal_fields.npz", "reference_results/Case_3/raw_data/ctrl_a_1426917_hold_and_terminal_fields.npz", "case3_improved_1426917_fields"),
        ("results/figures/method_c_case3_ctrl_a/fig_ctrl_a_1426917_hold_identity_and_riks_advance.png", "reference_results/Case_3/load_displacement/fig_ctrl_a_1426917_hold_identity_and_riks_advance.png", "case3_fig_1426917_curve"),
        ("results/figures/method_c_case3_ctrl_a/fig_ctrl_a_1426917_damage_propagation.png", "reference_results/Case_3/phase_field_damage/fig_ctrl_a_1426917_damage_propagation.png", "case3_fig_1426917_damage"),
        ("results/figures/method_c_case3_n2/fig_n1_to_n2_mesh_refinement_comparison.png", "reference_results/Case_3/remesh_before_after/fig_n1_to_n2_mesh_refinement_comparison.png", "case3_fig_n1_n2_remesh"),
        ("results/figures/method_c_case3_ctrl_a/fig_n0_res_geometric_notch_donor_mesh.png", "reference_results/Case_3/adaptive_meshes/fig_n0_res_geometric_notch_donor_mesh.png", "case3_fig_n0_res_mesh"),
        ("docs/meetings/2026-12-02/videos/video_case3_adaptive_vs_narrow_normal_odb_comparison.mp4", "reference_results/Case_3/animations/video_case3_adaptive_vs_narrow_normal_odb_comparison.mp4", "case3_hist_video_comp"),

        # Case 4 Seven Holes (Internal Repo ID: Case 5)
        ("models/computational_cost_analysis/case5/method_c/case5_single_job_orchestrator.py", "benchmarks/Case_4_Seven_Holes/case5_single_job_orchestrator.py", "case4_7hole_orchestrator"),
        ("models/computational_cost_analysis/case5/method_c/generate_case5_adaptive_corridor_mesh.py", "benchmarks/Case_4_Seven_Holes/generate_case5_adaptive_corridor_mesh.py", "case4_7hole_mesh_gen"),
        ("models/computational_cost_analysis/case5/method_c/PK_METHOD_C_CASE5_COARSE_JOB1.inp", "benchmarks/Case_4_Seven_Holes/PK_METHOD_C_CASE5_COARSE_JOB1.inp", "case4_7hole_initial_inp"),
        ("models/computational_cost_analysis/case5/method_c/PK_METHOD_C_CASE5_COARSE_JOB1.inp", "reference_results/Case_4_Seven_Holes/initial_mesh/PK_METHOD_C_CASE5_COARSE_JOB1.inp", "case4_7hole_ref_mesh"),
        ("models/computational_cost_analysis/case5/case5_cost_comparison.json", "reference_results/Case_4_Seven_Holes/computational_cost/case5_cost_comparison.json", "case4_7hole_cost"),
        ("models/computational_cost_analysis/case5/case5_cost_comparison.csv", "reference_results/Case_4_Seven_Holes/computational_cost/case5_cost_comparison.csv", "case4_7hole_cost_csv"),
        ("results/validation/normal_baseline_resolution/case5_normal_riks_validation.json", "reference_results/Case_4_Seven_Holes/validation/case5_normal_riks_validation.json", "case4_7hole_riks_val"),
        ("results/validation/normal_baseline_resolution/case5_riks_vs_method_c_bundle.json", "reference_results/Case_4_Seven_Holes/raw_data/case5_riks_vs_method_c_bundle.json", "case4_7hole_rf_bundle"),
        ("docs/meetings/2026-12-02/videos/video_case5_geometry_bc_adaptive_remesh.mp4", "reference_results/Case_4_Seven_Holes/animations/video_case5_geometry_bc_adaptive_remesh.mp4", "case4_7hole_video"),
    ]
    for src_rel, dst_rel, role in copies:
        safe_copy(src_rel, dst_rel, manifest_entries, missing_list, role)

    build_configs(manifest_entries)
    build_visualization_suite(manifest_entries)
    build_runner_and_docs(manifest_entries)

    explicit_missing_checklist = missing_list + [
        {"benchmark": "Case_2", "artifact": "energy_balance CSV", "status": "MISSING_IN_HISTORICAL_ARCHIVE", "note": "Historical Case 2 HPC runs 1425064/1425355 did not retain uel_energy_balance.csv in repo; raw ODBs on cluster scratch if recoverable."},
        {"benchmark": "Case_4_Seven_Holes (Internal Case_5)", "artifact": "energy_balance CSV", "status": "MISSING_IN_HISTORICAL_ARCHIVE", "note": "Historical Case 5 runs 1424423/1425705 did not archive uel_energy_balance.csv locally; explicitly marked unavailable rather than fabricated."},
        {"benchmark": "Case_3 (historical_successful)", "artifact": "full_8.8MB_video_case3_geometry_bc_adaptive_remesh.mp4", "status": "DEFERRED_FOR_RELEASE_ZIP_PACKAGING", "note": "Preserved in docs/meetings/2026-12-02/videos/ (8.81 MB) and linked for final release archive to avoid duplicate large binary in git."},
        {"benchmark": "ALL", "artifact": "manuals/*.pdf (Installation, User, Technical, Benchmark)", "status": "QUEUED_IN_NEXT_BUILD_STEP", "note": "Planned for generation while M1_MC_C3_N0_RES_SOLVE executes on HPC."},
    ]

    rel_manifest = {
        "schema": "SUPERVISOR_RELEASE_MANIFEST_V2_FOUR_BENCHMARKS",
        "package_name": "Adaptive_Remeshing_PFF",
        "classification": "SUPERVISOR_REVIEW_CANDIDATE",
        "external_sharing_authorized": False,
        "email_authorized": False,
        "pbs_submissions_consumed": 0,
        "benchmark_identity_mapping": {
            "Case_1": "Case_1 (Mode-I edge-cracked plate)",
            "Case_2": "Case_2 (Mode-I plate with off-axis hole)",
            "Case_3": "Case_3 (Mode-I notched plate with 3 holes; historical_successful + improved_incremental + conventional)",
            "Case_4_Seven_Holes": "Case_5 (Pandey & Kumar 2025 plate with 7 circular holes; verified from geometry source, distinct from 5-hole pilot)",
        },
        "packaged_artifact_count": len(manifest_entries),
        "packaged_artifacts": manifest_entries,
        "missing_artifact_checklist": explicit_missing_checklist,
    }
    mf_path = os.path.join(REL_ROOT, "RELEASE_MANIFEST.json")
    with open(mf_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rel_manifest, fh, indent=2)
    print(f"BUILT release/Adaptive_Remeshing_PFF: {len(manifest_entries)} packaged artifacts, {len(explicit_missing_checklist)} explicit missing/queued items")
    print("RELEASE_MANIFEST_SHA256:", sha256_file(mf_path))


if __name__ == "__main__":
    main()
