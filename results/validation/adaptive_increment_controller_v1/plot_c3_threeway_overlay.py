#!/usr/bin/env python3
"""Generate Case 3 three-way RF2-u2 overlay (Normal R3 1430156 live partial,
Method A R3 1430217 wall-limited partial, Method C R2 causal C00-C07D severed)
plus JSON audit and long-form CSV data.

No new HPC jobs. Discloses exact verified peaks, +26.86% (+26.7% rounded HND-030)
peak overshoot caveat, Normal 1430156 running/partial status, and Method A 1430217
wall-limited Exit 247 status.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
REFS = ROOT / "scratchpad/c2_nols_ev/case3_overlay_refs"
OUT_FIG_PNG = HERE / "figures/fig_c3_threeway_rf2_u2_overlay.png"
OUT_FIG_PDF = HERE / "figures/fig_c3_threeway_rf2_u2_overlay.pdf"
OUT_AUDIT = HERE / "C3_THREEWAY_OVERLAY_AUDIT_20261219.json"
OUT_CSV = HERE / "C3_THREEWAY_OVERLAY_DATA.csv"
MC_CSV = HERE / "C3_R125_NOLS_FULL_HISTORY.csv"
MC_METRICS = HERE / "C3_R125_NOLS_CYCLE_METRICS.json"

BENCH_PARTIAL_PEAK_KN = 4.231911  # Prior 12h Normal partial 1429990 (referenced by HND-030)
SEV_THRESH_KN = 0.05 * BENCH_PARTIAL_PEAK_KN


def sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def parse_abaqus_nrp_dat(path: Path) -> list[dict]:
    """Parse (step, inc, u2_mm, rf2_kN) from Abaqus .dat N_RP tables including (0,0)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    step = 0
    inc = 0
    rows: list[dict] = []
    i = 0
    re_step = re.compile(r"^\s*S\s*T\s*E\s*P\s+(\d+)\b|^\s*STEP\s+(\d+)\s+")
    re_inc = re.compile(r"^\s*INCREMENT\s+(\d+)\s+SUMMARY")
    re_nrp = re.compile(r"^\s*999999\s+([-+]?\d+\.\d+(?:[eE][-+]?\d+)?)\s+([-+]?\d+\.\d+(?:[eE][-+]?\d+)?)")
    in_nrp_table = False
    while i < len(lines):
        ln = lines[i]
        ms = re.match(r"^\s*S\s+T\s+E\s+P\s+(\d+)\b|^\s*STEP\s+(\d+)\b", ln)
        if ms:
            step = int(ms.group(1) or ms.group(2))
        mi = re_inc.match(ln)
        if mi:
            new_inc = int(mi.group(1))
            if rows and new_inc < rows[-1]["inc"] and step == rows[-1]["step"]:
                step += 1
            elif step == 0:
                step = 1
            inc = new_inc
            in_nrp_table = False
        if "NODE SET N_RP" in ln:
            in_nrp_table = True
        elif in_nrp_table:
            mn = re_nrp.match(ln)
            if mn:
                if rows and inc < rows[-1]["inc"] and step == rows[-1]["step"]:
                    step += 1
                rows.append({
                    "step": step,
                    "inc": inc,
                    "u2_mm": float(mn.group(1)),
                    "rf2_kN": float(mn.group(2)),
                })
                in_nrp_table = False
        i += 1
    # Prepend origin (0, 0)
    origin = [{"step": 0, "inc": 0, "u2_mm": 0.0, "rf2_kN": 0.0}]
    return origin + rows


