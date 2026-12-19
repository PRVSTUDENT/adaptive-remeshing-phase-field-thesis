#!/usr/bin/env python3
"""Publication-quality figure generator for single-job autonomous driver runs.

Reads authentic harvested evidence (full_history.csv, run_summary.json,
cost_accounting.json) and produces:
  1. Single-run 2x2 summary (load-displacement, Step-1 hold continuity,
     element & damage evolution, walltime breakdown) in PNG + PDF.
  2. Optional multi-case comparison figure when multiple evidence directories
     are passed via --compare.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def _load_run(ev_dir: Path) -> tuple[dict[str, Any], list[dict[str, str]], dict[str, Any]]:
    rs_path = ev_dir / "run_summary.json"
    fh_path = ev_dir / "full_history.csv"
    ca_path = ev_dir / "cost_accounting.json"
    if not fh_path.is_file():
        raise FileNotFoundError(f"Missing full_history.csv in {ev_dir}")
    run_summary = json.loads(rs_path.read_text(encoding="utf-8")) if rs_path.is_file() else {}
    cost = json.loads(ca_path.read_text(encoding="utf-8")) if ca_path.is_file() else {}
    with fh_path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    return run_summary, rows, cost


def _flt(row: dict[str, str], key: str) -> float | None:
    v = (row.get(key) or "").strip()
    return float(v) if v != "" else None


def _int(row: dict[str, str], key: str) -> int | None:
    v = (row.get(key) or "").strip()
    return int(float(v)) if v != "" else None


def plot_single_run(ev_dir: Path, out_stem: Path, title: str | None = None) -> list[Path]:
    run_summary, rows, cost = _load_run(ev_dir)
    case_id = run_summary.get("case_id", ev_dir.name)
    status = run_summary.get("status", "UNKNOWN")
    peak_rf2 = run_summary.get("peak_rf2_kN")
    sev_thr = run_summary.get("severance_threshold_kN")
    final_pct = run_summary.get("final_rf2_pct_of_peak")

    coarse = [r for r in rows if r.get("kind") == "COARSE_DONOR"]
    acc = [r for r in rows if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") == "true"]
    rej = [r for r in rows if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") != "true"]

    plt.rcParams.update(
        {
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.labelsize": 9.5,
            "legend.fontsize": 8.2,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
        }
    )

    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.2), dpi=200)
    ax_ld, ax_hold, ax_mesh, ax_time = axes.flat

    # Panel A: Load-displacement (u2 vs RF2)
    u_acc = [(_flt(r, "u2_end_mm") or 0.0) for r in coarse + acc]
    rf_acc = [(_flt(r, "rf2_end_kN") or 0.0) for r in coarse + acc]
    ax_ld.plot(u_acc, rf_acc, "-o", color="#1f5aa6", lw=1.8, ms=4.2, label="Accepted cycles")
    if coarse:
        ax_ld.plot(
            u_acc[0],
            rf_acc[0],
            "s",
            color="#2b8a3e",
            ms=7.0,
            zorder=5,
            label=f"Coarse donor (u2={u_acc[0]:.4f} mm)",
        )
    if rej:
        u_rej = [(_flt(r, "u2_end_mm") or 0.0) for r in rej]
        rf_rej = [(_flt(r, "rf2_end_kN") or 0.0) for r in rej]
        ax_ld.plot(
            u_rej,
            rf_rej,
            "x",
            color="#c92a2a",
            ms=6.5,
            mew=1.8,
            label=f"Rejected attempts (n={len(rej)})",
        )
    if sev_thr is not None:
        ax_ld.axhline(
            sev_thr,
            color="#d9480f",
            ls="--",
            lw=1.2,
            label=f"5% peak severance ({sev_thr:.4f} kN)",
        )
    ax_ld.set_xlabel("Prescribed displacement u2 [mm]")
    ax_ld.set_ylabel("Reaction force RF2 [kN]")
    ax_ld.set_title("(a) Load-displacement trajectory (cycle endpoints)")
    ax_ld.grid(True, alpha=0.3)
    ax_ld.legend(loc="best", frameon=True, framealpha=0.9)

    # Panel B: Step-1 Hold continuity (RF2 and E_el jump %)
    cyc_acc = [_int(r, "cycle") or 0 for r in acc]
    rf_jump = [_flt(r, "rf2_hold_end_jump_pct") or 0.0 for r in acc]
    eel_jump = [_flt(r, "e_el_hold_end_jump_pct") or 0.0 for r in acc]
    ax_hold.axhspan(-5.0, 5.0, color="#d3f9d8", alpha=0.45, label="Gate band (+/-5%)")
    ax_hold.axhline(5.0, color="#2b8a3e", ls="--", lw=1.0)
    ax_hold.axhline(-5.0, color="#2b8a3e", ls="--", lw=1.0)
    ax_hold.axhline(0.0, color="#666666", lw=0.7)
    if cyc_acc:
        ax_hold.plot(cyc_acc, rf_jump, "-o", color="#1f5aa6", lw=1.6, ms=4.2, label="RF2 hold jump [%]")
        ax_hold.plot(cyc_acc, eel_jump, "--^", color="#e67700", lw=1.3, ms=3.8, label="E_el hold jump [%]")
    if rej:
        cyc_rej = [_int(r, "cycle") or 0 for r in rej]
        rf_jump_rej = [_flt(r, "rf2_hold_end_jump_pct") or 0.0 for r in rej]
        ax_hold.plot(cyc_rej, rf_jump_rej, "x", color="#c92a2a", ms=6.5, mew=1.8, label="Rejected RF2 jump [%]")
    ax_hold.set_xlabel("Adaptive remesh cycle")
    ax_hold.set_ylabel("Step-1 Hold jump [%]")
    ax_hold.set_title("(b) State-transfer hold continuity (0 d/H healing)")
    ax_hold.grid(True, alpha=0.3)
    ax_hold.legend(loc="best", frameon=True, framealpha=0.9)

    # Panel C: Element count & damaged nodes (d >= 0.5)
    all_acc = coarse + acc
    cyc_all = [_int(r, "cycle") or 0 for r in all_acc]
    elems_all = [_int(r, "elems") or 0 for r in all_acc]
    dmg_all = [_int(r, "nodes_d_ge_0p5") or 0 for r in all_acc]
    max_ties = max((_int(r, "hanging_ties") or 0) for r in all_acc) if all_acc else 0
    ties_label = "0 hanging ties" if max_ties == 0 else f"max ties={max_ties}"
    l1 = ax_mesh.plot(
        cyc_all,
        elems_all,
        "-s",
        color="#364fc7",
        lw=1.7,
        ms=4.2,
        label=f"Total elements ({ties_label})",
    )
    ax_mesh.set_xlabel("Adaptive remesh cycle (0 = coarse donor)")
    ax_mesh.set_ylabel("Element count (Q4 + T3)", color="#364fc7")
    ax_mesh.tick_params(axis="y", labelcolor="#364fc7")
    ax_mesh.grid(True, alpha=0.3)
    ax_mesh2 = ax_mesh.twinx()
    l2 = ax_mesh2.plot(
        cyc_all,
        dmg_all,
        "-d",
        color="#ae3ec9",
        lw=1.5,
        ms=4.0,
        label="Damaged nodes (d >= 0.5)",
    )
    ax_mesh2.set_ylabel("Nodes with d >= 0.5", color="#ae3ec9")
    ax_mesh2.tick_params(axis="y", labelcolor="#ae3ec9")
    lines = l1 + l2
    labels = [ln.get_label() for ln in lines]
    ax_mesh.legend(lines, labels, loc="lower right", frameon=True, framealpha=0.92)
    ax_mesh.set_title("(c) Mesh evolution & crack-front damage growth")

    # Panel D: Per-attempt walltime breakdown
    seq_labels = [
        "C0" if r.get("kind") == "COARSE_DONOR" else f"C{_int(r, 'cycle')}.a{_int(r, 'attempt_index')}"
        for r in rows
    ]
    x = np.arange(len(rows))
    sol_min = np.array([(_flt(r, "solver_wall_sec") or 0.0) / 60.0 for r in rows])
    drv_min = np.array([(_flt(r, "driver_wall_sec") or 0.0) / 60.0 for r in rows])
    ovh_min = np.maximum(0.0, drv_min - sol_min)
    colors = [
        "#2b8a3e" if r.get("kind") == "COARSE_DONOR" else ("#1f5aa6" if r.get("accepted") == "true" else "#c92a2a")
        for r in rows
    ]
    from matplotlib.patches import Patch

    ax_time.bar(x, sol_min, color=colors, alpha=0.88)
    ax_time.bar(x, ovh_min, bottom=sol_min, color="#adb5bd", alpha=0.85)
    legend_handles = [
        Patch(facecolor="#2b8a3e", alpha=0.88, label="Coarse donor (solver)"),
        Patch(facecolor="#1f5aa6", alpha=0.88, label="Accepted cycle (solver)"),
    ]
    if rej:
        legend_handles.append(Patch(facecolor="#c92a2a", alpha=0.88, label="Rejected attempt (solver)"))
    legend_handles.append(Patch(facecolor="#adb5bd", alpha=0.85, label="Driver/remesh/transfer overhead"))
    step = max(1, len(seq_labels) // 10)
    ax_time.set_xticks(x[::step])
    ax_time.set_xticklabels(seq_labels[::step], rotation=35, ha="right")
    ax_time.set_ylabel("Walltime per attempt [min]")
    tot_min = (cost.get("totals") or {}).get("total_driver_wall_min", float(np.sum(drv_min)))
    sol_tot_min = (cost.get("totals") or {}).get("total_solver_wall_min_incl_rejected", float(np.sum(sol_min)))
    ax_time.set_title(f"(d) Single-job cost ({tot_min:.1f} min total / {sol_tot_min:.1f} min solver)")
    ax_time.grid(True, axis="y", alpha=0.3)
    ax_time.legend(handles=legend_handles, loc="upper right", frameon=True, framealpha=0.92)

    hdr = title or (
        f"Autonomous Driver v1 — {case_id.upper()} ({status})"
        + (f" | RF2_end = {final_pct:.2f}% peak" if final_pct is not None else "")
        + (f" (peak = {peak_rf2:.4f} kN)" if peak_rf2 is not None else "")
    )
    fig.suptitle(hdr, fontsize=11.5, fontweight="bold", y=0.985)
    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.96])

    out_stem.parent.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for ext in (".png", ".pdf"):
        out_path = out_stem.with_suffix(ext)
        fig.savefig(out_path, dpi=200)
        saved.append(out_path)
    plt.close(fig)
    return saved


def plot_multi_case_comparison(
    runs: list[tuple[str, Path]],
    out_stem: Path,
    title: str | None = None,
) -> list[Path]:
    """Generate a 2x2 publication-quality comparison across multiple autonomous driver runs."""
    if not runs:
        raise ValueError("At least one (label, evidence_dir) pair is required")

    plt.rcParams.update(
        {
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.labelsize": 9.5,
            "legend.fontsize": 8.0,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
        }
    )

    fig, axes = plt.subplots(2, 2, figsize=(12.0, 8.4), dpi=200)
    ax_norm, ax_gate, ax_mesh, ax_cost = axes.flat

    palette = ["#1f5aa6", "#2b8a3e", "#d9480f", "#7048e8", "#c92a2a", "#0b7285"]
    labels: list[str] = []
    max_hold_jumps: list[float] = []
    coarse_elems: list[int] = []
    final_elems: list[int] = []
    accepted_mins: list[float] = []
    rejected_mins: list[float] = []
    overhead_mins: list[float] = []
    severed_flags: list[bool] = []

    for idx, (label, ev_dir) in enumerate(runs):
        rs, rows, cost = _load_run(ev_dir)
        color = palette[idx % len(palette)]
        coarse = [r for r in rows if r.get("kind") == "COARSE_DONOR"]
        acc = [r for r in rows if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") == "true"]
        all_acc = coarse + acc
        peak_rf2 = rs.get("peak_rf2_kN") or max((_flt(r, "rf2_end_kN") or 0.0) for r in all_acc)
        if not peak_rf2 or peak_rf2 <= 0.0:
            peak_rf2 = 1.0
        # Find displacement at peak for dimensionless x-axis u2 / u2_peak
        peak_row = max(all_acc, key=lambda r: (_flt(r, "rf2_end_kN") or 0.0))
        u2_peak = _flt(peak_row, "u2_end_mm") or 1.0
        u_norm = [(_flt(r, "u2_end_mm") or 0.0) / u2_peak for r in all_acc]
        rf_norm = [100.0 * (_flt(r, "rf2_end_kN") or 0.0) / peak_rf2 for r in all_acc]

        status = rs.get("status", "UNKNOWN")
        sev = bool(rs.get("severance_achieved", False))
        sev_tag = "SEV" if sev else status.replace("STOPPED_", "")
        ax_norm.plot(
            u_norm,
            rf_norm,
            "-o",
            color=color,
            lw=1.7,
            ms=3.8,
            label=f"{label} ({rf_norm[-1]:.1f}% peak, {sev_tag})",
        )

        jumps = [abs(_flt(r, "rf2_hold_end_jump_pct") or 0.0) for r in acc]
        labels.append(label)
        max_hold_jumps.append(max(jumps) if jumps else 0.0)
        coarse_elems.append(_int(coarse[0], "elems") or 0 if coarse else 0)
        final_elems.append(_int(all_acc[-1], "elems") or 0 if all_acc else 0)
        totals = cost.get("totals") or {}
        sol_acc = float(totals.get("accepted_solver_wall_sec", 0.0)) + float(
            totals.get("coarse_donor_solver_wall_sec", 0.0)
        )
        sol_rej = float(totals.get("rejected_solver_wall_sec", 0.0))
        tot_drv = float(totals.get("total_driver_wall_sec", sol_acc + sol_rej))
        ovh = max(0.0, tot_drv - sol_acc - sol_rej)
        accepted_mins.append(sol_acc / 60.0)
        rejected_mins.append(sol_rej / 60.0)
        overhead_mins.append(ovh / 60.0)
        severed_flags.append(sev)

    # Panel A: Normalized load-displacement
    ax_norm.axhline(5.0, color="#d9480f", ls="--", lw=1.2, label="5% peak severance gate")
    ax_norm.set_xlabel("Normalized displacement u2 / u2(peak) [-]")
    ax_norm.set_ylabel("Reaction force RF2 / RF2_peak [%]")
    ax_norm.set_title("(a) Normalized load-displacement trajectories")
    ax_norm.set_ylim(-2.0, 108.0)
    ax_norm.grid(True, alpha=0.3)
    ax_norm.legend(loc="best", frameon=True, framealpha=0.92)

    # Panel B: Max |RF2 hold jump| across accepted cycles vs 5% gate
    x = np.arange(len(labels))
    bar_colors = ["#2b8a3e" if j <= 5.0 else "#c92a2a" for j in max_hold_jumps]
    ax_gate.bar(x, max_hold_jumps, color=bar_colors, alpha=0.88, width=0.55)
    ax_gate.axhline(5.0, color="#c92a2a", ls="--", lw=1.2, label="Max allowed hold jump (5.0%)")
    for xi, val in zip(x, max_hold_jumps):
        ax_gate.text(xi, val + 0.15, f"{val:.2f}%", ha="center", va="bottom", fontsize=8.5)
    ax_gate.set_xticks(x)
    ax_gate.set_xticklabels(labels, rotation=15, ha="right")
    ax_gate.set_ylabel("Max |RF2 hold jump| across accepted cycles [%]")
    ax_gate.set_ylim(0.0, max(6.0, max(max_hold_jumps) + 1.0))
    ax_gate.set_title("(b) State-transfer continuity audit (0 d/H healing)")
    ax_gate.grid(True, axis="y", alpha=0.3)
    ax_gate.legend(loc="upper right", frameon=True, framealpha=0.92)

    # Panel C: Coarse vs final element count
    w = 0.35
    ax_mesh.bar(x - w / 2, coarse_elems, width=w, color="#868e96", alpha=0.88, label="Coarse donor elements")
    ax_mesh.bar(x + w / 2, final_elems, width=w, color="#364fc7", alpha=0.88, label="Final refined elements (0 ties)")
    for xi, c_el, f_el in zip(x, coarse_elems, final_elems):
        ax_mesh.text(xi - w / 2, c_el + 40, str(c_el), ha="center", va="bottom", fontsize=8.0)
        ax_mesh.text(xi + w / 2, f_el + 40, str(f_el), ha="center", va="bottom", fontsize=8.0)
    ax_mesh.set_xticks(x)
    ax_mesh.set_xticklabels(labels, rotation=15, ha="right")
    ax_mesh.set_ylabel("Element count (Q4 + T3)")
    ax_mesh.set_ylim(0, max(final_elems + coarse_elems) * 1.18)
    ax_mesh.set_title("(c) Adaptive mesh growth (conforming Q4+T3)")
    ax_mesh.grid(True, axis="y", alpha=0.3)
    ax_mesh.legend(loc="upper left", frameon=True, framealpha=0.92)

    # Panel D: Stacked walltime breakdown
    acc_arr = np.array(accepted_mins)
    rej_arr = np.array(rejected_mins)
    ovh_arr = np.array(overhead_mins)
    ax_cost.bar(x, acc_arr, width=0.55, color="#1f5aa6", alpha=0.88, label="Accepted solver walltime")
    ax_cost.bar(x, rej_arr, width=0.55, bottom=acc_arr, color="#c92a2a", alpha=0.88, label="Rejected solver walltime")
    ax_cost.bar(
        x,
        ovh_arr,
        width=0.55,
        bottom=acc_arr + rej_arr,
        color="#adb5bd",
        alpha=0.85,
        label="Driver/remesh/transfer overhead",
    )
    tot_arr = acc_arr + rej_arr + ovh_arr
    for xi, tot in zip(x, tot_arr):
        ax_cost.text(xi, tot + 1.2, f"{tot:.1f} min", ha="center", va="bottom", fontsize=8.5)
    ax_cost.set_xticks(x)
    ax_cost.set_xticklabels(labels, rotation=15, ha="right")
    ax_cost.set_ylabel("Single-job walltime [min]")
    ax_cost.set_ylim(0.0, max(tot_arr) * 1.18 if len(tot_arr) else 10.0)
    ax_cost.set_title("(d) Single-job computational cost breakdown")
    ax_cost.grid(True, axis="y", alpha=0.3)
    ax_cost.legend(loc="upper right", frameon=True, framealpha=0.92)

    fig.suptitle(
        title or "Autonomous Driver v1 — Multi-Case Quantitative Comparison",
        fontsize=11.5,
        fontweight="bold",
        y=0.985,
    )
    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.96])

    out_stem.parent.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for ext in (".png", ".pdf"):
        out_path = out_stem.with_suffix(ext)
        fig.savefig(out_path, dpi=200)
        saved.append(out_path)
    plt.close(fig)
    return saved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", default=None, help="Harvested single-run evidence directory")
    parser.add_argument(
        "--compare",
        nargs="+",
        default=None,
        help="Multi-case comparison pairs as LABEL=EVIDENCE_DIR",
    )
    parser.add_argument("--out-stem", required=True, help="Output file path without extension")
    parser.add_argument("--title", default=None, help="Optional custom figure title")
    args = parser.parse_args(argv)

    if args.compare:
        pairs: list[tuple[str, Path]] = []
        for item in args.compare:
            if "=" not in item:
                raise ValueError(f"--compare entry must be LABEL=PATH, got {item!r}")
            lbl, path_s = item.split("=", 1)
            pairs.append((lbl, Path(path_s)))
        saved = plot_multi_case_comparison(pairs, Path(args.out_stem), title=args.title)
    elif args.evidence_dir:
        saved = plot_single_run(Path(args.evidence_dir), Path(args.out_stem), title=args.title)
    else:
        raise ValueError("Provide either --evidence-dir or --compare")

    for p in saved:
        print(f"SAVED: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
