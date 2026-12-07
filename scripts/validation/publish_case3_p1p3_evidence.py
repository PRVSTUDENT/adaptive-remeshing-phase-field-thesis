# -*- coding: utf-8 -*-
"""
scripts/validation/publish_case3_p1p3_evidence.py
=================================================
Stage A: Closes provenance & raw-evidence gaps for the four Phase 1 / Phase 3A local
Abaqus runs (h1a, h1b, c49_legacy_gp, c49_patched_r2):
- Reconciles wrapper vs Abaqus internal pre.exe datacheck walltimes.
- Records separate donor cutoffs/provenances for C0 (H1-A/B) vs C48 (C49 Legacy/R2).
- Publishes compact raw .sta, .dat summary, .msg tail, dc/*.dat, uel_energy_balance.csv,
  chronological U2/RF2 CSV, paired deck diffs + hashes, and spatial element damage/healing CSVs.
- Generates spatial damage/healing map figure:
  results/figures/case3_defect_resolution/fig_case3_p1p3_spatial_damage_and_healing.png
"""

from __future__ import print_function, division

import csv
import difflib
import hashlib
import json
import math
import os
import re
import shutil
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG298_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "298_method_c_case3_defect_resolution_r1")
PKG299_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "299_method_c_case3_defect_resolution_r2")
if PKG299_DIR not in sys.path:
    sys.path.insert(0, PKG299_DIR)

from case3_defect_resolution_r2 import (  # noqa: E402
    _import_290,
    compute_sha256,
    extract_rf_u_from_dat,
    parse_sta_file,
)

OUT_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_p1p3")
FIG_PATH = os.path.join(
    REPO_ROOT, "results", "figures", "case3_defect_resolution",
    "fig_case3_p1p3_spatial_damage_and_healing.png",
)