def parse_sta_last_step_inc(path: Path) -> tuple[int, int, str]:
    lines = [ln for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    last = None
    for ln in lines:
        m = re.match(r"^\s*(\d+)\s+(\d+)\s+(\d+)[U]?\s+", ln)
        if m:
            last = (int(m.group(1)), int(m.group(2)), ln.strip())
    if last is None:
        return (0, 0, "")
    return last


def main() -> int:
    norm_dat = REFS / "1430156_dat.dat"
    norm_sta = REFS / "1430156_sta.sta"
    ma_dat = REFS / "1430217_dat.dat"
    ma_sta = REFS / "1430217_sta.sta"
    qstat_p = REFS / "qstat_summary.json"

    qstat = json.loads(qstat_p.read_text(encoding="utf-8"))
    norm_q = qstat["1430156.mmaster02"]
    ma_q = qstat["1430217.mmaster02"]

    norm_rows = parse_abaqus_nrp_dat(norm_dat)
    ma_rows = parse_abaqus_nrp_dat(ma_dat)

    # Load Method C full history CSV and prepend (0, 0)
    mc_raw = list(csv.DictReader(MC_CSV.open("r", encoding="utf-8")))
    mc_rows = [{"cycle": 0, "label": "ORIGIN", "job_id": "", "phase": "ORIGIN",
                "step": 0, "inc": 0, "u2_mm": 0.0, "rf2_kN": 0.0, "elems": 4671}]
    for r in mc_raw:
        mc_rows.append({
            "cycle": int(r["cycle"]),
            "label": r["label"],
            "job_id": r["job_id"],
            "phase": r["phase"],
            "step": int(r["step"]),
            "inc": int(r["inc"]),
            "u2_mm": float(r["u2_mm"]),
            "rf2_kN": float(r["rf2_kN"]),
            "elems": int(r["elems"]),
        })

    # Verify peaks & endpoints
    def stats(rows):
        u = np.array([r["u2_mm"] for r in rows])
        f = np.array([r["rf2_kN"] for r in rows])
        ipk = int(np.argmax(f))
        return {
            "n_points_incl_origin": len(rows),
            "peak_u2_mm": float(u[ipk]),
            "peak_rf2_kN": float(f[ipk]),
            "peak_step": int(rows[ipk]["step"]),
            "peak_inc": int(rows[ipk]["inc"]),
            "peak_label": rows[ipk].get("label", ""),
            "end_u2_mm": float(u[-1]),
            "end_rf2_kN": float(f[-1]),
            "max_u2_mm": float(np.max(u)),
            "end_step": int(rows[-1]["step"]),
            "end_inc": int(rows[-1]["inc"]),
            "end_rf2_pct_of_own_peak": round(100.0 * float(f[-1]) / float(f[ipk]), 3),
            "end_rf2_pct_of_bench_partial_peak": round(100.0 * float(f[-1]) / BENCH_PARTIAL_PEAK_KN, 3),
        }

    norm_st = stats(norm_rows)
    ma_st = stats(ma_rows)
    mc_st = stats(mc_rows)
    norm_sta_last = parse_sta_last_step_inc(norm_sta)
    ma_sta_last = parse_sta_last_step_inc(ma_sta)

    # Check if Normal 1430156 Step numbers parsed properly (if not, verify monotonic)
    # Write aligned CSV
    with OUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["workflow", "job_id", "cycle_label", "step", "inc", "u2_mm", "rf2_kN"])
        for r in norm_rows:
            w.writerow(["Normal_R3_36h_partial_running", "1430156.mmaster02", "N_R3",
                        r["step"], r["inc"], f"{r['u2_mm']:.8f}", f"{r['rf2_kN']:.8f}"])
        for r in ma_rows:
            w.writerow(["MethodA_R3_12h_partial_walllim", "1430217.mmaster02", "MA_R3",
                        r["step"], r["inc"], f"{r['u2_mm']:.8f}", f"{r['rf2_kN']:.8f}"])
        for r in mc_rows:
            w.writerow(["MethodC_R2_causal_severed", r["job_id"], r["label"],
                        r["step"], r["inc"], f"{r['u2_mm']:.8f}", f"{r['rf2_kN']:.8f}"])

    # Compute peak ratio comparisons (explicitly marked vs partial benchmark!)
    mc_vs_norm_peak_pct = 100.0 * (mc_st["peak_rf2_kN"] - norm_st["peak_rf2_kN"]) / norm_st["peak_rf2_kN"]
    mc_vs_bench1429990_peak_pct = 100.0 * (mc_st["peak_rf2_kN"] - BENCH_PARTIAL_PEAK_KN) / BENCH_PARTIAL_PEAK_KN
    ma_vs_norm_peak_pct = 100.0 * (ma_st["peak_rf2_kN"] - norm_st["peak_rf2_kN"]) / norm_st["peak_rf2_kN"]

    # Extract Method C remesh transition u2 coordinates (start of ADVANCE / HOLD for C01..C04, C06L, C07D)
    mc_metrics = json.loads(MC_METRICS.read_text(encoding="utf-8"))
    remesh_u2 = [(c["label"].replace("C3_", ""), c["u2_start_mm"])
                 for c in mc_metrics["accepted_cycles"]
                 if c["label"] in ("C3_C01", "C3_C02", "C3_C03", "C3_C04", "C3_C06L", "C3_C07D")]

    # ---- Plotting ----
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "legend.fontsize": 8.2,
        "xtick.labelsize": 8.8,
        "ytick.labelsize": 8.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 6.4), gridspec_kw={"width_ratios": [1.36, 1.0]})
    fig.subplots_adjust(left=0.06, right=0.985, top=0.815, bottom=0.225, wspace=0.21)

    u_n = np.array([r["u2_mm"] for r in norm_rows])
    f_n = np.array([r["rf2_kN"] for r in norm_rows])
    u_a = np.array([r["u2_mm"] for r in ma_rows])
    f_a = np.array([r["rf2_kN"] for r in ma_rows])
    u_c = np.array([r["u2_mm"] for r in mc_rows])
    f_c = np.array([r["rf2_kN"] for r in mc_rows])

    COL_N = "#1f2937"   # charcoal
    COL_A = "#2563eb"   # royal blue
    COL_C = "#dc2626"   # crimson

    # Panel (a): Full range from (0, 0)
    # Vertical remesh markers
    for lbl, xu in remesh_u2:
        ax1.axvline(xu, color="#9ca3af", lw=0.7, ls=":", alpha=0.65, zorder=1)
    ax1.axhline(SEV_THRESH_KN, color="#059669", lw=1.0, ls="--", zorder=1,
                label=f"5% benchmark partial peak ({SEV_THRESH_KN:.4f} kN)")

    ax1.plot(u_n, f_n, color=COL_N, lw=2.0, zorder=4,
             label=f"Normal R3 36h 1430156 (220,566 el; RUNNING {norm_q['walltime']}/36h)")
    ax1.plot(u_a, f_a, color=COL_A, lw=1.8, ls="-.", zorder=3,
             label="Method A R3 12h 1430217 (45,009 el; wall-limited Exit 247)")
    ax1.plot(u_c, f_c, color=COL_C, lw=1.9, zorder=5,
             label="Method C R2 causal C00–C07D (4,671→20,833 el; SEVERED)")

    # Peak markers Panel (a)
    ax1.scatter([norm_st["peak_u2_mm"]], [norm_st["peak_rf2_kN"]], s=52, color=COL_N, marker="o", zorder=6, edgecolor="white", lw=0.8)
    ax1.scatter([ma_st["peak_u2_mm"]], [ma_st["peak_rf2_kN"]], s=55, color=COL_A, marker="s", zorder=6, edgecolor="white", lw=0.8)
    ax1.scatter([mc_st["peak_u2_mm"]], [mc_st["peak_rf2_kN"]], s=62, color=COL_C, marker="^", zorder=6, edgecolor="white", lw=0.8)
    # End markers
    ax1.scatter([norm_st["end_u2_mm"]], [norm_st["end_rf2_kN"]], s=40, facecolors="none", edgecolors=COL_N, lw=1.4, zorder=6)
    ax1.scatter([ma_st["end_u2_mm"]], [ma_st["end_rf2_kN"]], s=40, facecolors="none", edgecolors=COL_A, lw=1.4, zorder=6)
    ax1.scatter([mc_st["end_u2_mm"]], [mc_st["end_rf2_kN"]], s=50, color=COL_C, marker="D", zorder=6, edgecolor="white", lw=0.7)

    # Annotations Panel (a) — carefully positioned with zero overlap
    ax1.annotate(
        f"Method C peak\n{mc_st['peak_rf2_kN']:.3f} kN @ {mc_st['peak_u2_mm']:.4f} mm\n({mc_vs_bench1429990_peak_pct:+.1f}% vs bench partial*)",
        xy=(mc_st["peak_u2_mm"], mc_st["peak_rf2_kN"]),
        xytext=(0.118, 5.20),
        fontsize=7.6, color=COL_C, fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=COL_C, lw=1.0),
        bbox=dict(boxstyle="round,pad=0.24", fc="#fef2f2", ec=COL_C, alpha=0.94, lw=0.7),
    )
    ax1.annotate(
        f"Method A peak\n{ma_st['peak_rf2_kN']:.3f} kN @ {ma_st['peak_u2_mm']:.4f} mm",
        xy=(ma_st["peak_u2_mm"], ma_st["peak_rf2_kN"]),
        xytext=(0.132, 4.18),
        fontsize=7.5, color=COL_A,
        arrowprops=dict(arrowstyle="->", color=COL_A, lw=0.9),
        bbox=dict(boxstyle="round,pad=0.22", fc="#eff6ff", ec=COL_A, alpha=0.92, lw=0.6),
    )
    ax1.annotate(
        f"Normal peak (partial)\n{norm_st['peak_rf2_kN']:.3f} kN @ {norm_st['peak_u2_mm']:.4f} mm",
        xy=(norm_st["peak_u2_mm"], norm_st["peak_rf2_kN"]),
        xytext=(0.132, 3.22),
        fontsize=7.5, color=COL_N,
        arrowprops=dict(arrowstyle="->", color=COL_N, lw=0.9),
        bbox=dict(boxstyle="round,pad=0.22", fc="#f3f4f6", ec=COL_N, alpha=0.92, lw=0.6),
    )
    ax1.annotate(
        f"Method A end\n(Exit 247, {ma_st['end_rf2_kN']:.3f} kN)",
        xy=(ma_st["end_u2_mm"], ma_st["end_rf2_kN"]),
        xytext=(0.228, 2.22),
        fontsize=7.4, color=COL_A, ha="center",
        arrowprops=dict(arrowstyle="->", color=COL_A, lw=0.85),
        bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=COL_A, alpha=0.92, lw=0.5),
    )
    ax1.annotate(
        "C06L→C07D\n(hold −1.45%)",
        xy=(0.300, 0.871),
        xytext=(0.315, 1.88),
        fontsize=7.3, color="#4b5563", ha="center",
        arrowprops=dict(arrowstyle="->", color="#6b7280", lw=0.8),
        bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#9ca3af", alpha=0.85, lw=0.5),
    )
    ax1.annotate(
        f"C07D end (SEVERED)\n{mc_st['end_rf2_kN']:.4f} kN\n({mc_st['end_rf2_pct_of_bench_partial_peak']:.2f}% bench pk)",
        xy=(mc_st["end_u2_mm"], mc_st["end_rf2_kN"]),
        xytext=(0.352, 1.05),
        fontsize=7.4, color=COL_C, fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=COL_C, lw=0.9),
        bbox=dict(boxstyle="round,pad=0.22", fc="#fef2f2", ec=COL_C, alpha=0.92, lw=0.6),
    )

    # Caveat box cleanly in upper-right empty space (x > 0.275, zero overlap)
    caveat_text = (
        "*PEAK OVERSHOOT CAVEAT:\n"
        f"• Method C C06L = {mc_st['peak_rf2_kN']:.4f} kN\n"
        f"  (+26.9% vs 1429990 partial {BENCH_PARTIAL_PEAK_KN:.4f} kN;\n"
        "  HND-030 rounded: 5.363 kN / +26.7%).\n"
        "  Do NOT claim peak accuracy.\n"
        "• Normal 1430156 (Riks) RUNNING:\n"
        "  final error & paper peak PENDING.\n"
        "• Method A 1430217 wall-limited\n"
        "  (1430273 longq 168h queued)."
    )
    ax1.text(0.985, 0.965, caveat_text, transform=ax1.transAxes,
             fontsize=6.9, va="top", ha="right", color="#7c2d12",
             bbox=dict(boxstyle="round,pad=0.32", fc="#fff7ed", ec="#ea580c", lw=0.9, alpha=0.96))

    ax1.set_xlim(0.0, 0.468)
    ax1.set_ylim(-0.08, 6.08)
    ax1.set_xlabel("Pin displacement $u_2$ (mm)")
    ax1.set_ylabel("Reaction force $RF_2$ (kN)")
    ax1.set_title("(a) Full Response from (0, 0) to Severance")
    ax1.grid(True, ls="--", lw=0.5, alpha=0.4)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.50, -0.155), ncol=2, frameon=True,
               facecolor="white", edgecolor="#d1d5db", fontsize=7.3, columnspacing=1.2)

    # Panel (b): Peak & Riks snap-back zoom
    lbl_y_map = {"C01": 5.80, "C02": 5.46, "C03": 5.80, "C04": 5.46, "C06L": 5.80}
    for lbl, xu in remesh_u2:
        if 0.032 <= xu <= 0.112:
            ax2.axvline(xu, color="#9ca3af", lw=0.8, ls=":", alpha=0.75, zorder=1)
            ax2.text(xu - 0.0004, lbl_y_map.get(lbl, 5.75), lbl, fontsize=6.6, rotation=90,
                     va="top", ha="right", color="#4b5563")

    ax2.plot(u_n, f_n, color=COL_N, lw=2.1, zorder=4, label="Normal R3 (Riks, live)")
    ax2.plot(u_a, f_a, color=COL_A, lw=1.9, ls="-.", zorder=3, label="Method A R3 (1430217)")
    ax2.plot(u_c, f_c, color=COL_C, lw=2.0, zorder=5, label="Method C R2 (C00–C06L)")

    ax2.scatter([norm_st["peak_u2_mm"]], [norm_st["peak_rf2_kN"]], s=55, color=COL_N, marker="o", zorder=6, edgecolor="white", lw=0.8)
    ax2.scatter([norm_st["end_u2_mm"]], [norm_st["end_rf2_kN"]], s=46, facecolors="none", edgecolors=COL_N, lw=1.5, zorder=6)
    ax2.scatter([ma_st["peak_u2_mm"]], [ma_st["peak_rf2_kN"]], s=56, color=COL_A, marker="s", zorder=6, edgecolor="white", lw=0.8)
    ax2.scatter([mc_st["peak_u2_mm"]], [mc_st["peak_rf2_kN"]], s=62, color=COL_C, marker="^", zorder=6, edgecolor="white", lw=0.8)
    ax2.scatter([0.044735], [3.542386], s=36, color="#991b1b", marker="x", lw=1.5, zorder=6)

    ax2.annotate(
        f"Normal live end\nS2 Inc {norm_st['end_inc']}: {norm_st['end_rf2_kN']:.2f} kN\n@ {norm_st['end_u2_mm']:.4f} mm",
        xy=(norm_st["end_u2_mm"], norm_st["end_rf2_kN"]),
        xytext=(0.0315, 1.85),
        fontsize=7.3, color=COL_N,
        arrowprops=dict(arrowstyle="->", color=COL_N, lw=0.9),
        bbox=dict(boxstyle="round,pad=0.2", fc="#f3f4f6", ec=COL_N, alpha=0.9, lw=0.6),
    )
    ax2.annotate(
        f"Normal Riks peak\n{norm_st['peak_rf2_kN']:.3f} kN\n@ {norm_st['peak_u2_mm']:.4f} mm",
        xy=(norm_st["peak_u2_mm"], norm_st["peak_rf2_kN"]),
        xytext=(0.0315, 4.78),
        fontsize=7.3, color=COL_N,
        arrowprops=dict(arrowstyle="->", color=COL_N, lw=0.9),
    )
    ax2.annotate(
        f"Method A peak\n{ma_st['peak_rf2_kN']:.3f} kN @ {ma_st['peak_u2_mm']:.4f} mm",
        xy=(ma_st["peak_u2_mm"], ma_st["peak_rf2_kN"]),
        xytext=(0.0795, 3.65),
        fontsize=7.2, color=COL_A,
        arrowprops=dict(arrowstyle="->", color=COL_A, lw=0.9),
        bbox=dict(boxstyle="round,pad=0.2", fc="#eff6ff", ec=COL_A, alpha=0.92, lw=0.6),
    )
    ax2.annotate(
        f"C06L peak\n{mc_st['peak_rf2_kN']:.3f} kN @ {mc_st['peak_u2_mm']:.4f} mm",
        xy=(mc_st["peak_u2_mm"], mc_st["peak_rf2_kN"]),
        xytext=(0.087, 5.56),
        fontsize=7.2, color=COL_C, fontweight="bold", ha="center",
        arrowprops=dict(arrowstyle="->", color=COL_C, lw=0.9),
        bbox=dict(boxstyle="round,pad=0.18", fc="#fef2f2", ec=COL_C, alpha=0.92, lw=0.6),
    )
    ax2.annotate(
        "C00 cutoff\n(u2=0.0447)",
        xy=(0.044735, 3.542386),
        xytext=(0.0315, 3.92),
        fontsize=6.9, color="#991b1b",
        arrowprops=dict(arrowstyle="->", color="#991b1b", lw=0.8),
        bbox=dict(boxstyle="round,pad=0.16", fc="white", ec="#991b1b", alpha=0.85, lw=0.5),
    )

    ax2.set_xlim(0.030, 0.112)
    ax2.set_ylim(1.50, 5.95)
    ax2.set_xlabel("Pin displacement $u_2$ (mm)")
    ax2.set_ylabel("Reaction force $RF_2$ (kN)")
    ax2.set_title("(b) Zoom: Peak Force & Riks Snap-Back")
    ax2.grid(True, ls="--", lw=0.5, alpha=0.4)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.50, -0.155), ncol=2, frameon=True,
               facecolor="white", edgecolor="#d1d5db", fontsize=7.3)

    fig.suptitle(
        "Case 3 (Three-Hole Notched Plate, 65×120 mm): Three-Way Load–Displacement Overlay\n"
        "Normal Baseline (R3, running) vs Method A (R3, wall-limited) vs Method C (R2, causal C00–C07D severed)",
        fontsize=12.0, fontweight="bold", y=0.955,
    )
    fig.text(
        0.5, 0.875,
        "Mixed UEL comparison disclosed: Normal/Method A use EXP_V5_R3 (capacity-only, R2 parity PASS); "
        "Method C uses EXP_V5_R2. Error metrics vs Normal remain PENDING 1430156 completion.",
        ha="center", va="center", fontsize=8.4, color="#374151", style="italic",
    )

    OUT_FIG_PNG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_FIG_PNG, dpi=220)
    fig.savefig(OUT_FIG_PDF)
    plt.close(fig)

    audit = {
        "schema": "CASE3_THREEWAY_OVERLAY_AUDIT_V1",
        "generated_by_model": "Gemini Helium (High)",
        "hpc_submissions": 0,
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "uel_disclosure": {
            "normal_and_method_a": "EXP_V5_R3 (0F8649330769C1BE515F52684CDD27E36EA668CB244DAB68810298C7ABB24E4A; capacity-only from R2, 50-state parity PASS)",
            "method_c": "EXP_V5_R2 (3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35)",
            "frozen_baseline_untouched": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
        },
        "source_artifacts": {
            "normal_1430156_dat": {"path": str(norm_dat.relative_to(ROOT)), "sha256": sha256_upper(norm_dat)},
            "normal_1430156_sta": {"path": str(norm_sta.relative_to(ROOT)), "sha256": sha256_upper(norm_sta)},
            "method_a_1430217_dat": {"path": str(ma_dat.relative_to(ROOT)), "sha256": sha256_upper(ma_dat)},
            "method_a_1430217_sta": {"path": str(ma_sta.relative_to(ROOT)), "sha256": sha256_upper(ma_sta)},
            "method_c_full_history_csv": {"path": str(MC_CSV.relative_to(ROOT)), "sha256": sha256_upper(MC_CSV)},
        },
        "curves": {
            "normal_r3_1430156": {
                "job_state": norm_q["job_state"],
                "queue": norm_q["queue"],
                "walltime_snapshot": norm_q["walltime"],
                "walltime_limit": "36:00:00",
                "elems": 220566,
                "sta_last_step_inc": [norm_sta_last[0], norm_sta_last[1]],
                "formulation_note": "Cosine ramp + Riks arc-length (live snap-back in progress)",
                **norm_st,
            },
            "method_a_r3_1430217": {
                "job_state": ma_q["job_state"],
                "exit_status": ma_q["Exit_status"],
                "queue": ma_q["queue"],
                "walltime": ma_q["walltime"],
                "elems": 45009,
                "sta_last_step_inc": [ma_sta_last[0], ma_sta_last[1]],
                "status_note": "Wall-limited partial (superseded by queued 168h longq 1430273.mmaster02)",
                **ma_st,
            },
            "method_c_r2_causal_c00_c07d": {
                "donor_job": "1430172.mmaster02",
                "final_job": "1430277.mmaster02",
                "elems_range": "4671 -> 20833",
                "status_note": "SEVERED (C07D Exit 0, hold -1.4485%, 0/0 healing, 3/3 holes untouched)",
                **mc_st,
            },
        },
        "peak_comparisons_and_caveat": {
            "benchmark_partial_1429990_peak_kN": BENCH_PARTIAL_PEAK_KN,
            "severance_threshold_5pct_kN": SEV_THRESH_KN,
            "method_c_vs_bench_partial_1429990_pct": round(mc_vs_bench1429990_peak_pct, 3),
            "method_c_vs_normal_1430156_live_peak_pct": round(mc_vs_norm_peak_pct, 3),
            "method_a_vs_normal_1430156_live_peak_pct": round(ma_vs_norm_peak_pct, 3),
            "peak_overshoot_caveat": (
                f"Method C C06L observed peak is {mc_st['peak_rf2_kN']:.7f} kN at u2={mc_st['peak_u2_mm']:.7f} mm "
                f"(+{mc_vs_bench1429990_peak_pct:.2f}% vs 1429990 partial peak {BENCH_PARTIAL_PEAK_KN:.6f} kN; "
                f"+{mc_vs_norm_peak_pct:.2f}% vs live 1430156 peak {norm_st['peak_rf2_kN']:.7f} kN). "
                "Earlier prose/HND-030 cited rounded 5.363 kN (+26.7%) at u2=0.0853 mm; exact FULL_HISTORY CSV peak "
                "row is S2 Inc 42 = 5.36855370 kN at u2=0.08692210 mm (+26.86%). Do NOT claim peak accuracy."
            ),
            "formal_error_metrics_vs_normal": "NOT COMPUTABLE (Normal 1430156 still running; Method A 1430217 wall-limited)",
        },
        "outputs": {
            "png": {"path": str(OUT_FIG_PNG.relative_to(ROOT)), "sha256": sha256_upper(OUT_FIG_PNG)},
            "pdf": {"path": str(OUT_FIG_PDF.relative_to(ROOT)), "sha256": sha256_upper(OUT_FIG_PDF)},
            "csv": {"path": str(OUT_CSV.relative_to(ROOT)), "sha256": sha256_upper(OUT_CSV)},
        },
    }
    OUT_AUDIT.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(f"WROTE {OUT_FIG_PNG.name} ({OUT_FIG_PNG.stat().st_size} bytes)")
    print(f"WROTE {OUT_FIG_PDF.name} ({OUT_FIG_PDF.stat().st_size} bytes)")
    print(f"WROTE {OUT_CSV.name} ({OUT_CSV.stat().st_size} bytes)")
    print(f"WROTE {OUT_AUDIT.name}")
    print(f"Normal 1430156: pts={norm_st['n_points_incl_origin']} peak={norm_st['peak_rf2_kN']:.6f}@{norm_st['peak_u2_mm']:.6f} end={norm_st['end_rf2_kN']:.6f}@{norm_st['end_u2_mm']:.6f} max_u2={norm_st['max_u2_mm']:.6f}")
    print(f"Method A 1430217: pts={ma_st['n_points_incl_origin']} peak={ma_st['peak_rf2_kN']:.6f}@{ma_st['peak_u2_mm']:.6f} end={ma_st['end_rf2_kN']:.6f}@{ma_st['end_u2_mm']:.6f}")
    print(f"Method C C00-C07D: pts={mc_st['n_points_incl_origin']} peak={mc_st['peak_rf2_kN']:.6f}@{mc_st['peak_u2_mm']:.6f} end={mc_st['end_rf2_kN']:.6f}@{mc_st['end_u2_mm']:.6f}")
    print(f"MC vs bench 1429990 peak: {mc_vs_bench1429990_peak_pct:+.2f}% | MC vs live 1430156 peak: {mc_vs_norm_peak_pct:+.2f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
