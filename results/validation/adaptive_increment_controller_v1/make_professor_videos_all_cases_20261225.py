#!/usr/bin/env python3
"""Professor-ready adaptive-remeshing videos for Cases 1-4, identical visual style.

Authentic sources only:
- initial coarse/disc/annuli mesh from each case's step-0 donor INP;
- accepted remeshing-step snapshots (mesh + element damage + endpoint RF2/u2);
- RF2-u2 curves from (0,0): donor loading increments + accepted cycle endpoints,
  including recorded Step-1 hold-end drops; no smoothing/interpolation.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Rectangle, Circle, FancyArrowPatch

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
EV = HERE / "autonomous_driver_v1_evidence"
OUT_DIR = HERE / "professor_videos_20261225"
REP_DIR = OUT_DIR / "representative_frames"
WORK = HERE / "_video_work"
C4_LEGACY_SNAPS = Path(r"C:\Users\pruth\AppData\Local\Temp\commandcode\D--Master-thesis-autonomous-driver-v1\34317b3e-d9fe-4c30-9f22-16fc675d1b9e\scratchpad\c4_snaps")
for _p in (str(ROOT), str(HERE), str(ROOT / "results/validation/cross_benchmark_resolution_v2")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import autonomous_driver_v1 as core
import autonomous_driver_abaqus as ab

# ---- identical visual style constants ----
FIG_W, FIG_H, DPI = 19.2, 10.8, 100
BG = "white"
INK = "#111111"
FONT_TITLE, FONT_SUB, FONT_PANEL, FONT_LABEL, FONT_TICK, FONT_SMALL = 27, 15, 17, 13, 11, 12
RF_POS = [0.055, 0.165, 0.285, 0.655]
MESH_POS = [0.372, 0.165, 0.262, 0.655]
DMG_POS = [0.655, 0.165, 0.262, 0.655]
CBAR_POS = [0.925, 0.165, 0.015, 0.655]
RF_COLOR = "#1f4e9c"
RF_CURRENT = "#d62728"
GRID_COLOR = "#c9c9c9"
MESH_COLOR = "#2b2b2b"
MESH_LW = 0.20
DAMAGE_CMAP = "inferno"
CBAR_TICKS = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
FPS = 2
DUR_GEOM = 3.0
DUR_INIT = 2.5
DUR_STEP = 0.5
DUR_FINAL = 3.0

CASE_META = {
    "case1": {
        "num": 1, "title": "Case 1 — Plate with a crack",
        "config_file": "case1_v16.json",
        "config_source": EV / "case1_real_v21disc4l0/config_snapshot.json",
        "expected_peak": 0.75308335, "expected_terminal_pct": 0.255,
    },
    "case2": {
        "num": 2, "title": "Case 2 — Plate with a crack and hole",
        "config_file": "case2_v23.json",
        "config_source": HERE / "autonomous_driver_configs/case2_v23.json",
        "expected_peak": 0.54208164, "expected_terminal_pct": 0.0843,
    },
    "case3": {
        "num": 3, "title": "Case 3 — Large plate with a crack and three holes (mixed-mode pin-loaded)",
        "config_file": "case3_v14.json",
        "config_source": EV / "case3_real_v21disc4l0_r5/config_snapshot.json",
        "expected_peak": 4.0531747, "expected_terminal_pct": 0.0747,
    },
    "case4": {
        "num": 4, "title": "Case 4 — Plate with seven holes",
        "config_file": "case4_v20.json",
        "config_source": EV / "case4_real_v21disc4l0_r5_tail/config_snapshot.json",
        "expected_peak": 0.72496766, "expected_terminal_pct": 0.1091,
    },
}


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with Path(p).open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def load_cfg(spec):
    src = spec["config_source"]
    raw = json.loads(src.read_text(encoding="utf-8"))
    return raw["config"] if "config" in raw else raw


def donor_gz_curve(gz_path: Path, cutoff_inc: int):
    d = json.load(gzip.open(gz_path, "rt", encoding="utf-8"))
    pts = []
    for f in d["steps"][0]["frames"]:
        inc = int(f["increment"])
        if inc > cutoff_inc:
            continue
        pts.append((float(f["rp_u"]["999999"][1]), float(f["rp_rf"]["999999"][1]), inc))
    assert pts and pts[0][2] == 0 and abs(pts[0][0]) < 1e-15 and abs(pts[0][1]) < 1e-15
    assert pts[-1][2] == cutoff_inc
    return pts


def donor_csv_curve(csv_path: Path):
    rows = list(csv.DictReader(csv_path.open(encoding="utf-8")))
    pts = []
    for i, r in enumerate(rows):
        pts.append((float(r["u2_mm"]), float(r["rf2_kN"]), i))
    assert abs(pts[0][0]) < 1e-15 and abs(pts[0][1]) < 1e-15
    return pts


def norm_rows(rows):
    out = []
    for r in rows:
        out.append({
            "cycle": int(r["cycle"]),
            "attempt_id": str(r.get("attempt_id") or ""),
            "u2_end_mm": float(r["u2_end_mm"]),
            "rf2_end_kN": float(r["rf2_end_kN"]),
            "rf2_pct_of_peak": float(r["rf2_pct_of_peak"]),
            "elems": int(r["elems"]),
            "rf2_hold_end_jump_pct": (float(r.get("rf2_hold_end_jump_pct")) if str(r.get("rf2_hold_end_jump_pct") or "").strip() != "" else 0.0),
            "severance_reached": str(r.get("severance_reached", "")).lower() in ("true", "1", "yes"),
            "status": str(r.get("status") or ""),
        })
    return out


def snapshot_map_from_dirs(dirs):
    m = {}
    for d in dirs:
        d = Path(d)
        if not d.exists():
            continue
        for p in d.glob("*/mesh_damage_snapshot.json"):
            s = json.loads(p.read_text(encoding="utf-8"))
            c = s.get("cycle")
            if c is not None:
                m[int(c)] = p
        for p in d.glob("cycle*.json"):
            s = json.loads(p.read_text(encoding="utf-8"))
            c = s.get("cycle")
            if c is not None:
                m[int(c)] = p
    return m


def load_accepted_and_donor(case_id):
    spec = CASE_META[case_id]
    cfg = load_cfg(spec)
    meta = {
        "case_id": case_id, "config": cfg, "config_source": spec["config_source"],
        "config_sha256": sha(spec["config_source"]),
        "donor_deck": ROOT / cfg["coarse_donor"]["deck_rel"],
        "geometry": cfg["geometry"], "l0_mm": float(cfg["l0_mm"]),
    }
    if case_id == "case1":
        rows = norm_rows(list(csv.DictReader((HERE / "C1_V21DISC4L0_TAIL_RF_u_20261224.csv").open(encoding="utf-8"))))
        rows = [r for r in rows if r["cycle"] >= 1]
        donor = donor_csv_curve(HERE / "C1_COARSE_DONOR_RF_u_FROM_ZERO_20261225.csv")
        smap = snapshot_map_from_dirs([
            EV / "case1_real_v21disc4l0/attempts",
            EV / "case1_real_v21disc4l0_tail/attempts_c22_39",
            EV / "case1_real_v21disc4l0_tail/attempts",
        ])
        donor_sources = [{"path": "results/validation/adaptive_increment_controller_v1/C1_COARSE_DONOR_RF_u_FROM_ZERO_20261225.csv",
                          "sha256": sha(HERE / "C1_COARSE_DONOR_RF_u_FROM_ZERO_20261225.csv"), "cutoff_inc": donor[-1][2]}]
        rows_sources = [{"path": "results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_TAIL_RF_u_20261224.csv",
                         "sha256": sha(HERE / "C1_V21DISC4L0_TAIL_RF_u_20261224.csv")}]
    elif case_id == "case2":
        hist = json.loads((EV / "case2_real_v21disc4l0_r14/full_history.json").read_text(encoding="utf-8"))["rows"]
        rows = norm_rows(sorted([r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True],
                                key=lambda r: int(r["cycle"])))
        coarse = [r for r in hist if r.get("kind") == "COARSE_DONOR"][0]
        donor = donor_gz_curve(HERE / "C2_fresh_donor_coarse_odb_extract_20261223.json.gz", 311)
        assert abs(donor[-1][0] - float(coarse["u2_end_mm"])) < 5e-9
        assert abs(donor[-1][1] - float(coarse["rf2_end_kN"])) < 5e-4
        fm = json.loads((HERE / "C2_V21DISC4L0_R14_all_cycles_separate_frames_20261224.json").read_text(encoding="utf-8"))
        smap = {int(f["cycle"]): ROOT / f["snapshot_path"] for f in fm["frames"]}
        donor_sources = [{"path": "results/validation/adaptive_increment_controller_v1/C2_fresh_donor_coarse_odb_extract_20261223.json.gz",
                          "sha256": sha(HERE / "C2_fresh_donor_coarse_odb_extract_20261223.json.gz"), "cutoff_inc": 311}]
        rows_sources = [{"path": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r14/full_history.json",
                         "sha256": sha(EV / "case2_real_v21disc4l0_r14/full_history.json")},
                        {"path": "results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R14_all_cycles_separate_frames_20261224.json",
                         "sha256": sha(HERE / "C2_V21DISC4L0_R14_all_cycles_separate_frames_20261224.json")}]
    elif case_id == "case3":
        hist = json.loads((EV / "case3_real_v21disc4l0_r5/full_history.json").read_text(encoding="utf-8"))["rows"]
        rows = norm_rows(sorted([r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True],
                                key=lambda r: int(r["cycle"])))
        coarse = [r for r in hist if r.get("kind") == "COARSE_DONOR"][0]
        donor = donor_gz_curve(HERE / "C3_donor_coarse_odb_extract_20261223.json.gz", 451)
        assert abs(donor[-1][0] - float(coarse["u2_end_mm"])) < 1e-7
        assert abs(donor[-1][1] - float(coarse["rf2_end_kN"])) < 5e-4
        fm = json.loads((HERE / "C3_V21DISC4L0_R5_all_cycles_separate_frames_20261224.json").read_text(encoding="utf-8"))
        smap = {int(f["cycle"]): ROOT / f["snapshot_path"] for f in fm["frames"]}
        donor_sources = [{"path": "results/validation/adaptive_increment_controller_v1/C3_donor_coarse_odb_extract_20261223.json.gz",
                          "sha256": sha(HERE / "C3_donor_coarse_odb_extract_20261223.json.gz"), "cutoff_inc": 451}]
        rows_sources = [{"path": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc4l0_r5/full_history.json",
                         "sha256": sha(EV / "case3_real_v21disc4l0_r5/full_history.json")},
                        {"path": "results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R5_all_cycles_separate_frames_20261224.json",
                         "sha256": sha(HERE / "C3_V21DISC4L0_R5_all_cycles_separate_frames_20261224.json")}]
    elif case_id == "case4":
        hist = json.loads((EV / "case4_real_v21disc4l0_r5_tail/full_history.json").read_text(encoding="utf-8"))["rows"]
        rows = norm_rows(sorted([r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True],
                                key=lambda r: int(r["cycle"])))
        donor = donor_gz_curve(HERE / "C4_donor_coarse_odb_extract_20261223.json.gz", 426)
        smap = snapshot_map_from_dirs([
            C4_LEGACY_SNAPS,
            EV / "case4_real_v21disc4l0_r5_tail/attempts",
        ])
        donor_sources = [{"path": "results/validation/adaptive_increment_controller_v1/C4_donor_coarse_odb_extract_20261223.json.gz",
                          "sha256": sha(HERE / "C4_donor_coarse_odb_extract_20261223.json.gz"), "cutoff_inc": 426}]
        rows_sources = [{"path": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case4_real_v21disc4l0_r5_tail/full_history.json",
                         "sha256": sha(EV / "case4_real_v21disc4l0_r5_tail/full_history.json")}]
    else:
        raise ValueError(case_id)
    cycles = [r["cycle"] for r in rows]
    assert cycles == list(range(1, len(rows) + 1)), (case_id, cycles[:3], cycles[-3:], len(rows))
    missing = [c for c in cycles if c not in smap or not Path(smap[c]).is_file()]
    if missing:
        raise RuntimeError(f"{case_id}: missing authentic snapshots for cycles {missing}")
    peak = max(r["rf2_end_kN"] for r in rows)
    assert abs(peak - spec["expected_peak"]) < 2e-5, (case_id, peak, spec["expected_peak"])
    assert abs(rows[-1]["rf2_pct_of_peak"] - spec["expected_terminal_pct"]) < 1e-3, (case_id, rows[-1]["rf2_pct_of_peak"])
    first_severed = next((r["cycle"] for r in rows if r["rf2_pct_of_peak"] <= 5.0 + 1e-9 or r["severance_reached"]), None)
    # build exact authentic RF-u polyline: donor increments, then each accepted cycle's
    # recorded Step-1 hold-end point (same u2) and Step-2 endpoint; no smoothing.
    donor_pts = [(p[0], p[1]) for p in donor]
    curve = list(donor_pts)
    step_end_idx = []
    donor_rf = curve[-1][1]
    prev_u = curve[-1][0]
    for r in rows:
        jump = float(r["rf2_hold_end_jump_pct"])
        hold_rf = donor_rf * (1.0 + jump / 100.0)
        curve.append((prev_u, hold_rf))
        curve.append((r["u2_end_mm"], r["rf2_end_kN"]))
        step_end_idx.append(len(curve) - 1)
        donor_rf = r["rf2_end_kN"]
        prev_u = r["u2_end_mm"]
    assert max(p[1] for p in curve) <= peak + 1e-6
    meta.update({
        "rows": rows, "snapshots": [smap[c] for c in cycles],
        "donor_pts": donor[-1][0:2], "donor_u2": donor[-1][0], "donor_rf": donor[-1][1],
        "donor_inc_end": donor[-1][2], "donor_sources": donor_sources, "row_sources": rows_sources,
        "curve": curve, "step_end_idx": step_end_idx, "peak": peak,
        "terminal": rows[-1], "first_severed_cycle": first_severed,
        "elems_min": min(r["elems"] for r in rows), "elems_max": max(r["elems"] for r in rows),
        "xlim": (0.0, max(p[0] for p in curve) * 1.015),
        "ylim": (0.0, max(peak, max(p[1] for p in curve)) * 1.08),
    })
    return meta


def load_snapshot(path: Path):
    s = json.loads(Path(path).read_text(encoding="utf-8"))
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    dnode = {int(r[0]): float(r[1]) for r in s.get("d_node", [])}
    delem = {int(r[0]): float(r[1]) for r in s.get("d_elem", [])}
    polys = []
    dvals = []
    edge_ids = set()
    all_conns = []
    for q in s["quads"]:
        eid = int(q[0]); ids = [int(x) for x in q[1:]]
        all_conns.append((eid, ids)); polys.append([nodes[i] for i in ids])
        dvals.append(delem.get(eid, sum(dnode.get(i, 0.0) for i in ids) / float(len(ids))))
    for t in s["tris"]:
        eid = int(t[0]); ids = [int(x) for x in t[1:]]
        all_conns.append((eid, ids)); polys.append([nodes[i] for i in ids])
        dvals.append(delem.get(eid, sum(dnode.get(i, 0.0) for i in ids) / float(len(ids))))
    for _, ids in all_conns:
        n = len(ids)
        for k in range(n):
            a, b = ids[k], ids[(k + 1) % n]
            edge_ids.add((a, b) if a < b else (b, a))
    segs = [[nodes[a], nodes[b]] for a, b in edge_ids]
    return s, polys, np.asarray(dvals, dtype=float), segs


def donor_mesh_arrays(deck: Path, cfg):
    m = ab._parse_mesh_for_cfg(deck, cfg)
    nodes, quads, tris = m["nodes"], m["quads"], m["tris"]
    edge_ids = set()
    for conn in list(quads.values()) + list(tris.values()):
        n = len(conn)
        for k in range(n):
            a, b = int(conn[k]), int(conn[(k + 1) % n])
            edge_ids.add((a, b) if a < b else (b, a))
    segs = [[nodes[a], nodes[b]] for a, b in edge_ids]
    return nodes, segs, len(quads) + len(tris)


def new_fig():
    fig = Figure(figsize=(FIG_W, FIG_H), dpi=DPI, facecolor=BG)
    canvas = FigureCanvasAgg(fig)
    return fig, canvas


def add_header(fig, case_title, line2):
    fig.text(0.5, 0.955, case_title, ha="center", va="center", fontsize=FONT_TITLE,
             fontweight="bold", color=INK, family="DejaVu Sans")
    fig.text(0.5, 0.905, line2, ha="center", va="center", fontsize=FONT_SUB, color="#333333",
             family="DejaVu Sans")


def save_fig(fig, canvas, path: Path):
    canvas.draw()
    arr = np.asarray(canvas.buffer_rgba())[:, :, :3]
    assert arr.shape == (1080, 1920, 3), arr.shape
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr).save(path, format="PNG")


def bounds(meta):
    x0, x1, y0, y1 = [float(v) for v in meta["geometry"].get("plate_bounds", [0.0, 1.0, 0.0, 1.0])]
    return x0, x1, y0, y1


def spatial_style(ax, meta):
    x0, x1, y0, y1 = bounds(meta)
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect("equal", adjustable="box")
    ax.set_facecolor(BG)
    ax.set_xlabel("x (mm)", fontsize=FONT_LABEL)
    ax.set_ylabel("y (mm)", fontsize=FONT_LABEL)
    xmid = 0.5 * (x0 + x1); ymid = 0.5 * (y0 + y1)
    ax.set_xticks([x0, xmid, x1]); ax.set_yticks([y0, ymid, y1])
    ax.tick_params(labelsize=FONT_TICK, length=3, width=0.8)
    for s in ax.spines.values():
        s.set_linewidth(1.0); s.set_color(INK)


def geometry_spec(case_id, meta):
    cfg = meta["config"]; geom = meta["geometry"]
    x0, x1, y0, y1 = bounds(meta)
    if case_id == "case1":
        return {
            "plate": (x0, x1, y0, y1), "holes": [],
            "slit": {"y": float(geom["slit_y"]), "root_x": float(geom.get("notch_root_x_mm", 0.5)),
                     "thickness": float(geom.get("slit_thickness_mm", 0.0))},
            "rp": (0.5, 1.0), "pin": (0.0, 0.0), "pin_hole": None, "upper_pin": None,
            "geom_lines": [
                "Plate: 1.0 mm wide × 1.0 mm high",
                "Edge notch: 0.50 mm long at mid-height (y = 0.50 mm)",
            ],
            "bc_lines": [
                "Bottom edge: vertical displacement fixed (u2 = 0)",
                "Top edge: horizontal displacement fixed (u1 = 0)",
                "Prescribed vertical displacement at top reference point",
                "Lower-left corner pin: horizontal displacement fixed",
            ],
            "loading": "Opening (Mode I) loading by prescribed vertical displacement",
            "init_detail": "notch-tip refined disc included",
        }
    if case_id == "case2":
        return {
            "plate": (x0, x1, y0, y1),
            "holes": [(float(geom["hole_center"][0]), float(geom["hole_center"][1]), float(geom["hole_radius"]))],
            "slit": {"y": float(geom["slit_y"]), "root_x": float(geom.get("notch_root_x_mm", 0.5)),
                     "thickness": float(geom.get("slit_thickness_mm", 0.0))},
            "rp": (0.5, 1.0), "pin": (0.0, 0.0), "pin_hole": None, "upper_pin": None,
            "geom_lines": [
                "Plate: 1.0 mm wide × 1.0 mm high",
                "Edge notch: 0.50 mm long at mid-height (y = 0.50 mm)",
                "Circular hole: centre (0.65, 0.65) mm; radius 0.10 mm",
            ],
            "bc_lines": [
                "Bottom edge: vertical displacement fixed (u2 = 0)",
                "Top edge: horizontal displacement fixed (u1 = 0)",
                "Prescribed vertical displacement at top reference point",
                "Lower-left corner pin: horizontal displacement fixed",
            ],
            "loading": "Opening (Mode I) loading by prescribed vertical displacement",
            "init_detail": "notch-tip refined disc and thin hole annulus included",
        }
    if case_id == "case3":
        holes = [(float(v["x"]), float(v["y"]), float(v["r"])) for v in geom["voids"]]
        return {
            "plate": (x0, x1, y0, y1), "holes": holes,
            "slit": {"y": float(geom["slit_y"]), "root_x": float(geom.get("notch_root_x_mm", 10.0)),
                     "thickness": float(geom.get("slit_thickness_mm", 0.4))},
            "rp": tuple(float(v) for v in geom.get("rp_coords_mm", [20.0, 100.0])),
            "pin": None,
            "pin_hole": (20.0, 20.0, 5.0),
            "upper_pin": (20.0, 100.0, 5.0),
            "geom_lines": [
                "Plate: 65 mm wide × 120 mm high",
                "Open edge notch: 10 mm long, 0.4 mm wide at y = 70 mm",
                "Central hole: centre (36.5, 51) mm; radius 10 mm",
                "Pin holes: radius 5 mm at (20, 20) mm and (20, 100) mm",
            ],
            "bc_lines": [
                "Lower pin hole boundary: fixed in both directions (u1 = u2 = 0)",
                "Upper pin hole boundary: horizontal displacement fixed (u1 = 0)",
                "Vertical displacement prescribed at reference point (20, 100) mm",
            ],
            "loading": "Mixed-mode pin loading by prescribed vertical displacement",
            "init_detail": "notch-tip refined disc included",
        }
    if case_id == "case4":
        holes = [(0.15, 0.40, 0.10), (0.50, 0.55, 0.10), (0.85, 0.50, 0.10),
                 (0.30, 0.60, 0.05), (0.70, 0.60, 0.05), (0.40, 0.35, 0.05), (0.65, 0.35, 0.05)]
        return {
            "plate": (x0, x1, y0, y1), "holes": holes, "slit": None,
            "rp": (0.5, 1.0), "pin": (0.0, 0.0), "pin_hole": None, "upper_pin": None,
            "geom_lines": [
                "Plate: 1.0 mm wide × 1.0 mm high",
                "Seven circular holes:",
                "• 3 × radius 0.10 mm: (0.15, 0.40), (0.50, 0.55), (0.85, 0.50)",
                "• 4 × radius 0.05 mm: (0.30, 0.60), (0.70, 0.60),",
                "                             (0.40, 0.35), (0.65, 0.35) mm",
            ],
            "bc_lines": [
                "Bottom edge: vertical displacement fixed (u2 = 0)",
                "Top edge: horizontal displacement fixed (u1 = 0)",
                "Prescribed vertical displacement at top reference point",
                "Lower-left corner pin: horizontal displacement fixed",
            ],
            "loading": "Opening (Mode I) loading by prescribed vertical displacement",
            "init_detail": "hole annuli refined around all seven holes",
        }
    raise ValueError(case_id)


def _fmt_dim(v: float) -> str:
    return f"{v:.1f}" if abs(v - round(v)) < 1e-9 else f"{v:g}"


def dim_arrow(ax, p0, p1, text, text_offset=None, fontsize=FONT_SMALL):
    arr = FancyArrowPatch(p0, p1, arrowstyle="<->", mutation_scale=13, linewidth=1.2,
                          color="#333333", shrinkA=0, shrinkB=0, clip_on=False, zorder=10)
    ax.add_patch(arr)
    if text_offset is None:
        text_offset = (0.0, 0.0)
    ax.text(0.5 * (p0[0] + p1[0]) + text_offset[0], 0.5 * (p0[1] + p1[1]) + text_offset[1],
            text, ha="center", va="center", fontsize=fontsize, color=INK,
            bbox=dict(fc="white", ec="none", pad=0.6), zorder=11)


def render_geometry_frame(meta, out_path: Path):
    case_id = meta["case_id"]; g = geometry_spec(case_id, meta)
    fig, canvas = new_fig()
    add_header(fig, CASE_META[case_id]["title"], "Complete specimen geometry and boundary conditions")
    ax = fig.add_axes([0.045, 0.105, 0.58, 0.77])
    x0, x1, y0, y1 = g["plate"]; W = x1 - x0; H = y1 - y0
    ax.set_xlim(x0 - 0.17 * W, x1 + 0.19 * W + (0.003 * W if case_id == "case4" else 0))
    ax.set_ylim(y0 - 0.20 * H, y1 + 0.18 * H)
    ax.set_aspect("equal", adjustable="box"); ax.axis("off")
    ax.add_patch(Rectangle((x0, y0), W, H, facecolor="white", edgecolor=INK, linewidth=2.2, zorder=1))
    for cx, cy, rr in g["holes"]:
        ax.add_patch(Circle((cx, cy), rr, facecolor="white", edgecolor=INK, linewidth=1.8, zorder=4))
    if g["slit"] is not None:
        sy = g["slit"]["y"]; rx = g["slit"]["root_x"]; th = g["slit"]["thickness"]
        if th and th > 0:
            ax.add_patch(Rectangle((x0, sy - th / 2.0), rx - x0, th, facecolor="white", edgecolor=INK,
                                   linewidth=1.8, zorder=5))
        else:
            ax.plot([x0, rx], [sy, sy], color=INK, linewidth=2.6, solid_capstyle="butt", zorder=5)
    # dimension arrows
    dim_arrow(ax, (x0, y0), (x1, y0), f"width {_fmt_dim(W)} mm", text_offset=(0.0, -0.085 * H))
    dim_arrow(ax, (x1, y0), (x1, y1), f"height {_fmt_dim(H)} mm", text_offset=(0.115 * W, 0.0))
    # loading / BC annotations
    if case_id == "case3":
        rp = g["rp"]; up = g["upper_pin"]; lp = g["pin_hole"]
        ax.add_patch(FancyArrowPatch((rp[0], rp[1]), (rp[0], rp[1] + 0.115 * H), arrowstyle="-|>",
                                     mutation_scale=16, linewidth=1.7, color="#1f4e9c", zorder=12))
        ax.plot([rp[0]], [rp[1]], marker="o", markersize=6, color="#1f4e9c", zorder=13)
        ax.text(rp[0] + 0.025 * W, rp[1] + 0.055 * H, "Prescribed vertical\ndisplacement u2",
                fontsize=FONT_SMALL, color="#1f4e9c", ha="left", va="center")
        ax.text(rp[0], rp[1] - 0.065 * H, "upper pin:\nhorizontal restraint", fontsize=FONT_SMALL,
                ha="center", va="top", color=INK)
        ax.text(lp[0], lp[1] - 0.085 * H, "lower pin:\nfixed", fontsize=FONT_SMALL,
                ha="center", va="top", color=INK)
        # simple fixed-support hatches under lower pin
        for dx in (-3.5, -1.5, 0.5, 2.5):
            ax.plot([lp[0] + dx, lp[0] + dx - 1.5], [lp[1] - 5.2, lp[1] - 7.2], color="#333333", lw=1.1, clip_on=False)
        # central hole label inside the hole to avoid overlap with pin annotations
        ax.text(36.5, 51.0, "central hole", fontsize=FONT_SMALL, color="#333333",
                ha="center", va="center", zorder=8)
        ax.text(12.0, 74.0, "open edge notch", fontsize=FONT_SMALL, color="#333333", ha="left", va="center")
    else:
        rp = g["rp"]
        ax.add_patch(FancyArrowPatch((rp[0], rp[1]), (rp[0], rp[1] + 0.13 * H), arrowstyle="-|>",
                                     mutation_scale=15, linewidth=1.6, color="#1f4e9c", zorder=12))
        ax.plot([rp[0]], [rp[1]], marker="o", markersize=5.5, color="#1f4e9c", zorder=13)
        ax.text(rp[0], rp[1] + 0.155 * H, "prescribed vertical displacement u2",
                fontsize=FONT_SMALL, color="#1f4e9c", ha="center", va="bottom")
        # bottom vertical restraint hatch
        for i in range(9):
            xx = x0 + (i + 0.5) * W / 9.0
            ax.plot([xx, xx - 0.018 * W], [y0 - 0.004 * H, y0 - 0.032 * H], color="#333333", lw=1.0, clip_on=False)
        # top horizontal restraint symbol (details in the text panel)
        ax.plot([x0, x0 + 0.035 * W], [y1 + 0.004 * H, y1 + 0.004 * H], color="#333333", lw=1.2, clip_on=False)
        ax.add_patch(Circle((x0, y1), 0.008 * W, facecolor="white", edgecolor="#333333", linewidth=1.0, zorder=12))
        ax.plot([g["pin"][0]], [g["pin"][1]], marker="P", markersize=8, color="#333333", zorder=12)
        ax.text(g["pin"][0] + 0.022 * W, g["pin"][1] + 0.035 * H, "pin",
                fontsize=FONT_SMALL, color=INK, ha="left", va="bottom")
        if case_id == "case2":
            cx, cy, rr = g["holes"][0]
            ax.annotate("hole r = 0.10 mm", xy=(cx + 0.707 * rr, cy + 0.707 * rr),
                        xytext=(cx + 0.18 * W, cy + 0.18 * H), fontsize=FONT_SMALL, color="#333333",
                        arrowprops=dict(arrowstyle="-", lw=0.8, color="#333333"))
    # right-side plain-text panel
    xpanel = 0.655
    fig.text(xpanel, 0.855, "Geometry", fontsize=FONT_PANEL, fontweight="bold", color=INK, va="top")
    y = 0.805
    for ln in g["geom_lines"]:
        fig.text(xpanel, y, ln, fontsize=FONT_LABEL, color=INK, va="top")
        y -= 0.038 if len(ln) < 70 else 0.035
    y -= 0.015
    fig.text(xpanel, y, "Boundary conditions", fontsize=FONT_PANEL, fontweight="bold", color=INK, va="top")
    y -= 0.048
    for ln in g["bc_lines"]:
        fig.text(xpanel, y, "• " + ln, fontsize=FONT_LABEL, color=INK, va="top", wrap=True)
        y -= 0.044
    y -= 0.012
    fig.text(xpanel, y, "Loading", fontsize=FONT_PANEL, fontweight="bold", color=INK, va="top")
    y -= 0.048
    fig.text(xpanel, y, g["loading"], fontsize=FONT_LABEL, color=INK, va="top")
    save_fig(fig, canvas, out_path)


def render_initial_mesh_frame(meta, out_path: Path, donor_cache):
    case_id = meta["case_id"]; g = geometry_spec(case_id, meta)
    fig, canvas = new_fig()
    add_header(fig, CASE_META[case_id]["title"],
               f"Initial coarse mesh — {donor_cache['nphys']:,} elements  |  {g['init_detail']}")
    ax = fig.add_axes([0.25, 0.13, 0.50, 0.69])
    spatial_style(ax, meta)
    lc = LineCollection(donor_cache["segs"], colors=MESH_COLOR, linewidths=MESH_LW, antialiased=False)
    ax.add_collection(lc)
    ax.set_title("Initial coarse mesh", fontsize=FONT_PANEL, pad=10)
    save_fig(fig, canvas, out_path)


def draw_rf_frame(ax, meta, idx, final=False):
    curve = meta["curve"]; end_idx = meta["step_end_idx"][idx]
    rows = meta["rows"]; row = rows[idx]
    xs = [p[0] for p in curve[:end_idx + 1]]
    ys = [p[1] for p in curve[:end_idx + 1]]
    ax.plot(xs, ys, color=RF_COLOR, linewidth=2.1, solid_capstyle="round", solid_joinstyle="round", zorder=3)
    ax.plot([row["u2_end_mm"]], [row["rf2_end_kN"]], marker="o", markersize=11,
            markerfacecolor=RF_CURRENT, markeredgecolor="white", markeredgewidth=1.4, zorder=6)
    ax.set_xlim(*meta["xlim"]); ax.set_ylim(*meta["ylim"])
    ax.grid(True, color=GRID_COLOR, linestyle=":", linewidth=0.7, alpha=0.8)
    ax.set_xlabel("Prescribed displacement u2 (mm)", fontsize=FONT_LABEL)
    ax.set_ylabel("Reaction force RF2 (kN)", fontsize=FONT_LABEL)
    ax.set_title("Reaction force-displacement", fontsize=FONT_PANEL, pad=10)
    ax.tick_params(labelsize=FONT_TICK)
    for s in ax.spines.values():
        s.set_linewidth(1.0); s.set_color(INK)
    txt = f"Accepted step {row['cycle']} of {len(rows)}\nu2 = {row['u2_end_mm']:.6f} mm\nRF2 = {row['rf2_end_kN']:.6f} kN"
    ax.text(0.035, 0.965, txt, transform=ax.transAxes, ha="left", va="top", fontsize=FONT_SMALL,
            color=INK, bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="#bdbdbd", lw=0.8, alpha=0.96), zorder=8)


def render_step_frame(meta, idx, out_path: Path, final=False):
    case_id = meta["case_id"]
    row = meta["rows"][idx]
    sp = meta["snapshots"][idx]
    s, polys, dvals, segs = load_snapshot(sp)
    assert int(s.get("cycle", -1)) == row["cycle"], (case_id, idx, s.get("cycle"), row["cycle"])
    elems = len(polys)
    assert elems == row["elems"], (case_id, row["cycle"], elems, row["elems"])
    assert 0.0 <= float(np.min(dvals)) and float(np.max(dvals)) <= 1.0 + 1e-9, (case_id, row["cycle"], float(np.min(dvals)), float(np.max(dvals)))
    fig, canvas = new_fig()
    sub = (f"Accepted remeshing step {row['cycle']} of {len(meta['rows'])}   ·   "
           f"u2 = {row['u2_end_mm']:.6f} mm   ·   RF2 = {row['rf2_end_kN']:.6f} kN")
    add_header(fig, CASE_META[case_id]["title"], sub)

    ax_rf = fig.add_axes(RF_POS)
    draw_rf_frame(ax_rf, meta, idx, final=final)

    ax_mesh = fig.add_axes(MESH_POS)
    spatial_style(ax_mesh, meta)
    lc = LineCollection(segs, colors=MESH_COLOR, linewidths=MESH_LW, antialiased=False)
    ax_mesh.add_collection(lc)
    ax_mesh.set_title("Adaptive mesh", fontsize=FONT_PANEL, pad=10)

    ax_dmg = fig.add_axes(DMG_POS)
    spatial_style(ax_dmg, meta)
    pc = PolyCollection(polys, array=dvals, cmap=DAMAGE_CMAP, norm=Normalize(vmin=0.0, vmax=1.0),
                        edgecolors="none", linewidths=0.0, antialiased=False)
    ax_dmg.add_collection(pc)
    ax_dmg.set_title("Phase-field damage", fontsize=FONT_PANEL, pad=10)

    cax = fig.add_axes(CBAR_POS)
    cb = fig.colorbar(pc, cax=cax)
    cb.set_ticks(CBAR_TICKS)
    cb.ax.tick_params(labelsize=FONT_TICK)
    cb.set_label("Phase-field damage, d", fontsize=FONT_LABEL)

    if final:
        t = meta["terminal"]
        status = (f"Complete fracture reached at cycle {meta['first_severed_cycle']} (RF2 ≤ 5% of peak)"
                  if meta["first_severed_cycle"] is not None else "Complete fracture not reached")
        line1 = (f"Final displacement u2 = {t['u2_end_mm']:.6f} mm   ·   "
                 f"Final reaction force RF2 = {t['rf2_end_kN']:.6f} kN   ·   "
                 f"Terminal force = {t['rf2_pct_of_peak']:.3f}% of peak")
        line2 = (f"Final elements = {t['elems']:,} (maximum {meta['elems_max']:,})   ·   {status}")
        fig.text(0.5, 0.083, line1 + "\n" + line2, ha="center", va="center", fontsize=13.0,
                 color=INK, linespacing=1.35,
                 bbox=dict(boxstyle="round,pad=0.55", fc="#f7f7f7", ec="#bdbdbd", lw=0.9))
    save_fig(fig, canvas, out_path)


def make_case_video(case_id, log):
    meta = load_accepted_and_donor(case_id)
    num = CASE_META[case_id]["num"]
    vdir = WORK / f"frames_case{num}"
    if vdir.exists():
        shutil.rmtree(vdir)
    vdir.mkdir(parents=True)
    donor_nodes, donor_segs, donor_nphys = donor_mesh_arrays(meta["donor_deck"], meta["config"])
    donor_cache = {"nphys": donor_nphys, "segs": donor_segs}
    geo_p = vdir / "geometry.png"
    init_p = vdir / "initial_mesh.png"
    render_geometry_frame(meta, geo_p)
    render_initial_mesh_frame(meta, init_p, donor_cache)
    main_ps = []
    for idx, row in enumerate(meta["rows"]):
        p = vdir / f"step_{row['cycle']:02d}.png"
        render_step_frame(meta, idx, p, final=False)
        main_ps.append(p)
        if (idx + 1) % 5 == 0 or idx + 1 == len(meta["rows"]):
            log(f"Case {num}: rendered step {idx+1}/{len(meta['rows'])}")
    final_p = vdir / "final.png"
    render_step_frame(meta, len(meta["rows"]) - 1, final_p, final=True)

    # Assemble fixed-timing sequence at 2 fps: geometry 3.0s, initial mesh 2.5s,
    # every accepted step 0.5s, final 3.0s.
    seq = WORK / f"seq_case{num}"
    if seq.exists():
        shutil.rmtree(seq)
    seq.mkdir(parents=True)
    order = []
    order += [geo_p] * int(round(DUR_GEOM * FPS))
    order += [init_p] * int(round(DUR_INIT * FPS))
    order += main_ps[:]
    order += [final_p] * int(round(DUR_FINAL * FPS))
    for i, src in enumerate(order, start=1):
        shutil.copyfile(src, seq / f"frame_{i:04d}.png")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mp4 = OUT_DIR / f"Case{num}_{case_id}_adaptive_remeshing.mp4"
    ff = subprocess.run([
        "ffmpeg", "-y", "-framerate", str(FPS), "-i", str(seq / "frame_%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium",
        "-movflags", "+faststart", str(mp4),
    ], capture_output=True, text=True)
    if ff.returncode != 0:
        raise RuntimeError(f"ffmpeg failed for {case_id}: {ff.stderr[-3000:]}")
    # representative frames extracted from the actual encoded MP4
    REP_DIR.mkdir(parents=True, exist_ok=True)
    duration = len(order) / float(FPS)
    n_geo = int(round(DUR_GEOM * FPS))
    n_init = int(round(DUR_INIT * FPS))
    n_steps = len(main_ps)
    main_start = n_geo + n_init
    mid_step = max(0, (n_steps - 1) // 2)
    reps = {
        "begin_geometry": (2, "Case%d_begin_geometry.png" % num),
        "begin_initial_mesh": (n_geo + 2, "Case%d_begin_initial_mesh.png" % num),
        "middle": (main_start + mid_step,
                   "Case%d_middle_step%02d.png" % (num, meta["rows"][mid_step]["cycle"])),
        "end_final": (main_start + n_steps + 2, "Case%d_end_final.png" % num),
    }
    rep_info = {}
    for key, (frame_idx, fname) in reps.items():
        rp = REP_DIR / fname
        ff2 = subprocess.run([
            "ffmpeg", "-y", "-i", str(mp4),
            "-vf", f"select=eq(n\\,{frame_idx})", "-fps_mode", "passthrough", "-frames:v", "1",
            "-update", "1", str(rp),
        ], capture_output=True, text=True)
        if ff2.returncode != 0 or not rp.is_file():
            raise RuntimeError(f"representative frame extract failed {case_id} {key}: {ff2.stderr[-1000:]}")
        rep_info[key] = {"path": str(rp.relative_to(ROOT)).replace("\\", "/"),
                         "sha256": sha(rp), "frame_index_0based": frame_idx,
                         "time_sec": round(frame_idx / float(FPS), 3)}
    # ffprobe verification
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
        "-show_entries", "stream=width,height,nb_read_frames,r_frame_rate,duration,codec_name",
        "-show_entries", "format=duration", "-of", "json", str(mp4),
    ], capture_output=True, text=True)
    if probe.returncode != 0:
        raise RuntimeError(f"ffprobe failed {case_id}: {probe.stderr}")
    pj = json.loads(probe.stdout)
    st = pj["streams"][0]
    assert int(st["width"]) == 1920 and int(st["height"]) == 1080, st
    assert int(st["nb_read_frames"]) == len(order), (case_id, st["nb_read_frames"], len(order))
    assert abs(float(pj["format"]["duration"]) - duration) < 0.11, (case_id, pj["format"]["duration"], duration)
    result = {
        "case_id": case_id, "case_number": num, "title": CASE_META[case_id]["title"],
        "mp4_path": str(mp4.relative_to(ROOT)).replace("\\", "/"),
        "mp4_bytes": mp4.stat().st_size, "mp4_sha256": sha(mp4),
        "resolution": "1920x1080", "fps": FPS, "frame_count": len(order),
        "duration_sec": round(len(order) / float(FPS), 3),
        "ffprobe": st,
        "timing_rule": "2 fps: geometry 3.0 s (6 frames), initial coarse mesh 2.5 s (5 frames), each accepted remeshing step 0.5 s (1 frame), final completed view 3.0 s (6 frames).",
        "accepted_steps": len(meta["rows"]), "accepted_cycles": [1, len(meta["rows"])],
        "peak_rf2_kN": meta["peak"], "peak_u2_mm": max(meta["rows"], key=lambda r: r["rf2_end_kN"])["u2_end_mm"],
        "terminal_rf2_kN": meta["terminal"]["rf2_end_kN"],
        "terminal_pct_of_peak": meta["terminal"]["rf2_pct_of_peak"],
        "terminal_u2_mm": meta["terminal"]["u2_end_mm"],
        "complete_fracture": meta["first_severed_cycle"] is not None,
        "complete_fracture_first_cycle": meta["first_severed_cycle"],
        "element_count_range": [meta["elems_min"], meta["elems_max"]],
        "final_element_count": meta["terminal"]["elems"],
        "donor_mesh_elements": donor_nphys,
        "donor_deck": str(meta["donor_deck"].relative_to(ROOT)).replace("\\", "/"),
        "donor_deck_sha256": sha(meta["donor_deck"]),
        "config_source": str(meta["config_source"].relative_to(ROOT)).replace("\\", "/"),
        "config_source_sha256": meta["config_sha256"],
        "donor_curve_sources": meta["donor_sources"],
        "accepted_rows_sources": meta["row_sources"],
        "missing_frames": [],
        "snapshots": [
            {"cycle": r["cycle"], "attempt_id": r["attempt_id"], "snapshot_path": str(p.relative_to(ROOT)).replace("\\", "/") if str(p).lower().startswith(str(ROOT).lower()) else str(p),
             "snapshot_sha256": sha(p), "u2_end_mm": r["u2_end_mm"], "rf2_end_kN": r["rf2_end_kN"], "elems": r["elems"]}
            for r, p in zip(meta["rows"], meta["snapshots"])
        ],
        "rf_u_polyline_points": len(meta["curve"]),
        "rf_u_starts_at_origin": abs(meta["curve"][0][0]) < 1e-15 and abs(meta["curve"][0][1]) < 1e-15,
        "hold_end_points_from_recorded_jump": True,
        "representative_frames": rep_info,
        "work_frames_geometry": str(geo_p),
        "work_frames_initial_mesh": str(init_p),
    }
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="case1,case2,case3,case4")
    args = ap.parse_args()
    wanted = [c.strip() for c in args.cases.split(",") if c.strip()]
    def log(s):
        print(s, flush=True)
    outs = {}
    for cid in wanted:
        log(f"=== rendering {cid} ===")
        outs[cid] = make_case_video(cid, log)
    manifest_path = OUT_DIR / "PROFESSOR_VIDEOS_MANIFEST_20261225.json"
    if manifest_path.is_file() and len(wanted) < 4:
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        old.get("cases", {}).update(outs)
        out = old
    else:
        out = {"schema": "PROFESSOR_READY_ADAPTIVE_REMESHING_VIDEOS_V1", "date": "2026-12-25",
               "model_used": "Command Code coordinator; Matplotlib/Pillow/ffmpeg authentic frame rendering.",
               "style": {
                   "canvas": "1920x1080 white background; identical fonts, margins, column widths everywhere",
                   "titles": ["Reaction force-displacement", "Adaptive mesh", "Phase-field damage"],
                   "rf_curve": "authentic donor increments + accepted steps + recorded Step-1 hold-end drops; no smoothing; fixed axes per case",
                   "mesh": f"line colour {MESH_COLOR}, linewidth {MESH_LW}",
                   "damage": f"cmap {DAMAGE_CMAP}, fixed range 0 to 1, ticks 0.0,0.2,0.4,0.6,0.8,1.0, label 'Phase-field damage, d'",
                   "timing": "2 fps; 3.0s geometry, 2.5s initial coarse mesh, 0.5s per accepted remeshing step, 3.0s final frame",
               }, "cases": outs}
    manifest_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: {kk: v[kk] for kk in ("mp4_path", "duration_sec", "frame_count", "peak_rf2_kN",
                                               "terminal_pct_of_peak", "complete_fracture_first_cycle",
                                               "element_count_range", "final_element_count", "donor_mesh_elements")}
                      for k, v in out["cases"].items()}, indent=2))


if __name__ == "__main__":
    main()