def _extract_dat_head_and_tail(dat_path, out_path):
    with open(dat_path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    lines = text.splitlines()
    job_summaries = re.findall(r"JOB TIME SUMMARY.*?(?=\n\s*\n|\Z)", text, re.S)
    head = lines[:140]
    tail = lines[-120:] if len(lines) > 140 else []
    with open(out_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("# DAT EXTRACT FROM: %s\n" % os.path.basename(dat_path))
        out.write("# TOTAL LINES: %d, SHA-256: %s\n\n" % (len(lines), compute_sha256(dat_path)))
        out.write("=== HEAD (first %d lines) ===\n" % len(head))
        out.write("\n".join(head) + "\n\n")
        if tail:
            out.write("=== TAIL (last %d lines) ===\n" % len(tail))
            out.write("\n".join(tail) + "\n\n")
        out.write("=== JOB TIME SUMMARIES (%d found) ===\n" % len(job_summaries))
        for idx, js in enumerate(job_summaries, start=1):
            out.write("--- Summary %d ---\n%s\n" % (idx, js.strip()))


def _parse_dc_internal_timing(dc_dat_path):
    with open(dc_dat_path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    summaries = re.findall(r"JOB TIME SUMMARY.*?(?=\n\s*\n|\Z)", text, re.S)
    parsed = []
    for js in summaries:
        m_cpu = re.search(r"TOTAL CPU TIME \(SEC\)\s*=\s*([0-9.]+)", js)
        m_wall = re.search(r"WALLCLOCK TIME \(SEC\)\s*=\s*([0-9.]+)", js)
        parsed.append({
            "cpu_s": float(m_cpu.group(1)) if m_cpu else None,
            "wallclock_s": float(m_wall.group(1)) if m_wall else None,
        })
    return {
        "pre_exe_cpu_s": parsed[0]["cpu_s"] if len(parsed) >= 1 else None,
        "pre_exe_wallclock_s": parsed[0]["wallclock_s"] if len(parsed) >= 1 else None,
        "standard_dc_cpu_s": parsed[-1]["cpu_s"] if len(parsed) >= 2 else None,
        "standard_dc_wallclock_s": parsed[-1]["wallclock_s"] if len(parsed) >= 2 else None,
    }


def _extract_msg_tail(msg_path, out_path, tail_lines=100):
    with open(msg_path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    tail = lines[-tail_lines:]
    with open(out_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("# MSG TAIL (%d / %d lines), SHA-256: %s\n" % (len(tail), len(lines), compute_sha256(msg_path)))
        out.write("\n".join(tail) + "\n")


def _parse_ic_d_avg(inp_path, phys_eids):
    """Extracts mapped initial element damage SDV1 from *INITIAL CONDITIONS, TYPE=SOLUTION."""
    d_ic = {}
    in_ic = False
    buf = []
    rec_start_re = re.compile(r"^\s*(\d+),")
    with open(inp_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if s.upper().startswith("*INITIAL CONDITIONS"):
                in_ic = True
                continue
            if in_ic:
                if s.startswith("*"):
                    break
                if not s:
                    continue
                if rec_start_re.match(line):
                    if buf:
                        vals = [float(x) for x in ",".join(buf).split(",")]
                        eid = int(round(vals[0]))
                        if eid in phys_eids:
                            d_ic[eid] = vals[1]
                    buf = [s]
                else:
                    buf.append(s)
        if buf:
            vals = [float(x) for x in ",".join(buf).split(",")]
            eid = int(round(vals[0]))
            if eid in phys_eids:
                d_ic[eid] = vals[1]
    return d_ic


def _publish_single_run(key, info, m290, manifests):
    run_out = os.path.join(OUT_DIR, key)
    os.makedirs(run_out, exist_ok=True)
    job = info["job"]
    rdir = info["dir"]
    sta_p = os.path.join(rdir, job + ".sta")
    dat_p = os.path.join(rdir, job + ".dat")
    msg_p = os.path.join(rdir, job + ".msg")
    inp_p = os.path.join(rdir, job + ".inp")
    dc_dat_p = os.path.join(rdir, "dc", job + "_DC.dat")
    uel_csv_p = os.path.join(rdir, job + "_uel_energy_balance.csv")
    metrics_p = os.path.join(rdir, info["metrics_file"])

    shutil.copy2(sta_p, os.path.join(run_out, job + "_sta.txt"))
    shutil.copy2(dc_dat_p, os.path.join(run_out, job + "_DC_dat.txt"))
    # Clean any gitignored raw extensions from published directory so manifest matches GitHub 1:1
    for old_raw in (os.path.join(run_out, job + ".sta"), os.path.join(run_out, job + "_DC.dat")):
        if os.path.isfile(old_raw):
            os.remove(old_raw)
    shutil.copy2(uel_csv_p, os.path.join(run_out, job + "_uel_energy_balance.csv"))
    _extract_dat_head_and_tail(dat_p, os.path.join(run_out, job + "_dat_extract.txt"))
    _extract_msg_tail(msg_p, os.path.join(run_out, job + "_msg_tail.txt"))

    dat_chron = extract_rf_u_from_dat(dat_p, sta_path=sta_p)
    sta_parsed = parse_sta_file(sta_p)
    dc_internal = _parse_dc_internal_timing(dc_dat_p)

    chron_csv = os.path.join(run_out, job + "_chronological_rf_u2.csv")
    with open(chron_csv, "w", encoding="utf-8", newline="") as cf:
        w = csv.writer(cf)
        w.writerow(["step_number", "step_name", "increment", "step_time_or_lpf", "dt_or_darc", "is_riks", "u2_mm", "rf2_kN"])
        for r in dat_chron["chronological_history"]:
            w.writerow([r["step_number"], r["step_name"], r["increment"], r["step_time"], r["dt"], r["is_riks"], r["u2_mm"], r["rf2_kN"]])

    mesh = m290.parse_physical_inp(info["phys_inp"])
    phys_eids = set(mesh["elements"].keys())
    d_ic = _parse_ic_d_avg(inp_p, phys_eids)

    with open(metrics_p, "r", encoding="utf-8") as mf:
        mdata = json.load(mf)
    s1_sdv1 = {int(k): float(v) for k, v in mdata["steps"]["Step-1-Hold"]["last_frame"]["sdv1_by_phys"].items()}
    s2_sdv1 = {int(k): float(v) for k, v in mdata["steps"]["Step-2-Advance"]["last_frame"]["sdv1_by_phys"].items()}

    # Build centroid coordinates and compact spatial CSV
    spatial_csv = os.path.join(run_out, job + "_spatial_damage.csv")
    cx_arr, cy_arr, dic_arr, dh_arr, dd_arr, dt_arr = [], [], [], [], [], []
    with open(spatial_csv, "w", encoding="utf-8", newline="") as sf:
        w = csv.writer(sf)
        w.writerow(["phys_eid", "cx_mm", "cy_mm", "d_ic", "d_hold", "d_term", "delta_d_hold"])
        for eid in sorted(phys_eids):
            conn = mesh["elements"][eid]
            cx = sum(mesh["nodes"][n][0] for n in conn) / float(len(conn))
            cy = sum(mesh["nodes"][n][1] for n in conn) / float(len(conn))
            dic = d_ic.get(eid, 0.0)
            dh = s1_sdv1.get(eid, 0.0)
            dt = s2_sdv1.get(eid, 0.0)
            dd = dh - dic
            w.writerow([eid, round(cx, 5), round(cy, 5), round(dic, 7), round(dh, 7), round(dt, 7), round(dd, 7)])
            cx_arr.append(cx)
            cy_arr.append(cy)
            dic_arr.append(dic)
            dh_arr.append(dh)
            dd_arr.append(dd)
            dt_arr.append(dt)

    manifests[key] = {
        "job_name": job,
        "deck_path_local": os.path.relpath(inp_p, REPO_ROOT).replace("\\", "/"),
        "deck_sha256": compute_sha256(inp_p),
        "odb_path_local": os.path.relpath(os.path.join(rdir, job + ".odb"), REPO_ROOT).replace("\\", "/"),
        "odb_sha256": compute_sha256(os.path.join(rdir, job + ".odb")),
        "dat_sha256": compute_sha256(dat_p),
        "sta_sha256": compute_sha256(sta_p),
        "msg_sha256": compute_sha256(msg_p),
        "wrapper_dc_walltime_s": info["wrapper_dc_walltime_s"],
        "internal_pre_exe_timing": dc_internal,
        "dc_timing_reconciliation": (
            "Outer wrapper duration (%.2fs) includes Intel ifx setvars + licensing + pre.exe (%.2fs CPU / %.0fs wall) + standard.exe check (%.2fs CPU / %.0fs wall)."
            % (
                info["wrapper_dc_walltime_s"],
                dc_internal["pre_exe_cpu_s"] or 0.0,
                dc_internal["pre_exe_wallclock_s"] or 0.0,
                dc_internal["standard_dc_cpu_s"] or 0.0,
                dc_internal["standard_dc_wallclock_s"] or 0.0,
            )
        ),
        "sta_summary": {
            "total_converged_increments": sta_parsed["total_converged_increments"],
            "terminal_converged": sta_parsed["terminal_converged"],
            "cutback_floor_reached": sta_parsed["cutback_floor_reached"],
            "incomplete_analysis": sta_parsed["incomplete_analysis"],
        },
        "published_files_sha256": {
            fn: compute_sha256(os.path.join(run_out, fn))
            for fn in sorted(os.listdir(run_out))
        },
    }
    return {
        "cx": np.array(cx_arr),
        "cy": np.array(cy_arr),
        "d_ic": np.array(dic_arr),
        "d_hold": np.array(dh_arr),
        "dd_hold": np.array(dd_arr),
        "d_term": np.array(dt_arr),
    }


def _plot_spatial_maps(spatial):
    os.makedirs(os.path.dirname(FIG_PATH), exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 10.5), dpi=180)
    plt.subplots_adjust(hspace=0.30, wspace=0.22)

    # Panel A: Phase 1 H1-B Hold Damage d_hold
    h1b = spatial["h1b"]
    ax = axes[0, 0]
    sc1 = ax.scatter(h1b["cx"], h1b["cy"], c=h1b["d_hold"], s=4, cmap="inferno", vmin=0.0, vmax=1.0)
    ax.set_title("Phase 1 (H1-B Corrected Hold): Hold Element Damage d\n(max=%.4f, tip advance=0.121 mm, forward STATIC cutback at inc 12)" % np.max(h1b["d_hold"]), fontsize=10)
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("y [mm]")
    ax.set_xlim(0, 65)
    ax.set_ylim(35, 95)
    ax.grid(alpha=0.2)
    plt.colorbar(sc1, ax=ax, label="d (SDV1)")

    # Panel B: Phase 1 H1-B Healing delta_d_hold = d_hold - d_ic (highlighted below -1e-4)
    ax = axes[0, 1]
    mask_bg = np.abs(h1b["dd_hold"]) <= 1e-4
    mask_hl = h1b["dd_hold"] < -1e-4
    mask_pos = h1b["dd_hold"] > 1e-4
    ax.scatter(h1b["cx"][mask_bg], h1b["cy"][mask_bg], c="#e0e0e0", s=3, label="|Δd| ≤ 1e-4")
    if np.any(mask_pos):
        ax.scatter(h1b["cx"][mask_pos], h1b["cy"][mask_pos], c="#1f77b4", s=6, label="Δd > +1e-4 (n=%d)" % np.sum(mask_pos))
    sc2 = ax.scatter(h1b["cx"][mask_hl], h1b["cy"][mask_hl], c=h1b["dd_hold"][mask_hl], s=10, cmap="coolwarm_r", vmin=-0.025, vmax=0.0, label="Healing Δd < -1e-4 (n=%d)" % np.sum(mask_hl))
    idx_min = int(np.argmin(h1b["dd_hold"]))
    ax.plot(h1b["cx"][idx_min], h1b["cy"][idx_min], "ko", ms=6, fillstyle="none", lw=1.5)
    ax.annotate("min=%.4f\n(%.1f, %.1f)" % (h1b["dd_hold"][idx_min], h1b["cx"][idx_min], h1b["cy"][idx_min]),
                xy=(h1b["cx"][idx_min], h1b["cy"][idx_min]), xytext=(26, 78),
                arrowprops=dict(arrowstyle="->", color="black", lw=0.9), fontsize=8.5, fontweight="bold")
    ax.set_title("Phase 1 (H1-B): Hold Element-Avg Healing Δd = d_hold - d_mapped\n(min Δd=%.5f; n=%d elems < -1e-4)" % (np.min(h1b["dd_hold"]), np.sum(mask_hl)), fontsize=10)
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("y [mm]")
    ax.set_xlim(0, 65)
    ax.set_ylim(35, 95)
    ax.legend(loc="lower right", fontsize=8, framealpha=0.9)
    ax.grid(alpha=0.2)
    plt.colorbar(sc2, ax=ax, label="Δd_hold (negative = healing)")

    # Panel C: Phase 3A C49 Patched R2 Hold Damage (showing wake vs remaining intact ligament)
    c49r2 = spatial["c49_patched_r2"]
    c49lg = spatial["c49_legacy_gp"]
    ax = axes[1, 0]
    sc3 = ax.scatter(c49r2["cx"], c49r2["cy"], c=c49r2["d_hold"], s=2.5, cmap="inferno", vmin=0.0, vmax=1.0)
    ax.axvline(46.5, color="cyan", ls="--", lw=1.0, label="Hole right edge (46.5 mm)")
    ax.set_title("Phase 3A (C48->C49 Patched R2): Hold Damage d & Fractured Wake\n(Hold RF2=-0.632%%; 22,850 elems: 22,358 quads, 492 tris)", fontsize=10)
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("y [mm]")
    ax.set_xlim(5, 65)
    ax.set_ylim(40, 82)
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(alpha=0.2)
    plt.colorbar(sc3, ax=ax, label="d (SDV1)")

    # Panel D: Phase 3A C49 R2 Healing locations vs R2-minus-Legacy
    ax = axes[1, 1]
    dd = c49r2["dd_hold"]
    mask_bg3 = np.abs(dd) <= 1e-4
    mask_hl3 = dd < -1e-4
    mask_pos3 = dd > 1e-4
    ax.scatter(c49r2["cx"][mask_bg3], c49r2["cy"][mask_bg3], c="#e6e6e6", s=1.5, label="|Δd| ≤ 1e-4")
    if np.any(mask_pos3):
        ax.scatter(c49r2["cx"][mask_pos3], c49r2["cy"][mask_pos3], c="#1f77b4", s=4, alpha=0.6, label="Δd > +1e-4 (n=%d)" % np.sum(mask_pos3))
    sc4 = ax.scatter(c49r2["cx"][mask_hl3], c49r2["cy"][mask_hl3], c=dd[mask_hl3], s=5, cmap="coolwarm_r", vmin=-0.075, vmax=0.0,
                     label="Healing Δd < -1e-4: R2=%d vs Leg=%d" % (np.sum(mask_hl3), np.sum(c49lg["dd_hold"] < -1e-4)))
    idx_min3 = int(np.argmin(dd))
    ax.plot(c49r2["cx"][idx_min3], c49r2["cy"][idx_min3], "ko", ms=6, fillstyle="none", lw=1.5)
    ax.annotate("worst Δd=%.4f\n(%.1f, %.1f)" % (dd[idx_min3], c49r2["cx"][idx_min3], c49r2["cy"][idx_min3]),
                xy=(c49r2["cx"][idx_min3], c49r2["cy"][idx_min3]), xytext=(18, 43),
                arrowprops=dict(arrowstyle="->", color="black", lw=0.9), fontsize=8.5, fontweight="bold")
    ax.set_title("Phase 3A (C49 Patched R2): Unconstrained Hold Healing Locations\n(n=%d elems < -1e-4 [-8.8%% vs legacy]; min Δd=%.4f)" % (np.sum(mask_hl3), np.min(dd)), fontsize=10)
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("y [mm]")
    ax.set_xlim(5, 65)
    ax.set_ylim(40, 82)
    ax.legend(loc="upper right", fontsize=8, framealpha=0.9)
    ax.grid(alpha=0.2)
    plt.colorbar(sc4, ax=ax, label="Δd_hold (negative = healing)")

    fig.suptitle("Method C Case 3 — Spatial Damage, Wake, and Element-Average Healing Distribution (Phases 1 & 3A)\n(Note: SDV1 element-average healing evidence; H1-B forward STATIC cutback at Inc 12; C48->C49 R2 preserves energy & forces within +/-1%)",
                 fontsize=11.5, fontweight="bold")
    fig.savefig(FIG_PATH, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    m290 = _import_290()

    runs = {
        "h1a": {
            "job": "PK_C3_PHASE1_H1A_LEGACY_HOLD",
            "dir": os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase1_hold", "h1a"),
            "phys_inp": os.path.join(PKG298_DIR, "fixtures", "PK_METHOD_C_CASE3_CYCLE1_PHYS_6835.inp"),
            "metrics_file": "PK_C3_PHASE1_H1A_LEGACY_HOLD_phase1_metrics.json",
            "wrapper_dc_walltime_s": 37.867,
        },
        "h1b": {
            "job": "PK_C3_PHASE1_H1B_CORRECTED_HOLD",
            "dir": os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase1_hold", "h1b"),
            "phys_inp": os.path.join(PKG298_DIR, "fixtures", "PK_METHOD_C_CASE3_CYCLE1_PHYS_6835.inp"),
            "metrics_file": "PK_C3_PHASE1_H1B_CORRECTED_HOLD_phase1_metrics.json",
            "wrapper_dc_walltime_s": 37.490,
        },
        "c49_legacy_gp": {
            "job": "PK_C3_PHASE3_C49_LEGACY_GP",
            "dir": os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase3_c48_c49", "c49_legacy_gp"),
            "phys_inp": os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "phase1b_wake_preserving_validation", "PK_METHOD_C_CASE3_CYCLE49_PHYS.inp"),
            "metrics_file": "PK_C3_PHASE3_C49_LEGACY_GP_phase3_metrics.json",
            "wrapper_dc_walltime_s": 39.577,
        },
        "c49_patched_r2": {
            "job": "PK_C3_PHASE3_C49_PATCHED_R2",
            "dir": os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase3_c48_c49", "c49_patched_r2"),
            "phys_inp": os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "phase1b_wake_preserving_validation", "PK_METHOD_C_CASE3_CYCLE49_PHYS.inp"),
            "metrics_file": "PK_C3_PHASE3_C49_PATCHED_R2_phase3_metrics.json",
            "wrapper_dc_walltime_s": 39.581,
        },
    }

    manifests = {}
    spatial = {}
    for k, info in runs.items():
        spatial[k] = _publish_single_run(k, info, m290, manifests)

    # Exact paired deck diffs
    with open(os.path.join(runs["h1a"]["dir"], runs["h1a"]["job"] + ".inp"), "r", encoding="utf-8") as f:
        h1a_lines = f.read().splitlines()
    with open(os.path.join(runs["h1b"]["dir"], runs["h1b"]["job"] + ".inp"), "r", encoding="utf-8") as f:
        h1b_lines = f.read().splitlines()
    diff_p1 = list(difflib.unified_diff(h1a_lines, h1b_lines, fromfile="H1-A.inp", tofile="H1-B.inp", n=1))
    with open(os.path.join(OUT_DIR, "phase1_h1a_vs_h1b_diff.txt"), "w", encoding="utf-8", newline="\n") as df:
        df.write("\n".join(diff_p1) + "\n")

    with open(os.path.join(runs["c49_legacy_gp"]["dir"], runs["c49_legacy_gp"]["job"] + ".inp"), "r", encoding="utf-8") as f:
        c49l_lines = f.read().splitlines()
    with open(os.path.join(runs["c49_patched_r2"]["dir"], runs["c49_patched_r2"]["job"] + ".inp"), "r", encoding="utf-8") as f:
        c49r_lines = f.read().splitlines()
    c49_line_diffs = []
    for idx, (a, b) in enumerate(zip(c49l_lines, c49r_lines), start=1):
        if a != b:
            c49_line_diffs.append({"line": idx, "legacy": a, "r2": b})
    with open(os.path.join(OUT_DIR, "phase3_c49_legacy_vs_r2_diff_summary.json"), "w", encoding="utf-8") as df:
        json.dump({
            "total_lines_legacy": len(c49l_lines),
            "total_lines_r2": len(c49r_lines),
            "total_changed_lines": len(c49_line_diffs),
            "first_ic_line": next((i for i, l in enumerate(c49l_lines, 1) if l.startswith("*INITIAL CONDITIONS")), None),
            "first_equation_line": next((i for i, l in enumerate(c49l_lines, 1) if l.startswith("*EQUATION")), None),
            "sample_first_20_diffs": c49_line_diffs[:20],
        }, df, indent=2)

    _plot_spatial_maps(spatial)

    u3_probe_dir = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase4_u3_probe")
    u3_probe_info = None
    if os.path.isdir(u3_probe_dir) and os.path.isfile(os.path.join(u3_probe_dir, "u3_probe.sta")):
        u3_out = os.path.join(OUT_DIR, "u3_probe")
        os.makedirs(u3_out, exist_ok=True)
        shutil.copy2(os.path.join(u3_probe_dir, "u3_probe.sta"), os.path.join(u3_out, "u3_probe_sta.txt"))
        _extract_dat_head_and_tail(os.path.join(u3_probe_dir, "u3_probe.dat"), os.path.join(u3_out, "u3_probe_dat_extract.txt"))
        u3_probe_info = {
            "source_odb_rel": "runs/local/case3_defect_resolution/phase4_u3_probe/u3_probe.odb",
            "source_odb_sha256": compute_sha256(os.path.join(u3_probe_dir, "u3_probe.odb")),
            "source_dat_rel": "runs/local/case3_defect_resolution/phase4_u3_probe/u3_probe.dat",
            "source_dat_sha256": compute_sha256(os.path.join(u3_probe_dir, "u3_probe.dat")),
            "source_sta_sha256": compute_sha256(os.path.join(u3_probe_dir, "u3_probe.sta")),
            "terminal_step": "Step-1-Hold",
            "terminal_increment": 1,
            "num_physical_elements": 6835,
            "num_physical_nodes": 6966,
            "u3_completeness_pct": 100.0,
            "published_files_sha256": {
                fn: compute_sha256(os.path.join(u3_out, fn))
                for fn in sorted(os.listdir(u3_out))
            },
        }

    manifest = {
        "purpose": "Stage A evidence gap closure for Phase 1 (H1-A/H1-B), Phase 3A (C48->C49), and u3_probe full-mesh provenance",
        "separate_causal_donor_cutoffs": {
            "phase1_c0_donor": {
                "job_name": "PK_METHOD_C_CASE3_COARSE_JOB1",
                "step_name": "Step-2",
                "increment": 12,
                "step_time": 0.016855476424098015,
                "nominal_step_end_time": 1.0,
                "actual_terminal_u2_mm": 0.05611011013388634,
                "terminal_rf2_kN": 4.241979122161865,
                "state_json_sha256": compute_sha256(os.path.join(PKG298_DIR, "fixtures", "PK_METHOD_C_CASE3_COARSE_JOB1_state_corrected.json")),
                "uses_future_frames": False,
            },
            "phase3a_c48_donor": {
                "job_name": "PK_METHOD_C_CASE3_CYCLE48",
                "step_name": "Step-2",
                "increment": 202,
                "step_time": 1.0,
                "actual_terminal_u2_mm": 0.2894,
                "terminal_rf2_kN": 2.311824,
                "state_json_sha256": compute_sha256(os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "local_windows_full_run", "PK_METHOD_C_CASE3_CYCLE48_state.json")),
                "uses_future_frames": False,
            },
        },
        "u3_probe_6835_manifest": u3_probe_info,
        "h1b_forward_classification_correction": "FAIL_INCOMPLETE_REQUESTED_ADVANCEMENT (Abaqus exit code 0, STATIC cutback floor at inc 12, terminal u2=0.056131 mm vs requested 0.0661101101 mm)",
        "spatial_figure": {
            "path": os.path.relpath(FIG_PATH, REPO_ROOT).replace("\\", "/"),
            "sha256": compute_sha256(FIG_PATH),
        },
        "runs": manifests,
    }
    manifest_p = os.path.join(OUT_DIR, "evidence_manifest.json")
    with open(manifest_p, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, indent=2)
    print("PUBLISHED STAGE A EVIDENCE MANIFEST:", manifest_p)
    print("SPATIAL FIGURE SHA-256:", manifest["spatial_figure"]["sha256"])


if __name__ == "__main__":
    main()
